# Tổng hợp trạng thái vận đơn khi các kiện đi theo những nhánh khác nhau

> Một vận đơn có thể đồng thời chứa kiện đã giao, kiện đang giao lại, kiện đang hoàn và phần hàng chưa được tiếp nhận. Kết quả tổng hợp phải giữ được phạm vi của từng kết luận, không lấy một kiện đi nhanh nhất hoặc một bản quét đến sau cùng để đại diện cho toàn bộ vận đơn.

## Mục tiêu học tập

- Xác định tập kiện và phiên bản phạm vi dùng làm mẫu số cho một báo cáo vận đơn.
- Lập phân bố các nhóm kết quả loại trừ nhau, kiểm tra tổng và phát hiện đếm kép.
- Viết nhãn tổng phân biệt giao đủ, giao một phần, kết thúc hỗn hợp và phần chưa đủ căn cứ.
- Đối chiếu trạng thái trước/sau đồng bộ muộn mà giữ được lịch sử báo cáo và bằng chứng từng kiện.
- Thiết kế tiêu chí nghiệm thu cho thay đổi phạm vi, tranh chấp POD và chênh lệch COD mà không làm sai kết quả hàng.


Khi khách hỏi “vận đơn này xong chưa?”, người vận hành cần trả lời được **xong phần nào, theo bằng chứng nào và còn ai phải xử lý phần còn lại**. Một nhãn duy nhất như “đang vận chuyển” có thể quá mơ hồ; một nhãn như “giao thành công” lại có thể sai nghiêm trọng nếu mới một trong bốn kiện được người nhận chấp nhận.

Bài học xây dựng cách tổng hợp cho một dịch vụ giao nhận giả định. Các mã, tiền, mốc giờ, tên trạng thái và quy tắc dưới đây là dữ liệu học tập, không phải quy trình bắt buộc của một hãng vận chuyển. Trọng tâm là yêu cầu nghiệp vụ và tiêu chí nghiệm thu, không phải xây dựng hệ thống xử lý sự kiện.

## 1. Tổng hợp theo đúng đối tượng và câu hỏi nghiệp vụ

Trước khi quyết định trạng thái tổng, cần phân biệt bốn đối tượng:

| Đối tượng | Phạm vi cần theo dõi | Điều không được suy ra từ đối tượng khác |
| --- | --- | --- |
| Đơn hàng | Nhu cầu thương mại theo dòng hàng, lượng cần giao, hủy hoặc xử lý sau bán | Một vận đơn kết thúc chưa chứng minh mọi phần của đơn đã được thực hiện |
| Kiện hàng | Đơn vị vật lý có mã nhận diện và lịch sử nhận giữ, bàn giao, giao hoặc hoàn | Một lần đọc mã không tự chứng minh hàng đã được người nhận chấp nhận |
| Vận đơn | Phạm vi dịch vụ vận chuyển và tập phần hàng đã được xác định | Một kiện hoàn tất không kéo tất cả kiện còn lại sang cùng kết quả |
| Lần giao | Một lượt thực hiện với thời gian, người thực hiện, phạm vi kiện và kết quả từng kiện | Một lần giao thất bại không mặc nhiên là vận đơn thất bại vĩnh viễn |

Một lần giao có thể bao gồm hai kiện, trong đó một kiện được nhận và một kiện bị từ chối. Kết quả cần nằm ở chi tiết **lần giao–kiện**. Khi tổng hợp về vận đơn, dùng kết quả có hiệu lực của mỗi kiện; không đếm số bản ghi kết quả giao làm số kiện đã giao.

Cũng cần tách các câu hỏi tưởng như giống nhau:

- **Đã giao đủ chưa?** Xét kết quả giao đến người nhận của toàn bộ phần hàng thuộc phạm vi phải giao.
- **Đã kết thúc xử lý giao nhận chưa?** Một số kiện có thể kết thúc bằng nhận hoàn hoặc một quyết định xử lý ngoại lệ được chấp thuận, không phải giao thành công.
- **Còn hàng trên mạng không?** Xét bên đang giữ từng kiện và bằng chứng bàn giao; kiện chưa nhận vào mạng cần được thể hiện riêng.
- **Đã đối soát tiền chưa?** Xét các khoản thực thu, thực nộp và phần chuyển trả; không lấy kết quả hàng làm bằng chứng tiền.

Không nên đặt tên cả bốn câu trả lời là “hoàn tất”. Nếu giao diện buộc phải có một trạng thái chính, trạng thái đó vẫn phải đi cùng số lượng theo nhánh và các cờ việc còn mở.

## 2. Chốt tập kiện trước khi đếm trạng thái

### 2.1. Danh sách phải quản lý khác với danh sách đã quét thấy

Giả sử vận đơn `VD-640` được chấp nhận phục vụ bốn kiện `K-A`, `K-B`, `K-C`, `K-D`. Ba kiện đã được hãng nhận, kiện D chưa được bàn giao. Khi tổng hợp, không được lấy mẫu số là ba chỉ vì nhật ký quét mới có ba mã.

Nên giữ ít nhất hai chỉ tiêu:

| Chỉ tiêu | Ý nghĩa trong ví dụ | Công dụng |
| --- | --- | --- |
| Phạm vi dịch vụ đang hiệu lực | Bốn kiện theo danh sách đã chấp thuận | Xác định phần việc phải giải thích được khi đánh giá toàn vận đơn |
| Đã tiếp nhận vật lý | Ba kiện có bằng chứng nhận thực tế | Xác định trách nhiệm giữ hàng đã bắt đầu trong mạng |

Trong tình huống này, “ba trên bốn kiện đã nhận vào mạng” là thông tin đúng. “Đã nhận toàn vận đơn” là sai. Nếu D chưa được nhận, chủ hàng có thể vẫn giữ D; không được gán hãng vận chuyển đang làm mất D chỉ từ sự thiếu vắng bản quét.

Danh sách dự kiến ban đầu, danh sách chấp nhận dịch vụ và danh sách thực nhận có thể là ba phạm vi khác nhau. Yêu cầu phải nêu rõ đang dùng danh sách nào. Một hồ sơ đặt chỗ chưa được hãng chấp nhận không nên bị âm thầm đưa vào mẫu số của báo cáo cam kết đã nhận.

### 2.2. Thay đổi phạm vi cần căn cứ, không phải thao tác làm đẹp chỉ số

