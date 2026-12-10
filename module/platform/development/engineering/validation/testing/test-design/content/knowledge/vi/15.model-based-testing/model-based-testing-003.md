# Xác định điểm đầu, điểm kết thúc và hành vi cần bao phủ

## Mục tiêu học tập

Sau bài học, bạn có thể xác định phạm vi và trạng thái khởi đầu của một mô hình kiểm thử; lựa chọn các điểm kết thúc phù hợp với mục tiêu nghiệp vụ; mô tả hành động, sự kiện, điều kiện và kết quả quan sát được giữa các trạng thái; chọn tiêu chí bao phủ để sinh đường đi kiểm thử; và kiểm tra tính đầy đủ của mô hình trước khi chuyển đường đi thành test case có dữ liệu, expected result và khả năng truy vết.

## 1. Vì sao cần xác định điểm đầu và điểm kết thúc?

Kiểm thử theo mô hình (Model-Based Testing – MBT) dùng một mô hình hành vi để mô tả hệ thống có thể phản ứng như thế nào trước các hành động, sự kiện và điều kiện. Từ mô hình, nhóm có thể xác định các đường đi cần kiểm tra, tạo test case và đánh giá những trạng thái hoặc chuyển tiếp đã được bao phủ.

Một mô hình chỉ hữu ích khi biết kiểm thử bắt đầu ở đâu, có thể đi tới đâu và hành vi nào cần được kiểm tra. Nếu điểm đầu không rõ, dữ liệu ban đầu có thể không phù hợp với đường đi. Nếu điểm kết thúc không rõ, người thực thi có thể dừng quá sớm hoặc tiếp tục vượt ra ngoài mục tiêu. Nếu tiêu chí bao phủ không rõ, nhóm khó biết đã kiểm tra đủ các trạng thái và chuyển tiếp quan trọng hay chưa.

Ví dụ, khi kiểm thử quy trình thanh toán đơn hàng, một ca có thể bắt đầu ở trạng thái giỏ hàng hợp lệ, đi qua trạng thái chờ thanh toán và kết thúc khi đơn được xác nhận đã thanh toán. Một ca khác có thể bắt đầu ở trạng thái chờ thanh toán để kiểm tra callback từ cổng thanh toán. Điểm đầu của hai ca khác nhau vì chúng kiểm tra những hành vi khác nhau.

Điểm kết thúc cũng cần được xác định theo phạm vi. Nếu mục tiêu là kiểm tra việc tạo đơn và ghi nhận thanh toán, trạng thái PAID có thể là điểm kết thúc của mô hình trong phạm vi đó. Quy trình giao hàng và hoàn tất đơn có thể thuộc một mô hình hoặc phạm vi kiểm thử khác. Việc xác định ranh giới giúp mô hình đủ tập trung và dễ kiểm chứng.

## 2. Các thành phần cơ bản của mô hình hành vi

Một mô hình hành vi thường có các thành phần sau:

- **Trạng thái (state):** tình trạng có ý nghĩa của hệ thống hoặc đối tượng tại một thời điểm, ví dụ CART, PENDING_PAYMENT hoặc PAID.
- **Hành động (action):** thao tác do tác nhân thực hiện, ví dụ SubmitOrder hoặc CancelOrder.
- **Sự kiện (event):** điều xảy ra và có thể kích hoạt phản ứng, ví dụ PaymentSucceeded, PaymentDeclined hoặc PaymentTimeout.
- **Điều kiện (guard):** biểu thức phải đúng để chuyển tiếp được phép, ví dụ số lượng còn đủ hoặc thời điểm hiện tại chưa vượt hạn thanh toán.
- **Chuyển tiếp (transition):** quan hệ từ trạng thái nguồn sang trạng thái đích khi hành động/sự kiện và điều kiện phù hợp xảy ra.
- **Đầu ra hoặc tác động (output/effect):** phản hồi, dữ liệu hoặc tác động quan sát được khi chuyển tiếp xảy ra.
- **Điểm đầu (initial/start point):** trạng thái và bối cảnh dùng để bắt đầu một đường đi kiểm thử.
- **Điểm kết thúc (end point):** trạng thái hoặc điều kiện dừng đường đi theo mục tiêu kiểm thử.
- **Bất biến (invariant):** điều kiện phải luôn đúng trong phạm vi mô hình, ví dụ một đơn không được ghi nhận thanh toán thành công hai lần.

Có thể biểu diễn một chuyển tiếp theo dạng:

\[
\text{Trạng thái nguồn}
\xrightarrow{\text{Hành động/Sự kiện [Điều kiện] / Tác động}}
\text{Trạng thái đích}
\]

Ví dụ:

\[
\text{PENDING\_PAYMENT}
\xrightarrow{\text{PaymentSucceeded [reference hợp lệ] / ghi nhận thanh toán}}
\text{PAID}
\]

Cách biểu diễn này cho biết hệ thống đang ở trạng thái chờ thanh toán; khi nhận sự kiện thanh toán thành công với tham chiếu hợp lệ, hệ thống ghi nhận giao dịch và chuyển đơn sang PAID.

### 2.1. Phân biệt trạng thái với dữ liệu

Không phải mọi giá trị dữ liệu đều cần trở thành một trạng thái riêng. Trạng thái nên thể hiện khác biệt hành vi có ý nghĩa. Ví dụ, một đơn có tổng tiền 100.000 hoặc 200.000 đồng vẫn có thể ở cùng trạng thái PENDING_PAYMENT; giá trị tiền là dữ liệu đi kèm trạng thái.

Nếu số tiền làm thay đổi hành vi, có thể biểu diễn nó bằng điều kiện hoặc lớp tham số thay vì tạo một trạng thái cho từng giá trị. Cách này giúp tránh mô hình có quá nhiều trạng thái không cần thiết.

### 2.2. Phân biệt hành động với sự kiện

Hành động thường được khởi tạo bởi người dùng hoặc một thành phần điều khiển, chẳng hạn nhấn hủy đơn. Sự kiện có thể đến từ hệ thống bên ngoài hoặc tiến trình nền, chẳng hạn cổng thanh toán gửi callback hoặc bộ lập lịch phát sự kiện hết hạn.

Trong mô hình, cần ghi rõ nguồn kích hoạt vì điều đó ảnh hưởng tới cách tạo dữ liệu và thực thi test. Người kiểm thử có thể thao tác trực tiếp để tạo hành động, nhưng sự kiện ngoài có thể cần stub, simulator, callback giả lập hoặc cơ chế chờ có kiểm soát.

## 3. Xác định phạm vi mô hình trước khi chọn điểm đầu

Trước khi vẽ trạng thái, hãy xác định mô hình trả lời câu hỏi nào và dừng ở đâu. Một hệ thống lớn có nhiều vòng đời liên kết; đưa tất cả vào một mô hình có thể làm số trạng thái và đường đi tăng không kiểm soát.

