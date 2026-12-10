# Phân biệt thích nghi với yêu cầu mới và làm yếu điều kiện kiểm tra

Yêu cầu phần mềm thay đổi theo sản phẩm, quy định, dữ liệu và phản hồi người dùng. Khi hành vi được chấp thuận thay đổi, test cần được cập nhật để phản ánh hợp đồng mới. Tuy nhiên, một test fail sau khi sửa code không tự chứng minh expected result đã lỗi thời. Test cũng có thể đang phát hiện regression, lỗi triển khai hoặc một thay đổi ngoài phạm vi yêu cầu.

**Thích nghi test với yêu cầu mới** là cập nhật test có căn cứ: xác định quy tắc nào đã đổi, quy tắc nào vẫn giữ nguyên, cập nhật đầu vào và kết quả mong đợi tương ứng, rồi kiểm tra lại các bất biến và hành vi liên quan. **Làm yếu điều kiện kiểm tra** là thay đổi assertion theo hướng giảm khả năng phát hiện lỗi mà không có bằng chứng rằng hợp đồng đã thay đổi. Ví dụ: đổi kiểm tra số tiền chính xác thành “lớn hơn 0”, bỏ assertion về quyền truy cập, hoặc xóa test biên chỉ vì implementation mới chưa pass.

Trong thiết kế test, hai hành động này có thể nhìn giống nhau ở bề mặt: cả hai đều làm test cũ hết fail. Điểm phân biệt nằm ở lý do, phạm vi và độ mạnh của oracle. Mỗi thay đổi cần truy vết tới yêu cầu đã được xác nhận, bảo toàn các điều kiện không đổi và chứng minh test vẫn thất bại khi hành vi vi phạm hợp đồng mới.

Bài học này thuộc module **VALIDATION_TESTING_TEST_DESIGN**: biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết rõ ràng. Nội dung tập trung vào cách phân tích thay đổi, quyết định assertion nào cần cập nhật, giữ nguyên điều kiện nào, thiết kế test delta và đánh giá rủi ro regression.

## 1. Vì sao test phải thay đổi cùng yêu cầu?

Test là một biểu diễn có thể thực thi của hợp đồng tại một thời điểm. Khi hợp đồng thay đổi hợp lệ, một số expected result cũ có thể không còn đúng.

Ví dụ, sản phẩm ban đầu miễn phí vận chuyển cho đơn hàng từ 500.000 đồng. Sau khi bộ phận kinh doanh phê duyệt chính sách mới, ngưỡng được nâng lên 600.000 đồng. Test cũ tại 550.000 đồng mong đợi miễn phí vận chuyển sẽ fail sau thay đổi. Cập nhật expected result của trường hợp đó là hợp lý vì quy tắc đã đổi.

Nhưng những điều kiện khác có thể vẫn phải giữ:

- Đơn dưới ngưỡng mới vẫn phải tính phí vận chuyển.
- Đơn đúng bằng ngưỡng mới phải được xử lý theo quy tắc inclusive/exclusive đã xác nhận.
- Người dùng không đủ điều kiện hoặc địa chỉ ngoài vùng phục vụ vẫn không được miễn phí.
- Tổng tiền phải được tính đúng.
- Không được áp dụng ưu đãi hai lần.

Nếu xóa toàn bộ assertion liên quan vận chuyển để test pass, nhóm đã làm yếu test thay vì thích nghi với yêu cầu.

### Test là hợp đồng, không phải bản sao của code

Expected result phải xuất phát từ yêu cầu, quy tắc nghiệp vụ, tiêu chuẩn hoặc contract được chấp thuận. Implementation hiện tại chỉ là đối tượng được kiểm tra. Không nên suy ra “hành vi đúng” từ việc code đang làm gì rồi sửa test để khớp code.

Khi test và code khác nhau, cần xác định:

1. Yêu cầu có thay đổi được phê duyệt không?
2. Test có đang phản ánh yêu cầu cũ không?
3. Implementation có thực hiện đúng yêu cầu mới không?
4. Có quy tắc nào không thuộc thay đổi nhưng bị ảnh hưởng không?
5. Bằng chứng nào cho thấy assertion cần đổi?

## 2. Phân loại thay đổi trước khi sửa test

Không phải mọi thay đổi code đều kéo theo thay đổi expected result. Hãy phân loại loại thay đổi và tác động của nó.

| Loại thay đổi | Ví dụ | Tác động dự kiến tới test |
|---|---|---|
| Yêu cầu nghiệp vụ thay đổi | Ngưỡng miễn phí vận chuyển từ 500.000 lên 600.000 | Cập nhật test cho ngưỡng và các lớp liên quan |
| Quy tắc được làm rõ | Xác nhận coupon hết hạn tại đúng expiresAt | Bổ sung/điều chỉnh test biên |
| Sửa lỗi triển khai | Tính sai thuế ở một vùng | Giữ expected result theo yêu cầu; test lỗi trước đây phải pass sau sửa |
| Refactor nội bộ | Đổi class hoặc thuật toán nhưng contract giữ nguyên | Test hành vi nên giữ nguyên |
| Thay đổi giao diện nhưng không đổi nghiệp vụ | Đổi nhãn hoặc bố cục | Cập nhật test UI liên quan; giữ test logic nghiệp vụ |
| Thay đổi API contract | Response thêm trường bắt buộc hoặc đổi status | Cập nhật consumer/provider contract theo version được duyệt |
| Thay đổi môi trường | Nâng database hoặc runtime | Kiểm tra tương thích; không tự thay expected result nghiệp vụ |
| Thay đổi dữ liệu kiểm thử | Fixture chuyển sang ID mới | Cập nhật dữ liệu, giữ assertion về hành vi |

### Câu hỏi phân loại

- Đây là thay đổi yêu cầu, sửa lỗi hay refactor?
- Có tài liệu, quyết định, ticket hoặc phê duyệt làm nguồn không?
- Thay đổi áp dụng cho mọi người dùng hay chỉ một phân khúc?
- Có ngày hiệu lực, phiên bản hoặc điều kiện chuyển tiếp không?
- Những hành vi nào được tuyên bố giữ nguyên?