Nếu chủ hàng hủy D trước tiếp nhận và việc hủy được chấp thuận theo dịch vụ, phiên bản phạm vi mới có thể còn ba kiện. Hồ sơ phải lưu:

1. Phiên bản cũ gồm những kiện nào và có hiệu lực khi nào.
2. Đề nghị thay đổi, người có quyền chấp thuận và lý do.
3. Bằng chứng D chưa được nhận, hoặc cách xử lý nếu đã có bản tin nhận xung đột.
4. Thời điểm áp dụng phạm vi mới và báo cáo nào sử dụng phiên bản đó.
5. Ảnh hưởng tới COD kế hoạch, phí, lịch giao và nghĩa vụ thương mại có liên quan.

Không xóa D khỏi lịch sử chỉ vì D chưa có tiến triển. Đối với một kiện đã được nhận vào mạng, yêu cầu hủy giao thường mở ra một cách xử lý hàng tiếp theo; nó không làm kiện vật lý và trách nhiệm nhận giữ biến mất.

### 2.3. Tránh đếm kép khi tách hoặc gộp kiện

Nếu một kiện gốc được mở và đóng lại thành hai kiện con theo phê duyệt, tổng hợp hiện tại phải dựa trên phần hàng đang có hiệu lực và liên kết nguồn–đích. Không cộng cả kiện gốc đã hết hiệu lực vận hành với hai kiện mới thành ba phần phải giao độc lập.

Cần trả lời đồng thời hai câu hỏi: hiện có bao nhiêu đơn vị vật lý đang hoạt động, và các đơn vị đó đại diện cho lượng hàng nào của cam kết ban đầu. Một kiện đã giao và một kiện đang đi không được coi là “một nửa đơn” nếu nội dung hai kiện có lượng hoặc giá trị khác nhau. Tỷ lệ theo số kiện chỉ là tỷ lệ kiện, không tự biến thành tỷ lệ số món, khối lượng, giá trị hoặc COD.

## 3. Chuẩn hóa kết quả từng kiện trước khi tổng hợp

Một tên trạng thái của đối tác có thể nói về nhận vào kho, nhận giữ ở điểm hoặc giao đến người nhận cuối. Trước khi đưa vào báo cáo chung, phải xác định bằng chứng đó đang xác nhận công đoạn và phạm vi nào. Không ánh xạ chỉ theo từ gần nghĩa, chẳng hạn đổi mọi chữ “delivered” thành “đã giao người nhận”.

Mỗi kiện nên có một bản mô tả nghiệp vụ tối thiểu:

| Nhóm dữ kiện | Nội dung cần giữ | Lý do |
| --- | --- | --- |
| Định danh | Mã kiện nội bộ, mã nhãn/đối tác có hiệu lực, vận đơn và phần hàng liên quan | Đổi nhãn không được tạo thêm một kiện vào tổng |
| Nhận giữ | Bên giữ được xác nhận, nơi bàn giao gần nhất, thời điểm và căn cứ | Không gán chung một vị trí cho các kiện đã rẽ nhánh |
| Kết quả giao nhận | Kết quả hiện tại của kiện, bằng chứng và phiên bản quyết định | Phân biệt chờ giao lại, đang hoàn và đã nhận hoàn |
| Lần giao | Lượt thực hiện tạo kết quả, phạm vi kiện, người thực hiện và lý do | Không xóa lịch sử thất bại khi lần sau thành công |
| Chất lượng bằng chứng | Đã xác minh, đang chờ, có xung đột hoặc đã bị hiệu chỉnh | Không dùng bằng chứng đang tranh chấp để khẳng định giao đủ |
| Tiền | COD kế hoạch được chấp thuận, khoản thực thu, khoản thực nộp liên quan | Không cộng COD chưa thu vào tiền thất thoát |
| Mốc dữ liệu | Thời điểm sự việc, thời điểm hệ thống tiếp nhận, mốc chốt báo cáo | Giải thích được báo cáo trước và sau đồng bộ |

Trong mô hình minh họa, các kiện đang thuộc phạm vi được phân vào các nhóm chính **loại trừ nhau tại cùng mốc đánh giá**:

| Nhóm chính | Điều kiện nghiệp vụ mẫu | Chưa được kết luận |
| --- | --- | --- |
| Chờ tiếp nhận | Thuộc phạm vi dịch vụ nhưng chưa có bằng chứng nhận vật lý hợp lệ | Hãng đang giữ kiện hoặc đã hoàn tất lấy |
| Đang xử lý trong mạng | Đã nhận, còn ở kho/chặng trung chuyển, chưa có lần giao đang thực hiện | Đã đến người nhận chỉ vì đã tới kho đích |
| Đang giao | Có lượt giao đang thực hiện cho kiện, chưa có kết quả kết thúc được xác minh | Đã giao hoặc đã thất bại từ một dự báo |
| Chờ xử lý sau lần giao | Lần giao đã kết thúc chưa thành công; kiện chờ giao lại, quyết định hoặc lịch mới | Đang có một lượt giao hoạt động, nếu chưa mở lượt mới |
| Đã giao | Có kết quả giao được chấp nhận và bằng chứng đúng kiện/phạm vi | Tiền đã nộp hoặc mọi kiện khác cũng được giao |
| Đang hoàn | Luồng hoàn đã bắt đầu theo quy tắc và kiện chưa được xác nhận nhận hoàn | Chủ hàng đã nhận lại chỉ vì có lệnh hoàn |
| Đã nhận hoàn | Có xác nhận nơi nhận hoàn cho đúng phần hàng | Nghĩa vụ tài chính hoặc thương mại đều đã đóng |
| Chờ xác minh/ngoại lệ khác | Dữ kiện chưa đủ hoặc có xung đột khiến chưa thể phân loại chắc chắn | Tự chọn nhánh thuận lợi nhất để đạt chỉ tiêu |

Tên nhóm có thể khác ở doanh nghiệp, nhưng điều kiện phải rõ và kiểm thử được. Kiện có thể có nhiều thuộc tính cùng lúc, ví dụ “đang hoàn” và “có hư hỏng đang xác minh”; chỉ nhóm chính trong cùng chiều kết quả mới cần loại trừ nhau. Cờ hư hỏng, rủi ro trễ và thiếu tiền thuộc các chiều riêng, không cộng vào tổng số kiện như những kiện mới.

