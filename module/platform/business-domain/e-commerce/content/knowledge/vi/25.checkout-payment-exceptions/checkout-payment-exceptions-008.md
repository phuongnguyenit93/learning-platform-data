# Xác định thời điểm cần đối chiếu trước khi kết luận đơn chưa được trả tiền

> **Trọng tâm bài học:** Xác định những cửa phải đối chiếu trước khi nhắc trả, thu lại hoặc xử lý hàng, rồi giới hạn kết luận theo đúng nghĩa vụ, nguồn và mốc đã kiểm. **Nguyên tắc cốt lõi:** Chưa thấy tiền không chứng minh chưa thu; biết tiền không tự tạo quyền giao, gia hạn giữ hàng hoặc xóa nghĩa vụ hoàn.

## Mục tiêu học tập

- Phân biệt thiếu bằng chứng, chưa rõ kết quả và đã xác minh không thu theo phạm vi từng lần thử.
- Thiết kế mốc kiểm tra, nguồn, người phụ trách và hành động bị chặn trước một kết luận chưa trả.
- Tính phần còn thiếu, giá trị được giữ và quyền hoàn theo dòng đơn cùng các khoản thu đã phân bổ.
- Kiểm chứng thu hộ, phí và tiền đối tác chuyển không tạo nợ giả hoặc lần khách trả thứ hai.
- Viết tiêu chí nghiệm thu cho bằng chứng lặp, tiền đến sau hết hạn và quyết định cạnh tranh trên sản phẩm cuối.

## 1. Không thấy tiền trên đơn chưa chứng minh khách chưa trả

Khách hoàn tất thao tác trên ứng dụng ngân hàng nhưng trang mua hàng báo lỗi. Nhân viên mở đơn, thấy nhãn “chờ thanh toán” và gửi yêu cầu trả lại. Vài phút sau, cửa hàng nhận được hai khoản thu thật cho cùng một nghĩa vụ. Sai sót không nằm ở câu chữ trên màn hình cuối, mà ở quyết định đòi tiền được đưa ra trước khi khoảng trống bằng chứng được làm rõ.

Một tình huống khác: đơn thu hộ đã giao, đối tác chưa chuyển tiền về cửa hàng. Nếu lấy số tiền về tài khoản cửa hàng làm căn cứ duy nhất, nhân viên có thể yêu cầu khách trả lần nữa dù khách đã giao tiền cho người thu hộ. Đối chiếu với khách và đối soát công nợ đối tác trả lời hai câu hỏi khác nhau.

Trong bài này, **đối chiếu thanh toán** là hoạt động so khớp nghĩa vụ của đơn, các lần thử, giao dịch thực tế và bằng chứng từ nguồn có thẩm quyền để đưa ra một quyết định cụ thể. Đó có thể là kiểm tra ngay một giao dịch khi mất phản hồi, hoặc rà soát một nhóm hồ sơ tới hạn. Không cần chờ tới kỳ đối soát chuyển tiền mới được xác minh một khoản khách đã trả.

BA cần xác định **đối chiếu trước hành động nào, bằng nguồn nào, trong phạm vi nào và tới thời điểm nào**, thay vì chỉ thêm một tác vụ “đối soát cuối ngày”. Những hành động có thể làm khách chịu thiệt phải có điều kiện riêng: yêu cầu trả lại, gửi nhắc nợ, hủy do thiếu tiền, nhả hàng, mở lần thu mới hoặc cho phép giao.

Bài học tập trung vào phân tích quyền và tiêu chí nghiệm thu của thương mại điện tử, không hướng dẫn triển khai kết nối ngân hàng. Các mốc, chính sách và cửa hàng minh họa đều là dữ kiện giả định; không phải thời hạn chung của mọi nhà cung cấp.

## 2. Tách câu hỏi về tiền khỏi câu hỏi về quyền thực hiện

### 2.1. Những đối tượng phải giữ riêng

| Đối tượng | Câu hỏi được trả lời | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Giỏ đã được chấp nhận và nghĩa vụ đơn | Khách phải trả bao nhiêu, cho những dòng và số lượng nào, theo giá nào? | Khách đã bị thu tiền hay chưa |
| Lần thử trả tiền | Khách đã mở hoặc tiếp tục quá trình nào? | Mỗi lần thử đều tạo một khoản thu |
| Giao dịch giữ hạn mức | Nguồn đang giữ quyền thu bao nhiêu? | Cửa hàng đã thu được đúng số tiền ấy |
| Khoản thu thực tế | Khoản tiền nào đã được xác minh là đã thu theo hợp đồng phương thức? | Đơn còn quyền giữ hàng hoặc đủ điều kiện giao |
| Bản tin, trang quay về hoặc kết quả tra cứu | Cửa hàng được báo điều gì và khi nào? | Mỗi bản tin là một khoản tiền mới; thứ tự nhận là thứ tự nghiệp vụ |
| Quyết định nhận, dừng hoặc hủy đơn | Phần cam kết thực hiện nào đang có hiệu lực? | Không còn tiền cần xử lý sau khi đơn đóng |
| Nghĩa vụ hoàn và lần thực hiện hoàn | Khách có quyền nhận lại bao nhiêu; đã hoàn thật bao nhiêu? | Gửi lệnh hoàn đồng nghĩa khách đã nhận tiền |
| Chứng cứ thu hộ và đối soát đối tác | Khách đã trả người thu hộ chưa; đối tác còn phải chuyển bao nhiêu? | Đối tác chưa chuyển nghĩa là khách chưa trả |

“Chưa có khoản thu được chấp nhận cho phần còn thiếu của đơn tại thời điểm kiểm tra” là một kết luận có phạm vi. “Khách chắc chắn chưa bao giờ trả” là một khẳng định rộng hơn rất nhiều. Kết quả tra cứu một lần thử không đại diện cho mọi lần thử hoặc mọi phương thức mà đơn từng cho phép.

### 2.2. Trạng thái tri thức khác trạng thái kinh tế

BA nên mô tả ít nhất các kết quả sau bằng ngôn ngữ nghiệp vụ rõ ràng:

- **Chưa có chứng cứ đã thu:** phía cửa hàng chưa có đủ căn cứ; có thể thực sự chưa thu, cũng có thể thiếu thông tin.
- **Đang xử lý hoặc chưa rõ kết quả:** một quá trình còn có thể sinh kết quả; không được tự coi là thất bại vì hết thời gian chờ của màn hình.
- **Đã xác minh không thu cho một lần thử:** nguồn có thẩm quyền kết luận lần thử cụ thể không tạo khoản thu theo phạm vi cam kết của nguồn.
- **Đã thu một phần hoặc đủ:** đã có các khoản thu hợp lệ được phân bổ cho nghĩa vụ tương ứng, sau khi loại tác động lặp.
- **Có tiền nhưng chưa gán đúng nghĩa vụ:** đã nhận diện được tiền thật nhưng thiếu hoặc mâu thuẫn liên kết; không tùy tiện gán cho đơn có cùng số tiền.
- **Đã thu thừa hoặc có nghĩa vụ phải trả khách:** phải giải quyết tiền, không lấy việc đủ tiền làm lý do bỏ qua phần dư.

Những trạng thái này có thể cùng tồn tại ở các lớp khác nhau. Đơn đã đủ tiền từ lần thử B vẫn có lần thử A đang chờ kết luận. Đơn đã hủy vẫn có khoản thu tới muộn và nghĩa vụ hoàn chưa kết thúc.

## 3. Những thời điểm bắt buộc phải đối chiếu

Không phải mọi lượt xem đơn đều cần mở một cuộc kiểm tra thủ công. Tuy nhiên, trước một hành động mới có tác động tiền hoặc quyền hàng, hệ thống phải biết bằng chứng hiện có còn đủ dùng hay không.

