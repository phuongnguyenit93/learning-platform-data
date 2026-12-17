# Tiếp nhận hàng trả về kho và kiểm định để phân loại xử lý

> **Trọng tâm bài học:** Phân tích việc nhận kiện, đối chiếu hàng thực nhận và kiểm định để giao đúng lượng hàng cho từng luồng xử lý tại kho. **Nguyên tắc cốt lõi:** Nhận đủ kiện không chứng minh nhận đúng hàng; chỉ lượng đủ điều kiện, được duyệt và đã chuyển tồn hợp lệ mới trở thành tồn bán được.

## Mục tiêu học tập

- Phân biệt bằng chứng nhận kiện, đối chiếu hàng, kết quả kiểm định và quyết định xử lý.
- Lập bảng phân bổ hàng thực nhận theo mã, lượng, nhóm tình trạng, vị trí và người chịu trách nhiệm mà không bù trừ sai mã.
- Thiết kế điều kiện chuyển tồn khả dụng, giữ hàng và đóng từng cấp hồ sơ trả.
- Kiểm chứng quy tắc nhận một phần, quét trùng, sai thứ tự và nhận ngoại tuyến bằng tiêu chí nghiệm thu quan sát được.
- Đối chiếu kết quả kho với bằng chứng giao hàng và bảng kê COD mà không suy diễn đã thu hoặc đã hoàn tiền.

Một kiện trả đã được tài xế bàn giao cho kho chưa có nghĩa là khách đã trả đúng hàng, hàng đủ điều kiện bán lại hoặc khoản hoàn tiền đã được duyệt. Đây là bốn kết luận khác nhau, dựa trên bốn nhóm bằng chứng khác nhau: bàn giao vật lý, đối chiếu hàng bên trong, kiểm định tình trạng và quyết định theo chính sách.

Bài học tập trung vào cách phân tích nghiệp vụ tại cửa nhận hàng trả, khu kiểm định và điểm bàn giao sang luồng xử lý tiếp theo. Phạm vi là hàng tiêu dùng thông thường, không nguy hại, không sinh học và các luồng xử lý đã được doanh nghiệp cho phép. Các mã, ngưỡng và quy tắc minh họa dưới đây là giả định học tập, không phải chính sách mặc định áp dụng cho mọi kho.

## 1. Ranh giới của việc tiếp nhận và kiểm định

Đầu vào của quy trình gồm hàng vật lý được đưa về kho, thông tin vận chuyển hoàn, yêu cầu trả đã được chấp thuận nếu có, dữ liệu đơn gốc và chứng từ bàn giao. Đầu ra không chỉ là một trạng thái “đã trả”, mà phải trả lời được:

- Kho đang giữ những kiện và đơn vị hàng nào, ở vị trí nào?
- Hàng thực nhận có khớp mã hàng, biến thể, số lượng và phạm vi được trả không?
- Tình trạng thực tế là gì, bằng chứng nào hỗ trợ kết luận đó?
- Hàng được bán lại, chờ bổ sung, chờ xác minh hay chuyển sang luồng khác?
- Ai chịu trách nhiệm bước tiếp theo và còn điều kiện nào chưa được đáp ứng?

Không mở rộng bài học thành quy trình phê duyệt chính sách đổi trả, giải quyết tranh chấp hay hoàn tiền toàn diện. Tuy nhiên, BA phải làm rõ các điểm nối với những quy trình đó để kho không vô tình quyết định thay chủ thể có thẩm quyền.

### Bốn mốc không được gộp

| Mốc | Điều đã được xác nhận | Điều chưa được phép suy ra |
|---|---|---|
| Nhận bàn giao kiện | Kho nhận quyền giữ kiện theo biên bản, có thời điểm và người bàn giao | Bên trong đủ hàng hoặc hàng không hỏng |
| Kiểm đếm, nhận diện hàng | Có số lượng thực tế theo mã hàng, biến thể, đơn vị tính | Hàng đủ điều kiện bán lại hoặc yêu cầu trả được chấp nhận |
| Kiểm định và phân loại | Có kết luận tình trạng theo bộ tiêu chí, phiên bản và bằng chứng | Đã thực hiện di chuyển kho, thanh lý hay hoàn tiền |
| Thực hiện phương án đã duyệt | Có giao dịch, bàn giao hoặc xác nhận tương ứng với phương án | Toàn bộ hồ sơ trả đã đóng nếu còn dòng hàng hoặc chênh lệch chưa giải quyết |

Tách những mốc này giúp tránh hai lỗi vận hành lớn: hàng chưa kiểm định xuất hiện trong tồn bán được và bộ phận chăm sóc khách hàng thông báo hoàn tiền chỉ dựa trên một lần quét kiện.

## 2. Các đối tượng nghiệp vụ và quan hệ cần giữ nguyên

| Đối tượng | Ý nghĩa trong luồng trả | Điểm dễ nhầm |
|---|---|---|
| Đơn hàng gốc | Ghi nhận nhu cầu mua và các dòng hàng của khách | Một đơn có thể được giao qua nhiều vận đơn và không phải dòng nào cũng trả |
| Dòng đơn hàng | Mã hàng, biến thể, số lượng bán và thông tin cần đối chiếu | Không dùng tổng số món của đơn để kết luận một dòng đã được trả đủ |
| Kiện hàng | Đơn vị đóng gói vật lý được vận chuyển, quét và bàn giao | Một kiện có nhiều đơn vị hàng; nhận đủ kiện chưa chắc nhận đủ hàng |
| Vận đơn | Hồ sơ vận chuyển có mã riêng; vận đơn hoàn liên kết với luồng gốc | Vận đơn hoàn không được thay thế hoặc viết lại lịch sử vận đơn giao |
| Lần giao | Một lần thực hiện giao có kết quả và bằng chứng riêng | Thất bại một lần giao chưa đồng nghĩa với việc hàng đã về kho |
| Lần bàn giao hoàn | Sự kiện đổi bên giữ hàng trên tuyến hoàn, gồm cả bàn giao vào kho | Không phải một lần giao cho người mua và không dùng chung kết quả với lần giao gốc |
| Yêu cầu trả | Hồ sơ xác định phạm vi được trả, thường có mã RMA hoặc mã trả nội bộ | Có yêu cầu được duyệt không chứng minh hàng vật lý đã được nhận |
| Phiếu nhận hàng trả | Ghi nhận một lần kho nhận hàng thực tế | Một yêu cầu trả có thể có nhiều lần nhận và nhiều phiếu nhận |
| Dòng kiểm định | Kết quả trên một đơn vị hoặc một nhóm hàng đồng nhất được phép kiểm định chung | Một dòng yêu cầu có thể tách thành nhiều nhóm tình trạng |
| Quyết định xử lý | Phương án đã được người có quyền chấp thuận cho lượng hàng cụ thể | Không đồng nhất với kết quả quan sát hoặc nhận xét của nhân viên |

Nếu hàng có số sê-ri thì cần đối chiếu đến từng số sê-ri. Nếu hàng không quản lý sê-ri, vẫn phải giữ được mã hàng, biến thể, đơn vị tính và liên kết với lần nhận; không tự đặt độ chính xác truy vết mà kho không thể thu thập.

Một mô hình quan hệ đủ dùng cho phân tích:

```mermaid
flowchart TD
    O["Đơn hàng gốc"] --> OL["Dòng đơn hàng"]
    O --> F["Vận đơn giao"]
    F --> P["Kiện giao"]
    P --> A["Các lần giao"]
    F -->|Tham chiếu, không ghi đè| R["Yêu cầu trả"]
    R --> RL["Dòng hàng được trả"]
    R --> B["Vận đơn hoàn"]
    B --> RP["Kiện hoàn"]
    RP --> RC["Phiếu nhận hàng trả"]
    RC --> L["Dòng hàng thực nhận"]
    RL -->|Đối chiếu phạm vi và lượng| L
    L --> I["Nhóm kiểm định"]
    I --> D["Quyết định xử lý"]
    D --> H["Bàn giao và giao dịch tồn"]
```

Quan hệ thực tế có thể phức tạp hơn sơ đồ. Chẳng hạn, một kiện hoàn có thể liên quan nhiều yêu cầu trả nếu doanh nghiệp cho phép gom trả. Khi đó phải phân bổ từng dòng hàng cho đúng hồ sơ; không gán toàn bộ kiện cho hồ sơ đầu tiên quét được.

## 3. Vai trò và trách nhiệm ở từng điểm chuyển giao

Không nên chỉ hỏi “bộ phận nào xử lý hàng trả?”. Cần xác định ai có quyền xác nhận từng sự thật và ai có quyền quyết định từng hành động.

