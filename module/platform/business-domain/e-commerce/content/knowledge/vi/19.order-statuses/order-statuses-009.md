# Xác định thông báo phải gửi khi trạng thái hoặc quyền lợi thay đổi

> **Trọng tâm bài học:** Xác định thay đổi cam kết, hàng, tiền và quyền lợi cần báo cho từng người nhận theo đúng dòng, số lượng và quyết định có hiệu lực. **Nguyên tắc cốt lõi:** Nội dung chỉ khẳng định điều đã có bằng chứng; thử lại kênh gửi không được tạo lại đơn, giữ tồn, thu tiền hoặc hoàn tiền.

## Mục tiêu học tập

- Phân biệt sự kiện nghiệp vụ, quyết định tạo thông điệp và kết quả phát trên kênh để không thông báo thành công sớm.
- Thiết kế hợp đồng thông báo gồm nguồn, phạm vi, người nhận, dữ kiện, hành động và điều kiện kiểm tra lại trước gửi.
- Tính đúng tiền hoàn, điểm dự kiến, điểm đã ghi nhận và quyền mã trong ca hủy hoặc trả một phần theo phân bổ gốc.
- Xử lý thông tin lặp, đến muộn, bị thay thế và lỗi kênh mà không làm phát sinh thêm tác động hàng hoặc tiền.
- Kiểm chứng bộ thông báo đầu-cuối bằng nội dung thực tế, danh sách trường được phép và dấu vết liên kết nguồn.

## 1. Thông báo phải giúp khách quyết định việc tiếp theo

Một đơn chuyển nhãn từ “đang xử lý” sang “đang xử lý” vẫn có thể cần thông báo: một dòng vừa bị hủy, tiền hoàn đang chờ, ngày giao của kiện còn lại vừa đổi hoặc số điểm sẽ được nhận vừa giảm. Ngược lại, kho đổi nhân viên phụ trách không nhất thiết tạo ra một thông điệp mới cho khách.

Vì vậy, không bắt đầu từ câu hỏi “mỗi trạng thái gửi mẫu thư nào?”. Hãy bắt đầu từ **sự thay đổi có ý nghĩa đối với người nhận**:

- Khách vừa có một cam kết mới hay một cam kết cũ không còn thực hiện được?
- Số tiền phải trả, đã thu, được hoàn hoặc đang chờ hoàn thay đổi thế nào?
- Quyền dùng ưu đãi, nhận điểm, giữ hàng, hủy hay trả hàng có thay đổi không?
- Khách cần làm gì, trước điều kiện hoặc thời hạn nào, và có cách kiểm tra nào đáng tin cậy?
- Một người vận hành cần được cảnh báo để giải quyết ngoại lệ hay chỉ cần ghi lịch sử?

Bài này tập trung vào thông báo của vòng đời đơn thương mại điện tử. “Thông báo” bao gồm nội dung trong trang đơn, hộp thông báo, thư, tin nhắn hoặc cảnh báo cho vận hành. Không coi quảng cáo là phần mặc định của thông báo giao dịch; cũng không dùng việc gửi thông báo để thay cho cập nhật đơn, giữ tồn, thu tiền hay hoàn tiền.

Một bản đặc tả tốt phải trả lời được: **đổi điều gì, thuộc phạm vi nào, ai được biết, khi nào đủ căn cứ, nói gì, làm gì khi gửi lỗi, và làm sao chứng minh không nói sai hoặc gửi trùng**.

## 2. Phân biệt sự kiện nghiệp vụ với vòng đời gửi thông báo

### 2.1. Không có quan hệ một-một giữa trạng thái và thông điệp

Một trạng thái hiển thị thường là kết quả tổng hợp. Đơn “đã giao một phần” có thể trải qua nhiều thay đổi:

1. Kiện A đã giao, kiện B vẫn chờ lấy hàng.
2. Kiện B trễ so với cam kết, còn quyền hủy hợp lệ.
3. Khách hủy B, cửa hàng chấp nhận và phát sinh nghĩa vụ hoàn.
4. Khoản hoàn cho B thành công.

Nhãn tổng đơn có thể không đổi ở một vài bước, nhưng quyền, tiền và hành động cần làm đã khác. Nếu chỉ nghe sự kiện “status changed”, hệ thống dễ bỏ sót thông báo hoàn tiền hoặc trễ hẹn.

Ngược lại, một sự kiện có thể tạo nhiều đầu ra khác nhau: khách được báo khoản hoàn đang chờ; nhân viên tài chính được cảnh báo nếu kết quả không rõ vượt ngưỡng; trang đơn được cập nhật để người hỗ trợ nhìn cùng một sự thật. Đó là ba mục đích, không phải ba lần gửi nguyên cùng nội dung cho khách.

### 2.2. Hai chuỗi trạng thái phải độc lập

| Chuỗi nghiệp vụ | Chuỗi thông báo |
|---|---|
| Yêu cầu hủy đã tiếp nhận | Thông điệp chưa được đánh giá đủ điều kiện |
| Quyết định hủy được chấp thuận | Đã tạo nội dung theo quyết định |
| Quyền hoàn được duyệt | Đã đưa vào hàng đợi gửi |
| Lệnh hoàn được gửi, chưa rõ kết quả | Nhà cung cấp kênh đã nhận yêu cầu gửi |
| Giao dịch hoàn thành công hoặc thất bại cuối cùng | Kênh báo phát được, không phát được hoặc chưa rõ |
| Khoản tiền được đối chiếu theo bằng chứng | Người nhận mở/đọc nếu kênh có tín hiệu đáng tin cậy |

Các hàng trong hai cột không phải ánh xạ ngang. “Nhà cung cấp đã nhận thư” không chứng minh hoàn tiền thành công. “Khách chưa đọc” không làm quyết định hủy hết hiệu lực. “Gửi thư lỗi” không được tự hoàn tiền lại.

Nên gọi tên rõ `đã tạo`, `đã xếp gửi`, `đã bàn giao kênh`, `kênh báo phát được`, `kênh báo lỗi` và `chưa rõ kết quả`. Không gom tất cả thành một cờ `notified = true` vì mỗi mức chứng minh một điều khác nhau.

### 2.3. Phân biệt yêu cầu, quyết định và kết quả

Ví dụ khách bấm “Hủy một áo”:

- **Tiếp nhận yêu cầu:** cửa hàng mới có yêu cầu, chưa cam kết áo sẽ được hủy. Có thể phản hồi ngay trong trang đơn: “Đã nhận yêu cầu, đang kiểm tra khả năng dừng giao”.
- **Chấp thuận hủy:** quyết định có hiệu lực trên đúng một áo, số lượng phải giao giảm, tiền hoàn được xác định theo chính sách.
- **Thực hiện hoàn:** khoản hoàn có thể còn đang xử lý. Thông điệp phải phân biệt tiền được duyệt với tiền đã có kết quả giao dịch.

Nếu ba mốc bị viết thành “Hủy và hoàn tiền thành công” ngay từ lúc bấm nút, thông báo tạo kỳ vọng sai dù dữ liệu bên trong vẫn đúng.

## 3. Lập danh mục thay đổi đáng thông báo theo dòng và quyền lợi

### 3.1. Các nhóm thay đổi cần xét

| Nhóm thay đổi | Phạm vi cần giữ | Khách cần biết điều gì | Không được suy diễn |
|---|---|---|---|
| Đơn được ghi nhận | Yêu cầu đặt và mã đơn | Đã có hồ sơ nào, hiện cần làm gì | Có mã đơn không đồng nghĩa đã được chấp nhận bán |
| Đơn được chấp nhận | Phiên bản cam kết, các dòng và lượng | Hàng, giá, phí, phương thức và cam kết đã chốt | Không lấy giá danh mục hiện tại thay giá đã chốt |
| Thanh toán | Lần thử, khoản thu, nghĩa vụ còn lại | Còn cần trả hay đã xác nhận được khoản nào | Một lần thử lỗi không xóa khoản thu thành công khác |
| Giữ chỗ hoặc hết hạn | Dòng, lượng, thời hạn giữ có hiệu lực | Quyền giữ nào sắp hết hoặc đã hết | Không hứa còn hàng chỉ vì trang sản phẩm chưa cập nhật |
| Thực hiện và giao nhận | Nhóm giao, dòng, lượng | Kiện nào tiến triển, phần nào chưa giao | Một kiện giao xong không phải cả đơn giao xong |
| Trễ hoặc đổi cam kết | Phần bị ảnh hưởng và bản cam kết cũ/mới | Điều gì đổi, lựa chọn nào còn hợp lệ | Không coi dự báo mới là lời hứa chắc chắn nếu chưa chốt |
| Hủy | Yêu cầu và quyết định trên phần lượng | Phần nào hủy được, phần nào tiếp tục | Yêu cầu hủy không phải quyết định hủy |
| Trả và hoàn | Hồ sơ trả, dòng nguồn, quyền hoàn, giao dịch | Cần gửi gì, được duyệt bao nhiêu, tiền ở giai đoạn nào | Nhận hàng trả không mặc nhiên là hoàn tiền xong |
| Ưu đãi và điểm | Quyền lợi, phiên bản chính sách, phần phân bổ | Được giữ, mất, khôi phục hay đang chờ bao nhiêu | Không xét lại bằng chính sách mới chỉ để viết thông báo |
| Đính chính | Sự thật bị báo sai và quyết định sửa | Thông tin nào thay thế thông tin cũ, cần làm gì | Không âm thầm xóa lịch sử khiến khách không hiểu mâu thuẫn |