| Dấu hiệu hoặc thời điểm | Câu hỏi cần đối chiếu trước | Hành động không được tự thực hiện từ nhãn “chờ” |
|---|---|---|
| Khách báo đã trả, đơn chưa ghi nhận | Có đúng khoản thu, đúng nguồn và đúng nghĩa vụ không? | Gửi nhắc nợ hoặc mời trả lại ngay |
| Mất phản hồi sau thao tác thanh toán | Lệnh cũ được nhận, đang xử lý, chỉ giữ hạn mức hay đã thu? | Mở một lần thu độc lập cho toàn bộ tổng đơn |
| Khách đóng tab hoặc không quay về | Có đường bằng chứng độc lập với trình duyệt chưa? | Đánh dấu bỏ đơn, phủ nhận khoản tiền vì thiếu trang cảm ơn |
| Tới mốc cần nhắc trả hoặc gắn quá hạn | Mọi lần thử và khoản thu liên quan đã được kiểm tra trong phạm vi cần thiết chưa? | Tự kết luận khách còn nợ theo nhãn cũ |
| Sắp kết thúc quyền giữ hàng | Quyết định tiếp tục hoặc dừng dựa trên bằng chứng nào; ai thắng nếu cùng lúc có tiền? | Nhả quyền đã chuyển sang đơn được chấp nhận, hoặc giữ vô hạn mà không có chính sách |
| Đổi phương thức, mở lần thử mới | Đường cũ còn khả năng thu không; phần còn thiếu hiện tại bao nhiêu? | Thu lại phần đã được đáp ứng |
| Kết quả trái chiều hoặc khác số tiền | Cùng khoản, khác lần thử hay nghiệp vụ mới như đảo thu? | Cho thông báo nhận cuối ghi đè toàn bộ tiền |
| Có thu một phần, hủy hoặc trả một phần | Nghĩa vụ hiện hành và phân bổ từng dòng đã thay đổi thế nào? | Lấy tổng gốc trừ tiền ròng rồi tự tạo nợ |
| Có tiền chưa khớp đơn | Liên kết nào đủ thẩm quyền để gán tiền? | Gán theo gần giờ hoặc trùng số tiền |
| Đơn thu hộ đã giao nhưng tiền chưa về cửa hàng | Đã có chứng cứ khách trả; kỳ chuyển tiền và phí đối tác ra sao? | Đòi khách trả thay công nợ đối tác |
| Chuẩn bị kết luận vận hành “chưa trả” | Bằng chứng nào hỗ trợ kết luận, kiểm tra đến mốc nào và còn khoảng trống nào? | Đóng hồ sơ tra soát chỉ để báo cáo hết đơn chờ |

Đối chiếu trước nhắc trả không nhất thiết giống đối chiếu trước cho giao. Một kết quả “chưa rõ” đủ để chặn nhắc trả không an toàn, nhưng chưa đủ để cấp quyền giao của đơn trả trước. Cần nêu rõ hành động đang được quyết định, không dùng một trạng thái chung cho mọi cửa.

## 4. Thiết kế mốc kiểm tra theo rủi ro và hợp đồng phương thức

### 4.1. Không dùng một khoảng chờ chung cho mọi nguồn

BA cần hỏi nhóm nghiệp vụ và bên cung cấp dữ liệu về:

1. Trạng thái nào là chỉ tiếp nhận, đang xử lý, giữ hạn mức, đã thu hoặc không thu xác định đối với từng phương thức.
2. Nguồn nào có thể trả lời từng câu hỏi; bản tin tự động, tra cứu hoặc dữ liệu đối soát bao phủ những giao dịch nào.
3. Thời gian xử lý thông thường và cửa sổ ngoại lệ đã thỏa thuận; không biến con số thống kê thành bảo đảm kết quả cuối.
4. Sau khi trả về “không tìm thấy”, có thể phát sinh bản ghi muộn hay không; tra cứu sai môi trường hoặc sai mã có bị hiểu thành không thu không.
5. Khi phải dừng chờ quyền hàng, tiền chưa rõ được tiếp tục xử lý thế nào, ai chịu trách nhiệm và khách được biết gì.
6. Khi cho phép thử lại trước kết luận cũ, rủi ro hai khoản thu thật được phê duyệt ra sao và tiền thừa sẽ được xử lý theo nguồn nào.

Không có con số “đợi năm phút là chắc chắn chưa trả” áp dụng cho tất cả cửa hàng. Hạn màn hình, hạn nguồn, hạn giữ chỗ, hạn ưu đãi và kỳ đối soát là các mốc khác nhau dù có thể tình cờ cùng giờ.

### 4.2. Một hồ sơ chờ phải có cửa kiểm tra tiếp theo

Một yêu cầu được chuyển sang “đang xác minh” cần kèm:

| Nội dung | Ví dụ về ý nghĩa, không phải cấu hình bắt buộc |
|---|---|
| Lý do kiểm tra | Mất phản hồi của lần thử TRY-2 sau khi khách xác nhận |
| Quyết định đang bị chặn | Chưa phát hành yêu cầu trả thêm; chưa cho giao trả trước |
| Nguồn và phạm vi phải kiểm | TRY-2 trong đúng tài khoản nhận; kiểm thêm lần thử cũ chưa kết luận |
| Mốc kiểm tra kế tiếp | Theo thời gian phản hồi đã thỏa thuận hoặc ngay khi có bằng chứng mới |
| Mốc quyền hàng có thể hết | Giữ chỗ tới thời điểm công bố, không tự kéo dài bởi hồ sơ tra soát |
| Chủ thể chịu trách nhiệm | Tác vụ tự động hoặc nhóm vận hành có thẩm quyền và đường chuyển xử lý |
| Điều kiện đóng hồ sơ | Có kết luận đủ căn cứ hoặc chuyển sang ngoại lệ xác định rõ; không phải chỉ hết bộ đếm |
| Thông tin cho khách | Chưa cần trả lại; nơi xem kết quả và thời điểm cập nhật tiếp theo đã cam kết được |

Có thể kiểm tra sớm khi thấy bất thường, không phải đợi tới hạn. Nhưng việc chưa có kết quả ở một lần kiểm tra sớm cũng không cho phép bỏ qua các lần kiểm tra bắt buộc trước hành động tiếp theo.

### 4.3. Hai thời hạn không được gia hạn ngầm cho nhau

Giữ hồ sơ tiền mở không đồng nghĩa tiếp tục giữ sản phẩm cuối. Nếu cửa hàng dừng quyền hàng khi chưa rõ tiền, cần chốt quyết định dừng trên hiện trạng, nhả đúng quyền còn lại và tiếp tục tra soát khoản thu. Nếu tiền xuất hiện sau đó, giải quyết theo luồng thu sau dừng, không lấy lại hàng từ người mua khác.

Ngược lại, nếu doanh nghiệp bảo đảm chờ thêm để nhận tiền chậm, phải có chính sách bảo vệ hàng và ưu đãi trong khoảng ấy. Không thể vừa tuyên bố hàng đã nhả ở phút thứ hai mươi, vừa hứa mọi khoản thu có mốc nguồn trước phút ấy đều chắc chắn được giao.

## 5. Hồ sơ bằng chứng trước một kết luận chưa trả

### 5.1. Kiểm tra sự tồn tại và kiểm tra liên kết là hai việc khác nhau

Một kết quả đối chiếu có giá trị cần xác định được:

- Đúng bên thu, tài khoản nhận, kênh và môi trường của giao dịch đang xét.
- Đúng loại nghiệp vụ: giữ hạn mức, thu, hoàn, đảo thu hay chuyển tiền đối tác.
- Đúng định danh lần thử, khoản thu và liên kết tới nghĩa vụ; có phạm vi danh tính để không gộp nhầm giữa các nguồn.
- Đúng tiền tệ và số tiền; số tiền giống tổng đơn không thay được liên kết.
- Ý nghĩa và mức cuối của trạng thái theo hợp đồng phương thức, không theo một từ “success” đứng riêng.
- Thời điểm nguồn phát sinh, thời điểm cửa hàng nhận và thời điểm áp dụng quyết định.
- Các bản tin hoặc truy vấn trước đó đã mô tả cùng nghiệp vụ hay một nghiệp vụ khác.
- Phạm vi dữ liệu được kiểm: một lần thử, toàn bộ các lần thử của đơn, một khoảng đối soát hay một tài khoản nhận cụ thể.

Một chứng từ khách gửi có thể là đầu mối quan trọng để tìm giao dịch. Nó không tự cho phép nhân viên ghi thu hoặc từ chối tiếp nhận chỉ vì hệ thống chưa tự thấy. Cần có quy trình xác minh phù hợp và chỉ truy cập dữ liệu cần thiết; không yêu cầu khách gửi mật khẩu, mã xác thực hoặc toàn bộ lịch sử tài khoản.

### 5.2. Đánh giá nguồn theo câu hỏi, không theo tên kênh

| Nguồn hoặc dấu hiệu | Có ích để làm gì? | Giới hạn phải giữ rõ |
|---|---|---|
| Trang quay về, URL hoặc ảnh màn hình | Biết trải nghiệm, lần thử và thời điểm khách thao tác | Không tự chứng minh cửa hàng đã thu hoặc chưa thu |
| Bản tin đã xác minh từ nguồn | Cung cấp kết quả của đối tượng được thông báo | Còn phải kiểm ý nghĩa, liên kết, trùng lặp và quyền đơn hiện hành |
| Tra cứu đúng giao dịch | Làm rõ kết quả khi bản tin thiếu hoặc trái chiều | Không suy kết quả một lần thử thành kết quả mọi lần thử |
| Dữ liệu đối soát đủ phạm vi | Phát hiện khoản thu thiếu, tiền chưa gán, sai lệch và phí | Có mốc bao phủ, độ trễ và loại nghiệp vụ; không có trong một lô chưa chắc không tồn tại |
| Bằng chứng thu hộ | Xác nhận khách trả cho bên thu theo quy tắc chấp nhận | Không thay bằng chứng đối tác đã chuyển tiền cho cửa hàng |
| Số tiền thực nhận ròng ở cửa hàng | Giải thích dòng chuyển và phí đối tác | Có thể thấp hơn thu gốc vì phí; có thể đến sau khi khách đã trả |

