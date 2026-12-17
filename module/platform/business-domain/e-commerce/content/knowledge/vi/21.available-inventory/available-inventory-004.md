# Xác định thời điểm dữ liệu tồn trở thành căn cứ cam kết với khách

> **Trọng tâm bài học:** Xác định khi nào một bản tồn chỉ để tham khảo, khi nào có quyền giữ tạm và khi nào cửa hàng đã nhận cam kết bán trên đúng phần hàng. **Nguyên tắc cốt lõi:** Lời hứa phải dựa trên quyết định có thẩm quyền và bằng chứng còn hiệu lực, không dựa riêng vào độ mới của màn hình hay kết quả thu tiền.

## Mục tiêu học tập

- Phân biệt ảnh chụp tồn, quyền giữ tạm và cam kết bán bằng kết quả mà từng loại bằng chứng cho phép công bố.
- Xác định phạm vi mã hàng, kho, chất lượng, quyền phân bổ và thời điểm hiệu lực cần kiểm chứng tại cửa chấp nhận.
- Thiết kế quy tắc chuyển quyền từ giữ tạm sang đơn mà không giải phóng hoặc trừ lượng hai lần.
- Đối chiếu hàng, ưu đãi và tiền qua cạnh tranh sản phẩm cuối, mất phản hồi, hết hạn và trả một phần.
- Viết tiêu chí nghiệm thu cùng thông báo khách hàng cho kết quả đã chốt, bị từ chối và còn chưa xác định.

## 1. Câu hỏi không chỉ là “còn bao nhiêu hàng?”

Hai khách cùng nhìn thấy “Còn 1 sản phẩm”. Cả hai màn hình có thể đều hiển thị đúng dữ liệu tại lúc lấy số tồn, nhưng cửa hàng không thể vì thế mà hứa giao cùng một sản phẩm cho cả hai. Câu hỏi phân tích cần chốt là: **Từ thời điểm nào, với phạm vi và điều kiện nào, một lượng hàng được bảo vệ cho một khách cụ thể và được phép dùng để đưa ra lời hứa?**

Một con số tồn có ít nhất ba ý nghĩa khác nhau:

- **Thông tin để cân nhắc mua:** giúp khách chọn sản phẩm, kho hoặc cách nhận; có thể đã thay đổi khi khách xác nhận.
- **Căn cứ cho quyết định đang thực hiện:** nguồn được kiểm tra tại cửa nhận yêu cầu, nhưng bản thân kết quả đọc chưa nhất thiết dành hàng.
- **Bằng chứng cho cam kết đã chốt:** lượng hàng đã được ràng buộc với một ý định mua hoặc đơn theo chính sách, có phạm vi và vòng đời rõ ràng.

Bài này tập trung vào ranh giới giữa ba ý nghĩa đó. Đích bàn giao không phải một trường `stock_updated_at`, mà là một bộ quy tắc cho biết ai được hứa điều gì, dựa trên bằng chứng nào, lúc nào phải kiểm tra lại và xử lý ra sao nếu bằng chứng không còn hiệu lực.

**Quy ước học tập:** các mã, số tiền, giờ và chính sách trong bài là dữ kiện giả định để luyện phân tích. Chúng không phải thời hạn mặc định của mọi cửa hàng hay bảo đảm của một nền tảng cụ thể. Những nội dung như thiết kế cơ sở dữ liệu hoặc cơ chế đồng bộ kỹ thuật chỉ được nhắc tới ở mức yêu cầu nghiệp vụ cần bảo vệ.

## 2. Tách các mốc của hành trình mua trước khi chọn mốc cam kết

### 2.1. Một hành trình có nhiều kết quả trung gian

| Mốc | Điều đã biết hoặc đã làm | Điều chưa được tự suy ra |
| :--- | :--- | :--- |
| Xem trang sản phẩm | Đã nhận một bản hiển thị tồn cho mã hàng và phạm vi bán | Hàng đã được dành cho người xem |
| Thêm vào giỏ | Giỏ ghi nhận mong muốn về hàng và số lượng | Có quyền giữ hàng, nếu chính sách không tạo giữ chỗ |
| Lấy báo giá checkout | Đã tính giá và có thể kiểm tra khả năng bán tại một mốc | Báo giá giữ hàng hoặc còn hiệu lực vô hạn |
| Xin giữ chỗ | Có một yêu cầu dành lượng hàng | Yêu cầu giữ đã thành công |
| Giữ chỗ thành công | Có quyền giữ đúng lượng, đúng phạm vi trong điều kiện đã công bố | Đơn đã được chấp nhận hoặc tiền đã thu |
| Khởi tạo thanh toán | Có một phiên hoặc lần thử thanh toán | Có tiền thành công, có hàng hoặc có đơn |
| Chấp nhận đơn | Cửa hàng đã chốt cam kết theo mô hình bán đã chọn | Mọi dòng đã được xuất, giao hoặc khách đã nhận |
| Giao cho vận chuyển | Có bằng chứng thực hiện một phần hoặc toàn bộ lượng | Mọi nghĩa vụ tiền và hậu mãi đã kết thúc |

Thời điểm lập mã đơn không đương nhiên là thời điểm chấp nhận đơn. Có cửa hàng lập hồ sơ “đang chờ xác nhận” trước khi xét hàng; có cửa hàng chỉ phát mã đơn sau khi nhận. Bản đặc tả phải định nghĩa ý nghĩa nghiệp vụ, không lấy tên nút hoặc tên bảng làm kết luận.

### 2.2. Giữ chỗ và chấp nhận đơn là hai loại lời hứa

Một giữ chỗ có thể tạo lời hứa tạm thời: “Đã giữ 1 bình cho lần xác nhận này đến 10:15, nếu bạn hoàn tất theo điều kiện”. Đó là cam kết có điều kiện về quyền giữ, không phải khẳng định đơn đã hoàn thành hoặc tiền đã nhận.

Sau khi chấp nhận đơn bán từ hàng sẵn có, cửa hàng phải tiếp tục bảo vệ nghĩa vụ đã nhận. Không được để tác vụ hết hạn của giỏ tự giải phóng lượng đã chuyển thành cam kết của đơn. Nếu đơn có thời hạn trả tiền hoặc quy tắc hủy riêng, chúng phải tạo một quyết định riêng có bằng chứng và thông báo phù hợp.

Vì vậy cần hỏi thành hai câu:

1. **Mốc bảo vệ tạm thời:** từ đâu một khách có ưu tiên sử dụng lượng hàng trong thời hạn giữ?
2. **Mốc cam kết bán:** từ đâu cửa hàng công nhận nghĩa vụ giao lượng hàng theo phiên bản đơn đã chấp nhận?

Một hệ thống có thể không giữ giỏ, nhưng vẫn phải có cửa chấp nhận hợp lệ. Ngược lại, có giữ giỏ không có nghĩa được bỏ cửa xác nhận đơn.

## 3. Chất lượng của bằng chứng tồn: đúng phạm vi, đúng nghĩa và đúng hiệu lực

### 3.1. “Mới” không đủ nếu sai phạm vi

Một bản tồn chỉ trở thành đầu vào có ý nghĩa khi xác định được:

| Chiều dữ liệu | Câu hỏi phải trả lời | Ví dụ sai cần tránh |
| :--- | :--- | :--- |
| Mã hàng và đơn vị | Là đúng biến thể, đơn vị bán và quy đổi nào? | Dùng tồn áo màu đen cỡ L để nhận áo cỡ M |
| Địa điểm | Kho nào có thể phục vụ địa chỉ hoặc điểm nhận này? | Cộng kho không giao tới vùng khách |
| Chất lượng | Hàng tốt, cách ly, trưng bày hay chờ kiểm tra? | Dùng hàng trả chưa kiểm tra như hàng bán được |
| Quyền phân bổ | Lượng này dùng chung hay đã dành cho kênh/khách/đơn khác? | Cộng hai chỉ tiêu kênh cùng nhìn vào một kho chung |
| Cơ sở số tồn | Số gộp trước giữ, số ròng sau giữ hay lượng dự kiến theo lịch? | Trừ giữ chỗ lần hai khỏi số đã ròng |
| Nguồn và phiên bản | Nguồn nào có quyền xác nhận và đây là kết quả ở mốc nào? | Chọn bản đến sau dù thực ra là ảnh chụp cũ |
| Điều kiện hiệu lực | Có giới hạn thời gian, trạng thái kho, ngày nhận hay chính sách nào? | Dùng số cho ngày mai để hứa giao ngay |

