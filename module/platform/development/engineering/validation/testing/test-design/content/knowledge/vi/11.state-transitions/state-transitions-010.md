# Giới hạn mô hình khi hệ thống có nhiều trạng thái đồng thời

Trong **VALIDATION_TESTING_TEST_DESIGN**, mô hình chuyển trạng thái giúp mô tả hệ thống có thể đi từ trạng thái nào sang trạng thái nào khi nhận một sự kiện. Mô hình đơn giản thường giả định tại một thời điểm đối tượng chỉ có một trạng thái chính. Nhưng hệ thống thực tế thường duy trì nhiều khía cạnh trạng thái cùng lúc: đơn hàng có trạng thái thanh toán, xử lý kho, giao hàng, hoàn tiền và thông báo. Các khía cạnh này có thể thay đổi độc lập hoặc phối hợp qua sự kiện bất đồng bộ.

Nếu gộp tất cả khía cạnh vào một máy trạng thái phẳng, số trạng thái kết hợp có thể tăng rất nhanh. Nếu tách chúng thành các mô hình độc lập mà không mô tả quan hệ, nhóm lại có thể bỏ sót những tổ hợp bất hợp lệ, sự kiện đến sai thứ tự hoặc lỗi đồng bộ. Vì vậy, người thiết kế cần hiểu giới hạn của mô hình đơn trạng thái, biết cách biểu diễn các vùng trạng thái song song và chọn kiểm thử tương tác theo rủi ro.

Sau bài học, người học có thể:

- Giải thích vì sao nhiều khía cạnh trạng thái tạo ra không gian trạng thái kết hợp lớn.
- Phân biệt trạng thái tổng thể, trạng thái thành phần và các vùng trạng thái song song.
- Nhận diện tổ hợp hợp lệ, tổ hợp không thể xảy ra và bất biến giữa các trạng thái.
- Hiểu giới hạn của mô hình trạng thái phẳng khi có xử lý bất đồng bộ và sự kiện đến sai thứ tự.
- Chọn kỹ thuật giảm số trường hợp mà vẫn giữ được độ bao phủ chuyển trạng thái có ý nghĩa.
- Thiết kế test cho tương tác, điều kiện cạnh tranh và phục hồi sau lỗi.
- Ghi lại trạng thái ban đầu, sự kiện, kết quả và khả năng truy vết.

## 1. Vì sao một đối tượng có thể có nhiều trạng thái cùng lúc?

Một đối tượng nghiệp vụ thường có nhiều khía cạnh cần theo dõi. Ví dụ, một đơn hàng không chỉ có trạng thái “Đang xử lý” hoặc “Đã hoàn tất”. Nó có thể đồng thời có:

- Trạng thái thanh toán: Chưa thanh toán, Đã xác thực, Đã thu tiền, Thất bại, Đã hoàn tiền.
- Trạng thái kho: Chưa giữ hàng, Đã giữ hàng, Đã xuất kho, Đã giải phóng hàng.
- Trạng thái giao hàng: Chưa tạo vận đơn, Đã bàn giao, Đang giao, Đã giao, Giao thất bại.
- Trạng thái thông báo: Chờ gửi, Đã gửi, Gửi lỗi.
- Trạng thái yêu cầu hủy: Không có yêu cầu, Đang yêu cầu, Đã chấp nhận, Bị từ chối.

Các khía cạnh này không nhất thiết chuyển trạng thái cùng lúc. Ví dụ, thanh toán có thể đã thu tiền trong khi kho đang chuẩn bị hàng; thông báo có thể đang chờ gửi dù đơn đã được xác nhận. Nếu chỉ có một trường trạng thái tổng quát, các tình huống này dễ bị mô tả thiếu hoặc bị ép vào một trạng thái quá rộng.

### Trạng thái tổng thể và trạng thái thành phần

**Trạng thái thành phần** mô tả một khía cạnh riêng, chẳng hạn PaymentStatus hoặc FulfillmentStatus. **Trạng thái tổng thể** là cách hệ thống diễn giải nhiều trạng thái thành phần để phục vụ giao diện, báo cáo hoặc quy trình cấp cao.

Ví dụ:

| Khía cạnh | Trạng thái thành phần | Ý nghĩa |
|---|---|---|
| Thanh toán | Đã thu tiền | Nhà cung cấp xác nhận khoản thu |
| Kho | Đã giữ hàng | Số lượng được dành cho đơn |
| Giao hàng | Chưa bàn giao | Hàng chưa rời kho |
| Thông báo | Đã gửi | Khách đã được gửi thông báo xác nhận |

Trạng thái tổng thể của đơn có thể được hiển thị là “Đang xử lý”. Tuy nhiên, nhãn này không thay thế thông tin thành phần. Khi điều tra lỗi, nhóm cần biết khoản thu đã hoàn tất nhưng hàng chưa được bàn giao hay thông báo chưa gửi.

### Không nên giả định mọi khía cạnh chuyển cùng nhau

Một thao tác nghiệp vụ có thể tạo ra nhiều thay đổi, nhưng các thay đổi đó có thể xảy ra ở thời điểm khác nhau. Ví dụ, sau khi thanh toán thành công:

1. Hệ thống ghi nhận khoản thu.
2. Hệ thống yêu cầu kho giữ hàng.
3. Dịch vụ thông báo nhận sự kiện để gửi email.
4. Dịch vụ giao hàng tạo vận đơn ở bước tiếp theo.

Nếu một bước bị lỗi hoặc chậm, trạng thái các thành phần có thể tạm thời khác nhau. Mô hình cần thể hiện những trạng thái trung gian được phép và cách hệ thống phục hồi.

## 2. Không gian trạng thái kết hợp tăng nhanh như thế nào?

Giả sử hệ thống có n thành phần trạng thái. Thành phần thứ i có k_i trạng thái có thể nhận. Nếu xem các thành phần độc lập, số tổ hợp lý thuyết của trạng thái tổng thể là tích các số trạng thái:

