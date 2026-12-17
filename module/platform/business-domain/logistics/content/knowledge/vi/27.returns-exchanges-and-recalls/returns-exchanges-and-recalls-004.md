# Kiểm tra đúng sản phẩm, phụ kiện và số sê ri khi nhận hàng trả

> **Trọng tâm bài học:** Thiết kế bước nhận hàng trả để đối chiếu đúng sản phẩm, từng phụ kiện và số sê ri với phạm vi đã được phép trả, có bằng chứng theo từng lần bàn giao. **Nguyên tắc cốt lõi:** Tách hàng kho đang giữ, kết quả kiểm nhận và quyết định xử lý; quét lặp, nhận bổ sung hoặc chênh lệch COD không được làm biến đổi sự thật về vật thể đã nhận.

## Mục tiêu học tập

- Liên kết được từng đơn vị hàng trả với dòng hàng gốc, kiện, vận đơn, lần giao thành công và yêu cầu trả đúng phiên bản.
- Lập được bảng đối chiếu SKU, biến thể, số lượng, phụ kiện và sê ri, phân biệt giá trị dự kiến với quan sát thực tế.
- Xác định được trạng thái và vị trí giữ hàng khi đã tiếp nhận vật lý nhưng còn thiếu phụ kiện hoặc chưa xác minh nhận dạng.
- Viết được quy tắc và tiêu chí nghiệm thu cho nhận một phần, quét trùng, mất kết nối và sự kiện cập nhật sai thứ tự.
- Kiểm chứng được việc tách kết quả kiểm hàng khỏi hoàn tiền, nhập tồn bán được và đối soát bảng kê COD.

## Bối cảnh nghiệp vụ tại cửa nhận hàng trả

Một kiện hàng trả đã tới kho chưa đủ để kết luận người gửi trả đúng hàng. Nhân viên có thể ký nhận một kiện nguyên niêm phong, nhưng khi mở kiện lại thấy sai màu sản phẩm, thiếu bộ sạc hoặc số sê ri không thuộc sản phẩm đã giao. Nếu hệ thống gộp tất cả thành trạng thái “đã trả”, kho có thể đưa nhầm hàng vào tồn bán được, bộ phận chăm sóc khách hàng thông báo hoàn tiền quá sớm và đối soát không xác định được sai lệch phát sinh ở lần bàn giao nào.

Bài học tập trung vào hàng tiêu dùng thông thường có luồng đổi trả được cho phép. Mục tiêu là xác định yêu cầu kiểm tra tại kho: hàng gì phải có, thực tế nhận gì, bằng chứng nào xác nhận, ai được xử lý sai lệch và sự kiện nào đủ điều kiện chuyển trạng thái. Không đi sâu vào chính sách bảo hành của từng hãng, quy định pháp lý hay kỹ thuật sửa chữa sản phẩm.

## 1. Phân biệt các đối tượng trước khi thiết kế màn hình nhận trả

| Đối tượng | Ý nghĩa trong luồng trả hàng | Lỗi nếu dùng thay cho nhau |
|---|---|---|
| Đơn hàng | Giao dịch mua, có thể chứa nhiều dòng hàng và nhiều đơn vị | Đánh dấu cả đơn đã trả khi chỉ một sản phẩm được gửi lại |
| Dòng hàng | Mã hàng, biến thể và số lượng trong đơn | Không xác định được màu hoặc phiên bản nào đã trả |
| Đơn vị sản phẩm | Một vật thể cụ thể; có thể được quản lý bằng sê ri | Cộng nhầm số lượng khi quét lại cùng vật thể |
| Kiện hàng | Đơn vị đóng gói được bàn giao vật lý | Coi một kiện là một sản phẩm dù trong kiện có nhiều món |
| Vận đơn | Hồ sơ vận chuyển của chiều đi hoặc chiều trả | Dùng vận đơn giao đi thay cho hành trình trả mới |
| Lần giao | Một lần thực hiện giao, có kết quả riêng | Coi đã giao đủ vì có một lần giao thành công trong khi lần đó chỉ giao một phần |
| Yêu cầu trả hàng | Phạm vi được phép gửi trả và quy tắc xử lý đi kèm | Chấp nhận mọi thứ trong kiện chỉ vì có một mã yêu cầu hợp lệ |
| Phiếu nhận trả | Ghi nhận lần kho tiếp nhận, mở và kiểm đếm hàng trả | Mất khả năng phân biệt lần nhận sản phẩm với lần nhận bổ sung phụ kiện |

Một yêu cầu trả có thể được gửi thành nhiều kiện. Một kiện có thể chứa hàng thuộc nhiều dòng hàng nếu quy trình cho phép. Một dòng hàng đặt mua ba đơn vị có thể mới giao thành công hai đơn vị, và khách chỉ yêu cầu trả một trong hai đơn vị đó. Bởi vậy, quan hệ đối chiếu phải đi tới dòng hàng và đơn vị sản phẩm, không dừng ở mã đơn hoặc mã kiện.

Với hàng có sê ri, mã SKU cho biết **loại hàng**, còn sê ri cho biết **đơn vị hàng**. Hai chiếc loa cùng SKU, cùng màu và cùng hộp không mặc nhiên thay thế cho nhau trong luồng trả gắn với một sê ri đã giao cụ thể. Với hàng không quản lý sê ri, phải có cấu hình rõ ràng; hệ thống không ép nhân viên nhập một chuỗi giả để vượt bước kiểm tra.

### Ba kết luận cần tách riêng

1. **Đã tiếp nhận vật lý:** kho nhận trách nhiệm giữ kiện hoặc hàng theo chứng từ bàn giao.
2. **Kết quả đối chiếu:** đúng hàng hay có sai lệch về nhận dạng, số lượng, phụ kiện hoặc sê ri.
3. **Quyết định xử lý:** chấp nhận trả, yêu cầu bổ sung, chờ xác minh, nhập một loại tồn xác định, hoặc xử lý theo phê duyệt khác.

Chữ ký của người nhận kiện chỉ chứng minh phạm vi đã bàn giao được ghi trong biên bản. Nếu chưa mở kiện, chữ ký đó không chứng minh bên trong đủ phụ kiện hoặc đúng sê ri. Kết quả kiểm đúng nhận dạng cũng chưa chứng minh sản phẩm hoạt động tốt hoặc đủ điều kiện bán lại; kiểm tra tình trạng và quyết định tồn cần bước riêng.

## 2. Thiết lập chuẩn đối chiếu trước khi hàng về

### 2.1. Lấy “hàng phải nhận” từ đâu?

Trên màn hình nhận trả, nhân viên cần thấy các nguồn liên quan và mức độ xác thực của chúng:

| Dữ liệu dự kiến | Nguồn nghiệp vụ ưu tiên | Điểm cần làm rõ |
|---|---|---|
| Phạm vi được trả | Yêu cầu trả đã được phê duyệt và phiên bản áp dụng | Dòng nào, bao nhiêu đơn vị, có khóa theo sê ri không |
| Hàng thực sự đã giao | Kết quả giao theo dòng, nhật ký quét và bằng chứng giao hàng | Đã giao đủ hay giao một phần; đơn vị nào có sê ri nào |
| Danh mục phụ kiện | Cấu hình bộ hàng đã bán hoặc cấu hình áp dụng cho giao dịch đó | Phụ kiện bắt buộc, tùy chọn, quà tặng và bao bì được phân loại thế nào |
| Sê ri đã xuất/giao | Nhật ký xuất kho, liên kết sê ri với dòng hàng và bằng chứng bàn giao liên quan | Có ghi nhận đến người nhận cuối hay mới đến điểm trung chuyển |
| Quy tắc chấp nhận | Phiên bản chính sách hoặc phê duyệt ngoại lệ có thẩm quyền | Thiếu món nào thì giữ xử lý, món nào không thuộc phạm vi bắt buộc |

Không lấy mọi đơn vị trên đơn mua làm số lượng được trả. Một sản phẩm chưa giao thành công có thể đang quay về theo luồng giao thất bại; không được đồng thời ghi nhận là khách đã nhận rồi trả. Cần tra kết quả của từng lần giao và trạng thái lưu giữ hàng trước khi phân loại luồng.

Cũng không nên dùng bộ phụ kiện trong danh mục hiện hành để áp ngược mọi giao dịch cũ. Ví dụ phiên bản bộ hàng tháng trước kèm dây sạc, phiên bản mới kèm thêm túi đựng. Yêu cầu trả phải giữ tham chiếu tới cấu hình đã áp dụng hoặc một bản chụp dữ liệu đối chiếu. Nếu không xác định được cấu hình đó, ghi “chưa đủ chuẩn đối chiếu” và chuyển người phụ trách xác minh, thay vì tự kết luận khách trả thiếu.

### 2.2. Quy định đơn vị đếm cho từng món

Bộ hàng có thể gồm một sản phẩm chính, một dây cáp và hai nút tai thay thế. Nhân viên cần biết “hai” là hai chiếc hay hai cặp. Với một gói phụ kiện đóng kín, yêu cầu phải nêu kiểm theo gói còn niêm phong hay mở kiểm từng món. Không để mỗi ca kho tự hiểu.

Một bảng chuẩn đối chiếu tối thiểu có thể gồm:

| Mã thành phần | Vai trò | Đơn vị đếm | Số lượng chuẩn cho một bộ | Cách nhận dạng |
|---|---|---|---:|---|
| SPK-X-BLK | Loa chính | Chiếc | 1 | SKU, màu đen, sê ri trên thân |
| CBL-C-1 | Cáp đi kèm | Sợi | 1 | Loại đầu cắm và mã phụ kiện nếu có |
| STR-X | Dây đeo đi kèm | Sợi | 1 | Loại dây và nhận dạng theo bộ |

Đây là cấu hình minh họa, không phải tiêu chuẩn chung cho mọi sản phẩm. Nếu phụ kiện cũng quản lý bằng sê ri, phải kiểm tra sê ri riêng và quan hệ ghép với sản phẩm chính theo quy tắc đã xác nhận. Quét mã trên vỏ hộp không được thay thế việc đọc sê ri trên vật thể khi quy trình yêu cầu đối chiếu trên thân hàng.

## 3. Dữ liệu cần lưu để kết quả có thể kiểm chứng

Thiết kế dữ liệu nên cho phép trả lời đồng thời: **dự kiến gì**, **nhìn thấy gì**, **kết luận gì**, **ai chịu trách nhiệm từ thời điểm nào**.

### 3.1. Nhóm trường cho phiếu nhận và từng đơn vị

| Nhóm | Trường dữ liệu tiêu biểu | Ý nghĩa vận hành |
|---|---|---|
| Liên kết | Mã yêu cầu trả, dòng hàng gốc, mã kiện trả, vận đơn trả, phiếu nhận | Truy ngược hàng về đúng hồ sơ và đúng lần nhận |
| Tham chiếu giao đi | Kiện giao đi, vận đơn giao đi, lần giao và bằng chứng giao | Xác định phạm vi thực giao, không nhầm với số lượng đặt |
| Dự kiến | SKU, biến thể, số lượng được trả, sê ri dự kiến, phiên bản cấu hình bộ | Giữ căn cứ đối chiếu có thể tái hiện |
| Quan sát | SKU thực nhận, biến thể thực nhận, số lượng thực tế, sê ri đọc được | Không sửa quan sát thành giá trị mong muốn để làm cho “khớp” |
| Kết quả từng tiêu chí | Nhận dạng, số lượng, sê ri, phụ kiện; mỗi tiêu chí có mã kết quả | Phân biệt thiếu dữ liệu với sai dữ liệu |
| Sai lệch | Loại sai lệch, thành phần liên quan, số lượng, mô tả ngắn | Giao việc xác minh đúng người, không chỉ để ghi chú tự do |
| Bằng chứng | Ảnh nhãn kiện, ảnh mở kiện, ảnh sê ri, bảng kiểm phụ kiện, mã biên bản | Chứng minh đúng vật thể, đúng thời điểm kiểm tra |
| Kiểm soát | Nhân viên, thiết bị, vị trí kho, thời điểm quan sát, thời điểm đồng bộ, phiên bản dữ liệu | Điều tra ca mất mạng hoặc cập nhật chậm |
| Xử lý | Vị trí giữ hàng, người xử lý, quyết định, lý do và người phê duyệt | Tách kết quả kiểm tra khỏi quyết định thương mại |

Không bắt buộc mọi hình ảnh đều chứa toàn bộ thông tin người gửi. Bằng chứng phải đủ nhận dạng hàng và phiên nhận, được giới hạn quyền xem theo vai trò. Tránh chụp thêm dữ liệu cá nhân không phục vụ đối chiếu.

### 3.2. Bảng phụ kiện phải giữ được cả thiếu và thừa

Mỗi dòng phụ kiện nên có ít nhất: mã hoặc loại phụ kiện, số lượng phải có, số lượng quan sát, số lượng được xác nhận phù hợp, tình trạng kiểm và bằng chứng. “Có/không” không đủ nếu chuẩn yêu cầu hai món mà thực tế có một.

Ví dụ một dây cáp khác loại vẫn là một vật thể kho đang giữ, nhưng không phải một dây cáp đạt chuẩn. Cần ghi `thực nhận = 1`, `phù hợp = 0`, `sai loại = 1`. Không ghi `thực nhận = 0`, vì như vậy làm mất dấu món hàng đã được bàn giao.

Khi phụ kiện về ở kiện bổ sung, liên kết nó với đúng đơn vị hoặc bộ hàng còn thiếu. Nếu một dây cáp có thể phù hợp nhiều đơn vị, phải có bước phân bổ rõ ràng để cùng một dây không hoàn tất hai bộ khác nhau.

### 3.3. Sê ri cần có phạm vi và trạng thái kiểm tra

Trước khi yêu cầu “sê ri duy nhất”, cần xác định duy nhất trong phạm vi nào: hãng, dòng sản phẩm, SKU hoặc không gian mã do doanh nghiệp quản lý. Chuỗi giống nhau giữa hai hãng không nhất thiết là cùng một đơn vị hàng. Quy tắc trùng phải dùng đúng phạm vi đã thống nhất.

Các kết quả kiểm sê ri nên phân biệt:

- Không áp dụng cho mặt hàng này.
- Chưa đọc hoặc chưa kiểm.
- Đọc được và khớp căn cứ đối chiếu.
- Đọc được nhưng khác căn cứ đối chiếu.
- Không đọc được do nhãn mờ hoặc hỏng.
- Chưa xác minh được vì thiếu lịch sử hoặc mất kết nối.
- Có xung đột với hồ sơ lưu giữ hoặc hồ sơ trả đang mở khác.

Không biến “không đọc được” hoặc “chưa đồng bộ” thành “không có sê ri”. Việc chuẩn hóa chữ hoa, dấu phân cách hay khoảng trắng phải dựa trên quy cách mã đã xác nhận. Cần giữ chuỗi đọc gốc và nguồn đọc; không tự thay `O` bằng `0`, `I` bằng `1` hoặc bỏ số 0 đầu nếu chưa có quy tắc hợp lệ.

## 4. Luồng kiểm nhận gắn với trách nhiệm bàn giao

### Sơ đồ kiểm nhận và điểm giữ xử lý

```mermaid
flowchart TD
    A["Tiếp nhận kiện và ghi bàn giao"] --> B["Liên kết yêu cầu trả và căn cứ giao đi"]
    B --> C{"Đủ căn cứ đối chiếu?"}
    C -->|Chưa| H["Giữ hàng chờ xác minh tại vị trí ghi nhận"]
    C -->|Có| D["Mở kiện có bằng chứng và tách đơn vị kiểm"]
    D --> E["Đối chiếu SKU, biến thể và sê ri"]
    E --> F["Đếm và phân bổ phụ kiện theo cấu hình"]
    F --> G{"Đủ và khớp trong phạm vi được trả?"}
    G -->|Không| H
    H --> I["Người có quyền xác minh hoặc cho bổ sung"]
    I -->|Có căn cứ hoặc bổ sung hợp lệ| D
    I -->|Quyết định xử lý ngoại lệ| K["Lưu quyết định và bàn giao theo quyền"]
    G -->|Có| J["Chốt đối chiếu đạt theo từng đơn vị"]
    J --> L["Kiểm tình trạng và quyết định xử lý tiếp"]
```

Nhánh giữ hàng không xóa việc đã nhận vật lý. Mỗi vòng bổ sung phải giữ phiếu nhận, bằng chứng và phiên bản riêng; sơ đồ không có đường trực tiếp từ quét nhận kiện sang hoàn tiền hoặc tồn bán được.

### Bước 1: Tiếp nhận kiện và xác nhận phạm vi chữ ký

Quét mã kiện trả, tra vận đơn và yêu cầu trả liên quan. Ghi nhận người giao, người nhận, thời điểm, vị trí, tình trạng niêm phong và bất thường bên ngoài theo quy trình. Nếu nhận nhiều kiện, lập danh sách từng kiện đã bàn giao, không chỉ ghi tổng số sản phẩm mà người giao khai báo.

Nếu không tìm thấy hồ sơ hoặc một kiện chứa mã yêu cầu khác, lưu giữ theo luồng ngoại lệ được phép và chờ phân loại. Không tùy ý gắn sang một yêu cầu gần giống để kết thúc ca. Trạng thái tại đây là đã tiếp nhận kiện, chưa phải đã kiểm nhận đủ hàng.

### Bước 2: Mở kiện có liên kết bằng chứng

Tạo phiên mở kiểm và liên kết các ảnh hoặc biên bản với mã kiện, phiếu nhận. Quy trình cần nêu trường hợp nào yêu cầu người chứng kiến hoặc xác nhận bổ sung, chẳng hạn niêm phong bất thường hoặc hàng có giá trị cần kiểm soát chặt.

Ảnh cần thể hiện được vật thể và nhãn liên quan trong cùng chuỗi bằng chứng. Một ảnh chụp sê ri rời, không có liên kết tới phiên mở kiện, có thể đọc rõ nhưng vẫn khó chứng minh thuộc kiện đang tranh chấp.

### Bước 3: Đếm và phân tách từng đơn vị

Đếm hàng thực tế trước khi kết luận đạt hay không. Với nhiều sản phẩm giống nhau, gắn mã vị trí khay hoặc mã đơn vị kiểm để không tráo kết quả giữa các chiếc. Với hàng không được phép trả xuất hiện trong kiện, vẫn ghi nhận là hàng ngoài phạm vi đang được giữ; không cộng vào số lượng đã chấp nhận của dòng hàng hợp lệ.

