# Thiết kế bước chọn người nhận, địa chỉ và thông tin xuất chứng từ

> **Trọng tâm bài học:** Thiết kế ba bản dữ kiện người nhận, nơi nhận và chứng từ để khách xác nhận đúng tập hàng, phương án cùng số phải trả. **Nguyên tắc cốt lõi:** Sao chép để điền không phải liên kết để sửa lịch sử; người nhận hàng hay chủ thể chứng từ không tự đổi quyền ưu đãi, nơi giao hoặc nguồn hoàn của giao dịch.

## Mục tiêu học tập

- Phân biệt người mua, chủ thể quyền, người nhận, người trả và chủ thể/kênh nhận chứng từ trong cùng lượt chốt.
- Thiết kế bộ trường và trạng thái kiểm tra theo giao tận nơi, nhận tại điểm và loại đầu ra, không dùng một mẫu bắt buộc cho mọi nhánh.
- Tính tác động của đổi nơi nhận lên tập mua, ưu đãi, phí và tiền hoàn từng đơn vị từ bản đã chấp nhận.
- Đặc tả bản đồng ý theo phiên bản để xử lý nhiều tab, phản hồi cũ, chỗ giữ cuối và yêu cầu chưa rõ kết quả.
- Kiểm chứng giới hạn người xem cùng trạng thái phát hành, gửi, giao và hoàn độc lập bằng tiêu chí có kết quả quan sát được.

## 1. Ba nhóm thông tin phục vụ ba nghĩa vụ khác nhau

Một khách đặt hàng bằng tài khoản của mình, nhờ giao cho người thân và muốn chứng từ mang thông tin công ty. Nếu bước chốt đơn chỉ có một biểu mẫu “Thông tin khách hàng”, hệ thống dễ dùng tên công ty làm người nhận, lấy địa chỉ xuất chứng từ để tính phí giao hoặc gửi mọi nội dung đơn cho một người chỉ được nhờ nhận kiện. Lỗi không nằm ở việc thiếu một ô nhập, mà ở việc chưa xác định thông tin đó dùng để quyết định nghĩa vụ nào.

Bài này phân tích ba nhóm dữ liệu trong **Chốt đơn**:

- **Người nhận:** người được chỉ định nhận hàng hoặc được liên hệ để thực hiện phương án nhận. Người này có thể khác người mua, người trả tiền và chủ thể hưởng ưu đãi.
- **Địa chỉ hoặc điểm nhận:** đầu vào để xác định có phục vụ được hay không, dùng nguồn hàng nào, có phương án giao nào và khách phải trả phí nào.
- **Thông tin xuất chứng từ:** căn cứ lập đầu ra theo loại chứng từ mà giao dịch hỗ trợ. Đây không mặc nhiên là địa chỉ giao, danh tính thanh toán hoặc tài khoản nhận hoàn tiền.

Thiết kế tốt phải giúp khách biết đang chọn thông tin cho ai, thông tin ấy tác động đến phần nào của đơn và điều gì cần xác nhận lại khi thay đổi. Đầu ra không chỉ là một địa chỉ đã lưu. Đó là **một bản dữ kiện nhận hàng và chứng từ gắn với tập hàng, báo giá cùng ý định đặt cụ thể**.

Các quy tắc phí, trường thông tin chứng từ và điều chỉnh sau xác nhận trong bài là chính sách giả định để phân tích sản phẩm. Không dùng ví dụ này như quy định thuế, danh mục trường bắt buộc theo pháp luật hoặc cam kết của một nhà bán cụ thể. Khi áp dụng thực tế, cần lấy yêu cầu của thị trường, loại chứng từ và đơn vị phát hành làm đầu vào riêng, không suy từ nhãn “hóa đơn”.

### 1.1. Vì sao phải theo đến từng dòng hàng?

Địa chỉ mới có thể làm một dòng không còn được giao, một món quà không thể phục vụ hoặc ngưỡng ưu đãi không còn đạt sau khi khách bỏ dòng lỗi. Thông tin xuất chứng từ có thể phải được phân tách theo nhà bán dù khách nhìn thấy một lần chốt đơn. Nếu chỉ kiểm tra tổng tiền và các ô có dấu sao, hệ thống có thể nhận một cam kết không thực hiện được.

Ví dụ, khách chọn hai bình và một túi, trong đó túi cuối chỉ có ở nguồn không giao tới địa chỉ mới. Hệ thống không được vừa nhận tiền của cả giỏ, vừa mặc nhiên xem việc thiếu túi là chuyện vận hành xử lý sau. Cần trả về lựa chọn đúng phạm vi: đổi nơi nhận, chọn phương án khác hoặc xác nhận lại tập hàng còn mua được theo chính sách đã công bố.

## 2. Tách người mua, người nhận, người trả và chủ thể chứng từ

Bắt đầu từ vai trò nghiệp vụ thay vì tái sử dụng một đối tượng “customer” cho mọi mục đích.

| Vai trò | Câu hỏi cần trả lời | Không được mặc định suy ra |
|---|---|---|
| Người mua hoặc tài khoản đặt | Ai đang có quyền điều khiển ý định đặt và xem đơn? | Là người trực tiếp nhận kiện |
| Chủ thể hưởng ưu đãi | Hạng, mã, điểm hay lượt được xét cho ai? | Theo tên hoặc số điện thoại người nhận |
| Người nhận | Ai được ghi nhận cho việc giao hoặc bàn giao? | Là người có quyền sửa mọi nội dung đơn |
| Người liên hệ thực hiện | Kênh nào được dùng nếu cần hẹn hoặc xử lý giao? | Được nhận mọi chứng từ và chi tiết thanh toán |
| Người trả tiền | Nguồn thu của giao dịch thuộc quan hệ nào? | Là người nhận hàng hoặc bên đứng tên chứng từ |
| Chủ thể chứng từ | Đầu ra được lập cho cá nhân, tổ chức hoặc chủ thể nào? | Quyết định nguồn hoàn tiền |
| Người nhận bản chứng từ | Ai hoặc kênh nào được phép nhận đầu ra này? | Trùng email tài khoản hoặc liên hệ giao hàng |

Một người có thể đồng thời giữ nhiều vai trò. Điều cần tránh là **tự gộp vai trò khi khách chưa chọn hoặc chính sách chưa xác định**. “Dùng thông tin của tôi” là một thao tác sao chép có phạm vi, không phải một liên kết động khiến mọi đơn cũ thay đổi khi khách sửa hồ sơ.

### 2.1. Các thao tác điền nhanh cần có nghĩa rõ

- **Dùng tên và liên hệ của tôi:** chép vào bản người nhận đang soạn; sau đó khách có thể sửa riêng.
- **Dùng địa chỉ giao làm địa chỉ chứng từ:** chép đúng các thành phần địa chỉ được hỗ trợ tại thời điểm chọn, không chép cả ghi chú giao hàng hoặc tên người nhận vào trường tên pháp nhân.
- **Lưu cho lần sau:** cập nhật sổ địa chỉ theo quyền của tài khoản; không phải điều kiện để hoàn tất một đơn, nếu chính sách cho phép nhập một lần.
- **Đặt làm mặc định:** ảnh hưởng lần khởi tạo sau theo phạm vi đã nêu, không tự thay người nhận của lượt mua đang mở ở thiết bị khác.
- **Giao cho người khác:** đổi vai trò người nhận, không chuyển quyền ưu đãi khách mới sang số điện thoại được nhập.

Nếu nghiệp vụ có quà tặng, có thể cho phép che giá trên phiếu đóng gói. Điều đó không đồng nghĩa xóa giá giao dịch khỏi sổ đơn hoặc chuyển chứng từ thanh toán cho người nhận quà. Mỗi đầu ra cần có người xem và mục đích riêng.

## 3. Xác định dữ liệu đủ dùng cho từng phương án nhận

Không phải mọi phương án nhận đều cần cùng một tập trường. Giao tận nơi, nhận tại cửa hàng và nhận tại điểm hẹn có đầu vào, kiểm tra và cam kết khác nhau.

### 3.1. Người nhận và liên hệ

Bản người nhận nên biểu diễn được tên hiển thị phục vụ bàn giao, phương thức liên hệ được chọn và các hướng dẫn thực hiện có giới hạn. Tên người nhận không nhất thiết phải giống tên tài khoản. Ngược lại, tên được nhập đúng định dạng không chứng minh người đó có mặt hay đã đồng ý nhận hàng.

| Nhóm thông tin | Mục đích | Quy tắc phân tích |
|---|---|---|
| Tên người nhận | Nhận diện người dự kiến nhận | Giữ nguyên nội dung có ý nghĩa; không biến dấu hoặc thứ tự tên thành căn cứ quyền ưu đãi |
| Liên hệ chính | Phối hợp thực hiện phương án | Kiểm tra định dạng theo thị trường và kênh; tách khỏi xác minh quyền sở hữu nếu có |
| Liên hệ dự phòng | Giải quyết tình huống được chính sách cho phép | Không tự thêm vào mọi thông báo hoặc nội dung chứng từ |
| Ghi chú giao | Bổ sung chỉ dẫn thực hiện | Giới hạn phạm vi, độ dài và người xem; không dùng thay địa chỉ có cấu trúc |
| Yêu cầu bàn giao | Nêu cách nhận được hỗ trợ | Phân biệt mong muốn của khách với cam kết đã được phương án giao chấp nhận |

Một số điện thoại hợp lệ về hình thức không có nghĩa người nhập đã kiểm soát số ấy. Một bước xác minh thành công cũng không thay việc kiểm tra địa chỉ có được phục vụ. Thiết kế thông báo cần nói đúng kết quả thực sự đã xác minh, không gắn nhãn “đã xác thực” cho toàn bộ bản người nhận.

### 3.2. Địa chỉ giao tận nơi

Địa chỉ cần giữ cả phần khách nhập có ý nghĩa thực tế và thành phần đã được chọn hoặc chuẩn hóa để tính điều kiện phục vụ. Cấu trúc phụ thuộc thị trường, không ép một mẫu cấp hành chính cố định cho mọi nơi.

Các nhóm dữ liệu thường cần phân tích gồm:

1. Quốc gia hoặc thị trường áp dụng.
2. Các cấp vùng được sản phẩm sử dụng để xác định phạm vi phục vụ.
3. Địa chỉ chi tiết đủ cho phương án đã chọn: số nhà, tòa nhà, đường hoặc chỉ dẫn tương ứng.
4. Điểm nhận trên bản đồ, nếu sản phẩm có dùng; cần biết đó là gợi ý hay đã được khách chọn.
5. Mã vùng phục vụ nội bộ và thời điểm đánh giá, tách khỏi cách hiển thị địa chỉ cho khách.
6. Ghi chú bổ sung, không thay thế trường bắt buộc của địa chỉ.

