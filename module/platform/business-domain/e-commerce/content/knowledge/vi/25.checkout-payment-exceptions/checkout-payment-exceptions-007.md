# Xử lý sai số tiền, sai tiền tệ hoặc không nhận diện được đơn

> **Trọng tâm bài học:** Phân loại sai số tiền, sai tiền tệ và khoản chưa ghép đơn từ bằng chứng nguồn, rồi tính đúng phần đáp ứng nghĩa vụ cùng quyền hoàn từng dòng. **Nguyên tắc cốt lõi:** Giữ nguyên sự thật tiền; chỉ phân bổ bằng căn cứ hợp lệ và không để ghép tiền, gửi lại hay tiền đến muộn tự tạo thêm quyền hàng hoặc quyền hoàn.

## Mục tiêu học tập

- Phân biệt sai biểu diễn, thu thiếu/thừa thật, tiền tệ không phù hợp và liên kết nghĩa vụ chưa đủ căn cứ.
- Lập bộ bằng chứng về nguồn, danh tính, đơn vị tiền và phiên nghĩa vụ trước khi chấp nhận một phân bổ.
- Tính tiền đáp ứng, nghĩa vụ hoàn và phần đã dành cho hoàn mà không trừ cùng một quyền hai lần.
- Thiết kế kết quả duy nhất khi nhân viên, tác vụ đối chiếu, hủy và hết hạn cùng tác động lên một khoản hoặc sản phẩm cuối.
- Viết tiêu chí nghiệm thu đối chiếu được từng nguồn thu, giá thực trả của phần hàng và thông tin khách theo mức đã xác minh.

## 1. Một khoản tiền có thật chưa chắc đã trả đúng nghĩa vụ

Khách chuyển 1.020.000 đồng nhưng thiếu một chữ trong nội dung chuyển khoản. Một thông báo khác ghi “thành công” với số tiền 10.200, trong khi cửa hàng chưa biết đó là số tiền đã đổi đơn vị hay là một khoản thu thiếu. Có trường hợp nguồn thu báo đúng mã đơn nhưng tiền tệ khác với nghĩa vụ đã chốt. Nếu chỉ nhìn nhãn thành công, cửa hàng có thể giao khi chưa đủ tiền; nếu bỏ qua toàn bộ các khoản không khớp, khách lại mất dấu số tiền đã trả.

Bài toán không phải sửa số liệu cho bảng đơn hàng trông khớp. Bài toán là xác định **sự thật tiền ở nguồn**, **nghĩa vụ mà khoản tiền được phép đáp ứng** và **quyền thực hiện phần hàng hiện hành**. Ba kết luận này phải liên kết được nhưng không thay thế nhau.

Trong thương mại điện tử, sai lệch còn tác động tới giá đã chốt, lượt dùng ưu đãi, thời hạn giữ hàng, quyền hủy và số tiền được hoàn. Một khoản thu thừa 100.000 đồng không mua thêm một món hàng. Một khoản thu thiếu 30.000 đồng không cho phép tự tăng giá dòng rẻ nhất để “bù”. Khoản tiền của một đơn đã hủy vẫn phải được xử lý dù không còn hàng để giao.

Phạm vi bài là phân tích nghiệp vụ và nghiệm thu kết quả. Các thời hạn, số tiền, quy tắc phân bổ và cách chọn nguồn hoàn dưới đây là **chính sách giả định của các ca học tập**, không phải quy tắc chung của mọi cổng thanh toán, ngân hàng hoặc nhà bán.

## 2. Phân loại sai lệch trước khi chọn cách sửa

### 2.1. Ba câu hỏi độc lập

| Câu hỏi | Điều cần chứng minh | Không được suy ra từ đâu? |
|---|---|---|
| Nguồn có thực sự ghi một khoản thu không? | Kết quả có thẩm quyền, đúng môi trường/tài khoản nhận và danh tính giao dịch | Trang quay về, ảnh khách gửi hoặc số tiền dự kiến thu |
| Khoản đó thuộc nghĩa vụ nào và bằng tiền tệ nào? | Liên kết đủ căn cứ tới đúng đơn/phiên nghĩa vụ; tiền và đơn vị được diễn giải đúng | Chỉ từ số tiền giống tổng đơn hoặc tên người chuyển |
| Khoản đó tạo được quyền gì lúc này? | Phân bổ hợp lệ, nghĩa vụ hiện hành, điều kiện phương thức và quyền hàng | Chỉ từ sự thật có tiền hoặc thời điểm khách bấm trả |

Một khoản có thể đã được xác minh là tiền thật nhưng chưa đủ bằng chứng ghép vào đơn. Một khoản khác được ghép chắc chắn nhưng chỉ trả một phần. Cũng có khoản đủ tiền cho đơn cũ nhưng đơn đã hết hạn và chiếc cuối đã thuộc khách khác.

### 2.2. Bảng phân loại vận hành

| Nhóm | Ví dụ | Hướng xử lý nghiệp vụ đầu tiên |
|---|---|---|
| Sai cách biểu diễn | Trường dữ liệu dùng đơn vị quy ước khác với giao diện | Xác nhận hợp đồng đơn vị; không tự nhân/chia để vừa tổng đơn |
| Thu thiếu thật | Nghĩa vụ 1.020.000 VND, khoản thu được xác minh 990.000 VND | Ghi đúng 990.000, tính thiếu 30.000 theo chính sách |
| Thu thừa thật | Hai khoản riêng 600.000 và 520.000 trả nghĩa vụ 1.020.000 | Ghi đủ 1.120.000; tách phần đáp ứng đơn và tiền thừa |
| Đúng số nhưng sai tiền tệ | Nghĩa vụ VND, nguồn xác nhận số tương tự bằng loại tiền khác | Không cộng chéo tiền tệ; xác minh điều khoản quy đổi nếu có |
| Không xác định được đơn | Có mã giao dịch thật nhưng tham chiếu mua thiếu hoặc không khớp | Đưa vào hồ sơ chưa phân bổ; giữ dấu vết và mở đối chiếu |
| Liên kết mâu thuẫn | Thông báo trỏ đơn A nhưng hồ sơ phiên thu trỏ đơn B | Không chọn ngẫu nhiên; giữ cả bằng chứng và chặn phân bổ sai |
| Đối tượng đã hết hiệu lực | Thu đến sau hủy hoặc sau khi nghĩa vụ bị thay đổi | Giữ tiền thật, quyết định quyền lợi theo trạng thái hiện hành |
| Phí bị hiểu nhầm thành thu thiếu | Khách trả đủ, cửa hàng nhận ròng sau phí | Tách phí cửa hàng khỏi số tiền khách đã đáp ứng |

Hai nhóm có thể cùng xuất hiện. Một khoản vừa sai tiền tệ vừa không có liên kết đơn không được giải quyết bằng cách chọn duy nhất một nhãn rồi bỏ những điều kiện còn lại.

## 3. Chuẩn hóa nghĩa của “số tiền” và “tiền tệ”

### 3.1. Không dùng một cột tiền cho nhiều sự thật

Một hồ sơ thanh toán tối thiểu cần phân biệt:

- **Nghĩa vụ đã chấp nhận:** số khách phải trả cho phiên đơn, giải thích từ dòng hàng, giảm giá, phí và điều chỉnh được phép.
- **Số dự định thu:** số cửa hàng yêu cầu một lần thử thanh toán thực hiện; có thể chỉ là phần còn thiếu.
- **Số được giữ hoặc cho phép thu:** không mặc nhiên là đã thu.
- **Số thực thu được xác minh:** khoản tiền đã phát sinh theo nghĩa nghiệp vụ của nguồn.
- **Số phân bổ đáp ứng đơn:** phần của khoản thu đã được gán hợp lệ cho nghĩa vụ cụ thể.
- **Số chưa phân bổ:** tiền thật còn thiếu căn cứ ghép nghĩa vụ hoặc xử lý theo chính sách.
- **Số phải trả lại và số đã hoàn:** quyền khách được nhận lại khác với tiến độ thực hiện hoàn.
- **Phí và tiền quyết toán ròng:** chi phí hoặc luồng tiền giữa cửa hàng với đối tác, không tự làm khách thiếu tiền.

Ví dụ, nghĩa vụ là 1.020.000 VND. Nguồn chứng minh khách đã trả 1.020.000 VND, phí cửa hàng 10.200 VND, tiền quyết toán ròng 1.009.800 VND. Trong chính sách cửa hàng chịu phí của ca này, khách không nợ thêm 10.200 VND. Cũng không cộng cả 1.020.000 và 1.009.800 thành hai khoản thu.

Cũng cần phân biệt **sai lệch giữa yêu cầu thu và khoản thu thật** với **hai bằng chứng mâu thuẫn về cùng một khoản**. Nếu yêu cầu là 1.020.000 nhưng nguồn có thẩm quyền xác nhận chỉ thu 990.000, có thể xử lý như thu thiếu theo chính sách. Nếu một bản tin nói 990.000 còn kết quả tra cứu cùng giao dịch nói 1.020.000, chưa được coi đó là hai khoản hoặc chọn số tiện cho đơn. Phải làm rõ ý nghĩa, phiên bản và căn cứ kết luận của nguồn; giữ hồ sơ mâu thuẫn cho tới khi đủ bằng chứng ghi số có thẩm quyền.

