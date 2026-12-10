# Kết hợp cấu trúc mã với bất biến nghiệp vụ để chọn assertion

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case tốt cần chứng minh hành vi của hệ thống đúng theo yêu cầu. Statement coverage, branch coverage hoặc data-flow coverage cho biết chương trình đã đi qua những phần mã nào, nhưng tự chúng không chứng minh kết quả đúng. Một test có thể chạy qua nhánh thành công mà không kiểm tra dữ liệu đã lưu; cũng có thể chạy qua nhánh lỗi nhưng không phát hiện hệ thống đã trừ tiền hoặc giữ hàng ngoài dự kiến.

Để chọn assertion có ý nghĩa, hãy kết hợp hai góc nhìn:

- **Cấu trúc mã và đường đi:** điều kiện nào được đánh giá, nhánh nào được chọn, dữ liệu được đọc/ghi ở đâu, exception hoặc early return xảy ra tại điểm nào.
- **Bất biến nghiệp vụ:** điều gì luôn phải đúng trước, trong hoặc sau thao tác, bất kể hệ thống đi qua đường thực thi nào.

Khi đặt assertion tại các điểm quan sát phù hợp, test vừa xác nhận được đường đi quan trọng vừa chứng minh hệ thống giữ đúng quy tắc nghiệp vụ. Bài học này trình bày cách nối luồng điều khiển, luồng dữ liệu và bất biến để chọn assertion cho kết quả, trạng thái, tác dụng phụ và đường lỗi.

## 1. Vì sao coverage chưa đủ để chứng minh hành vi đúng?

Coverage đo mức độ mã được thực thi. Assertion kiểm tra điều gì đúng sau khi mã chạy. Hai việc bổ sung cho nhau:

| Bằng chứng | Trả lời câu hỏi | Không tự chứng minh |
|---|---|---|
| Statement coverage | Câu lệnh nào đã chạy? | Giá trị và trạng thái sau câu lệnh có đúng không |
| Branch coverage | Các kết quả quyết định đã được đi qua chưa? | Quy tắc nghiệp vụ ở từng nhánh có đúng không |
| Condition coverage | Điều kiện thành phần đã nhận true/false chưa? | Tác động của điều kiện lên dữ liệu và kết quả |
| Data-flow coverage | Các định nghĩa và lần sử dụng dữ liệu nào đã được thực thi? | Dữ liệu có đúng ý nghĩa nghiệp vụ không |
| Assertion | Kết quả hoặc thuộc tính nào đã được xác minh? | Những đường đi chưa được thực thi |

Ví dụ, test gọi chức năng rút tiền với số dư đủ và đi qua nhánh thành công. Nếu chỉ assert phản hồi HTTP 200, test chưa chứng minh số dư đã giảm đúng số tiền, giao dịch được ghi nhận một lần hay số dư không âm.

Ngược lại, một assertion mạnh về số dư cuối không chứng minh nhánh từ chối do không đủ số dư đã được thực thi. Vì vậy, hãy lập kế hoạch cả đường đi cần chạy và bất biến cần kiểm tra trên từng đường.

## 2. Phân biệt luồng điều khiển và luồng dữ liệu

**Luồng điều khiển (control flow)** mô tả thứ tự các câu lệnh có thể được thực thi. Nó bao gồm điều kiện, nhánh, vòng lặp, early return, exception và điểm hợp nhất.

**Luồng dữ liệu (data flow)** mô tả dữ liệu được tạo, cập nhật, truyền và sử dụng ở đâu. Một biến có thể được định nghĩa ở một câu lệnh, biến đổi ở bước tiếp theo và được sử dụng để quyết định hoặc tạo tác dụng phụ.

Ví dụ:

~~~js
function withdraw(account, amount) {
  if (!account || amount <= 0) {
    return { accepted: false, reason: "INVALID_REQUEST" };
  }

  if (account.balance < amount) {
    return { accepted: false, reason: "INSUFFICIENT_FUNDS" };
  }

  account.balance = account.balance - amount;
  save(account);
  return { accepted: true, balance: account.balance };
}
~~~

Luồng điều khiển có ba kết quả chính:

1. Yêu cầu không hợp lệ: thoát sớm.
2. Số dư không đủ: thoát ở nhánh từ chối.
3. Đủ điều kiện: cập nhật số dư, lưu và trả thành công.

Luồng dữ liệu của amount và balance:

- amount được nhận từ đầu vào và dùng trong kiểm tra amount <= 0.
- amount được dùng tiếp trong kiểm tra số dư.
- balance ban đầu được đọc để so sánh.
- balance được định nghĩa lại sau phép trừ.
- balance mới được lưu và trả về.

