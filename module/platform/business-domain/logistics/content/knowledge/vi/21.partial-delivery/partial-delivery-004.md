# Ghi bằng chứng giao nhận theo từng kiện hoặc từng dòng hàng

> **Trọng tâm bài học:** Gắn bằng chứng giao nhận với đúng lần giao, phiên bản bảng kê, kiện hoặc dòng hàng và số lượng được xác nhận. **Nguyên tắc cốt lõi:** Không suy từ một chữ ký hoặc lượt quét ra toàn bộ vận đơn đã giao, tiền đã thu đủ hay hàng từ chối đã về kho; mỗi kết luận phải được kiểm chứng trên đúng phạm vi bằng chứng.

## Mục tiêu học tập

- Phân biệt bằng chứng cấp kiện với bằng chứng cấp dòng hàng và chọn cấp phù hợp với quyền nhận một phần.
- Thiết kế bản xác nhận chỉ rõ phạm vi, số lượng, phiên bản bảng kê và mức kiểm đếm, không bao phủ nhầm phần chưa giao.
- Tính số lượng nhận, không nhận, còn lại và COD theo từng dòng để kiểm tra cân bằng hàng và tiền.
- Tách kết quả giao hàng, tình trạng bằng chứng, trách nhiệm giữ hàng và kết quả thu hộ thành các điều kiện nghiệm thu độc lập.
- Kiểm chứng luồng quét trùng, sự kiện sai thứ tự, mất kết nối và sửa sai bằng chứng bằng kết quả quan sát được.

## Vấn đề cần giải quyết trong giao một phần

Một ảnh người nhận cầm hàng, một chữ ký cuối chuyến hoặc trạng thái “đã giao” trên vận đơn chưa trả lời được câu hỏi quan trọng nhất khi giao một phần: **người nhận thực sự đã nhận những kiện nào, những dòng hàng nào và bao nhiêu đơn vị?**

Nếu bằng chứng chỉ gắn ở cấp vận đơn, bộ phận chăm sóc khách hàng có thể hiểu nhầm rằng cả ba kiện đã giao, kho hoàn không biết phải nhận lại kiện nào, còn bộ phận đối soát thu hộ tính tiền cho cả phần khách chưa nhận. Bài toán nghiệp vụ không nằm ở việc thu thập thật nhiều ảnh mà ở việc gắn đúng bằng chứng với đúng đối tượng và đúng kết quả giao nhận.

Bài này tập trung vào cách xác định phạm vi bằng chứng, liên kết hàng thực tế với dữ liệu, xử lý ngoại lệ và viết tiêu chí nghiệm thu cho nghiệp vụ giao một phần. Các chính sách về mở kiện, nhận một phần, thu hộ và lưu bằng chứng trong ví dụ là **giả định thiết kế để học**, không phải quy định chung của mọi doanh nghiệp logistics.

## 1. Xác định đúng đối tượng được chứng minh

Không dùng đơn hàng, kiện hàng, vận đơn và lần giao thay thế cho nhau.

| Đối tượng | Ý nghĩa trong bài toán | Điều bằng chứng có thể gắn vào |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có các dòng hàng và số lượng đặt | Kết quả đáp ứng theo dòng hàng; không mặc nhiên phản ánh mọi lần giao |
| Dòng hàng của đơn | Một dòng có mã riêng, mặt hàng, đơn vị tính và số lượng | Số lượng thực nhận, không nhận, lý do và cơ sở tính tiền của dòng đó |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao | Kiện nào đã được giao, tình trạng niêm phong, ai đang giữ kiện hoặc phần còn lại |
| Vận đơn | Hồ sơ vận chuyển quản lý một phạm vi hàng hoặc một tập kiện | Kết quả tổng hợp từ các kiện, không thay thế bằng chứng chi tiết |
| Lần giao | Một lần nhân viên giao tiếp cận và xử lý một phạm vi hàng cụ thể | Thời điểm, người giao, người nhận, kết quả và bằng chứng của lần đó |
| Bản ghi bằng chứng | Hồ sơ chứng minh một hành vi hoặc kết quả xác định | Danh sách kiện/dòng hàng, số lượng, xác nhận, tệp và phiên bản được xác nhận |

Một đơn hàng có thể được chia sang nhiều vận đơn. Một dòng hàng có thể nằm trong nhiều kiện. Một kiện có thể chứa nhiều dòng hàng. Cùng một kiện có thể xuất hiện trong nhiều lần giao nhưng không vì thế được cộng số lượng nhận hàng nhiều lần.

Vì vậy, liên kết tối thiểu không chỉ là “ảnh thuộc đơn nào” mà phải trả lời được:

> Bằng chứng này thuộc lần giao nào, xác nhận kiện hoặc phần dòng hàng nào, với số lượng và kết quả nào, theo bảng kê phiên bản nào?

Nếu theo dõi linh kiện hoặc hàng có số sê-ri, có thể cần thêm mã từng đơn vị. Không nên bắt mọi mặt hàng thông thường phải có số sê-ri chỉ để bù cho thiếu liên kết dòng hàng và kiện hàng.

## 2. Chọn cấp độ bằng chứng theo khả năng nhận một phần

### Bằng chứng cấp kiện

Phù hợp khi kiện là đơn vị giao nhận không chia nhỏ trong lần giao: người nhận nhận hoặc từ chối toàn kiện. Bản ghi cần nhận diện rõ mã kiện, lần giao, kết quả, tình trạng kiện và người xác nhận.

Ví dụ: một vận đơn có kiện K-A và K-B. Người nhận nhận K-A, từ chối K-B. Chữ ký phải xác nhận danh sách chứa K-A; kết quả từ chối K-B được ghi riêng cùng lý do và bên đang giữ K-B. Không hiển thị một dòng duy nhất “đã nhận vận đơn” rồi coi cả hai kiện đã giao.

Mã quét chỉ chứng minh rằng một mã đã được đọc tại một thao tác. **Quét mã kiện không tự chứng minh người nhận đã nhận kiện.** Tương tự, ảnh kiện tại địa chỉ giao không tự chứng minh việc bàn giao đã hoàn tất.

### Bằng chứng cấp dòng hàng và số lượng

Cần dùng khi người nhận có thể nhận một phần bên trong kiện, hoặc khi điều kiện thương mại yêu cầu xác nhận theo từng dòng. Mỗi dòng kết quả cần có:

- Mã dòng hàng ổn định, không chỉ tên hoặc mã mặt hàng.
- Kiện nguồn hoặc phân bổ đóng gói chứa phần hàng đó.
- Số lượng có trong phạm vi lần giao và đơn vị tính.
- Số lượng nhận, số lượng không nhận và lý do tương ứng.
- Mức xác nhận: đã kiểm đếm trực tiếp hay chỉ nhận nguyên kiện theo bảng kê.

Hai dòng cùng một mã mặt hàng vẫn có thể khác giá, chương trình bán hoặc nguồn xuất. Không gộp chúng chỉ vì tên giống nhau. Nếu cùng một dòng bị chia vào hai kiện, bằng chứng phải cho phép truy ra phần nhận đến từ kiện nào để kho xác định phần còn lại.

### Kết hợp hai cấp mà không cộng hai lần

Trong một lần giao, hệ thống có thể sử dụng bằng chứng cấp kiện cho kiện nhận nguyên và bằng chứng cấp dòng cho kiện được mở để nhận một phần. Quan hệ cha-con phải rõ: bản ghi cấp kiện mô tả kết quả của kiện; các dòng chi tiết mô tả nội dung của chính kết quả đó. Không cộng số lượng từ cả bản ghi cha và các dòng con như hai lần giao riêng.

