# Chọn bao bì và vật liệu chèn phù hợp với luồng vận chuyển

> Trọng tâm bài học là biến đặc điểm hàng và luồng vận chuyển thành quyết định chọn bao bì, vật liệu chèn và điều kiện giải phóng từng kiện có thể kiểm chứng. Nguyên tắc cốt lõi là chỉ tối ưu trong tập phương án được duyệt, rồi đối chiếu kết quả thực tế của phiên đóng đang có hiệu lực trước khi bàn giao; quét mã hoặc số đo dự kiến không thay thế được bằng chứng kiểm tra.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển mô tả hành trình vận chuyển thành những yêu cầu có thể kiểm tra khi chọn bao bì và vật liệu chèn.
- Phân biệt quy cách đóng gói được duyệt với tình trạng đóng gói thực tế của từng kiện.
- Mô tả quy tắc chặn, đóng lại, đo lại và bàn giao mà không làm mất dấu hàng hóa.
- Xác định tác động của bao bì đến kích thước, khối lượng, cước và tiến độ mà không tự làm thay đổi số tiền COD.
- Viết tiêu chí nghiệm thu cho thiếu vật tư, thay thế bao bì, quét trùng, cập nhật sai thứ tự, mất kết nối và giao một phần.

## 1. Bối cảnh và ranh giới quyết định

Một kiện hàng có thể vừa khít hộp ở bàn đóng gói nhưng vẫn không phù hợp với hành trình tiếp theo. Hộp có thể không đi qua được thiết bị chia chọn, lớp chèn có thể dịch chuyển sau nhiều lần bốc xếp, hoặc khối lượng ghi trên vận đơn có thể vẫn là khối lượng trước khi đóng lại. Khi xảy ra hư hỏng, câu hỏi nghiệp vụ không chỉ là “đã dùng loại hộp nào?” mà còn là “loại hộp đó được duyệt cho luồng nào, ai kiểm tra kiện thực tế và bằng chứng nào cho phép bàn giao?”.

Bài học đặt việc chọn bao bì trong chuỗi vận hành logistics: tiếp nhận yêu cầu, chuẩn bị tại kho, đóng và chia kiện, trung chuyển, giao nhận, thu hộ và hoàn hàng. Trọng tâm là cách BA làm rõ quyết định, dữ liệu, trách nhiệm và tiêu chí nghiệm thu. Các tình huống chỉ dùng hàng thông thường, không nguy hiểm. Những kích thước, khối lượng, ngưỡng và công thức cấu hình trong ví dụ là **giả định học tập**, không phải hướng dẫn kỹ thuật đóng gói áp dụng cho mọi mặt hàng hay cam kết của một hãng vận chuyển.

**Quyết định cần phân tích:** với một tập hàng và một luồng vận chuyển đã biết, phương án bao bì nào được phép sử dụng, cần kiểm tra gì, ai có quyền duyệt ngoại lệ và hệ thống chỉ được giải phóng kiện khi nào?

BA không tự đặt giới hạn chịu lực hoặc chứng nhận một vật liệu. Các giới hạn chuyên môn phải đến từ bên có trách nhiệm xác lập quy cách, kết quả kiểm chứng phù hợp và điều kiện dịch vụ đang áp dụng. BA làm rõ phiên bản nào có hiệu lực, giới hạn được diễn đạt bằng đơn vị gì, dữ liệu đầu vào ở đâu và thao tác nào bị chặn nếu không đáp ứng. Không đủ thông tin thì phải có trạng thái chờ làm rõ; không biến dữ liệu trống thành kết quả “đạt”.

Một phương án tốt phải đồng thời xét được khả năng bảo vệ hàng, khả năng xử lý tại kho và trung chuyển, khả năng nhận diện kiện, chi phí, vật tư sẵn có và yêu cầu nhận hàng. “Rẻ nhất”, “nhẹ nhất” hay “nhiều lớp nhất” đều không đủ để là quy tắc duy nhất.

## 2. Đơn vị nào được chọn bao bì, đơn vị nào được theo dõi?

### 2.1. Những đối tượng không được đồng nhất

| Đối tượng | Ý nghĩa trong quyết định đóng gói | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Nhu cầu giao các dòng hàng và số lượng cho người nhận | Coi một đơn luôn chỉ có một hộp |
| Dòng hàng | Mặt hàng, số lượng và đặc tính liên quan đến đóng gói | Chỉ lưu tổng số sản phẩm, không biết chúng thuộc mặt hàng nào |
| Bao gói sản phẩm | Bao gói có sẵn của một sản phẩm hoặc nhóm sản phẩm | Mặc định bao gói bán lẻ đã đủ điều kiện vận chuyển độc lập |
| Kiện hàng | Đơn vị vật lý được đóng, nhận diện và bàn giao trong luồng này | Tạo kiện mới trong dữ liệu nhưng không đối chiếu hàng vật lý |
| Vận đơn | Hồ sơ dịch vụ vận chuyển liên kết một hoặc nhiều kiện theo cấu hình | Đồng nhất mã vận đơn với mã của mọi kiện con |
| Lần giao | Một lần thực hiện giao đối với phạm vi hàng cụ thể | Đóng lại bao bì rồi ghi thành một lần giao mới |
| Lần đóng gói | Một phiên thực hiện hoặc thay đổi cách đóng của một kiện | Ghi đè kết quả cũ, không còn biết thay đổi trước hay sau bàn giao |

Trong hệ thống cụ thể, vận đơn có thể có mô hình khác nhau. BA phải xác nhận quan hệ thực tế thay vì lấy cấu trúc của một đơn vị vận chuyển áp lên tất cả. Tuy vậy, luôn cần trả lời được: kiện vật lý này chứa gì, thuộc yêu cầu nào, do ai giữ và lần đóng nào đang có hiệu lực.

### 2.2. Chọn ở cấp quy cách, xác nhận ở cấp kiện

Quy cách là một phương án được kiểm soát, chẳng hạn `BOOK-R2`: hộp thuộc nhóm được duyệt, kiểu ngăn cách, vật liệu lấp khoảng trống, giới hạn áp dụng và danh sách kiểm tra. Quy cách không đồng nghĩa với một kiện cụ thể đã đạt.

Kiện `PK-72` có thể được lập kế hoạch dùng `BOOK-R2` nhưng thực tế dùng hộp thay thế, hoặc có kích thước sau đóng khác dự kiến. Vì vậy cần tách ba lớp:

1. **Phương án đề xuất:** hệ thống hoặc người thao tác chọn theo dữ liệu hàng và luồng.
2. **Phương án được phép:** quy cách, phiên bản, vật tư thay thế và điều kiện duyệt.
3. **Kết quả thực tế:** vật tư đã dùng, hàng thực đóng, đo cân, kiểm tra và bằng chứng.

Không được lấy sự tồn tại của lớp thứ nhất để suy ra lớp thứ ba. Một thao tác quét mã kiện chỉ xác nhận sự kiện quét theo ngữ cảnh của nó, không tự chứng minh vật liệu chèn đúng hoặc nắp hộp đã được kiểm tra.

## 3. Đọc luồng vận chuyển trước khi chọn vật tư

### 3.1. Các câu hỏi BA phải đưa về được đầu vào rõ ràng

**Về hàng:** mặt hàng nào, số lượng bao nhiêu, khối lượng và kích thước ở cấp nào, bao gói ban đầu ra sao, có bề mặt hoặc bộ phận cần tránh cọ xát không, có được đặt chung với mặt hàng khác không? Mô tả “hàng dễ hỏng” quá mơ hồ; cần chỉ ra hiện tượng phải ngăn, cách kiểm tra và quy cách đã được duyệt tương ứng.

**Về hành trình:** kiện được xử lý thủ công hay qua thiết bị, dự kiến qua những loại điểm bàn giao nào, có đổi đối tác hoặc phương thức xử lý không, người nhận có hạn chế kích thước hay hình thức nhận nào? Không chỉ hỏi số kilômét. Hai tuyến cùng quãng đường có thể có cách phân loại và bàn giao rất khác nhau.

**Về kho:** vật tư nào còn dùng được, vị trí đóng gói có thiết bị cân đo phù hợp không, có trạm xử lý ngoại lệ hay không, người đóng gói được thực hiện các phương án nào? Phương án lý tưởng nhưng không thể thực hiện bằng nguồn lực đã duyệt phải được xử lý như một ngoại lệ, không được tự đánh dấu hoàn thành.