### 3.2. Số không có đơn vị chưa đủ để so sánh

Một giá trị `1020000` chỉ có nghĩa khi biết trường đó biểu diễn gì, tiền tệ nào và quy ước đơn vị nào. BA cần yêu cầu nhóm tích hợp xác nhận cách diễn giải **theo hợp đồng của từng nguồn và từng trường**, không suy từ số chữ số.

| Thuộc tính cần chốt | Câu hỏi nghiệm thu |
|---|---|
| Vai trò của trường | Đây là số yêu cầu, số giữ, số đã thu, số hoàn hay số ròng? |
| Mã tiền tệ | Mã ở cấp giao dịch có khớp nghĩa vụ được tham chiếu không? |
| Đơn vị biểu diễn | Giá trị số nguyên đã là đơn vị giao dịch hay một đơn vị quy ước nhỏ hơn? |
| Quy tắc làm tròn | Áp dụng ở đâu, do ai chấp nhận, khoản chênh thuộc về ai? |
| Hướng tiền | Đây là thu, hoàn, điều chỉnh hay chuyển tiền quyết toán? |
| Phạm vi định danh | Mã có duy nhất trong tài khoản, kênh và môi trường nào? |

Không viết quy tắc “nếu lệch đúng 100 lần thì tự chia 100”. Cùng một biểu hiện có thể xuất phát từ nhầm đơn vị, nhầm giao dịch hoặc dữ liệu không hợp lệ. Chỉ được chuyển đổi biểu diễn khi đã xác minh quy ước; phải giữ được cả dữ liệu nguồn và cách diễn giải có căn cứ.

### 3.3. Sai tiền tệ không được chữa bằng sửa nhãn

Nếu nghĩa vụ được chốt bằng VND nhưng khoản thu được xác minh bằng một tiền tệ khác, không thay mã tiền tệ của khoản thu thành VND để bảng khớp. Việc đổi nhãn làm mất sự thật và có thể hoàn sai loại tiền hoặc vượt số đã thu.

Một thiết kế đa tiền tệ được phép có thể chứa giá hiển thị, giá chấp nhận, tiền tệ thu và tiền tệ quyết toán khác nhau. Khi đó phải có hợp đồng rõ về tỷ giá, thời điểm khóa, phí, làm tròn, bên chịu chênh lệch và cách hoàn. Nếu hồ sơ đã có hợp đồng ấy, khác tiền tệ chưa chắc là lỗi. Nếu chưa có, BA không tự lấy tỷ giá đang thấy trên mạng để kết luận khách đã trả đủ.

Ví dụ độc lập: đơn chốt 1.000.000 VND nhưng nguồn chỉ chứng minh một khoản 40 USD. Nếu ca không cho phép chuyển đổi để đáp ứng đơn, số được phân bổ cho nghĩa vụ VND vẫn là 0 cho tới quyết định hợp lệ; 40 USD vẫn phải được theo dõi trong sổ của USD. Không ghi vừa “đã trả 1.000.000 VND” vừa giữ nguyên 40 USD như tiền vô chủ.

## 4. Nhận diện đúng đơn mà không ghép bừa theo số tiền

### 4.1. Một chuỗi liên kết đủ sức giải thích quyết định

Trong ca đơn giản, chuỗi có thể là:

```text
Khoản thu tại nguồn
  → tài khoản/kênh nhận và mã giao dịch thực
  → lần thử hoặc tham chiếu thu đã phát hành
  → phiên nghĩa vụ của đơn
  → các dòng, số lượng và giá đã được chấp nhận
```

Không phải nguồn nào cũng cung cấp đủ mọi mắt xích tự động. Điều quan trọng là đặc tả nêu rõ thiếu mắt xích nào thì chờ, mắt xích nào có thể xác minh bằng quy trình vận hành và ai có quyền chấp nhận kết quả.

Các bằng chứng có thể được dùng trong chính sách của kênh gồm hồ sơ lần thử do cửa hàng tạo, mã tham chiếu giao dịch từ nguồn đã xác minh, tài khoản nhận riêng cho một nghĩa vụ, chứng từ đối chiếu có liên kết đáng tin cậy hoặc kết quả xác nhận thủ công theo quy trình được phê duyệt. **Không có một dấu hiệu đơn lẻ nào mặc nhiên đủ cho mọi kênh.**

### 4.2. Các dấu hiệu chỉ dùng để tìm ứng viên

Số tiền, thời gian gần nhau, tên người chuyển, số điện thoại nhập trên đơn hoặc nội dung tự do có thể giúp tìm hồ sơ cần kiểm tra. Chúng không tự trao quyền lấy tiền của một người gán cho đơn của người khác.

| Tình huống | Không nên làm | Kết quả phù hợp |
|---|---|---|
| Hai đơn cùng phải trả 1.020.000 | Chọn đơn tạo gần thời điểm thu nhất | Giữ danh sách ứng viên, đòi thêm liên kết đủ căn cứ |
| Nội dung chuyển khoản có lỗi một ký tự | Sửa chuỗi rồi ghi đã trả ngay | Kiểm tra tham chiếu nguồn và bằng chứng bổ sung theo quy trình |
| Khách gửi ảnh cùng số tiền | Coi ảnh là chứng cứ nguồn cuối cùng | Dùng làm đầu mối tra cứu; xác minh khoản thu tại nguồn |
| Thông báo ghi đơn A, hồ sơ lần thử ghi B | Tin trường thuận tiện hơn | Giữ mâu thuẫn, tạm dừng phân bổ và chỉ rõ người xử lý |
| Không tìm thấy đơn vì tham chiếu thuộc hệ thống cũ | Tạo một đơn mới để có chỗ gán tiền | Đối chiếu nguồn gốc và quyết định xử lý tiền; mua mới là giao dịch khác |

### 4.3. Một khoản chưa ghép được không phải khoản không tồn tại

Khoản thu đã xác minh nhưng chưa nhận diện được đơn cần một hồ sơ riêng, có ít nhất danh tính nguồn, số tiền và tiền tệ, trạng thái chưa phân bổ, lý do, bằng chứng đang thiếu, người phụ trách và cửa kiểm tra tiếp theo. Không tạo doanh thu giả cho một đơn bất kỳ; cũng không xóa khỏi báo cáo chỉ vì chưa có mã đơn.

Khi khách hỏi, có thể thông báo “đang đối chiếu khoản thanh toán” cùng một mã hỗ trợ phù hợp. Không trả cho người hỏi danh sách đơn của các khách khác có cùng số tiền. Hồ sơ đối chiếu chỉ chứa dữ liệu cần thiết và phân quyền theo nhiệm vụ; không yêu cầu số thẻ đầy đủ, mã bảo mật hoặc thông tin đăng nhập ngân hàng.

## 5. Mô hình tiền để không đếm hai lần hoặc hoàn vượt

### 5.1. Ba sổ có mục đích khác nhau

1. **Sổ sự thật tiền:** các khoản thu, hoàn và điều chỉnh được xác minh tại nguồn, cùng tiền tệ và danh tính.
2. **Sổ phân bổ:** khoản nào, bao nhiêu được phép đáp ứng nghĩa vụ nào; phần chưa phân bổ hoặc phải trả lại nằm ở đâu.
3. **Sổ quyền thực hiện:** phần đơn nào còn hiệu lực, đã giữ, đã giao, đã hủy hoặc đang tranh chấp.

Một thay đổi phân bổ không được tự biến thành một khoản thu mới. Ví dụ, khoản 600.000 VND đã nằm trong nhóm chưa phân bổ, sau đó được ghép đúng đơn thì chuyển trạng thái phân bổ; tổng tiền thực nhận của cửa hàng vẫn là 600.000, không thành 1.200.000.

### 5.2. Quy ước phép tính của bài

Các ký hiệu sau dùng trong **một nghĩa vụ, cùng một tiền tệ**, với giả định không có đảo thu, phí khách chịu hoặc điều chỉnh khác ngoài dữ kiện ca:

| Ký hiệu | Ý nghĩa |
|---|---|
| D | Giá trị hiện hành cửa hàng được giữ cho phần đơn còn được thực hiện, kể cả phần đã giao hợp lệ |
| C | Tổng khoản thu thật đã được xác minh và liên kết hợp lệ tới hồ sơ đơn |
| F | Tổng hoàn đã xác nhận thành công của các khoản thu trong C |
| O | Tổng nghĩa vụ phải trả lại đã được chấp nhận nhưng chưa hoàn thành; gồm cả phần đang thử hoàn |
| P | Phần của O đã dành cho các lần hoàn còn đang chờ/chưa rõ kết quả |
| A | Tiền còn lại có thể đáp ứng D sau khi giữ riêng quyền nhận lại của khách: C − F − O |

`P` là **tập con của O**, không phải một khoản phải trừ thêm lần nữa. Khi nghĩa vụ hoàn 100.000 được gửi đi nhưng chưa rõ kết quả, O vẫn 100.000 và P là 100.000. Khi hoàn thành công, O giảm 100.000, P giảm 100.000, F tăng 100.000. A không tăng chỉ vì trạng thái chuyển từ đang hoàn sang đã hoàn.