| Vai trò | Trách nhiệm chính | Giới hạn cần thể hiện trong yêu cầu |
|---|---|---|
| Bên vận chuyển hoàn | Bàn giao đúng kiện, bảng kê và thông tin bất thường quan sát được | Không tự xác nhận chất lượng bên trong thay kho |
| Nhân viên nhận hàng | Đối chiếu kiện, ghi nhận tình trạng bên ngoài, xác nhận số kiện nhận | Không đánh dấu hàng bán được chỉ vì mã kiện hợp lệ |
| Nhân viên kiểm đếm | Nhận diện hàng bên trong, đếm thực tế, ghi thiếu, thừa, sai mã | Không bù thiếu một mã bằng thừa mã khác |
| Nhân viên kiểm định | Đánh giá theo tiêu chí, lưu bằng chứng, đề xuất phân loại | Không tự thay tiêu chí để đóng nhanh hồ sơ |
| Quản lý hoặc người được ủy quyền | Duyệt ngoại lệ, phân loại cần duyệt, mở lại hoặc điều chỉnh kết luận | Quyền hạn phải gắn với loại quyết định, không phải quyền sửa lịch sử tùy ý |
| Quản lý tồn kho | Xác nhận vị trí, chuyển nhóm tồn và đối chiếu lượng thực tế | Chuyển vật lý và chuyển nhóm tồn phải khớp, không chỉ sửa màn hình |
| Chăm sóc khách hàng, đơn vị bán | Xử lý quyền lợi và trao đổi với khách theo kết luận được phép dùng | Không lấy ghi chú chưa xác minh làm quyết định cuối cùng |
| Kế toán, đối soát | Đối chiếu tiền đã thu, khoản được hoàn và giao dịch tiền | Nhận hàng trả không tự tạo bằng chứng đã thu hay đã hoàn COD |

Tại mỗi điểm bàn giao cần có bên giao, bên nhận, thời điểm, danh sách đối tượng, số lượng, vị trí đích và ngoại lệ. Một ảnh kiện không thay thế danh sách kiện; một danh sách có chữ ký cũng không tự chứng minh tình trạng từng sản phẩm bên trong.

## 4. Luồng vận hành từ cửa nhận đến phân loại

### 4.1. Chuẩn bị trước khi xe hoặc nhân viên hoàn tới

Kho có thể nhận danh sách dự kiến gồm vận đơn hoàn, mã kiện, số kiện dự kiến, yêu cầu trả liên quan và cửa nhận dự kiến. Danh sách này phục vụ chuẩn bị chỗ, người và thiết bị, không được ghi thành tồn đã nhận.

BA cần làm rõ trường hợp hàng không có báo trước, nhãn mờ, nhiều nhãn cũ hoặc không tìm được yêu cầu trả. Một luồng hợp lý là tiếp nhận theo diện chờ nhận diện bằng mã tạm có kiểm soát, thay vì ép nhân viên chọn một đơn bất kỳ để hoàn thành màn hình. Mã tạm phải được liên kết lại hoặc xử lý như ngoại lệ trước khi đóng hồ sơ; không được tạo hai bản ghi vật lý cho cùng một kiện khi tìm ra mã đúng.

### 4.2. Nhận bàn giao kiện tại cửa kho

Nhân viên đối chiếu bảng kê với từng kiện và ghi nhận tình trạng bên ngoài: bao bì nguyên trạng hay rách, dấu niêm phong nếu có, nhãn đọc được hay không, số kiện thực bàn giao. Khi phát hiện bất thường, ghi rõ phạm vi và bằng chứng tại thời điểm nhận, không diễn giải ngay thành lỗi của bên vận chuyển.

Nếu bảng kê có ba kiện nhưng chỉ hai kiện được đưa vào kho, chỉ xác nhận hai kiện thực nhận. Kiện còn lại tiếp tục là chênh lệch bàn giao và có người theo dõi. Không chọn “nhận đủ” rồi ghi chú thiếu ở trường văn bản tự do.

### 4.3. Đưa về vị trí chờ kiểm đếm hoặc kiểm định

Hàng trả cần được tách khỏi hàng sẵn sàng xuất. Vị trí có thể là ô chờ kiểm, khu chờ nhận diện hoặc vị trí giữ riêng cho ngoại lệ theo quy tắc của kho. Dù cách bố trí vật lý khác nhau, hệ thống phải biểu diễn được nhóm tồn chưa được phép phân bổ.

Nếu kho ghi nhận tồn vật lý ngay khi nhận, lượng đó thuộc nhóm chờ xử lý, không tăng tồn khả dụng để bán. Nếu kho chỉ ghi giao dịch tồn sau kiểm đếm, cần sổ theo dõi kiện đang giữ để không có khoảng trống trách nhiệm giữa cửa nhận và lúc mở kiện.

### 4.4. Mở kiện, kiểm đếm và nhận diện

Ghi riêng lượng khai báo, lượng được phép trả và lượng thực nhận. Kiểm tra mã hàng, màu, cỡ, phiên bản hoặc phụ kiện theo đặc tính cần quản lý. Không nhập tất cả hàng dưới tên mã trên phiếu trả khi nhãn thực tế cho thấy một mã khác.

Trường hợp một bộ gồm nhiều bộ phận cần có quy tắc đơn vị tính rõ ràng. “Một bộ thiếu một phụ kiện” khác với “nhận thiếu một bộ”. Phiếu phải giữ cả số bộ và tình trạng đủ thành phần, tránh ghi thành số lượng lẻ không có trong danh mục.

### 4.5. Kiểm định theo tiêu chí đã thống nhất

Nhân viên đánh giá đúng phạm vi được giao: đúng hàng, đầy đủ thành phần, ngoại quan, tính sử dụng phù hợp với loại hàng và điều kiện bao bì cần cho phương án tiếp theo. Với hàng tiêu dùng trong bài học, hoạt động kiểm định chỉ là các bước quan sát hoặc kiểm tra thông thường đã được kho cho phép.

Bộ tiêu chí phải xác định mức kiểm tra. Trong các ví dụ của bài, giả định kiểm từng đơn vị. Nếu doanh nghiệp dùng kiểm tra mẫu, BA phải làm rõ điều kiện áp dụng, cách chọn mẫu, xử lý mẫu không đạt và lượng hàng mà kết luận được phép đại diện; không tự suy một mẫu tốt thành toàn bộ lô tốt.

### 4.6. Duyệt và thực hiện phương án

Tách “đề xuất đưa về tồn bán được” khỏi “đã chuyển về tồn bán được”. Bước thực hiện cần lượng hàng, vị trí nguồn, vị trí đích, người thao tác và tham chiếu quyết định. Các phương án ảnh hưởng đến tài sản như thanh lý hoặc tiêu hủy chỉ được mở theo quy trình được phê duyệt; bài học không hướng dẫn cách thực hiện chúng.

### 4.7. Kết thúc phần việc của kho

Phiếu nhận chỉ được hoàn tất khi mọi đơn vị hàng thực nhận đã có vị trí và trách nhiệm tiếp theo rõ ràng. Yêu cầu trả chỉ đóng khi các lần nhận, lượng thiếu và ngoại lệ liên quan đã được xử lý theo quy tắc đóng hồ sơ.

Kho có thể hoàn tất kiểm đếm một lần nhận trong khi yêu cầu trả vẫn đang chờ kiện tiếp theo. Ngược lại, việc quyết định ngừng chờ hàng thiếu không cho phép xóa lượng thiếu khỏi lịch sử.

## 5. Thiết kế bộ tiêu chí kiểm định có thể dùng được

Một nhãn “hàng tốt” quá mơ hồ để nhân viên áp dụng nhất quán hoặc để đội kiểm thử nghiệm thu. Cần biến nhãn đó thành các điều kiện có thể quan sát, có cách lưu bằng chứng và có người xử lý khi chưa kết luận được.

