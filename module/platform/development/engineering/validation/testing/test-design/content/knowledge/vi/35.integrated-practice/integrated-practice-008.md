# Cải thiện oracle dựa trên mutant sống sót

Mutation testing tạo các biến thể nhỏ của chương trình bằng cách thay đổi một toán tử, điều kiện, biểu thức hoặc câu lệnh. Mỗi biến thể được gọi là **mutant**. Bộ test được chạy trên từng mutant để xem test có phát hiện được thay đổi hành vi hay không. Nếu test làm mutant thất bại, mutant bị **kill**. Nếu toàn bộ test vẫn pass, mutant **sống sót** (survived mutant).

Một mutant sống sót là tín hiệu cho thấy cần điều tra chất lượng kiểm thử. Có thể bộ test chưa chạy tới đoạn code bị thay đổi, dữ liệu chưa kích hoạt khác biệt, khác biệt không truyền tới kết quả bên ngoài, hoặc oracle chưa kiểm tra thuộc tính bị thay đổi. Cũng có thể mutant tương đương về mặt hành vi trong miền đầu vào hợp lệ. Vì vậy, không nên lập tức thêm assertion hoặc sửa expected result chỉ để tăng mutation score.

**Oracle** là cơ chế quyết định kết quả thực tế có đáp ứng kết quả mong đợi hay không. Oracle có thể kiểm tra giá trị trả về, trạng thái dữ liệu, invariant, event, side effect, contract hoặc quan hệ giữa nhiều lần thực thi. Cải thiện oracle dựa trên mutant sống sót là quá trình tìm ra khác biệt mà mutant tạo ra, xác định requirement hoặc invariant bị ảnh hưởng, rồi bổ sung đầu vào và bằng chứng đủ mạnh để phân biệt hành vi đúng với hành vi sai.

Trong module **VALIDATION_TESTING_TEST_DESIGN**, test case phải có đầu vào, expected result và khả năng truy vết. Bài thực hành này kết hợp phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử theo rủi ro để biến một mutant sống sót thành một test có mục tiêu rõ ràng.

## 1. Mutation testing và mutant sống sót

Mutation testing đánh giá khả năng phát hiện lỗi của bộ test bằng cách cố ý tạo ra các thay đổi nhỏ trong chương trình. Các thay đổi mô phỏng những lỗi lập trình thường gặp, chẳng hạn:

- Đổi phép so sánh lớn hơn hoặc bằng thành lớn hơn.
- Đổi phép cộng thành phép trừ.
- Đổi điều kiện AND thành OR.
- Bỏ một điều kiện kiểm tra quyền.
- Thay một giá trị trả về.
- Bỏ lời gọi cập nhật trạng thái.
- Thay đổi giới hạn vòng lặp.
- Bỏ một lời gọi ghi audit hoặc phát event.

Mỗi mutant thường đại diện cho một thay đổi riêng. Công cụ mutation testing tạo mutant, chạy bộ test và phân loại kết quả theo khả năng thực thi cũng như kết quả quan sát được.

### 1.1. Các trạng thái thường gặp

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Killed | Có test phát hiện mutant qua assertion thất bại hoặc hành vi bị vi phạm | Ghi nhận test đã phân biệt được mutant |
| Survived | Các test liên quan vẫn pass | Điều tra đường chạy, dữ liệu và oracle |
| No coverage / Not reached | Test không thực thi tới vị trí mutant theo cách công cụ đo | Bổ sung hoặc chọn test đi qua đường đó |
| Timed out | Thực thi vượt thời gian quy định | Xác minh timeout có phải hành vi sai theo contract hay do môi trường |
| Compile error / Invalid | Mutant không tạo được chương trình hợp lệ | Không xem như bằng chứng oracle đã phát hiện lỗi |
| Equivalent | Mutant không tạo khác biệt quan sát được trong miền hành vi cần hỗ trợ | Ghi lý do và loại khỏi đánh giá mutation score theo quy tắc đã thống nhất |
| Inconclusive | Kết quả bị ảnh hưởng bởi test flaky, môi trường hoặc lỗi công cụ | Sửa điều kiện thực thi rồi chạy lại |

Tên trạng thái cụ thể phụ thuộc công cụ. Cần hiểu semantics của báo cáo trước khi tổng hợp số liệu.

### 1.2. Mutant sống sót không đồng nghĩa với test bị thiếu

Một mutant có thể sống sót vì nhiều nguyên nhân:

1. Không có test nào đi qua đoạn code bị thay đổi.
2. Test có đi qua nhưng đầu vào không kích hoạt điều kiện khác biệt.
3. Mutant tạo giá trị nội bộ khác nhưng giá trị đó bị ghi đè hoặc không ảnh hưởng kết quả.
4. Khác biệt truyền ra bên ngoài nhưng oracle không kiểm tra thuộc tính đó.
5. Khác biệt không thể quan sát trong miền đầu vào được hỗ trợ.
6. Test không chạy đúng hoặc kết quả không đáng tin cậy.

Chỉ trường hợp có khoảng trống hành vi hoặc oracle yếu mới dẫn tới việc cần thêm hay sửa test. Mutant tương đương cần được phân loại và giải thích, không nên cố tạo test vô nghĩa để kill.

## 2. Phân biệt đầu vào test và oracle

Đầu vào và oracle đảm nhiệm hai vai trò khác nhau.

- **Đầu vào (input):** tạo điều kiện để chương trình thực hiện đường đi và có cơ hội bộc lộ khác biệt do mutant tạo ra.
- **Oracle:** quan sát kết quả và quyết định khác biệt đó có vi phạm yêu cầu hay không.

Ví dụ với ngưỡng miễn phí giao hàng là 400.000 VND:

- Input 250.000 VND có thể xác minh trường hợp dưới ngưỡng.
- Input 500.000 VND có thể xác minh trường hợp trên ngưỡng.
- Input đúng 400.000 VND phân biệt điều kiện dùng toán tử lớn hơn hoặc bằng với toán tử lớn hơn.
- Oracle cần kiểm tra phí giao hàng bằng 0 tại đúng ngưỡng, không chỉ kiểm tra API trả HTTP 200.