Trong ca không có thiếu hụt hoặc tiền chưa quyết định, đối chiếu mong đợi là:

```text
C = D + F + O
A = C − F − O = D
0 ≤ P ≤ O
```

Đẳng thức đầu không tự đúng ở mọi thời điểm. Khi thu thiếu, C nhỏ hơn D; khi mới phát hiện thu thừa chưa chấp nhận xử lý, có một chênh lệch cần quyết định, không được chỉnh một biến để ép bằng nhau. Nếu khoản thu còn chưa ghép nghĩa vụ hoặc khác tiền tệ thì chưa đưa vào C của đơn này.

### 5.3. Kiểm soát theo từng nguồn hoàn

Tổng đơn khớp không đủ chứng minh hoàn đúng. Mỗi khoản hoàn phải liên kết với nguồn tiền, lý do và phạm vi quyền lợi tương ứng. Với từng khoản thu đã xác minh, tổng đã hoàn cộng phần đang dành cho các lần hoàn còn hiệu lực không được vượt hạn mức thực sự được phép của nguồn đó. Việc hoàn còn phải đáp ứng quyền lợi nghiệp vụ và tuyến xử lý của kênh; chỉ “chưa vượt số đã thu” chưa phải đủ điều kiện.

Nếu một khoản hoàn chưa rõ kết quả, không mở một khoản độc lập khác chỉ vì khách gửi lại yêu cầu. Trước hết tra cứu theo danh tính đã có; chỉ thay thế lần thử khi có căn cứ và vẫn cùng một nghĩa vụ. Không gửi tiền tới tài khoản mới do người liên hệ đưa ra mà bỏ qua xác minh của quy trình được phép.

## 6. Chọn hành động cho từng loại sai lệch

### 6.1. Thu thiếu thật

Ca độc lập: đơn trả trước phải trả 1.020.000 VND, đã xác minh thu 990.000 VND, không có khoản khác. Chính sách ca yêu cầu đủ tiền toàn đơn trước bàn giao, cho trả bổ sung trong thời hạn giữ hiện hành và không tự gia hạn.

Kết quả là đã nhận 990.000, còn thiếu 30.000. Có thể hướng dẫn thanh toán đúng phần thiếu nếu lần thu cũ đã rõ và đơn còn hiệu lực. Không phát hành yêu cầu thu mới cho toàn bộ 1.020.000. Không tự giao món có giá gần 990.000 vì chưa có thỏa thuận giao từng phần, phân bổ phí và điều kiện ưu đãi tương ứng.

Nếu hết hạn rồi hủy toàn bộ, D trở về 0 theo chính sách ca và nghĩa vụ trả lại chỉ dựa trên **990.000 đã thu**, không phải tổng đơn 1.020.000. Khoản bổ sung đến sau hủy vẫn được ghi riêng và làm phát sinh xử lý tiền muộn; không tự khôi phục quyền hàng.

### 6.2. Thu thừa thật

Ca độc lập: D = 1.020.000 VND, C = 1.120.000 VND. Khi đã xác nhận chênh 100.000 là tiền thừa và chấp nhận trả lại, O = 100.000, A = 1.020.000. Nếu quyền hàng còn hợp lệ, chính sách có thể cho tiếp tục thực hiện phần đơn đúng mà không cần giả vờ khoản hoàn đã thành công.

Cửa hàng phải chốt nguồn và cách xử lý 100.000. Không đổi tổng đơn thành 1.120.000, thêm hàng, nạp ví hoặc giữ tiền cho lần mua sau nếu chưa có căn cứ và sự lựa chọn phù hợp của khách. “Thu nhiều hơn giá” không tạo sự đồng ý mua mới.

### 6.3. Tiền tệ không phù hợp

Giữ nguyên số và mã tiền tệ tại nguồn. Xác minh xem khác biệt là do hợp đồng chuyển đổi đã chấp nhận hay do sai lệch thật. Nếu không có hợp đồng chuyển đổi hợp lệ, chặn dùng khoản đó để tự kết luận đủ nghĩa vụ của tiền tệ khác; mở hồ sơ xử lý theo kênh.

Thông báo cần phân biệt “chưa xác định được cách đáp ứng nghĩa vụ” với “không có khoản thu”. Nếu phải hoàn, xác định theo khoản thu và tiền tệ tương ứng cùng điều khoản của kênh. Không hứa một số VND tương đương hoặc tự lấy tỷ giá mới nếu ca chưa có chính sách ấy.

### 6.4. Chưa nhận diện được đơn

Xác minh tiền trước, tìm ứng viên sau, chốt liên kết bằng bằng chứng đủ căn cứ rồi mới cập nhật phân bổ. Trong lúc chờ, không cấp quyền giao cho ứng viên và không tự giữ thêm sản phẩm cuối. Nếu đơn được xác định đã hủy, xử lý nghĩa vụ tiền của đơn hủy; nếu vẫn còn hiệu lực, đánh giá lại điều kiện hiện hành.

Mọi quyết định ghép, gỡ ghép hoặc đổi phân bổ cần lưu lý do, người/cơ chế có quyền và dấu vết trước–sau. Gỡ một liên kết sai không xóa giao dịch nguồn. Nếu đơn đã được giao do ghép nhầm, đó là ngoại lệ thực hiện cần giải quyết riêng; không âm thầm thu tiền của người khác để làm báo cáo hết lệch.

## 7. Quy trình đối chiếu từ tiếp nhận đến kết luận

Sơ đồ dưới đây đặt cửa kiểm tra trước từng tác động tiền và hàng. Nó không cho phép chọn một đơn chỉ để làm hết chênh lệch.

```mermaid
flowchart TD
    A["Nhận khoản hoặc bằng chứng sai lệch"] --> B{"Nguồn và danh tính nghiệp vụ đủ căn cứ?"}
    B -->|Chưa| C["Giữ hồ sơ xác minh; chưa cấp quyền tiền hoặc hàng"]
    B -->|Rồi| D["Đọc loại tiền, đơn vị và ý nghĩa trường tại nguồn"]
    D --> E{"Biểu diễn và tiền tệ có thể dùng theo hợp đồng?"}
    E -->|Chưa| F["Giữ số nguồn; làm rõ đơn vị hoặc hợp đồng chuyển đổi"]
    E -->|Có| G{"Liên kết đúng phiên nghĩa vụ đã được chốt?"}
    G -->|Chưa| H["Theo dõi chưa phân bổ hoặc mâu thuẫn; không đoán đơn"]
    G -->|Rồi| I["Hợp nhất cùng khoản; cập nhật phân bổ một lần"]
    I --> J["Tính D, C, F, O và P trên trạng thái hiện hành"]
    J --> K{"Đơn và phần hàng còn quyền thực hiện?"}
    K -->|Không| L["Không phục hồi hàng; xử lý tiền theo phạm vi đã dừng"]
    K -->|Có| M["Tách thiếu hoặc thừa; kiểm điều kiện bàn giao từng lượng"]
    L --> N{"Cần thực hiện quyền hoàn còn mở?"}
    M --> N
    N -->|Có| O["Kiểm nguồn và lần hoàn còn hiệu lực; chỉ xử lý phần được phép"]
    N -->|Không| P["Giữ kết quả, bằng chứng và công việc còn thiếu"]
    O --> Q["Đối chiếu tiền, quyền hàng và thông tin trước khi đóng"]
    P --> Q
```

Các nhánh chưa đủ căn cứ phải có người phụ trách và cửa kiểm tra tiếp theo, không mặc nhiên kéo dài hạn hàng. Bước I chuyển phân bổ của cùng khoản, không tạo thêm tiền; bước O giữ P trong O, không trừ hoặc dành cùng giá trị hai lần. Nếu quyền hay nghĩa vụ đổi giữa kiểm tra và chốt, phải đánh giá lại phần liên quan thay vì dùng ảnh chụp cũ.

Luồng được cụ thể hóa bằng các bước sau:

1. **Nhận và xác minh nguồn.** Phân biệt bản tin nguồn, kết quả tra cứu, chứng từ khách và thao tác nhân viên. Thiếu độ tin cậy thì chỉ mở hồ sơ, chưa ghi tiền hoặc cấp quyền.
2. **Nhận diện nghiệp vụ tiền.** Xác định khoản mới, bản báo lại hay dữ liệu mâu thuẫn về cùng khoản. Giữ danh tính trong đúng phạm vi nguồn/tài khoản/kênh.
3. **Đọc số tiền đúng nghĩa.** Xác định loại nghiệp vụ, tiền tệ, quy ước đơn vị, số gộp và số ròng. Không suy từ tổng đơn mong đợi.
4. **Tìm và kiểm liên kết nghĩa vụ.** Đối chiếu tham chiếu đã phát hành, phiên nghĩa vụ và bằng chứng bổ sung. Có nhiều ứng viên hoặc mâu thuẫn thì giữ chưa phân bổ.
5. **Tính tác động trên trạng thái hiện hành.** Nghĩa vụ có thể đã giảm vì hủy một dòng; quyền hàng có thể đã hết. Không lấy ảnh chụp cũ trong bản tin để ghi đè đơn.
6. **Chốt kết quả theo phạm vi được phép.** Ghi khoản thu một lần, phân bổ phần phù hợp, tách thiếu/thừa/chưa xác định và tạo nghĩa vụ xử lý cần thiết.
7. **Đánh giá quyền hàng riêng.** Chỉ tiếp tục giữ/giao phần đủ điều kiện; không vừa xuất vừa nhả cùng quyền hoặc lấy lại hàng của khách khác.
8. **Theo dõi kết quả thực hiện.** Yêu cầu hoàn không phải hoàn thành. Cập nhật thông tin khách, người phụ trách và bằng chứng kết thúc.