Khi kiện còn niêm phong, việc khách nhận nguyên kiện không đồng nghĩa khách đã kiểm đủ từng sản phẩm bên trong. Nếu chính sách cho phép suy ra kết quả đáp ứng dòng hàng từ bảng kê đóng gói, phải giữ nguồn suy ra và mức xác nhận. Không hiển thị “khách đã kiểm đủ hàng” nếu bằng chứng chỉ là “khách nhận nguyên kiện”.

Quyền mở kiện và quyền nhận một phần cần được xác định trước. Nếu khách yêu cầu nhận hai món trong kiện nhưng dịch vụ chỉ cho nhận hoặc từ chối nguyên kiện, nhân viên phải đi theo luồng xin xử lý ngoại lệ hoặc từ chối thao tác chia nhỏ, không tự biến việc quét kiện thành xác nhận từng món.

## 3. Liên kết bảng kê, kết quả và bằng chứng

### Bảng kê giao phải có phiên bản

Trước khi giao, cần biết chính xác hàng nào được giao cho nhân viên mang đi. Bảng kê phải thể hiện mã vận đơn, mã kiện, dòng hàng, số lượng phân bổ và phiên bản hoặc mốc chốt dữ liệu.

Nếu kho đổi cách đóng gói trong khi nhân viên đang đi giao, ứng dụng không được âm thầm thay bảng kê cũ bằng bảng kê mới rồi giữ chữ ký cũ. Chữ ký đã có phải còn truy được về đúng danh sách mà người nhận đã xác nhận. Sai lệch giữa hàng đang giữ và bảng kê mới cần được đưa vào xử lý ngoại lệ.

### Mô hình dữ liệu nghiệp vụ tham chiếu

Tên trường dưới đây nhằm làm rõ ý nghĩa nghiệp vụ, không bắt buộc một cách triển khai kỹ thuật cụ thể.

| Nhóm dữ liệu | Trường hoặc liên kết cần cân nhắc | Mục đích vận hành |
|---|---|---|
| Định danh | Mã đơn, mã dòng đơn, mã vận đơn, mã kiện, mã phân bổ đóng gói, mã lần giao | Tránh gán nhầm cùng mặt hàng ở các kiện hoặc lần giao khác nhau |
| Phạm vi | Phiên bản bảng kê; danh sách đối tượng được xác nhận | Biết chữ ký, ảnh hoặc mã xác nhận áp dụng cho phần nào |
| Kết quả dòng | Số lượng thuộc lần giao, số nhận, số không nhận, số chưa xác định, đơn vị tính | Cân bằng hàng và phát hiện phần bị bỏ sót |
| Kết quả kiện | Nhận nguyên kiện, nhận một phần, chưa bàn giao; tình trạng niêm phong | Phân biệt bàn giao vật lý với xác nhận nội dung |
| Xác nhận | Người giao, vai trò người nhận, cách xác nhận, thời điểm xác nhận | Xác định ai thực hiện và ai xác nhận hành vi |
| Tệp bằng chứng | Mã tệp, loại tệp, liên kết hồ sơ, trạng thái tải lên, dấu kiểm tra toàn vẹn nếu có | Tệp mở được, không bị tráo và đúng hồ sơ |
| Thời gian | Thời điểm phát sinh, thời điểm ghi trên thiết bị, thời điểm hệ thống nhận; múi giờ | Phân biệt giao thực tế với lúc đồng bộ |
| Truy vết sự kiện | Mã sự kiện, khóa chống gửi lặp, thiết bị, người thao tác, số thứ tự nếu có | Không cộng trùng và điều tra chuỗi cập nhật |
| Ngoại lệ | Lý do không nhận, thiếu bằng chứng, chênh lệch, người xử lý và quyết định | Không ép nhân viên tạo dữ liệu giả để kết thúc |
| Hàng còn lại | Mã kiện/túi chứa, số lượng, vị trí hoặc bên đang giữ, liên kết bàn giao tiếp theo | Theo dõi trách nhiệm cho phần chưa giao |
| Thu hộ | Số phải thu của phần nhận, số ghi nhận thực thu, phương thức và bằng chứng thu tiền | Tách nhận hàng khỏi nhận tiền |
| Sửa sai | Bản ghi bị thay thế, lý do, người duyệt, bằng chứng mới nếu cần | Giữ lịch sử thay vì ghi đè |

Không phải mọi nhóm đều do nhân viên nhập tay. Liên kết có thể được điền từ bảng kê đã chốt, nhưng nhân viên phải nhìn thấy và xác nhận đúng phần hàng thực tế trước khi hoàn tất.

### Một chữ ký có thể xác nhận nhiều dòng

Không nhất thiết bắt ký riêng từng dòng. Một chữ ký có thể bao phủ cả bảng kê nhận hàng nếu:

1. Danh sách, số lượng và kết quả được hiển thị rõ trước khi ký.
2. Bản kê được chốt tại thời điểm ký, không tiếp tục sửa âm thầm.
3. Bằng chứng lưu được danh sách cụ thể, không chỉ một đường dẫn đến bảng kê luôn thay đổi.
4. Phần nhận và phần không nhận được phân biệt rõ; nội dung chữ ký không tuyên bố nhận toàn bộ.
5. Nếu sửa làm thay đổi nội dung đã được xác nhận, hệ thống yêu cầu luồng hiệu chỉnh phù hợp và xác nhận lại phần bị thay đổi.

Ảnh chụp, chữ ký hoặc mã xác nhận chỉ có giá trị trong phạm vi nghiệp vụ mà chúng được gắn. Một ảnh không cần chụp riêng cho từng dòng nếu ảnh và bảng kê đã liên kết đủ rõ. Ngược lại, nhiều ảnh rời rạc không có liên kết số lượng vẫn có thể không đủ để giải quyết tranh chấp.

## 4. Luồng ghi nhận tại điểm giao

Sơ đồ dưới đây tách việc ghi nhận tại điểm giao khỏi việc hồ sơ trung tâm đủ điều kiện xác nhận. Nhánh chờ bằng chứng không được làm mất dấu hàng đã bàn giao thực tế.

```mermaid
flowchart TD
    A["Mở lần giao và bảng kê có phiên bản"] --> B{"Kiện thuộc phạm vi được giao?"}
    B -- "Không" --> X["Giữ nhật ký quét và xử lý ngoại lệ; không gán kết quả giao"]
    B -- "Có" --> C["Ghi kết quả theo kiện hoặc dòng được phép"]
    C --> D["Chốt danh sách và lấy xác nhận đúng phạm vi"]
    D --> E["Ghi phải thu, thực thu và chênh lệch COD"]
    E --> F["Nhận diện phần còn lại và bên đang giữ"]
    F --> G{"Hồ sơ trung tâm đủ bằng chứng và qua kiểm tra xung đột?"}
    G -- "Chưa" --> H["Giữ kết quả thực tế chờ xác minh; đồng bộ hoặc xử lý xung đột"]
    H --> G
    G -- "Đủ" --> I["Xác nhận kết quả giao; theo dõi ngoại lệ COD riêng"]
```

### Bước 1: Kiểm tra đúng chuyến và đúng hàng

Nhân viên mở lần giao đang xử lý, quét kiện và đối chiếu với bảng kê. Nếu quét một kiện không thuộc phạm vi được giao, hệ thống phải cảnh báo trước khi ghi nhận bàn giao. Không tự thêm kiện đó vào kết quả chỉ vì cùng địa chỉ hoặc cùng tên người nhận.

Nếu kiện đáng lẽ có nhưng thực tế không có trên xe, ghi nhận thiếu trong phạm vi chuẩn bị hoặc bàn giao nội bộ. Không gán lý do “khách từ chối” để làm cân bằng số lượng.

### Bước 2: Ghi kết quả theo cấp được phép

Nhân viên chọn nhận nguyên kiện hoặc mở chi tiết dòng hàng theo chính sách. Với từng phần hàng, ghi số lượng thực nhận, số lượng không nhận và lý do. Hệ thống cần ngăn số lượng âm, vượt phần có thể giao hoặc dùng sai đơn vị tính.