“Đồng bộ cách đây 1 giây” không cứu được bản tồn lấy sai kho. “Đồng bộ cách đây 2 phút” cũng không nhất thiết làm một quyền giữ còn hiệu lực mất giá trị. Phải phân biệt **độ mới của phép đọc** và **hiệu lực của quyền đã cấp**.

### 3.2. Bốn loại thời điểm không nên nhập chung

- **Thời điểm sự kiện nguồn xảy ra:** chẳng hạn kho ghi nhận một lần xuất.
- **Thời điểm bản tổng hợp phản ánh nguồn:** có thể sau sự kiện do chu kỳ xử lý.
- **Thời điểm hệ thống bán nhận được dữ liệu:** không chứng minh dữ liệu đó mới hơn dữ liệu đang có.
- **Thời điểm quyết định dành hàng hoặc chấp nhận có hiệu lực:** mốc quyền được cấp theo chính sách phân xử của nguồn có thẩm quyền.

Thêm một mốc nữa đối với giữ chỗ: **hạn hiệu lực**. Hạn này thuộc bản ghi quyền giữ cụ thể, không được tính lại từ mỗi lần khách tải trang nếu chính sách không cho gia hạn.

Không dùng đồng hồ trên thiết bị khách để phân xử hai yêu cầu tranh hàng. Bằng chứng cần có thứ tự hoặc phiên bản quyết định của nguồn có thẩm quyền. Hai sự kiện hiển thị cùng một giây vẫn có thể có kết quả trước/sau khác nhau.

### 3.3. Dữ liệu bị thiếu có nghĩa là chưa đủ bằng chứng

Nếu không biết một chỉ tiêu đã trừ giữ chỗ hay chưa, BA chưa có công thức nhận đơn đáng tin cậy. Nếu không biết nguồn có bảo vệ lượng dành cho đơn ở kênh khác hay không, chưa thể gọi đó là “tồn dùng được toàn hệ thống”.

Cần ghi rõ trạng thái thiếu căn cứ và chính sách khi gặp nó: tạm ngừng nhận, chỉ nhận yêu cầu chờ xác minh hoặc dùng một chế độ dự phòng đã phê duyệt. Không được đổi “không đọc được” thành số 0 thật, cũng không giữ số cuối rồi khẳng định chắc chắn còn hàng.

## 4. Chọn mô hình cam kết thay vì áp một mốc cho mọi loại bán

### 4.1. Bán từ hàng sẵn có và không cho bán vượt

Trong mô hình này, cửa hàng chỉ chấp nhận lượng có nguồn hàng đủ điều kiện và đã được bảo vệ. Có thể kiểm tra rồi dành tại cùng một cửa quyết định, hoặc dùng một quyền giữ còn hiệu lực đã cấp trước đó. Kết quả cuối phải bảo đảm không có hai cam kết cùng tiêu thụ một lượng độc quyền.

Một phép đọc `available = 1` trước nút xác nhận không đáp ứng được điều đó nếu giữa đọc và chốt vẫn có khách khác lấy hàng. Yêu cầu nghiệp vụ là **kiểm tra điều kiện và cấp quyền không để hai yêu cầu cùng thắng trên cùng lượng**, không phải bắt BA chọn một công nghệ khóa cụ thể.

### 4.2. Nhận yêu cầu trước, xác nhận sau

Cửa hàng có thể ghi nhận yêu cầu khi chưa có căn cứ đủ để hứa. Khi đó màn hình và thông điệp phải nói “đã nhận yêu cầu, đang kiểm tra” thay vì “đơn đã được xác nhận”.

Phải định nghĩa thời hạn phản hồi, việc có khởi tạo/thu tiền hay không, và cách xử lý nếu không đủ hàng. Số lượng yêu cầu đang chờ không được trộn với số lượng đã có cam kết chắc chắn trong báo cáo thực hiện.

### 4.3. Đặt trước hoặc chấp nhận giao sau

Cam kết có thể dựa trên nguồn cung tương lai được cho phép thay vì lượng vật lý hiện có. Lúc đó cần nguồn cung, ngày khả dụng, mức rủi ro chấp nhận, phần đã dành cho cam kết trước và lời hứa thời gian giao.

“Chưa có hàng tại kho” không tự động làm đơn sai nếu khách đã xác nhận chế độ đặt trước. Nhưng dùng dữ liệu dự kiến mà hiển thị “giao ngay từ hàng có sẵn” là sai ý nghĩa cam kết.

### 4.4. Bảng chính sách phải khai báo được

| Câu hỏi | Phương án cần chọn rõ | Hệ quả đối với lời hứa |
| :--- | :--- | :--- |
| Đơn được chấp nhận khi nào? | Sau dành hàng; sau nhân viên duyệt; theo nguồn cung đặt trước | Quyết định nhãn và nội dung xác nhận |
| Giữ chỗ bắt đầu ở đâu? | Không giữ giỏ; bắt đầu ở checkout; sau thao tác xác nhận | Quyết định ai có quyền tạm thời |
| Thanh toán đứng trước hay sau chấp nhận? | Theo mô hình đã chọn | Cần nhánh tiền đến nhưng đơn chưa nhận, hoặc đơn chờ tiền |
| Thiếu một dòng có được nhận phần còn lại? | Không; hoặc phải xin xác nhận bản mua mới | Không được tự giảm hàng rồi coi vẫn cùng cam kết |
| Mất nguồn tồn xử lý thế nào? | Tạm dừng; chờ xác minh; chế độ dự phòng có điều kiện | Không tự tăng mức chắc chắn của thông báo |
| Lúc hết hạn ai có quyền quyết định? | Nguồn quản lý quyền giữ và quy tắc phân xử đã chọn | Không để thông báo hết hạn đến muộn hủy một đơn hợp lệ |

Bài này không chọn thay chính sách cho mọi nhà bán. Ví dụ chính bên dưới chọn một mô hình để có thể tính toán và nghiệm thu cụ thể.

## 5. Từ ảnh chụp tồn sang quyền cam kết: hợp đồng quyết định tối thiểu

### 5.1. Đầu vào của cửa xác nhận

Một yêu cầu xác nhận cần nối được với:

- Danh tính lần xác nhận mua, khách hoặc chủ thể có quyền và phiên bản giỏ đã xác nhận.
- Từng dòng, mã hàng, số lượng, đơn vị và phương án phục vụ.
- Giá, ưu đãi, phí và tổng tiền mà khách đã đồng ý; thay đổi đáng kể phải quay lại xin xác nhận.
- Mô hình bán: hàng sẵn có, chờ duyệt hay đặt trước.
- Bằng chứng nguồn tồn hoặc quyền giữ đang xin sử dụng, gồm phạm vi và trạng thái hiệu lực.
- Điều kiện tiền theo mô hình; không lấy “đã mở trang thanh toán” thay cho kết quả tiền cần có.

Bản xác nhận mua ràng buộc hàng và tiền. Một giỏ sửa từ 1 bình thành 2 bình không được dùng quyền giữ 1 bình rồi trả cùng kết quả thành công cho nội dung mới.

### 5.2. Đầu ra không chỉ là một cờ thành công

