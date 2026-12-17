# Giao hàng tươi sống theo hạn sử dụng và thời gian người nhận có mặt

> **Trọng tâm bài học:** Đối chiếu hạn sử dụng do bên có trách nhiệm khai báo với lịch người nhận đã xác nhận cho đúng kiện và lần giao. **Nguyên tắc cốt lõi:** Chỉ công nhận chuyển trách nhiệm và lượng được nhận theo bằng chứng phù hợp; nhật ký quét, POD và COD phải cùng phạm vi, không thay thế lẫn nhau.

## Mục tiêu học tập

- Phân biệt đơn hàng, lô khai báo, kiện hàng, vận đơn và lần giao khi một đơn được nhận một phần.
- Xác định cửa sổ giao khả thi từ cam kết theo khai báo, lịch người nhận và khả năng phục vụ của vận hành.
- Thiết kế điều kiện chuyển trạng thái riêng cho trách nhiệm giữ, kết quả giao và COD.
- Kiểm chứng nhật ký quét khi gửi trùng, sai thứ tự hoặc đồng bộ sau thời gian mất kết nối.
- Lập tiêu chí nghiệm thu đối chiếu lượng trên POD, phần chưa giao và chênh lệch trên bảng kê COD.

Một đơn trái cây có thể đến đúng địa chỉ nhưng vẫn không hoàn tất giao hàng: người nhận chỉ có mặt vào khung giờ khác, một kiện có ngày sử dụng được khai báo khác kiện còn lại, hoặc người nhận chỉ đồng ý nhận một phần. Phân tích nghiệp vụ phải trả lời đồng thời ba câu hỏi: **kiện nào còn phù hợp với cam kết giao, có người nhận trong khung giờ nào, và ai đang chịu trách nhiệm giữ kiện**.

Bài học tập trung vào trái cây tươi thông thường mua từ cửa hàng bán lẻ. Hạn sử dụng trong bài là thông tin do bên có trách nhiệm khai báo và được ghi nhận có nguồn; lịch hẹn là cam kết nghiệp vụ với người nhận. Không suy từ hai thông tin này ra kết luận về độ an toàn hay chất lượng thực phẩm. Bài không hướng dẫn bảo quản, không đặt ngưỡng an toàn thực phẩm, không áp dụng cho mẫu bệnh phẩm, hàng nguy hiểm hoặc hàng vận chuyển lâm sàng.

## 1. Phân biệt đúng đối tượng trước khi đặt quy tắc giao

Trong logistics, không nên gắn toàn bộ hạn sử dụng, lịch hẹn và kết quả giao vào một dòng trạng thái của đơn hàng.

| Đối tượng | Ý nghĩa trong nghiệp vụ | Thông tin cần theo dõi trong bài này |
|---|---|---|
| Đơn hàng | Thỏa thuận mua bán và các dòng hàng khách đặt | Mã đơn, mặt hàng, lượng đặt, giá và điều kiện nhận một phần |
| Dòng hàng/lô khai báo | Phần hàng có cùng thuộc tính khai báo liên quan | Lượng, đơn vị tính, ngày hoặc thời điểm sử dụng được khai báo, bên khai báo, phiên bản |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét và bàn giao | Mã kiện, dòng hàng bên trong, lượng thực tế, tình trạng ghi nhận, người giữ hiện tại |
| Vận đơn | Hồ sơ tổ chức vận chuyển và đối soát theo phạm vi đã thống nhất | Mã vận đơn, các kiện liên quan, điểm giao, dịch vụ, yêu cầu COD |
| Lần giao | Một lần tiếp cận để thực hiện việc bàn giao cho người nhận | Mã lần giao, lịch hẹn áp dụng, kiện được mang đi, kết quả và bằng chứng |
| Lịch hẹn | Khoảng thời gian người nhận đã xác nhận có thể tiếp nhận | Từ lúc nào đến lúc nào, múi giờ, địa điểm, người xác nhận, phiên bản |
| Sự kiện bàn giao | Bản ghi về chuyển trách nhiệm giữ hàng | Bên giao, bên nhận, thời điểm, kiện và lượng, bằng chứng, ngoại lệ |

Một đơn có thể chia thành nhiều kiện. Một vận đơn trong ví dụ có thể chứa hai kiện nhưng hai kiện có kết quả khác nhau. Giao lại cùng kiện phải có mã lần giao mới; không tạo lại đơn hàng để che lịch sử giao trước. Nếu đơn vị vận hành dùng một vận đơn cho mỗi kiện, quan hệ mã thay đổi nhưng nguyên tắc theo dõi vật lý không đổi.

Hạn khai báo phải liên kết được đến lượng hàng cụ thể. Nếu một kiện chứa hai lô có ngày khác nhau, lưu cả hai. Không thay tất cả bằng ngày muộn nhất. Khi quy tắc nhận hàng không cho phép tách kiện tại cửa, một lô không đáp ứng điều kiện có thể làm cả kiện chưa đủ điều kiện giao; đây là chính sách xử lý kiện cần được xác nhận, không phải kết luận tự động về thực phẩm.

### Quyền quyết định phải có chủ

- **Bên bán/bên khai báo:** chịu trách nhiệm cung cấp, giải thích và sửa thông tin hạn khai báo theo thẩm quyền; xác định phương án thương mại khi không còn giao được theo cam kết.
- **Điều phối:** ghép lịch giao khả thi, xử lý xung đột lịch và phân công người vận chuyển.
- **Kho/trung chuyển:** ghi nhận đúng kiện và lượng nhận, người giữ, hàng chờ quyết định và bàn giao thực tế.
- **Nhân viên giao nhận:** xác nhận lần giao, lượng được nhận, lượng chưa giao, COD thực thu và bằng chứng.
- **Người nhận:** xác nhận khung giờ, người nhận thay được phép và chấp thuận nhận một phần nếu chính sách cho phép.
- **Bộ phận đối soát:** xử lý chênh lệch tiền và chứng từ; không dùng điều chỉnh trạng thái giao để tự cân bằng tiền.

Người có thể đổi lịch không mặc nhiên có quyền đổi hạn khai báo, sửa lượng bán hay quyết định xử lý hàng chưa giao.

## 2. Hai ràng buộc thời gian khác nhau

### 2.1. Hạn được khai báo không phải một trường ngày vô nghĩa

Một trường như `use_by = 18/06/2027` chưa đủ để máy tự quyết định giao vào thời điểm nào. Cần làm rõ:

1. Đây là loại thông tin gì: ngày sử dụng do bên bán khai báo, ngày bán cam kết giao, hay dữ liệu khác? Không tự đổi nghĩa các loại nhãn ngày.
2. Áp dụng cho mặt hàng, lô và lượng nào? Có ảnh hoặc chứng từ tham chiếu không?
3. Chỉ có ngày hay có cả giờ? Nếu chỉ có ngày, bên có trách nhiệm quy định cách diễn giải phục vụ cam kết giao ra sao?
4. Múi giờ nào được dùng khi lập lịch và nghiệm thu?
5. Nguồn nào được ưu tiên khi nhãn, danh sách đóng gói và dữ liệu nhập tay khác nhau?
6. Ai được sửa, sửa có hiệu lực từ lúc nào, và các chuyến đã phân công sẽ được rà lại thế nào?

Không tự gán 00:00 hoặc 23:59 cho một ngày chỉ vì phần mềm cần kiểu dữ liệu thời gian. Nếu chưa có cách diễn giải được phê duyệt, đặt hồ sơ vào trạng thái thiếu dữ liệu nghiệp vụ và chuyển người có trách nhiệm làm rõ. Mọi sửa đổi phải giữ được giá trị trước, giá trị sau, người sửa, lý do và nguồn xác nhận.

### 2.2. Lịch hẹn phải mô tả một cam kết có thể kiểm tra

“Giao buổi chiều” và “có thể ở nhà” chưa đủ cho nghiệm thu tự động. Lịch hẹn cần có mã/phiên bản, điểm nhận, khoảng thời gian, múi giờ, người xác nhận và phạm vi kiện. Cũng cần xác định sự kiện nào được dùng để tính đúng hẹn: nhân viên đến điểm giao hay người nhận hoàn tất nhận hàng. Hai cách đo này có thể cho kết quả khác nhau.

Một khách hàng đổi lịch cho kiện chưa nhận không được làm thay đổi lịch sử của kiện đã nhận. Một ghi chú tự do của nhân viên cũng không tự thay thế lịch hẹn đã xác nhận.

