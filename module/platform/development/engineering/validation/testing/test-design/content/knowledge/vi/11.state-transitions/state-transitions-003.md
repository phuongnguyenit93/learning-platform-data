# Guard, hành động và kết quả của một chuyển tiếp

Kiểm thử chuyển trạng thái (state transition testing) xác minh hệ thống phản ứng đúng khi một sự kiện xảy ra trong một trạng thái nhất định. Mỗi chuyển tiếp cần làm rõ trạng thái nguồn, sự kiện kích hoạt, điều kiện bảo vệ (guard), hành động được thực hiện và trạng thái hoặc kết quả sau xử lý.

Ba thành phần guard, hành động và kết quả có quan hệ chặt chẽ nhưng không thể thay thế cho nhau:

- **Guard** quyết định chuyển tiếp có được phép xảy ra trong điều kiện hiện tại hay không.
- **Hành động (action)** mô tả công việc hệ thống thực hiện khi chuyển tiếp được chấp nhận.
- **Kết quả (result)** là trạng thái mới và những phản hồi, dữ liệu hoặc tác động có thể quan sát sau khi xử lý.

Một test case chỉ kiểm tra trạng thái cuối có thể bỏ sót việc hệ thống thực hiện sai hành động. Ngược lại, chỉ kiểm tra thông báo thành công cũng chưa chứng minh trạng thái đã được cập nhật đúng. Vì vậy, cần thiết kế kiểm thử để xác minh cả điều kiện cho phép, hành động và kết quả của chuyển tiếp.

## 1. Cấu trúc của một chuyển tiếp trạng thái

Một chuyển tiếp thường được mô tả bằng quan hệ:

\[
T = (S_{source}, E, G, A, S_{target}, R)
\]

Trong đó:

- \(S_{source}\): trạng thái hiện tại trước khi xử lý.
- \(E\): sự kiện hoặc lệnh kích hoạt.
- \(G\): guard, tức điều kiện cần thỏa mãn để cho phép chuyển tiếp.
- \(A\): hành động được thực hiện khi chuyển tiếp được chấp nhận.
- \(S_{target}\): trạng thái đích sau khi xử lý thành công.
- \(R\): kết quả quan sát được, bao gồm phản hồi, dữ liệu và tác động liên quan.

Ví dụ, đơn hàng đang ở trạng thái Chờ thanh toán. Khi hệ thống nhận sự kiện Xác nhận thanh toán, chuyển tiếp chỉ được phép nếu giao dịch đã được xác minh và số tiền nhận đủ. Nếu guard đạt, hệ thống ghi nhận thanh toán và chuyển đơn hàng sang Đã thanh toán. Nếu guard không đạt, đơn hàng giữ nguyên trạng thái và trả kết quả từ chối hoặc chờ xử lý theo quy tắc.

### 1.1. Trạng thái nguồn và sự kiện

Trạng thái nguồn xác định bối cảnh mà sự kiện được xử lý. Cùng một sự kiện có thể hợp lệ ở trạng thái này nhưng không hợp lệ ở trạng thái khác.

Ví dụ:

- Sự kiện Xác nhận thanh toán hợp lệ khi đơn hàng đang Chờ thanh toán.
- Sự kiện Xác nhận thanh toán có thể bị từ chối khi đơn hàng đã Hủy.
- Sự kiện Bắt đầu giao hàng chỉ hợp lệ khi đơn hàng đã được chuẩn bị và bàn giao cho đơn vị vận chuyển.

Khi thiết kế test, hãy xác định rõ trạng thái ban đầu và cách tạo trạng thái đó. Không nên chỉ ghi “đơn hàng hợp lệ” vì thông tin này không cho biết hệ thống đang ở trạng thái nào trước khi nhận sự kiện.

### 1.2. Guard là điều kiện bảo vệ chuyển tiếp

Guard là biểu thức điều kiện được đánh giá tại thời điểm xử lý sự kiện. Guard trả lời câu hỏi: “Trong trạng thái và dữ liệu hiện tại, chuyển tiếp này có được phép không?”

Guard có thể kiểm tra:

- Trạng thái hiện tại có đúng trạng thái nguồn không.
- Người thực hiện có quyền cần thiết không.
- Dữ liệu đã đủ hoặc hợp lệ chưa.
- Giao dịch có được xác minh không.
- Thời hạn hoặc ngưỡng nghiệp vụ có được đáp ứng không.
- Tài nguyên còn đủ, ví dụ còn chỗ, còn hàng hoặc còn hạn mức không.
- Các bước bắt buộc trước đó đã hoàn thành chưa.