| Nhóm kết quả | Thông tin cần giữ | Câu hỏi giải thích được |
| :--- | :--- | :--- |
| Danh tính | Ý định mua, phiên bản, mã quyết định, đơn liên quan nếu có | Lần gửi lại này thuộc lần mua nào? |
| Phạm vi hàng | Dòng, kho/nguồn phục vụ, lượng được bảo vệ | Hàng nào đã được hứa cho ai? |
| Hiệu lực | Trạng thái quyền, thời điểm/phiên bản quyết định, hạn hoặc điều kiện kết thúc | Quyền còn dùng được không? |
| Cam kết | Mô hình bán, số lượng nhận, cửa thời gian giao khi có | Khách được hứa điều gì? |
| Tài chính | Tổng đã xác nhận và liên kết kết quả tiền cần thiết | Tiền này có thuộc cam kết vừa nhận không? |
| Ngoại lệ | Lý do từ chối/chờ, phạm vi chưa rõ, bước tiếp theo | Tại sao không được báo chắc chắn? |
| Truy vết | Quan hệ quyền tạm thời chuyển sang đơn, điều chỉnh và tác động tiếp nối | Vì sao không cấp hoặc giải phóng hai lần? |

Không cần đưa toàn bộ thông tin trên ra màn hình khách. Dữ liệu chi tiết phục vụ đối chiếu nội bộ; đầu ra khách chỉ cần đủ để hiểu kết quả, thời hạn và hành động tiếp theo.

### 5.3. Bất biến phải giữ qua cửa chốt

Với nguồn hàng độc quyền không cho bán vượt:

```text
Tổng lượng được bảo vệ còn hiệu lực không vượt lượng đủ điều kiện được cấp quyền.
Một quyền chuyển từ giữ tạm sang phục vụ đơn vẫn chỉ chiếm cùng một lượng.
Một lần xác nhận mua không tạo hai đơn hoặc hai quyền giữ vì gửi lại.
Lượng đã xuất không còn đồng thời được tính như một quyền giữ chưa xuất.
Một quyền hết hiệu lực không tự hồi sinh do thanh toán hoặc thông báo cũ đến muộn.
```

Nếu kiểm kê phát hiện thiếu hàng sau khi đã nhận cam kết, bất biến “không nhận thêm vượt phần còn dùng được” vẫn phải được bảo vệ, nhưng dữ liệu thực tế có thể cho thấy thiếu hụt đối với cam kết cũ. Cần mở ngoại lệ thiếu hàng và quyết định xử lý khách, không sửa lịch sử để giả vờ chưa từng hứa.

### 5.4. Sơ đồ phân biệt phép xem và cửa cam kết

```mermaid
flowchart TD
    A["Khách xem ảnh chụp tồn"] --> B["Xác nhận bản mua và phương án phục vụ"]
    B --> C{"Cùng lần xác nhận đã có quyết định?"}
    C -- Có --> D["Trả kết quả gốc và tình hình hiện tại phù hợp"]
    C -- Chưa --> E["Nguồn có thẩm quyền kiểm tra và cấp quyền"]
    E --> F{"Quyền đủ lượng và còn hiệu lực?"}
    F -- Không --> G["Chưa nhận đơn và xử lý các tác động đã có"]
    F -- Có --> H{"Đủ điều kiện ưu đãi và tiền của bản mua?"}
    H -- Chưa rõ --> I["Giữ danh tính và xác minh theo chính sách"]
    H -- Không đạt --> G
    H -- Đạt --> J["Chốt quyết định và chuyển quyền sang đơn"]
    J --> K["Công bố cam kết đã được chấp nhận"]
    J --> L["Hết hạn giữ tạm cũ không giải phóng quyền của đơn"]
    G --> M["Tiền đã thu cần nghĩa vụ xử lý riêng nếu có"]
```

Đây là luồng của mô hình có giữ trước và yêu cầu đủ điều kiện tại cửa nhận, không phải quy tắc “thu trước” cho mọi cửa hàng. Nhánh đang xác minh phải có trách nhiệm xử lý và chính sách hiệu lực quyền; nó không kéo dài giữ chỗ vô hạn. Nếu quyền đã hết trong lúc xác minh, phải xét lại bằng chứng tại nguồn trước khi nhận, không đi thẳng từ “đã thu” tới cam kết.

## 6. Thời hạn hiệu lực và các cuộc đua cần đặc tả

### 6.1. Sắp hết hạn không đồng nghĩa còn đủ thời gian xử lý

Một giữ chỗ hiệu lực đến 10:15 không bảo đảm yêu cầu khách bấm lúc 10:14:59 sẽ được chấp nhận. Quy tắc phải nói điều kiện được xét tại lúc quyết định nào của nguồn quản lý quyền. Khoảng thời gian trên giao diện chỉ giúp khách hành động; kết quả chốt mới xác định có quyền hay không.

Nếu có chính sách gia hạn khi thanh toán đang xử lý, phải định nghĩa:

- Trạng thái tiền nào đủ để xin gia hạn, không chỉ “đã mở cổng”.
- Ai có quyền gia hạn, hạn mới và số lần tối đa.
- Gia hạn toàn giỏ hay từng phần; điều gì xảy ra nếu một dòng không gia hạn được.
- Yêu cầu gia hạn gửi lại có trả cùng quyết định hay tạo thêm lượt.

Không được ngầm gia hạn mãi vì ứng dụng tự hỏi kết quả nhiều lần.

### 6.2. Chấp nhận đơn cạnh tranh với giải phóng giữ chỗ

Hai nhánh hợp lệ cho cùng một quyền giữ cần loại trừ nhau:

| Nhánh thắng theo nguồn có thẩm quyền | Kết quả hàng | Kết quả đơn | Xử lý sự kiện còn lại |
| :--- | :--- | :--- | :--- |
| Chuyển quyền sang đơn trước khi hết hiệu lực | Lượng tiếp tục phục vụ đơn, không trở lại khả dụng | Có thể chấp nhận nếu đủ các điều kiện còn lại | Tác vụ hết hạn của giữ tạm không giải phóng lượng đã chuyển |
| Hết hiệu lực và giải phóng trước khi chấp nhận | Lượng không còn được bảo vệ cho lần mua | Không nhận đơn dựa trên quyền cũ | Phải kiểm tra và xin quyền mới theo chính sách; có thể thất bại |

Không dùng “bản tin nào đến màn hình trước” để phân xử. Nếu hai nguồn gửi bằng chứng không thể dung hòa, trạng thái phải thể hiện ngoại lệ; tạm chặn tác động có thể gây bán hoặc hoàn trùng trong phạm vi liên quan.

### 6.3. Tiền đến muộn không thay thế quyền hàng

Giả sử quyền giữ của A đã hết, B được cấp sản phẩm cuối, rồi khoản thu của A mới được xác nhận. Không được lấy hàng của B trả cho A chỉ vì A đã có tiền trước khi bộ phận hỗ trợ đọc được thông báo.

Cần xác minh nghĩa vụ tài chính của A và chọn cách xử lý trong chính sách: xin khách chờ nguồn khác, tạo một đề nghị mua mới được khách đồng ý, hoặc giải quyết khoản thu không có đơn được chấp nhận. Mỗi nhánh phải giữ liên kết tiền và chống thực hiện lặp. Không tự coi hoàn tiền đã xong chỉ vì đã lập nghĩa vụ hoàn.

## 7. Ví dụ hoàn chỉnh: cùng thấy bình cuối nhưng chỉ một lần mua được chấp nhận

### 7.1. Dữ kiện và chính sách

Cửa hàng bán từ hàng sẵn có, không cho bán vượt và không tự nhận một phần giỏ. Không giữ hàng khi chỉ thêm giỏ. Giữ chỗ bắt đầu sau khi khách xác nhận bản mua ở checkout; nếu đủ hàng và quyền ưu đãi, hệ thống cấp một bộ quyền cho chính lần xác nhận đó. Trong ca này, giữ tạm có hạn 10:15 theo nguồn quản lý quyền.

