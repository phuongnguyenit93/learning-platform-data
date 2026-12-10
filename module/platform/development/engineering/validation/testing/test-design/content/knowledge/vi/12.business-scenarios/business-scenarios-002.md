# Luồng chính, luồng thay thế và tình huống ngoại lệ

## Mục tiêu học tập

Sau bài học, bạn có thể phân tích một yêu cầu thành kịch bản nghiệp vụ có tác nhân, mục tiêu và kết quả rõ ràng; mô tả luồng chính, các luồng thay thế và tình huống ngoại lệ; xác định điểm rẽ nhánh, điều kiện kích hoạt, kết quả và cách quay lại luồng chính; chuyển từng nhánh thành test case có dữ liệu và expected result; đồng thời duy trì truy vết từ quy tắc nghiệp vụ đến kịch bản, ca kiểm thử và bằng chứng thực thi.

## 1. Kịch bản nghiệp vụ là gì?

**Kịch bản nghiệp vụ (business scenario)** mô tả một hoàn cảnh sử dụng sản phẩm để đạt một mục tiêu nghiệp vụ. Kịch bản xác định ai thực hiện, bắt đầu trong điều kiện nào, tương tác với hệ thống ra sao và kết quả nghiệp vụ cần đạt là gì.

Ví dụ, với chức năng mua hàng trực tuyến, mục tiêu có thể là “khách hàng đặt một đơn hàng và thanh toán thành công”. Luồng chính mô tả đường đi bình thường để hoàn tất mục tiêu. Luồng thay thế mô tả một cách hợp lệ khác để đạt mục tiêu hoặc hoàn tất một biến thể nghiệp vụ. Tình huống ngoại lệ mô tả cách hệ thống phản ứng khi điều kiện không đáp ứng, thao tác thất bại hoặc một phụ thuộc không hoạt động như mong đợi.

Kịch bản nghiệp vụ giúp nhóm kiểm thử nhìn toàn bộ hành trình thay vì chỉ xem từng màn hình hoặc từng API riêng lẻ. Nó cho thấy các bước có quan hệ với nhau, dữ liệu được tạo và thay đổi ở đâu, cũng như những điểm có thể phát sinh rủi ro.

Một kịch bản đủ rõ thường có:

- **Mã và tên:** định danh duy nhất, nêu mục tiêu nghiệp vụ.
- **Tác nhân:** người dùng, vai trò hoặc hệ thống khởi tạo.
- **Mục tiêu:** điều tác nhân muốn hoàn thành.
- **Tiền điều kiện:** trạng thái và dữ liệu phải có trước khi bắt đầu.
- **Kích hoạt:** sự kiện bắt đầu kịch bản.
- **Luồng chính:** các bước của đường đi thông thường.
- **Luồng thay thế:** những nhánh hợp lệ khác.
- **Tình huống ngoại lệ:** các nhánh xử lý khi có lỗi hoặc điều kiện không đạt.
- **Kết quả sau cùng:** trạng thái nghiệp vụ cần tồn tại.
- **Quy tắc và yêu cầu liên quan:** căn cứ để xác định hành vi.
- **Dữ liệu và bằng chứng:** thông tin cần chuẩn bị, quan sát và lưu khi kiểm thử.

Không phải kịch bản nào cũng cần nhiều nhánh. Nếu nghiệp vụ đơn giản, một luồng chính và một vài trường hợp ngoại lệ có thể đủ. Điều quan trọng là những nhánh có ý nghĩa phải được nhận diện và có kết quả được xác nhận.

## 2. Phân biệt luồng chính, luồng thay thế và tình huống ngoại lệ

Ba loại luồng đều bắt đầu từ một mục tiêu nghiệp vụ, nhưng mô tả những cách diễn biến khác nhau.

| Loại luồng | Ý nghĩa | Ví dụ mua hàng |
|---|---|---|
| **Luồng chính (main flow)** | Đường đi thông thường khi các điều kiện dự kiến đều được đáp ứng và mục tiêu hoàn tất. | Khách chọn hàng, nhập địa chỉ, chọn giao hàng, thanh toán thành công và nhận xác nhận đơn. |
| **Luồng thay thế (alternative flow)** | Một biến thể hợp lệ của nghiệp vụ, thường được kích hoạt bởi lựa chọn hoặc điều kiện khác; có thể quay lại luồng chính hoặc kết thúc bằng một kết quả hợp lệ khác. | Khách chọn thanh toán khi nhận hàng thay vì thanh toán trực tuyến. |
| **Tình huống ngoại lệ (exception flow)** | Nhánh xử lý khi một điều kiện không đạt, dữ liệu không hợp lệ, thao tác thất bại hoặc dịch vụ phụ thuộc gặp sự cố. | Cổng thanh toán từ chối giao dịch hoặc hết thời gian chờ. |

### 2.1. Luồng chính

Luồng chính mô tả đường đi cơ bản dẫn đến mục tiêu. Mỗi bước nên thể hiện một hành động hoặc sự kiện quan trọng cùng phản hồi cần thiết của hệ thống.

Luồng chính thường giả định:

- Tác nhân có quyền thực hiện nghiệp vụ.
- Tiền điều kiện đã được đáp ứng.
- Dữ liệu đầu vào hợp lệ.
- Các dịch vụ phụ thuộc hoạt động theo điều kiện thông thường.
- Không có sự kiện ngoại lệ làm thay đổi luồng.

Luồng chính là điểm tham chiếu để xác định các điểm rẽ nhánh. Tuy nhiên, không nên mô tả nó như thể mọi người dùng hoặc mọi lần thực hiện đều phải đi theo cùng một đường. Các lựa chọn hợp lệ và ngoại lệ cần được mô hình hóa riêng.

### 2.2. Luồng thay thế

Luồng thay thế là một biến thể nghiệp vụ được hệ thống hỗ trợ. Nó có thể xuất hiện vì người dùng chọn một cách thực hiện khác, vì dữ liệu thuộc một nhóm khác hoặc vì chính sách cho phép nhiều cách hoàn thành mục tiêu.