### 2.3. Cửa sổ giao khả thi là phần giao nhau

Ở mức khái niệm, điều phối tìm một khoảng thời gian thuộc đồng thời:

```text
Khoảng được phép giao theo cam kết của hàng khai báo
∩ Khoảng người nhận đã xác nhận tiếp nhận
∩ Khoảng vận hành có thể phục vụ và hoàn tất sự kiện cam kết
= Khoảng giao khả thi về nghiệp vụ
```

“Khoảng vận hành có thể phục vụ” là dữ liệu năng lực và tiến độ thực tế do vận hành cung cấp, không phải giả định rằng thời điểm xe xuất phát cũng là thời điểm giao xong. Kết quả giao nhau chỉ chứng minh một lịch phù hợp với các ràng buộc đã biết, không chứng minh tình trạng thực phẩm.

Nếu phần giao nhau rỗng:

- Không tự nhận lịch mới rồi để nhân viên giao xử lý tại cửa.
- Ghi rõ xung đột nằm ở kiện/lô nào, lịch hẹn phiên bản nào và cam kết nào.
- Giữ người chịu trách nhiệm vật lý hiện tại trong hồ sơ.
- Chuyển bên có thẩm quyền quyết định phương án thương mại và vận chuyển tiếp theo.
- Chỉ hứa một phương án với người nhận khi phương án đó đã được xác nhận trong phạm vi được phép.

Không có người nhận không đồng nghĩa được phép để hàng trước cửa. Hình ảnh tại địa chỉ cũng không thay cho sự chấp thuận nhận hàng hay thỏa thuận giao không tiếp xúc.

Sơ đồ dưới đây thể hiện các cổng quyết định nghiệp vụ, không phải quy trình đánh giá chất lượng thực phẩm:

```mermaid
flowchart TD
    A["Tiếp nhận kiện, nguồn khai báo và lịch hẹn"] --> B{"Khai báo đủ nghĩa và có nguồn?"}
    B -->|Không| C["Chờ bên có thẩm quyền làm rõ; giữ bên giữ hiện tại"]
    B -->|Có| D{"Có khoảng giao khả thi đã xác nhận?"}
    D -->|Không| E["Mở ngoại lệ theo kiện; chờ quyết định và lịch mới"]
    D -->|Có| F["Kho và nhân viên xác nhận bàn giao kiện"]
    F --> G["Thực hiện lần giao theo phiên bản lịch"]
    G --> H{"Người nhận chấp thuận phần nào?"}
    H -->|Có phần nhận| I["Kiểm chứng POD; ghi lượng và trách nhiệm phần nhận"]
    H -->|Chưa nhận| J["Xác định phần chưa nhận; giữ trách nhiệm phần đó"]
    I --> K["Ghi COD theo phần nhận; đối chiếu khoản thu và bảng kê"]
    I --> J
    J --> L{"Còn phần chưa giao?"}
    L -->|Có| E
    L -->|Không| M["Kết thúc lần giao; theo dõi COD riêng"]
    K --> M
```

Nhánh từ phần đã nhận sang phần còn lại yêu cầu tính số dư; nếu số dư bằng không thì kết thúc lần giao. Việc quay lại xử lý lịch chỉ áp dụng cho phần chưa giao, không viết lại POD hay lịch đã thực hiện của phần đã nhận.

## 3. Dữ liệu tối thiểu để kho, điều phối và giao nhận cùng hiểu

| Nhóm dữ liệu | Trường/quan hệ cần có | Lỗi nghiệp vụ nếu bỏ qua |
|---|---|---|
| Nhận diện | Mã đơn, dòng hàng/lô, mã kiện, vận đơn, lần giao | Giao thành công một kiện nhưng đóng toàn bộ đơn |
| Khai báo | Loại nhãn ngày, giá trị gốc, độ chính xác ngày/giờ, múi giờ, nguồn, phiên bản | Tự hiểu sai một ngày hoặc dùng dữ liệu cũ |
| Hàng trong kiện | Dòng hàng, lô, lượng và đơn vị tính, liên kết kiện gốc nếu chia lại | Không biết phần đã giao thuộc lô nào |
| Hẹn nhận | Mã/phiên bản hẹn, khoảng nhận, địa điểm, người được nhận, bằng chứng xác nhận | Nhân viên giao theo lịch đã bị thay thế |
| Trách nhiệm giữ | Kiện, bên giữ, thời điểm nhận, điểm bàn giao, bằng chứng hoặc tranh chấp | Có trạng thái mới nhưng không biết hàng ở đâu |
| Sự kiện quét | Mã sự kiện, loại sự kiện, thời điểm phát sinh và tiếp nhận, thiết bị/người thao tác | Quét trùng bị tính hai lần; đồng bộ muộn bị coi là sự kiện mới |
| Kết quả giao | Lượng chấp thuận, lượng chưa giao, lý do, thời điểm nhận, POD | Không phân biệt đã đến, đã trao và người nhận đã chấp thuận |
| Tiền | COD dự kiến theo phần được nhận, thực thu, phương thức, chứng từ và bảng kê bàn giao | Thu đủ tiền cho cả phần chưa nhận hoặc xóa chênh lệch bằng trạng thái |

Lượng trong đơn có thể được tính bằng kg trong khi kiện được đếm bằng cái. “Đã giao 1 kiện” không đủ để tính tiền nếu kiện đã bị chia lại. Khi cho phép tách lượng, phải chốt độ chính xác, quy tắc làm tròn và nơi xác nhận lượng; không lấy một lần quét mã làm bằng chứng cân lại hàng.

Nếu thay bao bì hoặc chia một kiện thành hai kiện mới tại kho, phải ghi sự kiện chia, lượng chuyển sang từng kiện mới và số dư. Nhãn khai báo được liên kết theo lô và lượng chuyển, không được tự kéo dài khi in mã mới. Bài này không mặc định cho phép nhân viên tự mở và chia kiện tại điểm giao.

### Kiểm soát thay đổi sau khi đã điều phối

Ví dụ bên bán sửa một ngày do nhập nhầm. Hệ thống cần lưu phiên bản mới kèm căn cứ, đánh dấu các lịch/chuyến chịu ảnh hưởng và yêu cầu đánh giá lại trước bước tiếp theo. Không ghi đè để lịch cũ trông như luôn hợp lệ. Nếu dữ liệu mới không còn phù hợp với lịch, các kiện chưa giao phải vào luồng ngoại lệ; kết quả đã xảy ra vẫn được giữ để kiểm tra.

## 4. Theo dõi nhiều chiều, không dùng một trạng thái cho mọi việc

Một kiện có thể đang do nhân viên giao giữ, chưa đủ lịch giao lại và chưa phát sinh tiền thu. Các điều này không mâu thuẫn. Nên phân biệt ít nhất các chiều sau:

| Chiều theo dõi | Ví dụ giá trị | Điều không được suy ra |
|---|---|---|
| Trách nhiệm giữ vật lý | Kho A giữ; nhân viên N giữ; người nhận đã nhận; chờ xác minh bàn giao | Quét “đến địa chỉ” không chứng minh người nhận đã giữ |
| Điều kiện lập lịch | Thiếu khai báo; chờ xác nhận hẹn; có lịch khả thi; xung đột lịch | Có lịch không bảo đảm đã giao |
| Thực hiện lần giao | Đã phân công; đã đến; đã giao một phần; không giao được; đã kết thúc lần giao | Kết thúc một lần giao không đóng mọi nghĩa vụ của đơn |
| Chấp thuận thương mại | Chưa chấp thuận; chấp thuận lượng cụ thể; từ chối lượng cụ thể | Người nhận ký một phần không chấp thuận phần còn lại |
| COD | Chưa phát sinh thu; đã ghi thực thu; chờ nộp; có chênh lệch; đã đối soát | Giao hàng xong không có nghĩa tiền đã khớp |

Đây là mô hình phân tích, không bắt buộc giao diện phải có đúng các tên trạng thái trên. Điểm cần giữ là không mất thông tin khi một chiều tiến lên còn chiều khác đang bị chặn.

### Các chuyển trạng thái quan trọng