Không mặc định “tra cứu luôn thắng bản tin” hoặc ngược lại. Hai nguồn có thể nói về thời điểm hay đối tượng khác nhau. Khi thật sự mâu thuẫn, giữ bằng chứng, chặn quyết định thiếu căn cứ và chuyển người có thẩm quyền giải quyết. Không sửa lịch sử để ép số khớp nhãn cuối.

## 6. Quy trình đối chiếu gắn với một quyết định cụ thể

### Bước 1. Đặt tên quyết định cần đưa ra

Ví dụ: có được nhắc khách trả 830.000 hay không? Có được mở lần thử mới hay không? Có phải dừng quyền giữ chiếc bình cuối không? Mỗi câu hỏi có điều kiện và hậu quả riêng.

### Bước 2. Chốt ảnh nghĩa vụ hiện hành

Đọc đúng phiên đơn đã được chấp nhận, gồm dòng hàng, số lượng, giảm giá đã phân bổ, phí và thay đổi được duyệt. Nếu vừa hủy một đơn vị, số phải trả có thể không còn bằng tổng đầu đơn. Không đọc giỏ hiện tại của khách để tính nghĩa vụ cho giao dịch cũ.

### Bước 3. Lập danh sách đường tiền có liên quan

Bao gồm mọi lần thử từng được phép đáp ứng phần nghĩa vụ đang xét, các khoản thu đã xác minh, quyền thu chưa kết thúc và khoản tiền chưa gán có liên kết cần điều tra. Không chỉ xem phương thức hiện tại trên màn hình sau lần đổi gần nhất.

### Bước 4. Tìm phần bằng chứng thiếu hoặc trái chiều

Nhận diện đúng giao dịch cần tra cứu, mốc dữ liệu và nguồn chịu trách nhiệm. Nếu đang có một khoản thu đã được biết nhưng chưa phân bổ vì gián đoạn, phải hoàn tất việc đối chiếu đó thay vì mời khách trả lần nữa.

### Bước 5. Hợp nhất bằng chứng mà không nhân khoản thu

Cùng khoản xuất hiện qua bản tin, truy vấn và lô đối soát vẫn chỉ là một sự thật tiền. Ngược lại, hai khoản thu thật cho cùng đơn phải được ghi đủ, kể cả khi giống số tiền. Bản tin thất bại của lần thử khác không xóa khoản thu thành công đã có.

### Bước 6. Tính phần nghĩa vụ được đáp ứng và quyền tiền còn lại

Tách tiền gán đúng đơn, tiền chưa gán, tiền thừa, hoàn đã xong và nghĩa vụ hoàn chưa xong. Kết quả phải giải thích được theo dòng và nguồn, không chỉ là cờ “paid/unpaid”.

### Bước 7. Chốt hành động trên hiện trạng quyền hàng

Nếu bằng chứng tới trong lúc hủy hoặc hết hạn đang chạy, phải có một kết luận hiệu lực cho đúng phần hàng. Không cho phép một bên xác nhận giao còn bên kia nhả cùng quyền giữ. Đủ tiền không vượt qua phần hàng đã bị hủy hoặc đã bàn giao.

### Bước 8. Ghi kết luận, cập nhật khách và theo dõi ngoại lệ

Lưu căn cứ, phạm vi và thời điểm kiểm tra cùng hành động đã chấp nhận. Kết luận “chưa ghi nhận khoản thu cho phần còn thiếu” cần ghi rõ còn đường tiền nào chưa kết thúc hay không. Nếu có, chỉ cho mở đường mới theo chính sách rủi ro đã được duyệt; không gọi hồ sơ tiền cũ là không tồn tại.

Luồng quyết định ngắn có thể trình bày như sau:

```mermaid
flowchart TD
    A["Có hành động tiền hoặc quyền hàng cần quyết định"] --> B["Chốt đúng phiên nghĩa vụ và phạm vi phần hàng"]
    B --> C["Liệt kê mọi đường tiền có thể ảnh hưởng"]
    C --> D["Xác định bằng chứng thiếu, mâu thuẫn và mốc bao phủ"]
    D --> E{"Đủ căn cứ cho chính hành động đang xét?"}
    E -->|Chưa| F["Chặn hành động không an toàn; tra cứu hoặc chuyển xử lý"]
    F --> G["Giữ người phụ trách và mốc kiểm tiếp; hạn hàng theo chính sách riêng"]
    G -->|Có bằng chứng mới| D
    E -->|Đủ| H["Hợp nhất cùng khoản thu; ghi đủ khoản thật khác"]
    H --> I["Phân bổ tiền; tính nghĩa vụ hiện hành và quyền hoàn"]
    I --> J{"Quyền thực hiện đơn hiện hành?"}
    J -->|Đã dừng| K["Không phục hồi hàng; xử lý tiền và hoàn theo nguồn"]
    J -->|Còn hiệu lực và đã đủ tiền| L["Không nhắc trả; kiểm riêng điều kiện tiếp tục hoặc giao"]
    J -->|Còn hiệu lực nhưng còn thiếu| M{"Đủ điều kiện chính sách để yêu cầu trả tiếp?"}
    M -->|Chưa do đường cũ còn chưa rõ| F
    M -->|Đủ| O["Chỉ cho hành động đúng phần thiếu được phép"]
    K --> P["Lưu kết luận có phạm vi, thời điểm và thông tin khách phù hợp"]
    L --> P
    O --> P
```


## 7. Tính số còn thiếu mà không tạo nợ giả

### 7.1. Không lấy tiền ròng so với tổng đầu đơn một cách máy móc

Trong một ca đơn giản, không có tiền của hồ sơ khác, có thể dùng các đại lượng để đối chiếu:

| Ký hiệu | Ý nghĩa trong bài |
|---|---|
| V | Giá trị hiện hành được cửa hàng giữ lại hợp lệ cho phần đơn còn thực hiện hoặc đã thực hiện, theo chính sách của ca |
| C | Tổng các khoản thu thật đã xác minh, không đếm bản tin lặp |
| F | Tổng tiền hoàn đã có bằng chứng hoàn thành công |
| N | Nghĩa vụ phải trả khách còn chưa hoàn xong, kể cả phần đang xử lý hoặc chưa rõ kết quả |
| A | Phần tiền hợp lệ đã phân bổ đáp ứng V, loại trừ tiền thừa và tiền dành cho nghĩa vụ khác |

Số còn cần khách trả cho V là `max(0, V - A)`. Cần biết **phân bổ A**, không chỉ biết tổng C. Tiền đã xác định là phải hoàn cho khách hoặc thuộc đơn khác không được dùng để che phần thiếu của đơn này.

Ở ca không có luồng khác, một bất biến có ích sau khi đã phân loại đầy đủ là `C - F - N = V` khi phần đơn được đáp ứng đúng đủ và không còn tiền chưa phân loại. Đây là phép đối chiếu bảo toàn tiền của ca, không phải công thức thay cho mọi mô hình phân bổ nhiều nguồn. Khi chưa phân loại đủ, phải chỉ ra chênh lệch đang ở đâu; không tự tạo N chỉ để phương trình khớp.

### 7.2. Trả một phần không làm lịch sử thu đủ biến thành thu thiếu

Giả sử đơn đã thu đủ 930.000. Một đơn vị được hủy hợp lệ làm V giảm còn 660.000 và phát sinh N = 270.000. Trước khi hoàn, C = 930.000, F = 0, N = 270.000; tiền dành cho phần thực hiện còn 660.000. Sau hoàn thành công, C vẫn 930.000, F = 270.000, N = 0. Không có khoản khách phải trả thêm 270.000.

Nếu so `C - F = 660.000` với tổng gốc 930.000 rồi gắn “còn nợ 270.000”, hệ thống đã bỏ qua quyết định giảm nghĩa vụ. Tương tự, V không tự về 0 sau khi giao hàng; giá trị phần đã thực hiện vẫn là căn cứ giải thích số tiền được giữ lại.

### 7.3. Tiền thừa và phí đối tác phải có chỗ riêng

Hai khoản thu thật có thể làm C lớn hơn nghĩa vụ. Chỉ phần được phân bổ hợp lệ mới là A; phần dư phải có nguyên nhân và nguồn xử lý. Khi hoàn đang chờ, vẫn giữ nghĩa vụ N; không mở khoản hoàn độc lập cho cùng phần tiền vì khách hỏi lại.

Nếu nguồn xác minh khách đã trả 930.000 còn cửa hàng được chuyển ròng 920.700 sau phí 9.300, khách không tự nhiên nợ 9.300. Phí là chi phí hoặc khoản đối soát riêng theo hợp đồng, không được thêm vào nghĩa vụ khách ngoài giá họ đã chấp nhận.

## 8. Ví dụ hoàn chỉnh: đối chiếu trước khi nhắc trả 830.000

### 8.1. Bộ dữ kiện và chính sách của cửa hàng Mộc

