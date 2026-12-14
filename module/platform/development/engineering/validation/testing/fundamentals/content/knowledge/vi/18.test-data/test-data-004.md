# Quan hệ giữa nhiều trường dữ liệu và ràng buộc nghiệp vụ
Một bản ghi có thể chứa nhiều trường dữ liệu và mỗi trường riêng lẻ đều có vẻ hợp lệ, nhưng tổ hợp của chúng vẫn có thể vi phạm quy tắc nghiệp vụ. Ví dụ, ngày kết thúc có định dạng đúng nhưng lại sớm hơn ngày bắt đầu; mã giảm giá tồn tại nhưng không áp dụng cho loại sản phẩm trong đơn; người đặt chỗ có tài khoản hợp lệ nhưng số khách vượt sức chứa; hoặc một giao dịch có trạng thái đã hoàn tiền trong khi số tiền hoàn lớn hơn số tiền đã thu.

Những lỗi như vậy không thể được phát hiện đầy đủ chỉ bằng cách kiểm tra từng trường độc lập. Người kiểm thử cần hiểu **quan hệ giữa các trường dữ liệu** và các **ràng buộc nghiệp vụ** quyết định tổ hợp nào được chấp nhận, tổ hợp nào phải bị từ chối và hệ thống cần giữ dữ liệu nhất quán ra sao.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào việc nhận diện, mô hình hóa và kiểm thử các ràng buộc liên trường để dữ liệu được tạo, cập nhật và trao đổi đúng theo quy tắc nghiệp vụ.

Sau bài học, người học có thể:

- Phân biệt kiểm tra hợp lệ của từng trường với kiểm tra quan hệ giữa nhiều trường.
- Nhận diện ràng buộc bắt buộc có điều kiện, phụ thuộc, loại trừ, thứ tự, khoảng giá trị, duy nhất kết hợp, tham chiếu và tổng hợp.
- Chuyển quy tắc nghiệp vụ thành điều kiện dữ liệu có thể kiểm chứng.
- Thiết kế bộ dữ liệu hợp lệ, không hợp lệ, dữ liệu biên và tổ hợp có xung đột.
- Kiểm tra tính nhất quán giữa giao diện, API, dịch vụ và cơ sở dữ liệu.
- Thiết kế test case cho tạo mới, cập nhật, xóa, gửi lại và xử lý đồng thời.
- Chọn chiến lược kiểm thử theo rủi ro và giảm tổ hợp dữ liệu mà vẫn giữ các trường hợp quan trọng.
- Ghi nhận defect có đủ dữ liệu, quy tắc, kết quả mong đợi và bằng chứng.

## 1. Vì sao cần kiểm tra quan hệ giữa nhiều trường?

Một trường dữ liệu có thể đúng kiểu, đúng định dạng và nằm trong khoảng cho phép, nhưng ý nghĩa của nó phụ thuộc vào những trường khác.

Ví dụ với yêu cầu đặt phòng:

- Ngày nhận phòng là một ngày hợp lệ.
- Ngày trả phòng là một ngày hợp lệ.
- Số khách là một số nguyên dương.
- Mã loại phòng tồn tại.

Từng trường đều hợp lệ. Tuy nhiên, dữ liệu vẫn sai nếu ngày trả phòng trước ngày nhận phòng, số khách vượt sức chứa của loại phòng hoặc loại phòng không được mở bán trong khoảng ngày đó.

Kiểm tra từng trường trả lời câu hỏi “giá trị này có hợp lệ riêng lẻ không?”. Kiểm tra liên trường trả lời câu hỏi “các giá trị này có thể cùng đúng trong một tình huống nghiệp vụ không?”.

### 1.1. Ví dụ trường riêng lẻ hợp lệ nhưng tổ hợp không hợp lệ

| Trường A | Trường B | Vấn đề trong tổ hợp |
| --- | --- | --- |
| Ngày bắt đầu: 20/06 | Ngày kết thúc: 18/06 | Khoảng thời gian kết thúc trước khi bắt đầu. |
| Quốc gia: Việt Nam | Mã bưu chính: định dạng hợp lệ của một quốc gia khác | Mã bưu chính không phù hợp quốc gia đã chọn. |
| Phương thức thanh toán: chuyển khoản | Số thẻ ngân hàng được nhập | Dữ liệu thẻ không liên quan hoặc bị áp dụng sai quy tắc. |
| Loại khách: trẻ em | Ngày sinh: cho thấy người đó đã trưởng thành | Loại khách không nhất quán với ngày sinh. |
| Trạng thái đơn: CANCELLED | Số tiền đã thu: 500.000; số tiền hoàn: 0 | Có thể thiếu xử lý hoàn tiền theo chính sách. |
| Mã giảm giá: hợp lệ | Nhóm sản phẩm: không được áp dụng | Mã tồn tại nhưng không đủ điều kiện sử dụng. |
| Số lượng: 3 | Tồn kho: 2 | Số lượng đặt vượt lượng có thể cung cấp. |

Những tình huống này thường xuất hiện ở form nhiều bước, API nhận object lồng nhau, quy trình phê duyệt, giao dịch tài chính, đặt chỗ, quản lý kho và đồng bộ dữ liệu giữa các hệ thống.

### 1.2. Hệ quả nếu chỉ kiểm tra từng trường

Nếu chỉ kiểm tra từng trường, hệ thống có thể:

- lưu dữ liệu mâu thuẫn và làm báo cáo sai;
- cho phép giao dịch không thể thực hiện;
- áp dụng sai giá, thuế, phí hoặc khuyến mãi;
- cấp phát tài nguyên vượt giới hạn;
- bỏ qua điều kiện quyền hoặc trạng thái;
- tạo dữ liệu không thể xử lý ở bước tiếp theo;
- gây lỗi khi đồng bộ sang hệ thống khác.

Vì vậy, test data cần đại diện cho **tổ hợp giá trị**, không chỉ từng giá trị riêng.

## 2. Trường dữ liệu và ràng buộc nghiệp vụ

**Trường dữ liệu (data field)** là một thuộc tính của bản ghi hoặc đối tượng, ví dụ **startDate**, **endDate**, **quantity**, **unitPrice**, **currency**, **status** hoặc **customerType**.

**Ràng buộc dữ liệu (data constraint)** là quy tắc giới hạn giá trị hoặc quan hệ giữa các giá trị. Ràng buộc có thể được thực thi ở giao diện, API, tầng nghiệp vụ, cơ sở dữ liệu hoặc nhiều lớp cùng lúc.

