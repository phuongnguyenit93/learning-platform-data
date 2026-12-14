# Vì sao tự động hóa không biến một ca thiết kế sai thành ca có giá trị

> **Chương: Thủ công và tự động** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Tự động hóa giúp thực thi kiểm thử nhanh, lặp lại và có thể tích hợp vào pipeline. Nhưng công cụ chỉ thực hiện những bước và assertion mà con người đã thiết kế. Nếu test dựa trên yêu cầu sai, expected result không có căn cứ, dữ liệu không kích hoạt rủi ro hoặc assertion quá yếu, chạy test hàng nghìn lần vẫn không tạo ra bằng chứng hữu ích. Một ca kiểm thử sai được tự động hóa có thể làm tăng tốc độ tạo ra kết quả sai và khiến nhóm tin tưởng nhầm vào trạng thái xanh. Bài học này giải thích vì sao chất lượng test design phải có trước automation, cách đánh giá giá trị của một ca kiểm thử và quy trình chọn test phù hợp để tự động hóa.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao automation chỉ thực thi thiết kế đã có, không tự xác nhận thiết kế đó đúng.
2. Xác định các thành phần tạo nên một ca kiểm thử có giá trị: mục tiêu, risk, test basis, dữ liệu, điều kiện, oracle và assertion.
3. Nhận diện ca tự động hóa có vẻ pass nhưng không tạo bằng chứng đáng tin.
4. Phân tích các lỗi thiết kế phổ biến: requirement sai/cũ, oracle tự tham chiếu, assertion yếu, dữ liệu không đại diện và phạm vi sai.
5. Phân biệt kiểm thử thủ công mang tính khám phá với kiểm thử tự động lặp lại theo điều kiện ổn định.
6. Đánh giá test theo khả năng phát hiện defect, tính ổn định, chi phí bảo trì và mức rủi ro được bảo vệ.
7. Áp dụng cổng review trước khi tự động hóa và tiêu chí để sửa, giữ hoặc loại bỏ test.
8. Trình bày đúng phạm vi bằng chứng của test và tránh dùng automation/coverage như thước đo chất lượng duy nhất.

## 2. Nguyên tắc cốt lõi: automation thực thi, test design quyết định giá trị

Một hệ thống automation có thể:

- Khởi tạo môi trường và dữ liệu.
- Gửi request, thao tác giao diện hoặc gọi component.
- Thực hiện các bước theo kịch bản.
- Thu thập actual result.
- So sánh actual với expected result.
- Lưu log, ảnh, trace và báo cáo.
- Chạy lại theo lịch hoặc trong CI/CD.

Automation không tự biết:

- Yêu cầu nào là đúng và còn hiệu lực.
- Expected result có được nghiệp vụ phê duyệt không.
- Dữ liệu có đại diện cho rủi ro không.
- Assertion có kiểm tra đúng hậu điều kiện không.
- Một chi tiết có thuộc contract hay chỉ là implementation.
- Test có thực sự phát hiện được defect cần tìm không.

Nếu test design sai, automation vẫn làm chính xác những gì đã được lập trình. Công cụ có thể trả kết quả pass ổn định, nhưng pass đó không chứng minh yêu cầu đã được đáp ứng.

### 2.1. Công thức tư duy

Có thể hình dung giá trị của một ca kiểm thử phụ thuộc vào nhiều yếu tố cùng lúc:

\[
\text{Test Value} \approx
\text{Relevant Risk}
\times
\text{Oracle Quality}
\times
\text{Detection Power}
\times
\text{Execution Reliability}
\]

Đây là mô hình tư duy, không phải công thức đo lường chuẩn. Nếu một yếu tố cốt lõi gần như bằng không, automation không thể bù lại:

- Test không gắn với rủi ro quan trọng: chạy nhiều nhưng ít ý nghĩa.
- Oracle sai: so sánh rất nhanh nhưng kết luận sai.
- Assertion không nhạy: defect tồn tại mà test vẫn pass.
- Test không ổn định: kết quả khó phân biệt lỗi sản phẩm với nhiễu môi trường.

### 2.2. Pass chỉ có nghĩa trong phạm vi assertion

Một test pass cho biết các assertion đã chạy đều đạt trong điều kiện đã quan sát. Nó không tự chứng minh:

- Tất cả yêu cầu đều đúng.
- Các nhánh chưa chạy đều đúng.
- Dependency thật đã xử lý đúng nếu đang dùng mock.
- Dữ liệu production sẽ có cùng hành vi.
- Không còn defect trong sản phẩm.

Test report cần nêu test đã kiểm tra gì, trên build/môi trường nào và giới hạn nào còn lại.

## 3. Một ca kiểm thử có giá trị cần những gì?

