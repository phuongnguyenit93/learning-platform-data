# Xác định ranh giới thành công của một yêu cầu đặt hàng

> **Trọng tâm bài học:** Chốt điều kiện để một ý định mua trở thành đơn được chấp nhận, tách kết quả đặt hàng khỏi kết quả tiền, giao hàng và thông báo. **Nguyên tắc cốt lõi:** Một cam kết phải đúng bản khách đã xác nhận, đủ quyền hàng và ưu đãi theo chính sách, tra cứu được và không phát sinh lần hai khi gửi lại.

## Mục tiêu học tập

- Phân biệt tiếp nhận yêu cầu, cấp mã đơn, chấp nhận bán, xác nhận tiền và hoàn tất vòng đời đơn.
- Đặc tả ranh giới chấp nhận theo mô hình bán hàng, phạm vi giỏ và điều kiện tiền cụ thể.
- Kiểm chứng một kết quả bằng bản dữ liệu khách xác nhận, quyền giữ hàng, quyền ưu đãi và quyết định có hiệu lực.
- Thiết kế kết quả cho gửi lại, xung đột nội dung và mất phản hồi mà không tạo trùng tác động.
- Tính và đối chiếu giá đã chốt, tiền đã thu và hoàn một phần mà không viết lại kết quả đặt ban đầu.

## 1. Thành công của yêu cầu phải là một cam kết có thể kiểm chứng

Khách bấm **Đặt hàng**, vòng xoay biến mất và màn hình hiện “Thành công”. Câu chữ đó đang xác nhận điều gì: hệ thống nhận được một thông điệp, cửa hàng đã chấp nhận bán, hàng đã được giữ, tiền đã thu, hay một kiện hàng chắc chắn sẽ được giao? Nếu các bên hiểu khác nhau, một giao diện trông đơn giản có thể che giấu những cam kết mâu thuẫn.

Trong phân tích nghiệp vụ thương mại điện tử, **ranh giới thành công** là tập điều kiện mà khi cùng được thỏa mãn, doanh nghiệp cho phép công bố một kết quả xác định cho một ý định đặt hàng. Kết quả phải gắn với đơn cụ thể, phiên bản dữ liệu khách đã xác nhận, phạm vi hàng được chấp nhận và những nghĩa vụ đã hình thành. Không chọn ranh giới chỉ bằng tên nút, một mã phản hồi kỹ thuật hoặc sự có mặt của mã đơn.

Một yêu cầu đặt hàng còn có thể tạo tác động trước khi đạt ranh giới đó: khởi tạo hồ sơ yêu cầu, thử giữ hàng, kiểm tra ưu đãi hoặc mở một lần thanh toán. **Đã có tác động không đồng nghĩa yêu cầu đã thành công**, nhưng cũng không có nghĩa được xóa dấu vết rồi bảo khách thao tác lại từ đầu.

Bài này tập trung vào câu hỏi: **Khi nào hệ thống được nói với khách rằng ý định mua đã trở thành một đơn được cửa hàng chấp nhận, và điều gì phải được bảo toàn nếu khách gửi lại hoặc kết quả về muộn?** Những kiến thức BA chung không được lặp lại; mọi mô hình dưới đây phục vụ trực tiếp giá, ưu đãi, giữ hàng, đơn hàng và thu–hoàn tiền.

### Một phát biểu có thể nghiệm thu

Thay câu mơ hồ:

> Đặt hàng thành công khi hệ thống xử lý xong.

Bằng một hợp đồng cụ thể:

> Với mô hình chấp nhận đơn trước rồi chờ thanh toán của cửa hàng trong bài, yêu cầu thành công khi có đúng một đơn được chấp nhận cho ý định mua; đơn lưu đúng phiên bản dòng hàng và tổng phải trả khách đã xác nhận; lượng hàng và quyền ưu đãi cần thiết đã được cấp hiệu lực; đơn có thể tra cứu; gửi lại cùng yêu cầu không tạo thêm đơn hoặc tác động nghiệp vụ. Kết quả này chưa xác nhận tiền đã thu hoặc hàng đã giao.

Đây là **một lựa chọn chính sách**, không phải quy tắc bắt buộc cho mọi cửa hàng. Cửa hàng chỉ chấp nhận sau khi thu tiền sẽ có ranh giới khác, nhưng vẫn phải nêu đầy đủ những điều đã cam kết và những điều chưa cam kết.

## 2. Tách các lớp kết quả thường bị gọi chung là “thành công”

### 2.1. Sáu câu hỏi khác nhau

| Lớp kết quả | Câu hỏi được trả lời | Bằng chứng cần có | Không tự suy ra |
| :--- | :--- | :--- | :--- |
| Tiếp nhận yêu cầu | Yêu cầu hợp lệ đã được nhận để xử lý chưa? | Mã yêu cầu, người gửi, thời điểm nhận, dữ liệu đầu vào | Đã có đơn được chấp nhận |
| Ghi nhận ý định hoặc đơn nháp | Có hồ sơ để theo dõi ý định mua chưa? | Hồ sơ gắn yêu cầu và bản dữ liệu đang xét | Có hàng hoặc giá đã được cam kết |
| Chấp nhận đơn | Cửa hàng đã nhận nghĩa vụ bán phần hàng nào theo điều kiện nào? | Quyết định chấp nhận, mã đơn, dòng hàng, giá và căn cứ | Đã thanh toán hoặc đã bàn giao |
| Bảo đảm điều kiện thanh toán | Điều kiện tiền theo chính sách đã được đáp ứng chưa? | Trạng thái và bằng chứng đúng loại giao dịch | Mọi trường hợp đều đã thực thu tiền |
| Hoàn tất công việc đặt hàng của khách | Khách đã làm đủ phần việc cần làm ở lần đặt này chưa? | Kết quả tương ứng phương thức và trạng thái đơn | Vận hành phía cửa hàng đã hoàn tất |
| Hoàn tất vòng đời đơn | Nghĩa vụ thực hiện trong phạm vi quy định đã kết thúc chưa? | Số lượng giao/hủy, nghĩa vụ tiền, trạng thái liên quan | Không còn quyền hậu mãi phát sinh về sau |

Một thông điệp được nhận thành công có thể chứa một yêu cầu sau đó bị từ chối. Một khoản thu thành công có thể chưa gắn được với đơn được chấp nhận. Một đơn được chấp nhận có thể chờ thanh toán, còn một đơn COD có thể được phép đi tiếp mà chưa phát sinh khoản thu.

Vì vậy, câu “bước gọi dịch vụ thành công” chỉ có giá trị khi biết **đối tượng nào thành công và bằng chứng nào được xác nhận**. Người phân tích phải dịch nó về nghĩa vụ nghiệp vụ, không để thuật ngữ kỹ thuật tự quyết định lời hứa với khách.

### 2.2. Yêu cầu, đơn và lần thanh toán không phải một đối tượng

- **Yêu cầu đặt hàng** thể hiện một thao tác cụ thể của người mua trên một bản dữ liệu đã xác nhận. Nó có kết quả riêng, kể cả khi chưa có đơn.
- **Ý định mua** cho biết nhiều lần gửi có phải đang cố hoàn tất cùng một việc hay không. Cần có định danh hoặc cơ chế liên kết phù hợp, không đoán từ số tiền giống nhau.
- **Đơn hàng** là hồ sơ giao dịch và cam kết sau khi được chấp nhận theo chính sách. Mã đơn có thể được cấp sớm vì mục đích theo dõi, nhưng điều đó chưa chứng minh đã chấp nhận.
- **Lần thử thanh toán** theo dõi một nỗ lực đáp ứng nghĩa vụ tiền. Một đơn có thể có nhiều lần thử mà không thành nhiều đơn.
- **Khoản thu** ghi nhận tiền đã thực sự thu theo bằng chứng nguồn. Hai thông báo về cùng giao dịch không tạo thành hai khoản thu.
- **Giữ chỗ tồn kho và quyền ưu đãi** xác lập quyền sử dụng tài nguyên khan hiếm. Chúng có thời hạn, phạm vi và kết quả riêng.

Tách các đối tượng không nhằm làm mô hình phức tạp. Nó giúp trả lời đúng các câu hỏi mà vận hành sẽ gặp: “Khách bị trừ tiền nhưng không thấy đơn”, “Mã đơn đã có nhưng hết hàng”, “Bấm hai lần có phải hủy một đơn không?” và “Mã khuyến mãi bị trừ lượt dù cửa hàng chưa nhận đơn”.

## 3. Chọn thời điểm chấp nhận theo mô hình bán hàng