Lý do phải phản ánh đúng sự kiện: khách từ chối, hàng hư hỏng nhìn thấy, thiếu so với bảng kê, không có người nhận hoặc chưa thực hiện giao là các tình huống khác nhau. Không biến “chưa kiểm đếm” thành “thiếu hàng” nếu chưa có căn cứ.

### Bước 3: Chốt danh sách để người nhận xác nhận

Trước khi lấy bằng chứng, hiển thị bản tóm tắt gồm kiện đã nhận, dòng hàng và số lượng nhận, phần không nhận, số phải thu theo chính sách. Cho phép sửa trước khi xác nhận; sau khi xác nhận, sửa qua phiên bản mới có truy vết.

Nếu người nhận ký thay, lưu vai trò hoặc quan hệ theo chính sách nhận hộ. Không tự ghi người đặt hàng là người ký nếu người xác nhận thực tế là người khác. Khi không thể có loại bằng chứng chuẩn, dùng luồng ngoại lệ được duyệt; không ký thay khách và không tái dùng ảnh hoặc chữ ký từ lần giao trước.

### Bước 4: Ghi nhận tiền riêng với hàng

Số phải thu được xác định từ phần hàng nhận và quy tắc giá, giảm giá, phí của đơn. Không mặc định lấy tỷ lệ số món nhận nhân với tổng COD, vì từng dòng có thể khác giá và phí không nhất thiết chia đều.

Nhân viên ghi số thực thu, phương thức và tham chiếu thu tiền. Bằng chứng nhận hàng không tự là biên nhận tiền. Nếu bản xác nhận gộp cả hàng và tiền, phải thể hiện rõ hai nội dung và số tiền thực tế, không đánh dấu “đã thu đủ” bằng việc người nhận chỉ ký nhận hàng.

### Bước 5: Xác định phần hàng còn lại và bên giữ

Với kiện bị từ chối nguyên, giữ mã kiện và tình trạng thực tế. Với kiện đã mở và còn hàng, xác định cách đóng gói lại, mã nhận diện và liên kết với kiện nguồn. Khi tạo kiện/túi hoàn mới, giữ quan hệ nguồn, số lượng chuyển sang và lịch sử bàn giao; không để cả kiện nguồn lẫn kiện mới cùng đại diện cho một lượng hàng còn lại.

Ghi nhận “chờ hoàn” chưa chứng minh kho hoàn đã nhận hàng. Trách nhiệm của nhân viên giao chỉ kết thúc cho phần còn lại khi có bàn giao tiếp theo theo quy định.

### Bước 6: Kiểm tra đủ bằng chứng trước khi xác nhận kết quả

Hệ thống kiểm tra dữ liệu, khả năng truy cập tệp, phạm vi xác nhận và điều kiện chuyển trạng thái. Nếu mạng yếu, phải phân biệt bằng chứng đã lưu trên thiết bị với bằng chứng đã được hệ thống trung tâm tiếp nhận, không hiển thị một biểu tượng “xong” chung cho cả hai.

## 5. Các bất biến cần thống nhất trước khi viết yêu cầu

### Cân bằng số lượng trong một lần giao

Với một phân bổ hàng thuộc phạm vi lần giao:

```text
Số lượng trong phạm vi lần giao
  = Số lượng nhận
  + Số lượng không nhận
  + Số lượng chưa xác định kết quả
```

Mọi số lượng phải cùng đơn vị tính đã thống nhất. Nếu đổi từ thùng sang chiếc, cần quy đổi theo cấu hình và phiên bản được chấp nhận, không để nhân viên tự suy đoán.

Khi kết thúc đánh giá đủ phạm vi lần giao, số lượng chưa xác định phải bằng 0. Nếu cho phép kết thúc có phần chưa đánh giá, kết quả phải thể hiện đúng “chưa thực hiện/chờ xử lý”, không được coi là giao hết. Mỗi phần không nhận cần lý do và thông tin hàng đang ở đâu hoặc đang được xử lý ngoại lệ thế nào.

### Không cộng dồn kết quả từ chối qua các lần giao

Một món có thể bị từ chối ở lần thứ nhất rồi được nhận ở lần thứ hai. Số từ chối của từng lần là lịch sử, không phải lượng hàng mới phát sinh. Số đã nhận lũy kế chỉ tính các bản ghi nhận hàng có hiệu lực, không trùng và chưa bị thay thế theo quy trình sửa sai.

```text
Số đã nhận có hiệu lực của dòng
  <= Số lượng dòng được phép đáp ứng sau các điều chỉnh hợp lệ
```

Phần có thể giao tiếp phải tính từ số còn lại, có xét điều chỉnh được duyệt. Khi hai thiết bị cùng cố ghi nhận cùng một phần hàng, hệ thống cần phát hiện xung đột, không nhận cả hai chỉ vì mỗi bản ghi riêng lẻ đều nhỏ hơn số lượng đơn.

### Không gộp bốn chiều trạng thái

| Chiều trạng thái | Ví dụ kết quả | Không được suy ra tự động |
|---|---|---|
| Giao hàng | Giao đủ, giao một phần, chưa giao | Có chữ ký không có nghĩa tất cả kiện đã giao |
| Bằng chứng | Đang lưu cục bộ, chờ tải, đủ điều kiện, thiếu hoặc tranh chấp | Có đường dẫn tệp không có nghĩa tệp mở được và đúng nội dung |
| Tiền thu hộ | Chưa thu, ghi nhận thực thu, lệch tiền, đã đối soát | Đã giao không có nghĩa đã thu đủ hoặc đã nộp tiền |
| Trách nhiệm giữ hàng | Người giao đang giữ, chờ bàn giao, kho đã nhận phần hoàn | Khách từ chối không có nghĩa kho đã nhận lại |

Một lần giao có thể kết thúc với kết quả giao một phần và hồ sơ lệch COD còn mở, nếu chính sách cho phép. Không cần giữ mọi trạng thái logistics ở “đang giao” chỉ để biểu thị một vấn đề tiền; nhưng phải chặn những bước như xác nhận thu đủ hoặc hoàn tất đối soát khi điều kiện chưa đạt.

## 6. Sản phẩm mẫu: ba kiện, nhận một phần một kiện

### Dữ kiện và chính sách giả định

Đơn DH-204 có một vận đơn VD-204-A, mang đi giao ở lần LG-01. Bảng kê phiên bản BK-03 chứa:

| Kiện | Dòng đơn | Mặt hàng | Số lượng | Đơn giá thu hộ | Thành tiền |
|---|---|---|---:|---:|---:|
| K01 | H01 | Áo | 2 chiếc | 120.000 đồng | 240.000 đồng |
| K02 | H02 | Khăn | 3 chiếc | 80.000 đồng | 240.000 đồng |
| K03 | H03 | Đèn bàn | 1 chiếc | 300.000 đồng | 300.000 đồng |
| Tổng | | | 6 đơn vị | | 780.000 đồng |

Tổng 6 đơn vị chỉ dùng để kiểm tra số học của tình huống, không dùng thay chỉ tiêu riêng của từng loại hàng. Không có giảm giá; phí giao đã thanh toán trước, không nằm trong COD. Người bán cho phép mở kiểm và nhận một phần theo dòng hàng. Phần bị từ chối được chuyển về theo quy trình hoàn, không tự lên lịch giao lại.

Người nhận kiểm đếm và nhận đủ 2 áo; nhận 2 trong 3 khăn; từ chối 1 khăn còn lại và cả kiện đèn. Lý do từ chối khăn là không còn nhu cầu, lý do từ chối kiện đèn là hộp móp nhìn thấy. Chỉ ghi tình trạng hộp, không kết luận đèn bên trong hỏng nếu chưa kiểm tra.

### Kết quả phải được biểu diễn

