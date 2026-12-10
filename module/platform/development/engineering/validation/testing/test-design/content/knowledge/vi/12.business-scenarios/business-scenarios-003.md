# Đầu vào, vai trò và điều kiện trước của mỗi kịch bản

Một kịch bản nghiệp vụ (*business scenario*) mô tả một tình huống có ý nghĩa đối với người dùng hoặc tổ chức: ai thực hiện, đang ở trong hoàn cảnh nào, cung cấp dữ liệu gì, hành động nào xảy ra và hệ thống cần tạo ra kết quả gì. Nếu kịch bản chỉ ghi thao tác mà không nói rõ vai trò, đầu vào và điều kiện ban đầu, người kiểm thử có thể chạy cùng một chuỗi bước trên những trạng thái khác nhau và nhận kết quả khác nhau.

Thiết kế test cần làm rõ ba thành phần trước khi mô tả hành động: **đầu vào nghiệp vụ**, **vai trò tham gia** và **điều kiện trước** (*preconditions*). Ba thành phần này xác định ý nghĩa của tình huống, giới hạn những gì actor được phép làm và trạng thái mà hệ thống phải xử lý. Chúng cũng giúp người khác chuẩn bị dữ liệu, tái hiện test và hiểu vì sao kết quả mong đợi là hợp lý.

Trong phạm vi thiết kế test, kịch bản cần phản ánh quy tắc và hành vi của module VALIDATION_TESTING_TEST_DESIGN: biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Vì vậy, đầu vào không chỉ là giá trị kỹ thuật; vai trò không chỉ là tên tài khoản; và điều kiện trước không chỉ là câu “dữ liệu đã sẵn sàng”. Mỗi phần cần được diễn đạt theo ngữ nghĩa nghiệp vụ và có thể xác minh.

## 1. Ba thành phần tạo nên bối cảnh của kịch bản

Một kịch bản thường có thể được phân tích thành ba câu hỏi:

1. **Ai tham gia?** Xác định actor, vai trò, quyền và phạm vi dữ liệu mà actor được phép sử dụng.
2. **Actor làm việc với dữ liệu nào?** Xác định các đầu vào, nguồn gốc, trạng thái, định dạng, đơn vị và quan hệ giữa chúng.
3. **Điều gì phải đúng trước khi bắt đầu?** Xác định điều kiện trước về tài khoản, dữ liệu, trạng thái nghiệp vụ, thời gian, môi trường và phụ thuộc.

Ví dụ kịch bản đặt chỗ:

> Khách hàng đang hoạt động, có quyền tạo đặt chỗ, chọn một phòng đang mở bán còn đủ sức chứa, nhập số khách hợp lệ và gửi yêu cầu trong khung giờ được phép.

Để có thể kiểm thử, cần chuyển mô tả này thành dữ liệu và điều kiện rõ hơn:

| Thành phần | Nội dung ví dụ |
|---|---|
| Actor | Khách hàng `CUST-TEST-021` |
| Vai trò / quyền | Khách hàng có quyền `BOOKING_CREATE` |
| Đầu vào | Phòng `ROOM-TEST-03`, ngày đặt, khung giờ, số khách là 2 |
| Điều kiện trước | Tài khoản đang hoạt động; phòng mở bán; còn ít nhất 2 chỗ; khung giờ chưa đóng |
| Hành động | Khách hàng gửi yêu cầu đặt chỗ |
| Kết quả cần quan sát | Đặt chỗ được tạo theo workflow và gắn với đúng khách hàng, phòng, thời gian, số khách |

Các ID và giá trị chỉ là dữ liệu giả lập. Dự án cần dùng fixture và định danh được tạo cho môi trường test.

### Vì sao cần tách ba thành phần?

- Nếu actor không rõ, test có thể vô tình dùng tài khoản quản trị để kiểm tra hành vi của khách hàng.
- Nếu đầu vào không rõ, hai lần chạy có thể dùng dữ liệu khác nhau mà vẫn được xem là cùng một test.
- Nếu điều kiện trước không rõ, lỗi do dữ liệu hoặc môi trường có thể bị kết luận nhầm là lỗi sản phẩm.

Một kịch bản dễ hiểu cho biết chính xác ai đang thực hiện, trên dữ liệu nào và trạng thái ban đầu nào làm cho hành động có ý nghĩa.

## 2. Xác định actor theo vai trò nghiệp vụ

Actor là người, hệ thống hoặc tác nhân bên ngoài khởi tạo hay tham gia vào một hành vi nghiệp vụ. Một kịch bản có thể có một hoặc nhiều actor.

Ví dụ trong hệ thống đặt chỗ:

- Khách hàng tạo, xem hoặc hủy đặt chỗ của mình.
- Nhân viên xác nhận một yêu cầu đang chờ.
- Quản lý điều chỉnh sức chứa hoặc chính sách.
- Dịch vụ thanh toán gửi kết quả giao dịch.
- Bộ lập lịch tự động đóng khung giờ đã hết hạn.

Không nên coi tất cả actor là “người dùng”. Một callback từ dịch vụ ngoài hoặc một tác vụ theo lịch cũng có thể kích hoạt hành vi cần kiểm thử.

### Phân biệt người dùng, tài khoản, vai trò và quyền