### 3.1. Ba mô hình có ranh giới khác nhau

| Mô hình minh họa | Ranh giới công bố chấp nhận | Điều kiện tiền tại ranh giới | Lời nhắn phù hợp | Việc còn mở |
| :--- | :--- | :--- | :--- | :--- |
| Nhận đơn rồi chờ trả trước | Đơn và tài nguyên liên quan được chấp nhận, có hạn thanh toán | Chưa nhất thiết đã thu | “Đơn đã được tiếp nhận. Vui lòng thanh toán trước hạn…” | Thanh toán hoặc hết hạn |
| Chỉ nhận sau khi xác nhận tiền | Đơn đủ điều kiện hàng/giá và đạt điều kiện tiền đã công bố | Đúng loại bằng chứng tiền theo chính sách | “Đơn đã xác nhận, thanh toán đã ghi nhận” nếu thực sự đã thu | Chuẩn bị và giao hàng |
| Đơn cần kiểm tra thủ công | Hồ sơ vào hàng đợi kiểm tra, chưa phải chấp nhận bán | Tùy chính sách, cần nêu rõ | “Yêu cầu đã nhận, cửa hàng đang kiểm tra” | Quyết định nhận hoặc từ chối |

Không được lấy mô hình thứ nhất để giải thích màn hình, mô hình thứ hai để viết tiêu chí kiểm thử và mô hình thứ ba để vận hành thực tế. Nếu có nhiều nhánh, cần bảng quyết định cho nhánh nào áp dụng khi nào.

Với hàng đặt trước, hàng theo yêu cầu hoặc cam kết giao sau, không thể mặc định “chấp nhận” luôn đồng nghĩa đã giữ hàng vật lý có sẵn. Thay vào đó phải nêu loại bảo đảm: hạn mức đặt trước, năng lực cung ứng đã duyệt, ngày dự kiến hay chỉ là yêu cầu báo giá. Ranh giới vẫn cần rõ, nhưng tài nguyên bảo đảm khác nhau.

### 3.2. Điều kiện tiền phải dùng đúng ngữ nghĩa

Không gộp những trường hợp sau thành một ô “thanh toán OK”:

| Tình trạng | Cách hiểu khi xác định ranh giới |
| :--- | :--- |
| Khách chọn phương thức | Mới có lựa chọn, chưa chứng minh đã đáp ứng nghĩa vụ tiền |
| Khách được chuyển sang trang thanh toán | Luồng đã mở, chưa có kết quả tiền |
| Giao diện bên ngoài quay về cửa hàng | Tín hiệu điều hướng, không tự là bằng chứng thu |
| Có kết quả đang xử lý | Chưa thể công bố một kết quả cuối nếu chính sách cần xác nhận cuối |
| Có quyền thu theo cơ chế được chọn | Chỉ chứng minh điều kiện đúng loại quyền thu, không tự đồng nghĩa thực thu |
| Khoản thu đã được xác nhận | Có thể ghi nhận thu theo giao dịch nguồn và đối chiếu số tiền |
| Khách chọn COD hợp lệ | Nghĩa vụ tiền có thể đến lúc giao; không tạo khoản thu giả lúc đặt |

Trong bài, các nhánh tiền được mô tả ở mức phân tích nghiệp vụ. Cách thức thanh toán cụ thể có thể khác nhau, nhưng mọi trạng thái hiển thị phải dựa trên một ý nghĩa đã thống nhất và bằng chứng đúng đối tượng.

## 4. Định nghĩa phạm vi đầu vào mà kết quả thành công xác nhận

Một câu “đơn đã được chấp nhận” chỉ có nghĩa khi biết **đã chấp nhận cái gì**. Trước khi liệt kê điều kiện thành công, cần chốt bản dữ liệu khách thực sự xác nhận.

### 4.1. Phiên bản đặt hàng tối thiểu

| Nhóm dữ liệu | Cần xác định để kết quả không mơ hồ |
| :--- | :--- |
| Chủ thể và kênh | Người mua hoặc phiên mua hợp lệ, phạm vi cửa hàng/người bán, kênh đặt |
| Dòng hàng | Định danh dòng, biến thể, số lượng và đơn vị bán; không chỉ giữ tên sản phẩm |
| Phạm vi cung ứng | Cửa hàng/kho/nhóm thực hiện hoặc loại cam kết cung ứng phù hợp |
| Căn cứ giá | Đơn giá đã xét, tiền tệ, phiên bản báo giá hoặc dữ liệu tương đương, thời hạn hiệu lực |
| Ưu đãi | Quyền đủ điều kiện, quy tắc kết hợp, kết quả phân bổ xuống dòng và số lượt cần dùng |
| Tổng tiền | Tiền hàng, giảm, phí, thuế khi có, tổng phải trả và quy tắc làm tròn |
| Nhận hàng | Phương thức, địa chỉ hoặc điểm nhận và cam kết giao đã xét |
| Tiền | Phương thức và điều kiện cần đạt trước hoặc sau khi nhận đơn |
| Sự đồng ý | Những thay đổi cần khách xác nhận lại; không suy sự đồng ý từ việc trang còn mở |
| Định danh ý định | Mã yêu cầu/khóa gửi lại và quan hệ với bản dữ liệu này |

Thời điểm khách bấm nút không nhất thiết là thời điểm mọi tài nguyên được cấp. Nếu giá, địa chỉ hoặc quyền ưu đãi đã thay đổi giữa hai thời điểm, phải có chính sách rõ: giữ bản giá còn hiệu lực, từ chối và yêu cầu xác nhận lại, hay trả về một đề nghị mới. **Không được thành công với một tổng tiền mới mà khách chưa chấp nhận chỉ vì tổng mới vẫn tính được.**

### 4.2. Cùng ý định hay một yêu cầu mới?

Những ví dụ sau cần phân loại khác nhau:

1. Khách bấm lại vì không thấy phản hồi, vẫn cùng bản dữ liệu: đây là ứng viên gửi lại cùng ý định, phải tìm hoặc tiếp tục kết quả cũ.
2. Khách tăng số lượng từ một lên hai sau khi đã có kết quả từ chối: đây là bản dữ liệu khác; phải được đánh giá như ý định mới hoặc phiên mới theo hợp đồng.
3. Khách dùng cùng khóa nhưng thay địa chỉ và tổng phí: đó là xung đột nội dung, không được lặng lẽ trả kết quả cũ như thể đã chấp nhận địa chỉ mới.
4. Khách thực sự muốn mua thêm đúng giỏ hàng cũ: nội dung giống nhau không đủ để gộp đơn; cần một ý định mua mới có chủ đích.
5. Hai người khác nhau mua cùng hàng, cùng giá: tuyệt đối không gộp chỉ vì dấu vết nội dung giống nhau.

Chống tạo trùng phải bảo vệ **cùng một việc gửi lại**, không tước quyền thực hiện hai giao dịch mua hợp lệ.

## 5. Viết tập bất biến của một lần đặt hàng thành công

Bất biến là điều phải tiếp tục đúng khi có gửi lại, thông báo lặp, xử lý đồng thời hoặc phản hồi chậm. Nó mạnh hơn một bước thao tác trên sơ đồ.

### 5.1. Bất biến về danh tính và cam kết

- Một ý định đã được chấp nhận chỉ có một đơn được chấp nhận theo phạm vi chống trùng đã công bố.
- Kết quả trả về luôn dẫn về đúng đơn và phiên bản mà quyết định chấp nhận đã xác nhận.
- Có mã đơn nhưng chưa có quyết định chấp nhận không được trình bày thành “đơn đã xác nhận”.
- Đơn đã được chấp nhận không tự biến thành chưa từng tồn tại chỉ vì tin nhắn xác nhận gửi thất bại.
- Cùng khóa và cùng dữ liệu không sinh một cam kết độc lập thứ hai.
- Cùng khóa nhưng khác dữ liệu có kết quả xung đột rõ ràng, không âm thầm trộn hai bản.

### 5.2. Bất biến về hàng và quyền ưu đãi

Nếu chính sách yêu cầu giữ hàng khi chấp nhận:

```text
Tổng lượng giữ còn hiệu lực cho bán không vượt lượng có thể cấp.
Mỗi lượng giữ được chấp nhận liên kết đúng đơn, dòng, số lượng và hạn hiệu lực.
Gửi lại cùng ý định không giữ thêm lần thứ hai.
```

Nếu ưu đãi có hạn mức theo đơn hoặc theo khách:

```text
Một đơn không tiêu hai lượt chỉ vì yêu cầu bị gửi lại.
Một lượt được tiêu dùng hoặc dành quyền phải có trạng thái và chủ sở hữu rõ.
Đơn không được chấp nhận không để lại một lượt dùng không có căn cứ xử lý.
```

Không bắt buộc mọi quyền ưu đãi phải ở cùng trạng thái trong mọi mô hình. Có nơi dành lượt ở bước đặt và chốt dùng khi nhận đơn; có nơi chỉ chốt khi thanh toán. Điều cần đặc tả là **tại ranh giới đã bảo đảm điều gì**, khi nào quyền hết hiệu lực và ai có trách nhiệm giải phóng.

### 5.3. Bất biến về giá và tiền

- Tổng đơn được chấp nhận phải khớp cấu phần đã chốt, không tính lại từ giá hiện hành khi đọc kết quả gửi lại.
- Tổng phân bổ giảm về các dòng phải khớp tổng giảm được chấp nhận.
- Có đơn thành công không tự tạo bằng chứng thu tiền; có tiền thu không tự tạo quyền bán lượng hàng chưa được cấp.
- Một khoản thu được nhận lại nhiều thông báo chỉ tăng số đã thu một lần theo giao dịch nguồn.
- Một khoản thu thừa hoặc thu ở ý định bị từ chối phải đi vào một nghĩa vụ xử lý nhìn thấy được; không “mất tích” vì không có đơn thành công.
- Đơn hủy sau khi từng được chấp nhận vẫn giữ lịch sử quyết định thành công ban đầu, cùng sự kiện hủy và nghĩa vụ tiền phát sinh sau đó.

Bất biến cuối đặc biệt quan trọng: **thành công của thao tác đặt là sự thật tại một mốc, không phải cam đoan rằng vòng đời đơn sẽ không bao giờ thay đổi**.

## 6. Hợp đồng kết quả: thành công, từ chối, đang xử lý và chưa rõ

### 6.1. Không ép mọi kết quả vào hai nhãn

| Kết quả nghiệp vụ | Ý nghĩa | Khách nên làm gì? | Hệ thống phải bảo vệ |
| :--- | :--- | :--- | :--- |
| Được chấp nhận | Đã vượt đúng ranh giới cam kết | Xem đơn, làm phần việc tiếp theo nếu có | Một kết quả ổn định cho ý định đó |
| Bị từ chối cuối cùng | Đã có căn cứ kết luận ý định không được chấp nhận | Sửa điều kiện hoặc mở ý định mới nếu muốn | Không có đơn được chấp nhận trái kết luận; xử lý tác động còn dư |
| Đang xử lý | Có hồ sơ và công việc hợp lệ chưa kết thúc | Chờ hoặc tra cứu theo hướng dẫn | Không tạo thêm việc độc lập khi khách gửi lại |
| Chưa xác định kết quả | Chưa đủ bằng chứng để kết luận đang ở nhánh cuối nào | Tra cứu hoặc gửi lại đúng định danh, không đặt mới tùy tiện | Không đánh đồng im lặng với thất bại |
| Xung đột nội dung | Định danh cũ được dùng cho dữ liệu khác | Chọn xem kết quả cũ hoặc xác nhận ý định mới | Không trộn nội dung, không tạo thêm đơn âm thầm |

“Đang xử lý” và “chưa xác định” có thể dùng chung cách hiển thị đơn giản cho khách, nhưng vận hành cần phân biệt. Trường hợp đầu biết công việc đang ở bước nào; trường hợp sau có khoảng trống bằng chứng cần truy vết. Không nên dùng một thông báo “thử lại sau” để che cả hai mà không có cách tìm kết quả.

### 6.2. Hợp đồng phản hồi không chỉ là một thông báo

Một kết quả đặt hàng có thể cần những thông tin sau ở mức nghiệp vụ:

| Thành phần | Nội dung cần trả lời |
| :--- | :--- |
| Nhận diện | Ý định/yêu cầu nào đang được trả kết quả? |
| Kết luận | Đã chấp nhận, từ chối, đang xử lý hay chưa rõ? |
| Cam kết | Phần hàng, giá, phương thức và thời hạn nào được xác nhận? |
| Tham chiếu | Mã đơn hoặc mã yêu cầu có thể tra cứu, không làm lộ đơn người khác |
| Tiền | Đã thu, chưa thu, đang xử lý hay chờ hành động đúng nghĩa |
| Tồn và ưu đãi | Những quyền nào đã cấp, còn hiệu lực đến khi nào nếu khách cần biết |
| Bước tiếp theo | Khách cần thanh toán, chờ xác minh, đổi phương thức hay không làm thêm gì? |
| Gửi lại | Cách lấy lại kết quả mà không tạo một ý định độc lập |

Không nhất thiết hiển thị mọi trường nội bộ cho khách. Phản hồi ở từng kênh nên dùng cùng kết luận nhưng chỉ lộ dữ liệu cần thiết. Mã tra cứu không tự là quyền truy cập; cần kiểm soát theo người mua hoặc cơ chế xác minh phù hợp.

## 7. Dựng luồng quyết định mà không coi thông báo là giao dịch

Một luồng nghiệp vụ ở mức khái niệm:

```mermaid
flowchart TD
    A["Nhận ý định và bản khách xác nhận"] --> B{"Đã có cùng định danh?"}
    B -- "Có" --> C{"Nội dung tương ứng bản đã nhận?"}
    C -- "Không" --> X["Báo xung đột, không sửa cam kết cũ"]
    C -- "Có" --> R["Tra cứu hoặc tiếp tục cùng kết quả, không tạo tác động độc lập"]
    B -- "Chưa" --> D["Xét giá, nhận hàng và phương thức theo mô hình"]
    D --> E["Cấp quyền hàng và ưu đãi cần thiết"]
    E --> F{"Đã đủ điều kiện chấp nhận, kể cả tiền nếu mô hình yêu cầu?"}
    F -- "Chưa kết luận được" --> P["Công bố đang xử lý hoặc chưa rõ, giữ đường tra cứu"]
    F -- "Bị từ chối" --> N["Lưu kết luận và nghĩa vụ xử lý tác động dư"]
    F -- "Đủ" --> G["Chốt một quyết định chấp nhận và một đơn đúng bản xác nhận"]
    G --> H["Trả kết quả có tham chiếu và bước tiếp theo"]
    R --> H
    H --> I["Theo dõi thông báo riêng, không đảo quyết định vì gửi lỗi"]
```

Mũi tên mô tả quan hệ điều kiện nghiệp vụ, **không bắt buộc một kiến trúc kỹ thuật hay thứ tự gọi duy nhất**. Trong hệ thống có nhiều thành phần, các tác động có thể không hoàn tất cùng lúc. Yêu cầu cần chốt là kết quả trung gian nào được công bố, bất biến nào phải giữ và nghĩa vụ nào phải xử lý khi chỉ một phần tác động thành công.

### 7.1. Tách điểm chấp nhận và điểm thông báo

Giả sử đơn đã được chấp nhận, giữ hàng có hiệu lực và khách có thể tra cứu. Sau đó việc gửi email thất bại. Cách xử lý đúng là ghi nhận **thông báo chưa gửi**, không đổi kết luận của yêu cầu đặt thành thất bại rồi cho khách tạo thêm đơn.

Ngược lại, một tin nhắn “cảm ơn đã mua hàng” được gửi trước khi có quyết định chấp nhận không thể dùng làm bằng chứng rằng hàng đã được giữ. Đây là lỗi chọn điểm phát thông báo, không phải cách giải quyết thiếu hàng.

### 7.2. Tách đồng bộ hóa kết quả và tác động bù

Nếu giữ hàng thành công nhưng quyền ưu đãi không được cấp, ý định có thể chưa đạt ranh giới. Khi đó cần xác định:

- Giữ hàng còn được giữ trong bao lâu để khách chọn phương án khác?
- Có được đề nghị tổng giá mới không, và khi nào cần khách xác nhận lại?
- Nếu kết luận từ chối, quyền giữ hàng được giải phóng bởi quyết định nào?
- Nếu tín hiệu giải phóng bị lặp, lượng có thể bán có tăng hai lần không?
- Khi một tác động chưa rõ, có được kết luận đã hoàn tác hết không?

“Từ chối đặt hàng” và “đã xử lý sạch mọi tác động còn dư” có thể không xảy ra cùng một mốc. Cần giữ cả kết luận ý định lẫn nghĩa vụ xử lý dư, thay vì cố giấu mọi thứ trong một trạng thái duy nhất.

## 8. Ví dụ hoàn chỉnh: đúng một đơn cho một lần đặt dù phản hồi bị mất

