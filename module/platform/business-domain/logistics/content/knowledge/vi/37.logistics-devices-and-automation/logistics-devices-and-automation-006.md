# Ứng dụng di động hỗ trợ nhận tuyến, giao hàng và nộp tiền

> **Trọng tâm bài học:** Đặc tả ứng dụng giao nhận theo từng kiện, từng lần giao và từng lần bàn giao hàng hoặc tiền, thay vì chỉ mô tả các nút trên điện thoại. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái khi có đủ căn cứ nghiệp vụ; quét trùng, dữ liệu đến muộn và mất kết nối không được làm tăng số kiện đã giao, tăng COD đã thu hoặc xóa trách nhiệm chưa kết thúc.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và phân công tuyến trong dữ liệu ứng dụng giao nhận.
- Thiết kế điều kiện chuyển trạng thái nhận hàng, giao từng phần và bàn giao lại dựa trên nhật ký quét mã và bằng chứng hợp lệ.
- Xác định cách phản hồi cho sự kiện gửi lại, cập nhật sai thứ tự và kết quả chỉ mới lưu ngoại tuyến.
- Tính riêng COD phải thu, tiền thực thu, tiền được xác nhận đã nộp và chênh lệch còn đối soát.
- Viết tiêu chí nghiệm thu quan sát được cho nhận tuyến, giao hàng và nộp tiền mà không đánh đồng hoàn thành hàng với hoàn tất trách nhiệm tiền.

## 1. Vai trò của ứng dụng trong dòng vận hành logistics

Ứng dụng di động của nhân viên giao nhận là điểm nối giữa kế hoạch điều phối và những gì thực sự diễn ra ngoài hiện trường. Ứng dụng giúp nhân viên nhận nhiệm vụ, xác nhận kiện đang giữ, ghi kết quả từng lần giao, thu hộ theo chỉ dẫn hợp lệ và bàn giao tiền về điểm thu. Giá trị nghiệp vụ không nằm ở số màn hình hay số thiết bị được kết nối, mà ở khả năng trả lời được bốn câu hỏi:

- Ai được giao xử lý kiện nào, thuộc tuyến nào và từ lúc nào?
- Kiện đã được bàn giao, giao thành công, giao một phần hay vẫn đang do nhân viên giữ?
- Kết quả đó dựa trên nhật ký quét mã và bằng chứng nào?
- Số tiền đã thu, đã nộp và còn cần đối soát là bao nhiêu?

Trong phạm vi bài này, ứng dụng hỗ trợ vận chuyển hàng hóa thông thường. Các ví dụ là dữ liệu minh họa, không phải quy định chung cho mọi doanh nghiệp. Mỗi quy tắc như cho phép giao một phần, mức thu hộ hay bằng chứng bắt buộc phải được chủ quy trình logistics xác nhận trước khi đưa vào tiêu chí nghiệm thu.

Một giao diện báo “Hoàn thành” có thể che khuất nhiều thực tế khác nhau: hoàn thành ghé một điểm, hoàn thành giao một kiện, hoàn thành tuyến hoặc hoàn thành nộp tiền. Vì vậy, phân tích nghiệp vụ phải tách rõ các kết quả thay vì dùng một trạng thái chung.

## 2. Những đối tượng phải phân biệt

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong ứng dụng | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu thực hiện từ bên gửi; có thể phát sinh nhiều kiện, nhiều vận đơn | Một đơn hàng giao xong không đồng nghĩa mọi vận đơn liên quan đều đã được đối soát tiền |
| Kiện hàng | Đơn vị vật lý có mã định danh dùng để nhận, quét, giao và bàn giao lại | Quét một kiện không chứng minh đã nhận đủ các kiện của đơn hàng |
| Vận đơn | Hồ sơ vận chuyển liên kết bên gửi, bên nhận, dịch vụ, kiện và chỉ dẫn giao nhận | Mã vận đơn không luôn đồng nhất với mã một kiện; quan hệ một hay nhiều kiện cần được xác nhận |
| Lần giao | Một lần thực hiện giao cho một phạm vi kiện xác định, tại một thời điểm và theo một nhiệm vụ được giao | Bấm thử lại thao tác gửi dữ liệu không tạo thành lần giao mới; lần giao lại thực sự cần định danh riêng |
| Điểm dừng | Điểm làm việc của tuyến, có thể chứa nhiều nhiệm vụ/vận đơn | Đến một địa chỉ không có nghĩa đã giao toàn bộ vận đơn tại đó |
| Tuyến giao | Tập nhiệm vụ được điều phối cho nhân viên, phương tiện và ca làm việc cụ thể | Chấp nhận tuyến chưa chứng minh nhân viên đã nhận đủ hàng vật lý |

Một vận đơn nhiều kiện có thể được giao trong cùng một lần giao hoặc qua nhiều lần giao. Doanh nghiệp cần định nghĩa phạm vi của `lần_giao`: theo vận đơn, theo điểm dừng hay theo nhóm kiện. Dù chọn cách nào, hệ thống vẫn phải biết kết quả của từng kiện, không chỉ lưu một nhãn “giao một phần” ở cấp vận đơn.

### 2.2. Các đối tượng quản lý trách nhiệm

- **Phân công tuyến:** xác định nhân viên được phép thực hiện nhiệm vụ; có phiên bản để nhận biết thay đổi sau khi đã tải về máy.
- **Phiếu bàn giao hàng:** so sánh danh sách dự kiến với danh sách kiện thực nhận; ghi cả kiện thiếu, thừa hoặc ngoại lệ.
- **Sự kiện nghiệp vụ:** một hành động như nhận kiện, ghi thất bại lần giao, giao thành công, thu hộ hoặc bàn giao lại. Sự kiện được gửi nhiều lần vẫn chỉ là một hành động nếu cùng định danh.
- **Bằng chứng giao hàng:** dữ liệu hỗ trợ xác nhận kết quả theo chính sách, như chữ ký, ảnh, mã xác nhận hoặc thông tin người nhận hợp lệ. Không phải loại bằng chứng nào cũng bắt buộc cho mọi dịch vụ.
- **Phiếu nộp tiền/bảng kê COD:** liên kết các khoản thu với lần bàn giao tiền; tách số khai nộp, số thực nhận và kết quả đối soát.

Trách nhiệm giữ hàng và trách nhiệm giữ tiền có thể kết thúc ở hai thời điểm khác nhau. Nhân viên đã trả hết kiện chưa giao về kho vẫn có thể còn khoản COD chưa đối soát. Ngược lại, đã nộp tiền không làm biến mất trách nhiệm bàn giao kiện còn lại.

## 3. Dòng công việc từ nhận tuyến đến kết thúc ca

```mermaid
flowchart TD
    A["Phát hành tuyến có phiên bản"] --> B["Nhân viên xem và chấp nhận nhiệm vụ"]
    B --> C["Quét nhận hàng và đối chiếu bàn giao"]
    C --> D{"Kiện thực nhận hợp lệ?"}
    D -->|Không| E["Ghi thiếu, thừa hoặc hư hỏng để xử lý"]
    E --> C
    D -->|Có| F["Thực hiện điểm dừng và lần giao"]
    F --> G["Lưu kết quả từng kiện, bằng chứng và khoản thu"]
    G --> H{"Hệ thống đã chấp nhận đủ căn cứ?"}
    H -->|Chưa| I["Giữ chờ đồng bộ hoặc xử lý xung đột"]
    I --> H
    H -->|Có| J["Bàn giao lại kiện chưa giao có xác nhận"]
    J --> K["Lập bảng kê COD và xác nhận số thực nhận"]
    K --> L{"Số khai nộp khớp số thực nhận?"}
    L -->|Không| M["Giữ cả hai số và mở ngoại lệ đối soát"]
    L -->|Có| N["Đóng phần trách nhiệm đủ điều kiện"]
    M --> N
```

Đây là dòng trách nhiệm, không phải chuỗi bắt buộc mọi thao tác phải diễn ra hoàn toàn trực tuyến. Nhân viên có thể nộp tiền giữa ca theo quy trình. Tuy nhiên, việc xác nhận cuối cùng phải dựa trên dữ liệu đủ căn cứ và không được ghi nhận hai lần vì thao tác ngoại tuyến được gửi lại.

### 3.1. Vai trò và điểm bàn giao

| Vai trò | Công việc chính | Giới hạn nghiệp vụ cần rõ |
|---|---|---|
| Điều phối | Phát hành, cập nhật, chuyển giao nhiệm vụ tuyến | Chuyển nhiệm vụ trên hệ thống không tự chuyển quyền giữ hàng vật lý |
| Nhân viên giao nhận | Nhận tuyến, nhận kiện, giao, thu hộ, bàn giao hàng và tiền | Không tự giảm COD, tự xóa giao dịch hoặc sửa bằng chứng đã được chấp nhận |
| Nhân viên kho/điểm bàn giao | Giao kiện đầu tuyến, nhận lại kiện, xác nhận sai lệch | Xác nhận theo kiện thực tế, không chỉ theo tổng số trên danh sách |
| Nhân viên nhận tiền | Đếm, xác nhận khoản thực nhận và ghi chênh lệch | Không lấy số khai nộp thay cho số đếm thực tế |
| Người xử lý đối soát | Điều tra bản ghi lệch, phê duyệt điều chỉnh đúng thẩm quyền | Không làm mất dấu dữ liệu ban đầu khi sửa kết quả |