### Bước 4: Đối chiếu sản phẩm và sê ri

Đối chiếu mã hàng, model hoặc phiên bản được quản lý, màu, kích cỡ và các thuộc tính xác định biến thể. Đọc sê ri tại vị trí quy định trên hàng, so với sê ri dự kiến và lịch sử giao đi. Nếu nhãn hộp và nhãn thân khác nhau, giữ cả hai quan sát và chuyển xác minh; không ưu tiên nhãn hộp chỉ vì nó khớp hồ sơ.

Khi lịch sử ghi sê ri thiếu hoặc mâu thuẫn, người nhận chỉ ghi sự thật quan sát được. Trường hợp đó khác với xác nhận trả sai hàng. Người phụ trách có thể đối chiếu chứng từ xuất, quét bàn giao hoặc hồ sơ đổi sản phẩm đã được phê duyệt để tìm căn cứ bổ sung.

### Bước 5: Kiểm phụ kiện theo cấu hình áp dụng

Hiển thị từng món phải có và số lượng tương ứng với số bộ đang kiểm. Đếm, phân loại đúng loại hoặc sai loại, và ghi nhận tình trạng nếu đó là một tiêu chí của bước kiểm. Thiếu túi đóng gói chỉ là sai lệch bắt buộc khi chuẩn áp dụng thực sự yêu cầu túi đó; không tự nâng mọi vật liệu đóng gói thành phụ kiện bắt buộc.

Sản phẩm chính đã khớp nhưng thiếu phụ kiện phải có kết quả chi tiết. Một ô “không đạt” chung không giúp bộ phận xử lý biết cần bổ sung dây đeo hay cần xác minh toàn bộ sản phẩm.

### Bước 6: Chốt kết quả kiểm, phân tuyến và lưu vị trí

Kết quả kiểm nhận phải xác định vị trí vật lý của hàng: khu chờ kiểm, khu chờ xác minh sai lệch, khu chờ xử lý sau kiểm hoặc vị trí đích được duyệt. Kết luận đúng SKU và đủ phụ kiện không tự động cho phép chuyển thành tồn bán được nếu chưa hoàn tất kiểm tình trạng và các điều kiện nhập tồn khác.

Người nhận không tự sửa dữ liệu xuất/giao hoặc sê ri dự kiến để bỏ cảnh báo. Nếu có căn cứ điều chỉnh, phải theo quyền được phân công, giữ giá trị cũ, lý do, người phê duyệt và liên kết bằng chứng.

### Bước 7: Thông báo kết quả và đóng đúng phạm vi

Chuyển kết quả theo từng dòng, từng đơn vị và từng sai lệch cho bộ phận xử lý. Khi mới nhận một phần, thể hiện rõ phần đã kiểm và phần chưa về. Hệ thống không đóng cả yêu cầu vì một kiện đã hoàn tất mở kiểm, trừ khi điều kiện đóng một phần hoặc kết thúc nhận đã được phê duyệt rõ ràng.

## 5. Ma trận kết quả và quyết định tiếp theo

Các hướng xử lý dưới đây là mẫu thiết kế. Doanh nghiệp phải xác nhận quyền quyết định, điều kiện áp dụng và điểm kết thúc tương ứng; không coi bảng này là chính sách đổi trả mặc định.

| Quan sát khi kiểm | Kết quả cần ghi | Hành động vận hành tiếp theo | Không được tự suy ra |
|---|---|---|---|
| Đúng SKU, đúng biến thể, đúng sê ri, đủ phụ kiện | Đối chiếu nhận dạng và bộ hàng đạt | Chuyển bước kiểm tình trạng hoặc xử lý đã cấu hình | Được bán lại ngay; đã hoàn tiền |
| Đúng sản phẩm, đúng sê ri, thiếu phụ kiện bắt buộc | Nhận dạng đạt; phụ kiện thiếu theo từng món | Giữ xử lý, chờ bổ sung hoặc quyết định có thẩm quyền | Không nhận được sản phẩm chính |
| Đúng SKU nhưng khác sê ri được phép trả | Sê ri không khớp | Giữ riêng và xác minh lịch sử, khả năng giao/đổi trước đó | Chắc chắn có gian lận; được đổi sê ri dự kiến |
| Hộp khớp nhưng sản phẩm bên trong khác biến thể | Sai sản phẩm hoặc biến thể | Ghi cả thông tin hộp và thân hàng, chuyển xử lý | Hàng đúng vì quét mã hộp thành công |
| Không đọc được sê ri | Chưa xác minh được nhận dạng đơn vị | Bổ sung bằng chứng hoặc xác minh được phân quyền | Sê ri đã khớp hoặc mặt hàng không quản lý sê ri |
| Dư sản phẩm hoặc phụ kiện ngoài phạm vi | Hàng ngoài phạm vi, có số lượng và vị trí riêng | Lập sai lệch, chờ hướng xử lý được duyệt | Tăng tự động số lượng được hoàn hoặc nhập tồn |
| Mã sê ri đang gắn với phiếu nhận mở khác | Xung đột lưu giữ/hồ sơ | Khóa chuyển kết quả liên quan và kiểm tra bản ghi gốc | Có thêm một sản phẩm chỉ vì có thêm lượt quét |
| Hồ sơ không truy cập được khi mất mạng | Đã nhận vật lý; chưa xác minh trực tuyến | Lưu bằng chứng và chờ đồng bộ/đối chiếu | Đủ điều kiện chấp nhận trả |

Ngoại lệ có thể dẫn đến nhiều quyết định: yêu cầu bổ sung, chấp nhận có điều kiện, điều chỉnh căn cứ bị sai hoặc không chấp nhận theo chính sách. Mọi quyết định phải giữ nguyên dấu vết kiểm nhận ban đầu; không xóa sai lệch chỉ vì đã có phê duyệt xử lý.

## 6. Quy tắc số lượng và trạng thái không bị cộng trùng

### 6.1. Đếm sản phẩm chính độc lập với phụ kiện

Đối với một dòng hàng, cần tách các chỉ tiêu sau:

- Số lượng được phép trả theo phiên bản yêu cầu hiện có.
- Số đơn vị sản phẩm chính đã tiếp nhận thực tế, đã loại trừ sự kiện lặp.
- Số đơn vị đã đối chiếu đủ và đạt tiêu chí nhận dạng, sê ri, phụ kiện.
- Số đơn vị còn chờ kiểm hoặc đang có sai lệch.
- Số đơn vị đã có quyết định xử lý cuối cùng và loại quyết định đó.

Số đơn vị “đã đối chiếu đạt” là kết quả kiểm, không phải số lượng hoàn tiền. Với các nhóm tiến độ hiện tại, có thể dùng một phân hoạch như sau:

```text
Số đơn vị sản phẩm chính đã tiếp nhận thuộc dòng hàng
  = Chưa hoàn tất đối chiếu
  + Đã đối chiếu đạt, chưa có quyết định cuối
  + Đã đối chiếu có sai lệch, chưa có quyết định cuối
  + Đã có quyết định cuối
```

Mỗi đơn vị chỉ nằm trong một nhóm tiến độ tại một thời điểm. Kết quả kiểm chi tiết vẫn lưu trong lịch sử khi đơn vị chuyển sang nhóm có quyết định cuối. Nếu cần thống kê “tổng số từng kiểm đạt”, đó là một chỉ tiêu lịch sử riêng, không được cộng lại vào phương trình trên.

Hàng ngoài phạm vi chưa phân bổ vào dòng phải nằm trong danh sách riêng, tránh làm lệch phép đối chiếu. Phụ kiện không làm tăng số sản phẩm chính đã nhận. Đặc biệt, một dây đeo về bổ sung không được làm số lượng trả của bộ loa tăng từ một thành hai.

### 6.2. Không chặn việc ghi sự thật chỉ vì vượt số lượng được phép

Quy tắc được phép trả một đơn vị không có nghĩa kho chỉ được ghi nhận tối đa một vật thể. Nếu kiện chứa hai chiếc, hệ thống phải ghi nhận đủ hai chiếc thực tế, chỉ cho phân bổ trong hạn mức hợp lệ và đưa phần vượt vào luồng sai lệch. Nếu từ chối lưu chiếc dư, hệ thống sẽ không còn phản ánh đúng hàng kho đang giữ.

Với một đơn vị có sê ri, không được có hai quan hệ lưu giữ vật lý đang hiệu lực mâu thuẫn. Tuy nhiên, cùng một sê ri xuất hiện trong một lần trả đã kết thúc trước đó không nhất thiết là lỗi: sản phẩm có thể đã được giao lại hợp lệ rồi quay về ở một hành trình mới. Kiểm tra trùng phải xét vòng đời, hồ sơ đang mở và quan hệ bàn giao, không cấm vĩnh viễn mọi lần xuất hiện tiếp theo.

### 6.3. Trạng thái tổng hợp phải giải thích được

Một dòng có hai đơn vị được phép trả, trong đó một chiếc đủ và một chiếc thiếu phụ kiện, cần thể hiện “đã kiểm 2/2, có 1 đơn vị sai lệch”, không chỉ một nhãn “hoàn thành”. Nếu mới về một chiếc, phải phân biệt “đã nhận 1/2” với “đã kiểm xong toàn bộ phần đã nhận”.