Nếu chưa phân biệt được thay đổi yêu cầu với sửa lỗi, không nên tự nới expected result. Ghi nhận điểm chưa rõ và xin xác nhận từ người sở hữu quy tắc.

## 3. Thích nghi test có căn cứ là gì?

Một thay đổi test hợp lệ có thể được giải thích bằng chuỗi liên kết:

**Yêu cầu đã thay đổi → quy tắc bị ảnh hưởng → test condition bị ảnh hưởng → đầu vào/expected result mới → bằng chứng xác minh.**

Ví dụ:

- Nguồn: quyết định sản phẩm REQ-SHIP-042.
- Quy tắc cũ: miễn phí vận chuyển khi subtotal >= 500.000 đồng.
- Quy tắc mới: miễn phí vận chuyển khi subtotal >= 600.000 đồng từ ngày hiệu lực.
- Test bị ảnh hưởng: các trường hợp ở 500.000, 550.000, 599.999, 600.000 và 600.001 đồng.
- Quy tắc giữ nguyên: vùng giao hàng, loại khách hàng, cách tính subtotal và không cộng phí hai lần.
- Bằng chứng: test mới chứng minh biên và regression suite cho các điều kiện giữ nguyên.

Nếu không thể chỉ ra yêu cầu nguồn hoặc điều kiện thay đổi, cần xem xét liệu sửa test có đang che lỗi hay không.

## 4. Làm yếu assertion: các dấu hiệu thường gặp

Một test có thể pass sau khi assertion bị nới lỏng, nhưng khả năng phát hiện regression đã giảm. Các dấu hiệu phổ biến:

### Thay so sánh chính xác bằng kiểm tra quá rộng

Trước:

~~~java
assertEquals(new BigDecimal("600000"), result.freeShippingThreshold());
~~~

Sau khi làm yếu:

~~~java
assertTrue(result.freeShippingThreshold().signum() > 0);
~~~

Assertion mới chỉ chứng minh ngưỡng dương. Giá trị 1 đồng, 500.000 đồng hoặc 900.000 đồng đều pass, dù contract yêu cầu 600.000 đồng.

### Chỉ kiểm tra response không rỗng

Trước:

~~~java
assertEquals(HttpStatus.FORBIDDEN, response.getStatusCode());
assertFalse(repository.wasOrderChanged(orderId));
~~~

Sau khi làm yếu:

~~~java
assertNotNull(response);
~~~

Test không còn bảo vệ quyền truy cập hoặc trạng thái đơn. Một response 200 cùng thay đổi dữ liệu trái phép cũng có thể pass.

### Xóa assertion về tác động phụ

Một thao tác có thể trả response đúng nhưng phát event hai lần, trừ tồn kho hai lần hoặc ghi sai audit record. Nếu bỏ assertion về side effect chỉ để test pass, regression quan trọng đã bị bỏ qua.

### Thay expected value bằng giá trị thực tế của lần chạy

Ví dụ:

~~~java
assertEquals(actual, actual);
~~~

hoặc lưu snapshot mới tự động mà không review khác biệt. Đây không phải cập nhật contract; đó là làm cho oracle mất khả năng phân biệt đúng và sai.

### Bỏ test biên hoặc negative test

Nếu một thay đổi làm test giá trị biên fail, xóa test đó có thể che lỗi off-by-one, quyền truy cập hoặc validation. Chỉ bỏ test khi điều kiện đã bị loại khỏi yêu cầu và quyết định đó có thể truy vết.

### Dùng tolerance lớn hơn mà không có căn cứ

Thay 0.01 thành 1000 để xử lý test tiền tệ không ổn định có thể che sai số tính toán. Tolerance phải xuất phát từ độ chính xác được quy định, đơn vị làm tròn hoặc sai số đo được chấp nhận.

## 5. Giữ nguyên các điều kiện không thay đổi

Một yêu cầu thường có nhiều chiều. Thay đổi một chiều không có nghĩa các chiều khác tự động thay đổi.

Ví dụ chính sách vận chuyển có thể phụ thuộc:

- Subtotal.
- Loại khách hàng.
- Khu vực giao hàng.
- Loại sản phẩm.
- Mã ưu đãi.
- Ngày hiệu lực.

Nếu chỉ ngưỡng subtotal thay đổi, test vẫn cần bảo vệ các điều kiện còn lại. Hãy lập bảng “đổi/giữ nguyên”.

| Điều kiện | Trước thay đổi | Sau thay đổi | Cách xử lý |
|---|---|---|---|
| Ngưỡng subtotal | 500.000 | 600.000 | Cập nhật test biên |
| Vùng giao hàng | Khu vực hỗ trợ | Không đổi | Giữ assertion |
| Loại khách hàng | Mọi khách đủ điều kiện | Không đổi | Giữ assertion |
| Tính phí một lần | Có | Không đổi | Giữ assertion và side effect |
| Ngày hiệu lực | Chưa có | Có ngày áp dụng | Thêm test chuyển tiếp |

### Phân rã theo chiều

Khi một quy tắc có nhiều điều kiện, tách test theo từng chiều và các tương tác có rủi ro. Điều này giúp xác định chính xác test nào cần đổi và test nào phải giữ.

Không cập nhật toàn bộ fixture hoặc expected result chỉ vì một giá trị cấu hình thay đổi. Hãy chỉ thay dữ liệu bị ảnh hưởng, giữ nguyên phần còn lại để test tiếp tục kiểm tra cùng invariant.

## 6. Phân tích tác động thay đổi (change impact analysis)

Trước khi sửa test, xác định vùng ảnh hưởng theo dependency và traceability.

### Các câu hỏi phân tích