Đơn chỉ được chấp nhận khi bộ quyền còn hợp lệ và khoản thu cần thiết đã thành công. Chuyển quyền giữ tạm sang đơn tại cửa chấp nhận làm quyền phục vụ đơn tiếp tục có hiệu lực; hạn giữ tạm cũ không còn là lý do giải phóng. Những điều kiện này chỉ là chính sách của ca, không phải thứ tự bắt buộc cho mọi nền tảng.

| Hàng | Giá gốc | Tồn thực tế đủ điều kiện trước giữ | Giữ khác | Mức bảo vệ | Khả dụng ban đầu |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Áo cỡ M | 300.000 đồng/áo | 10 áo | 0 | 0 | 10 áo |
| Bình xanh | 200.000 đồng/bình | 1 bình | 0 | 0 | 1 bình |

Giỏ A gồm 2 áo và 1 bình. Tiền hàng trước giảm là 800.000 đồng. Ưu đãi 80.000 đồng đã đủ điều kiện, phân bổ 60.000 cho dòng 2 áo và 20.000 cho bình. Phí giao cả đơn là 30.000 đồng, không nhân theo số kiện. Mỗi áo thực trả 270.000; bình thực trả 180.000. Tổng khách xác nhận là 750.000 đồng.

Quyền dùng ưu đãi được bảo vệ cùng bản mua. Ca không có thuế hoặc phụ phí khác. Sau khi nhận đơn, trả hàng dùng giá trị thực trả đã phân bổ; trả một áo không thu hồi ưu đãi phần giữ và không hoàn phí giao theo chính sách giả định.

### 7.2. Chuỗi bằng chứng và lời được phép nói

| Mốc minh họa | Sự kiện và bằng chứng | Ý nghĩa nghiệp vụ | Thông báo được phép |
| :--- | :--- | :--- | :--- |
| 10:00 | A và B đều lấy bản hiển thị bình còn 1 | Hai phép xem, chưa có quyền dành | “Thông tin khả dụng tại lúc kiểm tra” |
| 10:02 | A thêm hàng vào giỏ | Có mong muốn mua | “Giỏ có 2 áo, 1 bình”, không nói đã giữ |
| 10:05 | Lần xác nhận `PI-214` của A được cấp `H-214`, gồm 2 áo và 1 bình đến 10:15, cùng quyền ưu đãi | Lượng tạm thời được bảo vệ cho A | “Đã giữ theo điều kiện đến 10:15” |
| 10:05 sau cấp quyền | B gửi xác nhận mua 1 bình; nguồn cấp quyền không còn lượng đủ điều kiện | B không được cấp bình | “Chưa thể xác nhận vì không còn hàng khả dụng” |
| 10:07:58 | Khoản thu `PAY-214` thành công 750.000, liên kết đúng `PI-214` | Có bằng chứng tiền; chưa tự đủ để nhận nếu quyền hàng mất hiệu lực | “Đang xác nhận kết quả đặt hàng” nếu cửa nhận chưa chốt |
| 10:08 | Quyết định `AC-214` xác nhận đầy đủ điều kiện, chuyển `H-214` sang phục vụ `O-214` | Đây là mốc cam kết bán của ca | “Đơn O-214 đã được xác nhận” |
| 10:08 sau chốt | Phản hồi tới thiết bị A bị mất | Kết quả nghiệp vụ không bị xóa | Không được tự kết luận “đặt thất bại” |
| 10:09 | A gửi lại cùng khóa và cùng bản mua | Trả kết quả `AC-214`, cùng `O-214`; không giữ hoặc thu thêm | Hiển thị đúng đơn đã nhận |
| 10:15 | Tác vụ hết hạn của giữ tạm được xử lý | `H-214` đã chuyển sang đơn; không còn là giữ tạm có thể giải phóng | Không thông báo hết hàng hoặc hủy đơn chỉ vì mốc cũ |

Từ 10:05, tồn hiển thị công khai của bình có thể cần thời gian cập nhật về 0. Điều này không cho phép B thắng cửa cấp quyền nếu nguồn có thẩm quyền đã dành bình cho A. Ngược lại, một màn hình đã hiển thị 0 cũng không tự hủy quyền của A.

### 7.3. Đối chiếu lượng khi chuyển quyền và tách giao

Trong bảng sau, “đang bảo vệ” bao gồm cả giữ tạm và lượng dành cho đơn chưa xuất. Chúng là các trạng thái của cùng quyền lượng, không cộng hai lần.

| Trạng thái | Áo thực tế tại kho | Áo đang bảo vệ chưa xuất | Áo khả dụng | Bình thực tế tại kho | Bình đang bảo vệ chưa xuất | Bình khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trước `H-214` | 10 | 0 | 10 | 1 | 0 | 1 |
| Sau giữ tạm | 10 | 2 | 8 | 1 | 1 | 0 |
| Sau `AC-214` | 10 | 2 | 8 | 1 | 1 | 0 |
| Sau xuất bình cho kiện `F1` | 10 | 2 | 8 | 0 | 0 | 0 |
| Sau xuất 2 áo cho kiện `F2` | 8 | 0 | 8 | 0 | 0 | 0 |

Cửa chấp nhận không tạo thêm một khoản trừ 2 áo và 1 bình khỏi khả dụng, bởi lượng đã bị bảo vệ từ lúc giữ tạm. Khi xuất, lượng thực tế giảm đồng thời lượng bảo vệ chưa xuất giảm tương ứng. Nếu chỉ giảm thực tế mà vẫn giữ nguyên phần bảo vệ, báo cáo sẽ báo thiếu giả.

### 7.4. Trả một phần không viết lại thời điểm đã cam kết

Sau khi nhận đủ hai kiện, A trả một áo lỗi. Lần nhận trả ghi nhận 1 áo về kho nhưng áo được cách ly, chưa bán lại. Hàng tốt còn 8 áo, hàng cách ly 1 áo; tồn thực tế tổng là 9 nhưng khả dụng vẫn 8 nếu không có quyền giữ khác và mức bảo vệ bằng 0.

Quyền hoàn là 270.000 đồng theo phân bổ của áo trả. Khi khoản hoàn thành công:

```text
Đã thu:                       750.000 đồng
Đã hoàn thành công:            270.000 đồng
Thu ròng:                     480.000 đồng
Hàng khách giữ: áo 270.000 + bình 180.000 = 450.000 đồng
Phí giao không hoàn:            30.000 đồng
Đối chiếu:                    450.000 + 30.000 = 480.000 đồng
```

Nhận hàng trả không tự chứng minh khoản hoàn đã thành công, và hoàn tiền không tự làm hàng đủ chất lượng bán. Việc xem lịch sử `O-214` vẫn phải giải thích được: hàng được bảo vệ lúc 10:05, đơn được nhận lúc 10:08, xuất theo hai kiện và sau đó mới nhận trả.

### 7.5. Nhánh độc lập: hết giữ trước khi đủ điều kiện nhận

Xét một lần mua khác `PI-X`, không cộng vào số liệu `O-214`. Quyền giữ bình của X hết hiệu lực; nguồn quản lý quyền đã giải phóng và cấp cho Y. Khoản thu 180.000 đồng của X được xác nhận sau đó.

Kết quả đúng là X có tiền cần được xử lý nhưng không có quyền bình theo giữ cũ. Nếu không có nguồn thay thế được khách chấp nhận, mở nghĩa vụ hoàn 180.000 và theo dõi giao dịch hoàn đến kết quả. Không nhận lại đơn của X bằng cách thu hồi bình hợp lệ của Y. Thông báo lặp về khoản thu của X không tạo nghĩa vụ hoàn thứ hai cho cùng khoản thu.

### 7.6. Bốn lựa chọn thiết kế làm ví dụ đối chiếu được