Các khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Người dùng | Chủ thể hoặc cá nhân sử dụng hệ thống | Một khách hàng |
| Tài khoản | Danh tính được hệ thống quản lý để xác thực | `CUST-TEST-021` |
| Vai trò | Nhóm trách nhiệm hoặc chức năng nghiệp vụ | `CUSTOMER`, `STAFF`, `MANAGER` |
| Quyền | Hành động cụ thể được cho phép | `BOOKING_CREATE`, `BOOKING_APPROVE` |
| Phạm vi dữ liệu | Tập tài nguyên mà tài khoản có thể truy cập | Đặt chỗ của chính khách hàng hoặc chi nhánh được giao |
| Actor hệ thống | Dịch vụ hoặc tiến trình thực hiện hành động | `PAYMENT_CALLBACK_SERVICE` |

Một tài khoản có thể có nhiều vai trò; một vai trò có thể chứa nhiều quyền; quyền có thể bị giới hạn theo phạm vi dữ liệu. Khi thiết kế test, cần ghi đúng yếu tố quyết định hành vi.

Ví dụ, “nhân viên được phép xác nhận đặt chỗ” chưa đủ nếu quyền chỉ áp dụng cho chi nhánh được giao. Test cần nêu cả quyền xác nhận và phạm vi chi nhánh.

### Không suy ra quyền chỉ từ tên vai trò

Tên `STAFF` hoặc `ADMIN` không tự chứng minh tài khoản có quyền. Quyền thực tế có thể thay đổi theo cấu hình, nhóm, chi nhánh, trạng thái tài khoản hoặc chính sách phân quyền.

Hãy xác minh quyền qua nguồn có thẩm quyền của môi trường test, chẳng hạn fixture quản lý vai trò, API quản trị test hoặc cấu hình được phê duyệt. Không ghi “tài khoản admin” nếu mục tiêu thực sự là kiểm tra quyền `BOOKING_APPROVE`.

## 3. Xác định actor chính và actor hỗ trợ

Trong một kịch bản, actor chính là chủ thể thực hiện hành động nghiệp vụ đang được kiểm tra. Actor hỗ trợ có thể cung cấp dịch vụ, xác nhận hoặc tạo ra sự kiện mà actor chính phụ thuộc.

Ví dụ thanh toán đơn hàng:

1. Khách hàng gửi yêu cầu thanh toán.
2. Hệ thống tạo yêu cầu giao dịch.
3. Cổng thanh toán xử lý giao dịch.
4. Cổng thanh toán gửi callback.
5. Hệ thống cập nhật trạng thái đơn.

Actor chính có thể là khách hàng nếu mục tiêu là thanh toán đơn hàng. Cổng thanh toán là actor bên ngoài tạo callback. Nếu mục tiêu của test là xử lý callback lặp, actor chính trong phần kích hoạt có thể là dịch vụ thanh toán; không nhất thiết phải có thao tác trực tiếp của khách hàng trong mọi bước.

### Mô tả trách nhiệm thay vì chỉ liệt kê tên

| Actor | Trách nhiệm trong kịch bản | Điều cần xác minh |
|---|---|---|
| Khách hàng | Khởi tạo thanh toán cho đơn của mình | Chỉ thanh toán đơn thuộc quyền truy cập |
| Cổng thanh toán | Gửi kết quả giao dịch đã ký | Chữ ký, mã giao dịch và trạng thái được xác minh |
| Dịch vụ đơn hàng | Cập nhật trạng thái đơn | Chỉ cập nhật theo kết quả hợp lệ và không xử lý trùng |
| Dịch vụ thông báo | Gửi thông báo theo sự kiện | Không gửi xác nhận sai hoặc trùng theo chính sách |

Nếu một actor không tham gia vào mục tiêu hoặc không ảnh hưởng đến kết quả, không cần thêm vào kịch bản chỉ để mô tả toàn bộ kiến trúc.

## 4. Mô hình hóa vai trò và quyền cho kịch bản

Khi kịch bản kiểm tra quyền, hãy mô tả hành động được bảo vệ, vai trò hoặc quyền cần có và phạm vi tài nguyên.

Ví dụ ma trận quyền đơn giản:

| Hành động | Khách hàng | Nhân viên | Quản lý |
|---|---:|---:|---:|
| Tạo đặt chỗ | Có | Có thể theo nghiệp vụ | Có thể theo nghiệp vụ |
| Xem đặt chỗ của mình | Có | Có | Có |
| Xem đặt chỗ của khách khác | Không | Trong phạm vi được giao | Theo phạm vi quản lý |
| Xác nhận đặt chỗ nhóm lớn | Không | Có nếu được cấp quyền | Có |
| Sửa sức chứa phòng | Không | Không | Có |

Đây là ví dụ minh họa, không phải ma trận quyền mặc định cho mọi sản phẩm. Quyền thực tế phải lấy từ yêu cầu và chính sách được phê duyệt.

### Ba chiều cần xem xét khi kiểm tra quyền

1. **Danh tính và vai trò:** tài khoản thuộc ai và đang có vai trò nào?
2. **Hành động:** actor đang cố thực hiện hành động gì?
3. **Tài nguyên và phạm vi:** hành động áp dụng trên bản ghi nào, thuộc khách hàng, chi nhánh hoặc tổ chức nào?

Một tài khoản có quyền `BOOKING_VIEW` vẫn có thể không được xem mọi đặt chỗ. Nếu chỉ được xem đặt chỗ của mình, test cần tạo ít nhất hai bản ghi thuộc hai chủ thể khác nhau để xác minh ranh giới truy cập.

### Kiểm tra cả đường giao diện và đường dịch vụ

Ẩn nút trên giao diện không đủ để chứng minh quyền được thực thi. Nếu API vẫn cho phép gửi yêu cầu trực tiếp, người dùng có thể bỏ qua giao diện.

Với hành động nhạy cảm, kịch bản nên xác minh:

- Giao diện chỉ hiển thị hành động phù hợp với quyền, nếu đây là yêu cầu UX.
- API hoặc dịch vụ từ chối thao tác không được phép.
- Dữ liệu và trạng thái không bị thay đổi khi thao tác bị từ chối.
- Audit log ghi nhận theo chính sách.

Không nên dùng tài khoản có quyền cao để chuẩn bị dữ liệu rồi quên chuyển sang actor đang được kiểm tra. Setup và hành động test có thể dùng các actor khác nhau, nhưng cần nêu rõ ai thực hiện từng phần.

## 5. Xác định đầu vào nghiệp vụ

Đầu vào nghiệp vụ (*business inputs*) là dữ liệu và lựa chọn có ý nghĩa đối với quy tắc được kiểm tra. Chúng có thể gồm:

- Thông tin người hoặc tổ chức tham gia.
- Sản phẩm, dịch vụ, tài nguyên hoặc đối tượng được xử lý.
- Số lượng, giá trị, tiền tệ, đơn vị đo và giới hạn.
- Ngày, thời gian, múi giờ hoặc thời hạn.
- Loại yêu cầu, kênh, phương thức hoặc lựa chọn của người dùng.
- Trạng thái hoặc kết quả trước đó ảnh hưởng đến hành động hiện tại.
- Mã tham chiếu, bằng chứng hoặc thông tin từ hệ thống ngoài.

Không phải tất cả trường kỹ thuật trong request đều là đầu vào nghiệp vụ. Header tương quan hoặc token xác thực có thể cần cho automation, nhưng phần mô tả kịch bản nên tập trung vào ý nghĩa mà người dùng hoặc quy tắc quan tâm.

### Ghi giá trị, đơn vị và ý nghĩa

| Cách ghi chưa đủ | Cách ghi rõ |
|---|---|
| Số tiền là 100 | Giá trị hàng hóa là 100.000 VND |
| Ngày mai | Ngày đặt là `2027-02-12`, múi giờ `Asia/Ho_Chi_Minh` |
| Số lượng hợp lệ | `party_size = 2`, miền cho phép từ 1 đến 8 |
| Mã hợp lệ | Mã `SAVE10` đang hiệu lực tại thời điểm test và áp dụng cho nhóm khách hàng này |
| Tài khoản đúng | `CUST-TEST-021`, trạng thái Active, có quyền tạo đặt chỗ |

Giá trị không có đơn vị hoặc ngữ cảnh dễ tạo ra cách hiểu khác nhau. Với tiền, ghi cả số và đơn vị tiền tệ. Với ngày giờ, ghi định dạng và múi giờ. Với tỷ lệ, phân biệt 10% với giá trị thập phân 0,10.

### Đầu vào trực tiếp và đầu vào suy ra

Một số giá trị do người dùng nhập trực tiếp; một số được hệ thống suy ra từ dữ liệu khác.

Ví dụ tổng tiền phải trả có thể được tính từ:

\[
payable = subtotal - discount + shipping + tax
\]

Nếu test kiểm tra quy tắc tính tổng, `subtotal`, `discount`, `shipping` và `tax` là dữ liệu nguồn; `payable` là kết quả cần quan sát. Không nên nhập cả `payable` như đầu vào nếu hệ thống phải tự tính nó, trừ khi mục tiêu là kiểm tra API nhận một giá trị tổng do client gửi.

Hãy phân biệt:

- **Input:** dữ liệu hoặc lựa chọn được cung cấp cho hành động.
- **Derived value:** giá trị được hệ thống tính từ input hoặc trạng thái.
- **Expected output:** giá trị cần xuất hiện nếu quy tắc được thực hiện đúng.

Nếu nhầm giá trị suy ra thành đầu vào, test có thể vô tình tự đặt expected result thay vì kiểm tra hệ thống tính đúng.

## 6. Phân loại đầu vào theo nguồn và cách kiểm soát

Đầu vào có thể đến từ nhiều nguồn. Nguồn quyết định cách chuẩn bị, kiểm soát và tái hiện test.

| Nguồn | Ví dụ | Cách chuẩn bị |
|---|---|---|
| Người dùng | Số khách, địa chỉ, lựa chọn giao hàng | Nhập qua UI hoặc gửi qua API |
| Dữ liệu lưu sẵn | Tài khoản, đơn hàng, quyền | Tạo fixture hoặc seed dữ liệu |
| Dịch vụ ngoài | Kết quả thanh toán, mã xác minh | Sandbox, mock hoặc contract fixture |
| Cấu hình | Hạn mức, feature flag, thời hạn | Thiết lập trong môi trường test và ghi phiên bản |
| Thời gian | Thời điểm hiện tại, ngày hết hạn | Clock cố định hoặc timestamp được kiểm soát |
| Sự kiện hệ thống | Callback, job theo lịch, thông điệp hàng đợi | Phát sự kiện có mã tương quan và dữ liệu xác định |

Không nên để một kịch bản phụ thuộc vào nguồn bên ngoài không ổn định nếu mục tiêu không phải kiểm tra tích hợp đó. Có thể dùng mock để kiểm tra logic cục bộ, nhưng vẫn cần test tích hợp riêng để xác minh dịch vụ thật đáp ứng hợp đồng.

### Ghi nguồn gốc dữ liệu

Với dữ liệu được chuẩn bị sẵn, hãy ghi cách tạo và mã định danh. Ví dụ:

```text
Fixture: booking-room-with-capacity
Version: 2
Created for: TC-BOOK-CREATE-004 / current test run
Room ID: generated by setup
Initial capacity: 2
Booking records in selected time slot: 0
```