| Nhóm tiêu chí | Câu hỏi kiểm tra | Dữ liệu nên ghi | Hướng xử lý khi chưa rõ |
|---|---|---|---|
| Nhận diện | Có đúng mã, biến thể và sê-ri nếu quản lý không? | Mã thực tế, mã kỳ vọng, ảnh nhãn hoặc tham chiếu | Giữ riêng, xác minh liên kết hồ sơ |
| Số lượng | Nhận bao nhiêu theo đúng đơn vị tính? | Lượng khai báo, thực nhận, đã đối chiếu, chênh lệch | Tạo ngoại lệ thiếu hoặc thừa, không bù trừ giữa mã |
| Thành phần | Có đủ chi tiết trong bộ và phụ kiện bắt buộc không? | Danh sách thành phần, phần thiếu, số bộ bị ảnh hưởng | Chờ bổ sung hoặc phương án được duyệt |
| Ngoại quan | Có dấu hỏng, bẩn hoặc biến dạng theo tiêu chí loại hàng không? | Mã lỗi, vị trí lỗi, lượng bị ảnh hưởng, ảnh | Chuyển kiểm tra thêm nếu bằng chứng chưa đủ |
| Tình trạng sử dụng | Có đáp ứng phép kiểm tra thông thường được cho phép không? | Hạng mục kiểm tra, kết quả, người kiểm | Không gán đạt khi bỏ qua hạng mục bắt buộc |
| Bao bì | Bao bì có đáp ứng điều kiện của phương án dự kiến không? | Tình trạng bao bì, nhu cầu đóng gói lại | Tách khỏi đánh giá chất lượng sản phẩm |
| Hạn chế xử lý | Có thuộc danh sách giữ hàng hoặc thu hồi đã được xác nhận không? | Mã lệnh giữ, phạm vi mã hoặc lô, người ban hành | Không đưa về tồn bán được khi lệnh còn hiệu lực |

Lý do khách trả, tình trạng quan sát tại kho và nguyên nhân trách nhiệm là ba dữ liệu khác nhau. Khách chọn “hàng hỏng”, kho có thể ghi “không quan sát thấy lỗi theo tiêu chí đã thực hiện”; điều này chưa đủ để kết luận khách khai sai. Tương tự, bao bì rách tại cửa nhận chưa đủ chứng minh sản phẩm hỏng trong chặng vận chuyển hoàn.

Khi tiêu chí thay đổi, cần lưu phiên bản áp dụng cho lần kiểm định. Kết quả cũ không tự biến thành kết quả theo tiêu chí mới. Nếu phải kiểm lại, tạo lần kiểm định mới có lý do và liên kết với kết quả trước.

## 6. Ma trận phân loại và thứ tự ưu tiên

Mỗi đơn vị hoặc nhóm hàng đồng nhất có thể có nhiều dấu hiệu. Vì vậy, ma trận phải xác định điều kiện chặn trước khi chọn phương án thuận lợi nhất.

| Tình trạng đã xác minh | Phân loại hoặc quyết định đề xuất | Điều kiện trước khi thực hiện | Trạng thái tồn tương ứng |
|---|---|---|---|
| Đúng hàng, đủ thành phần, đạt toàn bộ tiêu chí bán lại, không có lệnh giữ | Nhập lại tồn bán được | Người có quyền xác nhận, vị trí đích hợp lệ, không trùng giao dịch | Khả dụng sau khi hoàn tất chuyển nhóm tồn |
| Sản phẩm đạt nhưng cần thay bao bì được phép | Chờ đóng gói lại | Có công việc và tiêu chí kiểm tra sau đóng gói | Không khả dụng trong thời gian chờ |
| Thiếu phụ kiện hoặc chưa đủ kết quả kiểm tra | Chờ bổ sung hoặc kiểm tra thêm | Có người phụ trách, hạn xử lý theo thỏa thuận nội bộ | Giữ chờ xử lý |
| Hư hỏng đã ghi nhận, chưa rõ phương án hoặc trách nhiệm | Giữ chờ quyết định | Có bằng chứng và hồ sơ chuyển bên có thẩm quyền | Không khả dụng |
| Sai mã hàng, không xác định được hồ sơ hoặc lượng ngoài phạm vi được trả | Chờ xác minh ngoại lệ | Liên kết đúng hồ sơ hoặc có quyết định riêng cho hàng ngoài phạm vi | Giữ riêng, không tự nhập vào lượng được chấp nhận |
| Thuộc phạm vi lệnh giữ hoặc thu hồi đang hiệu lực | Giữ theo lệnh | Chỉ giải phóng khi có quyết định hợp lệ và đủ dấu vết | Bị chặn khỏi phân bổ và luồng xử lý trái lệnh |
| Đã có quyết định chuyển nhà cung cấp hoặc tuyến xử lý khác | Chờ bàn giao theo phương án | Đủ chứng từ, nơi nhận, lượng và quyền thực hiện | Không khả dụng; ghi giảm hoặc chuyển theo giao dịch thực tế |

Thứ tự kiểm tra minh họa là: lệnh giữ có hiệu lực → nhận diện và đối chiếu → đủ kết quả kiểm định → điều kiện của phương án → phê duyệt → thực hiện. Một sản phẩm ngoại quan tốt vẫn không được tái nhập bán nếu đang thuộc lệnh giữ. Một sản phẩm không hỏng vẫn phải chờ nếu chưa xác định được chủ sở hữu hoặc nguồn trả.

Không dùng điểm chất lượng tổng hợp để che mất điều kiện chặn. Ví dụ, đạt bốn trong năm tiêu chí không đủ để kết luận bán được nếu tiêu chí chưa đạt là nhận diện đúng mã hàng.

## 7. Trạng thái phải tách theo cấp và theo ý nghĩa

Một trường trạng thái duy nhất thường không diễn tả được hàng trả nhiều kiện, kiểm định từng phần và chờ đối soát tiền. Các nhóm trạng thái dưới đây là mô hình minh họa, cần điều chỉnh theo hệ thống thực tế.

| Cấp quản lý | Trạng thái minh họa | Sự kiện hoặc điều kiện chuyển |
|---|---|---|
| Kiện hoàn | Dự kiến → Đã nhận tại kho → Đã mở kiểm đếm | Bàn giao thực tế và xác nhận mở kiểm đếm có bằng chứng |
| Dòng hàng thực nhận | Chờ nhận diện → Đã đối chiếu hoặc Chờ xác minh | Xác định mã hàng và liên kết đúng dòng được trả |
| Nhóm kiểm định | Chờ kiểm → Đang kiểm → Đã có kết quả hoặc Cần kiểm lại | Hoàn thành hạng mục bắt buộc, đủ bằng chứng |
| Phương án xử lý | Chờ duyệt → Đã duyệt → Đang thực hiện → Đã bàn giao xong | Quyền phê duyệt và chứng từ thực hiện tương ứng |
| Yêu cầu trả | Chưa nhận → Nhận một phần → Đủ hàng hoặc Có chênh lệch → Đủ điều kiện đóng | Tổng hợp theo từng dòng, không chỉ theo số kiện |
| Đối soát tiền | Chưa đối chiếu → Chờ xác minh → Đã xác nhận theo nghiệp vụ tiền | Bằng chứng thu và hoàn tiền, không phải sự kiện quét kho |

“Có chênh lệch” có thể là cờ ngoại lệ cùng tồn tại với “nhận một phần”, thay vì một trạng thái loại trừ hoàn toàn trạng thái khác. BA cần chọn mô hình sao cho người vận hành nhìn thấy đồng thời tiến độ nhận và vấn đề đang mở.

### Các điều kiện bất biến

- Không có hàng khả dụng từ luồng trả nếu chưa đạt điều kiện kiểm định, giải phóng lệnh giữ nếu có và giao dịch chuyển tồn tương ứng.
- Một đơn vị hàng thực tế không được đồng thời nằm trong hai nhóm tồn có quyền phân bổ khác nhau.
- Lượng chấp nhận trả cho một dòng không vượt phạm vi được duyệt, trừ khi có quyết định bổ sung có thẩm quyền và được lưu riêng.
- Mọi lượng hàng đã nhận phải có vị trí và người hoặc bộ phận đang giữ trách nhiệm.
- Điều chỉnh kết quả không làm mất bản ghi ban đầu, người điều chỉnh và lý do.
- Hoàn tất một lần nhận không tự đóng mọi lần nhận khác của cùng yêu cầu trả.

## 8. Dữ liệu và bằng chứng cần cho mỗi kết luận

### Phiếu nhận hàng trả

Các trường tối thiểu cần cân nhắc gồm mã phiếu nhận, kho, vị trí nhận, vận đơn hoàn, danh sách kiện, mã yêu cầu trả nếu xác định được, bảng kê bàn giao, bên giao, người nhận, thời điểm thực tế và thời điểm hệ thống nhận dữ liệu.

Mỗi dòng hàng ghi mã kỳ vọng và mã thực tế, biến thể, số sê-ri hoặc lô nếu có quản lý, đơn vị tính, số lượng, nguồn kiện và ngoại lệ. Nếu chưa xác định được mã, dùng trạng thái chưa nhận diện với mô tả và mã tạm; không dùng một mã hàng bán chạy làm mã mặc định.

### Hồ sơ kiểm định

Cần liên kết được đến dòng thực nhận, lượng được kiểm, các hạng mục bắt buộc, kết quả quan sát, mã lỗi, lượng theo từng nhóm tình trạng, phiên bản tiêu chí, người kiểm, thời điểm, bằng chứng và kết luận đề xuất. Nếu hàng được tách nhóm sau kiểm, tổng lượng các nhóm phải bằng lượng được đưa vào lần kiểm đó, không tính hàng đang kiểm lại như một lần nhận mới.

