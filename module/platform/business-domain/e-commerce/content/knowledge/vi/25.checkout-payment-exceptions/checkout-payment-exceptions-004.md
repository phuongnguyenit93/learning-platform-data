# Xác định cách xử lý khi khách trả tiền lại cho đơn chưa rõ kết quả

> **Trọng tâm bài học:** Quyết định khi nào được tiếp tục lần thanh toán cũ, gửi lại cùng yêu cầu hoặc mở lần mới cho đúng phần tiền còn thiếu của đơn. **Nguyên tắc cốt lõi:** Kết quả chưa rõ không phải bằng chứng chưa thu; mọi lần trả tiếp phải bảo toàn giá từng dòng, quyền hàng và nghĩa vụ hoàn khi có hai khoản thu thật.

## Mục tiêu học tập

- Phân biệt bản gửi lại, tiếp tục lần cũ, lần thử mới và ý định mua mới bằng nội dung khách đã xác nhận.
- Phân loại bằng chứng chưa rõ, đã thu hoặc đã dừng để chọn chính sách mở đường thanh toán phù hợp.
- Tính số thiếu, tiền thừa và từng nghĩa vụ hoàn theo phân bổ ưu đãi của dòng hàng đã chốt.
- Thiết kế kết quả duy nhất khi hai tab, khoản thu cũ, hủy một phần và hết hạn cùng tác động lên đơn.
- Viết tiêu chí nghiệm thu đối chiếu đồng thời khoản thu, khoản hoàn, số lượng giữ/giao và thông báo cho khách.

Khách bấm thanh toán, chờ lâu rồi nhận thông báo lỗi. Trong ứng dụng ngân hàng, khách thấy một biến động tiền nhưng trang đơn vẫn ghi “chờ thanh toán”. Khách bấm “trả tiền lại” để chắc chắn có hàng. Một thao tác tưởng như khôi phục trải nghiệm có thể tạo lần thu thứ hai, trong khi lần đầu vẫn đang hoàn tất.

Bài học này tập trung vào quyết định nghiệp vụ tại thời điểm khách muốn trả lại: nên tiếp tục theo dõi lần cũ, gửi lại cùng yêu cầu, cho mở một lần thử mới hay dừng để xử lý tiền đã thu. Mục tiêu của quyết định là đáp ứng đúng nghĩa vụ của đơn, không nhân đơn, không giữ thêm hàng và không làm khách mất quyền hoàn nếu thực tế đã bị thu hai lần.

Các tên trạng thái, thời hạn và chính sách trong ví dụ là quy ước học tập của cửa hàng, không phải cam kết chung của một cổng thanh toán. Khi áp dụng, cần chốt ý nghĩa bằng chứng và khả năng còn phát sinh thu theo từng phương thức, bên thu tiền và luồng tích hợp thực tế.

## 1. Giải nghĩa yêu cầu “trả tiền lại” trước khi cho thực hiện

### 1.1. Bốn hành động có thể trông giống nhau trên màn hình

| Điều khách làm hoặc nói | Ý nghĩa có thể có | Quyết định cần làm rõ |
|---|---|---|
| Bấm lại khi nút đứng yên hoặc tải lại trang | Gửi lại cùng một yêu cầu đã tiếp nhận | Trả hồ sơ/kết quả của yêu cầu đó, không tự tạo lần thu mới |
| Mở lại đường dẫn hoặc ứng dụng thanh toán cũ | Tiếp tục một lần thử còn hiệu lực | Kiểm tra lần cũ và quyền tiếp tục, không phát hành một đường thu độc lập chỉ vì mở trang lại |
| Chọn thẻ khác hoặc chuyển sang chuyển khoản | Muốn mở lần thử mới, có thể đổi phương thức | Kiểm tra đường cũ còn khả năng thu, phần còn thiếu và điều kiện cho phép đổi |
| Nói “đặt lại cho chắc” sau khi đơn đã hủy | Có thể là mua mới, cũng có thể chỉ muốn nhận đơn cũ | Không tự phục hồi đơn; tách việc giải quyết tiền cũ với quyết định mua mới cần xác nhận |

Số lần bấm không cho biết số lần mua có chủ ý. Một mã yêu cầu mới cũng không tự chứng minh khách đã chấp thuận hai khoản thu hoặc hai đơn hàng. Ngược lại, cùng mã đơn không đủ để kết luận mọi khoản tiền sau đều là bản sao: khách có thể đã trả hai lần thật cho cùng một nghĩa vụ.

### 1.2. Phạm vi bài học

Bài tập trung vào đơn thương mại điện tử đã có ảnh chụp giá, ưu đãi, phí và số lượng được chấp nhận. Thanh toán được phân tích ở các điểm làm thay đổi số còn phải trả, quyền xác nhận đơn, giữ hàng, giao hàng và nghĩa vụ hoàn. Không thiết kế chi tiết API, không chọn một thời gian chờ chung cho mọi phương thức và không coi nhãn trên trang khách là nguồn sự thật tài chính.

Với phương thức thu hộ khi giao hàng, việc khách muốn chuyển sang trả trước còn phải kiểm soát quyền thu hộ của kiện hàng. Có tiền online không tự xóa được lệnh thu hộ đã chuyển cho đối tác. Nguyên tắc về một nghĩa vụ và nhiều nguồn tiền vẫn áp dụng, nhưng việc đổi phương thức cần một quyết định riêng trên đúng phạm vi kiện và số tiền.

## 2. Tách các hồ sơ để biết đang gửi lại cái gì

### 2.1. Những đối tượng tối thiểu

| Hồ sơ | Câu hỏi nó trả lời | Không được dùng thay cho |
|---|---|---|
| Ý định mua và đơn đã tiếp nhận | Khách mua những dòng nào, số lượng nào, theo giá và chính sách nào? | Một lần tải trang hoặc một lần bấm nút |
| Nghĩa vụ thanh toán của đơn | Cửa hàng có quyền nhận bao nhiêu, theo phiên bản nào của đơn? | Tổng số tiền ngân hàng đã thu từ khách qua mọi lần thử |
| Yêu cầu thực hiện | Một hành động cụ thể đã được tiếp nhận chưa, với nội dung nào? | Bản thân khoản thu đã hoàn tất |
| Lần thử thanh toán | Đường thực hiện nào được mở, cho phần tiền nào, còn hiệu lực gì? | Một đơn mới hoặc một nghĩa vụ mua mới |
| Nghiệp vụ thu thật | Khoản tiền nào đã được xác minh, định danh và liên kết đúng? | Mã giao thông báo, ảnh khách gửi hoặc số lần trang thành công xuất hiện |
| Phân bổ khoản thu | Bao nhiêu từ mỗi khoản thu đang đáp ứng nghĩa vụ nào? | Phương thức đang được chọn trên giao diện |
| Nghĩa vụ trả lại tiền | Cần trả khách bao nhiêu, vì lý do nào, từ nguồn thu nào? | Một lần gửi yêu cầu hoàn hoặc thông báo hoàn thành |
| Lần thực hiện hoàn | Đã gửi, đang chờ, thất bại có kết luận hay đã hoàn xong? | Quyền được nhận lại tiền của khách |
| Quyền giữ và thực hiện hàng | Ai đang có quyền trên số lượng nào, đến mốc nào? | Kết quả tài chính đơn thuần |

Một hệ thống có thể lưu các khái niệm này bằng nhiều cấu trúc khác nhau. Điều cần nghiệm thu là các ý nghĩa không bị gộp đến mức mất khả năng giải thích tiền, hàng và quyền khách.

### 2.2. Ba cấp nhận diện chống tác động lặp

1. **Cấp yêu cầu của cửa hàng:** cùng yêu cầu, cùng nội dung đã được tiếp nhận phải dẫn về cùng một kết quả/hồ sơ. Ví dụ yêu cầu `YC-01` của đơn `DH-750` mở lần thử `TT-A` cho 750.000 VND. Gửi lại `YC-01` không mở thêm `TT-A2`.
2. **Cấp nghiệp vụ ở nguồn thu:** nhiều phản hồi, thông báo hoặc kết quả tra cứu có thể cùng nói về một khoản thu `THU-A`. Khoản ấy chỉ tăng tiền được ghi nhận một lần, kể cả mỗi thông báo có mã giao khác nhau.
3. **Cấp tác động tiếp theo:** một lần đủ tiền chỉ tạo hiệu lực xác nhận và quyền thực hiện tương ứng một lần. Tiền không tăng lặp nhưng kho nhận hai lệnh giao vẫn là lỗi nghiệp vụ.

Cần quy định phạm vi và thời gian nhận diện của từng cấp theo hợp đồng thực tế. Nếu nguồn không còn nhận diện được yêu cầu cũ sau một khoảng thời gian, cửa hàng không được mặc nhiên coi việc gửi lại sau mốc đó là an toàn. Hồ sơ nghiệp vụ của cửa hàng vẫn cần giúp nhận ra ý định và lần thực hiện trước, rồi đối chiếu trước khi phát tác động mới.

### 2.3. Cùng mã nhưng khác nội dung

Cùng `YC-01` nhưng đổi số tiền từ 750.000 thành 480.000, đổi đơn, loại tiền hoặc phương thức không còn là bản truyền lại nguyên vẹn của cùng quyết định. Phải trả xung đột có lý do và giữ nguyên hồ sơ đã nhận. Nếu khách thực sự muốn thay đổi, cần một yêu cầu thay đổi hợp lệ dựa trên trạng thái mới nhất, không ghi đè nội dung cũ để hợp thức hóa lần thu khác.