1. Quy tắc hoặc requirement ID nào thay đổi?
2. Những test case nào liên kết tới requirement đó?
3. Những component/API/service nào triển khai quy tắc?
4. Có test nào dùng chung fixture, helper hoặc contract?
5. Các trạng thái trước/sau thay đổi có bị ảnh hưởng không?
6. Có tích hợp hoặc consumer nào phụ thuộc vào hành vi cũ?
7. Có dữ liệu lịch sử hoặc phiên bản cũ cần giữ tương thích?

### Ma trận tác động

| Đối tượng | Mối quan hệ | Hành động |
|---|---|---|
| Requirement trực tiếp | Quy tắc thay đổi | Cập nhật nguồn và phiên bản |
| Test trực tiếp | Assertion kiểm tra quy tắc | Sửa có căn cứ và thêm biên |
| Test liên quan | Dùng chung dữ liệu hoặc luồng | Chạy regression, chỉ sửa nếu có tác động chứng minh được |
| Component | Triển khai quy tắc | Kiểm tra logic và side effect |
| Consumer/provider | Phụ thuộc contract | Đánh giá tương thích và version |
| Báo cáo/analytics | Đọc dữ liệu hoặc trạng thái liên quan | Kiểm tra semantics và dữ liệu đầu ra |

### Phân biệt impacted với phải sửa

Một test có thể nằm trong vùng ảnh hưởng nhưng expected result vẫn đúng. Ví dụ refactor class tính phí vận chuyển có thể ảnh hưởng nhiều test, nhưng nếu contract không đổi thì chỉ cần chạy lại, không sửa assertion.

Gắn nhãn “impacted” không đồng nghĩa “update expected result”. Cần có bằng chứng cụ thể cho từng thay đổi.

## 7. Test delta: xác định phần cần thêm, sửa và giữ

Test delta là tập thay đổi tối thiểu cần thiết trong bộ test để phản ánh yêu cầu mới và bảo vệ hành vi liên quan.

Có thể chia thành:

- **Add:** test mới cho điều kiện hoặc trạng thái mới.
- **Modify:** test hiện tại có input/expected result bị thay đổi.
- **Keep:** test không bị ảnh hưởng, giữ nguyên.
- **Retire:** test chỉ còn kiểm tra quy tắc đã bị loại bỏ; cần căn cứ và truy vết.
- **Split:** test cũ gộp nhiều quy tắc nên cần tách để xác định phạm vi thay đổi.
- **Merge:** test trùng lặp sau khi mô hình yêu cầu thay đổi; cần bảo đảm không mất coverage có ý nghĩa.

### Ví dụ test delta cho ngưỡng vận chuyển

| Test | Hành động | Lý do |
|---|---|---|
| SHIP-01: subtotal 499.999 | Keep | Vẫn dưới ngưỡng |
| SHIP-02: subtotal 500.000 | Modify | Từng là biên miễn phí, nay dưới ngưỡng |
| SHIP-03: subtotal 550.000 | Modify | Kết quả thay đổi theo ngưỡng mới |
| SHIP-04: subtotal 599.999 | Add | Ngay dưới ngưỡng mới |
| SHIP-05: subtotal 600.000 | Add/Modify | Biên mới |
| SHIP-06: subtotal 600.001 | Add | Ngay trên ngưỡng mới |
| SHIP-07: vùng không hỗ trợ | Keep | Điều kiện vùng không đổi |
| SHIP-08: phí không bị tính hai lần | Keep | Invariant không đổi |

Test delta giúp reviewer nhìn thấy chính xác phạm vi thay đổi thay vì chỉ thấy một loạt snapshot hoặc assertion được cập nhật.

## 8. Ví dụ hoàn chỉnh: thay đổi ngưỡng miễn phí vận chuyển

Giả sử quy tắc mới đã được phê duyệt:

- Trước ngày 1 tháng 7: miễn phí khi subtotal từ 500.000 đồng.
- Từ ngày 1 tháng 7: miễn phí khi subtotal từ 600.000 đồng.
- Vùng giao hàng và các điều kiện khách hàng không đổi.
- Ngưỡng được áp dụng theo thời điểm đơn được xác nhận.

### Phân biệt thời gian hiệu lực

Không chỉ thay hằng số 500.000 thành 600.000. Test cần xác định thời điểm nào quyết định chính sách:

- Thời điểm tạo giỏ.
- Thời điểm checkout bắt đầu.
- Thời điểm đơn được xác nhận.
- Thời điểm thanh toán.

Ví dụ này chọn thời điểm xác nhận đơn. Nếu yêu cầu không nói rõ, cần làm rõ trước khi viết expected result.

### Bảng quyết định

| Thời điểm xác nhận | Subtotal | Vùng hỗ trợ | Kỳ vọng |
|---|---:|---|---|
| Trước 01/07 | 499.999 | Có | Tính phí |
| Trước 01/07 | 500.000 | Có | Miễn phí |
| Trước 01/07 | 550.000 | Có | Miễn phí |
| Từ 01/07 | 550.000 | Có | Tính phí |
| Từ 01/07 | 599.999 | Có | Tính phí |
| Từ 01/07 | 600.000 | Có | Miễn phí |
| Từ 01/07 | 600.001 | Có | Miễn phí |
| Từ 01/07 | 700.000 | Không | Tính phí hoặc từ chối theo chính sách vùng |

### Test case

| ID | Đầu vào chính | Expected result |
|---|---|---|
| SHIP-OLD-01 | Xác nhận 30/06, subtotal 500.000, vùng hỗ trợ | Miễn phí |
| SHIP-OLD-02 | Xác nhận 30/06, subtotal 499.999, vùng hỗ trợ | Tính phí |
| SHIP-NEW-01 | Xác nhận 01/07, subtotal 550.000, vùng hỗ trợ | Tính phí |
| SHIP-NEW-02 | Xác nhận 01/07, subtotal 599.999, vùng hỗ trợ | Tính phí |
| SHIP-NEW-03 | Xác nhận 01/07, subtotal 600.000, vùng hỗ trợ | Miễn phí |
| SHIP-NEW-04 | Xác nhận 01/07, subtotal 600.001, vùng hỗ trợ | Miễn phí |
| SHIP-REGION-01 | Xác nhận 01/07, subtotal 700.000, vùng không hỗ trợ | Theo chính sách vùng đã duyệt |
| SHIP-IDEMP-01 | Gửi lại thao tác xác nhận đơn | Phí vận chuyển không bị áp dụng/hoàn lại trùng |