Trường hợp mất hàng hoặc kết thúc theo quyết định bồi thường cần chính sách riêng, thẩm quyền và bằng chứng tương ứng. Không tự quy “không thấy cập nhật” thành “mất”, cũng không xếp quyết định xử lý tổn thất vào “giao thành công”.

## 4. Tạo trạng thái tổng bằng phân bố, không bằng mức cao nhất

### 4.1. Bảng phân bố là nền của nhãn tổng

Gọi `N` là số kiện đang thuộc phạm vi đánh giá. Đếm **mã kiện hợp lệ duy nhất** trong mỗi nhóm chính, không đếm số sự kiện. Với các nhóm đã thiết kế đầy đủ và loại trừ nhau:

```text
N = chờ tiếp nhận + đang xử lý trong mạng + đang giao
  + chờ xử lý sau lần giao + đã giao + đang hoàn
  + đã nhận hoàn + chờ xác minh/ngoại lệ khác
```

Đây là đẳng thức kiểm soát số lượng, không phải thứ tự tiến triển. “Đang hoàn” không cao hoặc thấp hơn “đã giao” để có thể dùng phép lấy lớn nhất. Số lượng nhóm cộng không khớp N phải sinh cảnh báo dữ liệu, không ép vào một nhãn để che chênh lệch.

Ví dụ: `đã giao=2`, `đang hoàn=1`, `chờ tiếp nhận=1`, các nhóm khác bằng 0. Kết quả đúng là “giao một phần, còn hoàn và chờ tiếp nhận”, kèm danh sách ba nhánh. Không được chọn “đã giao” vì có kiện đã tới cuối luồng chính, hay chọn “đang hoàn” và làm người đọc tưởng cả bốn kiện đều đang quay về.

### 4.2. Quyết định hoàn tất cần xét toàn bộ phần hàng

| Điều kiện đã được xác minh | Nhãn tổng gợi ý | Việc còn phải hiển thị |
| --- | --- | --- |
| Chưa nhận kiện nào, vẫn có phạm vi đang mở | Chờ tiếp nhận | Số kiện cần nhận, phía đang giữ theo dữ kiện đã có |
| Mọi kiện trong phạm vi đều có kết quả giao hợp lệ | Đã giao đủ theo phạm vi | Cờ tranh chấp mới, đối soát tiền và phiên bản phạm vi |
| Có ít nhất một kiện đã giao, còn kiện chưa kết thúc giao nhận | Giao một phần, còn xử lý | Số và mã kiện theo từng nhánh còn mở |
| Mọi kiện đã kết thúc giao nhận nhưng có cả giao và nhận hoàn | Kết thúc giao nhận, kết quả hỗn hợp | Số giao, số hoàn, nghĩa vụ hàng/tiền/thương mại còn riêng |
| Mọi kiện đều có xác nhận nhận hoàn hợp lệ | Đã nhận hoàn toàn bộ theo phạm vi | Tiền đã thu trước đó, phí/đối soát còn mở nếu có |
| Chưa có kiện đã giao, nhiều nhánh đang xử lý | Đang xử lý nhiều nhánh | Phân bố hiện tại, bên xử lý và bước tiếp theo của từng nhánh |
| Thiếu hoặc xung đột bằng chứng làm chưa thể kết luận đủ phạm vi | Chưa đủ căn cứ chốt | Số kiện đã xác minh và phần cần xác minh, không xóa kết quả chắc chắn |

Nếu `N=0` vì toàn bộ phạm vi được hủy hợp lệ trước tiếp nhận, dùng “đã hủy trước tiếp nhận” hoặc kết quả tương ứng của doanh nghiệp, không kết luận “đã giao đủ 0/0”. Với mẫu số bằng 0, tỷ lệ giao cần thể hiện không áp dụng.

Nếu chỉ một kiện có bằng chứng tranh chấp, không nhất thiết xóa mọi kết quả đúng của các kiện còn lại. Có thể hiển thị “2 kiện đã giao được xác nhận; 1 kiện chờ xác minh” và chặn chốt toàn bộ. Không được vừa tính kiện tranh chấp là đã giao chắc chắn, vừa cộng thêm vào nhóm chờ xác minh làm tăng N.

### 4.3. Quyết định hiển thị có thể ưu tiên, nhưng không thay phân bố

Bộ phận điều hành có thể muốn đưa “thiếu kiện cần xử lý” lên đầu để phân công. Khách hàng có thể cần thấy “người nhận đã nhận 2/4 kiện”. Đây là hai cách trình bày cùng dữ kiện, không phải hai nguồn trạng thái độc lập.

Một quy tắc ưu tiên cảnh báo nên chỉ quyết định **điểm cần chú ý**, không thay kết quả từng kiện hoặc tổng số. Báo cáo phải tách “trạng thái giao nhận” với “vấn đề ưu tiên”. Nếu tất cả kiện đã giao và có thiếu tiền, trạng thái hàng vẫn là đã giao đủ; vấn đề tiền vẫn mở và ngăn chốt đối soát.

## 5. Kiểm soát sự kiện trùng, đến muộn và mất kết nối

Quy trình tổng hợp có thể mô tả bằng các bước nghiệp vụ sau:

```mermaid
flowchart TD
    A["Chọn vận đơn, phạm vi và mốc chốt"] --> B["Xác định tập kiện có hiệu lực"]
    B --> C["Đối chiếu mã nội bộ và mã đối tác"]
    C --> D["Kiểm phạm vi cùng bằng chứng từng kiện"]
    D --> E{"Có bản tin trùng hoặc xung đột?"}
    E -->|Có| F["Giữ dấu vết, loại ảnh hưởng trùng, mở xác minh khi cần"]
    E -->|Không| G["Xác lập kết quả từng kiện"]
    F --> G
    G --> H["Đếm mã kiện theo nhóm loại trừ nhau"]
    H --> I["Đối chiếu tổng với tập phạm vi"]
    I --> J["Lập nhãn tổng và danh sách việc còn mở"]
    J --> K["Đối chiếu COD theo khoản thu riêng"]
    K --> L["Lưu căn cứ, phiên bản và phát hành kết quả"]
```

### 5.1. Trùng bản tin không tạo thêm kiện hoặc thêm kết quả