Trước khi nghĩ đến công cụ, hãy kiểm tra thiết kế của ca kiểm thử.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Mục tiêu | Muốn chứng minh điều gì? | Đơn đủ điều kiện được miễn phí giao hàng |
| Rủi ro/claim | Điều gì có thể sai và hậu quả ra sao? | Sai ngưỡng làm khách hàng bị thu phí |
| Test basis | Quy tắc đến từ đâu? | Chính sách giao hàng phiên bản đã phê duyệt |
| Tiền điều kiện | Trạng thái ban đầu cần gì? | Đơn nội địa, phương thức giao tiêu chuẩn |
| Test data | Giá trị nào kích hoạt điều kiện? | Tổng sau giảm giá bằng ngưỡng |
| Hành động | Thực hiện gì? | Tính phí giao hàng cho đơn |
| Oracle | Dựa vào đâu xác định đúng/sai? | Quy tắc miễn phí từ ngưỡng trở lên |
| Expected result | Kết quả cụ thể nào được mong đợi? | Phí giao hàng bằng 0 |
| Observation point | Đọc actual ở đâu? | Kết quả quote hoặc bản ghi đơn |
| Assertion | Điều kiện nào được kiểm tra? | Actual fee bằng 0 VND |
| Phạm vi | Test chứng minh điều gì và chưa chứng minh gì? | Kiểm tra logic phí, chưa kiểm tra provider vận chuyển |

Thiếu một trong các yếu tố quan trọng có thể làm test mơ hồ, không thể tái hiện hoặc không phát hiện lỗi cần tìm.

### 3.1. Mục tiêu phải gắn với hành vi hoặc rủi ro

Tên test như “test checkout”, “test API” hoặc “verify button” không cho biết test bảo vệ điều gì. Hãy mô tả điều kiện và kết quả:

- “Đơn có tổng sau giảm giá bằng ngưỡng được miễn phí giao hàng.”
- “Tài khoản bị khóa không được tạo phiên đăng nhập.”
- “Callback thanh toán lặp không tạo thêm giao dịch logic.”

Mục tiêu cụ thể giúp review oracle, dữ liệu và assertion dễ hơn.

### 3.2. Expected result cần có căn cứ độc lập

Không lấy actual behavior hiện tại làm expected chỉ vì ứng dụng đang hoạt động như vậy. Nếu implementation có defect, test sẽ lặp lại cùng giả định sai.

Expected result nên dựa trên:

- Requirement/acceptance criteria đã phê duyệt.
- API/event contract.
- Quy tắc nghiệp vụ có version.
- Tiêu chuẩn hoặc chính sách áp dụng.
- Mô hình tham chiếu độc lập đã được review.

Nếu yêu cầu chưa rõ, ghi câu hỏi cần làm rõ thay vì tự đoán expected result.

## 4. Ví dụ: một test tự động xanh nhưng không có giá trị

Giả sử yêu cầu đã phê duyệt:

> Đơn giao tiêu chuẩn trong nước được miễn phí giao hàng khi tổng tiền sau giảm giá lớn hơn hoặc bằng 500.000 VND.

Implementation có defect: dùng điều kiện lớn hơn 500.000 thay vì lớn hơn hoặc bằng.

```python
def shipping_fee(total_after_discount: int) -> int:
    # Defect: bỏ sót trường hợp đúng bằng ngưỡng
    if total_after_discount > 500_000:
        return 0
    return 30_000
```

### 4.1. Test yếu được tự động hóa

```python
def test_shipping_fee():
    fee = shipping_fee(700_000)
    assert fee >= 0
```

Test pass ổn định, nhưng gần như không có khả năng phát hiện defect:

- Dữ liệu 700.000 VND không kiểm tra điểm biên.
- Assertion chỉ yêu cầu phí không âm.
- Test không xác minh quy tắc miễn phí giao hàng.
- Test có thể pass với nhiều implementation sai khác nhau.

Chạy test này mỗi commit không làm tăng bằng chứng cho rủi ro ngưỡng. Automation chỉ khiến một test yếu được thực thi nhanh và thường xuyên.

### 4.2. Thiết kế test có giá trị hơn

```python
import pytest


@pytest.mark.parametrize(
    ("total_after_discount", "expected_fee"),
    [
        (499_999, 30_000),
        (500_000, 0),
        (500_001, 0),
    ],
)
def test_standard_domestic_shipping_fee_obeys_threshold(
    total_after_discount,
    expected_fee,
):
    assert shipping_fee(total_after_discount) == expected_fee
```

Test mới:

- Dựa trên chính sách có hiệu lực.
- Có giá trị dưới, bằng và trên ngưỡng.
- Expected result cụ thể.
- Assertion trực tiếp kiểm tra quy tắc.
- Có thể phát hiện defect dùng toán tử sai.

Test vẫn cần tiền điều kiện đúng nếu hệ thống có loại đơn, khu vực hoặc phương thức giao khác nhau. Nếu chính sách có ngoại lệ, phải bổ sung điều kiện tương ứng.