**Về dịch vụ và trách nhiệm:** ai cung cấp bao bì, ai trả chi phí đóng lại, khâu nào có quyền từ chối nhận, thay đổi bao bì có cần khách duyệt hay không, chứng từ nào phải cập nhật? Nếu kho chỉ nhận kiện đã đóng sẵn, phạm vi kiểm tra thực tế có thể chỉ là bên ngoài và hồ sơ; phải ghi rõ phần chưa được quan sát.

### 3.2. Ma trận mô tả luồng

| Thuộc tính luồng | Dữ liệu cần xác nhận | Tác động cần phân tích |
|---|---|---|
| Xử lý qua thiết bị | Phạm vi kiện thiết bị được phép tiếp nhận theo cấu hình đã duyệt | Có được đưa vào nhánh tự động hay chuyển sang nhánh khác |
| Nhiều lần bàn giao | Điểm và chủ thể chuyển trách nhiệm, bộ bằng chứng yêu cầu | Nhãn có đọc được, kiện có nhận diện và đối chiếu được tại từng điểm |
| Chờ tại điểm trung chuyển | Điều kiện lưu giữ đã được đơn vị vận hành xác nhận | Quy cách có nằm trong phạm vi áp dụng hay cần xin phương án khác |
| Giao một phần | Chính sách chia kiện và xác nhận giao ở cấp kiện hoặc dòng hàng | Không để thiếu một kiện làm mất thông tin các kiện đã giao |
| Đổi tuyến hoặc đối tác | Luồng mới và phiên bản yêu cầu tiếp nhận | Có cần đánh giá lại phương án trước khi bàn giao tiếp |
| Hoàn về | Điểm nhận hoàn và cách kiểm tra tình trạng nhận lại | Bao bì cũ còn đáp ứng hay cần đóng lại có truy vết |

