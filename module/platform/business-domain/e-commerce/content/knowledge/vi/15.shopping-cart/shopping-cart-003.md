# Xác định khi nào hai lần thêm hàng được gộp thành một dòng

> **Trọng tâm bài học:** Quyết định hai lần thêm có thể cùng dòng bằng sự tương đương của cam kết mua, rồi cộng lượng và tính lại tiền trên đúng phiên bản giỏ. **Nguyên tắc cốt lõi:** Một ý định chỉ tác động một lần; gộp để trình bày không được xóa cấu hình, nguồn quyền, nhu cầu tồn hoặc phân bổ từng đơn vị dùng khi hoàn.

## Mục tiêu học tập

- Xây dựng tập thuộc tính quyết định gộp, phân biệt lựa chọn khách đã xác nhận với giá hoặc nhãn ưu đãi tính ra sau đó.
- Phân loại lần bấm mới, yêu cầu gửi lại và thao tác đặt lại số lượng để xác định đúng phần lượng được phép thay đổi.
- Tính lại bậc giá, ngưỡng mã, phân bổ theo đơn vị và tiền hoàn sau khi các lần thêm được hợp nhất.
- Thiết kế kết quả cho khác cấu hình, vượt hạn mức, thao tác trên dòng cũ và tranh nguồn hàng cuối mà không nhận thiếu ngầm.
- Kiểm chứng sổ giỏ–đơn–giữ hàng–hoàn tiền qua các tiêu chí Given–When–Then, kể cả thông báo đến muộn hoặc bị lặp.

## 1. Gộp dòng là một quyết định về cam kết mua, không chỉ là cách làm gọn giỏ

Khách thêm một bình giữ nhiệt màu đen vào giỏ, xem thêm sản phẩm rồi bấm thêm hai chiếc nữa. Giỏ nên hiện một dòng với số lượng ba hay hai dòng có số lượng một và hai? Câu trả lời không chỉ phụ thuộc vào mã hàng. Hai chiếc bình cùng mã có thể thuộc hai người bán, có nội dung khắc tên khác nhau, được mua theo hai điều kiện thương mại khác nhau hoặc một chiếc là quà tặng. Gộp chúng sai có thể làm mất lựa chọn của khách, áp giá không đúng, giữ tồn thiếu và hoàn tiền nhầm sau khi giao.

**Gộp dòng** trong bài này là hợp nhất các đơn vị mà cửa hàng có thể mô tả bằng cùng một bộ thuộc tính mua hàng, cộng số lượng đúng một lần và tính lại các kết quả phụ thuộc trên toàn bộ giỏ. Đây không phải việc cộng hai số tiền đang hiển thị. Cũng không phải việc kết luận rằng hàng đã được giữ cho khách.

Cần tách ba tầng:

| Tầng | Câu hỏi cần trả lời | Có thể gộp đến mức nào? |
| --- | --- | --- |
| Nhóm trình bày | Khách muốn nhìn các món liên quan cạnh nhau không? | Có thể gom nhiều dòng khác điều kiện dưới cùng một sản phẩm hoặc combo, nhưng vẫn phải cho xem chi tiết |
| Dòng nghiệp vụ của giỏ | Khách đang mua các đơn vị có cùng lựa chọn và nghĩa vụ thực hiện không? | Chỉ gộp khi mọi thuộc tính nhận diện bắt buộc tương đương |
| Phân bổ theo đơn vị của đơn đã chốt | Mỗi đơn vị mang tiền, ưu đãi, nguồn quyền và lượng thực hiện nào? | Phải giữ được chi tiết để giao, hủy và hoàn từng phần, dù màn hình vẫn hiện một dòng |

Một dòng “Bình đen × 3” có thể là cách hiển thị tốt. Nó không cho phép hệ thống quên rằng một đồng làm tròn của khoản giảm đã thuộc về đơn vị thứ nhất, hoặc một chiếc đã giao còn hai chiếc đang chờ. Ngược lại, việc kho chia ba chiếc ra hai kiện không tự tạo ra hai ý định mua khác nhau.

Đầu ra của phân tích là một **hợp đồng gộp dòng**: những trường nào quyết định cùng dòng, cách cộng số lượng, phạm vi kiểm tra hạn mức, cách tính lại giá và quyền lợi, cách trả kết quả khi yêu cầu lặp hoặc giỏ đã đổi.

## 2. Tách ba câu hỏi trước khi viết quy tắc “cùng sản phẩm thì cộng số lượng”

### 2.1. Có cùng đối tượng được phép thao tác không?

Hai lần thêm phải thuộc cùng giỏ đang có thể chỉnh sửa và cùng phạm vi sở hữu hợp lệ. Không gộp trực tiếp hàng của hai giỏ chỉ vì khách đăng nhập cùng một tài khoản. Gộp giỏ khách vãng lai với giỏ tài khoản là một nghiệp vụ riêng, cần xác định nguồn, đích, điều kiện hiện tại và cách xử lý xung đột.

Một lần thêm hướng đến giỏ đã chốt hoặc đã hết hiệu lực không được tự chui vào đơn vừa tạo. Kết quả có thể là yêu cầu mở giỏ mới hoặc chọn lại giỏ đang hoạt động, theo chính sách được công bố. Cũng không tự chuyển một ý định cũ sang giỏ khác trong lúc gửi lại yêu cầu, vì như vậy một thao tác có thể tạo tác động ở hai nơi.

### 2.2. Có thật sự là hai ý định thêm khác nhau không?

Khách chủ động bấm “Thêm 1” hai lần có thể muốn mua hai đơn vị. Trình duyệt gửi lại một lần bấm vì mất mạng chỉ muốn hoàn tất một ý định. Hai trường hợp có thể có nội dung giống hệt nhau nhưng không có cùng ý nghĩa.

- **Hai ý định mới:** cộng hai lượng được chấp nhận, nếu điều kiện cho phép.
- **Một ý định được gửi lại:** trả kết quả của chính thao tác đó; không cộng thêm lượng, không thêm quyền và không giữ hàng lần nữa.
- **Cùng mã ý định nhưng nội dung khác:** báo xung đột để khách làm rõ; không coi là lần thêm mới và không lặng lẽ dùng nội dung đến sau.

Nhận diện ý định phải đứng trước quyết định có gộp dòng hay không. Nếu chỉ dò dòng trùng sau khi cộng lượng, yêu cầu lặp vẫn có thể làm sai số lượng trên một dòng duy nhất.

### 2.3. Nếu là hai ý định mới, các đơn vị có đủ tương đương để cùng dòng không?

Đây là câu hỏi chính của bài học. “Cùng SKU” là điều kiện hữu ích nhưng thường chưa đủ. Cần so sánh các thuộc tính **được khách chọn hoặc được chính sách cam kết**, thay vì so sánh mọi giá trị tính toán hoặc mọi dữ liệu kỹ thuật.

Ví dụ, giá dự kiến 300.000đ trước khi đủ bậc mua nhiều và giá 280.000đ sau khi đạt bậc là hai kết quả tính toán của cùng một điều kiện mua. Chúng không nhất thiết làm hai lần thêm thành hai dòng. Nhưng giá công khai và giá được bảo đảm bằng hai báo giá riêng có thể là hai điều kiện thương mại không được trộn.

## 3. Xây dựng khóa gộp từ những khác biệt có ý nghĩa nghiệp vụ

Khóa gộp là tên gọi ngắn cho tập thuộc tính phải tương đương. Không bắt người học chọn một cấu trúc dữ liệu hay thuật toán lưu trữ cụ thể. Trước hết cần diễn đạt vì sao một khác biệt buộc cửa hàng giao khác, thu tiền theo căn cứ khác hoặc xử lý quyền lợi khác.

| Thuộc tính | Quy tắc mặc định trong giỏ bán lẻ mẫu | Ví dụ phải tách |
| --- | --- | --- |
| Người bán hoặc bên chịu trách nhiệm bán | Phải cùng đối tượng trong cùng phạm vi thương mại | Cùng SKU nhưng một món do S1 bán, món kia do S2 bán |
| Sản phẩm và biến thể có thể đặt | Phải cùng mã biến thể thực sự được bán | Dung tích 500 ml khác 750 ml; đen khác bạc |
| Đơn vị mua và quy cách đóng gói | Phải cùng đơn vị hợp đồng hoặc được quy đổi theo quy tắc rõ ràng | Một hộp sáu chiếc không mặc nhiên là sáu chiếc lẻ cùng giá và cùng chính sách trả |
| Tùy biến ảnh hưởng hiện vật | Phải tương đương theo quy tắc chuẩn hóa được chấp thuận | Khắc “AN” khác khắc “BÌNH”; ảnh in khác nhau |
| Dịch vụ gắn với từng đơn vị | Phải cùng gói và cùng người/phạm vi thụ hưởng khi có ý nghĩa | Hai năm bảo hành mở rộng khác không mua dịch vụ |
| Cấu hình combo và phiên bản được mua | Phải cùng cấu hình thương mại | Bộ chọn bình đen khác bộ chọn bình bạc, dù cùng mã bộ cha |
| Vai trò thương mại | Hàng mua không trộn với quà hoặc vật thay thế có nguồn quyền riêng | Một túi mua 50.000đ khác cùng túi được tặng giá 0đ |
| Nguồn cam kết đặc biệt | Phải cùng điều kiện nếu nó ràng buộc việc định giá hoặc thực hiện | Hàng đặt trước theo đợt khác hàng sẵn giao; giá bảo đảm theo báo giá riêng |
| Hình thức nhận khách đã chọn | Phải cùng phạm vi nếu khách mua theo cam kết nhận cụ thể | Nhận tại cửa hàng A khác giao tận nhà khi từng dòng được chọn cách nhận riêng |
| Địa chỉ/ngày giao gắn riêng từng dòng | So sánh khi nghiệp vụ cho phép chọn riêng và đó là cam kết mua | Cùng món nhưng một chiếc gửi đến mẹ, một chiếc gửi đến văn phòng |

Không có một khóa gộp cố định áp dụng cho mọi cửa hàng. Nếu website chỉ cho một địa chỉ giao cấp giỏ, địa chỉ không cần lặp thành điều kiện nhận diện của từng dòng. Nếu website cho nhiều địa chỉ trên cùng giỏ, sự khác nhau phải được giữ ở đúng phạm vi.