## 5. Những lỗi thiết kế không được automation sửa hộ

### 5.1. Test basis sai hoặc đã lỗi thời

**Biểu hiện:**

- Test dùng chính sách cũ.
- Acceptance criteria chưa được cập nhật.
- Người viết test tự thêm quy tắc.
- Test và implementation cùng dựa vào tài liệu không còn hiệu lực.

**Hậu quả:** sản phẩm đúng theo yêu cầu mới có thể bị báo fail, hoặc sản phẩm sai theo yêu cầu hiện hành vẫn pass.

**Cách xử lý:**

1. Xác định requirement ID và version.
2. Xác nhận người có thẩm quyền và ngày hiệu lực.
3. Làm rõ ngoại lệ, đơn vị, biên và thứ tự áp dụng.
4. Review expected result độc lập.
5. Cập nhật các test bị ảnh hưởng và traceability.

### 5.2. Oracle tự tham chiếu implementation

Ví dụ, test gọi cùng hàm production để tính expected rồi so sánh với kết quả của chính hàm đó:

```python
def test_total_is_correct(order, pricing_service):
    actual = pricing_service.calculate(order)
    expected = pricing_service.calculate(order)
    assert actual == expected
```

Test luôn pass nếu hai lời gọi giống nhau, kể cả khi logic sai.

**Cách xử lý:** expected phải đến từ dữ liệu chuẩn hoặc mô hình độc lập. Với phép tính nhỏ, có thể dùng ví dụ đã tính thủ công và được review; với quy tắc phức tạp, dùng bảng quyết định hoặc bộ dữ liệu tham chiếu có nguồn.

### 5.3. Assertion quá yếu

Ví dụ:

```python
assert response is not None
assert response.status_code < 500
assert len(results) >= 0
```

Các assertion này có thể pass dù hành vi nghiệp vụ sai:

- API trả response nhưng lưu dữ liệu sai.
- API trả 400 trong khi request hợp lệ.
- Danh sách rỗng dù người dùng cần thấy kết quả.

**Cách xử lý:** kiểm tra đúng contract, dữ liệu, trạng thái, bất biến và hậu điều kiện gắn với claim.

### 5.4. Dữ liệu không kích hoạt rủi ro

Test chỉ dùng một dữ liệu thành công thông thường có thể bỏ sót:

- Giá trị biên.
- Dữ liệu rỗng/null/sai kiểu.
- Trạng thái bị khóa/hết hạn.
- Quyền thiếu hoặc tenant khác.
- Request lặp và concurrency.
- Timeout, lỗi dependency và callback đến trễ.

**Cách xử lý:** dùng equivalence partitioning, boundary value analysis, negative testing, state transition và risk-based test design.

### 5.5. Test không thực sự đi qua hành vi cần kiểm tra

Một test có thể dùng mock ở vị trí khiến code thật không được thực thi. Ví dụ, mock trực tiếp hàm đang chứa logic tính tiền rồi assert mock được gọi. Test không kiểm tra thuật toán.

**Cách xử lý:** xác định ranh giới cần cô lập và phần logic cần chạy thật. Test double chỉ thay dependency không thuộc mục tiêu; không thay chính hành vi đang muốn xác minh.

### 5.6. Sai cấp độ hoặc sai phạm vi

- Unit test dùng mock không chứng minh tích hợp database.
- UI test không phù hợp để kiểm tra mọi tổ hợp logic thuần.
- API test không chứng minh trải nghiệm người dùng hoàn chỉnh.
- Test chỉ kiểm tra một component nhưng báo cáo như đã xác minh end-to-end.

**Cách xử lý:** chọn cấp độ theo nơi rủi ro có thể phát sinh và mô tả đúng phạm vi bằng chứng.

### 5.7. Test không xác định hoặc quá phụ thuộc môi trường

- Dùng thời gian thực, random không seed hoặc dữ liệu dùng chung.
- Chờ bằng sleep cố định.
- Dùng dịch vụ ngoài không kiểm soát.
- Chạy test theo thứ tự ngầm định.

**Hậu quả:** kết quả không ổn định, cảnh báo sai tăng và nhóm mất niềm tin.

**Cách xử lý:** cô lập dữ liệu, inject clock, lưu seed, dùng sandbox/fake phù hợp và xác minh điều kiện môi trường.

### 5.8. Test trùng lặp hoặc rủi ro thấp

Một suite có thể có hàng trăm test kiểm tra cùng một điều kiện nhưng không bao phủ thêm rủi ro. Tự động hóa tất cả làm tăng thời gian chạy và chi phí bảo trì.

**Cách xử lý:** xem test có tạo bằng chứng mới không, có thể loại bỏ hoặc gộp test trùng không, và rủi ro nào thực sự cần được bảo vệ ở mỗi cấp.

## 6. Automation có thể khuếch đại cả giá trị lẫn sai sót