Danh mục này là khung quyết định, không phải yêu cầu gửi một tin ở mọi hàng. Mỗi cửa hàng cần chốt mục nào phải thông báo chủ động, mục nào chỉ cập nhật trang đơn, và điều kiện nào nâng thành cảnh báo.

### 3.2. Ba mức thay đổi khác nhau

**Thay đổi trạng thái:** một khoản hoàn từ chờ sang thành công. Thường có ý nghĩa trực tiếp vì khách chờ kết quả.

**Thay đổi dữ kiện trong cùng trạng thái:** khoản hoàn vẫn chờ nhưng số tiền được duyệt vừa điều chỉnh sau khi phát hiện phân bổ sai. Cần thông báo nếu làm đổi quyền hoặc kỳ vọng, dù nhãn chưa đổi.

**Thay đổi kỹ thuật không đổi nghĩa:** xử lý lại cùng một xác nhận đã áp dụng, cập nhật dấu thời gian đồng bộ hoặc chuyển nhà cung cấp gửi. Không tạo thông báo nghiệp vụ mới chỉ vì có một bản ghi mới.

Để xác định mức thay đổi, so sánh trạng thái và giá trị **cùng phạm vi, cùng phiên bản quyết định**. So tổng đơn ở hai thời điểm nhưng không biết dòng nào đổi sẽ không giải thích được việc khách phải làm.

### 3.3. Dùng một câu kiểm tra trước khi thêm thông báo

> Nếu không chủ động gửi thông tin này, người nhận có thể trả tiền sai, bỏ lỡ hành động hợp lệ, hiểu sai cam kết, xử lý trùng hoặc không phát hiện quyền lợi bị đổi không?

Nếu câu trả lời là có, cần xác định một thông điệp hoặc một cơ chế thay thế thực sự đủ dùng. Nếu chỉ là nhật ký nội bộ, đừng biến nó thành một tin “đơn đang được xử lý” lặp lại không có dữ kiện mới.

## 4. Hợp đồng thông báo: đặc tả điều kiện trước khi viết câu chữ

Mỗi loại thông báo nên có một bản ghi đặc tả. Tên mẫu chỉ là một phần nhỏ.

| Thành phần | Câu hỏi phải trả lời | Ví dụ cho hủy một phần |
|---|---|---|
| Mục đích | Người nhận cần biết hoặc làm gì? | Biết một áo không còn được giao và quyền hoàn tương ứng |
| Sự kiện nguồn | Bằng chứng nghiệp vụ nào kích hoạt? | Quyết định hủy CA-01 có hiệu lực |
| Phạm vi | Đơn, dòng, lượng, kiện hay khoản tiền nào? | N-901, L1-U2, một áo thuộc G2 |
| Phiên bản | Đang thông báo quyết định nào? | Quyết định hủy v1, phân bổ giá gốc v1 |
| Điều kiện đủ | Khi nào được tạo thông điệp? | Quyết định đã ghi nhận, số tiền hoàn đã xác định |
| Điều kiện chặn | Trường hợp nào không gửi bản này? | Quyết định bị thay thế trước khi gửi, người nhận không còn quyền xem |
| Người nhận | Ai được biết phần nào? | Người mua xem hủy và tiền; người nhận kiện chỉ xem phần giao liên quan |
| Nội dung bắt buộc | Những dữ kiện không thể thiếu? | Một áo, 270.000 đồng được duyệt hoàn, trạng thái khoản hoàn |
| Hành động | Người nhận có việc gì hợp lệ để làm? | Mở trang đơn; không yêu cầu đặt lại để được hoàn |
| Kênh và mức ưu tiên | Dùng kênh nào trong điều kiện nào? | Trang đơn + kênh giao dịch đã xác minh theo cấu hình |
| Khóa chống lặp | Khi nào hai lần xử lý là cùng một thông báo? | Cùng quyết định CA-01/v1, cùng mục đích, cùng người nhận |
| Thời hạn hữu ích | Đến lúc nào nội dung vẫn còn đúng và có tác dụng? | Không gửi lời mời chờ quyết định sau khi đã có kết quả cuối |
| Chính sách lỗi | Thử lại hay chuyển xử lý cho ai? | Thử lại giới hạn; lỗi liên hệ đi vào công việc hỗ trợ |
| Dấu vết | Lưu bằng chứng nào để giải thích? | Phiên bản mẫu, dữ liệu dùng, từng lần gửi và kết quả kênh |

Không dùng tên `order_updated` làm đủ đặc tả. Nó chưa nói thay đổi nào đáng gửi, ai nhận, phạm vi nào và tình huống trùng lặp nào phải chặn.

### 4.1. Điều kiện tạo và điều kiện gửi không hoàn toàn giống nhau

Một thông điệp có thể hợp lệ lúc được tạo nhưng đã không còn thích hợp khi tới lượt gửi. Ví dụ “Còn 15 phút để thanh toán” được tạo lúc quyền giữ còn hiệu lực; trước khi gửi, tiền đã được xác nhận hoặc thời hạn đã hết.

Đặc tả cần kiểm tra lại ít nhất:

- Quyết định nguồn còn hiệu lực hay đã bị thay thế?
- Hành động được mời thực hiện còn hợp lệ trên đúng đơn và phần lượng không?
- Thông điệp mới hơn đã giải quyết cùng nhu cầu chưa?
- Người nhận và kênh còn phù hợp với quyền truy cập và tình trạng liên hệ không?

Kiểm tra lại không có nghĩa âm thầm thay dữ kiện của một thông báo lịch sử bằng trạng thái mới. Có thể bỏ bản hết tác dụng, tạo thông điệp kết quả đúng hoặc gửi bản tổng hợp được thiết kế riêng, nhưng phải lưu lý do.

### 4.2. Kết quả quyết định thông báo phải tường minh

Không phải chỉ có “gửi” và “không gửi”. Các kết quả nên bao gồm:

- Tạo một thông điệp mới.
- Gộp vào bản tổng hợp đang chờ trong phạm vi được phép.
- Bỏ vì đã có cùng thông điệp nghiệp vụ.
- Hủy bản đang chờ vì hết tác dụng hoặc bị thay thế.
- Chờ tiền đề hoặc chờ xác minh dữ kiện.
- Chuyển ngoại lệ cho người có trách nhiệm.
- Chỉ cập nhật trang đơn theo chính sách đã chốt.

Nhờ vậy, khi khách hỏi vì sao không nhận tin, vận hành có thể biết đó là lựa chọn chính sách, lỗi kênh hay dữ kiện chưa đủ căn cứ.

### 4.3. Luồng quyết định trước khi gửi

```mermaid
flowchart TD
    A["Thay đổi hàng, tiền hoặc quyền đã ghi nhận"] --> B["Xác định nguồn, phiên bản và phạm vi"]
    B --> C{"Đủ căn cứ và đúng người nhận?"}
    C -- "Chưa đủ" --> D["Chờ xác minh hoặc mở ngoại lệ"]
    C -- "Đủ" --> E{"Đã có cùng thông điệp nghiệp vụ?"}
    E -- "Có" --> F["Tìm lại bản đã có và lịch sử gửi"]
    E -- "Chưa" --> G["Chốt dữ kiện và tạo thông điệp"]
    G --> H{"Còn hiệu lực và hành động còn hợp lệ?"}
    F --> N{"Còn lần gửi cần xử lý theo chính sách?"}
    N -- "Không" --> O["Kết thúc đối chiếu, không gửi lại"]
    N -- "Có" --> H
    H -- "Không" --> I["Bỏ, thay thế hoặc cập nhật trang đơn có lý do"]
    H -- "Có" --> J["Bàn giao kênh và lưu tham chiếu lần thử"]
    J --> K{"Kết quả kênh có rõ?"}
    K -- "Phát được" --> L["Lưu bằng chứng, không suy thành đã đọc"]
    K -- "Lỗi hoặc chưa rõ" --> M["Tra kết quả, thử lại có giới hạn hoặc chuyển hỗ trợ"]
    M --> H
```

Điểm quay lại chỉ xử lý cùng thông điệp còn cần gửi hoặc được phép thử lại, rồi kiểm tra hiệu lực trước lần gửi tiếp theo. Bản đã hoàn tất đủ theo chính sách chỉ được đối chiếu lịch sử, không bị gửi lại vì nhận thêm bản nguồn. Luồng không quay về thao tác hủy, giữ hàng hoặc hoàn tiền; nếu cần một quyết định đính chính mới thì quyết định đó phải có nguồn, phiên bản và phạm vi riêng.

## 5. Chọn người nhận, phạm vi thông tin và kênh

### 5.1. Người mua không luôn là người nhận hàng

Một đơn quà tặng có người trả tiền, người nhận quà và nhân viên cửa hàng cùng liên quan. Không nên gửi cùng một bản chi tiết cho mọi số điện thoại trên đơn.