Đơn `MOC-2808` dùng VND, gồm:

| Dòng | Số lượng | Giá đơn vị | Trước giảm | Giảm đã phân bổ | Thực trả |
|---|---:|---:|---:|---:|---:|
| L1: cốc | 2 | 300.000 | 600.000 | 60.000 | 540.000, tức 270.000/cốc |
| L2: bình | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Hàng | 3 | Không áp dụng | 1.000.000 | 100.000 | 900.000 |
| Phí giao | Không áp dụng | Không áp dụng | 30.000 | 0 | 30.000 |
| Tổng | Không áp dụng | Không áp dụng | 1.030.000 | 100.000 | **930.000** |

Giảm toàn đơn được phân bổ theo tỷ trọng tiền hàng; cửa hàng không xét lại ưu đãi khi hủy một phần. Phí giao không hoàn nếu vẫn giao phần còn lại. Đơn giữ đủ 2 cốc và chiếc bình cuối tới 09:20; kho chưa nhận xử lý. Mỗi quyền giữ có danh tính riêng và chỉ được chuyển hoặc nhả đúng một lần.

Cửa hàng cho dùng hai nguồn: `COL-W` đã thu 100.000 từ số dư thanh toán, còn `TRY-C` dự kiến thu 830.000 bằng thẻ. Chính sách trả trước: chỉ giao khi phần hàng còn hợp lệ và đã thu đủ cho phần được thực hiện. Với một lần thử chưa rõ, chưa mời khách mở một lần thu độc lập trước khi kiểm tra nguồn. Nếu tới 09:20 quyết định dừng thắng hợp lệ, cửa hàng nhả quyền còn lại và hoàn toàn bộ tiền thật đã thu vì không thực hiện đơn; hồ sơ tra soát không tự gia hạn hàng.

Các mốc kiểm tra dưới đây do chính sách giả định của ca lựa chọn, không phải khuyến nghị thời lượng cho nhà cung cấp thật.

### 8.2. Chuỗi chính: đủ bằng chứng trong hạn, sau đó hủy một cốc

| Mốc | Bằng chứng mới | Kết luận và hành động đúng |
|---|---|---|
| 09:00 | Chấp nhận giỏ, tạo nghĩa vụ 930.000, giữ L1 = 2 và L2 = 1 | V = 930.000; chưa có quyền giao trả trước |
| 09:02 | Xác minh `COL-W` thu 100.000 | C = 100.000, A = 100.000, còn thiếu 830.000 |
| 09:05 | Mở `TRY-C` cho đúng phần thiếu 830.000 | Không sửa tổng đơn, không tạo giữ chỗ hoặc lượt ưu đãi mới |
| 09:07 | Trang khách hết thời gian chờ; chưa có bản tin đủ căn cứ | Chưa rõ kết quả TRY-C; không kết luận không thu, không mời trả lại 930.000 hoặc 830.000 |
| 09:08 | Khách báo đã xác nhận tại nguồn; tới mốc kiểm tra sự cố | Mở hồ sơ X-08, tra cứu đúng TRY-C và kiểm các nguồn đã có; chặn nhắc trả trong khi xác minh |
| 09:10 | Nguồn vẫn chưa trả kết luận cuối có thể dùng | Giữ trạng thái chưa rõ; giữ hàng theo hạn 09:20 hiện có, không tuyên bố được gia hạn |
| 09:13 | Có bằng chứng hợp lệ `COL-C` đã thu 830.000; mốc thu tại nguồn là 09:06 | Ghi C = 930.000 đúng một lần; A = 930.000; không còn thiếu. Mốc biết tiền là 09:13, không giả rằng cửa hàng đã biết từ 09:06 |
| 09:14 | Kiểm hiện trạng: đơn chưa dừng, giữ hàng còn hợp lệ | Chốt tiếp tục một lần; chuyển quyền giữ sang thực hiện, không tạo quyền giữ chiếc bình thứ hai |
| 09:15 | Khách được chấp nhận hủy 1 cốc trước khi kho nhận | V = 660.000; lập N = 270.000, nhả đúng 1 cốc. C vẫn 930.000; phần còn lại đủ điều kiện tiền 660.000 |
| 09:16 | Tra cứu và bản tin mới đều mô tả `COL-C` cũ | Bổ sung bằng chứng, không tăng C; không xóa hủy hoặc nghĩa vụ hoàn |
| 09:17 | Gửi hoàn `REF-C1` 270.000 từ COL-C | N vẫn 270.000, F vẫn 0; chỉ báo đang xử lý, không phát khoản độc lập khi khách hỏi lại |
| 09:18 | Kho kiểm quyền hiện hành và bàn giao 1 cốc, 1 bình | Chỉ giao đúng lượng chưa hủy; không cần giả định hoàn đã xong để chứng minh tiền còn lại đủ |
| Sau đó | `REF-C1` hoàn thành; cùng kết quả đến lặp | F = 270.000, N = 0; C = 930.000, tiền ròng 660.000; không hoàn hai lần |

Kết quả cuối: một đơn, hai khoản thu thật tổng 930.000, một cốc bị hủy, một cốc và một bình được giao, một khoản hoàn 270.000. Phần khách giữ có giá trị 270.000 + 360.000 + 30.000 = **660.000**, đúng bằng tiền ròng sau hoàn. Không có nợ mới vì khách đóng trang hoặc vì tổng thu ròng thấp hơn tổng ban đầu.

### 8.3. Hồ sơ quyết định cần bàn giao

Hồ sơ X-08 phải giải thích được tại sao 09:08 chưa được nhắc trả và tại sao 09:14 được tiếp tục. Tối thiểu cần có:

- Phiên nghĩa vụ gốc và phân bổ giá của L1, L2, phí.
- Danh sách COL-W, TRY-C, COL-C cùng quan hệ giữa lần thử và khoản thu; không tính TRY-C như một khoản tiền thứ ba.
- Dấu vết thiếu bằng chứng ở 09:07, kết quả kiểm tra 09:10 và bằng chứng nhận lúc 09:13.
- Kết luận tiền và quyền hàng được chốt lúc 09:14; tác vụ hạn cũ không được nhả quyền đã chuyển hợp lệ.
- Quyết định hủy một đơn vị L1 và liên kết REF-C1 tới COL-C; phân biệt nghĩa vụ hoàn với tiến độ hoàn.
- Lý do không phát nhắc trả, không mở lần thu mới và không tạo giữ chỗ mới khi nhận lại thông tin.

Bốn quyết định thiết kế giải thích hồ sơ đầu ra:

1. **Đối chiếu theo hành động thay vì đợi một kỳ cuối ngày:** X-08 chặn nhắc trả lúc 09:08 nhưng chưa cấp quyền giao. Cùng bằng chứng chưa rõ có thể đủ để từ chối một hành động rủi ro, chưa đủ để cho hành động khác.
2. **Giữ ba mốc thời gian:** 09:06 là mốc nguồn thu, 09:13 là lúc cửa hàng đủ căn cứ tiền, 09:14 là mốc chốt tiếp tục sau kiểm quyền. Không lùi mốc biết tiền để che quyết định trước đó hoặc tự giành quyền hàng đã mất ở nhánh khác.
3. **Phân bổ theo giá đơn và phạm vi hiện hành:** một cốc là 270.000; phần tiếp tục 660.000 đã được đáp ứng sau khi dành riêng nghĩa vụ hoàn. Không so tiền ròng với tổng gốc để nhắc khách trả lại phần vừa được hủy hợp lệ.
4. **Tách nghĩa vụ khỏi lần thực hiện:** REF-C1 chỉ thực hiện một quyền 270.000 từ COL-C. Khi chưa rõ, giữ N và tra cùng hồ sơ; khi hoàn tất mới tăng F và giảm N, nên việc hỏi lại không tạo quyền hoàn mới.

Bảng tiêu chí mẫu sau là một phần sản phẩm bàn giao, dùng đúng chuỗi chính:

| Mã | Cho trước – Khi | Kết quả và căn cứ cần giữ |
|---|---|---|
| VM-1 | COL-W đã thu 100.000, TRY-C còn chưa rõ; tới mốc nhắc trả | Không phát nhắc 930.000 hoặc mở thu mới 830.000; X-08 ghi đúng TRY-C, nguồn, hành động chặn và mốc kiểm tiếp vì chưa chứng minh không thu |
| VM-2 | COL-C đã xác minh 830.000; quyền đơn và hàng còn hiệu lực; chốt tiếp tục | C và A bằng 930.000, phần thiếu 0; một quyết định tiếp tục và chuyển quyền giữ, không cấp chiếc bình thứ hai |
| VM-3 | Hủy một cốc đã chốt; REF-C1 còn chưa rõ; khách hỏi trả tiếp | V = 660.000, N = 270.000, F = 0; không thu thêm hoặc phát hoàn độc lập; chỉ xét giao một cốc và một bình vì phần tiền hợp lệ đã đủ |
| VM-4 | REF-C1 hoàn thành rồi tin COL-C và REF-C1 tới lặp | C = 930.000, F = 270.000, N = 0; không tăng tiền hoặc lượng hủy/giao; kết quả ròng 660.000 khớp giá phần giữ |