### 6.1. Khi test design tốt

Automation giúp:

- Chạy regression sau mỗi thay đổi.
- Phát hiện sớm defect lặp lại.
- Thực thi dữ liệu biên và tổ hợp lớn.
- Giảm thao tác lặp của con người.
- Tạo evidence nhất quán theo build.
- Chạy trong CI/CD để hỗ trợ quyết định phát hành.

### 6.2. Khi test design kém

Automation có thể:

- Tạo false confidence vì pipeline xanh.
- Tạo nhiều false alarm vì oracle sai hoặc test flaky.
- Khiến nhóm sửa implementation để thỏa test sai.
- Làm pipeline chậm do test dư thừa.
- Tăng chi phí sửa script khi giao diện hoặc implementation thay đổi.
- Che giấu rủi ro chưa được kiểm tra bằng các con số coverage đẹp.

### 6.3. Tần suất chạy không bằng sức mạnh phát hiện

Một test yếu chạy mỗi phút vẫn yếu. Một test được thiết kế tốt nhưng chạy quá muộn có thể phát hiện defect sau khi chi phí sửa đã cao. Cần cân bằng:

- Giá trị rủi ro được bảo vệ.
- Tốc độ phản hồi.
- Độ ổn định.
- Chi phí thực thi và bảo trì.
- Vị trí trong pipeline.

## 7. Manual testing và automated testing bổ sung cho nhau

Kiểm thử thủ công và tự động không phải hai mức chất lượng. Chúng phù hợp với các mục tiêu khác nhau.

| Khía cạnh | Manual testing | Automated testing |
| --- | --- | --- |
| Thực thi | Con người thao tác và đánh giá | Script/công cụ thực thi |
| Khám phá | Linh hoạt, thích nghi với điều bất ngờ | Thường theo kịch bản đã định |
| Lặp lại | Tốn công khi lặp nhiều lần | Nhanh và nhất quán khi test ổn định |
| Đánh giá UX | Có thể quan sát cảm nhận, khả năng hiểu và luồng sử dụng | Hữu ích cho kiểm tra kỹ thuật/accessibility rule; không thay thế hoàn toàn người dùng |
| Dữ liệu lớn/tổ hợp | Khó thực hiện thủ công | Có thể sinh và chạy nhiều trường hợp |
| Bảo trì | Cần cập nhật hướng dẫn và kỹ năng | Cần bảo trì code, fixture, framework và môi trường |
| Rủi ro | Sai sót thao tác hoặc ghi nhận không nhất quán | Lặp lại assertion/oracle sai với tốc độ cao |

### 7.1. Manual testing hữu ích khi

- Cần khám phá hành vi chưa biết trước.
- Yêu cầu còn mơ hồ và cần trao đổi.
- Giao diện hoặc workflow mới cần đánh giá khả năng sử dụng.
- Cần quan sát phản ứng bất ngờ, nội dung, cảm nhận và ngữ cảnh.
- Test chỉ chạy một lần hoặc rất hiếm.
- Kịch bản thay đổi liên tục và chưa ổn định.

### 7.2. Automated testing hữu ích khi

- Quy tắc và oracle đã ổn định, rõ ràng.
- Test cần lặp thường xuyên.
- Kết quả có thể quan sát và đánh giá tự động.
- Dữ liệu/tiền điều kiện có thể tái tạo.
- Test có giá trị regression hoặc bảo vệ rủi ro quan trọng.
- Chi phí tự động hóa và bảo trì hợp lý so với lợi ích.

### 7.3. Dùng manual để khám phá, automation để giữ lại bằng chứng lặp

Một cách làm thực tế:

1. Tester khám phá tính năng bằng thao tác thủ công.
2. Ghi lại hành vi, dữ liệu và điều kiện phát hiện.
3. Xác nhận oracle với requirement/owner.
4. Tạo test case có thể tái hiện.
5. Đánh giá cấp độ phù hợp.
6. Tự động hóa phần ổn định và có giá trị regression.
7. Giữ exploratory testing cho những câu hỏi mới và rủi ro chưa biết.

Không phải mọi test thủ công đều cần chuyển thành automation. Một phát hiện có thể dẫn đến thay đổi requirement, UX hoặc kiến trúc thay vì một script cố định.

## 8. Cổng kiểm tra trước khi tự động hóa

Trước khi viết script, review các điều kiện sau:

### 8.1. Cổng về yêu cầu và oracle

- Mục tiêu test có gắn với requirement/risk không?
- Requirement có hiệu lực và được phê duyệt không?
- Expected result có thể xác định rõ không?
- Ngoại lệ, đơn vị, biên và điều kiện có được định nghĩa không?
- Có nguồn oracle độc lập với implementation không?

Nếu chưa đạt, cần làm rõ yêu cầu hoặc test basis trước.

### 8.2. Cổng về thiết kế

