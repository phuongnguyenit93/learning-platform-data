# Phân biệt một hành vi với một hoặc nhiều assertion

## Mục tiêu

Khi thiết kế test case, cần xác định rõ hành vi nào đang được kiểm tra và bằng chứng nào cho thấy hành vi đó đúng. Một hành vi nghiệp vụ có thể tạo ra nhiều kết quả liên quan: phản hồi API, trạng thái đối tượng, dữ liệu được lưu và sự kiện được phát. Vì vậy, một test case có thể cần nhiều assertion để xác minh đầy đủ cùng một hành vi.

Ngược lại, nếu một test case gom nhiều hành vi độc lập, khi thất bại sẽ khó biết quy tắc nào bị lỗi, dữ liệu chuẩn bị có ảnh hưởng đến nhau hay không và test case đang chứng minh điều gì. Số lượng assertion không phải tiêu chí duy nhất để quyết định có nên tách test case. Điều quan trọng là sự gắn kết giữa mục tiêu, hành động, kết quả và nguồn yêu cầu.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học này làm rõ sự khác nhau giữa hành vi, bước thực hiện và assertion; cách chọn một hay nhiều assertion cho một hành vi; cách phân rã test case khi có nhiều kết quả; và cách đặt tên, truy vết, báo cáo để bộ kiểm thử dễ đọc và bảo trì.

## 1. Phân biệt hành vi, bước thực hiện và assertion

Ba khái niệm này liên quan nhưng không đồng nghĩa.

- **Hành vi (behavior):** điều hệ thống phải làm theo một mục tiêu hoặc quy tắc nghiệp vụ trong một điều kiện cụ thể.
- **Bước thực hiện (action/step):** thao tác hoặc sự kiện dùng để kích hoạt hành vi và đưa hệ thống vào tình huống cần kiểm tra.
- **Assertion:** một điều kiện kiểm tra cụ thể dùng để xác minh kết quả thực tế có đáp ứng kỳ vọng hay không.

Ví dụ, hành vi “áp dụng thành công mã miễn phí giao hàng cho đơn đủ điều kiện” có thể được kích hoạt bằng một hành động áp dụng mã. Hành vi đó tạo ra nhiều kết quả liên quan: mã được chấp nhận, phí giao hàng bằng 0, tổng tiền được tính lại và trạng thái áp dụng mã được lưu đúng. Mỗi kết quả có thể được xác minh bằng một assertion.

| Thành phần | Ví dụ |
|---|---|
| Hành vi | Áp dụng mã miễn phí giao hàng cho đơn đủ điều kiện |
| Điều kiện trước | Đơn trong phạm vi, đạt ngưỡng; mã còn hạn; khách hàng đủ điều kiện |
| Hành động | Gửi yêu cầu áp dụng mã `SHIPFREE` |
| Assertion 1 | Phản hồi cho biết mã được chấp nhận |
| Assertion 2 | Phí giao hàng của đơn bằng 0 |
| Assertion 3 | Tổng tiền được tính lại theo quy tắc đã xác nhận |
| Assertion 4 | Trạng thái mã áp dụng của đơn được lưu đúng |

Một assertion có thể kiểm tra một giá trị hoặc một quan hệ. Ví dụ, assertion “số lượng khả dụng bằng tồn thực tế trừ số lượng đang giữ” xác minh một bất biến, dù nó liên quan đến nhiều trường dữ liệu.

## 2. Hành vi là đơn vị mục tiêu của test case

Một test case nên có một mục tiêu hành vi chính đủ rõ để người đọc trả lời được: “Nếu thực hiện hành động này trong điều kiện đã nêu, hệ thống phải làm gì?”

Hành vi thường được diễn đạt bằng động từ nghiệp vụ và đối tượng chịu tác động:

- Chấp nhận một yêu cầu đặt chỗ còn hợp lệ.
- Từ chối giao dịch khi người dùng không có quyền.
- Tính phí theo bậc giá đã công bố.
- Hoàn trả số lượng đã giữ khi yêu cầu bị hủy.
- Tạo một giao dịch duy nhất khi nhận lại cùng yêu cầu theo khóa idempotency.