Khi thiết bị mất mạng, nhân viên có thể gửi lại cùng kết quả giao. Hệ thống phải phân biệt:

- Gửi lại cùng sự việc với cùng định danh và nội dung: ghi dấu vết tiếp nhận nếu cần, không tạo thêm kết quả hoặc thu COD lần hai.
- Hai định danh khác nhau nhưng có dấu hiệu cùng sự việc: cần quy tắc nhận diện trùng nghiệp vụ hoặc xác minh, không chỉ tin rằng khác mã là khác lần giao.
- Cùng định danh nhưng nội dung thay đổi, như số tiền 250.000 thành 200.000: đó là xung đột cần xử lý, không âm thầm bỏ bản sau hoặc cộng cả hai.

Một khách ký nhận hai kiện trong cùng lần giao cũng khác với ký nhận hai lần cho một kiện. Tài liệu nghiệm thu phải kiểm tra **phạm vi chứng từ**, không chỉ sự tồn tại của ảnh hoặc chữ ký.

### 5.2. Thứ tự đến không phải thứ tự xảy ra

Bản tin “xuất giao lúc 14:00” có thể tới máy chủ sau POD xảy ra lúc 15:40. Nó bổ sung lịch sử của lần giao; không được kéo kiện đã có POD được xác minh về “đang giao”. Ngược lại, một bản tin mới hơn không tự hợp lệ chỉ vì có thời điểm lớn hơn: có thể nhầm kiện, nhầm lần giao hoặc thiếu bằng chứng bắt buộc.

Cần giữ thời điểm sự việc và thời điểm tiếp nhận riêng. Trường hợp đồng hồ thiết bị không đáng tin cần được gắn dấu cần xác minh, thay vì tạo độ chính xác giả. Quy tắc xử lý dữ kiện muộn phải xét quan hệ sự việc và căn cứ hiệu lực, không chỉ sắp xếp timestamp rồi lấy dòng cuối.

### 5.3. Báo cáo tại mốc chốt phải giải thích được điều đã biết

Nên ghi hai giới hạn khi lập báo cáo:

| Giới hạn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Thời điểm nghiệp vụ cần mô tả | Muốn xem tình hình tới lúc nào? | Tình hình kiện tới 16:30 ngày D0 |
| Mốc dữ liệu đã được tiếp nhận/xác minh | Báo cáo được phép dùng những gì đã biết tới khi nào? | Chỉ dùng dữ liệu đã xác minh trước 16:30 D0, hoặc tính lại bằng dữ liệu đến sau |

Báo cáo phát hành lúc 16:30 không được âm thầm sửa thành “lúc đó đã biết B giao xong” nếu POD tới 17:10. Có thể phát hành kết quả tính lại, nêu rõ dữ kiện bổ sung và giữ bản cũ để giải thích. Đây là yêu cầu truy vết báo cáo, không phải lý do giữ trạng thái hiện tại sai sau khi đã có bằng chứng hợp lệ.

## 6. Ví dụ hoàn chỉnh: bốn kiện rẽ nhánh và một phần hủy trước nhận

### 6.1. Đầu vào và chính sách đã chấp thuận

Đơn `DH-640` có vận đơn `VD-640`. Phiên bản phạm vi `PV1` gồm bốn kiện:

| Kiện | Phần hàng quy ước | COD phân bổ | Phương án ban đầu |
| --- | --- | ---: | --- |
| K-A | Nhóm hàng A | 300.000 đồng | Giao đến người nhận |
| K-B | Nhóm hàng B | 250.000 đồng | Giao đến người nhận qua đối tác chặng cuối |
| K-C | Nhóm hàng C | 200.000 đồng | Giao đến người nhận |
| K-D | Nhóm hàng D | 150.000 đồng | Chờ chủ hàng bàn giao |
| Tổng PV1 | Bốn kiện độc lập để giao | 900.000 đồng | Được phép giao theo từng kiện |

Phí vận chuyển được thanh toán riêng, không nằm trong COD. Chỉ thu COD của kiện được người nhận chấp nhận; không mở kiện để giao một phần hàng bên trong. POD gắn với đúng kiện và lần giao. Luồng hoàn chỉ kết thúc khi nơi nhận hoàn xác nhận đúng kiện. Hủy trước tiếp nhận cần có đề nghị của chủ hàng và phê duyệt theo dịch vụ; không áp dụng hủy này cho kiện đã nhận vào mạng.

Các mốc D0 và D1 là hai ngày giả định kế tiếp, cùng múi giờ UTC+07. Không có quy tắc pháp lý hoặc lịch nghỉ nào được suy từ ký hiệu ngày.

### 6.2. Nhật ký bằng chứng và các nhánh phát sinh

| Sự việc | Phát sinh | Hệ thống có căn cứ | Nội dung và kết quả được chấp nhận |
| --- | --- | --- | --- |
| Nhận hàng EV-01 | D0 08:00 | D0 08:02 | Hãng nhận A, B, C theo bảng kê BK-01; D chưa bàn giao |
| Bàn giao B cho đối tác EV-02 | D0 12:00 | D0 12:03 | Đối tác xác nhận nhận B, ánh xạ mã đối tác về đúng K-B |
| Mở lượt giao A và C | D0 13:30 | D0 13:31 | LG-A1 cho A, LG-C1 cho C; không tạo lượt giao cho D |
| Giao A EV-03 | D0 15:00 | D0 15:01 | POD-A1 xác nhận A được nhận; khoản THU-A1 là 300.000 |
| C bị từ chối EV-04 | D0 15:10 | D0 15:12 | LG-C1 kết thúc chưa giao, chưa thu tiền; xin quyết định tiếp |
| Chấp thuận và bàn giao hoàn C | D0 16:00 | D0 16:05 | Có chỉ dẫn hoàn và xác nhận bắt đầu chặng hoàn, chưa nhận hoàn |
| Mở lượt giao B EV-05 | D0 14:00 | D0 14:01 | LG-B1 đang thực hiện tại đối tác |
| Giao B EV-06 | D0 15:40 | D0 17:10 | Thiết bị mất mạng; POD-B1 và thực thu THU-B1 là 250.000 được xác minh khi đồng bộ |
| Gửi lại EV-06 | Cùng sự việc D0 15:40 | D0 17:12 | Cùng mã/scope/nội dung, không tăng số kiện giao hoặc tiền thu |
| Bản xuất giao B tới lại | Cùng sự việc D0 14:00 | D0 17:15 | Bổ sung dấu vết, không hạ kết quả giao B |
| Nhận hoàn C EV-07 | D1 09:00 | D1 09:03 | Chủ hàng nhận C theo BK-HOAN-01; kết quả C là đã nhận hoàn |
| Hủy D trước tiếp nhận | D1 09:20 | D1 09:25 | Xác minh D vẫn ở chủ hàng; đề nghị/phê duyệt HUY-D1 lập PV2 bỏ D khỏi phạm vi tương lai |
| Nhận nộp tiền | D1 10:00 | D1 10:02 | A nộp đủ 300.000; đối tác B nộp 240.000, thiếu 10.000 so với khoản thu đã xác nhận |