**Ràng buộc nghiệp vụ (business constraint)** là quy tắc bắt nguồn từ chính sách hoặc hoạt động của tổ chức. Ví dụ, đơn hàng chỉ được xác nhận nếu còn hàng; người duyệt không được tự phê duyệt yêu cầu của mình; một mã giảm giá chỉ áp dụng cho nhóm khách hoặc sản phẩm nhất định.

Ràng buộc nghiệp vụ có thể được biểu diễn thành một hoặc nhiều ràng buộc kỹ thuật. Một quy tắc có thể cần nhiều trường, trạng thái hiện tại, vai trò người dùng và thời điểm xử lý để quyết định.

### 2.1. Ràng buộc đơn trường và ràng buộc liên trường

| Loại | Phạm vi | Ví dụ |
| --- | --- | --- |
| Ràng buộc đơn trường | Một trường | Số lượng phải là số nguyên dương. |
| Ràng buộc liên trường | Hai hoặc nhiều trường | Ngày kết thúc phải sau ngày bắt đầu. |
| Ràng buộc bản ghi | Một bản ghi hoặc một nhóm trường | Nếu phương thức thanh toán là thẻ thì mã token thanh toán phải có. |
| Ràng buộc liên bản ghi | Nhiều bản ghi | Tổng số chỗ đã xác nhận không vượt sức chứa. |
| Ràng buộc liên đối tượng | Nhiều đối tượng hoặc hệ thống | Tổng tiền đơn phải bằng tổng dòng hàng, thuế và phí theo quy tắc. |

Một ràng buộc có thể thuộc nhiều nhóm. Ví dụ, tính duy nhất của mã khách hàng là ràng buộc liên bản ghi; tính duy nhất của cặp mã học viên và mã khóa học cũng là ràng buộc liên bản ghi nhưng dựa trên tổ hợp nhiều trường.

## 3. Các dạng quan hệ và ràng buộc liên trường thường gặp

Nhận diện đúng dạng ràng buộc giúp thiết kế test data có hệ thống. Những nhóm sau thường xuất hiện trong các ứng dụng nghiệp vụ.

### 3.1. Quan hệ thứ tự và khoảng thời gian

Hai hoặc nhiều trường có quan hệ thứ tự hoặc tạo thành một khoảng.

Ví dụ:

- **startDate** phải nhỏ hơn hoặc bằng **endDate**.
- **checkOutDate** phải sau **checkInDate**.
- **minimumAge** không được lớn hơn **maximumAge**.
- **validFrom** phải trước **validUntil**.
- Thời điểm hoàn tất không được sớm hơn thời điểm bắt đầu.

Các trường hợp cần kiểm tra:

- Giá trị trước ranh giới.
- Giá trị đúng tại ranh giới.
- Giá trị sau ranh giới.
- Hai giá trị bằng nhau nếu hợp đồng cho phép hoặc cấm.
- Múi giờ, ngày nhuận và thời điểm chuyển ngày khi có liên quan.

Không tự giả định khoảng thời gian có bao gồm hai đầu mút. Ví dụ, quy tắc có thể là **startDate <= endDate** hoặc **startDate < endDate**; cần dựa trên yêu cầu.

### 3.2. Phụ thuộc có điều kiện

Một trường chỉ bắt buộc hoặc chỉ có ý nghĩa khi trường khác nhận một giá trị nhất định.

Ví dụ:

- Nếu **paymentMethod = CARD**, trường token thanh toán phải có.
- Nếu **deliveryType = HOME**, địa chỉ giao hàng phải được cung cấp.
- Nếu **customerType = COMPANY**, mã số thuế và tên pháp nhân là bắt buộc.
- Nếu **hasGuardian = true**, thông tin người giám hộ phải tồn tại.
- Nếu **discountApplied = true**, phải có mã hoặc nguồn khuyến mãi hợp lệ.

Các ca cần kiểm tra cả hai phía:

- Điều kiện kích hoạt phụ thuộc đúng và dữ liệu cần thiết có mặt.
- Điều kiện kích hoạt đúng nhưng dữ liệu phụ thuộc bị thiếu.
- Điều kiện kích hoạt sai nhưng dữ liệu phụ thuộc vẫn được gửi.
- Điều kiện thay đổi sau khi dữ liệu phụ thuộc đã được nhập.

### 3.3. Quan hệ loại trừ lẫn nhau

Hai hoặc nhiều trường không thể cùng được sử dụng trong một tình huống.

Ví dụ:

- Chọn giao hàng tại cửa hàng thì không cần địa chỉ giao tận nhà.
- Chọn một trong các phương thức thanh toán độc quyền.
- Yêu cầu hoàn tiền toàn phần không đồng thời yêu cầu hoàn tiền một phần trong cùng một lệnh.
- Một bản ghi không thể vừa **APPROVED** vừa **REJECTED**.

Test cần kiểm tra:

- Chỉ chọn A.
- Chỉ chọn B.
- Không chọn trường nào nếu điều đó bị cấm.
- Chọn cả A và B.
- Gửi giá trị null, rỗng hoặc giá trị không được hỗ trợ.

### 3.4. Quan hệ giữa số lượng, đơn giá và tổng tiền

Các trường số thường có quan hệ tính toán:

- **lineTotal = quantity × unitPrice** sau quy tắc làm tròn.
- **orderTotal = sum(lineTotals) + tax + shippingFee - discount**.
- **refundAmount <= capturedAmount**.
- **paidAmount <= amountDue** nếu không cho phép thanh toán thừa.
- **reservedQuantity <= availableStock**.

Test phải xác định đơn vị, độ chính xác và thứ tự làm tròn. Với tiền tệ, không nên dùng phép tính số thực nhị phân thiếu kiểm soát. Kết quả mong đợi cần căn cứ vào quy tắc tiền tệ và cách hệ thống lưu số tiền.

### 3.5. Tính duy nhất kết hợp

Một trường riêng lẻ có thể không duy nhất, nhưng tổ hợp nhiều trường phải duy nhất.

Ví dụ:

- Một học viên chỉ có một đăng ký hiệu lực cho một khóa học.
- Một khách hàng có thể có nhiều địa chỉ, nhưng không được trùng nhãn địa chỉ trong cùng hồ sơ nếu chính sách yêu cầu.
- Một mã sản phẩm có thể lặp giữa các kho, nhưng cặp **(warehouseId, productId)** phải duy nhất.
- Một số ghế chỉ được đặt một lần trong cùng chuyến và cùng ngày.

Test cần tạo:

- Hai bản ghi có cùng tất cả trường trong khóa kết hợp.
- Hai bản ghi chỉ khác một trường trong khóa.
- Trường khóa có null hoặc giá trị rỗng nếu schema cho phép.
- Hai yêu cầu đồng thời tạo cùng tổ hợp.

