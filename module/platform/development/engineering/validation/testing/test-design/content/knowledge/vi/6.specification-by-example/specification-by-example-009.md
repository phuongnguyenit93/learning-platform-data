# Cập nhật ví dụ khi yêu cầu hoặc cách hiểu nghiệp vụ thay đổi

Đặc tả bằng ví dụ giúp nhóm diễn đạt quy tắc nghiệp vụ qua những tình huống cụ thể có đầu vào, hành động và kết quả mong đợi. Các ví dụ tốt làm rõ cách hiểu chung giữa người dùng nghiệp vụ, nhà phân tích, lập trình viên và người kiểm thử. Khi yêu cầu thay đổi hoặc nhóm phát hiện cách hiểu ban đầu chưa chính xác, các ví dụ cũng phải được xem xét và cập nhật có kiểm soát.

Nếu chỉ sửa câu mô tả yêu cầu mà không xem lại ví dụ, tài liệu có thể chứa những quy tắc mâu thuẫn. Nếu chỉ sửa test tự động để chúng chạy qua mà không xác nhận thay đổi nghiệp vụ, nhóm có thể vô tình hợp thức hóa lỗi. Việc duy trì đặc tả bằng ví dụ cần giữ được mối liên hệ giữa quyết định nghiệp vụ, ví dụ minh họa, test case, bằng chứng và phiên bản triển khai.

Sau bài học, người học có thể:

- Nhận biết khi nào ví dụ cần cập nhật do yêu cầu thay đổi hoặc cách hiểu nghiệp vụ được làm rõ.
- Phân tích phạm vi ảnh hưởng của thay đổi tới quy tắc, ví dụ, dữ liệu, test case và tài liệu liên quan.
- Viết lại ví dụ theo cấu trúc Given/When/Then hoặc bảng ví dụ với kết quả mong đợi rõ ràng.
- Xử lý ví dụ cũ, ví dụ mới, trường hợp biên và các quy tắc có thể mâu thuẫn.
- Phối hợp xác nhận thay đổi với người sở hữu nghiệp vụ và nhóm phát triển.
- Duy trì đặc tả có thể truy vết, có lịch sử và có thể thực thi tự động khi phù hợp.

## 1. Vì sao phải cập nhật ví dụ?

Đặc tả bằng ví dụ (Specification by Example) sử dụng các tình huống cụ thể để mô tả quy tắc và làm rõ điều gì được xem là hành vi đúng. Ví dụ thường được viết dưới dạng bảng, kịch bản hoặc cặp đầu vào-kết quả. Khi được nhóm thống nhất, chúng có thể trở thành tiêu chí chấp nhận, dữ liệu kiểm thử và tài liệu sống của sản phẩm.

Ví dụ không phải hình minh họa tùy chọn nằm ngoài yêu cầu. Mỗi ví dụ đang thể hiện một cách hiểu về quy tắc. Nếu cách hiểu thay đổi, ví dụ cũ có thể không còn đúng, không còn đủ hoặc dẫn đến kết luận sai.

Có hai tình huống phổ biến:

- **Yêu cầu thay đổi:** chủ sở hữu nghiệp vụ quyết định một chính sách mới, chẳng hạn ngưỡng miễn phí giao hàng thay đổi từ 500.000 đồng lên 600.000 đồng.
- **Cách hiểu nghiệp vụ thay đổi hoặc được làm rõ:** câu chữ ban đầu vẫn giữ nguyên nhưng nhóm phát hiện các bên đang hiểu khác nhau, chẳng hạn “tổng đơn hàng” có bao gồm phí giao hàng, thuế hoặc giá trị thẻ quà tặng hay không.

Hai tình huống này đều có thể làm thay đổi kết quả mong đợi. Cần ghi nhận nguồn gốc của thay đổi để người đọc biết đó là quyết định nghiệp vụ mới hay sự hiệu chỉnh một cách hiểu trước đây.

### 1.1. Ví dụ giữ cho nhóm cùng hiểu một quy tắc

Giả sử quy tắc ban đầu viết: “Đơn hàng từ 500.000 đồng được miễn phí giao hàng.” Câu này chưa cho biết:

- Ngưỡng 500.000 đồng có bao gồm chính xác giá trị bằng ngưỡng không?
- Tổng tiền được tính trước hay sau khi áp dụng mã giảm giá?
- Phí giao hàng và thuế có được tính vào ngưỡng không?
- Thẻ quà tặng có được tính như một sản phẩm hàng hóa không?
- Đơn bị hủy hoặc thanh toán thất bại có được giữ quyền miễn phí không?

Một ví dụ cụ thể có thể phơi bày những câu hỏi đó. Nếu một người cho rằng đơn 500.000 đồng được miễn phí, người khác cho rằng phải lớn hơn 500.000 đồng, sự khác biệt cần được giải quyết trước khi test có thể trở thành tiêu chí chấp nhận đáng tin cậy.

### 1.2. Dấu hiệu cho thấy ví dụ cần được xem lại