Fixture cần được quản lý phiên bản nếu nội dung có thể thay đổi theo thời gian. Chỉ ghi tên fixture mà không mô tả trạng thái nó tạo ra có thể khiến test khó hiểu khi fixture được cập nhật.

## 7. Xác định điều kiện trước (preconditions)

Điều kiện trước là những sự thật phải đúng trước khi hành động chính của kịch bản bắt đầu. Chúng thiết lập bối cảnh hợp lệ để kiểm tra mục tiêu.

Các nhóm điều kiện trước thường gặp:

- **Actor:** tài khoản tồn tại, đang hoạt động, đã xác thực và có vai trò hoặc quyền phù hợp.
- **Tài nguyên:** phòng, sản phẩm, kho hoặc dịch vụ tồn tại và ở trạng thái cần thiết.
- **Dữ liệu:** bản ghi liên quan đã được tạo với giá trị cụ thể.
- **Trạng thái nghiệp vụ:** đơn đang Pending, giao dịch đã thành công hoặc yêu cầu chưa được xử lý.
- **Thời gian:** thời điểm chạy nằm trong khoảng hiệu lực, deadline hoặc khung giờ được phép.
- **Cấu hình:** feature flag, hạn mức, chính sách hoặc tham số đã được đặt đúng.
- **Phụ thuộc:** sandbox, dịch vụ ngoài, queue hoặc callback endpoint sẵn sàng.
- **Cô lập:** dữ liệu và tài nguyên test không bị một test khác thay đổi ngoài dự kiến.

### Điều kiện trước phải có thể xác minh

| Điều kiện mơ hồ | Điều kiện có thể xác minh |
|---|---|
| Người dùng hợp lệ | Tài khoản `CUST-TEST-021` đang Active và có quyền `BOOKING_CREATE` |
| Phòng còn chỗ | Phòng `ROOM-TEST-03` còn đúng 2 chỗ trước hành động |
| Đơn đã thanh toán | Giao dịch `PAY-TEST-...` có trạng thái Succeeded và liên kết đúng đơn |
| Mã giảm giá còn hạn | Thời điểm test nằm trong khoảng hiệu lực đã cấu hình theo múi giờ quy định |
| Dịch vụ sẵn sàng | Health check của sandbox đạt và endpoint callback có thể nhận yêu cầu |

Nếu không thể xác minh một điều kiện trước, test chưa sẵn sàng để kết luận. Hãy đánh dấu Blocked hoặc ghi rõ setup failure thay vì tiếp tục và báo Fail cho hành vi chính.

## 8. Phân biệt điều kiện trước, bước thực hiện và kết quả mong đợi

Ba phần này thường bị trộn lẫn, khiến test case khó đọc.

| Loại thông tin | Câu hỏi | Ví dụ |
|---|---|---|
| Preconditions | Điều gì phải đúng trước khi bắt đầu? | Phòng còn đúng 2 chỗ |
| Test step | Người hoặc hệ thống thực hiện hành động nào? | Khách gửi yêu cầu đặt 2 chỗ |
| Expected result | Điều gì phải xảy ra sau hành động? | Yêu cầu được tiếp nhận; đặt chỗ có 2 khách và liên kết đúng phòng |

Ví dụ không rõ:

```text
Given khách hàng đặt chỗ thành công
When khách hàng gửi yêu cầu đặt chỗ
Then đặt chỗ được tạo
```

Given đã chứa kết quả của hành động đang được kiểm tra, khiến test trở nên vòng tròn. Người đọc không biết trạng thái nào cần có trước khi gửi yêu cầu.

Viết rõ hơn:

```gherkin
Scenario: Khách hàng đặt chỗ khi còn đủ sức chứa
  Given tài khoản khách hàng đang hoạt động và có quyền tạo đặt chỗ
  And phòng đang mở bán và còn đúng 2 chỗ
  And khung giờ được phép đặt
  When khách hàng gửi yêu cầu đặt 2 chỗ
  Then hệ thống tạo đặt chỗ theo workflow đã quy định
  And đặt chỗ liên kết với đúng khách hàng, phòng và khung giờ
```

## 9. Xác định trạng thái ban đầu và chuyển trạng thái cần thiết

Nhiều hành vi nghiệp vụ chỉ có ý nghĩa khi đối tượng đang ở một trạng thái cụ thể. Ví dụ chỉ đơn đã thanh toán mới được hoàn tiền; chỉ yêu cầu đang chờ mới được xác nhận; chỉ mã đang hiệu lực mới được áp dụng.

Khi ghi điều kiện trước, hãy nêu:

- Đối tượng đang ở trạng thái nào?
- Trạng thái được tạo bằng cách nào?
- Có thời gian hoặc sự kiện nào làm trạng thái thay đổi không?
- Actor có quyền thao tác trên trạng thái đó không?
- Có trạng thái phụ thuộc hoặc bản ghi liên quan nào cần đồng bộ không?

Ví dụ kiểm tra hoàn tiền:

| Thành phần | Điều kiện |
|---|---|
| Actor | Nhân viên có quyền `PAYMENT_REFUND` trong phạm vi đơn hàng |
| Đơn hàng | `PAID` |
| Giao dịch | `SUCCEEDED`, số tiền và tiền tệ khớp đơn |
| Lịch sử hoàn tiền | Chưa có hoàn tiền trước đó nếu chính sách chỉ cho hoàn một lần |
| Đầu vào | Số tiền yêu cầu hoàn và lý do |
| Hành động | Nhân viên gửi yêu cầu hoàn tiền |
| Kết quả | Giao dịch hoàn tiền được ghi nhận và trạng thái đơn cập nhật theo workflow |