Ứng dụng có thể gộp vai trò ở đơn vị nhỏ, nhưng yêu cầu xác nhận của từng bên và dấu vết trách nhiệm vẫn phải được mô tả. Việc gộp vai trò không có nghĩa nhân viên được tự xác nhận mọi sai lệch của mình.

## 4. Nhận tuyến không đồng nghĩa nhận đủ hàng

### 4.1. Thông tin để chấp nhận tuyến

Trước khi nhận tuyến, nhân viên cần thấy mã tuyến, ca, phiên bản, khu vực, các điểm dừng, số kiện dự kiến, chỉ dẫn dịch vụ và tổng COD dự kiến. Tổng COD dự kiến là thông tin lập kế hoạch, chưa phải số tiền nhân viên đã thu hay đang giữ.

Các yêu cầu cần làm rõ với điều phối:

1. Nhân viên được từ chối cả tuyến hay chỉ đề xuất ngoại lệ trên từng nhiệm vụ?
2. Khi có kiện đến trễ, tuyến được khởi hành với phần hàng thực nhận hay phải chờ đủ?
3. Sau khi nhân viên chấp nhận, thay đổi địa chỉ, COD hoặc chuyển người giao có cần nhân viên xác nhận lại không?
4. Ứng dụng ngoại tuyến được tiếp tục thực hiện phiên bản nào, với loại thay đổi nào phải tạm dừng?

Không nên dùng một quy tắc “dữ liệu mới nhất luôn thắng” cho mọi thay đổi. Ví dụ, chỉ dẫn COD đã đổi nhưng điện thoại chưa nhận được không được âm thầm áp vào lần giao đã ghi nhận theo phiên bản trước. Trường hợp đó cần xem thời điểm hiệu lực, phạm vi được phép thực hiện ngoại tuyến và dấu vết điều chỉnh.

### 4.2. Kiểm đếm khi nhận hàng

Quét mã nhận kiện cần kiểm tra ít nhất: mã có tồn tại không, kiện có thuộc phân công hợp lệ không, ai đang giữ kiện và kiện đã được nhận trong cùng phiên bàn giao chưa.

| Tình huống quét | Xử lý nghiệp vụ mong muốn |
|---|---|
| Kiện đúng tuyến, chưa nhận | Ghi nhận vào danh sách thực nhận, gắn phiên bàn giao |
| Cùng kiện quét lại trong phiên | Báo đã ghi nhận; không tăng số kiện hoặc tạo thêm bàn giao |
| Mã vận đơn đại diện nhiều kiện | Yêu cầu kiểm đếm theo đơn vị đã thống nhất; không mặc định một lần quét là đủ cả vận đơn |
| Kiện thuộc tuyến khác | Đưa vào ngoại lệ để điều phối xử lý, không tự nhận thay tuyến |
| Kiện trong danh sách nhưng chưa có hàng thực tế | Giữ là thiếu/chưa nhận; không chuyển trách nhiệm giữ hàng cho nhân viên |
| Kiện hư hỏng hoặc nhãn không đọc được | Ghi ngoại lệ theo quy trình; không tự tạo kết quả quét thành công |

Kết thúc bàn giao phải có danh sách cụ thể: dự kiến, thực nhận, thiếu, thừa và ngoại lệ chưa xử lý. Con số “đã nhận 30/30” không đủ nếu bên trong có một kiện quét hai lần và một kiện thực tế còn thiếu.

## 5. Thực hiện giao hàng trên ứng dụng

### 5.1. Từ điểm dừng đến kết quả từng kiện

Màn hình làm việc tại điểm dừng cần giúp nhân viên xác định đúng vận đơn, kiện được phép giao, chỉ dẫn nhận hàng, COD phải thu cho phạm vi được giao và bằng chứng cần có. Hướng dẫn đường đi hay vị trí hiện tại chỉ hỗ trợ thực hiện; chúng không thay cho xác nhận giao hàng.

Một trình tự có thể dùng làm cơ sở thảo luận:

1. Chọn nhiệm vụ và mở đúng lần giao đang hoạt động.
2. Xác nhận các kiện đang được xử lý bằng mã quét hoặc cách nhận diện được phê duyệt.
3. Chọn kết quả cho từng kiện trong phạm vi lần giao.
4. Thu thập bằng chứng tương ứng với kết quả và dịch vụ.
5. Ghi khoản thu thực tế theo phương thức được phép, liên kết với nghĩa vụ COD.
6. Kiểm tra tóm tắt trước khi xác nhận; hiển thị rõ bản ghi đã được máy chủ chấp nhận hay mới lưu trên thiết bị.

Không phải doanh nghiệp nào cũng yêu cầu quét mã tại mọi bước. Khi phân tích yêu cầu, cần chỉ rõ bước nào bắt buộc quét để kiểm soát bàn giao, bước nào chỉ hỗ trợ tốc độ và cách xử lý khi thiết bị không đọc được mã. Ngoại lệ được phê duyệt phải có người chịu trách nhiệm, không biến thành lối đi mặc định để bỏ kiểm soát.

### 5.2. Giao thành công và giao một phần

Điều kiện thành công phụ thuộc dịch vụ. Thường phải xác định được kiện, người nhận hoặc căn cứ nhận phù hợp, bằng chứng hợp lệ và kết quả thu hộ theo chính sách. Một ảnh chụp đã được lưu trên điện thoại chưa chứng minh bằng chứng đã được hệ thống tiếp nhận.

Giao một phần cần phân biệt:

- **Theo kiện:** người nhận nhận một số kiện, các kiện còn lại vẫn do nhân viên giữ hoặc được bàn giao lại.
- **Bên trong một kiện:** người nhận chỉ nhận một số hàng bên trong. Chỉ hỗ trợ nếu dịch vụ và quy trình kiểm hàng cho phép; không tự áp dụng từ cơ chế giao từng kiện.

Với giao một phần, quy tắc COD phải được xác định trước. Có thể doanh nghiệp yêu cầu thu đủ ở một mốc được quy định, chỉ cho giao khi nhận đủ cả bộ, hoặc đã phân bổ số phải thu cho từng kiện. Ứng dụng không được tự chia đều COD theo số kiện hoặc theo trọng lượng nếu chưa có quy tắc được phê duyệt.

Ví dụ: một vận đơn hai kiện có tổng COD 800.000 đồng. Nếu chính sách hợp lệ quy định kiện thứ nhất thu 300.000 đồng và kiện thứ hai thu 500.000 đồng, lần giao chỉ thành công kiện thứ nhất chỉ phát sinh khoản thu 300.000 đồng. Không hiển thị “đã thu 800.000 đồng” ở cấp vận đơn. Nếu không có cách xác định COD cho phần giao, ứng dụng phải chặn kết thúc giao một phần hoặc đưa vào quy trình xin chỉ dẫn, không để nhân viên tự ước lượng.

### 5.3. Giao không thành công và giao lại

Lý do không thành công phải đủ rõ để dẫn đến hành động tiếp theo. “Không liên hệ được”, “người nhận hẹn lại”, “địa chỉ cần xác minh” và “người nhận từ chối” không nhất thiết có cùng quy tắc tái giao hoặc hoàn.

Bản ghi không thành công cần giữ phạm vi kiện, lần giao, lý do, thời điểm và bằng chứng theo chính sách. Không được chuyển thành “đã hoàn về kho” chỉ vì nhân viên chọn “không giao được”. Hoàn về kho là một bước bàn giao hàng thực tế riêng.

Lần giao lại tạo định danh lần giao mới và tham chiếu lần trước. Kết quả lần trước không bị ghi đè. Nhờ vậy, bộ phận vận hành có thể phân biệt hai lần ghé thực tế với một lần ghé bị gửi dữ liệu hai lần.

## 6. Mô hình trạng thái: tách hàng, lần giao, tiền và đồng bộ

### 6.1. Không dùng một chuỗi trạng thái cho mọi đối tượng