Ảnh hoặc tài liệu cần gắn với đối tượng và mục đích cụ thể. Ảnh bao bì bên ngoài thuộc bằng chứng lúc nhận; ảnh lỗi sản phẩm thuộc kiểm định bên trong. Chỉ thu thập thông tin khách hàng cần thiết cho xử lý; không đưa địa chỉ hoặc số điện thoại lên bảng điều phối chung nếu mã hồ sơ đã đủ để nhận diện công việc.

### Nhật ký quét và lịch sử thay đổi

| Nhóm thông tin | Giá trị nghiệp vụ |
|---|---|
| Mã sự kiện và nguồn phát sinh | Nhận ra bản gửi lại, truy ra thiết bị hoặc điểm thao tác |
| Loại sự kiện | Phân biệt nhận kiện, chuyển vị trí, kiểm đếm, kiểm định và chuyển tồn |
| Đối tượng tác động | Xác định là kiện, dòng hàng, nhóm kiểm định hay giao dịch tồn |
| Thời điểm xảy ra và thời điểm tiếp nhận | Nhìn thấy chậm đồng bộ, phân biệt với thao tác xảy ra muộn |
| Người thao tác, kho, vị trí | Xác định trách nhiệm và đường đi vật lý |
| Tham chiếu nghiệp vụ | Liên kết yêu cầu trả, phiếu nhận, lần kiểm và quyết định |
| Kết quả xử lý sự kiện | Đã áp dụng, trùng, chờ tiền đề, xung đột hoặc bị từ chối kèm lý do |
| Tham chiếu sự kiện bị điều chỉnh | Giữ được bản gốc và tác động của bản điều chỉnh |

Không cần biến bài toán thành thiết kế hạ tầng công nghệ. BA chỉ cần quy định hành vi quan sát được: gửi lại không tăng tồn lần nữa, sự kiện đến muộn không làm mất kết quả hợp lệ và người vận hành có cách giải quyết xung đột.

## 9. Quét trùng, sai thứ tự và mất kết nối

### 9.1. Một kiện bị quét hai lần

Nếu nhân viên gửi lại cùng một sự kiện nhận kiện sau khi ứng dụng không phản hồi, hệ thống phải trả về kết quả đã ghi nhận thay vì tạo lần nhận thứ hai. Nếu một thiết bị khác quét cùng kiện tại cùng bước nhận, vẫn phải kiểm tra nghiệp vụ để không nhận trùng, dù mã sự kiện kỹ thuật khác nhau.

Không coi mọi lần quét cùng mã kiện là trùng. Một lần quét nhận ở cửa kho và một lần quét chuyển sang bàn kiểm là hai sự kiện hợp lệ khác loại. Cùng mã hàng trong kiện cũng có thể có nhiều đơn vị giống nhau; cần xác định cách đếm theo sê-ri, nhãn đơn vị hoặc số lượng xác nhận, không chặn đơn vị thứ hai chỉ vì SKU giống nhau.

### 9.2. Kết quả kiểm định đến trước sự kiện nhận

Ví dụ nhân viên đã nhận kiện ở thiết bị mất mạng, còn bàn kiểm đang trực tuyến. Hệ thống nhận kết quả kiểm định trước dữ liệu cửa nhận.

Quy tắc minh họa:

1. Giữ kết quả cùng nguồn, thời gian và đối tượng; chưa làm tăng tồn khả dụng.
2. Đánh dấu chờ xác nhận tiền đề nhận hàng, thay vì tự tạo một lần nhận để hợp thức hóa.
3. Khi sự kiện nhận tới, kiểm tra đúng kiện, lượng, kho và quan hệ với lần kiểm.
4. Nếu khớp, cho tiếp tục luồng; nếu không khớp, mở ngoại lệ cho người có quyền xác minh.

Không chỉ sắp xếp theo giờ trên thiết bị để quyết định trạng thái cuối cùng. Đồng hồ có thể lệch và sự kiện đến muộn có thể là thông tin bổ sung, không phải lệnh quay ngược trạng thái.

### 9.3. Nhận hàng khi mất kết nối

Cần chọn rõ doanh nghiệp có cho nhận ngoại tuyến hay không. Nếu cho phép, chứng từ tạm phải đủ để giữ chuỗi bàn giao: mã tạm duy nhất trong phạm vi được quản lý, bên giao nhận, kiện, lượng nếu đã kiểm, vị trí giữ và thời điểm. Sau khi kết nối lại, đối chiếu với hồ sơ chính thức trước khi giải phóng hàng bán được.

Nếu không cho phép ghi nhận ngoại tuyến, phải có quy trình giữ hàng và bàn giao tạm được phê duyệt. Không để nhân viên đặt hàng vào khu tồn bán vì không dùng được ứng dụng. Mất kết nối là vấn đề ghi nhận, không phải lý do bỏ qua trách nhiệm vật lý.

### 9.4. Đã chuyển tồn rồi mới phát hiện phân loại sai

Khóa lượng còn giữ được khỏi phân bổ theo quyền cho phép, ghi nhận ngoại lệ và thực hiện giao dịch điều chỉnh có tham chiếu. Không sửa trực tiếp phiếu cũ thành “chưa kiểm” để số liệu trông như chưa từng chuyển tồn.

Nếu một phần đã được phân bổ hoặc xuất đi, hồ sơ phải chỉ rõ phần còn trong kho và phần cần chuyển sang quy trình xử lý liên quan. Không xác nhận đã thu hồi đủ chỉ từ thao tác chặn lượng tồn còn lại.

## 10. Đối chiếu bằng chứng giao hàng và COD tại điểm nối

Đối với hàng hoàn sau giao không thành công, bằng chứng lần giao và quyết định chuyển hoàn giúp giải thích vì sao hàng quay lại. Đối với hàng khách trả sau khi đã nhận, bằng chứng giao hàng giúp đối chiếu phần đã giao, biến thể và số lượng liên quan.

Khi một đơn đã giao một phần, kho không được giả định toàn bộ đơn đã từng đến tay khách. Cần nối từng dòng và lượng trả với phần đã giao hoặc phần chưa giao bị hoàn. Hai nguồn này có thể dùng chung cửa nhận nhưng khác căn cứ giải quyết tiền.

Bảng kê COD và xác nhận đối soát thể hiện tiền thực thu, khoản đã nộp và chênh lệch còn mở. Giá trị in trên vận đơn không tự chứng minh đã thu tiền. Kết luận “hàng đạt điều kiện xử lý trả” cũng không tự chứng minh đã hoàn tiền.

Ví dụ độc lập: một dòng hàng được duyệt trả và kho đã xác nhận đủ lượng, nhưng bảng kê COD đang có chênh lệch chưa xác minh. Hệ thống vẫn lưu kết quả kiểm định đã có, đồng thời chuyển hồ sơ tiền sang trạng thái chờ xác minh theo chính sách. Không sửa tình trạng sản phẩm thành “không đạt” để chặn hoàn tiền, cũng không tự đánh dấu đã hoàn COD để đóng hồ sơ kho.

BA cần chốt ba điểm nối:

- Kho gửi kết quả nào để bộ phận tiền có thể bắt đầu xử lý và kết quả đó có phải quyết định chấp nhận trả cuối cùng không?
- Thiếu bằng chứng tiền có chặn phương án xử lý vật lý nào hay chỉ chặn bước tài chính?
- Ai được giải quyết xung đột giữa lượng giao, lượng trả và tiền đã thu; bằng chứng nào bắt buộc trước khi đóng?

## 11. Sản phẩm mẫu: đủ kiện nhưng không khớp hàng

### Dữ kiện

Kho tiếp nhận yêu cầu trả `RET-091`, liên kết đơn gốc `ORD-451` và vận đơn giao `WB-662`. Yêu cầu đã được duyệt trả:

| Dòng | Mã hàng | Diễn giải | Lượng được trả | Đơn vị |
|---|---|---|---:|---|
| 1 | HOP-XANH | Hộp đựng màu xanh | 4 | chiếc |
| 2 | TUI-VAI | Túi vải, phải đủ quai theo tiêu chí của bài | 2 | chiếc |

Vận đơn hoàn `RWB-088` có hai kiện `RK-01`, `RK-02`. Nhân viên nhận đủ hai kiện theo bảng kê và không thấy rách bên ngoài. Bài tập giả định kiểm từng đơn vị; chỉ hàng đúng mã, đủ thành phần, đạt kiểm định và không có lệnh giữ mới được chuyển bán lại sau xác nhận đúng thẩm quyền.