Nếu test cần kiểm tra hành vi từ trạng thái khác, chẳng hạn đơn chưa thanh toán, hãy tạo một scenario riêng. Không dùng một tiền điều kiện mơ hồ như “đơn tồn tại” cho cả hai trường hợp.

## 10. Điều kiện trước có thể phụ thuộc vào thời gian

Các quy tắc thời gian dễ tạo ra test không ổn định nếu dùng thời gian thực mà không kiểm soát.

Ví dụ mã giảm giá có hiệu lực từ ngày 1 đến hết ngày 30 tháng 6. Điều kiện trước cần xác định:

- Ngày hoặc timestamp được dùng để đánh giá hiệu lực.
- Múi giờ nghiệp vụ.
- Khoảng thời gian có bao gồm đầu mút hay không.
- Clock của môi trường test có được cố định không.
- Cấu hình thời hạn có thể bị thay đổi trong lúc test không.

Với test cần tái hiện, có thể dùng clock giả lập hoặc dữ liệu timestamp cố định nếu kiến trúc hỗ trợ. Nếu kiểm tra tích hợp với thời gian thực, cần ghi lại thời điểm chạy và múi giờ để giải thích kết quả.

Không nên dùng cụm “mã còn hạn” mà không nêu thời điểm tham chiếu. Một mã có thể còn hạn lúc setup nhưng hết hạn trước khi hành động được thực hiện.

## 11. Kịch bản nhiều actor và bàn giao trách nhiệm

Một quy trình có thể chuyển từ actor này sang actor khác. Kịch bản cần chỉ rõ ai thực hiện mỗi hành động và quyền của họ tại thời điểm đó.

Ví dụ yêu cầu đặt chỗ nhóm lớn:

1. Khách hàng tạo yêu cầu đặt chỗ 13 người.
2. Hệ thống đưa yêu cầu vào trạng thái chờ xác nhận thủ công.
3. Nhân viên có quyền xác nhận xem chi tiết yêu cầu.
4. Nhân viên xác nhận yêu cầu.
5. Hệ thống cập nhật trạng thái và gửi thông báo theo chính sách.

Điều kiện và vai trò có thể được mô tả như sau:

| Bước | Actor | Điều kiện cần có | Hành động / kết quả cần kiểm tra |
|---|---|---|---|
| Tạo yêu cầu | Khách hàng | Tài khoản Active; có quyền tạo; phòng còn khả năng nhận yêu cầu nhóm lớn | Tạo yêu cầu ở trạng thái chờ xác nhận |
| Xem yêu cầu | Nhân viên | Có quyền xem và thuộc phạm vi chi nhánh | Chỉ xem được yêu cầu trong phạm vi |
| Xác nhận | Nhân viên | Có quyền `BOOKING_APPROVE`; yêu cầu vẫn chờ xác nhận | Chuyển trạng thái theo workflow |
| Gửi thông báo | Dịch vụ thông báo | Có sự kiện xác nhận hợp lệ | Gửi thông báo một lần theo chính sách |

Mỗi bước có actor rõ ràng. Không nên ghi “người dùng xác nhận” nếu người tạo yêu cầu và người có quyền phê duyệt là hai vai trò khác nhau.

### Kiểm tra actor không có quyền ở bước bàn giao

Có thể bổ sung scenario âm:

- Khách hàng tạo yêu cầu hợp lệ.
- Nhân viên chỉ có quyền xem, không có quyền xác nhận.
- Nhân viên gửi yêu cầu xác nhận qua giao diện hoặc API.
- Hệ thống từ chối, trạng thái yêu cầu không đổi và không phát thông báo xác nhận.

Scenario này kiểm tra quyền tại đúng điểm bàn giao. Việc khách hàng tạo yêu cầu thành công không có nghĩa mọi actor sau đó đều được phép xác nhận.

## 12. Kiểm tra phạm vi dữ liệu của actor

Quyền thực hiện hành động và quyền truy cập dữ liệu là hai chiều cần kiểm tra riêng. Một nhân viên có thể được phép xem đặt chỗ nhưng chỉ trong chi nhánh được giao.

Ví dụ:

| Actor | Phạm vi được phép | Tài nguyên thử nghiệm |
|---|---|---|
| Nhân viên chi nhánh A | Đặt chỗ thuộc chi nhánh A | `BOOKING-BR-A` |
| Nhân viên chi nhánh A | Không thuộc phạm vi | `BOOKING-BR-B` |
| Quản lý vùng | Các chi nhánh trong vùng được giao | `BOOKING-BR-A`, `BOOKING-BR-B` |

Để kiểm tra phạm vi, cần có tài nguyên thuộc phạm vi và ngoài phạm vi. Nếu chỉ tạo một đặt chỗ thuộc chi nhánh A, test không chứng minh được hệ thống từ chối truy cập chi nhánh B.

Khi bị từ chối, cần xác minh dữ liệu không bị lộ trong phản hồi, tìm kiếm, export, thông báo lỗi hoặc log mà actor có thể truy cập. Kết quả kỳ vọng cần theo chính sách bảo mật của sản phẩm.

## 13. Điều kiện trước và tính độc lập của kịch bản

Một kịch bản nên có thể chạy độc lập và theo thứ tự khác nhau. Điều kiện trước không nên phụ thuộc vào việc một scenario khác đã chạy trước đó.

Ví dụ phụ thuộc ngầm:

```text
Scenario A: Tạo đơn hàng ORD-001.
Scenario B: Thanh toán ORD-001.
Scenario C: Hoàn tiền ORD-001.
```