### Điều kiện phải giữ

- Cách tính subtotal không thay đổi.
- Mã ưu đãi được áp dụng theo quy tắc hiện tại.
- Vùng không hỗ trợ không tự trở thành vùng hỗ trợ.
- Phí vận chuyển không bị cộng hai lần.
- Tổng thanh toán bằng tổng các thành phần theo quy tắc hiện tại.

Nếu test cũ kiểm tra tổng tiền, không xóa assertion tổng tiền. Cập nhật phần expected shipping fee cho các trường hợp thay đổi và giữ assertion về phép cộng, thuế, giảm giá và currency.

## 9. Xác định độ mạnh của assertion

Assertion tốt phải phân biệt được kết quả đúng với những kết quả sai có khả năng xảy ra. Độ mạnh cần tương xứng với contract.

### Các cấp độ assertion

| Loại assertion | Ví dụ | Khi phù hợp |
|---|---|---|
| Exact value | assertEquals(600000, threshold) | Contract quy định giá trị chính xác |
| Exact structure | So sánh các trường bắt buộc và quan hệ | Schema hoặc response contract ổn định |
| Bounded range | 600000 <= amount <= 700000 | Yêu cầu thực sự cho phép một khoảng |
| Predicate | isEligible == true | Quy tắc được mô tả bằng điều kiện |
| State transition | PENDING -> CONFIRMED | Contract xác định trạng thái và chuyển đổi |
| Side-effect count | Chỉ một event được phát | Invariant về tác động |
| Invariant | Balance không âm, không có reservation trùng | Điều kiện phải luôn đúng |

Không có loại assertion nào luôn mạnh nhất. Exact value là quá chặt nếu contract cho phép một khoảng; predicate “không null” là quá yếu nếu contract yêu cầu một giá trị cụ thể.

### Assertion phải kiểm tra điều contract cam kết

Nếu API cam kết status 201 và Location trỏ tới tài nguyên mới, kiểm tra chỉ status 2xx là chưa đủ. Nếu API chỉ cam kết response chứa một ID hợp lệ nhưng ID được sinh động, không nên hard-code ID cụ thể.

Hãy phân biệt:

- **Deterministic contract:** có thể assert chính xác.
- **Allowed variation:** assert theo miền hoặc quy tắc cho phép.
- **Environment-dependent detail:** chỉ assert phần được contract bảo đảm.
- **Implementation detail:** không đưa vào assertion hành vi nếu không phải cam kết.

## 10. Không nhầm assertion linh hoạt với assertion yếu

Một assertion có thể linh hoạt mà vẫn chặt chẽ nếu miền cho phép được định nghĩa từ yêu cầu.

Ví dụ, nếu API trả timestamp với độ chính xác mili giây, test có thể so sánh sau khi chuẩn hóa tới mili giây. Đây là thích nghi đúng với contract. Nhưng nếu tăng tolerance lên một ngày chỉ để test pass, đó là làm yếu assertion.

### Ví dụ tiền tệ

Nếu contract quy định làm tròn tới đồng:

~~~java
assertEquals(new BigDecimal("123457"), actualTotal);
~~~

Nếu contract cho phép sai số tối đa 1 đồng do hệ thống đo/ước lượng:

~~~java
assertTrue(actualTotal.subtract(expectedTotal).abs()
    .compareTo(new BigDecimal("1")) <= 0);
~~~

Không sử dụng assertion theo khoảng nếu nghiệp vụ yêu cầu số tiền chính xác. Với tiền tệ, cần làm rõ đơn vị, scale và quy tắc rounding.

### Ví dụ collection

Nếu contract chỉ bảo đảm tập kết quả không có thứ tự:

~~~java
assertThat(actualIds).containsExactlyInAnyOrderElementsOf(expectedIds);
~~~

Đây là assertion phù hợp hơn so sánh thứ tự không được cam kết. Nhưng đổi sang isNotEmpty() sẽ bỏ mất kiểm tra thành viên của tập kết quả.

## 11. Cập nhật test oracle theo thay đổi contract API

Thay đổi API có thể là thêm trường, đổi kiểu, đổi status code, đổi error code hoặc thay semantics. Không nên cập nhật snapshot toàn bộ response mà không phân tích contract.

### Phân loại trường response

- Trường bắt buộc theo contract.
- Trường tùy chọn.
- Trường mở rộng mà consumer được phép bỏ qua.
- Trường deprecated.
- Trường nội bộ không phải cam kết công khai.

### Ví dụ

Contract cũ:

~~~json
{
  "id": "ORD-01",
  "status": "CREATED"
}
~~~

Contract mới thêm trường createdAt tùy chọn:

~~~json
{
  "id": "ORD-01",
  "status": "CREATED",
  "createdAt": "2026-07-01T09:00:00Z"
}
~~~

Nếu consumer được yêu cầu tương thích với response cũ và mới, test có thể xác minh id và status bắt buộc, còn createdAt được xử lý khi có. Không nên làm yếu assertion status thành “không rỗng” chỉ vì response có thêm trường.

Nếu contract mới yêu cầu createdAt bắt buộc, test cần xác minh trường có mặt, đúng format và semantics. Thay đổi phải được gắn với version hoặc thời điểm hiệu lực phù hợp.

### Contract test

- Consumer test mô tả phần response mà consumer thực sự phụ thuộc.
- Provider verification chứng minh provider đáp ứng contract đã công bố.
- Schema compatibility test phát hiện thay đổi phá vỡ client.
- Regression test kiểm tra logic nghiệp vụ không đổi.

Không xóa test provider chỉ vì consumer hiện tại không sử dụng trường đó nếu trường vẫn là cam kết API công khai.