Lệnh hoàn C, bàn giao vào chặng hoàn và nhận hoàn C là ba mốc khác nhau. Trong khoảng từ D0 16:05 đến D1 09:03, không được ghi C “đã hoàn về chủ hàng”. Việc đã nhận ba kiện cũng không tạo bằng chứng rằng D từng vào mạng.

### 6.3. Sản phẩm đầu ra theo mốc chốt

Báo cáo dưới đây dùng các sự việc phát sinh không muộn hơn mốc nêu và dữ liệu đã được xác minh tới chính mốc đó:

| Mốc chốt | Phạm vi sử dụng | Phân bố có căn cứ | Trạng thái tổng và phần còn mở |
| --- | --- | --- | --- |
| D0 16:30 | PV1, N=4 | Đã giao 1; đang giao 1; đang hoàn 1; chờ tiếp nhận 1 | Giao một phần: A đã giao; B đang giao theo dữ liệu đã biết; C đang hoàn; D chờ nhận |
| D0 17:20 | PV1, N=4 | Đã giao 2; đang hoàn 1; chờ tiếp nhận 1 | Giao một phần, còn xử lý: B đã có POD được xác minh; C và D còn mở |
| D1 09:10 | PV1, N=4 | Đã giao 2; đã nhận hoàn 1; chờ tiếp nhận 1 | Chưa kết thúc toàn phạm vi vì D chưa có quyết định kết thúc |
| D1 09:30 | PV2, N=3 | Đã giao 2; đã nhận hoàn 1 | Kết thúc giao nhận, kết quả hỗn hợp; D hủy trước nhận được liệt kê ở lịch sử PV1→PV2 |
| D1 10:10 | PV2, N=3 | Kết quả hàng không đổi | Đối soát COD còn mở vì thiếu nộp 10.000, không đổi B từ đã giao thành chưa giao |

Nếu cần đánh giá lại tình hình thực tế tới D0 16:30 sau khi đã xác minh EV-06, báo cáo tính lại có thể ghi B đã giao tại D0 15:40. Phải ghi mốc dữ liệu bổ sung là từ 17:10 trở đi và đánh dấu đây là bản tính lại. Không thay thế không dấu vết cho báo cáo đã phát hành lúc 16:30.

Hồ sơ tóm tắt tại D1 10:10:

| Nhóm thông tin | Giá trị đầu ra |
| --- | --- |
| Căn cứ phạm vi | PV2, hiệu lực theo HUY-D1, giữ liên kết PV1 |
| Kết quả hàng | Hai kiện giao A/B; một kiện nhận hoàn C; không còn kiện thuộc PV2 đang trên mạng |
| Kết quả dịch vụ tổng | Kết thúc giao nhận với kết quả hỗn hợp, không phải “giao đủ ba kiện” |
| Phần hủy trước tiếp nhận | D: chưa vào mạng, không được tính thành nhận hoàn hoặc giao thành công |
| COD kế hoạch theo PV1 | 900.000 đồng, giữ cho lịch sử cấu hình |
| COD kế hoạch theo PV2 | 750.000 đồng, gồm A/B/C; kế hoạch không phải tiền thực thu |
| COD thực thu | A 300.000 + B 250.000 = 550.000 đồng |
| COD thực nộp đã xác nhận | A 300.000 + B 240.000 = 540.000 đồng |
| Sai lệch cần xử lý | Thiếu nộp B 10.000 đồng, giao hồ sơ đối soát đúng bên nộp |
| Phần kế hoạch không phát sinh thu | C 200.000 vì không giao; D 150.000 bị hủy trước nhận; không cộng 350.000 vào tiền thiếu nộp |

Các khoản chuyển trả cho chủ hàng chưa có dữ kiện trong ví dụ, vì vậy không được ghi “đã chuyển chủ hàng 540.000” chỉ từ bằng chứng nộp tiền vào quỹ. Chênh lệch cũng chưa đủ để kết luận nguyên nhân, vi phạm hoặc trách nhiệm bồi thường.

### 6.4. Vì sao cần các quyết định thiết kế này?

1. **Giữ cả mẫu số và phiên bản phạm vi:** D không biến mất khỏi báo cáo trước khi hủy được phê duyệt; tỷ lệ thay đổi sau hủy vẫn giải thích được.
2. **Tổng hợp từ từng kiện:** A giao không kéo C khỏi luồng hoàn. Việc B đi qua đối tác không tạo thêm một kiện chỉ vì có mã nhãn khác.
3. **Tách sự việc với việc đã biết:** POD B tới muộn được dùng cho trạng thái hiện tại sau xác minh, trong khi báo cáo cũ vẫn phản ánh dữ liệu thực sự có lúc phát hành.
4. **Tách kết thúc giao nhận với giao đủ và tiền:** PV2 không còn việc hàng đang mở, nhưng một kiện đã hoàn; tiền B thiếu nộp vẫn có người xử lý riêng.

Một nhánh biên quan trọng: nếu sau khi phê duyệt hủy D lại tới một bản tin nói D đã được nhận từ D0, không tự bỏ qua bản tin vì D đã bị loại khỏi PV2. Phải mở xung đột phạm vi/nhận giữ, xác minh sự việc và sửa quyết định bằng dấu vết có thẩm quyền nếu cần. Cho tới khi rõ, chặn kết luận “không còn hàng cần xử lý” đối với toàn hồ sơ liên quan; giữ nguyên những kết quả A/B/C đã có căn cứ.

## 7. Bộ quy tắc nghiệm thu cho trạng thái tổng