Ví dụ guard cho xác nhận thanh toán:

\[
G = \text{paymentVerified} \land
(\text{paidAmount} \geq \text{orderAmount})
\]

Biểu thức này chỉ là ví dụ. Quy tắc thật cần xác định cách xử lý thanh toán thừa, thanh toán thiếu, phí, tiền tệ, hoàn tiền và sai lệch làm tròn.

Guard nên được đánh giá dựa trên dữ liệu có thẩm quyền và tại thời điểm phù hợp. Nếu hệ thống kiểm tra guard quá sớm rồi mới cập nhật trạng thái, dữ liệu có thể thay đổi giữa hai thời điểm và tạo ra chuyển tiếp không hợp lệ.

### 1.3. Hành động là công việc thực hiện khi guard đạt

Hành động (action) là tác động của hệ thống sau khi điều kiện chuyển tiếp được thỏa mãn. Ví dụ:

- Cập nhật trạng thái đơn hàng.
- Ghi nhận thời điểm thanh toán.
- Trừ số lượng tồn kho.
- Tạo bản ghi giao hàng.
- Gửi thông báo xác nhận.
- Phát sự kiện cho một dịch vụ khác.

Cần phân biệt hành động nội bộ và tác động bên ngoài. Cập nhật trạng thái trong cơ sở dữ liệu là hành động nội bộ; gửi email hoặc gọi dịch vụ thanh toán là tác động ra bên ngoài. Các tác động này có thể có cơ chế thành công, thất bại và thử lại khác nhau.

Test case cần nêu hành động nào phải xảy ra, hành động nào không được xảy ra và hành động nào chỉ được thực hiện khi có điều kiện bổ sung. Nếu guard không đạt, các hành động chỉ dành cho chuyển tiếp thành công thường không được thực hiện.

### 1.4. Kết quả là trạng thái và phản hồi sau xử lý

Kết quả (result) không chỉ là thông báo trên giao diện. Tùy yêu cầu, kết quả có thể gồm:

- Trạng thái đích của đối tượng.
- Giá trị dữ liệu được tạo hoặc cập nhật.
- Phản hồi API hoặc thông báo cho người dùng.
- Bản ghi lịch sử hoặc nhật ký nghiệp vụ.
- Sự kiện được phát ra hoặc tác động đến hệ thống liên quan.
- Trạng thái giữ nguyên khi chuyển tiếp bị từ chối.

Một kết quả mong đợi tốt phải có thể quan sát và đánh giá. Ví dụ “thanh toán thành công” nên được cụ thể hóa bằng trạng thái đơn hàng, mã giao dịch, số tiền đã ghi nhận và phản hồi tương ứng theo hợp đồng.

## 2. Ví dụ mô hình chuyển trạng thái đơn hàng

Giả sử hệ thống quản lý đơn hàng có luồng chính:

~~~text
Nháp
  |
  | Gửi đơn [thông tin hợp lệ]
  v
Chờ thanh toán
  |
  | Xác nhận thanh toán [giao dịch hợp lệ, đủ tiền]
  v
Đã thanh toán
  |
  | Bắt đầu chuẩn bị [đã giữ đủ hàng]
  v
Đang chuẩn bị
  |
  | Bàn giao vận chuyển [đã tạo vận đơn]
  v
Đang giao
  |
  | Xác nhận giao hàng [có bằng chứng giao]
  v
Hoàn tất
~~~

Một số chuyển tiếp khác có thể được định nghĩa, chẳng hạn hủy đơn trước khi chuẩn bị hoặc xử lý thanh toán thất bại. Chúng phải dựa trên quy tắc nghiệp vụ thực tế.

### 2.1. Bảng chuyển tiếp

| Trạng thái nguồn | Sự kiện | Guard | Hành động | Trạng thái đích |
|---|---|---|---|---|
| Nháp | Gửi đơn | Thông tin giao hàng và sản phẩm hợp lệ | Tạo mã đơn, lưu đơn | Chờ thanh toán |
| Chờ thanh toán | Xác nhận thanh toán | Giao dịch hợp lệ và đủ tiền | Ghi nhận thanh toán | Đã thanh toán |
| Đã thanh toán | Bắt đầu chuẩn bị | Đã giữ đủ hàng | Tạo yêu cầu lấy hàng | Đang chuẩn bị |
| Đang chuẩn bị | Bàn giao vận chuyển | Có vận đơn hợp lệ | Ghi nhận đơn vị vận chuyển | Đang giao |
| Đang giao | Xác nhận giao hàng | Có bằng chứng giao hợp lệ | Ghi nhận thời điểm giao | Hoàn tất |