### 3.1. Những trường thường không nên tự làm tách dòng

- Thời điểm thêm, trang giới thiệu hoặc nguồn quảng cáo: giữ để phân tích nguồn nếu cần, nhưng không tự biến các đơn vị giống nhau thành những cam kết khác nhau.
- Giá dự kiến và nhãn ưu đãi vừa tính: đây thường là đầu ra cần tính lại, không phải nguồn định danh.
- Kho dự kiến do hệ thống phân bổ: nếu khách không chọn kho và cam kết bán không phụ thuộc kho, việc phân kho sau đó không làm khác dòng mua.
- Thứ tự hiển thị, ảnh thu nhỏ hoặc tên sản phẩm đã được chỉnh trong danh mục: không tự tạo một hàng mua mới khi biến thể và cam kết vẫn giống nhau.
- Mã yêu cầu gửi lại: dùng để chống tác động lặp của thao tác, không phải để buộc mỗi lần bấm thành một dòng mới.

Ngược lại, không được loại một trường khỏi khóa chỉ vì nó “không làm đổi giá”. Khắc tên miễn phí vẫn thay đổi hiện vật phải giao. Cùng tổng tiền không chứng minh hai lần thêm tương đương.

### 3.2. Phân biệt dữ kiện đầu vào với kết quả dẫn xuất

Ví dụ chương trình “mua từ ba bình cùng biến thể, giá 280.000đ/chiếc” có thể tạo ra hai cách bán khác nhau:

1. **Bậc giá của cùng một chào bán:** một chiếc đầu và hai chiếc thêm sau cùng tham gia tập đủ điều kiện; cộng lượng rồi tính lại cả ba.
2. **Gói ba chiếc là một quy cách bán riêng:** khách phải chọn gói; có thể có hộp, mã gói, yêu cầu trả và định mức riêng. Không tự biến ba chiếc lẻ thành gói nếu chưa có chính sách và sự lựa chọn tương ứng.

Nhà phân tích phải xác định cửa hàng đang dùng cách nào. Không suy ra từ việc hai phương án tình cờ có cùng tổng tiền.

## 4. Chuẩn hóa dữ liệu nhưng không xóa lựa chọn của khách

Hai bộ tùy chọn có thể biểu diễn khác nhau nhưng mang cùng nghĩa. Ví dụ thuộc tính màu được gửi là mã `BLACK`, còn màn hình ghi “Đen”; thứ tự chọn “cỡ rồi màu” khác “màu rồi cỡ”. Có thể chuẩn hóa về định danh chuẩn trước khi so sánh.

Tuy nhiên, chuẩn hóa là một quyết định nghiệp vụ có giới hạn:

| Dữ liệu | Chuẩn hóa có thể hợp lệ | Điều không được tự giả định |
| --- | --- | --- |
| Thuộc tính danh mục | Quy về mã biến thể và mã tùy chọn chuẩn | Hai mã gần giống là cùng một hàng bán |
| Thứ tự tùy chọn không có ý nghĩa | So theo tập tùy chọn đã định nghĩa | Đảo thứ tự các dòng chữ in mà khách muốn giữ thứ tự |
| Khoảng trắng trong tên khắc | Xử lý theo quy định đã cho khách xem bản xác nhận | Tự bỏ khoảng trắng giữa tên, đổi dấu hoặc đổi hoa/thường |
| Nội dung trống và tùy chọn mặc định | Chỉ coi tương đương nếu hợp đồng nói rõ | Bỏ qua yêu cầu “không in logo” vì giá bằng mặc định |
| Đơn vị mua | Quy đổi khi sản phẩm, giá, lượng và điều kiện trả thật sự tương đương | Gộp cân nặng ước tính với số lượng chiếc hoặc thùng với lẻ |
| Ghi chú giao chung | Giữ ở cấp giỏ nếu áp dụng chung | Chuyển ghi chú riêng từng món thành một ghi chú chung làm mất phạm vi |

Nếu nội dung khắc “An” và “AN” sẽ được sản xuất khác nhau, hai dòng phải tách dù công cụ tìm kiếm coi chúng giống nhau. Nếu nhà bán cam kết mọi nội dung đều chuyển thành chữ hoa và đã hiển thị bản xác nhận ấy trước khi thêm, hai đầu vào có thể trở thành cùng cấu hình. Điều quyết định là bản mà khách đã đồng ý, không phải một hàm so sánh chuỗi tùy tiện.

Khi thay đổi tùy chọn của dòng đã có, cần kiểm tra lại khóa gộp. Nếu dòng L2 được đổi cấu hình thành giống L1, có thể gộp theo chính sách. Nhưng phải công bố kết quả số lượng, giá, dịch vụ và định danh dòng sau thay đổi. Không chỉ đổi nhãn trên màn hình rồi để hai bộ thuộc tính ẩn mâu thuẫn nhau.

## 5. Chốt quy tắc cộng số lượng, kiểm tra giới hạn và nhận diện dòng

### 5.1. “Thêm” và “đặt số lượng” là hai lệnh khác nhau

Giỏ đang có ba chiếc:

- “Thêm 2” có ý nghĩa ứng viên số lượng mới là 3 + 2 = 5.
- “Đổi số lượng thành 2” có ý nghĩa ứng viên số lượng mới là 2.
- “Thêm lại yêu cầu Thêm 2 đã thành công” vẫn giữ kết quả tác động lần đầu, không thành 7.

Câu chữ nút, thông điệp phản hồi và yêu cầu nghiệp vụ phải nhất quán. Không dùng một thao tác lúc thì cộng thêm, lúc thì ghi đè tùy trang gọi đến.

### 5.2. Hạn mức có phạm vi riêng, không nhất thiết trùng khóa gộp

Một khách được mua tối đa năm chiếc của SKU trong đợt bán, bất kể khắc tên. Nếu họ đã có ba chiếc thường và hai chiếc khắc tên, giỏ có hai dòng nhưng tổng lượng tính hạn mức là năm. Tách cấu hình không tạo thêm quyền mua.

Tương tự, kiểm tra lượng có thể bán phải cộng nhu cầu chung của những dòng dùng cùng nguồn hàng. Hai dòng có tên khắc khác nhau có thể lấy từ cùng tồn bình đen chưa khắc. Không được cho mỗi dòng mua bốn chiếc chỉ vì khả dụng của SKU đang là bốn.

Cần ghi rõ tối thiểu:

- Giới hạn theo dòng, theo SKU, theo họ sản phẩm, theo chương trình hay theo khách và kỳ nào.
- Những trạng thái lượng nào tham gia: trong giỏ hiện tại, đang giữ ở giỏ khác, đơn đã chấp nhận, hàng đã trả có được hoàn hạn mức hay không.
- Khi vượt giới hạn: từ chối toàn bộ phần thêm, đề xuất lượng tối đa hay tự nhận một phần sau xác nhận.
- Phần nhận có được giữ hàng hay chỉ làm cập nhật nhu cầu trong giỏ.

Quy ước của bài: thao tác thêm được chấp nhận toàn bộ hoặc không đổi giỏ. Nếu không đủ điều kiện, trả lượng đề xuất và lý do; chỉ áp lượng nhỏ hơn khi khách chọn lại. Đây là chính sách mẫu, không phải quy luật bắt buộc cho mọi website.

### 5.3. Giữ định danh ổn định nhưng không thần thánh hóa mã dòng

Nếu hai lần thêm thật sự cùng dòng và dòng vẫn tồn tại, giữ mã dòng cũ giúp màn hình, báo giá và các thao tác đang chờ bám đúng đối tượng. Có thể giữ lịch sử đóng góp của từng ý định ở phía nghiệp vụ mà không tạo thêm dòng cho khách.

Khi gộp hai dòng đã tồn tại, cần có kết quả rõ ràng: dòng nào còn, dòng nào đã hợp nhất và các thao tác đang trỏ vào mã cũ được xử lý ra sao. Không dùng một mã dòng đã xóa để chỉ một hàng mua hoàn toàn khác. Một yêu cầu xóa đến muộn không được xóa nhầm dòng mới chỉ vì màn hình đang dùng lại vị trí thứ hai.

Không nhất thiết phơi toàn bộ định danh nội bộ cho khách. Nhưng sản phẩm bàn giao phải cho phép diễn đạt: “Hai dòng này đã hợp nhất; số lượng hiện tại là năm; báo giá cần được xem lại”, thay vì âm thầm trả thành công cho một tác động khác ý định.

## 6. Ví dụ hoàn chỉnh: cộng lượng trước, tính lại bậc giá và mã sau

### 6.1. Dữ kiện của giỏ mẫu

Giỏ C-17 thuộc cùng một khách, còn chỉnh sửa được, mua từ S1 và giao một địa chỉ. Tất cả khoản tiền dưới đây là đồng; giá mẫu đã gồm các khoản thuế cần thiết để không đưa bài sang phân tích thuế.

| Dòng | Hàng mua và cấu hình | Số lượng trước lần thêm mới | Giá đang áp dụng |
| --- | --- | --- | --- |
| L1 | Bình SKU `BINH-500-DEN`, 500 ml, đen, không khắc, không dịch vụ thêm | 1 | 300.000đ/chiếc |
| L2 | Bình lớn SKU `BINH-1000-BAC`, bạc, không khắc | 1 | 360.000đ/chiếc |

Các quy tắc đã chốt cho ví dụ:

1. Cùng người bán, biến thể, quy cách và tùy chọn của L1 thì gộp vào L1. Đây là hàng lẻ theo bậc giá, không phải một gói SKU riêng.
2. Từ ba chiếc `BINH-500-DEN` cùng điều kiện mua tiêu chuẩn trong giỏ, toàn bộ lượng thuộc bậc được tính 280.000đ/chiếc. Chưa đạt ba thì 300.000đ/chiếc. Không khóa giá tại từng lần thêm.
3. Mã M120 giảm 120.000đ khi tổng tiền hàng đủ điều kiện sau bậc giá từ 1.000.000đ. Cả L1 và L2 đều thuộc tập nhận giảm. Phân bổ giảm theo tỷ trọng tiền hàng; chia đến đơn vị, tổng phân bổ phải đúng 120.000đ.
4. Phí giao mẫu 30.000đ, không thuộc nền xét hoặc tập phân bổ mã.
5. Mỗi ý định thêm mới chỉ được tác động một lần; thêm hàng chưa tạo chỗ giữ tồn hoặc cam kết mã.
6. Sau khi đơn được chấp nhận và thu tiền, chính sách trả một phần trong ca chính giữ phân bổ gốc của hàng còn lại, không thu hồi M120; phí giao không hoàn khi chỉ trả một chiếc.