Nếu chỉ thêm input nhưng không kiểm tra thuộc tính khác biệt, mutant vẫn có thể sống sót. Nếu oracle rất chặt nhưng input không đi qua điều kiện bị thay đổi, oracle cũng không thể phát hiện mutant.

## 3. Ba điều kiện để phát hiện khác biệt của mutant

Để test kill một mutant, thường cần ba điều kiện:

1. **Reachability:** test thực thi tới câu lệnh hoặc biểu thức bị thay đổi.
2. **Infection:** đầu vào làm mutant tạo trạng thái hoặc giá trị nội bộ khác với chương trình gốc.
3. **Propagation:** khác biệt đó truyền tới một kết quả có thể quan sát được.

Cuối cùng, oracle phải kiểm tra kết quả quan sát đó. Có thể hiểu quá trình như sau:

~~~text
Test input
    |
    v
Reach mutant location?
    | no
    +------> Mutant not reached
    |
   yes
    v
Input activates the changed behavior?
    | no
    +------> No infection
    |
   yes
    v
Does the difference affect observable behavior?
    | no
    +------> No propagation / possibly equivalent
    |
   yes
    v
Does the oracle check that behavior?
    | no
    +------> Weak or incomplete oracle
    |
   yes
    v
Mutant should be killed
~~~

Ba điều kiện giúp tránh chẩn đoán sai. Nếu mutant không được chạy, việc thêm assertion vào test không đi qua đoạn code sẽ không giải quyết vấn đề. Nếu đầu vào không kích hoạt khác biệt, cần thiết kế dữ liệu mới. Nếu kết quả đã khác nhưng assertion quá yếu, cần cải thiện oracle.

### 3.1. Reachability: test có đi tới vị trí mutant không?

Ví dụ một nhánh xử lý refund chỉ chạy khi payment ở trạng thái CAPTURED. Nếu test chỉ dùng payment ở trạng thái PENDING, mutant trong logic refund không được thực thi.

Bằng chứng reachability có thể đến từ:

- Coverage của dòng hoặc nhánh.
- Trace hoặc log có correlation ID.
- Spy xác nhận component liên quan được gọi.
- Kết quả instrumentation của mutation tool.
- Test setup và state transition được xác minh.

Coverage dòng chỉ cho biết code được thực thi, không chứng minh input đã tạo khác biệt hoặc oracle đủ mạnh.

### 3.2. Infection: input có làm mutant khác chương trình gốc không?

Giả sử code gốc kiểm tra quantity lớn hơn hoặc bằng 1, mutant kiểm tra quantity lớn hơn 1. Test chỉ dùng quantity = 5 sẽ cho cùng kết quả ở cả hai phiên bản.

Input quantity = 1 mới làm hai điều kiện khác nhau:

- Chương trình gốc chấp nhận.
- Mutant từ chối.

Đây là trường hợp cần thiết kế giá trị biên. Nếu miền đầu vào có ràng buộc khác, cần xác minh quantity = 1 thực sự hợp lệ theo requirement.

### 3.3. Propagation: khác biệt có đến được oracle không?

Mutant có thể thay đổi một biến tạm nhưng biến đó bị ghi đè trước khi trả kết quả. Khi đó test không thể quan sát khác biệt qua output.

Ví dụ:

~~~text
discount = calculate_discount()
discount = 0
total = subtotal - discount
~~~

Nếu mutant chỉ thay đổi dòng tính discount đầu tiên, kết quả cuối vẫn bằng subtotal vì giá trị đã bị ghi đè. Đây có thể là mutant không tạo khác biệt quan sát được trong đường chạy đó. Cần phân tích luồng dữ liệu trước khi kết luận oracle yếu.

## 4. Phân loại nguyên nhân mutant sống sót

Trước khi sửa test, ghi nhận nguyên nhân có khả năng nhất.

| Nhóm nguyên nhân | Dấu hiệu | Hành động ưu tiên |
|---|---|---|
| Thiếu reachability | Không có test chạy tới mutant | Thêm test hoặc mở rộng test hiện tại để đi qua đường đó |
| Input không phân biệt | Đã chạy tới nhưng điều kiện gốc và mutant cùng kết quả | Bổ sung giá trị biên, lớp tương đương hoặc tổ hợp điều kiện phù hợp |
| Oracle yếu | Kết quả khác nhưng assertion vẫn pass | Kiểm tra đúng output, state, invariant hoặc side effect |
| Thiếu propagation | Giá trị khác không ảnh hưởng hành vi quan sát được | Xác định mutant có tương đương trong ngữ cảnh đó không |
| Mutant tương đương | Không có input hợp lệ nào tạo khác biệt quan sát được | Ghi nhận bằng chứng, loại khỏi mẫu số theo policy |
| Test không đáng tin cậy | Flaky, blocked, fixture lỗi hoặc môi trường sai | Ổn định test trước khi đánh giá mutation |

Một mutant có thể liên quan đến nhiều nhóm. Ví dụ test không đi qua nhánh và oracle cũng chỉ kiểm tra status code. Hãy xử lý theo chuỗi nguyên nhân, không chỉ gán một nhãn rồi dừng.

## 5. Đọc mutant trước khi chỉnh oracle

Khi mutation report cho biết một mutant sống sót, hãy mở phần diff để hiểu chính xác thay đổi.

Ghi lại:

- File, class, function và vị trí bị thay đổi.
- Mutation operator được áp dụng.
- Biểu thức gốc.
- Biểu thức mutant.
- Đường gọi có thể đi tới vị trí đó.
- Input và state liên quan.
- Requirement hoặc invariant có liên quan.
- Test nào đã được chạy.
- Kết quả nào đáng lẽ phải khác.

Ví dụ:

~~~text
Original:
if (subtotal >= freeShippingThreshold)

Mutant:
if (subtotal > freeShippingThreshold)

Potential behavior difference:
An order whose eligible subtotal equals the threshold
is charged shipping by the mutant.
~~~

Chỉ nhìn tên operator chưa đủ. Cần hiểu miền dữ liệu, quy tắc làm tròn, điều kiện trước đó và cách kết quả được sử dụng.

### 5.1. Kiểm tra requirement trước khi sửa test