Bảng này là mô hình giả định. Một hệ thống thực tế có thể có trạng thái Chờ xác minh, Thanh toán một phần, Đang hoàn tiền hoặc Giao hàng thất bại. Không nên đưa thêm trạng thái vào test chỉ vì chúng thường xuất hiện trong các hệ thống khác.

### 2.2. Mô tả một chuyển tiếp theo đủ thành phần

Xét chuyển tiếp Chờ thanh toán → Đã thanh toán:

| Thành phần | Định nghĩa minh họa |
|---|---|
| Trạng thái nguồn | Chờ thanh toán |
| Sự kiện | Xác nhận thanh toán |
| Guard | Giao dịch thuộc đúng đơn hàng, đã được xác minh và số tiền đáp ứng quy tắc thanh toán |
| Hành động | Ghi nhận giao dịch, thời điểm thanh toán và thông tin tham chiếu |
| Trạng thái đích | Đã thanh toán |
| Kết quả | Đơn hàng có trạng thái Đã thanh toán; phản hồi xác nhận được trả về; lịch sử giao dịch được ghi nhận |

Việc tách thành phần giúp xác định mục tiêu test rõ ràng. Nếu giao dịch không được xác minh, guard không đạt. Nếu guard đạt nhưng bản ghi giao dịch không được lưu, lỗi nằm ở hành động. Nếu dữ liệu được lưu nhưng trạng thái đơn hàng không đổi, kết quả chuyển tiếp chưa đúng.

## 3. Thiết kế test cho guard đạt và không đạt

Với mỗi guard, cần kiểm tra ít nhất hai hướng: điều kiện đạt và điều kiện không đạt. Nếu guard gồm nhiều điều kiện độc lập, hãy xem xét kiểm tra từng điều kiện và các tổ hợp có ảnh hưởng đến hành vi.

### 3.1. Guard đơn điều kiện

Giả sử chuyển tiếp bắt đầu chuẩn bị chỉ được phép khi kho đã giữ đủ hàng.

| Test case | Trạng thái nguồn | Hàng đã giữ đủ? | Sự kiện | Kết quả mong đợi |
|---|---|---|---|---|
| TC-GUARD-01 | Đã thanh toán | Có | Bắt đầu chuẩn bị | Chấp nhận chuyển tiếp |
| TC-GUARD-02 | Đã thanh toán | Không | Bắt đầu chuẩn bị | Từ chối; giữ nguyên trạng thái |

Với trường hợp guard không đạt, hãy xác minh:

- Trạng thái vẫn là Đã thanh toán.
- Không tạo tác vụ chuẩn bị nếu hành động chỉ dành cho chuyển tiếp thành công.
- Số lượng hàng đã giữ không bị trừ thêm.
- Phản hồi nêu đúng nguyên nhân hoặc mã lỗi theo đặc tả.

### 3.2. Guard gồm nhiều điều kiện

Giả sử xác nhận thanh toán cần thỏa mãn:

1. Giao dịch đã được xác minh.
2. Giao dịch thuộc đúng đơn hàng.
3. Số tiền đã thanh toán bằng hoặc lớn hơn số tiền phải trả theo quy tắc.
4. Giao dịch chưa được ghi nhận trước đó.

Có thể lập bảng kiểm tra từng điều kiện:

| Test case | Đã xác minh? | Đúng đơn hàng? | Đủ tiền? | Chưa ghi nhận? | Kết quả |
|---|---|---|---|---|---|
| TC-GUARD-03 | Có | Có | Có | Có | Chấp nhận |
| TC-GUARD-04 | Không | Có | Có | Có | Từ chối |
| TC-GUARD-05 | Có | Không | Có | Có | Từ chối |
| TC-GUARD-06 | Có | Có | Không | Có | Từ chối hoặc chờ thanh toán bổ sung theo yêu cầu |
| TC-GUARD-07 | Có | Có | Có | Không | Xử lý lặp theo quy tắc idempotency |

Bảng này cho thấy một guard có thể cần nhiều test case. Khi một điều kiện không đạt, các điều kiện còn lại nên được giữ ở trạng thái đạt nếu mục tiêu là cô lập nguyên nhân. Nếu cần kiểm tra thứ tự ưu tiên lỗi hoặc trường hợp nhiều điều kiện cùng sai, hãy tạo test riêng.

### 3.3. Guard có giá trị biên