| Kiện/dòng | Trong phạm vi | Nhận | Không nhận | Chưa xác định | Bằng chứng và xử lý phần còn lại |
|---|---:|---:|---:|---:|---|
| K01/H01 | 2 | 2 | 0 | 0 | Xác nhận nhận 2 áo, gắn LG-01 và BK-03 |
| K02/H02 | 3 | 2 | 1 | 0 | Xác nhận nhận 2 khăn; ghi riêng 1 khăn không nhận; phần còn lại đóng vào K02-R1 |
| K03/H03 | 1 | 0 | 1 | 0 | Ghi từ chối nguyên kiện, lý do và ảnh tình trạng hộp theo chính sách; nhân viên tiếp tục giữ K03 |

Bản kê nhận hàng được chốt có thể dùng một chữ ký chung cho H01 nhận 2 và H02 nhận 2. Nội dung phải hiển thị H03 nhận 0, đồng thời phân biệt phần từ chối. Không ghi “đã nhận đủ 6 sản phẩm”.

K02 nhận một phần; K01 giao đủ; K03 chưa bàn giao cho người nhận. VD-204-A và DH-204 có kết quả giao một phần vì trong ví dụ chúng bao phủ đúng toàn bộ phạm vi đang xét. Trong hệ thống thực, kết quả đơn hàng còn phải xét các vận đơn khác của đơn nếu có.

### Kiểm tra COD và hàng còn lại

```text
COD phải thu cho phần nhận
  = 2 × 120.000 + 2 × 80.000
  = 400.000 đồng

Giá trị hàng không nhận
  = 1 × 80.000 + 1 × 300.000
  = 380.000 đồng

400.000 + 380.000 = 780.000 đồng
```

Giả sử nhân viên ghi nhận thực thu 370.000 đồng tiền mặt. Chênh lệch so với số phải thu là 30.000 đồng. Hệ thống lưu số thực thu 370.000 và mở ngoại lệ chênh lệch, không sửa số lượng nhận để làm khớp tiền và không tự chuyển COD thành đã thu đủ.

Chênh lệch này chưa đủ kết luận khách còn nợ hoặc nhân viên đã làm mất tiền. Phải đối chiếu bằng chứng thu tiền, thông tin người nhận và các bản ghi liên quan theo quy trình điều tra. Chữ ký nhận 4 đơn vị hàng không tự xác nhận đã trả 400.000 đồng.

Sau khi giao:

- Người nhận giữ 2 áo và 2 khăn.
- Nhân viên giữ 1 khăn trong K02-R1, có quan hệ nguồn từ K02, và giữ K03 nguyên kiện.
- Kho hoàn chưa được ghi là đã nhận hai phần hàng này cho đến khi phát sinh bàn giao thực tế.
- Trạng thái giao một phần có thể được xác nhận khi hồ sơ nhận hàng đạt yêu cầu; ngoại lệ COD vẫn còn mở độc lập.

Nếu nhân viên quét lại K02 hoặc gửi lại bản ghi xác nhận, số khăn đã nhận vẫn là 2, không tăng thành 4.

### Bộ hồ sơ đầu ra và bước bàn giao khép kín

Các mã bổ sung dưới đây là mã minh họa trong chính tình huống DH-204, không phải chứng từ thật. Hồ sơ có thể được bàn giao cho đội vận hành dưới dạng các bản ghi liên kết sau:

| Hồ sơ | Nội dung chốt và điều kiện có hiệu lực |
|---|---|
| XN-LG01-01: bản xác nhận nhận hàng | Gắn DH-204, VD-204-A, LG-01, BK-03; thể hiện K01/H01 nhận 2/2, K02/H02 nhận 2/3, K03/H03 nhận 0/1. Người nhận xác nhận phần nhận 2 áo và 2 khăn đã kiểm đếm; phần không nhận hiển thị riêng cùng lý do. Lưu bản kê chốt và liên kết chữ ký, không chỉ liên kết tới bảng kê động. |
| TC-LG01-01: phần không nhận | H02 không nhận 1, lý do không còn nhu cầu, chuyển vào K02-R1 nguồn K02/H02; H03 không nhận 1, K03 nguyên kiện, lý do hộp móp nhìn thấy. Ảnh tình trạng gắn K03 và LG-01, không dùng để kết luận đèn bị hỏng. |
| TH-LG01-01: ghi nhận tiền | Phải thu 400.000 đồng, ghi nhận thực thu 370.000 đồng tiền mặt, thiếu so với phải thu 30.000 đồng; gắn tham chiếu chứng từ thu tiền riêng. Nếu chưa có chứng từ đủ thì đánh dấu chờ xác minh, không dùng chữ ký nhận hàng thay thế. |
| SK-LG01-01: sự kiện xác nhận | Gắn bản kê chốt và các hồ sơ trên; có mã hành vi ổn định, thời điểm phát sinh và thời điểm tiếp nhận. Gửi lại SK-LG01-01 chỉ trả lại kết quả cũ; quét kiểm kê K02 không tạo thêm số nhận. |
| BG-HOAN-01: bàn giao phần còn lại | Ở bước tiếp theo của ví dụ, kho kiểm đếm nhận 1 khăn trong K02-R1 và xác nhận nhận 1 kiện K03 còn niêm phong, hộp móp; nội dung đèn vẫn theo bảng kê, chưa xác nhận đã kiểm bên trong. Biên bản gắn kiện nguồn, bên giao, bên nhận và mức kiểm đếm thực tế. |

Trước BG-HOAN-01, nhân viên giao vẫn giữ K02-R1 và K03. Sau khi biên bản được hai bên xác nhận theo chính sách, trách nhiệm giữ đúng hai phần hàng chuyển sang kho; không sinh thêm 1 khăn hoặc 1 đèn chỉ vì tạo mã hồ sơ mới. Kết quả khách nhận vẫn là 2 áo và 2 khăn, không thay đổi khi hàng hoàn về kho. Cuối chuỗi này, kết quả giao là một phần, hồ sơ bằng chứng nhận hàng đủ điều kiện khi tệp bắt buộc truy cập được; ngoại lệ COD 30.000 đồng vẫn mở cho đến khi có kết luận đối soát.

**Các lựa chọn thiết kế và lý do:**

1. Chốt phạm vi XN-LG01-01 theo BK-03 để chữ ký không tự chạy theo bản kê được sửa sau đó; một chữ ký có thể bao phủ nhiều dòng mà vẫn xác định được số thực nhận.
2. Tách XN-LG01-01 khỏi TH-LG01-01 để không suy ra khách đã trả 400.000 đồng từ bằng chứng đã nhận hàng, đồng thời không sửa hàng để cân tiền.
3. Giữ quan hệ K02 → K02-R1 và chỉ chuyển trách nhiệm theo BG-HOAN-01 để tra được 1 khăn còn lại mà không đếm kép kiện nguồn và kiện hoàn.
4. Phân biệt mã hành vi SK-LG01-01 với nhật ký quét để lần gửi lại không làm tăng số lượng, trong khi vẫn giữ được dấu vết kiểm kê.

**Nhánh ngoại lệ:** Nếu tệp chữ ký của XN-LG01-01 chưa lên trung tâm, vẫn lưu sự kiện thực tế và phần hàng đang do từng bên giữ nhưng hồ sơ bằng chứng là chờ đồng bộ, chưa đạt điều kiện xác nhận trung tâm. Khi tệp tới, kiểm tra liên kết LG-01/BK-03 và khả năng mở tệp trước khi duyệt; nếu BK-04 xuất hiện thì không gán chữ ký BK-03 sang BK-04. Mọi xung đột phải có quyết định xử lý hoặc xác nhận lại phạm vi thay đổi, không lấy bản gửi sau tự ghi đè.

## 7. Xử lý quét trùng, sai thứ tự và mất kết nối