- Tiền điều kiện và trạng thái ban đầu có rõ không?
- Dữ liệu có kích hoạt đúng rủi ro không?
- Có positive và negative cases cần thiết không?
- Assertion có đủ nhạy để phát hiện sai lệch quan trọng không?
- Observation point có đáng tin không?
- Test có kiểm tra đúng cấp độ và phạm vi không?

### 8.3. Cổng về thực thi và bảo trì

- Test có thể chạy lặp với kết quả ổn định không?
- Dữ liệu và dependency có thể cô lập không?
- Có cleanup và cách xử lý failure không?
- Test có thời gian chạy hợp lý không?
- Khi fail, evidence có giúp chẩn đoán không?
- Có owner bảo trì khi requirement hoặc UI/API thay đổi không?

### 8.4. Quyết định

| Tình trạng | Quyết định |
| --- | --- |
| Requirement/oracle chưa rõ | Chưa tự động hóa; làm rõ test basis |
| Thiết kế đúng nhưng dữ liệu/môi trường chưa ổn định | Chuẩn bị fixture và môi trường trước |
| Test ổn định, lặp thường xuyên, assertion rõ | Có thể tự động hóa |
| Test mang tính khám phá hoặc UX mở | Ưu tiên manual/exploratory; tự động hóa các kiểm tra ổn định hỗ trợ |
| Test trùng lặp, rủi ro thấp, chi phí cao | Cân nhắc không tự động hóa hoặc loại bỏ |
| Test flaky chưa rõ nguyên nhân | Sửa tính xác định trước khi đưa vào cổng phát hành |

## 9. Ví dụ quy trình từ test thủ công tới tự động

Giả sử tester phát hiện đơn có tổng tiền sau giảm giá đúng bằng 500.000 VND bị tính phí giao hàng.

### Bước 1 — Khám phá thủ công

Tester tạo đơn nội địa, chọn giao tiêu chuẩn, áp dụng giảm giá để tổng còn đúng 500.000 VND và quan sát phí giao hàng.

### Bước 2 — Xác nhận test basis

Đối chiếu chính sách đã phê duyệt: từ 500.000 VND trở lên được miễn phí. Xác nhận cơ sở tính là tổng sau giảm giá, phạm vi khu vực và phương thức giao.

### Bước 3 — Viết test case

| Thành phần | Giá trị |
| --- | --- |
| ID | TC-SHIP-BOUNDARY-01 |
| Mục tiêu | Kiểm tra đúng ngưỡng miễn phí giao |
| Tiền điều kiện | Đơn nội địa, giao tiêu chuẩn, chính sách hiện hành |
| Dữ liệu | Tổng sau giảm giá = 500.000 VND |
| Hành động | Yêu cầu tính phí giao |
| Expected | Phí giao = 0 VND |
| Oracle | Chính sách giao hàng đã duyệt |
| Observation | Quote response hoặc phí được lưu trên đơn |

### Bước 4 — Xác minh thủ công và tái hiện

Chạy lại với dữ liệu được kiểm soát, ghi build, môi trường, actual result và evidence. Thêm các giá trị ngay dưới và trên ngưỡng để kiểm tra ranh giới.

### Bước 5 — Chọn cấp độ và tự động hóa

Nếu quy tắc nằm trong domain service, viết unit/component test cho các giá trị biên. Nếu phí được tính qua nhiều service hoặc cấu hình, bổ sung integration/system test phù hợp.

### Bước 6 — Theo dõi sau tự động hóa

Đưa test vào pipeline phù hợp, theo dõi flaky rate, failure signal, thời gian chạy và khả năng phát hiện regression. Khi chính sách đổi, review oracle và dữ liệu liên quan.

## 10. Đánh giá chất lượng test sau khi tự động hóa

Không chỉ đo số lượng script hoặc tỷ lệ pass. Hãy xem các khía cạnh sau:

### 10.1. Detection power

Hỏi:

- Test có fail khi tạo một defect mô phỏng phù hợp không?
- Assertion có phân biệt hành vi đúng và sai không?
- Có kiểm tra biên và negative path theo rủi ro không?
- Test có phát hiện defect đã từng xảy ra không?

Mutation testing có thể giúp đánh giá độ nhạy bằng cách đưa thay đổi nhỏ có chủ đích vào code rồi xem test có phát hiện không. Mutation score là tín hiệu, không phải bằng chứng rằng mọi defect đều được phát hiện.

### 10.2. Reliability

Theo dõi:

- Tỷ lệ flaky.
- Số lần fail không tái hiện được.
- Tỷ lệ blocked do môi trường.
- Thời gian chạy và độ biến thiên.
- Tỷ lệ cleanup thất bại.

Một test tự động chỉ hữu ích khi kết quả đủ ổn định để nhóm tin và điều tra được.

### 10.3. Maintenance cost

Đánh giá:

- Bao nhiêu lần test phải sửa do thay đổi không ảnh hưởng contract?
- Fixture và test data có khó quản lý không?
- Test có phụ thuộc locator, schema hoặc chi tiết nội bộ quá mức không?
- Có test trùng lặp có thể loại bỏ?
- Thời gian bảo trì có tương xứng với rủi ro được bảo vệ?

### 10.4. Risk coverage

Coverage nên liên kết với requirement/risk:

- Rủi ro nào có test?
- Test ở cấp nào?
- Có oracle và evidence gì?
- Test có chạy trong pipeline cần thiết không?
- Rủi ro nào chưa được kiểm tra hoặc chỉ được kiểm tra bằng mock?

Line coverage hoặc branch coverage không cho biết expected result có đúng, assertion có đủ mạnh hoặc rủi ro nghiệp vụ đã được bảo vệ hay chưa.

### 10.5. Signal-to-noise

Một suite có nhiều false alarm làm nhóm khó nhận ra failure thật. Theo dõi:

- Tỷ lệ cảnh báo được xác nhận là defect.
- Tỷ lệ fail do test/environment.
- Thời gian trung bình để triage.
- Số test bị quarantine/skip.
- Số defect lọt qua dù suite pass.

Mục tiêu là tăng tín hiệu có ích, không phải làm mọi pipeline luôn xanh.

## 11. Khi nào nên sửa, giữ hoặc loại bỏ một test tự động?

| Tình trạng | Hành động đề xuất | Lý do |
| --- | --- | --- |
| Oracle sai hoặc cũ | Sửa test basis sau khi xác nhận | Expected result không còn đúng |
| Assertion quá yếu | Bổ sung assertion theo claim/risk | Test pass dù defect tồn tại |
| Dữ liệu không kích hoạt nhánh | Thiết kế lại data/condition | Test chưa chạm tới rủi ro |
| Test flaky | Điều tra và sửa nguồn không ổn định | Kết quả không đáng tin |
| Test trùng và không thêm bằng chứng | Gộp hoặc loại bỏ có review | Giảm chi phí mà không mất coverage có ý nghĩa |
| Test chỉ kiểm tra implementation detail | Chuyển sang contract/state assertion | Giảm brittle test |
| Test có giá trị nhưng quá chậm | Chọn cấp độ phù hợp hoặc tối ưu setup | Giữ giá trị với feedback nhanh hơn |
| Test bảo vệ rủi ro cao, ổn định | Giữ và đưa vào cổng phù hợp | Tạo bằng chứng quan trọng |

Không xóa test chỉ vì nó fail. Trước tiên phải hiểu failure là defect sản phẩm, test design sai, automation bug hay môi trường không sẵn sàng.

## 12. Tổ chức automation theo cấp độ

Một chiến lược cân bằng thường phân bố test theo phạm vi và chi phí:

```mermaid
flowchart TD
    A["Acceptance / UI: ít hơn, luồng người dùng quan trọng"] --> B["System / API integration: các ranh giới và workflow"]
    B --> C["Component / integration: contract, persistence, service"]
    C --> D["Unit: nhiều kiểm tra logic nhanh và tập trung"]
```

Hình này minh họa hướng phân bổ phổ biến, không phải tỷ lệ bắt buộc:

- Unit tests thường nhanh và cô lập, phù hợp kiểm tra logic và biên.
- Component/integration tests xác minh contract, persistence và phối hợp.
- API/system tests kiểm tra luồng xuyên thành phần.
- UI/acceptance tests xác minh nhiệm vụ người dùng quan trọng nhưng thường tốn thời gian và nhạy với thay đổi giao diện.

Không nên đẩy mọi test lên UI chỉ vì dễ thao tác như người dùng. Cũng không nên chỉ có unit tests nếu rủi ro nằm ở tích hợp và workflow.

## 13. Quản lý test tự động trong CI/CD

### 13.1. Phân nhóm theo mục tiêu và thời gian phản hồi

Ví dụ:

- **Commit/pull request:** unit, static checks và các integration tests nhanh, ổn định.
- **Build pipeline:** regression/component/integration theo phạm vi thay đổi.
- **Pre-release:** system, acceptance, security và performance theo rủi ro.
- **Scheduled:** kiểm tra rộng, compatibility, endurance hoặc các suite tốn thời gian.

Lịch chạy phải dựa trên khả năng và rủi ro của dự án. Test quan trọng cần chạy trước khi quyết định phát hành, không chỉ vì suite đã được lên lịch sau đó.

### 13.2. Test fail cần có evidence

Khi automation fail, lưu:

- Build/commit và environment ID.
- Test ID, test data và seed.
- Expected/actual result.
- Screenshot, request/response, log hoặc trace phù hợp.
- Dependency thật, sandbox, fake hay mock.
- Lần chạy đầu và các lần retry.

Không chỉ báo “pipeline đỏ”. Evidence giúp phân biệt defect, test bug, môi trường và flaky behavior.