| Đối tượng | Ví dụ trạng thái | Ý nghĩa của kết thúc |
|---|---|---|
| Phân công tuyến | Đã phát hành → Đã chấp nhận → Đang thực hiện → Đã kết thúc vận hành | Nhiệm vụ hàng đã có kết quả hoặc đã bàn giao; không tự chứng minh COD đã đối soát xong |
| Quyền giữ kiện | Chờ bàn giao → Nhân viên đã nhận → Đã giao người nhận / Đã bàn giao lại | Xác định bên đang chịu trách nhiệm vật lý |
| Lần giao | Đang thực hiện → Thành công / Một phần / Không thành công | Có kết quả cho phạm vi kiện của lần đó |
| Nghĩa vụ COD | Chưa thu / Thu một phần / Đã thu đủ / Ngoại lệ | So sánh số phải thu hợp lệ với khoản đã thu được chấp nhận |
| Nộp tiền | Đã lập → Chờ tiếp nhận → Đã xác nhận / Có chênh lệch | Có bằng chứng bên nhận đã nhận bao nhiêu; không chỉ là nhân viên đã khai nộp |
| Đồng bộ | Chờ gửi → Đang gửi → Đã chấp nhận / Cần xử lý | Cho biết độ chắc chắn của dữ liệu ở hệ thống dùng chung |

Các nhãn trên là mô hình minh họa để làm rõ ý nghĩa. Nhóm sản phẩm có thể đặt tên khác nhưng cần giữ được sự phân biệt. Một lần giao có thể đã ghi “thành công” trên máy trong khi bằng chứng còn chờ tải lên; ứng dụng phải cho biết đây là kết quả tạm lưu, chưa được xác nhận toàn bộ.

### 6.2. Quy tắc chuyển trạng thái có điều kiện

| Sự kiện | Tiền điều kiện quan trọng | Kết quả được phép | Trường hợp cần chặn hoặc xử lý ngoại lệ |
|---|---|---|---|
| Chấp nhận tuyến | Phân công còn hiệu lực, đúng người, đúng phiên bản | Tuyến đã được nhân viên chấp nhận | Tuyến bị thu hồi hoặc đã chuyển người |
| Xác nhận nhận kiện | Kiện được phép bàn giao, xác định được bên giao và bên nhận | Chuyển quyền giữ kiện theo bàn giao hợp lệ | Kiện thiếu, quét trùng, trạng thái giữ hàng mâu thuẫn |
| Ghi giao thành công | Đúng lần giao, đúng kiện, đáp ứng bằng chứng và COD theo dịch vụ | Kiện được giao, lần giao có kết quả tương ứng | Đã giao trước đó, không thuộc quyền xử lý, thiếu căn cứ bắt buộc |
| Ghi giao một phần | Dịch vụ cho phép, có kết quả từng kiện và quy tắc COD hợp lệ | Cập nhật đúng tập kiện; phần còn lại vẫn theo dõi | Cố giao một phần bộ hàng không cho phép tách |
| Thu COD | Nghĩa vụ và chỉ dẫn có hiệu lực, phương thức thu được phép | Thêm một khoản thu có định danh riêng | Gửi trùng cùng khoản thu hoặc không xác định được số phải thu |
| Xác nhận nộp tiền | Có phiếu, người nhận được phân quyền và số thực nhận | Ghi nhận khoản tiền đã bàn giao, cập nhật phần cần đối soát | Chỉ có khai báo một phía hoặc số nhận không khớp |
| Đóng tuyến | Các kiện đã có nơi chịu trách nhiệm, bản ghi bắt buộc đã xử lý | Đóng vận hành hoặc trạng thái đóng được quy định | Còn kiện mất dấu; không được che khoản COD chưa xong bằng trạng thái đóng |

Sự kiện thu COD có thể được nhập trong cùng màn hình giao hàng nhưng vẫn cần dấu vết riêng. Nếu chính sách cho phép một tình huống giao trước, thu sau, phải mô tả rõ nghĩa vụ còn mở; không để hệ thống hiểu ngầm “giao thành công tức là đã thu đủ”.

## 7. Nhật ký quét mã và bằng chứng giao hàng

### 7.1. Dữ liệu đủ để truy lại một sự kiện

Một bản ghi nghiệp vụ cần cho phép truy ra tối thiểu:

| Nhóm dữ liệu | Nội dung cần giữ | Giá trị khi vận hành có sự cố |
|---|---|---|
| Định danh | Mã sự kiện, loại sự kiện, tuyến, phân công, vận đơn, kiện, lần giao nếu có | Tách quét trùng, gửi lại và lần giao mới |
| Chủ thể | Nhân viên, thiết bị hoặc phiên làm việc phù hợp, bên bàn giao liên quan | Xác định nguồn và trách nhiệm |
| Thời gian | Thời điểm xảy ra do thiết bị ghi, thời điểm hệ thống tiếp nhận, múi giờ/độ lệch nếu có | Không nhầm dữ liệu đến muộn với hoạt động xảy ra muộn |
| Ngữ cảnh | Phiên bản nhiệm vụ/chỉ dẫn, chế độ trực tuyến hay ngoại tuyến | Kiểm tra nhân viên đã thực hiện theo thông tin nào |
| Kết quả | Phạm vi kiện, kết quả, lý do, số tiền thực thu và phương thức khi có | Tính lại trạng thái tổng hợp và bảng kê |
| Bằng chứng | Tham chiếu tệp/bản xác nhận, loại, trạng thái tiếp nhận | Không coi bằng chứng đang chờ tải là đã có đầy đủ |
| Xử lý | Đã chấp nhận, trùng, chờ tiền điều kiện hoặc xung đột; lý do | Giúp hỗ trợ vận hành biết phải xử lý điều gì |

Đây là yêu cầu về khả năng truy vết nghiệp vụ, không phải thiết kế chi tiết giao thức kỹ thuật. Nhóm kỹ thuật có thể chọn cách triển khai khác miễn đáp ứng được kiểm soát và tiêu chí nghiệm thu.

### 7.2. Bằng chứng không thay cho mọi kiểm soát

Ảnh, chữ ký, vị trí và mã xác nhận có giá trị khác nhau tùy dịch vụ. Không suy ra “có vị trí gần địa chỉ” là người nhận đã nhận hàng. Không coi ảnh nhãn kiện là bằng chứng đã thu tiền. Với khoản thanh toán qua kênh điện tử được doanh nghiệp chấp nhận, xác nhận từ nguồn được chỉ định mới là căn cứ trạng thái thanh toán; ảnh màn hình do một bên cung cấp không tự động thay thế kết quả đối soát.

Khi ảnh hoặc chữ ký chưa tải xong do mất mạng, giao diện cần nêu rõ phần còn thiếu và giữ liên kết tới đúng sự kiện. Nếu chính sách bắt buộc bằng chứng được máy chủ tiếp nhận trước khi công nhận giao thành công, kết quả cần ở trạng thái chờ kiểm tra cho tới khi đủ điều kiện. Nếu được phép ghi tạm ngoại tuyến, phải phân biệt rõ với kết quả đã được xác nhận.

Bằng chứng và thông tin người nhận cần chỉ hiển thị cho vai trò có nhu cầu công việc, theo thời hạn lưu trữ đã duyệt. Thiết bị dùng chung, thất lạc hoặc đổi người sử dụng không được làm lộ dữ liệu tuyến cũ. Đây là yêu cầu bảo vệ thông tin trong vận hành, không phải lý do thu thập thêm thông tin cá nhân ngoài nhu cầu giao nhận.

## 8. Mất kết nối, quét trùng và cập nhật sai thứ tự

### 8.1. Ngoại tuyến là một trạng thái vận hành có giới hạn

Trước khi ra tuyến, ứng dụng có thể tải danh sách nhiệm vụ và dữ liệu tối thiểu cần thiết. Chủ quy trình cần quyết định loại hành động nào được lưu ngoại tuyến, trong bao lâu và những tình huống nào buộc phải chờ kết nối hoặc chỉ dẫn của điều phối.

Một sự kiện ngoại tuyến cần được lưu an toàn trên thiết bị theo khả năng được phê duyệt và phải giữ nguyên định danh khi gửi lại. Màn hình cần phân biệt số công việc đã lưu trên máy với số được hệ thống chấp nhận. “Đã gửi yêu cầu” không có nghĩa “đã ghi nhận thành công”.

Không tự động xóa công việc chờ gửi khi nhân viên thoát màn hình, đổi tuyến hoặc ứng dụng khởi động lại. Nếu thiết bị không còn khả năng lưu, cần báo lỗi rõ trước khi nhân viên tin rằng kết quả đã được giữ lại. Các sự cố như hỏng máy hoặc mất máy đi vào quy trình phục hồi, xác minh theo bằng chứng sẵn có; không cho người dùng dựng lại hàng loạt kết quả đã được coi là xác nhận chính thức.

### 8.2. Phân biệt hai loại trùng

- **Gửi lại cùng sự kiện:** do người dùng bấm lại hoặc mạng chập chờn. Hệ thống trả về kết quả cũ, không ghi thêm kiện giao hay khoản COD.
- **Hai sự kiện khác nhau nhưng cùng tác động nghiệp vụ:** hai máy cùng xác nhận giao một kiện, hoặc người dùng tạo mới bản ghi thay vì gửi lại. Không thể chỉ dựa vào mã sự kiện; phải kiểm tra kiện, lần giao, quyền xử lý và kết quả đã được chấp nhận.

