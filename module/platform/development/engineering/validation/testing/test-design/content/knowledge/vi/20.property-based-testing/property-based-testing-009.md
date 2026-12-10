# Kết hợp test dựa thuộc tính với ví dụ nghiệp vụ cụ thể

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case tốt cần có đầu vào, kết quả mong đợi và liên kết tới quy tắc nguồn. Test dựa trên ví dụ nghiệp vụ cụ thể giúp người đọc hiểu chính xác một tình huống và kết quả phải xảy ra. Kiểm thử dựa trên thuộc tính (property-based testing) kiểm tra một quy luật trên nhiều đầu vào được sinh tự động. Kết hợp hai cách giúp vừa giữ các trường hợp quan trọng, dễ review, vừa mở rộng phạm vi kiểm tra vượt ra ngoài vài bộ dữ liệu được viết thủ công.

Ví dụ, một đơn hàng có subtotal 200.000 VND, giảm giá 20.000 VND và phí giao hàng 15.000 VND phải có tổng thanh toán 195.000 VND. Test ví dụ xác nhận chính xác trường hợp này. Thuộc tính tổng quát hơn là: với mọi giỏ hàng hợp lệ, tổng thanh toán bằng subtotal trừ giảm giá hợp lệ cộng phí giao hàng. Generator có thể tạo nhiều giỏ hàng với số dòng, số lượng, đơn giá, mức giảm và phí khác nhau để tìm trường hợp công thức bị vi phạm.

Hai cách kiểm thử có vai trò khác nhau:

- Test ví dụ cụ thể neo hành vi vào tình huống nghiệp vụ đã được xác nhận.
- Property kiểm tra quy luật tổng quát trên một miền dữ liệu.
- Giá trị biên, test âm và test trạng thái bổ sung các trường hợp có rủi ro cao.
- Phản ví dụ do property tìm được có thể được rút gọn và lưu thành test ví dụ hồi quy.

Sau bài học, người học có thể:

- Phân biệt mục tiêu và giá trị của test ví dụ với test dựa thuộc tính.
- Chuyển một tình huống nghiệp vụ đã xác nhận thành ví dụ có expected result cụ thể.
- Tổng quát hóa ví dụ thành thuộc tính với miền áp dụng và tiền điều kiện rõ ràng.
- Kết hợp dữ liệu cố định, dữ liệu biên và dữ liệu được sinh.
- Chọn oracle độc lập để xác minh cả ví dụ và thuộc tính.
- Dùng phản ví dụ và shrinking để tạo regression test dễ hiểu.
- Áp dụng cách kết hợp cho tính tiền, tồn kho, phân quyền và chuyển trạng thái.
- Duy trì khả năng truy vết từ yêu cầu tới ví dụ, thuộc tính và lỗi đã phát hiện.

## 1. Vì sao cần kết hợp hai cách kiểm thử?

Test ví dụ (example-based test) kiểm tra một hoặc một số đầu vào đã chọn. Nó thường dễ đọc, dễ giải thích và phù hợp với quy tắc có kết quả cụ thể. Tuy nhiên, mỗi ví dụ chỉ chứng minh hành vi ở bộ dữ liệu đó.

Property-based test mô tả một quy luật đúng với mọi đầu vào thuộc miền đã xác định. Công cụ tạo nhiều dữ liệu để tìm phản ví dụ. Cách này có thể phát hiện lỗi ở những tổ hợp mà người viết test chưa nghĩ tới, nhưng thuộc tính có thể khó hiểu nếu không có tình huống nghiệp vụ minh họa.

| Khía cạnh | Test ví dụ cụ thể | Test dựa thuộc tính |
|---|---|---|
| Đầu vào | Bộ dữ liệu được chọn rõ ràng | Nhiều đầu vào do generator tạo |
| Expected | Kết quả cụ thể cho ví dụ | Quan hệ hoặc quy luật phải đúng |
| Điểm mạnh | Dễ đọc, dễ review, tái hiện ổn định | Khám phá nhiều giá trị và tổ hợp |
| Giới hạn | Phạm vi bị giới hạn bởi số ví dụ | Phụ thuộc chất lượng thuộc tính, generator và oracle |
| Phù hợp | Quy tắc trọng yếu, lỗi đã biết, trường hợp biên | Bất biến, quy luật lặp lại, quan hệ tổng quát |
| Kết quả thất bại | Thường chỉ rõ trường hợp sai | Có thể cần shrinking để tìm phản ví dụ nhỏ |

### Ví dụ cụ thể làm rõ ý nghĩa thuộc tính

Một thuộc tính như:

~~~text
total = subtotal - discount + shippingFee
~~~

có thể chưa đủ rõ nếu chưa biết:

- subtotal có bao gồm thuế không;
- discount có bị giới hạn tối đa không;
- shippingFee có được giảm không;
- tiền được làm tròn ở từng dòng hay ở tổng;
- có cho phép discount lớn hơn subtotal không.

Một ví dụ nghiệp vụ với dữ liệu và phép tính cụ thể buộc nhóm làm rõ các giả định. Sau khi chính sách được xác nhận, thuộc tính mới có miền áp dụng chính xác.

### Thuộc tính giúp kiểm tra nhiều hơn ví dụ ban đầu

Nếu chỉ có test với một giỏ hàng gồm hai dòng, lỗi có thể chỉ xuất hiện khi:

- danh sách có một dòng hoặc nhiều dòng;
- một dòng có số lượng lớn;
- phí giao hàng bằng 0;
- mức giảm bằng subtotal;
- giá trị tạo ra phần lẻ khi quy đổi hoặc làm tròn;
- các dòng được sắp xếp theo thứ tự khác.

Property có thể sinh các biến thể này, còn test ví dụ giữ các tình huống đại diện và quan trọng nhất.

## 2. Quy trình kết hợp ví dụ và thuộc tính

Nên bắt đầu từ quy tắc nghiệp vụ đã được xác nhận, chọn một ví dụ dễ hiểu, sau đó tổng quát hóa thành thuộc tính. Không nên viết generator trước khi hiểu quy tắc và miền dữ liệu.

### Bước 1: Chọn một quy tắc nghiệp vụ

Tìm quy tắc có thể áp dụng cho nhiều đầu vào hoặc nhiều lần thực hiện:

- Tổng tiền phải được tính theo công thức.
- Tổng phân bổ phải bảo toàn số tiền nguồn.
- Không thể đặt trước số lượng vượt tồn kho khả dụng.
- Một yêu cầu lặp với cùng khóa idempotency không tạo tác động trùng.
- Đơn không được bàn giao trước khi thanh toán và giữ hàng đạt điều kiện.

### Bước 2: Viết ví dụ nghiệp vụ chuẩn

Chọn dữ liệu dễ tính và mô tả rõ:

- Tiền điều kiện.
- Đầu vào.
- Thao tác.
- Expected result.
- Bằng chứng xác nhận.

Ví dụ chuẩn giúp các bên thống nhất ý nghĩa trước khi mở rộng phạm vi.

### Bước 3: Xác định điều gì giữ nguyên và điều gì được thay đổi

Khi tổng quát hóa, xác định:

- Các điều kiện bắt buộc của miền.
- Những tham số được phép thay đổi.
- Những giá trị bị giới hạn.
- Ngoại lệ hoặc chính sách đặc biệt.
- Các yếu tố không ảnh hưởng tới thuộc tính.

Không mở rộng một quy tắc vượt quá phạm vi. Ví dụ, tổng tiền không nhất thiết bất biến khi hoán đổi thứ tự dòng hàng nếu chính sách ưu đãi phụ thuộc thứ tự.

### Bước 4: Viết thuộc tính và tiền điều kiện

Diễn đạt thuộc tính thành mệnh đề có thể đánh giá:

~~~text
Với mọi input thuộc miền D:
    nếu Precondition(input) đúng
    thì Property(input) phải đúng
~~~

Miền và tiền điều kiện cần lấy từ hợp đồng hoặc quy tắc nguồn.

### Bước 5: Tạo generator có mục tiêu

Generator nên sinh:

- Dữ liệu phổ biến trong nghiệp vụ.
- Giá trị biên và sát biên.
- Cấu trúc nhỏ, lớn, rỗng hoặc có nhiều phần tử nếu được phép.
- Tổ hợp có tương tác giữa các tham số.
- Trường hợp từng gây lỗi.

Với test âm, tạo chiến lược riêng để sinh đầu vào vi phạm ràng buộc.

### Bước 6: Dùng chung quy tắc nhưng giữ oracle phù hợp

Test ví dụ có expected cụ thể. Property có oracle kiểm tra quan hệ tổng quát. Hai phía cần độc lập đủ mức để không cùng lặp lại một lỗi trong implementation.

### Bước 7: Giữ ví dụ và phản ví dụ thành regression

Khi property phát hiện lỗi:

1. Lưu seed và đầu vào gây lỗi.
2. Shrink để tìm phản ví dụ nhỏ hơn.
3. Xác nhận quy tắc bị vi phạm.
4. Tạo test ví dụ tái hiện lỗi.
5. Giữ property để tiếp tục khám phá các trường hợp khác.

## 3. Ví dụ chính: tính tổng tiền đơn hàng

Giả sử chính sách đã được xác nhận cho phạm vi bài toán:

- Mỗi dòng hàng có số lượng nguyên dương.
- Đơn giá không âm và các dòng dùng cùng loại tiền tệ.
- subtotal là tổng số lượng nhân đơn giá của từng dòng.
- discount là khoản giảm hợp lệ và không vượt subtotal.
- shippingFee không âm và không nằm trong cơ sở giảm giá.
- total là subtotal trừ discount cộng shippingFee.
- Các giá trị tiền được lưu bằng đơn vị nhỏ nhất của tiền tệ, tránh số thực nhị phân.

### Test ví dụ cụ thể

**TC-EX-CART-01 — Tính tổng cho giỏ hàng có hai dòng**

| Dữ liệu | Giá trị |
|---|---:|
| Dòng 1 | 2 × 50.000 = 100.000 VND |
| Dòng 2 | 1 × 100.000 = 100.000 VND |
| Subtotal | 200.000 VND |
| Discount | 20.000 VND |
| Shipping fee | 15.000 VND |
| **Expected total** | **195.000 VND** |

Test này xác minh một tình huống rõ ràng và dễ review. Nếu kết quả khác 195.000 VND, người kiểm thử có thể đối chiếu từng thành phần.

### Thuộc tính tổng quát

Với danh sách dòng hàng hợp lệ L:

\[
subtotal = \sum_{i=1}^{n}(quantity_i \times unitPrice_i)
\]

\[
total = subtotal - discount + shippingFee
\]

Tiền điều kiện:

- Danh sách có ít nhất một dòng nếu chính sách không cho giỏ rỗng.
- quantity_i là số nguyên dương.
- unitPrice_i không âm.
- 0 ≤ discount ≤ subtotal.
- shippingFee không âm.
- Các giá trị cùng loại tiền và cùng đơn vị.

Property:

~~~text
for every valid cart:
    calculateTotal(cart)
        == referenceSubtotal(cart)
           - cart.discount
           + cart.shippingFee
~~~

### Các ví dụ cố định bổ sung

| Test ID | Subtotal | Discount | Shipping | Expected total | Mục tiêu |
|---|---:|---:|---:|---:|---|
| TC-EX-CART-02 | 100.000 | 0 | 0 | 100.000 | Không có giảm giá và phí |
| TC-EX-CART-03 | 100.000 | 100.000 | 15.000 | 15.000 | Giảm bằng toàn bộ subtotal |
| TC-EX-CART-04 | 100.000 | 20.000 | 0 | 80.000 | Miễn phí giao hàng |
| TC-EX-CART-05 | 200.000 | 20.000 | 15.000 | 195.000 | Giá trị chuẩn có nhiều dòng |

Các ví dụ cố định giúp bảo vệ các tình huống nghiệp vụ đã chọn. Property mở rộng kiểm tra nhiều số lượng, đơn giá, số dòng và phí khác nhau.

### Thuộc tính quan hệ bổ sung

Nếu thứ tự dòng hàng không ảnh hưởng chính sách:

~~~text
total(cart.items) = total(permutation(cart.items))
~~~

Nếu tăng shippingFee thêm một lượng delta không âm, trong khi các yếu tố khác giữ nguyên:

~~~text
total(cart with shippingFee + delta)
    = total(cart) + delta
~~~

Nếu tăng số lượng một dòng với đơn giá không âm, subtotal không được giảm. Tuy nhiên, total cuối có thể phụ thuộc ngưỡng ưu đãi; cần phát biểu thuộc tính cho đúng đại lượng.

### Ví dụ phản ví dụ do property tìm được

Giả sử generator tạo giỏ có ba dòng và property phát hiện tổng bị lệch một đơn vị khi có phần lẻ ở bước quy đổi. Shrinker rút gọn giỏ còn một dòng và một mức phí nhỏ, làm lộ nguyên nhân là làm tròn ở từng bước không nhất quán.

Sau khi xác nhận chính sách làm tròn, lưu bộ dữ liệu nhỏ đó thành test ví dụ hồi quy. Giữ property tổng tiền để tiếp tục thử các giá trị khác.

## 4. Ví dụ: tồn kho và giới hạn phân bổ

Giả sử kho quản lý:

- onHand: số lượng vật lý hiện có.
- available: số lượng có thể giữ cho đơn mới.
- reserved: số lượng đã giữ nhưng chưa xuất.

Trong phạm vi không có hàng hỏng hoặc hàng bị khóa riêng:

~~~text
available >= 0
reserved >= 0
available + reserved <= onHand
~~~

### Test ví dụ cụ thể

Ban đầu:

| Trường | Giá trị |
|---|---:|
| onHand | 10 |
| available | 10 |
| reserved | 0 |

Thao tác giữ 3 đơn vị:

| Trường | Trước | Sau |
|---|---:|---:|
| onHand | 10 | 10 |
| available | 10 | 7 |
| reserved | 0 | 3 |

Expected: 7 + 3 ≤ 10, số lượng không âm và đơn được giữ đúng 3 đơn vị.

### Property trên nhiều thao tác

Với mọi chuỗi lệnh hợp lệ:

~~~text
available >= 0
reserved >= 0
available + reserved <= onHand
~~~

Generator tạo chuỗi Reserve, Release và Dispatch theo các điều kiện hợp lệ. Sau mỗi lệnh, kiểm tra bất biến. Với lệnh không hợp lệ, dùng bộ test âm riêng để xác minh hệ thống từ chối mà không làm thay đổi tồn kho.

### Ví dụ test cố định và biến thể

| Test ID | Trạng thái ban đầu | Thao tác | Expected |
|---|---|---|---|
| TC-EX-STOCK-01 | 10 khả dụng | Giữ 3 | available = 7, reserved = 3 |
| TC-EX-STOCK-02 | 10 khả dụng | Giữ 10 | available = 0, reserved = 10 |
| TC-EX-STOCK-03 | 10 khả dụng | Giữ 11 | Từ chối; số liệu giữ nguyên |
| TC-EX-STOCK-04 | 7 khả dụng, 3 đã giữ | Giải phóng 2 | available = 9, reserved = 1 |

Property giúp thử nhiều chuỗi giữ, giải phóng và xuất kho. Test ví dụ bảo vệ các kịch bản quan trọng và dễ hiểu.

Lưu ý: khi xuất kho, onHand và reserved cần được cập nhật theo quy tắc cụ thể. Nếu mô hình có hàng đang vận chuyển, hàng lỗi hoặc điều chỉnh kiểm kê, bất biến phải mở rộng để phản ánh đúng các nhóm tồn kho.

## 5. Ví dụ: quyền truy cập hóa đơn

Giả sử chính sách:

- Tài khoản phải đang hoạt động và không bị khóa.
- Người dùng được xem hóa đơn nếu là chủ đơn hoặc có quyền kế toán đối với đúng pháp nhân.

Quyết định:

~~~text
CAN_VIEW =
    accountActive
    AND NOT accountLocked
    AND (isOrderOwner OR (hasBillingPermission AND legalEntityMatches))
~~~

### Test ví dụ cụ thể

| Test ID | Active | Locked | Owner | Billing permission | Đúng pháp nhân | Expected |
|---|---|---|---|---|---|---|
| TC-EX-AUTH-01 | Có | Không | Có | Không | Không áp dụng | Cho phép |
| TC-EX-AUTH-02 | Có | Không | Không | Có | Có | Cho phép |
| TC-EX-AUTH-03 | Có | Không | Không | Có | Không | Từ chối |
| TC-EX-AUTH-04 | Không | Không | Có | Không | Không áp dụng | Từ chối |
| TC-EX-AUTH-05 | Có | Có | Có | Không | Không áp dụng | Từ chối |

Các ví dụ này neo chính sách vào những nhánh quan trọng. Property có thể sinh nhiều người dùng, vai trò, hóa đơn và quan hệ pháp nhân để kiểm tra quy tắc trên một miền rộng hơn.

### Thuộc tính phân quyền

Với mọi người dùng và hóa đơn trong miền kiểm thử:

~~~text
if not accountActive or accountLocked:
    access must be denied

if not isOrderOwner
   and not (hasBillingPermission and legalEntityMatches):
    access must be denied
~~~

Thuộc tính cho phép cần được viết đối xứng:

~~~text
if accountActive
   and not accountLocked
   and (isOrderOwner
        or (hasBillingPermission and legalEntityMatches)):
    access is allowed
~~~

Không chỉ kiểm tra phản hồi cho phép/từ chối. Cần xác minh nội dung hóa đơn không bị trả về khi từ chối và không thể truy cập dữ liệu thuộc pháp nhân khác.

Generator phải tạo quan hệ chủ sở hữu, quyền và pháp nhân độc lập có kiểm soát. Nếu mọi dữ liệu sinh đều có quyền hợp lệ, property không kiểm tra được nhánh từ chối.

## 6. Ví dụ: quy trình và trạng thái đơn hàng

Một số quy luật chỉ đúng sau chuỗi thao tác. Khi đó, kết hợp test ví dụ theo kịch bản với stateful property.

Giả sử quy tắc:

- Chỉ bàn giao đơn khi thanh toán đã được xác nhận và hàng đã được giữ.
- Không tạo vận đơn cho đơn đã hủy.
- Gửi lại cùng lệnh tạo vận đơn với cùng idempotency key không tạo vận đơn thứ hai.