Nhánh 9.1 thay thế phần từ 09:13: nếu quyết định dừng thắng trước, bảng VM-2–VM-4 không còn là kết quả của ca. Phải chuyển sang quyền hoàn toàn bộ đã thu và giữ quyền chiếc bình của người mua sau; không cộng nhánh dừng với nhánh đã giao rồi hủy một cốc.


## 9. Các nhánh ngoại lệ phải tách khỏi chuỗi chính

### 9.1. Hết hạn được chốt trước khi biết khoản thu

Đây là nhánh thay thế cho phần từ 09:13 của ví dụ, không cộng thêm vào kết quả đã giao và hoàn một cốc.

Giả sử tới 09:20 chưa có đủ bằng chứng của TRY-C. Quyết định dừng thắng hợp lệ trước việc chấp nhận tiếp tục; V = 0, cả 2 cốc và 1 bình được nhả đúng phần quyền còn hiệu lực. Khách khác sau đó giữ chiếc bình. Cửa hàng đã biết COL-W 100.000, nên theo chính sách không thực hiện đơn, có nghĩa vụ trả lại khoản đã thu này ngay cả khi TRY-C còn chưa rõ.

Đến 09:23, nguồn xác nhận COL-C đã thu 830.000 từ trước. Cửa hàng ghi đủ tổng C = 930.000; tổng quyền hoàn của nhánh là 930.000, không phải chỉ 830.000 và không phải 1.030.000. Nếu COL-W đã hoàn thành 100.000 thì F = 100.000, N còn 830.000; nếu chưa hoàn khoản nào thì F = 0, N = 930.000. Mỗi tiến độ phải khớp hồ sơ thực tế, không cộng hai lần cùng khoản đã hoàn.

Không phục hồi đơn hoặc lấy chiếc bình từ khách mới. Mốc nguồn 09:06 giải thích khoản thu thật; nó không tự đảo quyết định dừng theo chính sách của ca. Hồ sơ tra soát tiền tiếp tục tới khi giải quyết xong quyền khách, dù hồ sơ quyền hàng đã đóng.

### 9.2. Khách được cho thử lại khi đường cũ còn chưa rõ

Đây là nhánh độc lập dùng chính tổng 930.000, nhưng giả sử doanh nghiệp có chính sách ngoại lệ cho mở `TRY-B` 830.000 trước khi TRY-C được kết luận. Phải ghi rõ phạm vi chấp thuận và cách xử lý thu dư, không gọi đây là phương án không có rủi ro.

Nếu COL-W = 100.000, COL-C = 830.000 và COL-B = 830.000 đều là khoản thu thật, tổng C = **1.760.000**. Với đơn còn nguyên được thực hiện giá trị 930.000, có 830.000 tiền thừa. Quy tắc giả định chọn COL-W và COL-B đáp ứng đơn, hoàn COL-C 830.000. Không ghi ba bản tin là ba khoản nếu thực chất cùng một khoản; nhưng cũng không xóa COL-C chỉ vì cùng mã đơn.

Nếu sau đó hủy một cốc theo cùng chính sách, V còn 660.000. Quyền hoàn tổng cộng là 830.000 tiền thừa + 270.000 tiền hủy = **1.100.000**, phân biệt nguồn và nguyên nhân. Sau khi hoàn hết, thu ròng 1.760.000 − 1.100.000 = 660.000. Khi một khoản hoàn còn chờ, N vẫn giữ phần ấy; không tự báo đã trả đủ.

### 9.3. Nguồn nói không tìm thấy giao dịch

Cần kiểm đúng mã, tài khoản, môi trường, khoảng thời gian và loại giao dịch trước. “Không tìm thấy TRY-C trong một truy vấn” có thể không phải kết luận không thu theo toàn bộ phạm vi mà quyết định yêu cầu. Nếu hợp đồng nguồn xác định truy vấn ấy chưa có tính cuối, giữ chưa rõ và tiếp tục theo cửa kiểm tra đã chốt.

Nếu đủ căn cứ kết luận lần thử không thu, còn phải kiểm các lần thử khác hoặc nguồn tiền đã được phép dùng cho đơn trước khi xác định A và mời trả phần thiếu. Không biến kết quả một đường thành tuyên bố “khách không trả bằng cách nào”.

## 10. Đối chiếu thu hộ và các phạm vi thực hiện một phần

### 10.1. Ba sự kiện thu hộ không phải một

| Sự kiện | Bằng chứng cần theo chính sách | Quyết định được hỗ trợ |
|---|---|---|
| Bàn giao kiện cho người vận chuyển | Kiện, số lượng, lệnh thu hiện hành đã được đối tác chấp nhận | Cho thực hiện theo thỏa thuận thu hộ |
| Khách nhận và trả người thu hộ | Bằng chứng giao nhận và thu được chấp nhận, gắn đúng đơn/kiện/số phải thu | Ghi khách đã trả đủ, thiếu hoặc có sai lệch cần xử lý |
| Đối tác chuyển tiền cho cửa hàng | Kỳ đối soát, giao dịch chuyển, khấu trừ phí và danh sách khoản liên quan | Giải quyết công nợ với đối tác, không thu khách lần nữa |

Một kiện “đã giao” nhưng không có chứng cứ thu chưa đủ kết luận đã thu, cũng không đủ kết luận khách còn nợ. Cần đối chiếu trước khi gửi yêu cầu trả lại. Phát biểu của khách là đầu mối xác minh; chênh lệch không được giải quyết bằng cách buộc khách gánh phần chưa chuyển của đối tác.

### 10.2. Theo dõi phần nghĩa vụ, không dùng tổng đơn che mọi kiện

Nếu cho phép giao một phần, BA phải chốt số phải thu và phí theo phần giao, phần chưa giao, phần hủy. Hủy một dòng có thể làm lệnh thu phải thay đổi; đơn hiển thị số mới không chứng minh người vận chuyển đã nhận và áp dụng lệnh mới.

Đối chiếu trước bàn giao phải kiểm phiên lệnh thu có hiệu lực. Đối chiếu sau giao phải so số thực thu với nghĩa vụ của đúng phần hàng. Nếu đã thu theo lệnh cũ, ghi tiền thật và xử lý chênh lệch; không sửa thực thu để làm báo cáo khớp số mong đợi.

### 10.3. Trả hàng và đảo thu là nghiệp vụ mới

Một thông báo thất bại cũ không xóa khoản thu. Nhưng một nghiệp vụ đảo thu mới được xác minh có thể thay đổi vị thế tiền và cần chính sách riêng về nghĩa vụ, quyền giao chưa thực hiện và xử lý sau giao. Không bỏ qua mọi sự kiện bất lợi với lý do “đã trả rồi”.

Tương tự, khách được chấp nhận trả hàng làm thay đổi quyền lợi theo chính sách; hoàn tiền là bước tài chính liên quan nhưng khác tiến độ. Đối chiếu phải nhận diện đúng nguyên nhân, không gộp hoàn trả hàng, hoàn thu thừa và điều chỉnh khác thành một số âm vô danh.

## 11. Thông tin cho khách và người vận hành

| Tình trạng đã biết | Nội dung phù hợp | Nội dung có thể gây sai hành động |
|---|---|---|
| TRY-C còn chưa rõ | “Đang xác minh lần thanh toán này. Chưa cần thực hiện lại trong lúc kiểm tra; xem cập nhật tại đơn.” | “Thanh toán thất bại, trả lại ngay” |
| Đã thu một phần, phần còn lại xác định chưa được đáp ứng | Nêu đúng số đã ghi nhận, số còn thiếu và điều kiện tiếp tục của đơn | Mời trả toàn bộ tổng gốc |
| Đã thu đủ nhưng quyền thực hiện đang kiểm tra | “Đã ghi nhận đủ tiền; đang xác nhận khả năng tiếp tục đơn.” | Hứa chắc chắn giao khi chiếc cuối đã có tranh chấp quyền |
| Đơn dừng nhưng đang tra soát tiền | Nêu đơn không tiếp tục, tiền đang được kiểm tra và đường theo dõi | “Đơn hủy nên không có thanh toán” |
| Có khoản hoàn đang chờ | Nêu đúng số tiền, hồ sơ và tình trạng đang xử lý | “Khách đã nhận lại tiền” ngay khi gửi lệnh |
| Thu hộ đã xác minh khách trả, đối tác chưa chuyển | Khách thấy đã trả đủ; công nợ đối tác được xử lý riêng | Gửi nhắc nợ cho khách vì cửa hàng chưa thấy tiền về |

Không cam kết mốc cập nhật mà quy trình không có người hoặc tác vụ theo dõi. Nếu chưa thể kết luận, nêu điều đã biết và việc đang làm rõ; không dùng ngôn ngữ mơ hồ để che một quyết định đã làm mất hàng hoặc phát thu mới.