Kết quả mở kiện:

| Kiện | Hàng thực tế | Số lượng | Kết quả quan sát |
|---|---|---:|---|
| RK-01 | HOP-XANH | 2 | Đạt toàn bộ tiêu chí bán lại |
| RK-01 | HOP-XANH | 1 | Hỏng phần nắp, chờ quyết định xử lý |
| RK-01 | TUI-VAI | 1 | Đạt toàn bộ tiêu chí bán lại |
| RK-02 | HOP-DO | 1 | Hộp màu đỏ, không nằm trong phạm vi được duyệt trả |
| RK-02 | TUI-VAI | 1 | Thiếu một quai, chờ quyết định xử lý |

Thiết bị cửa nhận gửi hai lần cùng sự kiện nhận `RK-01` do mất phản hồi. Dữ liệu nhận `RK-02` bị chậm đồng bộ; kết quả kiểm định của hàng trong kiện này tới hệ thống trước. Chưa có quyết định bổ sung cho mã hàng ngoài phạm vi và chưa có quyết định giải quyết lượng thiếu.

### Đầu ra cần thiết của hồ sơ

1. Tính lượng thực nhận, lượng khớp yêu cầu trả theo từng mã và các chênh lệch.
2. Phân bổ hàng thực nhận vào các nhóm xử lý, không để một chiếc nằm trong hai nhóm.
3. Xác định trạng thái ở cấp kiện, dòng yêu cầu và toàn bộ yêu cầu trả sau khi đã đồng bộ đủ dữ liệu.
4. Nêu tác động của quét trùng và cập nhật sai thứ tự đến tồn khả dụng.
5. Xác định thông tin kho được chuyển cho bộ phận tiền và thông tin chưa được phép khẳng định.

### Sản phẩm đầu ra đã hoàn chỉnh

1. **Kiểm đếm:** có sáu chiếc thực nhận trong hai kiện: ba `HOP-XANH`, một `HOP-DO` và hai `TUI-VAI`. So với phạm vi được duyệt, có năm chiếc đúng mã. Dòng `HOP-XANH` thiếu một chiếc; `HOP-DO` có một chiếc ngoài phạm vi. Hai chênh lệch này phải cùng được giữ, không bù thành “đủ sáu chiếc”.

2. **Phân nhóm:** hai `HOP-XANH` và một `TUI-VAI` đáp ứng tiêu chí bán lại, tổng ba chiếc. Một `HOP-XANH` chờ xử lý hỏng; một `TUI-VAI` chờ xử lý thiếu thành phần; một `HOP-DO` chờ xác minh ngoài phạm vi. Tổng các nhóm là `3 + 1 + 1 + 1 = 6`, đúng bằng lượng vật lý thực nhận. Nhóm đạt tiêu chí chỉ trở thành khả dụng sau khi xác nhận và chuyển tồn thành công.

3. **Trạng thái:** hai kiện đã nhận và đã mở kiểm đếm. Dòng `HOP-XANH` còn thiếu một chiếc so với được phép trả; dòng `TUI-VAI` nhận đủ lượng nhưng có một chiếc chưa đủ điều kiện bán lại. Toàn bộ yêu cầu có chênh lệch chưa giải quyết, chưa đủ điều kiện đóng theo giả định bài. “Đủ số kiện” không thay cho “đủ hàng được trả”; “đủ lượng” cũng không thay cho “đạt kiểm định”.

4. **Sự kiện:** lần gửi lại nhận `RK-01` không tạo kiện hoặc giao dịch tồn thứ hai. Kết quả kiểm định từ `RK-02` được giữ chờ đối chiếu, không giải phóng tồn trước khi có tiền đề hợp lệ. Sau khi dữ liệu nhận tới và khớp, luồng tiếp tục trên cùng hồ sơ, không nhận thêm kiện mới.

5. **Điểm nối tài chính:** kho có thể cung cấp lượng đã nhận, lượng đúng mã, lượng đạt hoặc chưa đạt tiêu chí và các ngoại lệ. Chưa đủ căn cứ để khẳng định khách đã được chấp nhận hoàn cho cả sáu chiếc, số tiền đã thu là bao nhiêu hoặc tiền đã được hoàn. Các kết luận đó cần chính sách, quyết định và bằng chứng tiền tương ứng.

### Bàn giao cuối lượt: từ kết luận tới hành động có bằng chứng

Để hoàn chỉnh sản phẩm mẫu, bổ sung giả định riêng cho bước thực hiện: sau khi đồng bộ đủ và xác nhận không có lệnh giữ đối với ba chiếc đạt, người có thẩm quyền duyệt quyết định `QD-091-01`. Kho hoàn tất giao dịch `CT-091-01` đưa đúng ba chiếc này từ khu chờ kiểm về `BAN-01`. Ba chiếc còn lại chưa được duyệt xử lý tiếp và vẫn không khả dụng.

| Nhóm đầu ra | Lượng | Vị trí sau bàn giao | Trách nhiệm và bằng chứng cần giữ |
|---|---:|---|---|
| HOP-XANH đạt tiêu chí | 2 chiếc | BAN-01, khả dụng | Quản lý tồn kho xác nhận lượng, vị trí và CT-091-01, tham chiếu QD-091-01 |
| TUI-VAI đạt tiêu chí | 1 chiếc | BAN-01, khả dụng | Quản lý tồn kho xác nhận cùng giao dịch, tách rõ dòng mã hàng |
| HOP-XANH hỏng nắp | 1 chiếc | LOI-01, không khả dụng | Điều phối hàng trả nhận việc chờ quyết định, giữ ảnh lỗi và phiên bản tiêu chí |
| TUI-VAI thiếu quai | 1 chiếc | CHO-01, không khả dụng | Điều phối hàng trả nhận việc xác minh phương án, giữ kết quả thiếu thành phần |
| HOP-DO ngoài phạm vi | 1 chiếc | NGOAI-01, không khả dụng | Nhóm xác minh hàng trả nhận ngoại lệ, giữ liên kết RK-02 và mã thực tế |
| HOP-XANH còn thiếu | 1 chiếc chưa nhận | Không tạo vị trí hay tồn vật lý | Nhóm xác minh hàng trả theo dõi lượng thiếu của RET-091, không bù bằng HOP-DO |

Phiếu nhận hoàn tất phần kiểm đếm và bàn giao trách nhiệm cho sáu chiếc thực nhận; bảng tổng hợp tồn sau lượt là ba chiếc khả dụng, ba chiếc giữ chờ. `RET-091` vẫn mở vì thiếu một `HOP-XANH` và còn ngoại lệ; các quyết định về tiền chưa được kết luận. Đây là điểm kết thúc hợp lệ của một lượt tiếp nhận, không phải tuyên bố đã giải quyết xong toàn bộ yêu cầu trả.

Ba lựa chọn thiết kế quan trọng:

1. **Phân bổ theo mã và nhóm đồng nhất:** giữ riêng thiếu một hộp xanh với thừa một hộp đỏ, vì tổng sáu chiếc không chứng minh đúng sáu chiếc được phép trả.
2. **Tách kết quả khỏi thực hiện:** ba chiếc đạt chỉ tăng tồn khả dụng sau QD-091-01 và CT-091-01, để không biến đề xuất kiểm định thành giao dịch kho tự động.
3. **Chốt trách nhiệm ở mỗi nhánh:** hàng chờ, hàng ngoài phạm vi và lượng chưa nhận đều có chủ thể tiếp tục xử lý; việc hoàn tất một phiếu không làm mất các ngoại lệ ở cấp yêu cầu.

Nhánh biên đã xử lý là dữ liệu RK-02 đến sai thứ tự và bản gửi lại RK-01: chỉ đối chiếu trên hồ sơ gốc, không tạo phiếu nhận hoặc tồn thứ hai. Nếu dữ liệu RK-02 đến nhưng không khớp lượng hay kho, giữ kết quả kiểm định ở diện xung đột và giao nhóm xác minh; không tự chuyển hàng về BAN-01.

## 12. Viết quy tắc và tiêu chí nghiệm thu từ nghiệp vụ

Một yêu cầu tốt chỉ rõ đối tượng, điều kiện, hành vi được phép, tác động tồn và cách xử lý khi không thỏa. Không nên chỉ ghi “hỗ trợ nhận hàng trả và phân loại tốt, lỗi”.