## 12. Thay đổi yêu cầu và kiểm thử giá trị biên

Thay đổi giới hạn thường làm test biên cần cập nhật. Hãy tính lại phân lớp tương đương và giá trị biên từ quy tắc mới.

Ví dụ giới hạn số lần đăng nhập sai thay đổi từ 5 lên 7:

| Số lần sai | Quy tắc cũ | Quy tắc mới |
|---:|---|---|
| 4 | Chưa khóa | Chưa khóa |
| 5 | Khóa | Chưa khóa |
| 6 | Đã khóa | Chưa khóa |
| 7 | Đã khóa | Khóa |
| 8 | Đã khóa | Đã khóa |

Test ở 5 và 6 cần cập nhật. Test về token hết hạn, tài khoản disabled, giới hạn tốc độ theo IP hoặc reset counter không tự thay đổi nếu yêu cầu không nói tới.

### Kiểm tra cả hai phía của biên

Với ngưỡng mới N, cân nhắc:

- N - 1 đơn vị.
- N.
- N + 1 đơn vị.
- Giá trị đại diện trong lớp thấp hơn.
- Giá trị đại diện trong lớp cao hơn.
- Giá trị sai kiểu, thiếu hoặc null nếu đầu vào cho phép các trường hợp đó.

Không chỉ chuyển expected result của một test từ pass sang fail. Hãy bảo đảm test mới phân biệt được điều kiện inclusive/exclusive và phát hiện lỗi off-by-one.

## 13. Thay đổi trạng thái và chuyển đổi hợp lệ

Khi yêu cầu thêm hoặc loại bỏ trạng thái, test transition cần cập nhật theo mô hình mới.

Ví dụ đơn hàng trước đây có:

~~~text
PENDING -> PAID -> SHIPPED
~~~

Yêu cầu mới thêm trạng thái PAYMENT_REVIEW:

~~~text
PENDING -> PAYMENT_REVIEW -> PAID -> SHIPPED
~~~

Không nên chỉ thêm một test cho trạng thái mới. Cần xác định:

- Những trạng thái nào có thể chuyển tới PAYMENT_REVIEW?
- PAYMENT_REVIEW có thể chuyển sang PAID, FAILED hoặc CANCELLED không?
- Có được phép giao hàng khi đang review không?
- Side effect nào chỉ xảy ra sau PAID?
- Các chuyển đổi cũ nào vẫn hợp lệ?

### Ma trận transition delta

| Transition | Trước thay đổi | Sau thay đổi | Hành động |
|---|---|---|---|
| PENDING -> PAID | Hợp lệ | Có thể bị thay bằng review theo điều kiện | Xem lại điều kiện |
| PENDING -> PAYMENT_REVIEW | Không tồn tại | Hợp lệ khi có tín hiệu rủi ro | Add |
| PAYMENT_REVIEW -> PAID | Không tồn tại | Hợp lệ khi duyệt | Add |
| PAYMENT_REVIEW -> SHIPPED | Không hợp lệ | Vẫn không hợp lệ | Keep negative test |
| CANCELLED -> PAID | Không hợp lệ | Không đổi | Keep negative test |

Test transition âm thường rất quan trọng. Đừng xóa chúng khi thêm trạng thái mới nếu các chuyển đổi cũ vẫn bị cấm.

## 14. Thay đổi rule không có nghĩa thay đổi dữ liệu test tùy tiện

Fixture và test data cần phản ánh các điều kiện liên quan. Khi yêu cầu thay đổi, chỉ cập nhật dữ liệu thực sự bị tác động.

### Các rủi ro khi sửa fixture

- Dùng tài khoản có quyền cao hơn khiến test quyền truy cập luôn pass.
- Tăng tồn kho để test đặt hàng không còn chạm biên.
- Chuyển ngày hết hạn ra xa khiến test expiration không còn kiểm tra deadline.
- Thay dữ liệu trùng bằng dữ liệu duy nhất khiến test uniqueness mất ý nghĩa.
- Dùng user mặc định có trạng thái khác với user trong yêu cầu.

### Quy tắc cập nhật fixture

1. Xác định điều kiện mà fixture đại diện.
2. Gắn fixture với test condition hoặc requirement.
3. Thay đổi giá trị bị ảnh hưởng tối thiểu.
4. Giữ các fixture âm và biên.
5. Kiểm tra dữ liệu vẫn đi qua cùng đường xử lý thực tế.
6. Tránh dùng fixture có đặc quyền vượt quá yêu cầu.

Fixture mới không được làm cho test pass bằng cách loại bỏ tình huống gây lỗi.

## 15. Characterization test khi chưa rõ hành vi hiện tại

Characterization test ghi lại hành vi hiện có của một hệ thống khó thay đổi hoặc thiếu tài liệu. Nó hữu ích khi chuẩn bị refactor hoặc tiếp nhận code cũ.

Tuy nhiên, hành vi hiện tại không mặc nhiên là hành vi đúng. Cần phân biệt:

- **Observed behavior:** hệ thống đang làm gì.
- **Specified behavior:** yêu cầu/contract nói hệ thống phải làm gì.
- **Approved behavior:** hành vi được chủ sở hữu xác nhận là mong muốn.

Characterization test giúp quan sát và bảo vệ hành vi trong quá trình thay đổi. Trước khi dùng nó làm oracle lâu dài, cần xác định hành vi nào là chủ đích, hành vi nào là bug.

### Quy trình

1. Tạo test quan sát hành vi hiện tại với input cụ thể.
2. Ghi rõ đây là characterization, chưa phải xác nhận contract.
3. Đối chiếu yêu cầu, log, dữ liệu và người sở hữu nghiệp vụ.
4. Phân loại behavior thành giữ nguyên, thay đổi hoặc lỗi cần sửa.
5. Chuyển test đã xác nhận thành regression/acceptance test.

Không dùng snapshot hiện trạng để hợp thức hóa một lỗi đã biết.