Không tự sửa “hẻm 12” thành “số 12” chỉ vì kết quả tìm kiếm gần giống. Không tự chọn một phường hoặc khu khác để làm biểu mẫu hết lỗi. Khi chuẩn hóa có thể đổi nơi giao, phải cho khách thấy và chọn kết quả đúng trước khi dùng nó để nhận đơn.

### 3.3. Nhận tại điểm hoặc cửa hàng

Điểm nhận cần được định danh bằng một lựa chọn đang được hỗ trợ, không chỉ bằng chuỗi tên cửa hàng. Cần kiểm tra điểm còn nhận loại hàng đó, giờ hoặc khoảng nhận có được chọn hay chỉ là giờ hoạt động tham khảo, ai được nhận và điều kiện bàn giao nào áp dụng.

Đổi từ giao tận nơi sang nhận tại điểm không chỉ là đặt phí giao về 0. Có thể phải đổi nguồn hàng, tính lại giá theo kênh, ưu đãi giao hàng, thời hạn giữ và điều kiện xác nhận. Thông tin địa chỉ giao cũ có thể được giữ trong bản nháp để khách quay lại, nhưng không được dùng làm đầu vào tính phương án nhận tại điểm đang được xác nhận.

## 4. Thiết kế lựa chọn và chỉnh sửa mà không làm sai ý định

Bước chọn thông tin thường kết hợp sổ địa chỉ, nhập mới, tìm kiếm địa chỉ và điền từ hồ sơ. Mỗi cách cần cho ra cùng một kiểu bản dữ kiện đủ để tính toán, nhưng không được đánh đồng nguồn dữ liệu với mức chắc chắn của nó.

### 4.1. Sổ địa chỉ là nguồn gợi ý, không phải bản chốt đơn

Một địa chỉ đã dùng thành công tháng trước có thể hiện không được phục vụ, thiếu thành phần theo phương án mới hoặc đang thuộc phạm vi khác. Khi chọn địa chỉ đã lưu, cần kiểm tra nó cho đúng tập hàng và ngữ cảnh hiện tại.

Phải phân biệt:

- Chọn bản địa chỉ đã lưu để điền vào lượt chốt đơn.
- Sửa bản nháp của lượt chốt đơn mà không lưu trở lại.
- Sửa sổ địa chỉ để dùng về sau.
- Xóa địa chỉ khỏi sổ nhưng không xóa nghĩa vụ của đơn đã chấp nhận.

Nếu khách sửa “địa chỉ Nhà” sau khi một đơn đã xác nhận, lịch sử của đơn vẫn phải giải thích được nơi đã cam kết. Một mã địa chỉ trỏ vào bản mới không đủ để phục hồi nơi giao cũ.

### 4.2. Không dùng mặc định như một sự đồng ý mới

Có thể khởi tạo địa chỉ mặc định khi bắt đầu lượt mua. Tuy nhiên, nếu khách đã chủ động chọn địa chỉ khác rồi quay lại bước trước, việc tải lại hồ sơ không được lặng lẽ đặt lại về mặc định. Khi đăng nhập giữa chừng, phải xác định có giữ bản khách vừa nhập, hỏi lựa chọn hay chuyển sang bản tài khoản; không tự làm mất dữ liệu chỉ vì tìm được một địa chỉ được đánh dấu ưu tiên.

Nếu một thiết bị đổi mặc định trong sổ, thiết bị đang chốt đơn không nên tự thay nơi giao mà không có hành động tương ứng và bản tiền mới. Người dùng đang đồng ý một nơi nhận cụ thể, không đồng ý “bất kỳ địa chỉ nào hiện là mặc định”.

### 4.3. Lưu nháp và thông báo lỗi

Khi một trường sai, giữ các giá trị hợp lệ khác để khách sửa phần cần thiết. Không xóa toàn bộ tên, địa chỉ và chứng từ sau một lỗi tạm của dịch vụ kiểm tra. Phân biệt ba dạng phản hồi:

- **Chưa đủ dữ liệu:** khách còn phải nhập hoặc chọn.
- **Có dữ liệu nhưng không đáp ứng quy tắc:** cần sửa hoặc chọn phương án khác.
- **Chưa xác định được kết quả:** cần thử lại hoặc chờ; không được hiển thị như đã chấp nhận hoặc chắc chắn không phục vụ.

Vị trí lỗi phải gắn với trường hoặc nhóm bị ảnh hưởng. “Đã có lỗi xảy ra” không đủ nếu thực chất địa chỉ mới làm món B không giao được. Ngược lại, lỗi tra cứu tạm thời không được đổi thành kết luận “địa chỉ không tồn tại”.

## 5. Từ địa chỉ đến tập hàng, phí và quyền lợi

Một địa chỉ chỉ có ý nghĩa thương mại khi đặt cạnh tập hàng, nhà bán, phương án và thời điểm xét. Kiểm tra “mã vùng hợp lệ” không thay cho kiểm tra có giao đúng từng dòng được hay không.

### 5.1. Ma trận tác động khi sửa thông tin

| Thay đổi | Cần kiểm tra lại | Không tự động thay đổi |
|---|---|---|
| Đổi tên hoặc số liên hệ người nhận | Tập trường bắt buộc, phương án bàn giao, bản dữ kiện xác nhận | Chủ thể hưởng hạng, nguồn thanh toán, tiền lịch sử |
| Đổi số nhà nhưng giữ vùng | Độ đủ địa chỉ và điều kiện thực hiện; vùng thực sự có còn như cũ không | Không được chắc chắn phí không đổi nếu chưa đánh giá |
| Đổi vùng giao | Phạm vi phục vụ, nguồn hàng, dịch vụ, phí, ưu đãi theo vùng | Không tự thay hàng hoặc bỏ dòng không phục vụ |
| Đổi giao tận nơi sang nhận tại điểm | Điểm, nguồn, phương án, giá kênh, quyền phí giao, hạn giữ | Không gộp với một ý định nhận khác đang mở |
| Chỉ đổi địa chỉ chứng từ | Kiểm tra nhóm trường chứng từ và khả năng phát hành | Địa chỉ giao hoặc phí giao, nếu chính sách không gắn chúng |
| Đổi chủ thể chứng từ | Điều kiện lập chứng từ, bộ trường cần có, bên phát hành | Hạng khách hoặc chủ nguồn hoàn |
| Bỏ một dòng không giao được | Giá bậc, ngưỡng mã, phân bổ, quà, phí trên tập mua mới | Giá trị hoàn của một đơn khác đã chấp nhận |

Từ “đổi địa chỉ” trong một đặc tả phải ghi rõ đang đổi địa chỉ nào. Nếu có một tùy chọn sao chép giữa hai nhóm, chỉ thao tác sao chép ấy mới tạo thay đổi có chủ ý ở nhóm còn lại.

### 5.2. Trình tự đánh giá một phương án

Có thể mô tả theo chuỗi nghiệp vụ:

1. Chốt bản người nhận và địa chỉ nháp được khách chọn.
2. Xác định đúng tập dòng, số lượng và các quan hệ bộ hoặc quà đi kèm.
3. Kiểm tra phạm vi phục vụ của từng phần lượng theo nguồn hoặc phương án được hỗ trợ.
4. Tìm tập phương án có thể đề nghị, kể cả trường hợp chưa đủ dữ kiện để kết luận.
5. Tính giá, ưu đãi hàng, quyền hỗ trợ giao và các cấu phần phí trên phương án cụ thể.
6. Hiển thị thay đổi so với bản khách đã thấy, kể cả thay đổi từng dòng khi tổng không đổi.
7. Nhận sự đồng ý với bản dữ kiện và tiền mới theo chính sách xác nhận.
8. Tại mốc chấp nhận đơn, kiểm tra hiệu lực và giữ đủ nguồn lực; không suy ra có hàng chỉ vì vừa tính được phí.

Thứ tự đánh giá không đòi hỏi hệ thống kỹ thuật phải gọi dịch vụ tuần tự. Điều quan trọng là kết quả được chấp nhận phải cùng một phạm vi và phiên bản, không ghép địa chỉ mới với phí cũ hoặc giá mới với món quà đã hết điều kiện.

## 6. Ví dụ hoàn chỉnh: giao cho người khác và xuất chứng từ công ty

### 6.1. Chính sách và dữ kiện cố định

Các địa chỉ và tên tổ chức dưới đây là dữ kiện học tập giả định, không phải yêu cầu giao hàng hay phát hành chứng từ thực tế.

- Tài khoản mua K-17 do Minh điều khiển; hạng Vàng của K-17 là căn cứ xét quyền. Người nhận được Minh chỉ định là Lan.
- Công ty An Lâm là chủ thể chứng từ mà khách chọn. Kênh nhận bản chứng từ là một kênh riêng được khách xác nhận; không lấy từ liên hệ giao của Lan.
- Lượt mua I-17 chỉ hỗ trợ **một nơi nhận cho toàn bộ tập hàng**. Không tự tách nhiều người nhận hoặc chấp nhận một phần nếu có dòng không được phục vụ.
- Tập mua gồm A: 2 bình giá 300.000đ/chiếc; B: 1 túi giá 400.000đ; C: 1 cốc giá 200.000đ. Không có giảm cấp dòng.
- M100 giảm 100.000đ cho A và B nếu tổng A+B đạt 1.000.000đ; C không góp ngưỡng và không nhận giảm. Mã đủ điều kiện ở cả hai vùng của ca này. Phân bổ theo tỷ trọng giá trước mã.
- Quyền hạng chỉ hỗ trợ phần phí giao tiêu chuẩn, tối đa 40.000đ cho cả lần chốt, không hỗ trợ phụ phí vùng. Không nhân hỗ trợ theo số dòng hoặc số kiện.
- R7 là bản người nhận/địa chỉ cũ ở Vùng Trong: tiêu chuẩn 30.000đ, không phụ phí. R8 là bản mới ở Vùng Xa: tiêu chuẩn 70.000đ, phụ phí vùng 20.000đ. Cả hai vùng đều phục vụ được A/B/C ở nguồn đề nghị trong ca chính.
- Khách sửa địa chỉ chứng từ sang địa chỉ đăng ký công ty khác nơi giao. Chính sách ca này không làm thay đổi giá, nguồn hàng, phí hoặc ưu đãi khi chỉ sửa nhóm chứng từ.
- Chỗ giữ chỉ phát sinh khi quyết định nhận I-17 thành công, không khi chọn địa chỉ. Hạn chờ thu của ca trả trước là 15 phút từ lúc chấp nhận.
- Sau thu đủ trước hạn, hàng chuyển sang nghĩa vụ thực hiện; đồng hồ chờ thu cũ không được giải phóng lượng đó.
- Khi trả một phần sau giao, bảo lưu phân bổ gốc của hàng khách giữ; phí giao đã thực hiện không hoàn. Đây là chính sách ca học, không khái quát cho mọi nguyên nhân trả.