Kiểm tra cả phản hồi nghiệp vụ và ràng buộc cơ sở dữ liệu. Việc kiểm tra trùng ở giao diện không đủ để bảo đảm tính duy nhất khi có hai request đồng thời.

### 3.6. Quan hệ tham chiếu và phụ thuộc danh mục

Một trường có thể tham chiếu tới bản ghi khác hoặc một danh mục có điều kiện.

Ví dụ:

- **cityId** phải thuộc **countryId** đã chọn.
- **productId** phải tồn tại trong danh mục và đang được phép bán.
- **courseId** phải thuộc học kỳ được chỉ định.
- **managerId** phải là người quản lý thuộc cùng đơn vị nếu quy tắc yêu cầu.
- Mã tiền tệ phải tương thích với quốc gia hoặc phương thức thanh toán.

Test cần kiểm tra mã tham chiếu không tồn tại, tồn tại nhưng không thuộc phạm vi, đã ngừng hoạt động hoặc thay đổi giữa lúc tạo và lúc xác nhận.

### 3.7. Quan hệ theo trạng thái

Ý nghĩa và tính bắt buộc của trường có thể phụ thuộc trạng thái đối tượng.

Ví dụ:

- Khi đơn ở **SHIPPED**, mã vận đơn phải có.
- Khi thanh toán ở **REFUNDED**, số tiền hoàn và thời điểm hoàn phải được ghi.
- Khi yêu cầu ở **REJECTED**, lý do từ chối phải có nếu chính sách yêu cầu.
- Khi đăng ký ở **CONFIRMED**, mã reservation phải tồn tại.
- Khi bản ghi ở **CANCELLED**, thông tin giải phóng tài nguyên phải nhất quán.

Đây là lý do test data phải mô tả cả trạng thái và các trường liên quan. Một object có thể hợp lệ ở trạng thái **DRAFT** nhưng không hợp lệ ở **SUBMITTED**.

### 3.8. Quan hệ giữa vai trò, quyền và dữ liệu

Một tổ hợp dữ liệu có thể hợp lệ về cấu trúc nhưng không hợp lệ với người thực hiện.

Ví dụ:

- Người tạo yêu cầu không được là người phê duyệt cuối cùng.
- Nhân viên chỉ được xử lý hồ sơ thuộc đơn vị được phân công.
- Học viên chỉ được thay đổi thông tin của chính mình.
- Người dùng không được chọn trường **approvedBy** để tự gán người duyệt.

Test cần kết hợp dữ liệu đối tượng với danh tính, vai trò, phạm vi quyền và trạng thái. Không nên chỉ kiểm tra một trường **role** mà bỏ qua quan hệ giữa người dùng và bản ghi.

### 3.9. Ràng buộc tổng hợp và liên bản ghi

Một số quy tắc chỉ có thể đánh giá khi nhìn nhiều bản ghi cùng lúc.

Ví dụ:

- Tổng số lượng đặt trong một đơn không vượt hạn mức.
- Tổng số ghế đã xác nhận không vượt sức chứa.
- Tổng số tiền phân bổ cho các hạng mục phải bằng ngân sách được duyệt.
- Tổng số tiền hoàn không vượt số tiền đã thu qua nhiều lần thanh toán.
- Một nhân viên không được có hai ca làm trùng thời gian.

Test cần chuẩn bị một tập dữ liệu có quan hệ và kiểm tra trạng thái tổng thể sau thao tác. Chỉ kiểm tra từng bản ghi riêng sẽ bỏ sót vi phạm ở cấp nhóm.

## 4. Chuyển quy tắc nghiệp vụ thành điều kiện kiểm thử

Ràng buộc cần được diễn đạt sao cho có thể xác định dữ liệu đầu vào và kết quả mong đợi. Tránh giữ quy tắc ở dạng câu chung chung như “thông tin phải hợp lý” hoặc “ngày tháng phải đúng”.

### 4.1. Xác định các trường tham gia

Với mỗi quy tắc, liệt kê:

- Tên các trường và ý nghĩa nghiệp vụ.
- Kiểu dữ liệu, đơn vị và miền giá trị.
- Trường nào bắt buộc, tùy chọn hoặc chỉ bắt buộc có điều kiện.
- Quan hệ giữa các trường.
- Trạng thái và vai trò ảnh hưởng đến quy tắc.
- Nguồn dữ liệu tham chiếu.

Ví dụ quy tắc đặt phòng:

| Trường | Ý nghĩa |
| --- | --- |
| **checkInDate** | Ngày khách nhận phòng. |
| **checkOutDate** | Ngày khách trả phòng. |
| **guestCount** | Số khách trong đặt phòng. |
| **roomTypeId** | Loại phòng được chọn. |
| **maxOccupancy** | Sức chứa tối đa của loại phòng. |
| **bookingStatus** | Trạng thái đặt phòng. |

### 4.2. Viết điều kiện có thể kiểm tra

Ví dụ:

- **checkOutDate > checkInDate**.
- **guestCount >= 1**.
- **guestCount <= maxOccupancy**.
- Nếu **bookingStatus = CONFIRMED** thì **roomTypeId** phải tồn tại và còn hiệu lực.
- Nếu đặt phòng được xác nhận thì khoảng ngày phải còn khả dụng.

Các điều kiện trên cần được bổ sung quy tắc về ngày, giờ, múi giờ, thời gian đóng bán và cách xử lý tồn kho phòng theo yêu cầu thực tế.

### 4.3. Xác định hành vi khi vi phạm

Với từng điều kiện, cần biết hệ thống phải làm gì:

- Từ chối toàn bộ request hay chỉ bỏ qua một trường?
- Trả mã lỗi và thông điệp nào?
- Có lưu bản nháp hay không?
- Có giữ tài nguyên tạm thời không?
- Có ghi audit hoặc cảnh báo không?
- Có được phép sửa dữ liệu rồi gửi lại không?

Đặc biệt, test cần xác minh không có side effect ngoài ý muốn. Nếu request bị từ chối vì ngày trả phòng không hợp lệ, hệ thống không nên giữ phòng hoặc trừ tồn kho.

### 4.4. Phân biệt validation ở các lớp

Một quy tắc có thể được kiểm tra ở nhiều lớp:

- Giao diện giúp người dùng nhập đúng và hiển thị lỗi sớm.
- API xác thực request để bảo vệ hệ thống trước dữ liệu từ mọi client.
- Tầng nghiệp vụ kiểm tra quy tắc có ngữ cảnh và phụ thuộc.
- Cơ sở dữ liệu bảo vệ các ràng buộc toàn vẹn cần được duy trì ở mức lưu trữ.