~~~text
N = k1 × k2 × ... × kn
~~~

Ví dụ một đơn hàng có bốn khía cạnh:

| Thành phần | Số trạng thái minh họa |
|---|---:|
| Thanh toán | 5 |
| Kho | 4 |
| Giao hàng | 5 |
| Thông báo | 3 |
| **Tổng tổ hợp lý thuyết** | **5 × 4 × 5 × 3 = 300** |

Chỉ bốn thành phần đã tạo ra 300 tổ hợp lý thuyết. Nếu thêm hoàn tiền, hủy đơn, đối soát hoặc khiếu nại, số lượng tiếp tục tăng.

### Tổ hợp lý thuyết không đồng nghĩa tổ hợp có thể đạt tới

Không phải mọi tổ hợp đều hợp lệ hoặc có thể xuất hiện trong luồng nghiệp vụ. Ví dụ:

- Giao hàng đã hoàn tất nhưng kho chưa từng xuất hàng có thể vi phạm quy tắc.
- Đơn đã hủy và hàng đã giải phóng có thể không cho phép chuyển sang Đang giao.
- Thông báo đã gửi có thể xuất hiện trước khi đơn hoàn tất nếu thông báo chỉ xác nhận thanh toán; vì vậy cần hiểu chính xác thông báo nào đang được xét.

Các bất biến và ràng buộc làm giảm số trạng thái có thể đạt tới. Tuy nhiên, không nên tự loại bỏ một tổ hợp chỉ vì nó “có vẻ không thể xảy ra”. Hãy xác định ràng buộc nghiệp vụ hoặc kỹ thuật chứng minh tổ hợp đó không thể đạt tới, rồi kiểm tra ranh giới phù hợp để bảo vệ ràng buộc.

### Trạng thái có thể đạt tới và trạng thái không thể đạt tới

- **Có thể đạt tới (reachable):** tồn tại một chuỗi sự kiện hợp lệ từ trạng thái khởi đầu dẫn đến trạng thái đó.
- **Không thể đạt tới (unreachable):** không có chuỗi sự kiện hợp lệ nào theo mô hình dẫn tới tổ hợp đó.
- **Không hợp lệ (invalid):** tổ hợp vi phạm một quy tắc hoặc bất biến của hệ thống.
- **Chưa xác định:** đặc tả chưa nói tổ hợp có được phép hay không; cần làm rõ trước khi dùng làm expected result.

Phân biệt “không thể đạt tới” với “không được phép” rất quan trọng. Một tổ hợp không được phép vẫn có thể xuất hiện do lỗi tích hợp, dữ liệu cũ hoặc sự kiện đến sai thứ tự. Hệ thống cần có hành vi bảo vệ khi gặp dữ liệu như vậy.

## 3. Giới hạn của máy trạng thái phẳng

Máy trạng thái phẳng mô tả một tập trạng thái và các chuyển tiếp giữa chúng. Nó dễ hiểu khi đối tượng chỉ có một vòng đời tương đối đơn giản. Nhưng khi nhiều khía cạnh cùng hoạt động, cách biểu diễn phẳng có một số giới hạn.

### Bùng nổ số trạng thái

Nếu kết hợp tất cả trạng thái thành một tên duy nhất, mỗi tổ hợp sẽ trở thành một trạng thái phẳng mới. Ví dụ:

- Đã thu tiền + Đã giữ hàng + Chưa giao + Đã gửi thông báo.
- Đã thu tiền + Đã giữ hàng + Chưa giao + Gửi thông báo lỗi.
- Đã thu tiền + Đã xuất kho + Đang giao + Đã gửi thông báo.

Danh sách trạng thái sẽ phình to khi thêm một khía cạnh. Mô hình khó đọc, khó review và khó cập nhật khi một thành phần được bổ sung trạng thái.

### Chuyển tiếp bị nhân bản

Một sự kiện như “Đã thu tiền” có thể cần được mô tả trong nhiều trạng thái kết hợp khác nhau. Nếu trạng thái kho hoặc thông báo thay đổi, cùng một chuyển tiếp có thể phải lặp lại trong nhiều nhánh. Việc lặp làm tăng nguy cơ mô hình không nhất quán.

### Khó biểu diễn các khía cạnh độc lập

Nếu thông báo gửi lỗi không làm thay đổi trạng thái thanh toán, mô hình phẳng vẫn phải tạo các trạng thái kết hợp để thể hiện cả hai kết quả. Điều này khiến một thay đổi nhỏ trong thành phần thông báo có thể làm mô hình đơn hàng lớn hơn nhiều.

### Dễ che giấu trạng thái trung gian

Một trạng thái tổng quát như “Đang xử lý” có thể che giấu việc khoản thu đã hoàn tất nhưng kho chưa giữ hàng. Nếu không biểu diễn trạng thái thành phần, nhóm khó xác định hành động nào được phép tiếp theo và lỗi nào cần phục hồi.

### Khó thể hiện sự kiện đến đồng thời hoặc sai thứ tự

Máy trạng thái phẳng thường giả định các sự kiện được xử lý theo một thứ tự rõ ràng. Hệ thống phân tán có thể nhận callback lặp, sự kiện đến muộn hoặc hai yêu cầu cùng cập nhật một đối tượng. Nếu mô hình không mô tả điều kiện cạnh tranh, test tuần tự có thể pass trong khi hệ thống vẫn lỗi khi chạy đồng thời.

## 4. Dùng các vùng trạng thái song song hoặc mô hình thành phần

Một cách giảm độ phức tạp là mô hình hóa từng khía cạnh như một vùng trạng thái riêng, đồng thời mô tả các quy tắc tương tác giữa chúng. Trong mô hình trạng thái phân cấp hoặc máy trạng thái có vùng trực giao, nhiều vùng có thể duy trì trạng thái hiện tại riêng và cùng nhận các sự kiện phù hợp.