| Người nhận | Thông tin có thể cần theo vai trò | Không tự động kèm |
|---|---|---|
| Người mua hoặc chủ thể được phép quản lý đơn | Cam kết bán, tiền, quyền hủy/trả, tiến độ các phần đơn | Thông tin nội bộ vượt nhu cầu quản lý đơn |
| Người nhận của một kiện | Hẹn giao, phần hàng hoặc chỉ dẫn cần cho việc nhận | Giá quà, nguồn thanh toán, toàn bộ lịch sử hoàn hoặc kiện khác |
| Người bàn giao hàng trả | Mã và phạm vi lấy trả, hướng dẫn đóng gói đã chốt | Quyền nhận tiền hoàn chỉ vì họ bàn giao hàng |
| Kho phụ trách | Dòng, lượng, nhóm, quyết định dừng hoặc tiếp tục | Toàn bộ dữ liệu tiền hoặc dữ liệu khách không phục vụ công việc |
| Hỗ trợ hoặc tài chính | Ngoại lệ và bằng chứng đúng nhiệm vụ | Dữ liệu xác thực thanh toán hoặc thông tin nhạy cảm không cần thiết |

Phạm vi cụ thể phụ thuộc mô hình cửa hàng và quyền đã xác lập. Điều cần đặc tả là **danh sách trường được phép trên từng đầu ra**, không chỉ là tên vai trò chung chung.

### 5.2. Kênh chính, kênh bổ sung và kênh dự phòng

Trang đơn là nơi kiểm tra trạng thái hiện tại có kiểm soát truy cập. Thông báo chủ động giúp khách biết có thay đổi mà không phải mở trang liên tục. Hai chức năng bổ sung cho nhau.

Khi chọn kênh, xét:

1. Độ khẩn và độ dài nội dung cần truyền.
2. Kênh đã được xác minh, cấu hình và cho phép dùng cho mục đích đó.
3. Khả năng lộ thông tin trên màn hình khóa, hộp thư chia sẻ hoặc số nhận hàng.
4. Có tín hiệu phát được đáng tin cậy hay không.
5. Chi phí và rủi ro làm phiền nếu nhiều kiện hoặc nhiều dòng cùng đổi.
6. Kênh dự phòng có thật sự được phép và đến đúng chủ thể không.

Không coi việc một kênh lỗi là quyền tự chọn bất kỳ số liên hệ khác trên hồ sơ. Chuyển từ thư của người mua sang số người nhận quà có thể làm lộ giá hoặc khoản hoàn.

### 5.3. Tách giao dịch khỏi quảng cáo

“Khoản hoàn 270.000 đồng đang xử lý” phục vụ một nghĩa vụ hiện có. “Mua thêm để được tặng mã” là đề nghị mới. Trộn hai nội dung làm khó việc xác định mục đích, quyền gửi và cách khách quản lý thông báo.

Đối với bài học này, giả định cửa hàng đã xác lập cơ sở và cấu hình hợp lệ cho từng loại liên hệ. Khi triển khai thật, cần đối chiếu quy định áp dụng và lựa chọn của khách theo thị trường, kênh, mục đích. Không suy rằng mọi tin gắn mã đơn đều được phép gửi không giới hạn.

## 6. Thông báo về quyền lợi phải giải thích được phép tính

### 6.1. Tách quyền tạm tính, quyền đã phát sinh và quyền đã sử dụng

Điểm dự kiến nhận khi đặt khác điểm đã ghi nhận vào tài khoản. Mã đã gắn vào đơn khác mã đã được khôi phục để dùng lại. Tiền được duyệt hoàn khác tiền đã có kết quả hoàn thành công.

Ví dụ một áo có giá 300.000 đồng, được phân bổ giảm 30.000 đồng nên thực trả 270.000 đồng. Khi hủy áo theo chính sách giữ nguyên phân bổ gốc:

- Không thông báo hoàn 300.000 đồng chỉ vì giá niêm yết là 300.000.
- Không lấy giá bán hôm nay tính khoản hoàn.
- Không nói “đã hoàn mã” nếu chính sách chỉ khôi phục khi hủy toàn bộ, còn đây là hủy một phần.
- Nếu điểm dự kiến của áo là 27 điểm, phải nói rõ giảm **điểm dự kiến**, không khẳng định đã trừ 27 điểm khỏi số dư đã có.

### 6.2. Một thay đổi có thể gồm lợi và nghĩa vụ mới

Nếu chính sách trả hàng của một ca cho phép thu hồi một phần ưu đãi khi không còn đủ điều kiện, thông báo cần giải thích:

- Giá trị hàng đủ điều kiện hoàn theo phân bổ gốc.
- Điều chỉnh nào được áp dụng và theo chính sách nào của đơn.
- Khoản hoàn cuối cùng và phần đã/đang hoàn nếu có.
- Số điểm hoặc quyền mã bị điều chỉnh, tách khỏi tiền.
- Khách cần xác nhận điều gì trước khi quyết định có hiệu lực, nếu luồng này yêu cầu xác nhận.

Không tự đặt chính sách thu hồi để làm thông báo có vẻ đầy đủ. Nếu chính sách ca không thu hồi ưu đãi, bản tin không được tự trừ thêm tiền vì giỏ còn lại thấp hơn ngưỡng hiện tại.

### 6.3. Cấu trúc thông tin nên có

Một thông điệp thay đổi quyền lợi nên giữ đủ:

```text
Đối tượng: đơn / dòng / lượng / hồ sơ liên quan
Điều thay đổi: trước → sau hoặc giá trị tăng / giảm
Căn cứ: quyết định và chính sách áp dụng cho đơn
Tình trạng: dự kiến / có hiệu lực / đang thực hiện / đã có kết quả
Ảnh hưởng tiếp theo: còn phải trả, còn giao, còn được dùng quyền gì
Hành động: việc khách có thể làm hoặc xác nhận không cần thao tác
Nơi kiểm tra: trang đơn hoặc hồ sơ quyền lợi có kiểm soát truy cập
```

Không cần đưa toàn bộ lịch sử vào tin ngắn. Tuy nhiên, trang đích phải giải thích được các con số, và nội dung rút gọn không được làm đổi nghĩa của trạng thái.

## 7. Chống gửi trùng, gửi sai thứ tự và gửi thông tin hết tác dụng

### 7.1. Chống trùng theo tác động nghiệp vụ

Cùng một giao dịch hoàn có thể được hệ thống thanh toán thông báo nhiều lần. Nếu mỗi lần nhận lại tạo một thư “Bạn vừa được hoàn 270.000 đồng”, khách có thể tưởng có nhiều khoản hoàn.

Cần phân biệt ba định danh:

- **Thông báo nguồn:** một lần nhận dữ liệu từ hệ thống khác.
- **Tác động nghiệp vụ:** một quyết định hoặc giao dịch được áp dụng vào đơn.
- **Thông điệp gửi người nhận:** một nội dung, một mục đích và một phiên bản cần truyền.

Khóa của thông điệp phải dựa vào đối tượng nghiệp vụ, phiên bản, mục đích và người nhận thích hợp, không chỉ dựa vào mã thông báo nguồn. Hai xác nhận nguồn khác nhau cho cùng giao dịch không tạo hai sự thật tiền.

Một lần gửi lại do kênh lỗi vẫn thuộc cùng thông điệp; nó là một **lần thử gửi**, không phải một khoản hoàn hoặc một thông báo nghiệp vụ mới. Nếu chủ động gửi trên hai kênh theo chính sách, phải ghi đó là hai đầu ra của cùng mục đích, không giả vờ là hai thay đổi quyền lợi.

### 7.2. Đến muộn khác với đính chính

Giả sử đơn đã chấp nhận hủy một phần nhưng sự kiện “đang chuẩn bị” của chính phần đó đến sau. Không gửi lại “hàng đang được chuẩn bị” chỉ vì nó vừa tới hàng đợi. Cần đối chiếu phiên bản và quyết định hiệu lực.

Tuy nhiên, nếu có bằng chứng xác minh rằng kiện thực tế đã rời kho trái với quyết định dừng, đó không phải sự kiện cũ có thể bỏ qua. Cần tạo ngoại lệ vận hành, xác minh quyền khách và quyết định xử lý; nếu có thay đổi cam kết, gửi thông báo đính chính có căn cứ.

Quy tắc “không làm lùi trạng thái” không được biến thành việc che giấu mâu thuẫn thực tế.

### 7.3. Gộp thông báo phải giữ nguyên quyền và mốc hành động

Có thể gộp ba kiện cùng chuyển sang “đã bàn giao” trong khoảng tổng hợp đã chốt, nếu người nhận và hành động giống nhau. Nhưng không được:

- Gộp kiện đã giao với kiện mới bàn giao thành “đơn đã giao”.
- Trì hoãn một yêu cầu hành động sắp hết hạn chỉ để chờ bản tổng hợp đẹp hơn.
- Gộp tiền hoàn đang chờ và tiền hoàn thành công thành một câu “đã hoàn toàn bộ”.
- Gộp các người bán hoặc các đơn mà người nhận không có quyền xem chung.