Hai lần quét cùng kiện không tự chứng minh gian lận. Đó có thể là thao tác kiểm tra, lỗi mạng hoặc mâu thuẫn phân công. Ứng dụng cần lưu đủ dấu vết và đưa ra cách xử lý phù hợp, không tự kết luận trách nhiệm khi thiếu dữ kiện.

### 8.3. Không dùng thứ tự đến máy chủ làm thứ tự thực tế

Ví dụ thiết bị ghi nhận nhận kiện lúc 08:00, giao kiện lúc 09:00 nhưng khi kết nối lại, sự kiện giao đến hệ thống trước. Nếu hệ thống chỉ xử lý theo thứ tự tiếp nhận, nó có thể kết luận nhân viên giao kiện chưa nhận.

Quy tắc nghiệp vụ cần định nghĩa rõ:

1. Sự kiện có đủ định danh và tiền điều kiện thì được chấp nhận.
2. Sự kiện thiếu tiền điều kiện nhưng có khả năng do đến muộn được giữ ở hàng chờ kiểm tra, không âm thầm bỏ mất.
3. Khi sự kiện liên quan đến đủ, hệ thống đánh giá lại và cập nhật kết quả theo quy tắc.
4. Nếu có mâu thuẫn thực sự, chẳng hạn kiện đã được bàn giao hợp lệ cho người khác, chuyển ngoại lệ cho vai trò xử lý; không tự ghi đè trạng thái.
5. Không dùng riêng đồng hồ thiết bị để phân xử mọi xung đột vì giờ máy có thể sai. Kết hợp định danh lần giao, quan hệ bàn giao, phiên bản phân công và dấu vết xác nhận.

Đối với chuyển tuyến trong lúc ngoại tuyến, một phân công trên máy cũ và một phân công mới có thể cùng xuất hiện. Yêu cầu cần quy định mốc hiệu lực và cách xử lý hàng thực tế đang do ai giữ. Chuyển nhiệm vụ trên màn hình không đủ để xác nhận chuyển hàng giữa hai nhân viên.

## 9. Thu hộ và nộp tiền: quản lý hai lần xác nhận khác nhau

### 9.1. Các số tiền không được trộn lẫn

| Số tiền | Câu hỏi được trả lời |
|---|---|
| COD dự kiến | Theo danh sách tuyến hiện tại, nếu giao theo chỉ dẫn thì cần thu bao nhiêu? |
| COD phải thu cho phần giao | Với đúng phạm vi kiện được giao và chính sách có hiệu lực, cần thu bao nhiêu? |
| Tiền thực thu | Nhân viên đã nhận từ người nhận bao nhiêu, bằng phương thức nào? |
| Tiền khai nộp | Nhân viên đề nghị bàn giao bao nhiêu trong phiếu này? |
| Tiền được bên nhận xác nhận | Điểm thu thực tế đã đếm/tiếp nhận bao nhiêu? |
| Chênh lệch cần xử lý | Số liệu nào không khớp, của khoản thu hay lần bàn giao nào? |

Nếu COD phải thu là 450.000 đồng mà nhân viên chỉ ghi nhận thu 430.000 đồng, còn thiếu 20.000 đồng so với nghĩa vụ. Không tự sửa số phải thu xuống 430.000 đồng để làm khớp màn hình. Nếu có thay đổi hợp lệ từ bên có thẩm quyền, ghi nhận thành một điều chỉnh có căn cứ, hiệu lực và dấu vết riêng.

Tiền mặt và khoản thanh toán không do nhân viên giữ phải theo dõi riêng. Khoản điện tử đã được nguồn hợp lệ xác nhận vào tài khoản doanh nghiệp không được cộng vào số tiền mặt nhân viên phải nộp. Khoản đang chờ xác nhận cũng không được mặc định đã thành công.

### 9.2. Bảng kê và quy trình nộp tiền

Bảng kê COD nên giúp người dùng đi từ tổng tiền xuống từng khoản thu: mã khoản thu, vận đơn, phạm vi kiện/lần giao, người thu, thời điểm, phương thức, số tiền và tình trạng đã gắn với phiếu nộp nào.

Một quy trình tiền mặt có thể được mô tả như sau:

1. Nhân viên chọn các khoản đủ điều kiện để lập phiếu; ứng dụng ngăn cùng một khoản được tính vào hai phiếu đang có hiệu lực.
2. Ứng dụng hiển thị số tổng và danh sách chi tiết; nhân viên nhập/xác nhận số khai nộp.
3. Điểm thu tiếp nhận tiền và kiểm đếm theo quy trình.
4. Người có quyền ghi số thực nhận, tham chiếu biên nhận và kết quả khớp/lệch.
5. Hệ thống liên kết xác nhận với phiếu và khoản thu; khoản chưa được phân bổ rõ vẫn ở trạng thái cần đối soát.
6. Nếu lệch, lưu cả số khai nộp lẫn số thực nhận, lập ngoại lệ và chuyển đúng người xử lý.

Không coi thao tác “Tôi đã nộp” của nhân viên là xác nhận bên thu đã nhận. Nếu doanh nghiệp dùng điểm nộp qua ngân hàng hoặc đối tác, cần xác định nguồn xác nhận hợp lệ và thời điểm đối soát tương ứng. Nội dung bài học chỉ đề cập đối chiếu nghiệp vụ COD, không hướng dẫn lựa chọn sản phẩm tài chính hay cách chuyển tiền ngoài quy trình.

### 9.3. Số dư trách nhiệm tiền mặt

Trong một phạm vi ca hoặc nhân viên đã được định nghĩa, có thể dùng quan hệ kiểm tra:

```text
Tiền mặt còn theo dõi trong trách nhiệm nhân viên
  = Số dư đầu kỳ đã xác nhận
  + Các khoản COD tiền mặt đã thu được chấp nhận
  - Tiền mặt đã nộp được bên nhận xác nhận
  - Các khoản chi ra hợp lệ đã được xác nhận, nếu quy trình cho phép
  +/- Điều chỉnh đã phê duyệt có căn cứ
```

Đây là quan hệ đối chiếu vận hành. Không tự thêm khoản khấu trừ, phí hoặc khoản chi chưa được phép. “Số dư còn theo dõi” không tự kết luận số tiền đang nằm trong túi nhân viên hoặc nguyên nhân chênh lệch. Với phiếu đang tranh chấp, cần đọc cùng trạng thái ngoại lệ và bằng chứng bàn giao.

Khi nộp tiền nhiều lần trong ca, phải có cách xác định số tiền của mỗi phiếu và phần còn lại. Nếu khoản thu chỉ được nộp một phần, hệ thống phải hỗ trợ phân bổ có kiểm soát hoặc chặn theo chính sách, không đánh dấu toàn bộ khoản thu đã nộp chỉ vì xuất hiện trong một phiếu.

## 10. Sản phẩm mẫu: giao một phần, gửi lại và lệch nộp tiền

### 10.1. Dữ kiện minh họa

Tuyến `T-18`, nhân viên `NV-07`, ngày làm việc minh họa theo cùng múi giờ. Tuyến có hai vận đơn và ba kiện. Nhân viên đã nhận đủ ba kiện qua bàn giao hợp lệ. Số dư tiền mặt đầu ca bằng 0. Chỉ sử dụng tiền mặt trong ví dụ này, không có phí, hoàn tiền hoặc điều chỉnh.

| Đơn hàng | Vận đơn | Kiện | COD theo chỉ dẫn đã duyệt | Quy tắc |
|---|---|---|---:|---|
| DH-101 | VD-101 | K-101A | 300.000 đồng | Cho giao theo kiện; COD đã được phân bổ hợp lệ |
| DH-101 | VD-101 | K-101B | 500.000 đồng | Cho giao theo kiện; COD đã được phân bổ hợp lệ |
| DH-102 | VD-102 | K-102A | 450.000 đồng | Giao nguyên kiện |

Diễn biến:

- 08:50: điện thoại mất kết nối; danh sách và chỉ dẫn tuyến đã có trên máy.
- 09:10: lần giao `LG-101-1`, người nhận nhận K-101A và trả 300.000 đồng. K-101B chưa được nhận, lý do hẹn lại. Bằng chứng và kết quả từng kiện được lưu trên thiết bị theo chính sách cho phép.
- 09:40: lần giao `LG-102-1`, K-102A giao thành công, thu 450.000 đồng; bằng chứng được lưu cùng lần giao.
- 10:20: có mạng. Cùng sự kiện giao K-101A được gửi hai lần với cùng mã `EV-101A`. Có bản ghi kết quả đến máy chủ trước bản ghi nhận kiện do các nhóm dữ liệu được gửi khác thứ tự. Sau đó toàn bộ tiền điều kiện và bằng chứng đến đủ, không phát hiện phân công mâu thuẫn.
- Cuối tuyến: K-101B được bàn giao lại kho bằng quét mã và xác nhận hai phía; nhiệm vụ giao lại sẽ được điều phối riêng.
- Nhân viên lập phiếu `NT-18-01`, khai nộp 750.000 đồng. Điểm thu đếm và xác nhận thực nhận 730.000 đồng. Hai bên chưa xác định nguyên nhân lệch 20.000 đồng. Trong ví dụ, quy trình cho phép ghi nhận số thực nhận đã được xác nhận và mở ngoại lệ cho phần chênh lệch.