### Quét trùng và gửi lại không phải một loại sự kiện

Quét mã có thể là kiểm tra hàng trên xe, mở màn hình chi tiết, bàn giao hoặc kiểm kê cuối ca. Cùng một mã xuất hiện hai lần chưa đủ kết luận là hai lần nhận hàng. Hệ thống cần biết loại thao tác, đối tượng, lần giao và mã sự kiện.

| Tình huống | Cách hiểu nghiệp vụ | Kết quả mong muốn |
|---|---|---|
| Cùng yêu cầu xác nhận được gửi lại do mạng chập chờn | Một hành vi được truyền nhiều lần | Trả về kết quả đã ghi, không thêm số nhận hay thêm tiền |
| Quét lại cùng kiện trong LG-01 để kiểm tra | Một thao tác kiểm tra khác | Có thể lưu nhật ký quét nhưng không tạo thêm bàn giao |
| Tạo bản nhận mới cho phần hàng đã được nhận | Có khả năng trùng nghiệp vụ dù mã sự kiện khác | Chặn hoặc đưa vào kiểm tra xung đột theo số còn lại |
| Cùng kiện xuất hiện ở LG-02 | Có thể là lần giao tiếp theo hợp lệ | Chỉ cho nhận phần còn lại, không lặp phần đã giao ở LG-01 |

Khóa chống gửi lặp giúp loại một yêu cầu lặp nguyên trạng; kiểm tra giới hạn số lượng và quan hệ đối tượng mới giúp phát hiện hai yêu cầu khác mã nhưng cùng cố giao một phần hàng.

### Sự kiện đến sai thứ tự

Ví dụ, máy chủ nhận kết quả giao một phần trước khi nhận bản quét xuất xe do dữ liệu xuất xe đồng bộ chậm. Không dùng duy nhất thứ tự nhận trên máy chủ để kết luận nhân viên giao trước khi nhận hàng hoặc để kéo trạng thái từ “giao một phần” về “đã xuất xe”.

Cần giữ riêng thời điểm phát sinh và thời điểm hệ thống nhận, liên kết sự kiện với cùng lần giao và xem điều kiện phụ thuộc. Sự kiện đến muộn có thể bổ sung lịch sử; không được tự ghi đè kết quả mới hơn chỉ vì nó vừa đến. Nếu thực sự thiếu chứng cứ bàn giao hàng cho nhân viên, ghi ngoại lệ trách nhiệm và yêu cầu xử lý, không bịa thêm quét xuất xe.

Đồng hồ thiết bị có thể lệch. Thời gian trên thiết bị, vị trí hoặc thứ tự cục bộ là dữ kiện hỗ trợ, không phải căn cứ duy nhất để tự giải quyết mọi xung đột. Khi không phân biệt được gửi lặp với hai hành vi khác nhau, giữ dữ liệu và chuyển kiểm tra thay vì tự chọn một kết quả bất lợi cho người nhận hoặc nhân viên.

### Mất kết nối tại điểm giao

Luồng ngoại tuyến cần thống nhất trước khi vận hành:

1. Dùng bảng kê đã lưu và nhận diện rõ phiên bản đang có. Không cho mở rộng tùy ý sang kiện ngoài phạm vi được phép.
2. Lưu bền vững kết quả, danh sách xác nhận và tệp bằng chứng tại thiết bị; mỗi hành vi có mã ổn định để gửi lại.
3. Hiển thị “đã ghi tại thiết bị, chờ đồng bộ” và cho nhân viên thấy phần còn thiếu. Không tuyên bố máy chủ đã xác nhận khi chưa có phản hồi.
4. Khi có mạng, đồng bộ dữ liệu và tệp, kiểm tra đủ liên kết rồi mới xác nhận hồ sơ trung tâm đạt điều kiện.
5. Nếu có điều chỉnh hoặc kết quả khác từ thiết bị khác, giữ bản đã ghi và chuyển xử lý xung đột; không âm thầm ghi đè bằng bản gửi sau.

Nếu dữ liệu dòng đã tới nhưng ảnh bắt buộc chưa tải xong, bằng chứng vẫn đang thiếu. Nếu chính sách cho phép bằng chứng thay thế khi lỗi thiết bị, phải định nghĩa ai duyệt và loại chứng cứ thay thế nào, không mặc định rằng nhân viên có thể bỏ qua điều kiện.

Giao nhận vật lý đã xảy ra vẫn phải được phản ánh là sự kiện thực tế đang chờ xác minh, thay vì biến mất khỏi theo dõi. Ngược lại, ghi nhận ngoại tuyến chưa đủ để cho hệ thống phân phối lại chính phần hàng đó sang một người giao khác mà không kiểm tra.

## 8. Sửa sai và xử lý bằng chứng không đủ

Sửa lỗi phải giữ được câu chuyện nghiệp vụ trước và sau điều chỉnh.

- **Nhập nhầm số lượng trước khi khách xác nhận:** sửa kết quả, tính lại tiền và hiển thị bản kê đúng trước khi lấy bằng chứng.
- **Nhập khác số lượng trên bản kê khách đã xác nhận:** đối chiếu bản kê gốc; sửa bằng bản ghi hiệu chỉnh có lý do và quyền phù hợp. Không thay tệp gốc để làm như dữ liệu ban đầu đã đúng.
- **Thay đổi chính nội dung khách đã xác nhận:** tạo phiên bản mới, chỉ rõ phần thay đổi và lấy lại xác nhận cần thiết theo chính sách. Chữ ký cũ không tự áp dụng cho số lượng hoặc tiền mới.
- **Tệp nhòe, không mở được, sai kiện hoặc sai lần giao:** đánh dấu chưa đủ, liên hệ xử lý theo luồng được phép. Không lấy một ảnh khác “trông giống” để bù vào.
- **Người nhận phản ánh sai kết quả:** mở hồ sơ tranh chấp gắn với đúng dòng/kiện và lần giao, giữ bằng chứng cũ cùng quyết định xử lý. Không coi phản ánh là tự động phủ nhận mọi phần nhận khác.

Nếu một số lượng đã giao bị điều chỉnh do nhập sai, hệ thống phải kiểm tra tác động đến số còn lại, COD và bàn giao hoàn. Đây là hiệu chỉnh dữ liệu. Việc khách thực sự trả lại một món sau khi đã nhận là một nghiệp vụ trả hàng riêng, không được xóa lịch sử lần giao để mô tả thành chưa từng nhận.

Dấu kiểm tra toàn vẹn của tệp có thể giúp phát hiện tệp bị thay đổi so với bản đã lưu. Nó không tự chứng minh ảnh là đúng sự kiện, người ký có thẩm quyền hay số lượng trong ảnh chính xác. Những kết luận đó vẫn cần liên kết nghiệp vụ và quy trình xác minh.

## 9. Tiêu chí nghiệm thu gắn với vận hành

Tiêu chí cần nêu kết quả quan sát được trên chi tiết hàng, bằng chứng và trạng thái tổng hợp, không chỉ “lưu thành công”.

### Nhận một phần trong kiện

```text
Cho trước:
- LG-01 sử dụng BK-03; K02 chứa H02 số lượng 3 chiếc.
- Dịch vụ cho phép nhận một phần; H02 chưa có số lượng nhận có hiệu lực.
Khi:
- Nhân viên ghi nhận nhận 2, không nhận 1 và lý do hợp lệ.
- Người nhận xác nhận đúng bản kê đó; các bằng chứng bắt buộc đã được tiếp nhận.
Thì:
- K02 thể hiện nhận một phần; H02 đã nhận có hiệu lực là 2.
- Bản xác nhận truy được về LG-01, BK-03, K02 và H02.
- Phần còn lại 1 chiếc có bên giữ và nhận diện đóng gói phù hợp.
- Không có nơi nào hiển thị khách đã nhận đủ 3 chiếc H02.
```