Điều kiện đóng yêu cầu cần làm rõ: đủ phần được phép trả, người có quyền xác nhận không gửi tiếp, hoặc hết thời hạn theo chính sách và đã xử lý phần còn lại. Một sự kiện vận chuyển “đã giao kiện trả” không được tự đóng phiếu kiểm nhận.

## 7. Nhật ký quét và các ngoại lệ công nghệ có tác động vận hành

### 7.1. Quét trùng và gửi lại sự kiện

Nhân viên có thể quét hai lần để đọc rõ sê ri; thiết bị có thể gửi lại cùng một sự kiện sau khi mất mạng. Hai việc này cần phân biệt:

- **Gửi lại cùng sự kiện:** dùng mã sự kiện duy nhất để nhận biết và không ghi thêm lần tiếp nhận hoặc cộng thêm số lượng.
- **Hai lần quét khác nhau cùng vật thể:** lưu được lịch sử quan sát, nhưng chỉ liên kết với một đơn vị kiểm đang mở. Không tạo đơn vị mới chỉ vì mã sự kiện khác.
- **Hai vật thể mang cùng sê ri:** không được gộp im lặng thành một. Ghi nhận hai vật thể quan sát được với mã đơn vị kiểm khác nhau, giữ xung đột và chờ xác minh; không tự kết luận hàng giả hoặc tự chấp nhận cả hai.

Với mặt hàng không có sê ri, SKU không đủ để loại trùng. Hai sản phẩm thật cùng SKU là hợp lệ. Cần dùng mã đơn vị kiểm, vị trí khay hoặc thao tác đếm được kiểm soát theo thiết kế vận hành.

Một bản ghi sự kiện minh họa:

```json
{
  "eventId": "EV-R019-008",
  "eventType": "SERIAL_OBSERVED",
  "returnRequestId": "RT-481-1",
  "receiptId": "RC-019",
  "returnParcelId": "PK-R-019",
  "inspectionUnitId": "IU-019-01",
  "skuObserved": "SPK-X-BLK",
  "serialRaw": "AX004102",
  "serialComparison": "MATCHED",
  "comparisonBasisVersion": "RT-481-1-V1",
  "occurredAt": "2026-04-10T09:12:00+07:00",
  "receivedAt": "2026-04-10T09:18:00+07:00",
  "deviceId": "RCV-03"
}
```

Các giá trị và thời điểm trên hoàn toàn giả định để giải thích dữ liệu. Trạng thái `MATCHED` chỉ được xác lập khi căn cứ phù hợp đã có; không ghi như vậy cho một lượt quét ngoại tuyến chưa đủ dữ liệu. Nhật ký triển khai còn cần người thao tác, phiên bản kiểm nhận và tham chiếu bằng chứng theo quy trình thực tế.

### 7.2. Mất kết nối

Khi được phép nhận ngoại tuyến, thiết bị phải giữ mã sự kiện, mã phiên nhận, quan sát thực tế và bằng chứng trong phạm vi an toàn được phê duyệt. Màn hình cần thể hiện rõ chưa đồng bộ hoặc chưa xác minh. Hàng phải ở vị trí chờ phù hợp, không tự chuyển sang tồn bán được hay phát lệnh hoàn tiền.

Khi kết nối lại, hệ thống kiểm tra phiên bản yêu cầu trả, hạn mức và xung đột sê ri với các điểm nhận khác. Kết quả so với dữ liệu lưu tạm có thể thay đổi nếu có căn cứ mới, nhưng phải ghi việc thay đổi đó. Không đổi dữ liệu quan sát ban đầu để hợp thức hóa phiên bản mới.

### 7.3. Cập nhật sai thứ tự

Thiết bị kiểm phụ kiện có thể đồng bộ trước thiết bị mở kiện, hoặc một bản kết quả cũ tới sau lần xác minh đã chốt. Quy tắc cần kiểm tra quan hệ trước sau bằng tham chiếu phiên kiểm và phiên bản nghiệp vụ, không chỉ sắp theo giờ nhận trên máy chủ hay tin tuyệt đối đồng hồ thiết bị.

Ví dụ sự kiện “đủ dây đeo” đến trước sự kiện tạo đơn vị kiểm thì được lưu chờ liên kết hoặc chuyển hàng đợi xử lý, không được tạo một bộ hàng hoàn tất không rõ nguồn. Một kết quả thiếu phụ kiện cũ tới sau quyết định bổ sung hợp lệ không được âm thầm kéo lùi kết quả hiện tại. Nó vẫn có thể được bổ sung vào lịch sử đúng phiên hoặc tạo cảnh báo xung đột.

### 7.4. Chỉnh sửa sau khi chốt

Một lỗi nhập tay sê ri cần được điều chỉnh bằng bản ghi sửa có lý do, người sửa và bằng chứng; giữ cả giá trị cũ. Nếu đơn vị đã được chuyển kho, xử lý tài chính hoặc giao lại, điều chỉnh phải kiểm tra các tác vụ liên quan và đi theo quyền phù hợp. Nhận thông báo sửa không đồng nghĩa được phép tự xóa giao dịch trước đó.

## 8. Sản phẩm mẫu: đúng loa, thiếu dây đeo, nhận bổ sung

Tình huống sau là dữ liệu giả định, độc lập với hệ thống hay doanh nghiệp thực tế.

### Dữ kiện ban đầu

- Đơn `OR-481` có một dòng `SPK-X-BLK`, số lượng hai chiếc loa, đơn giá 900.000 đồng/chiếc.
- Hai chiếc thuộc hai kiện giao đi `PK-O-481-A`, `PK-O-481-B`, cùng liên kết với vận đơn giao đi `WB-O-410`. Nhật ký và bằng chứng giao xác nhận cả hai đã được giao trong lần giao thành công `DL-410-02`; lần thử giao trước chưa thành công.
- Sê ri đã giao là `AX004101` và `AX004102`, có liên kết tới từng kiện giao đi.
- Yêu cầu `RT-481-1` cho trả một chiếc, gắn riêng sê ri `AX004102`. Bộ phải có một loa, một cáp `CBL-C-1` và một dây đeo `STR-X` theo cấu hình giao dịch đã xác nhận.
- Kiện trả `PK-R-019` đi theo vận đơn trả `WB-R-991`; phiếu nhận tại kho là `RC-019`.
- Chính sách giả định của ca này yêu cầu giữ xử lý khi thiếu dây đeo. Người phụ trách được quyền cho nhận bổ sung trong cùng yêu cầu trước khi chốt.
- Đơn được thu COD 1.800.000 đồng. Bảng kê đã đối soát đủ số tiền đó cho lần giao thành công; dữ liệu này là căn cứ tài chính riêng, không phải bằng chứng kiểm hàng trả.

### Kết quả lần nhận đầu

Kho mở kiện và ghi nhận:

| Thành phần | Dự kiến | Thực nhận | Kết quả |
|---|---:|---:|---|
| Loa `SPK-X-BLK`, sê ri `AX004102` | 1 | 1 | Đúng SKU, biến thể và sê ri |
| Cáp `CBL-C-1` | 1 | 1 | Đúng loại, đủ |
| Dây đeo `STR-X` | 1 | 0 | Thiếu một sợi |

Nhân viên quét sê ri hai lần. Một bản ghi còn được thiết bị gửi lại sau khi kết nối phục hồi. Kết quả vẫn là **một** sản phẩm chính thực nhận. Các lượt quét quan sát có thể được giữ, nhưng sự kiện gửi lại không được cộng thêm lượng hàng.

Phiếu thể hiện nhận dạng đạt, sê ri đạt, phụ kiện thiếu; sản phẩm nằm ở vị trí chờ bổ sung. Yêu cầu chưa được kết luận hoàn tất. Bảng kê COD không thay đổi vì thao tác nhận hàng trả không đảo ngược sự kiện thu tiền đã được xác nhận.

### Lần nhận bổ sung

Người có quyền phê duyệt nhận thêm dây đeo và ghi liên kết với sai lệch đang mở. Kiện `PK-R-020` đi theo vận đơn `WB-R-992`, được tiếp nhận bằng phiếu bổ sung `RC-020`. Trong kiện chỉ có một dây `STR-X` đúng loại.

Sau khi đối chiếu và phân bổ dây này cho đơn vị `AX004102`:

- Số sản phẩm chính thực nhận lũy kế vẫn bằng 1.
- Số cáp phù hợp bằng 1, số dây đeo phù hợp bằng 1.
- Sai lệch thiếu dây đeo được xử lý bằng lần nhận bổ sung, không xóa kết quả lần nhận đầu.
- Đơn vị đủ tiêu chí đối chiếu nhận dạng và bộ hàng; tiếp tục các bước kiểm tình trạng và quyết định trả theo quy trình.
- Chiếc `AX004101` không thuộc yêu cầu trả và vẫn được giữ nguyên lịch sử đã giao.

900.000 đồng là giá trị dòng hàng của một chiếc trong giả định, không phải lệnh hoàn tiền tự động. Số tiền thực tế được hoàn còn phụ thuộc quyết định được duyệt và căn cứ tài chính áp dụng. Nếu bảng kê COD bị lệch, mở đối soát tiền riêng, không sửa kết quả kiểm sê ri hoặc tự bù trừ tiền của một chiếc khác để làm khớp.

### Biến thể cần xử lý khác, không cộng vào ca trên