| Sự kiện nghiệp vụ | Điều kiện trước khi chấp nhận | Kết quả được ghi nhận | Trường hợp phải giữ chờ/xử lý ngoại lệ |
|---|---|---|---|
| Xác nhận lịch giao | Có dữ liệu khai báo đủ nghĩa; lịch người nhận đã xác nhận; khoảng giao khả thi không rỗng | Gắn lịch phiên bản cụ thể vào kiện/lần giao | Lịch vượt cam kết, chưa rõ nhãn ngày, địa chỉ chưa được xác nhận |
| Kho bàn giao cho nhân viên | Danh sách mã kiện và lượng khớp; bên nhận xác nhận tiếp nhận | Chuyển trách nhiệm giữ theo kiện; giữ chứng từ bàn giao | Thiếu kiện, sai mã, một bên chưa xác nhận |
| Đến điểm giao | Gắn đúng lần giao và đúng địa điểm theo quy tắc bằng chứng | Ghi đã đến, phục vụ đo lịch hẹn theo định nghĩa đã chọn | Không tự chuyển sang đã nhận hàng |
| Người nhận nhận đủ một kiện | Có xác nhận người nhận phù hợp; đủ POD theo chính sách; lượng và phiên bản hẹn xác định được | Ghi lượng nhận, thời điểm nhận, chuyển trách nhiệm đối với phần đã giao | Người nhận không đồng ý; thiếu bằng chứng; sự kiện mâu thuẫn |
| Người nhận nhận một phần | Dịch vụ cho phép; xác định được phần nhận và phần chưa nhận; tính lại nghĩa vụ tiền theo quy tắc đã duyệt | Đơn/vận đơn thể hiện một phần; phần còn lại giữ đường đi và người chịu trách nhiệm | Không tự đánh dấu toàn đơn thành công hoặc tự coi phần còn lại đã hoàn |
| Yêu cầu giao lại | Phần chưa giao còn được bên vận hành giữ; có lịch mới và đánh giá lại cam kết | Tạo lần giao mới cho đúng phần hàng | Không tự tái dùng lịch và POD của lần giao cũ |
| Bàn giao hàng chưa giao về kho | Kho nhận xác nhận đúng kiện/lượng và ngoại lệ | Chuyển trách nhiệm giữ về kho, không tự hoàn tất xử lý thương mại | Chỉ quét “về kho” từ thiết bị bên giao mà chưa có xác nhận nhận |
| Đóng đối soát COD | Thực thu, nộp tiền và chứng từ đã khớp hoặc có xử lý được phê duyệt | Đóng nghĩa vụ đối soát theo phạm vi | Không đóng chỉ vì trạng thái vận đơn là “đã giao” |

Mỗi từ chối chuyển trạng thái cần trả lại lý do dễ xử lý, chẳng hạn “kiện K2 chưa có lịch hẹn phù hợp”, không chỉ mã lỗi chung. Cũng phải có người nhận việc và bước tiếp theo, tránh để kiện nằm trong danh sách ngoại lệ không có chủ.

## 5. Nhật ký quét mã và bằng chứng giao hàng trong điều kiện không hoàn hảo

### 5.1. Một lần quét là một phát biểu có nguồn

Nhật ký cần cho biết ai nói điều gì đã xảy ra, với kiện nào và lúc nào. Có thể hình dung một sự kiện như sau:

```json
{
  "event_id": "EV-K1-A1-RECEIVED-01",
  "event_type": "receiver_accepted",
  "order_id": "DH-701",
  "waybill_id": "VD-701",
  "package_id": "K1",
  "attempt_id": "LG-701-1",
  "appointment_version": "HEN-1",
  "declaration_version": "KB-K1-1",
  "occurred_at": "2027-06-18T17:25:00+07:00",
  "received_at": "2027-06-18T18:10:00+07:00",
  "actor_id": "NV-12",
  "accepted_quantity": {"value": 2, "unit": "kg"},
  "proof_ref": "POD-K1-01"
}
```

Đây là ví dụ cấu trúc nghiệp vụ, không phải hợp đồng API bắt buộc. `occurred_at` là thời điểm thiết bị/người thao tác khai báo việc xảy ra; `received_at` là lúc hệ thống tiếp nhận. Thiết bị có thể sai giờ, nên chỉ sắp xếp theo `occurred_at` cũng không đủ giải quyết mọi mâu thuẫn. Cần kết hợp mã lần giao, quan hệ sự kiện, phiên bản và bằng chứng khi kiểm tra.

`receiver_accepted` chỉ trở thành kết quả giao được công nhận khi vượt qua các điều kiện nghiệp vụ. Việc lưu sự kiện gốc không đồng nghĩa đã chấp thuận mọi thông tin trong sự kiện đó.

### 5.2. Quét trùng: không nhân đôi hàng và tiền

Khi ứng dụng gửi lại cùng `event_id` và nội dung vì không nhận được phản hồi, hệ thống phải trả về kết quả xử lý trước, không tăng lượng giao, không tạo thêm POD và không cộng thêm COD. Nếu cùng mã sự kiện nhưng nội dung khác, đưa vào kiểm tra xung đột thay vì chọn bản đến sau.

Hai `event_id` khác nhau vẫn có thể mô tả cùng một lần nhận. Vì vậy ngoài nhận diện gửi lại, cần quy tắc kiểm tra một phần hàng đã được chấp thuận trong cùng lần giao chưa. Không cấm máy móc mọi lần quét lại, vì quét để kiểm đếm ở một điểm bàn giao khác có thể là một sự kiện hợp lệ.

### 5.3. Cập nhật sai thứ tự: giữ lịch sử, không lùi kết quả thật

Giả sử kết quả người nhận nhận K1 được đồng bộ trước sự kiện “đến địa chỉ” của chính lần giao. Sự kiện đến địa chỉ gửi muộn có thể bổ sung lịch sử nếu phù hợp; không được kéo K1 từ “người nhận đã nhận” về “đang giao”.

Ngược lại, một sự kiện ghi “kho nhận lại K1” sau khi K1 đã được người nhận chấp thuận là mâu thuẫn cần làm rõ. Không tự coi đó là trả hàng hợp lệ nếu không có luồng trả hàng và bằng chứng tương ứng. Không xóa sự kiện để làm nhật ký trông liên tục.

### 5.4. Mất kết nối: tách thao tác tại hiện trường khỏi công nhận trung tâm

Trên thiết bị cần phân biệt rõ:

- Đã ghi tạm trên thiết bị, chưa đồng bộ.
- Đã gửi, đang chờ kiểm tra.
- Đã được trung tâm công nhận.
- Bị chặn hoặc cần xác minh.

Khi làm việc ngoại tuyến, ứng dụng phải giữ mã sự kiện ổn định, phiên bản lịch/khai báo mà nhân viên đã nhìn thấy, lượng nhận, bằng chứng và tiền thực thu. Gửi lại không tạo một lần giao mới. Sau kết nối lại, kiểm tra các thay đổi mà thiết bị chưa biết, chẳng hạn khách đã hủy lịch hoặc một người khác đã ghi nhận cùng phần hàng.

Nếu phiên bản lịch đã thay đổi khi nhân viên mất kết nối, không chỉ báo “thành công” vì dữ liệu đã được lưu. Cần đối chiếu thời điểm, phạm vi thay đổi và bằng chứng để công nhận hoặc chuyển ngoại lệ. Cũng không hướng dẫn nhân viên giao tiếp bằng một lịch đã biết chắc không còn phù hợp.

### 5.5. POD phải chỉ rõ người nhận đã chấp thuận phần nào

POD, tức bằng chứng giao hàng, nên liên kết với lần giao, kiện, lượng, thời điểm, người nhận theo phạm vi được phép và phương thức xác nhận đã thỏa thuận. Nếu có ảnh/chữ ký/mã xác nhận, cần làm rõ nó chứng minh điều gì. Ảnh một kiện ở cửa không tự chứng minh người nhận đã nhận; chữ ký cho K1 không bao phủ K2.

Chỉ thu thập bằng chứng cần thiết và phân quyền người được xem. Trạng thái “đã giao” trên giao diện không nên buộc người xem phải mở dữ liệu cá nhân không liên quan chỉ để biết kiện nào đã được nhận.

## 6. Giao một phần, hẹn lại và thu hộ phải cùng một phạm vi

### Giao một phần không phải một nút bấm chung

Trước khi cho phép giao một phần, cần xác định đơn vị có thể tách: theo kiện nguyên, theo dòng hàng hay theo lượng. Nếu chỉ cho phép nhận nguyên kiện, không thể nhập “nhận 1 kg” khi kiện 2 kg chưa qua luồng chia được phép.

Kết quả cần phân biệt:

- **Đã chấp thuận nhận:** phần trách nhiệm đã chuyển sang người nhận theo bằng chứng.
- **Chưa giao, chờ hẹn/định đoạt:** vẫn do bên vận hành giữ.
- **Từ chối nhận:** lý do do người nhận nêu, chưa tự suy thành trách nhiệm bồi thường của một bên.
- **Đang chuyển về:** một chặng vận chuyển chưa hoàn tất bàn giao về kho.
- **Đã được kho nhận lại:** kết quả vật lý, chưa mặc nhiên là hoàn tất hoàn tiền hay xử lý hàng.

Nếu lịch mới nằm ngoài cam kết theo khai báo đang có, chuyển ngoại lệ cho bên có thẩm quyền. Nhân viên giao không được tự sửa nhãn ngày, tự thay trái cây khác vào kiện, tự bỏ hàng hoặc tự hứa hoàn tiền. Các phương án như hủy phần chưa nhận hay chuyển trả chỉ được thực hiện theo chính sách và quyết định đã được xác nhận; phải theo dõi riêng trách nhiệm vật lý trong lúc chờ.

### COD phải tính từ phần được phép thu

Trong trường hợp đơn giản không có phí, giảm giá hoặc điều chỉnh:

```text
COD dự kiến của lần giao = Tổng giá trị các dòng/lượng được chấp thuận nhận
Chênh lệch ghi nhận = Tiền thực thu được xác minh - Tiền ứng dụng ghi đã thu
Chênh lệch nộp tiền = Tiền bàn giao được xác nhận - Tiền phải nộp theo bảng kê
```

Phải nêu rõ chiều dấu khi hiển thị chênh lệch. Nếu có phí giao, mã giảm giá, tiền trả trước hoặc điều kiện chỉ cho thu toàn đơn, cần quy tắc phân bổ được bên kinh doanh phê duyệt trước khi vận hành nhận một phần. Không tự chia phí theo số kiện hay tự giảm số COD để khớp lượng hàng còn trên xe.

Bảng kê COD phải truy được về lần giao, khoản thu và người bàn giao tiền. Ghi nhận thực thu, bàn giao tiền cho kho/thu ngân và nộp/đối soát tiếp là các sự kiện khác nhau. Một số tiền trong ảnh hoặc trên POD không tự chứng minh tiền mặt đã được bàn giao cho thu ngân.

Có chênh lệch thì mở việc đối soát, lưu cả dữ liệu gốc và điều chỉnh được phê duyệt. Không sửa lượng đã giao để khớp tiền. Không sửa tiền thực thu chỉ để đóng vận đơn. Trạng thái giao được công nhận có thể giữ nguyên trong khi khoản thu vẫn đang chờ đối soát.

## 7. Ví dụ hoàn chỉnh: hai kiện, một lịch hẹn, chỉ nhận một phần

Tất cả dữ kiện dưới đây là ví dụ giả định để phân tích nghiệp vụ, không phải hướng dẫn xác định hạn hay đánh giá chất lượng trái cây.

### 7.1. Dữ kiện và quy tắc đã được chốt trong ví dụ

Múi giờ dùng cho mọi mốc là UTC+7. Đơn DH-701 và vận đơn VD-701 có hai kiện nguyên; cửa hàng cho nhận riêng từng kiện, không cho chia nhỏ tại cửa. Không có phí giao, giảm giá hoặc tiền trả trước.

| Kiện | Hàng trong kiện | Giá trị | Ngày sử dụng do cửa hàng khai báo | Nguồn |
|---|---|---:|---|---|
| K1 | 2 kg táo, 60.000 đồng/kg | 120.000 đồng | 18/06/2027 | KB-K1-1, tham chiếu nhãn của kiện |
| K2 | 2 kg cam, 70.000 đồng/kg | 140.000 đồng | 19/06/2027 | KB-K2-1, tham chiếu nhãn của kiện |
| Tổng | 4 kg trong 2 kiện | 260.000 đồng | Không có một ngày đại diện chung | Theo từng kiện |

Riêng cho ví dụ này, cửa hàng đã xác nhận quy ước thương mại: **ngày hoàn tất chấp thuận nhận không được sau ngày sử dụng khai báo của kiện**, xét theo lịch UTC+7; sự kiện nhận đúng ngày khai báo được xem là đáp ứng điều kiện ngày của hợp đồng. Đây không phải quy tắc an toàn thực phẩm hay khuyến nghị áp dụng chung. Các ngày khai báo đã có nguồn và cách diễn giải, nên hệ thống không phải tự suy ra giờ từ một trường ngày.

Lịch HEN-1 được người nhận xác nhận cho cả hai kiện ngày 18/06/2027 từ 17:00 đến 18:00. Quy tắc trong ví dụ tính đúng hẹn theo thời điểm người nhận chấp thuận nhận. Tại kho, hai kiện đã được kiểm đủ mã và lượng; nhân viên NV-12 nhận trách nhiệm giữ cả hai lúc 16:30. Điều phối đã xác nhận có thể phục vụ lịch này.

COD được thu theo giá trị từng kiện thực nhận. Mỗi kiện chỉ được công nhận nhận nguyên kiện một lần trong lần giao. Đối với COD, bằng chứng giao và chứng từ thu tiền là hai nhóm tham chiếu riêng.

### 7.2. Nhật ký phát sinh và thứ tự tiếp nhận

| Thời điểm phát sinh | Việc thực tế/được ghi tại hiện trường | Thời điểm trung tâm tiếp nhận |
|---|---|---|
| 18/06, 16:30 | Kho và NV-12 xác nhận bàn giao K1, K2 | 16:31 |
| 18/06, 17:10 | NV-12 ghi đến điểm giao trong LG-701-1; thiết bị sau đó làm việc ngoại tuyến | 18:12 |
| 18/06, 17:25 | Người nhận chấp thuận K1, không nhận K2 vì phải rời đi; POD chỉ ghi K1 | 18:10 |
| 18/06, 17:26 | Phiếu thu có xác nhận ghi nhận 120.000 đồng cho K1; trường nhập tiền trên ứng dụng lại là 110.000 đồng | 18:11 |
| 18/06, 17:28 | Người nhận đề nghị hẹn K2 vào 20/06, 17:00–18:00 | 18:13 |
| 18/06, 17:25 | Cùng sự kiện chấp thuận K1 được gửi lại, cùng mã và nội dung | 18:15 |
| 18/06, 18:50 | Kho xác nhận nhận lại nguyên K2 từ NV-12, đối chiếu đúng mã và lượng | 18:51 |
| 18/06, 18:55 | Thu ngân kiểm nhận 120.000 đồng từ NV-12 cho khoản thu K1, có chứng từ bàn giao | 18:56 |

Đề nghị ngày 20/06 chỉ là yêu cầu mới, chưa phải lịch đã được điều phối chấp nhận. Không có quyết định hủy hay chuyển trả thương mại nào trong dữ kiện này.

### 7.3. Kết quả phân tích

**K1:** Theo dữ kiện đã xác nhận, nhận 2 kg táo nguyên kiện vào 17:25 ngày 18/06 đáp ứng điều kiện ngày và lịch HEN-1 của ví dụ. Sau khi kiểm tra POD và xung đột, ghi nhận người nhận đã nhận K1. Việc đồng bộ lúc 18:10 không biến thành một lần nhận ngoài khung 17:00–18:00. Nếu bằng chứng thời điểm không đáng tin hoặc có mâu thuẫn, phải chờ xác minh chứ không mặc nhiên lấy giờ trên thiết bị làm sự thật.

Sự kiện đến địa chỉ tiếp nhận lúc 18:12 bổ sung lịch sử của cùng lần giao; không lùi K1 về đang giao. Bản gửi lại lúc 18:15 không tăng thành 4 kg táo và không tạo khoản thu thứ hai.

**K2:** Người nhận chưa nhận 2 kg cam. Trước 18:50, NV-12 vẫn là bên giữ được xác nhận gần nhất; sau bàn giao được kho xác nhận, kho là bên giữ K2. K2 không có POD nhận hàng của khách và không có tiền thu trong LG-701-1.

Đề nghị nhận ngày 20/06 nằm sau ngày khai báo 19/06 theo quy ước thương mại đã chốt, nên không được tự xác nhận thành lịch mới. Điều phối mở ngoại lệ cho K2, ghi lý do không có lịch khả thi theo yêu cầu hiện tại, chuyển bên bán/người được ủy quyền quyết định phương án. Không tự ghi “đã hoàn hàng”, “đã hủy” hoặc “đã xử lý xong”. Cũng không đưa ra kết luận về độ an toàn của K2 từ phép so ngày.