### 13.3. Retry không phải giải pháp cho test design sai

Retry có thể giúp phát hiện lỗi nhất thời, nhưng không sửa:

- Oracle sai.
- Assertion yếu.
- Dữ liệu không phù hợp.
- Shared state.
- Race condition trong sản phẩm.
- Timeout không theo SLA.

Nếu retry được dùng, cần ghi lại mọi lần fail và xác minh tác động nghiệp vụ không bị lặp. Không chỉ lưu kết quả pass cuối.

## 14. Quy trình chuẩn: từ ý tưởng test tới automation có giá trị

```mermaid
flowchart TD
    A["Xác định requirement và risk"] --> B["Làm rõ test basis và oracle"]
    B --> C["Thiết kế condition, data, action, expected"]
    C --> D["Review assertion và observation point"]
    D --> E{"Test có giá trị và ổn định?"}
    E -->|Chưa| F["Làm rõ/sửa thiết kế hoặc giữ manual exploration"]
    F --> C
    E -->|Có| G["Chọn cấp độ và công cụ"]
    G --> H["Tự động hóa phần lặp lại có giá trị"]
    H --> I["Review code, fixture và isolation"]
    I --> J["Chạy trong pipeline phù hợp"]
    J --> K["Theo dõi detection, reliability, maintenance"]
    K --> B
```

Quy trình này giúp automation trở thành phần tiếp nối của test design, thay vì bước tạo script độc lập với mục tiêu chất lượng.

## 15. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tự động hóa ngay khi có test case | Mang theo oracle hoặc điều kiện chưa rõ | Review test basis trước |
| Chỉ cần pipeline xanh | Tạo false confidence | Xem assertion và rủi ro được kiểm tra |
| Assertion chỉ kiểm tra response tồn tại | Defect nghiệp vụ vẫn pass | Kiểm tra expected result và hậu điều kiện |
| Expected lấy từ implementation | Test lặp lại cùng defect | Dùng oracle độc lập |
| Chỉ dùng dữ liệu happy path | Bỏ sót biên, quyền và ngoại lệ | Thiết kế data theo risk |
| Mock toàn bộ hành vi cần kiểm tra | Test không chạy logic thực | Chỉ thay dependency ngoài mục tiêu |
| Tự động hóa mọi thao tác thủ công | Suite lớn, chậm và khó bảo trì | Chọn test lặp, ổn định, có giá trị |
| Đo chất lượng bằng số lượng test | Khuyến khích test trùng và yếu | Đo detection, risk coverage và reliability |
| Dùng retry để làm xanh | Che giấu flaky hoặc defect | Điều tra nguyên nhân, lưu mọi lần fail |
| Không cập nhật test khi requirement đổi | Test lỗi thời | Quản lý version và traceability |
| Xóa test fail mà chưa triage | Mất tín hiệu defect | Phân loại failure trước khi quyết định |

## 16. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Test xanh nhưng sai

Yêu cầu: tài khoản bị khóa không được đăng nhập. Test tự động chỉ assert API không trả HTTP 500. API trả HTTP 200 và tạo session cho tài khoản bị khóa; test vẫn pass.

**Câu hỏi:** Lỗi nằm ở đâu? Cần sửa gì?

**Đáp án gợi ý:** Assertion không kiểm tra contract; expected result cần là từ chối đăng nhập theo chính sách. Bổ sung kiểm tra response phù hợp, không tạo session và không có side effect đăng nhập thành công. Xác nhận oracle trước khi tự động hóa lại.

### Bài tập 2 — Oracle tự tham chiếu

Test tính giá dùng cùng hàm production để tạo expected result.

**Câu hỏi:** Vì sao test có thể không phát hiện defect? Đề xuất oracle khác.

**Đáp án gợi ý:** Cùng implementation sai tạo cả actual và expected. Dùng ví dụ tính thủ công đã review, bảng giá chuẩn, rule độc lập hoặc dữ liệu tham chiếu được phê duyệt.

### Bài tập 3 — Chọn manual hay automated

Một luồng onboarding mới thay đổi hàng tuần, có nhiều câu hỏi về nội dung và mức dễ hiểu. Một quy tắc tính phí ổn định được chạy trên mỗi commit.

**Câu hỏi:** Chọn cách kiểm thử nào?

**Đáp án gợi ý:** Onboarding nên ưu tiên exploratory/manual và đánh giá người dùng, đồng thời tự động hóa các kiểm tra kỹ thuật ổn định. Quy tắc tính phí phù hợp automation sau khi oracle và dữ liệu biên đã rõ.

### Bài tập 4 — Assertion yếu

Test upload file chỉ kiểm tra HTTP 200.

**Câu hỏi:** Những claim nào có thể còn chưa được xác minh?