Ví dụ:

- Khách thanh toán bằng ví điện tử thay vì thẻ.
- Khách chọn nhận hàng tại cửa hàng thay vì giao tới nhà.
- Người dùng đăng nhập bằng phương thức xác thực liên kết thay vì mật khẩu.
- Nhân viên phê duyệt theo quy trình rút gọn khi hồ sơ thuộc nhóm đủ điều kiện.

Một luồng thay thế có thể:

- Quay lại một bước cụ thể trong luồng chính.
- Tiếp tục từ một bước sau đó.
- Kết thúc bằng cùng kết quả nghiệp vụ nhưng qua cách thực hiện khác.
- Kết thúc bằng một kết quả nghiệp vụ hợp lệ khác, chẳng hạn đơn được tạo ở trạng thái chờ thanh toán.

Không nên gọi mọi nhánh khác luồng chính là ngoại lệ. Nếu hệ thống chủ động hỗ trợ một lựa chọn hợp lệ, đó thường là luồng thay thế.

### 2.3. Tình huống ngoại lệ

Tình huống ngoại lệ mô tả cách xử lý khi hệ thống không thể tiếp tục theo đường đi dự kiến hoặc phải từ chối một thao tác. Ngoại lệ không nhất thiết là lỗi kỹ thuật. Một yêu cầu bị từ chối do thiếu quyền hoặc vượt hạn mức cũng là một nhánh ngoại lệ ở góc nhìn kịch bản.

Ví dụ:

- Người dùng nhập dữ liệu sai định dạng.
- Tài khoản bị khóa.
- Sản phẩm hết hàng trước khi xác nhận đơn.
- Thanh toán bị ngân hàng từ chối.
- Dịch vụ giao hàng không phản hồi.
- Một yêu cầu gửi lại tạo nguy cơ xử lý trùng.
- Dữ liệu bị thay đổi bởi một giao dịch đồng thời.

Với mỗi ngoại lệ, cần làm rõ điều kiện kích hoạt, phản hồi, trạng thái dữ liệu, khả năng thử lại hoặc khôi phục, và cách kết thúc. Chỉ ghi “hiển thị lỗi” là chưa đủ nếu hệ thống có thể đã tạo đơn, giữ tồn kho hoặc gửi yêu cầu tới dịch vụ ngoài.

## 3. Cách xác định điểm rẽ nhánh

Một điểm rẽ nhánh là bước mà hành vi tiếp theo phụ thuộc vào lựa chọn, trạng thái hoặc kết quả của một điều kiện.

Hãy đọc luồng chính và tự hỏi tại mỗi bước:

- Người dùng có nhiều lựa chọn hợp lệ không?
- Dữ liệu có thể thuộc nhiều lớp làm thay đổi hành vi không?
- Một điều kiện nghiệp vụ có thể đạt hoặc không đạt không?
- Một dịch vụ bên ngoài có thể trả về các kết quả khác nhau không?
- Có thể xảy ra timeout, mất kết nối hoặc phản hồi đến muộn không?
- Một thao tác có thể được gửi lặp hoặc chạy đồng thời không?
- Trạng thái của đối tượng có thể thay đổi giữa lúc kiểm tra và lúc cập nhật không?

Các câu trả lời thường dẫn tới luồng thay thế hoặc tình huống ngoại lệ.

### 3.1. Phân loại điểm rẽ nhánh theo nguyên nhân

| Nguyên nhân | Loại nhánh thường gặp | Ví dụ |
|---|---|---|
| Lựa chọn của người dùng | Luồng thay thế | Chọn giao hàng tại cửa hàng hoặc giao tận nơi. |
| Nhóm dữ liệu hợp lệ khác nhau | Luồng thay thế | Khách thuộc nhóm thành viên được áp dụng mức ưu đãi riêng. |
| Quy tắc nghiệp vụ không được đáp ứng | Ngoại lệ nghiệp vụ | Đơn hàng thấp hơn ngưỡng tối thiểu. |
| Dữ liệu không hợp lệ | Ngoại lệ nhập liệu | Mã bưu chính sai định dạng. |
| Dịch vụ phụ thuộc thất bại | Ngoại lệ kỹ thuật | Cổng thanh toán trả lỗi hoặc timeout. |
| Trạng thái thay đổi đồng thời | Ngoại lệ cạnh tranh | Sản phẩm vừa hết hàng do đơn khác được xác nhận trước. |
| Thao tác lặp | Luồng thay thế hoặc ngoại lệ theo hợp đồng | Người dùng gửi lại yêu cầu tạo đơn sau khi mất phản hồi. |

Cùng một điều kiện có thể được phân loại khác nhau tùy mục tiêu nghiệp vụ và cách sản phẩm định nghĩa. Ví dụ, thanh toán khi nhận hàng là một lựa chọn được hỗ trợ; cổng thanh toán bị lỗi khi khách chọn thanh toán thẻ là ngoại lệ. Hãy dựa vào quy tắc và ý nghĩa của nhánh, không chỉ dựa vào việc nó khác luồng chính.

### 3.2. Tách một nhánh thành các bước rõ ràng

Mỗi nhánh nên có:

1. **Điểm bắt đầu:** bước hoặc sự kiện trong luồng chính nơi nhánh được kích hoạt.
2. **Điều kiện:** điều gì khiến nhánh xảy ra.
3. **Hành động:** người dùng hoặc hệ thống làm gì.
4. **Phản hồi:** hệ thống trả về hoặc hiển thị điều gì.
5. **Trạng thái:** dữ liệu và tài nguyên ở trạng thái nào sau nhánh.
6. **Điểm tiếp tục:** quay lại bước nào, kết thúc ở đâu hoặc chờ quyết định nào.
7. **Bằng chứng:** cách xác minh nhánh đã diễn ra đúng.

Ví dụ, nhánh “thanh toán bị từ chối” cần nói rõ đơn hàng có được giữ ở trạng thái chờ thanh toán hay bị hủy; tồn kho có được giữ trong một khoảng thời gian hay giải phóng ngay; người dùng có thể đổi phương thức thanh toán hay không. Các kết quả này phải xuất phát từ quy tắc đã xác nhận.