### Bảng kiểm nghiệm thu mở rộng

| Ca kiểm tra | Kết quả phải quan sát được |
|---|---|
| Một chữ ký cho K01/H01 và phần nhận K02/H02 | Mở lại bằng chứng thấy đúng danh sách và số lượng đã ký; không bao phủ phần từ chối như đã nhận |
| Nhận nguyên kiện còn niêm phong | Ghi đúng mức xác nhận nguyên kiện; không tự mô tả đã kiểm đếm sản phẩm |
| Ghi nhận 4 chiếc H02 khi chỉ còn 3 được phép giao | Không xác nhận vượt; thông báo chỉ rõ số còn có thể giao |
| Gửi lại cùng yêu cầu nhận 2 chiếc H02 | Chỉ tồn tại một kết quả có hiệu lực; số nhận và số phải thu không tăng |
| Hai sự kiện khác mã cùng nhận trùng phần H02 | Phát hiện theo giới hạn và phạm vi; không duyệt cả hai nếu làm vượt lượng được phép |
| Quét lại kiện để kiểm kê | Có thể thêm nhật ký quét nhưng không làm tăng kết quả nhận |
| Nhận bản quét xuất xe sau kết quả giao | Lịch sử giữ đủ hai mốc; trạng thái giao không lùi một cách máy móc |
| Có kết quả dòng nhưng thiếu tệp bắt buộc | Hồ sơ hiển thị chờ/thiếu bằng chứng, chưa đạt điều kiện xác nhận tương ứng |
| Ngoại tuyến rồi gửi lại sau khi có mạng | Bảo toàn mã sự kiện và bản kê được xác nhận; không tạo thêm lần nhận hoặc mất tệp |
| Bảng kê bị đổi trong khi thiết bị ngoại tuyến | Không gán chữ ký cũ vào phiên bản mới; sai lệch được hiển thị để xử lý |
| COD phải thu 400.000, ghi nhận thực thu 370.000 | Ghi rõ lệch 30.000; không đánh dấu thu đủ, không sửa số lượng hàng để cân tiền |
| K02-R1 được tạo chứa 1 khăn | Truy được nguồn K02/H02; không tính cả K02 và K02-R1 thành hai lượng hàng còn lại |
| Nhân viên kết thúc lần giao nhưng chưa bàn giao hàng hoàn | Hàng còn lại vẫn thuộc trách nhiệm giữ của nhân viên; kho chưa được ghi đã nhận |
| Sửa kết quả sau khi đã ký | Thấy bản cũ, lý do, người sửa/duyệt và bản có hiệu lực; phạm vi chữ ký được kiểm tra lại |

Cần kiểm tra cả màn hình nhân viên giao, tra cứu hỗ trợ khách hàng, dữ liệu kho hoàn và đầu vào đối soát COD. Một màn hình chi tiết đúng nhưng bảng kê cuối ca vẫn in “giao đủ” là lỗi nghiệp vụ chưa được giải quyết.

## 10. Bảo vệ bằng chứng và quyền truy cập

Bằng chứng giao nhận có thể chứa tên, số liên hệ, địa chỉ, chữ ký, hình ảnh hoặc thông tin thanh toán. Chỉ thu thập những dữ liệu thực sự cần để chứng minh hành vi giao nhận theo chính sách áp dụng.

- Ưu tiên ảnh kiện, mã nhận diện và tình trạng liên quan; không yêu cầu ảnh khuôn mặt hoặc giấy tờ tùy thân theo thói quen nếu nghiệp vụ không cần.
- Khi dùng vị trí, ghi nhận theo khả năng và chính sách thiết bị; không coi thiếu vị trí là lý do để nhân viên nhập vị trí giả.
- Người xử lý hàng hoàn thường cần biết mã kiện, nội dung còn lại và tình trạng; không mặc nhiên cần xem toàn bộ chữ ký hoặc thông tin thanh toán của khách.
- Quy định ai được xem, tải, bổ sung hoặc đánh dấu bằng chứng không hợp lệ. Quyền hiệu chỉnh kết quả không đồng nghĩa được xóa dấu vết.
- Thống nhất thời hạn lưu, phạm vi chia sẻ và xử lý yêu cầu truy xuất theo hợp đồng, chính sách và yêu cầu áp dụng. Không tự đặt một thời hạn chung cho mọi loại đơn.

Quyền tra cứu phải đủ cho điều tra tranh chấp nhưng không làm ảnh bằng chứng trở thành dữ liệu công khai qua một liên kết ai cũng có thể mở.

## 11. Đầu ra phân tích cần bàn giao

Để các bên vận hành thống nhất cách hiểu, BA nên bàn giao một bộ mô tả gọn nhưng liên kết được với nhau:

1. **Bảng chọn cấp bằng chứng:** loại dịch vụ nào nhận nguyên kiện, loại nào cho nhận theo dòng; điều kiện mở kiện và nhận hộ.
2. **Sơ đồ liên kết hàng:** đơn, dòng đơn, vận đơn, kiện, phân bổ đóng gói, lần giao, kết quả và bằng chứng; xử lý kiện tách sau giao một phần.
3. **Quy tắc phạm vi xác nhận:** một chữ ký bao phủ những dòng nào, bản kê được chốt ra sao, khi nào phải xác nhận lại.
4. **Bảng chuyển trạng thái và điều kiện chặn:** tách giao hàng, bằng chứng, tiền và trách nhiệm giữ hàng; quy định hồ sơ nào còn được phép kết thúc có ngoại lệ.
5. **Ma trận ngoại lệ và quyền xử lý:** quét trùng, vượt số lượng, tệp thiếu, bảng kê thay đổi, offline, tranh chấp và chênh COD.
6. **Bộ ví dụ và tiêu chí nghiệm thu:** có số liệu cân được, danh sách hàng còn lại và cách kiểm tra trên bảng kê vận hành.

Các câu hỏi cần chốt với người phụ trách giao nhận, kho và đối soát gồm: nhận một phần có được phép không; ai chịu trách nhiệm cập nhật bảng kê; khách xác nhận nguyên kiện hay nội dung; phần từ chối được chứa và bàn giao thế nào; trường hợp nào được dùng bằng chứng thay thế; và dữ liệu nào khiến hệ thống chưa được xác nhận đã giao hoặc đã thu đủ.