1. **Tách ảnh chụp khỏi quyền giữ:** giải thích vì sao A và B cùng thấy 1 nhưng chỉ A được dành; không tuyên bố mọi phép hiển thị đều sai.
2. **Giữ quan hệ `PI-214 → H-214 → AC-214 → O-214`:** phục hồi được kết quả khi mất phản hồi và chứng minh gửi lại không tạo quyền mới.
3. **Chuyển vòng đời thay vì trừ hai lần:** cùng 2 áo và 1 bình đi từ giữ tạm sang phục vụ đơn, nhờ đó bảng khả dụng không bị giảm thêm khi nhận đơn.
4. **Tách lịch sử hàng và tiền hậu mãi:** đơn đã được nhận tại 10:08 không mất sự thật đó vì có trả áo; số lượng bán lại và giá trị hoàn được quyết định bằng bằng chứng riêng.

### 7.7. Bản bàn giao quyết định và phép kiểm chứng

| Phạm vi bàn giao | Kết quả phải giữ | Phép kiểm chứng |
| :--- | :--- | :--- |
| Hiển thị trước mua | A và B từng thấy 1 bình, chưa có quyền riêng | Hai lượt xem không làm phát sinh giữ hoặc cam kết |
| Giữ tạm của A | `H-214` bảo vệ 2 áo và 1 bình cho đúng `PI-214` | B không được cấp cùng bình trong lúc quyền của A hiệu lực |
| Chấp nhận đơn | `AC-214` nối bản mua, `H-214`, khoản thu 750.000 và `O-214` | Gửi lại không thêm đơn, lượng giữ, lượt ưu đãi hoặc khoản thu |
| Thực hiện đơn | Hai kiện xuất đủ; lượng bảo vệ chưa xuất giảm theo lượng đã xuất | Không trừ kép khi chuyển quyền và không giải phóng bởi hạn giữ tạm cũ |
| Hậu mãi | Nhận áo trả vào cách ly, hoàn thành công 270.000 | Tồn thực tế 9 áo, khả dụng 8; thu ròng 480.000, không sửa mốc nhận đơn |

Một ca nghiệm thu đầu-cuối phải đọc được cả quyết định gốc lẫn các kết quả tiếp nối trên. Ví dụ, chỉ thấy `O-214` và thu ròng đúng chưa chứng minh B không từng được cấp trùng bình; cần kiểm tra lịch sử quyền ở cùng nguồn và phạm vi. Nhánh `PI-X` ở mục 7.5 là ca độc lập, không dùng khoản thu 180.000 của X để làm thay đổi đối chiếu 750.000 của `O-214`.

## 8. Đặc tả đầu ra cho từng điểm chạm với khách

### 8.1. Trang sản phẩm và giỏ

Có thể hiển thị số lượng cụ thể, một khoảng hoặc nhãn khả dụng theo chính sách. Dù chọn cách nào, nhãn phải nói đúng mức chắc chắn. Nếu thêm giỏ không giữ hàng, tránh dùng “Đã giữ cho bạn” chỉ để tăng cảm giác khẩn cấp.

Thông tin thời gian nếu hiển thị nên cho biết ý nghĩa: dữ liệu cập nhật hay hạn của quyền riêng. Một đồng hồ đếm ngược quảng bá không được làm khách tưởng mình có quyền giữ độc quyền.

### 8.2. Checkout đang xử lý

Khi đã giữ hàng nhưng chưa chốt đơn, hiển thị lượng, hạn và điều kiện cần hoàn tất. Khi kết quả chưa rõ do mất phản hồi, hướng khách hỏi lại kết quả của cùng lần xác nhận, không mặc định tạo một lần mua mới.

Nếu một dòng không còn đủ, cần chỉ rõ dòng và lượng thiếu, xử lý khoản giữ còn lại theo chính sách và xin xác nhận lại bản mua thay đổi. Không tự bỏ bình khỏi giỏ rồi vẫn thu tổng 750.000 của ca chính.

### 8.3. Xác nhận đơn và hỗ trợ khách

Xác nhận cần có mã đơn, lượng đã nhận, tiền và cam kết giao phù hợp. Nếu chỉ nhận yêu cầu chờ duyệt, không dùng thư xác nhận bán như thể cam kết đã chốt.

Nhân viên hỗ trợ cần thấy các bằng chứng phân biệt: ảnh chụp hiển thị, yêu cầu giữ, quyết định giữ, quyết định nhận đơn, trạng thái quyền và giao dịch tiền. Họ không cần mặc nhiên thấy toàn bộ thông tin thanh toán nhạy cảm. Khách sở hữu một khóa chống trùng cũng không tự có quyền xem đơn của người khác.

## 9. Những tình huống làm lộ lỗ hổng của mốc cam kết

| Tình huống | Câu hỏi phân tích | Quy tắc cần chốt |
| :--- | :--- | :--- |
| Nhân viên tại cửa hàng bán món cuối trong lúc web checkout | Hai kênh có dùng chung quyền phân bổ không? | Nếu dùng chung, chỉ một quyết định hợp lệ; nếu có hạn ngạch riêng, không cộng trùng cùng lượng vật lý |
| Kho bị phong tỏa sau khi đã giữ | Quyền giữ còn đủ điều kiện phục vụ không? | Dừng nhận mới, xác định ảnh hưởng cam kết cũ và mở ngoại lệ; không chỉ sửa một con số hiển thị |
| Chuyển kho cho đơn đã nhận | Đây là thay nguồn thực hiện hay thay lời hứa? | Nguồn mới phải đủ quyền và không làm rơi bảo vệ; thay đổi giao cần xử lý theo cam kết |
| Combo dùng chung một cấu phần cuối | Đang bán combo hay SKU lẻ cùng dùng một lượng? | Cửa dành phải bảo vệ cấu phần dùng chung, không nhận hai lời hứa trên cùng đơn vị |
| Cập nhật tồn cũ đến sau bản mới | Dữ liệu phản ánh mốc nào? | Không dùng thời điểm nhận làm thứ tự nguồn; giữ vết cập nhật và lý do áp dụng |
| Đơn được nhận nhưng xác nhận khách nhận rất muộn | Cam kết phát sinh ở nguồn hay ở lần hiển thị? | Lưu mốc quyết định gốc; thông báo trễ không tạo lại quyền |
| Hệ thống vừa phục hồi sau gián đoạn | Quyền đã cấp trước đó còn được tính không? | Phải giữ hoặc khôi phục căn cứ quyền trước khi nhận thêm, không mặc định mọi giữ chỗ đã biến mất |
| Tồn trả về số âm do kiểm kê | Thiếu thật hay công thức trừ chồng? | Phân loại, chặn nhận mới theo chính sách và đối chiếu từng lượng; không âm thầm xóa đơn đã nhận |

Chuyển kho hoặc điều chỉnh nguồn là công việc sau cam kết nếu nó chỉ thay phương án thực hiện. Nếu cần thay thời gian giao, phí hoặc lượng khách nhận, phải xác định phần nào cần khách đồng ý. Sự linh hoạt vận hành không trao quyền sửa âm thầm bản mua.

## 10. Bộ tiêu chí nghiệm thu theo thời điểm và bằng chứng