| Mã | Quy tắc cần có | Lý do vận hành |
|---|---|---|
| R01 | Mỗi lần nhận ghi lượng thực nhận, không tự lấy lượng dự kiến làm kết quả | Tránh nhận khống và bỏ sót thiếu kiện |
| R02 | Đối chiếu lượng theo mã, biến thể và đơn vị tính; giữ riêng hàng ngoài phạm vi | Tránh bù thiếu, thừa giữa hàng khác nhau |
| R03 | Hàng chờ nhận diện, chờ kiểm hoặc bị giữ không được phân bổ để xuất | Bảo vệ độ tin cậy của tồn khả dụng |
| R04 | Nhóm kiểm định phải bao phủ lượng đã kiểm, không trùng lượng | Tránh một hàng vừa bán được vừa chờ xử lý |
| R05 | Gửi lại sự kiện hoặc quét nhận trùng không làm tăng lượng nhận hay tồn | Phù hợp môi trường thao tác lặp và kết nối chập chờn |
| R06 | Cập nhật thiếu tiền đề được giữ chờ hoặc chuyển ngoại lệ có kiểm soát | Không tạo lịch sử giả để hợp thức hóa thứ tự |
| R07 | Điều chỉnh cần quyền, lý do và tham chiếu bản gốc | Giữ được căn cứ trách nhiệm |
| R08 | Đóng hồ sơ cần xử lý hết lượng còn chờ và chênh lệch theo quy định | Không làm biến mất việc chưa xong |

### Một số tiêu chí nghiệm thu có thể quan sát

**Nhận nhiều đợt:** Cho một yêu cầu được trả bốn chiếc, khi lần đầu chỉ nhận hai chiếc đúng mã, thì hệ thống ghi hai chiếc thực nhận và hai chiếc còn chờ; không ghi đã nhận đủ hoặc tạo tồn cho phần còn lại. Lần nhận sau phải liên kết cùng yêu cầu nhưng có phiếu nhận riêng.

**Nhận sai biến thể:** Cho yêu cầu trả hộp xanh, khi nhân viên xác định một hộp đỏ trong kiện, thì hệ thống ghi mã thực tế và mở ngoại lệ ngoài phạm vi; không tăng lượng đã nhận đúng của hộp xanh. Hộp đỏ vẫn phải có vị trí giữ và chủ thể chịu trách nhiệm.

**Quét trùng:** Cho kiện đã được nhận một lần, khi gửi lại cùng sự kiện hoặc quét lại tại cùng bước nhận trên thiết bị khác, thì hệ thống thông báo tình trạng đã nhận và giữ nguyên lượng nhận. Nhật ký phải phân biệt bản gửi lại với sự kiện chuyển vị trí hợp lệ.

**Kiểm định từng phần:** Cho ba chiếc cùng mã đã nhận, khi hai chiếc đạt và một chiếc hỏng, thì hệ thống cho lưu hai nhóm với tổng ba chiếc. Không chấp nhận lưu hai chiếc đạt và hai chiếc hỏng cho cùng lượng ba chiếc.

**Mất kết nối:** Cho kho được phép nhận ngoại tuyến, khi ghi nhận kiện bằng chứng từ tạm, thì kiện phải có người giữ và vị trí tạm. Khi đồng bộ, hệ thống đối chiếu bản tạm với hồ sơ chính thức và không nhân đôi; hàng vẫn chưa được phân bổ khi còn thiếu điều kiện bắt buộc.

**Sai thứ tự:** Cho kết quả kiểm định tới trước sự kiện nhận, khi chưa xác minh được tiền đề nhận hợp lệ, thì kết quả ở trạng thái chờ và tồn khả dụng không tăng. Khi sự kiện nhận khớp tới, hệ thống nối đúng hồ sơ và tiếp tục xử lý, không tạo thêm một lần nhận.

**Lệnh giữ:** Cho một đơn vị đang thuộc lệnh giữ có hiệu lực, khi nhân viên lưu kết quả ngoại quan đạt, thì hệ thống vẫn chặn chuyển bán được. Kết quả ngoại quan được giữ nguyên, còn lý do chặn là lệnh giữ, không phải lỗi chất lượng bịa thêm.

**Lệch COD:** Cho hàng đã kiểm xong nhưng bảng kê COD còn chênh lệch, khi kho hoàn tất phần kiểm định, thì kết quả vật lý không bị đổi. Bước tài chính hiển thị việc còn chờ và người xử lý theo quy tắc đã thống nhất; không tự ghi đã hoàn tiền.

**Sửa kết luận:** Cho một kết quả đã dùng để chuyển tồn, khi người có quyền phát hiện kết luận sai, thì cần hồ sơ điều chỉnh và giao dịch tương ứng. Người không có quyền không thể xóa lịch sử hoặc sửa trực tiếp lượng tồn để bỏ qua quy trình.

## 13. Hàng đợi và chỉ số giúp phát hiện chỗ tắc

Màn hình vận hành cần cho thấy công việc phải làm, không chỉ tổng số yêu cầu trả. Các hàng đợi hữu ích gồm: kiện đã nhận chưa mở, hàng chưa nhận diện, hàng chờ kiểm, hàng đã kiểm chờ duyệt, hàng đã duyệt chưa chuyển vị trí, ngoại lệ quá hạn và lệnh giữ còn hiệu lực.

Mỗi hàng đợi cần có lượng, tuổi chờ, vị trí, người hoặc bộ phận tiếp nhận, hành động tiếp theo và lý do chưa đi tiếp. Hạn xử lý phải lấy từ thỏa thuận vận hành; không tự đặt một hạn chung cho mọi loại hàng.

| Chỉ số | Cách xác định để không gây hiểu nhầm |
|---|---|
| Thời gian từ nhận đến kiểm định xong | Từ thời điểm nhận thực tế đến khi đủ kết quả bắt buộc; tách theo lần nhận hoặc nhóm hàng, nêu rõ đơn vị đo |
| Thời gian ghi nhận chậm | Khoảng giữa sự kiện thực tế và lúc hệ thống tiếp nhận, theo dõi riêng với thời gian hàng chờ xử lý |
| Tỷ lệ hàng đúng phạm vi | Lượng đúng mã và đối chiếu được chia lượng thực nhận, dùng cùng đơn vị tính |
| Tỷ lệ đủ điều kiện bán lại | Lượng đạt điều kiện chia lượng đã hoàn tất kiểm định trong phạm vi báo cáo; không lấy lượng yêu cầu làm mẫu số |
| Chênh lệch thiếu và ngoài phạm vi | Báo riêng theo mã hàng và lần nhận, không lấy thừa trừ thiếu toàn kho |
| Hàng đã duyệt nhưng chưa thực hiện | Lượng và tuổi chờ từ quyết định tới bàn giao hoặc chuyển tồn hoàn tất |
| Tỷ lệ điều chỉnh sau kiểm | Số lần kiểm hoặc nhóm hàng có điều chỉnh chia tổng cùng loại đối tượng, tránh đếm lặp các bản gửi lại |

Không dùng tổng số lần quét làm số hàng xử lý. Quét nhiều có thể do gửi lại, tra cứu hoặc chuyển vị trí. Không đánh giá nhóm kiểm định chỉ bằng tốc độ nếu điều đó khiến họ bỏ bằng chứng hoặc đưa hàng chưa rõ vào tồn bán được.

## 14. Các câu hỏi cần chốt trước khi bàn giao yêu cầu

BA nên đi cùng một kiện và một dòng hàng từ cửa nhận tới vị trí cuối, dùng hồ sơ cụ thể để xác nhận các điểm sau:

- Khi nhãn không đọc được hoặc không có yêu cầu trả, kho có nhận giữ không, dùng mã gì và ai phải xác minh?
- Điều gì là bằng chứng đủ để xác nhận số kiện, số hàng và tình trạng tại từng lần bàn giao?
- Phạm vi được trả có phân biệt hàng giao thành công, giao một phần và hàng chuyển hoàn chưa giao không?
- Tiêu chí nào bắt buộc theo từng loại hàng; ai quản lý phiên bản và ai có quyền kết luận chưa đủ thông tin?
- Một dòng hàng được tách nhiều nhóm tình trạng bằng cách nào mà vẫn giữ tổng lượng và vị trí?
- Ai được duyệt đưa về tồn bán được, xử lý ngoài phạm vi, kiểm lại hoặc điều chỉnh sau chuyển tồn?
- Khi sự kiện đến muộn, quét trùng hoặc mất kết nối, đâu là phần đã xác nhận và đâu là phần còn tạm giữ?
- Lệnh giữ hoặc thu hồi nào được dùng làm căn cứ, chặn những bước nào và ai được giải phóng?
- Kho gửi tín hiệu gì cho chăm sóc khách hàng và kế toán; những dữ kiện nào chưa đủ để hứa hoàn tiền?
- Khi đóng hồ sơ còn hàng thiếu, hàng chưa nhận diện hoặc việc tài chính chưa xong, có được đóng riêng từng phần không và dấu vết còn ở đâu?