Nếu chỉ nhìn control flow, có thể bỏ sót việc save dùng nhầm balance cũ. Nếu chỉ nhìn data flow, có thể bỏ sót một nhánh từ chối chưa được kiểm tra. Cần dùng cả hai.

## 3. Bất biến nghiệp vụ là gì?

Bất biến nghiệp vụ (business invariant) là một điều kiện phải luôn đúng trong phạm vi và trạng thái mà quy tắc áp dụng. Bất biến có thể ràng buộc:

- Giá trị: số dư, số lượng, tổng tiền hoặc hạn mức.
- Quan hệ: dòng hàng thuộc đơn, giao dịch thuộc tài khoản.
- Trạng thái: đơn đã hủy không được tiếp tục giao theo luồng thông thường.
- Tính duy nhất: một mã định danh không tạo hai đối tượng trùng theo chính sách.
- Tính nhất quán: tổng các thành phần khớp với tổng đã ghi nhận.
- Tác dụng phụ: một yêu cầu nghiệp vụ chỉ tạo một giao dịch hoặc một lần giữ tài nguyên.

Ví dụ với tài khoản:

- Số dư không được âm.
- Số dư sau giao dịch bằng số dư trước cộng tiền vào trừ tiền ra.
- Mỗi giao dịch đã ghi nhận có mã định danh duy nhất.
- Giao dịch bị từ chối không làm thay đổi số dư.

Ví dụ với đơn hàng:

- Tổng đơn bằng tổng giá trị dòng hàng cộng phí và trừ giảm giá theo quy tắc.
- Số lượng đã giữ không vượt tồn kho khả dụng.
- Đơn chỉ chuyển sang PAID khi có xác nhận thanh toán hợp lệ.
- Đơn đã hủy không được tạo thêm giao dịch giao hàng theo luồng thông thường.

Một bất biến có thể áp dụng cho mọi đường đi; một số bất biến chỉ áp dụng khi một điều kiện cụ thể đúng. Hãy ghi rõ phạm vi, thời điểm và ngoại lệ của mỗi bất biến.

## 4. Ba mức điều kiện: precondition, postcondition và invariant

Ba khái niệm này giúp xác định assertion cần đặt ở đâu:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Precondition | Điều kiện phải đúng trước khi thực hiện hành động | Tài khoản đang hoạt động và có số dư khả dụng |
| Postcondition | Điều kiện phải đúng sau khi hành động hoàn tất | Số dư giảm đúng số tiền rút |
| Invariant | Điều kiện phải được duy trì trong mọi trạng thái áp dụng | Số dư không âm |

Ví dụ cho hành động rút tiền:

~~~text
Preconditions:
  account.status == ACTIVE
  amount > 0
  account.availableBalance >= amount

Postconditions khi thành công:
  account.availableBalance_after
    == account.availableBalance_before - amount
  exactly one withdrawal transaction exists

Invariants:
  account.availableBalance >= 0
  transaction.amount > 0
  transaction.accountId == account.id
~~~

Precondition thường được dùng để thiết lập test data và xác định đường đi hợp lệ. Với negative test, cố ý vi phạm một precondition để kiểm tra hệ thống từ chối đúng. Postcondition và invariant tạo ra assertion kiểm tra actual result.

Không dùng precondition để mặc định hệ thống đã bảo đảm điều kiện đó. Nếu yêu cầu cần xác minh hệ thống tự kiểm tra quyền hoặc số dư, test phải gửi đầu vào vi phạm và quan sát kết quả từ chối.

## 5. Từ đường đi đến assertion

Với mỗi đường đi quan trọng, xác định:

1. Điều kiện đầu vào nào chọn đường đi?
2. Dữ liệu nào được đọc để quyết định?
3. Biến hoặc đối tượng nào được cập nhật?
4. Điểm nào có thể return hoặc throw?
5. Tác dụng phụ nào đã xảy ra hoặc phải không xảy ra?
6. Bất biến nào áp dụng trước và sau đường đi?
7. Quan sát ở đâu để chứng minh kết quả?

Ma trận ví dụ:

| Đường đi | Điều kiện kích hoạt | Assertion về kết quả | Assertion về bất biến/tác dụng phụ |
|---|---|---|---|
| Yêu cầu không hợp lệ | amount <= 0 | Trả lỗi đầu vào | Số dư không đổi; không tạo giao dịch |
| Không đủ số dư | balance < amount | Trả lỗi số dư | Số dư không đổi; không ghi giao dịch rút |
| Thành công | balance >= amount và amount hợp lệ | Trả thành công | Số dư giảm đúng; có đúng một giao dịch |
| Lưu dữ liệu thất bại | save ném lỗi | Lỗi được xử lý theo hợp đồng | Không để số dư trong bộ nhớ và dữ liệu bền vững lệch nhau |