Hãy xác định:

1. **Đối tượng được mô hình hóa:** đơn hàng, tài khoản, phiên đăng nhập, giao dịch, lịch hẹn hay một quy trình.
2. **Hành vi trong phạm vi:** những thao tác và sự kiện nào có thể làm thay đổi trạng thái.
3. **Tác nhân và hệ thống phụ thuộc:** ai hoặc thành phần nào có thể kích hoạt chuyển tiếp.
4. **Ranh giới hệ thống:** phần nào được kiểm thử trực tiếp, phần nào được giả lập hoặc xem là dịch vụ phụ thuộc.
5. **Điều kiện ngoài phạm vi:** những hành vi được xử lý trong mô hình khác hoặc giai đoạn khác.
6. **Mức trừu tượng:** trạng thái nào cần thể hiện riêng để phân biệt hành vi.

Ví dụ, mô hình Checkout có thể bắt đầu từ giỏ hàng và kết thúc khi đơn được thanh toán, bị hủy hoặc hết hạn. Quá trình đóng gói, giao hàng và hoàn tiền có thể thuộc các mô hình riêng. Nếu cần kiểm tra tương tác giữa checkout và giao hàng, có thể dùng một mô hình tích hợp ở mức cao hơn, nhưng cần ghi rõ ranh giới đó.

## 4. Xác định điểm đầu của mô hình và đường đi kiểm thử

Điểm đầu xác định trạng thái ban đầu và bối cảnh mà từ đó một đường đi kiểm thử bắt đầu. Mô hình có thể có một hoặc nhiều điểm đầu tùy phạm vi và mục tiêu.

### 4.1. Điểm đầu là trạng thái hợp lệ, có thể thiết lập

Một điểm đầu cần mô tả:

- Trạng thái ban đầu của đối tượng.
- Dữ liệu và quan hệ cần có.
- Vai trò hoặc quyền của tác nhân.
- Điều kiện môi trường và dịch vụ phụ thuộc.
- Các bất biến phải đúng trước khi thực thi.
- Cách tạo hoặc khôi phục trạng thái đó.

Ví dụ, để kiểm tra thanh toán thành công, điểm đầu có thể là đơn ở trạng thái PENDING_PAYMENT, có payment reference hợp lệ, số tiền và loại tiền đã được cố định, đồng thời chưa có giao dịch thành công được ghi nhận.

Không nên chỉ ghi “đơn đã sẵn sàng”. Người thực thi cần biết trạng thái, dữ liệu và điều kiện nào chứng minh đơn thực sự sẵn sàng.

### 4.2. Điểm đầu tự nhiên và điểm đầu được thiết lập

Có hai cách thường gặp:

- **Điểm đầu tự nhiên:** bắt đầu từ trạng thái đầu tiên của hành trình, ví dụ chưa có đơn rồi tạo giỏ hàng và gửi yêu cầu đặt hàng.
- **Điểm đầu được thiết lập (preconfigured start):** tạo sẵn đối tượng ở trạng thái cần kiểm tra, ví dụ một đơn đã ở PENDING_PAYMENT để kiểm tra callback hoặc timeout.

Điểm đầu được thiết lập giúp tập trung vào hành vi đích và giảm thời gian chạy. Tuy nhiên, trạng thái phải được tạo bằng fixture, API chuẩn bị dữ liệu hoặc cơ chế được phê duyệt. Nếu trạng thái chỉ có thể tồn tại sau một chuỗi sự kiện, cần chứng minh cách thiết lập không bỏ qua bất biến quan trọng.

Với hành vi cần kiểm tra toàn bộ hành trình, nên chạy từ điểm đầu tự nhiên để xác minh các chuyển tiếp trước đó. Với một chuyển tiếp riêng lẻ, có thể thiết lập trạng thái nguồn nếu cách chuẩn bị đáng tin cậy và được ghi rõ.

### 4.3. Mô hình có nhiều điểm đầu

Một mô hình có thể có nhiều điểm đầu khi:

- Người dùng có nhiều cách bắt đầu quy trình.
- Hệ thống tiếp nhận sự kiện từ nhiều nguồn.
- Một số test tập trung vào trạng thái đã tồn tại.
- Có nhiều vai trò hoặc loại đối tượng khởi tạo hành vi khác nhau.

Ví dụ, mô hình xử lý thanh toán có thể có điểm đầu là PENDING_PAYMENT để kiểm tra callback, hoặc PAYMENT_FAILED để kiểm tra thử lại. Hai điểm đầu này đều hợp lệ nếu chúng được tạo bằng quy tắc đã xác nhận.

Hãy liệt kê từng điểm đầu và lý do cần nó. Không thêm một điểm đầu chỉ vì dễ tạo dữ liệu nếu nó không đại diện cho trạng thái hợp lệ trong hệ thống.

### 4.4. Không bắt đầu từ trạng thái không thể đạt tới

Một trạng thái có thể tồn tại trong sơ đồ nhưng không thể đạt tới từ bất kỳ điểm đầu hợp lệ nào. Đây có thể là lỗi mô hình, một trạng thái chỉ dành cho hệ thống bên ngoài, hoặc một trạng thái không còn được sử dụng.

Hãy kiểm tra khả năng đi tới từng trạng thái. Nếu trạng thái cần được tạo trực tiếp, xác định nguồn có thẩm quyền và lý do. Nếu trạng thái không thể xảy ra trong phạm vi, đánh dấu ngoài phạm vi hoặc loại khỏi mô hình với giải thích.

## 5. Xác định điểm kết thúc và điều kiện dừng

Điểm kết thúc xác định khi nào một đường đi kiểm thử đã đạt mục tiêu hoặc cần dừng để đánh giá. Không phải mọi điểm kết thúc của test case đều là trạng thái kết thúc vĩnh viễn của nghiệp vụ.

Có thể phân biệt ba khái niệm:

- **Trạng thái kết thúc của mô hình (terminal state):** trạng thái không có chuyển tiếp tiếp tục trong phạm vi mô hình hiện tại.
- **Điểm dừng của đường đi kiểm thử (test path end):** vị trí nhóm chọn dừng sau khi đã thu thập đủ bằng chứng cho mục tiêu ca kiểm thử.
- **Điểm bàn giao (handoff point):** trạng thái tại đó hành vi chuyển sang hệ thống hoặc quy trình khác nằm ngoài phạm vi mô hình.

Ví dụ, PAYMENT_FAILED có thể là điểm dừng của test case kiểm tra phản hồi từ chối thanh toán. Nhưng nếu hệ thống cho phép thử lại, PAYMENT_FAILED không phải trạng thái kết thúc của toàn bộ vòng đời checkout. Nó là trạng thái trung gian có thể tiếp tục.

### 5.1. Các loại điểm kết thúc thường gặp