| Mã | Tình huống kiểm tra | Kết quả cần đạt |
| --- | --- | --- |
| TH-01 | Có một trong bốn kiện được giao | Chỉ một kiện thuộc nhóm đã giao; vận đơn không thành giao đủ |
| TH-02 | POD ghi mã vận đơn nhưng không xác định phần kiện được nhận | Không suy toàn bộ kiện được giao; mở yêu cầu xác minh phạm vi POD |
| TH-03 | Đối tác có một mã vận đơn riêng tham chiếu cùng K-B | Không tăng N; kết quả gắn về K-B theo liên kết được xác nhận |
| TH-04 | Bản giao thành công bị gửi lại ba lần | Một kết quả kiện, một khoản thu tương ứng; giữ dấu vết bản gửi lại |
| TH-05 | Xuất giao tới sau POD cùng lần giao | Không kéo lùi B về đang giao chỉ do thứ tự đến |
| TH-06 | C có phê duyệt hoàn nhưng chưa có bàn giao vào chặng hoàn | Thể hiện đúng bước chờ thực hiện hoàn theo mô hình, không ghi đã nhận hoàn |
| TH-07 | C đã nhận hoàn, A/B đã giao, D còn chờ tiếp nhận | Toàn PV1 còn mở; kết quả hỗn hợp không được che D |
| TH-08 | Hủy D trước nhận được phê duyệt, không có xung đột | Áp PV2 có dấu vết; D không biến thành giao hoặc nhận hoàn |
| TH-09 | Một kiện giao đủ hàng nhưng có chênh lệch COD | Giữ kết quả hàng, mở riêng hồ sơ tiền; không sửa số khách đã trả để cân quỹ |
| TH-10 | Bằng chứng B bị tranh chấp sau khi đã chốt | Gắn đúng phạm vi đang xem xét, lưu bản trước/sau; không xóa hàng loạt kết quả đúng của các kiện khác |
| TH-11 | Các nhóm trạng thái cộng thành 5 trong khi N=4 | Báo lỗi phân loại/đếm kép; không phát hành trạng thái tổng như thể dữ liệu nhất quán |
| TH-12 | Toàn bộ phạm vi hủy trước nhận khiến N=0 | Kết quả hủy, tỷ lệ giao không áp dụng; không công bố giao thành công 100% |

Ngoài kết quả, mỗi tình huống phải nêu dữ kiện đầu vào, người được xử lý ngoại lệ và bằng chứng được xem là đủ. Với báo cáo khách hàng, có thể giới hạn dữ liệu cá nhân và thông tin nội bộ; việc giảm chi tiết không được làm sai phạm vi giao một phần.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Chọn trạng thái có thứ tự số lớn nhất trong mọi kiện | Một kiện đã giao làm cả vận đơn hoàn tất, hoặc một kiện hoàn che các kiện đang giao | Dùng phân bố nhóm loại trừ nhau, điều kiện chốt toàn phạm vi và cờ ngoại lệ riêng |
| Lấy mẫu số từ các mã đã quét | Phần hàng chưa được tiếp nhận biến mất, tỷ lệ giao bị tăng giả | Chốt tập phạm vi theo phiên bản đã chấp thuận; đếm đã nhận như một chỉ tiêu riêng |
| Đếm số lần giao thành số kiện | Giao lại ba lượt cho một kiện bị tính thành ba kết quả hàng | Đếm mã kiện duy nhất; giữ lượt giao và chi tiết kết quả ở cấp riêng |
| Đổi mọi kết quả “delivered” của đối tác thành giao người nhận | Giao đến kho hoặc điểm nhận bị hiểu là khách đã nhận | Ánh xạ theo công đoạn, bên nhận, phạm vi và loại bằng chứng, không chỉ theo nhãn |
| Lấy bản tin nhận cuối cùng làm hiện trạng đúng | Dữ liệu tải muộn làm lùi trạng thái hoặc xóa kết quả đã xác minh | Xét thời điểm sự việc và căn cứ hiệu lực, lưu dấu vết hiệu chỉnh |
| Đánh dấu hoàn tất khi không còn kiện đang giao | Còn kiện ở kho, chờ quyết định hoặc chờ tiếp nhận nhưng bị bỏ sót | Kiểm mọi nhóm còn mở và mọi phần hàng trong tập phạm vi, không kiểm một nhóm duy nhất |
| Giao đủ đồng nghĩa đã đối soát đủ tiền | Thiếu nộp COD bị bỏ quên hoặc bị xử lý bằng cách sửa trạng thái hàng | Tách kết quả hàng, thu, nộp và chuyển trả; nối bằng tham chiếu giao dịch và chứng từ |
| Loại kiện ngoại lệ khỏi phạm vi để đóng hồ sơ | Mất dấu nhận giữ, thiếu hàng và nghĩa vụ chưa xử lý | Thay đổi phạm vi chỉ bằng quyết định có thẩm quyền; giữ lịch sử và kiểm xung đột vật lý |

## Bài thực hành

Các bài dưới đây độc lập với ví dụ `VD-640`, không cộng dồn mã hoặc số tiền giữa các bài.

1. **Lập phân bố và nhãn tổng.** Vận đơn `VD-P1` gồm năm kiện có phạm vi hiệu lực không đổi: P1/P2 đã giao với POD hợp lệ; P3 đang có lần giao hoạt động; P4 đã nhận hoàn; P5 được hãng nhận nhưng đang chờ chỉ dẫn sau một lượt giao thất bại. Lập bảng đếm các nhóm chính, kiểm tổng và viết một câu trạng thái cho khách cùng một câu phân công nội bộ. Chưa có dữ liệu tiền, không tự suy kết quả COD.
2. **Đồng bộ muộn.** `VD-P2` gồm hai kiện Q1/Q2, đều đã nhận vào mạng. Tại 16:00, Q1 có POD đã xác minh; Q2 có bản xuất giao phát sinh 14:00. Lúc 17:00 mới nhận và xác minh POD Q2 phát sinh 15:30; lúc 17:05 nhận lại bản xuất giao 14:00; lúc 17:10 nhận lại cùng POD Q2, cùng định danh và nội dung. Lập kết quả phát hành tại 16:00, kết quả hiện tại tại 17:15 và ghi chú cần có nếu tính lại tình hình tới 16:00 bằng dữ liệu đến 17:15.
3. **Phạm vi và tiền.** `VD-P3` có R1/R2/R3, COD lần lượt 100.000/200.000/300.000 đồng. R1/R2 đã giao và xác nhận thực thu đúng phân bổ; R3 chưa từng được hãng nhận. Chủ hàng đã đề nghị hủy R3 nhưng chưa có phê duyệt. Người thu đã nộp 290.000 đồng, quỹ xác nhận. Xác định trạng thái giao nhận, COD thực thu/thực nộp/chênh lệch và hồ sơ cần chốt để thay đổi mẫu số. Sau đó trình bày riêng kết quả nếu hủy R3 được chấp thuận hợp lệ, không sửa lịch sử trước phê duyệt.