**Đáp án gợi ý:** File có được lưu không, nội dung/metadata đúng không, quyền truy cập đúng không, file có bị ghi đè không, checksum/kích thước đúng không, thông báo hoặc event bắt buộc có được tạo không. Chọn assertion theo contract và rủi ro.

### Bài tập 5 — Chọn cấp độ

Một defect chỉ xuất hiện khi hai request cùng giữ sản phẩm cuối. Unit test tuần tự đều pass.

**Câu hỏi:** Automation nào có thể bổ sung?

**Đáp án gợi ý:** Integration/system concurrency test với database và topology phù hợp, synchronization có kiểm soát, dữ liệu tồn kho xác định và invariant tổng số lượng giữ không vượt tồn. Unit tests vẫn hữu ích cho quy tắc riêng nhưng không chứng minh concurrency.

### Bài tập 6 — Test trùng lặp

Suite có 40 UI tests chỉ khác nhau ở một giá trị đầu vào nhưng cùng kiểm tra một quy tắc domain. Chạy mất 30 phút.

**Câu hỏi:** Nên xem xét gì trước khi tiếp tục tự động hóa?

**Đáp án gợi ý:** Đưa các biến thể dữ liệu vào unit/component parameterized tests nếu phù hợp; giữ một số UI smoke cho luồng người dùng quan trọng; kiểm tra các test có tạo bằng chứng khác nhau không. Không xóa test khi chưa phân tích rủi ro và phạm vi.

### Bài tập 7 — Flaky test

Test email lúc pass lúc fail do email đến sau thời gian sleep cố định.

**Câu hỏi:** Vì sao retry không phải cách sửa gốc?

**Đáp án gợi ý:** Retry có thể che thời gian xử lý vượt SLA hoặc race. Cần xác minh SLA, dùng polling có timeout theo contract, lưu trace và phân biệt test runner retry với retry của hệ thống.

### Bài tập 8 — Cổng tự động hóa

Một test case có mục tiêu rõ nhưng expected result chưa được nghiệp vụ xác nhận và dữ liệu test dùng chung.

**Câu hỏi:** Có nên tự động hóa ngay?

**Đáp án gợi ý:** Chưa. Làm rõ oracle/expected result và thiết kế dữ liệu riêng, setup/cleanup có thể tái tạo trước. Sau đó review assertion, độ ổn định và cấp độ test.

## 17. Checklist đánh giá trước khi tự động hóa

### Giá trị và căn cứ

- [ ] Test bảo vệ một requirement hoặc risk cụ thể.
- [ ] Test basis có phiên bản và nguồn rõ.
- [ ] Expected result được xác định độc lập với implementation.
- [ ] Mục tiêu có ý nghĩa với người dùng, nghiệp vụ hoặc chất lượng kỹ thuật.

### Thiết kế

- [ ] Tiền điều kiện, dữ liệu và hành động rõ.
- [ ] Có dữ liệu biên/negative cases theo rủi ro.
- [ ] Assertion đủ mạnh và kiểm tra đúng observation point.
- [ ] Side effect và interaction quan trọng được xác minh.
- [ ] Test không phụ thuộc thứ tự hoặc trạng thái dùng chung ngoài ý muốn.

### Tự động hóa

- [ ] Có thể thực thi lặp lại với kết quả ổn định.
- [ ] Dependency được cô lập đúng mức.
- [ ] Setup/teardown và cleanup an toàn.
- [ ] Test chạy ở cấp độ phù hợp.
- [ ] Failure có evidence để chẩn đoán.
- [ ] Chi phí chạy và bảo trì hợp lý.

### Quản trị

- [ ] Có owner bảo trì test.
- [ ] Có traceability tới requirement/risk/defect.
- [ ] Có vị trí chạy trong CI/CD phù hợp.
- [ ] Có quy trình triage, xử lý flaky và cập nhật khi requirement đổi.
- [ ] Test report nêu rõ phạm vi và giới hạn bằng chứng.

---

## Ghi nhớ

Automation không tự sửa được một ca kiểm thử có thiết kế sai. Nó chỉ thực thi và lặp lại các bước, dữ liệu, oracle và assertion đã được con người định nghĩa. Một test có giá trị cần gắn với rủi ro, dùng test basis có hiệu lực, dữ liệu phù hợp, expected result độc lập, observation point đáng tin và assertion đủ nhạy. Manual/exploratory testing giúp khám phá điều chưa biết; automation phù hợp với kiểm tra ổn định, lặp lại và có thể đánh giá tự động. Trước khi tự động hóa, hãy review mục tiêu, oracle, dữ liệu, phạm vi, tính xác định và chi phí bảo trì. Sau khi tự động hóa, đánh giá detection power, reliability và risk coverage thay vì chỉ nhìn số lượng script hoặc màu xanh pipeline. **Tự động hóa làm tăng tốc độ thực thi; test design mới quyết định bằng chứng đó có đáng tin hay không.**