## 16. Khi nào nên retire hoặc xóa một test?

Xóa test không tự động là sai. Một test có thể không còn giá trị nếu requirement bị loại bỏ, behavior đã chuyển sang hệ thống khác hoặc test trùng hoàn toàn với test có oracle tốt hơn.

Trước khi retire:

- Requirement nguồn đã bị hủy hoặc thay thế chưa?
- Test có bảo vệ invariant nào khác không?
- Có consumer hoặc phiên bản cũ còn phụ thuộc không?
- Test có trùng lặp thật sự hay chỉ có input tương tự?
- Coverage còn lại có phát hiện cùng loại lỗi không?
- Có thể thay bằng test mới rõ hơn không?

### Thông tin cần ghi khi retire

| Trường | Nội dung |
|---|---|
| Test ID | Test được retire |
| Reason | Lý do loại bỏ |
| Source change | Requirement/decision thay đổi |
| Replacement | Test thay thế nếu có |
| Coverage impact | Điều kiện nào không còn được kiểm tra |
| Approval | Người/nhóm xác nhận khi quy trình yêu cầu |

Không xóa test chỉ vì nó khó sửa, chạy chậm hoặc đang fail. Những vấn đề đó cần được xử lý riêng.

## 17. Test mutation để đánh giá assertion còn đủ mạnh

Mutation testing thay đổi nhỏ implementation có chủ đích để kiểm tra test có phát hiện sai lệch hay không. Đây là cách hữu ích để xem assertion sau khi cập nhật có còn nhạy với regression.

Ví dụ với ngưỡng miễn phí vận chuyển 600.000 đồng, mutation có thể:

- Đổi >= 600000 thành > 600000.
- Đổi 600.000 thành 500.000.
- Bỏ kiểm tra vùng giao hàng.
- Bỏ điều kiện loại khách hàng.
- Áp dụng phí vận chuyển hai lần.

Test suite tốt cần phát hiện các mutation làm vi phạm contract.

### Đọc kết quả mutation

- **Killed:** test phát hiện mutation.
- **Survived:** mutation vẫn pass; có thể thiếu test hoặc mutation tương đương.
- **Equivalent:** mutation không thay đổi hành vi quan sát được trong phạm vi.
- **Not covered:** dòng/nhánh bị mutation chưa được thực thi.

Không phải mọi mutation survived đều chứng minh test yếu; cần xem mutation có tạo hành vi khác theo contract hay không. Nhưng mutation ở điều kiện biên, quyền truy cập hoặc side effect mà test không phát hiện là dấu hiệu cần xem lại.

### Mutation không thay thế review yêu cầu

Test có thể giết mutation nhưng vẫn kiểm tra sai contract. Mutation testing đánh giá khả năng phát hiện một số thay đổi code, không chứng minh expected result được xác định đúng.

## 18. Snapshot và golden file: cập nhật có kiểm soát

Snapshot test có thể hữu ích cho cấu trúc response hoặc UI, nhưng việc cập nhật snapshot tự động dễ che thay đổi ngoài dự kiến.

### Trước khi chấp nhận snapshot mới

- Xem diff đầy đủ.
- Phân loại trường thay đổi theo contract.
- Xác minh trường bắt buộc không bị mất.
- Xác minh giá trị nghiệp vụ không bị thay đổi ngoài yêu cầu.
- Xác minh thông tin nhạy cảm không xuất hiện.
- Xác minh thứ tự chỉ được bỏ qua nếu contract không cam kết thứ tự.
- Giữ assertion riêng cho invariant quan trọng.

Không dùng snapshot làm oracle duy nhất cho logic như quyền, tổng tiền, trạng thái thanh toán hoặc số lần phát event. Những điều kiện đó nên có assertion có ý nghĩa trực tiếp.

## 19. Test thay đổi theo phiên bản và thời điểm hiệu lực

Một yêu cầu mới có thể chỉ áp dụng từ một ngày hoặc phiên bản API. Test cần bao phủ cả chuyển tiếp.

### Các chiều thời gian

- Trước ngày hiệu lực.
- Đúng thời điểm hiệu lực.
- Sau ngày hiệu lực.
- Dữ liệu được tạo trước nhưng xử lý sau ngày hiệu lực.
- Request retry sau ngày hiệu lực.
- Giao dịch đang mở tại thời điểm chuyển chính sách.

### Các chiều version

- Consumer phiên bản cũ gọi provider mới.
- Consumer mới gọi provider cũ nếu hỗ trợ.
- Request không chỉ định version.
- Version đã deprecated.
- Version không được hỗ trợ.

Không thay expected result cũ nếu phiên bản hoặc dữ liệu lịch sử vẫn phải tuân thủ contract cũ. Cần ghi rõ chính sách áp dụng theo thời điểm tạo, thời điểm xử lý hay version request.

## 20. Phân biệt test flaky với test có expected result đã lỗi thời

Một test fail không nhất thiết là test cần cập nhật. Có thể nó không ổn định do thời gian, concurrency, dữ liệu dùng chung hoặc môi trường.

| Dấu hiệu | Khả năng | Cách điều tra |
|---|---|---|
| Fail không ổn định, rerun pass | Flaky hoặc race | Kiểm tra đồng bộ, thời gian và fixture |
| Fail ổn định tại cùng input sau thay đổi requirement | Expected result có thể cũ | Đối chiếu requirement/version |
| Nhiều test không liên quan cùng fail | Regression hoặc môi trường | Kiểm tra dependency chung và log |
| Chỉ test biên fail | Off-by-one hoặc quy tắc biên thay đổi | Xác nhận inclusive/exclusive |
| Test pass khi bỏ assertion | Assertion có thể đang bắt lỗi thật | Không bỏ; xác định nguyên nhân |
| Snapshot diff lớn sau refactor | Có thể thay đổi implementation hoặc contract | Phân tích từng trường thay đổi |

### Quy trình điều tra