Bản tổng hợp phải nêu phần nào thay đổi, phần nào chưa thay đổi và từng khoản tiền ở trạng thái nào. Cần giữ liên kết từ bản tổng hợp về các sự kiện được bao phủ để không gửi lẻ lại sau đó.

### 7.4. Kết quả gửi chưa rõ không cho phép gửi dồn không giới hạn

Kênh không trả lời kịp có thể đã nhận thông điệp. Đặc tả cần trạng thái “chưa rõ”, cách tra kết quả bằng tham chiếu lần gửi và giới hạn thử lại. Không đồng thời đổi kênh, đổi mã và phát lại liên tục chỉ vì chưa nhận xác nhận.

Mục tiêu không phải hứa không bao giờ có tin lặp ở mọi kênh. Mục tiêu là kiểm soát tác động nghiệp vụ, giảm lặp có thể ngăn được, truy được từng lần thử và không trình bày một sự thật như nhiều lần phát sinh mới.

### 7.5. Không làm mất thông báo khi quyết định đã có hiệu lực

Quyết định hủy có thể đã được ghi nhận nhưng tiến trình tạo thông điệp dừng trước khi hoàn tất. Nếu chỉ trông vào một lần gọi gửi ngay sau thao tác, khách sẽ không được biết dù quyền và tiền đã đổi. Cần có bằng chứng bền vững về thay đổi cần thông báo, kết quả đánh giá và thông điệp đã tạo; có cách đối chiếu để tìm thay đổi còn thiếu đầu ra.

Khi khôi phục xử lý, dùng cùng quyết định và phiên bản để tạo hoặc tìm lại cùng thông điệp, rồi kiểm tra hiệu lực trước gửi. Không đảo quyết định hủy chỉ vì chưa gửi được thư; cũng không tạo lại quyền hoàn để tạo cớ gửi. Tiêu chí cần nghiệm thu là: ngắt xử lý sau khi chốt quyết định, chạy khôi phục, khách vẫn có đầu ra phù hợp mà không có thêm tác động hàng hoặc tiền. Giải pháp kỹ thuật có thể khác nhau, nhưng kết quả nghiệp vụ này phải quan sát và đối chiếu được.

## 8. Ví dụ hoàn chỉnh: hủy một phần, giao một kiện và trả một dòng

### 8.1. Dữ kiện và chính sách của ca N-901

Toàn bộ số tiền dưới đây là đồng Việt Nam; đây là ca giả định để phân tích thông báo, không phải chính sách chung cho mọi cửa hàng.

| Dòng | Hàng và lượng | Tiền trước giảm | Giảm được phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|
| L1 | 2 áo, mỗi áo 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | 1 cốc, giá 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 đơn vị | 800.000 | 80.000 | 720.000 |

Phí giao đã chốt cho cả đơn là 30.000 đồng. Tổng phải trả và khoản thu thành công là **750.000 đồng**. Mỗi áo mang phân bổ thực trả 270.000 đồng. Một mã ưu đãi tạo tổng giảm 80.000 đồng; hủy hoặc trả một phần không tính lại ưu đãi trên phần giữ và không khôi phục mã. Chỉ có một phí giao, không tăng phí vì cửa hàng tách kiện và không hoàn phí trong các nhánh của ca.

Điểm thưởng được quy ước trong ca là một điểm cho mỗi 10.000 đồng tiền hàng thực trả của phần đủ điều kiện. Mỗi áo tương ứng 27 điểm, cốc tương ứng 18 điểm. Lúc đặt chỉ hiển thị điểm dự kiến; điểm được ghi nhận khi phần hàng được xác nhận giao thành công, và thu hồi tương ứng khi quyết định trả có hiệu lực. Các giá trị ở đây chia hết, không phát sinh quy tắc làm tròn khác.

Cửa hàng phân bổ:

- G1: áo L1-U1 và cốc L2-U1, tiền hàng 450.000 đồng.
- G2: áo L1-U2, tiền hàng 270.000 đồng.

Người mua cũng là người quản lý đơn. Nếu có người nhận quà khác, họ chỉ nhận đầu ra giao nhận của G1 theo quyền được xác lập, không nhận khoản tiền hoặc số điểm trong bảng dưới.

### 8.2. Các thay đổi và thông báo tương ứng

| Mốc | Sự thật nghiệp vụ đã xác nhận | Nội dung khách cần biết | Thông tin không được khẳng định |
|---|---|---|---|
| A | Có hồ sơ đơn N-901, thanh toán chưa xác nhận | Đã ghi nhận đơn, cần hoàn tất hoặc kiểm tra thanh toán theo luồng | Không nói đã thu 750.000 |
| B | Đơn được chấp nhận, thu thành công 750.000 | Cam kết hàng/giá/phí; không còn phải trả; điểm dự kiến 72 | Không nói đã có 72 điểm dùng ngay |
| C | Khách gửi yêu cầu hủy áo G2 | Đã nhận yêu cầu, đang kiểm tra khả năng dừng | Không hứa hủy được hoặc đã hoàn tiền |
| D | CA-01 chấp thuận hủy L1-U2 trước bàn giao | Một áo không giao; được duyệt hoàn 270.000; giao dịch hoàn đang chờ; điểm dự kiến còn 45; mã không khôi phục | Không nói hoàn thành công hoặc cả đơn bị hủy |
| E | G1 giao thành công; điểm đủ điều kiện được ghi nhận 45 | Đã giao áo và cốc trong G1, ghi nhận 45 điểm; phần G2 đã hủy | Không nói đã giao ba đơn vị |
| F | RF-C1 hoàn thành công 270.000 | Cửa hàng có kết quả hoàn thành công cho khoản hủy một áo; cách kiểm tra theo kênh thanh toán | Không hứa mọi ngân hàng đã hiện tiền ngay |
| G | Khách yêu cầu trả cốc; mới tiếp nhận hồ sơ | Đã nhận yêu cầu trả cốc, bước kiểm tra/chuẩn bị cần làm | Không nói đã duyệt hoàn 180.000 |
| H | Quyết định trả cốc có hiệu lực theo ca; duyệt hoàn 180.000, thu hồi 18 điểm | Giá trị hoàn 180.000 đang xử lý; điểm còn 27; mã vẫn không được khôi phục | Không gọi khoản đang xử lý là đã về tài khoản |
| I | RF-R1 thành công 180.000 | Khoản hoàn thứ hai có kết quả thành công; tổng hoàn thành công 450.000 | Không cộng lặp RF-C1 khi thông báo nó tới lần nữa |

Mỗi mốc không nhất thiết là một thư riêng. Ví dụ ở B, có thể dùng một thông điệp kết hợp xác nhận đơn và thanh toán nếu hai sự thật cùng có căn cứ trước khi gửi. Ở D, nên trình bày cùng lúc ảnh hưởng lên hàng, tiền và điểm vì cùng một quyết định; không bắt khách ghép ba tin để hiểu mình còn nhận gì.

### 8.3. Mẫu nội dung ở mốc D

```text
N-901: Đã chấp nhận hủy 1 áo thuộc phần giao G2.

Áo và cốc trong G1 vẫn tiếp tục được giao. Khoản hoàn được duyệt
cho áo đã hủy là 270.000 đồng, tính theo phần tiền thực trả sau giảm.
Khoản hoàn này đang xử lý, chưa có kết quả hoàn thành công.

Điểm dự kiến của phần còn lại là 45 điểm, chưa phải số điểm dùng ngay.
Theo chính sách áp dụng cho đơn, hủy một phần không khôi phục mã ưu đãi.
Bạn không cần gửi lại yêu cầu hủy. Mở trang đơn để xem tiến độ.
```

Mẫu này không chứa liên kết giả hay hứa thời gian tiền về không có căn cứ. Khi triển khai, đường dẫn trang đơn phải là đường dẫn thật, có kiểm soát truy cập; thông tin phát trên kênh ngắn được rút gọn nhưng giữ các phân biệt quan trọng.

### 8.4. Đối chiếu cuối ca để kiểm tra thông điệp

```text
Tiền hàng gốc sau giảm                     720.000
Phí giao                                   30.000
Đã thu                                    750.000
Hoàn do hủy một áo                         270.000
Hoàn do trả một cốc                        180.000
Tổng hoàn thành công                      450.000
Thu ròng                                  300.000
Hàng khách giữ: một áo                     270.000
Phí giao không hoàn                        30.000
Điểm cuối cùng                                 27
```

Điểm dự kiến ban đầu 72 không được mô tả là số dư đã có. Sau hủy, phần đủ điều kiện chỉ còn 45; sau khi giao G1, ghi nhận 45; sau quyết định trả cốc, thu hồi 18 còn 27. Mã vẫn đã dùng theo giả định ca, không phát sinh một quyền sử dụng mới.

Nếu một thông điệp cuối ghi “Bạn còn giữ hàng trị giá 300.000 đồng”, nó đang trộn phí giao với tiền hàng. Nếu ghi “Bạn đã được hoàn 480.000 đồng”, nó dùng một phần giá trước giảm hoặc phân bổ sai. Phép đối chiếu tiền là cách kiểm tra câu chữ, không chỉ kiểm tra sổ giao dịch.

### 8.5. Các lựa chọn thiết kế và nhánh ngoại lệ