Đặt câu hỏi:

- Requirement quy định dấu bằng có thuộc phía chấp nhận không?
- Ngưỡng áp dụng trước hay sau giảm giá?
- Giá trị được tính bằng đơn vị tiền nhỏ nhất hay số thập phân?
- Có điều kiện khu vực hoặc loại khách hàng không?
- Có feature flag làm thay đổi quy tắc không?

Nếu requirement chưa rõ, cần làm rõ expected behavior trước khi viết assertion. Mutation testing không phải công cụ để tự suy đoán chính sách nghiệp vụ.

## 6. Cải thiện input để kích hoạt mutant

Khi mutant sống sót do input không phân biệt, chọn đầu vào làm kết quả chương trình gốc và mutant khác nhau.

Các kỹ thuật hữu ích:

- Phân lớp tương đương: chọn đại diện từ lớp hợp lệ và không hợp lệ.
- Giá trị biên: kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng.
- Bảng quyết định: chọn tổ hợp điều kiện làm thay đổi kết quả.
- Chuyển trạng thái: tạo trạng thái ban đầu cho phép đi qua chuyển tiếp bị thay đổi.
- Kiểm thử tổ hợp tham số: chọn cặp hoặc nhóm giá trị có tương tác.
- Kiểm thử theo rủi ro: ưu tiên input có hậu quả nghiệp vụ lớn.

### 6.1. Giá trị biên

Nếu mutant thay đổi toán tử tại ngưỡng T, thường cần xem xét:

| Vị trí | Input | Mục tiêu |
|---|---:|---|
| Dưới ngưỡng | T - 1 đơn vị | Xác minh phía dưới |
| Đúng ngưỡng | T | Phân biệt dấu so sánh |
| Trên ngưỡng | T + 1 đơn vị | Xác minh phía trên |

Đơn vị phải theo kiểu dữ liệu và miền nghiệp vụ. Với tiền VND có thể là 1 đồng; với thời gian có thể là 1 millisecond hoặc đơn vị được quy định; với số lượng nguyên có thể là 1 đơn vị.

### 6.2. Phân lớp tương đương

Nếu mutant đổi cách xử lý một lớp dữ liệu, chọn đại diện từ từng lớp có ý nghĩa:

- Giá trị hợp lệ.
- Giá trị không hợp lệ.
- Giá trị thiếu.
- Giá trị null nếu được hỗ trợ.
- Giá trị ngoài miền.
- Giá trị có định dạng hợp lệ nhưng ngữ nghĩa không hợp lệ.

Không cần sinh hàng nghìn input nếu một đại diện có thể phân biệt hành vi. Nhưng cần kiểm tra giả định rằng các giá trị trong cùng lớp thực sự có cùng kết quả theo requirement.

### 6.3. Bảng quyết định

Mutant thay đổi điều kiện kết hợp có thể chỉ bộc lộ khi một tổ hợp cụ thể xuất hiện.

Ví dụ quyền đọc hóa đơn yêu cầu đồng thời:

- Người dùng có quyền invoice.read.
- Hóa đơn thuộc tenant của người dùng.

Quy tắc đúng là AND. Nếu mutant đổi AND thành OR, test chỉ kiểm tra trường hợp cả hai điều kiện đều đúng sẽ không phát hiện. Cần thêm trường hợp chỉ một điều kiện đúng.

| Có quyền? | Đúng tenant? | Expected |
|---|---|---|
| Có | Có | Cho phép |
| Có | Không | Từ chối |
| Không | Có | Từ chối |
| Không | Không | Từ chối |

### 6.4. Chuyển trạng thái

Mutant trong state transition cần một trạng thái ban đầu và sự kiện kích hoạt đúng chuyển tiếp.

Ví dụ payment:

- PENDING có thể chuyển sang CAPTURED khi provider xác nhận thành công.
- PENDING có thể chuyển sang FAILED khi provider từ chối.
- CANCELLED không được chuyển sang CAPTURED nếu contract cấm.

Test chỉ tạo payment mới rồi đọc trạng thái có thể không đi qua nhánh chuyển tiếp. Cần khởi tạo trạng thái, gửi event hoặc gọi action đúng điều kiện và xác minh trạng thái cuối.

## 7. Cải thiện oracle: kiểm tra điều gì?

Oracle phải phản ánh requirement hoặc invariant, không chỉ phản ánh rằng thao tác đã chạy.

Các loại oracle thường dùng:

| Oracle | Kiểm tra | Ví dụ |
|---|---|---|
| Exact value | Giá trị cụ thể | Tổng tiền bằng 375.000 VND |
| Range / boundary | Giá trị trong khoảng | p95 không vượt ngưỡng |
| Invariant | Điều kiện luôn phải đúng | Một idempotency key chỉ tạo một payment |
| Contract | Giao kèo giữa thành phần | Field, status, schema và semantics |
| State | Trạng thái sau thao tác | Payment chuyển từ PENDING sang CAPTURED |
| Side effect | Tác động phụ được phép | Chỉ phát một event xác nhận |
| Metamorphic | Quan hệ giữa nhiều lần chạy | Retry cùng key không tạo thêm giao dịch |
| Security | Quyền và ranh giới dữ liệu | Không trả hóa đơn của tenant khác |

### 7.1. Tránh oracle chỉ kiểm tra request thành công

Assertion như HTTP 200 hoặc status = success thường không đủ cho yêu cầu nghiệp vụ.

Ví dụ:

~~~text
Weak:
assert response.status == 200
assert response.body.status == "success"

Stronger:
assert response.status == 200
assert response.body.shippingFee == 0
assert response.body.grandTotal == expectedTotal
assert persistedOrder.shippingFee == 0
assert persistedOrder.grandTotal == expectedTotal
~~~

Oracle mạnh hơn kiểm tra dữ liệu mà người dùng nhận được và dữ liệu được lưu. Không phải mọi test đều cần truy cập database trực tiếp; chọn bằng chứng phù hợp với tầng test và contract.

### 7.2. Kiểm tra invariant thay vì implementation detail

Ví dụ invariant:

- Tổng số tiền phải bằng tổng các thành phần theo quy tắc đã công bố.
- Một thao tác thanh toán chỉ tạo một debit.
- Người dùng không thể truy cập tài nguyên ngoài tenant.
- Tổng số lượt dùng coupon không vượt quota.
- Một trạng thái terminal không được quay lại trạng thái hoạt động nếu contract cấm.

Không nên khẳng định nội bộ phải gọi một method đúng ba lần nếu số lần gọi không thuộc contract. Assertion gắn chặt implementation có thể kill mutant nhưng làm test mong manh và gây cản trở refactor.

### 7.3. Kiểm tra side effect

Một API có thể trả response đúng nhưng phát event sai hoặc ghi dữ liệu trùng. Khi requirement bao gồm side effect, oracle cần kiểm tra:

- Event được phát đúng loại và payload.
- Event không bị phát lặp.
- Audit record có nội dung đúng.
- Queue hoặc outbox có đúng số message.
- Transaction và trạng thái dữ liệu nhất quán.
- Không có side effect khi thao tác bị từ chối.

### 7.4. Kiểm tra trạng thái cuối và trạng thái trung gian

Một test chỉ đọc response có thể bỏ qua trạng thái dữ liệu. Một test chỉ đọc trạng thái cuối có thể bỏ sót event trung gian sai hoặc side effect trùng.

Chọn oracle theo requirement:

- State transition cần xác minh trạng thái trước và sau.
- Workflow bất đồng bộ cần xác minh trạng thái chấp nhận và trạng thái hoàn tất.
- Giao dịch cần xác minh commit/rollback.
- Quyền truy cập cần xác minh cả response lẫn việc không tiết lộ dữ liệu.

## 8. Ví dụ tích hợp 1: mutant ở ngưỡng miễn phí giao hàng

Giả sử requirement:

> Đơn hàng có eligible subtotal từ 400.000 VND trở lên được miễn phí giao hàng. Eligible subtotal là giá trị sau giảm giá mặt hàng và trước thuế, phí giao hàng.

Code gốc:

~~~text
if eligibleSubtotal >= 400000:
    shippingFee = 0
else:
    shippingFee = regionalFee
~~~

Mutant:

~~~text
if eligibleSubtotal > 400000:
    shippingFee = 0
else:
    shippingFee = regionalFee
~~~

### 8.1. Vì sao test hiện tại không kill mutant?

Giả sử bộ test chỉ có:

| Test | Eligible subtotal | Expected |
|---|---:|---|
| Dưới ngưỡng | 250.000 | Có phí |
| Trên ngưỡng | 500.000 | Miễn phí |

Hai test đều cho cùng kết quả ở chương trình gốc và mutant. Test đã đi qua điều kiện nhưng không kích hoạt khác biệt. Đây là khoảng trống input tại biên.

### 8.2. Bổ sung input phân biệt

| Test ID | Eligible subtotal | Expected shipping fee |
|---|---:|---:|
| SHIP-MUT-001 | 399.999 | Theo bảng phí khu vực |
| SHIP-MUT-002 | 400.000 | 0 VND |
| SHIP-MUT-003 | 400.001 | 0 VND |

Input 400.000 làm chương trình gốc và mutant khác nhau.

### 8.3. Cải thiện oracle

Không chỉ kiểm tra shipping fee. Xác minh:

- Eligible subtotal được tính đúng sau giảm giá.
- Shipping fee bằng 0 tại đúng ngưỡng.
- Grand total bằng subtotal cộng thuế và phí hợp lệ.
- Response checkout hiển thị đúng.
- Order đã lưu giữ đúng fee breakdown.

Nếu requirement quy định refund dùng fee breakdown đã lưu, bổ sung test refund ở tầng phù hợp.

### 8.4. Test case hoàn chỉnh

| Trường | Nội dung |
|---|---|
| Test ID | TC-SHIP-BOUNDARY-400000 |
| Requirement | REQ-SHIP-FREE-THRESHOLD |
| Mục tiêu | Xác minh ngưỡng miễn phí giao hàng bao gồm đúng giá trị 400.000 |
| Tiền điều kiện | Bảng phí khu vực có phí dương; coupon và thuế được kiểm soát |
| Đầu vào | Eligible subtotal = 400.000 VND |
| Hành động | Tạo đơn và yêu cầu preview hoặc checkout |
| Expected | Shipping fee = 0; grand total đúng theo breakdown |
| Oracle | Response, order state và fee breakdown |
| Mutation target | Toán tử >= bị đổi thành > |
| Traceability | REQ-SHIP-FREE-THRESHOLD, risk tính phí sai |

Sau khi thêm test, chạy lại test trên chương trình gốc và mutant. Kết quả mong đợi: chương trình gốc pass, mutant fail tại assertion shipping fee hoặc grand total.

## 9. Ví dụ tích hợp 2: mutant trong điều kiện phân quyền

Requirement:

> Người dùng chỉ được đọc hóa đơn khi có quyền invoice.read và hóa đơn thuộc tenant của người dùng.

Code gốc:

~~~text
if hasInvoiceReadPermission AND invoice.tenantId == user.tenantId:
    allow()
else:
    deny()
~~~

Mutant thay AND bằng OR:

~~~text
if hasInvoiceReadPermission OR invoice.tenantId == user.tenantId:
    allow()
else:
    deny()
~~~

### 9.1. Test hiện tại có thể thiếu gì?

Nếu test chỉ dùng user có quyền và hóa đơn cùng tenant, cả code gốc và mutant đều cho phép. Mutant sống sót vì chỉ có happy path.

### 9.2. Bổ sung tổ hợp phân biệt

| Permission | Tenant match | Expected |
|---|---|---|
| Có | Có | Cho phép |
| Có | Không | Từ chối |
| Không | Có | Từ chối |
| Không | Không | Từ chối |

Hai hàng giữa là các trường hợp phân biệt AND với OR.

### 9.3. Cải thiện oracle bảo mật

Với trường hợp từ chối, không chỉ kiểm tra status 403. Cần xác minh:

- Response không chứa dữ liệu hóa đơn.
- Không có file hoặc link tải hóa đơn được tạo.
- Không có side effect nghiệp vụ ngoài audit theo policy.
- Không có dữ liệu tenant khác trong cache hoặc response phụ.
- Audit event ghi nhận truy cập bị từ chối nếu requirement yêu cầu.