Điểm cốt lõi là **mỗi kết luận phải có đúng phạm vi bằng chứng**. Chứng minh đã nhận một kiện không phải chứng minh đã nhận cả vận đơn. Chứng minh đã nhận hai món không phải chứng minh đã trả đủ tiền. Chỉ khi hàng, bằng chứng, tiền và trách nhiệm giữ phần còn lại được liên kết rõ, kết quả giao một phần mới đủ tin cậy để vận hành và đối soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy một chữ ký “nhận vận đơn” rồi đánh dấu tất cả kiện đã giao | Phạm vi xác nhận bị gộp ở cấp cha; phần bị từ chối có thể bị tính là đã nhận và mất khỏi danh sách hoàn | Sai: VD-204-A giao đủ. Đúng: chốt H01 nhận 2, H02 nhận 2, H03 nhận 0 trên BK-03; tổng hợp vận đơn thành giao một phần. |
| Cộng số lượng ở kết quả cấp kiện với các dòng con, hoặc coi quét lại là nhận thêm | Nhầm quan hệ tổng hợp với hai giao dịch; báo cáo vượt lượng thực giao | Chọn một nguồn số lượng có hiệu lực theo phân bổ; bản cấp kiện chỉ tổng hợp dòng con. Quét kiểm kê chỉ thêm nhật ký, không thêm số nhận. |
| Tính COD bằng tỷ lệ tổng số món nhận | Các món khác giá, phí và giảm giá có quy tắc riêng; số phải thu bị sai | Với DH-204, tính 2 × 120.000 + 2 × 80.000 = 400.000 đồng, không lấy 4/6 × 780.000 = 520.000 đồng. Tách số thực thu và chênh lệch. |
| Hiện “bằng chứng đầy đủ” ngay khi lưu ảnh cục bộ hoặc có đường dẫn tệp | Máy chủ chưa nhận tệp, tệp hỏng hoặc liên kết sai; hỗ trợ khách hàng không mở được bằng chứng | Hiển thị chờ đồng bộ/thiếu tệp; chỉ xác nhận đủ khi tệp bắt buộc mở được và gắn đúng lần giao, phạm vi, phiên bản đã ký. |
| Sự kiện xuất xe tới muộn kéo trạng thái giao một phần lùi về xuất xe | Dùng thời điểm tiếp nhận thay cho quan hệ nghiệp vụ; báo cáo cuối ca bỏ mất kết quả giao | Giữ cả thời điểm phát sinh và tiếp nhận; bổ sung lịch sử và kiểm tra phụ thuộc, không tự ghi đè kết quả có hiệu lực. Thiếu chứng cứ thì mở ngoại lệ. |
| Sửa bảng kê đã ký hoặc đổi người giữ hàng chỉ bằng trạng thái “chờ hoàn” | Chữ ký cũ bị áp vào nội dung mới, còn kho bị gán trách nhiệm khi chưa nhận | Tạo hiệu chỉnh có lý do, quyền duyệt và xác nhận lại khi thay phạm vi; chỉ đổi người giữ theo chứng từ bàn giao phần hàng thực tế. |
| Chụp giấy tờ hoặc chia sẻ toàn bộ chữ ký cho mọi bộ phận | Thu thập và cấp quyền quá nhu cầu, làm lộ dữ liệu cá nhân mà không cải thiện chứng minh số lượng | Ưu tiên mã kiện và phần hàng cần chứng minh; kho hoàn chỉ xem trường phục vụ nhận hàng, cấp xem chữ ký theo vai trò khi có nhu cầu được phép. |

## Bài thực hành

Các bài dưới đây là bốn tình huống độc lập, không cộng dồn vào DH-204 hay cộng lẫn với nhau. Mỗi bài dùng hàng thông thường và dữ liệu giả định; không cần thu thập thông tin cá nhân thật.

1. **Chọn phạm vi bằng chứng.** LG-B1 sử dụng BK-B1 của VD-B1: K11 chứa L11 gồm 2 quyển vở, nhận nguyên kiện còn niêm phong; K12 chứa L12 gồm 4 khăn, được phép mở và nhận 3, từ chối 1. Không thu hộ. Đầu ra: bảng kết quả cho hai kiện, cấp bằng chứng và mức kiểm đếm; nội dung một chữ ký chung; danh sách phần còn lại và bên giữ ngay sau giao.
2. **Loại trùng nhưng không mất lịch sử.** LG-B2 có L21 số lượng được phép giao 5 chiếc. E21 ghi nhận nhận 2 chiếc đã có hiệu lực, sau đó E21 được gửi lại nguyên trạng; Q21 là quét kiểm kê kiện; E22 là yêu cầu nhận thêm 4 chiếc cùng phân bổ, không phải hiệu chỉnh. Chính sách không tự giảm lượng yêu cầu để cho qua. Đầu ra: quyết định với từng sự kiện, số nhận có hiệu lực và số còn có thể giao; chỉ rõ hai kiểm soát khác nhau ngăn trùng.
3. **Đồng bộ và sai phiên bản.** Thiết bị ghi ngoại tuyến E31 cho LG-B3/BK-07: L31 có 3 chiếc, nhận 1, không nhận 2; người nhận ký đúng danh sách này. Ảnh bắt buộc lưu cục bộ. Trung tâm lần lượt nhận dữ liệu E31, bản quét xuất xe đến muộn, rồi ảnh mở được; trong lúc đó BK-08 đổi số lượng phân bổ L31 thành 2 nhưng chưa được đối chiếu với hàng đã giao. Đầu ra: bảng tình trạng bằng chứng và điều kiện xác nhận trung tâm ở ba mốc tiếp nhận; cách giữ BK-07, số đã ghi thực tế và hai điều kiện giải quyết xung đột trước khi duyệt.
4. **Bộ quy tắc nghiệm thu tổng hợp.** LG-B4/BK-B4 có K41/L41 gồm 1 bình giá 150.000 đồng và K42/L42 gồm 3 sách giá 50.000 đồng/quyển. Cho phép kiểm và nhận một phần; không phí, không giảm giá. Khách nhận 1 bình và 2 sách, từ chối 1 sách; ghi nhận thực thu 240.000 đồng. Sách còn lại vào K42-R1, nhân viên giữ cho đến khi kho nhận đủ theo BG-B4. Đầu ra: bảng lượng, phải thu/thực thu/chênh lệch, phạm vi chữ ký, người giữ trước và sau BG-B4, cùng ba tiêu chí Cho trước–Khi–Thì cho COD, gửi lặp và bàn giao hoàn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Chọn phạm vi bằng chứng.** K11 nhận nguyên kiện: có thể suy ra L11 nhận 2 từ BK-B1 nếu chính sách cho phép, nhưng mức xác nhận là nhận kiện niêm phong, chưa kiểm từng vở. K12 nhận một phần: L12 nhận 3, không nhận 1, chưa xác định 0, kiểm đếm trực tiếp. Chữ ký chung gắn LG-B1/BK-B1, K11 nhận nguyên và K12 nhận 3 khăn; không tuyên bố đã kiểm đủ nội dung K11 hoặc đã nhận cả 4 khăn. Một khăn còn lại cần mã chứa, liên kết K12/L12 và vẫn do nhân viên giữ trước bàn giao; vì nhận một phần không tự tạo chứng cứ kho đã nhận hoàn.
2. **Loại trùng nhưng không mất lịch sử.** E21 ban đầu giữ hiệu lực; E21 gửi lại trả kết quả cũ, không tăng số nhận. Q21 được lưu là kiểm kê, không tạo nhận hàng. E22 vượt số còn lại 3 nên không được xác nhận nguyên yêu cầu 4; giữ dấu vết yêu cầu bị chặn/chờ giải quyết, không tự sửa thành 3. Số nhận vẫn 2, còn có thể giao 3. Mã hành vi ổn định loại gửi lại E21; kiểm tra lượng còn lại và xung đột phân bổ chặn E22 khác mã. Chỉ dùng một trong hai kiểm soát sẽ bỏ sót một kiểu trùng.
3. **Đồng bộ và sai phiên bản.** Bảng gợi ý tại ba mốc:

   | Mốc tiếp nhận | Bằng chứng và kết quả thực tế lưu giữ | Điều kiện xác nhận trung tâm |
   |---|---|---|
   | Chỉ E31 tới | Lưu nhận 1, không nhận 2 theo BK-07 như sự kiện thực tế chờ xác minh; thiếu ảnh | Chưa duyệt: thiếu tệp và có xung đột BK-08 |
   | Quét xuất xe tới muộn | Bổ sung lịch sử/kiểm tra trách nhiệm, không lùi hoặc xóa E31; vẫn thiếu ảnh | Chưa duyệt: tệp và xung đột vẫn chưa được xử lý |
   | Ảnh tới, mở được | Phần tệp đủ nếu đúng liên kết và chính sách; giữ nguyên phạm vi đã ký BK-07 | Chưa duyệt phạm vi do xung đột BK-08, không tự đổi tổng lượng thành 2 |

   Giữ nguyên bản ký BK-07 và cả BK-08. Hai điều kiện giải quyết là đối chiếu hàng/bàn giao để người có quyền chốt phân bổ có hiệu lực, và kiểm tra lại xác nhận tương ứng: giữ chữ ký cũ đúng BK-07 nếu không đổi nội dung đã ký, hoặc hiệu chỉnh có lịch sử và xác nhận lại nếu nội dung thay đổi. Không dùng việc tệp đã tới để bỏ qua xung đột nghiệp vụ.