- Người dùng nghiệp vụ đưa ra một trường hợp thực tế nhưng ví dụ hiện tại không thể xác định kết quả.
- Hai vai trò khác nhau diễn giải cùng một câu yêu cầu theo hai cách.
- Test tự động và tài liệu nghiệp vụ đưa ra kết quả mong đợi khác nhau.
- Một lỗi được phát hiện cho thấy thiếu điều kiện, ngoại lệ hoặc ranh giới.
- Chính sách, luật, hợp đồng tích hợp hoặc quy trình vận hành thay đổi.
- Dữ liệu hoặc sản phẩm mới làm xuất hiện một lớp đầu vào chưa được mô tả.
- Một ví dụ cũ không còn phản ánh cách người dùng thực sự thao tác.

Không phải mọi thay đổi mã đều đòi hỏi thay đổi ví dụ. Nếu nhóm chỉ tái cấu trúc nội bộ mà hành vi được cam kết không đổi, ví dụ nghiệp vụ thường vẫn giữ nguyên. Cần cập nhật ví dụ khi quy tắc hoặc cách hiểu về hành vi thay đổi.

## 2. Phân biệt thay đổi yêu cầu và làm rõ cách hiểu

Trước khi sửa ví dụ, hãy xác định chính xác điều gì đã thay đổi. Điều này giúp nhóm không nhầm một quyết định sản phẩm mới với việc sửa một hiểu lầm trước đây.

| Loại thay đổi | Mô tả | Cách ghi nhận |
|---|---|---|
| Thay đổi chính sách | Chủ sở hữu nghiệp vụ quyết định hành vi mới | Ghi quyết định, ngày hiệu lực, người phê duyệt và phạm vi áp dụng |
| Làm rõ điểm mơ hồ | Yêu cầu cũ chưa xác định đủ điều kiện hoặc kết quả | Ghi câu hỏi, cách hiểu được thống nhất và lý do |
| Sửa lỗi đặc tả | Ví dụ hoặc mô tả trước đó không khớp với quy tắc đã được phê duyệt | Ghi ví dụ sai, căn cứ sửa và các test chịu ảnh hưởng |
| Thêm trường hợp mới | Sản phẩm hỗ trợ thêm loại dữ liệu, vai trò hoặc luồng sử dụng | Ghi lớp mới và quan hệ với quy tắc hiện có |
| Thay đổi kỹ thuật không đổi hành vi | Mã, kiến trúc hoặc thư viện thay đổi nhưng hợp đồng hành vi giữ nguyên | Cập nhật test cấu trúc nếu cần; không tự đổi quy tắc nghiệp vụ |

Một quyết định thay đổi nên trả lời ít nhất: ai yêu cầu, vì sao thay đổi, bắt đầu có hiệu lực khi nào, áp dụng cho đối tượng nào, có ảnh hưởng dữ liệu hiện có không và hành vi cũ được xử lý ra sao.

### 2.1. Không biến giả định thành yêu cầu

Khi phát hiện điểm chưa rõ, người kiểm thử có thể đưa ra giả thuyết và ví dụ để minh họa hậu quả của từng cách hiểu. Tuy nhiên, giả thuyết chưa được xác nhận không nên được ghi như quy tắc chính thức.

Ví dụ:

> Câu hỏi: “Tổng đơn hàng” dùng để xét miễn phí giao hàng được tính trước hay sau mã giảm giá?

Hai cách hiểu có thể dẫn đến kết quả khác nhau:

| Giá trị hàng trước giảm giá | Mã giảm giá | Tính trước giảm giá | Tính sau giảm giá |
|---:|---:|---:|---:|
| 520.000 đồng | 30.000 đồng | Đủ ngưỡng | Không đủ ngưỡng |

Ví dụ này giúp người sở hữu nghiệp vụ thấy rõ tác động của quyết định. Người kiểm thử ghi nhận trạng thái “đang chờ xác nhận” cho đến khi có câu trả lời, thay vì chọn một cách hiểu thuận tiện rồi đưa vào test như sự thật.

### 2.2. Ghi rõ nguồn và thời điểm có hiệu lực

Nếu một chính sách mới chỉ áp dụng từ ngày nhất định, ví dụ cần thể hiện thời điểm hoặc phiên bản chính sách. Đơn hàng tạo trước ngày hiệu lực có thể tiếp tục theo quy tắc cũ, trong khi đơn hàng mới áp dụng quy tắc mới. Đây là một quy tắc nghiệp vụ về thời gian, không phải khác biệt ngẫu nhiên của môi trường test.

Khi yêu cầu áp dụng hồi tố, cần ghi rõ dữ liệu lịch sử có được tính lại hay không. Không nên suy ra việc tính lại dữ liệu cũ chỉ từ câu “chính sách mới có hiệu lực từ hôm nay”.

## 3. Quy trình cập nhật ví dụ có kiểm soát

Một thay đổi nên đi qua các bước có thể truy vết từ yêu cầu đến test. Quy trình sau có thể áp dụng cho một user story, quy tắc hoặc luồng nghiệp vụ.