Scenario B và C chỉ chạy được nếu A và các scenario trước đã chạy thành công, đúng thứ tự và chưa thay đổi dữ liệu. Khi chạy riêng, chúng thiếu trạng thái ban đầu.

Có thể giữ quy trình đầu cuối như một scenario tích hợp duy nhất nếu mục tiêu là kiểm tra toàn bộ hành trình. Nếu mục tiêu của mỗi test là hành vi thanh toán hoặc hoàn tiền riêng, hãy tự chuẩn bị trạng thái tương ứng:

- Test thanh toán tạo một đơn Pending riêng.
- Test hoàn tiền tạo đơn Paid cùng giao dịch Succeeded riêng.
- Mỗi test lưu ID bản ghi được tạo trong chính test run.
- Cleanup chỉ tác động đến dữ liệu do test đó tạo.

### Setup có thể tái sử dụng nhưng phải mô tả trạng thái

Fixture hoặc helper có thể tạo trạng thái phức tạp, nhưng tên helper không thay thế mô tả điều kiện trước.

Ví dụ:

```text
Fixture: paid-order-with-successful-transaction
  - Order status: PAID
  - Payment status: SUCCEEDED
  - Currency: VND
  - Paid amount: matches order payable total
  - Refund count: 0
  - Owner: generated customer for current test run
```

Người đọc cần biết fixture tạo ra trạng thái gì để hiểu vì sao kịch bản hoàn tiền có thể bắt đầu.

## 14. Tránh biến điều kiện trước thành giả định không kiểm chứng

Một điều kiện trước có thể được thiết lập bởi test setup, nhưng phải có bằng chứng rằng nó đã được thiết lập đúng.

Không nên viết:

```text
Precondition: Tài khoản có đủ quyền.
```

Nếu setup tạo tài khoản nhưng không xác minh quyền, test có thể chạy với tài khoản sai cấu hình. Cách tốt hơn:

```text
Precondition:
  - Tài khoản được tạo với quyền BOOKING_APPROVE.
  - Setup đọc lại quyền hiệu lực và xác nhận BOOKING_APPROVE có trong phạm vi chi nhánh A.
```

Tương tự, “kho còn hàng” cần được xác minh bằng số lượng thực tế tại thời điểm bắt đầu. Nếu có thể có giao dịch đồng thời, cần xác định cách khóa hoặc tạo tồn kho riêng để tránh trạng thái thay đổi giữa bước kiểm tra và hành động.

### Phân biệt blocker với lỗi sản phẩm

Nếu một điều kiện trước không đạt, ví dụ sandbox không hoạt động hoặc fixture không tạo được dữ liệu, test chính chưa được thực thi. Hãy ghi Blocked hoặc Setup Failed tùy quy ước của nhóm.

Nếu điều kiện trước đã được xác minh nhưng sản phẩm xử lý hành động sai, đó mới là bằng chứng cho Fail. Phân biệt hai trường hợp giúp báo cáo chất lượng chính xác.

## 15. Đầu vào và điều kiện trước cho test âm

Test âm (*negative testing*) cần tạo một tình huống vi phạm đúng quy tắc mục tiêu, trong khi các điều kiện khác vẫn hợp lệ. Nếu nhiều điều kiện cùng sai, kết quả có thể bị chi phối bởi thứ tự validation và khó xác định quy tắc đang được kiểm tra.

Ví dụ kiểm tra khách không có quyền xác nhận:

| Thành phần | Giá trị |
|---|---|
| Actor | Nhân viên `STAFF-TEST-014` |
| Quyền | Có `BOOKING_VIEW`, không có `BOOKING_APPROVE` |
| Tài nguyên | Đặt chỗ thuộc đúng chi nhánh được giao và đang chờ xác nhận |
| Đầu vào | Yêu cầu xác nhận đặt chỗ `BOOKING-TEST-...` |
| Điều kiện khác | Đặt chỗ hợp lệ, còn hiệu lực và chưa bị hủy |
| Kết quả mong đợi | Từ chối do thiếu quyền; trạng thái không đổi; không phát thông báo xác nhận |

Chỉ điều kiện quyền bị vi phạm. Nếu đặt chỗ cũng đã bị hủy, test không còn cô lập được mục tiêu quyền.

### Tạo test âm cho đầu vào mâu thuẫn

Nếu test kiểm tra `child_count` không vượt `party_size`, hãy giữ các trường khác hợp lệ và chỉ làm sai quan hệ này. Ví dụ `party_size = 2`, `child_count = 3`, tài khoản có quyền tạo đặt chỗ, phòng còn chỗ và thời gian hợp lệ. Khi đó, phản hồi từ chối có thể được quy cho ràng buộc liên trường.

## 16. Kịch bản có đầu vào từ hệ thống ngoài

Khi actor là dịch vụ ngoài, cần mô tả danh tính dịch vụ, hợp đồng dữ liệu, nguồn tin cậy và trạng thái phụ thuộc.

Ví dụ callback thanh toán:

| Thành phần | Điều kiện / đầu vào |
|---|---|
| Actor | Cổng thanh toán sandbox |
| Định danh | Merchant và khóa kiểm thử đã cấu hình |
| Giao dịch | `transaction_id` duy nhất, liên kết với đúng đơn |
| Trạng thái | Callback báo `SUCCEEDED` |
| Chữ ký | Hợp lệ theo cơ chế ký của hợp đồng |
| Số tiền | Khớp số tiền và tiền tệ của đơn |
| Điều kiện trước | Đơn đang chờ thanh toán; endpoint callback sẵn sàng |
| Hành động | Gửi callback đến dịch vụ nhận |
| Kết quả | Giao dịch được xác minh và đơn cập nhật theo quy tắc |