Ví dụ, trạng thái của một đơn có thể được biểu diễn bằng bộ:

~~~text
OrderState = (
  PaymentState,
  InventoryState,
  DeliveryState,
  NotificationState
)
~~~

Thay vì đặt tên riêng cho hàng trăm tổ hợp, mô hình duy trì bốn thành phần và một tập quy tắc liên kết.

### Ví dụ các vùng trạng thái

### Vùng thanh toán

~~~text
Chưa thanh toán
  -> Đang xác thực
  -> Đã thu tiền
  -> Đã hoàn tiền

Đang xác thực
  -> Thất bại
  -> Đã thu tiền
~~~

### Vùng kho

~~~text
Chưa giữ hàng
  -> Đã giữ hàng
  -> Đã xuất kho

Đã giữ hàng
  -> Đã giải phóng hàng
~~~

### Vùng giao hàng

~~~text
Chưa tạo vận đơn
  -> Đã bàn giao
  -> Đang giao
  -> Đã giao

Đang giao
  -> Giao thất bại
~~~

### Vùng thông báo

~~~text
Chờ gửi
  -> Đã gửi
  -> Gửi lỗi
  -> Chờ thử lại
~~~

Các vùng này có thể tiến triển với tốc độ khác nhau. Ví dụ, lỗi gửi email không nhất thiết đảo ngược khoản thu. Tuy nhiên, việc các vùng được mô hình hóa riêng không có nghĩa chúng hoàn toàn độc lập.

### Quy tắc liên vùng

Hệ thống cần quy định những sự kiện hoặc điều kiện nào cho phép một vùng chuyển trạng thái:

- Chỉ yêu cầu kho giữ hàng sau khi thanh toán được xác thực hoặc theo chính sách giữ chỗ đã xác nhận.
- Chỉ bàn giao cho đơn vị giao hàng khi hàng đã được xuất kho.
- Không cho phép hoàn tiền lần thứ hai cho cùng một giao dịch đã hoàn tất.
- Nếu hủy đơn thành công trước khi bàn giao, phải giải phóng hàng theo quy tắc.
- Sự kiện gửi thông báo có thể được thử lại mà không tạo thêm giao dịch thanh toán.

Các quy tắc liên vùng là nơi nhiều lỗi tương tác xuất hiện. Chúng cần được ghi thành bất biến, điều kiện chuyển tiếp hoặc bảng quyết định để có thể kiểm thử.

## 5. Bất biến giữa các trạng thái

Bất biến (invariant) là điều kiện phải luôn đúng trong phạm vi mô hình. Bất biến giúp xác định những tổ hợp trạng thái không hợp lệ và tạo expected result khi hệ thống nhận sự kiện sai thứ tự.

Ví dụ với đơn hàng:

- Nếu trạng thái giao hàng là Đã giao, trạng thái kho phải cho biết hàng đã được xuất hoặc bàn giao theo quy trình.
- Nếu khoản thanh toán đã hoàn tất, tổng số tiền hoàn không được vượt số tiền đã thu.
- Nếu đơn đã hủy trước khi xuất kho, không được tạo vận đơn giao hàng mới.
- Một mã giao dịch thanh toán không được tạo nhiều khoản thu thành công.
- Trạng thái thông báo có thể thất bại mà không làm thay đổi trạng thái thanh toán.

### Bất biến cần có phạm vi và thời điểm

Một số bất biến chỉ đúng sau khi một giao dịch hoặc quy trình hoàn tất. Trong lúc xử lý, hệ thống có thể tạm thời ở trạng thái trung gian.

Ví dụ, sau khi nhận thanh toán thành công nhưng trước khi kho xử lý sự kiện, PaymentState có thể là Đã thu tiền trong khi InventoryState vẫn là Chưa giữ hàng. Nếu kiến trúc cho phép khoảng trễ này, không nên đánh dấu tổ hợp là lỗi ngay lập tức. Thay vào đó, có thể quy định:

- Trạng thái cuối phải đạt được trong một thời hạn.
- Nếu không đạt, hệ thống phải phát cảnh báo hoặc chạy quy trình phục hồi.
- Không được bàn giao hàng khi chưa có xác nhận giữ hoặc xuất kho.

Hãy phân biệt bất biến tức thời với điều kiện cuối cùng sau khi xử lý bất đồng bộ.

### Bất biến và điều kiện chuyển tiếp

Hai khái niệm có liên quan nhưng khác nhau:

- **Bất biến:** mô tả điều phải luôn đúng, chẳng hạn không có hai khoản thu thành công cho cùng mã idempotency.
- **Điều kiện chuyển tiếp (guard):** điều kiện phải thỏa mãn để một sự kiện được phép làm thay đổi trạng thái, chẳng hạn chỉ chuyển sang Đang giao khi hàng đã được bàn giao.

Test có thể xác minh bất biến bằng cách quan sát nhiều thành phần cùng lúc. Test chuyển tiếp xác minh sự kiện chỉ được chấp nhận khi guard đúng và bị từ chối hoặc xử lý an toàn khi guard sai.

## 6. Mô hình trạng thái kết hợp và sự kiện bất đồng bộ

Trong hệ thống phân tán, một hành động có thể phát sự kiện cho nhiều dịch vụ. Các dịch vụ xử lý độc lập nên trạng thái có thể hội tụ sau một khoảng thời gian thay vì thay đổi đồng thời.

Ví dụ:

1. Dịch vụ thanh toán phát PaymentCaptured.
2. Dịch vụ đơn hàng cập nhật trạng thái thanh toán.
3. Dịch vụ kho nhận sự kiện và giữ hàng.
4. Dịch vụ thông báo nhận sự kiện và gửi email.
5. Dịch vụ giao hàng nhận yêu cầu sau khi kho xác nhận xuất hàng.

Các bước có thể thành công hoặc thất bại độc lập. Vì vậy, mô hình cần nêu:

- Sự kiện nào được phát và có định danh gì.
- Dịch vụ nào sở hữu trạng thái thành phần.
- Sự kiện có thể được gửi lặp hay đến trễ không.
- Hệ thống xử lý sự kiện ngoài thứ tự như thế nào.
- Có cơ chế retry, deduplication, timeout hoặc bù trừ nào.
- Điều kiện nào xác định quy trình đã hội tụ hoặc cần can thiệp.

### Sự kiện lặp

Nếu PaymentCaptured được gửi hai lần, hệ thống không được ghi nhận hai khoản thu hoặc phát sinh hai lần hành động không idempotent. Test cần gửi cùng sự kiện với cùng định danh nhiều lần và xác minh:

- Trạng thái thanh toán cuối không thay đổi ngoài quy tắc.
- Chỉ có một khoản thu cho định danh đó.
- Sự kiện lặp không tạo thêm đơn hoặc yêu cầu giao hàng.
- Việc ghi log hoặc đếm lần nhận có thể tăng nếu đó là hành vi được quy định, nhưng tác động nghiệp vụ không bị nhân đôi.

### Sự kiện đến sai thứ tự

Giả sử hệ thống nhận DeliveryStarted trước khi nhận InventoryDispatched. Nếu quy tắc yêu cầu hàng phải xuất kho trước khi bắt đầu giao, sự kiện đến sớm cần được giữ lại, thử lại, từ chối hoặc đưa vào hàng chờ theo chính sách.

Test cần xác minh cách xử lý đã được quy định. Không tự giả định hệ thống phải bỏ sự kiện hay tự chuyển trạng thái kho. Nếu đặc tả chưa nói, đây là khoảng trống cần làm rõ.

### Sự kiện đến muộn sau khi hủy

Đơn đã hủy có thể nhận callback thanh toán hoặc giao hàng đến muộn. Hệ thống cần xác định:

- Có chấp nhận sự kiện và khởi động bù trừ không?
- Có từ chối và ghi nhận để đối soát không?
- Có cần hoàn tiền hoặc giải phóng hàng không?
- Trạng thái nào được giữ làm trạng thái cuối?

Các trường hợp này thường có rủi ro cao vì liên quan đến tiền, hàng hóa và dữ liệu giữa nhiều dịch vụ.

## 7. Cách chọn độ trừu tượng phù hợp

Không phải mọi trạng thái nội bộ đều cần xuất hiện trong mô hình kiểm thử. Mô hình quá chi tiết sẽ khó quản lý; mô hình quá tổng quát sẽ che giấu các điều kiện quan trọng.

### Mô hình ở mức nghiệp vụ

Phù hợp để trao đổi với chủ sở hữu sản phẩm và xác định hành vi người dùng nhìn thấy:

- Đơn chờ thanh toán.
- Đơn đã xác nhận.
- Đơn đang giao.
- Đơn đã hoàn tất.
- Đơn đã hủy.

Mô hình này dễ hiểu nhưng có thể chưa đủ để kiểm tra các dịch vụ thanh toán, kho và thông báo hoạt động độc lập.

### Mô hình ở mức thành phần

Mô tả trạng thái riêng của từng dịch vụ hoặc miền dữ liệu. Dùng khi cần kiểm tra hợp đồng tích hợp, sự kiện và trách nhiệm sở hữu trạng thái.

Ví dụ:

- Payment: Pending, Captured, Failed, Refunded.
- Inventory: Available, Reserved, Dispatched, Released.
- Delivery: NotCreated, InTransit, Delivered, Failed.

### Mô hình kết hợp

Kết hợp trạng thái nghiệp vụ tổng thể với trạng thái thành phần và các bất biến liên vùng. Đây thường là cách phù hợp khi cần vừa trao đổi quy trình cấp cao, vừa kiểm thử tương tác giữa dịch vụ.

Không nên đưa mọi biến kỹ thuật như số lần retry, cờ debug hoặc thời điểm polling vào trạng thái nghiệp vụ nếu chúng không ảnh hưởng đến quyết định cần kiểm thử. Có thể quản lý chúng như dữ liệu quan sát hoặc điều kiện môi trường.

## 8. Giảm bùng nổ trạng thái mà không bỏ sót tương tác

Mục tiêu không phải kiểm tra mọi tổ hợp lý thuyết, mà là kiểm tra các trạng thái và chuyển tiếp có ý nghĩa theo quy tắc và rủi ro.

### Tách mô hình theo thành phần

Xây dựng máy trạng thái riêng cho thanh toán, kho, giao hàng và thông báo. Xác định rõ thành phần sở hữu trạng thái và sự kiện làm thay đổi trạng thái đó.

Lợi ích:

- Mỗi mô hình nhỏ và dễ review.
- Thêm trạng thái ở một thành phần không buộc phải tạo mọi tổ hợp trong các thành phần khác.
- Có thể kiểm tra chuyển tiếp nội bộ riêng trước khi kiểm tra tích hợp.

Giới hạn: nếu chỉ kiểm tra từng thành phần độc lập, nhóm có thể bỏ sót lỗi liên vùng. Vì vậy cần một tập test tương tác bổ sung.

### Dùng trạng thái phân cấp

Nhóm các trạng thái liên quan dưới một trạng thái cha. Ví dụ, trạng thái Đang giao có thể chứa các trạng thái con Đã bàn giao, Đang vận chuyển và Đang giao lần cuối. Quy tắc chung có thể đặt ở trạng thái cha, còn chi tiết riêng đặt ở trạng thái con.

Phân cấp giúp giảm lặp lại chuyển tiếp và làm mô hình dễ đọc. Tuy nhiên, cần kiểm tra rõ hành vi kế thừa: sự kiện nào áp dụng cho mọi trạng thái con, sự kiện nào chỉ áp dụng cho một trạng thái cụ thể.