| Loại điểm kết thúc | Ý nghĩa | Ví dụ |
|---|---|---|
| Thành công | Mục tiêu nghiệp vụ của mô hình đã hoàn thành. | Đơn ở trạng thái PAID. |
| Từ chối hợp lệ | Hệ thống từ chối theo quy tắc và giữ trạng thái nhất quán. | Đơn không được tạo vì tồn kho không đủ. |
| Hủy | Tác nhân hoặc hệ thống kết thúc quy trình bằng thao tác hủy được phép. | Đơn chuyển sang CANCELLED. |
| Hết hạn | Một điều kiện thời gian kết thúc khả năng tiếp tục. | Đơn chờ thanh toán chuyển sang EXPIRED. |
| Bị chặn/chờ | Chưa có kết quả cuối vì phụ thuộc hoặc quyết định chưa hoàn tất. | Thanh toán timeout, đang chờ đối soát. |
| Bàn giao | Quy trình chuyển sang mô hình hoặc hệ thống khác. | Đơn PAID được chuyển sang quy trình fulfillment. |

Điểm kết thúc “bị chặn/chờ” không nhất thiết là kết quả nghiệp vụ cuối. Nó có thể là điểm dừng hợp lệ cho một test path nếu mục tiêu là kiểm tra trạng thái chờ, thông tin hiển thị và việc không phát sinh tác động ngoài dự kiến.

### 5.2. Tiêu chí dừng phải quan sát được

Tránh mô tả điểm kết thúc bằng câu mơ hồ như “khi xử lý xong” hoặc “khi hệ thống ổn định”. Hãy xác định điều kiện có thể kiểm tra:

- Trạng thái đối tượng đạt giá trị cụ thể.
- Sự kiện hoặc callback đã được xử lý.
- Số bản ghi hoặc số giao dịch đạt điều kiện đã xác nhận.
- Một thông báo hoặc mã kết quả được trả về.
- Một bất biến được duy trì.
- Hết thời hạn chờ đã quy định mà không có sự kiện cần thiết.
- Hệ thống chuyển quyền xử lý sang thành phần khác.

Với xử lý bất đồng bộ, điểm dừng nên gắn với điều kiện trạng thái và thời hạn chờ có giới hạn. Việc gửi một request hoặc nhận HTTP 202 không nhất thiết chứng minh nghiệp vụ đã hoàn tất.

### 5.3. Đặt giới hạn cho vòng lặp

Một mô hình có thể chứa vòng lặp, chẳng hạn thử thanh toán lại hoặc cập nhật thông tin rồi gửi lại. Nếu không giới hạn, số đường đi có thể vô hạn.

Hãy xác định:

- Số lần thử tối đa theo yêu cầu.
- Sự kiện hoặc điều kiện kết thúc vòng lặp.
- Trạng thái sau khi vượt giới hạn.
- Đường đi nào cần kiểm tra cho một lần, nhiều lần hoặc lần cuối.
- Cách tránh tạo giao dịch hoặc tác động trùng khi lặp.

Nếu yêu cầu chưa quy định giới hạn retry, không tự đặt một số lần làm expected result. Hãy ghi câu hỏi làm rõ và có thể dùng một giới hạn kỹ thuật cho việc sinh đường đi thử nghiệm, nhưng phải gắn nhãn đó là giới hạn mô hình/test generation, không phải chính sách sản phẩm.

## 6. Xác định hành vi cần bao phủ

Sau khi có điểm đầu và điểm kết thúc, hãy xác định hành vi nào phải được kiểm tra giữa hai điểm. Chỉ kiểm tra trạng thái đầu và cuối có thể bỏ qua lỗi ở chuyển tiếp, điều kiện hoặc tác động trung gian.

Các mục tiêu bao phủ thường gồm:

- **Bao phủ trạng thái (state coverage):** mỗi trạng thái cần kiểm tra được ghé thăm ít nhất một lần.
- **Bao phủ chuyển tiếp (transition coverage):** mỗi chuyển tiếp cần kiểm tra được thực hiện ít nhất một lần.
- **Bao phủ cặp chuyển tiếp (transition-pair coverage):** các cặp chuyển tiếp liên tiếp được kiểm tra để xác minh hành vi phụ thuộc vào lịch sử gần.
- **Bao phủ đường đi (path coverage):** các chuỗi chuyển tiếp được kiểm tra theo độ dài hoặc phạm vi xác định.
- **Bao phủ điều kiện/guard:** mỗi kết quả của điều kiện được kiểm tra, ví dụ đủ và không đủ điều kiện.
- **Bao phủ hành động/sự kiện:** mỗi hành động hoặc loại sự kiện liên quan được kích hoạt và xử lý.
- **Bao phủ đầu ra và bất biến:** phản hồi, dữ liệu và các điều kiện luôn đúng được xác minh sau chuyển tiếp.

### 6.1. Bao phủ trạng thái

State coverage kiểm tra rằng các trạng thái trong phạm vi đều được đi tới. Nó hữu ích để phát hiện trạng thái không thể đạt hoặc trạng thái chưa có test.

Tuy nhiên, ghé thăm một trạng thái không chứng minh mọi cách đi vào trạng thái đó đều đúng. Ví dụ, đơn PAID có thể được tạo qua callback thành công hoặc qua một luồng xử lý lại sự kiện. Cần kiểm tra chuyển tiếp tương ứng nếu chúng có hành vi riêng.

### 6.2. Bao phủ chuyển tiếp

Transition coverage yêu cầu mỗi chuyển tiếp được thực thi ít nhất một lần. Đây thường là mức bao phủ quan trọng với mô hình trạng thái vì lỗi có thể nằm trong điều kiện, hành động hoặc tác động khi chuyển trạng thái.

Một trạng thái có thể được bao phủ nhưng một chuyển tiếp đi ra từ nó vẫn chưa được kiểm tra. Ví dụ, PAYMENT_FAILED đã được ghé thăm nhưng nhánh Retry và Cancel chưa chạy.

### 6.3. Bao phủ cặp chuyển tiếp

Transition-pair coverage kiểm tra hai chuyển tiếp liên tiếp có thể xảy ra. Nó giúp phát hiện lỗi phụ thuộc vào lịch sử gần, chẳng hạn retry sau khi bị từ chối hoặc hủy sau khi đã thử thanh toán.

Không phải mọi cặp chuyển tiếp về mặt đồ thị đều hợp lệ. Chỉ tính các cặp có thể nối tiếp theo trạng thái, điều kiện và ràng buộc của mô hình.

### 6.4. Bao phủ đường đi

Path coverage kiểm tra chuỗi chuyển tiếp dài hơn. Bao phủ mọi đường đi có thể không khả thi nếu mô hình có vòng lặp hoặc số đường đi rất lớn. Khi đó, xác định độ dài tối đa, số lần lặp, đường đi rủi ro cao hoặc các chuỗi quan trọng theo nghiệp vụ.

