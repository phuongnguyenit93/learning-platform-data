# Kiểm tra bộ test sau thay đổi vẫn bảo vệ hành vi cần thiết

## Mục tiêu học tập

Sau bài học, bạn có thể xác định hành vi nào bị ảnh hưởng bởi một thay đổi; chọn và điều chỉnh bộ test dựa trên tác động và rủi ro; phân biệt kỳ vọng cần thay đổi với hành vi phải được giữ nguyên; kiểm tra test vẫn chạy, vẫn quan sát đúng kết quả và vẫn phát hiện được lỗi; sử dụng coverage, mutation testing và kiểm tra hồi quy có mục tiêu để đánh giá sức bảo vệ; và bàn giao bằng chứng cho thấy thay đổi không làm mất các bảo đảm quan trọng của sản phẩm.

## 1. Vì sao phải kiểm tra lại bộ test sau mỗi thay đổi?

Một thay đổi mã nguồn có thể làm sản phẩm đúng hơn, nhưng cũng có thể vô tình làm suy yếu bộ test. Điều này xảy ra khi:
- Test cũ bị xóa hoặc bỏ qua để build chuyển sang xanh.
- Assertion bị nới lỏng, chẳng hạn so sánh giá trị cụ thể thành kiểm tra khác null.
- Fixture thay đổi khiến test không còn đi qua nhánh nghiệp vụ cần bảo vệ.
- Tên method hoặc cấu trúc code thay đổi làm test không còn được chạy.
- Quy tắc nghiệp vụ thay đổi nhưng test vẫn giữ expected cũ.
- Test chỉ kiểm tra response mà bỏ qua trạng thái dữ liệu hoặc tác dụng phụ.
- Bộ test chỉ chạy một phần nhỏ, bỏ sót vùng bị ảnh hưởng.
- Một dependency hoặc schema mới làm test pass trong môi trường giả nhưng lỗi khi tích hợp.

Vì vậy, sau thay đổi cần trả lời hai câu hỏi riêng:

1. **Sản phẩm có thực hiện đúng hành vi mới được yêu cầu không?**
2. **Bộ test vẫn phát hiện được khi hành vi mới hoặc hành vi cũ quan trọng bị sai không?**

Một test pass chỉ cho biết kết quả quan sát khớp với assertion hiện tại. Nó chưa chứng minh assertion còn đúng, test vẫn đi qua đường xử lý cần thiết hoặc suite vẫn bảo vệ các quy tắc quan trọng.

Mục tiêu là giữ được bằng chứng kiểm thử cho hành vi được thay đổi và hành vi liên quan cần tiếp tục đúng.

## 2. Xác định hành vi cần được bảo vệ trước khi xem test

Không bắt đầu bằng cách chạy toàn bộ test rồi chỉ sửa những test đỏ. Trước hết, hãy xác định hợp đồng hành vi của phần thay đổi.

Nguồn để xác định hợp đồng có thể gồm:
- Requirement và acceptance criteria đã được phê duyệt.
- Quy tắc nghiệp vụ và bảng quyết định.
- API contract hoặc event contract.
- Invariant dữ liệu.
- Quy tắc phân quyền và bảo mật.
- Hành vi tương thích cần giữ cho consumer hiện có.
- Defect đã sửa và điều kiện tái hiện.
- Cam kết về hiệu năng, độ tin cậy hoặc khả năng phục hồi.

Với mỗi hành vi, ghi rõ:
- Điều kiện đầu vào và trạng thái ban đầu.
- Hành động được thực hiện.
- Kết quả phải xảy ra.
- Kết quả bị cấm.
- Ranh giới và ngoại lệ.
- Thành phần hoặc người dùng phụ thuộc vào hành vi đó.
- Test hiện tại đang cung cấp bằng chứng nào.

Ví dụ, một quy tắc coupon có thể gồm:
- Chỉ khách hàng mua lần đầu được dùng coupon.
- Coupon phải đang hoạt động và chưa hết hạn.
- Subtotal phải đạt mức tối thiểu.
- Mức giảm là 10% trên phần giá trị đủ điều kiện.
- Áp dụng coupon chỉ cập nhật bản xem trước, chưa tạo đơn.
- Coupon không hợp lệ không làm thay đổi tổng tiền.

Nếu thay đổi ngưỡng subtotal, các quy tắc còn lại vẫn cần được bảo vệ. Một test suite tốt phải cho thấy cả ngưỡng mới và những điều kiện không bị thay đổi.

## 3. Phân loại thay đổi để xác định phạm vi kiểm tra

Các loại thay đổi khác nhau tạo ra rủi ro khác nhau. Phân loại giúp tìm đúng test và chọn mức kiểm tra phù hợp.