Các câu như “kiểm tra màn hình thanh toán” hoặc “chạy API đặt hàng” thường mô tả khu vực hoặc phương tiện thực thi, chưa nói rõ hành vi nào cần được xác minh.

### 2.1. Một hành vi có thể có nhiều biểu hiện

Hệ thống có thể thể hiện cùng một hành vi qua nhiều kênh. Ví dụ, khi từ chối một yêu cầu không có quyền, hệ thống có thể:

- Trả mã lỗi phù hợp qua API.
- Hiển thị thông báo từ chối cho người dùng.
- Giữ nguyên trạng thái đối tượng.
- Không tạo sự kiện nghiệp vụ tương ứng.
- Ghi nhận sự kiện kiểm toán theo chính sách.

Đây là các biểu hiện của cùng một quyết định từ chối nếu chúng cùng phục vụ quy tắc “người dùng không có quyền không thể thực hiện thao tác”. Có thể dùng nhiều assertion trong một test case để xác minh chúng, miễn là chúng cùng một mục tiêu và có điều kiện thực thi chung.

### 2.2. Một hành vi không nhất thiết tương ứng với một bước

Một hành vi có thể cần nhiều bước chuẩn bị hoặc thao tác. Ví dụ, để xác minh hủy đặt chỗ, người kiểm thử phải tạo đặt chỗ, xác nhận trạng thái đang hoạt động rồi gửi yêu cầu hủy. Những bước tạo dữ liệu và đưa đối tượng vào trạng thái cần thiết là tiền điều kiện của hành vi hủy.

Điều đó không có nghĩa test case phải gộp mọi hành vi trong quá trình chuẩn bị thành mục tiêu kiểm thử. Nếu việc tạo đặt chỗ chỉ là setup, có thể dùng fixture, API chuẩn bị dữ liệu hoặc bước setup riêng. Test case vẫn tập trung vào hành vi hủy và các kết quả của nó.

### 2.3. Một test case không nên có nhiều mục tiêu độc lập

Ví dụ một test case thực hiện lần lượt đăng nhập, cập nhật hồ sơ, đổi mật khẩu, tạo đơn hàng và yêu cầu hoàn tiền. Các hành vi này có mục tiêu, quy tắc và dữ liệu riêng. Nếu test thất bại ở bước đổi mật khẩu, những assertion về đơn hàng hoặc hoàn tiền có thể không bao giờ chạy; nếu thất bại ở cuối, khó xác định phần nào đã bị ảnh hưởng.

Nên tách thành test case riêng cho từng hành vi độc lập và chỉ giữ các bước setup cần thiết. Có thể dùng một kịch bản end-to-end cấp cao để kiểm tra hành trình xuyên suốt khi mục tiêu sản phẩm chính là hành trình đó; khi ấy phải nêu rõ mục tiêu chung và các điểm kiểm tra có liên quan.

## 3. Assertion là gì và cần kiểm tra điều gì?

Assertion là một mệnh đề có thể đánh giá được trên kết quả thực tế. Assertion tốt có expected value hoặc điều kiện rõ ràng, nguồn căn cứ và điểm quan sát phù hợp.

Một assertion thường trả lời bốn câu hỏi:

1. **Đối tượng nào được kiểm tra?** Phản hồi, trường dữ liệu, trạng thái, sự kiện hay quan hệ giữa các giá trị?
2. **Điều kiện mong đợi là gì?** Bằng, khác, thuộc tập hợp, nằm trong khoảng, tồn tại, không tồn tại hoặc thỏa mãn bất biến?
3. **Nguồn nào quy định điều kiện đó?** Acceptance criteria, quy tắc nghiệp vụ, hợp đồng hay bất biến đã xác nhận?
4. **Bằng chứng lấy từ đâu?** Phản hồi API, giao diện, trạng thái được truy vấn, sự kiện hoặc log hợp lệ?

Ví dụ assertion cụ thể:

| Assertion | Điều kiện mong đợi |
|---|---|
| `A1: response.status` | Bằng `200` theo hợp đồng API của thao tác thành công |
| `A2: response.body.applied` | Bằng `true` |
| `A3: order.shippingFee` | Bằng 0 VND |
| `A4: order.total` | Bằng tổng tiền được tính theo quy tắc và dữ liệu của test |
| `A5: appliedPromotion.code` | Bằng `SHIPFREE` trong trạng thái đơn đã lưu |

Các assertion trên là ví dụ. Nếu hợp đồng quy định mã HTTP hoặc tên trường khác, expected result phải theo hợp đồng đang có hiệu lực.

### 3.1. Assertion dương và assertion âm

Assertion dương xác minh điều phải xảy ra. Assertion âm xác minh điều không được xảy ra hoặc phải giữ nguyên.

Ví dụ khi người dùng không có quyền hủy đơn:

- Dương: phản hồi từ chối theo hợp đồng.
- Dương: thông báo phù hợp được hiển thị nếu yêu cầu quy định.
- Âm: trạng thái đơn không chuyển sang `CANCELLED`.
- Âm: không tạo sự kiện hủy đơn.
- Âm: không phát sinh hoàn tiền.

Assertion âm đặc biệt hữu ích với hành vi từ chối, giao dịch thất bại, thử lại hoặc các thao tác có tác động phụ. Cần xác định phạm vi và thời điểm quan sát. Ví dụ, “không tạo sự kiện” phải được kiểm tra trong khoảng hoặc điều kiện hoàn tất được hợp đồng quy định; không thể kết luận chỉ vì sự kiện chưa xuất hiện ngay lập tức trong một hệ thống bất đồng bộ.

### 3.2. Assertion giá trị và assertion quan hệ

Assertion giá trị kiểm tra một trường có bằng giá trị mong đợi hay không, ví dụ trạng thái đơn bằng `PAID`.

Assertion quan hệ kiểm tra nhiều giá trị có thỏa mãn quy tắc hay không, ví dụ:

\[
Q_{\text{available}} = Q_{\text{on hand}} - Q_{\text{reserved}}
\]

Quan hệ có thể mạnh hơn việc kiểm tra riêng từng trường vì nó xác minh tính nhất quán giữa dữ liệu. Khi cần, một test case có thể chứa cả assertion giá trị lẫn assertion quan hệ.

### 3.3. Assertion về trạng thái và tác động phụ

Sau một hành động nghiệp vụ, cần xác định những trạng thái nào phải thay đổi và những trạng thái nào phải giữ nguyên. Không nên mặc định mọi trường trong đối tượng phải được kiểm tra.

Chỉ đưa vào test case các tác động phụ có liên quan đến quy tắc đang xác minh, ví dụ tạo giao dịch, phát sự kiện hoặc gửi yêu cầu thông báo. Nếu kiểm tra mọi trường kỹ thuật không liên quan, test case sẽ dễ hỏng khi hệ thống thay đổi nội bộ dù hành vi nghiệp vụ vẫn đúng.

## 4. Khi nào một hành vi cần nhiều assertion?

Nhiều assertion phù hợp khi chúng cùng xác minh các phần của một kết quả nghiệp vụ và cần được đánh giá trong cùng điều kiện.

### 4.1. Một quyết định nghiệp vụ có nhiều kết quả bắt buộc

Ví dụ hành vi “thanh toán đơn hàng thành công” có thể yêu cầu:

1. Phản hồi thanh toán thể hiện thành công.
2. Giao dịch được tạo với mã định danh.
3. Trạng thái đơn hàng chuyển sang đã thanh toán.
4. Số tiền giao dịch khớp số tiền phải thu.
5. Sự kiện xác nhận được phát theo hợp đồng.

Nếu các kết quả này đều là một phần của acceptance criteria cho hành vi thanh toán, nhiều assertion trong cùng test case có thể giúp xác minh tính toàn vẹn của một giao dịch.

### 4.2. Cần xác minh cả kết quả và bất biến

Một yêu cầu giữ 2 sản phẩm có thể trả về thành công, nhưng test case cũng cần xác minh số lượng đang giữ tăng đúng 2 và số lượng khả dụng giảm tương ứng. Đây là các assertion liên kết bởi cùng một hành vi giữ hàng.