Ví dụ, kiểm tra đường đi:
- Tạo đơn → chờ thanh toán → thanh toán thành công.
- Tạo đơn → chờ thanh toán → thanh toán bị từ chối → thử lại → thành công.
- Tạo đơn → chờ thanh toán → hủy.
- Tạo đơn → chờ thanh toán → hết hạn.

Các đường đi này thể hiện những hành vi khác nhau dù có thể cùng bắt đầu từ một trạng thái.

### 6.5. Bao phủ guard và hành động

Một chuyển tiếp có thể chỉ xảy ra khi guard đúng. Cần kiểm tra cả trường hợp guard đúng và không đúng, nếu hai trường hợp dẫn đến hành vi khác nhau.

Ví dụ, hủy đơn chỉ được phép trước khi đơn chuyển sang trạng thái giao hàng. Hãy kiểm tra hủy trước ranh giới cho phép và yêu cầu hủy sau ranh giới đó. Trường hợp guard sai có thể dẫn tới một chuyển tiếp từ chối hoặc giữ nguyên trạng thái; expected result cần được xác nhận.

Với hành động có tham số, hãy kết hợp phân lớp tương đương và giá trị biên để chọn dữ liệu. Với điều kiện phụ thuộc nhiều yếu tố, có thể dùng bảng quyết định hoặc kiểm thử tổ hợp.

## 7. Ví dụ xuyên suốt: mô hình trạng thái thanh toán đơn hàng

Giả sử chủ sở hữu nghiệp vụ đã xác nhận các quy tắc minh họa sau cho phạm vi checkout:

- Đơn hợp lệ được tạo ở trạng thái PENDING_PAYMENT sau khi kiểm tra tồn kho.
- Thanh toán được xác nhận thành công thì đơn chuyển sang PAID và khoản thanh toán chỉ được ghi nhận một lần.
- Thanh toán bị từ chối rõ ràng thì đơn chuyển sang PAYMENT_FAILED; khách có thể thử lại trước thời hạn hoặc hủy.
- Nếu quá thời hạn thanh toán khi đơn còn chờ hoặc đang ở PAYMENT_FAILED, đơn chuyển sang EXPIRED và phần giữ tồn kho được giải phóng.
- Khách có thể hủy đơn trước khi thanh toán thành công; đơn chuyển sang CANCELLED và phần giữ tồn kho được giải phóng.
- Nếu request thanh toán timeout và kết quả chưa rõ, hệ thống tra cứu theo payment reference trước khi gửi lại.
- Một sự kiện thanh toán thành công lặp lại không được tạo khoản ghi nhận thanh toán thứ hai.

Đây là mô hình giả định đã được xác nhận trong ví dụ học tập. Tên trạng thái, thời hạn, chính sách giữ tồn kho và khả năng retry phải được thay bằng quy tắc thực tế của sản phẩm khi áp dụng.

### 7.1. Xác định phạm vi và trạng thái

Phạm vi mô hình bắt đầu khi khách đã có giỏ hàng hợp lệ và kết thúc ở một trong các kết quả của checkout: thanh toán thành công, hủy hoặc hết hạn. Quá trình đóng gói và giao hàng nằm ngoài mô hình này.

Các trạng thái:

| Mã trạng thái | Ý nghĩa | Loại |
|---|---|---|
| CART_READY | Giỏ hàng hợp lệ, sẵn sàng gửi yêu cầu đặt hàng. | Điểm đầu tự nhiên |
| PENDING_PAYMENT | Đơn đã tạo và đang chờ kết quả thanh toán. | Trung gian |
| PAYMENT_FAILED | Cổng thanh toán trả về thất bại rõ ràng. | Trung gian, có thể retry hoặc hủy |
| PAID | Thanh toán thành công đã được ghi nhận. | Điểm kết thúc thành công |
| CANCELLED | Đơn đã được hủy hợp lệ trước khi thanh toán thành công. | Điểm kết thúc |
| EXPIRED | Đơn đã hết thời hạn thanh toán. | Điểm kết thúc |

Trạng thái PAYMENT_FAILED không phải terminal state vì mô hình cho phép Retry hoặc Cancel. Tuy nhiên, một test case kiểm tra phản hồi từ chối có thể dừng tại PAYMENT_FAILED sau khi xác minh trạng thái, mã lỗi và dữ liệu. Đây là test path end, không phải kết thúc vòng đời của đơn.

### 7.2. Xác định chuyển tiếp

| ID | Trạng thái nguồn | Hành động/sự kiện và điều kiện | Trạng thái đích | Tác động cần xác minh |
|---|---|---|---|---|
| T1 | CART_READY | SubmitOrder; dữ liệu hợp lệ và tồn kho đủ | PENDING_PAYMENT | Tạo một đơn; giữ số lượng theo quy tắc; tạo payment reference. |
| T2 | CART_READY | SubmitOrder; kiểm tra cuối phát hiện tồn kho không còn đủ | CART_READY | Từ chối yêu cầu; không tạo đơn đã xác nhận hoặc giữ tồn kho ngoài dự kiến; cập nhật thông tin giỏ theo quy tắc. |
| T3 | PENDING_PAYMENT | PaymentSucceeded; reference hợp lệ | PAID | Ghi nhận thanh toán một lần; cập nhật trạng thái đơn. |
| T4 | PENDING_PAYMENT | PaymentDeclined; kết quả từ chối rõ ràng | PAYMENT_FAILED | Ghi nhận thất bại; không ghi nhận thanh toán thành công. |
| T5 | PAYMENT_FAILED | RetryPayment; còn trong thời hạn và được phép thử lại | PENDING_PAYMENT | Tiếp tục xử lý cùng đơn theo cơ chế chống lặp đã xác nhận. |
| T6 | PENDING_PAYMENT hoặc PAYMENT_FAILED | CancelOrder; còn được phép hủy | CANCELLED | Hủy đơn; giải phóng phần giữ tồn kho. |
| T7 | PENDING_PAYMENT hoặc PAYMENT_FAILED | PaymentDeadlineReached | EXPIRED | Hết hạn; giải phóng phần giữ tồn kho. |
| T8 | PENDING_PAYMENT | PaymentRequestTimeout; chưa biết kết quả | PENDING_PAYMENT | Giữ đơn ở trạng thái chờ, đánh dấu cần tra cứu theo reference; không gửi giao dịch trùng. |
| T9 | PAID | DuplicatePaymentSucceeded; cùng reference đã ghi nhận | PAID | Không tạo khoản ghi nhận thanh toán thứ hai. |

T2 chỉ mô tả trường hợp giỏ đã hợp lệ khi chuẩn bị nhưng tồn kho thay đổi trước bước xác nhận cuối. Dữ liệu sai ngay từ đầu không thuộc điểm đầu CART_READY; hãy mô hình hóa nó bằng một trạng thái đầu hoặc một ca kiểm tra xác thực riêng. T8 có thể cần một trạng thái riêng như PAYMENT_PENDING_RECONCILIATION nếu sản phẩm định nghĩa trạng thái đó. Trong ví dụ, trạng thái PENDING_PAYMENT được giữ kèm cờ hoặc thông tin tra cứu. Nếu trạng thái thực tế khác, hãy mô hình hóa đúng theo hợp đồng và không ép vào một trạng thái chung.