### 6.2. Dựng sổ tiền hàng trước khi đổi nơi nhận

| Dòng | Số lượng | Giá trước mã | Phần giảm M100 | Tiền hàng sau mã |
|---|---:|---:|---:|---:|
| A | 2 | 600.000đ | 60.000đ | 540.000đ |
| B | 1 | 400.000đ | 40.000đ | 360.000đ |
| C | 1 | 200.000đ | 0đ | 200.000đ |
| Tổng | 4 đơn vị | 1.200.000đ | 100.000đ | 1.100.000đ |

Mỗi A có phần giảm 30.000đ và tiền hàng ròng 270.000đ. C không nhận mã dù nằm trong cùng một đơn. Địa chỉ chứng từ của công ty không làm C trở thành hàng đủ điều kiện.

Ở R7: tiêu chuẩn 30.000đ, hỗ trợ 30.000đ, khách trả phí 0đ. Tổng cần thu là **1.100.000đ**.

Ở R8: tiêu chuẩn 70.000đ + phụ phí 20.000đ − hỗ trợ 40.000đ = **50.000đ** phí khách trả. Tổng cần thu là **1.150.000đ**. Chênh lệch 50.000đ đến từ phí, không phải tăng giá B hay mất mã M100.

Không lấy toàn bộ 90.000đ làm nền hỗ trợ rồi ghi “miễn phí” vì khách hạng Vàng. Quyền của ca chỉ bù một cấu phần với trần rõ ràng. Cũng không cộng 40.000đ hỗ trợ cho mỗi kiện nếu vận hành sau đó giao từ nhiều kho.

### 6.3. Lựa chọn và xác nhận bản R8

Một diễn biến được phép:

1. Minh chọn Lan là người nhận và R7 từ sổ địa chỉ. Hệ thống điền bản nháp, đánh giá được phương án với tổng 1.100.000đ. Chưa có chỗ giữ.
2. Minh đổi nơi nhận sang R8. Hệ thống đánh dấu bản báo giá R7 không còn là căn cứ xác nhận cho lựa chọn hiện tại, kiểm tra lại toàn bộ tập A/B/C.
3. Kết quả cho R8 nêu rõ vẫn giao được bốn đơn vị, phí tăng 50.000đ và tổng mới 1.150.000đ. Tên Lan và liên hệ giao được giữ trong bản mới; chủ thể ưu đãi vẫn K-17.
4. Minh chọn công ty An Lâm cho chứng từ và nhập địa chỉ chứng từ riêng. Nhóm này được kiểm tra theo loại đầu ra được chọn, không thay R8.
5. Màn hình xác nhận hiển thị đúng người nhận, nơi nhận, phương án, tổng, chủ thể chứng từ cùng kênh nhận chứng từ. Minh chấp nhận bản ấy.
6. Lúc 09:00, I-17 được nhận thành O-17 với bản R8 đã chốt, bộ thông tin chứng từ D3 và báo giá Q18. Giữ A:2/B:1/C:1 đúng một lần; chờ thu đến trước 09:15 theo khoảng hiệu lực đã nêu.
7. Lúc 09:04 thu đủ 1.150.000đ. Sau đó giao đúng tập đã chấp nhận. Việc Minh sửa địa chỉ mặc định trong sổ lúc 09:06 không đổi nơi giao O-17.
8. Sau giao, B được nhận trả hợp lệ trong hồ sơ R-B17. Duyệt hoàn 360.000đ theo dòng B của O-17, không theo báo giá giỏ hiện tại. Sau hoàn thành công, tiền ròng là 790.000đ.

Đối chiếu cuối ca: 1.150.000 − 360.000 = **790.000đ** = A 540.000 + C 200.000 + phí đã thực hiện 50.000. Người nhận Lan không tự trở thành người nhận hoàn. Chủ thể chứng từ công ty cũng không tự thay nguồn hoàn mà đơn đã ghi.

### 6.4. Hai nhánh độc lập không cộng vào ca chính

**Nhánh X: R8 không phục vụ B.** Thay giả định phục vụ của ca chính bằng việc nguồn không thể đáp ứng B tại R8. Không nhận đơn đủ A/B/C và không thu 1.150.000đ. Khách có thể đổi nơi nhận, chọn một phương án được hỗ trợ hoặc xin mua phần khác. Nếu cho mua chỉ A+C, phải tính lại mã vì A chỉ còn góp 600.000đ, không đạt ngưỡng 1.000.000đ. Không giữ giá A 540.000đ của ca còn B như thể mã vẫn đủ điều kiện.

**Nhánh L: hết giữ rồi có tiền muộn.** Bắt đầu từ O-17 đã được nhận nhưng chưa thu ở 09:15; không có kết quả thu chưa rõ cần đối chiếu trước. Hết hạn hợp lệ thì giải phóng A:2/B:1/C:1. B cuối sau đó đã thuộc một đơn khác. Ca này không tiếp tục O-17 khi thiếu B. Nếu có khoản thực thu muộn 1.150.000đ, ghi đúng giao dịch thu và mở **một nghĩa vụ hoàn toàn bộ 1.150.000đ**, không lấy lại B của người khác, không tạo O-17 thứ hai và không báo đã hoàn khi kết quả còn chờ. Nhánh này thay ca thu/giao/trả thành công ở trên; không cộng 360.000đ hoàn B của ca chính vào đây.

### 6.5. Sản phẩm bàn giao NN-I17: bộ quyết định có thể nghiệm thu

Từ dữ kiện trên, bộ đặc tả **NN-I17** phải đủ để dựng lại một quyết định, không chỉ một ảnh màn hình. Các mã biểu diễn hồ sơ nghiệp vụ giả định; không áp đặt công nghệ lưu hoặc tạo chứng từ thực tế.

| Thành phần bàn giao | Nội dung chốt cho ca chính | Điều kiện bảo toàn |
|---|---|---|
| Vai trò và quyền xem | K-17 là người mua/chủ thể hạng; Lan nhận hàng; An Lâm là chủ thể chứng từ; kênh giao và kênh nhận chứng từ được chọn riêng | Không dùng liên hệ Lan để chuyển quyền hạng, cấp quyền sửa toàn đơn hay chọn nguồn hoàn |
| Phạm vi mua và thực hiện | S18 gồm A-U1/A-U2/B-1/C-1; R8 là nơi nhận, G8 là phương án phục vụ đủ cả bốn đơn vị | Nếu R8 không phục vụ B thì bản này không đủ điều kiện chấp nhận, không bỏ B ngầm |
| Căn cứ tiền Q18 | A-U1/A-U2: mỗi 270.000đ; B-1: 360.000đ; C-1: 200.000đ; tiêu chuẩn 70.000đ, phụ phí 20.000đ, hỗ trợ 40.000đ | Cộng một lần: hàng 1.100.000đ + phí ròng 50.000đ = 1.150.000đ |
| Bộ chứng từ D3 | Loại đầu ra hỗ trợ, chủ thể An Lâm và bộ trường đã kiểm tra, địa chỉ chứng từ riêng, kênh nhận và bên phát hành theo phạm vi | D3 được nhận cùng đơn không đồng nghĩa đã phát hành hoặc đã gửi; không lấy địa chỉ D3 thay R8 |
| Bản khách đồng ý C18 | Liên kết I-17/S18/R8/G8/D3/Q18 và nội dung đã được trình bày; kết quả kiểm tra hiệu lực tại mốc nhận | Tên hoặc địa chỉ khác dù tổng bằng nhau vẫn cần xử lý đúng bản; không chấp nhận một hồ sơ lắp ghép |
| Kết quả nhận và nguồn lực | Một O-17, các giữ A:2/B:1/C:1; nhận 09:00, chờ thu đến trước 09:15; trạng thái kết quả được tra theo I-17 | Cùng I-17/cùng nội dung trả kết quả cũ hoặc chưa rõ, không xin giữ mới; khác nội dung trả xung đột |
| Hậu kiểm sau giao | R-B17 nhận B-1; RF-B17 360.000đ gắn nguồn thu của O-17; bản R8/D3 cùng lịch sử thay đổi được giữ theo quyền | Người nhận/chủ thể chứng từ không tự trở thành nguồn hoàn; nhận hàng, hoàn tiền và điều chỉnh chứng từ là các trạng thái riêng |

Khi thu và hoàn độc lập, dùng **T** là tiền đã thu thành công, **H** là tiền hoàn đã thành công, **P** là tiền hoàn đang xử lý của đúng nghĩa vụ. P chiếm quyền hoàn nhưng chưa làm T − H giảm. Bản dưới chỉ theo nhánh chính; nhánh L có sổ riêng như mục 6.4.

| Mốc | Bản nhận và chứng từ | Lượng và cam kết | Sổ tiền và kết quả cần hiển thị |
|---|---|---|---|
| CS00: chọn R7 rồi đổi R8 | R8 hiện hành; D3 đã chọn; R7 chỉ còn lịch sử | Chưa giữ; đủ điều kiện đề nghị không phải đã dành hàng | Q18 cần thu 1.150.000đ; T/H/P đều 0đ |
| CS01: C18 được đồng ý, nhận 09:00 | O-17 chốt R8/G8/D3; kênh giao khác kênh chứng từ | Giữ A:2/B:1/C:1 một lần | T/H/P vẫn 0đ; đang chờ thu, không báo đã trả |
| CS02: I-17 gửi lại 09:02 | Đọc đúng kết quả O-17, không lấy mặc định mới | Không thêm một chỗ giữ hay một O-17 nữa | Không thêm nghĩa vụ thu, tổng của O-17 vẫn 1.150.000đ |
| CS03: thu đủ 09:04; sửa sổ địa chỉ 09:06 | O-17 vẫn R8/D3 dù sổ khách đã có bản khác | Chuyển giữ sang phục vụ đơn, không đếm thêm lần nữa; hạn chờ thu cũ không giải phóng | T = 1.150.000đ; H/P = 0đ |
| CS04: xuất và giao đủ | Người nhận và phương án theo O-17 | Xuất đúng bốn đơn vị; không còn giữ cho lượng đã xuất | T − H = 1.150.000đ; trạng thái phát hành/gửi chứng từ theo kết quả riêng |
| CS05: nhận và duyệt R-B17, RF-B17 đang xử lý | Hồ sơ gắn B-1 và bản O-17, không đọc giá giỏ mới | B-1 về khu kiểm tra, chưa tự tăng lượng hứa bán | H = 0đ, P = 360.000đ; không cấp thêm quyền hoàn B-1 dù có hồ sơ khác |
| CS06: RF-B17 thành công, kết quả đến lại | Nguồn hoàn theo giao dịch cũ; R8/D3 không bị viết lại | Không thêm một lần nhận B hoặc một yêu cầu đổi nơi giao | H = 360.000đ, P = 0đ; ròng 790.000đ, không ghi thành công hai lần |