Test nên dùng hai tenant và dữ liệu có dấu hiệu nhận biết để phát hiện rò rỉ. Oracle cần xác minh cả tính bí mật và hành vi từ chối.

## 10. Ví dụ tích hợp 3: mutant trong làm tròn tiền

Giả sử requirement quy định tiền được làm tròn đến đơn vị đồng sau khi tính chiết khấu theo một quy tắc cụ thể. Mutant thay đổi phép làm tròn hoặc thứ tự áp dụng.

Test hiện tại có thể chỉ dùng số tiền chia hết, khiến cả hai cách tính cho cùng kết quả.

### 10.1. Tạo input phân biệt

Chọn dữ liệu tạo phần lẻ ở đúng điểm làm tròn:

- Giá đơn vị có phần thập phân nếu hệ thống cho phép.
- Số lượng lớn hơn một.
- Tỷ lệ chiết khấu tạo kết quả có phần lẻ.
- Nhiều dòng hàng để phân biệt làm tròn từng dòng với làm tròn tổng.

### 10.2. Xác minh expected result độc lập

Expected value nên được tính từ requirement bằng phép tính độc lập hoặc bảng ví dụ được product owner xác nhận. Không sao chép nguyên thuật toán production vào test oracle vì cùng một lỗi có thể xuất hiện ở cả hai.

### 10.3. Kiểm tra invariant liên quan

- Tổng dòng hàng bằng tổng line total theo chính sách làm tròn.
- Discount không vượt subtotal.
- Grand total khớp breakdown.
- Refund và invoice dùng cùng quy tắc lưu trữ đã công bố.

## 11. Cải thiện oracle bằng nhiều loại bằng chứng

Một oracle có thể kết hợp nhiều nguồn, miễn là mỗi nguồn xác minh một phần requirement có ý nghĩa.

### 11.1. Output oracle

Kiểm tra response hoặc return value:

- Status và error code.
- Giá trị tính toán.
- Danh sách phần tử.
- Thứ tự nếu thứ tự là contract.
- Field bắt buộc, nullability và định dạng.

### 11.2. State oracle

Kiểm tra trạng thái được lưu:

- Bản ghi được tạo hoặc cập nhật.
- Trạng thái chuyển đúng.
- Không có duplicate.
- Transaction rollback khi lỗi.
- Dữ liệu giữa các bảng nhất quán.

### 11.3. Interaction và side-effect oracle

Kiểm tra tương tác chỉ khi nó thuộc contract hoặc là bằng chứng phù hợp:

- Event được phát.
- Message được enqueue.
- Audit được ghi.
- Notification được lên lịch.
- Provider call có idempotency key.

Tránh assertion vào mọi lời gọi nội bộ. Chỉ kiểm tra tương tác có ý nghĩa nghiệp vụ hoặc contract.

### 11.4. Metamorphic oracle

Khi khó xác định một output tuyệt đối, có thể kiểm tra quan hệ giữa nhiều lần chạy.

Ví dụ:

- Gửi lại cùng idempotency key và payload không tạo thêm payment.
- Sắp xếp lại danh sách đầu vào không làm thay đổi tổng nếu thứ tự không có ý nghĩa.
- Tăng quantity trong khi unit price cố định làm subtotal thay đổi theo quy tắc tuyến tính, trừ khi có chiết khấu theo bậc.
- Một user không thể nhìn thấy dữ liệu tenant khác dù thay đổi filter hoặc pagination.

Quan hệ metamorphic phải dựa trên requirement. Không giả định tính chất tuyến tính, giao hoán hoặc idempotent nếu nghiệp vụ không bảo đảm.

## 12. Đánh giá mutant tương đương

Equivalent mutant là mutant không tạo khác biệt quan sát được trong miền đầu vào và hành vi được hỗ trợ. Đây không phải một mutant bị test kill; nó là một biến thể không thể phân biệt bằng test hợp lệ vì không có khác biệt cần phát hiện.

Ví dụ một mutant thay đổi nhánh code không thể được thực thi do invariant đầu vào luôn loại trừ điều kiện đó. Hoặc hai biểu thức khác nhau về cú pháp nhưng tương đương trên miền số nguyên đã được ràng buộc.

### 12.1. Cách đánh giá

1. Đọc mutation diff.
2. Xác định miền input hợp lệ.
3. Xem precondition và invariant.
4. Phân tích đường đi và propagation.
5. Tìm xem có input hợp lệ nào tạo kết quả khác không.
6. Nếu không có, ghi lập luận và bằng chứng.
7. Xin review nếu quyết định ảnh hưởng đáng kể đến mutation score hoặc rủi ro.

Không tuyên bố mutant tương đương chỉ vì khó viết test. “Chưa tìm được input phân biệt” không giống “không tồn tại input phân biệt”.

### 12.2. Ghi nhận mutant tương đương

| Trường | Nội dung |
|---|---|
| Mutant ID | Định danh từ công cụ |
| Location | File và biểu thức |
| Original / mutant | Thay đổi cụ thể |
| Input domain | Miền đầu vào được hỗ trợ |
| Equivalence rationale | Vì sao không tạo khác biệt |
| Evidence | Invariant, proof, test hoặc phân tích |
| Reviewer | Người xác nhận |
| Status | Equivalent / pending review |

Giữ lại record giúp lần chạy sau không phải điều tra lại và tránh việc loại mutant tùy tiện để làm đẹp score.

## 13. Mutation score và cách diễn giải

Một công thức thường dùng:

\[
\text{Mutation score} =
\frac{\text{Killed mutants}}
{\text{Valid mutants} - \text{Equivalent mutants}}
\times 100\%
\]

Ví dụ:

- 100 mutant hợp lệ.
- 8 mutant tương đương được xác nhận.
- 72 mutant bị kill.
- 20 mutant sống sót.

Khi đó:

\[
\text{Mutation score} =
\frac{72}{100-8}\times100\%
\approx78.26\%
\]