Một test có thể kiểm tra nhiều assertion nếu chúng thuộc cùng một hành vi và giúp chẩn đoán. Tránh gom quá nhiều điều kiện không liên quan vào một test khiến lỗi đầu tiên che mất các kết quả còn lại.

## 6. Assertion cho nhánh thành công

Nhánh thành công thường có nhiều tác động phụ hơn một phản hồi thành công. Chọn assertion theo hợp đồng:

- Kết quả trả về hoặc phản hồi API.
- Trạng thái đối tượng sau thao tác.
- Dữ liệu được ghi nhận.
- Quan hệ giữa đối tượng và giao dịch.
- Số lượng tác dụng phụ.
- Bất biến sau cập nhật.

Ví dụ đặt hàng:

~~~text
Given:
  cart.status = OPEN
  cart contains SKU-A quantity 2
  product price = 100000 VND
  discount = 10000 VND
  shipping fee = 20000 VND

When:
  customer places the order

Then:
  order.status = PENDING_PAYMENT
  order has exactly one line for SKU-A quantity 2
  order.total = 210000 VND
  cart is closed or consumed according to the contract
  one order-created event is recorded
~~~

Trong ví dụ, tổng tiền được tính là 2 × 100.000 + 20.000 − 10.000 = 210.000 VND. Test nên xác minh các thành phần cần thiết để phát hiện lỗi tính tổng, làm tròn hoặc áp dụng giảm giá sai.

Không chỉ assert tổng cuối nếu quy tắc tính phí có nhiều thành phần độc lập. Nhưng cũng không assert các chi tiết nội bộ không thuộc hợp đồng, chẳng hạn thứ tự các câu lệnh ghi database, trừ khi test đang kiểm tra kiến trúc hoặc giao dịch ở cấp phù hợp.

## 7. Assertion cho nhánh từ chối và early return

Với đường từ chối, kết quả lỗi chỉ là một phần của expected result. Một quy tắc quan trọng thường là hệ thống không được tạo tác dụng phụ.

Ví dụ:

| Tình huống | Assertion về phản hồi | Assertion về dữ liệu và tác dụng phụ |
|---|---|---|
| Số tiền <= 0 | Lỗi đầu vào | Số dư không đổi; không có giao dịch |
| Tài khoản bị khóa | Lỗi trạng thái | Không trừ tiền; không gọi nhà cung cấp |
| Không đủ số dư | Lỗi số dư | Không tạo giao dịch rút |
| Thiếu quyền | Lỗi quyền | Không đọc hoặc thay đổi tài nguyên ngoài phạm vi được phép |

Nếu hàm có early return trước khi gọi dependency, dùng spy/mock để xác minh dependency không được gọi. Nếu chỉ assert mã lỗi, test có thể bỏ sót việc một request thanh toán vẫn được gửi.

### Kiểm tra “không xảy ra”

Assertion phủ định cần có đối tượng và phạm vi rõ:

- Không có giao dịch mới cho transaction key này.
- Số dư vẫn bằng giá trị trước thao tác.
- Không phát sự kiện OrderCreated.
- Không gửi yêu cầu đến payment provider.
- Không giải phóng reservation nếu yêu cầu bị từ chối trước khi có reservation.

Không nên chỉ kiểm tra một log không xuất hiện nếu log không phải nguồn có thẩm quyền. Ưu tiên trạng thái hoặc kênh quan sát đáng tin cậy.

## 8. Assertion cho exception và lỗi giữa chừng

Khi exception xảy ra, một phần luồng có thể đã thực thi trước khi lỗi phát sinh. Cần xác định ranh giới tác dụng phụ và bất biến phải giữ.

Ví dụ quy trình:

1. Giữ hàng.
2. Ghi đơn.
3. Gọi dịch vụ thanh toán.
4. Cập nhật trạng thái.

Nếu bước 3 timeout, hệ thống có thể chưa biết giao dịch ngoài đã hoàn tất hay chưa. Không thể chỉ assert exception hoặc HTTP 5xx. Cần kiểm tra:

- Đơn đang ở trạng thái chờ xử lý/đối soát theo hợp đồng.
- Không tạo giao dịch thanh toán trùng khi retry.
- Reservation được giữ hoặc giải phóng đúng theo chính sách.
- Correlation ID và mã giao dịch được giữ để đối soát.
- Không báo đơn đã thanh toán khi chưa có xác nhận hợp lệ.

Nếu lỗi xảy ra trước mọi tác động phụ, có thể assert không có dữ liệu mới. Nếu lỗi xảy ra sau một tác động không thể đảo ngược, cần kiểm tra trạng thái bù trừ hoặc xử lý thủ công.

### Chia assertion theo điểm phát sinh lỗi