Nếu chiếc trong kiện mang sê ri `AX004101`, nó đúng SKU và cũng từng thuộc đơn `OR-481`, nhưng khác sê ri được duyệt trong `RT-481-1`. Kết quả là sai lệch cần xác minh, chưa phải đạt. Người có quyền có thể xem xét điều chỉnh phạm vi sau khi kiểm tra các ràng buộc, nhưng nhân viên nhận không được tự đổi `AX004102` thành `AX004101` trong hồ sơ dự kiến.

### Hồ sơ đầu ra hoàn chỉnh của bước đối chiếu

Bảng dưới là mẫu bàn giao sau hai lần nhận, không phải quyết định hoàn tiền hay xác nhận bán lại. Các mã vị trí, bằng chứng và sai lệch được bổ sung dưới đây cũng là dữ liệu minh họa của chính ca này.

| Hạng mục đầu ra | Sau phiếu `RC-019` | Sau phiếu bổ sung `RC-020` |
|---|---|---|
| Liên kết và đơn vị kiểm | `RT-481-1`, phiên bản `RT-481-1-V1`; đơn vị `IU-019-01` gắn sê ri `AX004102` | Giữ nguyên đơn vị; liên kết thêm `PK-R-020 / WB-R-992 / RC-020` |
| Thực nhận / đối chiếu đạt sản phẩm chính | Thực nhận 1; đạt trọn bộ 0; 1 đơn vị thiếu phụ kiện | Thực nhận lũy kế 1; đối chiếu đạt 1 sau khi bổ sung được xác nhận |
| Phân bổ phụ kiện phù hợp | Cáp 1 cho `IU-019-01`; dây đeo 0/1 | Cáp 1; dây đeo 1 cho cùng `IU-019-01`, không phân bổ lại cho bộ khác |
| Sai lệch | `DEV-019-STR`: thiếu 1 dây `STR-X`, đang mở | `DEV-019-STR`: đã xử lý bằng `RC-020`; vẫn truy được ghi nhận thiếu ban đầu |
| Vị trí và trách nhiệm | Vị trí `CHO-BS-01`; nhân viên nhận giữ hàng, người phụ trách xử lý bổ sung | Vị trí `CHO-KTTT-01`; người kiểm tiếp nhận bước kiểm tình trạng bằng bàn giao có xác nhận |
| Bằng chứng | Bộ `EVD-019`: nhãn kiện, mở kiện, sê ri trên thân, bảng kiểm và nhật ký quét | Thêm `EVD-020`: nhận dây đeo, xác nhận đúng loại và phân bổ; giữ liên kết với `EVD-019` |
| Kết quả được phát sang bước tiếp | Nhận dạng đạt, phụ kiện thiếu, chưa hoàn tất đối chiếu; không phát hoàn tiền | Đối chiếu đạt cho 1 đơn vị, chờ kiểm tình trạng/quyết định; không phát đã trả cả đơn |
| Tài chính | COD đã đối soát 1.800.000 đồng, không thay đổi | Vẫn 1.800.000 đồng đã thu; chưa có lệnh hoàn tiền chỉ từ bảng này |

Ba tiêu chí nghiệm thu chốt đầu-cuối cho hồ sơ mẫu:

| Mã | Given — Điều kiện | When — Thao tác | Then — Kết quả |
|---|---|---|---|
| SP-01 | `RT-481-1` chỉ cho trả `AX004102`, bộ yêu cầu 1 cáp và 1 dây | Chốt `RC-019` thiếu dây, có hai lượt quét cùng đơn vị và một lần gửi lại sự kiện | Chỉ 1 sản phẩm chính được ghi nhận; sai lệch dây mở; không phát hoàn tiền, không thay đổi `AX004101` |
| SP-02 | Sai lệch `DEV-019-STR` đang mở, đã được phép nhận bổ sung | Xác nhận và phân bổ dây từ `RC-020` cho `IU-019-01` | Dây phù hợp thành 1; sản phẩm chính vẫn 1; kết quả đối chiếu đạt và bàn giao kiểm tình trạng, lịch sử hai phiếu còn nguyên |
| SP-03 | Căn cứ vẫn khóa sê ri `AX004102` | Quan sát `AX004101` trong biến thể độc lập của ca | Lưu sai lệch sê ri và vị trí giữ, chặn kết luận đạt; chỉ vai trò có quyền mới được xét điều chỉnh căn cứ |

### Vì sao chọn thiết kế này?

1. **Khóa theo đơn vị thực giao:** liên kết sê ri với lần giao `DL-410-02` và bằng chứng giao, thay vì chỉ theo tổng số hai chiếc trên đơn. Nhờ vậy không đưa chiếc còn lại vào phạm vi trả hoặc dùng lần giao thất bại làm căn cứ.
2. **Giữ chuẩn bộ và phân bổ theo phiên bản:** một dây đeo chỉ hoàn tất một bộ; phiếu bổ sung đóng đúng sai lệch mà không tăng sản phẩm chính. Quy tắc này ngăn báo cáo đủ bộ sai khi cộng tổng phụ kiện của nhiều đơn vị.
3. **Tách lịch sử sự kiện khỏi số lượng hàng:** mã sự kiện xử lý gửi lại, còn mã đơn vị kiểm xử lý nhiều lượt quét một vật thể. Cả hai đều cần để không đếm tăng khi kết nối phục hồi.
4. **Tách quyền giữ hàng, kiểm hàng và xử lý tiền:** kho bàn giao vị trí cùng bằng chứng ngay cả khi chưa có quyết định cuối. COD và hoàn tiền có căn cứ riêng, nên kết quả đối chiếu đạt không tự xóa một chênh lệch tài chính hoặc đưa hàng vào tồn bán được.

## 9. Các câu hỏi BA cần chốt với vận hành

Những câu hỏi này nhằm hoàn thiện quy tắc logistics của điểm nhận, không thay thế việc học các kỹ thuật BA cơ bản:

| Cần chốt | Vì sao ảnh hưởng tới nhận hàng |
|---|---|
| Sê ri được kiểm trên thân, hộp hay cả hai? Nguồn nào có quyền làm căn cứ? | Quyết định điều kiện khớp và loại bằng chứng bắt buộc |
| Nếu từng giao một phần hoặc đổi sản phẩm trước đó thì sê ri hợp lệ lấy ở đâu? | Tránh nhận theo số lượng đặt hoặc lịch sử đã bị thay thế |
| Cấu hình bộ phụ kiện có giữ theo phiên bản giao dịch không? | Tránh kết luận thiếu dựa trên danh mục mới |
| Có cho nhận nhiều kiện, nhiều lần, nhiều kho cho một yêu cầu không? | Cần tổng hợp số lượng và khóa xung đột trên toàn phạm vi liên quan |
| Ai nhận trách nhiệm khi chỉ ký nhận kiện chưa mở? | Không gán nhầm người chịu trách nhiệm về thiếu món bên trong |
| Kho có được nhận ngoại tuyến không? Được xác nhận tới bước nào? | Quyết định vùng giữ hàng và các thao tác bị chặn khi chưa xác minh |
| Ai được cho bổ sung phụ kiện, sửa căn cứ hoặc chấp nhận ngoại lệ? | Tránh nhân viên tự vượt quyền để đóng phiếu |
| Hàng chưa đủ điều kiện được giữ ở đâu, tối đa chờ bao lâu và ai xử lý quá hạn? | Không để hàng đã nhận bị thất lạc giữa khu chờ và hệ thống |
| Điều kiện đóng phần còn lại của yêu cầu là gì? | Không chờ vô hạn hoặc đóng sớm khi còn kiện đang về |
| Khi nào phát sinh yêu cầu hoàn tiền, điều chỉnh COD hoặc nhập tồn? | Tách kết luận kiểm hàng khỏi hành động tài chính và tồn kho |

Quyền cần được mô tả theo hành động: nhân viên nhận ghi quan sát, người kiểm xác nhận kết quả, người có thẩm quyền phê duyệt ngoại lệ, bộ phận tài chính xử lý tiền theo căn cứ và quyền của họ. Một người có thể giữ nhiều vai trò nếu doanh nghiệp cho phép, nhưng nhật ký vẫn phải thể hiện hành động nào dùng quyền nào.

## 10. Tiêu chí nghiệm thu theo hành vi quan sát được