Không nên giả định validation ở giao diện là đủ. Request có thể được gửi trực tiếp qua API hoặc hai request có thể đến đồng thời. Ngược lại, constraint ở database không thay thế thông báo lỗi nghiệp vụ dễ hiểu cho người dùng.

## 5. Xây dựng ma trận dữ liệu kiểm thử

Ma trận dữ liệu giúp nhìn rõ tổ hợp nào được chọn và quy tắc nào được kiểm tra. Thay vì tạo dữ liệu ngẫu nhiên không có mục tiêu, hãy lập ma trận theo các trường và ràng buộc.

### 5.1. Ví dụ ma trận ngày bắt đầu và ngày kết thúc

Giả sử quy tắc là ngày kết thúc phải sau ngày bắt đầu:

| Ca | Ngày bắt đầu | Ngày kết thúc | Kỳ vọng |
| --- | --- | --- | --- |
| 1 | 10/06 | 12/06 | Chấp nhận |
| 2 | 10/06 | 10/06 | Từ chối nếu thời lượng phải lớn hơn 0 |
| 3 | 10/06 | 09/06 | Từ chối |
| 4 | 10/06 | Rỗng | Từ chối nếu ngày kết thúc bắt buộc |
| 5 | Rỗng | 12/06 | Từ chối nếu ngày bắt đầu bắt buộc |
| 6 | 10/06 | 11/06 | Chấp nhận, kiểm tra trường hợp sát ranh giới |

Ví dụ cần được điều chỉnh nếu hệ thống cho phép đặt trong cùng ngày hoặc dùng thời điểm thay vì ngày.

### 5.2. Ví dụ ma trận phương thức thanh toán

Giả sử khi thanh toán bằng thẻ cần token thẻ, còn khi thanh toán bằng chuyển khoản cần thông tin tài khoản nhận:

| Phương thức | Token thẻ | Tài khoản nhận | Kỳ vọng |
| --- | --- | --- | --- |
| CARD | Có | Không | Chấp nhận nếu token hợp lệ |
| CARD | Thiếu | Không | Từ chối |
| CARD | Có | Có | Xử lý theo quy tắc; không dùng trường không liên quan nếu bị cấm |
| BANK_TRANSFER | Không | Có | Chấp nhận nếu tài khoản nhận hợp lệ |
| BANK_TRANSFER | Không | Thiếu | Từ chối |
| BANK_TRANSFER | Có | Có | Xác minh trường token không bị áp dụng nhầm |
| CASH | Không | Không | Chấp nhận nếu phương thức tiền mặt được hỗ trợ |

### 5.3. Kiểm tra một vi phạm tại một thời điểm

Khi mới xây dựng test, hãy tạo các ca chỉ vi phạm một ràng buộc để xác định hệ thống kiểm tra đúng điều kiện nào. Ví dụ:

- Ngày kết thúc trước ngày bắt đầu, các trường khác hợp lệ.
- Số khách vượt sức chứa, khoảng ngày hợp lệ.
- Phương thức thẻ nhưng thiếu token, các dữ liệu khác hợp lệ.

Chiến lược này giúp khoanh vùng nguyên nhân và xác minh thông báo lỗi. Sau đó, bổ sung các ca vi phạm nhiều ràng buộc cùng lúc để kiểm tra ưu tiên lỗi, khả năng xử lý tổng hợp và tính nhất quán.

### 5.4. Kiểm tra tổ hợp có xung đột

Trong thực tế, nhiều trường có thể sai đồng thời. Ví dụ, đơn hàng vừa dùng mã giảm giá hết hạn, vừa có địa chỉ giao hàng thiếu mã bưu chính và số lượng vượt tồn kho.

Nhóm cần xác định:

- Hệ thống trả một lỗi đầu tiên hay danh sách nhiều lỗi?
- Thứ tự ưu tiên lỗi có được quy định không?
- Có lưu bản nháp hoặc giữ một phần dữ liệu không?
- Người dùng có thể sửa từng trường mà không mất dữ liệu khác không?
- Có bất kỳ tài nguyên nào bị giữ hoặc thay đổi dù request thất bại không?

Không nên áp đặt thứ tự ưu tiên nếu yêu cầu chưa quy định. Hãy làm rõ với chủ sở hữu nghiệp vụ và ghi oracle cho các trường hợp nhiều lỗi.

## 6. Kỹ thuật chọn tổ hợp dữ liệu

Số tổ hợp có thể tăng rất nhanh khi số trường và số giá trị tăng. Có thể dùng nhiều kỹ thuật để chọn tập dữ liệu có giá trị mà vẫn kiểm soát chi phí.

### 6.1. Phân vùng tương đương

Chia miền giá trị thành các nhóm được kỳ vọng xử lý giống nhau. Ví dụ số lượng đặt:

- Nhỏ hơn 1: không hợp lệ.
- Từ 1 đến tồn kho: hợp lệ nếu các điều kiện khác đạt.
- Lớn hơn tồn kho: không hợp lệ.

Sau đó chọn đại diện trong mỗi phân vùng và bổ sung biên.

### 6.2. Phân tích giá trị biên

Ràng buộc liên trường thường có ranh giới:

- **guestCount = maxOccupancy**.
- **guestCount = maxOccupancy + 1**.
- **checkOutDate = checkInDate**.
- **refundAmount = capturedAmount**.
- **discountEnd = currentTime**.

Kiểm tra ngay trước, tại và sau ranh giới để tìm lỗi dùng toán tử nhỏ hơn thay vì nhỏ hơn hoặc bằng, sai làm tròn hoặc lệch thời gian.

### 6.3. Bảng quyết định

Khi kết quả phụ thuộc nhiều điều kiện Boolean, bảng quyết định giúp chọn tổ hợp có ý nghĩa.

Ví dụ:

| Tài khoản hoạt động | Đủ điều kiện | Còn tài nguyên | Hành động |
| --- | --- | --- | --- |
| Có | Có | Có | Chấp nhận |
| Có | Có | Không | Từ chối do hết tài nguyên |
| Có | Không | Có | Từ chối do điều kiện không đạt |
| Không | Có | Có | Từ chối do tài khoản không hoạt động |

Nếu nhiều điều kiện sai, cần bổ sung quy tắc về cách trả lỗi.

### 6.4. Pairwise và kiểm thử tổ hợp

Pairwise testing chọn dữ liệu sao cho mỗi cặp giá trị của các tham số được kết hợp ít nhất một lần. Kỹ thuật này hữu ích khi có nhiều trường cấu hình nhưng không thể chạy mọi tổ hợp.

Tuy nhiên, pairwise không bảo đảm bao phủ các ràng buộc phụ thuộc ba hoặc nhiều trường. Ví dụ, phương thức thanh toán, loại khách và quốc gia có thể có một quy tắc chỉ xuất hiện ở một tổ hợp cụ thể. Với các ràng buộc rủi ro cao, cần tạo test chuyên biệt ngoài tập pairwise.