| Điểm lỗi | Assertion cần cân nhắc |
|---|---|
| Validation đầu vào | Phản hồi đúng; không có tác dụng phụ |
| Đọc dữ liệu | Không ghi trạng thái; lỗi được phân loại |
| Giữ tài nguyên | Không giữ một phần ngoài hợp đồng |
| Ghi dữ liệu | Giao dịch nguyên tử hoặc có trạng thái phục hồi rõ |
| Gọi dịch vụ ngoài | Kết quả chưa rõ được đối soát; không gửi trùng |
| Cleanup/bù trừ | Tài nguyên được giải phóng hoặc trạng thái chờ bù trừ được ghi nhận |

## 9. Bất biến xuyên suốt các đường đi

Một bất biến nên được kiểm tra ở mọi đường đi mà nó áp dụng, không chỉ ở nhánh thành công.

Ví dụ với số dư:

~~~text
Invariant:
  balance >= 0

Successful withdrawal:
  balance_after = balance_before - amount

Rejected withdrawal:
  balance_after = balance_before

Failed persistence:
  persisted_balance and observable_balance remain consistent
  according to the transaction contract
~~~

Với đơn hàng:

- Mỗi order line có product ID hợp lệ.
- Số lượng trong dòng hàng là số dương.
- Tổng đơn khớp với các thành phần tính giá.
- Một idempotency key không tạo nhiều đơn ngoài chính sách.
- Đơn đã hủy không được tiếp tục thực hiện các bước bị cấm.

Hãy tách:

- **Invariant toàn cục:** đúng trong mọi trạng thái của đối tượng.
- **Invariant theo trạng thái:** đúng khi đối tượng ở một trạng thái cụ thể.
- **Invariant theo chuyển tiếp:** đúng ngay sau một loại hành động.

Ví dụ số dư không âm có thể là invariant toàn cục. Trạng thái đơn có payment reference có thể chỉ áp dụng khi đơn đã thanh toán hoặc đang đối soát.

## 10. Luồng dữ liệu: từ định nghĩa đến sử dụng

Phân tích data flow giúp xác định assertion nào có thể phát hiện việc dùng sai dữ liệu:

- **Definition (def):** nơi biến hoặc thuộc tính nhận giá trị.
- **Use:** nơi giá trị được đọc, gồm dùng trong điều kiện (predicate use) hoặc tính toán/tác động (computation use).
- **Def-use chain:** đường từ một định nghĩa đến một lần sử dụng mà không bị định nghĩa lại.

Ví dụ:

~~~js
function applyDiscount(cart, rate) {
  const subtotal = sumLines(cart.items);       // def subtotal
  const discount = subtotal * rate;            // use subtotal, def discount
  const total = subtotal - discount;           // use both, def total
  saveTotal(cart.id, total);                    // use total
  return total;                                // use total
}
~~~

Test nên xác minh:

- subtotal dùng đúng các dòng hàng và số lượng.
- rate lấy từ chính sách phù hợp với khách hàng.
- discount được tính từ subtotal và rate đúng.
- total được dùng nhất quán khi lưu và trả về.

Nếu chỉ assert giá trị trả về, có thể bỏ sót trường hợp saveTotal nhận giá trị khác. Nếu chỉ kiểm tra database, có thể bỏ sót phản hồi API sai. Chọn các điểm quan sát phù hợp với hợp đồng.

## 11. Từ predicate use đến test điều kiện và assertion

Predicate use là việc dùng dữ liệu trong điều kiện quyết định nhánh. Khi điều kiện dựa trên một giá trị nghiệp vụ, test cần xác minh cả:

1. Giá trị đầu vào tại điểm quyết định.
2. Nhánh được chọn.
3. Hành động hoặc việc không hành động sau nhánh.
4. Bất biến sau xử lý.

Ví dụ:

~~~js
if (account.availableBalance >= amount) {
  account.availableBalance -= amount;
  createWithdrawal(amount);
} else {
  reject("INSUFFICIENT_FUNDS");
}
~~~

Một bộ test tối thiểu:

| Test | availableBalance | amount | Nhánh | Assertion chính |
|---|---:|---:|---|---|
| W1 | 500 | 300 | Đủ tiền | Số dư 200; có một giao dịch |
| W2 | 300 | 300 | Đúng biên | Theo quy tắc, chấp nhận hoặc từ chối phải được xác định rõ |
| W3 | 299 | 300 | Không đủ | Số dư 299; không có giao dịch |

W2 cho thấy vì sao phải làm rõ toán tử biên trong yêu cầu. Nếu quy tắc là “số dư lớn hơn hoặc bằng số tiền”, 300 phải được chấp nhận. Nếu có phí, cần xác định amount đã bao gồm phí hay chưa.

## 12. Assertion cho bất biến quan hệ và tổng hợp

Nhiều quy tắc không thể xác minh bằng cách assert một trường riêng lẻ. Chúng là quan hệ giữa nhiều dữ liệu.