## 4. Quy trình mô tả một kịch bản nghiệp vụ

### Bước 1: Xác định mục tiêu và phạm vi

Viết mục tiêu bằng một câu thể hiện giá trị nghiệp vụ, ví dụ: “Khách hàng hoàn tất việc đặt một đơn hàng có sản phẩm còn hàng.”

Xác định điểm bắt đầu và điểm kết thúc của kịch bản. Không mở rộng sang các hoạt động không thuộc mục tiêu, trừ khi chúng ảnh hưởng tới kết quả cần kiểm tra.

### Bước 2: Xác định tác nhân và hệ thống liên quan

Ghi rõ ai khởi tạo, ai phê duyệt và hệ thống nào tham gia. Có thể gồm người dùng cuối, nhân viên vận hành, hệ thống thanh toán, dịch vụ tồn kho hoặc hệ thống thông báo.

Phân biệt tác nhân chính với hệ thống phụ thuộc. Tác nhân chính theo đuổi mục tiêu nghiệp vụ; hệ thống phụ thuộc cung cấp một phần khả năng để mục tiêu được hoàn thành.

### Bước 3: Ghi tiền điều kiện và kích hoạt

Tiền điều kiện mô tả trạng thái phải có trước khi bắt đầu, chẳng hạn khách hàng đã đăng nhập, giỏ hàng có ít nhất một sản phẩm và địa chỉ giao hàng hợp lệ.

Kích hoạt là sự kiện bắt đầu kịch bản, chẳng hạn khách chọn “Đặt hàng”. Không nhầm tiền điều kiện với kết quả của bước đầu tiên.

### Bước 4: Viết luồng chính

Viết theo thứ tự thời gian. Mỗi bước nên có hành động và phản hồi có ý nghĩa.

Tránh viết quá chi tiết ở mức thao tác chuột như “nhấp vào nút ở góc phải” nếu mục tiêu là mô tả nghiệp vụ. Những chỉ dẫn giao diện cụ thể thuộc test procedure và có thể thay đổi khi thiết kế giao diện thay đổi.

### Bước 5: Tìm các lựa chọn thay thế

Tại mỗi bước, xác định các lựa chọn hợp lệ khác. Gắn mã nhánh, điều kiện kích hoạt và bước quay lại nếu có.

Ví dụ: tại bước chọn phương thức thanh toán, người dùng có thể chọn thẻ, ví điện tử hoặc thanh toán khi nhận hàng. Mỗi phương thức có thể có bước xử lý riêng và kết quả trạng thái khác nhau.

### Bước 6: Tìm tình huống ngoại lệ

Xem xét dữ liệu sai, quyền không đủ, điều kiện nghiệp vụ không đạt, dịch vụ không phản hồi, timeout, xung đột đồng thời và thao tác lặp. Với mỗi trường hợp, xác định hành vi từ chối, trạng thái dữ liệu và khả năng phục hồi.

### Bước 7: Xác nhận các kết quả và quy tắc chưa rõ

Đối chiếu từng nhánh với yêu cầu hoặc quyết định có thẩm quyền. Nếu chưa rõ hệ thống phải giữ hay hủy đơn sau thanh toán thất bại, ghi câu hỏi làm rõ. Không tự chọn một hành vi làm expected result chính thức.

### Bước 8: Chuyển nhánh thành test case và truy vết

Tạo test case cho các nhánh có ý nghĩa, chọn dữ liệu đại diện, ghi kết quả mong đợi và liên kết tới yêu cầu, condition hoặc quy tắc. Xác định nhánh nào cần kiểm thử thủ công, tự động hoặc kiểm thử tích hợp.

## 5. Ví dụ xuyên suốt: đặt hàng trực tuyến

Giả sử chủ sở hữu nghiệp vụ đã xác nhận các quy tắc minh họa sau:

- Khách hàng đang hoạt động có thể đặt sản phẩm còn hàng.
- Đơn hàng cần có địa chỉ giao hàng hợp lệ nếu chọn giao tận nơi.
- Khách có thể chọn giao tận nơi hoặc nhận tại cửa hàng.
- Thanh toán trực tuyến phải được xác nhận thành công trước khi đơn chuyển sang trạng thái PAID.
- Nếu khách chọn thanh toán khi nhận hàng và đáp ứng điều kiện áp dụng, đơn có thể được tạo ở trạng thái COD_PENDING.
- Nếu thanh toán trực tuyến bị từ chối, đơn giữ ở trạng thái PAYMENT_FAILED để khách có thể chọn phương thức khác theo chính sách.
- Nếu yêu cầu thanh toán timeout và kết quả từ cổng thanh toán chưa rõ, hệ thống phải tra cứu giao dịch trước khi gửi lại để tránh ghi nhận thanh toán trùng.
- Khi sản phẩm không còn hàng trước khi xác nhận đơn, hệ thống không được tạo đơn đã xác nhận cho số lượng vượt tồn kho.

Đây là quy tắc giả định đã được xác nhận trong ví dụ học tập. Khi áp dụng vào sản phẩm thật, hãy dùng đúng trạng thái, chính sách thanh toán, tồn kho và điều kiện COD đã được phê duyệt.

### 5.1. Thông tin kịch bản

| Trường | Nội dung |
|---|---|
| Scenario ID | BS-ORDER-001 |
| Tên | Khách hàng đặt hàng và chọn phương thức nhận/thanh toán |
| Tác nhân chính | Khách hàng đang hoạt động |
| Hệ thống liên quan | Giỏ hàng, đơn hàng, tồn kho, giao hàng, thanh toán |
| Mục tiêu | Tạo đơn hàng hợp lệ với phương thức nhận và thanh toán được hỗ trợ |
| Tiền điều kiện | Khách đã đăng nhập; giỏ hàng có sản phẩm; sản phẩm và số lượng được ghi nhận; các dịch vụ cần thiết sẵn sàng |
| Kích hoạt | Khách xác nhận thao tác đặt hàng |
| Kết quả thành công | Đơn hàng được tạo ở trạng thái phù hợp với phương thức thanh toán; dữ liệu đơn và số lượng được nhất quán |
| Yêu cầu liên quan | Quy tắc đặt hàng, tồn kho, địa chỉ, phương thức nhận và thanh toán |