1. **Tiếp nhận thay đổi:** ghi nội dung yêu cầu mới, lỗi đặc tả hoặc câu hỏi vừa được làm rõ; xác định nguồn và người đề xuất.
2. **Xác định quy tắc bị ảnh hưởng:** tìm các điều kiện, ngoại lệ, trạng thái, ngưỡng và kết quả liên quan.
3. **Phân tích tác động:** xác định ví dụ, test case, dữ liệu, API, tài liệu và quy trình nào cần xem lại.
4. **Thảo luận ví dụ:** chuẩn bị trường hợp chính, trường hợp biên, trường hợp bị từ chối và trường hợp cũ có thể đổi kết quả.
5. **Xác nhận nghiệp vụ:** thống nhất kết quả mong đợi, ngày hiệu lực, phạm vi và cách xử lý dữ liệu cũ.
6. **Cập nhật đặc tả:** sửa quy tắc và ví dụ liên quan trong cùng một thay đổi có thể xem xét.
7. **Cập nhật test:** sửa hoặc thêm test chấp nhận, test hồi quy và dữ liệu kiểm thử tương ứng.
8. **Đối chiếu triển khai:** chạy test để xác định hệ thống đã thực hiện quy tắc mới chưa; phân biệt lỗi triển khai với lỗi đặc tả.
9. **Rà soát và phê duyệt:** người có thẩm quyền xác nhận ví dụ phản ánh đúng quyết định.
10. **Lưu lịch sử:** ghi phiên bản, lý do, người xác nhận và liên kết tới thay đổi hoặc lỗi liên quan.

Không nên sửa test tự động trước khi biết kết quả mong đợi mới đã được thống nhất hay chưa. Nếu test đang thất bại sau một thay đổi, trước tiên xác định test thất bại vì triển khai sai, vì đặc tả thay đổi hay vì test đang dùng dữ liệu không còn phù hợp.

## 4. Phân tích tác động trước khi sửa

Một thay đổi nhỏ trong câu chữ có thể ảnh hưởng nhiều ví dụ. Phân tích tác động giúp tìm cả trường hợp trực tiếp và những trường hợp phụ thuộc vào quy tắc đó.

### 4.1. Các chiều cần rà soát

| Chiều ảnh hưởng | Câu hỏi cần đặt ra | Ví dụ cần xem lại |
|---|---|---|
| Đầu vào | Có lớp dữ liệu mới hoặc miền giá trị thay đổi không? | Giá trị rỗng, mã mới, loại khách hàng mới |
| Điều kiện | Dấu so sánh, thứ tự kiểm tra hoặc điều kiện kết hợp có đổi không? | Ngay dưới, đúng tại và ngay trên ngưỡng |
| Kết quả | Hành động, thông báo hoặc giá trị trả về có đổi không? | Phí, chiết khấu, mã lỗi, trạng thái |
| Trạng thái | Có trạng thái hoặc chuyển tiếp mới không? | Đang chờ, hết hạn, bị hủy, được khôi phục |
| Thời gian | Ngày hiệu lực, thời hạn hoặc múi giờ có thay đổi không? | Trước, tại và sau mốc hiệu lực |
| Vai trò và quyền | Nhóm người dùng được phép thực hiện có thay đổi không? | Khách thường, thành viên, quản trị viên |
| Tích hợp | Hợp đồng hoặc sự kiện giữa các hệ thống có thay đổi không? | Payload, mã trạng thái, thông báo lặp |
| Dữ liệu hiện có | Dữ liệu cũ được giữ nguyên, chuyển đổi hay tính lại? | Đơn hàng tạo trước ngày chính sách mới |
| Ngoại lệ | Có thêm hoặc bỏ trường hợp bị từ chối không? | Đơn hủy, mã hết hạn, giao dịch hoàn tiền |

### 4.2. Truy vết từ quy tắc tới ví dụ

Mỗi quy tắc quan trọng nên có ID ổn định. Ví dụ cũng nên có ID hoặc tên duy nhất để tìm được khi quy tắc thay đổi.

| ID quy tắc | Nội dung | Ví dụ liên quan | Test liên quan |
|---|---|---|---|
| SHIP-01 | Đơn đạt ngưỡng được miễn phí giao hàng | EX-SHIP-01 đến EX-SHIP-07 | TC-SHIP-001 đến TC-SHIP-007 |
| SHIP-02 | Cơ sở tính ngưỡng loại trừ phí giao hàng | EX-SHIP-07 | TC-SHIP-007 |
| SHIP-03 | Mã giảm giá được trừ trước khi xét ngưỡng | EX-SHIP-02, EX-SHIP-03, EX-SHIP-04 | TC-SHIP-003, TC-SHIP-005, TC-SHIP-006 |
| SHIP-04 | Mặt hàng thẻ quà tặng được mua không được tính vào giá trị đủ điều kiện | EX-SHIP-05 | TC-SHIP-006 |

Khi SHIP-03 thay đổi, nhóm có thể tìm ngay những ví dụ và test trực tiếp phụ thuộc vào quy tắc. Nếu một ví dụ liên quan nhiều quy tắc, cần ghi đủ liên kết để không bỏ sót tác động chéo.

### 4.3. Xác định mức độ thay đổi của từng ví dụ

Mỗi ví dụ được rà soát có thể được phân loại:

- **Giữ nguyên:** kết quả và ý nghĩa vẫn đúng theo quy tắc mới.
- **Cập nhật:** đầu vào hoặc kết quả mong đợi cần thay đổi.
- **Bổ sung:** ví dụ hiện tại chưa thể hiện lớp dữ liệu hoặc điều kiện mới.
- **Ngừng dùng:** ví dụ không còn thuộc phạm vi hoặc mô tả chính sách đã bị loại bỏ.
- **Chờ xác nhận:** chưa đủ căn cứ để quyết định kết quả.

Việc phân loại này hữu ích trong review thay đổi. Không nên xóa ngay ví dụ cũ chỉ vì nó không còn là hành vi hiện tại; ví dụ đó có thể cần được giữ trong lịch sử hoặc dùng để kiểm tra phiên bản chính sách cũ.

## 5. Cập nhật ví dụ bằng Given/When/Then

Given/When/Then giúp mô tả điều kiện ban đầu, sự kiện và kết quả quan sát được. Cấu trúc này đặc biệt hữu ích khi thay đổi làm ảnh hưởng tới một luồng nghiệp vụ.

- **Given (Cho trước):** trạng thái, dữ liệu và điều kiện ban đầu.
- **When (Khi):** hành động hoặc sự kiện được thực hiện.
- **Then (Thì):** kết quả và trạng thái mong đợi.
- **And (Và):** thêm điều kiện hoặc kết quả cùng cấp để làm rõ kịch bản.

Ví dụ ban đầu:

```gherkin
Feature: Miễn phí giao hàng

Scenario: Đơn hàng đạt ngưỡng được miễn phí giao hàng
  Given đơn hàng có tổng tiền hàng là 520000 đồng
  When hệ thống tính phí giao hàng
  Then phí giao hàng bằng 0 đồng
```

Kịch bản này chỉ có ý nghĩa nếu nhóm đã thống nhất “tổng tiền hàng” được tính như thế nào. Nếu chưa xác định việc áp dụng mã giảm giá, ví dụ cần được bổ sung để làm rõ.

### 5.1. Dùng Scenario Outline khi nhiều dữ liệu cùng kiểm tra một quy tắc

Khi cùng một hành vi được kiểm tra với nhiều bộ dữ liệu, Scenario Outline giúp thể hiện các trường hợp trong một bảng:

```gherkin
Feature: Miễn phí giao hàng theo giá trị đủ điều kiện

Scenario Outline: Xét ngưỡng miễn phí giao hàng
  Given giá trị đủ điều kiện sau giảm giá của đơn hàng là <eligible_total_after_discount> đồng
  When hệ thống tính phí giao hàng
  Then phí giao hàng là <shipping_fee> đồng

Examples:
  | eligible_total_after_discount | shipping_fee |
  | 499999                        | 30000        |
  | 500000                        | 0            |
  | 500001                        | 0            |
```

Scenario Outline không làm rõ quy tắc nếu tên cột hoặc dữ liệu không giải thích được ý nghĩa nghiệp vụ. Hãy dùng tên có nghĩa như `eligible_total_after_discount`, thay vì `value1` hoặc `input`. Nếu kết quả phụ thuộc vào nhiều điều kiện, bảng ví dụ cần có đủ cột để người đọc hiểu vì sao kết quả thay đổi.

### 5.2. Ví dụ phải thể hiện cả trường hợp được phép và bị từ chối

Khi cập nhật một quy tắc, không chỉ thêm ví dụ thành công. Cần xem xét:

- Trường hợp thỏa mãn quy tắc mới.
- Trường hợp ngay dưới hoặc ngoài phạm vi.
- Trường hợp ở đúng ranh giới.
- Trường hợp trước đây được chấp nhận nhưng nay bị từ chối.
- Trường hợp trước đây bị từ chối nhưng nay được chấp nhận.
- Trường hợp ngoại lệ hoặc dữ liệu không hợp lệ.

Những ví dụ “đổi kết quả” thường có giá trị cao vì chúng xác nhận nhóm đã hiểu tác động thực sự của thay đổi.

## 6. Ví dụ xuyên suốt: thay đổi quy tắc miễn phí giao hàng

Xét một chính sách minh họa ban đầu: “Đơn hàng có tổng tiền hàng từ 500.000 đồng được miễn phí giao hàng.” Sau khi thảo luận, nhóm xác nhận cách tính hiện tại là dùng tổng tiền hàng trước mã giảm giá. Một thời gian sau, chủ sở hữu nghiệp vụ quyết định thay đổi: ngưỡng phải được xét trên giá trị hàng đủ điều kiện sau khi trừ mã giảm giá; phí giao hàng không thuộc cơ sở tính; thẻ quà tặng không được tính vào giá trị hàng đủ điều kiện.

Đây là thay đổi nghiệp vụ có chủ đích. Ví dụ cũ cần được đánh giá lại theo chính sách mới.

### 6.1. Ghi quy tắc mới một cách rõ ràng

Để minh họa, giả sử chính sách mới được xác nhận như sau:

1. Giá trị đủ điều kiện là tổng giá bán các sản phẩm đủ điều kiện sau khi áp dụng giảm giá sản phẩm và mã giảm giá cho đơn.
2. Mặt hàng thẻ quà tặng được mua trong đơn và phí giao hàng không được tính vào giá trị đủ điều kiện.
3. Trong các ví dụ, toàn bộ mã giảm giá đơn hàng được trừ vào giá trị sản phẩm đủ điều kiện.
4. Đơn hàng được miễn phí giao hàng khi giá trị đủ điều kiện lớn hơn hoặc bằng 500.000 đồng.
5. Nếu giá trị đủ điều kiện thấp hơn 500.000 đồng, phí giao hàng là 30.000 đồng.
6. Không có thuế hoặc khoản phí khác trong ví dụ.

Việc nêu rõ từng thành phần giúp tránh cách hiểu “tổng tiền” có thể bao gồm mọi khoản trong hóa đơn.

### 6.2. Cập nhật tập ví dụ

| ID | Giá trị sản phẩm đủ điều kiện trước giảm giá | Giảm giá sản phẩm | Mã giảm giá đơn hàng | Mặt hàng thẻ quà tặng được mua | Giá trị đủ điều kiện sau giảm giá | Phí giao hàng | Tổng hóa đơn minh họa |
|---|---:|---:|---:|---:|---:|---:|---:|
| EX-SHIP-01 | 520.000 | 0 | 0 | 0 | 520.000 | 0 | 520.000 |
| EX-SHIP-02 | 530.000 | 0 | 30.000 | 0 | 500.000 | 0 | 500.000 |
| EX-SHIP-03 | 529.999 | 0 | 30.000 | 0 | 499.999 | 30.000 | 529.999 |
| EX-SHIP-04 | 500.000 | 0 | 1 | 0 | 499.999 | 30.000 | 529.999 |
| EX-SHIP-05 | 480.000 | 0 | 0 | 50.000 | 480.000 | 30.000 | 560.000 |
| EX-SHIP-06 | 500.000 | 0 | 0 | 0 | 500.000 | 0 | 500.000 |
| EX-SHIP-07 | 480.000 | 0 | 0 | 0 | 480.000 | 30.000 | 510.000 |

Các giá trị trong bảng là đồng Việt Nam. Cột thẻ quà tặng biểu thị một mặt hàng thẻ quà tặng được mua trong đơn, không phải phương thức thanh toán bằng thẻ quà tặng. Tổng hóa đơn minh họa được tính bằng giá trị đủ điều kiện sau giảm giá cộng giá trị mặt hàng thẻ quà tặng và phí giao hàng; đây chỉ là tổng để quan sát, không phải cơ sở xét ngưỡng. EX-SHIP-05 cho thấy mặt hàng thẻ quà tặng không làm tăng giá trị đủ điều kiện. EX-SHIP-07 cho thấy dù tổng hóa đơn sau phí giao hàng vượt 500.000 đồng, giá trị đủ điều kiện vẫn chỉ là 480.000 đồng nên phí giao hàng không được tự cộng ngược vào ngưỡng. EX-SHIP-02 và EX-SHIP-03 kiểm tra ngay tại và ngay dưới ngưỡng. EX-SHIP-04 cho thấy mã giảm giá có thể làm đơn hàng rơi xuống dưới ngưỡng.

### 6.3. So sánh ví dụ cũ và mới

Trước thay đổi, EX-SHIP-04 có thể được hiểu là đủ điều kiện vì tổng tiền hàng trước mã là 500.000 đồng. Theo quy tắc mới, giá trị sau mã là 499.999 đồng nên phải trả phí giao hàng. Đây là một trường hợp đổi kết quả cần được ghi nhận rõ trong quyết định thay đổi.

| Tình huống | Cách tính cũ | Cách tính mới | Kết quả thay đổi? |
|---|---|---|---|
| Hàng 500.000 đồng, mã giảm 1 đồng | Đủ ngưỡng trước giảm giá | Còn 499.999 đồng sau giảm giá | Có |
| Hàng 530.000 đồng, mã giảm 30.000 đồng | Đủ ngưỡng trước giảm giá | Đúng 500.000 đồng sau giảm giá | Không đổi kết quả miễn phí |
| Hàng 480.000 đồng, thẻ quà tặng 50.000 đồng | Có thể bị tính thành 530.000 đồng nếu hiểu tổng đơn gồm thẻ | Chỉ tính 480.000 đồng hàng đủ điều kiện | Có nếu cách hiểu cũ đã tính thẻ |

Nếu ví dụ cũ chưa từng xác định cách tính thẻ quà tặng, không nên khẳng định hệ thống cũ chắc chắn đã tính thẻ. Hãy ghi đó là điểm chưa rõ được chính sách mới làm sáng tỏ.

### 6.4. Cập nhật kịch bản Given/When/Then