### Dùng vùng song song cho các khía cạnh độc lập

Nếu thanh toán và thông báo có thể tiến triển độc lập, biểu diễn chúng thành các vùng riêng. Sau đó định nghĩa các điều kiện liên vùng quan trọng, thay vì tạo một trạng thái kết hợp cho từng cặp.

### Chỉ giữ các tổ hợp có ý nghĩa

Liệt kê các bất biến và loại bỏ tổ hợp không thể đạt tới khỏi tập trạng thái hợp lệ. Giữ lại test âm để xác minh hệ thống xử lý an toàn khi nhận dữ liệu hoặc sự kiện có thể tạo ra tổ hợp sai.

### Dùng bao phủ theo rủi ro

Ưu tiên tương tác có hậu quả lớn:

- Thanh toán thành công nhưng kho không giữ được hàng.
- Đơn hủy trong lúc thanh toán đang xử lý.
- Callback lặp hoặc đến muộn.
- Giao hàng bắt đầu trước khi kho xác nhận xuất.
- Hoàn tiền sau khi giao hàng đã hoàn tất.
- Hai dịch vụ cùng cập nhật trạng thái theo các sự kiện cạnh tranh.

Các tổ hợp chỉ ảnh hưởng hiển thị hoặc thông báo có thể được kiểm tra ở mức thấp hơn nếu rủi ro và yêu cầu cho phép.

## 9. Kỹ thuật bao phủ cho hệ thống nhiều trạng thái

Không có một tiêu chí bao phủ duy nhất đủ cho mọi hệ thống. Hãy chọn mức bao phủ theo mục tiêu và rủi ro.

### Bao phủ trạng thái thành phần

Đảm bảo mỗi trạng thái quan trọng của từng thành phần được đi tới ít nhất một lần. Ví dụ, PaymentState cần bao phủ Chưa thanh toán, Đã thu tiền, Thất bại và Đã hoàn tiền.

Bao phủ trạng thái không chứng minh mọi chuyển tiếp đều đúng. Một trạng thái có thể được đạt tới qua một đường đi hợp lệ trong khi đường đi khác vẫn lỗi.

### Bao phủ chuyển tiếp

Đảm bảo mỗi chuyển tiếp quan trọng được thực thi ít nhất một lần:

- Chưa thanh toán → Đang xác thực.
- Đang xác thực → Đã thu tiền.
- Đang xác thực → Thất bại.
- Đã thu tiền → Đã hoàn tiền.

Với hệ thống nhiều thành phần, cần ghi rõ chuyển tiếp thuộc thành phần nào và sự kiện liên quan.

### Bao phủ cặp chuyển tiếp

Kiểm tra các cặp chuyển tiếp liên tiếp để phát hiện lỗi phụ thuộc vào lịch sử. Ví dụ, một callback thành công sau một callback thất bại có thể được xử lý khác với callback thành công lần đầu. Một thao tác hủy sau khi đã xuất kho có thể khác với hủy trước khi giữ hàng.

### Bao phủ tương tác giữa các thành phần

Chọn các cặp hoặc nhóm thành phần có ràng buộc:

- Payment × Inventory.
- Inventory × Delivery.
- Payment × Cancellation.
- Delivery × Refund.
- Notification × trạng thái nghiệp vụ.

Pairwise có thể giúp chọn tổ hợp ban đầu, nhưng không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều thành phần cùng tương tác. Các bất biến và đường đi rủi ro cao phải có test riêng.

### Bao phủ bất biến

Kiểm tra các điều kiện phải luôn đúng hoặc phải đúng sau khi hệ thống hội tụ:

- Không có khoản thu trùng.
- Không xuất hàng khi chưa giữ hoặc xác nhận hàng.
- Không hoàn vượt số tiền đã thu.
- Không khôi phục đơn đã hủy sang trạng thái đang giao nếu chính sách không cho phép.
- Trạng thái tổng thể không tuyên bố hoàn tất khi các điều kiện bắt buộc chưa đạt.

### Bao phủ phục hồi và bù trừ

Kiểm tra cách hệ thống xử lý khi một thành phần thành công còn thành phần khác thất bại:

- Retry có giới hạn và không tạo tác động trùng.
- Timeout không làm mất khả năng đối soát.
- Sự kiện thất bại có thể được gửi lại hoặc chuyển xử lý thủ công.
- Quy trình bù trừ đưa dữ liệu về trạng thái nhất quán theo chính sách.

Đây là phần quan trọng với kiến trúc bất đồng bộ và giao dịch phân tán.

## 10. Ví dụ thiết kế test cho tương tác giữa thanh toán và kho

Giả sử quy tắc minh họa:

- Khi thanh toán được xác nhận, hệ thống yêu cầu kho giữ hàng.
- Chỉ hàng đã được giữ mới được xuất kho.
- Nếu giữ hàng thất bại, hệ thống không được tuyên bố đơn sẵn sàng giao và phải tạo cảnh báo hoặc quy trình xử lý theo chính sách.
- Callback thanh toán lặp với cùng mã định danh không được tạo khoản thu trùng.

### Mô hình thành phần

| Thành phần | Trạng thái chính | Sự kiện chuyển trạng thái |
|---|---|---|
| Thanh toán | Chưa thanh toán, Đang xác thực, Đã thu tiền, Thất bại, Đã hoàn tiền | Yêu cầu thanh toán, callback thành công/thất bại, hoàn tiền |
| Kho | Chưa giữ, Đã giữ, Đã xuất, Giải phóng, Giữ thất bại | Yêu cầu giữ, xác nhận giữ, xuất kho, giải phóng |
| Đơn tổng thể | Chờ thanh toán, Đang xử lý, Sẵn sàng giao, Đã hủy | Kết quả thanh toán, kết quả giữ hàng, yêu cầu hủy |

### Bất biến và điều kiện liên vùng