### 4.3. Cần xác minh các kênh biểu hiện của cùng một quyết định

Khi hệ thống từ chối yêu cầu, phản hồi API, thông báo giao diện và trạng thái dữ liệu có thể cùng cần được xác minh. Chúng là nhiều điểm quan sát của cùng quyết định nghiệp vụ, nếu được quy định trong cùng phạm vi.

### 4.4. Các assertion phải có quan hệ giải thích được

Trước khi thêm assertion, hãy hỏi: “Nếu assertion này thất bại, nó cho biết điều gì về hành vi đang kiểm tra?” Nếu câu trả lời không liên quan đến mục tiêu chính, assertion có thể thuộc test case khác.

Ví dụ, khi kiểm tra áp dụng mã miễn phí giao hàng, assertion về phí giao hàng và tổng tiền có liên quan. Assertion kiểm tra ảnh đại diện của khách hàng vẫn hiển thị đúng có thể thuộc một test case giao diện khác.

## 5. Khi nào cần tách test case?

Tách test case khi các hành vi có thể được thực hiện, thất bại hoặc thay đổi độc lập; có tiền điều kiện khác nhau; thuộc các quy tắc hoặc nguồn yêu cầu khác nhau; hoặc cần chẩn đoán riêng.

### 5.1. Hành vi khác nhau

“Áp dụng mã ưu đãi” và “gỡ mã ưu đãi” là hai hành vi khác nhau. Chúng có thể dùng cùng một đối tượng đơn hàng nhưng có sự kiện kích hoạt, điều kiện và kết quả riêng. Nên có test case riêng để kiểm tra mỗi hành vi.

### 5.2. Nhánh quyết định độc lập

Một test case cho “chấp nhận mã hợp lệ” và một test case cho “từ chối mã hết hạn” nên tách riêng. Cả hai đều liên quan mã ưu đãi nhưng xác minh nhánh quyết định khác nhau, dữ liệu đầu vào khác nhau và kết quả mong đợi khác nhau.

### 5.3. Tiền điều kiện hoặc môi trường khác nhau

Nếu một assertion cần tài khoản quản trị và assertion khác cần người dùng chưa xác thực, hai trường hợp có tiền điều kiện và quyền khác nhau. Gộp chúng sẽ khiến phần setup phức tạp và kết quả khó hiểu.

### 5.4. Assertion có thể chạy độc lập và thuộc mục tiêu riêng

Nếu hai assertion kiểm tra hai quy tắc không phụ thuộc nhau, hãy tách thành test case riêng. Điều này giúp chạy riêng, báo cáo riêng, phân tích nguyên nhân và gắn ưu tiên rủi ro chính xác hơn.

### 5.5. Tách theo tầng kiểm thử khi mục tiêu khác nhau

Một test case API có thể xác minh phản hồi và dữ liệu nghiệp vụ; một test case UI có thể xác minh cách thông báo được trình bày và khả năng truy cập. Hai test case có thể liên kết cùng acceptance criteria nhưng kiểm tra những khía cạnh khác nhau ở các tầng khác nhau.

## 6. Ví dụ xuyên suốt: áp dụng mã miễn phí giao hàng

Giả sử quy tắc đã được xác nhận:

- Mã `SHIPFREE` áp dụng cho địa chỉ giao hàng trong nước.
- Giá trị hàng đủ điều kiện sau giảm giá theo từng mặt hàng phải từ 300.000 đồng trở lên.
- Mã còn hiệu lực và khách hàng thuộc nhóm được phép.
- Khi được chấp nhận, phí giao hàng bằng 0 và tổng tiền được tính lại.
- Khi bị từ chối, phí giao hàng và trạng thái mã áp dụng của đơn giữ nguyên.

### 6.1. Một hành vi với nhiều assertion

<text weight="semibold">TC-SHIP-001 — Chấp nhận mã miễn phí giao hàng cho đơn đủ điều kiện</text>

**Mục tiêu hành vi:** Áp dụng thành công mã `SHIPFREE` cho một đơn hàng thỏa mãn tất cả điều kiện.