Mỗi công cụ có thể xử lý no coverage, timeout, compile error và mutant invalid khác nhau. Báo cáo cần nêu quy tắc tính mẫu số và trạng thái được loại trừ. Không cộng mutant compile error vào số killed nếu test không thực sự phát hiện hành vi.

### 13.1. Mutation score không phải mục tiêu duy nhất

Mutation score cao không chứng minh:

- Requirement đã được bao phủ đầy đủ.
- Dữ liệu production được đại diện.
- Security và usability đã được kiểm tra.
- Test không flaky.
- Oracle phản ánh đúng chính sách nghiệp vụ.
- Không còn lỗi ngoài mutation operator được hỗ trợ.

Một score thấp có thể chỉ ra khoảng trống hữu ích, nhưng cũng có thể bị ảnh hưởng bởi mutant tương đương, operator không phù hợp hoặc mã ít quan trọng.

### 13.2. Ưu tiên theo rủi ro

Nên ưu tiên mutant ở:

- Tính tiền, quota và giao dịch.
- Authorization và tenant isolation.
- State transition quan trọng.
- Idempotency và retry.
- Validation dữ liệu.
- Logic phục hồi và xử lý lỗi.
- Quy tắc có hậu quả lớn nếu sai.

Không nhất thiết đầu tư kill mọi mutant ở code tiện ích ít tác động nếu chi phí cao và không tạo thêm bảo đảm đáng kể.

## 14. Tránh overfitting oracle

Một test có thể kill mutant nhưng vẫn là test kém nếu nó kiểm tra chi tiết triển khai không thuộc contract.

Ví dụ:

- Kiểm tra private method phải được gọi theo thứ tự cố định dù thứ tự không ảnh hưởng contract.
- Kiểm tra số lần gọi helper nội bộ thay vì kết quả nghiệp vụ.
- So sánh toàn bộ object gồm timestamp hoặc field không ổn định.
- Kiểm tra chính xác một câu log thay vì mã lỗi hoặc sự kiện được quy định.
- Chụp snapshot toàn trang khi chỉ một thành phần cần được xác minh.

### 14.1. Oracle vừa đủ

Oracle nên:

- Kiểm tra thuộc tính bị mutant làm sai.
- Bảo vệ requirement hoặc invariant.
- Quan sát ở ranh giới phù hợp.
- Không phụ thuộc vào cấu trúc nội bộ không được cam kết.
- Đủ cụ thể để phân biệt đúng và sai.

Ví dụ với mutant bỏ phát event OrderConfirmed, test nên xác minh event theo contract đã được phát đúng một lần sau commit. Không cần xác minh service nội bộ gọi một helper cụ thể nếu cách gọi đó không phải contract.

### 14.2. Không sửa test để hợp thức hóa mutant

Không thay expected result theo output của mutant. Hãy xác định output đúng từ requirement, bảng quyết định, công thức được phê duyệt hoặc invariant độc lập.

Nếu requirement mơ hồ, dừng ở trạng thái câu hỏi cần làm rõ. Một assertion dựa trên giả định sai có thể kill mutant nhưng làm sản phẩm sai hơn.

## 15. Quy trình điều tra một mutant sống sót

Dùng quy trình sau cho từng mutant được ưu tiên:

1. Xác nhận test suite trên chương trình gốc đang pass.
2. Đọc mutation report và diff của mutant.
3. Xác định operator và vị trí bị thay đổi.
4. Tìm requirement, business rule hoặc invariant liên quan.
5. Kiểm tra test nào được chọn và mutant có được thực thi không.
6. Xác định input hiện tại có kích hoạt khác biệt không.
7. Phân tích khác biệt có truyền tới output hoặc state không.
8. Phân loại nguyên nhân: reachability, input, propagation, oracle, equivalent hoặc inconclusive.
9. Chọn cách sửa: thêm input, sửa setup, tăng assertion, kiểm tra side effect hoặc ghi nhận equivalent.
10. Viết test case với input và expected result độc lập.
11. Chạy test mới trên chương trình gốc.
12. Chạy lại mutant và xác nhận nó bị kill vì assertion đúng mục tiêu.
13. Chạy regression liên quan để bảo đảm test mới không phá các hành vi khác.
14. Cập nhật traceability và mutation record.

Không thêm nhiều assertion ngẫu nhiên cùng lúc. Mỗi thay đổi nên có mục đích để biết điều gì đã làm mutant bị kill.

## 16. Mẫu phân tích mutant sống sót

~~~text
Mutation ID:
Requirement / Risk ID:
Component:
Location:

Original expression:
Mutated expression:
Mutation operator:

Related tests:
Reached by current suite?:
Input activates difference?:
Difference propagates?:
Observable property:
Current oracle:

Survival classification:
  - Not reached
  - Input does not distinguish
  - Weak oracle
  - No propagation
  - Equivalent candidate
  - Inconclusive

Required action:
  - Add input
  - Modify setup
  - Strengthen oracle
  - Add side-effect/state assertion
  - Confirm equivalent
  - Stabilize test/environment

Expected result:
Evidence:
New or updated Test ID:
Reviewer:
~~~

Mẫu này biến báo cáo mutation thành một quyết định kiểm thử có thể review và truy vết.

## 17. Mẫu test case sau khi cải thiện oracle

| Trường | Nội dung |
|---|---|
| Test ID | TC-MUT-ORACLE-001 |
| Mutation ID | MUT-PRICE-014 |
| Requirement ID | REQ-SHIP-FREE-THRESHOLD |
| Risk ID | RISK-INCORRECT-SHIPPING-FEE |
| Mục tiêu | Phân biệt điều kiện miễn phí tại đúng ngưỡng |
| Tiền điều kiện | Khu vực có phí dương; không có rule miễn phí khác |
| Input | Eligible subtotal đúng bằng ngưỡng |
| Action | Tạo preview hoặc checkout |
| Expected | Shipping fee bằng 0; grand total đúng |
| Oracle | Response breakdown và persisted order theo contract |
| Mutant expected | Điều kiện > khiến phí bị tính |
| Traceability | Requirement, risk, mutant record và test run |

## 18. Thực hành tổng hợp: cải thiện oracle cho checkout