Ví dụ với đơn hàng:

\[
OrderTotal = \sum(LineQuantity \times UnitPrice) + ShippingFee - Discount
\]

Assertion có thể kiểm tra:

- Mỗi dòng hàng có đúng sản phẩm, số lượng và đơn giá tại thời điểm đặt.
- Tổng dòng hàng bằng tổng các dòng.
- Phí giao hàng và giảm giá được áp dụng theo điều kiện.
- Tổng cuối khớp với quy tắc làm tròn và đơn vị tiền tệ.
- Tổng đã lưu, tổng API trả và tổng hiển thị nhất quán trong phạm vi hợp đồng.

Với tiền tệ, tránh so sánh số thực dấu phẩy động theo equality trực tiếp nếu implementation dùng floating point. Dùng kiểu decimal/đơn vị nhỏ nhất hoặc tolerance được quy định. Không tự đặt tolerance rộng khiến lỗi tính tiền bị che khuất.

Với số lượng hoặc số đếm nguyên, thường nên assert chính xác. Với thời gian, cần xác định múi giờ, độ chính xác và cách làm tròn trước khi chọn assertion.

## 13. Chọn assertion theo loại dữ liệu và hợp đồng

Assertion cần phù hợp với đặc tính dữ liệu:

| Dữ liệu | Assertion phù hợp | Lưu ý |
|---|---|---|
| Boolean | Bằng true/false | Kiểm tra cả nhánh đối lập |
| Enum/trạng thái | Đúng giá trị và chuyển tiếp hợp lệ | Không chỉ kiểm tra chuỗi hiển thị |
| Số nguyên/số lượng | Bằng chính xác, nằm trong miền | Kiểm tra biên và invariant |
| Tiền | Decimal/đơn vị nhỏ nhất, đúng currency | Kiểm tra làm tròn và tổng thành phần |
| Thời gian | Trong khoảng hoặc đúng mốc theo hợp đồng | Dùng clock kiểm soát |
| Collection | Phần tử, số lượng, duy nhất và thứ tự nếu có ý nghĩa | Không assert thứ tự nếu hợp đồng không quy định |
| Object | Trường nghiệp vụ và quan hệ cần thiết | Tránh so sánh toàn bộ object chứa metadata nội bộ |
| Event | Loại, key, payload và số lần phát | Xác minh correlation ID và tính duy nhất |

Một assertion quá rộng như so sánh toàn bộ JSON có thể thất bại vì metadata không liên quan. Một assertion quá yếu như chỉ kiểm tra response không rỗng có thể bỏ sót lỗi nghiệp vụ. Hãy chọn các trường có ý nghĩa và ghi rõ vì sao chúng quan trọng.

## 14. Assertion theo đường đi trong ví dụ đặt hàng

Giả sử quy trình đặt hàng có các nhánh:

- Giỏ rỗng: từ chối.
- Sản phẩm không còn bán: từ chối.
- Tồn kho không đủ: từ chối.
- Dữ liệu hợp lệ: tạo đơn và giữ hàng.
- Lưu đơn thất bại sau khi giữ hàng: phải giải phóng hoặc ghi nhận bù trừ theo hợp đồng.

Ma trận test:

| Test | Đường đi | Assertion về kết quả | Assertion về bất biến |
|---|---|---|---|
| O1 | Giỏ rỗng | Lỗi giỏ hàng rỗng | Không tạo đơn, không giữ hàng |
| O2 | Sản phẩm ngừng bán | Lỗi sản phẩm | Không giảm tồn kho |
| O3 | Tồn kho thiếu | Lỗi tồn kho | Tồn kho không âm; không giữ một phần ngoài chính sách |
| O4 | Thành công | Có order ID, trạng thái chờ thanh toán | Order line đúng; tồn kho/hold đúng; một event tạo đơn |
| O5 | Lưu đơn lỗi sau hold | Lỗi theo hợp đồng | Hold được giải phóng hoặc có trạng thái bù trừ theo quy tắc |

Test O5 đặc biệt quan trọng vì nhánh exception có thể xảy ra sau khi một tác động phụ đã thành công. Chỉ assert rằng hàm ném lỗi sẽ không phát hiện tồn kho bị giữ vĩnh viễn.

## 15. Tránh assertion yếu, dư thừa hoặc gắn chặt implementation

### Assertion yếu

Các ví dụ thường không đủ:

- Chỉ kiểm tra status code 200.
- Chỉ kiểm tra response có trường id.
- Chỉ kiểm tra hàm không ném exception.
- Chỉ kiểm tra collection không rỗng.
- Chỉ kiểm tra coverage đạt một tỷ lệ.

Hãy thêm assertion về trạng thái, dữ liệu, quan hệ và tác dụng phụ thuộc hợp đồng.