### 6.5. Kiểm thử dựa trên rủi ro

Ưu tiên các tổ hợp có thể gây:

- mất tiền hoặc tính tiền sai;
- vượt tồn kho hoặc sức chứa;
- rò rỉ dữ liệu hoặc vượt quyền;
- dữ liệu không thể sửa hoặc đối soát;
- vi phạm quy định hoặc chính sách;
- lỗi dây chuyền ở nhiều hệ thống.

Một số tổ hợp ít gặp nhưng hậu quả lớn cần được kiểm tra riêng, ngay cả khi chúng không xuất hiện trong bộ pairwise thông thường.

## 7. Quan hệ liên trường trong tạo mới và cập nhật

Một tổ hợp dữ liệu có thể hợp lệ khi tạo mới nhưng trở nên không hợp lệ sau khi cập nhật một trường. Vì vậy, test cần xem xét cả thao tác tạo và thay đổi dữ liệu.

### 7.1. Tạo mới

Khi tạo mới, hệ thống thường nhận nhiều trường cùng lúc. Test cần xác minh toàn bộ tổ hợp được kiểm tra trước khi lưu hoặc trước khi thực hiện side effect.

Ví dụ, tạo đặt phòng với ngày, số khách, loại phòng và trạng thái xác nhận. Nếu số khách vượt sức chứa, hệ thống không được tạo đặt phòng xác nhận hoặc giữ phòng ngoài ý muốn.

### 7.2. Cập nhật một trường làm thay đổi tính hợp lệ của trường khác

Ví dụ:

- Tăng số khách từ 2 lên 5 trong khi loại phòng chỉ chứa 4 người.
- Đổi quốc gia nhưng giữ nguyên mã bưu chính không phù hợp.
- Đổi phương thức thanh toán từ thẻ sang chuyển khoản nhưng không cung cấp tài khoản nhận.
- Đổi ngày bắt đầu khiến ngày kết thúc trở thành ngày quá khứ.
- Thay đổi trạng thái khách hàng khiến mã giảm giá không còn đủ điều kiện.

Test cần xác minh hệ thống có kiểm tra lại toàn bộ quan hệ liên quan sau cập nhật, không chỉ validate trường vừa thay đổi.

### 7.3. Cập nhật một phần (partial update)

API cập nhật một phần có thể chỉ nhận một số trường. Hệ thống phải kết hợp giá trị mới với giá trị hiện tại rồi kiểm tra ràng buộc trên object sau cập nhật.

Ví dụ, bản ghi hiện có:

~~~json
{
  "startDate": "2026-06-10",
  "endDate": "2026-06-15"
}
~~~

Request chỉ thay **startDate** thành **2026-06-18**. Nếu hệ thống kiểm tra riêng trường mới mà không so với **endDate** hiện có, nó có thể lưu khoảng thời gian không hợp lệ.

Các ca cần kiểm tra:

- Chỉ cập nhật trường A làm vi phạm quan hệ A-B.
- Chỉ cập nhật trường B làm vi phạm quan hệ A-B.
- Gửi null để xóa trường tùy chọn hoặc bắt buộc.
- Bỏ qua trường không có trong request và giữ giá trị hiện tại.
- Hai request cập nhật đồng thời cùng một nhóm trường.

### 7.4. Xóa hoặc vô hiệu hóa dữ liệu tham chiếu

Một bản ghi có thể đang được tham chiếu bởi các đối tượng khác. Khi xóa hoặc vô hiệu hóa danh mục, cần xác định:

- Có được xóa khi còn bản ghi phụ thuộc không?
- Có chuyển sang trạng thái ngừng sử dụng thay vì xóa không?
- Dữ liệu lịch sử có giữ tham chiếu không?
- Các đối tượng hiện có có được phép tiếp tục dùng giá trị cũ không?

Test cần kiểm tra cả hành vi xóa và khả năng đọc dữ liệu lịch sử sau khi danh mục thay đổi.

## 8. Tính nhất quán giữa các lớp và hệ thống

Ràng buộc liên trường có thể được kiểm tra ở nhiều lớp, nhưng mỗi lớp có vai trò khác nhau.

### 8.1. Giao diện người dùng

Giao diện có thể:

- Hiển thị hoặc ẩn trường phụ thuộc theo lựa chọn.
- Đánh dấu trường bắt buộc có điều kiện.
- Hiển thị lỗi ngay khi một quan hệ không hợp lệ.
- Giữ dữ liệu đã nhập khi người dùng sửa lỗi.
- Ngăn thao tác gửi khi điều kiện rõ ràng chưa đạt.

Test giao diện cần kiểm tra trường được bật/tắt đúng, thông báo liên kết đúng trường và dữ liệu không bị mất khi đổi lựa chọn. Tuy nhiên, không được xem validation giao diện là lớp bảo vệ duy nhất.

### 8.2. API và tầng nghiệp vụ

API phải kiểm tra dữ liệu bất kể request đến từ trình duyệt, ứng dụng di động, tích hợp bên ngoài hay script. Tầng nghiệp vụ thường có đủ ngữ cảnh để kiểm tra các quy tắc phụ thuộc danh mục, trạng thái, quyền và tài nguyên.

Test API cần gửi trực tiếp tổ hợp hợp lệ và không hợp lệ, kể cả những tổ hợp giao diện không cho tạo. Xác minh mã phản hồi, cấu trúc lỗi, trường lỗi, trạng thái dữ liệu và side effect.

### 8.3. Cơ sở dữ liệu

Database có thể bảo vệ một số quy tắc như:

- **NOT NULL** cho trường bắt buộc.
- **CHECK** cho điều kiện giá trị.
- **UNIQUE** cho khóa đơn hoặc khóa kết hợp.
- **FOREIGN KEY** cho quan hệ tham chiếu.
- Transaction để bảo vệ nhiều thay đổi liên quan.

Không phải mọi quy tắc nghiệp vụ đều phù hợp để đặt trong constraint database. Một số quy tắc phụ thuộc dữ liệu ngoài, vai trò, thời gian hoặc quy trình. Khi đó, tầng nghiệp vụ cần kiểm tra và database vẫn nên bảo vệ những bất biến lưu trữ có thể thực thi ở đó.

Lưu ý với SQL: biểu thức **CHECK** có thể xử lý giá trị **NULL** theo logic ba giá trị; một constraint không thay thế **NOT NULL** nếu trường bắt buộc. Test nên kiểm tra null, thiếu trường và giá trị mặc định theo schema thực tế.