```gherkin
Feature: Miễn phí giao hàng theo giá trị hàng đủ điều kiện

Scenario: Mã giảm giá làm giá trị đủ điều kiện xuống dưới ngưỡng
  Given đơn hàng có sản phẩm đủ điều kiện trị giá 500000 đồng trước mã giảm giá
  And mã giảm giá áp dụng cho đơn là 1 đồng
  And đơn hàng không có mặt hàng thẻ quà tặng được mua
  When hệ thống tính phí giao hàng
  Then giá trị đủ điều kiện là 499999 đồng
  And phí giao hàng là 30000 đồng

Scenario: Thẻ quà tặng không được tính vào ngưỡng
  Given đơn hàng có sản phẩm đủ điều kiện trị giá 480000 đồng
  And đơn hàng có mặt hàng thẻ quà tặng được mua trị giá 50000 đồng
  And đơn hàng không có giảm giá sản phẩm hoặc mã giảm giá
  When hệ thống tính phí giao hàng
  Then giá trị đủ điều kiện là 480000 đồng
  And phí giao hàng là 30000 đồng

Scenario: Phí giao hàng không được cộng vào giá trị xét ngưỡng
  Given đơn hàng có sản phẩm đủ điều kiện trị giá 480000 đồng sau giảm giá
  When hệ thống tính phí giao hàng
  Then phí giao hàng là 30000 đồng
  And tổng hóa đơn là 510000 đồng
  And giá trị dùng để xét ngưỡng vẫn là 480000 đồng
```

Kịch bản mới ghi rõ dữ liệu, sự kiện và các kết quả trung gian. Khi test thất bại, nhóm có thể xác định hệ thống sai ở việc tính giá trị đủ điều kiện hay ở quyết định áp dụng phí giao hàng.

## 7. Xử lý ví dụ cũ sau thay đổi

Không phải lúc nào cũng nên xóa ví dụ cũ. Cách xử lý phụ thuộc vào việc ví dụ đó đại diện cho chính sách còn hiệu lực, lịch sử hoặc một hành vi đã bị loại bỏ.

### 7.1. Giữ ví dụ khi kết quả không đổi

Nếu quy tắc mới không ảnh hưởng tới một trường hợp, giữ nguyên ví dụ. Ví dụ đơn 530.000 đồng không có mã giảm giá vẫn được miễn phí giao hàng theo cả cách tính cũ và mới. Trường hợp này tiếp tục có giá trị như một kiểm tra hồi quy.

### 7.2. Cập nhật ví dụ khi kết quả mong đợi đổi

Khi chính sách mới làm thay đổi kết quả, sửa ví dụ hiện hành và ghi lý do. Nếu cần bảo toàn lịch sử, dùng quản lý phiên bản hoặc lưu quyết định cũ trong lịch sử thay đổi. Tránh giữ hai ví dụ trái ngược nhau mà không ghi rõ phiên bản áp dụng.

### 7.3. Bổ sung ví dụ khi xuất hiện lớp mới

Nếu chính sách bổ sung quy tắc cho thẻ quà tặng, khách hàng doanh nghiệp hoặc một loại sản phẩm mới, thêm ví dụ đại diện cho lớp đó. Cần kiểm tra cả tương tác với các quy tắc hiện tại.

### 7.4. Ngừng dùng ví dụ đã hết hiệu lực

Nếu một chương trình khuyến mại kết thúc hoặc một loại sản phẩm bị loại bỏ, đánh dấu ví dụ không còn áp dụng trong bộ đặc tả hiện hành. Giữ liên kết lịch sử nếu ví dụ cần cho kiểm thử phiên bản cũ hoặc điều tra dữ liệu lịch sử.

### 7.5. Không sửa lịch sử để làm cho quá khứ giống hiện tại

Nếu chính sách mới chỉ áp dụng từ ngày 1 tháng 7, các giao dịch tháng 6 có thể vẫn phải tuân theo chính sách cũ. Cần duy trì ví dụ cho cả hai giai đoạn khi hệ thống hỗ trợ dữ liệu hoặc quy trình thuộc hai phiên bản chính sách. Ghi rõ thời điểm tạo dữ liệu và phiên bản quy tắc tương ứng.

## 8. Cập nhật test tự động và tài liệu sống

Khi ví dụ được tự động hóa, chúng có thể chạy trong bộ kiểm thử chấp nhận hoặc pipeline tích hợp liên tục. Điều này giúp phát hiện sớm khi triển khai không còn khớp với ví dụ đã thống nhất.

Tuy nhiên, việc cập nhật test cần đi theo quyết định nghiệp vụ:

1. Xác nhận ví dụ mới và kết quả mong đợi với người có thẩm quyền.
2. Cập nhật đặc tả và dữ liệu của Scenario/Scenario Outline.
3. Cập nhật bước tự động hóa nếu giao diện hoặc API đã thay đổi.
4. Chạy test để phân biệt lỗi triển khai với lỗi trong bước tự động hóa.
5. Kiểm tra các test hồi quy liên quan và các ví dụ cũ vẫn còn hiệu lực.
6. Lưu liên kết giữa ví dụ, test tự động và kết quả pipeline.

Không nên chỉ thay snapshot hoặc expected value để làm pipeline xanh. Một snapshot mới cần được xem xét và xác minh giống như một ví dụ mới. Nếu không có quyết định nghiệp vụ hỗ trợ, thay đổi expected value có thể che giấu hồi quy.

### 8.1. Ví dụ là tài liệu sống khi được duy trì

Một bộ ví dụ chỉ trở thành tài liệu sống khi:

- Có người chịu trách nhiệm về quy tắc và người xem xét ví dụ.
- Có liên kết đến yêu cầu, quyết định và test.
- Được cập nhật khi hành vi được thay đổi hoặc làm rõ.
- Các ví dụ không còn hiệu lực được đánh dấu hoặc lưu lịch sử.
- Có thể đọc và hiểu mà không cần lần theo mã nguồn.
- Khi tự động hóa, kết quả chạy được lưu và có thể truy vết.