Từng bước phải có kết quả quan sát được. Quy trình không được kết thúc chỉ vì nhân viên chọn “đã xử lý” trong khi khoản tiền vẫn chưa có phân bổ hoặc nghĩa vụ hoàn chưa hoàn tất. Ngược lại, hồ sơ có thể được bàn giao sang đội hoàn với đầu ra rõ ràng mà không giả định mọi luồng đã kết thúc cùng lúc.

## 8. Ví dụ hoàn chỉnh: tham chiếu sai, hai khoản thu và hủy một dòng

### 8.1. Giá đã chốt và chính sách ca MOC-707

Đơn `MOC-707` trả trước bằng chuyển khoản, còn trong hạn giữ, chưa giao và chưa có thu/hoàn nào. Cửa hàng giả định cho cộng nhiều khoản thu được liên kết chắc chắn, không tính lại ưu đãi sau hủy một phần. Phí giao không hoàn khi còn hàng được giao; đủ tiền cho phần còn lại mới xét bàn giao.

| Dòng | Số lượng | Giá niêm yết mỗi đơn vị | Tiền trước giảm | Giảm đã phân bổ | Giá thực trả |
|---|---:|---:|---:|---:|---:|
| L1: áo khoác | 2 | 400.000 | 800.000 | 80.000 | 720.000, tức 360.000/áo |
| L2: túi | 1 | 300.000 | 300.000 | 30.000 | 270.000 |
| Phí vận chuyển | Không áp dụng | Không áp dụng | 30.000 | 0 | 30.000 |
| Tổng | 3 sản phẩm | Không áp dụng | 1.130.000 | 110.000 | **1.020.000 VND** |

Hai khoản chuyển thật tại nguồn là `BANK-C1` 600.000 VND và `BANK-C2` 520.000 VND. C1 có nội dung gõ sai nên lúc đầu chưa ghép đơn. C2 có liên kết được xác minh tới MOC-707. Không được cộng C1 vào đơn chỉ vì khách nói hai khoản là của mình; phải qua quy trình đối chiếu. Ca giả định sau đó có đầy đủ chứng cứ nguồn và hồ sơ tham chiếu để chốt C1 thuộc đúng nghĩa vụ, không có ứng viên cạnh tranh.

Chính sách nguồn hoàn của ca: dùng C1 đáp ứng 600.000 và C2 đáp ứng 420.000; tiền thừa 100.000 hoàn từ C2. Sau đó khách hủy 1 áo trước khi kho nhận; 360.000 do hủy được hoàn từ phần C1 đã dùng đáp ứng đơn. Mỗi khoản hoàn đi theo tuyến đã được xác minh của kênh nguồn. Đây là lựa chọn cụ thể của ca, không áp dụng máy móc cho mọi phương thức.

### 8.2. Nhật ký tiền và quyền

C, F, O, P chỉ tính các khoản đã liên kết đúng hồ sơ MOC-707. `U` trong bảng là khoản C1 đã xác minh ở nguồn nhưng còn chưa phân bổ trong tập hồ sơ đối chiếu của ca, không cộng vào C lần hai.

| Mốc | Bằng chứng/quyết định | D | C | U | F | O | P | Kết quả nghiệp vụ |
|---|---|---:|---:|---:|---:|---:|---:|---|
| M0 | Tạo đơn, giữ hợp lệ L1 = 2, L2 = 1 | 1.020.000 | 0 | 0 | 0 | 0 | 0 | Chưa được bàn giao |
| M1 | Xác minh C1 600.000 nhưng chưa đủ liên kết đơn | 1.020.000 | 0 | 600.000 | 0 | 0 | 0 | Tiền thật chưa phân bổ; không tự báo đơn trả 600.000 |
| M2 | Xác minh C2 520.000, liên kết đúng đơn | 1.020.000 | 520.000 | 600.000 | 0 | 0 | 0 | Đơn ghi đã trả 520.000; chờ đối chiếu C1, không mời thu lại mù quáng 500.000 |
| M3 | Đủ chứng cứ ghép C1; chấp nhận hoàn phần thừa | 1.020.000 | 1.120.000 | 0 | 0 | 100.000 | 0 | Chuyển phân bổ C1, không tạo khoản thu thứ ba; A = 1.020.000 |
| M4 | Gửi RF-EX từ C2 100.000, kết quả chưa rõ | 1.020.000 | 1.120.000 | 0 | 0 | 100.000 | 100.000 | Giữ cùng nghĩa vụ; chưa báo đã hoàn |
| M5 | Chấp nhận hủy L1 một áo, trước khi kho nhận | 660.000 | 1.120.000 | 0 | 0 | 460.000 | 100.000 | Nhả đúng một áo; thêm nghĩa vụ 360.000, không đổi giá túi hoặc phí |
| M6 | Gửi RF-CAN từ C1 360.000, còn đang xử lý | 660.000 | 1.120.000 | 0 | 0 | 460.000 | 460.000 | A vẫn 660.000; P không được trừ thêm ngoài O |
| M7 | Xác nhận RF-CAN thành công, RF-EX vẫn chưa rõ | 660.000 | 1.120.000 | 0 | 360.000 | 100.000 | 100.000 | Hủy đã hoàn 360.000; thu thừa còn phải trả 100.000 |
| M8 | Kiểm quyền hiện hành và giao L1 một áo, L2 một túi | 660.000 | 1.120.000 | 0 | 360.000 | 100.000 | 100.000 | Được xét giao phần hợp lệ vì A = 660.000; không giao áo hủy |
| M9 | RF-EX thành công; bản tin C1/C2 và hai kết quả hoàn đến lại | 660.000 | 1.120.000 | 0 | 460.000 | 0 | 0 | Thu ròng 660.000; không thu, hoàn, giao hoặc giữ thêm |

M2 là điểm dễ đưa ra hướng dẫn sai: nhìn riêng sổ đơn thấy còn thiếu 500.000 nhưng đang có C1 600.000 cần làm rõ. Chính sách ca ưu tiên đối chiếu khoản đã biết trước khi mở yêu cầu trả mới, trong phạm vi hạn giữ đang có. Không gọi trạng thái đối chiếu là tự gia hạn giữ hàng.

Ở M5, `D = 1.020.000 − 360.000 = 660.000`. Nghĩa vụ hoàn tổng là `100.000 + 360.000 = 460.000`. Sau M7:

```text
C = 1.120.000
F =   360.000
O =   100.000  (đã bao gồm P = 100.000)
A = C − F − O = 660.000 = D
```

Không tính `A = C − F − O − P`; cách đó giữ riêng cùng 100.000 hai lần. Cũng không xóa O sau khi gửi RF-EX vì chưa có bằng chứng tiền đã trả khách.

### 8.3. Đối chiếu nguồn và kết quả cuối

| Nguồn thu | Thu thật | Hoàn thu thừa | Hoàn do hủy | Giữ lại ròng cuối |
|---|---:|---:|---:|---:|
| BANK-C1 | 600.000 | 0 | 360.000 | 240.000 |
| BANK-C2 | 520.000 | 100.000 | 0 | 420.000 |
| Tổng | **1.120.000** | **100.000** | **360.000** | **660.000** |

660.000 khớp áo giữ lại 360.000 + túi 270.000 + phí 30.000. Từng khoản hoàn có nguồn và lý do, không chỉ một số hoàn tổng. Việc tiền thừa xuất phát từ C2 không có nghĩa C2 được dùng gánh mọi quyền hoàn nếu vượt phạm vi của nguồn; lựa chọn phân bổ và nguồn hoàn đã được chốt cho ca.

Kết quả hàng: ban đầu giữ hai áo và một túi; hủy giải phóng đúng một áo; sau đó bàn giao một áo và một túi. Không giao thêm một bộ hàng hoặc tạo đơn thứ hai chỉ vì có hai khoản thu. Tin thu đến lại không khôi phục áo đã hủy hoặc tạo lại lượt ưu đãi.

### 8.4. Vì sao chọn các quyết định thiết kế này?