Mã mới cũng phải qua các điều kiện nghiệp vụ. Không chấp nhận quy tắc “cứ khác mã thì cho thu” trong khi nghĩa vụ cũ đã đủ tiền hoặc một lần thử trước vẫn có thể thu cùng phần tiền.

## 3. Phân loại “chưa rõ kết quả” bằng bằng chứng

### 3.1. Không kết luận từ một triệu chứng

| Hiện tượng quan sát | Điều có thể khẳng định | Điều chưa được khẳng định |
|---|---|---|
| Trình duyệt chờ quá lâu hoặc đóng giữa chừng | Khách chưa nhận được kết quả qua kênh đó | Nguồn chưa nhận yêu cầu hoặc chưa thu tiền |
| Trang quay về ghi lỗi | Một bước trải nghiệm/kết nối bị lỗi hoặc mang nhãn lỗi | Toàn bộ lần thu đã thất bại có kết luận |
| Bên thu tiền đã nhận yêu cầu | Đường xử lý đã tiếp nhận công việc theo phản hồi | Khách đã trả đủ cho đơn |
| Khách thấy số dư giảm hoặc có ảnh giao dịch | Có thông tin hỗ trợ cần đối chiếu | Tiền đã thu hoàn tất, đúng người nhận và đúng nghĩa vụ của đơn |
| Có khoản giữ hạn mức | Có quyền giữ theo trạng thái đã xác minh | Cửa hàng đã thu tiền để hoàn trả như một khoản đã thu |
| Chưa có thông báo máy chủ | Chưa nhận được thông báo tại điểm quan sát | Không có khoản thu ở nguồn |
| Tra cứu nguồn xác nhận một khoản thu đúng liên kết | Có bằng chứng tài chính để kiểm tra và ghi nhận | Đơn còn quyền hàng hoặc mọi khoản khác đều đã đóng |
| Đã gửi yêu cầu hủy lần thử | Cửa hàng đã yêu cầu dừng một đường | Đường ấy chắc chắn không thể thu thêm |

Bằng chứng đủ thẩm quyền cần được định nghĩa cho từng kết luận: nguồn nào, tài khoản và môi trường nào, định danh nào, trạng thái có ý nghĩa gì, tiền tệ và số tiền nào. Một mã phản hồi kỹ thuật chung không thay thế bộ điều kiện ấy.

### 3.2. Trạng thái lần thử và trạng thái đơn cần độc lập

Có thể mô tả một lần thử bằng các nhóm nghiệp vụ sau:

- **Chưa phát hành:** đã có ý định/yêu cầu nhưng chưa có bằng chứng về một đường thu được mở. Cần kiểm tra cả lệnh đang gửi hoặc chưa rõ đã gửi tới đâu trước khi kết luận không có đường cũ.
- **Cần khách tiếp tục:** nguồn yêu cầu một bước hành động, còn hiệu lực theo chính sách. Tiếp tục hồ sơ này khác với mở lần thử độc lập.
- **Đang xử lý hoặc chưa rõ:** chưa đủ bằng chứng để kết luận thu hay không thu, hoặc còn lệnh có kết quả chưa biết.
- **Đã thu:** có nghiệp vụ thu hợp lệ. Đơn có thể mới được đáp ứng một phần hoặc đã đủ, tùy số tiền được phân bổ.
- **Không thu/đã dừng có căn cứ:** có bằng chứng kết luận phù hợp với hợp đồng của nguồn và đã xử lý các đường/lệnh liên quan. Chỉ đóng một màn hình hoặc một yêu cầu không đủ cho kết luận này.
- **Mâu thuẫn cần đối chiếu:** nguồn và lịch sử có kết quả không tương thích, sai số tiền hoặc chưa xác định được khoản thu thuộc nghĩa vụ nào.

“Không thu/đã dừng có căn cứ” không nên được đặt chỉ vì quá thời gian chờ của cửa hàng. Nếu sau đó xuất hiện khoản thu thật trái với kết luận đã được coi là đủ bảo đảm, vẫn phải ghi nhận và xử lý quyền khách, đồng thời mở sai lệch để kiểm tra căn cứ kết luận cũ. Không phủ nhận tiền thật để giữ cho trạng thái cũ trông nhất quán.

Đơn có thể đã hủy dù lần thử còn chưa rõ. Nó cũng có thể đã đủ tiền từ một lần thử khác trong khi lần cũ vẫn đang xử lý. Không dùng một trạng thái duy nhất để thay cả hai góc nhìn.

## 4. Chốt chính sách cho phép trả lại trước khi thiết kế nút

### 4.1. Chính sách mặc định thận trọng

Trong nhánh mặc định của bài, cửa hàng **không mở thêm đường có thể thu cùng phần tiền khi đường cũ còn chưa rõ**. Khách được xem tiến độ, tiếp tục lần cũ nếu còn được phép, yêu cầu kiểm tra hoặc chờ cửa xử lý có trách nhiệm rõ ràng. Khi có căn cứ đóng đường cũ, cửa hàng mới tính lại số thiếu và cân nhắc mở lần mới.

Điều kiện mở lần mới cần cùng thỏa mãn:

1. Khách có yêu cầu hợp lệ cho lần thực hiện mới, không phải bản gửi lại chưa được nhận diện.
2. Đơn và phạm vi phải trả còn hiệu lực; giá, ưu đãi và quyền hàng vẫn đáp ứng chính sách đã cam kết.
3. Đã đọc các khoản thu hợp lệ mới nhất và xác định đúng phần còn thiếu.
4. Các đường cũ cho cùng phần tiền đã được kết luận/dừng theo bằng chứng đủ để áp dụng chính sách thận trọng; không còn lệnh chưa rõ có thể tự phát thêm tác động bị bỏ quên.
5. Quyết định mở lần mới không cạnh tranh thành hai lần phát hành cho cùng phần tiền. Khi trạng thái đổi trước lúc chốt, phải đánh giá lại thay vì dùng ảnh chụp cũ.
6. Khách được thấy rõ số tiền, phương thức và trạng thái của lần mới; hạn trả và hạn hàng chỉ thay đổi khi có quyết định được phép.

Chính sách này giảm khả năng thu đôi nhưng có thể khiến khách phải chờ và có thể lỡ cơ hội giữ hàng. BA cần mô tả cách hỗ trợ, thời hạn xử lý và chính sách tiền đến muộn thay vì che sự đánh đổi bằng một nút “thử lại” không rõ nghĩa.

### 4.2. Nếu doanh nghiệp cho mở lần mới khi lần cũ chưa rõ

Một số luồng có thể được doanh nghiệp phê duyệt cho mở đường mới dù chưa loại trừ được thu muộn. Đây là một nhánh **chấp nhận phơi nhiễm thu thừa có kiểm soát**, không phải cách bảo đảm chỉ thu một lần.

Trước khi áp dụng cần chốt tối thiểu:

- Phương thức, mức tiền, tình trạng đơn và loại khách/yêu cầu nào được áp dụng; ai có quyền phê duyệt ngoại lệ.
- Khách được giải thích rõ lần cũ chưa có kết quả cuối và có khả năng bị thu cả hai đường; việc đồng ý trả thêm không đồng nghĩa từ bỏ quyền nhận lại tiền thừa.
- Số tiền được phát hành ở đường mới dựa trên nghĩa vụ còn thiếu và phần phơi nhiễm đã nhận diện; không cộng khoản đang chờ vào tiền đã thu để báo đã đủ.
- Một chính sách phân bổ xác định khoản nào đáp ứng đơn, khoản nào là tiền thừa; không đảo qua lại chỉ vì thứ tự thông báo tới.
- Cách theo dõi toàn bộ đường còn có thể thu, giới hạn việc khách tiếp tục mở đường thứ ba, thứ tư và trách nhiệm xử lý khi tiền đến sau.
- Cách lập nghĩa vụ hoàn tiền thừa đúng nguồn, giữ dấu vết hoàn đang chờ/thất bại và thông báo cho khách.
- Khả năng thực hiện hoàn, hạn mức theo nguồn và năng lực hỗ trợ thực tế. Không hứa thời điểm tiền vào tài khoản nếu chưa có căn cứ được phép cam kết.

Nếu các điều kiện này chưa được quyết định, giữ nhánh chờ xác minh. Một cảnh báo chung “có thể xảy ra lỗi” không đủ làm rõ hệ quả bị thu tiền hai lần.

### 4.3. Ma trận quyết định tại thời điểm khách bấm trả lại