**Tiền điều kiện và dữ liệu:**

- Địa chỉ giao hàng trong nước.
- Giá trị hàng đủ điều kiện là 350.000 đồng.
- Mã `SHIPFREE` đang trong thời hạn hiệu lực.
- Khách hàng thuộc nhóm được phép.
- Phí giao hàng ban đầu là 25.000 đồng.
- Tổng tiền trước khi áp dụng mã là 375.000 đồng, giả sử không có khoản khác cần tính trong ví dụ.

**Hành động:** Gửi yêu cầu áp dụng mã `SHIPFREE` cho đơn hàng.

**Assertions:**

| ID | Điểm quan sát | Kết quả kỳ vọng | Vai trò |
|---|---|---|---|
| A1 | Kết quả áp dụng mã | Được chấp nhận | Xác minh quyết định nghiệp vụ |
| A2 | Phí giao hàng | 0 VND | Xác minh tác động trực tiếp |
| A3 | Tổng tiền đơn | 350.000 VND | Xác minh phép tính tổng trong giả định ví dụ |
| A4 | Mã áp dụng trên đơn đã lưu | `SHIPFREE` | Xác minh trạng thái được lưu |
| A5 | Phí giao hàng ban đầu và các dòng hàng | Dòng hàng giữ nguyên; chỉ phí giao hàng thay đổi theo quy tắc | Xác minh phạm vi tác động |

Năm assertion này cùng phục vụ một hành vi: áp dụng mã miễn phí giao hàng. Chúng có cùng tiền điều kiện, cùng hành động kích hoạt và cùng nguồn quy tắc. Nếu A1 đạt nhưng A2 hoặc A3 không đạt, hệ thống đã quyết định chấp nhận mã nhưng tính toán tác động không đúng.

### 6.2. Một hành vi từ chối với nhiều assertion âm

<text weight="semibold">TC-SHIP-002 — Từ chối mã khi giá trị hàng thấp hơn ngưỡng</text>

**Mục tiêu hành vi:** Từ chối mã khi giá trị hàng đủ điều kiện thấp hơn 300.000 đồng.

**Tiền điều kiện và dữ liệu:** Địa chỉ trong nước; giá trị hàng đủ điều kiện 299.999 đồng; mã còn hạn; khách hàng đủ điều kiện; phí giao hàng hiện tại 25.000 đồng.

**Hành động:** Gửi yêu cầu áp dụng mã `SHIPFREE`.

**Assertions:**

- A1: Mã bị từ chối theo quy tắc ngưỡng.
- A2: Phản hồi hoặc thông báo thể hiện lý do chưa đạt ngưỡng theo nội dung đã xác nhận.
- A3: Phí giao hàng vẫn là 25.000 đồng.
- A4: Đơn không ghi nhận `SHIPFREE` là mã đang áp dụng.
- A5: Tổng tiền không bị thay đổi bởi thao tác áp dụng mã thất bại.

Đây là một hành vi từ chối và các assertion xác minh cả phản hồi lẫn việc không phát sinh thay đổi ngoài ý muốn.

### 6.3. Tách test case cho hành vi gỡ mã

Khi mã đã được áp dụng, người dùng gỡ mã. Đây là hành vi khác với áp dụng mã và nên có test case riêng:

**TC-SHIP-003 — Gỡ mã đã áp dụng khỏi đơn hàng**

- **Tiền điều kiện:** Đơn đang có mã `SHIPFREE`; phí giao hàng đang bằng 0; các dòng hàng có giá trị xác định.
- **Hành động:** Gửi yêu cầu gỡ mã.
- **Assertions:** Mã không còn ở trạng thái áp dụng; phí giao hàng được tính lại theo quy tắc gốc; tổng tiền được tính lại; dữ liệu dòng hàng giữ nguyên.

TC-SHIP-001 và TC-SHIP-003 có thể dùng cùng đối tượng nghiệp vụ nhưng mục tiêu, hành động và chuyển đổi trạng thái khác nhau. Giữ chúng riêng giúp kết quả rõ và dễ tái sử dụng.