1. **Giữ C1 chưa phân bổ trước khi đủ liên kết:** M1 công nhận 600.000 tiền thật mà chưa cấp nó cho MOC-707. Nhờ vậy không tước tiền của một ứng viên khác; M3 chỉ chuyển phân bổ, không tăng tổng tiền tại nguồn.
2. **Dùng phiên giá và số lượng đã chấp nhận:** áo hủy mang quyền 360.000, không phải giá niêm yết 400.000. Phần giữ 660.000 vẫn giải thích được theo áo, túi và phí mà không chuyển ưu đãi sang món khác.
3. **Tách hai lý do và hai nguồn hoàn:** RF-EX 100.000 dùng C2; RF-CAN 360.000 dùng C1. Một kết quả hoàn hủy không thể xóa công việc hoàn thừa hoặc làm nguồn C2 gánh nhầm toàn bộ 460.000.
4. **Giữ P là phần đã dành trong O:** M7 vẫn có O = P = 100.000, nên A = 660.000. Cách biểu diễn này vừa bảo vệ khoản chưa rõ khỏi bị hoàn chồng vừa không chặn giao do trừ lại cùng giá trị.
5. **Kiểm quyền hàng sau ghép tiền:** M8 dùng lượng hiện hành một áo, một túi; M9 chỉ bổ sung bằng chứng của các khoản cũ. Đủ tổng thu không tự đảo hủy, nhân giữ chỗ hoặc sinh lần bàn giao thứ hai.

### 8.5. Nhánh thay thế: chỉ xác định được C1 sau khi đơn đã hủy

Đây là **nhánh độc lập thay M3–M9**, không cộng dồn với nhật ký chính. Giả sử sau M2, đơn hết hạn, được hủy toàn bộ theo chính sách và phí giao cũng được bỏ. D = 0, quyền áo/túi đã nhả; túi cuối được một khách khác giữ hợp lệ. C2 520.000 có nghĩa vụ hoàn. Sau đó C1 600.000 được ghép chắc chắn vào đơn cũ thì tổng tiền phải xử lý là 1.120.000.

Nếu chưa có khoản hoàn nào thành công hoặc đang xử lý, tổng nghĩa vụ cần trả lại là 1.120.000, phân nguồn C1 600.000 và C2 520.000. Nếu C2 đã được gửi hoàn trước đó, phải nhận diện nghĩa vụ và tiến độ sẵn có để không mở một khoản 520.000 lần nữa. Không hoàn 1.020.000 chỉ vì đó là giá đơn gốc; cũng không chỉ hoàn phần thừa 100.000 vì toàn bộ nghĩa vụ bán đã hết.

Khách được thông báo đã ghi nhận tiền và đang xử lý theo hồ sơ đơn hủy. Không hứa giao chiếc túi đã thuộc khách khác, không lấy thời điểm chuyển C1 để tự đảo quyết định hủy, và không tự tạo đơn mua mới thay người mua.

## 9. Khi nhiều tác động cùng tranh chấp một khoản tiền hoặc sản phẩm cuối

### 9.1. Nhân viên và tác vụ tự động cùng ghép tiền

Cùng khoản C1 không thể vừa được nhân viên gán cho đơn A vừa được tác vụ tự động gán đầy đủ cho đơn B. Nghiệm thu cần kiểm kết quả cuối duy nhất theo phạm vi phân bổ cho phép và bằng chứng có thẩm quyền, không chỉ kiểm mỗi bên đều “đã tìm thấy chưa phân bổ” trước khi làm.

Trong ca không cho một khoản đáp ứng nhiều nghĩa vụ, tổng phân bổ của khoản đó không được vượt số có thể phân bổ và không xuất hiện ở hai đơn đồng thời. Nếu nghiệp vụ có cho chia khoản, phải có các phần minh bạch, tổng không vượt hạn mức và không làm mất dấu chủ thể/nghĩa vụ gốc. Bài này không mặc nhiên cho phép chia tiền chưa rõ chủ sang nhiều đơn để xóa chênh lệch.

### 9.2. Ghép đúng tiền không thắng ngược một quyết định hết hạn đã chốt

Tiền có thể được biết sau khi hàng đã cấp cho người mua khác. BA phải yêu cầu một điểm phân xử có thẩm quyền giữa xác nhận đơn và hết hạn, đồng thời chỉ rõ kiểm lại quyền hàng tại quyết định thực hiện. “Tiền phát sinh trước” và “cửa hàng đã chấp nhận thực hiện trước” là hai mốc khác nhau.

Nếu chính sách ban đầu bảo đảm chấp nhận theo mốc thu ở nguồn, phải có cơ chế bảo vệ nguồn hàng và cách xử lý thời gian chờ đã chốt. Không được đến lúc thiếu hàng mới tự chọn chính sách có lợi cho việc đóng hồ sơ.

### 9.3. Chấp nhận hủy trong lúc đang xử lý hoàn thu thừa

Hai nguyên nhân hoàn cần hai hồ sơ quyền lợi có liên kết, không phải hai lần viết lại một cột “cần hoàn”. Trong ví dụ chính, O tăng từ 100.000 lên 460.000 sau hủy. Nếu callback của RF-EX đến cùng lúc, phải bảo toàn kết quả: tổng đã hoàn và tổng còn phải hoàn cộng lại 460.000, không xóa nghĩa vụ hủy 360.000 do dùng một ảnh chụp cũ.

Cùng yêu cầu hủy gửi lại không tạo thêm 360.000. Hoàn thu thừa thành công không phục hồi áo đã hủy. Không dùng một nhãn “đã hoàn” cấp đơn để che việc một lý do đã xong còn lý do khác chưa xong.

### 9.4. Sửa đơn không được đổi dữ kiện của khoản thu

Nếu đơn đổi từ D cũ sang D mới theo một thay đổi được chấp nhận, khoản C vẫn giữ sự thật nguồn. Hệ thống tính lại phần đáp ứng/thiếu/thừa và quyền hoàn trên phiên nghĩa vụ mới. Không sửa số đã thu từ 1.120.000 xuống 660.000 để làm mất chênh; cũng không lấy giỏ hàng hiện tại thay ảnh chụp đơn đã chốt.

## 10. Thông tin cho khách, quyền nhân viên và kết thúc hồ sơ

### 10.1. Thông điệp bám mức đã biết

| Trạng thái đã xác minh | Cách diễn đạt phù hợp | Cách diễn đạt gây sai quyền lợi |
|---|---|---|
| Có khoản tiền đang đối chiếu liên kết | “Đang đối chiếu khoản thanh toán; chưa cần trả lại theo yêu cầu cũ trong lúc kiểm tra này.” Kèm hạn/phạm vi hỗ trợ thực tế | “Không có tiền, hãy trả lại toàn bộ” |
| Thu thiếu đã rõ, đơn còn hiệu lực | “Đã ghi nhận 990.000 VND; còn 30.000 VND theo đơn và hạn hiện hành.” | “Thanh toán thất bại” hoặc yêu cầu lại cả tổng |
| Thu thừa, nghĩa vụ hoàn mới được chấp nhận | “Đã ghi nhận trả thừa 100.000 VND; đang chuẩn bị/xử lý hoàn theo hồ sơ.” | “Bạn đã nhận hoàn 100.000” |
| Khác tiền tệ chưa có hợp đồng chuyển đổi | “Khoản thanh toán cần được đối chiếu về tiền tệ trước khi xác nhận đáp ứng đơn.” | Tự công bố giá trị quy đổi hoặc coi không hề có khoản thu |
| Tiền đã đủ nhưng đơn đã hủy | “Đã ghi nhận tiền cho đơn đã hủy; quyền xử lý tiền được theo dõi riêng.” | “Đơn tự khôi phục và chắc chắn giao” |
| Một trong hai khoản hoàn đã xong | Nêu đúng phần đã hoàn và phần còn đang xử lý | Gộp cả đơn thành “đã hoàn tất” |

Thông điệp “chưa cần trả lại” chỉ dùng khi cửa hàng thực sự có chính sách giữ yêu cầu thu mới trong cửa kiểm tra đã xác định. Không để khách hiểu đơn được giữ hàng vô thời hạn. Nếu cần khách cung cấp tham chiếu, hướng dẫn đúng dữ liệu tối thiểu và kênh tiếp nhận an toàn.

### 10.2. Thao tác thủ công không được bỏ mọi cửa kiểm tra

Nhân viên có quyền xử lý không đồng nghĩa có quyền sửa số tiền nguồn hoặc tự phê duyệt hoàn sang nơi nhận mới. Một quyết định thủ công nên có: căn cứ, phạm vi, lý do, người phê duyệt theo chính sách, thời điểm, phiên dữ liệu và kết quả trước–sau. Các ngưỡng phê duyệt là lựa chọn của doanh nghiệp, không bịa một mức chung.

Tối thiểu cần phân biệt quyền xem bằng chứng, đề xuất ghép, chấp nhận ghép/gỡ ghép, duyệt xử lý tiền và xác nhận kết quả. Cùng khoản đã có thao tác đang xử lý phải hiển thị để tránh hai người cùng “giải cứu” rồi hoàn hai lần.

### 10.3. Khi nào có thể đóng?

Một hồ sơ ghép tiền có thể kết thúc khi liên kết được chốt đúng và phần chưa giải quyết đã bàn giao rõ. Hồ sơ hoàn chỉ kết thúc theo bằng chứng kết quả và chính sách xử lý ngoại lệ của kênh. Toàn bộ ca không thể gọi hoàn tất chỉ vì đơn đã hủy hoặc giao xong.