**Gắn hủy với đúng đơn vị và nhóm giao:** G2 chỉ chứa một áo. Thông báo “đơn đã hủy” sẽ làm khách hiểu sai G1 và có thể từ chối nhận phần đúng.

**Tách quyền hoàn khỏi kết quả hoàn:** tại D nghĩa vụ 270.000 đã xác lập nhưng RF-C1 còn chờ. Giữ hai trạng thái giúp không báo tiền thành công sớm và không tạo một khoản mới khi khách hỏi lại.

**Giải thích điểm theo mốc phát sinh:** giảm 27 điểm dự kiến tại D khác thu hồi 18 điểm đã ghi nhận tại H. Nếu trộn hai loại, khách sẽ tưởng cửa hàng trừ điểm cũ hai lần.

**Dùng phân bổ gốc cho tiền và điểm:** áo hủy 270.000, cốc trả 180.000. Tách giao, hủy và trả không chạy lại giá hiện tại.

Các nhánh cần đặc tả thêm:

- Nếu RF-R1 chưa rõ kết quả, trang đơn và tin gửi chỉ nêu đang kiểm tra/xử lý; giữ hạn mức, tra giao dịch nguồn và không gửi bản “thành công”.
- Nếu thông báo nguồn RF-C1 đến lại sau I, không phát sinh thông điệp “vừa hoàn thêm 270.000”. Có thể hiển thị nó trong lịch sử đúng mốc nhưng không ghi nhận tiền lần hai.
- Nếu một bản “G2 đang chuẩn bị” còn nằm trong hàng đợi khi CA-01 đã có hiệu lực, bỏ bản hết tác dụng với lý do bị quyết định hủy thay thế.
- Nếu có bằng chứng G2 đã thật sự rời kho trái quyết định dừng, mở ngoại lệ vận hành. Không tự gửi “đang giao” như thể hủy chưa từng được chấp nhận; cần quyết định cách giữ cam kết với khách và thông báo đúng kết quả xác minh.

### 8.6. Bảng quyết định bàn giao cho ca N-901

Bảng dưới chốt các đầu ra quan trọng để nhóm thực hiện không tự suy người nhận hoặc ý nghĩa của “thành công”. Mỗi thông điệp cho người mua có khóa nghiệp vụ theo **nguồn/phiên bản + mục đích + người nhận**; lần thử kênh được nhận diện riêng.

| Nguồn và phạm vi | Đầu ra cho người mua | Điều kiện gửi và hành động | Bằng chứng hoặc điều kiện chặn |
|---|---|---|---|
| Yêu cầu hủy L1-U2 ở C | Xác nhận đã nhận yêu cầu, đang kiểm tra dừng G2 | Phản hồi tiếp nhận; không cần gửi lại cùng yêu cầu | Nếu đã có CA-01 trước lúc gửi, dùng kết quả mới phù hợp thay bản chờ cũ |
| CA-01/v1, L1-U2 và G2 ở D | Bản mẫu mục 8.3: hủy một áo, hoàn 270.000 còn chờ, dự kiến 45 điểm, mã không khôi phục | CA-01 có hiệu lực, quyền hoàn đã chốt; mở trang đơn nếu muốn kiểm tra | Lưu phân bổ 270.000 và người nhận có quyền; không phát bản “đã hoàn” |
| Xác nhận giao G1 ở E | Đã giao áo và cốc G1, ghi nhận 45 điểm; G2 vẫn hủy | Bằng chứng giao của G1 đã được xác nhận | Không suy toàn bộ ba đơn vị đã giao; người nhận quà chỉ nhận phần giao, không thấy tiền hoặc điểm |
| RF-C1 thành công ở F | Kết quả hoàn 270.000 do hủy một áo, có tham chiếu tra cứu được phép | Đã xác minh kết quả giao dịch; không yêu cầu khách làm lại thao tác hủy để nhận tiền | Nguồn RF-C1 tới lại không tạo thêm tin kết quả mới; không hứa ngân hàng hiển thị ngay |
| Quyết định trả cốc ở H | Được duyệt hoàn 180.000 đang xử lý, thu hồi 18 điểm đã ghi nhận, còn 27 | Quyết định trả có hiệu lực và chính sách ca đã áp dụng | Giữ quyền hoàn và giao dịch riêng; không nhầm với giảm điểm dự kiến ở D |
| RF-R1 thành công ở I | Khoản hoàn thứ hai 180.000 thành công; tổng hoàn thành công 450.000 | Đối chiếu RF-C1 và RF-R1, mỗi giao dịch chỉ tính một lần | Thu ròng 300.000 gồm áo giữ 270.000 và phí 30.000; không gọi cả 300.000 là giá trị hàng |

Ba tiêu chí kiểm chứng cho chính bản bàn giao này:

- **Cho trước** CA-01 có hiệu lực nhưng RF-C1 còn chờ, **khi** gửi bản D và thử lại vì lỗi kênh, **thì** các lần thử vẫn cùng thông điệp, tiền được duyệt vẫn 270.000 và không có câu hoàn thành công.
- **Cho trước** người nhận quà chỉ được xem G1, **khi** phát đầu ra giao G1, **thì** nội dung không chứa tổng đơn 750.000, hoàn 270.000 hoặc 180.000, nguồn thanh toán hay điểm của người mua.
- **Cho trước** I đã được ghi nhận và RF-C1 tới lại, **khi** đối chiếu nội dung cuối, **thì** chỉ có hai khoản hoàn 270.000 và 180.000, tổng 450.000; lịch sử gửi giải thích được mọi lần thử mà không tạo một quyền hoàn mới.

## 9. Cạnh tranh sản phẩm cuối và yêu cầu đặt hàng gửi lại

Thông báo dễ tạo lời hứa sai nhất ở thời điểm khách cho rằng đã mua được hàng nhưng quyền giữ chưa được xác lập.

Giả sử chỉ còn một cốc, hai khách K1 và K2 cùng đặt. Chính sách ca là chỉ đơn có quyền giữ hợp lệ mới được chấp nhận bán cốc. K1 thắng giữ; K2 không có giữ. Một kết quả thanh toán thành công cho K2 đến muộn vẫn là tiền cần xử lý, không phải bằng chứng cốc đã xuất hiện thêm.

| Tình huống | Thông báo phù hợp | Cần chặn |
|---|---|---|
| K1 có quyết định chấp nhận và giữ một cốc | Xác nhận phần cam kết của K1 | Không đợi tin của K2 để làm chậm xác nhận hợp lệ |
| K2 chưa có kết quả giữ, đang xử lý | Tiếp nhận yêu cầu, chưa xác nhận hàng | Không hứa chắc “đặt thành công, sẽ giao” |
| K2 không giữ được, chưa thu tiền | Không thể chấp nhận phần cốc; lựa chọn tiếp theo theo chính sách | Không tự ghi nhận khoản hoàn không có tiền thu |
| K2 không giữ được nhưng thu muộn thành công | Xác nhận ngoại lệ thu tiền và kế hoạch xử lý đã có căn cứ; khoản hoàn ở đúng giai đoạn | Không gửi xác nhận giao cốc hoặc buộc khách đặt lại để được hoàn |
| K1 gửi lại cùng yêu cầu và nội dung | Trả lại cùng kết quả đơn; không có sự kiện mua mới | Không tạo thêm mã đơn, giữ tồn, khoản thu hoặc thư xác nhận nghiệp vụ mới |
| Cùng mã yêu cầu nhưng nội dung khác | Thông báo xung đột có hướng dẫn xử lý | Không âm thầm coi là đơn mới hoặc thay nội dung đơn đã chốt |

Không cố che ngoại lệ tài chính bằng một câu “thanh toán thất bại” nếu thực tế đã thu. Khách cần biết tiền của mình ở đâu, còn cửa hàng phải xử lý quyền hoàn và đối chiếu, độc lập với số lần gửi thông báo.

## 10. Tính sẵn sàng, ưu tiên và xử lý lỗi gửi

### 10.1. Đặt độ ưu tiên theo tác hại của việc không biết

Một gợi ý phân loại để cửa hàng chốt chính sách:

- **Cần hành động có cửa sổ hữu hạn:** khách cần bổ sung thông tin hợp lệ, xác nhận một thay đổi cam kết hoặc thanh toán trước khi quyền giữ hết hiệu lực. Kiểm tra cửa sổ còn mở trước khi gửi.
- **Thay đổi tiền hoặc quyền có hiệu lực:** chấp thuận hủy, thay đổi nghĩa vụ, duyệt hoàn, kết quả hoàn, điều chỉnh điểm có ảnh hưởng số dư. Không gộp mất số tiền và trạng thái.
- **Mốc thực hiện quan trọng:** bàn giao, giao thành công, giao không thành công có hành động tiếp theo. Phải chỉ rõ nhóm và lượng.
- **Cập nhật ít tác động:** thay đổi nội bộ không cần khách làm gì. Có thể chỉ lưu trang đơn hoặc không tạo thông điệp theo chính sách.

Độ ưu tiên không thay thế quyền gửi. Một nội dung khẩn vẫn phải đến đúng người, đúng phạm vi và qua kênh được phép.

### 10.2. Thời hạn hữu ích và giờ liên hệ là hai ràng buộc khác nhau