Người vận hành cần nhìn được lịch sử bằng chứng, phạm vi kiểm tra, số tiền từng nguồn, phiên nghĩa vụ, quyền hàng và quyết định đã có. Quyền sửa nhãn không thay thế quyền ghi nhận tài chính: mọi xác nhận thủ công phải có thẩm quyền, căn cứ và dấu vết, không xóa bằng chứng trái chiều.

## 12. Tiêu chí nghiệm thu theo tiền, quyền và thời điểm

Các tiêu chí dưới đây dùng chính sách đã chốt cho từng ca, không áp cùng một kết quả cho mọi phương thức.

| Mã | Cho trước và sự kiện | Kết quả phải kiểm chứng |
|---|---|---|
| DC-01 | Trang hết thời gian chờ, lần thử chưa có kết luận; tới mốc nhắc trả | Không tự gửi nhắc nợ hoặc mở thu mới; có hồ sơ kiểm đúng lần thử và mốc tiếp theo |
| DC-02 | Khách đóng trang nhưng nguồn có chứng cứ thu đúng đủ, đơn còn quyền thực hiện | Ghi một khoản thu, kiểm cửa tiếp tục; không cần trang cảm ơn làm bằng chứng bắt buộc |
| DC-03 | Kết quả truy vấn và bản tin cùng mô tả một khoản thu | Tổng C và phần phân bổ chỉ tăng một lần; dấu vết nhận có thể có nhiều bản |
| DC-04 | Cùng đơn có hai khoản thu thật khác nhau | Ghi đủ cả hai, xác định phần đáp ứng và tiền thừa; không coi khoản sau là bản sao chỉ vì cùng đơn |
| DC-05 | Tra cứu lần thử A kết luận không thu nhưng B chưa rõ | Không kết luận toàn đơn chưa trả chỉ từ A; B vẫn được theo dõi trước hành động chịu ảnh hưởng |
| DC-06 | Nguồn không tìm thấy nhưng truy vấn chưa đủ phạm vi hoặc chưa có tính cuối | Không gán không thu xác định; lưu lý do và chuyển kiểm tra phù hợp |
| DC-07 | Đã thu 100.000, 830.000 còn chưa rõ của MOC-2808 | Không mời trả lại tổng 930.000; chưa phát lần mới 830.000 nếu chưa qua chính sách kiểm tra |
| DC-08 | COL-C xác nhận trước khi quyết định dừng, quyền hàng vẫn hợp lệ | Chốt tiếp tục một lần; tác vụ hạn dựa ảnh cũ không nhả quyền đã chuyển hợp lệ |
| DC-09 | Quyết định dừng đã thắng, bình cuối thuộc khách khác; sau đó có bằng chứng thu | Ghi tiền thật và quyền hoàn, không phục hồi hàng hoặc tạo cam kết giao không có nguồn |
| DC-10 | Hai tiến trình tiền và hết hạn cùng xử lý cùng quyền giữ | Chỉ một quyết định hiệu lực; không vừa chuyển quyền sang thực hiện vừa nhả cho người mua khác |
| DC-11 | Hủy một cốc được chấp nhận sau thu đủ của chuỗi chính | V = 660.000, N = 270.000, không tạo nợ giả; giá và phí theo ảnh đã chốt |
| DC-12 | REF-C1 đang chờ rồi khách gửi lại yêu cầu, sau đó tin hoàn thành đến lặp | Không tạo quyền hoàn độc lập; khi thành công chỉ F tăng 270.000 một lần và N giảm tương ứng |
| DC-13 | Khách đã trả thu hộ đủ, đối tác chưa chuyển tiền | Khách không bị nhắc trả; công nợ đối tác theo dõi riêng |
| DC-14 | Chỉ có bằng chứng giao nhưng chưa đủ chứng cứ thu hộ | Không tự ghi đã trả hoặc tự đòi lại tiền; có bước xác minh và thông tin chưa rõ |
| DC-15 | Cửa hàng nhận ròng sau phí thấp hơn khoản khách đã trả | Không thêm nợ khách bằng phí; báo cáo giải thích được thu gốc, phí và chuyển ròng |
| DC-16 | Lần thử cũ có tin thất bại sau khoản thu hợp lệ của lần khác | Không xóa khoản thu; phân loại đúng đối tượng và chỉ thay nghĩa vụ khi có căn cứ nghiệp vụ mới |
| DC-17 | Nhân viên xác nhận thủ công để đóng hồ sơ chờ | Bắt buộc đúng thẩm quyền và căn cứ; truy được quyết định, không xóa bằng chứng cũ |
| DC-18 | Hồ sơ được gắn kết luận “chưa ghi nhận thu cho phần thiếu” | Lưu thời điểm, nguồn, phạm vi đã kiểm và các đường còn mở; hành động tiếp theo theo đúng chính sách rủi ro |

Một ca kiểm tra chỉ đạt khi các số tiền và quyền hàng khớp, không phải vì màn hình cuối hiển thị một nhãn mong muốn. Có thể nghiệm thu hành vi “giữ chưa rõ và không thu lại” mà chưa kết luận được giao dịch cuối cùng, nếu mục tiêu ca là kiểm đúng trạng thái chưa rõ và đã có đủ bằng chứng cho hành vi ấy.

## 13. Lỗi thường gặp và cách sửa

| Lỗi hoặc biểu hiện | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Chưa nhận bản tin là chưa trả | Thu khách lần thứ hai hoặc hủy sai | Có đường tra cứu/đối chiếu độc lập, trạng thái chưa rõ và cửa trước nhắc trả |
| Hết bộ đếm giao diện là không thu | Kết luận tiền dựa vào trải nghiệm mạng | Tách hạn giao diện với kết quả nguồn và hạn quyền hàng |
| Chỉ kiểm phương thức đang hiển thị | Bỏ đường cũ còn khả năng thu | Lập danh sách mọi lần thử và nguồn liên quan đến phần nghĩa vụ |
| Không thấy trong một truy vấn là chắc chắn không tồn tại | Bỏ khoản thu muộn hoặc tra sai mã | Chốt phạm vi, tính cuối và điều kiện dùng kết quả không tìm thấy |
| Dùng tin nhận cuối làm sự thật cuối | Tin thất bại cũ xóa tiền đã thu | Phân biệt đối tượng, mốc nguồn và nghiệp vụ mới; giữ bằng chứng mâu thuẫn |
| Gộp theo mỗi mã đơn | Che mất hai khoản thu thật | Nhận diện khoản thu trong phạm vi nguồn, không lấy đơn thay danh tính tiền |
| Đếm mã bản tin thành số khoản tiền | Thu thừa giả và hoàn tiền không tồn tại | Hợp nhất cùng khoản qua nhiều kênh, tách nhật ký nhận khỏi sổ tiền |
| Chờ đối soát cuối ngày mới xử lý mọi sự cố | Khách bị nhắc sai hoặc mất sản phẩm trước khi được kiểm | Có kiểm tra theo sự kiện và trước hành động, ngoài đối soát định kỳ |
| Đang tra soát nghĩa là giữ hàng vô hạn | Giữ chiếc cuối mà không có chính sách, hoặc hứa quá nguồn | Ghi hạn hàng riêng và quyết định khi tới hạn; hồ sơ tiền vẫn theo dõi sau dừng |
| Thu tới muộn là tự mở lại đơn | Giành hàng đã thuộc người khác | Giữ quyết định hàng, xử lý tiền theo luồng sau dừng |
| Thu ròng thấp hơn tổng gốc là khách còn nợ | Hoàn hợp lệ một phần biến thành yêu cầu trả lại | Dùng nghĩa vụ hiện hành và phân bổ theo dòng, giữ lịch sử điều chỉnh |
| Đối tác chưa chuyển là khách chưa trả | Đòi khách gánh công nợ thu hộ | Tách chứng cứ khách trả khỏi đối soát đối tác và phí |
| Gửi lệnh hoàn là xóa nghĩa vụ | Khách chưa nhận nhưng hồ sơ bị đóng | Giữ tiến độ hoàn và nghĩa vụ chưa xong; kiểm trước thử lại |
| Nhân viên sửa nhãn để khớp báo cáo | Không truy được nguyên nhân, có thể làm sai tiền và tồn | Đặc tả thẩm quyền, căn cứ, phạm vi và dấu vết cho mọi xử lý thủ công |

## 14. Bài thực hành

Các bài dưới đây không nối tiếp nhau và không cộng tiền vào MOC-2808. Tất cả số tiền là VND.

### Bài 1. Đến giờ nhắc trả nhưng một lần thử còn chưa rõ

Đơn BT-1 có tổng nghĩa vụ 540.000, giữ hàng còn hiệu lực tới 14:20. Lần thử A cho 540.000 bị trang khách báo lỗi lúc 14:05. Lúc 14:07 có thông báo xác minh A vẫn đang xử lý. Chính sách ca không mở lần thu mới trước kết luận đường cũ. Tác vụ nhắc trả dự kiến chạy lúc 14:08. Lúc 14:10, một truy vấn hợp lệ xác nhận khoản C-A đã thu 540.000 ở nguồn lúc 14:04. Lúc 14:11, bản tin khác cũng xác nhận C-A.