Gói đối chiếu cần trả lời được: tiền nào đã có, thuộc ai/nghĩa vụ nào theo căn cứ nào, phần nào được giữ, phần nào đã trả lại, còn chờ điều gì, ai chịu trách nhiệm và quyền hàng cuối cùng là gì. Chỉ lưu dữ liệu cần thiết cho các câu hỏi đó, không sao chép thông tin thanh toán nhạy cảm vào ghi chú rộng quyền xem.

## 11. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| Mọi kết quả thành công đều làm đơn trả đủ | Thu thiếu vẫn giao hoặc tiền khác loại được cộng vào | Tách xác minh khoản thu, phân bổ nghĩa vụ và cửa giao |
| Tự nhân/chia số cho vừa tổng | Che nhầm đơn vị hoặc nhầm giao dịch | Đối chiếu hợp đồng trường và giữ dữ liệu nguồn |
| Sửa mã tiền tệ theo đơn | Báo cáo tiền sai và hoàn sai loại tiền | Giữ sự thật nguồn; chỉ chuyển đổi theo hợp đồng đã chốt |
| Lấy tiền quyết toán ròng so tổng phải trả | Khách bị đòi phần phí cửa hàng chịu | Tách số khách đã đáp ứng, phí và chuyển tiền đối tác |
| Gán khoản chưa rõ cho đơn trùng số tiền đầu tiên | Giao cho sai người và mất tiền của người khác | Dùng số tiền làm đầu mối, chốt liên kết bằng bằng chứng đủ căn cứ |
| Xóa tiền chưa ghép khỏi báo cáo | Tiền thật không có người xử lý | Có sổ chưa phân bổ, lý do, người phụ trách và cửa kiểm tra |
| Ghép tiền là tạo một khoản thu mới | Tổng cửa hàng tăng gấp đôi | Chuyển phân bổ của cùng danh tính, không tạo sự thật tiền mới |
| Chỉ chống lặp theo mã thông báo | Tin mã khác về cùng khoản tăng C | Nhận diện nghiệp vụ tiền trong đúng phạm vi nguồn |
| Chống lặp theo mã đơn | Bỏ sót khoản thứ hai thật và tiền thừa | Cho đơn liên kết nhiều khoản có danh tính riêng |
| Thu thừa thì tăng tổng đơn hoặc nạp ví | Tự thay giao dịch và tước lựa chọn khách | Tách nghĩa vụ trả lại; xử lý theo chính sách và lựa chọn hợp lệ |
| Thu thiếu thì mời trả lại toàn bộ | Khách có thể bị thu hai lần tổng đơn | Làm rõ khoản cũ, tính phần còn thiếu, kiểm hạn và quyền hiện hành |
| P bị trừ thêm dù đã nằm trong O | Tiền đáp ứng phần còn lại bị giảm giả | Chốt quan hệ tập con; kiểm chuyển O/P sang F khi hoàn thành |
| Gửi hoàn là xóa nghĩa vụ | Khách chưa nhận tiền nhưng hồ sơ đã đóng | Giữ tiến độ đang chờ/chưa rõ; chỉ xác nhận theo chứng cứ kết quả |
| Có tiền muộn thì giành lại sản phẩm cuối | Hai đơn cùng có quyền giao một đơn vị | Tách sự thật tiền và điểm phân xử chấp nhận/hết hạn |
| Cập nhật hủy bằng ảnh chụp tiền cũ | Một nghĩa vụ hoàn ghi đè nghĩa vụ khác | Theo dõi từng lý do/quyền lợi và kiểm kết quả đồng thời |
| Gỡ ghép sai bằng cách xóa giao dịch nguồn | Mất lịch sử và không truy được người hưởng | Giữ giao dịch, điều chỉnh phân bổ có dấu vết và xử lý hậu quả riêng |

## 12. Tiêu chí nghiệm thu cần đo được tiền và quyền

Các tiêu chí dưới đây là bộ khung cho chính sách của bài; khi bàn giao phải đưa vào đúng mã, tiền tệ, dữ kiện và nguồn bằng chứng của kênh đang triển khai.

| Mã | Cho trước và sự kiện | Kết quả bắt buộc |
|---|---|---|
| AC01 | Đơn 1.020.000 VND; chỉ có chứng cứ thu 990.000 VND | Ghi 990.000, thiếu 30.000; không tự báo trả đủ hoặc giao theo ca trả trước toàn đơn |
| AC02 | AC01 còn hiệu lực; phát hành trả bổ sung | Chỉ số thiếu hiện hành được yêu cầu; không tạo nghĩa vụ 1.020.000 mới hoặc tự kéo hạn giữ |
| AC03 | Khách trả đủ 1.020.000; quyết toán ròng 1.009.800 do phí cửa hàng chịu | Đơn không phát sinh nợ 10.200; phí và quyết toán không thành khoản khách thu thêm |
| AC04 | Giá trị nguồn có quy ước đơn vị đã xác minh khác giao diện | Diễn giải theo hợp đồng, giữ dấu vết nguồn; không dùng phép thử nhân/chia để ép khớp |
| AC05 | Nghĩa vụ VND; thu USD, ca không có hợp đồng chuyển đổi | Không cộng vào phần đáp ứng VND; vẫn có hồ sơ khoản USD và hướng xử lý |
| AC06 | Hai đơn cùng tổng; khoản thu chưa có tham chiếu đủ căn cứ | Không gán tự động chỉ theo tiền/thời gian; không mở quyền giao cho cả hai |
| AC07 | C1 đã nằm trong sổ chưa phân bổ; đủ chứng cứ ghép đúng đơn | U giảm, C của đơn tăng tương ứng; tổng tiền thực nguồn không tăng và không có khoản thu mới |
| AC08 | Tham chiếu thông báo và hồ sơ lần thử trỏ hai đơn khác nhau | Mở mâu thuẫn, bảo toàn bằng chứng; chưa cấp quyền từ liên kết chưa chốt |
| AC09 | C1 và C2 là hai khoản thu thật, tổng 1.120.000 cho D = 1.020.000 | Ghi đủ tiền thật, tạo xử lý thừa 100.000; không coi C2 là bản sao chỉ vì cùng đơn |
| AC10 | Một khoản được báo lại bằng mã thông báo mới | C không tăng, phân bổ và quyền hàng đã thực hiện không lặp |
| AC11 | Hai người cùng ghép một khoản vào hai đơn trong ca cấm chia khoản | Chỉ một kết quả phân bổ hợp lệ; không để cùng hạn mức được dùng hai lần |
| AC12 | Hoàn thu thừa 100.000 chưa rõ, khách gửi lại yêu cầu | O/P vẫn bảo vệ cùng 100.000; tra cứu cùng hồ sơ, không mở nghĩa vụ độc lập |
| AC13 | Hủy một áo 360.000 trong khi thu thừa 100.000 chưa hoàn | D giảm đúng 360.000; O tổng thành 460.000 trước kết quả hoàn; hai lý do không ghi đè |
| AC14 | RF-CAN hoàn thành 360.000, RF-EX 100.000 còn chờ | F = 360.000, O = P = 100.000; A = 660.000, không trừ P hai lần |
| AC15 | RF-EX sau đó thành công và cả hai kết quả đến lặp | F cuối 460.000, O/P = 0; thu ròng 660.000; không phát thêm hoàn |
| AC16 | Ghép được tiền sau hủy toàn bộ và túi cuối đã thuộc khách khác | Ghi tiền, xử lý quyền hoàn hiện hành; không phục hồi đơn hoặc cướp quyền giữ |
| AC17 | Gỡ ghép sai sau quyết định có thẩm quyền | Tiền nguồn vẫn còn; phân bổ trước–sau truy được; hậu quả giao/hoàn sai được mở xử lý riêng |
| AC18 | Màn hình thông báo mới gửi hoàn nhưng chưa có xác nhận | Chỉ nói đang xử lý/đang xác minh phù hợp; không khẳng định khách đã nhận tiền |

Ngoài kết quả cuối, cần quan sát tại các điểm gián đoạn: sau xác minh tiền nhưng trước phân bổ, sau ghi phân bổ nhưng trước cập nhật đơn, sau duyệt hoàn nhưng trước kết quả. Khi tiếp tục, chỉ hoàn tất phần hợp lệ còn thiếu, không làm lại toàn bộ tác động từ đầu.

## 13. Bài thực hành

Các bài dưới đây **độc lập**, không cộng tiền hoặc trạng thái giữa các bài. Người học nên viết quyết định, số liệu và bằng chứng cần có trước khi mở đáp án.

### Bài 1. Thu thiếu hay cửa hàng chịu phí?

Đơn `THIEU-01` đã chốt 880.000 VND, trả trước toàn đơn, còn hạn giữ. Từng tình huống sau là một nhánh thay thế:

- A: nguồn có thẩm quyền xác nhận đã thu 850.000 VND, chưa có khoản khác.
- B: nguồn xác nhận khách đã trả 880.000 VND; phí cửa hàng chịu 8.800, tiền quyết toán ròng 871.200.
- C: cùng khoản A được gửi lại bằng hai mã thông báo mới, và khách hỏi có nên trả lại toàn bộ không.

Nộp bảng số đã đáp ứng, số thiếu, quyền giao, hướng trả tiếp/đối chiếu và hai tiêu chí chống tính trùng. Không giả định khoản thiếu tự được miễn hoặc thời hạn được gia hạn.