| Tình trạng đã xác minh | Phản ứng mặc định | Điều phải bảo toàn |
|---|---|---|
| Cùng yêu cầu, cùng nội dung đã tiếp nhận | Trả về hồ sơ/lần thử/kết quả hiện có | Không phát hành thêm, không giữ thêm hàng |
| Cùng mã, khác nội dung | Báo xung đột, hướng dẫn thay đổi đúng luồng | Không ghi đè yêu cầu gốc |
| Lần cũ còn hiệu lực và cần khách tiếp tục | Cho tiếp tục đúng hồ sơ nếu đủ quyền | Không mở một đường độc lập ngoài ý định |
| Lần cũ đang xử lý/chưa rõ | Chờ xác minh hoặc ngoại lệ được phê duyệt rõ | Không coi là thất bại chỉ từ lỗi giao diện |
| Đã đủ tiền từ một hay nhiều khoản thu | Không yêu cầu trả thêm; cập nhật kết quả đơn | Theo dõi các đường cũ chưa đóng và mọi tiền thừa có thể đến |
| Đã thu một phần, không còn đường chưa rõ cho phần thiếu | Tính lại phần thiếu và cho thực hiện đúng phần đó nếu đơn hợp lệ | Không thu lại phần đã được đáp ứng |
| Đường cũ đã không thu/đã dừng đủ căn cứ, đơn còn hiệu lực | Có thể mở một lần mới được phép | Không đổi giá/giữ chỗ/lượt ưu đãi ngoài chính sách |
| Đơn đã hủy, đã hết quyền hoặc có yêu cầu hủy đang tranh chấp | Xử lý đúng trạng thái đơn trước; tiền cũ vẫn phải đối chiếu | Không lấy hành động trả lại làm lệnh phục hồi hoặc quyền giao |
| Sai số tiền, tiền tệ, liên kết hoặc nguồn mâu thuẫn | Chuyển đối chiếu, không tự thu bù hoặc hoàn bù tùy tiện | Không dùng tiền của hồ sơ khác để làm đơn “đủ” |

## 5. Tính số tiền được trả lại từ nghĩa vụ, không từ màn hình lỗi

### 5.1. Sổ đối chiếu dùng trong bài

Trong các ca dưới đây, mọi khoản đều cùng tiền tệ VND. Bỏ qua phí nhà cung cấp, đảo thu và tranh chấp ngoài ca để tập trung vào tiền khách trả và phải nhận lại. Quy ước:

- `O`: giá trị hiện còn được phép giữ lại cho phần đơn có hiệu lực, theo giá và chính sách đã chốt. Ban đầu bằng tổng phải trả; khi chấp nhận hủy/trả một phần, `O` được điều chỉnh theo quyền lợi hợp lệ.
- `C`: tổng khoản thu thật duy nhất đã được xác minh của hồ sơ. Thông báo lặp không tăng `C`; hoàn không xóa lịch sử `C`.
- `H`: tổng tiền đã hoàn hoàn tất có bằng chứng, không gồm mới gửi lệnh hoặc đang chờ.
- `Q`: tổng nghĩa vụ còn phải trả khách chưa hoàn xong. Gồm tiền thừa và tiền do hủy/trả đã chấp nhận, nhưng mỗi đồng chỉ nằm trong một nghĩa vụ chưa hoàn tương ứng.
- `P`: phần tiền hiện được phân bổ đáp ứng giá trị `O`, không gồm tiền đã hoàn hoặc đã dành cho nghĩa vụ `Q`.
- `X`: tiền đã thu nhưng đang treo, chưa phân bổ được vào `P` hay `Q` do thiếu căn cứ. Không tự dùng nó để xác nhận đơn đủ tiền.

Khi đã phân loại đầy đủ các khoản của ca:

```text
C = H + Q + P + X
0 <= P <= O
Số còn thiếu để đáp ứng phần đơn hiện có = max(0, O - P)
```

Đây là mô hình đối chiếu phục vụ bài học, không phải một công thức thay cho mọi sổ kế toán thực tế. Nếu phát sinh loại biến động ngoài ca, phải mở rộng mô hình và giữ dấu vết của biến động đó, không ép dữ liệu vào phương trình bằng cách xóa khoản thu.

Một khoản thu chưa biết thuộc đơn nào không được tự gán chỉ vì số tiền trùng. Khi có căn cứ liên kết, nó mới được đưa vào đúng hồ sơ và phân loại phù hợp.

### 5.2. Không nhầm tiền đang chờ với tiền đã trả

Nếu đơn cần 750.000, đã thu hợp lệ 300.000 và một lần thử 450.000 chưa rõ, thì số thiếu đã xác minh vẫn là 450.000. Điều này **không tự cho phép mở thêm lần thu 450.000**. Ngoài phép tính còn thiếu, phải qua chính sách về đường cũ có thể thu.

Tương tự, cộng 450.000 đang chờ vào 300.000 đã thu để báo “đã nhận đủ 750.000” là sai. Một bên làm tăng rủi ro thu đôi, bên kia cấp quyền thực hiện quá sớm. Cả hai đều xuất phát từ việc bỏ qua ý nghĩa trạng thái.

### 5.3. Không tạo nợ giả sau một quyết định hoàn hợp lệ

Giả sử đã thu 750.000 và chấp nhận hủy một dòng có giá thực trả 270.000; phần còn lại hợp lệ trị giá 480.000. Khi hoàn chưa xong:

```text
O = 480.000; C = 750.000; H = 0
Q = 270.000; P = 480.000; X = 0
Số còn thiếu = 0
```

Sau hoàn thành công: `H=270.000`, `Q=0`, `P=480.000`. Khách không nợ thêm 270.000 chỉ vì thu ròng thấp hơn tổng đơn ban đầu. Giá trị `O` đã thay đổi theo quyết định hủy được chấp nhận, còn lịch sử khoản thu 750.000 vẫn nguyên vẹn.

## 6. Quy trình xử lý một yêu cầu trả tiền lại

### 6.1. Bắt đầu từ ý định và phiên bản đơn hiện tại

Xác định khách đang muốn tiếp tục đơn nào và hành động nào. Đối chiếu yêu cầu đã được tiếp nhận, nội dung khách xác nhận, các thay đổi hủy/trả gần nhất, giá và quyền hàng. Không đọc giỏ hiện tại để dựng lại giá cho một đơn đã chốt.

Nếu cùng mã yêu cầu nhưng nội dung khác, dừng ở kết quả xung đột. Nếu khách đang mua mới, cần một quyết định mua mới rõ ràng; các khoản tiền cũ vẫn được giải quyết ở hồ sơ cũ, không biến mất khi có đơn mới.

### 6.2. Kiểm tra toàn bộ đường tiền liên quan

Không chỉ xem lần thử đang hiển thị cuối cùng. Liệt kê các lần đã phát hành, đường chưa rõ, khoản giữ hạn mức, khoản thu thật, yêu cầu hủy nguồn và lần hoàn. Cần biết đường nào còn khả năng thu đúng phần tiền khách đang muốn trả lại.

Nếu một đường đã thu đủ, trả về kết quả hiện có và giải quyết các đường còn mở. Nếu đã thu hai lần thật, ghi nhận cả hai rồi phân loại tiền thừa. Không bỏ khoản thứ hai chỉ vì cùng đơn hoặc cùng số tiền.

### 6.3. Đối chiếu và quyết định

Một luồng nghiệp vụ tham chiếu:

```mermaid
flowchart TD
    A["Khách yêu cầu trả tiếp cho đơn cụ thể"] --> B{"Cùng mã và cùng nội dung đã nhận?"}
    B -->|Có| C["Trả hồ sơ và kết quả hiện có; không phát hành lại"]
    B -->|Không| D{"Cùng mã nhưng khác nội dung?"}
    D -->|Có| E["Trả xung đột; giữ yêu cầu gốc"]
    D -->|Không| F["Đọc nghĩa vụ, tiền và quyền hàng hiện hành"]
    F --> G{"Đơn và phạm vi còn được thực hiện?"}
    G -->|Không| H["Không thu mới; đối chiếu tiền cũ và quyền hoàn"]
    G -->|Có| I{"Phần còn thiếu bằng không?"}
    I -->|Có| J["Không mời trả thêm; theo dõi các đường còn mở"]
    I -->|Không| K{"Đường cũ cùng phần tiền còn chưa rõ?"}
    K -->|Có| L{"Có ngoại lệ thu thừa được phê duyệt và xác nhận?"}
    L -->|Không| M["Chờ xác minh; theo dõi thời hạn và trách nhiệm"]
    L -->|Có| N["Ghi nhận phơi nhiễm và chính sách phân bổ, hoàn thừa"]
    K -->|Không| O["Kiểm lại tiền và quyền tại điểm chốt"]
    N --> O
    O --> P{"Vẫn đủ điều kiện và chưa có quyết định cạnh tranh?"}
    P -->|Không| F
    P -->|Có| Q["Chốt một lần phát hành đúng phần thiếu được phép"]
    Q --> R["Theo dõi mọi khoản thu thật và hoàn đúng nguồn"]
```

Nhánh ngoại lệ không biến đường chưa rõ thành đã thất bại và không bảo đảm chỉ thu một lần. Sơ đồ mô tả quyết định nghiệp vụ; nếu có thay đổi giữa lúc tra cứu và chốt, phải đánh giá lại trên trạng thái hiện hành. Khoản hoàn hoặc giữ hàng vẫn có vòng đời riêng, không được chạy lại toàn bộ khi khách gửi lại yêu cầu.

Tại điểm chốt, kết quả tra cứu trước đó có thể đã cũ. Ví dụ hai tab cùng thấy thiếu 750.000, hoặc một khoản thu cũ vừa được xác minh trong lúc chuẩn bị mở đường mới. Quy tắc nghiệp vụ phải yêu cầu phân xử nhất quán để chỉ một quyết định phù hợp có hiệu lực. Khóa nút trên một tab chỉ cải thiện trải nghiệm, không chứng minh đã bảo vệ điểm quyết định chung.

### 6.4. Kết thúc bằng kết quả có thể quan sát