### 10.2. Câu hỏi tự phân tích

1. Mỗi kiện đang ở đâu sau khi tuyến kết thúc? DH-101 đã giao đủ chưa?
2. Tổng COD đã thu là bao nhiêu? Phần COD nào chưa thu?
3. Gửi hai lần `EV-101A` có làm tăng tổng thu hoặc số kiện đã giao không?
4. Có nên từ chối vĩnh viễn sự kiện giao chỉ vì bản ghi nhận kiện đến sau không?
5. Phiếu NT-18-01 đã khớp chưa? Trách nhiệm tiền mặt còn theo dõi bao nhiêu theo dữ kiện đã xác nhận?

### 10.3. Tự đối chiếu

<details>
<summary>Xem kết quả và giải thích của tình huống xuyên suốt</summary>

- K-101A và K-102A đã giao người nhận sau khi hệ thống xác nhận đủ điều kiện. K-101B đã được bàn giao lại kho, không còn nằm trong quyền giữ hàng của nhân viên. DH-101 vẫn chưa giao đủ; lần giao LG-101-1 có kết quả một phần.
- COD đã thu bằng 300.000 + 450.000 = **750.000 đồng**. COD 500.000 đồng gắn với K-101B chưa thu; đây không phải tiền mặt nhân viên đang giữ và không cộng vào khoản thiếu khi nộp tiền.
- Hai lần gửi `EV-101A` chỉ được tính một lần. Không phát sinh thêm lần giao, khoản thu 300.000 đồng hay kiện thành công thứ hai.
- Sự kiện đến trước tiền điều kiện được giữ chờ đánh giá. Sau khi dữ liệu bàn giao và bằng chứng đầy đủ, hệ thống có thể chấp nhận theo quy tắc. Không dùng thời điểm máy chủ nhận trước/sau để xóa lịch sử thực tế.
- Phiếu khai 750.000 đồng nhưng thực nhận 730.000 đồng nên **có chênh lệch 20.000 đồng**. Số dư trách nhiệm còn theo dõi là 0 + 750.000 − 730.000 = **20.000 đồng**, đi kèm ngoại lệ đang điều tra. Không kết luận ngay nguyên nhân hay người có lỗi. Không ghi đè số khai nộp thành 730.000 đồng để làm phiếu trông khớp.
- Có thể đủ điều kiện đóng phần vận hành hàng sau bàn giao K-101B, nhưng chưa thể coi phần COD của ca đã đối soát xong. Chính sách phải quy định có cho đóng vận hành kèm khoản tiền còn mở hay phải giữ tuyến ở trạng thái chờ đối soát.

Điểm quan trọng là ba con số 500.000 đồng chưa thu, 750.000 đồng đã thu và 20.000 đồng lệch nộp thuộc ba vấn đề khác nhau. Gộp chúng vào một nhãn “nợ COD” sẽ khiến điều phối, nhân viên và người đối soát hiểu khác nhau.

</details>

### 10.4. Bộ quy tắc và bảng kết quả bàn giao cho nhóm sản phẩm

Đầu ra của BA cho tình huống này gồm bộ quy tắc dưới đây, bảng kết quả kiểm thử và các tiêu chí AC-01 đến AC-14 ở mục tiếp theo. Đây là hợp đồng nghiệp vụ minh họa, không phải quy tắc COD mặc định cho mọi dịch vụ.

| Mã quy tắc | Điều kiện xét | Quyết định và dấu vết bắt buộc |
|---|---|---|
| QT-01 | NV-07 chấp nhận T-18 | Ghi nhận phân công; chỉ chuyển quyền giữ từng kiện khi có bàn giao hợp lệ, không dựa riêng vào nút nhận tuyến |
| QT-02 | LG-101-1 chỉ giao K-101A, đủ bằng chứng, chỉ dẫn phân bổ COD đã duyệt | K-101A đã giao; K-101B chưa giao; lần giao một phần; ghi đúng một khoản thu 300.000 đồng liên kết lần giao và kiện |
| QT-03 | EV-101A được gửi lại với cùng định danh và cùng nội dung | Trả kết quả đã có; không tạo lần giao hay khoản thu mới. Nếu cùng định danh nhưng nội dung khác thì mở xung đột, không ghi đè |
| QT-04 | Sự kiện giao đến trước bàn giao hoặc bằng chứng bắt buộc | Lưu chờ kèm lý do; đánh giá lại khi dữ liệu đến đủ. Chỉ chấp nhận khi tiền điều kiện hợp lệ và không có mâu thuẫn quyền giữ kiện |
| QT-05 | Kho nhận lại K-101B bằng bàn giao hai phía | Chuyển quyền giữ K-101B về kho; giữ nguyên lịch sử LG-101-1. Chưa coi COD 500.000 đồng của phần này là đã thu |
| QT-06 | NT-18-01 khai 750.000 đồng, thực nhận 730.000 đồng | Giữ số khai và số đếm; ghi nhận bàn giao 730.000 đồng theo chính sách ví dụ, mở ngoại lệ 20.000 đồng và phân công người đối soát |
| QT-07 | Hàng đã có kết quả nhưng ngoại lệ tiền còn mở | Hiển thị riêng hoàn tất vận hành hàng và chưa hoàn tất đối soát tiền; không tự kết thúc ngoại lệ chỉ vì đóng phần hàng |

| Đối tượng sau xử lý | Kết quả phải có trên báo cáo và chi tiết |
|---|---|
| K-101A / LG-101-1 | Kiện đã giao; lần giao một phần; một khoản thu 300.000 đồng, không nhân đôi do gửi lại |
| K-101B / VD-101 | Kiện ở kho sau bàn giao; vận đơn chưa giao đủ; COD phần chưa giao 500.000 đồng còn chưa thu |
| K-102A / LG-102-1 | Kiện đã giao; lần giao thành công; khoản thu 450.000 đồng được chấp nhận |
| Bảng kê tiền mặt T-18 | Thu 750.000 đồng; khai nộp 750.000 đồng; nhận xác nhận 730.000 đồng; chênh lệch 20.000 đồng đang xử lý |
| Trách nhiệm NV-07 | Không còn giữ kiện của tuyến sau bàn giao; còn theo dõi trách nhiệm tiền mặt 20.000 đồng, chưa kết luận nguyên nhân |

Ba lựa chọn thiết kế cần giải thích khi bàn giao đặc tả:

1. **Tính kết quả từ từng kiện và từng lần giao:** nhờ vậy DH-101 không bị đánh dấu giao đủ khi chỉ K-101A thành công. Nhánh giao lại có mã lần giao mới, giữ được lịch sử lý do hẹn lại.
2. **Tách tiếp nhận dữ liệu khỏi chấp nhận nghiệp vụ:** điện thoại được tiếp tục làm việc theo chính sách ngoại tuyến nhưng không tuyên bố bằng chứng đã hợp lệ trước khi hệ thống tiếp nhận. Nhánh đến sai thứ tự được giữ chờ, còn xung đột phân công thật cần người xử lý.
3. **Tách nghĩa vụ COD, khoản thu và xác nhận nộp:** 500.000 đồng chưa thu không biến thành tiền nhân viên phải nộp; 20.000 đồng lệch không bị che bằng sửa số khai. Mỗi xác nhận có chủ thể và căn cứ riêng để đối chiếu được từ tổng xuống chi tiết.

## 11. Tiêu chí nghiệm thu gắn với công việc thực tế