### Test ví dụ cụ thể

| Test ID | Trạng thái ban đầu | Chuỗi thao tác | Expected |
|---|---|---|---|
| TC-EX-ORDER-01 | Chờ thanh toán, chưa giữ hàng | Thanh toán thành công → giữ hàng thành công → bàn giao | Được bàn giao; có một vận đơn |
| TC-EX-ORDER-02 | Chờ thanh toán | Thử bàn giao trước thanh toán | Từ chối; không tạo vận đơn |
| TC-EX-ORDER-03 | Đã hủy, hàng đã giải phóng | Gửi yêu cầu bàn giao | Từ chối; trạng thái vẫn hủy |
| TC-EX-ORDER-04 | Đã thanh toán, đã giữ hàng | Gửi hai lần cùng lệnh tạo vận đơn và cùng key | Chỉ có một vận đơn |

### Stateful property

Với mọi chuỗi lệnh được sinh trong miền:

~~~text
shipmentCreated
    => paymentCaptured AND stockReservedOrDispatched

orderCancelled
    => no new shipment may be created

same idempotency key
    => no duplicate shipment side effect
~~~

Các mệnh đề cần gắn với đúng thời điểm quan sát. Ví dụ, nếu trạng thái đơn được cập nhật bất đồng bộ, hãy xác định điều kiện hội tụ trước khi kiểm tra bất biến tổng thể.

### Mô hình tham chiếu

Có thể duy trì một model đơn giản chứa:

- orderStatus;
- paymentStatus;
- inventoryStatus;
- shipmentCount.

Generator tạo chuỗi lệnh hợp lệ và một số sự kiện lặp hoặc sai thứ tự có chủ đích. Sau mỗi lệnh, so sánh trạng thái hệ thống với model hoặc kiểm tra bất biến. Model phải được xây độc lập đủ mức với implementation.

## 7. Thiết kế bộ dữ liệu kết hợp: ví dụ cố định và generator

Một bộ test thực tế có thể gồm ba lớp dữ liệu:

### Lớp 1: Ví dụ nghiệp vụ cố định

Chọn một số kịch bản đại diện:

- Trường hợp thông thường.
- Trường hợp không có tùy chọn.
- Trường hợp tại ngưỡng chính sách.
- Trường hợp ngoại lệ hoặc từ chối.
- Lỗi lịch sử đã được sửa.

Các ví dụ này nên có dữ liệu và expected rõ ràng, dễ chạy lại và dễ đọc trong báo cáo.

### Lớp 2: Dữ liệu property được sinh

Generator tạo nhiều biến thể trong miền:

- Nhiều số lượng, đơn giá và số dòng.
- Nhiều cấu hình quyền và quan hệ thực thể.
- Nhiều chuỗi thao tác trạng thái.
- Nhiều cấu trúc dữ liệu và trường tùy chọn.

Ưu tiên giá trị biên, cấu trúc rỗng/nhỏ/lớn và các tổ hợp từng gây lỗi.

### Lớp 3: Test âm có chủ đích

Generator âm hoặc test ví dụ riêng tạo đầu vào vi phạm:

- Tổng giảm giá lớn hơn subtotal.
- Yêu cầu giữ hàng vượt available.
- Người dùng không có quyền truy cập hóa đơn.
- Bàn giao đơn khi chưa đạt điều kiện.
- Gửi payload sai kiểu hoặc thiếu trường bắt buộc.

Expected phải xác định hệ thống từ chối hoặc xử lý theo hợp đồng và không tạo tác động dữ liệu một phần.

### Không trộn expected của ba lớp

Test ví dụ cần kết quả cụ thể. Property cần quan hệ tổng quát. Test âm cần hành vi từ chối. Dùng đúng oracle cho từng mục tiêu giúp kết quả dễ hiểu và tránh một test vừa kiểm tra quá nhiều thứ.

## 8. Oracle độc lập cho ví dụ và thuộc tính

Oracle là cách xác định kết quả đúng. Cả test ví dụ và property đều cần oracle, nhưng cách thể hiện có thể khác nhau.

| Mục tiêu | Oracle cho ví dụ | Oracle cho property |
|---|---|---|
| Tính tiền | Tổng cụ thể đã tính độc lập | Công thức tham chiếu trên dữ liệu sinh |
| Tồn kho | Số lượng trước/sau một thao tác cụ thể | Bất biến trên mọi bước của chuỗi lệnh |
| Phân quyền | Kết quả cho một người dùng và hóa đơn | Mệnh đề quyền trên nhiều quan hệ sinh |
| Chuyển trạng thái | Trạng thái sau một chuỗi sự kiện cụ thể | Bất biến và model tham chiếu trên nhiều chuỗi |
| Tuần tự hóa | Payload cụ thể và cấu trúc mong đợi | Quan hệ round-trip trên nhiều object |