Nộp: bảng quyết định ở 14:08, 14:10 và 14:11; số đã thu và số còn thiếu; phân biệt ba mốc thời gian; ba tiêu chí nghiệm thu chặn nhắc sai, nhận diện cùng khoản và kiểm quyền thực hiện. Không giả định 14:04 là thời điểm cửa hàng đã đủ bằng chứng.

### Bài 2. Hủy một phần trước khi khoản thu cũ được xác minh

Đơn BT-2 gồm 2 áo giá 250.000/áo và 1 túi giá 300.000. Mã giảm 80.000 phân bổ theo tỷ trọng tiền hàng, không xét lại khi hủy một phần; phí giao 20.000 không hoàn khi vẫn giao phần còn lại. Một lần thử theo tổng ban đầu đang chưa rõ. Kho chưa nhận; khách được chấp nhận hủy 1 áo. Sau đó nguồn xác minh đã thu đúng tổng cũ; đơn và giữ chỗ phần còn lại vẫn hợp lệ. Khoản hoàn do hủy được gửi nhưng chưa rõ kết quả. Khách hỏi có cần trả lại số tiền của phần còn giữ không.

Nộp: phân bổ ưu đãi tới dòng và đơn vị; V, C, F, N sau khi xác minh thu và khi hoàn còn chờ; số khách còn phải trả; lượng tối đa được xét giao; ba điều cần đối chiếu trước khi trả lời khách. Không dùng giá niêm yết để tính hoàn.

### Bài 3. Thu hộ đã trả nhưng tiền chuyển về thiếu vì phí

Đơn BT-3 được phép giao đủ với số phải thu 680.000. Đối tác xác nhận đã giao; lúc đầu chưa có chứng cứ thu được chấp nhận. Khách nói đã trả đủ tiền mặt. Nhân viên thấy chưa có tiền chuyển về, muốn gửi yêu cầu khách trả 680.000. Sau xác minh có chứng cứ hợp lệ khách đã trả 680.000. Đối tác đến kỳ chuyển ròng 666.400 vì phí 13.600, không có điều chỉnh nào khác.

Nộp: quyết định trước và sau khi có chứng cứ thu; số khách còn nợ; bảng ba sự kiện giao–thu–chuyển; cách giải thích 13.600; ba tiêu chí nghiệm thu bảo vệ khách mà không tự coi lời báo miệng là chứng cứ đủ ghi tiền.

### Bài 4. Sản phẩm cuối đã nhả rồi xuất hiện hai khoản thu thật

Đơn BT-4 gồm 1 sản phẩm thực trả 400.000 và phí giao 25.000, tổng 425.000; đây là đơn vị cuối. Ban đầu lần thử A chưa rõ. Do một ngoại lệ được phê duyệt, khách đã mở lần thử B cho cùng 425.000 nhưng cả hai vẫn chưa có kết luận tại cửa hàng khi tới hạn. Quyết định dừng hợp lệ chốt trước xác nhận tiếp tục; toàn bộ đơn không thực hiện, V = 0, sản phẩm được người khác giữ. Sau đó đối chiếu tìm thấy hai khoản thu thật C-A và C-B, mỗi khoản 425.000; một bản tin mới khác chỉ nhắc lại C-A. Cửa hàng đã gửi hoàn C-A 425.000, chưa có kết quả cuối; chưa gửi hoàn C-B. Chính sách hoàn toàn bộ cả phí khi không thực hiện đơn.

Nộp: C, F, N, tiền ròng và tổng quyền hoàn; danh sách nguồn hoàn; quyết định về hàng và nhắc trả; bốn tiêu chí nghiệm thu cho khoản thu thật, tin lặp, hoàn chưa rõ và quyền sản phẩm cuối. Phân biệt “chưa gửi hoàn” với “chưa có nghĩa vụ hoàn”.

## 15. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đối chiếu Bài 1</summary>

| Mốc | Kết quả đúng | Tiền và quyền |
|---|---|---|
| 14:08 | A còn đang xử lý; chặn nhắc trả và mở thu mới theo chính sách ca; tiếp tục kiểm đúng A | Chưa đủ chứng cứ ghi C-A; không kết luận không thu. Quyền hàng vẫn theo hạn 14:20 |
| 14:10 | Nhận chứng cứ hợp lệ cho C-A; ghi thu một lần và tính nghĩa vụ được đáp ứng | C = 540.000, A phân bổ = 540.000, còn thiếu 0; kiểm đơn và giữ chỗ trước tiếp tục |
| 14:11 | Bản tin khác vẫn nói về C-A | C vẫn 540.000; không tạo lần thu, giữ hàng hay quyền giao thứ hai |

14:04 là mốc thu tại nguồn; 14:10 là lúc cửa hàng đủ căn cứ ở ca này; mốc áp dụng quyết định tiếp tục có thể bằng hoặc sau 14:10 tùy kiểm quyền hàng. Không sửa lịch sử thành cửa hàng đã biết lúc 14:04.

Ba tiêu chí mẫu: khi 14:08 nguồn còn đang xử lý thì không phát nhắc trả; khi truy vấn và bản tin cùng xác nhận C-A thì tổng chỉ 540.000; khi đủ tiền nhưng trước tiếp tục thì vẫn kiểm quyền hàng hiện hành, không lấy bằng chứng tiền thay quyết định giữ hoặc giao.

</details>

<details>
<summary>Mở đối chiếu Bài 2</summary>

Hàng trước giảm là 800.000. Dòng áo 500.000 nhận giảm 50.000, còn 450.000, tức 225.000/áo. Túi 300.000 nhận giảm 30.000, còn 270.000. Tổng gốc sau giảm và phí là 450.000 + 270.000 + 20.000 = **740.000**.

Hủy 1 áo làm V còn 225.000 + 270.000 + 20.000 = **515.000**. Khi nguồn xác minh khoản thu tổng cũ, C = 740.000, F = 0, N = 225.000. Phần đáp ứng V là 515.000 sau khi dành riêng nghĩa vụ hoàn. Khách không cần trả thêm 515.000: tiền ấy đã nằm trong khoản thu hợp lệ.

Khi hoàn còn chưa rõ, N vẫn 225.000 và F vẫn 0; không phát một khoản độc lập 225.000 vì khách hỏi. Phần hàng tối đa được xét giao là 1 áo và 1 túi, với điều kiện quyền hàng hiện hành còn hợp lệ. Chiếc áo hủy không được giao dù tiền chưa hoàn về khách.

Cần đối chiếu: đúng khoản thu 740.000 và liên kết nghĩa vụ; quyết định hủy một đơn vị theo phân bổ đã chốt; tình trạng cùng hồ sơ hoàn và quyền hàng còn lại. Sau hoàn thành công, F = 225.000, N = 0, tiền ròng 515.000; lịch sử thu đủ 740.000 không bị xóa.

</details>

<details>
<summary>Mở đối chiếu Bài 3</summary>

Trước chứng cứ thu, chỉ biết đã giao và khách báo đã trả. Chặn yêu cầu trả lại tự động; mở xác minh đúng đơn, người thu và số phải thu. Chưa tự ghi khách đã trả đủ từ lời báo, nhưng cũng chưa đủ căn cứ nói khách còn nợ 680.000.

Sau khi chứng cứ hợp lệ xác nhận khách đã trả 680.000, số khách còn phải trả của ca bằng 0. Chuyển tiền ròng không thay đổi kết luận ấy.

| Sự kiện | Số tiền | Ý nghĩa |
|---|---:|---|
| Giao đủ | Lệnh phải thu 680.000 | Kết quả hàng; lúc đầu còn cần chứng cứ tiền |
| Xác minh khách trả người thu hộ | 680.000 | Đáp ứng nghĩa vụ khách một lần |
| Đối tác chuyển ròng | 666.400 | Tiền về cửa hàng sau phí; cộng phí 13.600 khớp thu gốc 680.000 |

13.600 là phí đối tác trong bộ dữ kiện, không phải nợ mới của khách. Nếu chưa chuyển, công nợ đối tác cần được theo dõi; nếu đã chuyển đủ ròng theo hợp đồng, đối chiếu chuyển và phí có thể khớp mà không cần thu thêm.

Ba tiêu chí: chỉ có giao và lời báo thì chưa tự ghi thu hoặc nhắc nợ; có chứng cứ thu đúng đủ thì khách thấy đã trả dù đối tác chưa chuyển; nhận ròng sau phí thì không tạo nợ 13.600 và bản chứng cứ thu gửi lại không tăng tiền khách trả.

</details>

<details>
<summary>Mở đối chiếu Bài 4</summary>

Có hai khoản thu thật, nên C = 425.000 + 425.000 = **850.000**. Bản tin mới về C-A không tạo khoản thu thứ ba. V = 0 vì toàn bộ đơn không được thực hiện theo quyết định dừng đã có hiệu lực.