### 8.1. Dữ kiện và chính sách của cửa hàng minh họa

Cửa hàng chọn mô hình **nhận đơn và giữ hàng trước, chờ khách trả trước trong thời hạn công bố**. Thời hạn cụ thể là cấu hình chính sách; trong ca này mọi diễn biến đầu tiên xảy ra khi quyền giữ còn hiệu lực. Đơn chỉ được nhận nguyên giỏ, không tự cắt bỏ dòng thiếu hàng.

Khách xác nhận bản đặt `Q-801-v3`, cùng ý định `PI-801`, bằng yêu cầu `REQ-801`:

| Dòng | Hàng | Số lượng | Đơn giá | Tiền trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo A, biến thể xanh/M | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Túi B, biến thể đen | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng | | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao là 30.000 đồng cho toàn đơn, không có thuế hoặc phụ phí bổ sung trong giả định ca. Tổng phải trả:

```text
800.000 − 80.000 + 30.000 = 750.000 đồng.
```

Mã ưu đãi `SAVE80` chỉ cho một lượt trên một đơn đủ điều kiện. Tại lúc xét cấp, lượng có thể cấp cho A là 2 và B là 1. Có người mua khác cũng đang yêu cầu chiếc túi B cuối cùng. Không giả định ai bấm nút trước theo đồng hồ màn hình thì chắc chắn thắng; kết quả được xác định bởi quyết định cấp quyền có hiệu lực.

### 8.2. Quyết định chấp nhận và phản hồi bị mất

Hệ thống ghi nhận `REQ-801`, xác định chưa có kết quả cũ và kiểm tra bản `Q-801-v3` còn hợp lệ. Việc cấp quyền cho `PI-801` thắng đối với B. Hồ sơ cuối ở ranh giới được thống nhất:

| Đối tượng | Kết quả có hiệu lực |
| :--- | :--- |
| Yêu cầu REQ-801 | Được chấp nhận, liên kết PI-801 và đơn O-801 |
| Đơn O-801 | Đã nhận theo Q-801-v3, tổng phải trả 750.000 |
| Giữ hàng H-801 | L1 × 2 A và L2 × 1 B, còn hiệu lực theo hạn công bố |
| Quyền ưu đãi U-801 | Một quyền SAVE80 thuộc O-801, không phải hai lượt theo hai dòng |
| Phân bổ giảm | L1 60.000; L2 20.000; tổng 80.000 |
| Tiền | Chưa thu; đơn chờ thực hiện thanh toán |
| Thông báo | Có thể đã gửi hoặc chưa gửi; không quyết định sự tồn tại của đơn |

Phản hồi về thiết bị khách bị mất sau khi quyết định chấp nhận đã có. Khách chỉ thấy vòng xoay rồi thông báo không lấy được kết quả.

**Sự thật nghiệp vụ lúc này:** yêu cầu đã thành công theo hợp đồng của cửa hàng. **Trải nghiệm của khách:** chưa biết kết quả. Hai điều đó khác nhau. Giao diện phải dẫn tới tìm lại kết quả của `REQ-801`, không khẳng định “đặt thất bại, vui lòng tạo đơn mới”.

### 8.3. Khách gửi lại và thấy đúng kết quả cũ

Khách gửi lại cùng định danh và cùng bản dữ liệu. Hệ thống tìm kết quả của `REQ-801`, xác nhận nội dung tương ứng và trả về `O-801`:

```text
Số đơn được chấp nhận cho PI-801: 1.
Lượng giữ A: 2; lượng giữ B: 1.
Lượt ưu đãi thuộc O-801: 1.
Tổng phải trả: 750.000 đồng.
Đã thu: 0 đồng.
Bước tiếp theo: thanh toán cho O-801 trước hạn còn hiệu lực.
```

Không được giữ thêm 2 A và 1 B, tiêu thêm lượt `SAVE80` hoặc mở một đơn độc lập chỉ vì phản hồi đầu tiên không đến được thiết bị. Nếu có một phiên thanh toán đang được mở, việc gửi lại cần tiếp tục hoặc tra cứu phiên hợp lệ theo quy tắc, không mặc nhiên mở thêm một nguồn có thể thu tiền độc lập.

### 8.4. Thanh toán thành công và một lần thông báo lặp

Khách thanh toán 750.000 đồng, nguồn giao dịch `PAY-801` được xác nhận thành công. Cùng kết quả đó đến hai lần với các thông báo có thể khác mã thông báo nhưng cùng giao dịch nguồn.

Kết quả đúng:

| Chỉ tiêu | Giá trị |
| :--- | ---: |
| Đơn được chấp nhận | 1 |
| Tổng phải trả của O-801 | 750.000 |
| Khoản thu thật PAY-801 | 750.000 |
| Số lần ghi tăng đã thu theo PAY-801 | 1 |
| Còn phải thanh toán | 0 |
| Lượng giữ thêm do nhận thông báo tiền | 0 |

Trạng thái tiền thay đổi từ chưa thu sang đã thu, nhưng không hình thành một lần đặt hàng mới. Trạng thái chấp nhận ban đầu vẫn có ý nghĩa lịch sử; nó không bị viết lại thành “chỉ mới thành công bây giờ” nếu hợp đồng đã chọn nhận đơn trước tiền.

### 8.5. Người mua cạnh tranh không được cấp B

Ý định `PI-802` của người mua khác không được cấp túi B. Vì chính sách ca là nhận nguyên giỏ, không tự ý chấp nhận phần A rồi trả thành công toàn giỏ.

Kết quả cần nêu rõ là ý định bị từ chối do không đủ điều kiện cấp hàng, hoặc đưa ra đề nghị mua mới nếu sản phẩm/kênh hỗ trợ. Nếu trước đó đã dành tạm một lượng A hoặc một quyền ưu đãi cho `PI-802`, cần liên kết nghĩa vụ giải phóng với kết luận từ chối và theo dõi đến khi có bằng chứng hoàn tất.

Không được có kết quả đồng thời:

```text
O-801 giữ hiệu lực 1 B.
O-802 cũng được chấp nhận với 1 B.
Lượng B có thể cấp ban đầu chỉ bằng 1.
```

Nếu có mô hình bán vượt tồn hoặc đặt trước, đó phải là loại cam kết khác đã được cấu hình và công bố, không phải một cách chữa số liệu sau khi hai đơn cùng thắng.

### 8.6. Trả một phần sau khi đặt thành công

Sau khi hàng đã giao theo luồng riêng, khách được chấp thuận trả một áo A. Giả định chính sách của ca giữ ưu đãi đã phân bổ, không xét lại phần còn giữ và không hoàn phí giao.

Mỗi áo A có phần thực trả 270.000 đồng. Quyền hoàn cho một áo là 270.000; sau khi một giao dịch hoàn thành công:

```text
Đã thu:                    750.000
Đã hoàn thành công:         270.000
Thu ròng:                  480.000
Hàng khách còn giữ:         270.000 + 180.000 = 450.000
Phí giao không hoàn:         30.000
Đối chiếu:                 450.000 + 30.000 = 480.000
```

Sự kiện trả hàng không làm yêu cầu `REQ-801` chưa từng thành công. Nó phát sinh một nghĩa vụ hậu mãi trên một giao dịch đã được chấp nhận. Nếu khách gửi lại yêu cầu đặt cũ vào lúc này, không được tạo O-801 lần hai hoặc coi đó là yêu cầu mua bù một áo; cần cho biết kết quả đặt đã có và trạng thái hiện tại phù hợp của đơn.

### 8.7. Bản bàn giao quyết định và lý do thiết kế

Từ toàn bộ diễn tiến, có thể bàn giao một bảng kết luận để đội sản phẩm, vận hành và kiểm thử cùng dùng. Mỗi hàng dưới đây nêu kết quả có thể kiểm chứng, không phải chỉ là câu thông báo trên giao diện.