Một thông báo có thể đúng nhưng không còn hữu ích: khách nhận “hãy thanh toán để giữ hàng” sau khi giữ đã hết hạn. Cũng có thể còn hữu ích nhưng kênh chỉ cho gửi theo khung đã cấu hình.

Đặc tả phải nói rõ khi hai ràng buộc xung đột thì làm gì: chỉ cập nhật trang đơn, chọn kênh phù hợp khác đã được phép, hoặc chuyển người phụ trách xử lý. Không tự bỏ qua cấu hình liên hệ và không gửi một lời mời hành động đã đóng.

### 10.3. Lỗi gửi cần người xử lý khi ảnh hưởng nghĩa vụ

| Lỗi hoặc tình trạng | Cách xử lý nghiệp vụ cần quy định |
|---|---|
| Kênh từ chối địa chỉ hoặc số không hợp lệ | Dừng thử lại vô nghĩa; tạo công việc cập nhật liên hệ với xác minh thích hợp |
| Tạm thời không bàn giao được | Thử lại có giới hạn trong thời hạn hữu ích; giữ cùng thông điệp |
| Đã bàn giao kênh, chưa rõ phát được | Tra bằng tham chiếu; không tuyên bố khách đã nhận |
| Thông điệp có hành động gần hết hạn nhưng chưa phát được | Nâng cảnh báo theo ngưỡng; không mặc định khách đã bỏ qua |
| Phát hiện gửi sai người hoặc sai phạm vi | Hạn chế tiếp diễn, ghi nhận sự cố và xử lý theo quy trình; không chỉ đánh dấu gửi lỗi |
| Phát hiện thông điệp sai quyền lợi | Xác minh dữ kiện, chốt bản đính chính và xác định người cần nhận đính chính |

Không lấy tỷ lệ gửi thành công làm thước đo duy nhất. Một hệ thống gửi được 100% tin sai vẫn thất bại đối với đơn hàng.

## 11. Dữ liệu và bằng chứng cần để giải thích một lần thông báo

Một hồ sơ thông điệp nên truy được các nhóm dữ liệu sau. Đây là danh mục nghiệp vụ, không bắt buộc một thiết kế cơ sở dữ liệu cụ thể.

| Nhóm | Dữ liệu cần truy được | Lý do |
|---|---|---|
| Nguồn sự thật | Quyết định/sự kiện nguồn, đối tượng, phiên bản, thời điểm có hiệu lực | Chứng minh vì sao thông báo tồn tại |
| Phạm vi | Mã đơn, dòng, lượng, nhóm giao, hồ sơ trả, khoản thu/hoàn liên quan | Không nhầm một phần thành toàn đơn |
| Quyền lợi | Số tiền và tiền tệ, phân bổ, loại điểm, quyền mã trước/sau, chính sách áp dụng | Giải thích số tiền và quyền thay đổi |
| Người nhận | Chủ thể và vai trò, phạm vi được xem, kênh đã chọn tại lúc gửi | Biết ai đã được thông tin và vì sao |
| Nội dung | Phiên bản mẫu, ngôn ngữ, dữ liệu đã dùng, nội dung thực tế theo chính sách lưu | Không dựng lại lịch sử bằng mẫu hoặc giá hôm nay |
| Chống lặp và thay thế | Khóa thông điệp nghiệp vụ, bản đã bao phủ, bản thay thế/bị hủy và lý do | Không gửi lại cùng thay đổi như một sự kiện mới |
| Lần thử gửi | Mã lần thử, tham chiếu kênh, mốc bàn giao, kết quả và loại lỗi | Phân biệt chưa thử, lỗi và chưa rõ |
| Ngoại lệ | Người phụ trách, hạn xử lý nội bộ, quyết định đính chính | Không để lỗi gửi hoặc mâu thuẫn tồn tại vô chủ |

Thông tin liên hệ có thể thay đổi. Không ghi đè lịch sử người nhận bằng số điện thoại hiện tại rồi kết luận lần trước đã gửi tới đó. Ngược lại, cũng không mặc định dùng địa chỉ lịch sử đã không còn được phép chỉ vì nó nằm trong bản chụp. Cần tách bằng chứng đã gửi khỏi quyết định kênh cho lần gửi mới.

Dữ liệu lưu để hỗ trợ phải được giới hạn theo mục đích, quyền truy cập và thời hạn áp dụng. Nhật ký không cần chứa số thẻ đầy đủ, mã xác thực, mật khẩu hoặc nội dung nhạy cảm không phục vụ giải thích giao dịch.

### 11.1. Một bản quyết định thông báo mẫu

```json
{
  "notification_business_id": "N-901-CA01-v1-BUYER",
  "purpose": "PARTIAL_CANCELLATION_CONFIRMED",
  "source_decision": "CA-01",
  "source_version": 1,
  "order": "N-901",
  "scope": {
    "line": "L1",
    "unit": "L1-U2",
    "quantity": 1,
    "fulfillment_group": "G2"
  },
  "recipient_role": "ORDER_BUYER",
  "facts": {
    "cancelled_quantity": 1,
    "refund_entitlement_vnd": 270000,
    "refund_result": "PENDING",
    "expected_points_remaining": 45,
    "coupon_restored": false
  },
  "required_action": "NONE",
  "delivery_state": "QUEUED"
}
```

Bản này minh họa dữ kiện được chốt để giải thích nội dung, không chứng minh đã gửi hoặc khách đã nhận. Các tham chiếu thật về chủ thể, kênh và lần thử được quản lý theo quyền thích hợp; không nhét thông tin cá nhân giả vào ví dụ để làm nó có vẻ “đủ dữ liệu”.

## 12. Tiêu chí nghiệm thu nên viết theo kết quả người nhận hiểu được

Một bộ kiểm thử cần đối chiếu dữ liệu, nội dung và tác động. Có thể bắt đầu từ các ca sau:

1. **Yêu cầu chưa quyết định:** cho trước yêu cầu hủy mới được ghi nhận, khi tạo phản hồi, thì nội dung chỉ xác nhận tiếp nhận; không báo hủy hoặc hoàn thành công.
2. **Hủy một phần:** cho trước CA-01 hủy đúng một áo G2, khi gửi, thì thông điệp nêu đúng lượng, phần G1 tiếp tục và 270.000 đồng được duyệt hoàn; không gọi toàn đơn là hủy.
3. **Phân bổ ưu đãi:** cho trước áo 300.000 được giảm 30.000, khi thông báo hoàn, thì giá trị dùng là 270.000 theo ca, không phải giá hiện tại hoặc 300.000.
4. **Điểm dự kiến và số dư:** cho trước điểm chưa ghi nhận, khi hủy áo, thì thông báo giảm phần dự kiến xuống 45, không nói đã trừ 27 khỏi số dư.
5. **Nhận lại sự kiện:** cho trước RF-C1 đã được áp dụng, khi có thông báo nguồn khác cho cùng giao dịch, thì tiền và thông điệp kết quả không phát sinh mới.
6. **Kết quả chưa rõ:** cho trước lệnh hoàn đã gửi nhưng chưa xác minh được kết quả, khi kênh gửi tin hoạt động bình thường, thì vẫn không được báo hoàn thành công.
7. **Sự kiện cũ:** cho trước G2 đã hủy có hiệu lực, khi một bản “chuẩn bị G2” cũ tới lượt, thì bản đó không phát đi như trạng thái hiện tại; giữ lý do bỏ.
8. **Đính chính có căn cứ:** cho trước bằng chứng vận chuyển mâu thuẫn với quyết định hủy, khi xác minh, thì tạo ngoại lệ và quyết định xử lý; không coi đó chỉ là một sự kiện cũ để bỏ.
9. **Người nhận quà:** cho trước người nhận chỉ có quyền với giao G1, khi gửi thông báo giao nhận, thì không kèm giá, khoản hoàn, nguồn tiền hoặc số điểm của người mua.
10. **Lời mời hết hiệu lực:** cho trước tiền đã được xác nhận hoặc quyền giữ đã hết, khi bản nhắc thanh toán chuẩn bị gửi, thì không còn lời mời thanh toán để giữ phần hàng ấy.
11. **Thử lại kênh:** cho trước bàn giao kênh thất bại tạm thời, khi thử lại, thì vẫn cùng thông điệp nghiệp vụ, có lần thử riêng và không tạo thêm đơn/thu/hoàn.
12. **Gộp kiện:** cho trước một kiện đã giao và một kiện chỉ bàn giao hãng, khi tạo bản tổng hợp, thì nêu từng phạm vi; không báo cả đơn đã giao.
13. **Khôi phục mã:** cho trước chính sách ca không khôi phục khi hủy một phần, khi thông báo CA-01, thì không hứa mã sẵn sàng dùng lại.
14. **Lỗi gửi:** cho trước kênh báo lỗi vĩnh viễn, khi hết khả năng thử lại, thì có kết quả và người phụ trách theo chính sách; không đánh dấu khách đã được báo.
15. **Tranh chấp hàng cuối:** cho trước K2 không có quyền giữ nhưng đã thu muộn, khi tạo thông báo, thì nêu đúng ngoại lệ tiền và hướng xử lý đã xác lập, không xác nhận giao cốc.