Mỗi yêu cầu cần dẫn đến một kết quả rõ: đang kiểm tra lần cũ; tiếp tục đúng lần cũ; đã đủ tiền; được mở lần mới với số tiền cụ thể; không được trả thêm vì đơn đã dừng; hoặc đang xử lý sai lệch. Kết quả cần truy ngược được về căn cứ và chủ thể xử lý.

Một lần mở lại trang không được tự tạo thông báo thành công mới, đơn mới, giữ chỗ mới hay lần hoàn mới. Nếu xử lý sau đó tìm thấy tiền đến muộn, đó là sự thật cần cập nhật vào hồ sơ, không phải lý do chạy lại toàn bộ hành trình đặt hàng.

## 7. Ví dụ hoàn chỉnh: trả lại cho đơn 750.000 và hủy một phần

### 7.1. Dữ kiện và chính sách của cửa hàng Mộc

Đơn `MOC-750` có:

| Thành phần | Giá trước giảm | Giảm phân bổ | Giá thực trả |
|---|---:|---:|---:|
| L1: 2 áo, 300.000/áo | 600.000 | 60.000 | 540.000, tức 270.000/áo |
| L2: 1 túi | 200.000 | 20.000 | 180.000 |
| Phí vận chuyển | 30.000 | 0 | 30.000 |
| Tổng | 830.000 | 80.000 | **750.000** |

Cửa hàng chốt các chính sách riêng cho ca này:

- Đơn đã được tiếp nhận và giữ đủ L1 hai áo, L2 một túi trong hạn. Gửi lại yêu cầu trả tiền không gia hạn giữ chỗ hoặc dùng thêm lượt ưu đãi.
- Mặc định phải kết luận/dừng được đường cũ trước khi mở đường thu mới cùng phần tiền. Lệnh chưa rõ không tự gửi lại dưới danh tính mới.
- Giá và phân bổ ưu đãi đã khóa theo đơn; hủy một áo hợp lệ không xét lại ngưỡng giảm. Phí vận chuyển không hoàn khi vẫn giao phần còn lại.
- Chỉ giao khi đơn, số lượng và tiền đáp ứng chính sách. Hủy được chấp nhận trước khi kho nhận xử lý sẽ thu hồi quyền trên đúng số lượng hủy.
- Hoàn về nguồn thu tương ứng; một nghĩa vụ hoàn có thể có nhiều lần thực hiện nhưng không nhân số tiền phải hoàn.

### 7.2. Nhánh chính: xác minh lần cũ rồi mới mở lần mới

Ở bước 1, `YC-A` đã mở `TT-A` cho 750.000 nhưng trang khách mất phản hồi. Chưa có khoản thu được xác minh. Khách bấm trả lại và gửi lại chính `YC-A`.

| Bước | Dữ kiện/sự kiện | Quyết định và kết quả |
|---|---|---|
| 1 | `TT-A` chưa rõ; `YC-A` được gửi lại cùng nội dung | Trả hồ sơ `TT-A` và trạng thái đang kiểm tra; không mở `TT-A2`, không giữ thêm hàng |
| 2 | Khách mở tab khác và tạo ý định thử mới, `TT-A` vẫn chưa rõ | Chính sách mặc định chưa cho mở đường thu độc lập; tiếp tục đối chiếu đường cũ |
| 3 | Nguồn và hồ sơ lệnh cho đủ căn cứ rằng `TT-A` không thu, đường cũ đã đóng theo phạm vi cam kết; đơn vẫn hiệu lực | Kiểm lại tiền và quyền hàng, số thiếu 750.000; chấp nhận yêu cầu mới `YC-B`, mở đúng một `TT-B` |
| 4 | `TT-B` có khoản thu hợp lệ `THU-B` 750.000; trang trả về lại chậm | Ghi nhận `THU-B`, đủ nghĩa vụ 750.000; xác nhận đơn một lần sau kiểm tra quyền hàng |
| 5 | Khách gửi lại `YC-B`, cùng lúc thông báo `THU-B` được giao lại | Trả kết quả đã có; `C` vẫn 750.000, không phát thêm đường thu hoặc lệnh giao |
| 6 | Trước khi kho nhận xử lý, hủy một áo được chấp nhận | L1 còn một áo, L2 một túi; `O` còn 480.000; lập một nghĩa vụ hoàn 270.000 gắn `THU-B` |
| 7 | Lệnh hoàn đã gửi nhưng chưa có kết quả cuối | Báo đang xử lý 270.000; tiền đã hoàn vẫn bằng 0; yêu cầu lặp không mở nghĩa vụ thứ hai |
| 8 | Có bằng chứng hoàn hoàn tất 270.000, sau đó kết quả ấy đến lặp | Ghi hoàn một lần; giữ lại hợp lệ 480.000; không biến đơn còn lại thành thiếu tiền |

Sổ tiền của nhánh:

| Mốc | O | C | H | Q | P | X | Số thiếu |
|---|---:|---:|---:|---:|---:|---:|---:|
| `TT-A` chưa rõ | 750.000 | 0 | 0 | 0 | 0 | 0 | 750.000 |
| Đã thu `THU-B` | 750.000 | 750.000 | 0 | 0 | 750.000 | 0 | 0 |
| Đã chấp nhận hủy một áo | 480.000 | 750.000 | 0 | 270.000 | 480.000 | 0 | 0 |
| Hoàn đã yêu cầu/đang chờ | 480.000 | 750.000 | 0 | 270.000 | 480.000 | 0 | 0 |
| Hoàn hoàn tất | 480.000 | 750.000 | 270.000 | 0 | 480.000 | 0 | 0 |

Phần đơn được giữ lại là một áo 270.000, một túi 180.000 và phí 30.000, tổng 480.000. Số lượng giữ chỗ của áo hủy chỉ giải phóng một lần; số lượng còn lại chỉ chuyển sang giao theo quyền hiện tại. Các bản gửi lại không làm tăng lượt dùng mã hoặc phục hồi áo đã hủy.

### 7.3. Nhánh ngoại lệ độc lập: hai lần đều thu thật

Nhánh này **không nối tiếp kết luận không thu ở bước 3 của nhánh chính**. Giả sử doanh nghiệp đã cho phép ngoại lệ mở `TT-B` khi `TT-A` chưa rõ, khách đã được giải thích nguy cơ thu đôi và có quyết định hợp lệ. `THU-B` 750.000 được dùng đáp ứng đơn; sau đó nguồn xác nhận `THU-A` cũng đã thu thật 750.000.

Chính sách của nhánh chọn giữ phân bổ `THU-B` đã đáp ứng đơn, không đảo phân bổ theo lần nhận thông báo mới. Do đó:

| Nguồn | Thu thật | Phần đang đáp ứng đơn trước hủy | Nghĩa vụ tiền thừa |
|---|---:|---:|---:|
| `THU-B` | 750.000 | 750.000 | 0 |
| `THU-A` đến muộn | 750.000 | 0 | 750.000 |
| Tổng | **1.500.000** | **750.000** | **750.000** |

Nếu sau đó một áo được hủy hợp lệ theo cùng chính sách của ca, có hai nghĩa vụ khác nguyên nhân và khác nguồn:

- Hoàn tiền thừa 750.000 từ `THU-A`.
- Hoàn giá thực trả một áo 270.000 từ `THU-B`.

Khi cả hai chưa hoàn xong: `O=480.000`, `C=1.500.000`, `H=0`, `Q=1.020.000`, `P=480.000`, `X=0`. Khi đã hoàn xong cả hai: `H=1.020.000`, `Q=0`, còn `P=480.000`. Mọi thông báo lặp của hai khoản thu và hai khoản hoàn đều không đổi các tổng này.

Không gửi một lệnh hoàn 1.020.000 vào một khoản thu chỉ có 750.000. Cũng không dùng lý do “đã hoàn tiền thừa rồi” để từ chối quyền nhận 270.000 do hủy áo. Nếu một khoản hoàn đang chờ mà khoản kia thành công, trạng thái và số còn phải trả phải phản ánh từng nghĩa vụ thực tế, không đổi cả hồ sơ thành “đã hoàn tất”.

### 7.4. Các quyết định thiết kế giải thích kết quả

1. **Theo dõi ý định và yêu cầu:** bấm lại sau mất phản hồi chủ yếu nhằm hoàn tất cùng việc mua. Trả hồ sơ cũ trước khi cân nhắc hành động mới ngăn nhân lần thu vì khách thiếu thông tin.
2. **Giữ lần thử cũ:** có đường liên kết cho tiền đến muộn, thay vì thay phương thức rồi làm mất nguồn gốc `THU-A`.
3. **Tách thu thật khỏi phân bổ:** hai khoản thật phải được ghi nhận cả hai, nhưng một nghĩa vụ 750.000 chỉ được đáp ứng đúng mức; phần thừa trở thành quyền nhận lại của khách.
4. **Giữ giá từng đơn vị:** hoàn một áo là 270.000 theo phân bổ đã chốt, không lấy giá gốc 300.000 hoặc tính lại giá cả giỏ.
5. **Tách nghĩa vụ và lần hoàn:** hoàn chậm không làm mất quyền khách, còn thử lại thao tác hoàn không tạo thêm quyền hoàn.

## 8. Xử lý cạnh tranh và kết quả đến muộn

### 8.1. Hai tab cùng muốn trả lại