Nếu guard phụ thuộc vào ngưỡng, cần kết hợp phân tích giá trị biên. Ví dụ, giao dịch chỉ được xác nhận khi số tiền nhận ít nhất bằng số tiền phải trả.

Giả sử số tiền phải trả là 500.000 VND:

| Test case | Số tiền nhận | Guard đủ tiền? | Kết quả mong đợi |
|---|---:|---|---|
| TC-GUARD-08 | 499.999 VND | Không | Không chuyển sang Đã thanh toán |
| TC-GUARD-09 | 500.000 VND | Có | Chuyển sang Đã thanh toán nếu các guard khác đạt |
| TC-GUARD-10 | 500.001 VND | Có | Xử lý theo quy tắc thanh toán thừa đã xác nhận |

Không tự giả định thanh toán thừa luôn được chấp nhận hoặc tự động hoàn lại. Quy tắc có thể cho phép, từ chối hoặc chuyển sang trạng thái chờ xử lý.

## 4. Kiểm thử hành động của chuyển tiếp

Khi guard đạt, hệ thống phải thực hiện đúng các hành động được quy định. Việc chuyển sang trạng thái đích không chứng minh tất cả hành động đã hoàn tất.

Ví dụ, khi chuyển đơn hàng từ Chờ thanh toán sang Đã thanh toán, có thể cần:

- Lưu thông tin giao dịch.
- Ghi số tiền đã nhận.
- Cập nhật trạng thái đơn hàng.
- Ghi lịch sử thay đổi.
- Phát sự kiện thanh toán thành công.

Hãy xác định hành động nào thuộc cùng một giao dịch nghiệp vụ và hành động nào được xử lý bất đồng bộ.

### 4.1. Xác minh hành động phải xảy ra

Với từng hành động, xác định nguồn bằng chứng phù hợp:

| Hành động | Bằng chứng có thể dùng |
|---|---|
| Cập nhật trạng thái | Bản ghi đơn hàng hoặc phản hồi đọc trạng thái |
| Ghi giao dịch | Mã giao dịch và bản ghi tương ứng |
| Ghi lịch sử | Sự kiện lịch sử có đúng trạng thái nguồn, đích và thời điểm |
| Phát thông báo | Bản ghi gửi hoặc kết quả từ dịch vụ thông báo |
| Trừ tồn kho | Số lượng tồn sau thao tác và bản ghi biến động kho |

Không phải mọi hệ thống đều cho phép kiểm tra trực tiếp cơ sở dữ liệu. Có thể dùng API, giao diện quản trị, log hoặc sự kiện quan sát được theo quyền truy cập của nhóm kiểm thử.

### 4.2. Xác minh hành động không được xảy ra

Với guard không đạt hoặc sự kiện không hợp lệ, cần kiểm tra các tác động không được phép:

- Không thay đổi trạng thái.
- Không tạo bản ghi nghiệp vụ thành công.
- Không trừ tiền hoặc tồn kho.
- Không phát thông báo thành công.
- Không tạo tác vụ ở bước tiếp theo.

Đây là kiểm tra phủ định (negative assertion). Nếu chỉ xác minh phản hồi lỗi mà không kiểm tra dữ liệu, hệ thống vẫn có thể trả lỗi nhưng đã thực hiện một phần hành động sai.

### 4.3. Hành động có thể thất bại

Một chuyển tiếp có thể có guard đạt nhưng hành động thất bại. Ví dụ, giao dịch đã được xác minh nhưng dịch vụ lưu đơn tạm thời không khả dụng.

Cần xác định quy tắc xử lý:

- Toàn bộ chuyển tiếp có được rollback không?
- Trạng thái nguồn có được giữ nguyên không?
- Có trạng thái trung gian như Đang xử lý không?
- Hệ thống có thử lại tự động không?
- Người dùng có thể gửi lại sự kiện không?
- Làm sao tránh thực hiện hành động hai lần?

Không tự suy đoán rằng mọi hành động đều nguyên tử. Với tác động bên ngoài như gửi email hoặc gọi dịch vụ vận chuyển, việc rollback hoàn toàn có thể không khả thi. Test case phải dựa trên cơ chế bù trừ, retry hoặc trạng thái xử lý đã được thiết kế.

## 5. Kiểm thử kết quả của chuyển tiếp

Kết quả của chuyển tiếp cần được kiểm tra ở nhiều lớp:

1. **Trạng thái:** đối tượng có chuyển sang đúng trạng thái đích không?
2. **Dữ liệu:** các trường liên quan có được cập nhật chính xác không?
3. **Phản hồi:** giao diện hoặc API có trả kết quả đúng không?
4. **Lịch sử:** hệ thống có lưu đúng sự kiện và thông tin chuyển đổi không?
5. **Tác động liên quan:** thông báo, tồn kho, giao dịch hoặc hệ thống tích hợp có được xử lý đúng không?

Ví dụ, sau khi đơn hàng chuyển sang Đang giao:

- Trạng thái đơn hàng phải là Đang giao.
- Mã vận đơn phải được liên kết với đúng đơn hàng.
- Đơn vị vận chuyển phải được ghi nhận.
- Lịch sử phải có chuyển tiếp từ Đang chuẩn bị sang Đang giao.
- Thông báo cho khách hàng chỉ được gửi theo điều kiện đã quy định.

### 5.1. Kết quả thành công và kết quả bị từ chối

Một chuyển tiếp thường có ít nhất hai nhóm kết quả:

| Trường hợp | Trạng thái sau xử lý | Hành động | Phản hồi |
|---|---|---|---|
| Guard đạt và hành động thành công | Trạng thái đích | Thực hiện đầy đủ hành động | Thành công |
| Guard không đạt | Giữ trạng thái nguồn | Không thực hiện hành động thành công | Từ chối hoặc chờ theo quy tắc |
| Sự kiện không hợp lệ ở trạng thái hiện tại | Giữ trạng thái nguồn | Không thực hiện hành động chuyển tiếp | Từ chối chuyển trạng thái |
| Hành động thất bại | Theo cơ chế lỗi đã thiết kế | Rollback, retry hoặc bù trừ | Lỗi hoặc đang xử lý |

Các kết quả cụ thể phải được đặc tả. Ví dụ, khi thanh toán thiếu, hệ thống có thể giữ trạng thái Chờ thanh toán hoặc chuyển sang Thanh toán một phần. Test case cần dùng kết quả đã được xác nhận.

## 6. Kiểm thử chuyển tiếp không hợp lệ

Một sự kiện có thể hợp lệ về mặt cú pháp nhưng không được phép ở trạng thái hiện tại. Ví dụ, yêu cầu hoàn tất đơn hàng khi đơn vẫn đang Chờ thanh toán.

Cần kiểm tra các nhóm sau:

- Sự kiện không được phép trong trạng thái nguồn.
- Sự kiện đúng nhưng guard không đạt.
- Sự kiện đến sai thứ tự.
- Sự kiện đến sau khi đối tượng đã ở trạng thái kết thúc.
- Sự kiện gửi lặp.
- Sự kiện đến trễ hoặc đến sau khi trạng thái đã thay đổi.

Ví dụ:

| Trạng thái hiện tại | Sự kiện | Có chuyển tiếp hợp lệ? | Kết quả mong đợi |
|---|---|---|---|
| Nháp | Xác nhận giao hàng | Không | Từ chối, giữ Nháp |
| Chờ thanh toán | Bắt đầu giao hàng | Không | Từ chối, giữ Chờ thanh toán |
| Đang giao | Xác nhận giao hàng | Có nếu đủ bằng chứng | Chuyển Hoàn tất |
| Hoàn tất | Bắt đầu chuẩn bị | Không | Từ chối, giữ Hoàn tất |
| Đã hủy | Xác nhận thanh toán | Theo quy tắc hoàn/đối soát | Xử lý theo trạng thái và chính sách đã định nghĩa |

Trường hợp cuối cần đặc biệt rõ: nếu thanh toán đến sau khi đơn đã hủy, hệ thống có thể cần ghi nhận giao dịch và hoàn tiền thay vì bỏ qua. Không được dùng một kết quả mặc định khi nghiệp vụ có quy tắc đối soát riêng.

## 7. Tính lặp lại và xử lý sự kiện trùng

Trong hệ thống phân tán, cùng một sự kiện có thể được gửi nhiều lần do timeout, retry hoặc thông điệp được phát lại. Hệ thống cần có quy tắc rõ về việc xử lý lặp.

Một số mô hình phổ biến:

- **Idempotent:** xử lý cùng một yêu cầu nhiều lần có hiệu ứng nghiệp vụ tương đương một lần.
- **Reject duplicate:** từ chối sự kiện đã được xử lý và trả lỗi hoặc kết quả trùng.
- **Return prior result:** trả lại kết quả đã ghi nhận mà không thực hiện lại hành động.
- **Compensating action:** thực hiện hành động bù nếu sự kiện trùng đã tạo ra tác động không thể đảo ngược.