<details>
<summary>Tự đối chiếu Bài 1</summary>

A: ghi thực thu 850.000, thiếu 30.000; chưa được bàn giao theo chính sách toàn đơn. Nếu khoản cũ đã rõ và đơn vẫn hợp lệ, chỉ mở yêu cầu cho 30.000 hiện hành. Không sửa C thành 880.000 hoặc gọi 30.000 là phí khi dữ kiện không nói vậy.

B: phần khách đã đáp ứng là 880.000, thiếu 0. Phí 8.800 là chi phí cửa hàng trong ca; 871.200 không phải giá trị để đòi khách thêm. Quyền giao vẫn phải kiểm điều kiện hàng hiện hành, không suy đủ tiền là đã giao.

C: là A với thông báo lặp, không phải ba khoản 850.000. Tổng vẫn 850.000, thiếu 30.000. Không mời trả lại toàn bộ 880.000 và không hoàn “hai khoản trùng” không tồn tại. Hai tiêu chí có thể là: cùng danh tính thu qua mã tin khác không tăng tổng; yêu cầu trả tiếp dựa trên 30.000 hiện hành và không mở lại tổng đơn khi khách gửi lại cùng yêu cầu.

</details>

### Bài 2. Giống số nhưng khác tiền tệ và thiếu liên kết

Hai đơn `V-21`, `V-22` cùng chốt 900.000 VND, đều còn hạn giữ. Hồ sơ đối chiếu có:

| Khoản | Kết quả nguồn đã xác minh | Liên kết hiện có |
|---|---|---|
| X | 900.000 VND | Chưa có tham chiếu đủ căn cứ; thời gian gần cả hai đơn |
| Y | 35 USD | Tham chiếu chắc chắn tới V-21 |
| Z | Một bản tin mới về đúng X, cùng số và cùng tiền tệ | Vẫn chưa đủ liên kết đơn |

Ca không có hợp đồng cho USD đáp ứng nghĩa vụ VND, không có tỷ giá và không có khoản thu nào khác. Một nhân viên đề nghị “gán X cho V-22, đổi Y thành 900.000 VND của V-21 để giao cả hai”.

Nêu điều cần chặn, tiền nào được ghi ở đâu, bằng chứng nào còn thiếu và cách trả lời khách mà không tiết lộ đơn của người khác. Có được tự hứa hoàn Y bằng 900.000 VND không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

Chặn cả hai thao tác suy diễn. X là một khoản 900.000 VND thật chưa phân bổ, Z chỉ là báo lại X nên tổng chưa phân bổ không tăng thành 1.800.000. Không chọn V-22 chỉ vì để mỗi đơn trông có một khoản. Cần liên kết có căn cứ từ nguồn/lần thử hoặc quy trình đối chiếu được chấp nhận; thời điểm và số tiền chỉ tạo ứng viên.

Y là khoản 35 USD có liên kết V-21 nhưng không tự đáp ứng 900.000 VND vì ca không có hợp đồng chuyển đổi. Giữ số và tiền tệ tại nguồn; mở xử lý sai tiền tệ theo kênh. Phần đáp ứng nghĩa vụ VND của cả hai đơn chưa thể ghi đủ từ các dữ kiện này. Không tự cấp quyền giao cho cả hai.

Thông tin khách là đang đối chiếu khoản và phần liên kết/tiền tệ cần xác minh, chỉ yêu cầu tham chiếu tối thiểu phù hợp. Không đưa tên, mã hoặc chi tiết đơn của ứng viên khác. Không hứa hoàn 900.000 VND cho Y: phải theo khoản 35 USD và quy trình/điều khoản phù hợp, chưa có căn cứ tự định giá quy đổi.

</details>

### Bài 3. Thu thừa rồi hủy một đơn vị

Đơn độc lập `THUA-31` có 2 hộp trà, giá 200.000/hộp, và 1 bình giá 300.000. Giảm 70.000 phân bổ theo tỷ trọng tiền hàng; phí giao 25.000. Giữ nguyên phân bổ khi hủy một phần, không hoàn phí nếu vẫn giao phần còn lại. Kho chưa nhận; hàng còn được giữ hợp lệ.

Hai khoản thật đã ghép đúng đơn: C1 400.000 VND và C2 300.000 VND. Chính sách dùng C1 trước, phần còn thiếu từ C2; tiền thừa hoàn từ C2. Khách hủy 1 hộp trà và được chấp nhận; khoản hoàn do hủy lấy từ C1. Cả hai lần hoàn đã gửi. Sau đó chỉ khoản hoàn do hủy được xác nhận xong, khoản thừa vẫn chưa rõ; các thông báo thu đến lặp.

Tính giá thực trả từng đơn vị, D ban đầu và sau hủy, C/F/O/P/A tại thời điểm cuối. Nêu nguồn từng khoản hoàn, số hàng tối đa được xét giao và ba tiêu chí nghiệm thu. Không tính P hai lần.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Tiền hàng 700.000. Giảm của dòng trà là 40.000, nên hai hộp còn 360.000, tức 180.000/hộp. Giảm bình 30.000, bình còn 270.000. D ban đầu là 360.000 + 270.000 + 25.000 = 655.000.

C = 400.000 + 300.000 = 700.000, tiền thừa 45.000 từ C2. Hủy một hộp làm D còn 475.000; thêm nghĩa vụ hoàn 180.000 từ C1. Tổng hai quyền hoàn là 225.000. Khi cả hai đã gửi nhưng chưa xong, O = P = 225.000, F = 0.

Tại thời điểm cuối đề bài: hoàn hủy 180.000 đã xong nên F = 180.000; hoàn thừa 45.000 chưa rõ nên O = P = 45.000. A = 700.000 − 180.000 − 45.000 = 475.000 = D. Tin thu lặp không đổi các số. Nếu mọi điều kiện hàng vẫn đúng, tối đa xét giao một hộp trà và một bình, không giao hộp hủy hoặc tạo hàng vì hai khoản thu.

Nguồn C1: thu 400.000, hoàn hủy 180.000, giữ ròng 220.000. Nguồn C2: thu 300.000, phải hoàn thừa 45.000, sau khi xong sẽ giữ ròng 255.000. Cuối cùng giữ 475.000, khớp trà 180.000 + bình 270.000 + phí 25.000.

Ba tiêu chí mẫu: (1) hai khoản thật tăng C lên 700.000 nhưng một bản báo lại không làm C vượt số đó; (2) hủy một hộp tạo quyền hoàn 180.000 theo giá phân bổ, không phải 200.000 và không xóa nghĩa vụ thừa 45.000; (3) khi hoàn hủy xong còn hoàn thừa chờ thì F = 180.000, O = P = 45.000, không mở hoàn thừa lần hai và không trừ P thêm lần nữa.

</details>

### Bài 4. Ghép được khoản chuyển sau khi sản phẩm cuối đã thuộc khách khác

Đơn `MUON-41` có D gốc 720.000 VND, trả trước, chính sách hủy toàn bộ khi hết hạn nếu chưa đủ căn cứ chấp nhận. Hai khoản thật C1 500.000 và C2 250.000 đã xuất hiện tại nguồn. Trước hết hạn chỉ C1 được ghép chắc chắn; C2 đang chưa phân bổ. Hết hạn, hủy đã được chốt, phí cũng bỏ, D = 0. Bình cuối được đơn khác giữ hợp lệ.

Cửa hàng đã gửi hoàn toàn bộ C1 500.000 và chưa rõ kết quả. Sau đó đủ bằng chứng ghép C2 vào MUON-41. Hai nhân viên cùng bấm “xử lý tiền muộn”; đồng thời bản báo C2 đến lại. Không có khoản hoàn thành công nào ở thời điểm đang xét.

Lập bảng C/F/O/P và phần hoàn còn chưa dành. Có được dùng 30.000 thừa so giá gốc làm toàn bộ khoản cần hoàn không? Có được phục hồi đơn vì cộng C1/C2 đã vượt 720.000 không? Nêu kết quả cuối duy nhất cần nghiệm thu khi hai người cùng thao tác.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Sau ghép chắc chắn, C = 750.000, F = 0. Vì D đã bằng 0 và ca hủy toàn bộ không còn nghĩa vụ bán, O tổng là 750.000, không phải chỉ 30.000 thừa theo giá gốc. P đã có 500.000 của lần hoàn C1 đang chờ. Phần nghĩa vụ chưa dành cho lần hoàn là 250.000 từ C2. C2 chuyển từ chưa phân bổ sang hồ sơ đơn, không tạo một khoản thu thứ ba khi bản báo đến lại.

Không gửi lại 500.000 C1 như một nghĩa vụ mới; phải giữ và tra cứu lần đang chờ. Khi hai người xử lý C2, cuối cùng chỉ một phạm vi hoàn 250.000 được dành theo quy trình, không có hai khoản độc lập cùng tiêu thụ quyền ấy. Sau khi đã dành đủ cả hai, O = P = 750.000 cho tới kết quả; A = 750.000 − 0 − 750.000 = 0 = D.