Mỗi tiêu chí phải kiểm tra kết quả ở nguồn quyết định và đầu ra khách, không chỉ xem chữ “còn hàng” trên giao diện.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | Giỏ không có chính sách giữ hàng | Khách thêm bình cuối vào giỏ | Chỉ ghi mong muốn; không sinh quyền giữ hoặc thông báo đã giữ |
| AC02 | Hai khách cùng xem bình còn 1 | Cả hai xin quyền với tổng 2 bình | Tổng quyền độc quyền hiệu lực tối đa 1; nhánh không được cấp có lý do rõ |
| AC03 | Bản hiển thị còn 1 nhưng quyền cuối đã cấp cho khách khác | Khách xác nhận từ màn hình cũ | Không nhận dựa trên ảnh chụp; xử lý theo nguồn quyền hiện hành |
| AC04 | Quyền giữ hợp lệ đủ 2 áo và 1 bình, tiền đúng yêu cầu | Cửa nhận chốt thành công | Có bằng chứng cam kết nối đúng bản mua, lượng và tổng đã xác nhận |
| AC05 | Giữ tạm đã chuyển phục vụ đơn | Tác vụ hết hạn cũ tới | Không giải phóng lượng của đơn hoặc hủy cam kết do hạn cũ |
| AC06 | Quyền giữ đã hết và hàng đã cấp cho người khác | Tiền cũ đến muộn | Không phục hồi giữ cũ; có nhánh xử lý tiền riêng, không chiếm hàng đã cấp hợp lệ |
| AC07 | Đơn đã nhận nhưng phản hồi bị mất | Cùng khóa và cùng nội dung được gửi lại | Trả cùng kết quả gốc; không thêm đơn, giữ, lượt mã hoặc khoản thu |
| AC08 | Quyền giữ 1 bình thuộc bản mua cũ | Cùng khóa gửi nội dung 2 bình | Không trả thành công như cũ cho nội dung mới; phản hồi xung đột theo hợp đồng |
| AC09 | Nguồn chỉ tiêu đã trừ giữ hiệu lực | Lập khả dụng để xét nhận | Không trừ cùng lượng giữ lần hai; giải thích được cơ sở tính |
| AC10 | Một kho không phục vụ vùng khách | Tổng tồn toàn doanh nghiệp dương | Không dùng phần không phục vụ để hứa giao theo phương án hiện tại |
| AC11 | Nguồn không xác định được kết quả cấp quyền | Khách hỏi lại | Báo đang xác minh hoặc kết quả phù hợp; không tạo quyền mới chỉ vì hết chờ |
| AC12 | Kiểm kê thiếu sau khi đơn đã nhận | Mở lại hồ sơ | Giữ lịch sử cam kết, có ngoại lệ và trách nhiệm xử lý; không biến đơn cũ thành chưa từng nhận |
| AC13 | Bình đã xuất khỏi kho | Cập nhật tồn và quyền chưa xuất | Không giữ trùng phần đã xuất; lượng thực tế và lượng bảo vệ chuyển nhất quán |
| AC14 | Nhận trả 1 áo lỗi | Ghi nhận hàng về | Tồn thực tế tăng 1 nhưng hàng cách ly không tăng khả dụng bán |
| AC15 | Bản tin tồn cũ đến sau bản mới | Xử lý thông báo | Không làm lùi căn cứ quyền theo thời điểm tiếp nhận; lưu kết quả phân loại |
| AC16 | Một lần mua có quyền ưu đãi và hàng cùng phạm vi | Chuyển sang đơn hoặc bù khi không nhận được | Không dùng một phần thành công để che phần chưa có; tác động mã, hàng và tiền đều có kết quả riêng |

Không ghép AC02 và AC06 thành một ca số liệu nếu không khai báo trạng thái đầu vào mới. Một bộ kiểm thử tốt phải biết lúc nào đang kiểm tra nhánh thắng, lúc nào đang kiểm tra nhánh hết hạn và tiền đến muộn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao gây hậu quả | Hướng sửa có thể kiểm chứng |
| :--- | :--- | :--- |
| Xem thời gian đồng bộ gần nhất là bảo đảm hàng | Hai khách vẫn có thể cạnh tranh sau phép đọc | Tách phép đọc khỏi quyết định dành và nghiệm thu chỉ một quyền thắng |
| Dùng thời điểm khách bấm nút làm mốc nhận | Thiết bị và độ trễ không phản ánh cửa quyết định nguồn | Dùng bằng chứng quyết định có hiệu lực và giải thích rõ quy tắc phân xử |
| Lập mã đơn là báo chắc chắn đã bán | Có thể mới ghi nhận yêu cầu chờ xét hàng | Định nghĩa mốc chấp nhận riêng, nhãn chờ không hứa quá mức |
| Thu tiền là tự có quyền hàng | Tiền có thể thành công sau khi giữ hết | Ghép đúng điều kiện tiền và quyền; có nhánh tiền không có đơn được nhận |
| Trừ giữ tạm rồi trừ đơn lần nữa | Giảm khả dụng giả, bỏ lỡ bán và khó đối chiếu | Chuyển trạng thái của cùng lượng, không tạo khoản trừ chồng |
| Cho hạn giỏ hủy cả lượng đã chuyển đơn | Giải phóng hàng đã hứa và có thể bán lại cho người khác | Phân biệt vòng đời giữ tạm với quyền phục vụ đơn |
| Đổi giỏ nhưng vẫn dùng kết quả giữ cũ | Có thể nhận lượng hoặc giá khách chưa được bảo vệ | Ràng buộc bản xác nhận; thay đổi có ý nghĩa cần xử lý xung đột hoặc xác nhận mới |
| Chỉ kiểm tra số đơn không tăng khi gửi lại | Một đơn vẫn có thể giữ hai lần hoặc trừ mã hai lần | Đối chiếu riêng đơn, quyền hàng, ưu đãi và tiền |
| Dùng tồn toàn doanh nghiệp hứa giao tại một điểm | Một phần hàng không tiếp cận được hoặc đã dành kênh khác | Xét đúng phạm vi phục vụ và quyền dùng chung |
| Xóa dấu vết cam kết khi kiểm kê thiếu | Không còn giải thích được khách đã được hứa gì | Giữ lịch sử, mở hồ sơ thiếu và quyết định bù có trách nhiệm |
| Cho hàng trả vào khả dụng ngay khi nhận | Hàng chưa kiểm tra có thể hỏng hoặc sai mẫu | Tách nhận vật lý, phân loại chất lượng và quyền bán lại |
| Mất nguồn thì tiếp tục dùng số cuối như chắc chắn | Có thể bán quá lượng trong thời gian gián đoạn | Công bố chế độ chờ/dự phòng, giới hạn rõ và đối chiếu sau phục hồi |

## Bài thực hành

### Bài 1. Hai bản tồn “mới” nhưng chỉ một bản dùng được

Kho Bắc có 3 hộp, trong đó 1 hộp cách ly; kho Nam có 5 hộp tốt. Địa chỉ khách chỉ được phục vụ từ kho Bắc trong phương án giao đang chọn. Chỉ tiêu 3 của kho Bắc là tồn vật lý gộp, chưa trừ 1 hộp tốt đang giữ cho đơn khác; hộp giữ không trùng hộp cách ly, không có mức bảo vệ. Kho Nam gửi bản tin cách đây 1 giây, kho Bắc cách đây 20 giây. Khách muốn mua 2 hộp và giỏ không giữ hàng.

Yêu cầu: tính lượng ứng viên để xét nhận theo phạm vi hiện có; chỉ ra vì sao chưa được hứa 2 hộp; nêu bằng chứng còn cần tại cửa chốt và thông báo phù hợp cho khách. Không giả định tự chuyển phương án giao.

<details>
<summary>Tự đối chiếu bài 1</summary>

Kho Bắc có 3 − 1 cách ly − 1 đang giữ = 1 hộp ứng viên, giả định hai khoản loại trừ không chồng nhau. Kho Nam không phục vụ phương án đang chọn, nên không được cộng 5 để hứa giao. Độ mới 1 giây của Nam không thay phạm vi đó.

Còn phải kiểm tra/cấp quyền trên nguồn có thẩm quyền cho chính yêu cầu và xác định có nguồn thay thế được khách đồng ý hay không. Với chính sách không nhận phần còn lại tự động, không xác nhận 2 hộp. Có thể báo chưa đủ số lượng cho phương án hiện tại và đề nghị khách chọn lại; không nói 1 hộp đã dành nếu chưa có quyết định giữ.

</details>

### Bài 2. Hạn trên màn hình và quyền tại nguồn

Giữ tạm `H-B` dành 1 máy, hết hiệu lực lúc 14:10 theo nguồn quản lý quyền. Có hai nhánh độc lập:

- Nhánh A: nguồn chốt chuyển `H-B` sang đơn `O-B` lúc 14:09:59; tiền đã đủ. Thông báo nhận đơn tới ứng dụng lúc 14:10:04, thông báo hết hạn cũ tới lúc 14:10:02.
- Nhánh B: nguồn giải phóng `H-B` lúc 14:10 và cấp máy cho người khác; yêu cầu chấp nhận của B được xét lúc 14:10:01. Sau đó khoản thu của B mới được xác nhận thành công.