Trọng tâm của tiếp nhận hàng trả không phải đưa mọi thứ thật nhanh về một nhãn “đã hoàn”. Đó là giữ đúng sự thật qua từng bước: đã nhận gì, đã kiểm gì, được phép xử lý thế nào và ai đang giữ trách nhiệm. Khi những ranh giới này rõ, kho có thể nhận một phần, xử lý ngoại lệ và đối soát lại mà không làm sai tồn hoặc che mất việc chưa hoàn thành.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Nhận đủ hai kiện nên ghi nhận đủ toàn bộ dòng hàng | Lấy đơn vị kiện thay cho đơn vị hàng, che mất thiếu hoặc sai mã bên trong | Sai: nhận đủ kiện → đủ hàng. Đúng: xác nhận kiện trước, sau đó đối chiếu từng mã, biến thể và lượng thực nhận |
| Ghi hộp đỏ vào lượng trả của hộp xanh vì tổng số chiếc bằng nhau | Bù trừ sai mã làm đóng nhầm yêu cầu và sai tồn từng biến thể | Ghi mã thực tế, giữ riêng hàng ngoài phạm vi và ngoại lệ thiếu của mã kỳ vọng; chỉ sửa phạm vi bằng quyết định có quyền |
| Chuyển hàng kiểm đạt vào tồn bán khi chưa duyệt hoặc còn lệnh giữ | Gộp kết quả quan sát với quyền giải phóng, có thể xuất nhầm hàng bị chặn | Kiểm đủ tiêu chí, lệnh giữ, quyền duyệt và giao dịch chuyển tồn; thiếu điều kiện nào thì giữ không khả dụng với lý do tương ứng |
| Gửi lại một lần quét nhận tạo thêm phiếu hoặc tăng lượng nhận | Chỉ đếm bản tin hoặc chỉ kiểm mã sự kiện, bỏ qua trùng ở cấp kiện và bước nhận | Trả kết quả cũ cho bản gửi lại; chặn nhận trùng cùng kiện tại cùng bước kể cả từ thiết bị khác, nhưng vẫn cho ghi sự kiện chuyển vị trí hợp lệ |
| Kiểm định đến trước nên tự tạo nhận hàng hoặc xóa kết quả kiểm | Ép dữ liệu về thứ tự đến mạng, dẫn đến lịch sử giả hoặc mất bằng chứng | Giữ kết quả ở trạng thái chờ tiền đề, đối chiếu kiện, lượng, kho và lần nhận khi dữ liệu tới; không tăng khả dụng trong lúc chờ |
| Ghi đã hoàn tiền chỉ vì kho nhận và kiểm đủ hàng | Dùng bằng chứng vật lý thay cho bằng chứng tiền, đóng nhầm chênh lệch COD | Chuyển kết quả kho cùng phạm vi được xác nhận sang đối soát; khoản thu, khoản hoàn và chênh lệch phải có bảng kê hoặc xác nhận tiền riêng |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với RET-091. Mọi hàng hóa là đồ tiêu dùng thông thường; mọi ngưỡng, mã và quyền phê duyệt nêu trong đề chỉ là giả định học tập.

1. **Nhận một phần và phân nhóm cơ bản.** `RET-A` được trả 5 hộp `HOP-TRANG`, dự kiến hai kiện `A1`, `A2`. Chỉ A1 tới kho, có 3 hộp đúng mã: 2 đạt mọi tiêu chí, 1 hỏng nắp. Không có lệnh giữ; chưa có quyết định hay giao dịch chuyển tồn. Lập bảng lượng theo nhóm, lượng còn thiếu, trạng thái từng kiện và mức tăng tồn khả dụng. Nêu hồ sơ nào chưa được đóng và vì sao.
2. **Phân loại có điều kiện chặn.** `RET-B` đã nhận 4 túi vải đúng mã `TUI-NHO`, kiểm từng chiếc: 2 chiếc đủ quai và đạt mọi tiêu chí; 1 chiếc thiếu quai; 1 chiếc ngoại quan đạt nhưng thuộc lệnh giữ `HOLD-B` còn hiệu lực. Người có quyền chỉ duyệt và kho đã chuyển tồn đúng 2 chiếc đạt không bị giữ. Đề xuất bảng phân nhóm với lượng, trạng thái tồn, bằng chứng và vai trò nhận việc. Viết một tiêu chí Given–When–Then cho chiếc đang bị giữ và nêu tổng lượng khả dụng.
3. **Nhật ký lệch thứ tự và ngoại tuyến.** Kho cho phép nhận ngoại tuyến. Kiện `C1` chứa 2 hộp đúng phạm vi, không có lệnh giữ. Theo thứ tự hệ thống tiếp nhận: sự kiện `K1` báo kiểm cả 2 hộp đạt; `N1` báo đã nhận C1, kèm biên bản ngoại tuyến đủ người, vị trí, thời điểm; bản gửi lại N1; `N2` từ thiết bị khác cũng báo nhận cùng C1 tại cùng bước; `V1` chuyển C1 sang bàn kiểm. Chưa có quyết định và chuyển tồn bán được. Lập kết quả cho từng sự kiện, số kiện và lượng vật lý được xác nhận, mức tăng khả dụng. Chỉ rõ dữ liệu tối thiểu cần dùng để nối K1 với N1 và vì sao V1 không bị chặn như nhận trùng.
4. **Thiết kế nghiệm thu kho và điểm nối tiền.** Đơn `ORD-D` có 6 hộp cùng mã, giá trị COD giả định 100.000 đồng/chiếc, không có phí hay chiết khấu. Bằng chứng giao hàng xác nhận giao thành công 4 chiếc, 2 chiếc chưa giao chuyển hoàn. Bảng kê COD theo cùng phạm vi ghi thu 350.000 đồng và đã nộp 350.000 đồng; nghiệp vụ yêu cầu đối soát lượng đã giao với tiền thực thu. Khách sau đó được duyệt trả 1 trong 4 chiếc đã giao. Kho nhận một kiện gom có 2 chiếc chuyển hoàn chưa giao và 1 chiếc khách trả; đối chiếu đúng từng nguồn, cả 3 chiếc kiểm đạt, không bị giữ nhưng chưa duyệt hay chuyển tồn. Lập bảng lượng theo hai nguồn, tính chênh lệch COD so với lượng đã giao, chỉ ra những kết luận chưa thể đưa ra về hoàn tiền. Viết 4 tiêu chí Given–When–Then bao phủ tách nguồn, chuyển tồn, chênh lệch tiền và đóng hồ sơ từng phần.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **RET-A:** nhóm đạt gồm 2 chiếc, nhóm hỏng chờ quyết định 1 chiếc; thực nhận 3, còn thiếu 2 theo phạm vi trả 5. A1 đã nhận và kiểm đếm, A2 chưa nhận; không tạo tồn cho A2. Tồn khả dụng tăng 0 vì hai chiếc đạt mới có kết quả kiểm định, chưa có duyệt và giao dịch chuyển tồn. RET-A còn mở do thiếu 2 chiếc và còn phương án chưa giải quyết; phần kiểm đếm A1 có thể hoàn tất sau khi bàn giao đủ vị trí và trách nhiệm cho 3 chiếc.
2. **RET-B:** ba nhóm có lượng là: đạt không bị giữ, 2 chiếc đã chuyển tồn khả dụng; thiếu quai, 1 chiếc giữ chờ với kết quả thiếu thành phần và điều phối hàng trả phụ trách; đạt ngoại quan nhưng bị HOLD-B, 1 chiếc không khả dụng với lệnh giữ và người có quyền xử lý lệnh; không còn lượng chưa phân loại. Tổng `2 + 1 + 1 = 4`, khả dụng 2. Bằng chứng nhóm đạt gồm kết quả kiểm định, duyệt và giao dịch tồn. **Given** chiếc thuộc HOLD-B còn hiệu lực, **When** lưu ngoại quan đạt hoặc yêu cầu chuyển bán, **Then** giữ nguyên kết quả quan sát nhưng chặn phân bổ và yêu cầu quyết định giải phóng hợp lệ. Chất lượng đạt không thay thế quyền giải phóng lệnh.
3. **C1:** K1 được giữ chờ tiền đề, tăng khả dụng 0. N1 hợp lệ xác nhận 1 kiện và 2 chiếc, nối K1 sau đối chiếu; không tạo thêm lượt nhận cho kết quả kiểm. Bản gửi lại N1 trả kết quả cũ; N2 được nhận diện là quét nhận trùng cùng kiện tại cùng bước, không tạo nhận thứ hai. V1 là chuyển vị trí hợp lệ nên được lưu riêng với nguồn, đích và người bàn giao. Sau toàn chuỗi: 1 kiện, 2 chiếc thực nhận, khả dụng tăng 0 vì chưa có duyệt và giao dịch chuyển nhóm tồn. Khóa đối chiếu cần mã kiện, kho, tham chiếu phiếu nhận hoặc mã tạm, mã hàng, lượng và đơn vị tính; giữ cả thời điểm thực tế, thời điểm tiếp nhận cùng nguồn phát sinh. Không chỉ ghép theo giờ thiết bị vì đồng hồ có thể lệch.
4. **ORD-D:** tách 2 chiếc chưa giao chuyển hoàn với 1 chiếc khách trả sau giao; tổng vật lý nhận là 3 nhưng không phải 3 chiếc khách đã trả từ lượng giao thành công. Kho đã kiểm đạt cả 3 nhưng mức tăng khả dụng hiện tại bằng 0. COD kỳ vọng theo bằng chứng giao là `4 × 100.000 = 400.000 đồng`; tiền thực thu 350.000 đồng nên thiếu 50.000 đồng cần xác minh. Đã nộp bằng đã thu nên không có chênh lệch giữa hai số đó theo dữ kiện, nhưng điều này không xóa chênh lệch so với lượng giao. Không thể kết luận tiền đã thu cho riêng chiếc khách trả, khoản hoàn được duyệt hay đã thực trả. Bốn tiêu chí mẫu:
   - **Given** kiện gom có hai nguồn hàng, **When** kiểm đếm, **Then** lưu 2 chiếc gắn chuyển hoàn chưa giao và 1 chiếc gắn yêu cầu khách trả, cùng tham chiếu bằng chứng giao; không cộng cả 3 vào lượng khách trả.
   - **Given** 3 chiếc kiểm đạt nhưng chưa duyệt và chuyển tồn, **When** lưu kết quả kiểm, **Then** không tăng khả dụng; chỉ lượng được duyệt và đã chuyển thành công mới được phân bổ.
   - **Given** bằng chứng giao 4 chiếc và bảng kê thu 350.000 đồng, **When** đối soát, **Then** mở chênh lệch 50.000 đồng cho bộ phận đối soát với tham chiếu chứng từ, không sửa kết quả kiểm định.
   - **Given** kiểm đếm kho đã xong nhưng chưa hoàn tất chuyển tồn và còn ngoại lệ tiền, **When** hoàn tất phần kiểm đếm, **Then** lưu vị trí, người nhận trách nhiệm và việc còn mở; không tự đóng phần xử lý tồn hoặc ghi đã hoàn tiền. Chỉ đóng từng phần nếu quy tắc doanh nghiệp cho phép và vẫn truy ra hồ sơ chưa xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phiếu nhận đủ số kiện không thay thế kết quả kiểm đếm theo mã hàng?