| Loại thay đổi | Rủi ro chính | Bằng chứng cần kiểm tra |
|---|---|---|
| Sửa lỗi | Lỗi cũ tái xuất hiện hoặc sửa gây lỗi lân cận | Regression test tái hiện lỗi và test hành vi liên quan |
| Thay đổi quy tắc nghiệp vụ | Expected cũ hoặc mới bị áp dụng sai | Boundary, decision table, negative và positive cases |
| Refactor | Hành vi vô tình thay đổi dù mục tiêu là giữ nguyên | Test contract và invariant trước/sau |
| Đổi API hoặc schema | Consumer cũ không tương thích | Request/response contract và compatibility tests |
| Đổi database hoặc migration | Mất dữ liệu, sai kiểu hoặc sai quan hệ | Migration, persistence và rollback tests |
| Đổi dependency | Hành vi, lỗi hoặc timeout khác trước | Contract/integration tests và lỗi phụ thuộc |
| Tối ưu hiệu năng | Kết quả sai do cache, concurrency hoặc batching | Functional invariants, concurrency và performance tests |
| Đổi cấu hình hoặc feature flag | Nhánh cũ/mới không được kiểm tra | Test từng cấu hình và trạng thái chuyển đổi |
| Đổi pipeline hoặc test framework | Test không còn được phát hiện hoặc thực thi | Test discovery, tag, report và CI configuration |

Không nên áp dụng cùng một bộ test máy móc cho mọi thay đổi. Tuy nhiên, mọi thay đổi cần có lý do rõ ràng cho phạm vi test được chọn.

## 4. Phân tích tác động: từ phần code thay đổi tới hành vi cần kiểm tra

Phân tích tác động (impact analysis) tìm các hành vi, thành phần và test có thể bị ảnh hưởng bởi thay đổi.

Có thể kết hợp nhiều nguồn:

### 4.1. Diff mã nguồn

Đọc diff để xác định:
- File, class, function hoặc module thay đổi.
- Điều kiện, nhánh và giá trị được sửa.
- Interface công khai thay đổi hay không.
- Validation, mapping hoặc serialization có bị tác động.
- Có thay đổi xử lý lỗi, transaction hoặc concurrency không.

Không chỉ đọc dòng code được sửa. Cần xem caller và các thành phần phụ thuộc trực tiếp để hiểu đường đi của dữ liệu.

### 4.2. Call graph và dependency graph

Tìm:
- Ai gọi thành phần vừa thay đổi.
- Thành phần đó gọi những service hoặc repository nào.
- Các API, event hoặc job nào sử dụng kết quả.
- Các module nào chia sẻ schema hoặc model.
- Những test nào phụ thuộc vào interface đó.

Một helper dùng chung có thể ảnh hưởng nhiều nơi dù chỉ một file bị sửa.

### 4.3. Coverage data

Coverage từ lần chạy trước có thể chỉ ra test nào đã đi qua dòng hoặc nhánh thay đổi. Dùng nó để tìm test liên quan, nhưng không xem coverage là bằng chứng duy nhất:
- Test có thể chạy qua dòng code mà không assert kết quả.
- Coverage cũ có thể không phản ánh cấu hình hoặc dữ liệu hiện tại.
- Nhánh chưa được thực thi có thể chưa có test.
- Coverage không thể hiện đầy đủ tác động qua message, database hoặc dịch vụ ngoài.

### 4.4. Lịch sử lỗi và test

Tìm:
- Test từng phát hiện lỗi tương tự.
- Test hay flaky hoặc bị skip.
- Regression test được thêm cho defect cũ.
- Những thay đổi trước đây làm hỏng cùng vùng.
- Các test chỉ chạy theo lịch hoặc trong pipeline riêng.

Lịch sử giúp đánh giá rủi ro, nhưng không thay thế việc đọc yêu cầu và diff hiện tại.

### 4.5. Data flow và contract

Nếu thay đổi ảnh hưởng dữ liệu, theo dấu:
- Nơi tạo dữ liệu.
- Nơi validate và chuyển đổi.
- Nơi lưu.
- Nơi đọc lại.
- Nơi phát event hoặc trả response.
- Consumer sử dụng dữ liệu đó.

Đổi một field từ optional thành required có thể ảnh hưởng client, migration, fixture, event consumer và dữ liệu cũ. Test chỉ ở class chứa field đó không đủ.

## 5. Lập ma trận truy vết thay đổi – hành vi – test

Sau impact analysis, tạo ma trận ngắn để tránh bỏ sót.