Tổng quyền hoàn là 850.000 gồm cả phí của từng khoản đã thu. Chưa có hoàn hoàn tất nên F = 0; N = 850.000, trong đó 425.000 của C-A đang được thực hiện nhưng chưa rõ, 425.000 của C-B chưa được gửi. Tiền ròng thực tế `C - F` vẫn là 850.000, nhưng không phải tiền cửa hàng được giữ cho hàng bán: toàn bộ đang thuộc nghĩa vụ phải trả khách. Không gọi N chỉ là giá trị các lệnh hoàn đã gửi.

Nguồn hoàn gồm hồ sơ liên kết C-A tối đa 425.000 và C-B tối đa 425.000 theo chính sách của ca; tra cứu đúng hồ sơ C-A trước thử lại, không mở thêm một nghĩa vụ 425.000 độc lập. Không có yêu cầu khách trả tiếp và không phục hồi sản phẩm đã thuộc người khác.

Bốn tiêu chí mẫu: hai khoản khác danh tính được ghi đủ 850.000; tin khác mã nhưng cùng C-A không tăng C; hồ sơ hoàn A chưa rõ vẫn giữ nghĩa vụ và không tạo hoàn mới ngoài quyền; tiền tới sau dừng không giành lại sản phẩm cuối, đồng thời không bỏ tiền khách chỉ vì đơn đóng.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao “chưa thấy khoản thu” và “đã xác minh không thu” không cho phép cùng một kết luận về khách?
2. Một nguồn trả không tìm thấy giao dịch cần được mô tả phạm vi nào trước khi dùng kết quả ấy để nhắc trả?
3. Vì sao tình trạng chưa rõ có thể đủ để chặn nhắc nợ nhưng chưa đủ để cho giao một đơn trả trước?
4. Khi đơn đã đủ tiền từ đường B, vì sao đường A chưa rõ vẫn cần người theo dõi dù không còn số thiếu?
5. Vì sao tiếp tục hồ sơ tra soát không đồng nghĩa gia hạn giữ chiếc cuối, còn tiền có mốc trước hạn cũng không luôn tạo quyền giao hồi tố?
6. Vì sao nhận tiền chuyển ròng hoặc hoàn hợp lệ một phần không được dùng trực tiếp để tính lại công nợ khách từ tổng đơn ban đầu?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Kết luận thứ nhất mô tả khoảng trống thông tin của phía cửa hàng; kết luận thứ hai cần bằng chứng đủ thẩm quyền cho đúng lần thử và phạm vi. Nếu dùng khoảng trống như bằng chứng không thu, cửa hàng có thể phát thu lần hai khi khoản đầu đã xảy ra.
2. Cần đúng mã/loại đối tượng, tài khoản nhận, môi trường, khoảng thời gian, độ bao phủ và tính cuối của nguồn. Một truy vấn hẹp hoặc chưa cập nhật không đại diện mọi lần thử của đơn, nên không được suy rộng thành khách chưa trả bằng bất kỳ đường nào.
3. Nhắc nợ là hành động có thể khiến khách trả thêm khi kết quả còn mở, nên cần chặn để tránh rủi ro ấy. Giao trả trước lại đòi đủ bằng chứng tiền cùng quyền đơn và hàng; việc chưa được nhắc trả không chứng minh đã đủ điều kiện giao.
4. A còn có thể phát sinh một khoản thu thật nữa. Giữ theo dõi giúp nhận đủ tiền đến muộn, phân loại phần thừa và hoàn đúng nguồn; không mời khách trả tiếp nhưng cũng không đóng trách nhiệm với A chỉ vì B đã đáp ứng đơn.
5. Hồ sơ tra soát điều khiển việc tìm và giải quyết tiền, không tự cấp thêm quyền hàng. Mốc nguồn chỉ mô tả sự thật tiền; việc tiếp tục phải theo cửa chấp nhận đã công bố và quyền hiện hành. Trong nhánh dừng của ca, tiền sớm không đảo quyết định hợp lệ hoặc lấy hàng của khách sau.
6. Chuyển ròng còn gồm phí/công nợ đối tác, không phải số khách đã trả. Hoàn một phần đi kèm điều chỉnh giá trị được giữ theo dòng. Cần tính phần thiếu từ V và A hiện hành, giữ lịch sử thu/hoàn và không lấy tổng gốc trừ tiền ròng để tạo nợ giả.

</details>

## 17. Checklist nghiệm thu

- [ ] Liệt kê rõ hành động nào bắt buộc đối chiếu trước: nhắc trả, mở thu mới, dừng quyền hàng hoặc cho giao.
- [ ] Mỗi lần kiểm tra ghi đúng phiên nghĩa vụ, phần hàng, nguồn, mốc bao phủ và giới hạn của kết luận.
- [ ] Thử mất phản hồi, đóng tab và không có bản tin; không tự chuyển khoảng trống thành kết luận không thu.
- [ ] Kiểm mọi đường tiền có thể ảnh hưởng, kể cả phương thức cũ; kết luận một lần thử không đại diện toàn đơn.
- [ ] Hồ sơ chưa rõ có người phụ trách, mốc kiểm tiếp và hành động bị chặn; không tự gia hạn hàng hoặc đóng vì hết bộ đếm.
- [ ] Hợp nhất cùng khoản qua bản tin, tra cứu và đối soát; hai khoản thu thật vẫn được ghi đủ, không gộp theo mã đơn.
- [ ] Tính V và A từ giá thực trả, ưu đãi, phí cùng thay đổi đã duyệt; khoản phải hoàn không được dùng lại đáp ứng đơn.
- [ ] Thử hủy một đơn vị, hoàn còn chờ và tin hoàn tới lặp; giữ N đến kết quả phù hợp, không phát hoàn độc lập hoặc tạo nợ giả.
- [ ] Thử hai lịch tiếp tục thắng và dừng thắng tại hạn; không vừa chuyển vừa nhả cùng quyền giữ, tiền muộn không giành sản phẩm cuối.
- [ ] Với thu hộ, tách bằng chứng giao, khách trả và đối tác chuyển; phí không trở thành khoản khách phải trả lại.
- [ ] Thử không tìm thấy và bằng chứng mâu thuẫn; chuyển kiểm đúng phạm vi, không sửa lịch sử hoặc dùng một nguồn thắng mặc định.
- [ ] Thông tin khách phản ánh mức chắc chắn thực tế; xác nhận thủ công có thẩm quyền, dấu vết và chỉ dùng dữ liệu cần thiết.

## 18. Bản đặc tả phải kết luận được điều gì?


Một bản phân tích đạt yêu cầu không chỉ nêu “cần đối soát trước khi báo chưa trả”. Nó phải giúp người thực hiện trả lời được sáu câu hỏi: hành động nào đang chờ; phần nghĩa vụ nào đang xét; đường tiền nào có thể làm thay đổi quyết định; bằng chứng nào còn thiếu; khi nào và ai kiểm tiếp; sau khi mất quyền hàng thì tiền được giải quyết ra sao.

Khi bàn giao, chọn ít nhất một ca thuận và các nhánh độc lập về chưa rõ, thu muộn sau dừng, thu thật hai lần, thu hộ chưa chuyển và hủy một phần. Với mỗi ca, đi được từ giá từng dòng tới khoản thu, phần phân bổ, số còn thiếu, nghĩa vụ hoàn và quyền hàng. Nếu một nhãn “chưa trả” không giải thích nổi các số ấy, chưa nên dùng nhãn đó làm căn cứ nhắc nợ, thu lại hoặc xử lý hàng.

Đối chiếu đúng thời điểm không nhằm trì hoãn mọi quyết định. Nó nhằm tránh quyết định nhiều hơn điều bằng chứng cho phép: chưa rõ thì không đòi khách trả lại như đã chắc không thu; đã thu thì không phủ nhận vì thiếu trang cảm ơn; đã dừng quyền hàng thì vẫn tiếp tục giải quyết tiền thật của khách.

## 19. Tài liệu tham khảo

Các tài liệu dưới đây dùng để đối chiếu khái niệm và hành vi nguồn. Chúng không thay chính sách mốc kiểm tra, giữ hàng hoặc hợp đồng thu hộ riêng của các ca giả định.

1. [Stripe Documentation — Payment status updates](https://docs.stripe.com/payments/payment-intents/verifying-status): Tra cứu trạng thái cần xử lý, chờ thu và thành công, cùng việc theo dõi kết quả độc lập với trang khách; dùng để đặt cửa xác minh trước khi nhắc trả hoặc thực hiện đơn.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu xác minh nguồn, giao lại sự kiện và thứ tự không được bảo đảm; đối chiếu vì sao thiếu bản tin hoặc tin tới sau không tự kết luận chưa thu.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, giới hạn theo khoản thu và trạng thái hoàn còn chờ/thất bại; dùng để giữ đúng nghĩa vụ khi đối chiếu sau hủy, trả một phần hoặc thu thừa.