- Nếu kho ở trạng thái Đã xuất thì trước đó phải có xác nhận giữ hàng.
- Đơn chỉ được đánh dấu Sẵn sàng giao sau khi thanh toán và điều kiện kho đã thỏa mãn.
- Callback thành công lặp không làm tăng số khoản thu.
- Nếu giữ hàng thất bại sau khi thanh toán thành công, đơn phải đi theo nhánh xử lý lỗi đã được quy định; không tự chuyển sang Sẵn sàng giao.

### Các test tương tác đại diện

| Test ID | Trạng thái ban đầu | Sự kiện | Expected result |
|---|---|---|---|
| TC-STATE-01 | Thanh toán Chưa thanh toán; kho Chưa giữ | Callback thanh toán thành công; kho giữ thành công | Thanh toán Đã thu tiền; kho Đã giữ; đơn chuyển sang trạng thái xử lý theo quy tắc |
| TC-STATE-02 | Thanh toán Chưa thanh toán; kho Chưa giữ | Callback thành công; kho trả lỗi giữ hàng | Không đánh dấu Sẵn sàng giao; ghi nhận lỗi và kích hoạt xử lý theo chính sách |
| TC-STATE-03 | Thanh toán Đã thu tiền; kho Đã giữ | Gửi lại callback thành công cùng mã giao dịch | Chỉ có một khoản thu; trạng thái kho và đơn không bị nhân đôi |
| TC-STATE-04 | Thanh toán Đã thu tiền; kho Đã giữ | Yêu cầu xuất kho | Chuyển sang Đã xuất nếu điều kiện xuất hợp lệ |
| TC-STATE-05 | Thanh toán Đã thu tiền; kho Chưa giữ | Yêu cầu xuất kho | Từ chối xuất; kho không chuyển sang Đã xuất |
| TC-STATE-06 | Đơn đã hủy; kho đã giải phóng | Callback thanh toán thành công đến muộn | Xử lý theo quy tắc sự kiện muộn; không tự khôi phục đơn sang Sẵn sàng giao |

Các test này kiểm tra quan hệ giữa nhiều thành phần. TC-STATE-02, TC-STATE-05 và TC-STATE-06 đặc biệt quan trọng vì chúng kiểm tra trạng thái không đồng bộ hoặc sự kiện đến sai thời điểm. Expected cụ thể cho nhánh lỗi và callback muộn phải được xác nhận trong chính sách; nếu chưa có, ghi câu hỏi nghiệp vụ thay vì tự quyết định.

## 11. Kiểm thử sự kiện cạnh tranh và thứ tự xử lý

Một mô hình trạng thái tuần tự có thể bỏ sót lỗi xảy ra khi hai sự kiện đến gần như đồng thời. Ví dụ:

- Hai yêu cầu cùng giữ đơn vị hàng cuối.
- Yêu cầu hủy và callback thanh toán thành công cùng đến.
- Hai callback khác trạng thái của cùng giao dịch đến không theo thứ tự.
- Một tác vụ retry chạy cùng lúc với tác vụ đối soát.

### Kiểm tra tính nguyên tử và tính duy nhất

Nếu hai yêu cầu cùng cố gắng thay đổi trạng thái, hệ thống cần bảo đảm chỉ một chuyển tiếp hợp lệ được ghi nhận hoặc có cơ chế giải quyết xung đột rõ ràng.

Ví dụ với một sản phẩm còn một đơn vị:

1. Tạo hai đơn khác nhau cùng yêu cầu giữ đơn vị cuối.
2. Gửi hai yêu cầu gần như đồng thời.
3. Kiểm tra chỉ một yêu cầu được giữ thành công.
4. Kiểm tra tồn kho khả dụng không âm và không có hai đơn cùng sở hữu một đơn vị.

### Kiểm tra sự kiện đảo thứ tự

Nếu hệ thống nhận trạng thái Thất bại sau khi đã nhận Thành công, cần xác định sự kiện nào có thẩm quyền theo hợp đồng và trạng thái hiện tại. Không tự giả định sự kiện đến sau luôn đúng hơn. Test cần dựa trên phiên bản, timestamp, sequence number hoặc quy tắc nghiệp vụ đã xác nhận.

### Kiểm tra retry

Khi một dịch vụ không nhận được phản hồi, nó có thể gửi lại cùng yêu cầu. Test cần xác minh:

- Mã idempotency được giữ ổn định khi retry.
- Hành động không bị thực hiện nhiều lần.
- Trạng thái cuối nhất quán.
- Số lần retry và thời gian retry tuân thủ chính sách.
- Khi hết số lần thử, hệ thống ghi nhận trạng thái cần xử lý và có khả năng tiếp tục phục hồi.

### Kiểm tra tính hội tụ

Với xử lý bất đồng bộ, trạng thái thành phần có thể tạm thời khác nhau. Xác định thời hạn hội tụ hoặc điều kiện hoàn tất. Test nên quan sát điều kiện cuối thay vì dựa vào một khoảng sleep tùy ý.

Nếu hệ thống không thể hội tụ do một dịch vụ ngừng hoạt động, expected có thể là trạng thái chờ xử lý, cảnh báo hoặc hàng đợi lỗi theo hợp đồng. Không nên yêu cầu mọi thành phần hoàn tất ngay lập tức nếu kiến trúc không bảo đảm điều đó.

## 12. Giới hạn của các cách giảm tổ hợp

Các kỹ thuật giảm số lượng test giúp quản lý quy mô nhưng có thể bỏ sót lỗi tương tác. Cần hiểu giới hạn trước khi áp dụng.