### 5.2. Luồng chính: giao tận nơi và thanh toán trực tuyến thành công

1. Khách hàng mở giỏ hàng và xem các sản phẩm đã chọn.
2. Hệ thống kiểm tra sản phẩm, số lượng và giá hiện tại.
3. Khách chọn địa chỉ giao hàng đã lưu hoặc nhập địa chỉ mới hợp lệ.
4. Hệ thống xác định khu vực giao hàng và phương thức giao khả dụng.
5. Khách chọn giao tận nơi và phương thức thanh toán trực tuyến.
6. Hệ thống tính tổng tiền, phí và ưu đãi theo quy tắc đã xác nhận.
7. Khách xác nhận đặt hàng.
8. Hệ thống kiểm tra lại tồn kho và điều kiện đặt hàng trước khi xác nhận.
9. Hệ thống tạo đơn hàng ở trạng thái chờ thanh toán và khởi tạo yêu cầu thanh toán.
10. Cổng thanh toán xác nhận giao dịch thành công.
11. Hệ thống ghi nhận thanh toán, chuyển đơn sang PAID và cập nhật trạng thái tồn kho theo quy tắc.
12. Hệ thống hiển thị mã đơn hàng và gửi xác nhận theo kênh được cấu hình.

Kết quả sau cùng cần được xác minh ở cả góc nhìn khách hàng và dữ liệu nghiệp vụ: đơn hàng tồn tại đúng khách, đúng sản phẩm và số lượng; trạng thái thanh toán là PAID; số tiền được ghi nhận đúng một lần; trạng thái tồn kho phù hợp; thông tin xác nhận có mã đơn hàng chính xác.

### 5.3. Luồng thay thế A1: nhận hàng tại cửa hàng

**Điểm bắt đầu:** bước 3 của luồng chính, khi khách chọn cách nhận hàng.

**Điều kiện:** cửa hàng được chọn đang hỗ trợ sản phẩm và có khả năng nhận đơn theo quy tắc.

1. Khách chọn “Nhận tại cửa hàng”.
2. Hệ thống hiển thị các cửa hàng đủ điều kiện.
3. Khách chọn một cửa hàng.
4. Hệ thống kiểm tra khả năng đáp ứng tại cửa hàng đã chọn.
5. Hệ thống lưu địa điểm nhận và thời gian dự kiến nếu chính sách yêu cầu.
6. Kịch bản quay lại bước 5 của luồng chính để khách chọn phương thức thanh toán.

**Kết quả:** đơn hàng được gắn với cửa hàng nhận đã chọn; không tạo yêu cầu giao tận nơi; các bước thanh toán tiếp tục theo phương thức được chọn.

**Điểm cần kiểm tra:** cửa hàng không hỗ trợ sản phẩm, cửa hàng ngừng nhận đơn hoặc khả năng đáp ứng thay đổi trước khi xác nhận. Nếu các trường hợp này được hỗ trợ bằng cách chọn cửa hàng khác, đó là nhánh thay thế tiếp theo; nếu hệ thống từ chối do không còn phương án, đó là ngoại lệ.

### 5.4. Luồng thay thế A2: thanh toán khi nhận hàng

**Điểm bắt đầu:** bước 5 của luồng chính.

**Điều kiện:** khách, địa chỉ và đơn hàng đáp ứng chính sách COD đã xác nhận.

1. Khách chọn phương thức “Thanh toán khi nhận hàng”.
2. Hệ thống kiểm tra khu vực, giá trị đơn và điều kiện COD.
3. Hệ thống hiển thị số tiền cần thu khi giao hàng.
4. Khách xác nhận đặt hàng.
5. Hệ thống kiểm tra lại tồn kho và điều kiện đặt hàng.
6. Hệ thống tạo đơn ở trạng thái COD_PENDING.
7. Hệ thống hiển thị mã đơn và hướng dẫn nhận hàng.

**Kết quả:** đơn được tạo ở trạng thái chờ thu tiền khi giao hàng; không có giao dịch thanh toán trực tuyến được ghi nhận thành công.

Luồng này kết thúc với trạng thái nghiệp vụ hợp lệ khác với PAID. Không được dùng tiêu chí “đơn phải PAID” cho test case COD nếu quy tắc đã xác định COD_PENDING là trạng thái mong đợi.

### 5.5. Tình huống ngoại lệ E1: sản phẩm hết hàng trước khi xác nhận

**Điểm bắt đầu:** bước 8 của luồng chính.

**Điều kiện:** tồn kho khả dụng đã thay đổi do một đơn hàng hoặc giao dịch khác.

1. Hệ thống kiểm tra lại số lượng khả dụng.
2. Hệ thống phát hiện số lượng không còn đủ.
3. Hệ thống không xác nhận đơn với số lượng vượt tồn kho.
4. Hệ thống thông báo sản phẩm hoặc số lượng không còn đáp ứng.
5. Hệ thống giữ hoặc cập nhật giỏ hàng theo quy tắc đã xác nhận.
6. Khách có thể điều chỉnh số lượng, chọn sản phẩm khác hoặc kết thúc thao tác.

**Kết quả:** không có đơn đã xác nhận vượt tồn kho; dữ liệu giữ chỗ hoặc tồn kho không bị trừ sai.

Cần làm rõ liệu hệ thống có tạo đơn nháp, giữ các sản phẩm còn lại hay xóa toàn bộ giỏ. Nếu yêu cầu chưa xác định, ghi câu hỏi mở và chưa chốt expected result cho phần đó.

### 5.6. Tình huống ngoại lệ E2: thanh toán bị từ chối