### 7.3. Sơ đồ trạng thái minh họa

~~~text
                 SubmitOrder hợp lệ
    CART_READY --------------------------> PENDING_PAYMENT
        |                                       |
        | SubmitOrder không hợp lệ              | PaymentSucceeded
        |                                       v
        +----> CART_READY                     PAID [END]
                                                ^
                                                | Duplicate success
                                                | (không ghi nhận lần hai)
                                                |
    PAYMENT_FAILED <---- PaymentDeclined ------+
          |                (từ PENDING_PAYMENT)
          |
          | RetryPayment còn hạn
          +-------------------------------> PENDING_PAYMENT
          |
          +---- CancelOrder -------------> CANCELLED [END]
          |
          +---- Hết hạn -----------------> EXPIRED [END]

    PENDING_PAYMENT
          | CancelOrder còn được phép
          +-------------------------------> CANCELLED [END]
          |
          | PaymentDeadlineReached
          +-------------------------------> EXPIRED [END]
          |
          | Timeout / kết quả chưa rõ
          +----> Tra cứu theo payment reference
~~~

Sơ đồ thể hiện các đường đi chính trong phạm vi. T8 được mô tả như một hành vi tra cứu; nếu hệ thống có trạng thái chờ đối soát riêng, hãy thêm trạng thái và chuyển tiếp tương ứng.

### 7.4. Chọn điểm đầu cho từng mục tiêu kiểm thử

| Mục tiêu | Điểm đầu | Vì sao chọn |
|---|---|---|
| Kiểm tra toàn bộ hành trình checkout | CART_READY | Bao phủ tạo đơn và các chuyển tiếp ban đầu. |
| Kiểm tra callback thanh toán thành công | PENDING_PAYMENT | Tập trung vào xử lý sự kiện thành công và ghi nhận PAID. |
| Kiểm tra retry sau từ chối | PAYMENT_FAILED | Bắt đầu tại trạng thái cho phép thử lại. |
| Kiểm tra hủy đơn khi đang chờ | PENDING_PAYMENT | Xác minh guard hủy và giải phóng giữ chỗ. |
| Kiểm tra hết hạn | PENDING_PAYMENT hoặc PAYMENT_FAILED | Xác minh sự kiện thời hạn và trạng thái EXPIRED. |
| Kiểm tra callback thành công lặp | PAID | Xác minh tính lặp an toàn và không ghi nhận tiền lần hai. |

Các trạng thái được thiết lập trực tiếp phải có fixture hoặc đường đi chuẩn bị dữ liệu đáng tin cậy. Nếu cần xác minh quá trình chuyển đến PAYMENT_FAILED, hãy chạy T1 rồi T4 thay vì chỉ chèn trạng thái bằng một thao tác quản trị không được kiểm soát.

### 7.5. Chọn điểm kết thúc cho từng mục tiêu

| Mục tiêu | Điểm dừng | Điều cần xác minh |
|---|---|---|
| Thanh toán thành công | PAID | Đơn đúng trạng thái; payment reference đúng; chỉ một khoản ghi nhận. |
| Thanh toán bị từ chối | PAYMENT_FAILED | Kết quả từ chối được ghi nhận; không có thanh toán thành công; retry/hủy còn khả dụng nếu chính sách cho phép. |
| Hủy đơn | CANCELLED | Đơn đã hủy; phần giữ tồn kho được giải phóng; không ghi nhận thanh toán. |
| Hết hạn | EXPIRED | Đơn hết hạn; không thể tiếp tục thanh toán theo quy tắc; giữ tồn kho được giải phóng. |
| Callback lặp | PAID | Trạng thái không đổi và số khoản thanh toán không tăng. |
| Timeout chưa rõ | Trạng thái chờ tra cứu | Không kết luận thành công/thất bại khi chưa có căn cứ; không tạo giao dịch trùng. |

Điểm dừng cho timeout là trạng thái chờ, không phải terminal state. Test case có thể kết thúc ở đó nếu mục tiêu là xác minh phản ứng ban đầu; một ca tiếp theo có thể kiểm tra kết quả tra cứu và đường đi tiếp theo.

## 8. Chọn tiêu chí bao phủ phù hợp

Không có một tiêu chí bao phủ duy nhất phù hợp cho mọi mô hình. Hãy chọn dựa trên rủi ro, độ phức tạp và mục tiêu nghiệp vụ.

| Tiêu chí | Cần đạt | Phù hợp khi |
|---|---|---|
| State coverage | Ghé thăm mọi trạng thái trong phạm vi. | Muốn xác minh trạng thái có thể đạt và dữ liệu tương ứng. |
| Transition coverage | Thực hiện mọi chuyển tiếp trong phạm vi. | Muốn xác minh từng hành động, sự kiện và guard. |
| Transition-pair coverage | Thực hiện các cặp chuyển tiếp liên tiếp hợp lệ. | Hành vi phụ thuộc vào lịch sử gần hoặc thứ tự sự kiện. |
| Bounded path coverage | Bao phủ các đường đi tới độ dài hoặc số vòng lặp đã định. | Mô hình có nhiều đường đi hoặc vòng lặp. |
| Guard coverage | Kiểm tra các kết quả đúng/sai của điều kiện. | Một chuyển tiếp có điều kiện hoặc nhánh từ chối. |
| Action/event coverage | Kích hoạt từng hành động hoặc loại sự kiện. | Cần xác minh nguồn kích hoạt và phản ứng. |
| Invariant coverage | Kiểm tra bất biến tại các điểm phù hợp. | Có yêu cầu về tính nhất quán, duy nhất hoặc an toàn dữ liệu. |

### 8.1. State coverage không thay thế transition coverage

Nếu test chỉ đi qua CART_READY, PENDING_PAYMENT, PAID, các trạng thái đó đã được ghé thăm. Nhưng T4, T5, T6, T7, T8 và T9 có thể vẫn chưa được kiểm tra. Do đó, state coverage có thể đạt trong khi nhiều hành vi quan trọng còn bỏ trống.

### 8.2. Transition coverage không bảo đảm mọi chuỗi hành vi

Một bộ test có thể chạy từng chuyển tiếp riêng từ fixture tương ứng nhưng không kiểm tra việc nối tiếp hai chuyển tiếp. Ví dụ, T4 và T5 được kiểm tra riêng có thể chưa chứng minh rằng sau khi một đơn chuyển sang PAYMENT_FAILED, hệ thống thực sự cho phép retry đúng cách.