Ví dụ, một sự kiện Xác nhận thanh toán được gửi hai lần. Test case cần kiểm tra:

- Đơn hàng chỉ chuyển trạng thái một lần.
- Không ghi nhận thanh toán hai lần.
- Không phát hai thông báo thành công nếu nghiệp vụ yêu cầu chỉ một thông báo.
- Lần gửi lại nhận kết quả đúng theo hợp đồng.
- Lịch sử có thể nhận diện sự kiện trùng mà không làm sai dữ liệu.

Không nên mặc định tất cả hệ thống phải trả cùng một mã phản hồi khi nhận sự kiện trùng. Điều cần kiểm tra là hành vi đã được quy định và không tạo tác động nghiệp vụ ngoài ý muốn.

## 8. Kiểm thử chuyển tiếp đồng thời

Hai sự kiện có thể đến gần như cùng lúc và cùng cố gắng thay đổi một đối tượng. Ví dụ, hai nhân viên cùng xác nhận hủy một đơn hoặc một sự kiện giao hàng đến trong khi đơn đang được cập nhật.

Cần xác định hệ thống xử lý theo cơ chế nào: khóa, kiểm soát phiên bản, cập nhật có điều kiện, hàng đợi tuần tự hoặc cơ chế khác.

Các tình huống nên xem xét:

- Hai sự kiện giống nhau đến đồng thời.
- Hai sự kiện khác nhau cùng xuất phát từ một trạng thái.
- Sự kiện hợp lệ và sự kiện không hợp lệ đến đồng thời.
- Sự kiện đến khi guard vừa thay đổi do thao tác khác.
- Một hành động thành công nhưng phản hồi bị timeout, khiến bên gọi gửi lại.

Ví dụ, đơn hàng đang Chờ thanh toán. Hai request cùng xác nhận thanh toán với cùng mã giao dịch. Hệ thống cần bảo đảm chỉ một lần ghi nhận giao dịch và một lần chuyển trạng thái có hiệu lực.

Khi kiểm thử đồng thời, hãy ghi rõ số lượng request, cách đồng bộ thời điểm gửi, trạng thái ban đầu và tiêu chí kiểm tra sau khi tất cả request hoàn tất. Chỉ gửi hai request gần nhau bằng thao tác thủ công chưa chắc tạo được tình huống đồng thời có thể lặp lại.

## 9. Viết test case cho một chuyển tiếp

Một test case chuyển trạng thái nên bao gồm:

| Thành phần | Nội dung |
|---|---|
| Test case ID | Mã duy nhất |
| Requirement ID | Yêu cầu hoặc quy tắc nguồn |
| Transition ID | Mã chuyển tiếp |
| Trạng thái nguồn | Trạng thái trước khi gửi sự kiện |
| Sự kiện | Lệnh hoặc sự kiện kích hoạt |
| Guard | Điều kiện cần đạt hoặc điều kiện cố ý làm sai |
| Tiền điều kiện | Dữ liệu, quyền và trạng thái ban đầu |
| Hành động cần xác minh | Các tác động phải xảy ra hoặc không được xảy ra |
| Trạng thái đích | Trạng thái sau xử lý |
| Kết quả mong đợi | Phản hồi, dữ liệu, lịch sử và tác động liên quan |
| Bằng chứng | API, giao diện, log, sự kiện hoặc dữ liệu quan sát |

### 9.1. Ví dụ test case thành công

**TC-TRANS-01 — Xác nhận thanh toán hợp lệ**

- **Yêu cầu liên quan:** Đơn hàng chuyển sang Đã thanh toán khi giao dịch được xác minh và số tiền nhận đủ.
- **Transition ID:** ORDER-PAY-01.
- **Trạng thái nguồn:** Chờ thanh toán.
- **Sự kiện:** Xác nhận thanh toán.
- **Guard:** Giao dịch hợp lệ, thuộc đúng đơn hàng, đủ tiền và chưa được ghi nhận.
- **Tiền điều kiện:** Đơn hàng đang Chờ thanh toán; mã giao dịch chưa được dùng; tài khoản hoặc dịch vụ thanh toán có thể xác minh giao dịch.
- **Dữ liệu:** Số tiền phải trả 500.000 VND; số tiền nhận 500.000 VND; mã giao dịch duy nhất.
- **Bước thực hiện:** Gửi sự kiện xác nhận thanh toán cho đơn hàng.
- **Kết quả mong đợi:** Đơn hàng chuyển sang Đã thanh toán; giao dịch được ghi nhận đúng một lần; số tiền nhận là 500.000 VND; lịch sử ghi nhận chuyển tiếp từ Chờ thanh toán sang Đã thanh toán; phản hồi thành công được trả về.