**Điểm bắt đầu:** bước 10 của luồng chính.

**Điều kiện:** cổng thanh toán trả về kết quả từ chối rõ ràng.

1. Hệ thống nhận kết quả thanh toán bị từ chối.
2. Hệ thống ghi nhận trạng thái thanh toán thất bại theo mã giao dịch.
3. Đơn chuyển sang PAYMENT_FAILED theo quy tắc ví dụ.
4. Hệ thống hiển thị thông tin thất bại phù hợp.
5. Khách có thể chọn phương thức khác hoặc thử lại theo chính sách.
6. Nếu khách chọn phương thức khác, kịch bản quay lại bước 5; nếu khách dừng, kịch bản kết thúc với đơn ở trạng thái đã quy định.

**Kết quả:** không ghi nhận thanh toán thành công; không trừ tiền hai lần; đơn và tồn kho ở trạng thái phù hợp với chính sách giữ hàng.

Cần kiểm tra riêng việc giữ tồn kho trong thời gian chờ thanh toán và thời điểm giải phóng nếu khách không tiếp tục. Đây là một quy tắc có thể cần thời hạn cụ thể.

### 5.7. Tình huống ngoại lệ E3: yêu cầu thanh toán timeout

**Điểm bắt đầu:** bước 10 của luồng chính.

**Điều kiện:** hệ thống không nhận được phản hồi trong thời hạn chờ; kết quả ở cổng thanh toán chưa xác định.

1. Hệ thống ghi nhận yêu cầu thanh toán đã gửi và mã tham chiếu/correlation ID.
2. Hệ thống đánh dấu kết quả thanh toán là chưa xác định hoặc trạng thái chờ tra cứu theo mô hình đã xác nhận.
3. Hệ thống không gửi một yêu cầu thanh toán mới có thể tạo giao dịch trùng.
4. Hệ thống tra cứu trạng thái giao dịch bằng mã tham chiếu hoặc chờ cơ chế thông báo xác nhận.
5. Nếu kết quả là thành công, hệ thống ghi nhận thanh toán đúng một lần và cập nhật đơn.
6. Nếu kết quả là thất bại, hệ thống chuyển sang trạng thái thất bại đã quy định và cho phép xử lý tiếp theo.
7. Nếu vẫn chưa có kết quả, hệ thống giữ trạng thái chờ và hiển thị thông tin phù hợp; quy trình đối soát tiếp tục theo chính sách.

**Kết quả:** không có thanh toán trùng; trạng thái đơn không được tự kết luận thành công hoặc thất bại khi chưa có căn cứ.

Timeout khác với từ chối thanh toán. Từ chối là kết quả đã biết; timeout có thể để lại kết quả chưa rõ vì dịch vụ ngoài đã xử lý nhưng phản hồi bị mất. Test case cần phân biệt hai tình huống này.

### 5.8. Tình huống ngoại lệ E4: phương thức COD không đủ điều kiện

**Điểm bắt đầu:** bước 5 của luồng chính, khi khách chọn phương thức thanh toán.

**Điều kiện:** khách chọn COD nhưng đơn hàng, địa chỉ hoặc khu vực không đáp ứng chính sách COD đã xác nhận.

1. Khách chọn “Thanh toán khi nhận hàng”.
2. Hệ thống kiểm tra các điều kiện áp dụng COD.
3. Hệ thống xác định ít nhất một điều kiện không đạt.
4. Hệ thống từ chối phương thức COD và thông báo lý do theo quy tắc đã xác nhận.
5. Hệ thống giữ nguyên dữ liệu đơn ở trạng thái chưa xác nhận; không tạo khoản phải thu COD hoặc yêu cầu giao hàng nếu quy tắc không cho phép.
6. Nếu còn phương thức thanh toán khác, khách có thể chọn phương thức đó và quay lại bước chọn thanh toán; nếu không, kịch bản kết thúc theo trạng thái đã quy định.

**Kết quả:** COD không được chọn cho đơn không đủ điều kiện; không phát sinh trạng thái COD_PENDING hoặc tác động giao hàng ngoài dự kiến.

Nếu chính sách chưa xác định có thể đổi sang phương thức khác hay phải hủy thao tác đặt hàng, hãy ghi câu hỏi làm rõ. Không tự giả định hệ thống luôn giữ giỏ hàng hoặc tạo đơn nháp.

## 6. Mô hình hóa quan hệ giữa các luồng

Một kịch bản có thể được mô tả bằng danh sách bước có tham chiếu hoặc sơ đồ luồng. Mục tiêu là làm rõ nhánh bắt đầu ở đâu, kết thúc ở đâu và có quay lại luồng chính hay không.

Ví dụ tổng quát:

    Bắt đầu
      |
      v
    Kiểm tra giỏ hàng và tồn kho
      |
      +-- Không đủ hàng ------> E1: Báo không đủ hàng
      |                           |
      |                           +--> Điều chỉnh giỏ / Kết thúc
      |
      v
    Chọn cách nhận hàng
      |
      +-- Nhận tại cửa hàng --> A1: Chọn cửa hàng --+
      |                                             |
      +-- Giao tận nơi -----------------------------+
                                                    |
                                                    v
                                          Chọn phương thức thanh toán
                                                    |
                         +--------------------------+----------------------+
                         |                          |                      |
                         v                          v                      v
                    Thanh toán online           COD hợp lệ             COD không hợp lệ
                         |                          |                      |
                         v                          v                      v
                    Gửi yêu cầu               A2: Tạo COD_PENDING      E4: Từ chối COD
                         |
             +-----------+------------+
             |                        |
             v                        v
         Thành công                 Từ chối / Timeout
             |                        |
             v                 +------+------+
           PAID                |             |
                               v             v
                        PAYMENT_FAILED   E3: Tra cứu kết quả

Sơ đồ chỉ minh họa các nhánh chính của ví dụ. Khi triển khai, cần bổ sung các điểm kết thúc, điều kiện quay lại và trạng thái chính xác theo quy tắc của hệ thống.

### 6.1. Dùng mã tham chiếu cho nhánh