## 7. Cấu trúc test case và cách trình bày assertion

Một cấu trúc thực dụng cho test case gồm:

| Trường | Mục đích |
|---|---|
| Test Case ID | Định danh duy nhất và ổn định |
| Tên test case | Nêu hành vi và điều kiện quan trọng |
| Requirement / Rule ID | Liên kết đến yêu cầu hoặc quy tắc nguồn |
| Mục tiêu hành vi | Hành vi chính cần xác minh |
| Tiền điều kiện | Trạng thái, vai trò và cấu hình trước khi thực hiện |
| Dữ liệu kiểm thử | Giá trị cụ thể và dữ liệu liên quan |
| Bước thực hiện | Hành động theo trình tự cần thiết |
| Expected result | Kết quả tổng quát của hành vi |
| Assertion list | Các điều kiện kiểm tra cụ thể |
| Bằng chứng | Nơi lấy kết quả thực tế để đánh giá |
| Ưu tiên | Mức độ quan trọng theo rủi ro |

Mẫu assertion có thể dùng:

| Assertion ID | Điểm quan sát | Toán tử / điều kiện | Expected value | Nguồn |
|---|---|---|---|---|
| A1 | `order.status` | `equals` | `CONFIRMED` | AC-ORDER-01 |
| A2 | `order.total` | `equals` | 350.000 VND | BR-PRICE-02 |
| A3 | `order.items` | `unchanged` | Bằng dữ liệu trước thao tác | INV-ORDER-01 |

Mẫu này giúp người đọc hiểu assertion đang kiểm tra dữ liệu nào, so sánh bằng cách nào và căn cứ từ đâu. Với assertion phức tạp, ghi rõ công thức hoặc điều kiện thay vì đặt một expected value không giải thích được.

## 8. Nhóm assertion và quản lý thứ tự kiểm tra

Khi một test case có nhiều assertion, hãy nhóm theo điểm quan sát hoặc ý nghĩa nghiệp vụ để dễ đọc. Ví dụ:

1. **Phản hồi:** mã kết quả, cấu trúc và dữ liệu trả về.
2. **Trạng thái nghiệp vụ:** trạng thái đơn, giao dịch hoặc đối tượng.
3. **Tính toán:** số tiền, số lượng hoặc giá trị được suy ra.
4. **Tác động phụ:** sự kiện, thông báo hoặc lời gọi dependency.
5. **Bất biến và dữ liệu giữ nguyên:** quan hệ dữ liệu và điều không được xảy ra.

Không có thứ tự chung bắt buộc cho mọi assertion. Thường nên kiểm tra phản hồi cơ bản trước để phát hiện lỗi sớm, sau đó xác minh trạng thái đã lưu và tác động phụ. Tuy nhiên, nếu assertion sau cần dữ liệu được tạo bởi thao tác, phải chờ đến khi điều kiện hoàn tất theo hợp đồng.

### 8.1. Assertion độc lập và assertion phụ thuộc

Assertion độc lập có thể đánh giá từ cùng một trạng thái hoặc bằng chứng mà không cần kết quả của assertion khác. Assertion phụ thuộc cần kết quả hoặc dữ liệu được xác lập trước đó.

Ví dụ:

- Kiểm tra phản hồi có chứa mã đơn và kiểm tra trạng thái đơn đã lưu có thể là hai assertion độc lập về mặt đánh giá, dù cùng thuộc một hành vi.
- Kiểm tra tổng tiền cuối cùng có thể phụ thuộc vào việc xác định đơn đã được cập nhật xong.

Nếu một assertion nền tảng thất bại, không nên tiếp tục truy vấn theo cách tạo ra lỗi dây chuyền hoặc kết luận sai. Framework cần báo rõ assertion nào bị bỏ qua vì điều kiện trước không đạt.

### 8.2. Tránh assertion dễ hỏng

Assertion nên kiểm tra hợp đồng và hành vi được yêu cầu, không phụ thuộc vào chi tiết nội bộ không ổn định. Ví dụ, nếu yêu cầu chỉ nói đơn được xác nhận và tổng tiền đúng, không nên khẳng định tên biến nội bộ, thứ tự gọi hàm riêng tư hoặc cấu trúc bảng lưu trữ cụ thể.