**Đơn/vận đơn:** Đã nhận 1/2 kiện, tương ứng 2/4 kg và giá trị 120.000/260.000 đồng. Tỷ lệ theo số kiện và theo kg đều là 50% trong ví dụ này nhưng chỉ tình cờ bằng nhau. Không dùng 50% làm tỷ lệ doanh thu, vì 120.000/260.000 khoảng 46,15%. Tổng lượng và giá trị còn chưa được nhận là 2 kg, 1 kiện, 140.000 đồng.

**COD:**

```text
Dự kiến thu theo phần đã nhận:                 120.000 đồng
Ứng dụng ghi đã thu:                           110.000 đồng
Thu ngân xác nhận thực nhận từ NV-12:          120.000 đồng
Chênh lệch thực thu được xác minh so với app:  +10.000 đồng
Tiền thực thu được xác minh - COD phải thu:           0 đồng
```

Ở đây phiếu thu và kiểm nhận tiền cùng hỗ trợ kết luận có sai lệch ghi nhận 10.000 đồng trên ứng dụng, không phải thiếu hàng 10.000 đồng. Vẫn cần đối soát và điều chỉnh theo thẩm quyền; không tự sửa số gốc. Sau khi được phê duyệt, lưu bút toán/bản ghi điều chỉnh +10.000 đồng có tham chiếu khoản thu, người duyệt và căn cứ. Việc thu ngân nhận tiền là một bước bàn giao; nếu quy trình còn yêu cầu bước nộp tiền tiếp thì chưa được tự đánh dấu toàn bộ chuỗi tiền đã hoàn tất.

Số tiền 140.000 đồng của K2 là giá trị chưa thu vì chưa nhận hàng trong ví dụ, không phải khoản NV-12 đang thiếu để nộp. Nếu bên kinh doanh quyết định phương án khác cho phần này, phải phát sinh nghiệp vụ riêng có căn cứ.

### 7.4. Sản phẩm bàn giao và lý do thiết kế

Bộ kết quả sau nhật ký ở mục 7.2 là đầu ra cho kho, điều phối và đối soát; trạng thái tiền còn chờ quyết định điều chỉnh:

| Phạm vi | Kết quả được công nhận | Việc còn mở và chủ xử lý |
|---|---|---|
| K1, LG-701-1 | Người nhận nhận nguyên kiện 2 kg, POD-K1-01, 17:25 theo HEN-1; sự kiện gửi lại không tạo kết quả mới | Đối soát xử lý sai lệch nhập tiền, không thay đổi lượng nhận |
| K2, LG-701-1 | Chưa được người nhận nhận; kho giữ từ 18:50 sau xác nhận bàn giao | Điều phối chuyển yêu cầu 20/06 cho bên bán/người được ủy quyền; chưa có lịch mới được chấp nhận |
| DH-701, VD-701 | Giao một phần: 1/2 kiện, 2/4 kg, giá trị đã nhận 120.000 đồng | 1 kiện, 2 kg, giá trị 140.000 đồng chưa nhận; chưa được tự đóng nghĩa vụ còn lại |
| Khoản thu K1 | Phải thu 120.000 đồng; ứng dụng ghi 110.000 đồng; thu ngân nhận 120.000 đồng | Đối soát xác minh/duyệt điều chỉnh +10.000 đồng có căn cứ; kiểm tra các bước tiền tiếp theo nếu có |

Ba lựa chọn thiết kế quan trọng:

1. **Gắn phiên bản theo kiện và lần giao:** HEN-1, KB-K1-1 và POD-K1-01 đủ để giải thích kết quả K1 ngay cả khi K2 được hẹn lại. Nếu chỉ lưu lịch hiện hành của đơn, lần đổi lịch sau sẽ làm mất căn cứ nghiệm thu lần trước.
2. **Tách nhật ký gốc khỏi kết quả được công nhận:** sự kiện nhận gửi lại hoặc sự kiện đến muộn vẫn có dấu vết nhưng không tăng lượng nhận. Nhờ đó vừa điều tra được mất kết nối, vừa không biến thứ tự tiếp nhận thành thứ tự thực hiện bắt buộc.
3. **Tách bàn giao kiện khỏi bàn giao tiền:** kho nhận K2 không chứng minh thu ngân đã nhận tiền K1; thu ngân nhận đủ 120.000 đồng cũng không chứng minh K2 đã được khách nhận. Từng chiều có bằng chứng và chủ xử lý riêng nên không dùng trạng thái này để che lỗi của chiều khác.

Nhánh ngoại lệ đầu-cuối là K2: đề nghị lịch mới không phù hợp cam kết hiện hành → không tự xác nhận → ghi rõ NV-12 còn giữ → kho xác nhận nhận lại → chuyển quyết định thương mại cho đúng người, giữ hồ sơ mở. Không bước nào cho phép suy ra hạn mới hoặc kết luận về thực phẩm.

## 8. Tiêu chí nghiệm thu gắn với rủi ro vận hành

Các tiêu chí sau dùng quy tắc của tình huống ở mục 7. Khi áp dụng ở doanh nghiệp khác phải thay bằng chính sách được xác nhận, không mặc định giữ nguyên quy ước ngày hoặc quyền nhận một phần.

| Mã | Điều kiện và thao tác | Kết quả nghiệm thu cần quan sát |
|---|---|---|
| AC-01 | K1 có khai báo hợp lệ; người nhận xác nhận 18/06, 17:00–18:00 | Có thể gắn HEN-1 vào K1 sau kiểm tra khả năng phục vụ; lưu phiên bản lịch và khai báo |
| AC-02 | Thiếu loại nhãn ngày hoặc chưa rõ cách diễn giải ngày khai báo | Không tự dựng thời điểm hết hạn; nêu trường thiếu và giao việc xác minh đúng bên |
| AC-03 | Yêu cầu hẹn K2 ngày 20/06 trong khi ngày khai báo là 19/06 | Không xác nhận lịch tự động; mở ngoại lệ theo K2; không sửa K1 đã nhận |
| AC-04 | Người nhận chỉ chấp thuận K1 nguyên kiện, POD ghi đúng phạm vi | K1 được ghi nhận 2 kg; K2 chưa được nhận; đơn/vận đơn hiển thị giao một phần |
| AC-05 | Gửi lại cùng mã sự kiện nhận K1 và cùng nội dung | Kết quả lần đầu được tái sử dụng; lượng, COD và POD không tăng |
| AC-06 | Cùng mã sự kiện nhưng lượng hoặc mã kiện khác | Không âm thầm nhận bản sau; giữ bản gốc và báo xung đột cần xử lý |
| AC-07 | Sự kiện “đến điểm giao” hợp lệ của LG-701-1 đến sau sự kiện nhận K1 | Lịch sử được bổ sung; không lùi kết quả nhận K1, không đổi thời điểm nhận thành giờ đồng bộ |
| AC-08 | Ảnh tại cửa có K2 nhưng người nhận chưa xác nhận nhận K2 | Không đánh dấu K2 đã giao; bên giữ gần nhất vẫn chịu trách nhiệm đến bàn giao tiếp |
| AC-09 | K1 ghi tạm lúc ngoại tuyến; ứng dụng chưa có phản hồi trung tâm | Thiết bị hiển thị chưa đồng bộ/đang chờ; không hiển thị như đã được trung tâm công nhận |
| AC-10 | Khi đồng bộ, lịch/khai báo trên thiết bị khác phiên bản hiện hành | Kiểm tra tác động và bằng chứng; không tự ghi đè lịch sử hoặc công nhận mọi sự kiện |
| AC-11 | Kho nhận lại K2, chỉ NV-12 quét nhưng kho chưa xác nhận | Chưa công nhận chuyển trách nhiệm về kho; có yêu cầu xác minh bên nhận |
| AC-12 | Kho và NV-12 đã xác nhận đúng K2 lúc 18:50 | Kho là bên giữ mới; trạng thái này không tự đóng quyết định xử lý phần hàng chưa nhận |
| AC-13 | POD K1 được công nhận nhưng ứng dụng ghi thu 110.000 đồng, chứng từ và kiểm nhận là 120.000 đồng | Kết quả giao K1 giữ nguyên; mở chênh lệch ghi nhận 10.000 đồng, không quy thiếu cho K2 |
| AC-14 | Điều chỉnh tiền đã được người có thẩm quyền duyệt | Có bản ghi điều chỉnh và căn cứ; vẫn truy được số gốc 110.000 đồng, không phát sinh thêm lần thu |
| AC-15 | Người nhận đổi lịch chỉ cho phần chưa nhận | Chỉ K2 chịu tác động; lịch thực hiện và POD của K1 không bị viết lại |