Đặt mã cho từng nhánh giúp liên kết tài liệu và test case:

- **A1, A2:** luồng thay thế.
- **E1, E2, E3, E4:** tình huống ngoại lệ.
- **BS-ORDER-001:** kịch bản nghiệp vụ tổng.
- **TC-ORDER-...:** các ca kiểm thử được tạo từ nhánh.

Tên mã có thể theo chuẩn của nhóm. Điều quan trọng là mã duy nhất, ổn định và có thể truy vết.

### 6.2. Ghi rõ điểm quay lại

Nếu một nhánh quay lại luồng chính, ghi rõ bước quay lại. Không viết “tiếp tục quy trình” vì người đọc có thể hiểu khác nhau.

Ví dụ:

- A1 quay lại bước 5 để chọn phương thức thanh toán.
- E2 cho phép thử phương thức khác và quay lại bước 5.
- E1 yêu cầu điều chỉnh giỏ, sau đó quay lại bước 2 để kiểm tra sản phẩm và số lượng.
- E3 có thể tiếp tục xử lý khi kết quả tra cứu đã rõ; nếu chưa rõ, kết thúc ở trạng thái chờ và chuyển sang đối soát.

## 7. Chuyển luồng thành test case

Một kịch bản nghiệp vụ thường tạo ra nhiều test case. Không nên tạo duy nhất một ca cho luồng chính rồi coi toàn bộ kịch bản đã được kiểm thử.

### 7.1. Lập ma trận bao phủ luồng

Từ ví dụ đặt hàng, có thể lập ma trận ban đầu:

| Mã nhánh | Điều kiện kích hoạt | Test case minh họa | Kết quả cần xác minh |
|---|---|---|---|
| Main | Hàng còn đủ; giao tận nơi; thanh toán trực tuyến thành công | TC-ORDER-001 | Đơn PAID, thanh toán ghi nhận một lần, dữ liệu đơn đúng. |
| A1 | Khách chọn nhận tại cửa hàng | TC-ORDER-002 | Đơn gắn đúng cửa hàng, không phát sinh giao tận nơi. |
| A2 | COD được phép | TC-ORDER-003 | Đơn COD_PENDING, chưa ghi nhận thanh toán trực tuyến. |
| E1 | Tồn kho không đủ ở bước xác nhận | TC-ORDER-004 | Không có đơn xác nhận vượt tồn kho. |
| E2 | Cổng thanh toán từ chối | TC-ORDER-005 | PAYMENT_FAILED, không ghi nhận thanh toán thành công. |
| E3 | Thanh toán timeout, kết quả chưa rõ | TC-ORDER-006 | Tra cứu trước khi gửi lại; không tạo thanh toán trùng. |
| E4 | COD không đáp ứng chính sách | TC-ORDER-007 | COD bị từ chối với kết quả theo quy tắc đã xác nhận. |

Ma trận này là bản đồ phạm vi. Mỗi test case cần được chi tiết hóa bằng dữ liệu, tiền điều kiện, hành động và expected result.

### 7.2. Ví dụ đặc tả test case cho luồng chính

| Trường | Nội dung |
|---|---|
| Test case ID | TC-ORDER-001 |
| Scenario / Branch | BS-ORDER-001 / Main |
| Mục tiêu | Xác minh đặt hàng và thanh toán trực tuyến thành công. |
| Tiền điều kiện | Khách ACTIVE; sản phẩm còn đủ số lượng; địa chỉ giao hợp lệ; cổng thanh toán giả lập sẵn sàng. |
| Dữ liệu | Một sản phẩm, số lượng 2; giá và phí theo fixture; thẻ thanh toán giả lập được chấp nhận. |
| Bước chính | Xác nhận giỏ, chọn địa chỉ, chọn giao tận nơi, chọn thanh toán trực tuyến, xác nhận đặt hàng. |
| Kết quả mong đợi | Có mã đơn; cổng thanh toán trả thành công; đơn ở trạng thái PAID. |
| Điều kiện sau | Đơn tham chiếu đúng khách và sản phẩm; khoản thanh toán được ghi nhận đúng một lần; tồn kho được cập nhật theo quy tắc. |
| Bằng chứng | Order ID, payment reference, phản hồi API, trạng thái đơn và tồn kho. |

### 7.3. Ví dụ đặc tả test case cho ngoại lệ timeout

| Trường | Nội dung |
|---|---|
| Test case ID | TC-ORDER-006 |
| Scenario / Branch | BS-ORDER-001 / E3 |
| Mục tiêu | Xác minh hệ thống xử lý timeout mà không tạo thanh toán trùng. |
| Tiền điều kiện | Đơn ở trạng thái chờ thanh toán; cổng thanh toán giả lập đã nhận yêu cầu nhưng phản hồi ban đầu bị trì hoãn. |
| Dữ liệu | Một payment reference duy nhất; kết quả tra cứu sau đó được cấu hình là thành công. |
| Bước chính | Gửi yêu cầu thanh toán; mô phỏng timeout; yêu cầu hệ thống tra cứu giao dịch; trả kết quả thành công khi tra cứu. |
| Kết quả mong đợi | Hệ thống ghi nhận giao dịch thành công một lần; đơn chuyển sang PAID; không tạo giao dịch thanh toán thứ hai. |
| Bằng chứng | Correlation ID, payment reference, số lần gửi yêu cầu, số giao dịch được ghi nhận và trạng thái đơn. |

Kết quả tra cứu thành công trong ví dụ là một biến thể cụ thể của timeout. Nên bổ sung ca khác khi tra cứu trả thất bại hoặc vẫn chưa có kết quả, vì các nhánh đó có trạng thái và hành vi tiếp theo khác nhau.

## 8. Kiểm thử độ bao phủ giữa các luồng

Độ bao phủ kịch bản không chỉ là số bước đã chạy. Cần xác định rõ nhóm muốn chứng minh điều gì.

### 8.1. Bao phủ luồng chính