**Đầu ra cho từng người xem:** K-17 được xem bản xác nhận đã chọn trong phạm vi tài khoản; Lan chỉ được nhận thông tin cần để giao/bàn giao theo quyền được cấp; bên phát hành được nhận phần dữ kiện chứng từ cần cho đầu ra của mình. Một phiếu kiện không cần chứa mã định danh tổ chức hoặc chi tiết nguồn hoàn chỉ vì chúng cùng tồn tại ở O-17. Nếu có điều chỉnh chứng từ từ R-B17, lưu liên kết và trạng thái yêu cầu riêng; không suy đã điều chỉnh từ H = 360.000đ.

### 6.6. Bốn lý do thiết kế và hệ quả nếu bỏ qua

1. **Tách vai trò trước khi tái sử dụng dữ liệu.** K-17 có quyền hạng; Lan là người nhận; D3 phục vụ đầu ra cho An Lâm. Tái sử dụng một trường tên/địa chỉ để biểu diễn cả ba sẽ đổi phí hoặc người xem khi khách chỉ sửa chứng từ. Bảng NN-I17 buộc ghi mục đích và quyền cho từng nhóm trước khi quyết định sao chép.
2. **Dùng bản chụp giao dịch, không dùng con trỏ sống tới sổ địa chỉ.** R8/D3 là căn cứ C18 đã đồng ý. Nếu địa chỉ mặc định thay đổi 09:06 mà đơn tự đổi theo, kho và khách không còn chung một cam kết. Bản mới chỉ có hiệu lực qua hồ sơ thay đổi đơn được chấp nhận, giữ nguyên khả năng đối chiếu bản cũ.
3. **Xét phục vụ và tính tiền trước, giữ đủ ở mốc nhận.** Kết quả giao được R8 cùng Q18 cho phép khách lựa chọn nhưng không cấp B cuối. Phân xử giữ sau đó ngăn hai khách nhận cùng hàng, đồng thời bắt buộc trả lựa chọn mới nếu thiếu chứ không tự cắt dòng và giữ ưu đãi từ giỏ cũ.
4. **Phân biệt quyền hoàn, tiền hoàn và trạng thái chứng từ.** B-1 có quyền 360.000đ từ phân bổ gốc; khoản đang chờ đã chiếm quyền nhưng chưa thành tiền hoàn xong. Theo dõi RF-B17, nguồn thu và hồ sơ chứng từ riêng ngăn vừa hoàn trùng vừa gửi sai người hoặc báo sai trạng thái.

### 6.7. Bộ Given–When–Then cho sản phẩm mẫu và nhánh biên

| Mã | Given: điều kiện | When: hành động hoặc sự kiện | Then: kết quả kiểm chứng được |
|---|---|---|---|
| CS-G1 | R8/Q18 đã hiện hành, khách chỉ sửa địa chỉ chứng từ D2 thành D3 | Kiểm tra lại D3 | Nơi giao vẫn R8; phí ròng 50.000đ, tổng 1.150.000đ không bị tính theo địa chỉ công ty |
| CS-G2 | R8/Q18/D3 đã được chọn, kết quả R7 đang chậm | Kết quả phí R7 đến sau | Không ghi đè Q18; tab cũ xác nhận R7 phải xem lại hoặc nhận xung đột, không tạo bản lai |
| CS-G3 | C18 hợp lệ, đủ A:2/B:1/C:1 và nguồn quyền ở 09:00 | Nhận I-17 rồi mất phản hồi | Có một O-17 và một bộ giữ; bản nhận R8 cùng D3 truy được, chưa khẳng định đã thu/phát hành |
| CS-G4 | CS01 đã xảy ra nhưng trình duyệt chưa biết | Gửi lại I-17 cùng nội dung, hoặc cùng khóa nhưng đổi R9 | Cùng nội dung trả O-17/trạng thái của chính nó không thêm giữ; nội dung R9 là xung đột hoặc yêu cầu đổi riêng, không tự chuyển địa chỉ |
| CS-G5 | T đã đủ lúc 09:04, O-17 đang phục vụ; sổ địa chỉ đổi lúc 09:06 | Tới hạn chờ thu cũ 09:15 | Không giải phóng hàng phục vụ và không đổi R8/D3; chỉ hồ sơ thay đổi được chấp nhận mới tạo cam kết kế tiếp |
| CS-G6 | Đã giao đủ và chấp nhận trả B-1; RF-B17 còn chờ | Lặp R-B17, hồ sơ khác nhắm B-1 hoặc hai xác nhận thành công RF-B17 | Tổng quyền chỉ 360.000đ; P chiếm quyền khi chờ; cuối H 360.000đ/P 0đ, ròng 790.000đ; không tự hoàn cho Lan/An Lâm |
| CS-G7 | Nhánh X độc lập: R8 không phục vụ B, chưa nhận đơn | Khách chọn mua A+C thay toàn tập | Không nhận A/B/C; lập bản A+C mới với tiền hàng 800.000đ vì mất M100, xét phí theo phương án thực và xin đồng ý; không giữ A ròng 540.000đ của ca còn B |
| CS-G8 | Nhánh L độc lập: hết giữ hợp lệ, đã giải phóng, B thuộc đơn khác; chính sách không tiếp tục | Thực thu muộn 1.150.000đ và thông báo lặp | Một thu và một nghĩa vụ hoàn toàn bộ 1.150.000đ; không chiếm lại B, không cộng hoàn B ca chính, không báo đã hoàn khi mới đang xử lý |

CS-G7 và CS-G8 thay các bước của nhánh thành công, không cộng dồn vào CS00–CS06. Nhãn “đã đối chiếu dữ liệu” cũng không thay cho trạng thái cấp giữ, thu tiền hoặc phát hành chứng từ trong bất kỳ nhánh nào.

## 7. Thông tin xuất chứng từ: đủ căn cứ, không lẫn với giao hàng

“Xuất chứng từ” có thể bao gồm bản xác nhận mua, chứng từ thanh toán, chứng từ theo yêu cầu chủ thể hoặc đầu ra do từng bên bán phát hành. Phải định nghĩa loại đầu ra được hỗ trợ thay vì mặc định một ô “cần hóa đơn” đã giải quyết mọi trường hợp.

### 7.1. Xây bộ trường theo loại đầu ra

Một đặc tả nên chỉ rõ:

- Khi nào khách phải chọn loại đầu ra, có lựa chọn mặc định nào và mặc định mang nghĩa gì.
- Chủ thể là cá nhân hay tổ chức, nếu sản phẩm phân biệt; trường nào xuất hiện, trường nào bắt buộc trong từng nhánh.
- Tên chủ thể, mã nhận diện hoặc địa chỉ chứng từ được dùng làm gì, cách kiểm tra nào thực sự có thể thực hiện.
- Kênh nhận bản chứng từ, cách xem lại trong tài khoản và ai có quyền yêu cầu chỉnh.
- Thời điểm khóa bộ dữ kiện, khả năng bổ sung sau mua và tuyến xử lý khi đầu ra đã phát hành.
- Bên có trách nhiệm phát hành cho từng dòng; khách nhìn thấy một hay nhiều đầu ra nếu nhiều nhà bán.

Bảng trường cần tách **bắt buộc của sản phẩm** khỏi **bắt buộc pháp lý đã được xác minh**. Không viết “mọi đơn đều phải nhập mã số” chỉ vì một nhánh tổ chức của một thị trường cần nó. Không dùng tên doanh nghiệp tra cứu được để âm thầm ghi đè tên khách vừa xác nhận khi kết quả có khác biệt cần xử lý.

### 7.2. Tách xác minh hình thức, đối chiếu và phát hành

| Kết quả | Có thể nói với khách | Chưa chứng minh |
|---|---|---|
| Trường không rỗng và đúng định dạng | Đủ định dạng để tiếp tục bước kiểm tra | Chủ thể thực sự tồn tại hoặc có quyền nhận chứng từ |
| Dữ liệu được đối chiếu thành công theo nguồn được phép | Đã đối chiếu các trường cụ thể tại thời điểm ghi nhận | Mọi nội dung giao dịch đã đủ điều kiện phát hành |
| Dữ kiện đã chốt với đơn | Đã nhận yêu cầu chứng từ theo bản D3 | Chứng từ đã được phát hành hoặc đã gửi tới nơi nhận |
| Bên phát hành trả kết quả hoàn tất | Đã có đầu ra tương ứng được xác nhận | Kênh gửi đã giao thành công nếu việc gửi là bước khác |

Nếu dịch vụ đối chiếu không phản hồi, cần tuyến “chưa xác minh được” theo chính sách. Có thể cho lưu nháp, cho hoàn tất đơn rồi xử lý bổ sung nếu chính sách cho phép, hoặc chặn nhánh cần kiểm tra; không được tự gắn nhãn “dữ liệu sai” hay “đã phát hành”.

### 7.3. Nhiều nhà bán và hoàn một phần

Một lần chốt đơn có thể có nhiều bên chịu nghĩa vụ chứng từ. Dữ kiện chủ thể khách chọn có thể được dùng chung như đầu vào, nhưng đầu ra và trạng thái phát hành phải truy được về đúng phần hàng, bên phát hành và bản dữ kiện được dùng.

Khi trả một phần, cần liên kết hồ sơ điều chỉnh chứng từ với phần hàng và tiền của hồ sơ trả theo chính sách áp dụng. Không chỉnh một dòng chứng từ của nhà bán khác chỉ vì cùng mã hàng. Không nói “đã hoàn tiền” chỉ vì yêu cầu điều chỉnh chứng từ được nhận, và cũng không suy ra đầu ra đã được điều chỉnh từ trạng thái hoàn tiền thành công.