Trước lần thêm mới, tiền hàng là 300.000 + 360.000 = 660.000đ. Chưa đạt ngưỡng M120, nên dù khách đã nhập mã, mức giảm thực áp dụng vẫn là 0đ và phải nói rõ chưa đủ điều kiện. Tổng dự kiến là 690.000đ.

### 6.2. Hai chiếc thêm mới tạo một dòng ba chiếc

Khách gửi ý định A-02: thêm hai chiếc `BINH-500-DEN` theo đúng cấu hình L1. Sau kiểm tra giỏ và ý định, hệ thống thấy khóa gộp tương đương, nên dựng ứng viên L1 số lượng 1 + 2 = 3.

Không lấy thành tiền cũ 300.000đ cộng với hai chiếc 600.000đ rồi dừng ở 900.000đ. Phải tính lại bậc của cả tập: ba chiếc cùng thuộc giá 280.000đ, thành tiền L1 là 840.000đ.

| Khoản | Trước A-02 | Sau chấp nhận A-02 |
| --- | --- | --- |
| Số lượng L1 | 1 | 3 |
| Giá bậc L1 | 300.000đ | 280.000đ |
| Tiền hàng L1 | 300.000đ | 840.000đ |
| Tiền hàng L2 | 360.000đ | 360.000đ |
| Tổng tiền hàng xét M120 | 660.000đ | 1.200.000đ |
| M120 được áp | 0đ | 120.000đ |
| Tiền hàng sau mã | 660.000đ | 1.080.000đ |
| Phí giao | 30.000đ | 30.000đ |
| Tổng dự kiến phải trả | 690.000đ | 1.110.000đ |

Tổng tăng 420.000đ, không phải 600.000đ: thêm hai chiếc làm giá của chiếc cũ giảm 20.000đ, hai chiếc mới chịu bậc 280.000đ và cả giỏ vừa đủ điều kiện giảm 120.000đ. Đây là lý do phản hồi cần cho biết giá đã được tính lại, không chỉ hiện “Đã thêm 2”.

### 6.3. Phân bổ gốc phải theo được đến trả một chiếc

Tỷ trọng L1:L2 là 840.000:360.000 = 70%:30%. M120 được phân 84.000đ cho L1 và 36.000đ cho L2. Ba chiếc L1 giống nhau và chia hết khoản giảm nên mỗi chiếc nhận 28.000đ.

| Đơn vị sau chốt | Tiền sau bậc | Phần M120 | Tiền hàng thực trả |
| --- | --- | --- | --- |
| L1-U1 | 280.000đ | 28.000đ | 252.000đ |
| L1-U2 | 280.000đ | 28.000đ | 252.000đ |
| L1-U3 | 280.000đ | 28.000đ | 252.000đ |
| L2-U1 | 360.000đ | 36.000đ | 324.000đ |
| Tổng | 1.200.000đ | 120.000đ | 1.080.000đ |

Nếu đơn được chấp nhận, thu đủ 1.110.000đ và giao đủ, sau đó khách trả hợp lệ L1-U2 theo chính sách mẫu, tiền hoàn là 252.000đ, không phải 280.000đ hoặc 300.000đ. Tiền thu ròng sau khoản hoàn thành công là 858.000đ, bằng hai chiếc L1 còn giữ 504.000đ + L2 324.000đ + phí giao 30.000đ.

Việc L1 còn hai chiếc sau trả không có nghĩa quay về giỏ để áp lại giá 300.000đ cho hàng còn giữ. Đây đã là xử lý đơn theo cam kết lịch sử. Nếu cửa hàng có chính sách thu hồi bậc hoặc mã khi trả một phần, phải mô tả thành nhánh riêng, có căn cứ đã thông báo và công thức riêng; không tự thay giả định của ca chính.

### 6.4. Một chữ khắc khác tạo dòng riêng, không phá quyền cộng bậc một cách ngầm định

Nhánh này độc lập, bắt đầu từ giỏ trước A-02. Khách thêm hai bình đen có khắc “AN”, phí tùy biến 30.000đ/chiếc. Đó không phải cấu hình L1, nên tạo L3. Cần chính sách nói rõ bậc mua nhiều tính riêng từng cấu hình hay chung SKU; không thể suy ra từ việc có hai dòng.

Trong nhánh này, quy định đã chọn là bậc 280.000đ chỉ tính cho cùng cấu hình tiêu chuẩn không khắc. L1 vẫn một chiếc giá 300.000đ. L3 có hai chiếc, mỗi chiếc 300.000 + 30.000 = 330.000đ. Không tự gộp thành L1 số lượng ba rồi làm mất chữ khắc hoặc miễn phí tùy biến. Các kết quả mã của nhánh này phải tính riêng theo tập hàng và phí tùy biến được chương trình cho phép, không cộng vào bảng ca chính.

### 6.5. Sản phẩm bàn giao: hợp đồng gộp và sổ C-17 đến hoàn một chiếc

Phần này hoàn thiện **chính ca không khắc ở mục 6.1–6.3**, không cộng số lượng hoặc phí khắc của nhánh 6.4. Bổ sung dữ kiện vận hành để có thể nghiệm thu trọn luồng: C-17 trước A-02 là phiên bản 18; trần mua là năm bình đen theo khách/SKU; tại lúc chấp nhận đơn có đủ ba bình đen và một bình bạc để giữ. Chính sách không giữ tồn khi thêm giỏ. Đơn chờ thu được giữ trong 15 phút; sau khi thu đủ trong hạn, hàng tiếp tục được cam kết để xuất, không bị đồng hồ chờ thu tự giải phóng. Mã M120 còn hiệu lực và đủ quyền tại mốc chấp nhận. Chỉ nhận trả một L1-U2 chưa từng trả; hàng nhận lại vào khu kiểm tra, chưa tự tăng khả dụng bán.

**Hợp đồng gộp GD-C17, bản 1** có thể bàn giao như một bảng quyết định, không phụ thuộc tên API:

| Quyết định | Đầu vào phải đối chiếu | Đầu ra chấp nhận hoặc từ chối |
| --- | --- | --- |
| GD-C17.1 — phạm vi | Chủ giỏ, C-17, trạng thái và phiên bản mục tiêu | Chỉ sửa giỏ được phép; một thao tác cũ không tự chuyển sang giỏ khác |
| GD-C17.2 — ý định | A-02, loại thêm, lượng 2, toàn bộ cấu hình | Cùng ý định/cùng nội dung trả kết quả cũ; khác nội dung là xung đột; không cộng lại |
| GD-C17.3 — tương đương | S1; BINH-500-DEN; chiếc lẻ; không khắc/dịch vụ; hàng mua; cùng điều kiện giao | Gộp vào L1; giữ L2 và mọi thuộc tính không tương đương ngoài phép gộp |
| GD-C17.4 — lượng | L1 hiện tại 1, thêm 2; tổng phạm vi hạn mức sau thay đổi là 3 | Chấp nhận đủ 2, L1 thành 3; nếu vượt trần thì không đổi giỏ và nêu đề xuất |
| GD-C17.5 — tính tiền | Ba bình tiêu chuẩn, L2, bậc giá và M120 đúng phiên bản | L1 840.000đ; L2 360.000đ; giảm 84.000/36.000đ; phí 30.000đ; tổng 1.110.000đ |
| GD-C17.6 — chuyển cam kết | Bản giỏ 19/báo giá Q19 đã đồng ý, ý định tạo đơn I-17, đủ hàng và quyền | Một O-17, giữ đúng 3+1; chốt mỗi L1-U là 252.000đ, L2-U1 là 324.000đ |
| GD-C17.7 — sau bán | R-17 chỉ nhận L1-U2, chính sách bảo lưu phân bổ, khoản thu thật | Một nghĩa vụ hoàn 252.000đ; không định giá lại hai bình còn giữ hoặc hoàn giá niêm yết |

Kết quả trả cho khách sau A-02 phải đồng thời nêu L1 được gộp, lượng hiện tại 3, giá bậc 280.000đ, tổng dự kiến 1.110.000đ và **chưa giữ hàng**. Kết quả gửi lại có thể kèm bản giỏ hiện tại nhưng phải giữ nguyên ý nghĩa: A-02 chỉ từng thêm hai chiếc. Không mô tả một sự thay đổi của người khác xảy ra sau đó như tác động mới của A-02.

| Mốc | Giỏ, dòng và ý định | Hàng và cam kết | Sổ tiền của ca chính |
| --- | --- | --- | --- |
| CS00 — trước thêm | C-17 v18, L1 × 1, L2 × 1 | Chưa giữ hàng; chưa dùng M120 | Tiền hàng 660.000đ, giảm 0đ, phí 30.000đ, dự kiến 690.000đ; thực thu 0đ |
| CS01 — áp A-02 | C-17 v19, vẫn L1/L2; L1 × 3; Q19 cho đúng bản này | Chưa giữ; thêm giỏ không làm giảm khả dụng | Tiền hàng 1.200.000đ, M120 120.000đ, dự kiến thu 1.110.000đ; thực thu 0đ |
| CS02 — gửi lại A-02 | Trả kết quả CS01, không phát sinh v20 chỉ vì tác động lặp | Không thêm hàng hoặc suất mã | Dự kiến vẫn 1.110.000đ nếu không có thay đổi mới; không có khoản thu |
| CS03 — khách đồng ý Q19, gửi I-17 | Một O-17 và bản chốt của L1-U1/U2/U3, L2-U1; giỏ đã chuyển sang đơn | Giữ ba bình đen và một bình bạc; một quyền M120 theo chính sách | Nghĩa vụ thu 1.110.000đ; tiền mỗi đơn vị 252.000/252.000/252.000/324.000đ và phí 30.000đ |
| CS04 — thu đủ trong hạn và giao đủ | Không gộp lại dòng đơn theo danh mục mới | Khi xuất, chuyển lượng đã giữ thành lượng xuất một lần; sau giao không còn giữ cho bốn món đó | Thực thu 1.110.000đ, hoàn thành công 0đ |
| CS05 — R-17 nhận L1-U2 | Một đơn vị trả được ghi nhận, hai L1 còn giữ nguyên phân bổ | Nhận bình vào khu kiểm tra một lần; không tự tăng hàng bán được | Duyệt hoàn 252.000đ; khi đang chờ, khoản này chiếm hạn mức hoàn nhưng chưa là hoàn thành công |
| CS06 — hoàn HT-17 thành công, kết quả đến lại | R-17/HT-17 chỉ chuyển sang thành công một lần | Không nhận lại thêm một bình vì thông báo lặp | Hoàn thành công 252.000đ, ròng 858.000đ = 504.000đ + 324.000đ + 30.000đ |