### 8.4. Đồng bộ giữa nhiều hệ thống

Một quy tắc có thể bị vi phạm khi dữ liệu được gửi qua nhiều hệ thống:

- Hệ thống bán hàng chấp nhận đơn nhưng hệ thống kho từ chối do hết hàng.
- Hệ thống thanh toán xác nhận giao dịch nhưng hệ thống đơn hàng chưa cập nhật.
- Danh mục quốc gia ở hai hệ thống khác nhau về mã hoặc trạng thái.
- Một thay đổi danh mục được đồng bộ trễ khiến consumer dùng dữ liệu cũ.

Test tích hợp cần xác định nguồn dữ liệu có thẩm quyền, thứ tự đồng bộ, cách xử lý dữ liệu cũ, retry và đối soát. Không giả định hai hệ thống cập nhật tức thời nếu kiến trúc dùng đồng bộ bất đồng bộ.

## 9. Kiểm tra tính nhất quán khi có thao tác đồng thời

Hai request riêng lẻ có thể hợp lệ nhưng khi chạy đồng thời lại vi phạm ràng buộc liên bản ghi.

Ví dụ, một khóa học còn một chỗ. Hai học viên cùng gửi yêu cầu đăng ký:

- Mỗi request đọc thấy còn một chỗ.
- Cả hai đều vượt qua kiểm tra ở tầng ứng dụng.
- Nếu không có cơ chế bảo vệ giao dịch, cả hai có thể cùng được xác nhận.

Test cần tạo cạnh tranh có kiểm soát và kiểm tra bất biến sau khi tất cả request hoàn tất.

### 9.1. Những ràng buộc dễ bị ảnh hưởng bởi đồng thời

- Tính duy nhất của tổ hợp trường.
- Tổng số lượng không vượt hạn mức.
- Tổng tiền không vượt số dư hoặc hạn mức.
- Không có hai đặt chỗ cho cùng tài nguyên và khoảng thời gian.
- Không cho phép hai cập nhật ghi đè nhau làm mất dữ liệu.
- Một thao tác chỉ được áp dụng một lần về mặt tác động nghiệp vụ.

### 9.2. Thiết kế test đồng thời

Một kịch bản có thể:

1. Chuẩn bị trạng thái ban đầu có đúng một đơn vị tài nguyên.
2. Tạo hai tác nhân độc lập có quyền thực hiện.
3. Dùng barrier hoặc công cụ đồng bộ để gửi hai request gần như cùng lúc.
4. Ghi response và correlation ID của từng request.
5. Chờ hệ thống hoàn tất xử lý theo hợp đồng.
6. Đọc trạng thái nhất quán và xác minh tổng số tài nguyên đã cấp phát.

Không nên chỉ kiểm tra response từng request. Cần xác minh dữ liệu cuối, reservation, lịch sử và sự kiện. Lặp lại với nhiều seed hoặc thứ tự khác nhau có thể tăng khả năng phát hiện race condition, nhưng mọi lần chạy phải được ghi nhận.

## 10. Xây dựng bộ dữ liệu kiểm thử có chủ đích

Một bộ dữ liệu tốt cần giúp kiểm tra nhiều dạng quan hệ, đồng thời có thể tái lập và làm sạch.

### 10.1. Nhóm dữ liệu cơ bản

Với mỗi quy tắc, nên xem xét:

- Dữ liệu hợp lệ thông thường.
- Dữ liệu hợp lệ ở ranh giới.
- Dữ liệu vi phạm một ràng buộc.
- Dữ liệu vi phạm nhiều ràng buộc.
- Dữ liệu tham chiếu không tồn tại hoặc không thuộc phạm vi.
- Dữ liệu có trạng thái khác nhau.
- Dữ liệu cạnh tranh hoặc thay đổi giữa các request.

### 10.2. Ví dụ bộ dữ liệu cho đơn hàng

| ID | Phương thức thanh toán | Loại khách | Mã giảm giá | Địa chỉ giao | Tổ hợp và mục tiêu |
| --- | --- | --- | --- | --- | --- |
| D01 | CARD | PERSONAL | Hợp lệ | Có | Tổ hợp bình thường được phép. |
| D02 | CARD | PERSONAL | Hết hạn | Có | Mã giảm giá hết hạn phải bị từ chối hoặc bỏ qua theo chính sách. |
| D03 | BANK_TRANSFER | COMPANY | Hợp lệ | Có | Kiểm tra thông tin pháp nhân và tài khoản chuyển khoản. |
| D04 | CARD | COMPANY | Hợp lệ | Thiếu | Kiểm tra phụ thuộc địa chỉ khi giao tận nơi. |
| D05 | CASH | PERSONAL | Không áp dụng | Không cần nếu nhận tại cửa hàng | Kiểm tra loại giao nhận và trường không liên quan. |
| D06 | CARD | PERSONAL | Hợp lệ nhưng không áp dụng cho sản phẩm | Có | Mã tồn tại nhưng không thỏa điều kiện sản phẩm. |
| D07 | CARD | COMPANY | Hợp lệ | Có, mã số thuế thiếu | Vi phạm trường bắt buộc có điều kiện. |

Các dòng chỉ minh họa cấu trúc bộ dữ liệu. Giá trị và kỳ vọng phải theo chính sách thực tế của sản phẩm.

### 10.3. Đặt tên dữ liệu theo mục đích

Tên dữ liệu nên thể hiện trạng thái hoặc quy tắc đang kiểm tra, ví dụ:

- **valid_card_personal_order**.
- **company_order_missing_tax_id**.
- **date_range_end_before_start**.
- **booking_guest_count_over_capacity**.
- **duplicate_student_course_pair**.

Tránh tên như **data1**, **testA**, **invalid2** vì không giúp người khác hiểu lý do dữ liệu được tạo.

### 10.4. Cô lập và làm sạch

Mỗi test run nên có dữ liệu riêng hoặc cơ chế khóa phù hợp. Nếu nhiều test dùng cùng mã khách hàng, khóa học hoặc mã giảm giá, một test có thể thay đổi trạng thái khiến test khác thất bại.

Nên:

- Dùng ID duy nhất theo test run khi phù hợp.
- Seed dữ liệu bằng fixture có phiên bản.
- Lưu lại trạng thái ban đầu.
- Cleanup theo quan hệ phụ thuộc đúng thứ tự.
- Không xóa dữ liệu trước khi lưu bằng chứng của failure.
- Bảo vệ dữ liệu cá nhân và bí mật.

## 11. Ví dụ thực hành: đặt phòng khách sạn

Giả sử hệ thống cho phép khách đặt phòng theo ngày, số khách và loại phòng. Một số quy tắc:

- Ngày trả phòng phải sau ngày nhận phòng.
- Số khách ít nhất là 1 và không vượt sức chứa loại phòng.
- Loại phòng phải được mở bán trong toàn bộ khoảng ngày.
- Đặt phòng ở trạng thái **CONFIRMED** phải có mã xác nhận.
- Không được có hai đặt phòng xác nhận chiếm cùng một phòng trong khoảng thời gian giao nhau.
- Nếu phương thức thanh toán yêu cầu đặt cọc, số tiền đặt cọc phải đạt mức tối thiểu theo chính sách.

### 11.1. Xác định các quan hệ

| Quy tắc | Trường tham gia | Dạng ràng buộc |
| --- | --- | --- |
| Ngày trả sau ngày nhận | **checkInDate**, **checkOutDate** | Thứ tự thời gian |
| Số khách không vượt sức chứa | **guestCount**, **roomTypeId**, **maxOccupancy** | Quan hệ số lượng và tham chiếu |
| Loại phòng được mở bán | **roomTypeId**, **checkInDate**, **checkOutDate**, trạng thái phòng | Phụ thuộc thời gian và trạng thái |
| Đặt phòng xác nhận có mã | **bookingStatus**, **confirmationCode** | Bắt buộc có điều kiện |
| Không đặt trùng tài nguyên | **roomId**, khoảng ngày, **bookingStatus** | Ràng buộc liên bản ghi |
| Đặt cọc đạt tối thiểu | **paymentMethod**, **depositAmount**, **bookingTotal** | Phụ thuộc có điều kiện và tính toán |

### 11.2. Ca kiểm thử tiêu biểu

| ID | Dữ liệu | Kết quả mong đợi |
| --- | --- | --- |
| HT-01 | Ngày nhận 10/08, trả 12/08, 2 khách, sức chứa 2 | Chấp nhận nếu phòng còn trống. |
| HT-02 | Ngày nhận 10/08, trả 10/08 | Theo chính sách: từ chối nếu yêu cầu ít nhất một đêm. |
| HT-03 | 3 khách, sức chứa 2 | Từ chối; không giữ phòng. |
| HT-04 | Trạng thái **CONFIRMED**, thiếu mã xác nhận | Không được lưu trạng thái xác nhận thiếu dữ liệu bắt buộc. |
| HT-05 | Hai booking cùng phòng, khoảng ngày giao nhau | Tối đa một booking được xác nhận. |
| HT-06 | Thanh toán đặt cọc nhưng số tiền dưới mức tối thiểu | Từ chối xác nhận hoặc chuyển sang trạng thái chờ thanh toán theo quy tắc. |
| HT-07 | Đổi loại phòng làm sức chứa thấp hơn số khách | Cập nhật phải bị từ chối hoặc yêu cầu điều chỉnh số khách. |

### 11.3. Kiểm tra cập nhật

Đặt phòng ban đầu hợp lệ với 2 khách và phòng sức chứa 3. Người dùng đổi loại phòng sang phòng sức chứa 1. Từng trường đều có giá trị hợp lệ, nhưng tổ hợp mới không hợp lệ. Test phải xác minh hệ thống không lưu một đặt phòng xác nhận có 2 khách trong phòng sức chứa 1.

Nếu hệ thống hỗ trợ trạng thái nháp, có thể cho phép lưu bản nháp nhưng không được xác nhận. Đây là khác biệt về trạng thái cần được phản ánh trong test oracle.

## 12. Ví dụ thực hành: đơn hàng, khuyến mãi và thanh toán

Một đơn hàng có các trường:

- **quantity**, **unitPrice**, **lineTotal**;
- **subtotal**, **discount**, **tax**, **shippingFee**, **grandTotal**;
- **customerType**, **promotionCode**, **promotionStatus**;
- **paymentMethod**, **paymentStatus**, **capturedAmount**, **refundAmount**.

Các ràng buộc có thể gồm:

1. Số lượng phải dương và không vượt giới hạn mua.
2. **lineTotal** được tính theo số lượng, đơn giá và quy tắc làm tròn.
3. Giảm giá không vượt phần giá trị được phép giảm.
4. Mã khuyến mãi phải áp dụng cho loại khách, sản phẩm và thời hạn phù hợp.
5. Tổng tiền phải nhất quán với các thành phần.
6. Số tiền hoàn không vượt số tiền đã thu.
7. Trạng thái **REFUNDED** cần có dữ liệu hoàn tiền tương ứng.

### 12.1. Test data cho phép tính tổng

Chuẩn bị các ca:

- Một dòng hàng, không giảm giá.
- Nhiều dòng hàng, có giảm giá phần trăm.
- Giảm giá cố định bằng đúng giá trị được phép.
- Giảm giá lớn hơn phần được phép.
- Thuế và phí giao hàng bằng 0 hoặc khác 0.
- Số lượng lớn ở gần giới hạn.
- Giá có phần thập phân và quy tắc làm tròn.

Kiểm tra tổng cuối bằng công thức được duyệt, không lấy kết quả từ cùng hàm tính tổng của sản phẩm làm oracle duy nhất.

### 12.2. Test data cho mã khuyến mãi

| Điều kiện | Kỳ vọng |
| --- | --- |
| Mã còn hạn, đúng nhóm khách và đúng sản phẩm | Được áp dụng. |
| Mã hết hạn | Không được áp dụng. |
| Mã chỉ dành cho doanh nghiệp nhưng khách là cá nhân | Không được áp dụng. |
| Mã dành cho sản phẩm A nhưng đơn chỉ có sản phẩm B | Không được áp dụng. |
| Mã đạt điều kiện nhưng đơn dưới giá trị tối thiểu | Không được áp dụng. |
| Mã đã dùng hết lượt | Không được áp dụng hoặc phải xử lý cạnh tranh theo chính sách. |

### 12.3. Test data cho hoàn tiền

Kiểm tra:

- Hoàn toàn phần khi giao dịch đã thu đủ.
- Hoàn một phần hợp lệ.
- Hoàn bằng đúng số tiền còn có thể hoàn.
- Hoàn lớn hơn số tiền đã thu.
- Gửi lại yêu cầu hoàn cùng mã giao dịch.
- Hai yêu cầu hoàn đồng thời.
- Trạng thái thanh toán không cho phép hoàn.

Sau mỗi test, xác minh số tiền đã thu, số tiền đã hoàn, số tiền còn có thể hoàn và lịch sử giao dịch. Không chỉ kiểm tra thông báo trên giao diện.

## 13. Ghi nhận defect liên quan đến ràng buộc liên trường

Defect liên trường cần chỉ rõ tổ hợp dữ liệu gây lỗi. Một báo cáo chỉ ghi “validation không hoạt động” sẽ khiến nhóm khó tái hiện.