Giả sử một thay đổi checkout được kiểm thử bằng các test hiện có:

- Đơn hàng dưới ngưỡng có phí.
- Đơn hàng trên ngưỡng được miễn phí.
- Checkout trả HTTP 200.
- Response có status = success.

Mutation tool báo các mutant sống sót:

1. Đổi >= thành > ở ngưỡng miễn phí.
2. Bỏ bước trừ coupon discount.
3. Đổi điều kiện xác minh quyền sở hữu đơn từ AND sang OR.
4. Bỏ phát event OrderConfirmed.
5. Thay trạng thái CAPTURED thành PENDING sau provider success.

### 18.1. Phân tích từng mutant

| Mutant | Vì sao test cũ có thể pass? | Input hoặc state cần thêm | Oracle cần tăng cường |
|---|---|---|---|
| Ngưỡng >= thành > | Chỉ có giá trị thấp và cao | Eligible subtotal đúng bằng ngưỡng | Shipping fee và grand total |
| Bỏ trừ coupon | Test chỉ kiểm tra status success | Đơn có coupon hợp lệ | Discount, payable total và dữ liệu order |
| AND thành OR | Chỉ có user đủ quyền và đúng tenant | Chỉ đúng một trong hai điều kiện | 403, không lộ dữ liệu, không tạo side effect |
| Bỏ event | Test chỉ kiểm tra HTTP response | Checkout thành công qua commit | Outbox/event đúng loại, payload và số lượng |
| CAPTURED thành PENDING | Test chỉ kiểm tra request được chấp nhận | Provider xác nhận thành công | Payment state, ledger và workflow tiếp theo |

### 18.2. Phân tích reachability, infection và propagation

Với từng mutant:

- Ngưỡng: test phải chạy qua pricing và dùng subtotal đúng bằng ngưỡng.
- Coupon: test phải có coupon được áp dụng; không có discount thì mutant không tạo khác biệt.
- Quyền: test phải tạo một trường hợp chỉ có permission hoặc chỉ có tenant match.
- Event: test phải đi qua nhánh commit thành công và quan sát outbox hoặc event contract.
- Payment state: test phải nhận provider success và xác minh trạng thái sau xử lý.

### 18.3. Tạo bộ test bổ sung

| Test ID | Scenario | Expected |
|---|---|---|
| CHECKOUT-MUT-01 | Subtotal đúng ngưỡng miễn phí | Shipping fee = 0 |
| CHECKOUT-MUT-02 | Coupon hợp lệ với discount xác định | Payable total trừ đúng discount |
| CHECKOUT-MUT-03 | Có quyền nhưng khác tenant | Từ chối, không lộ order |
| CHECKOUT-MUT-04 | Đúng tenant nhưng không có quyền | Từ chối, không lộ order |
| CHECKOUT-MUT-05 | Checkout commit thành công | Một OrderConfirmed event đúng payload |
| CHECKOUT-MUT-06 | Provider xác nhận payment | Payment state = CAPTURED theo contract |

### 18.4. Xác minh kết quả

Sau khi thêm test:

1. Chạy toàn bộ test mới trên chương trình gốc.
2. Xác nhận expected result độc lập và dữ liệu setup đúng.
3. Chạy từng mutant liên quan.
4. Kiểm tra mutant bị kill bởi assertion dự kiến.
5. Nếu mutant vẫn sống, kiểm tra lại reachability, infection và propagation.
6. Chạy regression liên quan checkout, refund, event consumer và quyền truy cập.
7. Ghi mutation score cùng danh sách mutant tương đương và chưa kết luận.

Không chỉ ghi “score tăng”. Cần lưu mutant nào đã bị kill, test nào phát hiện và requirement nào được bảo vệ.

## 19. Cách xác minh test mới thực sự tốt hơn

Một test mới không tự động làm oracle tốt hơn chỉ vì nó kill được mutant. Review test theo các tiêu chí:

- Có requirement hoặc risk giải thích mục đích không?
- Input có kích hoạt khác biệt của mutant không?
- Expected result có nguồn độc lập không?
- Assertion có kiểm tra đúng thuộc tính bị thay đổi không?
- Test có kiểm tra side effect hoặc state cần thiết không?
- Test có ổn định và lặp lại được không?
- Test có phụ thuộc implementation detail không cần thiết không?
- Test có chạy ở tầng phù hợp không?
- Test có phân biệt lỗi sản phẩm với lỗi môi trường không?

### 19.1. Chạy trên chương trình gốc

Test mới phải pass trên chương trình gốc. Nếu test fail ngay từ đầu, cần kiểm tra fixture, expected result và trạng thái ban đầu.

### 19.2. Chạy trên mutant

Test phải fail trên mutant vì hành vi sai mà mutant đại diện. Nếu fail do timeout, setup hoặc assertion không liên quan, không nên coi đó là một kill có giá trị.

### 19.3. Kiểm tra regression lân cận

Một test biên mới có thể phát hiện mutant nhưng fixture của nó làm ảnh hưởng dữ liệu dùng chung. Chạy test liên quan và kiểm tra tính độc lập để tránh tạo flaky test.

## 20. Tổ chức mutation testing trong quy trình phát triển

Mutation testing có thể tốn thời gian vì số mutant lớn. Nên dùng theo lớp:

- Chạy mutation ở module hoặc function quan trọng khi phát triển test.
- Chọn operator có ý nghĩa với ngôn ngữ và loại logic.
- Chạy theo vùng thay đổi hoặc risk area khi cần phản hồi nhanh.
- Chạy bộ rộng hơn theo lịch hoặc trước mốc release.
- Lưu report để so sánh theo phiên bản.

### 20.1. Chọn operator có ý nghĩa

Ưu tiên operator mô phỏng lỗi có thể xảy ra trong logic:

- Boundary comparison.
- Boolean condition.
- Arithmetic operator.
- Return value.
- Null/empty handling.
- Conditional branch.
- State assignment.
- Call removal ở side effect quan trọng.

Operator không phù hợp với ngôn ngữ hoặc domain có thể tạo nhiều mutant tương đương và làm report nhiễu.

### 20.2. Quản lý thời gian chạy

Để kiểm soát chi phí:

- Chạy mutation trên module quan trọng trước.
- Dùng test selection có bằng chứng.
- Giới hạn concurrency để không làm quá tải môi trường.
- Cache build artifact nếu công cụ hỗ trợ.
- Theo dõi mutant timeout và test suite duration.
- Phân biệt kết quả code thay đổi với kết quả test thay đổi.

Không dùng test selection quá hẹp nếu dependency map chưa đáng tin cậy.

### 20.3. Lưu bằng chứng

Mỗi lần chạy nên lưu:

- Commit hoặc version chương trình.
- Version mutation tool.
- Operator set và cấu hình.
- Test suite được chạy.
- Tổng mutant theo trạng thái.
- Mutation score và cách tính.
- Mutant tương đương cùng lý do.
- Mutant sống sót và owner điều tra.
- Test mới hoặc sửa đổi liên quan.

Những thông tin này giúp so sánh giữa các lần chạy mà không nhầm thay đổi tool config với cải thiện chất lượng test.

## 21. Đo lường mà không chạy theo điểm số

Ngoài mutation score, theo dõi:

- Số mutant sống sót ở vùng rủi ro cao.
- Tỷ lệ mutant sống sót được phân loại có lý do.
- Số mutant bị kill bởi test mới có oracle đúng mục tiêu.
- Số mutant tương đương đã được review.
- Số test flaky hoặc inconclusive.
- Thời gian điều tra một mutant.
- Số defect thực tế được phát hiện nhờ test bổ sung.
- Mức độ bao phủ requirement và invariant liên quan.

Một team có thể tăng mutation score bằng cách viết assertion quá chặt vào implementation, nhưng điều đó không nhất thiết tăng chất lượng. Cần xem cả độ ổn định, khả năng bảo trì và giá trị nghiệp vụ của test.

## 22. Những sai lầm thường gặp

- **Coi mọi mutant sống sót là test thiếu:** bỏ qua mutant tương đương hoặc không được thực thi.
- **Chỉ thêm input mà không tăng oracle:** khác biệt xuất hiện nhưng test vẫn pass.
- **Chỉ tăng assertion mà không kích hoạt mutant:** test không đi qua điều kiện bị thay đổi.
- **Dùng output của mutant làm expected result:** hợp thức hóa hành vi sai.
- **Chỉ kiểm tra HTTP status:** bỏ sót dữ liệu và side effect sai.
- **Sao chép thuật toán production vào oracle:** cùng lỗi có thể nằm ở cả hai.
- **Kill mutant bằng implementation detail:** tạo test mong manh.
- **Tuyên bố equivalent vì khó kill:** chưa chứng minh không có input phân biệt.
- **Đếm compile error là killed:** không có bằng chứng test phát hiện hành vi.
- **Bỏ qua timeout và flaky:** kết luận mutation không đáng tin cậy.
- **Tối ưu mutation score bằng mọi giá:** làm tăng chi phí mà không tăng bảo vệ rủi ro.
- **Không liên kết mutant với requirement:** không biết test mới bảo vệ điều gì.
- **Không chạy regression sau khi sửa test:** có thể làm hỏng fixture hoặc suite khác.

## 23. Checklist review oracle sau mutant sống sót

| Nhóm | Câu hỏi |
|---|---|
| Mutant | Biểu thức gốc và biểu thức mutant khác nhau ở đâu? |
| Requirement | Quy tắc nào quyết định hành vi đúng? |
| Reachability | Test có thực thi tới vị trí mutant không? |
| Infection | Input có làm chương trình gốc và mutant khác nhau không? |
| Propagation | Khác biệt có truyền tới output hoặc state quan sát được không? |
| Input | Có cần boundary, equivalence class, decision table hoặc state setup mới không? |
| Oracle | Assertion có kiểm tra thuộc tính bị mutant làm sai không? |
| Side effect | Event, ledger, audit hoặc dữ liệu liên quan có được xác minh không? |
| Independence | Expected result có được xác định độc lập với implementation không? |
| Equivalence | Có bằng chứng mutant tương đương trong miền hợp lệ không? |
| Stability | Test có lặp lại được và không flaky không? |
| Traceability | Test mới liên kết requirement, risk và mutation ID chưa? |
| Regression | Test liên quan đã được chạy lại chưa? |
| Reporting | Mutation score và trạng thái mutant được tính theo policy rõ ràng chưa? |

## 24. Quy trình thực hành

Khi cải thiện oracle dựa trên mutant sống sót:

1. Chạy test suite trên chương trình gốc và xác nhận baseline pass.
2. Tạo hoặc đọc mutation report cho vùng code được ưu tiên.
3. Chọn mutant sống sót có liên quan đến requirement và rủi ro.
4. Đọc diff và xác định chính xác hành vi bị thay đổi.
5. Tra requirement, business rule và invariant.
6. Kiểm tra reachability của test hiện tại.
7. Kiểm tra input có tạo infection hay không.
8. Kiểm tra khác biệt có propagation tới kết quả quan sát không.
9. Phân loại nguyên nhân sống sót.
10. Thiết kế input phân biệt bằng equivalence partitioning, boundary values, decision table hoặc state transition.
11. Bổ sung oracle kiểm tra output, state, invariant hoặc side effect đúng contract.
12. Tính expected result độc lập và ghi rõ nguồn.
13. Chạy test mới trên chương trình gốc và mutant.
14. Xác minh mutant bị kill bởi assertion có ý nghĩa.
15. Review test để tránh overfitting và flaky behavior.
16. Chạy regression liên quan.
17. Ghi mutant tương đương hoặc inconclusive với bằng chứng.
18. Cập nhật requirement-to-test traceability và mutation record.

Mutant sống sót giúp phát hiện nơi bộ test chưa phân biệt được hành vi đúng và hành vi sai. Để cải thiện có căn cứ, hãy tìm xem test chưa tới được code, input chưa kích hoạt khác biệt, khác biệt chưa truyền ra ngoài hay oracle chưa kiểm tra đúng thuộc tính. Khi input, expected result và evidence được nối với requirement và invariant, test mới sẽ bảo vệ hành vi có ý nghĩa thay vì chỉ làm tăng mutation score.