Với ranh giới lịch hẹn, cần kiểm thử thời điểm ngay trước, đúng tại và ngay sau hai đầu khoảng theo quy ước bao gồm/không bao gồm đã được doanh nghiệp chốt. Nếu chưa chốt quy ước này, đánh dấu câu hỏi còn mở thay vì để đội phát triển tự lựa chọn. Tương tự, kiểm thử nhận đúng ngày khai báo và ngày sau đó theo cách diễn giải của hợp đồng, không biến ca kiểm thử thành quy chuẩn thực phẩm.

Nghiệm thu không chỉ nhìn giao diện. Cần đối chiếu bốn nguồn: kết quả theo từng kiện, nhật ký quét/bàn giao, POD theo lượng và bảng kê COD. Chẳng hạn màn hình đúng “giao một phần” nhưng báo cáo COD vẫn tính 260.000 đồng là chưa đạt.

## 9. Dùng dữ liệu để phát hiện điểm nghẽn, không che ngoại lệ

Các chỉ số cần có đơn vị đo và mẫu số rõ ràng:

- **Tỷ lệ chấp thuận đúng lịch:** số lần nhận thuộc lịch đã xác nhận theo định nghĩa đo, chia số lần nhận thuộc phạm vi đo. Nêu rõ xử lý nhận một phần và phiên bản lịch; không cho đổi lịch sau giao để làm đẹp chỉ số.
- **Số kiện chưa có lịch khả thi:** đếm kiện đang mở ngoại lệ, phân theo thiếu dữ liệu, người nhận không có mặt hoặc yêu cầu hẹn xung đột cam kết.
- **Thời gian chờ quyết định:** tính từ lúc mở ngoại lệ đến quyết định có thẩm quyền; tách khỏi thời gian vận chuyển để biết khâu nào đang giữ công việc.
- **Kiện chưa rõ trách nhiệm giữ:** đếm kiện có bàn giao chưa được xác nhận hoặc có hai bên cùng khai đang giữ. Đây là danh sách cần xử lý, không chỉ là chỉ số tổng hợp.
- **Độ trễ đồng bộ:** so thời điểm phát sinh với tiếp nhận, đồng thời theo dõi dữ liệu sai giờ; không dùng chênh lệch này như thời gian giao trễ cho khách.
- **COD chờ đối soát:** tách sai lệch nhập liệu, thiếu chứng từ và chênh lệch bàn giao tiền. Không cộng giá trị hàng chưa nhận vào tiền nhân viên phải nộp.

Khi khảo sát vận hành, những câu hỏi có giá trị nhất là: ai được xác nhận hạn khai báo và sửa lỗi; nhận nguyên kiện hay được tách lượng; lịch hẹn đo lúc đến hay lúc nhận; ai tiếp nhận ngoại lệ khi không có khoảng giao khả thi; bằng chứng nào chuyển trách nhiệm; và bao giờ một khoản COD được coi là đã đối soát. Câu trả lời cần có chủ quyết định và được chuyển thành điều kiện kiểm tra tại đúng bước.

**Điểm cốt lõi:** giao trái cây theo ngày khai báo và lịch người nhận không phải bài toán thêm một trường “hạn sử dụng” lên vận đơn. Đó là bài toán giữ đúng liên kết giữa lô hàng, kiện, lịch hẹn, lần giao, bằng chứng chấp thuận và khoản thu. Khi liên kết này rõ, hệ thống có thể từ chối một lịch không phù hợp, ghi nhận đúng một phần đã giao và chỉ ra phần hàng, trách nhiệm, tiền nào vẫn còn phải xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy ngày muộn nhất trong các kiện làm hạn chung của đơn | Mất phạm vi lô/kiện; lịch được nhận cho cả phần không còn phù hợp cam kết | Sai: K1 ngày 18, K2 ngày 19 nên cả đơn nhận ngày 19. Đúng: đối chiếu từng kiện với nguồn và quy ước ngày; chỉ phần đủ điều kiện mới được lập lịch |
| Quét “đến điểm giao” là chuyển cả vận đơn thành đã giao | Nhầm hiện diện tại địa chỉ với chấp thuận nhận; mất dấu kiện còn trên xe | Chỉ ghi đã đến theo lần giao; chuyển phần nhận khi đủ POD, lượng và xác nhận phù hợp. Ký nhận K1 không đóng K2 |
| Đổi lịch toàn đơn sau khi một kiện đã nhận để báo cáo đúng hẹn | Lịch hiện hành ghi đè lịch đã thực hiện, làm sai chỉ số và căn cứ xử lý khiếu nại | Tạo phiên bản mới chỉ cho kiện chưa nhận; giữ lịch áp dụng trên lần giao/POD cũ và lý do thay đổi |
| Gửi lại sự kiện ngoại tuyến làm tăng lượng và tiền | Xử lý mỗi lần tiếp nhận như nghiệp vụ mới; một lần nhận bị tính hai lần | Cùng mã và cùng nội dung phải trả lại kết quả cũ; cùng mã khác nội dung mở xung đột. Kiểm tra cả phạm vi phần hàng khi khác mã |
| Dùng bản đến sau để thay trạng thái hiện tại | Thứ tự đồng bộ bị nhầm với thứ tự nghiệp vụ; quét đến muộn kéo kiện đã nhận về đang giao | Lưu cả hai mốc thời gian, lần giao, phiên bản và quan hệ sự kiện; bổ sung lịch sử hợp lệ mà không lùi kết quả đã được chứng minh |
| Kho nhận lại kiện chỉ dựa vào thao tác quét của người giao | Chưa có xác nhận bên nhận nhưng trách nhiệm đã bị đẩy sang kho, khó truy người đang giữ | Giữ bàn giao ở trạng thái chờ xác minh; đối chiếu mã/lượng và yêu cầu kho xác nhận trước khi công nhận chuyển trách nhiệm |
| Gộp giá trị hàng chưa nhận vào tiền nhân viên giao phải nộp | Nhầm doanh số đặt hàng với khoản thu phát sinh; nhân viên bị báo thiếu tiền không có nghĩa vụ thu | Tính COD theo phần được phép thu, đối chiếu khoản thu và bảng kê. Trong ví dụ, 140.000 đồng K2 chưa nhận không phải thiếu nộp; sai lệch nhập K1 được điều chỉnh có duyệt |

## Bài thực hành

Các bài độc lập, dùng trái cây bán lẻ thông thường và dữ kiện giả định. Mọi mốc thời gian dùng UTC+7; các điều kiện ngày là quy tắc thương mại riêng của đề, không phải tiêu chuẩn chất lượng hoặc an toàn thực phẩm.

### Bài 1 — Mô hình dữ liệu trước khi lập lịch

**Đầu vào:** DH-811 có K81 chứa 1 kg táo, khai báo KB-81 là ngày 12/07/2027; K82 chứa 2 kg cam, khai báo KB-82 là ngày 13/07/2027. Mỗi kiện chỉ chứa lô nêu trên. VD-811 gom cả hai kiện; LG-811-1 là lần giao dự kiến đầu tiên. Người nhận xác nhận HEN-81 ngày 12/07, 09:00–10:00 cho cả hai kiện; điều phối xác nhận phục vụ được. Bên bán đã chốt quy tắc ngày nhận không sau ngày khai báo, giữ bản khai báo gốc và nguồn nhãn tương ứng.

**Yêu cầu đầu ra:** Lập bảng liên kết đơn–kiện–vận đơn–lần giao–khai báo–lịch hẹn cho hai kiện; kết luận có thể lập lịch nào với dữ kiện hiện có và nêu hai thông tin không được suy ra từ việc lập lịch thành công. Chưa có sự kiện nhận hàng hoặc khoản thu nào.

### Bài 2 — Ranh giới lịch và phần chưa giao