| Kỹ thuật | Lợi ích | Giới hạn cần lưu ý |
|---|---|---|
| Tách máy trạng thái theo thành phần | Giảm kích thước từng mô hình, dễ review | Có thể bỏ sót lỗi giữa các thành phần nếu không có test tích hợp |
| Trạng thái phân cấp | Giảm lặp chuyển tiếp, nhóm trạng thái liên quan | Quy tắc kế thừa sự kiện có thể bị hiểu sai |
| Vùng song song | Thể hiện các khía cạnh tiến triển độc lập | Không tự mô tả mọi ràng buộc liên vùng |
| Pairwise | Giảm số tổ hợp và bao phủ các cặp giá trị | Không bảo đảm lỗi phụ thuộc ba hoặc nhiều thành phần |
| Chỉ kiểm tra trạng thái cuối | Đơn giản và dễ quan sát | Có thể bỏ lỡ trạng thái trung gian nguy hiểm hoặc tác động trùng |
| Chỉ kiểm tra chuyển tiếp từng thành phần | Bao phủ luồng nội bộ | Không kiểm tra thứ tự sự kiện, cạnh tranh hoặc tính nhất quán tổng thể |
| Loại trạng thái không thể đạt tới | Giảm không gian mô hình | Nếu ràng buộc không đúng, có thể loại bỏ đường đi lỗi cần phát hiện |

### Không đánh đồng độc lập với không tương tác

Hai thành phần có thể có vòng đời riêng nhưng vẫn ảnh hưởng nhau qua sự kiện, điều kiện hoặc tài nguyên chung. Ví dụ, trạng thái thông báo có thể độc lập với trạng thái thanh toán, nhưng sự kiện thanh toán là nguyên nhân kích hoạt thông báo. Khi kiểm tra retry thông báo, cần xác minh việc gửi lại không kích hoạt lại hành động thu tiền.

### Không bỏ qua trạng thái trung gian

Nếu hệ thống cho phép đơn ở trạng thái Đã thu tiền nhưng Chưa giữ hàng trong tối đa một khoảng thời gian, test cần kiểm tra:

- Trạng thái trung gian được ghi nhận đúng.
- Hành động không được phép như xuất hàng bị chặn.
- Quy trình giữ hàng được thử lại hoặc cảnh báo.
- Khi hết thời hạn, hệ thống đi tới nhánh phục hồi đã quy định.

Chỉ kiểm tra trạng thái cuối có thể bỏ sót lỗi xảy ra trong khoảng chuyển tiếp.

## 13. Quy trình thiết kế mô hình và test cho nhiều trạng thái

### Bước 1: Xác định các khía cạnh trạng thái

Liệt kê các miền hoặc dịch vụ sở hữu trạng thái. Với mỗi thành phần, ghi các trạng thái có ý nghĩa nghiệp vụ và sự kiện có thể làm thay đổi chúng.

### Bước 2: Xác định trạng thái khởi đầu và trạng thái cuối

Ghi trạng thái ban đầu hợp lệ, điều kiện hoàn tất và các trạng thái kết thúc như hủy, thất bại hoặc hoàn tiền. Tránh dùng một trạng thái cuối chung nếu các kết quả có ý nghĩa khác nhau.

### Bước 3: Mô tả chuyển tiếp nội bộ

Với mỗi thành phần, ghi:

- Trạng thái nguồn.
- Sự kiện kích hoạt.
- Guard hoặc điều kiện.
- Trạng thái đích.
- Hành động phụ.
- Trường hợp từ chối hoặc lỗi.

### Bước 4: Xác định ràng buộc liên vùng

Viết các bất biến và điều kiện chuyển tiếp giữa các thành phần. Ghi rõ điều kiện tức thời và điều kiện chỉ cần đúng sau khi hệ thống hội tụ.

### Bước 5: Liệt kê sự kiện bất đồng bộ và khả năng cạnh tranh

Xác định sự kiện có thể lặp, đến trễ, sai thứ tự hoặc chạy đồng thời. Ghi cơ chế idempotency, retry, timeout, deduplication và bù trừ nếu có.

### Bước 6: Ước lượng không gian trạng thái

Tính số tổ hợp lý thuyết bằng tích số trạng thái từng thành phần. Sau đó dùng ràng buộc để xác định những tổ hợp có thể đạt tới và những tổ hợp cần kiểm tra từ chối.

### Bước 7: Chọn mức bao phủ

Bao phủ trạng thái và chuyển tiếp của từng thành phần, sau đó bổ sung cặp chuyển tiếp, tương tác liên vùng, bất biến và đường đi rủi ro cao. Không dùng một tiêu chí bao phủ duy nhất thay cho tất cả.

### Bước 8: Thiết kế test cụ thể

Mỗi test ghi bộ trạng thái ban đầu, sự kiện, thứ tự, dữ liệu, kết quả của từng thành phần và trạng thái tổng thể. Với test bất đồng bộ, ghi điều kiện chờ, thời hạn và cách quan sát.

### Bước 9: Kiểm tra phục hồi và trạng thái lỗi

Tạo lỗi có kiểm soát ở từng thành phần, kiểm tra retry, bù trừ, đối soát và cảnh báo. Xác minh hệ thống không tạo tác động trùng hoặc để trạng thái bất hợp lệ kéo dài ngoài giới hạn.

### Bước 10: Duy trì mô hình và truy vết

Liên kết trạng thái, sự kiện, bất biến và test case với yêu cầu. Khi thêm trạng thái mới, rà soát các chuyển tiếp, tương tác và tổ hợp có thể bị ảnh hưởng.

## 14. Mẫu ghi nhận mô hình trạng thái kết hợp

Có thể dùng bảng sau cho mỗi thành phần:

| Trường | Nội dung |
|---|---|
| Component ID | Mã thành phần sở hữu trạng thái |
| Owner | Dịch vụ hoặc miền chịu trách nhiệm |
| State | Tên trạng thái và ý nghĩa |
| Event | Sự kiện kích hoạt |
| Guard | Điều kiện phải thỏa mãn |
| Transition | Trạng thái nguồn → trạng thái đích |
| Side effect | Sự kiện hoặc cập nhật phát sinh |
| Failure path | Cách xử lý khi điều kiện hoặc phụ thuộc thất bại |
| Requirement / Rule ID | Nguồn yêu cầu và quy tắc |