### Tránh dùng cùng logic ở hai phía

Nếu hàm calculateTotal bị sai, không nên dùng chính hàm đó để tạo expected của test ví dụ và tính expected trong property. Hãy tính expected bằng công thức hoặc model tham chiếu độc lập.

Nếu generator và implementation cùng dùng một thư viện chuyển đổi có cùng lỗi, property có thể pass sai. Với quy tắc quan trọng, dùng oracle khác cách triển khai hoặc kiểm tra thêm bất biến độc lập.

### Ví dụ cụ thể có thể kiểm tra thuộc tính tổng quát

Một ví dụ cố định nên là thành viên của miền property. Nếu property không đúng với chính ví dụ đã được xác nhận, có thể:

- Thuộc tính tổng quát sai.
- Tiền điều kiện chưa đầy đủ.
- Ví dụ được hiểu sai.
- Oracle không nhất quán.

Sự khác biệt cần được điều tra, không tự sửa test để làm chúng pass.

## 9. Giá trị biên trong bộ test kết hợp

Generator ngẫu nhiên có thể hiếm khi tạo đúng giá trị biên. Vì vậy, hãy giữ các ví dụ biên cố định và đồng thời tăng trọng số sinh quanh biên.

Ví dụ với giới hạn số lượng từ 1 đến 100:

| Test ID | Quantity | Mục tiêu |
|---|---:|---|
| TC-EX-BOUND-01 | 0 | Ngay dưới miền hợp lệ |
| TC-EX-BOUND-02 | 1 | Biên dưới hợp lệ |
| TC-EX-BOUND-03 | 2 | Giá trị ngay trên biên dưới |
| TC-EX-BOUND-04 | 99 | Giá trị ngay dưới biên trên |
| TC-EX-BOUND-05 | 100 | Biên trên hợp lệ |
| TC-EX-BOUND-06 | 101 | Ngay trên miền hợp lệ |

Property có thể kiểm tra với mọi quantity hợp lệ:

~~~text
1 <= quantity <= 100
~~~

Và property âm có thể kiểm tra mọi giá trị ngoài miền đều bị từ chối. Tuy nhiên, các test cố định tại 0, 1, 100 và 101 vẫn hữu ích vì chúng chỉ rõ chính xác biên được mong đợi.

### Biên kết hợp nhiều tham số

Với quy tắc tổng số người không vượt quá capacity:

~~~text
adultCount + childCount <= capacity
~~~

Giữ capacity = 100 và adultCount = 40, chọn childCount là 59, 60 và 61 để kiểm tra dưới, đúng tại và vượt biên. Property có thể sinh nhiều cặp số, còn ví dụ cố định bảo vệ các điểm biên đã biết.

## 10. Phản ví dụ, shrinking và regression

Property có thể tìm ra một đầu vào làm quy luật thất bại mà bộ ví dụ thủ công chưa có. Dữ liệu ban đầu đôi khi lớn hoặc khó đọc. Shrinking rút gọn phản ví dụ nhưng vẫn giữ lỗi.

### Quy trình xử lý phản ví dụ

1. Lưu seed, phiên bản và đầu vào đã sinh.
2. Chạy lại để xác nhận lỗi tái lập.
3. Shrink dữ liệu hoặc chuỗi thao tác.
4. Xác định quy tắc và điều kiện chính gây lỗi.
5. Kiểm tra expected bằng oracle độc lập.
6. Tạo test ví dụ hồi quy với dữ liệu nhỏ.
7. Giữ property để tiếp tục khám phá các trường hợp khác.

### Ví dụ

Một property kiểm tra rằng sắp xếp không làm mất phần tử thất bại với danh sách dài 40 phần tử. Shrinking rút gọn còn hai phần tử trùng nhau và cho thấy implementation loại bỏ phần tử trùng ngoài ý muốn.

Test hồi quy cụ thể:

~~~text
Input: [A, A]
Operation: sort
Expected: [A, A]
Property: multiset(output) = multiset(input)
~~~

Test ví dụ nhỏ làm lỗi dễ hiểu. Property vẫn kiểm tra nhiều danh sách khác để tìm các biến thể tiếp theo.

### Không thay property bằng phản ví dụ đã thu nhỏ

Một test regression chỉ bảo vệ một trường hợp. Nếu xóa property sau khi thêm regression, nhóm mất khả năng khám phá những đầu vào chưa biết. Nên giữ cả hai nếu chi phí chạy phù hợp.

## 11. Tổ chức chạy và báo cáo kết quả

Để bộ test dễ bảo trì, có thể phân loại:

- **Examples:** test ví dụ cố định, nhanh và dễ đọc.
- **Properties:** test sinh dữ liệu, kiểm tra quy luật.
- **Boundaries:** test biên cố định và sát biên.
- **Negative:** test đầu vào vi phạm.
- **Regression:** test phản ví dụ từ lỗi đã xác nhận.
- **Stateful:** test thuộc tính trên chuỗi thao tác.

### Ghi thông tin chạy property

Khi property thất bại, báo cáo nên có:

- Property ID và tên thuộc tính.
- Số lần thử và cấu hình generator.
- Seed hoặc cách tái lập.
- Dữ liệu đầu vào sau shrinking.
- Phiên bản mã, thư viện và môi trường.
- Kết quả oracle và kết quả thực tế.
- Defect ID nếu đã xác nhận.
- Regression Test ID được tạo sau khi sửa.

Không chỉ báo “property failed after 2.000 runs”. Cần giữ dữ liệu đủ để người khác tái hiện và hiểu quy tắc bị vi phạm.

### Chọn số lần sinh

Số lần sinh phụ thuộc:

- Độ rộng miền dữ liệu.
- Độ phức tạp của generator.
- Tần suất lỗi dự kiến.
- Chi phí thực thi.
- Mức rủi ro của quy tắc.

Chạy nhiều lần hơn không tự động làm test tốt hơn nếu generator chỉ tạo các giá trị tương tự. Hãy cải thiện phân bố dữ liệu, tăng trọng số cho biên và thêm generator cho các cấu trúc hoặc trạng thái khác nhau.

### Tái lập kết quả

Trong CI, nên có cách tái chạy đúng seed hoặc lưu payload thất bại. Với lỗi quan trọng, chuyển phản ví dụ thành regression cố định để không phụ thuộc vào seed hoặc thuật toán generator trong tương lai.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ dùng ví dụ cố định | Không khám phá đủ miền dữ liệu | Bổ sung property cho quy luật tổng quát |
| Chỉ dùng property | Quy tắc khó đọc và thiếu ví dụ nghiệp vụ rõ | Giữ ví dụ đại diện cho từng nhánh quan trọng |
| Tổng quát hóa quá rộng | Thuộc tính không đúng với ngoại lệ hợp lệ | Ghi tiền điều kiện và phạm vi |
| Dùng ví dụ làm oracle duy nhất cho mọi dữ liệu | Không có cách tính expected tổng quát | Tạo oracle độc lập |
| Generator bỏ qua biên | Lỗi ngưỡng ít được phát hiện | Giữ test biên cố định và sinh có trọng số |
| Dữ liệu sinh vi phạm miền hợp lệ | Báo lỗi sai hoặc kiểm tra hành vi chưa đặc tả | Dùng generator hợp lệ và test âm riêng |
| Dùng cùng implementation làm oracle | Lỗi chung ở hai phía làm test pass giả | Dùng công thức hoặc model độc lập |
| Không lưu seed và payload | Khó tái lập lỗi | Lưu seed, đầu vào shrink và phiên bản |
| Xóa property sau khi tạo regression | Mất khả năng khám phá lỗi mới | Giữ property cùng test ví dụ |
| Không kiểm tra điều kiện bất đồng bộ | Báo lỗi khi hệ thống vẫn đang hội tụ | Xác định thời điểm và điều kiện chờ |
| Để một test kiểm tra quá nhiều quy tắc | Khó định vị nguyên nhân thất bại | Tách property theo quy luật và giữ liên kết giữa chúng |

## 13. Mẫu thiết kế cặp ví dụ và thuộc tính

### Mẫu đặc tả quy tắc

| Trường | Nội dung |
|---|---|
| Requirement / Rule ID | Nguồn quy tắc |
| Business scenario | Tình huống nghiệp vụ cụ thể |
| Example Test ID | Test ví dụ đại diện |
| Property ID | Thuộc tính tổng quát |
| Domain | Miền dữ liệu hoặc trạng thái |
| Preconditions | Điều kiện để quy tắc áp dụng |
| Property statement | Mệnh đề cần đúng |
| Oracle | Cách xác minh độc lập |
| Generator | Cách sinh dữ liệu |
| Boundary examples | Các giá trị biên cố định |
| Negative examples | Các đầu vào vi phạm cần từ chối |
| Regression links | Test hồi quy từ lỗi đã xác nhận |

### Mẫu test ví dụ

~~~text
Test ID:
Requirement / Rule ID:
Business scenario:
Preconditions:
Input:
Action:
Expected result:
Evidence / Oracle:
Related Property ID:
~~~

### Mẫu property

~~~text
Property ID:
Requirement / Rule ID:
Tên thuộc tính:

Domain:
Precondition:
Property statement:

Generator:
- Dữ liệu phổ biến:
- Giá trị biên:
- Ràng buộc giữa trường:
- Biến thể rủi ro:

Oracle:
Expected relation:
Số lần chạy / seed:
Shrinking:
Counterexample:
Regression Test ID:
Related Example Test IDs:
~~~

### Ma trận truy vết ví dụ

| Requirement / Rule | Example Test | Property | Boundary / Negative | Regression |
|---|---|---|---|---|
| RULE-CART-01: Công thức tổng tiền | TC-EX-CART-01 | PROP-CART-TOTAL-01 | TC-EX-CART-02 đến 05 | TC-REG-CART-ROUND-01 |
| INV-STOCK-01: Không giữ vượt khả dụng | TC-EX-STOCK-01, 03 | PROP-STOCK-01 | Giữ đúng và vượt available | TC-REG-STOCK-RACE-01 |
| RULE-AUTH-01: Quyền xem hóa đơn | TC-EX-AUTH-01 đến 05 | PROP-AUTH-01 | Người khác pháp nhân, tài khoản khóa | TC-REG-AUTH-REVOKE-01 |
| INV-ORDER-01: Không bàn giao trước điều kiện | TC-EX-ORDER-01 đến 04 | PROP-ORDER-FLOW-01 | Bàn giao sớm, callback lặp | TC-REG-ORDER-RETRY-01 |

Các ID trong bảng là ví dụ minh họa. Trong dự án thực tế, dùng mã yêu cầu và test đã được quản lý trong hệ thống của nhóm.

## 14. Quy trình áp dụng trong dự án

1. **Chọn quy tắc:** lấy từ yêu cầu hoặc bất biến đã xác nhận.
2. **Viết ví dụ chuẩn:** chọn dữ liệu dễ hiểu và expected result cụ thể.
3. **Review ví dụ:** xác nhận các giả định về đơn vị, trạng thái, ngoại lệ và thời điểm.
4. **Tổng quát hóa:** xác định miền, tiền điều kiện và thuộc tính.
5. **Xây generator:** sinh dữ liệu hợp lệ, biên và biến thể có rủi ro.
6. **Xác định oracle:** dùng công thức, model hoặc quan hệ độc lập.
7. **Chạy property:** lưu seed, số lần thử và phản ví dụ.
8. **Tạo regression:** shrink phản ví dụ và lưu test ví dụ sau khi lỗi được xác nhận.
9. **Duy trì bộ test:** giữ ví dụ, property, boundary và negative theo mục tiêu riêng.
10. **Truy vết:** liên kết Requirement ID, Rule ID, Example Test ID, Property ID và Regression ID.

## 15. Checklist trước khi hoàn tất

- [ ] Quy tắc nguồn và phạm vi áp dụng đã được xác nhận.
- [ ] Có ít nhất một ví dụ nghiệp vụ rõ với đầu vào và expected result cụ thể.
- [ ] Thuộc tính tổng quát hóa đúng quy tắc và không bỏ sót ngoại lệ.
- [ ] Miền dữ liệu và tiền điều kiện được ghi rõ.
- [ ] Generator tạo dữ liệu có ý nghĩa và tuân thủ constraint.
- [ ] Giá trị biên được giữ trong các ví dụ cố định hoặc được sinh có trọng số.
- [ ] Test âm được tách riêng khi cần kiểm tra hành vi từ chối.
- [ ] Oracle độc lập với implementation.
- [ ] Ví dụ cố định thuộc miền áp dụng của property hoặc có lý do ngoại lệ rõ.
- [ ] Phản ví dụ có seed và dữ liệu sau shrinking để tái lập.
- [ ] Lỗi đã xác nhận được lưu thành regression test.
- [ ] Property vẫn được giữ để khám phá các đầu vào khác.
- [ ] Test trạng thái xác định rõ thời điểm kiểm tra bất biến.
- [ ] Ma trận truy vết liên kết yêu cầu, ví dụ, property và regression.

## Kết luận

Test ví dụ cụ thể giúp làm rõ quy tắc bằng dữ liệu và kết quả dễ review; property-based testing mở rộng việc kiểm tra quy luật trên nhiều đầu vào được sinh. Cách kết hợp hiệu quả bắt đầu từ một quy tắc đã xác nhận, tạo ví dụ chuẩn, tổng quát hóa thành thuộc tính có miền và tiền điều kiện rõ, rồi dùng generator và oracle độc lập để khám phá thêm. Khi phản ví dụ được shrink và lưu thành regression, nhóm vừa giữ được tình huống nghiệp vụ dễ hiểu vừa tiếp tục phát hiện các biến thể lỗi mới.