Các ca trên cần đầu ra quan sát được: nội dung thực tế, các trường bị loại, trạng thái bản gửi, bản nguồn và lý do gộp/bỏ. Kiểm tra “hàm gửi trả thành công” chưa đủ chứng minh thông báo đúng nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong thương mại điện tử | Cách sửa |
|---|---|---|
| Mỗi lần trường `status` đổi là gửi | Nhiều tin ít ý nghĩa nhưng bỏ sót đổi điểm hoặc tiền trong cùng nhãn | Xác định thay đổi cam kết, quyền, tiền và hành động theo đối tượng |
| Tiếp nhận yêu cầu đã báo thành công | Khách tưởng hủy được dù hàng đã bàn giao | Tách tiếp nhận, chấp thuận và kết quả thực hiện |
| Một kiện giao xong báo cả đơn giao xong | Khách hiểu mất phần còn lại hoặc khiếu nại sai | Giữ nhóm, dòng, lượng và trạng thái phần chưa hoàn tất |
| Hoàn theo giá niêm yết trong câu chữ | Cam kết sai tiền dù sổ hoàn tính đúng | Lấy cùng bản phân bổ và quyết định với nghiệp vụ hoàn |
| Mọi giảm điểm đều gọi “trừ số dư” | Khách tưởng mất điểm đã có khi thực tế chỉ giảm dự kiến | Ghi rõ loại điểm và mốc ghi nhận/thu hồi |
| Gửi theo mọi mã thông báo nguồn mới | Khách tưởng được hoàn nhiều lần | Chống trùng theo giao dịch/quyết định và mục đích người nhận |
| Gửi lại bản nhắc thanh toán đã hết tác dụng | Khách trả vào đơn không còn giữ hàng | Kiểm tra hiệu lực hành động trước gửi và xử lý tiền đến muộn riêng |
| Đổi kênh dự phòng sang người nhận hàng | Lộ giá quà hoặc dữ liệu tiền của người mua | Chốt người nhận, danh sách trường và quyền từng kênh |
| Chỉ lưu mẫu hiện tại rồi dựng lại thư cũ | Không giải thích được câu khách đã nhận lúc quyết định khác | Giữ phiên bản mẫu và dữ kiện dùng theo chính sách lưu |
| Lỗi gửi làm chạy lại nghiệp vụ nguồn | Có nguy cơ tạo thêm hoàn hoặc thao tác kho | Thử lại lớp gửi độc lập, cùng tham chiếu nghiệp vụ |
| Âm thầm sửa tin sai trong trang đơn | Người đã đọc tin cũ tiếp tục hành động sai | Có quyết định đính chính và xác định người cần biết |
| Đo thành công bằng số tin phát đi | Gửi nhiều, tốn phí nhưng không giảm hiểu nhầm | Đo đúng nghĩa, đúng phạm vi, kịp hành động và xử lý ngoại lệ |

## Bài thực hành

### Bài 1 — Chọn đúng mốc và đúng số tiền

Một đơn có 2 sản phẩm, mỗi sản phẩm 250.000 đồng; giảm cấp đơn 50.000 được chia đều, phí giao 20.000 không hoàn. Đã thu đủ 470.000 đồng. Khách yêu cầu hủy một sản phẩm khi kho chưa chốt quyết định. Sau đó cửa hàng chấp thuận hủy, khoản hoàn chưa có kết quả. Chính sách giữ nguyên phân bổ và không khôi phục mã khi hủy một phần.

Hãy viết hai thông điệp ngắn: lúc tiếp nhận yêu cầu và lúc chấp thuận. Chỉ ra số tiền được duyệt hoàn, số còn lại sau khi khoản hoàn thành công và câu khẳng định phải tránh.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

Mỗi sản phẩm thực trả 225.000 đồng. Lúc tiếp nhận chỉ nói đã nhận yêu cầu hủy một sản phẩm, đang kiểm tra; không xác nhận khoản hoàn thành công. Lúc chấp thuận, nêu một sản phẩm đã hủy, phần còn lại tiếp tục, được duyệt hoàn 225.000 đồng nhưng khoản hoàn còn đang xử lý; mã không được khôi phục theo ca.

Sau khi hoàn thành công, thu ròng 470.000 − 225.000 = 245.000 đồng, gồm sản phẩm giữ 225.000 và phí 20.000. Không nói hoàn 250.000 theo giá trước giảm, không nói “đơn đã hủy”, không khẳng định tiền đã về khi mới có quyết định.

</details>

### Bài 2 — Hai sự kiện đến muộn và một lần gửi lỗi

Hồ sơ O-B có kiện F1 đã bị hủy bằng quyết định C7. Khoản hoàn R7 thành công và đã tạo thông điệp M7 cho người mua, nhưng lần bàn giao đầu cho kênh lỗi tạm thời. Sau đó hệ thống nhận hai dữ liệu: thông báo mới của cùng R7 và sự kiện “F1 đang đóng gói” có phiên bản cũ hơn C7.

Hãy xác định những gì được thử lại, những gì không được tạo mới, bằng chứng cần lưu và trường hợp nào phải chuyển thành ngoại lệ thay vì bỏ sự kiện cũ.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Có thể thử lại M7 theo chính sách giới hạn và thời hạn hữu ích, giữ cùng thông điệp nghiệp vụ nhưng tạo lần thử gửi mới. Thông báo nguồn mới của R7 không tạo thêm khoản hoàn hoặc một thông điệp kết quả mới. Bản “đang đóng gói” cũ không được phát như trạng thái hiện tại vì C7 đã có hiệu lực.

Cần giữ quan hệ M7–R7, quyết định C7, phiên bản nguồn, tham chiếu mỗi lần gửi và lý do bỏ bản cũ. Nếu có bằng chứng xác minh rằng F1 thực tế đã rời kho sau quyết định dừng, phải mở ngoại lệ để giải quyết mâu thuẫn, không chỉ xếp nó vào nhóm dữ liệu cũ và bỏ qua.

</details>

### Bài 3 — Điểm, người nhận quà và nội dung theo kênh

O-C có một món quà thực trả 360.000 đồng và một món người mua tự nhận thực trả 240.000 đồng, phí giao tổng 30.000 đồng. Đã thu đủ 630.000 đồng. Quy ước ca là một điểm cho mỗi 10.000 đồng tiền hàng, chỉ ghi nhận sau giao. Quà đã giao và ghi nhận 36 điểm. Món 240.000 bị hủy trước giao; hoàn tiền được duyệt nhưng còn chờ. Người nhận quà chỉ được biết tiến độ giao của phần quà; người mua quản lý toàn đơn.

Lập danh sách dữ kiện thông báo cho mỗi người. Tính điểm dự kiến bị loại, điểm đã ghi nhận còn lại, giá trị hoàn chờ và thu ròng nếu khoản hoàn thành công. Không có thu hồi ưu đãi hoặc hoàn phí trong ca.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Ban đầu tiền hàng 600.000, phí 30.000, tổng thu 630.000. Món bị hủy có 24 điểm dự kiến chưa ghi nhận; loại phần dự kiến đó không phải trừ 24 khỏi 36 điểm đã có. Điểm đã ghi nhận vẫn 36. Quyền hoàn 240.000 đang chờ; nếu hoàn thành công, thu ròng là 390.000 gồm quà 360.000 và phí 30.000.

Người mua nhận phạm vi món bị hủy, khoản hoàn ở đúng giai đoạn, loại điểm bị thay đổi, phần quà đã giao và cách xem đơn. Người nhận quà chỉ nhận nội dung giao của phần quà được phép; không kèm giá 360.000, tổng đơn, hoàn 240.000, nguồn thanh toán hoặc điểm của người mua. Nếu không có thay đổi giao liên quan họ, không cần tạo thêm tin cho họ chỉ vì món khác bị hủy.

</details>

### Bài 4 — Thiết kế bộ quy tắc cho hàng cuối và thu muộn

Chỉ còn một đơn vị X giá thực trả 420.000 đồng, miễn phí giao; không có điểm hoặc quyền mã trong ca. Khách A được chấp nhận và giữ X. Khách B không có giữ nhưng khoản thu 420.000 của B được xác nhận muộn. Quyết định của cửa hàng là không hủy quyền hợp lệ của A; B được duyệt hoàn đủ 420.000, đang chờ kết quả giao dịch. B gửi lại cùng yêu cầu mua, rồi một xác nhận thu trùng tới hệ thống.

Hãy bàn giao:

1. Nội dung đủ dùng cho A và B, không biến ngoại lệ của B thành lời hứa có hàng.
2. Khóa hoặc quan hệ nghiệp vụ dùng để không gửi lại như đơn/thu/hoàn mới.
3. Hai nhánh cập nhật cho B khi khoản hoàn thành công hoặc khi chưa rõ kết quả.
4. Bốn tiêu chí nghiệm thu cho dữ liệu, nội dung, quyền và lỗi kênh.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

A nhận xác nhận cam kết và phần X đã có giữ hợp lệ, không nhận dữ liệu của B. B nhận thông tin không thể chấp nhận phần hàng, đã xác nhận thu 420.000 và được duyệt hoàn 420.000 đang xử lý; không cần đặt lại để được xử lý tiền. Không gọi khoản thu là thất bại vì tiền thật đã được xác nhận.