## 8. Phiên bản, phản hồi muộn và gửi lại yêu cầu

Bước này thường mở nhiều yêu cầu nền: tìm địa chỉ, kiểm tra vùng, tính phí, đối chiếu chứng từ. Chúng có thể trả về sai thứ tự. Cần một quy tắc quyết định phản hồi thuộc bản nào, không chỉ vẽ biểu tượng tải.

### 8.1. Bản dữ kiện không chỉ là tổng tiền

Có thể mô tả quan hệ:

```text
Ý định I-17
  Tập mua S18: A:2, B:1, C:1
  Người nhận và địa chỉ R8
  Phương án giao G8
  Bộ chứng từ D3
  Báo giá Q18: 1.150.000đ
  Bản khách đồng ý C18
  Kết quả được chấp nhận O-17 hoặc trạng thái chưa rõ
```

Các mã ở đây là dấu vết nghiệp vụ, không phải yêu cầu dùng một công nghệ cụ thể. Sự đồng ý phải đủ để biết **tập mua, nơi nhận, phương án và bộ tiền nào** đã được chọn. Thay người nhận hoặc kênh chứng từ có thể không đổi tổng nhưng vẫn đổi nội dung khách đang xác nhận.

### 8.2. Ba tình huống phải đặc tả rõ

**Phản hồi R7 đến sau R8:** kết quả tính phí cho R7 không được ghi đè Q18 của R8. Có thể bỏ qua phản hồi cũ hoặc lưu để đối chiếu; màn hình phải thể hiện bản hiện hành đúng.

**Tab cũ xác nhận R7:** nếu chính sách dùng phiên bản toàn lượt mua, trả xung đột hoặc yêu cầu xem bản mới. Không nhận một đơn lấy người nhận từ tab cũ, phí từ tab mới và chứng từ từ bản chưa được chọn.

**I-17 đã được nhận nhưng phản hồi mất:** gửi lại cùng ý định và cùng nội dung phải trả O-17 hoặc trạng thái đang xử lý của chính nó. Không kiểm tra “B hiện đã hết” rồi khuyên đặt mới, vì B có thể đang được giữ cho O-17. Cũng không dùng cùng ý định với địa chỉ khác để âm thầm chuyển nơi giao; đó là nội dung khác cần kết quả xung đột hoặc quy trình thay đổi riêng.

### 8.3. Mốc nào làm mất hiệu lực bản đồng ý?

Cần chốt theo nhóm thay đổi. Đổi địa chỉ, phương án, tập hàng hoặc điều kiện tiền thường yêu cầu bản đánh giá và xác nhận tương ứng. Sửa lỗi chính tả ở ghi chú giao có thể không cần tính giá lại, nhưng vẫn cần lưu đúng bản nhận hàng và kiểm tra quy tắc bàn giao. Không thể lấy tiêu chí “tổng không đổi” làm lý do duy nhất để bỏ qua việc xác nhận.

## 9. Nhiều người nhận, đổi sau chấp nhận và ranh giới giữ tồn

### 9.1. Không ngầm bật nhiều người nhận

Nếu sản phẩm chỉ hỗ trợ một nơi nhận cho tập mua, việc khách muốn giao A cho Lan và B cho Huy không được biểu diễn bằng cách nhét hai địa chỉ vào ghi chú. Cần thông báo giới hạn, cho khách tạo các lần mua phù hợp hoặc triển khai một mô hình nhiều nhóm nhận được thiết kế đầy đủ.

Nếu có hỗ trợ nhiều người nhận, mỗi đơn vị hàng phải thuộc đúng một phân đoạn giao. Cần tính điều kiện theo phạm vi đã công bố:

- Ưu đãi hàng tính toàn tập hay theo từng nhà bán hoặc nhóm nhận?
- Trần hỗ trợ phí áp dụng một lần cho toàn lần đặt hay riêng từng nhóm?
- Số tiền phải thu, nguồn giữ và điều kiện thành công là toàn bộ hay từng phần được khách chấp thuận?
- Chứng từ theo chủ thể mua, nhóm nhận hay bên bán; không suy từ cách chia kiện.

Hai nhóm người nhận không đồng nghĩa hai bản quyền ưu đãi. Hai địa chỉ khác nhau cũng không tạo ra hai đơn vị tồn cho cùng một món hàng cuối.

### 9.2. Đổi thông tin sau chấp nhận

Sau khi O-17 đã nhận R8, yêu cầu chuyển sang R9 phải được xử lý như một thay đổi của đơn, không phải sửa thẳng bản lịch sử. Cần xác định còn được đổi ở giai đoạn nào, ai có quyền yêu cầu, có cần kiểm tra lại nguồn/phí không và hệ thống xử lý thế nào nếu thay giữ thất bại.

Nếu mới tính được R9 nhưng chưa thay cam kết thành công, R8 vẫn là bản đang có hiệu lực. Không giải phóng nguồn của R8 trước rồi mới phát hiện R9 không phục vụ được, trừ khi quy trình đã có lựa chọn và chấp thuận rõ về việc bỏ cam kết cũ. Khách phải biết trạng thái là “đã yêu cầu đổi” hay “đã đổi thành công”.

Nếu đã bàn giao cho phương án giao, không hứa thay địa chỉ chỉ vì tài khoản vẫn sửa được sổ địa chỉ. Một yêu cầu xử lý tiếp với đơn vị thực hiện có trạng thái riêng; lịch sử nơi nhận và lần chuyển đổi phải truy được.

### 9.3. Giữ tồn cuối khi cùng thay địa chỉ

Giả sử B chỉ còn một chiếc, hai khách đều có báo giá giao được tới Vùng Xa. Đến lúc chấp nhận, chỉ một quyết định được cấp chỗ giữ B. Khách còn lại nhận phương án không đủ hàng hoặc lựa chọn thay thế được phép; không được dùng việc “địa chỉ đã xác minh” như bằng chứng B thuộc khách đó.

Với chính K-17 ở hai thiết bị, một thiết bị chọn R8 và một thiết bị chọn R9, phải phân xử ý định đặt và bản nội dung trước khi tạo cam kết. Không giữ B hai lần cho hai phản hồi của cùng một I-17. Nếu hai ý định mới thực sự khác nhau cùng muốn B, vẫn chịu nguồn hữu hạn chung.

## 10. Dữ liệu bàn giao và phạm vi hiển thị

Dữ liệu nên đủ để thực hiện và giải thích quyết định, nhưng không sao chép mọi thông tin cá nhân tới mọi đầu ra. Người đóng gói có thể cần nơi giao và hướng dẫn kiện; người xử lý hoàn cần dòng, tiền và nguồn hoàn; không phải ai cũng cần toàn bộ dữ kiện chủ thể chứng từ.

| Nhóm cần giữ | Nội dung nghiệp vụ | Dùng để đối chiếu |
|---|---|---|
| Ý định và tập mua | Mã ý định, phiên bản, dòng/đơn vị được chọn | Gửi lại và phần hàng được phép chấp nhận |
| Bản nhận hàng | Người nhận, kênh liên hệ được chọn, địa chỉ hoặc điểm nhận có cấu trúc, hướng dẫn được chấp nhận | Nơi và cách thực hiện đã cam kết |
| Bản đánh giá phục vụ | Phạm vi vùng, phương án, phần lượng, nguồn và thời điểm xét | Vì sao đủ hoặc thiếu, vì sao phí đổi |
| Sổ tiền | Giá từng dòng, ưu đãi phân bổ, phí/hỗ trợ/phụ phí, tổng | Thu đúng, hoàn đúng, giải thích chênh lệch |
| Bộ chứng từ | Loại đầu ra, chủ thể, các trường được chốt, kênh nhận, bên phát hành | Dữ kiện nào dùng cho đầu ra nào |
| Bản đồng ý | Các bản đầu vào được khách chọn, thay đổi được thông báo | Không chấp nhận bản lắp ghép |
| Kết quả giữ và đơn | Mã giữ, lượng, hạn và kết quả O-17 | Không nhân giữ, không mất kết quả chưa rõ |
| Thay đổi sau chấp nhận | Ai yêu cầu, phạm vi, lý do, bản cũ/mới, trạng thái thực hiện | Không sửa lùi lịch sử hoặc báo thành công sớm |

Không dùng nhật ký toàn văn tên, điện thoại và địa chỉ như cách duy nhất để kiểm tra phiên bản. Có thể ghi mã tham chiếu cùng kết quả đã che phần nhạy cảm, còn bản dữ kiện chi tiết ở nơi được phân quyền. Nếu cần cho người nhận xem tiến độ giao, giới hạn đúng phạm vi được giao; một liên kết giao hàng không tự cấp quyền xem số dư, điểm hoặc chứng từ công ty.

Một luồng tổng quát có thể biểu diễn như sau:

```mermaid
flowchart TD
  A["Khách chọn bản người nhận và nơi nhận"] --> B["Kiểm tra tập trường và lựa chọn thực hiện"]
  B --> C{"Đủ dữ kiện và được phục vụ?"}
  C -- "Chưa đủ hoặc không phù hợp" --> D["Giữ nháp và nêu phần cần sửa hoặc chọn lại"]
  D --> A
  C -- "Đủ để đề nghị" --> E["Tính phương án và tiền trên đúng tập hàng"]
  E --> F["Chọn và kiểm tra bộ thông tin chứng từ riêng"]
  F --> G["Khách xem và đồng ý đúng bản tổng hợp"]
  G --> H["Đối chiếu ý định và hiệu lực tại mốc nhận đơn"]
  H --> I{"Giữ đủ hàng và quyền cần thiết?"}
  I -- "Không" --> D
  I -- "Có" --> J["Chốt một đơn với bản nhận và chứng từ bất biến"]
  J --> K["Thu và thực hiện theo đơn; thay đổi có hồ sơ riêng"]
```

Sơ đồ tóm tắt đường đi mới. Với yêu cầu gửi lại, cần tra kết quả ý định đã có trước khi tạo đường đi mới hoặc xin giữ lần nữa. “Bất biến” trong sơ đồ là bản lịch sử chấp nhận được bảo toàn, không cấm một hồ sơ thay đổi hợp lệ tạo bản cam kết kế tiếp.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả nhìn thấy được