4. **Thiết kế báo cáo khi POD bị tranh chấp.** Vận đơn VD-P4 có bốn kiện S1/S2/S3/S4, đã được nhận vào mạng, không đổi phạm vi. S1/S2 có POD hợp lệ và khoản thực thu lần lượt 100.000/200.000 đồng; S4 đã có xác nhận nhận hoàn, chưa thu COD. S3 có lần giao LG-S3-1 kết thúc không thành công lúc 15:00. Lúc 16:00, đối tác gửi bản tin “đã giao S3”, nhưng POD đính kèm ghi mã kiện của vận đơn khác; chưa có xác minh rằng người nhận đã nhận S3. Chính sách bài này quy định xung đột bằng chứng làm chặn kết luận của kiện sẽ xếp kiện vào nhóm chính “chờ xác minh”, giữ kết quả chấp nhận gần nhất trong lịch sử. Tới mốc chốt 17:00 chưa có kết luận và chưa có khoản thu của S3 được xác nhận; quỹ chỉ nhận nộp 290.000 đồng từ các khoản thu S1/S2. Lập bảng bốn dòng gồm nhóm chính, bằng chứng và việc tiếp theo; bảng đếm kiểm tổng; nhãn cho khách và nội bộ; kết quả tiền; ba tiêu chí Given–When–Then để kiểm việc chặn chốt và bảo toàn kết quả đúng. Không tự quy S3 là mất hoặc sửa các khoản thu để cân quỹ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>


1. Đã giao 2, đang giao 1, đã nhận hoàn 1, chờ xử lý sau giao 1; tổng 5. Có thể báo khách “2/5 kiện đã giao; một kiện đang giao, một kiện đã hoàn và một kiện chờ xử lý tiếp”. Nội bộ cần giao đúng người theo dõi P3 và quyết định P5; vận đơn chưa kết thúc toàn phạm vi. Không biến kết quả nhận hoàn của P4 thành giao thành công hoặc tự gọi P5 mất hàng.
2. Báo cáo 16:00 phản ánh một kiện đã giao, một đang giao theo dữ liệu đã biết. Hiện tại 17:15 có hai kiện đã giao; bản xuất giao tới lại không kéo lùi Q2, POD gửi lại không tạo kết quả thứ ba. Bản tính lại cần ghi sự việc Q2 15:30, POD tiếp nhận/xác minh 17:00 và mốc dữ liệu được dùng; không giả rằng 16:00 đã có thông tin đó.
3. Trước phê duyệt: đã giao 2/3, một kiện chờ tiếp nhận; chưa đóng toàn phạm vi. Thực thu 300.000, thực nộp 290.000, thiếu nộp 10.000; 300.000 kế hoạch của R3 chưa thu không phải thiếu nộp. Muốn áp phạm vi hai kiện cần hồ sơ hủy được duyệt, xác minh R3 chưa nhận và xử lý xung đột nếu có. Sau phê duyệt hợp lệ, phạm vi mới có hai kiện đều đã giao; tiền vẫn thiếu nộp 10.000 và chưa có căn cứ kết luận đã chuyển trả chủ hàng.

4. Tại 17:00, chỉ hai kết quả giao và một kết quả nhận hoàn đủ căn cứ; S3 chưa đủ bằng chứng giao. Có thể lập hồ sơ như sau:

   | Kiện | Nhóm chính | Căn cứ sử dụng và bước tiếp theo |
   | --- | --- | --- |
   | S1 | Đã giao | POD và thực thu 100.000 hợp lệ; giữ kết quả hàng, đối soát tiền theo khoản thu |
   | S2 | Đã giao | POD và thực thu 200.000 hợp lệ; giữ kết quả hàng, đối soát tiền theo khoản thu |
   | S3 | Chờ xác minh | POD sai phạm vi; bộ phận điều hành/đầu mối đối tác xác minh đúng kiện, đúng lần giao và nơi đang giữ. Giữ lịch sử thất bại 15:00, không lấy bản tin 16:00 làm giao thành công |
   | S4 | Đã nhận hoàn | Xác nhận nơi nhận hoàn hợp lệ; giữ kết quả hoàn, không đổi thành giao thành công |

   Phân bố là đã giao **2**, đã nhận hoàn **1**, chờ xác minh **1**, tổng **4=N**. Không đồng thời cộng S3 vào “chờ xử lý sau lần giao” trong cùng bảng phân bố; trạng thái được chấp nhận trước đó là dữ kiện lịch sử để điều tra, không phải một kiện thứ năm. Nhãn khách có thể là “2/4 kiện đã giao; một kiện đã hoàn và một kiện đang xác minh kết quả”. Nhãn nội bộ phải gắn S3 với người xử lý và chặn chốt toàn vận đơn, đồng thời mở đối soát thiếu nộp riêng. Thực thu đã xác nhận là **300.000**, thực nộp **290.000**, thiếu nộp **10.000 đồng**; không tính COD dự kiến hoặc chưa xác nhận của S3 vào thiếu nộp.

   Ba tiêu chí nghiệm thu phù hợp:
   - **Given** S3 có bản báo giao nhưng POD không thuộc S3, **When** tổng hợp tại 17:00 chưa có kết luận, **Then** S3 ở nhóm chờ xác minh đúng một lần, không được chốt giao đủ hay kết thúc toàn phạm vi.
   - **Given** S1/S2 và S4 có bằng chứng hợp lệ độc lập, **When** mở tranh chấp S3, **Then** giữ nguyên kết quả hai giao/một nhận hoàn và các tham chiếu chứng từ, vì tranh chấp không áp cho những kiện đó.
   - **Given** thực thu S1/S2 là 300.000 và quỹ nhận 290.000, **When** lập hồ sơ tiền, **Then** mở sai lệch 10.000 cho đầu mối nộp/đối soát; không sửa POD, số thu hoặc xóa S3 khỏi phạm vi để đóng hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tập mã đã quét thấy không phải lúc nào cũng là mẫu số đúng để tính tỷ lệ giao?