1. Chạy lại test trong cùng môi trường và lưu bằng chứng.
2. Xác định lỗi có tái hiện ổn định không.
3. So sánh input, fixture, thời gian và trạng thái trước/sau.
4. Đối chiếu requirement nguồn và ngày hiệu lực.
5. Xác định lỗi nằm ở code, test, dữ liệu hay môi trường.
6. Chỉ cập nhật assertion khi có căn cứ về contract.

Không “fix flaky” bằng cách tăng timeout vô hạn, bỏ assertion hoặc retry test cho tới khi pass. Retry có thể hữu ích để chẩn đoán nhưng không phải bằng chứng chất lượng.

## 21. Thiết kế test cho thay đổi điều kiện bảo mật

Thay đổi chính sách bảo mật cần đặc biệt thận trọng vì nới điều kiện có thể tạo lỗ hổng.

Ví dụ, một endpoint trước đây yêu cầu role ADMIN; yêu cầu mới cho phép thêm role SUPPORT nhưng chỉ với thao tác đọc.

### Điều kiện cần cập nhật

- SUPPORT được phép GET theo phạm vi.
- SUPPORT vẫn bị từ chối POST/PATCH/DELETE.
- ADMIN giữ quyền cũ.
- Người dùng không có role vẫn bị từ chối.
- Tài nguyên thuộc tenant khác vẫn bị từ chối.
- Tác động bị cấm không xảy ra khi request bị từ chối.

### Ma trận quyền

| Vai trò | GET | POST | PATCH | DELETE |
|---|---|---|---|---|
| ADMIN | Cho phép | Cho phép theo policy | Cho phép theo policy | Cho phép theo policy |
| SUPPORT | Cho phép trong phạm vi | Từ chối | Từ chối | Từ chối |
| USER | Theo quyền hiện có | Theo quyền hiện có | Theo quyền hiện có | Theo quyền hiện có |
| Không xác thực | Từ chối | Từ chối | Từ chối | Từ chối |

Test cũ “SUPPORT không thể truy cập endpoint” có thể cần split thành GET allowed và mutation denied. Xóa toàn bộ test quyền cũ sẽ làm mất các điều kiện bảo vệ vẫn còn hiệu lực.

## 22. Thay đổi hiệu năng hoặc độ chính xác: không tự nới ngưỡng

Yêu cầu phi chức năng cũng có thể thay đổi. Ví dụ SLA API p95 từ 500 ms xuống 400 ms, hoặc độ chính xác đo lường thay đổi.

Trước khi cập nhật assertion:

- Xác định percentile, tải, dữ liệu và môi trường đo.
- Xác định thời gian warm-up và thời lượng đo.
- Xác định mức tải đồng thời.
- Xác định ngưỡng fail/pass và độ tin cậy.
- Tách giới hạn môi trường khỏi yêu cầu sản phẩm.

Không thay SLA 400 ms thành 1.000 ms chỉ vì pipeline CI hiện tại không đáp ứng. Nếu môi trường đo không đủ ổn định, cải thiện phương pháp đo hoặc phân loại kiểm thử hiệu năng riêng; không âm thầm đổi yêu cầu.

### Ví dụ độ chính xác

Nếu contract đổi từ làm tròn 2 chữ số thập phân sang 4 chữ số, test cần cập nhật expected scale và các trường hợp biên làm tròn. Nhưng không nên bỏ kiểm tra tổng tiền hoặc thay phép so sánh chính xác bằng kiểm tra “không âm”.

## 23. Review thay đổi test như review thay đổi code

Mỗi diff test cần giải thích được:

- Requirement nào thay đổi?
- Test nào bị tác động?
- Assertion nào được cập nhật?
- Vì sao expected result mới đúng?
- Điều kiện nào được giữ nguyên?
- Có test mới cho biên hoặc negative case không?
- Có regression risk nào chưa được kiểm tra?

### Bảng review

| Câu hỏi | Dấu hiệu chấp nhận |
|---|---|
| Có nguồn thay đổi? | Requirement/ticket/decision có ID và trạng thái phê duyệt |
| Phạm vi đúng? | Chỉ test liên quan được thay đổi |
| Assertion còn đủ mạnh? | Vẫn phân biệt được kết quả đúng và sai |
| Điều kiện cũ còn hiệu lực? | Có test giữ lại cho invariant không đổi |
| Biên mới được bao phủ? | Có trường hợp ngay trước, tại và sau mốc |
| Negative case còn nguyên? | Hành vi bị cấm vẫn được kiểm tra |
| Fixture hợp lý? | Không loại bỏ điều kiện khó hoặc dữ liệu gây lỗi |
| Traceability đầy đủ? | Test ID liên kết tới requirement mới |
| Diff snapshot được hiểu? | Mọi thay đổi quan trọng đã được giải thích |

## 24. Mẫu ghi nhận quyết định cập nhật test

Khi test cần thay đổi, lưu một quyết định ngắn cùng pull request hoặc hồ sơ test.

| Trường | Nội dung |
|---|---|
| Change ID | Mã thay đổi |
| Requirement ID/version | Yêu cầu và phiên bản mới |
| Effective date | Ngày/giờ áp dụng nếu có |
| Old rule | Quy tắc trước thay đổi |
| New rule | Quy tắc sau thay đổi |
| Affected tests | Danh sách test bị tác động |
| Added tests | Test mới |
| Modified tests | Test có expected result thay đổi |
| Retired tests | Test loại bỏ và lý do |
| Preserved invariants | Các điều kiện không thay đổi |
| Evidence | Kết quả chạy, diff, log hoặc báo cáo |
| Reviewer | Người xác nhận contract/test delta |

### Ví dụ ghi nhận

**Change ID:** REQ-SHIP-042  
**Old rule:** Miễn phí vận chuyển từ 500.000 đồng.  
**New rule:** Miễn phí vận chuyển từ 600.000 đồng, áp dụng theo thời điểm xác nhận đơn từ ngày 01/07.  
**Modified:** Test ở 500.000 và 550.000 đồng.  
**Added:** Test 599.999, 600.000 và 600.001 đồng; test trước/đúng/sau thời điểm hiệu lực.  
**Preserved:** Vùng phục vụ, loại khách hàng, cách tính subtotal, tổng tiền và idempotency.  
**Evidence:** Test biên và regression suite cho các điều kiện giữ nguyên.