Nếu ví dụ đã lỗi thời nhưng vẫn nằm trong tài liệu chính, người đọc có thể xem nhầm nó là chính sách hiện hành. Vì vậy, trạng thái và phiên bản phải rõ ràng.

## 9. Quản lý phiên bản và lịch sử thay đổi

Lịch sử thay đổi giúp nhóm hiểu tại sao ví dụ được sửa và xác định hành vi nào áp dụng tại một thời điểm. Có thể dùng hệ thống quản lý phiên bản hoặc công cụ quản lý yêu cầu, miễn là giữ được thông tin cần thiết.

Một bản ghi thay đổi nên có:

- ID thay đổi hoặc yêu cầu.
- Quy tắc và ví dụ bị ảnh hưởng.
- Nội dung trước và sau thay đổi hoặc liên kết tới bản diff.
- Lý do thay đổi và nguồn quyết định.
- Người đề xuất, người xác nhận và ngày hiệu lực.
- Test case và tài liệu liên quan cần cập nhật.
- Cách xử lý dữ liệu hoặc giao dịch được tạo theo chính sách cũ.

### 9.1. Ví dụ về bản ghi thay đổi

| Trường | Nội dung minh họa |
|---|---|
| Change ID | CHG-SHIP-014 |
| Quy tắc | SHIP-02, SHIP-03, SHIP-04 |
| Lý do | Làm rõ cơ sở xét ngưỡng sau giảm giá và các khoản không được tính |
| Quyết định | Chỉ tính sản phẩm đủ điều kiện sau giảm giá; loại trừ phí giao hàng và mặt hàng thẻ quà tặng được mua |
| Ngày hiệu lực | 01/07/2027 |
| Ví dụ cập nhật | EX-SHIP-02, EX-SHIP-03, EX-SHIP-04, EX-SHIP-05 |
| Ví dụ bổ sung | EX-SHIP-07 |
| Ví dụ giữ nguyên | EX-SHIP-01, EX-SHIP-06 |
| Test liên quan | TC-SHIP-002 đến TC-SHIP-007 |
| Người xác nhận | Chủ sở hữu nghiệp vụ của chính sách giao hàng |

Thông tin người xác nhận trong ví dụ là vai trò cần có, không phải tên người cụ thể. Trong dự án thật, hãy ghi người hoặc nhóm thực sự phê duyệt.

### 9.2. Duy trì tương thích với dữ liệu cũ

Khi quy tắc thay đổi, cần xác định hệ thống áp dụng theo thời điểm tạo giao dịch, thời điểm xử lý hay thời điểm phát sinh sự kiện. Ví dụ, một đơn hàng được tạo trước ngày hiệu lực nhưng thanh toán sau ngày hiệu lực có thể cần một chính sách riêng.

Hãy tạo ví dụ cho các trường hợp chuyển tiếp:

- Giao dịch tạo trước và hoàn tất trước ngày hiệu lực.
- Giao dịch tạo trước nhưng hoàn tất sau ngày hiệu lực.
- Giao dịch tạo sau ngày hiệu lực.
- Giao dịch cũ được chỉnh sửa hoặc hoàn tiền sau ngày hiệu lực.

Kết quả phải dựa trên quyết định nghiệp vụ và quy tắc lưu trữ, không được tự suy ra rằng mọi dữ liệu đều chuyển sang chính sách mới.

## 10. Rà soát chất lượng ví dụ sau khi cập nhật

Trước khi chấp nhận một thay đổi, hãy kiểm tra:

- **Đúng nguồn:** kết quả mới đã được người có thẩm quyền xác nhận chưa?
- **Rõ nghĩa:** ví dụ có nêu đủ điều kiện, đơn vị, thời điểm và trạng thái không?
- **Có phân biệt:** các ví dụ có làm rõ điểm khác nhau giữa quy tắc cũ và mới không?
- **Có biên:** đã kiểm tra ngay dưới, đúng tại và ngay trên ngưỡng quan trọng chưa?
- **Có ngoại lệ:** đã xem trường hợp không hợp lệ, hủy, hết hạn và thao tác lặp chưa?
- **Không mâu thuẫn:** có ví dụ nào vẫn thể hiện quy tắc cũ mà không được đánh dấu lịch sử không?
- **Có truy vết:** mỗi ví dụ liên kết được với quy tắc, thay đổi và test liên quan không?
- **Có thể thực thi:** nếu tự động hóa, bước và dữ liệu có thể chạy lặp lại không?
- **Có lịch sử:** lý do, phiên bản, ngày hiệu lực và người xác nhận đã được ghi nhận chưa?
- **Đã xem xét hồi quy:** các ví dụ không bị thay đổi vẫn được chạy hoặc đánh giá lại khi phù hợp chưa?

### 10.1. Phát hiện ví dụ trùng hoặc mâu thuẫn

Khi nhiều ví dụ được thêm theo thời gian, có thể xuất hiện các trường hợp gần giống nhau nhưng kết quả khác nhau. Một số khác biệt là hợp lệ vì có điều kiện khác; một số khác là dấu hiệu đặc tả mâu thuẫn.