Các tiêu chí dưới đây dành cho chức năng kiểm nhận sản phẩm, phụ kiện và sê ri. Tên trạng thái trong triển khai có thể khác, nhưng ý nghĩa và tác động không được mơ hồ.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Một đơn có hai đơn vị đã giao; yêu cầu chỉ cho trả sê ri thứ hai; nhận đúng đơn vị đó và đủ bộ | Chỉ đơn vị thứ hai có kết quả đối chiếu đạt; đơn vị thứ nhất không bị chuyển sang đã trả |
| AC-02 | Một yêu cầu cho trả hai đơn vị nhưng chỉ một chiếc đã tới | Hiển thị đã nhận 1/2 và kết quả của chiếc đó; chưa coi toàn bộ yêu cầu đã nhận đủ |
| AC-03 | Kiện chứa đúng SKU nhưng sai màu so với dòng được trả | Ghi biến thể thực tế, tạo sai lệch và không cho kết luận nhận dạng đạt |
| AC-04 | Hộp có sê ri dự kiến, thân sản phẩm có sê ri khác | Lưu được hai quan sát, liên kết ảnh; kết quả chờ xác minh, không dùng nhãn hộp để bỏ qua xung đột |
| AC-05 | Bộ có một loa và một cáp đúng, thiếu một dây đeo bắt buộc | Thực nhận sản phẩm chính bằng 1; sai lệch thiếu dây đeo bằng 1; không tự hoàn tiền hoặc nhập tồn bán được |
| AC-06 | Nhận bổ sung dây đeo vào cùng yêu cầu đã được cho phép | Số lượng dây phù hợp tăng một, sản phẩm chính không tăng; giữ liên kết hai phiếu nhận và lịch sử sai lệch |
| AC-07 | Quét lại cùng đơn vị rồi gửi lại đúng mã sự kiện khi đồng bộ | Không tạo thêm đơn vị nhận; không cộng lại sản phẩm hoặc phụ kiện do sự kiện lặp |
| AC-08 | Hai vật thể mang cùng sê ri xuất hiện trong phiên kiểm | Ghi đủ hai vật thể quan sát, cảnh báo xung đột, không gộp mất một vật thể hoặc chấp nhận cả hai tự động |
| AC-09 | Hàng cấu hình không quản lý sê ri | Cho hoàn tất tiêu chí này với kết quả không áp dụng; không cần số sê ri giả |
| AC-10 | Mặt hàng bắt buộc sê ri nhưng nhãn không đọc được | Cho lưu hàng thực nhận và bằng chứng; không tự chuyển tiêu chí sê ri thành đạt hoặc không áp dụng |
| AC-11 | Hai điểm nhận ngoại tuyến cùng ghi một sê ri; sau đó đồng bộ | Giữ sự kiện, cảnh báo xung đột và chặn kết luận không đủ căn cứ; không có hai quan hệ lưu giữ mâu thuẫn cùng được xác nhận hợp lệ |
| AC-12 | Kết quả phụ kiện tới trước bản ghi đơn vị; hoặc kết quả cũ tới sau lần chốt mới | Chờ liên kết hoặc xử lý xung đột theo phiên bản; không tự tạo bộ hoàn tất và không âm thầm ghi đè kết quả mới |
| AC-13 | Một chiếc được phép trả nhưng kiện thực tế có hai chiếc | Ghi nhận đủ hai vật thể; chỉ phân bổ trong hạn mức, phần còn lại vào sai lệch ngoài phạm vi |
| AC-14 | Lịch sử xuất/giao thiếu sê ri hoặc mâu thuẫn với bằng chứng | Kết quả chưa đủ căn cứ được thể hiện riêng; người nhận không bị buộc chọn khớp hoặc sai để lưu phiếu |
| AC-15 | Kho chốt đối chiếu hàng trả trong khi đối soát COD còn chênh lệch | Lưu được hai kết quả độc lập; không xóa lệch tiền, không sửa số lượng hàng để khớp tiền và không tự phát lệnh hoàn |
| AC-16 | Người nhận không có quyền điều chỉnh sê ri dự kiến hoặc phê duyệt ngoại lệ | Bị chặn đúng thao tác đó nhưng vẫn lưu được quan sát thực tế; yêu cầu xử lý được chuyển tới vai trò có quyền |

Để nghiệm thu trọn luồng, cần kiểm tra cả màn hình nhận, nhật ký sự kiện, báo cáo tiến độ, vị trí giữ hàng và thông điệp gửi sang hệ thống liên quan. Một màn hình báo đúng nhưng sự kiện tích hợp vẫn phát “đã trả toàn bộ” là chưa đạt.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Quét mã kiện xong đánh dấu toàn đơn đã trả | Gộp kiện với đơn vị và yêu cầu trả; một kiện về làm đóng cả phần chưa nhận | Sai: kiện về = trả đủ. Đúng: ghi tiếp nhận kiện, mở kiểm theo dòng/đơn vị và hiển thị tiến độ đã nhận so với phạm vi cho phép |
| 2 | Mã hộp khớp nên bỏ qua sê ri trên thân | Nhầm vật chứa với vật thể; kho có thể xác nhận nhầm chiếc hoặc biến thể | Lưu riêng nhãn hộp và sê ri thân; nếu mâu thuẫn thì giữ xác minh, đính ảnh cùng phiên mở kiểm và chặn kết luận nhận dạng đạt |
| 3 | Thiếu lịch sử sê ri nhưng chọn “không áp dụng” để lưu được | Thiết kế chỉ có đạt/không đạt hoặc bắt nhập; dữ liệu chưa biết bị biến thành không quản lý sê ri | Thêm “chưa đủ căn cứ”, “không đọc được”; chỉ dùng “không áp dụng” theo cấu hình SKU đã xác nhận, không nhập sê ri giả |
| 4 | Mỗi lượt quét tăng số lượng một; hoặc gộp mọi vật thể trùng sê ri | Không tách sự kiện, lượt quan sát và vật thể; vừa có thể đếm dư vừa làm mất dấu hàng thực giữ | Gửi lại cùng `eventId` không cộng; lượt quét khác cùng đơn vị giữ 1 vật thể; hai vật thể thật dùng hai mã kiểm và tạo xung đột sê ri |
| 5 | Dùng tổng số túi/cáp để đánh dấu nhiều bộ cùng đủ | Thiếu phân bổ theo từng đơn vị và thiếu phiên bản cấu hình; một món bị dùng hai lần hoặc áp bộ mới cho hàng cũ | Giữ cấu hình giao dịch, đơn vị đếm và bảng phân bổ. Một túi gắn bộ A không đồng thời đáp ứng bộ B; nhận bổ sung không tăng sản phẩm chính |
| 6 | Sự kiện đến sau luôn ghi đè kết quả; ngoại tuyến vẫn hiện “đã xác minh” | Tin giờ nhận thay cho quan hệ phiên/phiên bản; kết quả cũ kéo lùi bản mới hoặc hàng chưa kiểm được đưa ra luồng bán | Hiển thị chưa đồng bộ, giữ hàng ở khu chờ; chờ sự kiện tiền đề, xử lý bản cũ theo phiên bản và lưu điều chỉnh có lý do, không ghi đè im lặng |
| 7 | Chốt đúng hàng đồng thời hoàn tiền hoặc xóa lệch COD | Gộp kết quả kiểm nhận với quyết định tài chính; khó truy khoản thu và có thể hoàn khi chưa được phép | Phát kết quả theo đơn vị cho bước xử lý, giữ số COD phải thu/thực thu và hồ sơ chênh lệch riêng; chỉ hoàn theo quyết định được phân quyền |

## Bài thực hành

Mỗi bài dưới đây là một tình huống giả định độc lập; không cộng dữ kiện giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Liên kết đúng phạm vi nhận trả

Đơn `OR-710` có 3 bình giữ nhiệt cùng SKU `BOT-500-BLU`, mỗi bộ gồm 1 bình và 1 nắp, không quản lý sê ri. Bằng chứng của lần giao `DL-710-01` xác nhận giao thành công 2 bình trong kiện `PK-O-710-A` theo vận đơn `WB-O-710`; bình thứ ba thuộc kiện `PK-O-710-B` chưa giao thành công và đang quay về theo luồng giao thất bại. Yêu cầu đã duyệt `RT-710-V1` cho trả 1 trong 2 bình đã giao. Kiện trả `PK-R-710` theo vận đơn `WB-R-710`, phiếu `RC-710`, chứa đúng 1 bình màu xanh và 1 nắp phù hợp. Chưa có bước kiểm tình trạng hoặc quyết định hoàn tiền.

1. Lập một dòng kết quả liên kết đủ đơn, dòng SKU, lần giao, kiện/vận đơn chiều đi và chiều trả, yêu cầu trả và phiếu nhận.
2. Ghi số lượng được phép trả, thực nhận, đối chiếu đạt và trạng thái kiểm sê ri; nêu hai tác vụ chưa được suy ra từ kết quả này.
3. Giải thích vì sao bình thứ ba không được tính vào yêu cầu `RT-710-V1` chỉ vì cũng đang quay về.

### Bài 2. Quét ngoại tuyến và đồng bộ sai thứ tự

`RT-720-V1` cho nhận 1 loa `SPK-Y`, sê ri `SY0720`, kèm 1 cáp. Thiết bị được phép nhận ngoại tuyến và tạo đơn vị `IU-720-01`. Lúc 09:03 nhân viên chưa thấy cáp nên lưu kết quả phiên kiểm v1; lúc 09:05 tìm thấy cáp dưới đệm trong cùng phiên mở kiện, chụp bằng chứng và ghi phiên kiểm v2 đủ cáp. Dữ liệu gốc và sê ri chưa được xác minh trực tuyến trong thời gian mất mạng. Bảng sự kiện đồng bộ:

| Mã sự kiện | Nội dung, thời điểm quan sát | Giờ máy chủ nhận |
|---|---|---|
| `E-720-2` | Kiểm phụ kiện v2: có 1 cáp, tham chiếu `IU-720-01`, 09:05 | 09:11 |
| `E-720-1` | Tạo đơn vị và ghi sê ri quan sát `SY0720`, 09:00 | 09:12 |
| `E-720-2` | Gửi lại nguyên sự kiện v2, không phải cáp thứ hai | 09:13 |
| `E-720-3` | Kiểm phụ kiện v1: thiếu cáp, 09:03 | 09:14 |