| Điểm kiểm tra | Kết quả bàn giao | Bằng chứng và bất biến |
| :--- | :--- | :--- |
| Chốt nhận REQ-801 | Một O-801 theo Q-801-v3; tổng 750.000; tiền chưa thu | Quyết định nhận liên kết H-801 và U-801; giữ A bằng 2, B bằng 1; SAVE80 chỉ một quyền |
| Mất phản hồi rồi gửi lại đúng dữ liệu | Trả kết quả của O-801, kèm trạng thái hiện tại và bước tiếp theo | Số đơn, quyền giữ và lượt ưu đãi không tăng; không tính lại giá danh mục |
| Cùng REQ-801 nhưng đổi nội dung | Từ chối ghép nội dung mới vào kết quả cũ; hướng tới luồng sửa hoặc ý định mới | Q-801-v3 không bị ghi đè; không phát sinh đơn mới âm thầm |
| PAY-801 được xác nhận và nhận thông báo lặp | Thu 750.000 đúng một lần; không còn nghĩa vụ thanh toán của ca | Liên kết giao dịch nguồn, không đếm số thông báo làm số khoản thu |
| PI-802 thua quyền cấp B | Không chấp nhận toàn giỏ; theo dõi quyền dành tạm cần giải phóng nếu có | Tổng giữ hiệu lực B không vượt 1; không lấy lại quyền của O-801 |
| Trả một áo sau giao và hoàn thành công | Hoàn 270.000; thu ròng 480.000; REQ-801 vẫn từng được chấp nhận | Phân bổ gốc cho một áo là 270.000; phần giữ 450.000 cộng phí 30.000 khớp thu ròng |

Bốn lựa chọn thiết kế cần giữ khi chuyển bảng này thành yêu cầu:

1. **Nhận trước tiền nhưng không nói đã thanh toán:** ranh giới của ca xác nhận cam kết hàng và giá, không xác nhận dòng tiền. Nhờ đó khách biết còn phải thanh toán mà vận hành không tạo bằng chứng thu giả.
2. **Lưu bản xác nhận cùng quyền cấp:** Q-801-v3 giải thích điều được đồng ý, còn H-801/U-801 giải thích vì sao được phép nhận. Một bản giỏ đơn thuần hoặc một mã đơn riêng lẻ không chứng minh đủ cả hai.
3. **Gắn gửi lại với quyết định cũ:** phản hồi mất không tạo ý định mới. Đối chiếu riêng đơn, giữ hàng, ưu đãi và tiền bắt được lỗi mà kiểm tra “chỉ một mã đơn” có thể bỏ sót.
4. **Tách thời điểm đặt khỏi trạng thái hiện tại:** chấp nhận, thu và hoàn là những sự thật ở các mốc khác nhau. Vì vậy việc trả một áo không khiến lần gửi lại biến thành đặt mới hoặc xóa lịch sử 750.000 ban đầu.

**Nhánh ngoại lệ cụ thể của cùng mô hình:** nếu khách chưa trả đến khi hạn giữ của O-801 kết thúc, đã có quyết định hết hạn và H-801 được giải phóng, sau đó mới xác minh được thu 750.000 thì áp dụng chính sách không tự phục hồi của nhánh kiểm thử này. Không nhận lại đơn bằng cách tước B của người đã được cấp hợp lệ sau đó; giữ giao dịch thu, liên kết O-801 và mở nghĩa vụ đối soát/hoàn có người chịu trách nhiệm. Kết quả gửi lại phải cho thấy lịch sử từng nhận, trạng thái hết hạn và trạng thái xử lý tiền hiện tại; chỉ nói đã hoàn khi có bằng chứng hoàn thành công. Nhánh này không cộng với nhánh giao rồi trả một áo ở trên.

## 9. Các nhánh ngoại lệ phải làm rõ trước khi chốt tiêu chí

### 9.1. Hết hạn khi kết quả tiền chưa rõ

Đơn được nhận và giữ hàng đến một hạn. Gần hạn, khách khởi tạo thanh toán; sau hạn mới có bằng chứng tiền thành công. Không thể tự quyết bằng nguyên tắc “tiền đến thì phục hồi đơn”. Có thể lượng hàng đã được giải phóng và cấp cho người khác.

Yêu cầu cần nêu:

1. Sự kiện và thời điểm nào quyết định giữ hàng còn hiệu lực hay đã hết?
2. Thanh toán đang xử lý có kéo dài hạn hay không, nếu có dựa trên điều kiện nào?
3. Kết quả thu muộn được liên kết với nghĩa vụ nào?
4. Có được tái chấp nhận khi còn hàng, và có cần khách chấp nhận lại cam kết giao hay giá không?
5. Khi không thể nhận lại đơn, ai xử lý nghĩa vụ trả tiền và khách thấy trạng thái gì?

Trong chính sách chặt của một ca kiểm thử, có thể chọn: sau khi hết hạn và giải phóng có hiệu lực, không phục hồi tự động; khoản thu muộn đi vào nghĩa vụ hoàn/đối soát. Đó là lựa chọn cần viết rõ, không suy ra cho mọi hệ thống.

### 9.2. Giá thay đổi hoặc ưu đãi hết quyền trước khi chấp nhận

Nếu bản giá còn hiệu lực và cửa hàng đã cam kết giữ giá theo bản đó, thành công phải dùng đúng căn cứ. Nếu chưa có cam kết và bản giá đã hết hiệu lực, kết quả phù hợp có thể là yêu cầu khách xác nhận đề nghị mới. Không âm thầm tăng tổng, không khấu trừ ưu đãi khác thay thế rồi báo đã đặt theo ý cũ.

Nếu yêu cầu cũ đã thành công, việc người mua gửi lại sau khi chương trình kết thúc không làm giá đơn cũ thay đổi. Gửi lại lấy kết quả, không chạy lại một lần mua theo điều kiện hiện tại.

### 9.3. Có mã đơn nhưng chưa thể tra cứu

Một bản ghi được tạo nhưng chưa đủ dữ liệu tối thiểu hoặc chưa liên kết đúng người mua không đáp ứng hợp đồng “có đơn tra cứu được”. Không nên tuyên bố thành công chỉ vì mã số đã được cấp. Ngược lại, sự chậm trễ của một màn hình tổng hợp không nhất thiết làm quyết định chấp nhận mất hiệu lực; cần một nguồn tra cứu đáng tin và trạng thái chờ hiển thị rõ.

Từ góc BA, cần phân biệt **không có quyết định** với **một kênh chưa hiển thị được quyết định đã có**. Ca nghiệm thu nên kiểm tra chính sự phân biệt này.

### 9.4. Một người mua mở nhiều thiết bị

Hai yêu cầu từ hai thiết bị có thể là một ý định bị lặp, cũng có thể là hai lần mua thật. Không đủ căn cứ gộp chỉ từ tài khoản, giỏ và thời gian gần nhau. Cần chỉ rõ định danh nào đi cùng ý định, cách hệ thống chia sẻ hoặc khôi phục ý định đang có và cách khách xác nhận mua thêm.

Giới hạn một lượt ưu đãi theo khách phải được kiểm tra ở phạm vi đủ rộng, không chỉ trong một thiết bị. Tuy nhiên, từ chối lượt ưu đãi không tự cho phép tăng giá đơn mà không hỏi lại khách.

### 9.5. Hỗ trợ chấp nhận một phần giỏ

Nếu cửa hàng cho phép chấp nhận một phần, kết quả phải xác nhận đúng phần thành công và phần bị từ chối, kèm tổng tiền, phí và quyền ưu đãi được tính theo chính sách đã được khách chấp thuận. Không dùng một nhãn thành công toàn giỏ cho kết quả thiếu dòng.

Ví dụ, giỏ có A và B nhưng chỉ A được nhận: phải biết khách đã đồng ý mua A riêng hay chưa, mã giảm còn hợp lệ không, phí giao đổi thế nào và phần tiền đã thu cho B được xử lý ra sao. Nếu chưa giải được các câu hỏi đó, lựa chọn “nhận nguyên giỏ hoặc từ chối” có thể là hợp đồng đơn giản và trung thực hơn.

## 10. Dữ liệu bằng chứng và khả năng giải thích kết quả

Một yêu cầu thành công cần được giải thích sau khi trạng thái hiện tại đã thay đổi. Cần lưu **đủ quan hệ**, không chỉ một ảnh chụp màn hình “đã đặt”.

| Bằng chứng | Câu hỏi hỗ trợ đối chiếu |
| :--- | :--- |
| Định danh yêu cầu và ý định | Những lần gửi nào đang cùng thực hiện một việc? |
| Chủ thể và phạm vi | Kết quả thuộc khách/cửa hàng nào, ai được xem? |
| Bản dữ liệu xác nhận hoặc dấu vết bất biến tương đương | Khách đã xác nhận hàng, giá, giao nhận và điều kiện nào? |
| Quyết định và thời điểm hiệu lực | Tại sao được nhận hoặc bị từ chối? Thời điểm nào là mốc cam kết? |
| Tham chiếu đơn | Hồ sơ nào chịu các nghĩa vụ sau đó? |
| Quyền hàng và ưu đãi | Đã cấp bao nhiêu, cho dòng nào, còn hiệu lực hay đã giải phóng? |
| Điều kiện tiền | Mô hình có cần tiền trước không, bằng chứng nào thỏa điều kiện? |
| Kết quả gửi lại và xung đột | Lần gửi sau lấy lại kết quả cũ hay bị chặn vì khác dữ liệu? |
| Nghĩa vụ xử lý dư | Còn khoản giữ, lượt ưu đãi hoặc tiền cần giải quyết sau kết luận nào? |
| Trạng thái thông báo | Đã gửi lời xác nhận chưa, có lặp hay thất bại không? |