## 25. Mẫu test case trước và sau thay đổi

### Trước

| ID | Input | Expected |
|---|---:|---|
| SHIP-05 | 499.999 | Có phí |
| SHIP-06 | 500.000 | Miễn phí |
| SHIP-07 | 500.001 | Miễn phí |

### Sau

| ID | Input | Expected |
|---|---:|---|
| SHIP-05 | 499.999 | Có phí |
| SHIP-06 | 500.000 | Có phí |
| SHIP-07 | 500.001 | Có phí |
| SHIP-08 | 599.999 | Có phí |
| SHIP-09 | 600.000 | Miễn phí |
| SHIP-10 | 600.001 | Miễn phí |

Các test ở dưới ngưỡng và trên ngưỡng cũ được giữ hoặc điều chỉnh theo input. Điểm quan trọng là test mới kiểm tra biên mới và không làm mất khả năng phát hiện sai lệch ở các điều kiện khác.

## 26. Các anti-pattern khi thích nghi test

- **Update all snapshots:** chấp nhận mọi khác biệt mà không review.
- **Delete failing tests:** xóa test đang fail thay vì xác định nguyên nhân.
- **Assert less:** thay giá trị cụ thể bằng điều kiện chung chung.
- **Broaden tolerance:** mở rộng sai số không có căn cứ.
- **Remove negative cases:** bỏ các trường hợp bị cấm để suite pass.
- **Change fixtures until green:** thay dữ liệu để tránh nhánh lỗi.
- **Copy actual into expected:** lấy output hiện tại làm oracle mới.
- **Ignore version/effective date:** áp quy tắc mới cho dữ liệu hoặc client cũ không đúng phạm vi.
- **Refactor and rewrite tests together:** thay code và oracle đồng thời mà không có bằng chứng độc lập.
- **Use implementation as specification:** xem code mới là nguồn đúng chỉ vì nó đã được triển khai.
- **Delete shared assertions:** bỏ kiểm tra chung của nhiều luồng vì một yêu cầu con thay đổi.
- **Skip regression selection:** chỉ chạy test mới mà bỏ qua các test liên quan.

## 27. Quy trình thiết kế test khi yêu cầu thay đổi

1. **Xác nhận nguồn thay đổi.** Ghi requirement ID, quyết định, phiên bản và người phê duyệt.
2. **So sánh quy tắc cũ/mới.** Nêu chính xác điều kiện nào đổi, ngày hiệu lực và phạm vi áp dụng.
3. **Phân loại thay đổi.** Business rule, clarification, bug fix, refactor, API contract hay môi trường.
4. **Xác định invariant.** Ghi rõ điều kiện nào vẫn phải đúng.
5. **Phân tích tác động.** Liên kết requirement với test, component, API và consumer liên quan.
6. **Lập test delta.** Phân nhóm add, modify, keep, split, merge hoặc retire.
7. **Tính lại lớp và biên.** Tạo input đại diện, giá trị ngay trước/tại/sau và negative cases.
8. **Xác định oracle.** Chọn exact value, range, predicate, state transition hoặc invariant theo contract.
9. **Cập nhật test tối thiểu.** Chỉ thay input/expected result bị ảnh hưởng; giữ assertion không đổi.
10. **Kiểm tra độ nhạy.** Xem xét mutation hoặc lỗi đại diện mà test phải phát hiện.
11. **Chạy test delta và regression.** Bao gồm test trực tiếp, test liên quan và các luồng rủi ro cao.
12. **Review diff.** Giải thích mọi assertion bị thêm, sửa hoặc xóa.
13. **Cập nhật traceability.** Liên kết test mới với requirement/version.
14. **Lưu bằng chứng.** Ghi môi trường, kết quả, test ID và quyết định.

## 28. Checklist: thích nghi đúng hay làm yếu test?

Trước khi chấp nhận thay đổi assertion, hãy kiểm tra:

- Có requirement hoặc quyết định đã được xác nhận làm nguồn không?
- Quy tắc cũ và mới được mô tả cụ thể không?
- Ngày hiệu lực, version và phạm vi áp dụng đã rõ chưa?
- Có phân biệt thay đổi yêu cầu với bug fix/refactor không?
- Test nào thực sự bị ảnh hưởng đã được xác định?
- Các invariant không đổi có test giữ lại không?
- Assertion mới vẫn phân biệt được kết quả đúng với kết quả sai không?
- Có lý do rõ cho mọi assertion bị xóa hoặc nới lỏng không?
- Test biên trước/tại/sau ngưỡng mới đã có chưa?
- Negative case và quyền truy cập vẫn được bảo vệ không?
- Side effect, trạng thái và dữ liệu liên quan có được kiểm tra không?
- Fixture có giữ nguyên điều kiện gây rủi ro không?
- Snapshot diff đã được review từng thay đổi quan trọng chưa?
- Có kiểm tra mutation hoặc lỗi đại diện để đánh giá độ nhạy không?
- Regression suite phù hợp đã chạy chưa?
- Test ID liên kết với requirement/version mới chưa?
- Reviewer có thể hiểu lý do thay đổi mà không cần suy đoán không?

Thích nghi test với yêu cầu mới đòi hỏi cập nhật đúng phần hợp đồng đã thay đổi và bảo vệ nguyên vẹn những điều kiện còn hiệu lực. Làm yếu test thường biểu hiện qua việc bỏ assertion, nới ngưỡng, xóa negative case hoặc chấp nhận output hiện tại mà không có căn cứ. Khi có nguồn yêu cầu, test delta, invariant được giữ, oracle đủ mạnh và traceability rõ ràng, bộ test có thể tiến hóa cùng sản phẩm mà vẫn giữ khả năng phát hiện regression.