Dùng dữ kiện mục 6, trừ khi hàng kiểm tra nêu rõ nhánh độc lập. Các tình huống nhằm kiểm chứng quy tắc và sổ kết quả, không chỉ sự có mặt của trường trên giao diện.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | K-17 mua, chọn Lan nhận, công ty An Lâm nhận chứng từ | Ba vai trò được giữ riêng; hạng vẫn xét K-17; không đổi nguồn hoàn theo tên công ty |
| AC02 | Chọn “Dùng liên hệ của tôi”, sau đó sửa tên người nhận | Bản nháp đổi theo thao tác; hồ sơ tài khoản không bị sửa nếu chưa chọn lưu |
| AC03 | Đã chọn R8, sổ địa chỉ ở thiết bị khác đổi mặc định | Lượt đang mở không lặng lẽ quay về nơi mặc định mới |
| AC04 | Địa chỉ có phần chuẩn hóa khác nơi khách nhập | Cho khách xác nhận lựa chọn đúng; không tự ghi đè để bỏ lỗi |
| AC05 | Liên hệ đúng định dạng nhưng chưa xác minh quyền sở hữu | Không hiển thị như toàn bộ người nhận và địa chỉ đã xác thực |
| AC06 | R7 giao được toàn tập, chưa chấp nhận đơn | Tiền hàng 1.100.000đ, phí ròng 0đ; chưa có giữ A/B/C |
| AC07 | Đổi từ R7 sang R8 trong ca chính | Tái xét toàn tập; tiêu chuẩn 70.000, phụ phí 20.000, hỗ trợ 40.000; tổng 1.150.000đ |
| AC08 | Chỉ sửa địa chỉ chứng từ D2 sang D3, nơi nhận vẫn R8 | Kiểm tra nhóm chứng từ; không dùng D3 để tính lại vùng giao hoặc đổi R8 |
| AC09 | Dữ liệu D3 chưa đủ theo loại đầu ra đã chọn | Nêu trường và lựa chọn cần hoàn thiện; không báo đã nhận/phát hành nếu chưa đạt điều kiện |
| AC10 | Dịch vụ đối chiếu chứng từ chưa có kết quả | Phản ánh trạng thái chưa xác định theo chính sách, không gắn sai/đúng giả |
| AC11 | Kết quả phí R7 về sau khi R8/Q18 đã hiện hành | Không ghi đè phí ròng 50.000đ của R8 bằng 0đ của R7 |
| AC12 | Tab cũ gửi xác nhận R7 khi lượt hiện hành là R8 | Xử lý xung đột hoặc yêu cầu xem lại; không ghép R7 với Q18/D3 tùy tiện |
| AC13 | R8 không phục vụ B theo nhánh X | Không nhận toàn tập; muốn mua A+C phải tính lại mã, không giữ giảm 60.000đ trên A từ bản có B |
| AC14 | Khách chọn nhận tại điểm thay giao tận nơi | Kiểm tra điểm/nguồn/giá kênh/quyền phí và bản đồng ý; không chỉ đặt phí về 0 |
| AC15 | 09:00 chấp nhận đúng Q18/R8/D3 | Một O-17, giữ A:2/B:1/C:1; tổng cần thu 1.150.000đ, bản lịch sử đầy đủ |
| AC16 | I-17 đã nhận nhưng phản hồi mất; gửi lại cùng nội dung | Trả O-17 hoặc trạng thái của nó; không tạo đơn/giữ/lượt ưu đãi thứ hai |
| AC17 | Gửi lại I-17 nhưng đổi sang R9 | Không biến nội dung khác thành cùng yêu cầu thành công; xử lý xung đột hoặc thay đổi có hồ sơ |
| AC18 | Hai khách cùng được báo giao được B cuối | Chỉ một chỗ giữ B tại mốc chấp nhận; kết quả kiểm tra địa chỉ không thay việc giữ |
| AC19 | Thu đủ 09:04, tác vụ chờ thu cũ đến 09:15 | Không giải phóng lượng đang phục vụ; nơi nhận vẫn R8 |
| AC20 | Sửa địa chỉ mặc định sau O-17; yêu cầu đổi đơn chưa xong | O-17 không tự đổi; phân biệt yêu cầu thay đổi với thay đổi đã chấp nhận |
| AC21 | B nhận trả hợp lệ sau giao trong ca chính | Một quyền hoàn 360.000đ; nguồn hoàn theo giao dịch, không tự gửi cho Lan hoặc chủ thể chứng từ |
| AC22 | RF-B17 còn chờ, yêu cầu hoặc kết quả thành công bị lặp | Không tạo thêm 360.000đ; sau thành công ròng 790.000đ, A/C và phí bảo lưu đúng |
| AC23 | Nhánh L: giải phóng hợp lệ, B thuộc đơn khác, thu muộn lặp 1.150.000đ | Một giao dịch thực thu và một nghĩa vụ hoàn toàn bộ; không chiếm lại B, không cộng hoàn B ca chính |
| AC24 | Phiếu đóng gói, thông báo người nhận và bản chứng từ được tạo | Chỉ chia sẻ đúng dữ kiện theo mục đích; trạng thái phát hành/gửi không suy từ trạng thái giao hoặc hoàn |

Trong nghiệm thu, cần ghi điều kiện ban đầu của chỗ giữ và khoản thu. “Tiền đến muộn” có thể là kết quả báo muộn của khoản đã thành công trong hạn hoặc thực thu sau khi giữ hết hạn; hai trường hợp không được dùng chung một kết luận. AC23 đã quy định rõ nhánh hết hạn hợp lệ và không có kết quả chưa rõ cần đối chiếu.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nghiệp vụ | Cách sửa đặc tả |
|---|---|---|
| Dùng một tên/địa chỉ cho mọi vai trò | Giao sai người, tính sai phí, lập sai đầu ra | Tách người mua/người nhận/chủ thể chứng từ/kênh nhận bản |
| Lấy số điện thoại người nhận để xét khách mới | Chuyển quyền ưu đãi sang người chỉ nhận hộ | Chốt chủ thể quyền độc lập với liên hệ thực hiện |
| Chọn địa chỉ đã lưu là bỏ kiểm tra phục vụ | Bán tập hàng không thể giao theo phương án hiện tại | Đánh giá lại theo dòng, vùng, nguồn và thời điểm |
| Chuẩn hóa địa chỉ bằng ghi đè ngầm | Khách đồng ý một nơi nhưng đơn giao nơi khác | Lưu lựa chọn và xin xác nhận phần có thể đổi nơi nhận |
| Chỉ kiểm tra trường có giá trị | Đủ ô nhưng thiếu nghĩa vụ hoặc có liên hệ sai dạng | Tách kiểm tra đủ, hợp lệ, đối chiếu và phục vụ |
| Sửa địa chỉ chứng từ làm đổi phí giao | Báo giá sai dù nơi nhận không đổi | Gắn mỗi trường với đúng mục đích và quan hệ tác động |
| Đổi địa chỉ nhưng giữ tổng cũ | Thu thiếu/phụ phí ẩn hoặc dùng quyền không còn đúng | Tái tính toàn bộ cấu phần và hiển thị bản thay đổi |
| Tổng không đổi thì khỏi đồng ý lại | Địa chỉ, phần mua hoặc quyền hoàn khác bị che | Kiểm soát nội dung và phiên bản, không chỉ số tổng |
| Tính được phí là xem như đã giữ hàng | Hai khách đều được cam kết món cuối | Tách đánh giá phương án khỏi mốc cấp giữ hữu hạn |
| Phản hồi cũ ghi đè lựa chọn mới | Đơn lắp ghép người nhận, phí, chứng từ khác bản | Gắn phản hồi với bản đầu vào và chỉ áp bản hiện hành |
| Gửi lại sau mất phản hồi tạo đơn mới | Nhân giữ, thu hoặc lượt ưu đãi | Tra kết quả ý định cũ và kiểm tra nội dung nhất quán |
| Sửa sổ địa chỉ để đổi luôn đơn cũ | Mất lịch sử cam kết, giao sai sau xác nhận | Chụp bản giao dịch và dùng hồ sơ đổi đơn riêng |
| Chứng từ mang tên ai thì hoàn cho người đó | Hoàn sai nguồn hoặc sai người được phép nhận | Giữ quy tắc nguồn hoàn của giao dịch, tách vai trò |
| Sao chép toàn bộ thông tin ra mọi đầu ra | Người nhận hoặc vận hành thấy dữ liệu không cần thiết | Thiết kế phạm vi xem và trường theo từng mục đích |

## Bài thực hành

Các bài dưới đây độc lập với nhau và độc lập với ca chính. Không cộng số tiền, nguồn giữ hoặc kết quả trả giữa các bài.

### Bài 1. Chọn đúng vai trò và tính phí sau đổi nơi nhận

Tài khoản P mua một máy giá 500.000đ và hai phụ kiện giá 150.000đ/chiếc. Không có giảm tiền hàng. P chọn em mình là Q nhận hàng; chứng từ theo thông tin tổ chức R. Quyền của P hỗ trợ tối đa 25.000đ phí giao tiêu chuẩn, không hỗ trợ phụ phí.

Nơi nhận A có tiêu chuẩn 20.000đ, không phụ phí. Nơi nhận B có tiêu chuẩn 45.000đ và phụ phí 10.000đ. Cả hai đều phục vụ đủ hàng. Địa chỉ chứng từ của R khác A và B; sửa riêng nhóm R không làm đổi tiền trong chính sách bài này.

Yêu cầu:

1. Xác định chủ thể quyền, người nhận, chủ thể chứng từ và nguồn quyết định nơi giao.
2. Tính tổng tại A và B, chỉ rõ phần chênh.
3. Khi đổi sang B rồi chỉ sửa địa chỉ chứng từ R, nhóm nào phải kiểm tra lại và nhóm nào không được tự thay?
4. Nêu hai bằng chứng cho thấy hệ thống không trộn địa chỉ chứng từ với nơi nhận.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. P là chủ thể quyền theo dữ kiện; Q là người nhận; R là chủ thể chứng từ. Nơi giao theo bản A hoặc B được P chọn và chấp nhận, không theo địa chỉ của R.
2. Tiền hàng 500.000 + 2 × 150.000 = 800.000đ. A: phí 20.000 − 20.000 = 0, tổng 800.000đ. B: 45.000 + 10.000 − 25.000 = 30.000đ, tổng 830.000đ. Chênh 30.000đ là phí, không phải tăng giá hàng.
3. Đổi sang B phải kiểm tra phục vụ, phương án, cấu phần phí và bản đồng ý. Sửa nhóm R phải kiểm tra trường chứng từ; không đổi B, người nhận Q hoặc tự áp địa chỉ R vào phép tính giao.
4. Có thể kiểm tra: (a) đổi địa chỉ chứng từ nhưng giữ B thì tổng vẫn 830.000đ và bản nơi nhận không đổi; (b) đầu ra xác nhận cho thấy Q/B phục vụ giao và R phục vụ chứng từ với các tham chiếu riêng. Cả hai dựa trên chính sách đã cho, không khái quát rằng chứng từ không bao giờ ảnh hưởng giá ở mọi sản phẩm.