Các tiêu chí dưới đây sử dụng chính sách minh họa của phần tình huống. Khi áp dụng vào sản phẩm, thay bằng chính sách đã được xác nhận, không sao chép mặc định.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Tuyến T-18 được NV-07 chấp nhận nhưng chưa quét nhận hàng | Tuyến đã chấp nhận; ba kiện chưa tự chuyển thành đã nhận; COD đã thu vẫn bằng 0 |
| AC-02 | K-101A được quét hai lần trong cùng phiên nhận hàng | Danh sách chỉ có một K-101A; bộ đếm tăng một lần; quét lại có phản hồi rõ |
| AC-03 | Chỉ K-101A thành công trong LG-101-1, đủ bằng chứng và thu 300.000 đồng | Chỉ K-101A đã giao; K-101B chưa giao; lần giao một phần; vận đơn chưa giao đủ; thu 300.000 đồng |
| AC-04 | Người dùng chọn giao một phần nhưng chỉ dẫn không xác định được COD tương ứng | Không cho tự nhập số phân bổ tùy ý để hoàn tất; hướng dẫn quy trình xử lý chỉ dẫn thiếu |
| AC-05 | EV-101A được gửi hai lần do mất phản hồi | Có một kết quả nghiệp vụ và một khoản thu 300.000 đồng; lần gửi lại nhận được kết quả đã ghi nhận |
| AC-06 | Hai sự kiện khác mã cùng yêu cầu giao K-101A sau khi đã được xác nhận giao | Không giao hay thu tiền lần hai; bản ghi thứ hai được xác định trùng tác động hoặc ngoại lệ theo quy tắc |
| AC-07 | Thiết bị ngoại tuyến lưu kết quả giao và khởi động lại ứng dụng | Kết quả còn trong danh sách chờ; không hiển thị là máy chủ đã xác nhận; không mất liên kết bằng chứng |
| AC-08 | Kết quả giao đến trước sự kiện nhận kiện liên quan | Giữ chờ tiền điều kiện; sau khi đủ dữ liệu thì đánh giá lại; không mất sự kiện hoặc tự bỏ kiểm soát quyền giữ hàng |
| AC-09 | Kết quả giao đến sau khi tuyến đã đổi người, phát hiện xung đột quyền giữ kiện | Không âm thầm ghi đè; nêu xung đột và người xử lý; giữ nguyên dấu vết của cả phân công lẫn sự kiện |
| AC-10 | Kết quả có đủ dữ liệu nhưng tệp bằng chứng bắt buộc chưa tải thành công | Phản ánh rõ bằng chứng còn chờ; không tuyên bố đã xác nhận đầy đủ; có khả năng tiếp tục gửi đúng tệp cho đúng sự kiện |
| AC-11 | Nhân viên bấm lập lại NT-18-01 vì phản hồi chậm | Không có hai phiếu có hiệu lực cho cùng yêu cầu; không trừ trách nhiệm tiền hai lần |
| AC-12 | NT-18-01 khai 750.000 đồng, bên nhận xác nhận 730.000 đồng | Giữ cả hai số; phiếu có chênh lệch 20.000 đồng; chỉ 730.000 đồng được ghi nhận bàn giao theo chính sách ví dụ |
| AC-13 | Còn K-101B chưa giao và COD 500.000 đồng chưa thu | 500.000 đồng là nghĩa vụ còn mở của phần chưa giao, không bị cộng vào tiền mặt nhân viên phải nộp |
| AC-14 | Lần giao lại K-101B được tạo sau khi bàn giao kho và phân công mới hợp lệ | Có mã lần giao mới; lịch sử LG-101-1 không bị sửa thành giao đủ; trách nhiệm giữ kiện theo lần bàn giao mới |

Ngoài trạng thái trên màn hình, nghiệm thu cần đối chiếu nhật ký sự kiện, danh sách kiện và bảng kê COD. Một màn hình tổng tiền đúng nhưng chi tiết vẫn có khoản trùng chưa được coi là đạt. Tương tự, tổng số kiện đúng nhưng quyền giữ của một kiện bị mất dấu vẫn là lỗi nghiệp vụ.

## 12. Khai thác ngoại lệ và đo hiệu quả ứng dụng

Một danh sách ngoại lệ hữu ích phải cho biết vấn đề, đối tượng, thời điểm phát hiện, mức ảnh hưởng, người xử lý và hành động tiếp theo. Những nhóm đáng ưu tiên gồm:

- Bản ghi giao chờ tiền điều kiện hoặc bằng chứng quá thời hạn vận hành đã thống nhất.
- Kiện đã nhận nhưng hết ca chưa có kết quả giao hay xác nhận bàn giao lại.
- Sự kiện từ phân công cũ xung đột với người đang thực hiện.
- Khoản thu đã ghi nhận nhưng chưa vào bảng kê theo thời hạn phải nộp.
- Phiếu nộp có số khai và số thực nhận khác nhau, hoặc có xác nhận nhưng chưa phân bổ rõ về khoản thu.

Đồng hồ theo dõi quá hạn phải có định nghĩa: bắt đầu từ lúc thu tiền, kết thúc ca hay mốc nộp được chỉ định? Nếu không, cảnh báo “nộp chậm” có thể sai với ca làm ban đêm hoặc tuyến ngoại tỉnh có quy định riêng.

| Chỉ số | Cách hiểu cần thống nhất | Rủi ro nếu đọc sai |
|---|---|---|
| Tỷ lệ nhận đủ hàng trước khởi hành | Số phiên nhận đủ theo danh sách hợp lệ / số phiên thuộc phạm vi đo | Danh sách tuyến đổi sau khởi hành làm sai mẫu số |
| Tỷ lệ giao thành công lần đầu | Tính trên vận đơn hoặc kiện, theo đúng định nghĩa lần giao đầu | Một lần gửi lại bị tính thành lần giao thứ hai |
| Số bản ghi chờ đồng bộ | Tách theo thiết bị, độ tuổi và loại nghiệp vụ | Chỉ nhìn tổng số, bỏ qua vài khoản COD bị treo lâu |
| Tỷ lệ bằng chứng đủ điều kiện | Kết quả có đủ bằng chứng hợp lệ / kết quả bắt buộc có bằng chứng | Đếm tệp đã chọn trên máy thay vì tệp đã tiếp nhận |
| Chênh lệch nộp COD | So sánh tiền khai, tiền nhận và phần được xác nhận trong cùng phạm vi | Trộn COD chưa thu của kiện chưa giao vào lệch tiền mặt |
| Thời gian xử lý ngoại lệ | Từ mốc phát hiện quy định đến khi được giải quyết có căn cứ | Đóng cảnh báo nhưng chưa giải quyết dữ liệu gốc |

Không dùng tốc độ bấm “giao thành công” làm thước đo duy nhất. Mục tiêu của ứng dụng là giảm thời gian thao tác mà không làm mất dấu kiện, bằng chứng hoặc tiền. Tỷ lệ hoàn thành cao nhưng nhiều khoản thu bị ghi hai lần là dấu hiệu quy trình chưa được kiểm soát, không phải năng suất tăng.

## 13. Những quyết định BA cần chốt trước khi triển khai

Trước khi thống nhất phạm vi ứng dụng, cần có câu trả lời cụ thể cho các quyết định sau:

1. Đơn vị nào được quét và bàn giao: vận đơn, kiện hay cả hai? Quan hệ nhiều kiện được hiển thị và kiểm đếm ra sao?
2. Chấp nhận tuyến, nhận hàng vật lý và chuyển người phụ trách có những mốc xác nhận nào?
3. Những dịch vụ nào cho phép giao một phần; COD cho từng phần được xác định và phê duyệt ở đâu?
4. Kết quả giao nào cần loại bằng chứng gì; thiếu bằng chứng thì còn ở trạng thái nào?
5. Ngoại tuyến được phép làm đến đâu; sự kiện chờ đồng bộ, trùng hoặc sai thứ tự được người dùng nhìn thấy thế nào?
6. Một khoản thu được định danh ra sao để gửi lại không tạo tiền mới; sửa sai được thực hiện bằng điều chỉnh nào và ai phê duyệt?
7. Khi nộp tiền, đâu là xác nhận của người nộp, đâu là xác nhận của người nhận; phần chênh lệch được theo dõi và phân bổ thế nào?
8. Khi đóng tuyến, hàng, tiền và dữ liệu có điều kiện đóng riêng không; ai chịu trách nhiệm với từng phần còn mở?