Thông tin nên có:

- ID và mô tả quy tắc nghiệp vụ.
- Các trường tham gia và giá trị cụ thể.
- Trạng thái đối tượng và vai trò người thực hiện.
- Dữ liệu tham chiếu liên quan.
- Thao tác tạo mới, cập nhật hoặc gửi đồng thời.
- Kết quả mong đợi và kết quả thực tế.
- Lớp phát hiện lỗi: UI, API, service, database hoặc tích hợp.
- Build, môi trường, cấu hình và dữ liệu ban đầu.
- Log, request/response, trace hoặc trạng thái database đã che dữ liệu nhạy cảm.
- Tác động và phạm vi các bản ghi có thể bị ảnh hưởng.

Ví dụ tiêu đề rõ: “API cho phép xác nhận booking khi guestCount vượt maxOccupancy sau khi đổi roomType”. Tiêu đề này chỉ ra hành vi, quan hệ trường và thời điểm thay đổi.

### 13.1. Phân biệt lỗi validation với lỗi tính toán

Nếu hệ thống chấp nhận một tổ hợp không hợp lệ, lỗi có thể nằm ở validation. Nếu hệ thống từ chối đúng nhưng tính sai số tiền hoặc số lượng, lỗi có thể nằm ở logic tính toán. Nếu dữ liệu tham chiếu bị cũ, lỗi có thể nằm ở đồng bộ hoặc cache. Cần dùng bằng chứng để xác định lớp gây ra failure.

### 13.2. Xác nhận bản sửa và hồi quy

Sau khi sửa một ràng buộc:

- Chạy lại ca đã phát hiện defect.
- Kiểm tra các giá trị hợp lệ sát biên để tránh chặn nhầm.
- Kiểm tra các trường phụ thuộc khác.
- Kiểm tra tạo mới và cập nhật một phần.
- Kiểm tra API trực tiếp, không chỉ giao diện.
- Kiểm tra dữ liệu hiện có nếu migration hoặc cleanup có liên quan.
- Kiểm tra đồng thời nếu ràng buộc liên bản ghi có thể bị race.

## 14. Những sai lầm thường gặp

- **Chỉ kiểm tra từng trường:** bỏ sót tổ hợp mâu thuẫn.
- **Không mô tả điều kiện áp dụng:** test từ chối dữ liệu hợp lệ hoặc chấp nhận dữ liệu sai.
- **Không kiểm tra trường phụ thuộc:** đổi phương thức hoặc loại đối tượng nhưng giữ dữ liệu cũ.
- **Chỉ kiểm tra giao diện:** API vẫn nhận dữ liệu không hợp lệ.
- **Không kiểm tra cập nhật một phần:** trường mới hợp lệ nhưng object sau cập nhật không hợp lệ.
- **Bỏ qua ràng buộc liên bản ghi:** hai request đồng thời cùng vượt qua kiểm tra riêng.
- **Không xác định quy tắc null và trường bị bỏ qua:** nhầm lẫn giữa null, rỗng, không gửi và giá trị mặc định.
- **Không kiểm tra giá trị biên:** lỗi dùng sai toán tử so sánh, làm tròn hoặc lệch thời gian.
- **Dùng dữ liệu phụ thuộc lẫn nhau:** test bị ảnh hưởng bởi trạng thái của ca trước.
- **Chỉ kiểm tra thông báo lỗi:** không xác minh dữ liệu hoặc tài nguyên không bị thay đổi.
- **Tạo tổ hợp quá lớn không có ưu tiên:** tốn thời gian nhưng không tăng bằng chứng ở vùng rủi ro.
- **Không kiểm tra dữ liệu lịch sử:** thay đổi danh mục làm bản ghi cũ trở nên khó đọc hoặc sai ý nghĩa.

## 15. Checklist thiết kế test data cho ràng buộc liên trường

### Phân tích quy tắc

- [ ] Đã xác định tất cả trường tham gia và ý nghĩa của chúng.
- [ ] Đã phân biệt ràng buộc đơn trường, liên trường, liên bản ghi và liên hệ thống.
- [ ] Đã xác định điều kiện, trạng thái và vai trò ảnh hưởng.
- [ ] Đã làm rõ null, rỗng, trường bị bỏ qua và giá trị mặc định.
- [ ] Đã xác định hành vi khi một hoặc nhiều ràng buộc bị vi phạm.

### Thiết kế dữ liệu

- [ ] Có tổ hợp hợp lệ thông thường và hợp lệ ở biên.
- [ ] Có dữ liệu vi phạm riêng từng ràng buộc.
- [ ] Có tổ hợp vi phạm nhiều ràng buộc khi cần kiểm tra ưu tiên lỗi.
- [ ] Có dữ liệu tham chiếu không tồn tại, không thuộc phạm vi hoặc đã vô hiệu hóa.
- [ ] Có dữ liệu trạng thái và quyền khác nhau.
- [ ] Có dữ liệu cho cập nhật một phần và thay đổi điều kiện.
- [ ] Có dữ liệu cho thao tác đồng thời nếu liên quan.

### Thực thi và bằng chứng

- [ ] Kiểm tra ở đúng các lớp UI, API, nghiệp vụ và lưu trữ theo phạm vi.
- [ ] Xác minh trạng thái, dữ liệu và side effect sau cả thành công lẫn thất bại.
- [ ] Dữ liệu có thể tạo lại, cô lập và cleanup an toàn.
- [ ] Mỗi ca có oracle rõ và liên kết với quy tắc.
- [ ] Phạm vi chưa kiểm tra và rủi ro tồn dư được ghi nhận.

## Kết luận

Quan hệ giữa nhiều trường dữ liệu quyết định một tổ hợp có hợp lệ trong bối cảnh nghiệp vụ hay không. Một giá trị có thể đúng riêng lẻ nhưng sai khi kết hợp với ngày tháng, trạng thái, phương thức, quyền, dữ liệu tham chiếu hoặc các bản ghi khác. Người kiểm thử cần chuyển quy tắc thành ràng buộc có thể kiểm chứng, tạo dữ liệu hợp lệ và không hợp lệ có chủ đích, kiểm tra cả tạo mới lẫn cập nhật, đồng thời xác minh tính nhất quán giữa giao diện, API, nghiệp vụ và cơ sở dữ liệu. Phân vùng tương đương, giá trị biên, bảng quyết định, pairwise và ưu tiên theo rủi ro giúp chọn tổ hợp hiệu quả. Bằng chứng phải cho thấy không chỉ phản hồi mà cả trạng thái và side effect sau xử lý, để defect liên trường có thể được tái hiện và sửa một cách đáng tin cậy.