### 9.2. Ví dụ test case guard không đạt

**TC-TRANS-02 — Từ chối xác nhận khi thanh toán thiếu**

- **Yêu cầu liên quan:** Chỉ xác nhận thanh toán khi số tiền nhận đáp ứng số tiền phải trả.
- **Transition ID:** ORDER-PAY-01.
- **Trạng thái nguồn:** Chờ thanh toán.
- **Sự kiện:** Xác nhận thanh toán.
- **Guard:** Không đạt vì số tiền nhận thấp hơn số tiền phải trả.
- **Tiền điều kiện:** Đơn hàng đang Chờ thanh toán; giao dịch đã xác minh và thuộc đúng đơn hàng.
- **Dữ liệu:** Số tiền phải trả 500.000 VND; số tiền nhận 499.999 VND.
- **Bước thực hiện:** Gửi sự kiện xác nhận thanh toán.
- **Kết quả mong đợi:** Hệ thống không chuyển đơn hàng sang Đã thanh toán; trạng thái giữ Chờ thanh toán hoặc chuyển sang trạng thái thanh toán một phần nếu đó là quy tắc đã xác nhận; không ghi nhận đủ tiền; phản hồi nêu đúng kết quả theo hợp đồng.

Hai test case này cùng kiểm tra một Transition ID nhưng đi qua hai nhánh guard khác nhau. Nếu nghiệp vụ hỗ trợ thanh toán một phần, cần có thêm test case riêng cho trạng thái và hành động tương ứng.

## 10. Ma trận bao phủ chuyển tiếp

Để biết bộ test đã kiểm tra đủ mô hình chưa, hãy lập ma trận liên kết chuyển tiếp với test case.

| Transition ID | Trạng thái nguồn | Sự kiện | Guard đạt | Guard không đạt | Test case |
|---|---|---|---|---|---|
| ORDER-SUBMIT-01 | Nháp | Gửi đơn | Có | Có | TC-TRANS-10, 11 |
| ORDER-PAY-01 | Chờ thanh toán | Xác nhận thanh toán | Có | Có | TC-TRANS-01, 02 |
| ORDER-PREP-01 | Đã thanh toán | Bắt đầu chuẩn bị | Có | Có | TC-TRANS-12, 13 |
| ORDER-SHIP-01 | Đang chuẩn bị | Bàn giao vận chuyển | Có | Có | TC-TRANS-14, 15 |
| ORDER-DONE-01 | Đang giao | Xác nhận giao hàng | Có | Có | TC-TRANS-16, 17 |

Bảng này là ví dụ về cách tổ chức truy vết. Trong dự án thực tế, mỗi hàng cần liên kết đến test case thực sự tồn tại. Không ghi “Có” ở cột bao phủ nếu chưa có test case kiểm tra nhánh tương ứng.

Có thể theo dõi nhiều mức bao phủ:

- **State coverage:** các trạng thái trong phạm vi đã được đưa vào ít nhất một test.
- **Transition coverage:** các chuyển tiếp hợp lệ đã được thực thi ít nhất một lần.
- **Guard outcome coverage:** mỗi guard quan trọng đã được kiểm tra cả khi đạt và không đạt.
- **Transition outcome coverage:** kết quả thành công, bị từ chối và lỗi hành động đã được kiểm tra khi thuộc phạm vi.
- **Transition pair coverage:** các cặp chuyển tiếp liên tiếp đã được kiểm tra, hữu ích khi một chuyển tiếp phụ thuộc vào lịch sử trước đó.

Bao phủ trạng thái không đồng nghĩa với bao phủ chuyển tiếp. Một test có thể đi qua tất cả trạng thái nhưng bỏ qua một số đường chuyển tiếp hợp lệ hoặc nhánh guard. Hãy chọn mức bao phủ phù hợp với rủi ro và mục tiêu kiểm thử.

## 11. Quy trình thiết kế test cho guard, hành động và kết quả

Có thể thực hiện theo quy trình sau:

1. **Chọn chuyển tiếp:** xác định ID và yêu cầu nguồn.
2. **Xác định trạng thái nguồn và sự kiện:** mô tả cách tạo trạng thái ban đầu và lệnh kích hoạt.
3. **Phân tích guard:** tách các điều kiện thành phần, xác định dữ liệu và thời điểm đánh giá.
4. **Chọn nhánh guard:** tạo trường hợp guard đạt, từng điều kiện không đạt và các tổ hợp quan trọng.
5. **Liệt kê hành động:** xác định tác động phải xảy ra, không được xảy ra và điều kiện thực hiện.
6. **Xác định kết quả:** nêu trạng thái đích, phản hồi, dữ liệu, lịch sử và tác động liên quan.
7. **Xem xét lỗi và lặp:** đánh giá hành động thất bại, retry, sự kiện trùng và thao tác đồng thời.
8. **Viết test case:** ghi tiền điều kiện, dữ liệu, bước thực hiện và kết quả đo được.
9. **Thiết lập truy vết:** liên kết test case với Transition ID, guard, hành động và yêu cầu.
10. **Rà soát bao phủ:** tìm trạng thái, chuyển tiếp hoặc nhánh guard chưa có test.

### Checklist rà soát

- Trạng thái nguồn có được tạo chính xác và tái hiện được không?
- Sự kiện kích hoạt có đúng loại và đúng đối tượng không?
- Mỗi guard quan trọng đã có trường hợp đạt và không đạt chưa?
- Giá trị biên của guard đã được xem xét chưa?
- Hành động thành công có được xác minh đầy đủ không?
- Guard không đạt có ngăn các hành động không được phép không?
- Trạng thái đích và dữ liệu sau xử lý có chính xác không?
- Đã kiểm tra hành động thất bại, gửi lặp hoặc đồng thời khi cần chưa?
- Test case có liên kết đến yêu cầu và Transition ID không?
- Ma trận bao phủ phản ánh test case thực tế đã thiết kế hoặc thực thi chưa?

## 12. Những sai sót thường gặp

**Chỉ kiểm tra trạng thái đích:** Đơn hàng có thể chuyển sang Đã thanh toán nhưng giao dịch không được ghi nhận đúng. Hãy xác minh cả hành động và dữ liệu liên quan.

**Gộp guard thành một điều kiện chung:** Khi test chỉ có trường hợp mọi điều kiện đều đạt và một trường hợp tất cả đều sai, nhóm khó biết guard thành phần nào hoạt động sai. Hãy tách các điều kiện độc lập và kiểm tra có chủ đích.

**Không kiểm tra guard không đạt:** Luồng thành công không chứng minh hệ thống từ chối đúng khi thiếu quyền, thiếu dữ liệu hoặc sai trạng thái. Hãy xác minh trạng thái giữ nguyên và không có tác động phụ.

**Không phân biệt guard với action:** Guard quyết định có cho phép chuyển tiếp; action thực hiện tác động sau khi được phép. Nếu trộn hai phần, test case khó xác định nguyên nhân lỗi.

**Bỏ qua trạng thái nguồn:** Một sự kiện đúng có thể bị xử lý sai nếu đối tượng đang ở trạng thái khác. Luôn xác minh trạng thái trước khi gửi sự kiện.

**Không kiểm tra hành động thất bại:** Guard đạt không bảo đảm lưu dữ liệu, gọi dịch vụ hoặc gửi thông báo thành công. Hãy kiểm tra cơ chế lỗi và trạng thái sau thất bại theo thiết kế.

**Bỏ qua sự kiện trùng và đồng thời:** Retry hoặc nhiều request có thể khiến hành động được thực hiện hai lần. Hãy bổ sung test khi tính lặp và tranh chấp tài nguyên có rủi ro.

**Kết quả mong đợi quá chung chung:** “Thành công” không cho biết trạng thái, dữ liệu hoặc tác động nào phải đúng. Hãy mô tả bằng các tiêu chí có thể quan sát.

**Nhầm bao phủ trạng thái với bao phủ chuyển tiếp:** Đã đi qua mọi trạng thái chưa có nghĩa đã kiểm tra mọi đường chuyển. Hãy theo dõi riêng trạng thái, chuyển tiếp và kết quả guard.

## Kết luận

Một chuyển tiếp trạng thái cần được kiểm thử qua trạng thái nguồn, sự kiện, guard, hành động và kết quả. Guard phải được kiểm tra ở cả nhánh đạt và không đạt; hành động phải được xác minh cả những tác động cần xảy ra lẫn những tác động bị cấm; kết quả phải thể hiện đúng trạng thái, dữ liệu và phản hồi. Khi mỗi test case liên kết với Transition ID và yêu cầu nguồn, nhóm có thể đánh giá rõ các đường chuyển tiếp đã được kiểm tra, các nhánh điều kiện còn thiếu và rủi ro khi xử lý lỗi, retry hoặc sự kiện đồng thời.