**Bốn lý do thiết kế:**

1. **Tách khóa gộp khỏi khóa ý định:** phép so cấu hình chỉ trả lời gộp vào đâu, không chứng minh cần cộng thêm lần nữa. Vì vậy A-02 gửi lại phải được nhận diện trước khi dựng ứng viên lượng mới.
2. **Tính lại trên lượng tổng, không cộng tiền cũ:** mốc đủ ba làm đổi giá cả chiếc đã có; đồng thời giỏ đạt ngưỡng M120. Chỉ cộng tiền hai chiếc mới sẽ bỏ mất hai tác động có thể giải thích bằng bảng trước/sau.
3. **Giữ sổ đơn vị bên dưới một dòng:** khách nhìn một L1 × 3 nhưng trả đúng U2. Phân bổ đã chốt giúp hoàn 252.000đ và kiểm soát số đã/đang hoàn mà không phá sự gọn của giỏ.
4. **Để giới hạn, giữ hàng và gộp có phạm vi riêng:** dòng có khắc phải tách, nhưng vẫn có thể tranh cùng nguồn bình; lưu giỏ chưa giữ hàng. Không lấy dòng hiển thị làm sổ tồn hoặc bằng chứng quyền mua.

**Bộ nghiệm thu Given–When–Then cho sản phẩm mẫu:**

| Mã | Given — tiền điều kiện | When — hành động hoặc sự kiện | Then — kết quả kiểm chứng |
| --- | --- | --- | --- |
| CS-G1 | C-17 v18, cấu hình A-02 tương đương L1, A-02 chưa xử lý | Chấp nhận thêm 2 | Một L1 × 3 trên v19; giữ L2; Q19 tổng 1.110.000đ; thực thu/giữ hàng đều 0 |
| CS-G2 | A-02 đã được áp như CS01, phản hồi bị mất | Gửi lại đúng A-02 cùng nội dung | Không thành L1 × 5, không thêm phiên bản thay đổi nghiệp vụ, không giữ hàng hoặc dùng mã thêm |
| CS-G3 | A-02 đã thêm 2 thành công | Gửi cùng A-02 nhưng lượng 3 | Trả xung đột nội dung; không áp thêm 1 hoặc 3; yêu cầu ý định mới nếu khách thật sự muốn đổi |
| CS-G4 | Nhánh độc lập từ v18; hai bình mới khắc AN, không tương đương L1 | Thêm với ý định mới | Tạo L3 × 2 theo nhánh 6.4; L1 vẫn × 1; không xóa khắc hoặc cho cả ba hưởng bậc tiêu chuẩn |
| CS-G5 | Khách đồng ý Q19, đủ hàng và quyền, I-17 chưa có kết quả | Chấp nhận I-17 rồi nhận lại cùng yêu cầu | Một O-17, giữ đúng ba bình đen/một bình bạc một lần; bảo toàn bốn giá trị đơn vị |
| CS-G6 | O-17 đã thu/giao đủ; R-17 chưa nhận L1-U2; điều kiện trả hợp lệ | Chấp nhận R-17 rồi gửi lại khi HT-17 chờ | Một nghĩa vụ 252.000đ; không cấp thêm lần hoàn; phần đang chờ vẫn được tính vào giới hạn |
| CS-G7 | HT-17 đang chờ cho đúng R-17 | Nhận hai thông báo thành công cùng giao dịch | Hoàn thành công lũy kế 252.000đ, ròng 858.000đ; không định giá lại L1 hoặc ghi nhận nhận hàng hai lần |
| CS-G8 | Nhánh thay CS04: O-17 chưa thu, hết giữ hợp lệ; bình đen đã cam kết cho khách khác | Thực nhận muộn 1.110.000đ, không có phương án thay thế được đồng ý | Không phục hồi giỏ/dòng hay giữ âm; ghi khoản thu thật và một nghĩa vụ hoàn 1.110.000đ; kết quả lặp không tạo thu/hoàn mới |

CS-G4 và CS-G8 là **nhánh độc lập**, không cộng vào CS00–CS06. Trong CS-G8, sau khi nghĩa vụ hoàn toàn bộ được xác nhận thành công, tiền ròng của giao dịch không thực hiện là 0đ; đó không phải khoản 252.000đ của ca trả một chiếc. Nếu chỉ nhận thông báo lặp của khoản đã thu ở CS04, không được ghi thêm 1.110.000đ thu hoặc phát sinh hoàn toàn bộ theo CS-G8.

## 7. Những trường hợp nhìn giống nhau nhưng phải tách, và nhìn khác nhau nhưng có thể gộp

### 7.1. Cùng SKU nhưng vai trò quà khác hàng mua

Giỏ đã có một túi đựng mua giá 50.000đ, rồi đạt quyền tặng một túi cùng SKU. Không biến thành “túi × 2, đơn giá 25.000đ”. Một chiếc có nghĩa vụ thanh toán, chiếc kia có nguồn quyền tặng và điều kiện xử lý riêng.

Khi giỏ giảm dưới ngưỡng, chỉ quyền quà dự kiến bị xét lại theo chính sách. Không được xóa cả túi đã mua hoặc giữ quà bằng cách trộn giá. Khi trả túi được tặng, không phát sinh khoản hoàn 25.000đ do phép bình quân giả.

### 7.2. Cùng món nhưng một đơn vị thuộc combo

Một bình mua lẻ và một bình là thành phần combo không mặc nhiên cùng dòng. Thành phần combo mang liên kết về bộ, định mức, cách phân bổ giá và tác động khi hủy bộ. Màn hình có thể nhóm “Tổng cộng có hai bình đen”, nhưng phải giữ nguồn hàng lẻ và thành phần bộ.

Không gộp toàn bộ thành phần của hai combo chỉ theo SKU nếu hai cấu hình bộ hoặc hai quyền quà khác nhau. Cần phân biệt số lượng vật lý để kho biết lấy bao nhiêu với cấu trúc thương mại để biết khách được hưởng và trả bao nhiêu.

### 7.3. Cùng giá không đồng nghĩa cùng hợp đồng

Đợt đặt trước và hàng giao ngay đều có giá 300.000đ vẫn có thể cần tách vì thời gian cam kết khác nhau. Hai báo giá riêng cùng tình cờ 300.000đ cũng không tự trở thành một nguồn cam kết.

Ngược lại, nếu lần thêm đầu giá dự kiến 300.000đ, lần sau do chương trình động giá là 290.000đ nhưng chưa có bảo lưu riêng, chính sách có thể gộp và tính lại toàn dòng theo giá hiện hành, đồng thời giải thích thay đổi trước khi khách chốt. Không lấy giá cũ làm rào gộp chỉ để giữ hai dòng trùng mà người dùng không hiểu.

### 7.4. Hai dòng tương đương sau chỉnh sửa

Giỏ có L1 bình đen không khắc × 1 và L3 bình đen khắc “AN” × 2. Khách bỏ yêu cầu khắc của L3. Nếu L3 trở thành cùng điều kiện với L1, có thể gộp thành một dòng ba chiếc và tính lại bậc như mục 6.

Kết quả phải thể hiện phí khắc đã bỏ, lượng mới, dòng còn lại và báo giá mới. Một phản hồi sửa nội dung khắc cũ đến sau không được làm L1 ba chiếc tự mang chữ “AN”. Thao tác cần được kiểm tra với trạng thái mà khách thực sự đang sửa.

### 7.5. Các thay đổi không được tự gộp sau chốt

Sau khi đơn được chấp nhận, hai dòng ban đầu không nên bị hợp nhất chỉ vì danh mục hiện tại sửa cùng mã hoặc cùng tên. Đơn lưu lịch sử lựa chọn và phân bổ. Việc giao chung một kiện chỉ là thực hiện vật lý; không xóa hai nguồn quyền hoặc hai mức cam kết gốc.

## 8. Xử lý yêu cầu lặp, đồng thời và thao tác đang trỏ vào dòng cũ

### 8.1. Lần bấm chủ động và lần gửi lại phải có kết quả khác nhau

Giỏ mẫu sau A-02 có L1 × 3. Mạng mất phản hồi, thiết bị gửi lại đúng A-02 thêm hai chiếc. Hệ thống phải nhận ra thao tác đã được áp dụng và không biến L1 thành năm chiếc. Phản hồi nói rõ thao tác A-02 đã được xử lý, đồng thời có thể kèm trạng thái hiện tại của giỏ để màn hình đồng bộ.

Nếu sau đó khách bấm thêm một chiếc mới bằng ý định A-03, đó là ứng viên × 4, phải kiểm tra hạn mức và tính lại theo trạng thái hiện tại. Không chặn vì “nội dung gần giống A-02”.

Nếu A-02 được gửi lại nhưng số lượng thành ba, không được âm thầm lấy giá trị mới hoặc cộng chênh một chiếc. Yêu cầu ấy mâu thuẫn với ý định đã định danh; cần trả kết quả xung đột và để khách tạo một thao tác mới rõ ràng.

### 8.2. Hai ý định cộng lượng độc lập

Nhánh độc lập bắt đầu từ L1 × 3, giới hạn mẫu là năm chiếc. Hai tab đều đang xem cùng phiên bản giỏ. Tab A chủ động thêm một chiếc bằng A-04, tab B chủ động thêm một chiếc bằng A-05.

Nếu cả hai được chấp nhận trên trạng thái tuần tự hợp lệ, kết quả cuối là năm chiếc, không phải bốn và không phải sáu. Mỗi lần cần kiểm tra ứng viên dựa trên lượng thực tế mới nhất. Lượt đến sau không dùng ảnh chụp “× 3” cũ rồi ghi đè kết quả lượt trước.