Các trường như chữ ký và mã tương quan là chi tiết kỹ thuật, nhưng chúng có ý nghĩa nghiệp vụ về nguồn tin cậy và liên kết giao dịch. Có thể nêu chúng trong phần đầu vào kỹ thuật của test case trong khi tiêu đề và mô tả vẫn dùng ngôn ngữ nghiệp vụ.

Với callback giả mạo, cần giữ mọi trường khác hợp lệ và chỉ thay đổi chữ ký hoặc nguồn gửi. Khi bị từ chối, xác minh không cập nhật đơn và không ghi nhận thanh toán thành công.

## 17. Mẫu mô tả bối cảnh cho một business scenario

Có thể dùng mẫu sau trước khi viết các bước Given–When–Then hoặc test procedure:

| Trường | Nội dung cần điền |
|---|---|
| Scenario ID / Title | Mã và hành vi nghiệp vụ cần kiểm tra |
| Business objective | Vì sao tình huống quan trọng |
| Requirement / Rule / Risk | Liên kết nguồn |
| Primary actor | Actor chính và vai trò |
| Supporting actors | Actor phụ hoặc dịch vụ ngoài |
| Permissions / Scope | Quyền và phạm vi tài nguyên cần có |
| Business inputs | Giá trị, đơn vị, lựa chọn và trạng thái đầu vào |
| Input source | UI, API, fixture, cấu hình, callback hoặc clock |
| Preconditions | Trạng thái phải đúng trước hành động |
| Dependencies | Dịch vụ, môi trường, dữ liệu hoặc tài nguyên cần sẵn sàng |
| Main action | Hành động hoặc sự kiện chính |
| Expected outcome | Kết quả quan sát được |
| Negative / alternate conditions | Trường hợp sai, ngoại lệ hoặc nhánh thay thế |
| Cleanup | Cách khôi phục dữ liệu và tài nguyên |
| Evidence | ID, log, phản hồi, timestamp và kết quả xác minh |

Không cần điền mọi trường cho mọi scenario. Hãy dùng các trường có ảnh hưởng đến việc hiểu, chạy và kết luận test. Trường không áp dụng nên được đánh dấu rõ hoặc bỏ theo quy ước, không để người đọc đoán.

## 18. Ví dụ hoàn chỉnh: nhân viên xác nhận đặt chỗ nhóm lớn

Giả sử quy tắc nghiệp vụ đã được xác nhận:

- Khách hàng có thể tạo yêu cầu đặt chỗ từ 1 đến 16 người.
- Yêu cầu từ 13 đến 16 người cần nhân viên xác nhận thủ công.
- Chỉ nhân viên có quyền `BOOKING_APPROVE` và thuộc chi nhánh quản lý phòng mới được xác nhận.
- Yêu cầu chỉ có thể được xác nhận khi vẫn ở trạng thái `PENDING_REVIEW`.

### Kịch bản thành công

| Thuộc tính | Giá trị |
|---|---|
| Scenario ID | SCN-BOOK-GROUP-001 |
| Mục tiêu | Nhân viên có quyền xác nhận yêu cầu đặt chỗ nhóm lớn trong phạm vi được giao |
| Actor chính | Nhân viên `STAFF-TEST-014` |
| Vai trò / quyền | Có quyền `BOOKING_APPROVE` tại chi nhánh A |
| Actor trước đó | Khách hàng `CUST-TEST-021` đã tạo yêu cầu |
| Đầu vào | Đặt chỗ 13 người, phòng thuộc chi nhánh A |
| Điều kiện trước 1 | Tài khoản nhân viên đang Active và đã xác thực |
| Điều kiện trước 2 | Quyền xác nhận còn hiệu lực trong phạm vi chi nhánh A |
| Điều kiện trước 3 | Đặt chỗ đang ở `PENDING_REVIEW` và chưa hết hạn |
| Điều kiện trước 4 | Phòng còn khả năng nhận yêu cầu và dữ liệu đặt chỗ hợp lệ |
| Hành động | Nhân viên mở yêu cầu và chọn Xác nhận |
| Kết quả | Yêu cầu chuyển sang trạng thái đã xác nhận theo workflow; ghi nhận actor xác nhận; thông báo được gửi theo chính sách |
| Bằng chứng | Booking ID, trạng thái trước/sau, actor ID, quyền hiệu lực, audit log và mã thông báo |
| Cleanup | Hủy dữ liệu đặt chỗ do test tạo hoặc khôi phục fixture |

### Kịch bản bị từ chối do thiếu quyền

| Thuộc tính | Giá trị |
|---|---|
| Scenario ID | SCN-BOOK-GROUP-002 |
| Mục tiêu | Nhân viên không có quyền không thể xác nhận yêu cầu nhóm lớn |
| Actor | Nhân viên `STAFF-TEST-019` |
| Vai trò / quyền | Có quyền xem, không có `BOOKING_APPROVE` |
| Tài nguyên | Đặt chỗ hợp lệ thuộc chi nhánh A, trạng thái `PENDING_REVIEW` |
| Hành động | Gửi yêu cầu xác nhận qua API hoặc giao diện |
| Kết quả | Hệ thống từ chối; trạng thái vẫn `PENDING_REVIEW`; không ghi nhận người xác nhận; không gửi thông báo xác nhận |
| Bằng chứng | Request/response, trạng thái trước/sau, audit log và thông báo được ghi nhận |

Hai scenario sử dụng cùng loại tài nguyên và trạng thái ban đầu để so sánh quyền. Điểm khác biệt có chủ đích là quyền của actor. Điều này giúp xác định chính xác nguyên nhân nếu kết quả sai.