| Phần thay đổi | Hành vi cần bảo vệ | Test hiện có | Bằng chứng còn thiếu |
|---|---|---|---|
| Ngưỡng coupon | Chấp nhận tại ngưỡng mới | Test happy path | Thiếu điểm ngay dưới và đúng ngưỡng |
| Điều kiện khách hàng | Chỉ người mua lần đầu được áp dụng | Test khách hàng mới | Thiếu khách hàng đã mua |
| Tính discount | Giảm đúng 10% | Test tổng tiền | Thiếu assertion discount amount |
| Trạng thái đơn | Preview không tạo đơn | Test API response | Thiếu kiểm tra persistence |
| Coupon hết hạn | Từ chối và không đổi tổng | Test expired coupon | Thiếu assertion không có side effect |

Ma trận có thể được quản lý trong test plan, issue hoặc pull request. Với thay đổi nhỏ, một danh sách kiểm tra cũng đủ. Điều quan trọng là từng rủi ro có test hoặc lý do chấp nhận rủi ro.

### 5.1. Phân biệt test hiện có với bằng chứng hiện có

Một test có tên “applies coupon” không tự động chứng minh mọi quy tắc coupon được bảo vệ. Hãy đọc:
- Input thực tế.
- Fixture và trạng thái ban đầu.
- Hành động được gọi.
- Expected result.
- Assertion và nguồn expected.
- Tác động phụ được kiểm tra.
- Test có thật sự chạy trong pipeline không.

Tên test và số lượng test không thay thế việc đánh giá assertion.

## 6. Chọn phạm vi test sau thay đổi

Một chiến lược thực tế có ba mức:

1. **Targeted tests:** test trực tiếp cho logic hoặc interface vừa thay đổi.
2. **Impacted regression tests:** test các hành vi phụ thuộc hoặc liền kề được tìm thấy qua impact analysis.
3. **Broader regression:** bộ test rộng hơn để phát hiện tương tác hoặc tác động không dự đoán được.

Ví dụ, thay đổi công thức tính coupon:
- Targeted: unit tests cho công thức và các điểm biên.
- Impacted regression: API checkout, tổng đơn, thuế hoặc promotion stacking nếu dùng chung giá trị.
- Broader regression: smoke checkout và các luồng đặt hàng quan trọng.

### 6.1. Khi nào chỉ chạy test mục tiêu là chưa đủ?

Mở rộng phạm vi khi:
- Thành phần được dùng chung nhiều nơi.
- Có thay đổi database, API hoặc event schema.
- Có transaction, concurrency hoặc async processing.
- Thay đổi quyền truy cập hoặc dữ liệu nhạy cảm.
- Lịch sử cho thấy vùng này thường gây regression.
- Test mục tiêu dùng nhiều mock và chưa xác minh tích hợp thật.
- Không có coverage hoặc dependency information đáng tin cậy.

### 6.2. Khi nào có thể chọn test theo tác động?

Có thể ưu tiên test liên quan khi:
- Thay đổi cô lập và interface ổn định.
- Dependency graph và coverage đủ tin cậy.
- Test mục tiêu có assertion mạnh.
- Những hành vi ngoài vùng tác động không chia sẻ dữ liệu hoặc logic thay đổi.
- Pipeline vẫn chạy smoke hoặc các kiểm tra nền tảng bắt buộc.

Ghi rõ cách chọn test và phần chưa chạy để reviewer hiểu phạm vi bằng chứng.

## 7. Phân biệt hành vi thay đổi với hành vi phải giữ nguyên

Đây là điểm dễ làm bộ test yếu đi. Khi requirement thay đổi, một số expected phải được cập nhật. Nhưng không được thay đổi mọi expected liên quan chỉ để test pass.

Hãy chia test thành ba nhóm:

- **Changed behavior:** kết quả được phép thay đổi theo requirement mới. Cần cập nhật expected và bổ sung trường hợp mới.
- **Preserved behavior:** hành vi không nằm trong phạm vi thay đổi và phải tiếp tục đúng. Giữ expected cũ.
- **Adjacent behavior:** hành vi có thể bị ảnh hưởng gián tiếp. Cần test bổ sung hoặc kiểm tra kỹ hơn.

Ví dụ, ngưỡng coupon tăng từ 500000 lên 600000 VND:
- Changed: đơn hàng 550000 trước đây được chấp nhận, nay phải bị từ chối.
- Preserved: coupon vẫn giảm 10% khi đủ điều kiện.
- Preserved: khách hàng đã mua trước đó vẫn không được dùng coupon.
- Preserved: coupon hết hạn vẫn bị từ chối.
- Adjacent: tổng tiền, tax calculation và preview state vẫn nhất quán.

Không sửa expected của test khách hàng đã mua hoặc coupon hết hạn nếu requirement không thay đổi các quy tắc đó.

### 7.1. Khi nào nên xóa hoặc thay test?