Hai tab có thể cùng đọc “chưa đủ tiền” trước khi một bên chốt mở đường mới. Cửa hàng cần quy tắc phân xử theo trạng thái hiện hành của nghĩa vụ và các đường đã phát hành: bên đến sau nhận hồ sơ đang có hoặc phải đánh giá lại, không mở thêm chỉ vì nó có mã yêu cầu khác.

Nếu cả hai được phép đi theo chính sách ngoại lệ, phải tính và quản lý toàn bộ phơi nhiễm thu thừa, không giả vờ chỉ có lần mới nhất. Đây phải là hành vi được lựa chọn rõ, không phải hậu quả vô tình của việc thiếu kiểm tra chung.

### 8.2. Khoản thu cũ được xác minh đúng lúc mở lần mới

Cần mô tả kết quả cho từng điểm phân xử:

- Nếu bằng chứng thu cũ đã được áp dụng trước khi chốt phát hành mới, phải tính lại phần thiếu; có thể không cần trả nữa.
- Nếu lệnh mới đã phát hành và có thể thu trước khi biết tiền cũ, phải theo dõi cả hai đường, dừng phần còn dừng được theo khả năng thật và xử lý khoản thu thừa nếu xuất hiện.
- Nếu đã gửi hủy đường mới nhưng chưa có kết luận, không báo chắc chắn “sẽ không bị thu” khi chưa có căn cứ.

Không hứa mọi hệ thống bên ngoài cùng chia sẻ một thời điểm nguyên khối. Cam kết cần hướng đến kết quả: ghi nhận đúng tiền, một mức đáp ứng nghĩa vụ hợp lệ, không bỏ khoản muộn và có nghĩa vụ hoàn cho phần thừa.

### 8.3. Hết hạn, giải phóng sản phẩm cuối và tiền đến sau

Ca độc lập: đơn `CUOI-210` giữ sản phẩm cuối giá 190.000, phí 20.000. Chính sách cho phép dừng đơn tại hạn nếu chưa chấp nhận thanh toán; khi dừng trước giao, hoàn toàn bộ tiền đã thu, gồm phí. `TT-C` chưa rõ. Quyết định hết hạn đã chốt hợp lệ, quyền giữ đã giải phóng đúng một lần và khách khác đã giữ sản phẩm ấy.

Khách cũ quay lại bấm trả tiền lần nữa, đồng thời khoản thu `THU-C` 210.000 được xác minh đến muộn. Kết quả phải tách:

- Ghi nhận khoản thu 210.000 cho hồ sơ cũ và lập nghĩa vụ hoàn theo chính sách.
- Giữ đơn cũ đã dừng; không giành lại sản phẩm của khách đang có quyền hợp lệ.
- Không mở đường thu mới cho đơn cũ chỉ vì màn hình trước đó ghi chưa thanh toán.
- Nếu khách muốn mua mới, giải thích khả năng thực hiện và lấy quyết định mới trên giá/tồn hiện tại. Khi không còn hàng, không xác nhận mua chỉ nhờ có tiền cũ.
- Tiền cũ không tự chuyển sang một đơn mới. Việc chuyển phân bổ, nếu doanh nghiệp có hỗ trợ, cần được phép, có xác nhận phù hợp và bảo toàn quyền nhận lại tiền; ngoài phạm vi mặc định của ca này.

Nếu khách đã vô tình bị thu thêm thật 210.000 bởi một đường khác, phải ghi nhận tổng 420.000 và giải quyết đầy đủ, không bỏ khoản thứ hai dưới nhãn “trùng”. Không còn quyền hàng vẫn có thể tồn tại nghĩa vụ tiền đối với khách.

### 8.4. Hủy một phần hoặc đổi giỏ trong lúc đang chờ

Một yêu cầu hủy chưa được chấp nhận không tự giảm nghĩa vụ; cũng không được bỏ qua tranh chấp hủy để cấp quyền giao. Cần đánh giá đúng trạng thái và số lượng đang tranh chấp.

Khi hủy đã được chấp nhận, giá trị `O`, phần phân bổ và nghĩa vụ `Q` thay đổi theo chính sách. Đường thu đã phát hành theo phiên bản cũ phải được theo dõi. Nếu nó vẫn thu toàn bộ số tiền cũ, khoản chênh lệch cần được xử lý, không chỉnh lịch sử số tiền của nguồn cho khớp đơn mới.

Thay giỏ không tự sửa đơn đã tiếp nhận. Nếu khách muốn thêm/bớt hàng vượt luồng cho phép, cần quyết định thay đổi hoặc mua mới rõ ràng, kèm cách xử lý đường tiền đang mở. Không dùng mã yêu cầu cũ với số tiền mới để che thay đổi ý định.

## 9. Thông báo cho khách và hồ sơ hỗ trợ

### 9.1. Viết thông báo theo điều đã biết

| Cửa hàng đã biết | Thông báo phù hợp trong ca | Thông báo cần tránh |
|---|---|---|
| Đã tiếp nhận yêu cầu, lần cũ chưa rõ | “Yêu cầu thanh toán trước đang được kiểm tra. Chưa tạo lần trả tiền mới. Bạn có thể xem tiến độ tại đơn này.” | “Thanh toán thất bại, hãy trả lại ngay” |
| Được tiếp tục đúng lần cũ | “Tiếp tục lần thanh toán đang có cho 750.000 VND.” | “Thanh toán lại” nhưng âm thầm mở một đường khác |
| Đã thu đủ và đơn đang kiểm tra thực hiện | “Đã ghi nhận đủ 750.000 VND. Đang xác nhận điều kiện thực hiện đơn.” | “Chắc chắn giao” khi quyền hàng còn chưa rõ |
| Được phép mở lần mới sau kết luận cũ | “Lần trước đã được kết luận không thu theo hồ sơ kiểm tra. Bạn có thể trả 750.000 VND bằng lần mới.” | Xóa lần trước khỏi lịch sử để khách không còn tra được |
| Nhánh ngoại lệ có nguy cơ thu đôi | Giải thích cụ thể lần cũ chưa rõ, lần mới là một đường có thể thu thêm và cách xử lý tiền thừa; lấy xác nhận phù hợp | Chỉ ghi “thử lại an toàn” |
| Đã xác minh hai khoản thu thật | “Đã ghi nhận hai khoản 750.000 VND; đơn chỉ cần 750.000 VND. Khoản thừa 750.000 VND đang được xử lý theo hồ sơ.” | “Chỉ bị gửi thông báo hai lần” khi thực tế có hai khoản thu |
| Đã gửi hoàn, chưa có kết quả cuối | “Đã yêu cầu hoàn 750.000 VND, đang chờ kết quả.” | “Bạn đã nhận lại tiền” |
| Tiền đến cho đơn đã dừng | “Đã ghi nhận tiền cho đơn đã dừng; đang xử lý khoản tiền này. Đơn chưa được khôi phục.” | “Đã thanh toán nên đơn tự hoạt động lại” |

Thời gian xử lý, phí nếu có và kênh hỗ trợ phải theo chính sách đã xác nhận. Không đưa một con số thời gian phổ quát cho mọi phương thức hoặc coi việc qua mốc dự kiến là bằng chứng tiền không tồn tại.

### 9.2. Hồ sơ hỗ trợ phải giải thích được chuỗi quyết định

Nhân viên cần tra được đơn và phiên bản nghĩa vụ; từng yêu cầu được tiếp nhận; lần thử và đường tiền liên quan; căn cứ xác minh; khoản thu thật cùng phân bổ; các thay đổi số lượng/giá trị hợp lệ; quyền giữ/giao hiện tại; nghĩa vụ và lần thực hiện hoàn; điều gì đã báo cho khách.

Cần phân biệt ít nhất ba thời điểm: sự kiện xảy ra ở nguồn, cửa hàng biết sự kiện và quyết định nghiệp vụ được áp dụng. Tiền có thể thu trước hạn nhưng được biết sau khi đơn đã dừng theo chính sách; ba mốc này giúp giải thích kết quả thay vì âm thầm sửa lịch sử.

Chỉ thu thập dữ liệu cần thiết và dùng định danh/thông tin che phù hợp. Không yêu cầu khách gửi đầy đủ thông tin thẻ hay mã xác thực để chứng minh đã trả tiền. Thông tin khách gửi là đầu mối đối chiếu, không phải quyền ghi nhận tiền hoặc hoàn tiền tùy ý cho nhân viên.