Một đặc tả tốt cho ứng dụng giao nhận không chỉ mô tả “nhấn nút nào”. Nó phải nối được mỗi thao tác với đối tượng logistics, sự kiện hiện trường, quyền giữ hàng, nghĩa vụ COD và căn cứ xác nhận. Khi những mối nối đó rõ ràng, ứng dụng mới hỗ trợ được tuyến đang chạy thật, kể cả lúc giao một phần, quét lại, mất mạng và phát sinh lệch tiền cần đối soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Bấm “Nhận tuyến” thì mọi kiện thành “Đã nhận” | Gộp phân công với bàn giao vật lý; nhân viên bị gán trách nhiệm cả kiện còn ở kho | Tách hai xác nhận. Sai: nhận tuyến gồm 12 kiện là nhận 12 kiện. Đúng: chỉ 11 kiện có trong bàn giao thực nhận mới chuyển quyền giữ; kiện còn thiếu giữ ngoại lệ |
| Quét lại hoặc gửi lại làm tăng số kiện và tiền thu | Tính theo số thao tác thay vì tác động nghiệp vụ; tổng đúng ở một màn hình nhưng chi tiết có thể bị đếm đôi | Cùng sự kiện trả kết quả cũ; khác mã nhưng cùng kiện/lần giao vẫn kiểm tra trùng tác động. Kiểm thử cả bộ đếm, khoản thu và nhật ký gửi lại |
| Giao một kiện thì toàn bộ vận đơn thành công, COD được chia đều | Thiếu kết quả từng kiện và chỉ dẫn thu cho phần giao; dẫn tới nhận sai số tiền và mất dấu phần chưa giao | Ghi tập kiện thành công, phần còn lại và quy tắc COD được duyệt. Với K-101A, chỉ thu 300.000 đồng theo chỉ dẫn, không tự chia đôi tổng 800.000 đồng |
| Hiển thị “Đã xác nhận giao” khi ảnh mới lưu ở máy | Đồng nhất lưu cục bộ với tiếp nhận bằng chứng; điều phối tin kết quả đã đủ căn cứ dù tệp có thể chưa đến | Hiển thị riêng “Đã lưu trên máy”, “Chờ bằng chứng” và “Đã chấp nhận”. Chỉ cho trạng thái cuối khi đạt chính sách bằng chứng của dịch vụ |
| Sự kiện đến sau ghi đè mọi trạng thái, hoặc đến trước tiền điều kiện thì bị xóa | Lấy thứ tự mạng làm thứ tự nghiệp vụ; có thể mất một kết quả thật hoặc ghi đè bàn giao hợp lệ | Giữ sự kiện thiếu tiền điều kiện để đánh giá lại; khi có mâu thuẫn quyền giữ kiện thì chuyển xử lý. Dùng định danh, phiên bản và quan hệ bàn giao, không chỉ đồng hồ điện thoại |
| Nút “Tôi đã nộp” làm hết ngay trách nhiệm tiền mặt | Nhầm khai nộp với bên nhận đã kiểm đếm; che khoản lệch hoặc trừ cùng tiền hai lần | Chỉ giảm theo số thực nhận được xác nhận đúng quy trình; giữ số khai riêng. Với NT-18-01, ghi 730.000 đồng đã nhận và 20.000 đồng ngoại lệ, không sửa 750.000 đồng thành 730.000 đồng |
| Màn hình nộp tiền cộng cả COD chưa thu và khoản điện tử doanh nghiệp đã nhận | Thiếu phân loại nghĩa vụ, khoản thu và người thực giữ tiền; yêu cầu nhân viên nộp khoản không phải tiền mặt đã giữ | Bảng kê tách chưa thu, thu tiền mặt, điện tử đã xác nhận và đang chờ. Số tiền mặt phải đối chiếu chỉ dùng phạm vi trách nhiệm và phương thức đã được định nghĩa |

## Bài thực hành

Các bài dưới đây độc lập, không cộng gộp dữ kiện giữa các bài. Mọi mã, số tiền và chính sách là giả định để luyện đặc tả nghiệp vụ.

### Bài 1. Chấp nhận tuyến và quét nhận hàng

Tuyến `T-21` được giao cho `NV-21`, danh sách có ba kiện `K-21A`, `K-21B`, `K-21C`. Nhân viên đã chấp nhận tuyến; bên kho và nhân viên xác nhận bàn giao thực tế theo nhật ký quét `K-21A`, `K-21A`, `K-21B`. K-21C chưa có tại điểm bàn giao, không có ngoại lệ nhận thay đã duyệt. Chưa thực hiện lần giao hay thu tiền nào.

**Yêu cầu đầu ra:** Lập bảng cho ba kiện gồm số lần quét, có chuyển quyền giữ cho NV-21 không và lý do. Nêu bộ đếm thực nhận, trạng thái K-21C, số COD đã thu và viết một tiêu chí Given–When–Then cho quét trùng.

### Bài 2. Giao một phần và gửi lại

Vận đơn `VD-22` thuộc một đơn hàng, có `K-22A` và `K-22B`, đều đã được giao nhận hợp lệ cho `NV-22`. Dịch vụ cho giao theo kiện; COD đã duyệt lần lượt là 180.000 đồng và 420.000 đồng. Trong `LG-22-1`, người nhận nhận K-22A và trả đúng 180.000 đồng tiền mặt; K-22B hẹn lại, vẫn do NV-22 giữ. Bằng chứng của kết quả đã được chấp nhận. Sự kiện `EV-22A` được gửi hai lần cùng định danh, cùng nội dung do mất phản hồi; chỉ có một lần giao thực tế.

**Yêu cầu đầu ra:** Nêu kết quả từng kiện, lần giao và vận đơn; tính COD đã thu, COD chưa thu và số khoản thu có hiệu lực. Viết hai quy tắc phân biệt gửi lại EV-22A với một lần giao lại thật của K-22B.

### Bài 3. Kết quả ngoại tuyến đến trước tiền điều kiện

Chính sách minh họa cho phép lưu giao ngoại tuyến nhưng chỉ công nhận cuối cùng khi hệ thống có bàn giao hợp lệ và bằng chứng bắt buộc. `NV-23` có phân công phiên bản 3; nhận `K-23` theo bàn giao `BG-23` lúc 08:00, giao trong `LG-23-1` lúc 09:05. Khi có mạng, máy chủ nhận kết quả `EV-23` lúc 10:01, nhận đủ tệp bằng chứng lúc 10:03 và nhận bản ghi BG-23 lúc 10:06. Các mốc cùng múi giờ; dữ liệu sau kiểm tra hợp lệ, không có chuyển người hay phân công mâu thuẫn. Kiện không có COD.

**Yêu cầu đầu ra:** Lập bảng quyết định tại 10:01, 10:03 và 10:06, phân biệt đã tiếp nhận dữ liệu với đã chấp nhận kết quả nghiệp vụ. Viết hai tiêu chí nghiệm thu cho giữ chờ và đánh giá lại; nêu thông tin nào phải bổ sung nếu sau đó phát hiện đồng hồ máy sai.

### Bài 4. Thiết kế bảng kê tiền và tiêu chí đóng ca

Ca `CA-24` của `NV-24` có số dư trách nhiệm tiền mặt đầu ca đã xác nhận 40.000 đồng. Trong ca có hai khoản COD tiền mặt được chấp nhận: `TH-24A` 250.000 đồng và `TH-24B` 370.000 đồng. Khoản `TH-24C` 200.000 đồng đã được nguồn hợp lệ xác nhận thanh toán điện tử vào tài khoản doanh nghiệp; nhân viên không giữ khoản này. Không có chi ra, hoàn tiền hoặc điều chỉnh. Phiếu `NT-24` khai nộp 660.000 đồng; bên nhận được phân quyền xác nhận thực nhận 650.000 đồng. Chính sách cho ghi số thực nhận đã xác nhận và mở ngoại lệ chênh lệch. Tất cả kiện của ca đã giao hoặc bàn giao lại hợp lệ, không còn sự kiện hàng chờ xử lý.

**Yêu cầu đầu ra:** Lập bảng tách thu tiền mặt trong ca, thu điện tử, tiền mặt cần đối chiếu trước nộp, khai nộp, thực nhận và số dư trách nhiệm còn theo dõi. Đề xuất trạng thái phần hàng, phần tiền và ba tiêu chí Given–When–Then để ngăn đếm lặp phiếu, che chênh lệch và cộng sai thanh toán điện tử.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Kiện | Lần quét | Chuyển quyền giữ cho NV-21 | Lý do |
|---|---:|---|---|
| K-21A | 2 | Có, một lần | Cùng kiện trong cùng phiên bàn giao, quét lặp không tạo kiện thứ hai |
| K-21B | 1 | Có | Hàng thực tế được hai bên xác nhận bàn giao |
| K-21C | 0 | Không | Chỉ có trong dự kiến, chưa bàn giao thực tế |

Bộ đếm thực nhận là 2/3 kiện; K-21C là thiếu/chưa nhận và cần điều phối xử lý, không gán trách nhiệm giữ cho NV-21. COD đã thu bằng 0 vì chưa có khoản thu. **Given** K-21A đã ghi nhận trong phiên bàn giao, **When** quét lại K-21A, **Then** báo đã ghi nhận, vẫn một dòng kiện và tổng thực nhận không tăng. Tiêu chí này kiểm tra cả phản hồi lẫn tác động nghiệp vụ.

**Bài 2.** K-22A đã giao, K-22B chưa giao và vẫn do NV-22 giữ; LG-22-1 là một phần, VD-22 chưa giao đủ. Đã thu 180.000 đồng, chưa thu 420.000 đồng; chỉ một khoản thu có hiệu lực. Quy tắc thứ nhất: cùng EV-22A, cùng nội dung thì trả kết quả đã chấp nhận, không tăng tiền hoặc tạo lần giao. Quy tắc thứ hai: lần giao lại thật của K-22B cần mã lần giao mới và phân công còn hiệu lực, tham chiếu lịch sử LG-22-1; không sửa lần giao cũ thành giao đủ. Hai quy tắc tách việc mạng thử gửi lại khỏi một hoạt động giao hàng mới.

**Bài 3.**

| Mốc máy chủ nhận | Căn cứ hiện có | Quyết định |
|---|---|---|
| 10:01 | Có kết quả giao, chưa có BG-23 và bằng chứng | Đã tiếp nhận EV-23 nhưng giữ chờ; chưa xác nhận giao cuối cùng |
| 10:03 | Có kết quả và bằng chứng, còn thiếu BG-23 | Tiếp tục chờ tiền điều kiện bàn giao, không xóa kết quả |
| 10:06 | Đủ BG-23 hợp lệ, bằng chứng và phân công | Đánh giá lại, chấp nhận một kết quả giao sau khi mọi điều kiện đều đạt |