Không lưu thừa số thẻ, mã bí mật hoặc dữ liệu cá nhân không cần thiết chỉ để chứng minh thành công. Nhật ký nên dùng tham chiếu đến giao dịch được phép tra cứu, giới hạn nội dung theo vai trò và có chính sách lưu phù hợp. Nhân viên chăm sóc khách hàng có thể cần biết “đã thu 750.000”, không mặc nhiên cần toàn bộ chi tiết phương tiện thanh toán.

### Một phiếu kết luận nghiệp vụ ngắn

```text
Ý định: PI-801; yêu cầu: REQ-801; bản khách xác nhận: Q-801-v3.
Ranh giới áp dụng: nhận đơn trước, chờ trả trước theo hạn công bố.
Quyết định: CHẤP NHẬN; đơn: O-801.
Phạm vi: L1 × 2 A, L2 × 1 B; nhận nguyên giỏ.
Giá: hàng 800.000 − giảm 80.000 + phí 30.000 = 750.000 VND.
Căn cứ quyền: H-801 giữ 2 A và 1 B; U-801 một lượt SAVE80.
Tiền tại mốc chấp nhận: chưa thu; không tuyên bố đã thanh toán.
Gửi lại cùng dữ liệu: trả cùng O-801, không cấp thêm quyền.
Thông báo: theo dõi riêng với quyết định chấp nhận.
```

Phiếu này không thay mô hình dữ liệu chi tiết. Nó là cách kiểm tra xem các bên có cùng hiểu lời hứa mà hệ thống sắp phát ra hay không.

## 11. Bộ tiêu chí nghiệm thu cho ranh giới thành công

Các tiêu chí sau áp dụng cho **mô hình minh họa nhận nguyên giỏ, giữ hàng khi nhận đơn và chờ trả trước**. Khi đổi chính sách, phải đổi điều kiện tương ứng, không sao chép câu chữ máy móc.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | REQ-801 mới, dữ liệu hợp lệ và đủ quyền hàng/ưu đãi | Quyết định nhận đơn được chốt | Có một O-801, đúng bản Q-801-v3 và tổng 750.000; tiền vẫn chưa thu |
| AC-02 | O-801 đã được nhận, phản hồi trước bị mất | Gửi lại cùng yêu cầu và cùng nội dung | Trả kết quả liên kết O-801; số đơn, lượng giữ và lượt ưu đãi không tăng |
| AC-03 | REQ-801 đã gắn Q-801-v3 | Dùng cùng định danh với số lượng khác | Có kết quả xung đột rõ; không sửa ngầm O-801 hoặc tạo đơn thứ hai |
| AC-04 | Chỉ còn một B có thể cấp và hai ý định cạnh tranh | Chốt cấp quyền | Tổng giữ B có hiệu lực không vượt một; chỉ ý định đủ toàn bộ điều kiện được nhận |
| AC-05 | Một dòng không được cấp, chính sách nhận nguyên giỏ | Kết luận xử lý | Không báo thành công toàn giỏ hoặc tự bỏ dòng; có quyết định từ chối/đề nghị mới rõ ràng |
| AC-06 | Đã có mã đơn nháp nhưng chưa chấp nhận | Khách tra cứu | Hiển thị đúng đang xử lý, không biến mã số thành bằng chứng đã nhận |
| AC-07 | Đơn đã được chấp nhận và nguồn tra cứu xác nhận được | Gửi email thất bại | Đơn vẫn được nhận; theo dõi nghĩa vụ gửi thông báo riêng |
| AC-08 | Bản giá hết hiệu lực trước điểm chấp nhận, chưa có cam kết giữ giá | Xét đặt hàng | Không nhận với tổng mới chưa được khách chấp thuận; nêu bước xác nhận lại |
| AC-09 | O-801 đã nhận theo bản giá 750.000 | Khách gửi lại sau khi giá danh mục thay đổi | Kết quả đặt cũ giữ nguyên căn cứ 750.000, không chạy lại giá mới |
| AC-10 | PAY-801 thu thành công 750.000 đã được ghi nhận | Nhận thông báo lặp cùng giao dịch | Tổng đã thu vẫn 750.000; không có đơn hoặc giữ hàng mới |
| AC-11 | Đơn hết hạn, quyền giữ đã giải phóng có hiệu lực | Có khoản thu muộn trong chính sách không tự phục hồi | Không lấy hàng đã cấp cho người khác; liên kết nghĩa vụ xử lý tiền và thông tin khách |
| AC-12 | Chưa biết yêu cầu đã được nhận hay chưa sau lỗi kết nối | Hiển thị kết quả tạm | Nêu chưa xác định/đang kiểm tra và có đường tìm lại, không khuyên đặt mới vô điều kiện |
| AC-13 | Đơn COD hợp lệ theo một nhánh chính sách riêng | Nhận đơn | Không tạo khoản thu thành công giả chỉ để vượt cửa thanh toán |
| AC-14 | REQ-801 từng thành công và sau đó đơn có trả một phần | Tra lại kết quả đặt | Giữ lịch sử chấp nhận và trạng thái hiện tại; không tái tạo đơn hoặc hoàn lại giá cũ |
| AC-15 | Hai ý định mua thêm thực sự khác nhau có cùng nội dung | Xét chống trùng | Không gộp chỉ vì cùng tài khoản và cùng số tiền; kiểm tra đúng phạm vi định danh |
| AC-16 | Kết luận từ chối còn tài nguyên đã dành tạm | Xử lý tác động dư | Có chủ sở hữu và bằng chứng giải phóng; nhận tín hiệu lặp không cộng tồn/lượt hai lần |

Đối với mỗi tiêu chí, người phân tích nên yêu cầu xác định được **nguồn bằng chứng**. Màn hình có thể chỉ là một đầu ra; nếu không lần được về quyết định, quyền cấp và giao dịch nguồn thì kết quả còn khó nghiệm thu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa |
| :--- | :--- | :--- |
| Cứ có mã đơn là báo đã xác nhận | Khách tin đã có hàng dù mới tạo hồ sơ | Tách hồ sơ nháp khỏi quyết định chấp nhận; nêu cửa chuyển rõ |
| Dùng trang quay về từ thanh toán làm bằng chứng đã thu | Màn hình và tiền thực tế mâu thuẫn | Xác minh đúng loại kết quả giao dịch, liên kết nguồn và số tiền |
| Không nhận được phản hồi thì coi là thất bại | Khách đặt lại, tạo đơn hoặc giữ hàng trùng | Có kết quả chưa rõ và cơ chế tra cứu/gửi lại cùng ý định |
| Gửi lại thì chạy lại toàn bộ kiểm tra như đơn mới | Mất giá cũ, tiêu thêm ưu đãi hoặc bị báo hết hàng của chính mình | Tìm kết quả và quyền đã thuộc ý định trước khi tạo tác động độc lập |
| Dùng lại một định danh nhưng cho thay nội dung tùy ý | Kết quả trả về không chứng minh dữ liệu mới đã được nhận | Phát hiện xung đột và yêu cầu một phiên/ý định mới rõ ràng |
| Cho hai đơn cùng thắng sản phẩm cuối | Cam kết bán vượt khả năng đã công bố | Chốt quyền cấp đủ mạnh, nghiệm thu bất biến lượng toàn phạm vi |
| Email gửi lỗi làm đổi đơn thành thất bại | Khách tạo thêm đơn trong khi đơn cũ đang được xử lý | Tách quyết định giao dịch khỏi trạng thái thông báo |
| Nhận một phần nhưng báo thành công toàn giỏ | Thiếu hàng, tổng phí và ưu đãi không đúng kỳ vọng | Công bố đúng phạm vi và sự chấp thuận; nếu không hỗ trợ thì từ chối nguyên giỏ |
| Thu tiền muộn tự phục hồi đơn hết hạn | Lấy lại hàng đã hứa cho khách khác | Áp dụng nhánh tiền muộn có điều kiện, giữ nghĩa vụ đối soát/hoàn |
| Xóa hồ sơ thất bại để “làm sạch” | Mất dấu tiền hoặc quyền giữ chưa giải quyết | Giữ kết luận và nghĩa vụ xử lý dư theo tham chiếu |
| Gộp hai lần mua thật vì giỏ giống nhau | Từ chối giao dịch hợp lệ hoặc trả nhầm kết quả | Dùng định danh ý định và hành động mua thêm, không so nội dung đơn thuần |
| Hủy sau này làm sửa kết quả đặt ban đầu thành thất bại | Không giải thích được cam kết, giữ tồn và thu tiền lịch sử | Lưu sự kiện theo vòng đời, không xóa sự thật tại mốc chấp nhận |