**Đầu vào:** DH-822/VD-822 có K83 nguyên kiện 1 kg táo trị giá 80.000 đồng và K84 nguyên kiện 1 kg cam trị giá 90.000 đồng. Cả hai có ngày khai báo 14/07/2027, có nguồn và quy tắc cho nhận trong ngày đó. HEN-82 ngày 14/07 từ 15:00 đến trước 16:00, đo lúc người nhận chấp thuận; đầu khoảng được tính, cuối khoảng không được tính. Dịch vụ cho nhận từng kiện nguyên, không phí, giảm giá hoặc trả trước. K83 có POD hợp lệ lúc 15:40; K84 chưa bàn giao, NV-22 vẫn giữ. Người nhận đề nghị chấp thuận K84 lúc đúng 16:00, chưa có lịch mới được xác nhận.

**Yêu cầu đầu ra:** Viết bảng kết quả K83/K84 gồm lượng đã nhận, bên giữ được xác nhận và COD được phép thu; đánh giá 15:59:59 và 16:00:00 có thuộc HEN-82 không; nêu bước xử lý yêu cầu mới mà không thay lịch/POD K83. Không giả định đã giao K84 chỉ vì có giờ đề nghị.

### Bài 3 — Dựng kết quả từ nhật ký ngoại tuyến

**Đầu vào:** K93 chứa 3 kg cam trong LG-933-1, lịch đã xác nhận ngày 18/07/2027 từ 10:00–11:00; khai báo và lịch đều đủ điều kiện. Trước lần giao, NV-33 đã nhận K93 từ kho. Hệ thống nhận các bản ghi sau; thời gian phát sinh đã được kiểm chứng, trừ nội dung mâu thuẫn cần xử lý:

| Nhận tại trung tâm | Mã | Nội dung |
|---|---|---|
| 11:00 | E93-A | Người nhận chấp thuận nguyên K93 lúc 10:20; POD-93 hợp lệ; lượng 3 kg |
| 11:03 | E93-B | Đến điểm giao lúc 10:05, cùng lần giao |
| 11:04 | E93-A | Gửi lại y hệt nội dung bản 11:00 |
| 11:05 | E93-A | Gửi cùng mã nhưng sửa lượng thành 6 kg |
| 11:06 | E93-C | NV-33 khai kho nhận lại K93 lúc 10:50; không có luồng trả hàng được chấp nhận, không có xác nhận kho |

**Yêu cầu đầu ra:** Phân loại năm bản nhận thành công nhận mới, bổ sung lịch sử, gửi lại hoặc xung đột/chờ xác minh. Xác định lượng nhận duy nhất, bên giữ được công nhận và hai chuyển trạng thái không được tự thực hiện. Không có dữ kiện COD trong bài này.

### Bài 4 — Tổng hợp phiên bản, trách nhiệm và COD

**Đầu vào:** DH-944/VD-944 có K101 nguyên kiện 1 kg táo giá 80.000 đồng và K102 nguyên kiện 2 kg cam giá 120.000 đồng; cùng lần giao LG-944-1. Chỉ cho nhận từng kiện nguyên, không phí, giảm giá hoặc trả trước; COD bằng giá trị kiện được nhận. Quy tắc ngày nhận không sau ngày khai báo. HEN-94 ngày 22/07/2027, 09:00–10:00, đo lúc chấp thuận nhận; vận hành đã xác nhận phục vụ được. Khai báo K101 không thay đổi, ngày 22/07. K102 có KB-102-v1 ngày 22/07 trên thiết bị; bên có thẩm quyền sửa thành KB-102-v2 ngày 21/07 lúc 08:30, có căn cứ lưu vết. NV-44 chưa nhận được bản sửa do mất kết nối.

K101 được nhận với POD hợp lệ lúc 09:20. K102 không được người nhận nhận; NV-44 vẫn giữ đến khi kho xác nhận nhận lại nguyên kiện lúc 11:00. Nhật ký nhận K101 gửi tới trung tâm lúc 10:05 và gửi lại cùng mã/nội dung lúc 10:07. Phiếu thu K101 xác nhận thực thu 80.000 đồng; ứng dụng nhập 75.000 đồng; thu ngân kiểm nhận 80.000 đồng lúc 11:05. Chưa có phê duyệt điều chỉnh tiền hay quyết định thương mại cho K102.

**Yêu cầu đầu ra:** Lập kết quả theo kiện và COD cuối nhật ký; tính chênh lệch theo chiều “thực thu được xác minh trừ tiền app ghi”; chỉ ra việc phải rà lại khi đồng bộ phiên bản K102. Viết sáu tiêu chí Given–When–Then, lần lượt cho giao một phần, gửi lại, phiên bản cũ, bàn giao về kho, lệch tiền và chưa có phê duyệt đóng đối soát.

## Câu hỏi tự kiểm tra

1. Vì sao không nên lưu duy nhất một hạn khai báo và một kết quả giao trên đơn hàng nhiều kiện?
2. Nếu người nhận chỉ xác nhận “buổi chiều”, còn thiếu gì trước khi tự động nghiệm thu đúng hẹn?
3. Khi sự kiện nhận hàng đến trung tâm muộn, có thể dùng riêng giờ đồng bộ hoặc riêng giờ thiết bị để kết luận giao trễ không? Vì sao?
4. Hai mã sự kiện khác nhau có bảo đảm là hai lần nhận hợp lệ khác nhau không?
5. Kho đã xác nhận nhận lại kiện chưa giao có đồng nghĩa đã hủy phần hàng đó và đã đối soát COD không?
6. Lịch khả thi theo ngày khai báo có chứng minh trái cây an toàn hoặc cho phép kéo dài ngày khai báo khi hẹn lại không?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Bảng liên kết tối thiểu:

| Đơn | Kiện / lượng | Vận đơn | Lần giao | Khai báo | Lịch hẹn |
|---|---|---|---|---|---|
| DH-811 | K81 / 1 kg táo | VD-811 | LG-811-1 | KB-81, 12/07/2027, nguồn nhãn K81 | HEN-81, 12/07, 09:00–10:00 |
| DH-811 | K82 / 2 kg cam | VD-811 | LG-811-1 | KB-82, 13/07/2027, nguồn nhãn K82 | HEN-81, 12/07, 09:00–10:00 |

Có thể lập lịch HEN-81 cho cả hai: ngày 12/07 không sau ngày khai báo của từng kiện, người nhận và vận hành đã xác nhận. Phải giữ cả hai khai báo, không thay bằng ngày 13/07 chung cho đơn. Lịch thành công không chứng minh người nhận đã nhận hàng, cũng không chứng minh chất lượng/an toàn trái cây; chưa có sự kiện và bằng chứng cho các kết luận đó. Với kiểm thử đúng ở biên khung giờ vẫn cần quy ước hai đầu khoảng.

**Bài 2.** Kết quả theo kiện:

| Kiện | Lượng đã nhận | Bên giữ được xác nhận | COD được phép thu |
|---|---|---|---:|
| K83 | 1 kg | Người nhận, theo POD lúc 15:40 | 80.000 đồng |
| K84 | 0 kg | NV-22 giữ 1 kg chưa giao | 0 đồng trong kết quả hiện tại |

Chưa có dữ kiện để kết luận thực thu. Tổng đơn/vận đơn giao một phần, không phải đã giao đủ hoặc thiếu nộp 90.000 đồng. 15:59:59 thuộc HEN-82, còn 16:00:00 không thuộc vì cuối khoảng bị loại trừ. Giờ đề nghị 16:00 không làm phát sinh bàn giao; điều phối cần kiểm tra năng lực, xác nhận lịch mới cho K84 và đánh giá lại cam kết ngày. Chưa được hứa lịch mới chỉ từ đề nghị; K83 giữ nguyên HEN-82 và POD lúc 15:40.

**Bài 3.** Bản E93-A lúc 11:00 được công nhận mới; E93-B bổ sung lịch sử đến lúc 10:05; E93-A lúc 11:04 tái sử dụng kết quả cũ; E93-A lúc 11:05 là xung đột cùng mã khác nội dung, không ghi đè; E93-C giữ chờ xác minh do mâu thuẫn kết quả nhận và thiếu luồng trả/xác nhận kho. Lượng nhận duy nhất là 3 kg; bên giữ được công nhận gần nhất là người nhận. Không được tự lùi về đang giao theo E93-B, không chuyển trách nhiệm về kho theo E93-C; cũng không cộng thành 6 kg hay 9 kg từ các bản gửi lại. Giữ dữ liệu gốc và giao người phụ trách xác minh E93-C, vì nhật ký phải phản ánh cả phát biểu mâu thuẫn thay vì xóa nó.