2. Một vận đơn có hai kiện đã giao và một kiện đã nhận hoàn có thể đồng thời “kết thúc giao nhận” và “chưa giao đủ” không? Căn cứ nào quyết định?
3. Khi một kiện có cờ rủi ro trễ và cờ thiếu tiền, có được cộng thêm hai đơn vị vào bảng phân bố trạng thái không?
4. Nếu đối tác trả trạng thái “delivered”, cần làm rõ những gì trước khi xếp kiện vào nhóm đã giao người nhận?
5. Tất cả kiện đã giao nhưng một bảng kê nộp tiền còn lệch thì nhãn hàng và trạng thái đối soát phải thể hiện thế nào?
6. Vì sao toàn bộ phạm vi hủy hợp lệ trước tiếp nhận không được công bố tỷ lệ giao thành công 100%?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Tập đã quét chỉ phản ánh phần được quan sát, có thể bỏ sót kiện còn thuộc phạm vi đã chấp thuận hoặc chứa mã nhãn thay thế trùng một kiện. Mẫu số phải theo tập phần hàng và phiên bản có hiệu lực; số đã nhận/quét là chỉ tiêu riêng cần đối chiếu.
2. Có, nếu cả ba kết quả đã được chấp nhận, không còn việc giao nhận hoặc tranh chấp mở trong phạm vi đó. Kiện nhận hoàn là một kết quả kết thúc khác với giao thành công, nên nhãn đúng là kết thúc hỗn hợp, không phải giao đủ ba kiện; nghĩa vụ tiền/thương mại vẫn xét riêng.
3. Không. Cờ rủi ro và tiền là các chiều thông tin của cùng kiện, không phải kiện mới. Mỗi mã kiện chỉ nằm trong một nhóm chính tại một mốc; các cờ đi kèm để ưu tiên xử lý, vì vậy tổng vẫn bằng N.
4. Cần xác định bên nhận là người nhận cuối, kho hay điểm giữ; đúng mã kiện và ánh xạ; lần giao/công đoạn; phạm vi hàng được nhận và bằng chứng được chấp nhận. Chỉ tên trạng thái không chứng minh toàn bộ điều kiện giao cuối đã đạt.
5. Giữ “đã giao đủ theo phạm vi” nếu bằng chứng hàng hợp lệ, đồng thời thể hiện “đối soát tiền còn mở” với khoản, số chênh và người xử lý. Bàn giao hàng không thay bằng chứng nộp hoặc chuyển trả tiền.
6. Không có kiện nào thuộc phạm vi phải giao sau hủy, nên mẫu số bằng 0 và tỷ lệ giao không áp dụng. Cần ghi kết quả hủy trước nhận cùng căn cứ, giữ lịch sử phạm vi cũ; không biến việc không thực hiện giao thành thành tích giao hàng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ vận đơn, tập kiện và phiên bản phạm vi có hiệu lực ở mốc báo cáo.
- [ ] Đối chiếu mã nội bộ/nhãn đối tác để một kiện không bị đếm thành nhiều kiện.
- [ ] Mỗi kiện có đúng một nhóm kết quả chính; tổng các nhóm bằng mẫu số đã chốt.
- [ ] Bằng chứng giao/nhận hoàn gắn đúng kiện, phần hàng và lượt thực hiện.
- [ ] Nhãn tổng phân biệt giao đủ, còn mở và kết thúc hỗn hợp theo điều kiện cụ thể.
- [ ] Kiện chờ nhận, chờ quyết định hoặc chờ xác minh không bị bỏ qua để chốt hồ sơ.
- [ ] Bản tin gửi lại không tăng số kiện, số kết quả giao hoặc khoản thu.
- [ ] Báo cáo ghi thời điểm nghiệp vụ và mốc dữ liệu đã xác minh; bản tính lại giữ dấu vết bản cũ.
- [ ] Hủy/tách/gộp phạm vi có căn cứ và không xóa lịch sử nhận giữ hoặc xung đột chưa xử lý.
- [ ] COD kế hoạch, thực thu, thực nộp và chuyển trả được tách; mỗi sai lệch có đầu mối xử lý riêng.


## 8. Ghi nhớ khi mô tả trạng thái tổng

Một trạng thái vận đơn đáng tin cần đi cùng **tập phần hàng, kết quả từng kiện, bằng chứng, mốc dữ liệu và phiên bản quy tắc**. Nhãn tổng là cách đọc nhanh của những căn cứ đó, không phải nguồn sự thật thay cho chúng.

Khi các kiện đi theo nhiều nhánh, hãy giữ ba điều rõ ràng: phần nào đã có kết quả chắc chắn, phần nào còn mở và phần nào đang chờ xác minh. Sau đó nối mỗi việc còn mở với chủ thể và bước tiếp theo. Đối soát COD tiếp tục theo các khoản thu/nộp có chứng từ, kể cả khi giao nhận đã kết thúc.

## Tài liệu tham khảo

- [GS1: EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tham khảo mô hình trao đổi sự kiện quan sát trong chuỗi cung ứng, đặc biệt các chiều đối tượng, thời điểm, địa điểm và bối cảnh. Bảng trạng thái và quy tắc tổng hợp trong bài là thiết kế minh họa, không phải bảng trạng thái do GS1 quy định.
- [GS1: Core Business Vocabulary, Business Step](https://ref.gs1.org/cbv/BizStep): tra cứu hệ từ vựng nghiệp vụ đi kèm EPCIS khi đối chiếu ý nghĩa bước xử lý giữa các tổ chức. Không dùng tên một bước để thay bằng chứng chuyển nhận giữ hoặc kết luận trách nhiệm pháp lý.
- [UNECE: White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/info/Trade/CEFACT/pub/364129): tham khảo cách nhìn truy vết xuyên nhiều tổ chức và chặng vận chuyển. Tài liệu không ban hành chính sách COD, bộ nhãn tổng hoặc phương án hủy của tình huống học tập này.