Yêu cầu: xác định kết quả hàng và cam kết ở từng nhánh; nêu hai thao tác không được làm; chỉ ra bằng chứng cần để tránh phân xử bằng thứ tự thông báo.

<details>
<summary>Tự đối chiếu bài 2</summary>

Nhánh A có quyền đã chuyển sang đơn trước khi hết giữ tạm theo quy tắc ca. Thông báo hết hạn đến ứng dụng sớm hơn không được giải phóng lượng của `O-B`; cần hiển thị kết quả quyết định nguồn. Nhánh B không còn quyền theo `H-B`, nên không được nhận dựa trên quyền đó; khoản thu cần xử lý riêng theo chính sách.

Không được hủy `O-B` ở nhánh A chỉ vì thông báo hết hạn đến trước. Không được lấy máy đã cấp hợp lệ cho người khác ở nhánh B hoặc nói khoản hoàn đã xong khi mới mở nghĩa vụ. Bằng chứng gồm mã quyền, trạng thái chuyển/giải phóng, phiên bản hoặc thứ tự quyết định nguồn, quan hệ đơn và khoản thu. Các mốc nhận ở ứng dụng chỉ giải thích độ trễ, không thay thế căn cứ phân xử.

</details>

### Bài 3. Từ giữ tạm đến giao và trả một phần

Ban đầu có 7 cốc tốt, chưa có giữ hoặc mức bảo vệ. Lần mua `PI-C` được giữ 3 cốc, sau đó chuyển sang đơn. Giá gốc 100.000/cốc; giảm dòng 30.000, phân bổ đều; phí giao 15.000 không hoàn. Thu đúng tổng. Đơn xuất đủ 3 cốc trong hai kiện. Khách trả 1 cốc; hàng nhận về bị cách ly, khoản hoàn theo giá thực trả thành công. Các thao tác gửi lại đều được nhận diện là cùng tác động.

Yêu cầu: lập bảng tồn thực tế, giữ chưa xuất và khả dụng ở các mốc trước giữ, sau giữ, sau nhận đơn, sau xuất và sau nhận trả; tính khoản thu, hoàn, thu ròng; giải thích vì sao trả không làm lùi thời điểm cam kết.

<details>
<summary>Tự đối chiếu bài 3</summary>

| Mốc | Thực tế tổng | Cách ly | Bảo vệ chưa xuất | Khả dụng |
| :--- | ---: | ---: | ---: | ---: |
| Ban đầu | 7 | 0 | 0 | 7 |
| Sau giữ | 7 | 0 | 3 | 4 |
| Sau nhận đơn | 7 | 0 | 3 | 4 |
| Sau xuất đủ | 4 | 0 | 0 | 4 |
| Sau nhận trả | 5 | 1 | 0 | 4 |

Tiền hàng 300.000 − 30.000 = 270.000; mỗi cốc thực trả 90.000. Tổng thu là 285.000; hoàn 90.000; thu ròng 195.000. Hai cốc khách giữ trị giá 180.000 cộng phí 15.000 bằng 195.000.

Việc chuyển giữ sang đơn không trừ lần hai. Hàng trả về vật lý nhưng cách ly nên khả dụng không tăng. Đơn từng được chấp nhận và xuất đủ vẫn là sự thật lịch sử; hồ sơ trả giải thích một nghĩa vụ hậu mãi mới, không biến lần nhận ban đầu thành chưa xảy ra.

</details>

### Bài 4. Bàn giao cửa cam kết khi nguồn bị gián đoạn

Nhà bán không giữ giỏ và không cho bán vượt. Một bình cuối đang khả dụng ở nguồn cấp quyền; trang web hiển thị 1. Khách X gửi lần xác nhận `PI-X4`, nhưng ứng dụng mất kết nối trước khi biết nguồn đã cấp quyền hay chưa. Khách Y cũng đang xin mua bình đó. Giỏ X có tổng 220.000, gồm bình sau giảm 200.000 và phí 20.000. Chưa có bằng chứng khoản thu thành công của X. Khi hồi phục có thể nhận một trong ba kết quả nguồn:

1. Đã nhận đơn X, có quyền hợp lệ và đủ điều kiện tiền theo chính sách thực tế được xác minh.
2. Chưa nhận X, quyền đã cấp cho Y; không có khoản thu thành công của X.
3. Chưa xác định được quyết định cuối của `PI-X4`.

Yêu cầu: lập phản hồi và hành động cho ba nhánh; nêu dữ liệu phải truy theo `PI-X4`; viết ba tiêu chí nghiệm thu bảo vệ bình cuối, chống tạo lại và không hứa sai. Với nhánh 1, không được suy từ câu “đã nhận đơn” rằng ca ban đầu đã biết tiền; phải nêu bằng chứng cần readback.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Nhánh | Kết quả cần trình bày | Hành động đúng và điều cần tránh |
| :--- | :--- | :--- |
| 1 | Đơn đã được nhận khi readback chứng minh đủ gate | Trả mã quyết định và đơn gốc; kiểm chứng quyền và tiền gắn đúng phiên bản 220.000, không tạo hoặc thu lại |
| 2 | Chưa thể nhận theo phương án cũ vì không còn bình | Không có nghĩa vụ hoàn giả nếu chưa thu; chỉ đề nghị phương án mới khi có căn cứ và khách đồng ý |
| 3 | Đang xác minh kết quả của lần xác nhận | Giữ danh tính và chặn tác động mới có thể trùng; không báo chắc thất bại hoặc chắc đã giữ |

Cần truy danh tính, chủ thể, bản mua, yêu cầu và kết quả cấp quyền, quyết định nhận/từ chối, đơn liên quan, lần thử/khoản thu và tác động ưu đãi. Một khóa khôi phục không thay thế kiểm tra quyền người xem.

Ba tiêu chí mẫu:

- Cho trước X/Y cạnh tranh một bình, khi quyết định nguồn được chốt thì tổng lượng cam kết độc quyền không vượt 1 và kết quả mỗi người giải thích được bằng cùng chuỗi quyết định.
- Cho trước `PI-X4` đã có đơn ở nhánh 1, khi gửi lại đúng nội dung thì trả cùng đơn, không thêm quyền hàng, lượt ưu đãi hoặc lần thu bắt buộc mới.
- Cho trước kết quả nguồn vẫn chưa rõ ở nhánh 3, khi khách quay lại thì giao diện không tuyên bố đã giữ hay đã thất bại; thao tác tiếp theo tiếp tục cùng hồ sơ xác minh.