### Assertion quá chặt

Các ví dụ có thể làm test dễ vỡ:

- So sánh toàn bộ object có timestamp hoặc metadata thay đổi.
- Khẳng định thứ tự collection khi hợp đồng không quy định.
- Assert câu SQL hoặc số lần gọi helper nội bộ không thuộc yêu cầu.
- So sánh thông điệp lỗi đầy đủ khi chỉ mã lỗi được cam kết.

### Assertion dư thừa

Nhiều assertion lặp lại cùng một sự thật không làm tăng nhiều giá trị. Ưu tiên các assertion độc lập, mỗi cái kiểm tra một khía cạnh quan trọng. Khi một assertion thất bại, thông báo nên chỉ rõ điều kiện hoặc invariant nào bị vi phạm.

## 16. Dùng mutation testing để đánh giá sức mạnh assertion

Mutation testing thay đổi có chủ đích một phần mã, ví dụ:

- Đổi >= thành >.
- Bỏ một điều kiện kiểm tra quyền.
- Bỏ phép trừ số dư.
- Bỏ lời gọi lưu dữ liệu.
- Đổi nhánh từ chối thành chấp nhận.
- Bỏ bước giải phóng reservation khi lỗi.

Nếu test vẫn PASS sau mutation có ý nghĩa, có thể assertion chưa đủ mạnh hoặc test chưa đi qua đường bị thay đổi.

Mutation score là một tín hiệu về khả năng phát hiện thay đổi sai, không phải thước đo hoàn hảo. Một số mutant tương đương về hành vi trong miền đầu vào hợp lệ hoặc không thể kích hoạt do ràng buộc. Cần xem xét mutant sống sót và lý do thay vì chỉ tối đa hóa tỷ lệ.

### Ví dụ

Yêu cầu: nếu số dư bằng đúng số tiền rút thì giao dịch được chấp nhận và số dư sau rút bằng 0.

Mutation: thay điều kiện balance >= amount thành balance > amount.

Test ở số dư 500 và rút 300 không phát hiện mutation. Test ở số dư 300 và rút 300 sẽ phát hiện. Assertion cần kiểm tra:

- Giao dịch được chấp nhận.
- Số dư sau giao dịch bằng 0.
- Một giao dịch rút được ghi nhận.

Đây là cách kết hợp giá trị biên với bất biến để tăng sức mạnh test.

## 17. Assertion cho tính nguyên tử và tính nhất quán

Khi một thao tác cập nhật nhiều dữ liệu, cần xác định liệu các thay đổi phải xảy ra cùng nhau hay có quy trình bù trừ.

Ví dụ chuyển tiền giữa hai tài khoản:

~~~text
Preconditions:
  source.balance >= amount
  destination exists
  amount > 0

Success postconditions:
  source.balance_after = source.balance_before - amount
  destination.balance_after = destination.balance_before + amount
  one transfer record exists

Invariant:
  sum(source.balance, destination.balance)
  is conserved, except for explicitly defined fees
~~~

Nếu ghi nợ nguồn thành công nhưng ghi có đích thất bại, hệ thống cần rollback nguyên tử hoặc ghi nhận trạng thái chuyển tiền chờ xử lý/bù trừ theo kiến trúc. Test phải mô phỏng lỗi ở giữa và xác minh không mất hoặc tạo thêm tiền.

Không assert “cả hai số dư luôn thay đổi cùng lúc” nếu hệ thống dùng quy trình eventual consistency. Thay vào đó, xác minh trạng thái trung gian được công bố, thời hạn hội tụ và invariant phù hợp với mô hình giao dịch.

## 18. Assertion trong hệ thống bất đồng bộ

Với event-driven system, trạng thái có thể cập nhật sau khi yêu cầu được tiếp nhận. Assertion cần phân biệt:

- Request đã được nhận.
- Event đã được phát.
- Consumer đã xử lý.
- Read model đã cập nhật.
- Tác dụng phụ cuối cùng đã hoàn tất.

Ví dụ đặt hàng:

1. API trả order ID và trạng thái ACCEPTED.
2. Event OrderPlaced được phát.
3. Inventory consumer giữ hàng.
4. Read model cập nhật trạng thái đơn.

Không assert tất cả hiệu ứng đã hoàn tất ngay sau response nếu hợp đồng là bất đồng bộ. Dùng điều kiện chờ có timeout theo SLA hoặc quy tắc kiểm thử, và kiểm tra correlation ID để bảo đảm đang quan sát đúng quy trình.

Nếu timeout khi chờ, phân loại là không quan sát được kết quả trong thời hạn. Không tự kết luận event chưa được xử lý nếu chưa có nguồn kiểm tra đáng tin cậy.

## 19. Xác định điểm quan sát độc lập