Chỉ xóa test khi hành vi được kiểm tra đã bị loại bỏ hoặc test trở nên dư thừa có bằng chứng. Trước khi xóa:
- Xác định requirement cũ còn hiệu lực không.
- Tìm test khác có assertion tương đương hoặc mạnh hơn.
- Kiểm tra test có bao phủ nhánh hoặc side effect riêng không.
- Thay thế bằng test cho hành vi mới nếu cần.
- Ghi lý do loại bỏ.

Test đỏ không phải lý do đủ để xóa. Nó có thể đang phát hiện regression thật.

## 8. Cập nhật test mà không làm suy yếu assertion

Khi code thay đổi, test đôi khi cần thay đổi cấu trúc. Giữ nguyên sức bảo vệ là yêu cầu quan trọng.

Ví dụ assertion yếu:

~~~python
assert result is not None
~~~

Nếu test trước đây kiểm tra chính xác discount amount và total payable, thay bằng kiểm tra khác null sẽ làm mất bằng chứng nghiệp vụ.

Các cách làm yếu thường gặp:
- Đổi equality thành kiểm tra giá trị tồn tại.
- Tăng tolerance quá rộng.
- Bỏ assertion cho một trường vì response thay đổi.
- Thêm điều kiện skip cho trường hợp đang thất bại.
- Mock kết quả cần kiểm tra.
- Dùng snapshot tự cập nhật mà không review.
- Bắt exception rồi bỏ qua.
- Thay expected cụ thể bằng expected lấy từ actual.

### 8.1. Giữ assertion theo hợp đồng

Assertion nên kiểm tra giá trị hoặc quan hệ mà requirement cam kết. Ví dụ:
- Discount amount bằng 60000.
- Total payable bằng 540000.
- Trạng thái order vẫn là DRAFT.
- Không có order được tạo.
- Event OrderSubmitted không được phát.

Nếu output có thêm field mới nhưng hành vi cũ không đổi, hãy mở rộng assertion để xác minh field cần thiết mà không bỏ kiểm tra các trường cũ.

### 8.2. Expected result cần nguồn độc lập

Khi thay đổi công thức, không tạo expected bằng cách gọi cùng hàm production. Dùng:
- Requirement đã phê duyệt.
- Test vector được xác nhận.
- Tính toán độc lập cho ví dụ nhỏ.
- Reference model đã review.
- Invariant hoặc quan hệ được định nghĩa rõ.

Không sao chép thuật toán implementation vào test rồi so sánh hai kết quả có cùng khả năng sai.

## 9. Ví dụ xuyên suốt: thay đổi ngưỡng coupon tối thiểu

Giả sử requirement cũ:
- Coupon MIN500 giảm 10%.
- Subtotal phải từ 500000 VND trở lên.
- Chỉ khách hàng mua lần đầu được sử dụng.
- Coupon phải active và chưa hết hạn.
- Áp dụng coupon không tạo đơn hàng.

Requirement mới thay ngưỡng tối thiểu thành 600000 VND. Các quy tắc còn lại không đổi.

### 9.1. Xác định bộ test trước thay đổi

| Test ID | Subtotal | Khách hàng | Coupon | Expected cũ |
|---|---:|---|---|---|
| CP-01 | 499999 | Mua lần đầu | Active | Từ chối |
| CP-02 | 500000 | Mua lần đầu | Active | Chấp nhận |
| CP-03 | 500001 | Mua lần đầu | Active | Chấp nhận |
| CP-04 | 600000 | Mua lần đầu | Active | Chấp nhận |
| CP-05 | 700000 | Đã mua trước | Active | Từ chối |
| CP-06 | 700000 | Mua lần đầu | Expired | Từ chối |

Bộ test cũ có thể xác minh ngưỡng cũ, nhưng chưa chắc phân biệt đúng ngưỡng mới nếu không có test quanh 600000.

### 9.2. Cập nhật ma trận theo requirement mới

| Test ID | Subtotal | Điều kiện khác | Expected mới | Nhóm |
|---|---:|---|---|---|
| CP-01 | 499999 | Đủ điều kiện khác | Từ chối | Preserved |
| CP-02 | 500000 | Đủ điều kiện khác | Từ chối | Changed |
| CP-03 | 500001 | Đủ điều kiện khác | Từ chối | Changed |
| CP-04 | 599999 | Đủ điều kiện khác | Từ chối | Boundary |
| CP-05 | 600000 | Đủ điều kiện khác | Chấp nhận | Boundary |
| CP-06 | 600001 | Đủ điều kiện khác | Chấp nhận | Boundary |
| CP-07 | 700000 | Khách đã mua | Từ chối | Preserved |
| CP-08 | 700000 | Coupon hết hạn | Từ chối | Preserved |

Các test quanh ngưỡng mới chứng minh điều kiện subtotal lớn hơn hoặc bằng 600000. Các test cũ liên quan được cập nhật expected có lý do. Các điều kiện khách hàng và trạng thái coupon vẫn giữ expected cũ.