Dùng cùng yêu cầu mua cho kết quả đơn cũ; cùng giao dịch thu cho tác động tiền; cùng quyết định hoàn và phiên bản cho quyền hoàn; cùng mục đích, người nhận và phiên bản cho thông điệp. Thử lại kênh tạo lần thử gửi, không tạo nghiệp vụ mới.

Nếu hoàn thành công, B nhận kết quả khoản hoàn 420.000 với tham chiếu phù hợp, không hứa thời điểm hiển thị tiền vượt bằng chứng. Nếu chưa rõ, giữ trạng thái đang xác minh/xử lý và quy trình tra kết quả, không tạo hoàn mới bằng mã khác để “chắc ăn”.

Bốn tiêu chí mẫu:

- Cho trước yêu cầu B gửi lại cùng nội dung, khi xử lý, thì không có thêm đơn, giữ hàng, khoản thu hoặc thông điệp xác nhận mua mới.
- Cho trước A đã có quyền giữ hợp lệ, khi xác nhận tiền B đến muộn, thì tổng giữ X vẫn một và không gửi xác nhận giao X cho B.
- Cho trước hoàn của B chưa rõ kết quả, khi tạo tin, thì không có câu hoàn thành công và không chia sẻ thông tin A.
- Cho trước kênh gửi B lỗi tạm thời, khi thử lại, thì cùng thông điệp và quyền hoàn, có lần thử riêng cùng giới hạn xử lý.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn tổng đơn không đổi vẫn có thể cần một thông báo mới?
2. Kênh báo đã phát được có chứng minh tiền hoàn đã thành công hoặc khách đã đọc không? Vì sao?
3. Một thông điệp hợp lệ lúc tạo có thể phải chặn trước gửi trong những trường hợp nào?
4. Vì sao khóa chống trùng chỉ theo mã thông báo nguồn vẫn có thể khiến khách nhận hai tin “vừa được hoàn” cho một khoản tiền?
5. Giảm điểm dự kiến do hủy trước giao khác thu hồi điểm đã ghi nhận sau trả hàng ở điểm nào?
6. Khi một bản “đang đóng gói” đến sau quyết định hủy, bằng chứng nào khiến phải mở ngoại lệ thay vì chỉ bỏ bản cũ?
7. Vì sao số điện thoại nhận hàng không tự động trở thành kênh dự phòng cho thông báo hoàn tiền của người mua?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–7</summary>

1. Nhãn là tổng hợp nên có thể giữ nguyên trong khi một dòng bị hủy, số được hoàn đổi hoặc cam kết giao đổi. Cần xét quyền, tiền, phạm vi và hành động của người nhận chứ không chỉ xét chuỗi trạng thái đầu đơn.
2. Không. Tín hiệu phát mô tả lần gửi trên kênh, kết quả hoàn phải có bằng chứng giao dịch; tín hiệu phát cũng không mặc nhiên chứng minh người thật đã đọc hoặc hiểu nội dung. Hai vòng đời phải được lưu và giải thích riêng.
3. Quyết định bị thay thế, hành động đã hết hiệu lực, đã có bản mới bao phủ hoặc quyền người nhận/kênh không còn phù hợp đều có thể chặn. Cần giữ lý do và chọn đầu ra thay thế thích hợp, không âm thầm biến bản lịch sử thành một bản khác.
4. Nguồn có thể tạo nhiều thông báo khác mã cho cùng giao dịch. Nhận diện thông điệp theo tác động nghiệp vụ, mục đích, phiên bản và người nhận mới giúp tìm lại cùng kết quả; mỗi lần thử kênh vẫn có định danh riêng để tra cứu.
5. Điểm dự kiến chưa vào số dư; loại phần này không phải trừ điểm đang dùng. Thu hồi điểm đã ghi nhận phải dựa vào quyết định và chính sách tương ứng. Trong N-901, hủy bỏ 27 dự kiến khác thu hồi 18 đã ghi nhận sau khi trả cốc.
6. Bằng chứng đã xác minh rằng kiện thực tế rời kho trái quyết định dừng, hoặc một đính chính có thẩm quyền làm thay đổi căn cứ, cần xử lý mâu thuẫn. Chỉ thời điểm nhận muộn chưa đủ kết luận nên bỏ hay áp dụng; phải xét đúng đối tượng và quyết định hiệu lực.
7. Người nhận hàng có thể là người nhận quà, chỉ có quyền với một kiện. Chuyển thông báo hoàn sang đó có thể lộ giá, tiền và quyền lợi của người mua. Kênh dự phòng phải thuộc chủ thể được phép và có danh sách trường đúng mục đích.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại thông báo nêu rõ thay đổi có ý nghĩa, nguồn, phiên bản và phạm vi dòng hoặc phần số lượng.
- [ ] Nội dung phân biệt tiếp nhận yêu cầu, quyết định có hiệu lực và kết quả thực hiện; không dùng một câu thành công cho cả ba.
- [ ] Các số tiền hoàn dùng phân bổ của đơn đã chốt; tiền được duyệt, đang chờ và thành công không bị cộng hoặc gọi lẫn.
- [ ] Điểm dự kiến, điểm đã ghi nhận, thu hồi điểm và quyền khôi phục mã có căn cứ chính sách riêng.
- [ ] Có danh sách trường được phép cho người mua, người nhận kiện và vận hành trên từng đầu ra; không chỉ ẩn bằng giao diện.
- [ ] Kênh và chủ thể dự phòng được kiểm tra quyền; lỗi gửi không cho phép chuyển dữ liệu tiền sang người nhận hàng bất kỳ.
- [ ] Thử cùng giao dịch nguồn tới lại hoặc cùng yêu cầu mua gửi lại: không có thêm đơn, giữ tồn, thu, hoàn hoặc thông điệp nghiệp vụ mới.
- [ ] Trước gửi kiểm tra lại quyết định, hành động, bản thay thế và quyền người nhận; lời mời thanh toán hết hiệu lực bị chặn có lý do.
- [ ] Gộp nhiều kiện hoặc nhiều khoản hoàn vẫn giữ đúng phạm vi và trạng thái từng phần; không đổi thành một nhãn toàn đơn sai.
- [ ] Mỗi lần thử kênh lưu tham chiếu và kết quả; chưa rõ không thành đã phát, đã phát không tự thành đã đọc.
- [ ] Có ca ngắt xử lý sau chốt quyết định rồi khôi phục: thông báo không mất và tác động hàng, tiền không chạy lại.
- [ ] Bản đính chính và ngoại lệ mâu thuẫn có người chịu trách nhiệm; lịch sử cho biết bản nào thay bản nào và ai cần nhận.

## 13. Bản bàn giao cần giữ ở cuối phân tích

Đối với mỗi thay đổi đáng thông báo, bàn giao tối thiểu một dòng quyết định có đủ **nguồn sự thật, phạm vi, người nhận, điều kiện gửi, dữ kiện bắt buộc, hành động, chống lặp và xử lý lỗi**. Với thay đổi tiền hoặc quyền, kèm phép đối chiếu giúp kiểm tra câu chữ không hứa nhiều hơn dữ liệu.

Bộ quy tắc của ca N-901 phải chứng minh đồng thời:

- Chỉ một áo G2 bị hủy; G1 vẫn giao áo và cốc.
- Quyền hoàn 270.000 và 180.000 có kết quả riêng; tổng hoàn thành công cuối cùng là 450.000.
- Thu ròng 300.000 gồm áo giữ 270.000 và phí không hoàn 30.000.
- Điểm dự kiến, điểm đã ghi nhận và điểm thu hồi không bị gọi lẫn; điểm cuối 27.
- Không khôi phục mã ngoài chính sách, không dùng giá hiện tại thay bản chốt.
- Một lần gửi lỗi không làm nghiệp vụ tiền hoặc hàng chạy lại.
- Người nhận chỉ thấy phần mình được phép, và bản đã hết tác dụng không tiếp tục mời hành động sai.

Thông báo đúng không chỉ là gửi một câu đúng ngữ pháp. Nó phải truyền đúng sự thay đổi có hiệu lực, cho đúng người, ở đúng thời điểm còn có ích, và giúp họ hiểu rõ việc nào đã xong, việc nào còn chờ, việc nào họ cần làm tiếp.

## Tài liệu tham khảo

1. [Shopify Help Center — Setting up customer notifications](https://help.shopify.com/en/manual/fulfillment/setup/notifications/customer-notifications): Tra các nhóm thông báo đơn, giao hàng, hủy và hoàn để lập danh mục sự kiện; đối chiếu khả năng của nền tảng, không coi cấu hình Shopify là chính sách bắt buộc cho mọi cửa hàng.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn từng phần, giới hạn theo khoản thu, kết quả hoàn và thông báo cho khách để phân biệt quyền hoàn với tiền đã hoàn thực tế. Chính sách tiền, điểm và mã của N-901 vẫn là giả định của ca.
3. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra thông báo trùng, thứ tự sự kiện và xác minh nguồn để đặc tả cách nhận diện tác động trước khi tạo tin cho khách; không suy một lần nhận nguồn thành một lần phát sinh tiền mới.