Xác minh đường đi thông thường hoàn thành mục tiêu, dữ liệu và trạng thái cuối chính xác. Luồng chính thường là nền tảng cho các ca thay thế và ngoại lệ.

### 8.2. Bao phủ từng luồng thay thế

Mỗi lựa chọn nghiệp vụ quan trọng cần ít nhất một ca đại diện. Nếu một phương thức thanh toán có cách xử lý, trạng thái hoặc tác động khác nhau, cần kiểm thử riêng.

### 8.3. Bao phủ từng tình huống ngoại lệ

Xác minh điều kiện kích hoạt ngoại lệ, phản hồi, trạng thái dữ liệu và khả năng tiếp tục hoặc phục hồi. Với lỗi tích hợp, cần kiểm tra cả phía hệ thống chính và trạng thái ở dịch vụ phụ thuộc nếu môi trường cho phép.

### 8.4. Bao phủ điểm quay lại và điểm kết thúc

Một nhánh có thể quay lại luồng chính. Hãy kiểm tra cả việc nhánh được xử lý đúng và việc luồng tiếp tục từ đúng bước. Nhánh kết thúc cần xác minh trạng thái cuối, tài nguyên được giữ hoặc giải phóng và thông tin người dùng nhận được.

### 8.5. Bao phủ tổ hợp nhánh có rủi ro

Không cần kiểm tra mọi tích tổ hợp nếu chúng không có ý nghĩa hoặc không thể xảy ra. Tuy nhiên, cần cân nhắc các kết hợp có thể làm thay đổi kết quả, ví dụ thanh toán timeout đồng thời tồn kho hết hạn giữ chỗ, hoặc người dùng gửi lại yêu cầu khi trạng thái đơn chưa rõ.

Chọn tổ hợp dựa trên quy tắc nghiệp vụ và đánh giá rủi ro. Nếu hai nhánh độc lập nhưng cùng ảnh hưởng dữ liệu, cần xem xét tác động khi chúng xảy ra đồng thời.

## 9. Những điểm cần chú ý khi thiết kế ngoại lệ

### 9.1. Phân biệt từ chối nghiệp vụ và lỗi kỹ thuật

Từ chối nghiệp vụ là kết quả có chủ đích theo quy tắc, chẳng hạn COD không được hỗ trợ ở khu vực đó. Lỗi kỹ thuật là hệ thống hoặc dịch vụ phụ thuộc không thể xử lý như dự kiến, chẳng hạn kết nối bị gián đoạn.

Hai trường hợp có thể hiển thị thông báo giống nhau nhưng có ý nghĩa vận hành và cách khôi phục khác nhau. Test case cần phân biệt nguồn gốc và trạng thái sau cùng.

### 9.2. Phân biệt timeout với thất bại rõ ràng

Khi nhận kết quả từ chối rõ ràng, hệ thống biết giao dịch không thành công theo phản hồi đó. Khi timeout, hệ thống có thể chưa biết dịch vụ đã xử lý hay chưa.

Do đó, không nên mặc định timeout đồng nghĩa thất bại. Cần xác định cơ chế tra cứu, callback, đối soát hoặc khóa idempotency để tránh tạo giao dịch lặp.

### 9.3. Kiểm tra tính nhất quán giữa các hệ thống

Một nghiệp vụ có thể cập nhật nhiều hệ thống: đơn hàng, thanh toán, tồn kho, giao hàng và thông báo. Khi một bước thất bại, cần xác minh:

- Hệ thống nào đã ghi nhận thay đổi?
- Có thao tác bù trừ hoặc hoàn tác không?
- Có tài nguyên nào đang được giữ tạm?
- Trạng thái cuối giữa các hệ thống có nhất quán không?
- Nếu xử lý bất đồng bộ, sự kiện hoặc job nào cần hoàn tất trước khi đánh giá?

Không giả định mọi thao tác nhiều hệ thống đều nằm trong một giao dịch nguyên tử. Hãy dựa trên kiến trúc và quy tắc đã xác nhận để thiết kế kỳ vọng.

### 9.4. Kiểm tra thử lại và thao tác lặp

Người dùng có thể nhấn gửi nhiều lần, trình duyệt gửi lại request hoặc hệ thống tự retry. Hãy xác định:

- Yêu cầu có mã định danh chống lặp không?
- Gửi lại cùng yêu cầu tạo bản ghi mới hay trả về kết quả trước?
- Hành động có an toàn khi thực hiện nhiều lần không?
- Nếu lần đầu timeout nhưng đã xử lý, lần sau phải nhận được kết quả nào?
- Có giới hạn retry hoặc khoảng chờ không?

Đây là các điều kiện quan trọng với thanh toán, tạo đơn, đặt chỗ và các thao tác có tác động tài chính hoặc giữ tài nguyên.

### 9.5. Xác định cách phục hồi và trạng thái cuối

Với mỗi ngoại lệ, hãy ghi một trong các khả năng:

- Người dùng sửa dữ liệu và tiếp tục.
- Người dùng chọn phương án khác.
- Hệ thống tự thử lại theo chính sách.
- Hệ thống chờ kết quả hoặc đối soát.
- Giao dịch bị hủy và tài nguyên được giải phóng.
- Yêu cầu được chuyển cho nhân viên xử lý.
- Kịch bản kết thúc với trạng thái thất bại đã xác định.

Không để nhánh kết thúc ở câu “hiển thị lỗi” nếu dữ liệu hoặc tài nguyên đã thay đổi trước đó.

## 10. Quản lý kịch bản và truy vết

Mỗi kịch bản và nhánh nên có mã ổn định. Có thể dùng bảng quản lý sau:

| Trường | Nội dung |
|---|---|
| Scenario ID | Mã duy nhất của kịch bản. |
| Business objective | Mục tiêu nghiệp vụ. |
| Actor | Tác nhân chính và vai trò liên quan. |
| Preconditions | Trạng thái và dữ liệu ban đầu. |
| Trigger | Sự kiện bắt đầu. |
| Main flow | Các bước của luồng chính. |
| Alternative branches | Mã nhánh, điều kiện, bước và điểm quay lại. |
| Exception branches | Mã ngoại lệ, nguyên nhân, phản hồi và trạng thái sau cùng. |
| Postconditions | Trạng thái nghiệp vụ sau khi kết thúc. |
| Requirement references | Yêu cầu, quy tắc và quyết định nguồn. |
| Test case references | Các ca bao phủ từng nhánh. |
| Execution evidence | Kết quả thực tế, log và bằng chứng. |

Chuỗi truy vết có thể là:

**Requirement → Business rule → Business scenario → Main/Alternative/Exception branch → Test condition → Test case → Execution result / Defect**

Ví dụ, quy tắc thanh toán timeout liên kết tới nhánh E3 của BS-ORDER-001, rồi tới TC-ORDER-006. Khi phát hiện lỗi thanh toán trùng, nhóm có thể truy ngược từ defect tới ca, nhánh, quy tắc idempotency và yêu cầu nguồn.

Khi yêu cầu thay đổi, hãy xác định nhánh nào bị ảnh hưởng, test case nào cần cập nhật và những ca hồi quy nào cần chạy lại. Nếu một nhánh bị loại bỏ, lưu quyết định và trạng thái thay thế để tránh các ca cũ tiếp tục được thực thi theo quy tắc đã hết hiệu lực.

## 11. Những lỗi thường gặp khi mô tả kịch bản

- **Chỉ mô tả luồng chính:** các lựa chọn hợp lệ và ngoại lệ bị bỏ sót. Hãy rà soát điểm rẽ nhánh ở từng bước quan trọng.
- **Gọi mọi nhánh là ngoại lệ:** phương thức nghiệp vụ hợp lệ bị xem như lỗi. Hãy phân biệt lựa chọn được hỗ trợ với tình huống hệ thống phải xử lý thất bại.
- **Viết nhánh mà không có điều kiện kích hoạt:** người thực thi không biết khi nào cần chạy nhánh. Hãy ghi rõ điều kiện hoặc sự kiện bắt đầu.
- **Không chỉ rõ điểm quay lại:** luồng thay thế trở nên mơ hồ và dễ bị thực thi sai thứ tự. Hãy ghi bước tiếp tục hoặc điểm kết thúc.
- **Chỉ kiểm tra thông báo:** trạng thái đơn, thanh toán, tồn kho hoặc tài nguyên có thể sai dù thông báo đúng. Hãy xác minh cả kết quả nghiệp vụ và dữ liệu liên quan.
- **Coi timeout là thất bại:** hệ thống có thể đã xử lý yêu cầu nhưng phản hồi bị mất. Hãy tra cứu trạng thái trước khi retry.
- **Không kiểm tra thao tác lặp:** người dùng hoặc hệ thống retry có thể tạo giao dịch trùng. Hãy xác định hành vi idempotent và kiểm thử theo hợp đồng.
- **Bỏ qua hệ thống phụ thuộc:** kịch bản đầu cuối có thể chỉ kiểm tra màn hình mà không xác minh trạng thái ở dịch vụ liên quan. Hãy chọn bằng chứng phù hợp với ranh giới hệ thống.
- **Tạo quá nhiều tổ hợp không có giá trị:** số ca tăng nhưng không bổ sung độ bao phủ có ý nghĩa. Hãy chọn theo quy tắc, điều kiện tương tác và rủi ro.
- **Tự suy diễn kết quả ngoại lệ:** expected result không có căn cứ. Hãy ghi câu hỏi làm rõ và giữ nhánh ở trạng thái chưa xác nhận.

## 12. Checklist trước khi bàn giao

Trước khi bàn giao kịch bản và bộ test case, hãy kiểm tra:

- Mục tiêu, tác nhân, phạm vi và điểm kết thúc được mô tả rõ.
- Tiền điều kiện và sự kiện kích hoạt có thể xác minh.
- Luồng chính thể hiện đường đi thông thường và kết quả nghiệp vụ.
- Các lựa chọn hợp lệ được xem xét thành luồng thay thế.
- Dữ liệu không hợp lệ, từ chối nghiệp vụ và lỗi kỹ thuật được xem xét thành tình huống ngoại lệ.
- Mỗi nhánh có mã, điều kiện kích hoạt, hành động và kết quả.
- Điểm quay lại hoặc điểm kết thúc của nhánh được ghi rõ.
- Trạng thái dữ liệu và tài nguyên sau ngoại lệ được xác định.
- Timeout được phân biệt với thất bại rõ ràng.
- Retry, thao tác lặp và xử lý đồng thời được cân nhắc theo rủi ro.
- Các hệ thống phụ thuộc và tác động liên hệ thống được xem xét.
- Mỗi nhánh quan trọng có test case và expected result có thể quan sát.
- Có liên kết từ yêu cầu tới nhánh, test case và bằng chứng.
- Các giả định và câu hỏi chưa xác nhận được đánh dấu riêng.
- Phạm vi hồi quy sau thay đổi được xác định.

## 13. Nguyên tắc thực hành

Hãy bắt đầu từ mục tiêu nghiệp vụ và viết luồng chính đủ rõ để làm đường tham chiếu. Tại mỗi bước, tìm các lựa chọn hợp lệ và các điều kiện có thể làm luồng thất bại. Mô tả mỗi nhánh bằng điều kiện kích hoạt, hành động, phản hồi, trạng thái và điểm tiếp tục hoặc kết thúc. Sau đó, chọn các nhánh có ý nghĩa và rủi ro để chuyển thành test case có dữ liệu cùng expected result cụ thể.

Một kịch bản tốt cho thấy hệ thống hoạt động trong điều kiện bình thường, hỗ trợ những lựa chọn nghiệp vụ nào và xử lý ra sao khi có ngoại lệ. Khi các nhánh được truy vết đến test case và bằng chứng, nhóm có thể đánh giá độ bao phủ theo hành vi thực tế, điều tra lỗi đầu cuối và cập nhật kiểm thử khi quy tắc nghiệp vụ thay đổi.