Nếu giỏ đã có bốn và mỗi tab thêm một chiếc, chỉ một lượt được chấp nhận khi giới hạn là năm. Lượt còn lại nhận kết quả vượt giới hạn, giỏ vẫn năm. Không chấp nhận cả hai rồi âm thầm bỏ bớt một ý định đã báo thành công.

### 8.3. Thêm và đặt lại số lượng không tự có tính cộng dồn

Từ × 3, tab A “thêm 1”, tab B “đặt số lượng thành 2” dựa trên bản cũ. Hai ý định không tương đương với “thêm 1” và “thêm 1”. Cần quy định cách phát hiện thao tác dựa trên trạng thái cũ, trả lại bản giỏ mới hoặc yêu cầu khách xác nhận khi kết quả thay đổi ý nghĩa.

Không tuyên bố một công thức cộng lượng giải quyết được mọi tranh chấp. Một lựa chọn hợp lý là từ chối thao tác đặt lại số lượng dựa trên bản đã cũ, cho khách xem lượng hiện tại rồi thực hiện lại nếu họ vẫn muốn hai chiếc. Đây là xử lý xung đột có thể giải thích, không phải lỗi khiến khách phải đoán lượng thật.

### 8.4. Gộp rồi nhận yêu cầu xóa hoặc sửa dòng cũ

Sau khi L3 hợp nhất vào L1, yêu cầu xóa L3 từ một tab cũ cần được đối chiếu với sự kiện hợp nhất và phạm vi khách muốn xóa. Không được mặc định “L3 giờ là L1” rồi xóa cả ba chiếc nếu khách chỉ định bỏ hai chiếc của cấu hình cũ.

Sản phẩm có thể chọn yêu cầu làm mới giỏ khi định danh dòng không còn hợp lệ. Nếu hỗ trợ ánh xạ lịch sử, vẫn phải kiểm tra nội dung và lượng tác động. Mục tiêu là không chuyển một thao tác đúng ở quá khứ thành thao tác quá rộng ở hiện tại.

### 8.5. Tính lại bất đồng bộ không được đưa giá hoặc lượng quay về bản cũ

Thao tác gộp có thể cần tính giá, quyền mã và phí. Kết quả của phiên bản giỏ cũ đến muộn không được ghi đè giỏ mới. Ví dụ báo giá cho hai bình đến sau báo giá ba bình không được làm màn hình quay lại bậc 300.000đ hoặc nhận nhầm khách đã đồng ý tổng cũ.

Giỏ và báo giá cần liên kết được với phiên bản đầu vào. Nếu việc tính lại chưa xong, phải biểu thị đang tính hoặc tổng chưa sẵn sàng; không cho chốt một tổng tiền đã biết là cũ như thể đã được xác nhận.

## 9. Gộp dòng không thay việc giữ tồn và chốt đơn

### 9.1. Thêm thành công nghĩa là gì?

Trong chính sách mẫu, thêm thành công chỉ có nghĩa giỏ đã lưu nhu cầu hợp lệ tại thời điểm kiểm tra. Hàng vẫn có thể được khách khác mua trước khi chốt. Nhãn “Còn 1” hoặc dòng × 1 không phải bằng chứng của một chỗ giữ.

Nếu cửa hàng giữ tồn ngay khi thêm, đó là một chính sách khác và phải bổ sung mốc bắt đầu, thời hạn, cách tăng hoặc giảm lượng giữ, chống giữ lặp và giải phóng khi hết hạn. Không trộn hai mô hình trong cùng một ca mà không nói rõ.

### 9.2. Nhiều dòng cùng dùng một đơn vị tồn cuối

Nhánh độc lập: tồn có thể phục vụ của bình đen là một chiếc; một dòng không khắc và một dòng khắc “AN” đều muốn một chiếc. Khóa gộp khác nhau nên hai dòng vẫn tách, nhưng tổng nhu cầu vật lý là hai chiếc.

Tại mốc chấp nhận, chỉ được cam kết lượng có thể phục vụ. Nếu phải chọn dòng nào được nhận hàng, cần quy tắc và sự đồng ý của khách khi nhận một phần. Không dùng việc “không gộp được” để cho mỗi dòng giữ riêng một chiếc cuối cùng.

Giữa hai khách khác nhau, việc giữ đơn vị cuối cũng chỉ có một bên thắng theo kết quả phân xử thực tế. Bên không có hàng phải nhận kết quả rõ ràng; không thu tiền theo một bản giỏ không thể thực hiện mà không có phương án đã được chấp thuận.

### 9.3. Chuyển sang đơn phải giữ được kết quả gộp và lịch sử tiền

Ở ca chính mục 6, khi chấp nhận đơn cần lưu số lượng ba, cấu hình không khắc, căn cứ bậc giá, mã M120 và phân bổ từng đơn vị. Chuyển thành đơn không được chỉ giữ tổng 840.000đ của L1 rồi quên phần mã 84.000đ.

Yêu cầu tạo đơn gửi lại cùng ý định không tạo thêm đơn hoặc giữ thêm ba chiếc. Nếu khách đổi lượng trước chốt, phải tính lại trên bản giỏ mới và xin sự đồng ý tương ứng khi cam kết tiền hoặc quyền thay đổi.

### 9.4. Thanh toán đến muộn không phục hồi dòng cũ

Nhánh độc lập: giỏ đã tạo một đơn chờ thu, giữ hàng có thời hạn. Hết hạn hợp lệ, chỗ giữ được giải phóng; đơn vị cuối được cam kết cho người khác. Một khoản thanh toán đến sau không được tự mở lại giỏ cũ, gộp vào dòng mới và giữ thêm hàng âm.

Cần xác minh khoản thực nhận, đối chiếu đúng đơn và áp chính sách xử lý đã chọn. Nếu không thể thực hiện và không có phương án thay thế được khách đồng ý, có thể phát sinh một nghĩa vụ hoàn cho khoản đã thu thực sự. Một thông báo lặp của cùng khoản tiền không phải một khoản thu mới và không tạo thêm lần hoàn.

## 10. Dữ liệu và luồng quyết định để bàn giao yêu cầu

### 10.1. Những dữ kiện cần lưu hoặc truy xuất được

| Nhóm dữ kiện | Nội dung cần biết | Kết quả giải thích được |
| --- | --- | --- |
| Phạm vi thao tác | Chủ giỏ, giỏ đích, trạng thái chỉnh sửa, phiên bản | Vì sao thao tác được áp hoặc bị yêu cầu làm mới |
| Ý định | Định danh ý định, loại thêm/đặt lượng, nội dung được chấp nhận | Đâu là lần bấm mới, đâu là gửi lại |
| Nhận diện dòng | Người bán, SKU/biến thể, đơn vị, cấu hình, vai trò, nguồn cam kết | Vì sao gộp L1 hay tạo L3 |
| Quy tắc so sánh | Những thuộc tính chuẩn hóa và những thuộc tính giữ nguyên | Vì sao hai đầu vào được coi tương đương |
| Lượng | Lượng cũ, lượng yêu cầu, lượng được chấp nhận, lượng mới | Có cộng thừa, mất cập nhật hoặc nhận thiếu ngầm hay không |
| Kiểm tra giới hạn | Phạm vi cộng dồn và lượng đã tính ở những dòng liên quan | Vì sao tách cấu hình không lách hạn mức |
| Kết quả tính tiền | Bản giá/chính sách, tập hàng, bậc, phân bổ ưu đãi, phiên bản báo giá | Vì sao tổng tăng không bằng giá hai món niêm yết |
| Lịch sử dòng | Tạo, đổi cấu hình, hợp nhất, xóa; định danh còn hiệu lực | Vì sao một thao tác từ tab cũ không còn áp trực tiếp |
| Cam kết hàng và quyền | Chưa giữ/đã giữ, lượng, hạn, trạng thái dùng quyền | Phân biệt lưu giỏ với chấp nhận đơn |
| Liên kết sang đơn | Dòng/đơn vị gốc, giá và phân bổ lịch sử, lượng giao/trả | Hoàn đúng chiếc được trả mà không định giá lại giỏ |

Không cần lưu tràn lan mọi thông tin cá nhân để quyết định gộp. Phải ưu tiên các định danh nghiệp vụ tối thiểu và phạm vi được phép sử dụng. “Cùng tên khách” hoặc “cùng địa chỉ giống nhau” không đủ để gộp hai giỏ thuộc hai chủ thể khác nhau.

### 10.2. Luồng quyết định mẫu

```mermaid
flowchart TD
    A["Nhận ý định thêm với giỏ đích và cấu hình"] --> B{"Đúng chủ và được phép truy cập giỏ hoặc kết quả?"}
    B -->|"Không"| X["Từ chối hoặc yêu cầu chọn giỏ hợp lệ"]
    B -->|"Có"| C{"Ý định đã được xử lý?"}
    C -->|"Cùng nội dung"| R["Trả kết quả đã xử lý, không cộng lượng"]
    C -->|"Khác nội dung"| Y["Báo xung đột ý định"]
    C -->|"Ý định mới"| S{"Giỏ còn cho phép sửa?"}
    S -->|"Không"| X
    S -->|"Có"| D["Chuẩn hóa thuộc tính theo hợp đồng"]
    D --> E{"Có dòng cùng điều kiện gộp?"}
    E -->|"Có"| F["Dựng lượng cộng vào dòng tương đương"]
    E -->|"Không"| G["Dựng dòng mới giữ nguyên lựa chọn"]
    F --> H["Kiểm tra lượng và giới hạn đúng phạm vi"]
    G --> H
    H --> I{"Ứng viên hợp lệ trên trạng thái mới nhất?"}
    I -->|"Không"| Z["Không đổi giỏ, nêu lý do và phương án"]
    I -->|"Có"| J["Chấp nhận ý định đúng một lần"]
    J --> K["Tính lại giá và quyền trên bản giỏ mới"]
    K --> L["Trả dòng, lượng và báo giá đúng phiên bản"]
```