### Kịch bản bị từ chối do sai trạng thái

Một scenario khác có thể dùng nhân viên đủ quyền nhưng đặt chỗ đã ở trạng thái `CANCELLED`. Hệ thống cần từ chối xác nhận theo state model. Test này kiểm tra trạng thái, không kiểm tra quyền; do đó actor vẫn có quyền và các điều kiện khác vẫn hợp lệ.

Việc tách hai scenario giúp phân biệt lỗi phân quyền với lỗi kiểm tra chuyển trạng thái.

## 19. Những lỗi thường gặp khi mô tả đầu vào, vai trò và điều kiện trước

- **Chỉ ghi tên vai trò:** không nêu quyền cụ thể hoặc phạm vi dữ liệu.
- **Dùng tài khoản quyền cao cho mọi test:** vô tình bỏ qua hành vi từ chối của actor ít quyền.
- **Không nêu actor phụ:** bỏ sót callback, tác vụ theo lịch hoặc bước phê duyệt của actor khác.
- **Đầu vào thiếu đơn vị:** không rõ tiền tệ, múi giờ, độ chính xác hoặc đơn vị đo.
- **Nhầm đầu vào với kết quả suy ra:** tự cung cấp giá trị mà hệ thống phải tính.
- **Precondition chung chung:** ghi “dữ liệu hợp lệ” hoặc “dịch vụ sẵn sàng” mà không xác minh.
- **Đặt hành động vào precondition:** Given đã chứa kết quả cần kiểm tra.
- **Phụ thuộc scenario trước:** dùng ID hoặc trạng thái do test khác tạo mà không có setup độc lập.
- **Không kiểm soát thời gian:** mã hết hạn hoặc khung giờ thay đổi giữa setup và hành động.
- **Nhiều điều kiện cùng sai:** không biết quy tắc nào làm hệ thống từ chối.
- **Không xác minh phạm vi:** test quyền hành động nhưng bỏ qua quyền xem tài nguyên ngoài phạm vi.
- **Không kiểm tra trạng thái sau từ chối:** yêu cầu bị từ chối nhưng có thể đã tạo dữ liệu hoặc tác động phụ.

## 20. Checklist rà soát trước khi chốt kịch bản

| Nhóm | Câu hỏi rà soát |
|---|---|
| Mục tiêu | Kịch bản đang kiểm tra quy tắc hoặc rủi ro nào? |
| Actor | Ai khởi tạo, ai hỗ trợ và ai chịu trách nhiệm cho từng hành động? |
| Vai trò | Vai trò có được phân biệt với tài khoản và quyền không? |
| Quyền | Quyền cụ thể và phạm vi dữ liệu có được nêu, xác minh không? |
| Đầu vào | Giá trị, đơn vị, định dạng và nguồn dữ liệu có rõ không? |
| Giá trị suy ra | Đã phân biệt input với expected output chưa? |
| Tiền điều kiện | Trạng thái ban đầu có thể xác minh và tái tạo không? |
| Thời gian | Múi giờ, thời điểm tham chiếu và thời hạn có rõ không? |
| Phụ thuộc | Dịch vụ, cấu hình và tài nguyên có sẵn sàng không? |
| Độc lập | Kịch bản có chạy riêng mà không phụ thuộc test khác không? |
| Cô lập | Dữ liệu và tài nguyên có tránh xung đột không? |
| Kết quả | Kết quả có thể quan sát, đo lường và truy vết không? |
| Test âm | Chỉ điều kiện mục tiêu bị vi phạm hay còn nhiều điều kiện sai khác? |
| Tác động phụ | Khi bị từ chối, trạng thái, dữ liệu và thông báo có đúng không? |
| Cleanup | Có khôi phục dữ liệu và tài nguyên an toàn không? |

## 21. Quy trình thực hành

Khi thiết kế đầu vào, vai trò và điều kiện trước cho một kịch bản nghiệp vụ, hãy làm theo trình tự:

1. Xác định yêu cầu, quy tắc hoặc rủi ro mà kịch bản cần kiểm tra.
2. Xác định actor chính, actor hỗ trợ và trách nhiệm của từng actor.
3. Ghi vai trò, quyền cụ thể và phạm vi tài nguyên cần truy cập.
4. Liệt kê đầu vào nghiệp vụ cùng giá trị, đơn vị, định dạng và nguồn gốc.
5. Phân biệt dữ liệu được cung cấp với giá trị hệ thống phải suy ra.
6. Xác định trạng thái ban đầu của actor, tài nguyên và bản ghi liên quan.
7. Ghi điều kiện thời gian, cấu hình, phụ thuộc và cách xác minh chúng.
8. Tách điều kiện trước, hành động và kết quả mong đợi thành các phần riêng.
9. Thiết kế trường hợp âm bằng cách thay đổi có chủ đích một điều kiện mục tiêu trong khi giữ các điều kiện khác hợp lệ.
10. Bảo đảm scenario độc lập, dữ liệu được cô lập và cleanup an toàn.
11. Liên kết đầu vào, actor, điều kiện trước và kết quả với yêu cầu, test case và bằng chứng.

Một kịch bản nghiệp vụ chỉ có thể được thực hiện nhất quán khi người kiểm thử biết rõ ai đang hành động, dữ liệu nào đang được xử lý và trạng thái nào phải đúng trước khi bắt đầu. Mô tả đầy đủ ba thành phần này giúp test phản ánh đúng quy tắc, giảm kết luận sai do setup và tạo cơ sở truy vết từ yêu cầu đến kết quả thực thi.