### 9.3. Viết test tham số hóa

~~~python
from decimal import Decimal
import pytest

@pytest.mark.parametrize(
    "subtotal, expected_accepted, expected_discount",
    [
        (Decimal("499999"), False, Decimal("0")),
        (Decimal("500000"), False, Decimal("0")),
        (Decimal("500001"), False, Decimal("0")),
        (Decimal("599999"), False, Decimal("0")),
        (Decimal("600000"), True, Decimal("60000")),
        (Decimal("600001"), True, Decimal("60000.10")),
    ],
)
def test_min600_coupon_threshold(
    first_time_customer,
    active_min600_coupon,
    subtotal,
    expected_accepted,
    expected_discount,
):
    cart = make_eligible_cart(subtotal=subtotal)

    result = checkout.apply_coupon(
        first_time_customer,
        cart,
        active_min600_coupon,
    )

    assert result.accepted is expected_accepted
    assert result.discount_amount == expected_discount
~~~

Ví dụ giả định giảm 10% trên toàn bộ subtotal và không có quy tắc làm tròn hoặc giới hạn giảm khác. Trong hệ thống thực tế, expected phải tuân theo chính sách làm tròn và giới hạn coupon đã được xác nhận.

Test nên có thêm assertion cho total payable, trạng thái coupon và việc không tạo order nếu đó là hợp đồng của hành động preview.

### 9.4. Kiểm tra điều kiện không thay đổi

~~~python
def test_min600_coupon_still_rejects_existing_customer(
    existing_customer,
    active_min600_coupon,
):
    cart = make_eligible_cart(subtotal=Decimal("700000"))

    result = checkout.apply_coupon(
        existing_customer,
        cart,
        active_min600_coupon,
    )

    assert result.accepted is False
    assert result.rejection_reason == "first_order_only"
    assert result.discount_amount == Decimal("0")
    assert order_repository.count_for_cart(cart.id) == 0
~~~

Test này bảo vệ một quy tắc không nằm trong thay đổi. Nó giúp phát hiện trường hợp code mới chỉ kiểm tra subtotal mà bỏ điều kiện khách hàng.

## 10. Kiểm tra test vẫn thực sự chạy

Một test tồn tại trong repository chưa chắc được thực thi. Sau thay đổi, kiểm tra discovery và cấu hình chạy.

Xem xét:
- Test file có còn đúng naming convention không.
- Test class hoặc method có bị đổi annotation/tag không.
- Test có bị disable, skip hoặc exclude không.
- Package hoặc test source set có được cấu hình trong build không.
- Pipeline có lọc tag làm bỏ qua test không.
- Test mới có được đưa vào suite phù hợp không.
- Test report có ghi nhận test đã chạy hay chỉ được compile.

Phân biệt các trạng thái:
- **Passed:** test đã chạy và assertion pass.
- **Failed:** test đã chạy và assertion hoặc setup thất bại.
- **Skipped/Disabled:** test không chạy theo cấu hình hoặc điều kiện.
- **Not discovered:** framework không tìm thấy test.
- **Aborted/Incomplete:** test không hoàn tất do timeout, crash hoặc hạ tầng.

Không báo cáo suite xanh nếu các test quan trọng bị skip hoặc không được discovery.

## 11. Dùng coverage để tìm khoảng trống, không để thay expected

Coverage giúp biết code nào được thực thi. Các loại phổ biến:
- Line coverage.
- Statement coverage.
- Branch coverage.
- Condition coverage.
- Function/method coverage.
- Path coverage ở phạm vi có thể phân tích.

Sau thay đổi, xem coverage của vùng mới và các nhánh liên quan. Nếu một nhánh mới chưa có test, cần đánh giá rủi ro và bổ sung test phù hợp.

Nhưng coverage cao không tự chứng minh test có chất lượng:
- Test có thể chạy qua nhánh nhưng không assert kết quả.
- Assertion có thể chỉ kiểm tra response khác null.
- Test có thể mock chính phần logic cần kiểm tra.
- Test có thể dùng fixture khiến điều kiện quan trọng không xảy ra.
- Coverage không chứng minh không có side effect sai.

Hãy dùng coverage như bản đồ để đặt câu hỏi: “Nhánh này được thực thi bởi test nào, và test đó xác minh điều gì?”

### 11.1. So sánh coverage trước và sau

Khi có baseline đáng tin cậy, so sánh:
- Dòng hoặc nhánh mới có được thực thi không.
- Vùng cũ có bị mất coverage không.
- Test bị xóa có làm giảm bảo vệ ở vùng quan trọng không.
- Thay đổi cấu hình có làm test suite chạy ít hơn không.

Không đặt mục tiêu tăng phần trăm bằng cách thêm test rỗng hoặc loại bỏ code khỏi phạm vi đo. Ưu tiên coverage của hành vi có rủi ro.