Khi hành vi phụ thuộc thứ tự, bổ sung transition-pair hoặc path coverage.

### 8.3. Path coverage cần giới hạn

Nếu có vòng lặp retry, số đường đi có thể vô hạn. Hãy đặt giới hạn theo yêu cầu, chẳng hạn kiểm tra một lần retry, lần retry cuối được phép và trường hợp vượt giới hạn. Nếu chưa có giới hạn nghiệp vụ, ghi câu hỏi mở; không tự coi giới hạn test là chính sách sản phẩm.

### 8.4. Guard coverage phải kiểm tra cả hai phía

Với guard “còn trong thời hạn thanh toán”, cần kiểm tra:

- Trước thời hạn: retry hoặc hủy được phép theo quy tắc.
- Tại ranh giới thời hạn: hành vi theo toán tử thời gian đã xác nhận.
- Sau thời hạn: retry hoặc hủy bị xử lý theo chính sách hết hạn.

Nếu chỉ chạy ca guard đúng, chưa thể kết luận hệ thống xử lý guard sai đúng cách.

### 8.5. Bao phủ bất biến xuyên suốt đường đi

Một số điều kiện cần đúng ở nhiều trạng thái, không chỉ tại điểm cuối. Ví dụ:

- Một payment reference không tạo nhiều khoản ghi nhận thành công.
- Đơn CANCELLED hoặc EXPIRED không được chuyển sang PAID theo một callback đến muộn nếu quy tắc không cho phép.
- Số lượng tồn kho được giữ không vượt khả năng khả dụng.
- Một đơn chỉ thuộc về đúng khách hàng và giỏ hàng đã xác nhận.

Xác minh bất biến sau các chuyển tiếp liên quan giúp phát hiện lỗi mà chỉ kiểm tra trạng thái cuối có thể bỏ sót.

## 9. Sinh đường đi từ mô hình thành test case

Sau khi mô hình và tiêu chí bao phủ được xác định, chọn đường đi đáp ứng mục tiêu. Mỗi đường đi nên được chuyển thành test case có thể thực thi và lặp lại.

### Bước 1: Liệt kê các trạng thái và chuyển tiếp cần bao phủ

Gắn ID ổn định cho trạng thái và chuyển tiếp. Lập danh sách trạng thái, guard, hành động, sự kiện, đầu ra và bất biến.

### Bước 2: Chọn điểm đầu và điểm dừng

Với từng mục tiêu, xác định trạng thái đầu, điều kiện thiết lập và điểm dừng. Nếu một đường đi có nhiều điểm kết thúc khả dĩ, chọn một kết quả cụ thể cho từng test case để expected result rõ ràng.

### Bước 3: Tìm đường đi thỏa mãn tiêu chí bao phủ

Có thể tìm đường đi thủ công với mô hình nhỏ hoặc dùng công cụ MBT để sinh đường đi. Công cụ cần nhận mô hình, điểm đầu, điểm kết thúc, ràng buộc và tiêu chí bao phủ.

### Bước 4: Kiểm tra tính khả thi của đường đi

Đảm bảo từng chuyển tiếp có thể xảy ra theo trạng thái, guard và dữ liệu. Không chỉ nối các mũi tên trên sơ đồ; phải xác minh dữ liệu đầu vào và điều kiện ở mỗi bước.

### Bước 5: Chuyển đường đi thành test procedure

Với mỗi bước, ghi hành động, dữ liệu, sự kiện kích hoạt, thời điểm chờ và kết quả cần quan sát. Xác định cách mô phỏng dịch vụ phụ thuộc nếu cần.

### Bước 6: Ghi expected result tại các điểm quan trọng

Không chỉ ghi kết quả cuối. Với chuyển tiếp có tác động quan trọng, xác minh phản hồi, trạng thái trung gian, bản ghi, sự kiện và bất biến.

### Bước 7: Ghi bằng chứng và cleanup

Lưu ID đối tượng, correlation ID, payment reference, log và trạng thái trước/sau. Sau khi xác minh, dọn tài nguyên theo phạm vi test run và chính sách lưu bằng chứng.

### Bước 8: Đối chiếu độ bao phủ sau thực thi

Phân biệt chuyển tiếp đã được sinh trong test, đã thực thi, đã đạt và bị chặn. Một đường đi được sinh nhưng không chạy không được tính là đã thực thi. Một chuyển tiếp chạy nhưng assertion thất bại vẫn được tính là đã thực hiện về mặt bao phủ, đồng thời phải ghi kết quả không đạt.

## 10. Ví dụ chuyển đường đi thành test case

### 10.1. Test case thanh toán thành công

| Trường | Nội dung |
|---|---|
| Test case ID | TC-MBT-001 |
| Mục tiêu | Bao phủ T1 và T3 từ điểm đầu tự nhiên. |
| Điểm đầu | CART_READY; giỏ hàng hợp lệ; tồn kho đủ; chưa có đơn tương ứng. |
| Đường đi | CART_READY → PENDING_PAYMENT → PAID. |
| Hành động/sự kiện | SubmitOrder; sau đó PaymentSucceeded với reference hợp lệ. |
| Kết quả mong đợi | Đơn được tạo; trạng thái cuối PAID; khoản thanh toán được ghi nhận đúng một lần. |
| Bằng chứng | Order ID, payment reference, trạng thái đơn, số bản ghi thanh toán và trạng thái tồn kho. |
| Điểm dừng | PAID sau khi các kiểm tra dữ liệu và bất biến hoàn tất. |

### 10.2. Test case thanh toán bị từ chối rồi thử lại thành công

| Trường | Nội dung |
|---|---|
| Test case ID | TC-MBT-002 |
| Mục tiêu | Bao phủ T1, T4 và T5, sau đó kiểm tra T3. |
| Điểm đầu | CART_READY; giỏ hàng và tồn kho hợp lệ. |
| Đường đi | CART_READY → PENDING_PAYMENT → PAYMENT_FAILED → PENDING_PAYMENT → PAID. |
| Hành động/sự kiện | SubmitOrder; PaymentDeclined; RetryPayment; PaymentSucceeded. |
| Kết quả mong đợi | Lần đầu ghi nhận từ chối; retry dùng đúng đơn và tham chiếu theo quy tắc; cuối cùng đơn PAID; không có ghi nhận tiền trùng. |
| Bằng chứng | Order ID ổn định, payment reference theo từng lần thử, lịch sử trạng thái, số giao dịch và log. |
| Điểm dừng | PAID sau khi xác minh lịch sử thử lại. |

### 10.3. Test case hủy khi chờ thanh toán