Chi tiết nội bộ chỉ nên được kiểm tra khi nó là một phần của hợp đồng, bất biến dữ liệu hoặc yêu cầu kỹ thuật đã được phê duyệt và có thể quan sát trong tầng kiểm thử phù hợp.

## 9. Assertion trong hệ thống bất đồng bộ

Với xử lý bất đồng bộ, phản hồi ban đầu có thể chỉ xác nhận đã nhận yêu cầu. Khi đó, assertion phải phân biệt trạng thái tiếp nhận và kết quả nghiệp vụ cuối cùng.

Ví dụ, sau khi tạo đơn:

- A1: API trả mã yêu cầu và trạng thái `ACCEPTED` theo hợp đồng.
- A2: sau khi xử lý hoàn tất, đơn chuyển sang trạng thái `CONFIRMED` nếu các điều kiện nghiệp vụ đạt.
- A3: sự kiện xác nhận được phát với đúng mã đơn.
- A4: không tạo đơn trùng khi yêu cầu được gửi lại theo khóa idempotency đã quy định.

Không dùng assertion “sự kiện đã xuất hiện ngay lập tức” nếu hợp đồng cho phép phát sự kiện trễ. Xác định điều kiện chờ, thời hạn và cách truy vấn kết quả. Nếu hết thời hạn mà chưa có bằng chứng, phân biệt timeout kiểm thử với kết quả nghiệp vụ thất bại.

## 10. Đặt tên, truy vết và báo cáo kết quả

### 10.1. Đặt tên theo hành vi

Tên test case nên nêu hành vi và điều kiện quan trọng, ví dụ:

- `TC-SHIP-001 — Chấp nhận mã khi đơn đạt ngưỡng và mọi điều kiện đều hợp lệ`.
- `TC-SHIP-002 — Từ chối mã khi giá trị hàng thấp hơn ngưỡng`.
- `TC-SHIP-003 — Gỡ mã đã áp dụng và tính lại phí giao hàng`.

Tên assertion nên nêu đối tượng và điều kiện:

- `A1 — Kết quả áp dụng mã là ACCEPTED`.
- `A2 — Phí giao hàng bằng 0 VND`.
- `A3 — Tổng tiền khớp công thức đã xác nhận`.

Tránh tên như `Test1`, `Check UI`, `Verify response` vì chúng không nói rõ hành vi hoặc kết quả cần xác minh.

### 10.2. Truy vết hai chiều

Một hành vi có thể liên kết với nhiều yêu cầu và nhiều assertion. Ngược lại, một yêu cầu có thể cần nhiều test case cho các nhánh khác nhau.

| Requirement | Hành vi | Test case | Assertions |
|---|---|---|---|
| AC-SHIP-01 | Áp dụng mã khi đủ điều kiện | TC-SHIP-001 | A1–A5 |
| AC-SHIP-02 | Từ chối mã khi không đạt ngưỡng | TC-SHIP-002 | A1–A5 |
| AC-SHIP-03 | Gỡ mã đang áp dụng | TC-SHIP-003 | A1–A4 |

Các mã là ví dụ. Trong dự án thực tế, dùng mã yêu cầu và quy tắc nguồn đã được phê duyệt. Truy vết giúp nhóm biết assertion nào bị ảnh hưởng khi quy tắc thay đổi và phát hiện yêu cầu chưa có test case.

### 10.3. Báo cáo lỗi ở mức assertion

Khi test case thất bại, báo cáo nên cho biết assertion nào không đạt và actual value là gì. Ví dụ:

| Assertion | Expected | Actual | Kết quả |
|---|---|---|---|
| A1 — Mã được chấp nhận | `ACCEPTED` | `ACCEPTED` | PASS |
| A2 — Phí giao hàng | 0 VND | 25.000 VND | FAIL |
| A3 — Tổng tiền | 350.000 VND | 375.000 VND | FAIL |
| A4 — Mã được lưu | `SHIPFREE` | `SHIPFREE` | PASS |