</details>

### Bài 2. Hai tab và bản nhận hàng không còn hiện hành

Giỏ J gồm X:2 × 240.000đ và Y:1 × 320.000đ. M80 giảm 80.000đ cho toàn tiền hàng, phân bổ theo tỷ trọng. Địa chỉ N1 giao tiêu chuẩn 30.000đ, quyền hỗ trợ đủ 30.000đ. Địa chỉ N2 giao tiêu chuẩn 20.000đ và phụ phí 10.000đ, quyền chỉ hỗ trợ phần tiêu chuẩn tối đa 20.000đ. N2 do đó có phí khách trả 10.000đ.

Tab T1 đang giữ bản Q1/N1. Ở T2, khách đổi sang N2 và được bản Q2; sau đó nhập thông tin tổ chức D2. Kết quả Q1 trả về muộn. Chính sách dùng phiên bản toàn lượt mua và yêu cầu đồng ý bản hiện hành. Cả hai địa chỉ đều phục vụ được toàn tập.

Sau khi xem lại, khách chấp nhận Q2/N2/D2 thành O2, thu và giao đủ. X-U1 được nhận trả hợp lệ; bảo lưu hàng còn giữ và không hoàn phí giao đã thực hiện.

Yêu cầu:

1. Tính phân bổ M80, tiền từng đơn vị X và hai tổng Q1/Q2.
2. Nêu kết quả khi Q1 về muộn và T1 cố xác nhận bản cũ.
3. Tính tiền hoàn X-U1 và tiền ròng sau hoàn, chỉ rõ địa chỉ nào là lịch sử của O2.
4. Nếu RF-X đang chờ mà một nhân viên tạo hồ sơ khác cho cùng X-U1, kết quả nghiệp vụ phải ra sao?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Tiền trước mã 480.000 + 320.000 = 800.000đ. X nhận giảm 48.000, còn 432.000đ, mỗi X 216.000đ; Y nhận giảm 32.000, còn 288.000đ. Tiền hàng sau mã 720.000đ. Q1 phí ròng 0 nên tổng 720.000đ; Q2 phí ròng 10.000 nên tổng 730.000đ.
2. Q1 không ghi đè Q2. T1 xác nhận Q1 phải được trả xung đột hoặc yêu cầu xem bản hiện hành; không ghép N1 với D2 rồi dùng tổng của N2. Chưa có chấp nhận thì chưa khẳng định đã giữ hàng.
3. Hoàn X-U1 216.000đ. Ròng 730.000 − 216.000 = 514.000đ = X còn 216.000 + Y 288.000 + phí 10.000. N2 là nơi nhận đã chốt với O2; việc đổi mặc định sau đó không sửa lịch sử này.
4. Khoản RF-X đang chờ đã chiếm quyền hoàn tương ứng. Hồ sơ khác không được nhận thêm cùng đơn vị hoặc mở thêm 216.000đ. Khi thành công bị báo lặp, tổng hoàn vẫn 216.000đ; nếu có thất bại xác định thì xử lý đúng nghĩa vụ cũ theo trạng thái đã đối chiếu, không suy từ việc chưa có phản hồi.

</details>

### Bài 3. Đặc tả món cuối, đổi nơi nhận và khoản thu đến muộn

Lượt I9 chọn M:2 × 280.000đ và N:1 × 420.000đ. Mã V98 giảm 98.000đ trên toàn tiền hàng; phân bổ theo tỷ trọng. Phương án giao có phí khách trả 18.000đ sau hỗ trợ. Người mua K, người nhận L và chủ thể chứng từ F là ba vai trò độc lập.

N chỉ còn một chiếc ở nguồn có thể phục vụ nơi nhận Z. Hai khách đều được hiển thị phương án tới Z. I9 là bên được nhận trước lúc 10:00, giữ đủ M:2/N:1 đến trước 10:12. Không có kết quả thu chưa rõ tại hạn. I9 hết hạn hợp lệ và giải phóng; N sau đó được giữ cho khách khác. Chính sách không tiếp tục I9 khi thiếu N. Đến 10:14 có một khoản thực thu đúng tổng I9, và thông báo thu của khoản này bị gửi hai lần.

Yêu cầu:

1. Tính tiền hàng sau mã, phần ròng từng đơn vị và tổng I9.
2. Mô tả kết quả của khách không giành được N ở mốc nhận đơn, dù địa chỉ đã được đánh giá phục vụ.
3. Xác định nghĩa vụ sau khoản thu 10:14; có được đổi địa chỉ Z sang nơi khác hoặc chiếm lại N để cứu đơn không?
4. Nêu bộ dữ kiện cần giữ để đối chiếu người nhận, chứng từ, nguồn giữ, giao dịch thu và nghĩa vụ hoàn.
5. Nếu thay toàn bộ nhánh hết hạn bằng ca thu trong hạn, giao đủ và chỉ trả một M theo chính sách bảo lưu, tính khoản hoàn và ròng. Không cộng nhánh này vào nhánh tiền muộn.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Tiền trước mã 560.000 + 420.000 = 980.000đ. M nhận giảm 56.000, ròng 504.000, mỗi M 252.000đ; N giảm 42.000, ròng 378.000đ. Tiền hàng ròng 882.000; tổng gồm phí 18.000 là 900.000đ.
2. Khách còn lại không được cấp N trùng. Đánh giá phục vụ Z chỉ là kết luận phương án có thể đề nghị theo dữ kiện lúc xét; không phải cam kết nguồn giữ. Trả kết quả thiếu hoặc lựa chọn được phép, không tự nhận đủ rồi để vận hành giải quyết.
3. Ghi một giao dịch thực thu 900.000đ và một nghĩa vụ hoàn toàn bộ 900.000đ. Không nhận lần hai vì thông báo lặp, không tự lấy N của khách khác và không chuyển địa chỉ để tiếp tục một nội dung chưa được đồng ý. Muốn mua phương án mới cần lựa chọn, kiểm tra nguồn và cam kết mới tách bạch. Khi hoàn còn chờ phải nói đang xử lý, không nói đã hoàn.
4. Cần quan hệ I9–bản tập mua–Z/người nhận L–bộ chứng từ F; bản đồng ý; định danh và lượng giữ M/N với hạn, kết quả giải phóng; mã đơn đã nhận; giao dịch thu thực tế cùng dấu nhận diện kết quả lặp; nghĩa vụ hoàn gắn khoản thu, số đã và đang thực hiện. Giữ dữ kiện chi tiết theo quyền, không phát tán toàn bộ thông tin của L/F vào nhật ký công khai.
5. Đây là nhánh độc lập: thu 900.000đ, giao đủ rồi nhận một M; hoàn 252.000đ, ròng 648.000đ = M còn 252.000 + N 378.000 + phí 18.000. Không vừa hoàn 900.000đ của nhánh hết hạn vừa cộng 252.000đ này.

</details>

### Bài 4. Thiết kế bản nhận và chứng từ cho hai nhà bán, hai hồ sơ hoàn

Ca I44 độc lập. Khách K chọn P:2 × 275.001đ của nhà bán An và Q:1 × 349.998đ của nhà bán Bình. M90 giảm 90.000đ trên toàn tiền hàng, phân bổ tỷ trọng: lấy phần nguyên trước, phần dư cấp cho dòng có số lẻ lớn nhất, hòa theo mã dòng đã chốt; chia tiếp P đều cho hai đơn vị. Không có giảm khác.

K là chủ thể quyền và người trả tiền gốc, chọn L nhận tại một nơi; tổ chức F là chủ thể chứng từ, kênh nhận bản chứng từ khác kênh giao. Chính sách hỗ trợ tối đa 25.000đ phí tiêu chuẩn, không hỗ trợ phụ phí. R1 có tiêu chuẩn 20.000đ, không phụ phí; R2 có tiêu chuẩn 60.000đ và phụ phí 15.000đ. Cả hai giao được toàn tập. Tại ca này, đổi riêng địa chỉ chứng từ không tác động tiền. Phiên bản toàn lượt mua yêu cầu đồng ý lại khi đổi R1 sang R2. Một tab còn Q1/R1 trong lúc tab khác đã chọn Q2/R2/D2.

Để đối chiếu, mỗi nhà bán phát hành đầu ra cho phần hàng của mình; nền tảng có đầu ra phí riêng. Đây là mô hình dữ liệu học tập, không mặc định loại hóa đơn hoặc trường pháp lý. Mỗi đầu ra có thể dùng bản chủ thể F chung nhưng trạng thái và bên phát hành riêng. Không nhân phí theo số đầu ra. Lượt nhận chỉ thành công khi giữ đủ cả ba đơn vị; không cho tự chấp nhận một phần. Ca chính chấp nhận Q2/R2/D2 thành O44, thu và giao đủ. Hai hồ sơ chấp nhận trả nối tiếp P-U1 rồi Q-1, bảo lưu giá hàng còn giữ và không hoàn phí đã thực hiện. Khi hồ sơ Q-1 được duyệt, khoản hoàn P-U1 vẫn đang chờ.

Yêu cầu:

1. Lập bộ dữ kiện xác nhận gồm vai trò, tập mua, bản nhận, phương án, D2, tiền và kết quả giữ; chỉ rõ người xem của phiếu giao, bản xác nhận và từng đầu ra chứng từ.
2. Tính phân bổ M90, tiền từng P/Q, Q1/Q2 và số cần đối chiếu trên hai đầu ra hàng cùng đầu ra phí của Q2.
3. Viết bốn GWT: Q1 về muộn; chỉ đổi địa chỉ chứng từ; thiếu Q cuối khi xin giữ; sửa mặc định sau O44. Mỗi ca nêu cả điều được đổi và điều không được đổi.
4. Tính hai quyền hoàn, tổng đang xử lý tối đa tại thời điểm cả hai đã mở, ròng sau chỉ P thành công và ròng sau cả hai thành công. Quy định kết quả hồ sơ thứ hai nhắm cùng P-U1 hoặc thông báo hoàn lặp.
5. Nêu quan hệ giữa điều chỉnh chứng từ của từng nhà bán với hai hồ sơ trả; thông tin nào không được tự chia sẻ cho L hoặc dùng để đổi nguồn hoàn?

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Có thể đặc tả K/quyền/nguồn trả, S44 gồm P-U1/P-U2/Q-1 với bên bán riêng, R2/L, phương án giao G2, D2/F/kênh nhận bản chứng từ, Q2 và C2 đã đồng ý, I44/O44 cùng kết quả giữ P:2/Q:1. Phiếu giao cho phạm vi thực hiện chỉ cần L/R2 và phần hàng; K được xem bản xác nhận của mình; An/Bình/nền tảng nhận dữ kiện F cần cho đúng đầu ra được phân công. Mã sổ địa chỉ là tham chiếu nguồn, không thay bản R2 chụp với O44.
2. Tổng hàng 550.002 + 349.998 = 900.000đ. Giảm lý tưởng P 55.000,2đ và Q 34.999,8đ; phần nguyên tổng 89.999đ nên một đồng dư thuộc Q. P giảm 55.000đ, còn 495.002đ, mỗi P 247.501đ; Q giảm 35.000đ, còn 314.998đ. Tổng hàng ròng 810.000đ. R1 phí 0đ nên Q1 810.000đ; R2 phí 60.000 + 15.000 − 25.000 = 50.000đ nên Q2 860.000đ. Đầu ra An đối chiếu hàng 495.002đ, Bình 314.998đ, phí nền tảng 50.000đ; cộng đúng 860.000đ, không lập thêm khoản thu khi chia đầu ra.
3. Bốn GWT có thể là: (a) đã chọn Q2/R2/D2, khi Q1 đến, thì không ghi đè nơi nhận/phí hiện hành; tab cũ cần xem lại, chưa tạo giữ; (b) chỉ sửa địa chỉ D2, khi kiểm tra lại, thì kiểm tra trường chứng từ nhưng R2/phí 50.000đ không tự đổi; (c) chưa nhận O44, Q cuối thuộc khách khác, khi nhận đủ tập, thì không chấp nhận thiếu Q hay tự chốt An riêng, trả lựa chọn mới chưa có cam kết đủ; (d) O44 đã nhận R2, khi K đổi mặc định, thì sổ khách được đổi theo quyền nhưng O44 giữ R2/D2 lịch sử; muốn đổi đơn cần quy trình riêng.
4. P-U1 có quyền 247.501đ, Q-1 có quyền 314.998đ. Khi cả hai khoản đang xử lý, tổng chiếm quyền 562.499đ, nhưng H vẫn 0đ nếu chưa khoản nào thành công. Sau chỉ P thành công: H 247.501đ/P còn chờ 314.998đ, ròng thu trừ hoàn thành công 612.499đ; phần này còn bao gồm nghĩa vụ đang hoàn Q. Sau cả hai: H 562.499đ/P 0đ, ròng 297.501đ = P-U2 247.501đ + phí 50.000đ. Hồ sơ khác nhắm P-U1 không được cấp lại quyền; xác nhận cùng giao dịch tới hai lần không làm tăng H. Nguồn hoàn theo giao dịch K đã trả, không theo L hoặc tên F.
5. Hồ sơ trả P-U1 liên kết đúng đầu ra An, hồ sơ trả Q-1 liên kết đúng đầu ra Bình; ghi yêu cầu điều chỉnh và kết quả từng bên riêng. Không suy “đã điều chỉnh” từ H hoặc ngược lại. Không gửi mã định danh/chứng từ tổ chức hay nguồn thu chi tiết cho L chỉ vì L nhận hàng; không biến địa chỉ chứng từ thành nơi giao hoặc tài khoản hoàn. Nhánh thiếu Q không cộng tiền/hàng với nhánh O44 giao đủ rồi trả.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “Dùng thông tin của tôi” nên là sao chép có phạm vi thay vì liên kết sống giữa hồ sơ và đơn?
2. Địa chỉ hợp lệ về định dạng khác với kết quả được phục vụ và chỗ giữ hàng như thế nào?
3. Nếu tổng tiền không đổi nhưng người nhận hoặc kênh nhận chứng từ đổi, có thể dùng lại sự đồng ý cũ chỉ vì tổng bằng nhau không?
4. Tại sao một địa chỉ chứng từ có thể dùng chung làm đầu vào nhưng mỗi nhà bán vẫn cần trạng thái phát hành riêng?
5. Khi có kết quả đặt chưa rõ và B đang hết ở nguồn, vì sao phải tra I-17 trước khi khuyên khách đặt mới?
6. Vì sao hoàn B của O-17 không làm Lan trở thành người nhận tiền và không chứng minh chứng từ đã điều chỉnh?

<details>
<summary>Gợi ý tự kiểm tra</summary>

1. Sao chép tạo bản nháp có mục đích và cho khách sửa riêng; bản đã chấp nhận phải giữ được nội dung lúc đồng ý. Liên kết sống có thể khiến sửa mặc định hôm sau đổi nơi giao của đơn đang thực hiện mà không có lựa chọn tương ứng.
2. Định dạng cho biết trường có hình thức phù hợp; phục vụ cho biết phương án theo dòng/vùng/nguồn tại mốc đánh giá; giữ mới chiếm lượng hữu hạn theo chủ thể và hạn. Đạt mức trước không tự chứng minh mức sau.
3. Không. Tổng không mô tả đầy đủ nội dung cam kết hoặc phạm vi người được thấy dữ liệu. Cần đánh giá thay đổi theo chính sách, lưu bản đúng và lấy sự đồng ý tương ứng; không ghép R cũ với D mới tùy tiện.
4. Dữ kiện chủ thể F có thể giống nhau nhưng bên phát hành, phần hàng, lần điều chỉnh và kết quả gửi/phát hành khác nhau. Một kết quả thành công của An không chứng minh Bình hoặc nền tảng đã hoàn tất đầu ra của mình.
5. B có thể đang được giữ cho chính O-17 đã chấp nhận dù trình duyệt mất phản hồi. Tra ý định và so nội dung ngăn tạo đơn/giữ/lượt mới hoặc kết luận thiếu sai; chưa rõ kết quả không đồng nghĩa thất bại xác định.
6. Lan chỉ có vai trò nhận hàng; quyền hoàn gắn dòng/nguồn thu và quy tắc của giao dịch. Hoàn tiền và điều chỉnh chứng từ do các bước/bên khác xác nhận; phải theo dõi hai trạng thái cùng liên kết thay vì suy từ một nhãn chung.

</details>

## Checklist nghiệm thu

- [ ] Gán mục đích và phạm vi quyền riêng cho người mua, chủ thể quyền, người nhận, nguồn trả, chủ thể và kênh nhận chứng từ.
- [ ] Kiểm tra bộ trường theo phương án nhận và loại đầu ra; không ép nhập địa chỉ giao tận nơi cho nhánh chỉ nhận tại điểm nếu chính sách không yêu cầu.
- [ ] Thử sao chép, sửa nháp, lưu sổ và đổi mặc định: chỉ đúng đối tượng được chọn thay đổi, không sửa lùi bản đơn.
- [ ] Tách trạng thái thiếu dữ kiện, không đáp ứng và chưa xác định kết quả; bảo toàn phần hợp lệ để khách sửa đúng chỗ.
- [ ] Thử địa chỉ chuẩn hóa khác ý định: khách được xem và chọn đúng nơi trước khi dùng để chấp nhận.
- [ ] Đổi vùng hoặc phương án phải tái xét toàn tập; kiểm chứng ca R8 không phục vụ B không tự nhận A/B/C hoặc giữ mã cũ cho A+C.
- [ ] Kiểm tra R7 phí 0đ và R8 phí 50.000đ: tổng 1.100.000/1.150.000đ; D3 đổi riêng không tự tác động nơi giao hay phí.
- [ ] Làm kết quả R7 đến sau R8 và tab cũ xác nhận: không ghi đè hiện hành, không tạo đơn ghép bản người nhận/tiền/chứng từ.
- [ ] Chạy cạnh tranh B cuối, mất phản hồi, gửi lại cùng/khác nội dung: một kết quả và một bộ giữ đúng ý định; chưa rõ được đối chiếu trước đặt mới.
- [ ] Thu đủ trước hạn rồi đổi sổ địa chỉ: giữ phục vụ không bị hạn chờ thu cũ giải phóng, O-17 vẫn R8/D3 hoặc có hồ sơ đổi hợp lệ riêng.
- [ ] Kiểm tra R-B17 đang chờ và hai kết quả hoàn: một quyền 360.000đ, cuối ròng 790.000đ; nhánh L hoàn toàn bộ tách biệt, không cộng ca chính.
- [ ] So từng phiếu/đầu ra với vai trò được xem; trạng thái phát hành, gửi, giao và điều chỉnh chứng từ không suy từ thu/hoàn tiền.

## Ghi nhớ

Bước chọn người nhận, địa chỉ và thông tin xuất chứng từ hoàn thành khi bản dữ kiện đủ để nhận đúng cam kết, khách hiểu đúng tác động và hệ thống có thể giải thích lại theo từng phần hàng. Một biểu mẫu điền kín chưa đạt mục tiêu nếu nơi giao, người hưởng quyền, chủ thể chứng từ, nguồn thu và quyền hoàn vẫn bị trộn với nhau.

## Tài liệu tham khảo

1. [Shopify Help Center — Address collection preferences](https://help.shopify.com/en/manual/checkout-settings/address-collection-preferences). Tra cách phân biệt địa chỉ giao/thanh toán, gợi ý nhập và kiểm tra địa chỉ theo cấu hình sản phẩm; dùng làm ví dụ thực tế, không xem địa chỉ thanh toán là toàn bộ yêu cầu chứng từ pháp lý.
2. [WHATWG HTML Standard — Form control infrastructure, Autofill](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html). Tra các nhóm mục đích `shipping`, `billing`, `section-*` khi bàn giao biểu mẫu cho đội giao diện, để điền nhanh không trộn người/vai trò; đây là quy ước biểu mẫu, không cấp quyền ưu đãi hay xác minh khả năng giao.
3. [Shopify Help Center — Editing customer details on an order](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders/customer-details). Đối chiếu ví dụ thay thông tin liên hệ của một đơn riêng với cập nhật hồ sơ khách, giới hạn sửa địa chỉ và bước rà soát thay đổi sau đặt; chính sách cần được xác định cho sản phẩm đang phân tích, không sao chép thành quy tắc phổ quát.