## 10. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả nghiệp vụ | Cách sửa |
|---|---|---|
| Quá thời gian chờ trên trang là thất bại | Mời khách trả thêm khi lần cũ vẫn có thể thu | Tách mất phản hồi khỏi kết luận nguồn; tra cứu và giữ trạng thái chưa rõ |
| Mỗi lần bấm tạo một mã thu mới | Khách vô tình mở nhiều đường cho cùng phần tiền | Nhận diện cùng ý định/yêu cầu và kiểm điều kiện phát hành chung |
| Chỉ chống lặp trên nút ở một tab | Tab khác hoặc bản gửi lại vẫn tạo tác động | Nghiệm thu tính duy nhất tại điểm quyết định nghiệp vụ |
| Dùng cùng mã với nội dung thay đổi | Hồ sơ gốc bị ghi đè, khó biết khách đã xác nhận gì | Giữ nội dung đã tiếp nhận, trả xung đột, dùng luồng thay đổi hợp lệ |
| Có mã yêu cầu mới là được thu mới | Bỏ qua khoản cũ đang chờ hoặc đã đủ tiền | Kiểm lại nghĩa vụ, phân bổ và toàn bộ đường còn có thể thu |
| Cùng đơn là bỏ mọi khoản thu đến sau | Mất dấu lần thu thứ hai thật và tiền phải hoàn | Phân biệt bản tin lặp với nghiệp vụ thu riêng có bằng chứng |
| Cộng tiền đang chờ vào tiền đã nhận | Giao hàng khi chưa có bảo đảm theo chính sách | Chỉ cộng khoản thu đã xác minh và phân bổ phù hợp |
| Cho trả lại toàn bộ dù đã thu một phần | Thu lại phần nghĩa vụ đã được đáp ứng | Tính phần thiếu từ trạng thái hiện hành, rồi kiểm quyền mở đường mới |
| Đã gửi hủy nguồn là coi hết nguy cơ thu | Cam kết quá mức và bỏ sót tiền muộn | Theo dõi kết luận có căn cứ cùng mọi lệnh chưa rõ liên quan |
| Mỗi lần thử mới gia hạn hàng và mã giảm | Một ý định giữ tài nguyên vô hạn hoặc vượt quyền ưu đãi | Quản lý hạn và quyền độc lập; gia hạn cần quyết định được phép |
| Hoàn bằng cách xóa khoản thu thừa | Sổ tiền sai và không giải thích được khách đã bị trừ | Giữ khoản thu, lập nghĩa vụ hoàn đúng nguồn và theo dõi kết quả |
| Hoàn đang chờ thì mở một khoản hoàn mới không liên kết | Khách có thể nhận hai lần hoặc tổng nghĩa vụ tăng sai | Tra cứu lần cũ, quản lý các lần thực hiện của cùng nghĩa vụ |
| Thu ròng sau hủy thấp hơn tổng đầu đơn là thiếu tiền | Đòi khách trả lại phần đã được hoàn hợp lệ | Điều chỉnh nghĩa vụ theo hủy/trả đã chấp nhận và giữ lịch sử thu |
| Tiền đến là phục hồi đơn và giành lại tồn | Một sản phẩm cuối bị hứa cho hai khách | Tách xử lý tiền muộn khỏi quyết định nhận lại đơn và quyền hàng |

## 11. Tiêu chí nghiệm thu theo tiền, số lượng và quyền

Các tiêu chí sau dùng để thiết kế kiểm thử cho một chính sách cụ thể, không thay cho việc chốt chính sách còn thiếu.

| Mã | Cho trước | Khi | Kết quả cần quan sát |
|---|---|---|---|
| AC-01 | `YC-A` đã mở `TT-A` cho 750.000; khách không nhận phản hồi | Gửi lại đúng `YC-A` và nội dung | Trả đúng hồ sơ hiện có; không có lần thu/lần thử độc lập, giữ chỗ hoặc lượt mã mới |
| AC-02 | `YC-A` có nội dung đã tiếp nhận | Dùng lại mã với số tiền hoặc phương thức khác | Trả xung đột rõ; nội dung gốc và lịch sử không bị ghi đè |
| AC-03 | `TT-A` chưa rõ, chính sách mặc định thận trọng | Khách tạo mã yêu cầu mới để trả cùng phần tiền | Chưa mở đường thu mới chỉ vì khác mã; có trạng thái và trách nhiệm xác minh |
| AC-04 | Đường cũ đã không thu/đã dừng đủ căn cứ, đơn còn hiệu lực | Khách xác nhận lần mới | Chốt đúng một lần mới cho phần thiếu hiện hành, giữ nguyên giá/quyền ngoài thay đổi được phép |
| AC-05 | Đã thu 300.000 trên nghĩa vụ 750.000, không còn đường chưa rõ sau đối chiếu | Mở lần tiếp theo hợp lệ | Số tiền 450.000, không phải 750.000; lịch sử 300.000 còn truy được |
| AC-06 | Hai tab cùng thấy một phần tiền thiếu | Cùng yêu cầu mở đường mới trong nhánh mặc định | Chỉ quyết định phù hợp đầu tiên có hiệu lực; yêu cầu sau nhận kết quả/đánh giá lại trên trạng thái mới |
| AC-07 | Khoản thu cũ vừa được xác minh đủ trước lúc chốt lần mới | Yêu cầu mở lần mới được xét | Đọc lại tiền và không phát hành cho phần không còn thiếu; đơn chỉ có một hiệu lực xác nhận đủ tiền |
| AC-08 | Cùng khoản `THU-B` xuất hiện từ thông báo và tra cứu | Hai bằng chứng được áp dụng, kể cả đồng thời | Chỉ một khoản thu 750.000 và một tác động xác nhận tương ứng; vẫn lưu được hai bằng chứng |
| AC-09 | Có hai khoản thu thật riêng 750.000 cho một nghĩa vụ 750.000 | Cả hai được xác minh | `C=1.500.000`; phân bổ đáp ứng đơn 750.000; lập nghĩa vụ tiền thừa 750.000 đúng nguồn, không bỏ khoản sau |
| AC-10 | Nhánh AC-09 đã chọn phân bổ nguồn B, sau đó hủy một áo hợp lệ | Chấp nhận hủy theo giá đã chốt | `O=480.000`, tổng nghĩa vụ hoàn 1.020.000, tách thừa nguồn A 750.000 và hủy nguồn B 270.000 |
| AC-11 | Nghĩa vụ hoàn và một lần thực hiện đang chờ | Khách gửi lại yêu cầu hoặc mất phản hồi hoàn | Không tăng nghĩa vụ; tra cứu và theo dõi lần cũ; chưa báo đã hoàn thành |
| AC-12 | Khoản hoàn 270.000 đã hoàn tất | Cùng kết quả đến lặp | Chỉ `H=270.000` cho khoản ấy, không hoàn thêm hoặc tạo nợ giả cho phần đơn còn lại |
| AC-13 | Đơn đã dừng, tồn giải phóng và khách khác đã giữ hợp lệ | Tiền cũ đến muộn, khách bấm trả lại | Ghi tiền/nghĩa vụ xử lý, giữ đơn dừng, không thu thêm hoặc chiếm lại tồn; bản gửi lại không nhân nghĩa vụ |
| AC-14 | Chỉ có bằng chứng giữ hạn mức, chưa phải thu | Khách hỏi đã trả chưa hoặc yêu cầu hoàn | Phản ánh đúng loại quyền tiền; không ghi nhận khoản thu/hoàn giả; theo dõi xử lý phần giữ theo chính sách nguồn |
| AC-15 | Khách gửi ảnh giao dịch nhưng nguồn chưa khớp được liên kết | Nhân viên xử lý yêu cầu trả lại | Dùng ảnh làm đầu mối đối chiếu, không tự tăng tiền hoặc yêu cầu khách trả thêm chỉ để đóng hồ sơ |
| AC-16 | Hạn hàng/ưu đãi không được tự gia hạn | Khách mở lại trang hoặc thử phương thức mới | Hạn và số lượt không đổi ngoài quyết định gia hạn hợp lệ; kết quả hết hạn được xử lý đúng phạm vi |

Cần quan sát cả sổ tiền, số lượng giữ/giao/hủy, hồ sơ ưu đãi và thông báo cho khách. Kiểm tra một thông báo “thành công” mà không nhìn số lần thu và tác động kho chưa đủ để kết luận PASS.

## 12. Bài thực hành

Bốn bài độc lập. Không cộng tiền hoặc nối trạng thái giữa các bài. Hãy nêu căn cứ quyết định và kết quả quan sát được trước khi xem gợi ý.

### Bài 1. Ba yêu cầu sau một lần mất phản hồi

Đơn `BT-01` có nghĩa vụ 750.000 VND, giữ hàng còn hiệu lực. `YC-1` đã mở `TT-1` cho toàn bộ 750.000. Kết quả `TT-1` chưa rõ; chưa có khoản thu được xác minh. Chính sách mặc định không mở thêm đường cho cùng phần tiền khi lần cũ chưa rõ.

Ba tình huống độc lập:

1. Khách gửi lại `YC-1`, đúng số tiền, đơn và phương thức cũ.
2. Khách dùng `YC-1` nhưng đổi số tiền thành 700.000 và phương thức khác.
3. Khách dùng mã mới `YC-2` để trả 750.000, trong khi `TT-1` vẫn chưa rõ.

Yêu cầu: quyết định cho từng tình huống; liệt kê hồ sơ nào được giữ/tạo và những tác động không được xảy ra. Viết một thông báo khách phù hợp cho tình huống 3 và chỉ rõ bằng chứng còn cần trước khi cho mở lần mới theo chính sách mặc định.

### Bài 2. Đã thu một phần rồi muốn trả lại

Đơn `BT-02` gồm 3 sổ, giá 100.000/sổ và 1 cốc giá 200.000. Giảm 50.000 đã phân bổ 30.000 cho dòng sổ, 20.000 cho cốc; phí giao 20.000. Giá và phân bổ giữ nguyên khi hủy một sổ, phí không hoàn nếu còn giao phần khác.

Đã thu `THU-1` 200.000, phân bổ vào đơn. Một lần thử `TT-2` cho phần còn lại đang chưa rõ. Khách muốn bấm trả lại toàn bộ. Sau đối chiếu, đường `TT-2` được kết luận không thu và đã đóng đủ căn cứ, đơn vẫn hợp lệ. Khách xác nhận một lần mới và khoản thu của lần mới được xác minh đầy đủ. Tiếp theo, trước khi kho nhận xử lý, cửa hàng chấp nhận hủy một sổ. Chưa có khoản hoàn nào hoàn tất.