Để phân biệt:

1. So sánh tiền điều kiện, dữ liệu, thời điểm và trạng thái ban đầu.
2. Xác định có quy tắc nào giải thích sự khác biệt không.
3. Nếu có, làm rõ điều kiện phân biệt trong tên hoặc nội dung ví dụ.
4. Nếu không có, đưa ra câu hỏi để chủ sở hữu nghiệp vụ quyết định.
5. Sau khi quyết định, cập nhật tất cả ví dụ và test chịu ảnh hưởng.

Không nên xóa một ví dụ chỉ vì nó gần giống ví dụ khác. Hai ví dụ có thể đại diện cho hai phía của một ranh giới hoặc hai phiên bản chính sách khác nhau.

## 11. Những nhầm lẫn thường gặp

**“Chỉ cần sửa câu yêu cầu, ví dụ cũ tự động đúng.”** Ví dụ thể hiện một cách hiểu cụ thể. Khi quy tắc thay đổi, phải kiểm tra lại từng ví dụ chịu ảnh hưởng.

**“Test tự động thất bại nghĩa là phải sửa expected result.”** Test thất bại có thể do triển khai sai, bước tự động hóa sai hoặc đặc tả đã thay đổi. Cần xác định nguyên nhân trước khi cập nhật.

**“Ví dụ cũ nên bị xóa hoàn toàn.”** Ví dụ cũ có thể cần cho lịch sử, giao dịch theo chính sách cũ hoặc kiểm thử phiên bản trước. Hãy đánh dấu trạng thái và phạm vi áp dụng.

**“Một ví dụ thành công là đủ.”** Cần thêm trường hợp biên, bị từ chối, ngoại lệ và những trường hợp đổi kết quả sau thay đổi.

**“Người kiểm thử có thể tự quyết định cách hiểu.”** Người kiểm thử có thể nêu các cách hiểu và tác động, nhưng quyết định nghiệp vụ cần người có thẩm quyền xác nhận.

**“Thay đổi kỹ thuật luôn cần thay ví dụ.”** Nếu hành vi được cam kết không đổi, ví dụ nghiệp vụ có thể vẫn đúng. Chỉ cập nhật khi nội dung hoặc cách biểu diễn của ví dụ thực sự bị ảnh hưởng.

## 12. Tự kiểm tra kiến thức

1. Một yêu cầu miễn phí giao hàng thay đổi từ tính trên tổng tiền trước giảm giá sang tính trên giá trị sau giảm giá. Những ví dụ nào cần bổ sung hoặc cập nhật?
2. Khi người dùng nghiệp vụ và nhóm phát triển hiểu khác nhau về “tổng đơn hàng”, người kiểm thử nên làm gì trước khi chốt expected result?
3. Vì sao không nên xóa mọi ví dụ cũ khi chính sách mới có hiệu lực?
4. Một test tự động thất bại sau khi yêu cầu thay đổi. Cần xác minh những gì trước khi sửa expected result?
5. Vì sao ngày hiệu lực và dữ liệu cũ cần được đưa vào ví dụ?

**Gợi ý trả lời:**

1. Bổ sung trường hợp có mã giảm giá làm giá trị rơi xuống dưới ngưỡng, đúng tại ngưỡng và vẫn trên ngưỡng; kiểm tra cả thẻ quà tặng, phí giao hàng hoặc khoản bị loại trừ nếu chính sách quy định.
2. Viết các cách hiểu thành ví dụ đối chiếu, ghi câu hỏi và tác động, sau đó xin xác nhận từ người sở hữu nghiệp vụ trước khi chốt kết quả.
3. Ví dụ cũ có thể đại diện cho chính sách còn áp dụng với dữ liệu lịch sử hoặc phiên bản cũ; cần lưu và đánh dấu phạm vi thay vì xóa mất lịch sử.
4. Xác minh quyết định nghiệp vụ, ví dụ đã thống nhất, dữ liệu và tiền điều kiện, bước tự động hóa, cùng trạng thái thực tế của triển khai.
5. Vì giao dịch trước và sau thời điểm hiệu lực có thể phải tuân theo các phiên bản chính sách khác nhau; không được mặc định dữ liệu cũ tự động chuyển quy tắc.

## 13. Ghi nhớ khi duy trì đặc tả bằng ví dụ

- Xem mỗi ví dụ là một cách diễn đạt cụ thể của quy tắc nghiệp vụ.
- Phân biệt thay đổi chính sách với việc làm rõ hoặc sửa cách hiểu sai trước đây.
- Phân tích tác động tới đầu vào, điều kiện, kết quả, trạng thái, thời gian, tích hợp và dữ liệu cũ.
- Cập nhật ví dụ thành công, biên, bị từ chối và các trường hợp đổi kết quả.
- Xác nhận expected result với người có thẩm quyền trước khi sửa test tự động.
- Giữ ví dụ cũ khi cần cho lịch sử hoặc tương thích; ghi rõ phiên bản và ngày hiệu lực.
- Duy trì truy vết giữa yêu cầu, quyết định, ví dụ, test và bằng chứng thực thi.