Với quan hệ giữa các thành phần:

| Trường | Nội dung |
|---|---|
| Invariant ID | Mã bất biến |
| Thành phần liên quan | Các trạng thái cần xét cùng nhau |
| Điều kiện | Biểu thức phải đúng |
| Phạm vi thời gian | Luôn đúng hay đúng sau thời hạn hội tụ |
| Hành vi khi vi phạm | Từ chối, cảnh báo, retry, bù trừ hoặc xử lý thủ công |
| Test ID | Test xác minh bất biến |

Mẫu test case:

~~~text
Test ID:
Tên:
Mục tiêu:
Requirement / Rule / Invariant ID:

Trạng thái ban đầu:
- Payment:
- Inventory:
- Delivery:
- Notification:
- Order:

Sự kiện và thứ tự:
1.
2.
3.

Dữ liệu / định danh:
- Order ID:
- Transaction ID:
- Event ID / Idempotency key:

Kết quả mong đợi:
- Trạng thái từng thành phần:
- Trạng thái tổng thể:
- Sự kiện hoặc hành động phụ:
- Bất biến phải giữ:
- Tác động không được xảy ra:

Điều kiện chờ / thời hạn:
Môi trường / cấu hình:
Hậu điều kiện:
~~~

Không phải test nào cũng cần tất cả thành phần. Chỉ ghi các trạng thái và sự kiện liên quan, nhưng phải đủ để tái lập và đánh giá tương tác đang kiểm tra.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Gộp mọi khía cạnh vào một trạng thái tổng | Bùng nổ tên trạng thái và che giấu trạng thái trung gian | Tách trạng thái thành phần và định nghĩa trạng thái tổng thể |
| Tách thành phần nhưng bỏ qua quan hệ | Không phát hiện tổ hợp bất hợp lệ hoặc lỗi tích hợp | Ghi bất biến và điều kiện chuyển tiếp liên vùng |
| Giả định mọi tổ hợp lý thuyết đều có thể xảy ra | Mô hình quá lớn và nhiều test không có ý nghĩa | Phân tích khả năng đạt tới dựa trên quy tắc |
| Loại tổ hợp chỉ vì “không thể xảy ra” | Bỏ qua dữ liệu lỗi hoặc sự kiện đến sai thứ tự | Kiểm tra ràng buộc và hành vi bảo vệ ở biên |
| Chỉ kiểm tra trạng thái cuối | Bỏ lỡ lỗi ở trạng thái trung gian | Kiểm tra trạng thái trung gian và thời hạn hội tụ |
| Chỉ kiểm tra từng thành phần riêng | Bỏ sót lỗi tương tác | Bổ sung test liên vùng theo rủi ro |
| Coi sự kiện đến sau luôn đúng hơn | Có thể ghi đè trạng thái hợp lệ bằng sự kiện cũ | Dựa trên sequence, version hoặc quy tắc ưu tiên đã xác nhận |
| Retry mà không giữ idempotency key | Tạo giao dịch hoặc tác động trùng | Kiểm tra định danh ổn định và xử lý lặp an toàn |
| Dùng sleep cố định cho xử lý bất đồng bộ | Test không ổn định theo tải | Chờ điều kiện hoàn tất có thời hạn và quan sát được |
| Dùng pairwise như bằng chứng bao phủ đầy đủ | Bỏ sót lỗi chỉ xuất hiện ở tương tác nhiều thành phần | Bổ sung test cho bất biến và đường đi rủi ro cao |
| Không xác định chủ sở hữu trạng thái | Khó điều tra nguồn dữ liệu và trách nhiệm cập nhật | Ghi component owner và nguồn sự kiện |

## 16. Checklist trước khi hoàn tất mô hình và test

- [ ] Đã xác định các khía cạnh trạng thái và chủ sở hữu từng thành phần.
- [ ] Trạng thái thành phần và trạng thái tổng thể được phân biệt.
- [ ] Chuyển tiếp nội bộ có sự kiện và guard rõ ràng.
- [ ] Các bất biến liên vùng được ghi lại.
- [ ] Tổ hợp có thể đạt tới được phân biệt với tổ hợp không hợp lệ hoặc chưa xác định.
- [ ] Trạng thái trung gian và thời hạn hội tụ được mô tả.
- [ ] Sự kiện lặp, đến muộn, sai thứ tự và đồng thời được xem xét.
- [ ] Retry, timeout, idempotency và bù trừ được kiểm tra khi liên quan.
- [ ] Bao phủ trạng thái và chuyển tiếp từng thành phần đã được xem xét.
- [ ] Tương tác liên vùng và giao điểm rủi ro cao có test riêng.
- [ ] Pairwise không được dùng thay cho kiểm tra bất biến nhiều thành phần.
- [ ] Expected result nêu trạng thái từng thành phần và tác động phụ quan trọng.
- [ ] Điều kiện chờ bất đồng bộ có giới hạn và có thể quan sát.
- [ ] Mỗi test liên kết tới yêu cầu, quy tắc hoặc Invariant ID.
- [ ] Có kế hoạch cập nhật test khi thêm hoặc đổi trạng thái.

## Kết luận

Khi một hệ thống duy trì nhiều trạng thái đồng thời, mô hình phẳng có thể nhanh chóng bùng nổ và khó thể hiện các quan hệ giữa thành phần. Tách mô hình theo thành phần, dùng trạng thái phân cấp hoặc vùng song song giúp giảm lặp, nhưng vẫn cần bất biến và test tương tác để bảo vệ tính nhất quán. Kết hợp bao phủ trạng thái, chuyển tiếp, sự kiện bất đồng bộ, điều kiện cạnh tranh và ưu tiên theo rủi ro giúp thiết kế test có ý nghĩa mà không phải liệt kê máy móc mọi tổ hợp lý thuyết.