Nhánh 1 là một kết quả có thể phát hiện sau phục hồi, không phải quyền bỏ điều kiện tiền. Nếu không có bằng chứng tiền mà mô hình yêu cầu tiền, phải phân loại hồ sơ sai lệch/chưa đủ gate thay vì khẳng định đã nhận hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản tồn vừa cập nhật vẫn có thể không đủ làm căn cứ hứa giao cho khách đang xem?
2. Độ mới của phép đọc và hiệu lực của quyền giữ khác nhau như thế nào?
3. Khi giữ tạm đã chuyển sang phục vụ đơn, vì sao không được trừ lượng thêm lần nữa hoặc dùng hạn cũ để giải phóng?
4. Tiền thu thành công đến sau khi quyền bình cuối đã cấp cho khách khác chứng minh được điều gì và không chứng minh được điều gì?
5. Thông báo nhận đơn đến sau thông báo hết hạn có đủ để kết luận đơn không hợp lệ không? Cần kiểm tra nguồn nào?
6. Nếu kiểm kê thiếu sau khi đã nhận đơn, vì sao không được sửa hồ sơ thành “chưa từng cam kết” để làm báo cáo khớp tồn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Bản tồn có thể sai phạm vi phục vụ, chưa trừ quyền khác hoặc bị thay đổi ngay sau lúc đọc. Phải xét đúng mã, kho, chất lượng và nguồn có thẩm quyền cấp lượng; thời gian cập nhật chỉ mô tả phép đọc, không cấp quyền riêng.
2. Độ mới nói dữ liệu phản ánh nguồn tại mốc nào, còn hiệu lực quyền nói lượng đã được bảo vệ cho ai trong điều kiện nào. Một ảnh chụp mới không tước quyền đã cấp hợp lệ; quyền hết hạn cũng không sống lại chỉ vì màn hình vừa đọc lại số cũ.
3. Hai trạng thái đang mô tả cùng lượng được bảo vệ. Trừ thêm làm thiếu khả dụng giả; giải phóng theo hạn giữ tạm cũ có thể bán lại hàng đã hứa. Cần giữ quan hệ chuyển quyền và chỉ thay đổi bằng quyết định thuộc vòng đời đơn.
4. Nó chứng minh có khoản thu cần đối chiếu và giải quyết theo đúng lần mua, không chứng minh khách có quyền bình hoặc đơn đã được nhận. Không lấy bình của khách khác; nếu phải hoàn, phân biệt nghĩa vụ với giao dịch hoàn thành công và không tạo lặp nghĩa vụ.
5. Không. Thứ tự tiếp nhận ở ứng dụng không phải thứ tự quyết định. Cần đọc trạng thái, phiên bản hoặc thứ tự quyết định tại nguồn quản lý quyền và quan hệ chuyển sang đơn; nếu bằng chứng mâu thuẫn phải mở ngoại lệ thay vì chọn thông báo đến sau.
6. Khách đã nhận một lời hứa có căn cứ ở thời điểm chốt. Sửa lịch sử che mất nghĩa vụ, nguyên nhân thiếu và trách nhiệm xử lý. Phải giữ quyết định gốc, chặn nhận mới vượt lượng còn dùng được, mở ngoại lệ và lưu phương án thực hiện hoặc bù được phê duyệt.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ lời hứa tại trang sản phẩm, giỏ, giữ tạm và xác nhận đơn; không dùng chung một nhãn thành công.
- [ ] Xác định nguồn có thẩm quyền, mã hàng, kho phục vụ, chất lượng và quyền phân bổ của lượng dùng để xét nhận.
- [ ] Phân biệt chỉ tiêu gộp với ròng và chứng minh mỗi phần giữ chỉ bị loại khỏi khả dụng một lần.
- [ ] Ghi bằng chứng quyết định nguồn, phiên bản bản mua, thời điểm hiệu lực và hạn của quyền giữ.
- [ ] Kiểm tra cạnh tranh sản phẩm cuối làm tổng quyền độc quyền hợp lệ không vượt lượng đủ điều kiện.
- [ ] Chuyển giữ tạm sang đơn không giảm khả dụng lần hai; tác vụ hết hạn cũ không giải phóng quyền của đơn.
- [ ] Cửa nhận kiểm tra đúng điều kiện hàng, ưu đãi và tiền theo mô hình đã công bố, không suy từ việc lập mã đơn.
- [ ] Cùng khóa và cùng bản mua trả đúng quyết định gốc, không tạo thêm đơn, giữ, lượt mã hoặc khoản thu.
- [ ] Cùng khóa nhưng bản mua đổi có kết quả xung đột rõ; không dùng quyền một bình để nhận hai bình.
- [ ] Kết quả chưa rõ giữ danh tính để xác minh, không báo chắc đã giữ hoặc tự tạo một lần mua mới.
- [ ] Tiền đến muộn và thiếu hàng sau nhận có hồ sơ ngoại lệ riêng; không tước quyền hợp lệ của khách khác hoặc xóa cam kết cũ.
- [ ] Đối chiếu độc lập lịch sử hàng trả, chất lượng bán lại và tiền hoàn; kiểm soát quyền xem bằng chứng chi tiết.

## 11. Bộ câu hỏi cần chốt trong buổi phân tích

Trước khi bàn giao yêu cầu, nhóm sản phẩm, kho, thanh toán và chăm sóc khách cần thống nhất:

1. Lời hứa tại trang sản phẩm, giỏ, giữ tạm và xác nhận đơn có khác nhau thế nào?
2. Nguồn nào có quyền cấp hoặc giải phóng lượng, ở phạm vi kho/kênh/chất lượng nào?
3. Chỉ tiêu tồn là gộp hay ròng; mỗi khoản giảm có chồng lấn không?
4. Mốc nào công nhận nhận đơn và cần đồng thời những điều kiện hàng, ưu đãi, tiền nào?
5. Nếu có hai thao tác cạnh tranh, thứ tự hoặc phiên bản quyết định nào phân xử?
6. Hạn giữ tính theo mốc nào; điều kiện chuyển sang đơn và gia hạn là gì?
7. Mất phản hồi thì hỏi lại bằng danh tính nào, ai được xem, khi nào đủ bằng chứng kết luận?
8. Thiếu một dòng có tự chấp nhận phần còn lại hay cần bản mua được xác nhận mới?
9. Tiền đến muộn, thiếu kho sau nhận hoặc mất nguồn sẽ tạo hồ sơ ngoại lệ nào?
10. Cam kết giao thay đổi thì ai quyết định, khi nào cần khách đồng ý và nội dung thông báo là gì?

Một câu trả lời như “tồn real-time” chưa chốt được các câu hỏi này. Cần quy tắc có thể quan sát kết quả và bộ dữ kiện đủ để người khác lặp lại phép đối chiếu.

## 12. Ghi nhớ khi viết đặc tả

Dữ liệu tồn trở thành căn cứ cam kết **không phải chỉ vì nó vừa được cập nhật**, mà vì nó được dùng trong một quyết định đúng phạm vi, đúng nguồn và đúng điều kiện để bảo vệ lượng cho một cam kết cụ thể. Giữ tạm và nhận đơn có thể ở hai mốc khác nhau; mốc nào cũng phải nói đúng lời hứa của nó.

Khi xem một yêu cầu mới, hãy đi theo chuỗi: **khách xác nhận bản mua nào → nguồn nào xét lượng nào → quyền được cấp hoặc từ chối ra sao → quyết định nào làm cam kết có hiệu lực → sự kiện nào được quyền thay đổi cam kết**. Sau đó kiểm tra riêng đơn, tồn, ưu đãi và tiền qua gửi lại, hết hạn, tách giao, trả một phần và dữ liệu đến muộn.

Nếu hồ sơ chỉ còn một con số “đã cập nhật lúc”, người vận hành sẽ không giải thích được vì sao hai khách cùng thấy sản phẩm cuối mà chỉ một người được nhận. Nếu giữ được cả phạm vi, quyết định và vòng đời quyền, câu trả lời có thể được chứng minh thay vì đoán từ giao diện.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cách tách lượng tại kho, khả dụng, đã cam kết, không khả dụng và đang về; dùng đối chiếu ý nghĩa của số hiển thị, không suy rằng mọi ảnh chụp đều là quyền giữ.
2. [Adobe Commerce — Order status and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/order-status): Tra quan hệ giữa đơn, lượng có thể bán, giữ chỗ, xuất và hủy; dùng nhận diện điểm thay đổi lượng thay vì trừ lặp giữ tạm và đơn.
3. [commercetools — Manage inventory with the Cart](https://docs.commercetools.com/learning-model-your-product-catalog/inventory-modeling/cart-inventory): Tra các chế độ theo dõi hoặc dành tồn ở giỏ/đơn và độ trễ phản ánh chỉ tiêu; dùng đặt câu hỏi về bảo đảm của nguồn, không áp một mốc giữ cho mọi mô hình bán.

Các nguồn mô tả cơ chế của từng sản phẩm, không thay thế chính sách giả định của `PI-214` và `O-214`. Khi thiết kế thực tế, cần kiểm chứng chế độ đang cấu hình và hợp đồng của phiên bản nền tảng được sử dụng.