## Bài thực hành

### Bài 1. Mã đơn đã có nhưng cửa hàng chưa nhận bán

Một cửa hàng cấp mã `D-110` ngay khi nhận yêu cầu. Hàng chưa được cấp và nhân viên còn phải xác minh điểm giao. Giao diện ghi “Đặt hàng thành công, chúng tôi chắc chắn giao đủ”. Khách chưa trả tiền. Chính sách thật chỉ nhận bán sau khi đủ hàng và điểm giao hợp lệ.

**Yêu cầu:** chỉ ra hai điều giao diện đang hứa vượt bằng chứng; viết lại thông báo và điều kiện để sau đó được chuyển sang chấp nhận. Nêu dữ liệu khách có thể dùng để tra cứu trong khi chờ.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

Mã D-110 chỉ chứng minh có hồ sơ yêu cầu, chưa chứng minh cấp hàng hoặc điểm giao đủ điều kiện. Câu “thành công” theo nghĩa nhận bán và cam kết giao đủ đều vượt căn cứ. Có thể dùng: “Yêu cầu D-110 đã được ghi nhận. Cửa hàng đang kiểm tra hàng và điểm giao; bạn chưa cần đặt lại”. Chỉ chấp nhận khi đúng phạm vi hàng và điều kiện nhận đã được xác nhận cùng giá/phí khách đồng ý. Khách tra cứu bằng tham chiếu yêu cầu trong phạm vi tài khoản hoặc qua bước xác minh phù hợp; mã không tự là quyền xem toàn bộ hồ sơ.

</details>

### Bài 2. Phản hồi mất sau khi đơn đã được nhận

Ý định `PI-220` có một dòng gồm 2 hộp giá 150.000 đồng/hộp, giảm cấp đơn 30.000 chia đều, phí giao 20.000. Mô hình là nhận đơn trước, giữ đủ 2 hộp rồi chờ thanh toán. Yêu cầu `R-220` đã tạo đơn `O-220`, dành đủ hàng và một lượt ưu đãi; chưa thu tiền. Phản hồi về khách bị mất. Khách gửi lại cùng định danh và nội dung.

**Yêu cầu:** tính tổng phải trả, viết kết quả đúng cho lần gửi lại và liệt kê bốn đại lượng không được tăng. Nếu giá hiện tại tăng lên 160.000/hộp sau khi đơn đã nhận, kết quả có đổi không?

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

Tổng phải trả là 2 × 150.000 − 30.000 + 20.000 = 290.000 đồng. Kết quả gửi lại dẫn về O-220, nêu đơn đã nhận, chưa thu và bước thanh toán theo hạn còn hiệu lực. Số đơn được chấp nhận vẫn một; lượng giữ vẫn hai; lượt ưu đãi vẫn một; số tiền đã thu vẫn không. Nếu có lần thử thanh toán đang mở, không tạo thêm tác động thu độc lập chỉ vì gửi lại. Giá hiện tại không sửa cam kết cũ: 290.000 là tổng của đơn đã được nhận, còn 160.000 mô tả đề nghị mua khác. Nếu khách muốn thay lượng hoặc tạo giao dịch mới, cần một luồng rõ ràng khác với việc lấy lại kết quả.

</details>

### Bài 3. Chỉ một người được cấp hàng cuối, nhưng người còn lại đã có tiền

Có một bình C cuối cùng. Hai ý định độc lập `PI-X` và `PI-Y` cùng xin mua. Cửa hàng chỉ nhận nguyên giỏ khi quyền hàng đã có hiệu lực, không hỗ trợ đặt trước. X được cấp bình; Y không được cấp. Do một luồng tiền về muộn, Y có khoản thu `PAY-Y` thành công 420.000 đồng. Không có bằng chứng cửa hàng đã nhận đơn Y. Chính sách ca không tự phục hồi một ý định bị từ chối khi không còn hàng.

**Yêu cầu:** nêu kết quả đặt của X và Y mà không cộng quá tồn; giải thích vì sao tiền của Y không tự chứng minh đơn thành công; đề xuất hồ sơ nghĩa vụ cần giữ để xử lý 420.000 và lời nhắn không gây hiểu nhầm. Không giả định tiền đã được hoàn ngay.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

X chỉ được công bố nhận đơn nếu ngoài quyền C còn đủ các điều kiện khác trong hợp đồng. Y không được công bố thành công chỉ vì đã có tiền: quyền hàng đã thuộc X và mô hình không cho đặt trước. Giữ PAY-Y, nguồn và số tiền, liên kết PI-Y, quyết định từ chối, lý do không thể cấp, nghĩa vụ xử lý tiền và trạng thái xử lý hiện tại. Có thể thông báo “Yêu cầu mua chưa được chấp nhận do không còn hàng. Cửa hàng đã ghi nhận khoản thanh toán 420.000 và đang xử lý theo chính sách; bạn không cần thanh toán lại”. Chỉ nói “đã hoàn” khi có bằng chứng khoản hoàn thành công. Không tạo một giữ hàng giả hoặc tước quyền X để làm số liệu Y trông cân.

</details>

### Bài 4. Bàn giao hợp đồng cho một giỏ có gửi lại và thay đổi dữ liệu

Khách xác nhận `Q-440-v1`: 3 sản phẩm D giá 100.000 mỗi sản phẩm, giảm tổng 30.000 chia đều, phí giao 15.000. Ý định `PI-440` và yêu cầu `R-440` theo mô hình nhận nguyên giỏ trước tiền. Đã nhận `O-440`, giữ 3 D, chốt một lượt ưu đãi và chưa thu. Sau lỗi mạng, khách thử hai thao tác riêng:

- Thao tác A: gửi lại R-440 với Q-440-v1.
- Thao tác B: dùng R-440 nhưng đổi thành 2 D và yêu cầu phí giao mới 25.000; chưa có bản giá được cửa hàng và khách xác nhận cho thay đổi này.

**Yêu cầu:** lập bảng kết quả cho A và B; tính tổng đã chốt của O-440; viết bốn tiêu chí Given–When–Then cho nhận lần đầu, gửi lại, khác nội dung và thông báo thất bại. Chỉ ra vì sao không được tự dùng phép cộng mới để kết luận thao tác B đã được nhận.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Tổng O-440 là 300.000 − 30.000 + 15.000 = 285.000 đồng. A lấy lại O-440 và đúng bản giá đó; không tăng số đơn, giữ hàng hoặc lượt ưu đãi. B là xung đột giữa định danh cũ và nội dung khác; không được ghi đè O-440 hoặc trả O-440 như bằng chứng đã nhận 2 D. Cần luồng sửa đơn nếu được phép, hoặc một ý định/bản giá mới có sự xác nhận rõ. Chưa thể giữ nguyên giảm 30.000 cho hai D vì chưa biết điều kiện ưu đãi và chưa có đề nghị mới được xác nhận.

| Thao tác | Kết quả trả về | Trạng thái O-440 và tác động |
| :--- | :--- | :--- |
| A: R-440 cùng Q-440-v1 | Đã có kết quả nhận O-440, tổng 285.000; chưa thu | Vẫn 3 D, giữ 3, một lượt ưu đãi; không tăng thêm |
| B: R-440 nhưng còn 2 D và phí mới | Xung đột nội dung, chưa nhận bản thay đổi | Không đổi số lượng, giá hoặc quyền của O-440; cần luồng xác nhận khác |

Bốn tiêu chí mẫu:

1. **Given** dữ liệu Q-440-v1 hợp lệ và đủ quyền, **When** chốt nhận R-440, **Then** chỉ có một O-440 tổng 285.000, giữ 3 D, một lượt ưu đãi và chưa thu.
2. **Given** O-440 đã nhận nhưng phản hồi bị mất, **When** gửi lại cùng dữ liệu, **Then** nhận kết quả của O-440, không tạo quyền hoặc đơn mới.
3. **Given** R-440 đã gắn Q-440-v1, **When** nhận nội dung 2 D cùng định danh, **Then** báo xung đột, không sửa ngầm bản gốc hoặc coi tổng mới đã được đồng ý.
4. **Given** quyết định nhận O-440 có hiệu lực, **When** email xác nhận gửi lỗi, **Then** trạng thái nhận đơn vẫn giữ, còn việc gửi thông báo được theo dõi riêng.