Sau kết nối, yêu cầu vẫn hiệu lực, sê ri khớp lịch sử giao, không có xung đột lưu giữ; ảnh tìm thấy cáp v2 đủ căn cứ được người kiểm xác nhận. Chưa kiểm tình trạng và chưa có quyết định tài chính.

1. Lập bảng xử lý bốn lần nhận sự kiện: lưu chờ gì, liên kết gì, bỏ qua tác động lặp nào và giữ bản cũ thế nào.
2. Nêu số sản phẩm chính, số cáp và kết quả sau khi xác minh; phân biệt với trạng thái cần hiển thị khi còn ngoại tuyến.
3. Viết 3 tiêu chí Given–When–Then để chặn chốt sớm, cộng lặp và kéo lùi kết quả mới.

### Bài 3. Hai vật thể, một sê ri ngoài phạm vi và thiếu túi

Không cộng dữ kiện của bài tập này với ca `OR-481` ở trên.

Đơn `OR-620` đã giao thành công hai tai nghe cùng SKU `HP-Z-WHT`, sê ri `HZ0011` và `HZ0012`. Mỗi bộ cần một tai nghe, một cáp và một túi vải; hai phụ kiện này không quản lý sê ri. Yêu cầu `RT-620` cho trả cả hai đơn vị. Quy tắc giả định: chỉ kết luận đủ bộ khi đúng sê ri và đủ cả hai phụ kiện, thiếu thì giữ xử lý; chưa cho phép thay thế sê ri.

Kho nhận một kiện trong phiếu `RC-620` và phân tách được hai vật thể:

- Khay A: tai nghe `HZ0011`, một cáp đúng loại, không có túi.
- Khay B: tai nghe `HZ0099`, một cáp đúng loại và một túi đúng loại. Chưa tìm thấy `HZ0012`.
- Nhân viên quét `HZ0011` hai lần; máy chủ nhận một trong hai sự kiện thêm một lần nữa do gửi lại.
- Chưa có phê duyệt chuyển túi ở khay B sang bộ A, chưa có kiện bổ sung và chưa có quyết định xử lý cuối.

Hãy xác định:

1. Kho đang giữ bao nhiêu sản phẩm chính? Có thể báo đã nhận đúng hai đơn vị được phép trả không?
2. Kết quả nhận dạng và phụ kiện của từng khay là gì?
3. Tổng có mấy cáp, mấy túi và những món đó đã được phân bổ ra sao?
4. Những gì phải bị chặn trước khi có xác minh hoặc phê duyệt tiếp theo?
5. Cần giữ bằng chứng nào để bàn giao ca mà không mất ngữ cảnh?

### Bài 4. Thiết kế nhận trả khi giao một phần và lệch COD

Đơn `OR-740` có 2 đèn bàn `LAMP-T`, sê ri `TL401`, `TL402`, đơn giá 600.000 đồng/chiếc. Lần giao `DL-740-01` chỉ giao thành công `TL401` trong kiện `PK-O-740-A`; `TL402` thuộc kiện `PK-O-740-B` giao thất bại và đang được hãng vận chuyển giữ theo hồ sơ riêng. COD phải thu của lần giao thành công là 600.000 đồng nhưng bảng kê chỉ ghi thực thu 560.000 đồng, chưa xác minh lý do. Yêu cầu `RT-740-V1` chỉ cho trả `TL401` với 1 bộ nguồn đi kèm.

Kho nhận `PK-R-740` theo `WB-R-740`, lập `RC-740`: thân đèn mang `TL401`, hộp mang `TL402`, SKU/biến thể đúng, có 1 bộ nguồn đúng loại. Quy trình giả định yêu cầu giữ xác minh nếu nhãn hộp và thân mâu thuẫn. Nhân viên nhận không có quyền sửa căn cứ hoặc phê duyệt ngoại lệ. Chưa có bằng chứng hay quyết định bổ sung.

1. Lập bảng quyết định ít nhất 4 quy tắc, bao gồm: phạm vi thực giao; xung đột hộp/thân; phụ kiện; COD. Mỗi dòng nêu dữ kiện, kết quả và việc được phép/bị chặn.
2. Viết 3 tiêu chí Given–When–Then cho chuyển trạng thái và quyền; không tự giả định người phụ trách đã giải quyết xong.
3. Lập nội dung bàn giao ngắn gồm số lượng vật lý, vị trí chờ, bằng chứng phải giữ, vai trò tiếp theo và chênh lệch tiền cần đối soát.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

1. Dòng kết quả: `OR-710 / BOT-500-BLU / DL-710-01 / PK-O-710-A / WB-O-710 / RT-710-V1 / PK-R-710 / WB-R-710 / RC-710`. Cần liên kết hai chiều riêng vì vận đơn trả không phải lần giao đi; nếu doanh nghiệp có mã dòng hàng thì giữ cả mã đó.
2. Được trả 1; sản phẩm chính thực nhận 1; đối chiếu nhận dạng/bộ đạt 1, với 1 nắp phân bổ cho bình; sê ri “không áp dụng” theo cấu hình, không nhập chuỗi giả. Không suy ra đã hoàn tiền hoặc nhập tồn bán được, vì chưa kiểm tình trạng và chưa có quyết định tương ứng. Cả đơn 3 chiếc không chuyển thành đã trả.
3. Bình thứ ba chưa được khách nhận, nên là hàng quay về do giao thất bại theo hồ sơ riêng. Tổng cùng SKU hoặc cùng hướng về kho không biến nó thành một lượt khách trả trong phạm vi 1 chiếc đã duyệt.

### Đáp án Bài 2

1. Bảng xử lý mong đợi:

| Lần máy chủ nhận | Xử lý và lý do |
|---|---|
| 09:11, `E-720-2` | Lưu chờ liên kết tiền đề `IU-720-01`; chưa tạo một bộ đạt vô chủ dù dữ liệu báo đủ cáp |
| 09:12, `E-720-1` | Tạo/liên kết đúng đơn vị, ghép sự kiện v2, đối chiếu căn cứ có hiệu lực và bằng chứng; không coi thời điểm đồng bộ là thời điểm quan sát |
| 09:13, `E-720-2` gửi lại | Nhận diện mã đã có, không cộng cáp hoặc tạo kết quả mới; có thể ghi dấu lần truyền lại phục vụ theo dõi |
| 09:14, `E-720-3` v1 | Gắn lịch sử đúng phiên bản; ghi thiếu cáp tại 09:03 nhưng không ghi đè v2 đã có ảnh cáp tại 09:05. Nếu bằng chứng không giải thích được khác biệt thì mở xung đột thay vì tự bỏ qua |

2. Sau khi xác minh đủ các căn cứ đã nêu: sản phẩm chính 1, cáp phù hợp 1, đối chiếu đạt 1; chưa đồng nghĩa được bán lại hoặc hoàn tiền. Khi ngoại tuyến chỉ thể hiện hàng đã nhận, quan sát đã lưu và chưa xác minh/chưa đồng bộ, giữ ở vị trí chờ; không ghi kết luận khớp trực tuyến khi chưa kiểm được.
3. Ba tiêu chí mẫu: (a) Given chưa có `IU-720-01`, When nhận v2, Then lưu chờ và chưa phát kết quả đạt. (b) Given `E-720-2` đã xử lý, When nhận lại cùng mã, Then lượng cáp vẫn 1, lượng loa vẫn 1. (c) Given v2 có bằng chứng hợp lệ, When v1 đến muộn, Then giữ v1 trong lịch sử và kết quả hiện hành vẫn theo v2, không kéo lùi chỉ vì v1 đến sau.

### Đáp án Bài 3

1. Kho đang giữ hai sản phẩm chính thực tế; quét lặp không tạo chiếc thứ ba. Chỉ một đơn vị có sê ri trùng phạm vi đã duyệt là `HZ0011`. Không báo đã nhận đúng đủ hai đơn vị được phép trả vì `HZ0012` chưa được xác nhận về kho và `HZ0099` đang có sai lệch.
2. Khay A đúng sê ri, đủ cáp nhưng thiếu một túi. Khay B có sê ri khác phạm vi, dù phụ kiện quan sát đủ theo cấu hình một bộ. Chưa có khay nào đủ toàn bộ điều kiện giả định để kết luận đạt.
3. Thực tế có hai cáp và một túi. Một cáp đang gắn với khay A; một cáp và một túi đang gắn với khay B. Không lấy tổng một túi để tự đánh dấu bộ A đã đủ, rồi đồng thời giữ kết quả đủ túi cho B.
4. Chặn kết luận cả yêu cầu đạt, tự sửa sê ri dự kiến, tự tăng số lượng bằng quét trùng, tự chuyển túi không có phân bổ và các tác vụ tài chính/nhập tồn yêu cầu điều kiện chưa thỏa. Vẫn phải cho ghi nhận đủ vật thể thực tế cùng vị trí giữ và sai lệch.
5. Giữ liên kết kiện, phiếu, khay, sê ri trên thân từng chiếc, bảng kiểm phụ kiện từng khay, ảnh theo phiên mở kiểm, nhật ký quét có mã sự kiện và người chịu trách nhiệm tiếp theo. Lịch sử phải phân biệt lần quét mới với lần truyền lại.

### Đáp án Bài 4

1. Bảng quyết định mẫu:

| Quy tắc | Dữ kiện và kết quả | Được phép / bị chặn |
|---|---|---|
| Phạm vi | POD chỉ xác nhận `TL401` đã giao, yêu cầu chỉ cho trả đơn vị này | Liên kết `RC-740` với đơn vị thực giao; không ghi `TL402` đã được khách trả hoặc đóng cả đơn |
| Hộp/thân | Thân `TL401` khớp, hộp `TL402` mâu thuẫn; kết luận nhận dạng còn chờ xác minh theo quy trình giả định | Lưu cả hai quan sát và ảnh, giữ hàng; chặn chốt đạt và sửa sê ri dự kiến bằng quyền nhân viên nhận |
| Phụ kiện | Có 1 bộ nguồn phù hợp, phân bổ cho đơn vị đang kiểm | Ghi phụ kiện đủ nhưng không dùng kết quả này để bỏ qua xung đột nhận dạng hoặc tăng sản phẩm chính |
| COD | Phải thu 600.000, bảng kê 560.000, thiếu đối soát 40.000 đồng | Mở/chuyển hồ sơ chênh lệch cho tài chính; không sửa kiểm hàng, tự bù vào hoàn tiền hoặc đổi lịch sử thu để làm khớp |

2. Ba tiêu chí mẫu: (a) Given nhãn hộp/thân mâu thuẫn, When lưu phiếu, Then ghi thực nhận 1 và chuyển chờ xác minh tại vị trí đã khai, không phát đạt. (b) Given nhân viên không có quyền chỉnh căn cứ, When thử đổi sê ri dự kiến, Then chặn thao tác và lưu được quan sát ban đầu để chuyển người có quyền. (c) Given COD lệch 40.000 đồng và kiểm hàng đang chờ, When chốt bàn giao ca, Then giữ hai luồng xử lý riêng, không tự hoàn tiền, không đóng cả yêu cầu hoặc đưa hàng thành tồn bán được.
3. Bàn giao: đang giữ 1 đèn và 1 bộ nguồn, tại một vị trí chờ xác minh được ghi mã cụ thể trong phiếu; lưu `RC-740 / PK-R-740 / WB-R-740 / RT-740-V1`, ảnh nhãn hộp và thân trong phiên mở kiểm, bảng phụ kiện, nhật ký quét, tham chiếu POD và bảng kê COD. Người phụ trách xác minh tiếp nhận xung đột nhận dạng, tài chính tiếp nhận khoản chênh 40.000 đồng; nhân viên ca sau ký nhận giữ hàng. Vị trí thực tế và người nhận bàn giao phải được điền khi vận hành, không bịa rằng đã có quyết định giải quyết.

</details>

## Câu hỏi tự kiểm tra

1. Chữ ký nhận một kiện chưa mở xác nhận được điều gì, và chưa xác nhận được điều gì về hàng bên trong?
2. Vì sao đúng SKU và cùng màu chưa đủ kết luận đúng đơn vị được phép trả khi sản phẩm quản lý sê ri?
3. “Không áp dụng sê ri”, “không đọc được sê ri” và “chưa có căn cứ để đối chiếu” khác nhau như thế nào?
4. Vì sao bộ phụ kiện của giao dịch cũ không nên được kiểm mặc định theo danh mục hiện hành?
5. Hai lần truyền cùng sự kiện và hai vật thể có cùng sê ri phải được xử lý khác nhau ra sao?
6. Nếu đối chiếu hàng trả đạt nhưng bảng kê COD còn lệch, có được tự sửa kết quả hàng hoặc phát hoàn tiền để bù trừ không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chữ ký xác nhận phạm vi bàn giao được ghi, chẳng hạn nhận một kiện và tình trạng niêm phong ngoài. Nó chưa chứng minh số lượng, phụ kiện hoặc sê ri bên trong vì chưa mở kiểm và chưa có bằng chứng tương ứng.
2. SKU và màu xác định loại/biến thể, còn sê ri gắn với đơn vị thực giao và phạm vi yêu cầu trả. Hai chiếc cùng loại vẫn có thể thuộc hai hành trình hoặc hai yêu cầu khác nhau, nên phải so đúng sê ri và lịch sử.
3. Không áp dụng là cấu hình hợp lệ của mặt hàng; không đọc được là quan sát nhãn không đọc được trên mặt hàng cần kiểm; chưa có căn cứ là thiếu lịch sử hay kết nối để so sánh. Hai trạng thái sau không được đổi thành “đạt” hoặc “không áp dụng” chỉ để lưu phiếu.
4. Phụ kiện hoặc đơn vị đếm có thể đổi giữa các phiên bản bộ hàng. Giữ cấu hình áp dụng lúc giao hoặc căn cứ đã phê duyệt giúp không kết luận khách trả thiếu một món vốn không có trong bộ đã mua.
5. Cùng sự kiện gửi lại không tạo vật thể hoặc tăng lượng hàng; hai vật thể thật phải có hai mã đơn vị kiểm và được ghi nhận đủ. Sê ri trùng tạo xung đột cần xác minh, không phải lý do gộp mất một vật thể hoặc tự chấp nhận cả hai.
6. Không. Kết quả kiểm là bằng chứng về hàng, bảng kê COD là căn cứ thu tiền và hoàn tiền là quyết định có điều kiện/quyền riêng. Giữ kết quả đúng sự thật, mở đối soát khoản lệch và chỉ thực hiện tác vụ tài chính theo phê duyệt hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Truy từ từng đơn vị kiểm tới đúng dòng hàng, kiện, vận đơn hai chiều, lần giao thực tế và phiên bản yêu cầu được phép trả.
- [ ] Căn cứ dự kiến giữ đúng cấu hình bộ, số lượng và đơn vị đếm của giao dịch; không áp ngược danh mục mới khi kiểm giao dịch cũ.
- [ ] Kiểm riêng SKU/biến thể, sê ri trên thân và nhãn hộp; có ảnh và nhánh chờ xác minh khi hai nhãn mâu thuẫn.
- [ ] Phân biệt không áp dụng, chưa kiểm, không đọc được, thiếu căn cứ và sê ri không khớp; lưu được phiếu mà không ép nhập sê ri giả.
- [ ] Lưu đủ vật thể thực nhận kể cả hàng dư/ngoài phạm vi; phụ kiện có lượng quan sát, lượng phù hợp và phân bổ không dùng hai lần.
- [ ] Nhận một phần hoặc nhận bổ sung chỉ cập nhật đúng phần tương ứng; sản phẩm chính không tăng khi chỉ nhận thêm phụ kiện và không đóng cả đơn sớm.
- [ ] Thử gửi lại cùng mã sự kiện, quét mới cùng vật thể và hai vật thể trùng sê ri; lượng hàng và cảnh báo đúng cho cả ba trường hợp.
- [ ] Thử mất mạng và đảo thứ tự đồng bộ; kết quả chưa xác minh bị chặn chốt, sự kiện chờ được liên kết, bản cũ không ghi đè im lặng bản mới.
- [ ] Hàng chờ có mã vị trí, người giữ/người xử lý và bàn giao có xác nhận; chỉnh sửa sau chốt giữ giá trị cũ, lý do, bằng chứng và kiểm tra quyền.
- [ ] Báo cáo và thông điệp tích hợp nêu kết quả theo đơn vị; kiểm hàng đạt không tự phát hoàn tiền, xóa lệch COD hoặc nhập tồn bán được khi chưa đủ điều kiện.

## Kết luận

Kiểm nhận hàng trả có giá trị khi kho lưu được cả điều phải nhận lẫn điều thực sự đã nhận. Đúng SKU chưa đủ nếu sai đơn vị sê ri; đúng sản phẩm chính chưa đủ nếu thiếu phụ kiện bắt buộc; đã ký nhận kiện chưa đủ để xác nhận nội dung bên trong.

Yêu cầu nghiệp vụ tốt giúp hàng luôn có hồ sơ, vị trí và người chịu trách nhiệm, kể cả khi chưa đủ căn cứ chấp nhận trả. Nhật ký quét, bằng chứng giao hàng và kết quả kiểm nhận phải liên kết được theo từng đơn vị, còn quyết định hoàn tiền, COD và nhập tồn đi theo điều kiện riêng đã được phê duyệt. Nhờ vậy, nhận một phần, quét lặp hoặc đồng bộ chậm không làm sai lịch sử hàng hóa và trách nhiệm bàn giao.

## Tài liệu tham khảo

1. [GS1 General Specifications](https://ref.gs1.org/standards/genspecs/) — Tra cứu quy tắc nhận dạng GS1 và trường số sê ri, đặc biệt AI (21), khi xác nhận cách đọc/ghép mã sản phẩm với mã đơn vị. Mã SKU và sê ri giả định trong bài không mặc nhiên là mã GS1.
2. [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/) — Tra cứu mô hình ghi nhận và chia sẻ sự kiện truy vết để xác định vật thể, thời gian, địa điểm và bối cảnh nghiệp vụ trong chuỗi bàn giao.
3. [GS1 Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/) — Tra cứu từ vựng bước nghiệp vụ và tình trạng như kiểm tra, sai lệch loại hàng/số lượng/đơn vị khi chuẩn hóa kết quả kiểm nhận.

Các chuẩn trên hỗ trợ nhận dạng và truy vết; không thay thế chính sách đổi trả, điều kiện hoàn tiền hoặc ma trận thẩm quyền mà doanh nghiệp phải xác nhận riêng.