Assertion chỉ đáng tin khi lấy actual result từ một nguồn phù hợp. Cần tránh dùng cùng logic sai ở cả implementation và oracle.

Các cách quan sát:

- Đọc qua API công khai.
- Đọc trạng thái qua repository/test probe được phê duyệt.
- Kiểm tra event trong test broker.
- Đối chiếu số dư hoặc tồn kho qua dịch vụ có thẩm quyền.
- Kiểm tra giao diện khi mục tiêu là hành vi UI.
- Dùng mock/spy để xác minh tương tác và số lần gọi.

Mock thích hợp để kiểm tra lời gọi hoặc lỗi dependency, nhưng không thay thế xác minh dữ liệu bền vững nếu yêu cầu liên quan đến lưu trữ. Database probe có thể kiểm tra trạng thái lưu, nhưng không thay thế kiểm tra phản hồi API nếu hợp đồng công khai cũng thuộc phạm vi.

Hãy chọn điểm quan sát độc lập với phép tính hoặc quyết định đang được kiểm tra ở mức có thể. Với tổng tiền, expected value nên được tính từ quy tắc đã đặc tả hoặc dữ liệu chuẩn, không gọi lại chính hàm tính tổng của SUT để tạo expected result.

## 20. Quy trình chọn assertion có hệ thống

Có thể dùng quy trình sau cho mỗi yêu cầu:

1. **Viết quy tắc nghiệp vụ.** Xác định điều kiện, kết quả và bất biến.
2. **Vẽ hoặc đọc đường đi.** Xác định nhánh, early return, exception, vòng lặp và điểm ghi dữ liệu.
3. **Theo dõi dữ liệu.** Xác định giá trị đầu vào được đọc, biến đổi và sử dụng ở đâu.
4. **Chọn đường cần test.** Bao gồm thành công, từ chối, biên, lỗi giữa chừng và đường bất đồng bộ quan trọng.
5. **Đặt precondition.** Chuẩn bị dữ liệu đủ để kích hoạt đúng đường đi.
6. **Xác định postcondition.** Ghi kết quả phải có sau hành động.
7. **Áp dụng invariant.** Kiểm tra quy tắc phải được giữ ở mọi đường có liên quan.
8. **Kiểm tra tác dụng phụ.** Xác minh những gì phải xảy ra đúng số lần và những gì không được xảy ra.
9. **Chọn điểm quan sát.** Dùng nguồn phù hợp và đủ độc lập.
10. **Đánh giá sức mạnh.** Xem test có phát hiện mutation hoặc lỗi đại diện không.
11. **Truy vết.** Liên kết yêu cầu, đường đi, assertion và bằng chứng.

Sơ đồ:

~~~mermaid
flowchart TD
    A[Requirement / business rule] --> B[Identify invariants]
    B --> C[Inspect control-flow paths]
    C --> D[Trace data definitions and uses]
    D --> E[Select success, reject and failure paths]
    E --> F[Set preconditions and test data]
    F --> G[Define postconditions and side effects]
    G --> H[Add invariant assertions]
    H --> I[Choose independent observations]
    I --> J[Review coverage and mutation gaps]
    J --> K[Trace tests to requirements]
~~~

## 21. Mẫu cấu trúc assertion trong test case

Một test case có thể ghi assertion theo mẫu:

~~~text
Test ID: TC-WD-004
Requirement: REQ-WD-01
Path: Sufficient balance -> debit -> persist -> success

Preconditions:
  Account A is ACTIVE.
  Balance before = 500000 VND.
  Withdrawal amount = 300000 VND.

Action:
  Submit withdrawal request.

Expected result:
  Request is accepted.

Postconditions:
  Balance after = 200000 VND.
  Exactly one withdrawal transaction exists.
  Transaction belongs to Account A.
  Transaction amount = 300000 VND.

Invariants:
  Balance is not negative.
  No unrelated account is changed.

Evidence:
  API response.
  Account balance through authoritative read.
  Transaction record through supported query.
~~~

Với test từ chối, giữ cùng cấu trúc nhưng expected result là từ chối và postcondition xác nhận dữ liệu không đổi. Với lỗi giữa chừng, ghi trạng thái chờ hoặc bù trừ được yêu cầu.

## 22. Những lỗi thường gặp khi chọn assertion