Không đủ dữ liệu để tự tính một “tổng hợp lệ mới” cho B: việc số lượng đổi có thể thay quyền ưu đãi, phí và loại cam kết. Tính được một phép cộng không chứng minh đã có sự chấp thuận nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “có mã đơn” và “đơn đã được chấp nhận” không phải lúc nào cũng đồng nghĩa?
2. Cùng một giỏ và cùng số tiền có đủ để kết luận hai yêu cầu là gửi lại không? Vì sao?
3. Ranh giới “nhận đơn rồi chờ thanh toán” khác “chỉ nhận sau xác nhận tiền” ở điều gì phải chứng minh?
4. Sau mất phản hồi, vì sao vừa không được báo thất bại ngay, vừa không được khẳng định thành công khi chưa tra được bằng chứng?
5. Một email xác nhận bị lỗi có làm mất quyết định nhận đơn không? Thông tin nào vẫn phải được giữ?
6. Vì sao một khoản thu về muộn sau hết hạn không tự cấp lại quyền mua hàng cuối, kể cả khi số tiền đúng tổng cũ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã có thể được cấp khi mới tiếp nhận hoặc tạo đơn nháp. Chấp nhận còn phải có quyết định cùng điều kiện hàng, giá, ưu đãi và tiền theo mô hình; đánh đồng hai mốc sẽ hứa vượt bằng chứng.
2. Không. Khách có thể muốn mua thêm thật, hoặc hai người mua có nội dung giống nhau. Cần định danh ý định, phạm vi chủ thể và bản xác nhận để phân biệt gửi lại với giao dịch mới, tránh gộp sai hoặc tạo trùng.
3. Mô hình nhận trước chứng minh đủ cam kết hàng/giá/quyền liên quan và nêu nghĩa vụ trả sau; chưa được nói đã thu. Mô hình nhận sau tiền còn phải chứng minh điều kiện tiền đúng loại theo chính sách tại ranh giới, không dùng việc chuyển trang làm bằng chứng.
4. Mất phản hồi chỉ cho biết khách chưa nhận kết quả, không chứng minh giao dịch chưa xảy ra. Khi thiếu căn cứ phải công bố chưa xác định và cho đường tra cứu cùng ý định; sau khi tìm được quyết định mới công bố kết luận, không đoán theo cảm giác hoặc tạo một đơn khác để thử.
5. Không, nếu quyết định chấp nhận đã có hiệu lực theo hợp đồng. Vẫn giữ tham chiếu yêu cầu–đơn, bản khách xác nhận, quyền cấp và việc gửi thông báo chưa hoàn tất; thông báo là nghĩa vụ riêng, không phải quyền xóa giao dịch.
6. Tiền chứng minh một tác động tài chính, không chứng minh hàng còn được cấp cho ý định cũ. Hàng có thể đã thuộc người khác; phải xét chính sách tiền muộn và giữ nghĩa vụ xử lý tiền, không tự phục hồi hoặc tuyên bố đã hoàn khi chưa có kết quả hoàn.

</details>

## Checklist nghiệm thu

- [ ] Nêu đúng mô hình bán, phạm vi nguyên giỏ hay một phần và điều kiện tiền tại mốc chấp nhận.
- [ ] Mỗi kết quả dẫn về đúng chủ thể, ý định, yêu cầu và bản dữ liệu khách đã xác nhận.
- [ ] Phân biệt cấp mã nháp, chấp nhận bán, đã thu và đã giao trên thông báo cùng dữ liệu tra cứu.
- [ ] Kiểm chứng hàng và quyền ưu đãi cần có tại ranh giới bằng tham chiếu và số lượng cụ thể.
- [ ] Hai ý định cạnh tranh sản phẩm cuối không tạo tổng quyền giữ hiệu lực vượt lượng được cấp.
- [ ] Gửi lại cùng dữ liệu trả hoặc tiếp tục cùng kết quả; đơn, giữ hàng, lượt ưu đãi và tác động tiền không tăng trùng.
- [ ] Cùng định danh nhưng khác nội dung có kết quả xung đột, không sửa ngầm cam kết hoặc tự tạo đơn mới.
- [ ] Thay giá hoặc quyền ưu đãi trước chấp nhận có luồng xác nhận lại; gửi lại sau chấp nhận giữ đúng căn cứ gốc.
- [ ] Mất phản hồi có kết quả tạm trung thực và đường tra cứu an toàn, không mặc nhiên yêu cầu khách đặt mới.
- [ ] Từ chối hoặc hết hạn còn tiền/quyền dành tạm đều có nghĩa vụ xử lý dư, bằng chứng và chủ sở hữu.
- [ ] Email lỗi, thông báo tiền lặp và trả một phần không xóa quyết định đặt lịch sử hoặc tạo thêm đơn.
- [ ] Kết quả tra cứu có bước tiếp theo đúng trạng thái và chỉ hiển thị dữ liệu mà người xem được phép biết.

## 12. Bản bàn giao cuối của yêu cầu đặt hàng

Trước khi coi ranh giới đã rõ, bộ yêu cầu cần trả lời được tám câu hỏi liên kết với nhau:

1. **Khách đang yêu cầu việc gì?** Xác định ý định và bản dữ liệu được chấp nhận, bao gồm hàng, tổng tiền và điều kiện nhận.
2. **Thời điểm nào được phát lời xác nhận?** Gắn với quyết định và tập điều kiện, không gắn đơn thuần với việc cấp mã hoặc gửi thông điệp.
3. **Cửa hàng đã cam kết những gì?** Nêu phần hàng, giá, quyền ưu đãi và thời hạn, cùng những gì chưa cam kết như chưa thu hoặc chưa giao.
4. **Gửi lại sẽ xảy ra gì?** Có kết quả ổn định cho cùng dữ liệu và phản hồi xung đột cho dữ liệu khác, không để một định danh gánh hai lời hứa.
5. **Khi chưa rõ kết quả, khách đi đâu?** Có đường tra cứu hoặc tiếp tục cùng ý định, không đẩy họ vào một lần mua mới vô tình.
6. **Tài nguyên và tiền có được bảo toàn không?** Kiểm tra sản phẩm cuối, lượt ưu đãi, khoản thu, trạng thái chờ và tác động bù có chủ sở hữu.
7. **Thông báo và lịch sử có phản ánh đúng không?** Tin nhắn không thay thế giao dịch; sự kiện hủy/trả sau này không xóa quyết định đặt ban đầu.
8. **Có thể chứng minh kết quả từ dữ liệu nào?** Có quan hệ yêu cầu–quyết định–đơn–quyền cấp–tiền và chỉ lộ thông tin theo quyền.

Một ranh giới thành công tốt không cố nhét mọi bước của vòng đời đơn vào lúc khách bấm nút. Nó xác nhận **đúng một cam kết, đúng phạm vi, đúng căn cứ và đúng một lần**, rồi cho biết rõ phần việc tiếp theo. Nhờ vậy, khách không phải mua lại vì mất phản hồi, vận hành không phải đoán ý nghĩa của mã đơn và đội kiểm thử có thể chứng minh tính đúng trong cả ca thuận lẫn ca cạnh tranh, gửi lại hoặc tiền về muộn.

## Tài liệu tham khảo

1. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cơ chế gửi lại theo khóa, đối chiếu nội dung và giới hạn phạm vi bảo vệ; không lấy thời hạn khóa của nhà cung cấp thay cho lịch sử cam kết của cửa hàng.
2. [Stripe — Payment status updates](https://docs.stripe.com/payments/payment-intents/verifying-status): Tra trạng thái và cách xác minh kết quả tiền để tách điều hướng giao diện, đang xử lý và bằng chứng thanh toán; không suy điều kiện nhận đơn từ một trạng thái tiền riêng lẻ.
3. [commercetools — Orders API](https://docs.commercetools.com/api/projects/orders): Đối chiếu mô hình đơn tạo từ giỏ, giá, dòng hàng và các trạng thái liên quan khi xây bộ dữ liệu chứng minh ranh giới. Chính sách nhận trước hay sau tiền trong bài là giả định nghiệp vụ, không phải quy tắc chung của nền tảng.