Tiêu chí 1: **Given** chưa nhận BG-23, **When** nhận EV-23, **Then** lưu chờ kèm lý do, giữ liên kết lần giao và không tuyên bố đã xác nhận cuối cùng. Tiêu chí 2: **Given** EV-23 đang chờ, **When** BG-23 và bằng chứng hợp lệ đã đủ, **Then** đánh giá lại thành đúng một kết quả được chấp nhận, giữ cả thời điểm xảy ra lẫn thời điểm tiếp nhận. Nếu đồng hồ sai, cần dấu vết bàn giao hai phía, phiên bản phân công và khoảng lệch/thông tin kiểm tra thời gian; không chỉ dựa vào thứ tự giờ máy để tự ghi đè hay kết luận lỗi nhân viên.

**Bài 4.**

| Chỉ tiêu | Kết quả |
|---|---:|
| COD tiền mặt thu trong ca | 250.000 + 370.000 = 620.000 đồng |
| Thanh toán điện tử đã xác nhận | 200.000 đồng, theo dõi riêng, không thuộc tiền mặt nhân viên giữ |
| Tiền mặt cần đối chiếu trước nộp | 40.000 + 620.000 = 660.000 đồng |
| Khai nộp / Thực nhận đã xác nhận | 660.000 / 650.000 đồng |
| Chênh lệch phiếu | 660.000 − 650.000 = 10.000 đồng |
| Số dư trách nhiệm còn theo dõi | 40.000 + 620.000 − 650.000 = 10.000 đồng |

Phần hàng đủ điều kiện hoàn tất theo dữ kiện đề; phần tiền còn ngoại lệ đối soát 10.000 đồng. Việc đóng vận hành cả ca có thể là “Hoàn tất hàng, chờ đối soát tiền” nếu chính sách cho phép, không phải “Đã đối soát xong”. Không kết luận nguyên nhân khoản lệch hoặc tự phân bổ nó về TH-24A hay TH-24B khi chưa có căn cứ.

- **Given** NT-24 đã được xử lý, **When** nhận lại cùng yêu cầu xác nhận, **Then** trả kết quả cũ, không trừ thêm 650.000 đồng lần nữa.
- **Given** NT-24 khai 660.000 đồng, **When** bên nhận xác nhận 650.000 đồng, **Then** giữ cả hai số, chỉ ghi nhận 650.000 đồng đã bàn giao và mở ngoại lệ 10.000 đồng với người xử lý; không tự sửa số khai cho khớp.
- **Given** TH-24C đã xác nhận vào tài khoản doanh nghiệp, **When** lập bảng kê tiền mặt, **Then** không cộng 200.000 đồng vào số nhân viên phải nộp và vẫn có thể truy ra khoản điện tử trên chi tiết riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhân viên chấp nhận tuyến nhưng chưa chắc đã chịu trách nhiệm giữ toàn bộ kiện trong tuyến?
2. Điểm phân biệt một lần giao lại với việc điện thoại gửi lại kết quả của lần giao cũ là gì?
3. Ảnh bằng chứng đã chọn trên máy khác gì với bằng chứng đủ điều kiện để chấp nhận kết quả giao?
4. Vì sao COD chưa thu của kiện chưa giao không được cộng vào chênh lệch nộp tiền mặt?
5. Điều gì xảy ra nếu hai sự kiện có mã khác nhau cùng xác nhận giao một kiện? Vì sao chỉ kiểm tra mã sự kiện chưa đủ?
6. Khi hàng đã bàn giao xong nhưng phiếu nộp tiền còn lệch, có thể kết luận “nhân viên đã hết mọi trách nhiệm” không? Cần xem những căn cứ nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chấp nhận tuyến xác nhận nhiệm vụ được phân công; quyền giữ hàng chỉ thay đổi theo bàn giao thực tế hợp lệ. Nếu gộp hai mốc, kiện thiếu ở kho sẽ bị coi nhầm là nhân viên đã nhận.
2. Lần giao lại là hoạt động giao thực tế mới, có định danh lần giao và căn cứ phân công tương ứng, tham chiếu lịch sử trước. Gửi lại giữ cùng định danh sự kiện của hoạt động cũ để không tạo thêm lần giao hoặc khoản thu.
3. Ảnh trên máy có thể chưa tải được hoặc chưa đáp ứng chính sách loại bằng chứng. Chấp nhận cuối cùng cần đúng liên kết kiện/lần giao, đủ căn cứ và trạng thái tiếp nhận theo chính sách, không chỉ có hình thu nhỏ trên màn hình.
4. COD chưa thu là nghĩa vụ còn mở của phạm vi hàng, chưa phải tiền mặt nhân viên đã nhận. Chênh lệch nộp tiền so sánh các số trong cùng trách nhiệm tiền mặt, gồm số dư đầu kỳ và khoản thu được chấp nhận, tránh yêu cầu nộp tiền chưa từng giữ.
5. Hệ thống phải kiểm tra tác động theo kiện, lần giao, quyền xử lý và kết quả đã chấp nhận để ngăn hai lần giao hoặc hai khoản thu trái quy tắc. Hai mã khác nhau có thể vẫn là cùng một tác động nghiệp vụ, nên kiểm tra định danh sự kiện chỉ xử lý được một loại trùng.
6. Không. Bàn giao hàng có thể kết thúc trách nhiệm giữ kiện nhưng chưa giải quyết số tiền lệch. Cần xem phiếu, số khai, xác nhận số thực nhận, bảng kê khoản thu, ngoại lệ và chính sách đóng ca; không suy ra nguyên nhân hay lỗi cá nhân chỉ từ số lệch.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tuyến hiển thị đúng nhân viên, ca và phiên bản phân công; nhận tuyến không tự xác nhận nhận đủ hàng.
- [ ] Mỗi kiện trong danh sách nhận hàng có kết quả thực nhận hoặc ngoại lệ; quét lặp không làm tăng bộ đếm.
- [ ] Phân biệt được đơn hàng, vận đơn, kiện và lần giao khi truy từ trạng thái tổng xuống chi tiết.
- [ ] Giao một phần chỉ áp dụng cho dịch vụ được phép; kết quả từng kiện và chỉ dẫn COD tương ứng đều xác định được.
- [ ] Mỗi kết quả giao liên kết đúng bằng chứng; bằng chứng chỉ lưu ở thiết bị không bị hiển thị như đã được chấp nhận đầy đủ.
- [ ] Khởi động lại ứng dụng không làm mất bản ghi chờ và liên kết bằng chứng; giao diện phân biệt lưu cục bộ với được máy chủ chấp nhận.
- [ ] Gửi lại cùng sự kiện và hai sự kiện khác mã trùng tác động đều có kịch bản kiểm thử ngăn giao/thu tiền hai lần.
- [ ] Dữ liệu đến sai thứ tự được giữ chờ rồi đánh giá lại; xung đột phân công thật không bị ghi đè theo quy tắc “đến sau thắng”.
- [ ] Bảng kê tách COD chưa thu, tiền mặt đã thu và thanh toán điện tử; tổng khớp với từng khoản có hiệu lực.
- [ ] Phiếu nộp giữ riêng số khai, số thực nhận và người xác nhận; có chênh lệch thì mở ngoại lệ, không tự điều chỉnh cho khớp.
- [ ] Điều kiện đóng hàng, đóng tiền và hoàn tất đồng bộ được kiểm tra riêng; mọi phần chưa xong đều có người chịu trách nhiệm xử lý.
- [ ] Quyền xem bằng chứng, dữ liệu tuyến cũ và thời hạn lưu trữ đã được xác định; chỉ thu thập thông tin cần cho giao nhận.

## Tài liệu tham khảo

- [GS1 – EPCIS](https://www.gs1.org/standards/epcis): Tra cứu chuẩn chia sẻ sự kiện truy vết để phân tích đối tượng, thời gian, địa điểm và ngữ cảnh bàn giao trong chuỗi logistics; không coi đây là quy định sẵn có cho trạng thái giao hoặc COD của doanh nghiệp.
- [GS1 – Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc): Tra cứu định danh đơn vị logistics, hỗ trợ thảo luận đơn vị quét và quan hệ giữa đơn vị logistics với mã vận đơn; không mặc định mọi kiện đều đang dùng SSCC.
- [Android Developers – Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first): Tra cứu mô hình làm việc khi mất kết nối và đồng bộ lại, làm cơ sở thảo luận tác động tới bản ghi chờ, độ chắc chắn của dữ liệu và trải nghiệm nhân viên ngoài tuyến.
- [OWASP – Mobile Application Security Verification Standard (MASVS)](https://mas.owasp.org/MASVS/): Tra cứu các nhóm kiểm soát bảo vệ dữ liệu và quyền truy cập trên ứng dụng di động, áp dụng khi rà soát lưu bằng chứng giao hàng và dữ liệu tuyến trên thiết bị.