Tra cứu kết quả của ý định đã xử lý vẫn cần đúng quyền truy cập; giỏ đã chốt hoặc hết hiệu lực không cho áp thêm lần nữa, nhưng không được biến một kết quả đã có thành lần thêm mới. Sơ đồ này không coi nhận diện một dòng tương đương là bước giữ tồn. Nếu nghiệp vụ có giữ ngay lúc thêm, phải đưa việc giữ đủ cùng điều kiện thất bại và hoàn tác vào mốc chấp nhận, không thêm một nhãn “đã giữ” ở cuối cho có.

### 10.3. Mô tả kết quả thay vì chỉ mô tả thao tác màn hình

Một phản hồi đủ dùng có thể diễn đạt: “Đã thêm 2 chiếc vào dòng bình đen, hiện có 3 chiếc; giá mua từ 3 chiếc là 280.000đ/chiếc; mã M120 đang đủ điều kiện; tổng dự kiến 1.110.000đ; hàng chưa được giữ.”

Một phản hồi không đủ là “Thành công” trong khi trình duyệt giữ lượng cũ, tổng mới chưa tính và khách không biết hai lần thêm có thành hai dòng hay không. Trường hợp dòng khác cấu hình cũng cần thể hiện rõ để người dùng không tưởng website đã thêm trùng ngoài ý muốn.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả nhìn thấy được

Các ca dưới đây độc lập, trừ khi chỉ rõ tiếp nối. Dùng đúng quy định của ca chính hoặc giả định riêng ghi tại từng ca; không cộng tồn, tiền hay lượt giữa các ca.

| Mã | Bối cảnh và hành động | Kết quả cần quan sát |
| --- | --- | --- |
| GD01 | Giỏ có L1 bình đen không khắc × 1; ý định mới thêm 2 đúng cấu hình | Còn một dòng L1 × 3; ý định chỉ tăng lượng hai chiếc |
| GD02 | GD01 nhưng hai trường tùy chọn không có thứ tự được gửi đảo thứ tự | Cùng kết quả GD01 sau chuẩn hóa theo quy tắc đã chốt |
| GD03 | Thêm cùng SKU nhưng màu hoặc dung tích thực sự khác | Hai dòng khác biến thể; không cộng vào L1 |
| GD04 | Cùng SKU đen, một lần không khắc, một lần khắc “AN” | Tách dòng; nội dung khắc và phí đúng phạm vi |
| GD05 | Hai nội dung khắc “An” và “AN”, chính sách giữ nguyên hoa/thường | Không tự gộp hoặc tự đổi nội dung sản xuất |
| GD06 | Cùng SKU, khác người bán | Hai dòng hoặc hai nhóm người bán có dòng riêng; tiền và nghĩa vụ không trộn |
| GD07 | Một túi mua 50.000đ và một túi cùng SKU là quà giá 0đ | Giữ vai trò và nguồn quyền riêng; không bình quân thành hai túi 25.000đ |
| GD08 | Một bình lẻ và một bình là thành phần bộ | Không xóa liên kết bộ khi tính tổng lượng vật lý |
| GD09 | Một hộp sáu chiếc và sáu chiếc lẻ, chưa có quy tắc tương đương hợp đồng | Không tự gộp chỉ bằng phép quy đổi số lượng |
| GD10 | Hai lần thêm tiêu chuẩn ở mục 6 đạt ba chiếc | Tính lại cả ba theo bậc 280.000đ; L1 840.000đ, không giữ tiền cũ 900.000đ |
| GD11 | Sau GD10, L2 360.000đ, M120 và phí theo ca chính | Mã 120.000đ, phân 84.000/36.000đ; tổng 1.110.000đ |
| GD12 | Gửi lại A-02 cùng nội dung sau GD01 | Không thành × 5; không sinh thêm dòng, giữ hàng hoặc quyền mã |
| GD13 | Sau GD01 khách chủ động tạo ý định mới thêm 1 | Có thể thành × 4 sau kiểm tra lại; không nhầm thành gửi lại A-02 |
| GD14 | Gửi cùng A-02 nhưng đổi lượng từ 2 thành 3 | Báo xung đột; không áp nội dung mới như một lần thêm mới |
| GD15 | Lượng hiện tại 3; hai ý định độc lập cùng thêm 1, trần 5 | Nếu cả hai được chấp nhận, lượng cuối 5; không mất cập nhật |
| GD16 | Lượng hiện tại 4; hai ý định độc lập cùng thêm 1, trần 5 | Chỉ một ý định được chấp nhận; còn lại bị từ chối rõ ràng, lượng cuối 5 |
| GD17 | Ba bình thường và hai bình khắc; giới hạn năm theo SKU/khách | Ý định thêm chiếc thứ sáu bị chặn dù dự kiến tạo dòng khác cấu hình |
| GD18 | Một dòng thường và một dòng khắc cùng đòi một chiếc tồn cuối | Chấp nhận/giữ theo tổng nhu cầu vật lý; không cấp hai chỗ từ một chiếc |
| GD19 | Từ × 3, một tab thêm 1, tab cũ đặt lượng thành 2 | Áp quy tắc xung đột đã chọn; không báo hai thành công với lượng bị ghi đè không giải thích |
| GD20 | L3 đổi thành cùng cấu hình L1 rồi hợp nhất; tab cũ gửi xóa L3 | Không tự xóa toàn bộ L1; làm mới hoặc xử lý theo phạm vi lịch sử rõ ràng |
| GD21 | Kết quả tính giá cho bản hai chiếc đến sau bản ba chiếc | Không ghi đè báo giá mới hoặc lượng mới; chỉ chốt theo bản hợp lệ |
| GD22 | Giỏ không giữ tồn, khách khác mua hết hàng sau lần thêm | Không coi dòng giỏ là cam kết tồn; mốc chấp nhận trả đúng kết quả thiếu hàng |
| GD23 | Ca chính đã thu/giao đủ; nhận trả hợp lệ một chiếc L1 | Hoàn 252.000đ; sau hoàn thành công tiền ròng 858.000đ; không áp lại bậc giá giỏ |
| GD24 | Đơn hết hạn giữ, hàng đã cấp cho người khác, nhận khoản thu muộn | Không hồi sinh/gộp dòng giỏ để cấp hàng âm; xử lý khoản thực nhận một lần theo chính sách |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa trong yêu cầu |
| --- | --- | --- |
| Chỉ so SKU rồi cộng lượng | Mất tùy biến, người bán hoặc hình thức nhận khác nhau | Xây khóa gộp từ cam kết mua và nhu cầu thực hiện |
| So tất cả dữ liệu kể cả thời điểm thêm | Mỗi lần bấm thành một dòng dù không có khác biệt thương mại | Tách thuộc tính nhận diện khỏi dữ liệu theo dõi |
| Dùng giá vừa hiển thị làm khóa cố định | Không đạt bậc đúng hoặc để hai giá dự kiến gây hiểu nhầm | Phân biệt nguồn cam kết giá với kết quả tính toán động |
| Gộp chỉ vì hai tổng tiền bằng nhau | Trộn hai nghĩa vụ khác nhau, khó xử lý trả | So lựa chọn và nguồn quyền, không dùng tổng tiền làm bằng chứng |
| Cộng tiền cũ thay vì tính lại lượng mới | Bậc giá, ngưỡng mã, quà và phí có thể sai | Dựng ứng viên lượng rồi tính toàn bộ phần phụ thuộc |
| Bình quân hàng mua và quà | Hoàn tiền cho quà hoặc xóa nhầm hàng mua | Giữ vai trò thương mại và định danh nguồn quyền |
| Gộp thành phần bộ với hàng lẻ | Mất căn cứ phân bổ và điều kiện hủy bộ | Giữ cấu trúc bộ dù kho tính tổng nhu cầu SKU |
| Kiểm tra hạn mức riêng từng dòng | Khách lách trần bằng cách đổi tên khắc hoặc tách cấu hình | Cộng lượng đúng phạm vi hạn mức độc lập khóa gộp |
| Tưởng không gộp thì không tranh cùng tồn | Hai dòng cùng chiếm một chiếc cuối | Tổng hợp nhu cầu vật lý theo nguồn cung thực sự |
| Chống lặp bằng cách chặn nội dung giống nhau | Chặn lần bấm mới hợp lệ nhưng vẫn không nhận diện được gửi lại | Dùng ý định được định danh, kiểm tra nội dung nhất quán |
| Đọc lượng cũ rồi ghi lượng mới không xét đồng thời | Mất một lần thêm hoặc vượt trần | Chấp nhận mỗi ý định trên trạng thái mới nhất và kiểm tra lại giới hạn |
| Ánh xạ mã dòng đã gộp sang dòng còn lại vô điều kiện | Lệnh xóa/sửa cũ tác động quá rộng | Xác định phạm vi lịch sử hoặc yêu cầu làm mới giỏ |
| Bỏ phân bổ theo đơn vị sau khi gộp | Hoàn theo giá niêm yết hoặc nhân sai phần dư | Lưu kết quả tiền từng đơn vị khi chốt đơn và lịch sử đã hoàn |
| Coi thêm thành công là đã giữ hàng | Khách hiểu sai quyền mua, nhận tiền muộn làm bán quá tồn | Nêu rõ mức cam kết, mốc giữ và cách giải quyết hết hạn |

## Bài thực hành

### Bài 1. Xếp nhóm đúng dòng trước khi tính tiền

Giỏ mới của cùng khách và cùng người bán chưa có hàng. Website giữ nguyên hoa/thường của nội dung khắc; tất cả đều là hàng lẻ, đơn vị chiếc. Các ý định dưới đây là ý định mới độc lập, không phải gửi lại.

| Ý định | SKU | Cấu hình và vai trò | Lượng |
| --- | --- | --- | --- |
| T1 | P-500-DEN | Không khắc, hàng mua, giao nhà theo cùng cam kết | 1 |
| T2 | P-500-DEN | Không khắc, hàng mua, giao nhà theo cùng cam kết | 2 |
| T3 | P-500-DEN | Khắc “AN”, hàng mua, giao nhà | 1 |
| T4 | P-500-DEN | Khắc “An”, hàng mua, giao nhà | 1 |
| T5 | P-500-DEN | Không khắc, quà của quyền Q-1, giao nhà | 1 |
| T6 | P-500-DEN | Không khắc, hàng mua, khách chọn nhận tại cửa hàng K | 1 |

Yêu cầu:

1. Xác định số dòng và số lượng từng dòng sau sáu ý định.
2. Nêu hai thuộc tính không thể bỏ chỉ vì các món có cùng SKU.
3. Nếu nhận lại T2 cùng nội dung, kết quả thay đổi thế nào?
4. Nếu giới hạn bốn chiếc **hàng mua** theo SKU trong giỏ và chính sách nhận toàn bộ hoặc không đổi giỏ, xác định ý định đầu tiên bị từ chối khi xử lý theo thứ tự T1 đến T6. T5 không tính hạn mức hàng mua nhưng vẫn dùng tồn vật lý.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Nếu chưa xét hạn mức ở câu 4, có năm dòng: T1+T2 thành dòng hàng mua không khắc giao nhà × 3; T3 khắc “AN” × 1; T4 khắc “An” × 1; T5 quà Q-1 × 1; T6 hàng mua nhận cửa hàng K × 1. Tổng nhu cầu vật lý bảy chiếc, trong đó hàng mua sáu và quà một.
2. Có thể nêu nội dung khắc và vai trò hàng mua/quà; hình thức nhận riêng từng dòng cũng là một khác biệt bắt buộc trong bộ đề.
3. T2 gửi lại không tăng thêm hai chiếc và không tạo dòng mới. Năm dòng cùng lượng ở câu 1 giữ nguyên nếu không có thao tác khác.
4. T1 và T2 đưa lượng hàng mua lên ba; T3 đưa lên bốn. T4 là ý định đầu tiên bị từ chối, không tạo dòng “An”. T5 vẫn có thể nhận nếu đủ các điều kiện quà và tồn liên quan; nó không chiếm hạn mức hàng mua của bộ đề. T6 cũng bị từ chối vì lượng hàng mua đã là bốn. Sau chuỗi theo giả định hạn mức này, có ba dòng được chấp nhận: hàng mua thường × 3, khắc “AN” × 1 và quà × 1. Không dùng kết quả năm dòng của câu 1 để cộng vào nhánh có hạn mức.

</details>

### Bài 2. Gộp làm đổi bậc và số tiền hoàn

Độc lập với mục 6. Giỏ có một chiếc A không tùy biến, giá 200.000đ, và một chiếc B giá 300.000đ. Cả hai cùng người bán; thêm A cùng cấu hình được gộp. Khi A đạt bốn chiếc, toàn bộ A được tính 180.000đ/chiếc. Mã K102 giảm 102.000đ nếu tiền hàng sau bậc từ 1.000.000đ; áp dụng cho cả A và B, phân bổ theo tiền sau bậc. Phí giao 20.000đ không nhận giảm. Khách chủ động thêm ba A bằng một ý định mới. Sau chốt, giữ nguyên phân bổ khi trả một phần và không hoàn phí giao.

Yêu cầu:

1. Tính số dòng, lượng và tiền hàng sau lần thêm.
2. Tính phần giảm của A, của B và tiền hàng thực trả của mỗi A.
3. Tính tổng cần thu; giả sử thu và giao đủ, khách trả một A thì hoàn bao nhiêu và thu ròng còn bao nhiêu?
4. Giải thích vì sao cộng giá lần thêm hoặc tính lại giỏ với ba A sau trả đều sai trong giả định này.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Hai dòng: A × 4 và B × 1. A sau bậc 4 × 180.000 = 720.000đ; B 300.000đ; nền mã 1.020.000đ, đủ ngưỡng.
2. K102 bằng 10% nền, nên A nhận giảm 72.000đ, B 30.000đ. Mỗi A nhận 18.000đ, thực trả 162.000đ. B thực trả 270.000đ. Tổng tiền hàng thực trả là 918.000đ, khớp 4 × 162.000 + 270.000.
3. Cần thu 918.000 + 20.000 = 938.000đ. Một A trả hợp lệ được hoàn 162.000đ. Sau hoàn thành công, thu ròng 776.000đ, bằng ba A giữ lại 486.000đ + B 270.000đ + phí 20.000đ.
4. Cộng giá cũ 200.000 + 3 × 200.000 bỏ qua bậc cho toàn bộ A. Sau khi đơn đã chốt và bộ đề bảo lưu phân bổ, việc lượng giữ còn ba không cho phép áp lại A 200.000đ hoặc thu hồi K102 một cách ngầm định. Một chính sách thu hồi khác phải được đặt thành nhánh khác và thông báo trước, không sửa phép tính của bài.

</details>

### Bài 3. Thiết kế kết quả cho hai tab và một dòng bị hợp nhất

Giỏ có L1 bình không khắc × 2 và L2 bình khắc “MAI” × 1, cùng SKU vật lý. Giới hạn ba chiếc hàng mua theo SKU, không phụ thuộc khắc; thêm giỏ chưa giữ hàng. Giá không khắc 100.000đ/chiếc, phí khắc 10.000đ/chiếc, không mã, không phí giao trong bài này. Tab A đổi L2 thành không khắc; việc bỏ tùy biến được cho phép trước chốt. Hệ thống hợp nhất L2 vào L1 và trả bản giỏ mới. Tab B vẫn giữ bản cũ.

Sau đó có bốn sự kiện cần phân tích riêng, trừ câu 4 nêu rõ nối tiếp:

1. Tab A gửi lại cùng ý định bỏ khắc đã thành công.
2. Tab B gửi ý định mới thêm một bình không khắc.
3. Tab B gửi xóa L2 dựa trên bản cũ.
4. Sau khi khách làm mới và chấp nhận đúng giỏ ba bình, chỉ còn hai chiếc có thể phục vụ tại mốc tạo đơn. Khách chưa đồng ý mua thiếu. Nêu kết quả chấp nhận đơn và việc có được tự thu 200.000đ cho hai chiếc hay không.

<details>
<summary>Tự đối chiếu bài 3</summary>

Trạng thái ngay sau đổi: một dòng L1 không khắc × 3, tổng tiền hàng 300.000đ; L2 không còn là dòng chỉnh sửa độc lập. Phí khắc 10.000đ được bỏ, nhưng không phát sinh hoàn tiền vì giỏ chưa có khoản thu.

1. Gửi lại ý định bỏ khắc trả kết quả đã xử lý, không cộng thêm một chiếc và không trừ phí khắc lần nữa. L1 vẫn × 3.
2. Thêm một chiếc mới là ý định mới nhưng vượt trần ba, nên từ chối toàn bộ lượng thêm. Giỏ giữ × 3, không báo thành công rồi âm thầm cắt lượng.
3. Không tự ánh xạ xóa L2 sang xóa toàn bộ L1. Phương án an toàn theo giả định không giữ ánh xạ lượng lịch sử là trả xung đột và yêu cầu làm mới, cho khách xem ba bình cùng cấu hình. Nếu sản phẩm chọn hỗ trợ xóa đóng góp cũ, phải có căn cứ và quy tắc riêng đủ rõ, không chỉ đổi mã dòng.
4. Chưa được chấp nhận một đơn ba chiếc khi chỉ đủ hai chiếc. Cần báo thiếu một chiếc và đề xuất phương án, tính lại nếu khách chọn hai. Không tự thu 200.000đ hoặc tạo đơn hai chiếc vì khách đã đồng ý ba chiếc, dù giá đơn vị không đổi. Cũng không lấy việc thêm giỏ trước đó thành công làm bằng chứng hàng đã được giữ.

</details>

### Bài 4. Thiết kế hợp đồng gộp qua nhiều nhà bán và hoàn đang chờ

Tình huống độc lập. Giỏ D-8 đang có ba dòng hàng mua, đơn vị chiếc: N1 là cốc M không khắc của S1 × 1 giá 180.000đ; N2 là cùng cốc M của S1 khắc LAN × 1 giá 180.000đ cộng phí khắc 20.000đ; N3 là cốc M không khắc của S2 × 1 giá 180.000đ. Khách chọn cùng địa chỉ, nhưng nhà bán và nội dung khắc là thuộc tính bắt buộc của khóa gộp. Phí khắc tham gia tiền hàng và nhận mã trong bộ đề này.

Ý định mới ADD-D8 thêm hai cốc M không khắc của S1. Khi nhóm S1 không khắc đạt ba chiếc, cả ba có giá 160.000đ/chiếc; không áp bậc này cho cốc khắc hoặc S2. Mã K86 giảm 86.000đ từ nền tiền hàng sau bậc ít nhất 800.000đ; cả ba dòng đều nhận giảm theo tỷ trọng tiền hàng. Phí giao cấp đơn là 26.000đ, không nhận giảm. Trần mua năm chiếc M theo khách cho toàn giỏ, không phân biệt nhà bán hoặc khắc. Giỏ không giữ hàng; khi chấp nhận đơn, nguồn S1 phục vụ chung cốc thường/cốc khắc có bốn chiếc, nguồn S2 có một chiếc. Chấp nhận toàn bộ hoặc không chấp nhận, không tự cắt lượng.

Khách đồng ý đúng báo giá mới; đơn được thu/giao đủ. Chính sách bảo lưu phân bổ và phí khi trả một phần. Hai nhân viên sau đó tạo hai hồ sơ khác mã cùng xin hoàn cho **chính một đơn vị N1-U2**; hồ sơ thứ nhất đã được duyệt, lệnh hoàn ngân hàng đang chờ.

Yêu cầu:

1. Lập bảng dòng sau ADD-D8, nêu chính xác vì sao gộp hoặc tách; ghi số lượng vật lý theo từng nguồn S1/S2.
2. Tính tiền trước mã, phần mã từng dòng/từng đơn vị N1 và tổng cần thu; chỉ ra dữ liệu tiền phải chốt theo đơn vị.
3. Mô tả kết quả khi gửi lại ADD-D8 cùng nội dung; sau đó xét một ý định mới thêm một cốc khắc của S1 theo trần năm chiếc.
4. Lập điều kiện chuyển từ giỏ sang một đơn; nêu tác động nếu nguồn S1 thực tế chỉ còn ba chiếc tại mốc giữ, khách chưa đồng ý mua thiếu.
5. Xác định tiền hoàn cho N1-U2, hạn mức còn có thể cấp cho chính đơn vị đó khi lệnh đầu chờ, cách xử lý hồ sơ thứ hai và thông báo thành công bị lặp.
6. Viết ít nhất bốn tiêu chí Given–When–Then phủ gộp đúng, yêu cầu lặp, thiếu hàng và hoàn trùng đối tượng; nêu số tiền ròng sau một lần hoàn thành công.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Vẫn ba dòng: N1 không khắc/S1 × 3; N2 khắc LAN/S1 × 1; N3 không khắc/S2 × 1. ADD-D8 cùng khóa N1 nên tăng N1 thêm 2; khác khắc làm N2 tách, khác nhà bán làm N3 tách dù cùng M. S1 cần bốn chiếc vật lý, S2 cần một; không cho mỗi dòng S1 tự so với cả bốn chiếc như hai nguồn riêng.
2. Tiền hàng N1 = 480.000đ, N2 = 200.000đ, N3 = 180.000đ; nền 860.000đ, đủ ngưỡng. K86 tương ứng 10% nền: giảm N1 48.000đ, N2 20.000đ, N3 18.000đ, tổng 86.000đ. N1 mỗi chiếc giảm 16.000đ, thực trả 144.000đ; N2 thực trả 180.000đ, N3 162.000đ. Tổng cần thu = 432.000 + 180.000 + 162.000 + 26.000 = 800.000đ. Lưu ba đơn vị N1 cùng 144.000đ, không chỉ lưu tổng dòng; giữ nguồn cam kết và phần K86 của mỗi đơn vị.
3. Gửi lại ADD-D8 không làm N1 thành 5 hoặc tăng tổng giỏ lên bảy món; lượng mua vẫn năm và không phát sinh giữ hàng. Ý định thêm cốc khắc mới khác ý định cũ nhưng đưa tổng M lên sáu nên bị từ chối toàn bộ theo trần. Không cho lọt vì nó nhắm N2 khác cấu hình.
4. Cần đúng giỏ/báo giá khách đồng ý, trạng thái cho chấp nhận, đủ quyền K86 và đủ S1:4/S2:1; một ý định chấp nhận chỉ tạo một đơn và một lần giữ. Nếu S1 chỉ còn ba, không chấp nhận đơn cần bốn từ S1, không lấy chiếc S2 làm thay thế người bán ngầm. Báo thiếu, đề xuất sửa lượng hoặc chào bán và lấy lại sự đồng ý khi cần; các giữ tạm của lần thất bại phải được giải quyết, không để cam kết nửa vời.
5. N1-U2 có quyền hoàn 144.000đ. Khoản đầu đã duyệt/đang thực hiện chiếm toàn bộ hạn mức đó nên phần có thể cấp thêm là 0đ, dù hoàn thành công hiện vẫn 0đ. Hồ sơ thứ hai phải đối chiếu cùng đơn vị/nguyên nhân và trả trạng thái đã có hồ sơ hoặc chuyển xem xét, không mở thêm nghĩa vụ chỉ vì mã hồ sơ khác. Hai thông báo thành công cùng giao dịch chỉ ghi một hoàn 144.000đ; không nhận lại hàng hai lần.
6. Có thể viết: Given N1 × 1 và ADD-D8 mới tương đương, When chấp nhận thêm 2, Then N1 × 3 và tổng 800.000đ chưa giữ hàng. Given ADD-D8 đã xử lý, When gửi lại cùng nội dung, Then không đổi lượng hoặc cộng giữ. Given báo giá đủ năm món nhưng S1 còn ba, When xin chấp nhận toàn bộ, Then báo thiếu và không tự tạo đơn cắt lượng. Given N1-U2 đã có lệnh 144.000đ chờ, When hồ sơ khác xin hoàn cùng đơn vị, Then không cấp thêm 144.000đ. Sau đúng một lần thành công, thu ròng 656.000đ = hai N1 288.000đ + N2 180.000đ + N3 162.000đ + phí 26.000đ; giữ nguyên giá trị lịch sử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai lần thêm cùng SKU và cùng tổng tiền vẫn có thể không được gộp?
2. Một giá dự kiến đổi sau khi đủ bậc có tự buộc tạo dòng mới không? Trường hợp nào căn cứ giá lại phải tham gia khóa gộp?
3. Có thể dùng cùng bộ thuộc tính để làm cả khóa gộp lẫn dấu nhận diện một lần bấm không? Vì sao?
4. Khi hai cấu hình khắc khác nhau không được gộp, tồn và giới hạn theo SKU có phải kiểm tra tách riêng cho từng dòng không?
5. Một yêu cầu xóa mã dòng đã hợp nhất đến muộn nên được xử lý thế nào để không xóa quá ý định của khách?
6. Vì sao có một dòng ba chiếc không cho phép hoàn một phần bằng giá hiện tại hoặc bỏ qua khoản hoàn đang chờ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. SKU và tổng tiền không mô tả đủ nghĩa vụ thực hiện. Khác người bán, chữ khắc, vai trò quà hoặc điều kiện giao có thể yêu cầu giữ thành những dòng khác nhau dù giá bằng nhau; mất khác biệt sẽ làm giao hoặc xử lý quyền sai.
2. Không, nếu giá chỉ là kết quả tính động của cùng chào bán thì gộp lượng rồi tính lại theo chính sách. Nếu hai mức giá có nguồn cam kết riêng như báo giá được bảo đảm hoặc đợt đặt trước với điều kiện khác, cần giữ ranh giới ấy; không lấy số giá đơn thuần thay cho căn cứ thương mại.
3. Không nên: khóa gộp xác định các đơn vị có tương đương để cùng dòng; dấu ý định xác định thao tác đã tác động hay chưa. Hai lần bấm mới cùng cấu hình vẫn có thể cộng hai lần, còn một lần gửi lại không cộng thêm dù dòng đã thay đổi sau đó.
4. Không. Ranh giới dòng khác ranh giới tài nguyên hoặc hạn mức. Nếu cùng nguồn bình chưa khắc, phải cộng nhu cầu vật lý; nếu trần theo SKU/khách, phải cộng các cấu hình thuộc phạm vi ấy để không bán quá hoặc lách giới hạn.
5. Đối chiếu lịch sử hợp nhất và phạm vi thao tác; nếu không thể chứng minh lượng muốn bỏ còn tương ứng, trả xung đột/yêu cầu làm mới. Không tự đổi mã cũ sang mã dòng còn lại rồi xóa toàn bộ hoặc dùng lại mã cũ cho hàng khác.
6. Dòng gọn là cách trình bày, còn mỗi đơn vị có giá và phần ưu đãi lịch sử để xác định quyền hoàn. Giá mới không sửa được bản đã chốt; phần đã hoặc đang hoàn phải chiếm hạn mức để một đơn vị không sinh hai nghĩa vụ chỉ vì có hai hồ sơ.

</details>

## Checklist nghiệm thu

- [ ] Khóa gộp liệt kê đủ người bán, biến thể, quy cách, tùy biến, vai trò và nguồn cam kết có ý nghĩa cho cửa hàng cụ thể.
- [ ] Mỗi trường chuẩn hóa có quy tắc được chấp thuận; khác hoa/thường, nội dung in hoặc mặc định không bị xóa lựa chọn ngầm.
- [ ] Phân biệt thao tác thêm với đặt số lượng và hai ý định mới với một ý định gửi lại; kiểm tra cả cùng mã nhưng khác nội dung.
- [ ] Số lượng sau gộp và thông báo tác động nhất quán; vượt hạn mức không tự nhận một phần chưa được khách chọn.
- [ ] Hạn mức và nhu cầu nguồn hàng được cộng đúng phạm vi kể cả những dòng không được gộp.
- [ ] Bậc giá, nền mã và phân bổ theo đơn vị được tính lại trên bản giỏ mới; tổng phân bổ khớp đúng tổng giảm.
- [ ] Hàng mua, quà, thành phần bộ và chào bán có điều kiện khác không bị bình quân hoặc mất liên kết sau gộp.
- [ ] Hai thao tác đồng thời không làm mất một lần thêm hoặc vượt trần; kết quả giá cũ đến muộn không ghi đè bản mới.
- [ ] Thao tác sửa/xóa mã dòng đã hợp nhất được giới hạn đúng ý định hoặc yêu cầu làm mới, không tác động quá rộng.
- [ ] Phản hồi nêu rõ thêm giỏ có giữ hàng hay không; chuyển sang đơn kiểm tra đủ hàng/quyền và chống tạo đơn, giữ lặp.
- [ ] Trả một đơn vị dùng phân bổ đã chốt và phần đã/đang hoàn; kiểm chứng kết quả lặp không tăng tiền hoặc lượng nhận trả.
- [ ] Thanh toán muộn sau giải phóng có đầu ra tiền/tồn rõ ràng; không hồi sinh dòng cũ để cấp âm hoặc tự thay người bán.

## Ghi nhớ

Hai lần thêm chỉ được gộp khi cùng phạm vi giỏ, là hai ý định cần tác động riêng và các thuộc tính mua hàng tương đương theo hợp đồng đã chốt. Gộp đúng nghĩa là cộng lượng đúng một lần, giữ nguyên lựa chọn và nguồn quyền, tính lại các kết quả phụ thuộc và bảo toàn được lịch sử từng đơn vị khi chuyển sang đơn. Một dòng hiển thị gọn chỉ có giá trị khi tiền, hàng và quyền lợi phía sau vẫn giải thích được.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách nền tảng biểu diễn dòng và tùy chọn; không biến quy tắc của một nhà cung cấp thành mặc định cho mọi cửa hàng. Các chính sách bậc giá, giữ hàng và hoàn trong bài là giả định nghiệp vụ đã ghi rõ.

1. [Shopify — Ajax Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu việc cùng biến thể có thể xuất hiện ở nhiều dòng do thuộc tính, giá hoặc kế hoạch bán khác nhau, cùng cách nhắm đúng dòng khi thay đổi.
2. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra cứu điều kiện tăng lượng một Line Item đã có và các khác biệt như Custom Fields, chế độ dòng, kênh cung ứng/phân phối; đối chiếu khóa gộp theo nền tảng.
3. [Adobe Commerce — addProductsToCart mutation](https://developer.adobe.com/commerce/webapi/graphql/schema/cart/mutations/add-products). Tra cứu selected_options/entered_options khi thêm biến thể, cấu hình bộ và nội dung tùy biến để nhận diện lựa chọn ngoài mã SKU.