**Bài 4.** K101 được nhận nguyên kiện 1 kg lúc 09:20 theo POD; người nhận giữ. Bản gửi lại 10:07 không tạo lượng hoặc khoản thu mới. K102 chưa được nhận, còn 2 kg giá trị 120.000 đồng; NV-44 giữ đến bàn giao được xác nhận lúc 11:00, sau đó kho giữ. Đơn/vận đơn giao một phần, chưa có quyết định thương mại cho K102. Khi đồng bộ phải phát hiện v1 khác v2, lưu căn cứ sửa, rà lịch/phân công K102 vì ngày 22/07 không phù hợp khai báo v2 ngày 21/07 theo quy tắc đề; không sửa K101 hoặc mặc nhiên xác nhận lịch K102. Không suy ra kết luận về thực phẩm từ xung đột này.

COD phải thu K101 là 80.000 đồng, thực thu được xác minh 80.000 đồng, app ghi 75.000 đồng: chênh lệch ghi nhận **+5.000 đồng**; thực thu trừ phải thu bằng 0. Khoản 120.000 đồng của K102 chưa nhận không thuộc tiền NV-44 phải nộp trong lần giao này. Có bàn giao 80.000 đồng cho thu ngân nhưng chưa được ghi đè số gốc hoặc đóng đối soát khi chưa xử lý xong chênh lệch.

Sáu tiêu chí mẫu:

1. **Given** chỉ K101 có POD hợp lệ, **When** công nhận kết quả LG-944-1, **Then** ghi nhận K101 1 kg, K102 0 kg và VD-944 giao một phần; vì POD chỉ bao phủ K101.
2. **Given** đã công nhận sự kiện K101 lúc 10:05, **When** cùng mã/nội dung đến lúc 10:07, **Then** trả kết quả cũ, không tăng lượng, POD hoặc khoản thu; vì đây là gửi lại.
3. **Given** thiết bị có KB-102-v1 còn trung tâm có v2 được duyệt, **When** đồng bộ, **Then** giữ cả phiên bản, đánh dấu lịch K102 cần rà và chuyển người có thẩm quyền, không tự coi lịch cũ hợp lệ; vì dữ kiện cam kết đã thay đổi.
4. **Given** NV-44 còn giữ K102, **When** kho xác nhận đúng mã và lượng lúc 11:00, **Then** chuyển trách nhiệm giữ 2 kg về kho, không tự ghi hủy hay hoàn tất thương mại; vì xác nhận này chỉ chứng minh bàn giao vật lý.
5. **Given** app ghi 75.000 đồng, phiếu thu và thu ngân xác nhận 80.000 đồng, **When** đối chiếu khoản thu K101, **Then** mở sai lệch ghi nhận +5.000 đồng và giữ kết quả giao; vì sai tiền nhập không phải sai lượng nhận.
6. **Given** chênh lệch chưa có phê duyệt xử lý, **When** yêu cầu đóng đối soát, **Then** chưa cho đóng, nêu người xử lý và căn cứ còn thiếu, giữ số gốc 75.000 đồng; vì nhận đủ tiền tại thu ngân chưa hoàn tất việc sửa sai lệch và các bước đối soát còn yêu cầu.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Mỗi kiện/lô có thể có khai báo, lịch, người giữ và phần nhận khác nhau. Một giá trị chung sẽ che phần chưa giao hoặc nhận sai theo ngày của kiện khác; cần tổng hợp từ kết quả chi tiết có phạm vi.
2. Cần khoảng giờ rõ, múi giờ, ngày/điểm nhận, phạm vi kiện, người xác nhận, phiên bản và sự kiện dùng để đo cùng quy ước hai đầu khoảng. “Buổi chiều” chưa cho phép phân định một lần nhận cụ thể là đúng hay ngoài lịch.
3. Không. Giờ đồng bộ có thể muộn do mạng; giờ thiết bị có thể sai. Phải đối chiếu bằng chứng, lần giao, phiên bản lịch và độ tin cậy thời điểm để công nhận hoặc chuyển xác minh, không thay lịch sử bằng thứ tự nhận dữ liệu.
4. Không. Hai mã có thể cùng mô tả một phần hàng đã nhận. Ngoài chống gửi lại theo mã, phải kiểm tra lượng và phạm vi nhận trong lần giao để tránh nhân đôi mà vẫn cho phép quét hợp lệ ở các điểm bàn giao khác.
5. Không. Kho nhận lại chỉ xác nhận trách nhiệm vật lý với kiện/lượng cụ thể; hủy thương mại, hoàn tiền và đối soát tiền có quyết định, chứng từ và điều kiện đóng riêng.
6. Không. Phép đối chiếu chỉ kiểm tra cam kết nghiệp vụ theo dữ liệu đã khai báo. Hẹn lại không cho quyền thay nhãn/ngày, còn chất lượng và an toàn không được suy ra từ kết quả lập lịch.

</details>

## Checklist nghiệm thu

- [ ] Truy từ từng kiện đến đúng đơn, vận đơn, lô/lượng và lần giao; kết quả một kiện không tự đóng kiện còn lại.
- [ ] Mỗi khai báo có loại nhãn ngày, giá trị gốc, độ chính xác, múi giờ/cách diễn giải đã chốt, nguồn và phiên bản.
- [ ] Lịch có phạm vi kiện, người xác nhận, phiên bản, điểm nhận, sự kiện dùng để đo và quy ước hai đầu khoảng kiểm thử được.
- [ ] Ca thiếu nghĩa của khai báo hoặc không có khoảng giao khả thi bị chặn tự xác nhận và có người nhận việc xử lý.
- [ ] Bàn giao vật lý chỉ được công nhận theo mã, lượng và xác nhận bên nhận; kiểm thử cả trường hợp một bên chưa xác nhận.
- [ ] Giao một phần giữ đúng lượng nhận, lượng còn lại, POD và bên giữ; cấm chia tại cửa nếu dịch vụ chỉ cho nguyên kiện.
- [ ] Gửi lại cùng mã/nội dung không tăng lượng/POD/COD; cùng mã khác nội dung được giữ thành xung đột có chủ xử lý.
- [ ] Quét đến muộn không lùi kết quả nhận; sự kiện mâu thuẫn không bị xóa hoặc tự biến thành luồng trả hàng.
- [ ] Mất kết nối hiển thị rõ ghi tạm/chờ kiểm tra/được công nhận; đồng bộ kiểm tra phiên bản mà thiết bị đã dùng.
- [ ] COD truy được từ phần nhận đến khoản thu, thực thu và bảng kê; chênh lệch có chiều dấu, giữ số gốc và điều chỉnh được duyệt.
- [ ] Kho nhận lại phần chưa giao không tự đóng quyết định thương mại hoặc nghĩa vụ tiền; đề nghị hẹn mới không sửa lịch sử phần đã nhận.
- [ ] Bằng chứng chỉ thu trong phạm vi cần thiết, phân quyền truy cập; tài liệu không biến quy tắc ngày thương mại thành kết luận an toàn hay hướng dẫn bảo quản.

## Tài liệu tham khảo

- [GS1 General Specifications — GS1](https://www.gs1.org/standards)
  Tra cứu tên chuẩn General Specifications, ý nghĩa dữ liệu ngày như AI (17) và nhận diện đơn vị logistics như SSCC; dùng để làm rõ ngữ nghĩa dữ liệu nguồn, không suy ra ngưỡng nhận hàng hoặc an toàn thực phẩm cho doanh nghiệp.
- [GS1 EPCIS và Core Business Vocabulary — GS1](https://www.gs1.org/standards/epcis)
  Tra cứu cách mô tả sự kiện truy xuất, thời điểm sự kiện, nơi xảy ra, bước nghiệp vụ và bối cảnh bàn giao; dùng để kiểm tra mô hình nhật ký có thể chia sẻ, không coi chuẩn là chính sách tự chấp nhận mọi lần quét.
- [UN/CEFACT Multi-Modal Transport Reference Data Model — UNECE](https://unece.org/trade/uncefact)
  Tra cứu các mô hình dữ liệu vận tải, đặc biệt Multi-Modal Transport Reference Data Model, để phân biệt hàng gửi, đơn vị vận chuyển, bên tham gia, địa điểm và thời gian dự kiến/thực tế; lịch hẹn, quyền nhận một phần và điều kiện COD vẫn phải được các bên xác nhận riêng.