1. **Chỉ assert response.** Bỏ sót trạng thái lưu và tác dụng phụ.
2. **Chỉ assert trạng thái cuối.** Bỏ sót giao dịch hoặc event trùng trong quá trình.
3. **Không kiểm tra nhánh từ chối.** Dữ liệu có thể bị thay đổi dù phản hồi là lỗi.
4. **Không theo dõi nguồn dữ liệu.** Test kiểm tra một giá trị khác với giá trị thực sự dùng trong quyết định.
5. **Dùng expected result từ cùng logic SUT.** Lỗi trong oracle có thể lặp lại lỗi implementation.
6. **Assertion phủ định mơ hồ.** Không nêu rõ tài nguyên, phạm vi và thời điểm không được thay đổi.
7. **Assert chi tiết nội bộ.** Test gắn chặt với cấu trúc triển khai và dễ vỡ.
8. **Bỏ qua lỗi giữa chừng.** Một phần tác dụng phụ có thể tồn tại sau exception.
9. **Không xét bất đồng bộ.** Assertion chạy quá sớm hoặc dùng thời gian chờ cố định.
10. **Không kiểm tra invariant xuyên nhánh.** Một đường lỗi có thể phá quy tắc vốn đúng ở đường thành công.
11. **Chỉ dựa vào coverage.** Mã đã chạy nhưng chưa có assertion có ý nghĩa.
12. **Không dùng test biên.** Lỗi toán tử > hoặc >= có thể sống sót.

## 23. Checklist trước khi chốt assertion

- [ ] Quy tắc nghiệp vụ và phạm vi áp dụng được xác định rõ.
- [ ] Precondition, postcondition và invariant được phân biệt.
- [ ] Các đường thành công, từ chối và lỗi quan trọng đã được chọn.
- [ ] Đã xác định dữ liệu được đọc, định nghĩa lại và sử dụng trong quyết định.
- [ ] Assertion kiểm tra kết quả và trạng thái thực tế.
- [ ] Tác dụng phụ được xác minh đúng số lần.
- [ ] Đường từ chối xác minh dữ liệu không thay đổi ngoài dự kiến.
- [ ] Đường exception kiểm tra tác động đã xảy ra trước lỗi và cleanup/bù trừ.
- [ ] Bất biến được kiểm tra trên mọi đường đi liên quan.
- [ ] Điểm quan sát đủ độc lập với logic đang kiểm tra.
- [ ] Assertion dùng đúng đơn vị, độ chính xác và quy tắc thời gian.
- [ ] Không assert chi tiết nội bộ không thuộc hợp đồng.
- [ ] Coverage được dùng để tìm đường còn thiếu, không thay thế assertion.
- [ ] Mutation hoặc lỗi đại diện được dùng để đánh giá sức mạnh test khi phù hợp.
- [ ] Mỗi assertion có liên kết truy vết đến yêu cầu và bằng chứng.

## 24. Bài tập áp dụng

Một chức năng chuyển tiền giữa hai tài khoản có quy tắc:

- Tài khoản nguồn và đích phải tồn tại.
- Cả hai tài khoản phải hoạt động.
- Số tiền phải lớn hơn 0.
- Số dư khả dụng của nguồn phải đủ.
- Phí chuyển tiền được trừ từ tài khoản nguồn.
- Giao dịch chỉ được coi là hoàn tất khi ghi nợ nguồn và ghi có đích theo mô hình nhất quán của hệ thống.

Hãy thực hiện:

1. Viết precondition, postcondition và invariant cho chuyển tiền.
2. Vẽ các đường đi cho tài khoản thiếu, tài khoản không hoạt động, số tiền không hợp lệ, thiếu số dư, thành công và lỗi giữa hai bước ghi.
3. Theo dõi amount, fee, source balance và destination balance từ định nghĩa đến các điểm sử dụng.
4. Chọn assertion cho từng đường đi, gồm phản hồi, số dư, giao dịch và tác dụng phụ.
5. Xác định assertion nào phải đúng trên mọi đường, ví dụ số dư không âm và không tạo giao dịch trùng.
6. Mô phỏng lỗi sau khi ghi nợ nhưng trước khi ghi có; xác định expected state theo hợp đồng nguyên tử hoặc bù trừ.
7. Chọn nguồn quan sát độc lập cho số dư và giao dịch.
8. Đề xuất mutation có thể kiểm tra sức mạnh của test, chẳng hạn bỏ phí hoặc đổi toán tử so sánh số dư.

**Tiêu chí tự đánh giá:** Mỗi đường đi có assertion tương ứng; bất biến không bị giới hạn ở nhánh thành công; dữ liệu được truy vết từ nguồn đến nơi sử dụng; lỗi giữa chừng không làm mất tính nhất quán; assertion đủ mạnh nhưng không phụ thuộc chi tiết triển khai không thuộc hợp đồng.

Kết hợp cấu trúc mã với bất biến nghiệp vụ giúp assertion kiểm tra đúng điều quan trọng ở từng đường thực thi. Khi nhóm xác định được nhánh, dữ liệu được sử dụng, tác dụng phụ và quy tắc phải luôn đúng, test không chỉ chứng minh mã đã chạy mà còn cung cấp bằng chứng rằng hành vi hệ thống phù hợp với yêu cầu.