## 12. Mutation testing để kiểm tra sức phát hiện

Mutation testing tạo ra các biến thể nhỏ nhưng sai của implementation, rồi kiểm tra test có phát hiện được không.

Ví dụ với điều kiện ngưỡng mới:

~~~python
if subtotal >= Decimal("600000"):
    apply_discount()
~~~

Các mutant có thể gồm:
- Đổi >= thành >.
- Đổi ngưỡng 600000 thành 500000.
- Bỏ điều kiện khách hàng mua lần đầu.
- Đặt discount rate về 0.
- Bỏ kiểm tra coupon hết hạn.

Một bộ test tốt cần thất bại khi mutant làm sai một quy tắc quan trọng.

### 12.1. Kết quả mutation

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Killed | Có test phát hiện mutant | Xem test nào thất bại và assertion nào bắt lỗi |
| Survived | Mutant vẫn pass | Tìm thiếu input, nhánh hoặc assertion |
| Equivalent | Mutant không làm thay đổi hành vi quan sát được | Review và loại khỏi mẫu số nếu được xác nhận |
| Not reached | Test không thực thi tới đoạn mutant | Kiểm tra fixture, setup và đường chạy |
| Invalid/Inconclusive | Mutant không chạy được hoặc kết quả không rõ | Sửa môi trường hoặc phân loại lại |

Mutation score là một tín hiệu về sức phát hiện trong phạm vi mutant được tạo. Không nên tối ưu score bằng cách thêm assertion kiểm tra chi tiết nội bộ hoặc thay expected bằng giá trị không có căn cứ.

### 12.2. Tập trung mutant theo thay đổi

Không cần chạy mutation testing trên toàn repository cho mọi commit. Có thể ưu tiên:
- Điều kiện vừa thay đổi.
- Nhánh mới.
- Quy tắc có rủi ro cao.
- Test regression vừa thêm.
- Assertion vừa sửa.

Nếu mutant đổi ngưỡng từ 600000 về 500000 vẫn sống sót, có thể thiếu test ở vùng 500001–599999. Nếu mutant bỏ kiểm tra khách hàng vẫn sống sót, cần test khách hàng đã mua với subtotal đủ cao.

## 13. Kiểm tra test độc lập và khả năng tái lập

Thay đổi có thể làm lộ phụ thuộc ẩn giữa các test:
- Test dùng chung database record.
- Test phụ thuộc thứ tự chạy.
- Test chia sẻ static mutable state.
- Test dùng clock hoặc random không cố định.
- Test phụ thuộc dịch vụ ngoài không ổn định.
- Test cleanup dữ liệu của test khác.

Sau thay đổi quan trọng:
- Chạy test liên quan độc lập.
- Chạy lại theo thứ tự khác nếu nghi ngờ phụ thuộc.
- Chạy song song nếu pipeline hỗ trợ và suite được thiết kế cho concurrency.
- Dùng dữ liệu có namespace riêng.
- Cố định clock, seed hoặc dependency khi cần.
- Xác minh cleanup sau cả pass và fail.

Một test chỉ pass khi chạy sau một test setup khác không phải bằng chứng độc lập đáng tin cậy.

## 14. Kiểm tra migration, API và compatibility

Khi thay đổi ảnh hưởng schema hoặc interface, bộ test cần kiểm tra cả dữ liệu cũ và consumer hiện có.

### 14.1. Database migration

Kiểm tra:
- Migration áp dụng trên schema cũ.
- Dữ liệu hiện có được giữ hoặc chuyển đổi đúng.
- Default và nullability đúng.
- Index, constraint và foreign key phù hợp.
- Rollback hoặc recovery theo chính sách.
- Code cũ và mới tương thích trong giai đoạn deploy nếu hệ thống triển khai nhiều bước.

Không chỉ test migration trên database rỗng. Dữ liệu đại diện và dữ liệu biên thường mới bộc lộ lỗi chuyển đổi.

### 14.2. API contract

Kiểm tra:
- Request cũ có còn được hỗ trợ nếu cam kết tương thích.
- Response field và error code không đổi ngoài phạm vi.
- Consumer cũ xử lý được giá trị mới.
- Required/optional và nullability đúng.
- Ngữ nghĩa của field không bị đổi âm thầm.

Schema pass không chứng minh semantics vẫn tương thích. Hãy kiểm tra giá trị và hành vi mà consumer phụ thuộc.

### 14.3. Event và message

Nếu event schema hoặc producer thay đổi:
- Kiểm tra consumer cũ.
- Kiểm tra event version.
- Kiểm tra replay message cũ.
- Kiểm tra idempotency và thứ tự nếu liên quan.
- Xác minh không phát event thành công khi transaction thất bại.