Yêu cầu: tính tổng phải trả ban đầu; số thiếu và hành động khi `TT-2` còn chưa rõ; số được mở ở lần mới; `O`, `C`, `H`, `Q`, `P`, `X` sau hủy một sổ. Viết hai tiêu chí nghiệm thu chống thu lại phần đã trả và chống tạo nợ giả sau hoàn.

### Bài 3. Hai khoản thu thật và hai lý do hoàn

Đơn `BT-03` có 2 bình nước giá 240.000/bình, 1 túi đựng giá 120.000. Giảm 60.000 phân bổ theo tỷ trọng tiền hàng; phí giao 30.000. Khi hủy một bình hợp lệ, giữ nguyên ưu đãi, phí không hoàn vì vẫn giao phần còn lại.

Trong một nhánh ngoại lệ đã được phê duyệt, hai nguồn A và B đều thu toàn bộ số tiền phải trả. Nguồn B được phân bổ đáp ứng đơn; nguồn A là tiền thừa. Cả hai khoản thu là thật, mỗi khoản có định danh riêng. Khách hủy một bình trước khi kho nhận, được chấp nhận. Hoàn thừa từ A đang chờ; hoàn do hủy bình từ B cũng đang chờ. Sau đó cả hai hoàn hoàn tất và các thông báo thu/hoàn đều được gửi lại.

Yêu cầu: tính tổng đơn, giá thực trả một bình, từng nghĩa vụ hoàn và sổ `O`, `C`, `H`, `Q`, `P`, `X` trước/sau hoàn hoàn tất. Giải thích vì sao không bỏ khoản A dưới nhãn trùng, không gộp toàn bộ hoàn vào một khoản thu và không yêu cầu khách trả lại sau hủy.

### Bài 4. Bấm trả lại khi sản phẩm cuối đã thuộc quyền khách khác

Đơn `BT-04` giữ sản phẩm cuối giá 190.000, phí 20.000. Lần thử A chưa rõ khi hết hạn. Theo chính sách đã chốt, quyết định dừng được áp dụng hợp lệ, quyền giữ đã giải phóng một lần và khách khác đã giữ sản phẩm. Với đơn dừng trước giao, mọi tiền đã thu cho đơn phải được hoàn toàn bộ, gồm phí.

Khách cũ bấm trả lại. Cùng lúc đó, nguồn xác nhận A đã thu thật 210.000. Xét hai biến thể độc lập:

- (a) Không có đường thu nào khác được mở.
- (b) Một đường B đã vô tình thu thêm thật 210.000 trước khi phát hiện sự cố. B không phải bản thông báo lặp của A.

Yêu cầu: quyết định về đơn cũ, quyền hàng, tiền và hành động trả lại cho từng biến thể. Tính `O`, `C`, `H`, `Q`, `P`, `X` khi chưa hoàn gì. Nêu tác động của bản thông báo A được gửi lại và điều kiện phải xét nếu khách thực sự muốn mua mới.

## 13. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án Bài 1</summary>

### 13.1. Bài 1

1. Trả hồ sơ `TT-1` và trạng thái đang kiểm tra của `YC-1`. Không phát hành `TT-1B`, không tạo đơn/giữ chỗ/lượt mã mới. Chưa có khoản thu được xác minh nên không ghi tiền chỉ từ bản gửi lại.
2. Đây là xung đột nội dung trên cùng mã, không phải bản truyền lại hợp lệ. Không ghi đè số tiền/phương thức của `YC-1`, không phát hành đường mới từ nội dung đã đổi. Giữ dấu vết xung đột và hướng khách qua yêu cầu thay đổi hợp lệ nếu có.
3. Khác mã không vượt qua chính sách. Chưa mở thêm đường 750.000 khi `TT-1` vẫn có thể thu. Có thể tạo hồ sơ theo dõi yêu cầu kiểm tra theo thiết kế, nhưng hồ sơ đó không được ngầm mang hiệu lực phát hành thu mới.

Thông báo mẫu: “Lần thanh toán trước của đơn BT-01 đang được kiểm tra. Chưa tạo lần trả tiền mới để tránh thu thêm khi kết quả cũ chưa rõ. Bạn có thể xem tiến độ tại đơn này.” Không nói chắc khách chưa bị trừ tiền.

Trước khi mở mới theo nhánh mặc định cần căn cứ kết luận/dừng đường cũ trong phạm vi cam kết, bao gồm lệnh liên quan chưa rõ; kiểm lại các khoản thu mới nhất, số thiếu, hiệu lực đơn/quyền hàng và yêu cầu hợp lệ của khách. Chỉ quá thời gian chờ trang không đáp ứng điều kiện đó.

</details>

<details>
<summary>Mở đáp án Bài 2</summary>

### 13.2. Bài 2

- Tổng hàng trước giảm: `3 × 100.000 + 200.000 = 500.000`.
- Sau giảm: `500.000 − 50.000 = 450.000`; cộng phí 20.000, `O` ban đầu bằng **470.000**.
- Mỗi sổ sau giảm là `(300.000 − 30.000) / 3 = 90.000`; cốc sau giảm 180.000.
- Đã thu và phân bổ 200.000 nên thiếu 270.000. Khi `TT-2` chưa rõ, không mở thêm 270.000 trong nhánh mặc định và càng không mở lại toàn bộ 470.000. Tiếp tục xác minh `TT-2`.
- Khi `TT-2` đã không thu/đã đóng đủ căn cứ, kiểm lại đơn và tiền; lần mới hợp lệ chỉ cho **270.000**. Sau thu, tổng `C=470.000`, không phải 670.000 hoặc 940.000.
- Hủy một sổ hợp lệ làm phát sinh quyền hoàn **90.000**. Phần giữ lại gồm hai sổ 180.000, cốc 180.000 và phí 20.000, tổng **380.000**.

Sổ sau hủy, chưa hoàn xong: `O=380.000`, `C=470.000`, `H=0`, `Q=90.000`, `P=380.000`, `X=0`, thiếu 0. Sau hoàn 90.000 thành công thì `H=90.000`, `Q=0`, `P=380.000`; không lấy tổng cũ 470.000 trừ thu ròng 380.000 để đòi khách thêm 90.000.

Hai tiêu chí mẫu:

1. Cho trước đã thu 200.000 và đường 270.000 cũ đã đóng đủ căn cứ, khi khách xác nhận lần mới trên đơn vẫn hợp lệ thì số phát hành là 270.000, chỉ một lần, không thu lại phần 200.000.
2. Cho trước hủy một sổ được chấp nhận theo giá 90.000 và hoàn đã hoàn tất, khi khách mở lại trang trả tiền thì đơn còn lại đủ 380.000, không được mời trả thêm 90.000; bản hoàn lặp không tăng `H`.

</details>

<details>
<summary>Mở đáp án Bài 3</summary>

### 13.3. Bài 3

Tổng tiền hàng là `480.000 + 120.000 = 600.000`. Giảm phân bổ cho hai bình là `60.000 × 480.000 / 600.000 = 48.000`, cho túi 12.000. Hai bình thực trả 432.000, mỗi bình **216.000**; túi thực trả 108.000. Cộng phí 30.000, tổng đơn là **570.000**.

Hai khoản thu thật tạo `C=1.140.000`. Trước hủy, nguồn B đáp ứng 570.000, nguồn A có nghĩa vụ hoàn tiền thừa 570.000. Sau hủy một bình:

- `O=570.000 − 216.000 = 354.000`.
- Hoàn tiền thừa A: 570.000.
- Hoàn hủy bình từ B: 216.000.
- Tổng nghĩa vụ chưa hoàn: `Q=786.000`.

| Mốc | O | C | H | Q | P | X |
|---|---:|---:|---:|---:|---:|---:|
| Đã thu hai khoản, chưa hủy, chưa hoàn | 570.000 | 1.140.000 | 0 | 570.000 | 570.000 | 0 |
| Đã hủy một bình, hai hoàn đang chờ | 354.000 | 1.140.000 | 0 | 786.000 | 354.000 | 0 |
| Cả hai hoàn hoàn tất | 354.000 | 1.140.000 | 786.000 | 0 | 354.000 | 0 |

Phần giữ lại là một bình 216.000, túi 108.000 và phí 30.000, khớp 354.000. Bản thông báo lặp không đổi bất kỳ tổng nào. Mỗi khoản thu có định danh và bằng chứng riêng nên không được bỏ A; cùng đơn và cùng số tiền không làm hai khoản thật thành một.

Không hoàn 786.000 trên một khoản thu 570.000. Phân bổ hoàn theo nguồn giữ đúng căn cứ và giới hạn của từng khoản: A hoàn 570.000, B hoàn 216.000. Không đòi khách trả thêm vì phần đơn sau hủy đã được đáp ứng đúng 354.000. Tiền đang chờ hoàn vẫn thuộc quyền phải trả khách, không được dùng bán thêm hàng ngoài quyết định của khách.

</details>

<details>
<summary>Mở đáp án Bài 4</summary>

### 13.4. Bài 4