Trong ví dụ, hành vi được hệ thống chấp nhận và mã được lưu, nhưng tác động miễn phí giao hàng không xảy ra. Báo cáo chi tiết giúp xác định khu vực lỗi nhanh hơn so với kết luận chung “test case thất bại”.

Nếu assertion đầu tiên thất bại và các assertion sau không thể đánh giá hợp lệ, ghi chúng là `SKIPPED` hoặc trạng thái tương đương, kèm lý do. Không đánh dấu chúng là PASS chỉ vì không chạy đến.

## 11. Lỗi thường gặp khi tổ chức assertion

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Mặc định một test case chỉ được có một assertion | Bỏ sót trạng thái, dữ liệu hoặc tác động phụ của cùng hành vi | Dùng nhiều assertion khi chúng cùng mục tiêu và nguồn quy tắc |
| Gộp nhiều hành vi độc lập vào một test case | Khó chẩn đoán lỗi và tái sử dụng setup | Tách theo mục tiêu hành vi và nhánh quyết định |
| Assertion quá chung như “thành công” | Không thể xác định chính xác điều gì đúng hoặc sai | Nêu trường, giá trị, trạng thái và nguồn oracle |
| Assertion kiểm tra chi tiết nội bộ không liên quan | Test dễ hỏng khi refactor | Chỉ kiểm tra hợp đồng và thuộc tính cần bảo đảm |
| Chỉ kiểm tra phản hồi mà không kiểm tra trạng thái | Bỏ sót lỗi lưu dữ liệu hoặc tác động phụ | Bổ sung assertion trạng thái khi yêu cầu cần |
| Không kiểm tra điều phải giữ nguyên | Bỏ sót tác động ngoài ý muốn khi từ chối | Thêm assertion âm có phạm vi và thời điểm rõ |
| Assertion bất đồng bộ chạy quá sớm | Kết quả chập chờn hoặc kết luận sai | Chờ điều kiện hoàn tất theo hợp đồng |
| Không phân biệt FAIL và SKIPPED | Báo cáo gây hiểu nhầm độ bao phủ | Ghi trạng thái và nguyên nhân cho từng assertion |
| Assertion không có nguồn | Không biết vì sao điều kiện được xem là đúng | Gắn requirement ID, rule ID hoặc invariant ID |

## 12. Checklist trước khi chốt test case

- [ ] Test case có một mục tiêu hành vi chính được diễn đạt rõ.
- [ ] Tiền điều kiện và dữ liệu đủ để tái tạo tình huống.
- [ ] Hành động kích hoạt đúng hành vi cần xác minh.
- [ ] Mỗi assertion có đối tượng, điều kiện mong đợi và nguồn căn cứ.
- [ ] Nhiều assertion trong cùng test case có liên quan đến một mục tiêu hành vi.
- [ ] Cả kết quả dương và điều kiện giữ nguyên quan trọng đã được xem xét.
- [ ] Các hành vi độc lập hoặc nhánh có mục tiêu riêng đã được tách phù hợp.
- [ ] Assertion kiểm tra hành vi và hợp đồng thay vì chi tiết nội bộ không cần thiết.
- [ ] Assertion bất đồng bộ có điều kiện hoàn tất và thời hạn chờ phù hợp.
- [ ] Kết quả thực tế có thể được thu thập từ nguồn bằng chứng hợp lệ.
- [ ] Báo cáo có trạng thái riêng cho PASS, FAIL và SKIPPED nếu cần.
- [ ] Test case và assertion có liên kết truy vết đến yêu cầu hoặc quy tắc nguồn.

Một test case tốt tập trung vào một hành vi có ý nghĩa. Số assertion được chọn theo những kết quả cần xác minh để chứng minh hành vi đó. Khi nhiều assertion cùng làm rõ một quyết định nghiệp vụ, giữ chúng trong cùng test case giúp thấy được tính toàn vẹn của kết quả; khi mục tiêu hoặc quy tắc tách biệt, chia thành test case riêng để dễ thực thi, chẩn đoán và truy vết.