2. Một bộ sản phẩm nhận đủ một bộ nhưng thiếu phụ kiện khác gì với nhận thiếu một bộ?
3. Vì sao cần lưu cả thời điểm thực tế và thời điểm hệ thống tiếp nhận sự kiện?
4. Một lần quét nhận và một lần quét chuyển vị trí cùng mã kiện có phải luôn là trùng không? Dựa vào đâu để phân biệt?
5. Vì sao phiên bản tiêu chí kiểm định phải đi cùng kết quả đã lưu, ngay cả khi sau đó có tiêu chí mới?
6. Khi hàng bị phân loại sai sau chuyển tồn, vì sao không được sửa phiếu cũ để che giao dịch đã phát sinh?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Kiện là đơn vị vận chuyển, không phải kết luận về nội dung. Chỉ kiểm đếm theo mã, biến thể và đơn vị tính mới xác định được lượng đúng, thiếu, thừa hoặc ngoài phạm vi của từng dòng trả.
2. Trường hợp đầu có một bộ vật lý với thành phần chưa đủ, cần giữ kết quả kiểm thành phần và phương án tương ứng; trường hợp sau chưa có bộ vật lý để ghi nhận. Gộp hai trường hợp làm sai lượng đang giữ và trách nhiệm tiếp tục xử lý.
3. Hai mốc giúp tách thời gian vận hành thực tế khỏi chậm đồng bộ. Nếu chỉ dùng thời điểm tới hệ thống, một lần nhận ngoại tuyến có thể bị hiểu nhầm là xảy ra sau lần kiểm và làm sai tuổi hàng chờ.
4. Không. Cần xét loại sự kiện, bước nghiệp vụ, kiện, vị trí nguồn–đích và hồ sơ liên quan: nhận trùng không tăng lượng, còn chuyển vị trí thật phải giữ dấu vết bàn giao để biết ai đang giữ hàng.
5. Phiên bản cho biết kết luận dựa trên tập điều kiện nào, giúp kiểm tra lại bằng chứng và giải thích khác biệt giữa các lần kiểm. Tiêu chí mới không tự thay đổi sự thật đã ghi; nếu cần, tạo lần kiểm lại có tham chiếu.
6. Vì giao dịch có thể đã ảnh hưởng tồn, phân bổ hoặc xuất hàng và liên quan nhiều bên. Cần ghi ngoại lệ, khóa lượng còn giữ được theo quyền và tạo điều chỉnh tham chiếu bản gốc để đối chiếu được cả lịch sử lẫn hiện trạng.

</details>

## Checklist nghiệm thu

- [ ] Tách rõ đơn hàng, kiện, vận đơn giao, vận đơn hoàn, lần giao và phiếu nhận; truy từ dòng thực nhận về đúng nguồn được phép trả.
- [ ] Mỗi lần bàn giao lưu đủ bên giao, bên nhận, thời điểm, kiện, số lượng đã xác minh và vị trí giữ; không nhận khống phần chưa tới.
- [ ] Đối chiếu mã, biến thể và đơn vị tính; ghi riêng hàng thiếu với hàng ngoài phạm vi, không bù trừ khác mã.
- [ ] Kết quả kiểm có đủ hạng mục bắt buộc, lượng, phiên bản tiêu chí và bằng chứng; tổng nhóm không trùng và bằng lượng được kiểm.
- [ ] Mọi hàng chờ nhận diện, chờ kiểm hoặc bị lệnh giữ còn hiệu lực đều bị chặn khỏi phân bổ dù ngoại quan đạt.
- [ ] Chỉ lượng được người có quyền duyệt và có giao dịch chuyển tồn thành công mới tăng khả dụng; kiểm tra vị trí thực tế khớp hệ thống.
- [ ] Thử cả gửi lại cùng sự kiện và quét nhận trùng từ thiết bị khác; lượng không tăng thêm, sự kiện chuyển vị trí thật vẫn được giữ.
- [ ] Thử nhận ngoại tuyến và kiểm định đến trước nhận; giữ chuỗi bàn giao, chờ tiền đề khi cần và không tạo nhận giả hay mất bằng chứng.
- [ ] Tách lượng đã giao, chưa giao chuyển hoàn và khách trả sau giao; lệch COD có hồ sơ đối soát riêng, không sửa tình trạng vật lý hoặc tự ghi hoàn tiền.
- [ ] Đóng từng cấp hồ sơ đúng điều kiện; lượng chờ, chênh lệch và điều chỉnh có người tiếp tục xử lý, quyền truy cập bằng chứng không lộ dữ liệu khách không cần thiết.

## Tài liệu tham khảo

1. [Microsoft Learn – Register the receipt of returned items](https://learn.microsoft.com/en-us/dynamics365/supply-chain/sales-marketing/register-the-receipt-of-returned-items). Tra cứu cách ghi nhận hàng thực sự tới và loại khỏi lần nhận những dòng không có trong lô trả; dùng để đối chiếu ranh giới dự kiến với thực nhận.
2. [Microsoft Learn – Take returned items through inspection](https://learn.microsoft.com/en-us/dynamics365/supply-chain/sales-marketing/take-returned-items-through-inspection). Tra cứu luồng kiểm định hàng trả và việc tách nhóm khi hàng cùng mã cần các kết quả xử lý khác nhau; tên trạng thái sản phẩm không phải quy tắc bắt buộc cho mọi kho.
3. [Microsoft Learn – Return reason codes and disposition codes](https://learn.microsoft.com/en-us/dynamics365/supply-chain/sales-marketing/disposition-and-return-reason-codes). Tra cứu sự khác nhau giữa lý do trả và mã quyết định xử lý để không trộn phản ánh của khách với kết luận tại kho.
4. [GS1 – What is Electronic Product Code Information Services (EPCIS)?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-). Tra cứu khung sự kiện mô tả đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ; hỗ trợ rà soát dữ liệu bàn giao, không thay cho chính sách duyệt hàng trả của doanh nghiệp.