## 15. Đánh giá test flaky và test lỗi do môi trường

Một test fail sau thay đổi có thể là regression, nhưng cũng có thể là flaky hoặc môi trường. Cần phân loại bằng chứng thay vì tự động retry đến khi xanh.

Phân biệt:
- **Product regression:** kết quả sai lặp lại với điều kiện ổn định.
- **Test defect:** expected, fixture hoặc assertion sai.
- **Flaky test:** kết quả không ổn định giữa các lần chạy tương đương.
- **Environment failure:** database, browser, network hoặc dependency test không sẵn sàng.
- **Test discovery/configuration failure:** test không chạy hoặc chạy sai suite.

Khi gặp flaky:
1. Lưu log, seed, request và thời điểm.
2. Chạy lại có kiểm soát để xác định tính tái lập.
3. Tìm race, timeout, shared state hoặc dữ liệu phụ thuộc.
4. Không xóa assertion để làm test xanh.
5. Tách việc sửa flaky khỏi việc thay đổi expected nghiệp vụ nếu hai vấn đề độc lập.

Nếu phải quarantine test, ghi owner, lý do, rủi ro và thời hạn xử lý. Quarantine không được biến thành nơi chứa test quan trọng bị bỏ quên.

## 16. Review thay đổi của test như review code sản phẩm

Diff của test cần được review kỹ như diff production.

Hãy hỏi:
- Test mới có tái hiện đúng requirement hoặc defect không?
- Expected có nguồn độc lập không?
- Test có thật sự đi qua code vừa thay đổi không?
- Assertion có đủ cụ thể không?
- Test có kiểm tra side effect bị cấm không?
- Test cũ nào bị xóa, skip hoặc đổi tag?
- Fixture có làm mất điều kiện cần kiểm tra không?
- Có mock quá sâu hoặc mock chính logic cần test không?
- Test có độc lập và chạy ổn định không?
- Có kiểm tra compatibility và failure path phù hợp không?

### 16.1. Review thay đổi expected

Mỗi thay đổi expected cần giải thích:
- Requirement nào thay đổi.
- Giá trị cũ và mới.
- Tình huống nào bị ảnh hưởng.
- Những expected nào giữ nguyên.
- Vì sao kết quả mới đúng.

Không chấp nhận thay hàng loạt snapshot hoặc expected chỉ với lý do “test đang fail sau refactor”.

### 16.2. Review test bị xóa

Với test bị xóa hoặc bỏ qua:
- Xác định quy tắc mà test bảo vệ.
- Tìm test thay thế.
- Kiểm tra coverage và mutation evidence.
- Ghi lý do loại bỏ.
- Xác minh không mất kiểm tra security, compatibility hoặc side effect.

## 17. Quy trình thực hành sau một thay đổi

Một quy trình có thể lặp lại:

1. **Đọc yêu cầu:** xác định hành vi mới và hành vi phải giữ.
2. **Đọc diff:** tìm thành phần, nhánh, data flow và interface thay đổi.
3. **Phân tích tác động:** tìm caller, consumer, test liên quan và lịch sử defect.
4. **Lập ma trận:** nối thay đổi với hành vi, test hiện có và khoảng trống.
5. **Chọn test:** targeted, impacted regression và broader regression theo rủi ro.
6. **Cập nhật test:** chỉ đổi expected có căn cứ; bổ sung boundary và negative cases.
7. **Review assertion:** xác nhận fixture, expected và oracle độc lập.
8. **Kiểm tra discovery:** bảo đảm test thực sự được framework và CI chạy.
9. **Chạy test:** bắt đầu từ test mục tiêu rồi mở rộng phạm vi đã chọn.
10. **Đánh giá coverage:** tìm nhánh mới hoặc cũ chưa được kiểm tra.
11. **Đánh giá mutation:** kiểm tra test phát hiện các thay đổi sai quan trọng khi phù hợp.
12. **Kiểm tra ổn định:** xác minh test độc lập, cleanup và môi trường.
13. **Bàn giao bằng chứng:** ghi kết quả, phạm vi chưa chạy và rủi ro còn lại.

## 18. Mẫu báo cáo bằng chứng sau thay đổi

Một báo cáo ngắn có thể gồm:

| Trường | Nội dung |
|---|---|
| Change ID | Mã pull request hoặc issue |
| Requirement | Quy tắc được thay đổi |
| Preserved behavior | Hành vi cần giữ nguyên |
| Impacted components | Module, API, database hoặc consumer liên quan |
| Tests added/updated | Test mới và test đã điều chỉnh |
| Tests removed/skipped | Lý do và test thay thế |
| Targeted results | Kết quả test trực tiếp |
| Regression results | Phạm vi và kết quả regression |
| Coverage evidence | Nhánh hoặc vùng thay đổi được thực thi |
| Mutation evidence | Mutant quan trọng đã bị kill hoặc còn sống |
| Known gaps | Phạm vi chưa kiểm tra |
| Residual risk | Rủi ro còn lại và người chịu trách nhiệm |