Đơn cũ vẫn dừng ở cả hai biến thể. Sản phẩm cuối không bị giành lại từ khách đang có quyền hợp lệ. Hành động bấm lại nhận kết quả của hồ sơ đang xử lý; không mở thu mới cho đơn dừng và không tạo thêm giữ chỗ.

| Biến thể, chưa hoàn gì | O | C | H | Q | P | X | Kết quả |
|---|---:|---:|---:|---:|---:|---:|---|
| (a) Chỉ A thu thật | 0 | 210.000 | 0 | 210.000 | 0 | 0 | Một nghĩa vụ hoàn toàn bộ 210.000 từ A |
| (b) A và B đều thu thật | 0 | 420.000 | 0 | 420.000 | 0 | 0 | Hai nguồn phải xử lý, mỗi nguồn 210.000; ghi nhận sự cố phát hành/thu thêm |

Thông báo A gửi lại không tăng `C`, không tăng `Q` và không mở thêm lần hoàn. Ở biến thể (b), B là khoản thật độc lập nên không được bỏ như thông báo lặp. Hồ sơ phải cho thấy cả sự cố và tiến độ trả đúng tiền cho khách.

Nếu khách muốn mua mới, cần xác nhận ý định, kiểm tra tồn có thể bán, giá, ưu đãi, hạn và điều kiện hiện tại; lúc này sản phẩm cuối đã thuộc quyền khách khác nên không được xác nhận một đơn mới có hàng chỉ vì hồ sơ cũ có tiền. Không tự chuyển khoản phải hoàn sang mua mới khi chưa có cơ sở được phép và xác nhận phù hợp.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao cùng mã yêu cầu với số tiền mới không phải là bản gửi lại hợp lệ, còn mã mới cũng chưa đủ để được thu mới?
2. Vì sao số còn thiếu đã xác minh và số tiền được phép phát hành ở lần tiếp theo có thể khác nhau?
3. Chỉ gửi yêu cầu hủy đường cũ khác gì có căn cứ kết luận đường cũ đã dừng trong phạm vi chính sách?
4. Nếu đã đủ tiền từ nguồn B nhưng nguồn A còn chưa rõ, vì sao chưa thể coi mọi công việc thanh toán đã kết thúc?
5. Hoàn một phần hợp lệ có làm phần đơn còn lại thiếu tiền chỉ vì thu ròng thấp hơn tổng gốc không?
6. Khi đơn đã dừng và tiền cũ đến muộn, vì sao quyền hoàn tiền và quyền mua sản phẩm cuối phải được giải quyết riêng?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Cùng mã phải giữ đúng nội dung đã tiếp nhận; đổi số tiền, tiền tệ hay phương thức là xung đột cần luồng thay đổi rõ ràng. Mã mới chỉ nhận diện một yêu cầu khác, không vượt qua việc kiểm tra nghĩa vụ đã đủ, đường cũ còn khả năng thu hoặc quyền hàng đã hết.
2. Phép tính số thiếu chỉ dùng phần thu đã phân bổ hợp lệ. Đường cũ chưa rõ có thể còn thu đúng phần thiếu ấy, nên chính sách thận trọng chưa cho phát hành thêm dù số thiếu vẫn dương. Phải qua cả cửa tiền, cửa đường cũ và quyền thực hiện.
3. Gửi yêu cầu chỉ chứng minh phía bán đã đề nghị dừng; nguồn có thể chưa xử lý hoặc khoản thu đã xảy ra. Kết luận dừng cần bằng chứng, đối tượng và phạm vi bảo đảm đủ theo hợp đồng. Không lấy một phản hồi tiếp nhận hay khoảng chờ để cam kết chắc chắn không thu thêm.
4. Đơn có thể đã được đáp ứng đủ nhưng A vẫn có thể phát sinh một khoản thật nữa. Không mời khách trả tiếp; vẫn theo dõi A, ghi đủ khoản đến muộn và lập nghĩa vụ tiền thừa đúng nguồn khi có căn cứ. Đủ tiền cho đơn không xóa trách nhiệm với đường còn mở.
5. Không. Giá trị được giữ lại O đã giảm theo hủy/trả được chấp nhận; tiền hoàn chuyển từ Q sang H khi hoàn tất. Phần P còn lại cần đối chiếu với O mới, không so thu ròng với tổng gốc để tạo khoản nợ giả cho khách.
6. Tiền thật tạo trách nhiệm ghi nhận và giải quyết quyền nhận lại theo chính sách, nhưng không tự phục hồi quyền hàng đã nhả. Sản phẩm cuối có thể đã thuộc khách khác; mua mới phải kiểm tồn và lấy quyết định phù hợp, không chiếm hàng hoặc tự chuyển tiền phải hoàn sang đơn khác.

</details>

## 15. Checklist nghiệm thu

- [ ] Phân loại được bản gửi lại, tiếp tục lần cũ và mở lần mới từ nội dung đã tiếp nhận, không chỉ từ số lần bấm.
- [ ] Kiểm thử cùng mã/cùng nội dung trả cùng hồ sơ; cùng mã/khác nội dung trả xung đột, không ghi đè yêu cầu gốc.
- [ ] Chốt bằng chứng kết luận thu, không thu hoặc còn chưa rõ cho mọi đường liên quan; lỗi trang không tự trở thành thất bại tài chính.
- [ ] Tính số thiếu từ O và P hiện hành; tiền chưa rõ không được cộng vào đã thu hoặc bỏ khỏi danh sách phơi nhiễm.
- [ ] Chính sách thận trọng chặn đường mới cùng phần tiền khi đường cũ chưa rõ; ngoại lệ có phạm vi, xác nhận và trách nhiệm hoàn thừa rõ ràng.
- [ ] Kiểm thử hai tab và thu cũ cạnh tranh phát hành mới; mỗi quyết định được phép chỉ tạo một lần phát hành theo trạng thái tại điểm chốt.
- [ ] Đối chiếu từng khoản thu thật duy nhất và nguồn phân bổ; hai khoản thật cùng tiền/cùng đơn vẫn được ghi đủ, tin lặp không cộng thêm.
- [ ] Đối chiếu C = H + Q + P + X trong phạm vi ca và từng nghĩa vụ hoàn; không phân một đồng vừa đáp ứng đơn vừa phải trả lại.
- [ ] Hủy một đơn vị dùng giá thực trả đã phân bổ và đúng chính sách phí; hoàn hợp lệ không tạo nợ giả cho phần còn giữ.
- [ ] Hoàn đang chờ hoặc mất phản hồi được tra cứu theo hồ sơ cũ; không tăng nghĩa vụ hoặc hoàn độc lập lần hai chỉ vì yêu cầu lặp.
- [ ] Thử tiền đến sau dừng và sản phẩm cuối đã có người giữ; ghi tiền/quyền hoàn mà không mở lại thu, giữ hàng hoặc giao cho đơn cũ.
- [ ] Kiểm tra lời mời trả tiếp, thông báo thu/hoàn và hồ sơ hỗ trợ khớp mức bằng chứng; không tự gia hạn hàng, dùng thêm ưu đãi hay yêu cầu dữ liệu thẻ nhạy cảm.

## 16. Chốt một phương án có thể bàn giao


Một phương án xử lý trả tiền lại cần làm rõ ý nghĩa từng hành động trên màn hình; phạm vi nhận diện yêu cầu và nghiệp vụ thu; chính sách đối với đường chưa rõ; căn cứ cho phép mở lần mới; cách tính số thiếu theo từng phiên nghĩa vụ; và cách xử lý mọi khoản thu thật đến sau.

Phần nghiệm thu phải kiểm tra cùng lúc tiền, quyền hàng và quyền khách. Một đơn không sinh bản sao nhưng khách bị thu hai lần mà không có hồ sơ hoàn vẫn chưa đúng. Một sổ tiền không cộng trùng nhưng kho giao hai lần cũng chưa đúng. Khi tiền đến sau hủy, giữ được cả sự thật đã thu và sự thật không còn quyền hàng mới giúp cửa hàng giải quyết đúng thay vì buộc khách trả giá cho khoảng mù của hệ thống.

Kết quả mong muốn là mỗi yêu cầu có kết luận truy được, nghĩa vụ chỉ được đáp ứng đúng mức, tiền thừa không biến mất, và mọi lời mời trả tiếp đều dựa trên số thiếu cùng quyền thực hiện hiện tại.

## 17. Tài liệu tham khảo

Các tài liệu dưới đây dùng để tra ý nghĩa và giới hạn của cơ chế tại một nhà cung cấp cụ thể. Chúng không thay cho chính sách giữ hàng, hủy, phân bổ ưu đãi hoặc chấp nhận rủi ro của cửa hàng trong bài.

1. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra phạm vi nhận diện bản gửi lại, nội dung yêu cầu không khớp và thời gian lưu kết quả; không suy một khóa yêu cầu bảo vệ được toàn bộ quyền hàng hay mọi khoản thu.
2. [Stripe Docs — The Payment Intents API](https://docs.stripe.com/payments/payment-intents): Tra cách theo dõi một quá trình trả tiền bị gián đoạn, liên kết với giỏ/phiên mua và tiếp tục hồ sơ hiện có thay vì tự tạo quá trình độc lập khi khách quay lại.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra khác biệt giữa hủy và hoàn, hoàn một phần, giới hạn tổng hoàn theo khoản thu, nguồn nhận hoàn và trạng thái chưa hoàn tất để giữ đúng nghĩa vụ trả khách.