4. **Bộ quy tắc nghiệm thu tổng hợp.** L41: phạm vi 1, nhận 1, không nhận 0; L42: phạm vi 3, nhận 2, không nhận 1; cả hai chưa xác định 0. Phải thu 150.000 + 2 × 50.000 = 250.000 đồng; thực thu 240.000, thiếu so với phải thu 10.000 đồng. Chữ ký xác nhận 1 bình, 2 sách theo LG-B4/BK-B4 và thể hiện 1 sách không nhận; không tự chứng minh đã trả đủ tiền. Kết quả giao là một phần. Trước BG-B4 nhân viên giữ 1 sách trong K42-R1, sau khi kho xác nhận nhận đủ theo BG-B4 thì kho giữ 1 sách, không đếm lại K42 thành lượng hoàn thứ hai. Ba tiêu chí:
   - Cho trước phải thu 250.000 đồng, khi ghi thực thu 240.000 đồng, thì lưu lệch 10.000, mở ngoại lệ và không đánh dấu thu đủ hoặc sửa số nhận.
   - Cho trước bản nhận có mã hành vi đã được ghi, khi gửi lại nguyên bản đó, thì số nhận L41/L42 vẫn là 1/2 và số phải thu vẫn 250.000 đồng; vì đây là truyền lại một hành vi.
   - Cho trước K42-R1 có 1 sách do nhân viên giữ, khi kho xác nhận nhận đúng phần đó theo BG-B4, thì chuyển người giữ sang kho, giữ quan hệ nguồn K42/L42 và không thay đổi số khách đã nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quét mã kiện tại địa chỉ giao chưa đủ để kết luận khách đã nhận kiện?
2. Khi nào một chữ ký có thể xác nhận nhiều dòng mà không cần ký riêng từng dòng?
3. Một dòng bị từ chối ở lần đầu rồi nhận ở lần sau: có cộng cả hai kết quả vào lượng đã giao không, vì sao?
4. Dấu kiểm tra toàn vẹn của ảnh có chứng minh ảnh ghi đúng lần giao và người ký đúng thẩm quyền không?
5. Vì sao thứ tự máy chủ nhận sự kiện không luôn là thứ tự nghiệp vụ thực tế?
6. Khác nhau thế nào giữa hiệu chỉnh số đã nhận bị nhập sai và khách trả lại hàng sau khi đã nhận đúng?
7. Kho hoàn cần nhận K02-R1 có mặc nhiên được xem toàn bộ chữ ký và chứng từ thu tiền của khách không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Quét chỉ chứng minh đã đọc một mã ở một thao tác, có thể là kiểm tra hoặc kiểm kê. Muốn kết luận nhận hàng phải có kết quả bàn giao, phạm vi và xác nhận phù hợp; ảnh hàng tại địa chỉ cũng không tự thay thế các yếu tố đó.
2. Khi người nhận thấy rõ danh sách, lượng nhận/không nhận và mức xác nhận trước khi ký; bản kê được chốt, truy được phiên bản và không thay âm thầm. Nhờ vậy một chữ ký bao phủ đúng nhiều dòng, không mở rộng sang phần từ chối.
3. Không. Từ chối là kết quả lịch sử của một lần, không phải số lượng giao mới; chỉ cộng kết quả nhận có hiệu lực, không trùng, chưa bị thay thế và không vượt phần được phép đáp ứng.
4. Không. Dấu kiểm tra giúp phát hiện tệp thay đổi so với bản đã lưu, không xác minh ngữ cảnh thực tế hoặc quyền người nhận. Vẫn cần liên kết đúng lần giao, phạm vi và quy trình xác minh.
5. Thiết bị có thể mất mạng, tải tệp chậm hoặc đồng hồ lệch. Phải xét thời điểm phát sinh, tiếp nhận và quan hệ phụ thuộc, nên một sự kiện tới muộn không tự được kéo trạng thái lùi hoặc ghi đè bằng chứng mới hơn.
6. Hiệu chỉnh sửa mô tả sai của một sự kiện đã xảy ra và phải giữ bản cũ cùng lý do, quyền duyệt. Trả hàng là một chuyển động hàng mới sau nhận; cần ghi nhận riêng để không xóa dấu vết giao đúng trước đó.
7. Không. Kho thường chỉ cần mã chứa, số lượng, tình trạng và quan hệ nguồn để nhận hàng. Quyền xem chữ ký hoặc tiền phải theo vai trò và mục đích được phép; tách quyền giúp đủ dữ kiện vận hành mà không lộ thông tin ngoài nhu cầu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả truy được về đúng lần giao, vận đơn, kiện/phân bổ, dòng hàng và phiên bản bảng kê được xác nhận.
- [ ] Quyền mở kiện/nhận một phần được kiểm tra; nhận nguyên kiện niêm phong không hiển thị thành đã kiểm đủ sản phẩm.
- [ ] Từng phân bổ cân bằng nhận + không nhận + chưa xác định bằng phạm vi, đúng đơn vị; không cho nhận âm hoặc vượt phần còn lại.
- [ ] Mở lại bản kê đã ký thấy đúng số lượng và phần từ chối; sửa bảng kê hiện tại không làm đổi phạm vi chữ ký cũ.
- [ ] Gửi lại cùng mã hành vi và quét kiểm kê không tăng số nhận hoặc tiền; sự kiện khác mã vẫn được kiểm tra trùng theo phân bổ.
- [ ] Sự kiện đến muộn bổ sung lịch sử mà không tự kéo lùi kết quả; xung đột giữ dữ liệu để người có quyền xử lý.
- [ ] Thử ngoại tuyến và thiếu tệp bắt buộc: trạng thái cục bộ/trung tâm rõ ràng, chưa đủ thì không hiển thị hồ sơ bằng chứng đã đạt.
- [ ] Tính COD theo dòng và chính sách; ghi riêng thực thu, chênh lệch và chứng từ tiền, không dùng chữ ký nhận hàng để suy thu đủ.
- [ ] Hàng còn lại có mã chứa, quan hệ nguồn và bên giữ; chỉ chuyển sang kho theo bàn giao thực tế, không đếm kép kiện nguồn/kiện hoàn.
- [ ] Hiệu chỉnh giữ bản cũ, lý do và quyền duyệt; quyền xem/tải bằng chứng, dữ liệu thu thập và thời hạn lưu được chốt theo nhu cầu được phép.

## Tài liệu tham khảo

- [GS1 — EPCIS, phiên bản 2.0](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện truy xuất hàng, thời điểm sự kiện và ghi nhận, đối tượng và bối cảnh nghiệp vụ để thiết kế nhật ký giao nhận. EPCIS không tự xác nhận chữ ký hay quy định cách chia COD.
- [GS1 — General Specifications](https://www.gs1.org/): Tra tài liệu General Specifications tại cổng GS1, phần SSCC và đơn vị logistics, để phân biệt mã kiện vật lý với mã mặt hàng và liên kết bảng kê. Mã nhận diện hỗ trợ truy vết chứ không thay bằng chứng đã giao.
- [W3C — PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra quan hệ giữa dữ liệu, hoạt động, tác nhân và phiên bản phát sinh để mô tả nguồn gốc bảng kê, bằng chứng và bản hiệu chỉnh. Đây là tài liệu mô hình truy nguyên, không phải quy định pháp lý về giá trị chữ ký giao nhận.

Các chính sách mở kiện, nhận hộ, bằng chứng thay thế, thu hộ và lưu trữ cần được doanh nghiệp chốt theo dịch vụ và yêu cầu áp dụng; không suy chúng thành quy tắc bắt buộc chung từ các nguồn mô hình trên.