Không phục hồi MUON-41 hay giành bình của đơn khác. Khoản tiền đến/được nhận diện muộn là sự thật tài chính, không tự đảo một quyết định hủy đã có hiệu lực. Mua lại cần một quyết định mới có đủ nguồn và sự chấp nhận phù hợp, không thuộc quyền tự xử lý của người ghép tiền.

Nghiệm thu phải quan sát đồng thời C chỉ 750.000, một lần hoàn C1 còn được nhận diện, tối đa một phạm vi hoàn C2 250.000, không phát thêm giữ/giao và thông tin khách vẫn phân biệt tiền đang hoàn với tiền đã hoàn. Khi tất cả hoàn thành công, F = 750.000, O/P = 0, thu ròng 0; bản tin kết quả lặp không thay các số đó.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao khoản thu đã xác minh nhưng chưa ghép đơn vẫn phải xuất hiện trong hồ sơ vận hành, nhưng chưa được cộng vào C của một ứng viên?
2. Vì sao cùng một số nguồn không thể được diễn giải bằng cách thử nhân hoặc chia cho đến khi bằng tổng đơn?
3. Khác tiền tệ giữa khoản thu và nghĩa vụ có luôn là lỗi không? Cần điều kiện nào để kết luận đáp ứng nghĩa vụ?
4. Tại sao P không được trừ thêm sau O, và vì sao gửi yêu cầu hoàn chưa làm O biến mất?
5. Khi cùng khoản tiền được gỡ khỏi một liên kết sai rồi ghép đúng, những dữ kiện nào phải giữ nguyên và những dữ kiện nào được thay đổi có kiểm soát?
6. Vì sao ghép được đủ tiền sau quyết định hủy không tự cho phép lấy lại sản phẩm cuối đã thuộc người khác?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Tiền thật vẫn tạo trách nhiệm đối chiếu và giải quyết nên không được xóa khỏi sổ nguồn. C của một đơn lại chỉ chứa khoản đã liên kết hợp lệ; cộng sớm theo số tiền giống nhau có thể cấp tiền và quyền giao cho sai người. Hồ sơ chưa phân bổ giữ sự thật cùng lý do chờ mà không đoán quan hệ.
2. Giá trị còn phụ thuộc tiền tệ, đơn vị, loại nghiệp vụ và trường dữ liệu. Phép thử cho khớp kỳ vọng không chứng minh hợp đồng nguồn và có thể che một khoản thu thiếu thật. Chỉ chuyển biểu diễn khi đã xác minh quy ước, đồng thời giữ giá trị nguồn và cách diễn giải có căn cứ.
3. Không luôn. Một mô hình đa tiền tệ hợp lệ có thể tách tiền hiển thị, tiền thu và tiền quyết toán. Muốn dùng khoản đó đáp ứng nghĩa vụ phải có hợp đồng chuyển đổi đã chấp nhận về liên kết, tỷ giá/mốc khóa, phí, làm tròn và cách hoàn; nếu chưa có thì không tự đổi nhãn hoặc lấy tỷ giá hiện tại để gán đủ tiền.
4. P là phần O đang được thực hiện, không phải một nghĩa vụ khác. Trừ cả hai làm giảm giả tiền đáp ứng D; xóa O khi mới gửi lại giải phóng giả tiền thuộc khách. Khi cùng lần hoàn thành công, F tăng, O và P giảm tương ứng; khi chưa rõ, tiếp tục bảo vệ cùng phần đang dành.
5. Danh tính khoản thu, số tiền, tiền tệ và lịch sử bằng chứng nguồn không đổi vì việc ghép. Liên kết/phần phân bổ được điều chỉnh theo căn cứ và thẩm quyền, có dấu vết trước–sau; tổng nguồn không tăng. Nếu liên kết sai từng gây giao hoặc hoàn nhầm, phải xử lý hậu quả riêng, không xóa lịch sử để che chênh lệch.
6. Quyết định tiền không thay thế hiệu lực của quyết định hàng. Theo nhánh hủy của bài, đơn đã dừng và quyền hàng đã nhả nên tiền được ghép tạo trách nhiệm xử lý hoàn, không cấp quyền mới. Muốn mua lại cần nguồn và sự chấp nhận hợp lệ; không dùng mốc thu sớm để tự lùi lịch sử hay thu hồi quyền khách sau.

</details>

## 15. Checklist nghiệm thu

- [ ] Xác minh loại nghiệp vụ, nguồn, tài khoản/kênh, môi trường và danh tính trước khi ghi một khoản thu thật.
- [ ] Chốt ý nghĩa trường, mã tiền tệ và quy ước đơn vị; giữ dữ liệu nguồn, không nhân/chia hoặc đổi nhãn chỉ để khớp tổng.
- [ ] Tách nghĩa vụ đã chấp nhận, số dự định thu, số thực thu, phí và quyết toán; phí cửa hàng chịu không thành nợ khách.
- [ ] Khoản chưa đủ liên kết có hồ sơ chưa phân bổ, bằng chứng thiếu, người phụ trách và cửa kiểm tra; không đoán đơn theo số tiền.
- [ ] Thử hai đơn cùng tổng và liên kết mâu thuẫn; chưa đủ căn cứ thì không phân bổ hoặc mở quyền giao cho ứng viên.
- [ ] Ghép hoặc gỡ ghép chuyển đúng phần phân bổ của cùng danh tính; tổng tiền nguồn không tăng và lịch sử trước–sau truy được.
- [ ] Thử bản tin mới về cùng khoản và hai khoản thu thật; một trường hợp không tăng C, trường hợp còn lại được ghi đủ.
- [ ] Tính D từ ảnh chụp giá, lượng và phí sau thay đổi hợp lệ; hủy một đơn vị dùng giá thực trả, không dùng giá niêm yết.
- [ ] Đối chiếu A = C − F − O, 0 ≤ P ≤ O và hạn mức từng nguồn; P không bị trừ thêm hoặc dành chồng cho cùng quyền.
- [ ] Thử hoàn chưa rõ, hoàn một lý do xong còn lý do khác chờ và yêu cầu gửi lại; không xóa nghĩa vụ hoặc mở khoản độc lập ngoài phần được phép.
- [ ] Thử hai người cùng ghép/xử lý, hủy cạnh tranh và tiền ghép sau hết hạn; chỉ một kết quả hợp lệ, không giành sản phẩm cuối của đơn khác.
- [ ] Thông tin khách khớp mức đã biết và phạm vi xử lý; không báo đã hoàn từ lệnh vừa gửi hoặc tiết lộ hồ sơ ứng viên khác.

## 16. Gói bàn giao phải giải thích được mọi chênh lệch

Một bản phân tích đủ dùng cho ngoại lệ thanh toán cần nối được từ **số nguồn** tới **nghĩa vụ**, từ nghĩa vụ tới **phần hàng**, rồi tới **kết quả xử lý tiền**. Không chỉ bàn giao danh sách mã lỗi hoặc một nút “ghép thủ công”.

Các bên triển khai và vận hành phải thống nhất cách đọc số tiền/tiền tệ, căn cứ liên kết, chính sách khi thiếu/thừa, phạm vi được phép xử lý thủ công, cửa phân xử với hết hạn và cách theo dõi hoàn chưa rõ. Bộ dữ kiện kiểm thử cần có cả trùng số tiền giữa hai đơn, nhiều bản báo cùng khoản, hai khoản thật, sai tiền tệ, thay đổi nghĩa vụ và sản phẩm cuối đã được cấp cho người khác.

Kết quả tốt không nhất thiết là mọi dòng ngay lập tức hết chênh. Kết quả tốt là tiền thật không bị xóa hoặc nhân đôi, phần chưa đủ bằng chứng không bị gán bừa, khách không bị yêu cầu trả lại sai, và mỗi quyền giao/hoàn đều có căn cứ theo đúng phạm vi hiện hành. Một hồ sơ còn chờ có người phụ trách và điều kiện kết thúc rõ ràng tốt hơn một nhãn “đã xử lý” che mất tiền và quyền lợi chưa được giải quyết.

## 17. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và khả năng của một nhà cung cấp cụ thể, không biến chính sách giả định MOC-707 thành quy tắc chung cho mọi nguồn hoặc khẳng định phương thức đó hỗ trợ các ca VND trong bài.

1. [Stripe Documentation — Supported currencies](https://docs.stripe.com/currencies): Tra cứu tiền tệ thu so với tiền tệ quyết toán và quy ước biểu diễn số tiền, gồm đơn vị nhỏ nhất cùng các ngoại lệ theo loại tiền; dùng khi xác định hợp đồng trường thay vì đoán theo số chữ số.
2. [Stripe Documentation — Bank transfer payments](https://docs.stripe.com/payments/bank-transfers): Tra cứu khoản chuyển thiếu/thừa, tiền cần đối chiếu và quan hệ giữa khoản chuyển với nghĩa vụ thanh toán; điều kiện sẵn có và cách xử lý phải được kiểm theo đúng kênh triển khai.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hủy trước hoàn tất khác hoàn sau thu, hoàn một phần, giới hạn theo khoản gốc và trạng thái hoàn chưa thành công; dùng để kiểm nguồn, hạn mức và tiến độ của từng quyền trả lại.