| Trường | Nội dung |
|---|---|
| Test case ID | TC-MBT-003 |
| Mục tiêu | Bao phủ T1 và T6. |
| Điểm đầu | CART_READY với dữ liệu hợp lệ. |
| Đường đi | CART_READY → PENDING_PAYMENT → CANCELLED. |
| Hành động/sự kiện | SubmitOrder; CancelOrder trước thời hạn và trước thanh toán thành công. |
| Kết quả mong đợi | Đơn CANCELLED; không có thanh toán thành công; phần giữ tồn kho được giải phóng. |
| Bằng chứng | Order ID, trạng thái đơn, trạng thái payment, số lượng tồn kho và lịch sử sự kiện. |
| Điểm dừng | CANCELLED và bất biến liên quan đã được xác minh. |

### 10.4. Test case callback thanh toán lặp

| Trường | Nội dung |
|---|---|
| Test case ID | TC-MBT-004 |
| Mục tiêu | Bao phủ T3 và T9. |
| Điểm đầu | PENDING_PAYMENT có payment reference hợp lệ. |
| Đường đi | PENDING_PAYMENT → PAID → PAID. |
| Hành động/sự kiện | Gửi PaymentSucceeded; gửi lại cùng sự kiện với cùng reference. |
| Kết quả mong đợi | Đơn vẫn PAID; số khoản ghi nhận thành công không tăng; phản hồi sự kiện lặp theo hợp đồng. |
| Bằng chứng | Payment reference, số bản ghi thanh toán, lịch sử callback và trạng thái đơn. |
| Điểm dừng | Sau khi callback lặp được xử lý và bất biến duy nhất được xác minh. |

Ví dụ T9 cho thấy một chuyển tiếp có thể là self-loop: trạng thái nguồn và đích đều là PAID, nhưng hành vi vẫn cần kiểm tra vì hệ thống phải xử lý sự kiện lặp an toàn.

## 11. Kiểm tra chất lượng và tính đầy đủ của mô hình

Trước khi sinh test case, cần rà soát mô hình như một đặc tả có thể kiểm chứng.

### 11.1. Kiểm tra khả năng đạt tới (reachability)

Từ các điểm đầu hợp lệ, xác định trạng thái nào có thể được đi tới. Trạng thái không thể đạt cần được giải thích: có thể là mô hình sai, trạng thái cũ hoặc trạng thái chỉ được tạo từ một hệ thống ngoài phạm vi.

### 11.2. Kiểm tra trạng thái không có lối ra

Một trạng thái không có chuyển tiếp đi ra có thể là terminal state hợp lệ. Nếu không phải terminal, đây có thể là dead end do thiếu chuyển tiếp. Hãy xác định rõ ý nghĩa của từng trạng thái không có lối ra.

### 11.3. Kiểm tra chuyển tiếp thiếu hoặc mâu thuẫn

Với mỗi trạng thái và sự kiện liên quan, hỏi:

- Có chuyển tiếp nào được yêu cầu nhưng chưa mô hình hóa không?
- Có hai chuyển tiếp cùng áp dụng nhưng dẫn đến kết quả mâu thuẫn không?
- Guard có bao phủ đầy đủ các giá trị cần thiết không?
- Có trường hợp guard không đúng nhưng hành vi chưa được xác định không?
- Có sự kiện đến muộn hoặc lặp cần xử lý không?

Nếu hệ thống cho phép chuyển tiếp phụ thuộc thứ tự ưu tiên, hãy ghi rõ thứ tự. Nếu chưa rõ, tạo câu hỏi làm rõ.

### 11.4. Kiểm tra vòng lặp và giới hạn

Xác định vòng lặp nào có thể lặp vô hạn, chẳng hạn retry hoặc cập nhật dữ liệu. Mô hình cần chỉ ra điều kiện tiếp tục, điều kiện dừng và hành vi khi đạt giới hạn. Nếu giới hạn thuộc chính sách nghiệp vụ, phải lấy từ nguồn đã xác nhận.

### 11.5. Kiểm tra bất biến

Xác định những điều kiện phải luôn đúng trên mọi đường đi hợp lệ. Ví dụ, không có hai giao dịch thanh toán thành công cho cùng một payment reference; đơn đã hủy không được tự quay lại trạng thái chờ; dữ liệu tồn kho không bị âm nếu quy tắc cấm điều đó.

Bất biến nên được kiểm tra ở các chuyển tiếp có thể làm nó bị vi phạm, không chỉ ở trạng thái cuối.

### 11.6. Kiểm tra sự kiện bất đồng bộ và thời gian

Mô hình cần thể hiện những sự kiện có thể đến muộn, đến lặp hoặc không đến trong thời hạn. Với timeout, hãy phân biệt trạng thái “chưa có phản hồi” với “đã biết thất bại”. Với timer, xác định mốc thời gian và quy tắc ở đúng ranh giới.

## 12. Quản lý trạng thái đầu, trạng thái cuối và dữ liệu kiểm thử

Mỗi test case nên ghi cách tạo trạng thái đầu và cách xử lý dữ liệu sau khi chạy. Đây là điều kiện để đường đi có thể lặp lại.

### 12.1. Thiết lập trạng thái đầu

Có thể dùng:

- API chuẩn bị dữ liệu được hỗ trợ.
- Fixture hoặc factory của môi trường kiểm thử.
- Một đường đi chuẩn đã được xác minh.
- Công cụ quản trị dành riêng cho test.
- Snapshot hoặc môi trường cô lập nếu được quy trình cho phép.

Dù dùng cách nào, hãy ghi nguồn tạo trạng thái và kiểm tra các bất biến trước khi chạy. Không sửa trực tiếp dữ liệu sản xuất hoặc bỏ qua cơ chế kiểm soát để tạo một trạng thái thuận tiện.

### 12.2. Khôi phục giữa các lần chạy

Nếu test thay đổi trạng thái, lần chạy tiếp theo có thể không còn bắt đầu từ điểm đầu đã định. Hãy xác định cleanup hoặc reset fixture sau khi đã lưu bằng chứng.

Với test chạy song song, mỗi lần chạy nên có định danh riêng cho đối tượng, payment reference và dữ liệu liên quan. Cleanup chỉ tác động tài nguyên thuộc test run đó.

### 12.3. Không xóa trạng thái cần làm bằng chứng

Nếu mục tiêu là kiểm tra CANCELLED hoặc EXPIRED, phải xác minh và lưu bằng chứng trước khi dọn fixture. Có thể giữ bản ghi trong môi trường thử nghiệm hoặc dùng cơ chế lưu trữ phù hợp để phục vụ điều tra.

### 12.4. Xử lý khi test bị gián đoạn

Nếu test dừng giữa đường, trạng thái thực tế có thể chưa rõ. Hãy truy vấn đối tượng theo ID, xác định chuyển tiếp cuối cùng đã xảy ra và kiểm tra tác động ở các hệ thống phụ thuộc trước khi retry hoặc cleanup. Không giả định test dừng đồng nghĩa thao tác cuối chưa được xử lý.

## 13. Truy vết từ yêu cầu đến hành vi được bao phủ

Một mô hình có giá trị khi mỗi trạng thái, chuyển tiếp và bất biến có căn cứ. Có thể duy trì chuỗi truy vết:

**Requirement → Business rule → Model state/transition/guard → Coverage objective → Test path → Test case → Execution evidence / Defect**

Mỗi phần nên có mã ổn định:

| Đối tượng | Ví dụ mã | Nội dung cần lưu |
|---|---|---|
| Yêu cầu | REQ-PAY-01 | Nguồn, phiên bản và tiêu chí nghiệp vụ. |
| Trạng thái | ST-PENDING | Ý nghĩa và điều kiện tồn tại. |
| Chuyển tiếp | TR-PAY-SUCCESS | Trạng thái nguồn/đích, sự kiện, guard và tác động. |
| Bất biến | INV-PAY-UNIQUE | Điều kiện phải đúng trên các đường đi liên quan. |
| Mục tiêu bao phủ | COV-TRANSITION | Tiêu chí và danh sách phần tử cần bao phủ. |
| Đường đi | PATH-RETRY-01 | Chuỗi chuyển tiếp và điểm đầu/kết thúc. |
| Test case | TC-MBT-002 | Dữ liệu, bước, expected result và bằng chứng. |
| Lỗi | BUG-PAY-... | Đường đi tái hiện và phần mô hình liên quan. |

Khi yêu cầu thay đổi, xác định trạng thái, guard, chuyển tiếp, điểm kết thúc và đường đi nào bị ảnh hưởng. Một thay đổi từ “có thể retry” sang “không thể retry” có thể loại bỏ chuyển tiếp T5, thay đổi terminal status của PAYMENT_FAILED và làm test case cũ không còn hợp lệ.

## 14. Những lỗi thường gặp

- **Không xác định điểm đầu:** test bắt đầu từ dữ liệu không rõ nguồn hoặc trạng thái không hợp lệ. Hãy ghi trạng thái, fixture và bất biến ban đầu.
- **Chỉ dùng một điểm đầu cho mọi mục tiêu:** một số chuyển tiếp quan trọng khó kiểm tra hoặc phải đi qua quá nhiều bước không liên quan. Hãy dùng nhiều điểm đầu hợp lệ khi cần và ghi cách thiết lập.
- **Bắt đầu từ trạng thái không thể đạt:** đường đi có thể chạy trong test nhưng không đại diện cho hành vi thật. Hãy xác minh reachability hoặc nguồn tạo trạng thái.
- **Coi mọi điểm dừng là terminal state:** trạng thái trung gian như PAYMENT_FAILED có thể còn đường đi tiếp. Hãy phân biệt điểm dừng của test với trạng thái kết thúc của mô hình.
- **Kết thúc ngay sau phản hồi giao diện:** dữ liệu và tác động bất đồng bộ có thể chưa hoàn tất. Hãy dùng điều kiện dừng quan sát được và thời hạn chờ có giới hạn.
- **Không giới hạn vòng lặp:** sinh đường đi vô hạn hoặc test chạy không dừng. Hãy xác định giới hạn theo yêu cầu hoặc giới hạn sinh test có gắn nhãn riêng.
- **Chỉ đo state coverage:** nhiều chuyển tiếp và guard chưa được kiểm tra. Hãy chọn thêm transition, transition-pair hoặc path coverage theo rủi ro.
- **Tính cả chuyển tiếp bất khả thi vào mẫu số:** tỷ lệ bao phủ bị sai. Hãy xác định phần tử reachable và các ràng buộc trước khi tính.
- **Bỏ qua sự kiện lặp và đến muộn:** trạng thái có thể bị ghi nhận sai hoặc tác động trùng. Hãy mô hình hóa callback lặp, timeout và thứ tự sự kiện.
- **Không kiểm tra bất biến:** trạng thái cuối có vẻ đúng nhưng dữ liệu liên quan đã sai ở bước trung gian. Hãy xác minh bất biến sau các chuyển tiếp quan trọng.
- **Không truy vết mô hình tới yêu cầu:** khó biết vì sao một trạng thái hoặc chuyển tiếp tồn tại. Hãy gắn mã và nguồn cho từng phần tử.
- **Mô hình hóa quá chi tiết:** số trạng thái tăng vì mọi giá trị dữ liệu được tách thành trạng thái riêng. Hãy dùng tham số, guard và phân lớp khi chúng phù hợp hơn.

## 15. Checklist trước khi bàn giao mô hình và test case

Trước khi bàn giao, hãy xác nhận:

- Phạm vi và mục tiêu của mô hình được xác định.
- Đối tượng, tác nhân và hệ thống phụ thuộc được mô tả.
- Mỗi trạng thái có ý nghĩa hành vi rõ ràng.
- Các điểm đầu là trạng thái hợp lệ và có cách thiết lập lặp lại.
- Mọi điểm đầu được liên kết với mục tiêu test phù hợp.
- Các điểm kết thúc được phân biệt thành thành công, từ chối, hủy, hết hạn, chờ hoặc bàn giao.
- Điểm dừng của test path không bị nhầm với terminal state.
- Mỗi chuyển tiếp có trạng thái nguồn, hành động/sự kiện, guard, tác động và trạng thái đích.
- Các guard quan trọng được kiểm tra ở cả phía đúng và sai.
- Trạng thái không thể đạt, dead end và chuyển tiếp bất khả thi được giải thích.
- Vòng lặp có điều kiện và giới hạn phù hợp.
- Tiêu chí state, transition, transition-pair hoặc path coverage được chọn có căn cứ.
- Bất biến và tác động dữ liệu được xác minh ở các điểm liên quan.
- Sự kiện bất đồng bộ, timeout, lặp và đến muộn được cân nhắc.
- Đường đi được chuyển thành test case có dữ liệu, expected result và bằng chứng.
- Cleanup và reset bảo đảm các lần chạy độc lập.
- Mọi phần tử mô hình có liên kết tới yêu cầu và test case liên quan.
- Báo cáo phân biệt phần tử đã sinh, đã thực thi, đạt, không đạt và bị chặn.

## 16. Nguyên tắc thực hành

Hãy bắt đầu bằng việc giới hạn phạm vi và xác định hành vi cần kiểm tra. Mô tả trạng thái đầu có thể thiết lập, các chuyển tiếp cùng điều kiện, và những điểm kết thúc phù hợp với mục tiêu. Phân biệt trạng thái terminal với điểm dừng của một test path để không bỏ qua các hành vi có thể tiếp tục từ trạng thái trung gian.

Sau đó, chọn tiêu chí bao phủ theo rủi ro: state coverage để kiểm tra các trạng thái, transition coverage để kiểm tra hành vi chuyển đổi, transition-pair hoặc path coverage khi thứ tự sự kiện quan trọng, và guard/invariant coverage để xác minh điều kiện cùng tính nhất quán. Mỗi đường đi cần trở thành test case có thể lặp lại, có bằng chứng và truy vết tới yêu cầu.