ISTA nhấn mạnh việc nắm rõ môi trường phân phối thực tế khi chọn cách đánh giá bao gói; BA dùng thông tin này để yêu cầu đúng hồ sơ kiểm chứng từ bên chuyên môn, không tự chứng nhận phương án. Xem [ISTA: Getting Started with Design & Testing](https://ista.org/getting_started_with_design.php).

Không suy rằng một kiện từng đi thành công trên tuyến A thì tự động phù hợp tuyến B. Khi đổi luồng, hệ thống cần xác định quy cách hiện tại còn thuộc phạm vi áp dụng hay không. Có thể kết luận vẫn đạt, nhưng phải dựa trên quy tắc đã xác lập, không dựa trên việc “trước giờ vẫn vậy”.

## 4. Biến phương án bao bì thành quy tắc kiểm tra được

### 4.1. Nội dung tối thiểu của một quy cách được duyệt

Một quy cách dùng cho vận hành nên có đủ:

- Mã, phiên bản, thời điểm hiệu lực và chủ thể chịu trách nhiệm duyệt.
- Nhóm hàng, tổ hợp hàng và luồng được phép áp dụng; các điều kiện loại trừ rõ ràng.
- Danh sách loại bao bì và vật liệu chèn được phép dùng; phương án thay thế nếu có.
- Các giới hạn đã được xác lập, kèm đơn vị, cấp đo và cách xử lý giá trị thiếu.
- Trình tự kiểm tra đầu vào, trong khi đóng và sau khi đóng; tiêu chí đạt hoặc không đạt.
- Yêu cầu nhận diện, chụp ảnh hoặc ghi nhận khác phù hợp với phạm vi kiểm tra.
- Vai trò được xác nhận, quyền duyệt ngoại lệ và điểm bắt buộc đo, cân, kiểm tra lại.
- Hành động khi không đạt: chờ thông tin, đổi phương án, đóng lại, chia kiện hoặc từ chối tiếp nhận theo thẩm quyền.

Tên vật tư không đủ làm định danh. Cùng được gọi là “hộp vừa” nhưng có thể khác mã vật tư hoặc phạm vi sử dụng. Ngược lại, không nhất thiết ghi từng đặc tính kỹ thuật vào màn hình nghiệp vụ; có thể dẫn tới hồ sơ quy cách được quản lý, miễn không mất phiên bản và điều kiện sử dụng.

### 4.2. Bảng quyết định minh họa

Bảng sau là **chính sách giả định của kho K**, chỉ để học cách đặc tả. Các quy cách `SACH-02` và `NHUA-01` được giả định đã được bộ phận phụ trách phê duyệt cho hàng và luồng tương ứng.

| Điều kiện quan sát | Quyết định hệ thống | Người phải làm tiếp | Có được xuất sang bàn giao? |
|---|---|---|---|
| Hàng và luồng thuộc `SACH-02`; vật tư đủ; kiểm tra thực tế đạt | Chấp nhận kết quả đóng theo đúng phiên bản | Nhân viên xác nhận hoàn tất | Có, nếu các điều kiện xuất khác cũng đạt |
| Đúng nhóm hàng nhưng chưa biết luồng tiếp theo | Chờ làm rõ, chưa kết luận phù hợp | Điều phối xác nhận luồng | Không |
| Hết vật tư chính, có phương án thay thế đã duyệt và còn hiệu lực | Cho chọn phương án thay thế, lưu lý do | Người đóng thực hiện và kiểm tra lại | Chỉ sau kết quả đạt mới |
| Có vật tư nhìn tương tự nhưng không có trong danh sách | Chờ duyệt phương án, không tự thay thế | Người có thẩm quyền quy cách | Không |
| Khối lượng hoặc kích thước thực đo vượt phạm vi quy cách | Không đạt quy cách hiện tại | Trạm ngoại lệ chọn phương án khác | Không |
| Nhãn kiện cũ không còn đọc được sau đóng lại | Chờ cấp lại nhãn gắn với đúng định danh | Vai trò được cấp nhãn | Không trước khi đối chiếu nhãn đạt |
| Bên ngoài phù hợp nhưng không được phép mở kiện để kiểm tra bên trong | Ghi kết quả trong phạm vi đã kiểm tra | Người tiếp nhận lưu phạm vi và bằng chứng | Theo điều kiện dịch vụ đã duyệt, không ghi đã kiểm tra bên trong |

“Có” trong bảng không có nghĩa đã chuyển giao trách nhiệm. Nó chỉ kết luận ở cổng kiểm soát đóng gói. Bàn giao còn cần đúng kiện, đúng bên nhận, đối chiếu và bằng chứng theo quy trình tiếp nhận.

### 4.3. Tách quy tắc cứng khỏi gợi ý

Một giao diện có thể gợi ý hộp nhỏ hơn để giảm thể tích. Đó không nên là lệnh bắt buộc nếu phương án đó không bảo vệ hàng hoặc không nằm trong quy cách được duyệt. Cần phân biệt:

- **Điều kiện bắt buộc:** không đạt thì chặn hoặc đi qua ngoại lệ có thẩm quyền.
- **Khuyến nghị tối ưu:** có thể chọn phương án khác trong tập phương án được phép, có lý do nếu cần.
- **Thông tin tham khảo:** dự tính vật tư, chi phí, thời gian; chưa phải kết quả thực hiện.

Nếu hệ thống ưu tiên hộp ít tốn nhất, thứ tự xử lý phải là lọc tập phương án hợp lệ trước, rồi mới tối ưu trong tập đó. Không chọn phương án rẻ trước rồi bỏ qua điều kiện chưa đạt.

## 5. Hiểu vai trò của bao bì và vật liệu chèn

### 5.1. Không xem mọi vật liệu chèn là tương đương

Trong mô tả nghiệp vụ, cần nêu mục đích dùng vật liệu thay vì chỉ nêu tên vật liệu:

| Vai trò | Kết quả cần đạt theo quy cách | Điều BA cần làm rõ |
|---|---|---|
| Bao bì ngoài | Tạo đơn vị kiện phù hợp với cách xử lý đã duyệt | Phạm vi hàng, luồng, kích thước và phương pháp kiểm tra |
| Vật liệu ngăn cách | Giữ các mặt hàng hoặc bộ phận không tiếp xúc theo yêu cầu | Ngăn giữa những phần nào; kiểm tra trước khi đóng kín ra sao |
| Vật liệu lấp khoảng trống | Hạn chế khoảng rỗng và dịch chuyển theo quy cách | Khi nào cần, xác nhận ở bước nào, không đánh giá bằng cảm giác chung |
| Lớp bảo vệ bề mặt | Hạn chế dạng tác động bề mặt đã nhận diện | Có được tiếp xúc trực tiếp với hàng không theo quy cách đã duyệt |
| Thành phần cố định bên trong | Duy trì vị trí của hàng trong cấu hình đóng được duyệt | Vị trí, tổ hợp hàng và phương án thay thế được phép |
| Nhãn và dấu nhận diện | Đối chiếu được kiện vật lý với hồ sơ | Vị trí theo quy định vận hành, khả năng đọc và quản lý nhãn cũ |

Hướng dẫn của [UPS: Packaging Tips](https://www.ups.com/vn/en/support/shipping-support/packaging-tips) phân biệt chọn hộp, vật liệu bảo vệ và nhãn vận chuyển. Khi phân tích một luồng dùng dịch vụ cụ thể, cần đối chiếu điều kiện áp dụng của dịch vụ đó thay vì coi một hướng dẫn là quy cách chung cho mọi hãng.

Đây là phân loại chức năng để trao đổi nghiệp vụ, không phải bảng lựa chọn vật liệu theo công thức chung. Quy cách có thể dùng một vật liệu cho nhiều mục đích hoặc kết hợp nhiều thành phần. BA cần tránh việc phần mềm suy ra “đã có vật liệu chèn” là mọi yêu cầu bảo vệ đều đạt.

### 5.2. Tối ưu không chỉ là giảm thể tích

Đóng thừa khoảng trống có thể tăng chi phí và nhu cầu vật liệu. Đóng quá chặt hoặc bỏ lớp bảo vệ chỉ để giảm thể tích có thể khiến phương án không còn hợp lệ. Tối ưu cần nhìn vào toàn bộ kết quả: vật tư đã dùng, công đóng và đóng lại, thể tích thực, việc phải chuyển nhánh xử lý, hư hỏng có bằng chứng và số lần phải chờ ngoại lệ.

Ví dụ, nếu phương án A ít vật tư hơn nhưng chỉ được dùng cho tuyến xử lý thủ công, nó không thể được chọn cho luồng đã xác định qua thiết bị chỉ vì chi phí thấp. Nếu đổi sang luồng thủ công được phép, cần phản ánh tác động tới năng lực và cam kết giao; không âm thầm đổi luồng rồi giữ nguyên thông tin điều phối.

Những nhãn như “dễ vỡ” hoặc “không chồng” là thông tin cần được hiểu trong quy trình đã thỏa thuận. Không dùng một nhãn cảnh báo để thay cho quy cách phù hợp hoặc để khẳng định mọi bên trong chuỗi sẽ thực hiện một thao tác đặc biệt.

## 6. Quy trình từ chọn phương án đến bàn giao

```mermaid
flowchart TD
    A["Tiếp nhận hàng và yêu cầu vận chuyển"] --> B["Xác định dòng hàng và luồng áp dụng"]
    B --> C{"Đủ dữ liệu để chọn?"}
    C -- "Chưa đủ" --> D["Chờ làm rõ, chưa giải phóng kiện"]
    D --> B
    C -- "Đủ" --> E["Chọn quy cách và phiên bản được phép"]
    E --> F{"Vật tư và điều kiện thực hiện phù hợp?"}
    F -- "Không" --> G["Chờ phương án thay thế có thẩm quyền"]
    G --> E
    F -- "Có" --> H["Đóng gói và đối chiếu hàng thực"]
    H --> I["Cân đo, kiểm tra và lưu bằng chứng"]
    I --> J{"Đạt phương án đang có hiệu lực?"}
    J -- "Không" --> K["Giữ kiện, đóng lại hoặc đổi phương án"]
    K --> E
    J -- "Có" --> L["Xác nhận sẵn sàng bàn giao"]
    L --> M["Đối chiếu kiện và bên nhận trách nhiệm"]
    M --> N["Ghi nhận bàn giao theo bằng chứng"]
```

### 6.1. Những điểm chuyển trách nhiệm

Người lập kế hoạch chịu trách nhiệm tính đầy đủ của phương án đề xuất trong phạm vi được giao. Người thực hiện chịu trách nhiệm khai báo kết quả thao tác. Người kiểm tra xác nhận theo phạm vi quan sát và thẩm quyền. Bên nhận bàn giao xác nhận những gì họ thực sự nhận, không mặc nhiên bảo chứng cho mọi kiểm tra trước đó.

Một cơ sở có thể để cùng người vừa đóng vừa kiểm tra ở một số luồng; cơ sở khác yêu cầu vai trò độc lập. BA không tự áp mô hình tổ chức nhưng phải ghi rõ quy tắc đang áp dụng. Khi quy tắc yêu cầu người kiểm tra khác người đóng, hệ thống phải kiểm tra danh tính, không chỉ kiểm tra có hai lượt nhấn nút.

### 6.2. Dữ liệu ở các mốc

- **Trước đóng:** mã kiện dự kiến, dòng hàng và số lượng, luồng, quy cách đề xuất, thông tin còn thiếu.
- **Đang đóng:** mã phiên đóng, người thực hiện, vật tư thực dùng và các thay đổi có thẩm quyền.
- **Sau đóng:** thành phần hàng thực, khối lượng, ba kích thước ngoài, đơn vị, thiết bị hoặc cách đo theo quy trình, kết quả kiểm tra, bằng chứng và phiên bản kết quả.
- **Khi giải phóng:** quy cách đang áp dụng, kết quả kiểm tra còn hiệu lực và mọi cờ chặn đã được xử lý.
- **Khi bàn giao:** kiện thực được nhận, bên giao, bên nhận, thời điểm và bộ bằng chứng; phần chênh lệch nếu không nhận đủ.

Bằng chứng có thể là ảnh, biên bản điện tử hoặc bản ghi kiểm tra có trách nhiệm rõ ràng theo quy trình. Ảnh không tự chứng minh mọi điều kiện bên trong đã đạt. Cần gắn bằng chứng với kiện, phiên đóng, bước kiểm tra và người tạo; ảnh chụp trước lần đóng lại không thể thay cho ảnh sau lần đóng lại khi quy trình yêu cầu ảnh mới.

## 7. Sản phẩm mẫu: ba kiện, một kiện phải đóng lại

### 7.1. Dữ kiện và chính sách giả định

Kho K xử lý đơn `DH-236` gồm 10 quyển sách cùng loại và 4 hộp nhựa gia dụng rỗng. Mỗi quyển sách có khối lượng 0,40 kg; mỗi hộp nhựa 0,25 kg. Tổng khối lượng hàng là:

`10 × 0,40 + 4 × 0,25 = 5,00 kg`.

Phương án được duyệt cho luồng `L-KHO-TC-GIAO` cho phép tách thành ba kiện:

| Kiện | Thành phần | Quy cách dự kiến | Khối lượng bao bì và chèn dự kiến | Kích thước ngoài dự kiến |
|---|---|---|---:|---|
| P1 | 5 quyển sách | `SACH-02`, phiên bản 3 | 0,30 kg | 30 × 24 × 12 cm |
| P2 | 5 quyển sách | `SACH-02`, phiên bản 3 | 0,30 kg | 30 × 24 × 12 cm |
| P3 | 4 hộp nhựa | `NHUA-01`, phiên bản 2 | 0,25 kg | 36 × 28 × 20 cm |

Trong ca này, mỗi quy cách tham chiếu hồ sơ vật tư và phép kiểm tra đã được kho duyệt. Không suy rằng các kích thước ví dụ đủ để tự xác nhận tính bảo vệ. Quy trình của kho K yêu cầu kiểm tra vật tư đúng mã, tổ hợp hàng đúng, thành phần bên trong theo danh sách kiểm tra, tình trạng bên ngoài và nhãn đọc được; tất cả phải đạt trước khi giải phóng.

Tại P2, người kiểm tra phát hiện vật liệu ngăn cách thực dùng không đúng danh sách của `SACH-02` phiên bản 3. Chưa có bàn giao. Trạm ngoại lệ được phép chọn phương án thay thế `SACH-02B` phiên bản 1 cho đúng nhóm hàng và luồng này. Sau đóng lại, bao bì và chèn của P2 nặng 0,45 kg, kích thước ngoài là 32 × 26 × 14 cm, mọi kiểm tra bắt buộc đạt. Thành phần vẫn là 5 quyển sách cũ.

Các dữ kiện đo sau đóng dưới đây được coi là số đo thực đã xác nhận trong ví dụ, không tính sai số thiết bị. Đây là giả định để tập trung vào truy vết và phép đối chiếu.

### 7.2. Đối chiếu trước và sau đóng lại

| Chỉ tiêu | P1 đạt lần đầu | P2 sau đóng lại | P3 đạt lần đầu | Tổng sau xử lý |
|---|---:|---:|---:|---:|
| Sách | 5 | 5 | 0 | 10 quyển |
| Hộp nhựa | 0 | 0 | 4 | 4 hộp |
| Khối lượng hàng | 2,00 kg | 2,00 kg | 1,00 kg | 5,00 kg |
| Bao bì và chèn | 0,30 kg | 0,45 kg | 0,25 kg | 1,00 kg |
| Khối lượng cả kiện | 2,30 kg | 2,45 kg | 1,25 kg | 6,00 kg |
| Thể tích ngoài | 8,640 lít | 11,648 lít | 20,160 lít | 40,448 lít |

Thể tích P2 sau đóng lại: `32 × 26 × 14 = 11.648 cm³ = 11,648 lít`. Dấu chấm trong `11.648 cm³` là dấu phân nhóm hàng nghìn, còn dấu phẩy là dấu thập phân. Trong dữ liệu máy nên dùng quy ước số được hệ thống công bố, không trộn ký hiệu hiển thị với giá trị tính toán.

Tổng khối lượng dự kiến ban đầu là `2,30 + 2,30 + 1,25 = 5,85 kg`. Sau đóng lại tăng 0,15 kg, không phải tăng số lượng hàng. Tổng thể tích dự kiến ban đầu là `8,640 + 8,640 + 20,160 = 37,440 lít`; sau xử lý tăng `40,448 − 37,440 = 3,008 lít`.

Đối chiếu số lượng là điều kiện độc lập với cân. Tổng cân đúng không chứng minh đủ đúng sách hoặc đủ đúng hộp nhựa. Nếu cân đạt nhưng đối chiếu dòng hàng không đạt, kiện vẫn chưa được giải phóng.

### 7.3. Tác động tới cước, không tự tác động tới COD

Để minh họa, hợp đồng học tập quy định khối lượng quy đổi bằng tích ba kích thước ngoài tính theo cm chia 5.000; khối lượng tính cước sơ bộ của **mỗi kiện** là giá trị lớn hơn giữa khối lượng cả kiện thực và khối lượng quy đổi. Chưa áp dụng làm tròn, phụ phí hoặc đơn giá. Hệ số và cách tính này chỉ là cấu hình của ca, không phải quy tắc chung cho mọi dịch vụ.

| Kiện | Khối lượng thực | Khối lượng quy đổi | Khối lượng tính cước sơ bộ |
|---|---:|---:|---:|
| P1 | 2,30 kg | 8.640 / 5.000 = 1,728 kg | 2,30 kg |
| P2 | 2,45 kg | 11.648 / 5.000 = 2,3296 kg | 2,45 kg |
| P3 | 1,25 kg | 20.160 / 5.000 = 4,032 kg | 4,032 kg |
| Tổng | 6,00 kg | Không dùng tổng này để thay phép so sánh từng kiện | 8,782 kg |

Tổng khối lượng tính cước sơ bộ 8,782 kg không phải khối lượng vật lý để kiểm soát khả năng chuyên chở. Đồng thời, không được so tổng khối lượng thực với tổng khối lượng quy đổi để thay cho quy tắc từng kiện của ca.

Đơn có COD 1.200.000 đồng, được phân bổ đã duyệt: P1 là 400.000 đồng, P2 là 400.000 đồng, P3 là 400.000 đồng. Phí đóng lại, nếu có, được ghi nhận riêng theo thỏa thuận. Hệ thống không được tự tăng COD vì P2 nặng hơn hoặc vì kho phát sinh vật tư.

Nếu P1 và P3 được giao thành công, có bằng chứng giao tương ứng và thu đủ 800.000 đồng, còn P2 chưa giao, thì COD phải thu còn lại của ca là 400.000 đồng. Tổng đơn chưa phải giao đủ. Một nhật ký quét lặp của P1 không được làm số đã thu thành 1.200.000 đồng. Kết quả đóng lại của P2 cũng không phải bằng chứng giao hàng hay bằng chứng đã thu tiền.

### 7.4. Lưu lịch sử mà không nhân đôi kiện

P2 vẫn là cùng kiện được nhận diện trong ca vì không thay thành phần và quy trình cho phép giữ mã kiện khi đóng lại. Tạo phiên đóng số 2, liên kết phiên 1 bị thay thế, lưu lý do và phê duyệt. Chỉ kết quả kiểm tra sau phiên 2 được dùng cho cổng giải phóng hiện tại.

Nếu hệ thống thực tế buộc cấp mã kiện mới khi thay bao bì, phải lưu liên kết thay thế, vô hiệu hóa mã cũ cho tác nghiệp tiếp và đối chiếu hàng một-một giữa hai hồ sơ. Không để mã cũ và mã mới đồng thời được tính là hai kiện có hàng. Chính sách giữ hoặc đổi mã phải được nêu rõ, không để nhân viên tự suy ra từ việc có nhãn mới.

Các mã P1–P3 trong ca là mã nội bộ giả định, không phải mã SSCC. Nếu doanh nghiệp áp dụng SSCC để định danh đơn vị logistics, phải đối chiếu quy tắc cấp và duy trì mã của GS1, không suy từ chính sách giữ mã nội bộ của kho K. Xem [GS1 Việt Nam: Mã SSCC](https://gs1.gov.vn/vi/standards/identify/sscc).

### 7.5. Hồ sơ đầu ra và ba quyết định thiết kế

Bộ hồ sơ sau nối dữ kiện ở mục 7.1 với kết quả sau đóng, bàn giao và giao một phần ở mục 7.3. Để khép kín kịch bản, giả định thêm bên trung chuyển đã đối chiếu và xác nhận nhận đủ ba kiện sau khi P2 kiểm tra lại đạt; mọi sự kiện bàn giao có bên giao, bên nhận và bằng chứng hợp lệ.

| Mốc | Đầu ra nghiệp vụ phải lưu | Kết luận được phép, không được suy thêm |
|---|---|---|
| Lập phương án | DH-236; P1, P2 mỗi kiện 5 sách; P3 có 4 hộp nhựa; luồng và quy cách dự kiến | Đủ kế hoạch 10 sách, 4 hộp nhựa; chưa chứng minh thực đóng đạt |
| Phát hiện P2 sai vật tư | P2, phiên 1 không đạt; vật tư thực dùng; người kiểm tra; lý do giữ kiện | P2 chưa được giải phóng; không ảnh hưởng kết quả đạt hợp lệ của P1, P3 |
| Chọn thay thế, đóng lại | P2, phiên 2; SACH-02B phiên bản 1; liên kết thay thế phiên 1; hàng vẫn 5 sách | Không tạo thêm kiện có hàng hoặc tăng số lượng của đơn |
| Xác nhận sau đóng | P2 đạt; 2,45 kg; 32 × 26 × 14 cm; người kiểm tra và bằng chứng phiên 2; P1, P3 giữ kết quả đạt của mình | Tổng cả kiện 6,00 kg; tổng thể tích 40,448 lít; đủ cổng đóng gói, chưa phải đã giao |
| Bàn giao trung chuyển | Danh sách P1, P2, P3 thực nhận; hai bên; thời điểm; kết quả đối chiếu và bằng chứng | Bên nhận giữ ba kiện theo biên bản; không dùng lần quét lặp làm lần nhận mới |
| Giao một phần, đối chiếu | P1, P3 có bằng chứng giao và thực thu tổng 800.000 đồng; P2 chưa giao | Đơn giao một phần; còn phải thu 400.000 đồng; COD không đổi do đóng lại |

Ba quyết định thiết kế cần giải thích được khi nghiệm thu:

1. **Tách quy cách khỏi kết quả kiện:** SACH-02B hợp lệ chỉ cho phép thực hiện phương án, không tự xác nhận P2 đã làm đúng. Vì vậy vẫn cần kết quả kiểm tra và số đo thực của phiên 2.
2. **Giữ định danh và lịch sử phiên:** liên kết phiên 1–2 bảo toàn 5 sách của P2, đồng thời ngăn thông điệp “đạt phiên 1” đến muộn phục hồi kết quả đã bị thay thế. Nhánh không có phương án thay thế hợp lệ phải tiếp tục giữ kiện, không tự cho đi để đủ chuyến.
3. **Tách cổng đóng gói, chuyển trách nhiệm và tiền:** mỗi kết luận dùng bằng chứng riêng nên P2 đạt đóng gói không làm đơn giao đủ, không làm COD đã thu tăng. Cách tách này cho phép đối chiếu đúng 800.000 đồng đã thu khi P2 còn đang trong luồng giao.

## 8. Trạng thái, sự kiện và ngoại lệ thường gặp

### 8.1. Bộ trạng thái đóng gói gợi ý

Có thể dùng các trạng thái nghiệp vụ `CHỜ_THÔNG_TIN`, `CHỜ_VẬT_TƯ`, `ĐANG_ĐÓNG`, `CHỜ_KIỂM_TRA`, `KHÔNG_ĐẠT`, `CHỜ_DUYỆT_THAY_THẾ`, `ĐẠT_ĐÓNG_GÓI` và `CẦN_ĐÁNH_GIÁ_LẠI`. Đây là gợi ý mô hình, không buộc dùng đúng tên trong mọi hệ thống.

Trạng thái đóng gói nên được quản lý độc lập với trạng thái giữ hàng, bàn giao, giao nhận và thu hộ. Nhờ vậy có thể biểu diễn đúng tình huống một kiện đã được bên trung chuyển nhận giữ nhưng phát hiện cần đánh giá lại bao bì. Không dùng thao tác “đạt đóng gói” để xóa sự kiện nhận giữ trước đó hoặc để phủ nhận trách nhiệm đang tồn tại.

Từ `ĐẠT_ĐÓNG_GÓI`, nếu có thay đổi bao bì, mở lại kiện hoặc đổi luồng làm phát sinh kiểm tra lại theo quy tắc, kết quả cũ không còn đủ để xuất. Hệ thống phải tạo yêu cầu đánh giá lại và giữ lịch sử cũ, không chỉ cập nhật một dấu tích trên màn hình.

### 8.2. Quét trùng và bản ghi trùng

Phải phân biệt quét cùng mã kiện ở hai bước hợp lệ với gửi lại cùng sự kiện do thiết bị đồng bộ lại. Bản ghi cần đủ nhận diện sự kiện, loại nghiệp vụ, kiện, phiên đóng, thiết bị hoặc người thao tác và dấu thời gian liên quan. Khóa chống trùng phải phù hợp với quy trình; dùng mỗi mã kiện làm khóa duy nhất sẽ xóa mất cả những sự kiện thật cần lưu.

Một sự kiện hoàn tất đóng được gửi lại không được trừ vật tư, tạo phiên đóng hoặc tính phí lần thứ hai. Nếu nhận hai bản ghi không đủ cơ sở kết luận là trùng, phải đưa vào đối chiếu theo quy tắc thay vì âm thầm chọn bản ghi bất kỳ.

### 8.3. Cập nhật sai thứ tự

Giả sử phiên 1 của P2 từng được đánh dấu đạt nhầm, sau đó đã bị phát hiện không đạt và chuyển sang phiên 2. Một thông điệp “đạt phiên 1” đến muộn không được đưa P2 trở lại trạng thái sẵn sàng theo kết quả cũ. Khi tiếp nhận, phải đối chiếu kiện, phiên đóng, hiệu lực kết quả và những thay đổi đã xảy ra.

Thời điểm xảy ra thao tác và thời điểm máy chủ nhận bản ghi là hai thông tin khác nhau. Không sắp xếp chỉ bằng thứ tự bản ghi đến hoặc chỉ bằng đồng hồ thiết bị rồi cho phép bản ghi cuối cùng ghi đè mọi thứ. Tranh chấp thứ tự ảnh hưởng đến giải phóng hoặc trách nhiệm phải có lối xử lý có kiểm soát, giữ được bản gốc và lý do quyết định.

### 8.4. Mất kết nối

Thiết bị có thể lưu tạm kết quả theo quyền được cấu hình. Tuy nhiên “đã lưu trên thiết bị” không có nghĩa máy chủ đã chấp nhận hay các trạm khác đã thấy. Cần xác định rõ công đoạn nào được tiếp tục ngoại tuyến, công đoạn nào phải chờ đồng bộ và bằng chứng thay thế nào được phép.

Ví dụ, kho K cho phép cân đo và ghi nháp khi mất kết nối, nhưng không giải phóng kiện nếu chưa xác nhận quy cách đang có hiệu lực và kết quả kiểm tra đã được chấp nhận. Khi mạng trở lại, bản ghi nháp phải qua kiểm tra phiên bản và chống trùng. Nếu quy cách đã thay đổi trong thời gian ngoại tuyến, hệ thống trả về yêu cầu xem xét, không tự sửa nội dung khai báo của nhân viên.

### 8.5. Những ngoại lệ làm thay đổi quyết định

| Ngoại lệ | Phản ứng nghiệp vụ cần đặc tả | Bằng chứng hoặc dữ liệu cần giữ |
|---|---|---|
| Thiếu vật tư chính | Chờ vật tư hoặc chọn phương án thay thế đã duyệt | Vật tư thiếu, phương án được chọn, người duyệt nếu cần |
| Kiện đã đóng sẵn từ người gửi | Ghi phạm vi kiểm tra thực hiện được | Tình trạng ngoài, hồ sơ kèm, hạn chế kiểm tra bên trong |
| Đo lại khác số dự kiến | Cập nhật số đo thực được xác nhận và tính lại tác động | Giá trị cũ, mới, đơn vị, lý do và người thực hiện |
| Nhãn hỏng sau đóng lại | Cấp lại theo quy tắc, đối chiếu định danh | Nhãn hoặc mã bị thay, lần in, xác nhận gắn đúng kiện |
| Đổi tuyến trước bàn giao | Đánh giá hiệu lực quy cách với luồng mới | Luồng cũ, mới, kết quả và người xác nhận |
| Phát hiện bất thường sau bàn giao | Chặn xử lý tiếp nếu cần, phối hợp bên đang giữ hàng | Mốc nhận giữ, tình trạng phát hiện, trách nhiệm và quyết định tiếp |
| Hàng hoàn về trong bao bì cũ | Kiểm tra nhận hoàn và quyết định tái sử dụng hoặc đóng lại | Tình trạng nhận thực, số lượng và kết quả đánh giá mới |

Không tự kết luận bên đóng gói gây ra mọi hư hỏng chỉ vì bao bì lúc nhận có vấn đề. Cần đối chiếu chuỗi giữ hàng, kiểm tra tại các mốc và bằng chứng. BA đặc tả dữ liệu phục vụ xử lý trách nhiệm, không thay việc điều tra bằng một quy tắc quy lỗi mặc định.

## 9. Tiêu chí nghiệm thu gắn với nghiệp vụ

Các tiêu chí dưới đây tiếp tục dùng chính sách giả định của kho K. Mỗi tiêu chí cần kiểm tra cả kết quả hiển thị, dữ liệu có hiệu lực và tác động tới các công đoạn sau.

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| BB-01 | Chưa có luồng tiếp theo, không có quy tắc cho phép bỏ qua | Nhân viên yêu cầu xác nhận phương án | Giữ chờ thông tin, nêu dữ liệu thiếu, không đánh dấu đạt |
| BB-02 | Quy cách được duyệt chỉ áp dụng cho nhóm hàng đã khai báo | Thêm một dòng hàng ngoài phạm vi vào kiện | Yêu cầu chọn lại hoặc duyệt phương án hợp lệ, không giữ kết quả đạt cũ |
| BB-03 | Vật tư thực dùng không nằm trong quy cách hoặc phương án thay thế | Nhân viên nộp kiểm tra | Không cho xác nhận đạt; lưu nội dung không phù hợp |
| BB-04 | Có phương án thay thế hợp lệ và người dùng có quyền chọn | Nhân viên đổi phương án rồi hoàn thành kiểm tra | Lưu phương án thực, phiên bản và kết quả mới, không giả ghi vật tư cũ |
| BB-05 | P2 đóng lại nhưng vẫn chứa 5 sách | Lưu phiên đóng 2 | Vẫn chỉ có 5 sách trong P2; phiên 1 được truy vết là đã bị thay thế |
| BB-06 | P2 đạt sau đóng lại với 2,45 kg và kích thước mới | Lập dữ liệu tính cước sơ bộ | Dùng số đo mới theo công thức ca; không sửa COD 400.000 đồng của P2 |
| BB-07 | Sự kiện xác nhận đóng đã được tiếp nhận thành công | Cùng sự kiện được gửi lại do đồng bộ | Không tạo thêm phiên đóng, không trừ vật tư hoặc ghi phí thêm lần nữa |
| BB-08 | Phiên 2 đã thay thế phiên 1 của P2 | Bản ghi đạt của phiên 1 đến muộn | Không ghi đè kết quả hiệu lực; lưu hoặc đối chiếu theo quy tắc sự kiện muộn |
| BB-09 | Thiết bị ngoại tuyến chỉ được ghi nháp | Người dùng bấm hoàn tất | Hiển thị chờ đồng bộ, không tạo bằng chứng máy chủ đã chấp nhận |
| BB-10 | Kiện đạt đóng gói nhưng chưa có xác nhận bên nhận | Có thao tác quét tại cửa kho | Không tự ghi nhận bên kia đã nhận trách nhiệm nếu thiếu điều kiện bàn giao |
| BB-11 | P1 và P3 giao, có chứng từ và thực thu 800.000 đồng; P2 chưa giao | Lập đối chiếu COD của ca | Đã thu 800.000 đồng, còn phải thu 400.000 đồng; đơn chưa giao đủ |
| BB-12 | Một kiện nhận hoàn về có dấu hiệu bao bì không còn đáp ứng quy cách | Nhân viên chuẩn bị tái xuất | Không tái dùng kết quả đạt trước đây để giải phóng; yêu cầu đánh giá hiện trạng |

Cần bổ sung kiểm tra phân quyền. Người chỉ được thao tác đóng không được tự duyệt một phương án chưa có trong danh sách. Cần bổ sung kiểm tra dữ liệu như đơn vị không hợp lệ, giá trị âm, thiếu một chiều kích thước, hoặc kết quả “đạt” không có người chịu trách nhiệm. Không dùng số 0 thay cho dữ liệu chưa đo vì điều đó có thể làm phương án không đạt trông như đạt.

## 10. Theo dõi hiệu quả mà không khuyến khích bỏ kiểm tra

Các chỉ số có ích khi định nghĩa đúng mẫu số và nguồn dữ liệu:

- **Tỷ lệ đạt kiểm tra lần đầu:** số kiện đạt ngay ở lần kiểm tra hợp lệ đầu tiên chia số kiện đã có lần kiểm tra hợp lệ đầu tiên trong phạm vi báo cáo. Không tính nhiều lần gửi lại cùng sự kiện thành nhiều lượt kiểm tra.
- **Tỷ lệ đóng lại:** số kiện có ít nhất một lần đóng lại chia số kiện đã hoàn thành đóng trong cùng tập theo dõi. Muốn đo khối lượng công việc thì báo riêng số phiên đóng lại, không trộn với số kiện.
- **Mức lệch khối lượng hoặc thể tích:** so kết quả sau đóng được xác nhận với dự kiến tương ứng, nêu đơn vị và quy tắc phân nhóm; không trộn kg với khối lượng tính cước.
- **Thời gian chờ ngoại lệ:** từ mốc bắt đầu chờ hợp lệ tới mốc xử lý xong, phân biệt chờ vật tư, chờ thông tin và chờ duyệt.
- **Tỷ lệ phát hiện không phù hợp sau bàn giao:** cần gắn điều kiện quan sát và mức đầy đủ của bằng chứng; chưa đủ cơ sở thì không gọi đó là tỷ lệ lỗi do đóng gói.
- **Vật tư thực dùng trên kiện hoặc nhóm hàng:** chỉ so sánh các nhóm tương đồng và quy cách tương đương, không thưởng việc giảm vật tư dưới yêu cầu.

Ví dụ, hai tổ có tỷ lệ đóng lại khác nhau không nhất thiết tổ thấp hơn làm tốt hơn. Tổ nhận nhiều kiện đóng sẵn với thông tin thiếu hoặc tổ kiểm tra kỹ có thể phát hiện nhiều ngoại lệ hơn. Cần xem cơ cấu hàng, luồng, điểm phát hiện và tỷ lệ bỏ sót trước khi kết luận.

Báo cáo phải truy về được hồ sơ kiện và phiên đóng, nhưng không nhất thiết hiển thị ảnh hoặc thông tin người nhận cho mọi người xem báo cáo tổng hợp. Quyền xem bằng chứng nên theo nhu cầu vận hành và chính sách lưu giữ đã xác lập.

## Lỗi thường gặp và cách sửa

1. **Chọn hộp chỉ theo thể tích cộng của hàng.** Các mặt hàng có hình dạng, cách xếp và yêu cầu bảo vệ khác nhau. Thể tích số học không chứng minh xếp được hoặc quy cách đạt. Dùng kết quả tính để gợi ý, sau đó áp quy cách và kiểm tra thực tế.
2. **Mọi đơn đều dùng một bao bì duy nhất.** Điều này che mất nhu cầu chia kiện và giao một phần. Cần quản lý thành phần của từng kiện và đối chiếu tổng về đơn.
3. **Dùng trạng thái “đã quét” thay cho “đạt đóng gói”.** Thiếu nội dung, vai trò và phiên kiểm tra sẽ cho phép đi tiếp dù chưa kiểm tra. Mỗi sự kiện phải có ngữ nghĩa nghiệp vụ.
4. **Ghi đè số cân hoặc kích thước cũ.** Không còn giải thích được vì sao cước thay đổi hoặc bên nào nhận kiện với thông tin nào. Lưu giá trị có hiệu lực và lịch sử điều chỉnh.
5. **Cho vật tư tương tự tự động thay thế.** Cảm nhận giống nhau không phải phê duyệt. Chỉ dùng tập thay thế đã được phép hoặc lối xin duyệt có thẩm quyền.
6. **Đóng lại đồng nghĩa tạo hàng mới.** Dẫn đến tăng số lượng tồn hoặc nhân đôi kiện trên bảng kê. Giữ định danh hoặc liên kết thay thế, đối chiếu bảo toàn thành phần.
7. **Tăng COD khi phát sinh cước.** Trộn tiền hàng phải thu với phí dịch vụ và gây lệch đối soát. Mỗi khoản cần đối tượng thanh toán, thỏa thuận và chứng từ riêng.
8. **Tự nhận đã kiểm tra phần không được quan sát.** Ví dụ chỉ xem bên ngoài kiện đóng sẵn nhưng đánh dấu mọi bước bên trong đạt. Phải biểu diễn phạm vi kiểm tra và chấp nhận theo đúng thẩm quyền.
9. **Giữ kết quả đạt vô thời hạn.** Mở lại kiện, thay bao bì hoặc đổi luồng có thể làm phát sinh kiểm tra mới. Xác định rõ sự kiện nào làm mất hiệu lực kết quả cũ.
10. **Báo cáo nhanh hơn nhờ bỏ thời gian chờ.** Giấu chờ vật tư hoặc chờ duyệt khiến điều phối không thấy nguy cơ trễ. Đo đúng nguyên nhân trước khi tối ưu.

## Bài thực hành

Các bài tập độc lập, không cộng số liệu với tình huống DH-236 hoặc với nhau. Các phương án vật tư được coi là đã có hồ sơ phê duyệt cho phạm vi nêu trong đề; người học không cần tự thiết kế quy cách kỹ thuật.

### Bài 1. Chọn phương án và đối chiếu đo sau đóng

**Đề bài.** Đơn A có 8 quyển sổ, mỗi quyển 0,30 kg. Luồng A chỉ cho dùng quy cách `SO-01` hoặc `SO-01B` cho tổ hợp hàng này. `SO-01` đóng 4 quyển mỗi kiện; bao bì và chèn 0,20 kg/kiện, kích thước ngoài 24 × 18 × 10 cm. Vật tư chính chỉ đủ cho một kiện. `SO-01B` là phương án thay thế đã duyệt, cũng đóng 4 quyển mỗi kiện; bao bì và chèn 0,35 kg/kiện, kích thước ngoài 26 × 20 × 12 cm. Nhân viên có quyền chọn hai phương án đã duyệt nhưng không có quyền phê duyệt vật tư mới. Một loại hộp khác có sẵn, nhỏ hơn, chưa có trong quy cách.

Hãy chọn phương án có thể thực hiện ngay nếu mọi kiểm tra thực tế đều đạt; tính số lượng, khối lượng cả kiện và tổng thể tích ngoài. Nêu dữ liệu phải lưu và lý do không được tự dùng loại hộp nhỏ hơn. Không tính cước.

### Bài 2. Kết quả ngoại tuyến đến sau lần đóng lại

**Đề bài.** Kiện B có phiên đóng số 1 lúc 09:00. Thiết bị T1 mất mạng và lưu nháp kết quả “đạt phiên 1” lúc 09:05. Quy trình chỉ cho ghi nháp khi ngoại tuyến. Lúc 09:10, trạm trực tuyến phát hiện phiên 1 dùng sai vật tư, ghi không đạt và yêu cầu đóng lại. Phiên 2 hoàn tất lúc 09:25, được kiểm tra đạt và máy chủ chấp nhận lúc 09:27. Chưa có bàn giao. Lúc 09:30, T1 gửi bản nháp 09:05 hai lần do thử gửi lại. Hai bản có cùng mã sự kiện.

Hãy xác định kết quả có hiệu lực, cách xử lý hai bản gửi lại và điều kiện để kiện sẵn sàng bàn giao. Nêu ít nhất bốn thông tin người xử lý tranh chấp cần nhìn thấy.

### Bài 3. Đóng lại, giao một phần và đối chiếu COD

**Đề bài.** Đơn C có hai kiện C1, C2. COD đã duyệt là 900.000 đồng, phân bổ C1 500.000 đồng và C2 400.000 đồng. C2 được đóng lại trước bàn giao vì bao bì cũ không đạt; số lượng hàng giữ nguyên. Phí đóng lại là 20.000 đồng, do người gửi trả riêng, không nằm trong COD. C1 giao thành công có bằng chứng và thực thu 500.000 đồng; C2 chưa giao. Hệ thống nhận lại cùng sự kiện giao C1 hai lần. Bảng kê thu hộ ghi phải nộp 500.000 đồng nhưng chứng từ nộp xác nhận mới nộp 480.000 đồng. Không có khoản khấu trừ được duyệt.

Hãy xác định trạng thái giao ở cấp đơn, COD đã thu, COD còn phải thu, tiền đã nộp và phần chênh cần xử lý. Nêu tại sao phí đóng lại và quét trùng không thể giải thích chênh lệch một cách tự động.

### Bài 4. Đổi luồng và kiểm soát hai ngoại lệ khác nhau

**Đề bài.** Đơn D có 6 quyển sổ, chia D1 và D2, mỗi kiện 3 quyển. Quy cách SO-D phiên bản 2 được duyệt cho tổ hợp 3 sổ trên luồng L1, không áp dụng L2. Quy cách SO-DX phiên bản 1 được duyệt cho cùng tổ hợp trên cả L1 và L2; vật tư đủ, nhưng phải được trưởng trạm cho phép chọn thay thế. Quy trình yêu cầu người kiểm tra khác người đóng. D1 đã đạt theo SO-D trên L1, sau đó điều phối đổi sang L2 trước bàn giao. D2 đang trên L2, dùng vật tư không nằm trong bất kỳ phương án đã duyệt nào và bị kiểm tra không đạt. Chưa kiện nào bàn giao; hàng và COD không thay đổi. Chưa có trưởng trạm duyệt, chưa ai đóng lại hoặc kiểm tra mới.

Một đề xuất muốn đánh dấu cả hai kiện sẵn sàng ngay vì cùng có 3 sổ và SO-DX còn vật tư. Hãy bác bỏ hoặc chấp nhận có căn cứ; lập bảng quyết định cho từng kiện từ hiện trạng đến điều kiện giải phóng, nêu dữ liệu và vai trò cần lưu. Viết ít nhất bốn tiêu chí Cho trước–Khi–Thì kiểm tra đổi luồng, quyền chọn thay thế, người kiểm tra độc lập và việc không nhân đôi hàng/COD.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. **Bài 1 — Chọn phương án và đối chiếu đo sau đóng.** Có thể đóng một kiện theo `SO-01` và một kiện theo `SO-01B`, mỗi kiện 4 quyển. Hàng mỗi kiện là `4 × 0,30 = 1,20 kg`; cả kiện lần lượt 1,40 kg và 1,55 kg. Tổng hàng 2,40 kg, tổng bao bì và chèn 0,55 kg, tổng cả hai kiện 2,95 kg. Thể tích ngoài lần lượt `4.320 cm³ = 4,320 lít` và `6.240 cm³ = 6,240 lít`; tổng 10,560 lít.

   Cần lưu thành phần từng kiện, quy cách và phiên bản, lý do chọn thay thế, vật tư thực, cân đo thực và kết quả kiểm tra. Không dùng hộp nhỏ hơn chỉ vì còn sẵn hoặc trông vừa. Nó chưa thuộc tập phương án được phép và nhân viên không có quyền duyệt mới. Nếu số đo sau đóng khác đề, phải dùng giá trị thực đã xác nhận và xem lại điều kiện đạt, không giữ nguyên số dự kiến để làm đẹp báo cáo.

2. **Bài 2 — Kết quả ngoại tuyến đến sau lần đóng lại.** Kết quả được chấp nhận của phiên 2 là kết quả đóng gói hiện hành, miễn không có thay đổi khác làm mất hiệu lực. Nháp phiên 1 không được ghi đè chỉ vì đến máy chủ lúc 09:30. Hệ thống xử lý như thông tin đến muộn của phiên cũ theo quy tắc, giữ truy vết; cùng mã sự kiện gửi lại không tạo thêm sự kiện nghiệp vụ, phiên đóng hoặc lần trừ vật tư.

   Người xử lý cần thấy mã kiện, mã phiên đóng, loại kết quả, thời điểm thao tác và tiếp nhận, trạng thái nháp hay đã chấp nhận, người hoặc thiết bị tạo, lý do không đạt của phiên 1 và liên kết sang phiên 2. Kiện chỉ sẵn sàng khi kết quả hiện hành đáp ứng cổng kiểm soát, dữ liệu nhận diện và những điều kiện giải phóng khác đủ. Ngay cả khi sẵn sàng, chưa được ghi bên nhận đã nhận trách nhiệm khi chưa thực hiện bàn giao.

3. **Bài 3 — Đóng lại, giao một phần và đối chiếu COD.** Đơn giao một phần: C1 đã giao, C2 chưa giao. COD thực thu được xác nhận là 500.000 đồng; còn phải thu 400.000 đồng khi giao phần còn lại theo chính sách. Phải nộp 500.000 đồng, đã nộp 480.000 đồng, thiếu nộp 20.000 đồng cần đối chiếu. Không đổi khoản thiếu nộp thành khoản khách chưa trả: khách đã trả đủ phần C1 theo dữ kiện.

   Phí đóng lại 20.000 đồng là nghĩa vụ riêng của người gửi; trùng con số không chứng minh được phép bù trừ vào tiền COD. Cần chứng từ và quy tắc cho phép mới xử lý khấu trừ; đề đã xác nhận không có. Hai bản của cùng sự kiện giao C1 không làm phát sinh thêm 500.000 đồng đã thu. Đóng lại C2 không tạo kiện có hàng thứ ba, không tạo lần giao mới và không tăng COD lên 920.000 đồng.

4. **Bài 4 — Đổi luồng và kiểm soát hai ngoại lệ khác nhau.** Bác bỏ đề xuất: vật tư có sẵn và đúng số sổ không chứng minh phương án hiện tại phù hợp, được phép chọn và đã thực hiện đạt.

   | Kiện | Hiện trạng và hành động chặn | Điều kiện tiếp tục đến giải phóng |
   |---|---|---|
   | D1 | Chuyển CẦN_ĐÁNH_GIÁ_LẠI khi sang L2; không dùng kết quả SO-D trên L1 làm căn cứ xuất | Trưởng trạm cho chọn SO-DX; thực hiện theo phương án mới, đo và kiểm tra lại; người khác người đóng xác nhận đạt; các cờ chặn khác được gỡ theo quyền |
   | D2 | Giữ KHÔNG_ĐẠT vì dùng vật tư ngoài danh sách; không sửa thành tên vật tư được duyệt | Trưởng trạm cho chọn SO-DX; đóng lại bằng vật tư thực đúng, tạo phiên mới liên kết phiên không đạt; đo và người kiểm tra độc lập xác nhận đạt |

   Lưu mã đơn/kiện, 3 sổ mỗi kiện, luồng cũ/mới, quy cách và phiên bản, nguyên nhân, phê duyệt, phiên đóng, vật tư thực, số đo có đơn vị, người đóng/kiểm tra, kết quả và bằng chứng. Chưa có số đo mới thì để chờ đo, không tự điền số dự kiến. Bảng nghiệm thu tối thiểu:

   | Mã | Cho trước | Khi | Thì |
   |---|---|---|---|
   | D-01 | D1 đạt SO-D trên L1 | Đổi sang L2 | Yêu cầu đánh giá lại, chặn giải phóng vì SO-D không áp dụng L2 |
   | D-02 | SO-DX hợp lệ nhưng chưa có phép của trưởng trạm | Nhân viên đóng chọn thay thế | Không chấp nhận lựa chọn; giữ chờ duyệt và ghi yêu cầu |
   | D-03 | Đã thực hiện SO-DX sau phê duyệt | Chính người đóng xác nhận kiểm tra đạt | Từ chối xác nhận do vi phạm tách vai trò, không giải phóng |
   | D-04 | D2 có phiên đóng lại, không thay hàng | Lưu kết quả mới hợp lệ | Giữ 3 sổ ở D2 và tổng 6 sổ; không tạo kiện có hàng thứ ba hoặc đổi COD |

   Cùng chuyển sang SO-DX nhưng lý do kiểm soát khác nhau: D1 đổi phạm vi luồng, D2 có sai vật tư thực. Phải giữ cả hai lý do để truy vết và tránh dùng duyệt thay thế như bằng chứng đã đóng lại đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một quy cách đã được duyệt chưa đủ để kết luận một kiện cụ thể đã đạt đóng gói?
2. Quét lại mã kiện tại một điểm bàn giao khác có luôn là sự kiện trùng cần loại bỏ không?
3. Thay bao bì nhưng giữ nguyên hàng có thể làm thay đổi những số đo nào, và vì sao không tự làm tăng COD?
4. Nếu chỉ được xem bên ngoài kiện đóng sẵn, có thể xác nhận luôn kiểm tra bên trong đạt không?
5. Vì sao không dùng thông điệp “đạt” đến máy chủ muộn nhất để quyết định kết quả đóng gói hiện hành?
6. Một kiện được xác nhận đạt đóng gói đã đủ để ghi bên vận chuyển nhận trách nhiệm hay chưa?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Quy cách và kết quả thực tế khác nhau.** Quy cách xác định phương án được phép cho hàng và luồng; kiện vẫn cần đối chiếu vật tư, hàng, số đo và kiểm tra ở phiên đóng có hiệu lực. Có tên quy cách không chứng minh người thao tác đã thực hiện đúng.
2. **Không.** Hai điểm bàn giao có thể tạo hai sự kiện thật khác nhau. Chỉ khử bản gửi lại của cùng sự kiện theo định danh và ngữ cảnh đã xác lập; dùng mỗi mã kiện làm khóa chống trùng sẽ mất lịch sử chuyển trách nhiệm.
3. **Khối lượng cả kiện và kích thước ngoài có thể đổi, kéo theo thể tích hoặc dữ liệu tính cước.** COD là nghĩa vụ thu hộ được thỏa thuận riêng; không tự cộng phí vật tư hay chênh cước vào COD nếu không có căn cứ thay đổi hợp lệ.
4. **Không.** Chỉ xác nhận phạm vi quan sát được và lưu hạn chế kiểm tra. Việc chấp nhận tiếp nhận theo điều kiện dịch vụ không đồng nghĩa đã chứng kiến các bước bên trong.
5. **Thời điểm nhận không xác định hiệu lực nghiệp vụ.** Thông điệp đó có thể thuộc phiên cũ, từng lưu nháp ngoại tuyến hoặc đã bị kết quả mới thay thế. Cần đối chiếu phiên, loại sự kiện, quyền xác nhận và lịch sử thay đổi.
6. **Chưa.** Đạt đóng gói mới qua một cổng kiểm soát. Chuyển trách nhiệm cần đúng kiện thực nhận, đối chiếu hai bên và bằng chứng bàn giao theo quy trình; không được suy từ một lượt quét tại cửa kho.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nhóm hàng, tổ hợp hàng và luồng áp dụng; dữ liệu thiếu dẫn tới chờ làm rõ, không mặc định đạt.
- [ ] Tách mã quy cách, phiên bản và phạm vi hiệu lực khỏi kết quả thực tế của từng phiên đóng.
- [ ] Đối chiếu thành phần từng kiện và tổng về đơn; đóng lại không nhân đôi số lượng hàng.
- [ ] Chỉ cho thay vật tư trong danh sách được duyệt hoặc qua đúng thẩm quyền; lưu vật tư thực dùng.
- [ ] Lưu khối lượng cả kiện và đủ ba kích thước ngoài có đơn vị sau lần đóng có hiệu lực; không dùng số 0 thay cho chưa đo.
- [ ] Chặn giải phóng khi kiểm tra không đạt, đổi luồng chưa đánh giá lại hoặc còn thiếu bằng chứng bắt buộc.
- [ ] Kiểm tra danh tính người đóng và người kiểm tra khi quy trình yêu cầu tách vai trò.
- [ ] Thử gửi lại cùng sự kiện và sự kiện phiên cũ đến muộn; xác nhận không trừ vật tư lặp hoặc khôi phục kết quả hết hiệu lực.
- [ ] Kiểm tra chế độ ngoại tuyến hiển thị đúng nháp/chờ đồng bộ, không giả ghi máy chủ đã chấp nhận hay đã bàn giao.
- [ ] Tách đạt đóng gói khỏi bàn giao và giao hàng; chỉ kết luận giao đủ khi đủ bằng chứng theo phạm vi hàng thực giao.
- [ ] Đối chiếu riêng COD phải thu, thực thu, phải nộp và đã nộp; không dùng phí đóng lại hay quét trùng để tự bù chênh lệch.

## Kết luận

Chọn bao bì trong logistics là chọn một phương án hợp lệ cho **hàng cụ thể, luồng cụ thể và điều kiện thực hiện cụ thể**, rồi chứng minh kết quả thực tế trước khi chuyển sang bước tiếp. Hồ sơ tốt nối được quy cách, phiên đóng, hàng thực, số đo, kiểm tra, nhãn và bàn giao; không dùng một dấu quét để thay cho cả chuỗi bằng chứng.

Ba điểm cần giữ khi đặc tả là: lọc phương án được phép trước khi tối ưu; mọi thay đổi có ảnh hưởng phải được đánh giá lại và truy vết; chi phí đóng gói, khối lượng tính cước, tình trạng giao và COD là các đối tượng liên quan nhưng không được tự ghi đè lẫn nhau. Nhờ đó, khi phải đóng lại, giao một phần hoặc đối chiếu tiền, hệ thống vẫn phản ánh đúng hàng ở đâu, ai giữ, đã giao gì và khoản tiền nào còn phải xử lý.

## Tài liệu tham khảo

1. [UPS — Packaging Tips](https://www.ups.com/vn/en/support/shipping-support/packaging-tips): Tra cứu các nhóm yêu cầu về hộp, vật liệu bảo vệ và nhãn của dịch vụ UPS để đối chiếu quy cách, không áp nguyên trạng cho mọi luồng.
2. [ISTA — Getting Started with Design & Testing](https://ista.org/getting_started_with_design.php): Tra cứu mối liên hệ giữa môi trường phân phối, mục tiêu đánh giá và hồ sơ kiểm chứng tính phù hợp của bao gói; việc xác lập chuyên môn thuộc bên có trách nhiệm.
3. [GS1 Việt Nam — Mã Công-ten-nơ vận chuyển theo Sê-ri (SSCC)](https://gs1.gov.vn/vi/standards/identify/sscc): Tra cứu định danh đơn vị logistics, liên kết thông tin vận tải và nguyên tắc duy trì mã; phân biệt với mã đơn, vận đơn và phiên đóng nội bộ.