Báo cáo cần phân biệt test đã chạy với test chỉ được chọn. Nếu một test bị skip do dependency không sẵn sàng, không ghi nó như PASS.

## 19. Những sai lầm thường gặp

- **Chỉ chạy test đỏ:** có thể bỏ sót test khác liên quan. Dùng impact analysis để mở rộng phạm vi.
- **Chỉ chạy toàn bộ suite mà không đọc diff:** test pass không chứng minh đúng hành vi mới. Xác định contract và expected trước.
- **Sửa mọi expected để build xanh:** có thể chấp nhận regression. Chỉ cập nhật expected được requirement cho phép.
- **Xóa regression test cũ:** làm lỗi cũ có thể quay lại. Giữ test hoặc thay bằng bằng chứng mạnh hơn.
- **Nới lỏng assertion:** suite pass nhưng sức bảo vệ giảm. Giữ kiểm tra giá trị, trạng thái và side effect.
- **Dùng coverage làm tiêu chí duy nhất:** code được chạy không có nghĩa kết quả được xác minh. Đọc assertion và dùng mutation khi phù hợp.
- **Không kiểm tra test discovery:** test tồn tại nhưng CI không chạy. Kiểm tra tag, source set và report.
- **Bỏ qua hành vi liền kề:** refactor helper có thể làm hỏng nhiều caller. Theo dấu dependency và data flow.
- **Không kiểm tra dữ liệu cũ:** migration hoặc schema change có thể chỉ lỗi với record hiện hữu. Dùng fixture đại diện.
- **Mock chính phần vừa thay đổi:** test không kiểm tra implementation thật. Giữ mock ở ranh giới phù hợp.
- **Coi timeout là thất bại chắc chắn:** kết quả bên ngoài có thể chưa rõ. Reconcile trước khi retry hoặc đổi expected.
- **Retry test flaky đến khi pass:** che giấu lỗi đồng thời hoặc môi trường. Phân loại nguyên nhân và lưu bằng chứng.
- **Quarantine không có hạn xử lý:** test quan trọng có thể bị bỏ quên. Ghi owner và deadline.
- **Không báo cáo test chưa chạy:** reviewer đánh giá sai mức độ bảo vệ. Nêu rõ khoảng trống.

## 20. Checklist xác nhận bộ test vẫn bảo vệ hành vi

### Hợp đồng và tác động
- Requirement mới và hành vi phải giữ đã được phân biệt.
- Diff và dependency liên quan đã được xem xét.
- Hành vi âm, boundary và invariant quan trọng đã được xác định.
- Có ma trận thay đổi – hành vi – test hoặc ghi chú tương đương.

### Chất lượng test
- Test mục tiêu đi qua đường xử lý cần kiểm tra.
- Expected có nguồn độc lập.
- Assertion đủ cụ thể và không bị nới lỏng.
- Fixture không thực hiện thay hành vi đang kiểm tra.
- Side effect và trạng thái sau hành động được kiểm tra khi cần.
- Test cũ bị xóa/skip có lý do và bằng chứng thay thế.

### Thực thi và bằng chứng
- Test discovery và cấu hình CI được xác minh.
- Test mục tiêu đã chạy.
- Regression được mở rộng theo tác động và rủi ro.
- Coverage được dùng để tìm khoảng trống, không thay assertion.
- Mutation được xem xét cho logic quan trọng khi phù hợp.
- Test độc lập và có thể tái lập.
- Flaky và environment failure được phân loại.
- Báo cáo nêu test đã chạy, test chưa chạy và rủi ro còn lại.

## 21. Nguyên tắc thực hành

Sau mỗi thay đổi, hãy xác định điều gì được phép thay đổi và điều gì phải tiếp tục đúng. Dùng diff, dependency, data flow, coverage và lịch sử lỗi để tìm vùng chịu ảnh hưởng. Chọn test trực tiếp, test hồi quy liên quan và phạm vi rộng hơn theo rủi ro.

Khi cập nhật suite, giữ expected gắn với requirement đã xác nhận, bảo vệ các hành vi không thay đổi và không nới lỏng assertion chỉ để làm build xanh. Kiểm tra test thực sự được discovery và chạy; đọc assertion thay vì chỉ nhìn số lượng hoặc coverage; dùng mutation testing để tìm khoảng trống khi phù hợp.

Bộ test sau thay đổi vẫn có giá trị khi nó chứng minh được hành vi mới đúng, hành vi cũ quan trọng vẫn đúng, và những sai lệch có ý nghĩa sẽ khiến test thất bại.
