# Xác định hàng được nhận theo dịch vụ, tuyến và khả năng xử lý

> Một mặt hàng có trong danh mục nhận gửi chưa chứng minh mạng vận chuyển có thể xử lý kiện cụ thể trên tuyến cụ thể vào thời điểm khách yêu cầu. Quyết định nhận phải gắn với phần hàng, cấu hình dịch vụ, năng lực xuyên các chặng và bằng chứng kiểm nhận; không dùng việc đã tạo vận đơn để thay cho xác nhận đã nhận giữ hàng.

Bài học tập trung vào phân tích nghiệp vụ tại cổng nhận gửi: người tiếp nhận cần biết được nhận gì, trong điều kiện nào, ai có quyền chốt và phải làm gì khi chưa đủ căn cứ. Các mã dịch vụ, giới hạn, thời điểm và số tiền trong ví dụ là **chính sách giả định phục vụ học tập**, không phải điều kiện của một hãng, quy định pháp luật hay hướng dẫn xử lý hàng đặc thù.

## Mục tiêu học tập

- Phân biệt đủ dữ liệu, phương án khả thi, chấp thuận dịch vụ và xác nhận nhận giữ từng kiện.
- Lập ma trận điều kiện hàng–dịch vụ–tuyến–thời điểm, nêu được căn cứ đã đạt và phần còn chờ.
- Kiểm chứng hiệu lực xác nhận nguồn lực trước khi nhận, không dùng khả năng tại kho nguồn thay cho khả năng xuyên tuyến.
- Thiết kế kết quả nhận tách bảo toàn nhu cầu gốc, phạm vi kiện và phân bổ COD được chấp thuận.
- Xử lý điều kiện thay đổi, bản quét trùng hoặc đến muộn mà không xóa trách nhiệm đã nhận hay tạo khoản thu giả.

## 1. Câu hỏi “có nhận hàng này không?” chứa nhiều quyết định khác nhau

Một cửa hàng hỏi: “Hôm nay có nhận bộ cốc này đi điểm Q không?”. Nếu nhân viên chỉ tìm từ “đồ gia dụng” trong danh mục rồi trả lời “có”, câu trả lời còn thiếu ít nhất bốn lớp: có nhận đồ dễ vỡ bằng sản phẩm khách chọn không, kiện đã đóng đạt điều kiện chưa, các điểm đi qua có xử lý được không và lịch nhận có còn phù hợp với khả năng phục vụ thực tế không.

Cần phân biệt các kết luận sau:

| Kết luận | Phạm vi đã biết | Điều chưa được suy ra |
|---|---|---|
| Đã nhận dữ liệu yêu cầu | Hệ thống lưu được mô tả và người gửi | Hàng phù hợp hoặc đã có dịch vụ được chấp thuận |
| Đủ điều kiện xem xét | Đầu vào đủ để áp quy tắc nhận gửi | Được tự động bỏ qua điều kiện bổ sung |
| Phương án dịch vụ khả thi | Có một cấu hình đáp ứng các điều kiện đã kiểm | Khách đã chấp thuận phương án, hãng đã giữ kiện |
| Đã chấp thuận dịch vụ | Phạm vi và điều kiện đã được hai bên xác nhận theo quy trình | Hàng thực tế khớp khai báo, mọi kiện đã được nhận |
| Đã nhận giữ kiện | Có bàn giao thực tế và xác nhận đúng phạm vi | Hàng đã xuất chuyến, đã giao hoặc COD đã thu |
| Đã hoàn tất kiểm bổ sung | Điều kiện cụ thể đã được người có quyền xác nhận | Mọi điều kiện khác đều đạt hoặc mọi chặng đều phục vụ được |

Trong một số doanh nghiệp, chấp thuận dịch vụ và nhận giữ diễn ra cùng lúc tại quầy. Trong doanh nghiệp khác, khách đặt trước, nhân viên đến kiểm và nhận sau. Mô hình nghiệp vụ phải thể hiện được cách vận hành đã thống nhất, thay vì ép mọi mô hình vào một nút “Chấp nhận”.

Điều kiện của nhà vận chuyển thực tế cũng phụ thuộc hàng, điểm đi/đến và yêu cầu xét duyệt, không chỉ tên sản phẩm. Có thể tham khảo cách DHL trình bày các lớp này trong [What Can I Ship](https://www.dhl.com/us-en/home/express/help-and-support/frequently-asked-questions/getting-started/what-can-i-ship.html). Nguồn đó là hướng dẫn DHL Express tại một thị trường, không phải danh mục nhận gửi dùng chung cho mọi doanh nghiệp.

## 2. Xác định đúng phần hàng trước khi xét điều kiện

Bốn đối tượng thường xuất hiện cùng nhau nhưng không cùng ý nghĩa:

- **Đơn hàng:** nhu cầu thương mại hoặc yêu cầu logistics của khách; có thể gồm nhiều dòng hàng, nhiều kho xuất và nhiều phần thực hiện.
- **Kiện hàng:** đơn vị vật lý được nhận, lưu giữ, bàn giao hoặc giao; cần xác định mã và mức thông tin nội dung có thể kiểm chứng.
- **Vận đơn:** hồ sơ phạm vi dịch vụ vận chuyển theo mô hình của doanh nghiệp; một vận đơn có thể chứa nhiều kiện và không phải bằng chứng rằng chúng đều đã được nhận.
- **Lần giao:** lượt thực hiện giao ở chặng cuối, có phạm vi kiện và kết quả riêng; chỉ phát sinh khi công việc giao được thực hiện theo quy tắc, không phải khi khách gửi lại đơn.

Danh mục nhận gửi có thể phân loại theo dòng hàng, trong khi kiểm cân/đo thực hiện ở cấp kiện. Do đó, một quyết định cần nối được hai lớp. “Đơn có hai loại hàng” không cho biết chúng nằm chung một kiện hay hai kiện; sự khác nhau này ảnh hưởng đến khả năng nhận từng phần và phạm vi cần kiểm lại.

| Tình huống | Phạm vi cần xác định trước khi quyết định |
|---|---|
| Một đơn gồm sách và cốc, đóng hai kiện riêng | Dòng sách thuộc kiện nào, cốc thuộc kiện nào; có cho nhận tách không |
| Một kiện chứa nhiều loại hàng | Mọi nhóm hàng trong kiện có tương thích với dịch vụ và điều kiện xử lý không |
| Một bao chứa nhiều kiện đã định danh | Điều kiện của từng kiện và khả năng xử lý bao; không chỉ kiểm nhãn bao |
| Một kiện đã chia thành hai kiện mới | Danh tính đầu ra, lượng hàng được chuyển, điều kiện và phân bổ COD sau thay đổi |
| Khách đã tạo ba nhãn nhưng chỉ đưa hai kiện | Hai kiện thực nhận, kiện còn lại chưa nhận; không lấy số nhãn làm số thực nhận |

Mức kiểm phải được ghi rõ. Kiểm bề ngoài và cân đo kiện niêm phong không chứng minh số sản phẩm bên trong đã được kiểm đếm. Nếu cần kiểm nội dung theo chính sách, phải có công đoạn, thẩm quyền và bằng chứng tương ứng; không tự mở kiện chỉ vì biểu mẫu có một ô “số món”.

Đối với một kiện có hàng chưa xác định đủ, kết luận đúng thường là **chờ xác minh điều kiện**, không phải “đạt” cũng không nhất thiết là “bị cấm”. Cần nêu chính xác dữ kiện còn thiếu và người xử lý. Không cho phép người dùng đổi mô tả sang tên chung chung để vượt kiểm tra.

## 3. Chuyển danh mục nhận gửi thành ma trận có thể quyết định

Một quy tắc dùng được phải trả lời được: áp cho đối tượng nào, điều kiện nào, ở tuyến nào, có hiệu lực lúc nào và dẫn đến kết quả gì. Chỉ có cột “loại hàng được nhận” sẽ không đủ khi cùng một mặt hàng được nhận ở tuyến này nhưng không có năng lực thực hiện tại tuyến khác.

### 3.1. Các chiều cần xét

| Chiều điều kiện | Dữ liệu nghiệp vụ cần có | Câu hỏi kiểm tra |
|---|---|---|
| Hàng và đặc tính xử lý | Mô tả cụ thể, nhóm hàng, yêu cầu bảo quản/xếp dỡ cần xác minh | Dịch vụ có cho phép và có điều kiện bổ sung nào? |
| Cấu trúc kiện | Mã kiện, khối lượng, kích thước, bao bì, đơn vị tính | Kiện thực tế nằm trong ngưỡng đã công bố cho cấu hình này không? |
| Sản phẩm dịch vụ | Mã sản phẩm, công đoạn bao gồm, lựa chọn bổ sung | Phạm vi đã chọn có đúng nhu cầu và được phép kết hợp không? |
| Tuyến và các bên thực hiện | Điểm lấy/giao, điểm trung gian dự kiến, đối tác của từng chặng | Có mắt xích nào không nhận hoặc không xử lý được phần hàng này? |
| Thời gian và năng lực | Lịch hoạt động, giờ nhận, giới hạn tạm thời, xác nhận nguồn lực | Phương án còn thực hiện được tại thời điểm dự kiến nhận không? |
| Khách và thỏa thuận | Hồ sơ khách, thỏa thuận áp dụng, người có quyền chấp thuận | Quy tắc riêng có thật sự áp dụng cho khách và tuyến đang xét không? |
| Chứng từ và phê duyệt | Hồ sơ yêu cầu, bản còn hiệu lực, phạm vi và người xác nhận | Điều kiện bắt buộc đã được kiểm hay mới được gửi lên? |
| COD và giao từng phần | Số phải thu, phân bổ, khả năng thu/nộp của điểm giao | Dịch vụ có thể thực hiện yêu cầu tiền của đúng phần hàng không? |

Không phải chiều nào cũng bắt buộc nhập ngay từ bước nháp. Tuy nhiên, khi một chiều ảnh hưởng đến quyết định nhận, dữ liệu cho chiều đó phải đủ trước cổng chấp thuận tương ứng. Ví dụ, có thể chưa biết số đo thực tế lúc khách tạo yêu cầu, nhưng không được chốt nhận một kiện sát ngưỡng chỉ bằng một ô “ước chừng”.

### 3.2. Bốn nhóm kết quả cần tách

1. **Phù hợp và đủ điều kiện chấp thuận:** toàn bộ điều kiện bắt buộc đã có căn cứ; ghi phương án, phạm vi và hiệu lực.
2. **Chờ điều kiện:** có khả năng phục vụ nhưng còn thiếu xác minh, phê duyệt, lịch hoặc xác nhận năng lực; chưa coi là chấp thuận vô điều kiện.
3. **Không phù hợp với phương án đang xét:** có điều kiện không đạt; có thể đề xuất sản phẩm/tuyến khác nếu được phép và thực sự khả thi.
4. **Không được nhận theo căn cứ áp dụng:** điều kiện bắt buộc không cho phép; không đổi tên hàng, thu thêm tiền hoặc xin duyệt nội bộ để vượt một ràng buộc không được phép miễn.

Cần lưu **lý do khác nhau** giữa các nhóm. “Chờ khách bổ sung ảnh bao bì” khác “tuyến không có điểm tiếp nhận phù hợp”; “không rõ loại hàng” khác “đã xác định thuộc diện không được nhận”. Một mã lỗi chung `NOT_ACCEPTED` khiến chăm sóc khách hàng không biết phải bổ sung, đổi phương án hay kết thúc yêu cầu.

Nếu có nhiều điều kiện chưa đạt, báo đủ những điều kiện đã xác minh được và cách xử lý tương ứng, không chỉ điều kiện đầu tiên. Tuy vậy, không để việc tính đầy đủ thông báo làm một thao tác đã bị chặn vẫn được thực hiện.

### 3.3. Không trộn ràng buộc cứng với lựa chọn thương mại

Giá cước, thời gian khách mong muốn và mức ưu tiên có thể được thương lượng trong phạm vi được phép. Chúng không tự thay đổi năng lực vật lý của cơ sở hoặc điều kiện bắt buộc áp dụng cho hàng. “Khách VIP” không làm một điểm chưa có chức năng thu hộ trở thành điểm thu hộ hợp lệ.

Với hàng cần xét chuyên biệt, bài toán BA là xác định điểm chặn, bằng chứng, vai trò chuyên trách và kết quả được phép, không tự đặt hướng dẫn kỹ thuật xử lý. Tham khảo [UPS Việt Nam: Special-Care or Regulated Items](https://www.ups.com/vn/en/support/shipping-support/shipping-special-care-regulated-items) để thấy sự cần thiết của việc tách điều kiện dịch vụ và điều kiện nhận hàng đặc thù; khi áp dụng phải dùng đúng tài liệu hiện hành cho thị trường và sản phẩm cụ thể.

## 4. Kiểm khả năng xuyên tuyến, không chỉ tại điểm nhận

Tuyến là chuỗi công đoạn và bàn giao có khả năng thực hiện yêu cầu, không chỉ cặp tên tỉnh. Kho nguồn nhận được kiện chưa chứng minh trung tâm chia chọn, xe chặng trục, đối tác đích và điểm giao đều xử lý được.

Một phương án cho kiện có thể biểu diễn bằng chuỗi:

`Điểm nhận → Kho nguồn → Chia chọn → Chặng trục → Kho đích → Giao cuối → Luồng hoàn nếu phát sinh`.

Không nhất thiết mọi mạng đều có đủ các điểm này. Cần kiểm các công đoạn thực sự xuất hiện trong phương án đang chốt. Đối với hàng được phép đi thẳng, không lấy giới hạn của một băng chuyền không sử dụng để từ chối sai; ngược lại, không ghi “đi thẳng” trên giấy nếu thực tế vẫn đi qua mắt xích không đáp ứng.

Các năng lực thường bị bỏ sót:

- Điểm nhận có thể cân nhưng không có công đoạn kiểm loại bao bì mà sản phẩm yêu cầu.
- Kho nguồn xử lý thủ công được, nhưng trung tâm đích chỉ nhận dạng kiện theo một giới hạn khác.
- Đối tác chặng cuối nhận loại hàng nhưng không phục vụ địa chỉ trong khung giờ khách yêu cầu.
- Dịch vụ cho phép COD, nhưng điểm nhận thay được đề xuất không có chức năng thu COD trong cấu hình đó.
- Tuyến đi có năng lực, nhưng phương án hoàn không được xác định cho loại kiện hoặc địa điểm nhận hoàn.
- Ngày bình thường có năng lực, nhưng lịch bảo trì hoặc hạn chế tạm thời làm phương án trong ngày không còn phù hợp.

Vì thế, cần phân biệt **năng lực đã khai báo**, **khả dụng theo lịch** và **xác nhận nguồn lực cho phương án cụ thể**. Một cột `manualHandling=true` là mô tả khả năng, không phải xác nhận ca làm đó còn người để thực hiện. Nếu quy trình cần giữ chỗ, hồ sơ phải nêu thời điểm hết hiệu lực và hành động khi xác nhận hết hạn.

Một phương án thay thế chỉ được đưa sang bước chấp thuận sau khi đã kiểm lại các điều kiện bị ảnh hưởng. Đổi từ chuyến tự động sang luồng thủ công có thể thay lịch, cước, điểm bàn giao hoặc phạm vi cam kết. Không giữ nguyên toàn bộ kết quả cũ chỉ vì tên hàng không đổi.

```mermaid
flowchart TD
    A["Nhận mô tả và phạm vi kiện"] --> B["Xác minh dữ kiện ảnh hưởng đến nhận gửi"]
    B --> C{"Đủ căn cứ xét điều kiện?"}
    C -->|Chưa| D["Chờ xác minh có người xử lý"]
    D --> B
    C -->|Đủ| E["Đối chiếu dịch vụ và ràng buộc bắt buộc"]
    E --> F{"Phương án được phép xem xét?"}
    F -->|Không| G["Ghi không nhận đúng phạm vi và lý do"]
    F -->|Có| H["Kiểm năng lực xuyên tuyến và lịch"]
    H --> I{"Đủ điều kiện thực hiện?"}
    I -->|Chưa| J["Lập phương án khác hoặc chờ xác nhận"]
    J --> H
    I -->|Có| K["Chốt điều kiện và chấp thuận của khách"]
    K --> L["Kiểm hàng thực tế và xác nhận bàn giao"]
    L --> M["Theo dõi đúng kiện, chứng từ và COD"]
```

Sơ đồ tách quyết định về dịch vụ khỏi bàn giao vật lý. Nếu hàng đã nằm tại điểm nhận trong khi chờ xác minh, phải bổ sung hồ sơ giữ tạm và người quản lý thực tế; không dùng sơ đồ này để giả định hàng vẫn ở người gửi.

## 5. Từ khả thi đến thực nhận: cổng kiểm và bằng chứng

Trước khi chốt nhận, người tiếp nhận cần đối chiếu hàng thực tế với căn cứ đã dùng để chấp thuận. Khi dữ kiện thay đổi, giữ kết quả kiểm trước trong lịch sử nhưng xét lại phần quyết định bị ảnh hưởng.

| Cổng | Điều kiện để đi tiếp | Bằng chứng hoặc đầu ra cần giữ |
|---|---|---|
| Xác định hàng | Mô tả và đặc tính đủ cho nhóm xử lý được yêu cầu | Nguồn khai báo, bản xác minh, phần còn chưa kiểm |
| Chọn phương án | Sản phẩm/tuyến đáp ứng điều kiện đã biết | Bộ quy tắc và phiên bản, tuyến dự kiến, điều kiện bổ sung |
| Chốt năng lực | Nguồn lực/lịch được xác nhận theo mức cần thiết | Người/đơn vị xác nhận, thời hạn và phạm vi khả dụng |
| Chấp thuận điều kiện | Khách đồng ý phương án và phạm vi nhận | Chấp thuận có thời điểm, bản điều kiện liên quan |
| Kiểm thực tế | Đúng kiện; kết quả cân đo/bao bì đạt mức kiểm yêu cầu | Mã kiện, số đo và đơn vị, người kiểm, điểm kiểm, kết quả |
| Nhận giữ | Bên nhận có quyền xác nhận và nhận đúng phạm vi | Biên nhận/bảng kê có phần được nhận, phần chưa nhận, bảo lưu nếu có |

**Nhận một phần phải có quy tắc**, không phải tiện đâu nhận đó. Cần xác định dịch vụ có cho chia phần không, phần hàng có thể tách vật lý không, COD được phân bổ thế nào và khách đã chấp thuận chưa. Nếu hai kiện phải giao đồng bộ theo thỏa thuận, nhận riêng một kiện rồi để kiện kia chờ có thể tạo ra cam kết không thể thực hiện.

Một bản quét chỉ chứng minh điều mà loại sự kiện và quy trình của nó được thiết kế để chứng minh. Bản quét tại cổng có thể là quan sát kiện xuất hiện, không tự là chấp thuận dịch vụ hay nhận giữ. Khi thiết kế nhật ký, có thể tham khảo cách GS1 tách sự kiện theo dõi và dữ kiện mô tả sự kiện trong [GS1 Traceability Standard](https://support.gs1.org/support/solutions/articles/43000734535-what-is-the-gs1-traceability-standard-). Cách gắn một sự kiện với hiệu lực nhận giữ cụ thể vẫn phải do quy trình của doanh nghiệp quy định.

Các trường tối thiểu của hồ sơ quyết định nhận trong bài này gồm:

- Định danh yêu cầu, dòng hàng và kiện thuộc phạm vi xét.
- Mã dịch vụ, tuyến/các bên thực hiện, điểm lấy và điểm giao đã xác minh.
- Đặc tính được khai báo, kết quả kiểm thực tế và mức kiểm chưa thực hiện.
- Căn cứ, phiên bản, thời điểm xét và thời hạn của các xác nhận năng lực.
- Kết luận từng điều kiện; lý do không đạt hoặc dữ kiện còn thiếu.
- Người chấp thuận/ngoại lệ đúng quyền; không chỉ tên người nhập biểu mẫu.
- Phạm vi khách đồng ý, phạm vi thực nhận và bên giữ được xác nhận.
- Phân bổ COD theo phần hàng; liên kết hồ sơ tiền tách khỏi bằng chứng nhận hàng.

## 6. Ví dụ hoàn chỉnh: ba kiện, hai dịch vụ và một phần không được nhận

### 6.1. Dữ kiện và các điều kiện giả định

Cửa hàng `CH-61` gửi yêu cầu `DH-6101` từ điểm P đến điểm Q. Cửa hàng muốn gửi ba kiện độc lập và thu COD theo từng kiện. Trước khi nhận bất kỳ kiện nào, cửa hàng đã xác nhận `AP-01`: được phép nhận và giao tách, không chia đều COD và không yêu cầu các kiện phải đến cùng lúc.

| Kiện dự kiến | Hàng khai báo | Khối lượng thực tế | Cạnh dài nhất | COD phân bổ |
|---|---|---:|---:|---:|
| `K-A` | Sách, đóng thùng phù hợp theo mức kiểm đã chốt | 6 kg | 45 cm | 300.000 đồng |
| `K-B` | Bộ cốc gốm, cần cấu hình xử lý dễ vỡ | 9 kg | 65 cm | 500.000 đồng |
| `K-C` | Giá trưng bày bằng gỗ | 28 kg | 115 cm | 200.000 đồng |
| **Tổng** | Ba kiện được khách đề nghị gửi | **43 kg** | Không cộng cạnh các kiện | **1.000.000 đồng** |

Khối lượng trong bảng là khối lượng cả bì của từng kiện. Điều kiện giả định chỉ dùng khối lượng cả bì và cạnh dài nhất để minh họa; không được hiểu rằng mọi mạng chỉ cần kiểm hai đại lượng này.

Bộ chính sách `AC-v4`, có hiệu lực trong ví dụ:

| Phương án | Giới hạn minh họa | Điều kiện hàng và tuyến |
|---|---|---|
| `STD-PQ` | Không quá 20 kg/kiện và cạnh dài nhất không quá 100 cm | Nhận sách đóng đạt điều kiện; không nhận cốc gốm qua luồng tiêu chuẩn này |
| `FRAG-PQ` | Không quá 12 kg/kiện và cạnh dài nhất không quá 80 cm | Nhận cốc gốm sau kiểm bao bì theo mức đã chốt; phải có luồng xử lý phù hợp xuyên tuyến |
| `BULK-PN` | Không quá 40 kg/kiện và cạnh dài nhất không quá 140 cm | Trong tình huống chỉ có tuyến P đến N; không có phương án chuyển tiếp từ N đến Q |

Phương án A được chấp thuận với hạn giao D0 18:00; phương án B chỉ được chốt hạn sau khi xác nhận luồng phù hợp. Vào D0, luồng `FRAG-PQ` thường lệ không khả dụng trong buổi sáng. Bộ phận vận hành có thể xét một luồng thủ công thay thế nhưng chưa xác nhận nguồn lực. Chưa có dịch vụ nào cho phép nhận `K-C` đến Q. Đây là hạn chế mạng trong ví dụ, không phải kết luận kiện gỗ hoặc hàng 28 kg nói chung không được vận chuyển.

### 6.2. Nhật ký quyết định và bàn giao

| Mốc | Dữ kiện hoặc hành động | Kết quả nghiệp vụ đúng |
|---|---|---|
| D0 08:50 | Nhận yêu cầu ba kiện và COD 1.000.000 | Lưu nhu cầu; chưa ghi hãng đã giữ kiện |
| D0 09:00 | Xét `AC-v4`, tuyến và dữ kiện | A phù hợp `STD-PQ`; B chờ bao bì/năng lực; C không phù hợp phương án đến Q |
| D0 09:10 | Sau `AP-01`, kiểm và xác nhận nhận A bằng `BG-A` | A vào mạng; vận đơn `VD-A` gắn A; COD kế hoạch cho phần nhận là 300.000 |
| D0 09:20 | Khách bổ sung hồ sơ bao bì B, nhân viên có quyền xác minh đạt mức kiểm yêu cầu | Một điều kiện của B được giải quyết; B vẫn ở người gửi, chưa nhận giữ |
| D0 10:30 | Vận hành xác nhận luồng thủ công P–Q cho B, có hiệu lực để nhận trước 11:00 | Phương án B khả thi theo đúng xác nhận, chưa tự là nhận giữ |
| D0 10:35 | Khách chấp thuận `FRAG-PQ`, hạn giao D1 18:00 và phạm vi COD 500.000 | Lưu chấp thuận `AP-B`; không dùng lịch tiêu chuẩn của A cho B |
| D0 10:40 | Kiểm B khớp hồ sơ, xác nhận nhận B bằng `BG-B` | B vào mạng; `VD-B` gắn B; tổng COD kế hoạch phần nhận là 800.000 |
| D0 10:45 | Khách không chọn thay đổi đích; C được xác nhận chưa bàn giao và không nhận đến Q | C ở cửa hàng, giữ kết quả không nhận đúng phạm vi; không tạo tồn hãng |
| D0 11:00 và 11:03 | Thiết bị tải lại hai lần cùng sự kiện `NHAN-A` xảy ra 09:10 | Chỉ một nhận giữ A; không tăng số kiện hoặc COD |
| D0 11:04 | Bản kế hoạch lấy A lập 09:05 đến sau xác nhận nhận A | Bổ sung lịch sử kế hoạch; không lùi A về “chờ lấy” |
| D0 14:00 | `LG-A-01` giao A, có `POD-A`, khách trả 300.000 | A đã giao và có khoản thu tương ứng; chưa suy ra tiền đã nộp |
| D0 16:00 | `LG-B-01` chưa giao vì người nhận vắng, B vẫn do điểm phát giữ | Ghi thất bại lần giao, chưa thu 500.000; không coi B vi phạm điều kiện nhận ban đầu chỉ vì khách vắng |
| D1 15:30 | `LG-B-02` giao B, có `POD-B`, thu 500.000 | B hoàn tất giao trước hạn trong phương án đã chấp thuận |
| D1 theo kỳ nộp | Hai khoản thu tổng 800.000 nhưng quỹ xác nhận thực nhận 790.000 | Mở sai lệch nộp 10.000; không đưa 200.000 của C vào tiền thiếu |

Biên nhận A và B chỉ xác nhận mức kiểm đã quy định. Không có nội dung nào trong ví dụ cho phép kết luận từng cuốn sách hoặc từng chiếc cốc đã được kiểm đếm nếu thực tế không có công đoạn đó.

### 6.3. Sản phẩm đầu ra: hồ sơ xét và kết quả cuối

| Phạm vi | Căn cứ nhận | Kết quả nhận giữ | Kết quả giao | Kết quả tiền |
|---|---|---|---|---|
| A | `AC-v4`, `STD-PQ`, `AP-01`, kiểm thực tế đạt | Nhận một lần theo `BG-A` | Giao theo `LG-A-01`/`POD-A` | Thực thu 300.000 |
| B | `AC-v4`, xác minh bao bì, xác nhận luồng 10:30, `AP-B` | Nhận một lần theo `BG-B` | Lần đầu thất bại; lần hai giao đúng hạn đã chốt | Thực thu 500.000 |
| C | Không có phương án đến Q đáp ứng cả giới hạn và tuyến | Chưa nhận, vẫn ở cửa hàng | Không có lần giao của hãng | Chưa thu 200.000; không phải tiền hãng đang thiếu nộp |
| Đơn DH-6101 | Có chấp thuận nhận tách | Hai trên ba kiện đề nghị đã được nhận | Hai phần nhận đều giao xong; phần C không được thực hiện | Thực thu 800.000; đối soát nộp còn chênh 10.000 |

Hồ sơ tiền cần giữ `THU-A=300.000`, `THU-B=500.000`, bảng kê nộp và xác nhận quỹ 790.000. Do không có phân bổ khoản thiếu cho từng nhân viên trong dữ kiện, chỉ được mở hồ sơ chênh theo kỳ/bảng kê có liên quan và giao người xác minh; không tự gán toàn bộ 10.000 cho A hoặc B.

Các điểm thiết kế quan trọng:

1. **Đánh giá theo kiện và dịch vụ:** A đạt không kéo B/C sang đạt. Tạo hai phạm vi vận chuyển vì điều kiện và hạn phục vụ khác nhau.
2. **Chờ không đồng nghĩa từ chối:** B có đường xử lý rõ, người xác nhận và mốc cần xong; chỉ được nhận sau khi cả điều kiện bao bì và năng lực được giải quyết.
3. **Năng lực là điều kiện có hiệu lực:** xác nhận thủ công giới hạn thời gian nhận; không dùng vô hạn cho mọi kiện tiếp theo trên cùng tuyến.
4. **Nhận tách giữ nguyên nhu cầu gốc:** kết quả đơn vẫn chỉ ra C chưa được thực hiện, không sửa tổng ban đầu từ ba kiện thành hai để che phần không nhận.
5. **Tách hàng và tiền:** số cần thu của C chưa phát sinh thực thu. Chênh lệch 10.000 là chênh giữa tiền đã thu và nộp, không phải chênh giữa COD yêu cầu 1.000.000 với nộp 790.000.

### 6.4. Nhánh biên độc lập: B đến sau thời hạn xác nhận năng lực

Giả sử B không được đưa ra kiểm lúc 10:40 mà đến 11:10, sau thời hạn nhận trước 11:00. Đây là **nhánh thay thế** cho quá trình nhận B, không cộng thêm một lần nhận hoặc khoản thu vào nhật ký chính.

Người nhận không được đổi thời điểm kiểm thành 10:59 để dùng xác nhận cũ. Cần xét lại khả dụng, giữ hồ sơ chấp thuận trước và thông báo phương án mới nếu lịch/cam kết thay đổi. Nếu không có phương án đáp ứng, B chưa được nhận vận chuyển theo phương án đó. Nếu điểm nhận đã thực sự giữ B trong lúc chờ, phải có hồ sơ giữ tạm cùng người chịu trách nhiệm và điều kiện xử lý, không xóa dấu vết bằng một trạng thái “không nhận”.

Một nhánh khác cũng phải xét lại là B cân thực tế 13 kg thay vì 9 kg. Kiện không còn đáp ứng ngưỡng `FRAG-PQ` của ví dụ. Xác nhận năng lực thủ công không tự miễn giới hạn 12 kg; chỉ được dùng phương án khác đã được kiểm, hoặc ghi chưa nhận. Không chia khối lượng trên biểu mẫu thành hai dòng khi vẫn chỉ có một kiện 13 kg ngoài thực tế.

## 7. Quy tắc nghiệm thu và cách quan sát kết quả

Dưới đây là bộ yêu cầu mẫu cho đúng thiết kế trong bài; doanh nghiệp cần thay dữ kiện bằng bộ quy tắc thực tế đã được phê duyệt.

| Mã | Điều kiện và thao tác thử | Kết quả đạt |
|---|---|---|
| NT-01 | A đủ điều kiện, B chờ năng lực trong cùng đơn | Chỉ A được chấp thuận nhận; B giữ danh sách điều kiện còn thiếu và người xử lý |
| NT-02 | Chọn phương án `BULK-PN` cho C nhưng đích vẫn Q | Không cho chốt khả thi; chỉ ra thiếu phương án đến đúng đích, không chỉ kiểm cân nặng |
| NT-03 | Có hồ sơ bao bì B nhưng chưa có kết quả xác minh | Không coi đính kèm tệp là kiểm đạt; lưu trạng thái hồ sơ và vai trò cần xử lý |
| NT-04 | B được đưa ra nhận sau hạn hiệu lực nguồn lực | Yêu cầu xác nhận lại phần khả dụng; không tự kéo dài hiệu lực |
| NT-05 | Khách chưa chấp thuận nhận tách | Không tự nhận A riêng nếu phạm vi dịch vụ cần chấp thuận đó |
| NT-06 | C có nhãn đặt trước nhưng chưa bàn giao | Không tăng tồn nhận giữ hoặc tạo sự kiện thực nhận C |
| NT-07 | Gửi lại cùng xác nhận `NHAN-A` nhiều lần | Giữ được dấu vết tiếp nhận dữ liệu nhưng chỉ một hiệu lực nhận giữ và không tăng COD |
| NT-08 | Kế hoạch cũ đến sau xác nhận nhận A | Không kéo trạng thái hiện tại về chờ lấy; giữ được thời điểm xảy ra và tiếp nhận |
| NT-09 | Chỉ A đã giao có POD | Chỉ phần A giao thành công; B tiếp tục được theo dõi, C vẫn không được thực hiện |
| NT-10 | A/B giao xong, tổng thu 800.000, quỹ nhận 790.000 | Mở chênh 10.000; không ghi thiếu 210.000 và không xóa kết quả giao để khớp tiền |
| NT-11 | Sau nhận B xuất hiện hạn chế mới trên chặng đích | Giữ bên đang giữ B và mở công việc tái lập phương án; không đổi lịch sử thành “chưa từng nhận” |
| NT-12 | Người nhập biểu mẫu không có quyền miễn điều kiện | Không chốt nhận bằng thao tác nhập; ghi kết quả chờ/không đạt và đường chuyển đúng vai trò |

Khi readback nghiệp vụ, cần nhìn được cả đầu vào và phạm vi kết quả, không chỉ thông báo “thành công”. Chẳng hạn NT-07 chỉ PASS nếu đối chiếu được mã sự kiện, kiện, số hiệu lực nhận và COD sau nhiều lần tải; màn hình không báo lỗi chưa đủ chứng minh không tăng bản ghi dẫn xuất.

## 8. Khi điều kiện thay đổi sau khi đã nhận hàng

Một hạn chế mới có thể khiến phương án tiếp theo không khả thi, nhưng không làm biến mất việc hàng đã được nhận trước đó. Cần tách **sự thật đã nhận giữ**, **khả năng tiếp tục tuyến** và **quyết định khắc phục**.

Quy trình xử lý cần ghi rõ:

- Kiện đang ở đâu theo bằng chứng gần nhất; bên nào thực tế giữ và ai chịu trách nhiệm công việc tiếp theo.
- Điều kiện nào thay đổi, từ mốc nào, tác động đến công đoạn chưa thực hiện nào.
- Có phương án đi tiếp, chờ, đổi điểm, đổi dịch vụ hoặc hoàn theo điều kiện được chấp thuận hay không.
- Ai có quyền quyết định; cần chấp thuận của khách ở thay đổi nào.
- Điều gì được giữ nguyên: mã gốc, bằng chứng đã nhận, kết quả các lần bàn giao và khoản tiền đã phát sinh.
- Bằng chứng nào kết thúc công việc khắc phục; ai kiểm tra kết quả thay vì chỉ duyệt kế hoạch.

Ví dụ, B đã ở kho nguồn thì đối tác chặng cuối báo không thể tiếp nhận tại điểm Q trong ngày. Không được chuyển B về “khách chưa gửi” để thoát chỉ tiêu. Phải giữ trạng thái nhận giữ, xác minh khả năng phương án khác và tác động đến hạn D1 18:00. Nếu khách đồng ý hoàn, mới mở luồng hoàn; quyết định hoàn không phải bằng chứng cửa hàng đã nhận lại B.

Nếu phát hiện khai báo khác thực tế, phải có nhánh xác minh và người có thẩm quyền xử lý theo quy trình hiện hành. Không tự suy đó là gian lận; cũng không tiếp tục vận chuyển chỉ vì đã in nhãn hoặc đã thu phí. Đối với hàng có dấu hiệu cần xử lý chuyên biệt, chuyển đúng bộ phận chuyên trách và áp dụng điểm chặn của doanh nghiệp; bài này không thay thế hướng dẫn an toàn hoặc quy định chuyên ngành.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng một cờ “hàng được nhận” toàn mạng | Điểm nguồn nhận nhưng chặng sau không xử lý được | Xét đồng thời hàng–dịch vụ–tuyến–thời điểm và giữ căn cứ từng chiều |
| Chỉ kiểm tổng kg của cả đơn | Một kiện quá ngưỡng bị che trong tổng nhiều kiện | Giữ số đo cấp kiện và đơn vị; áp quy tắc đúng cấp đối tượng |
| Xem khách gửi hồ sơ là đã được duyệt | Nhận hàng khi điều kiện bổ sung còn chưa xác minh | Tách trạng thái nộp, kiểm và chấp thuận; gắn người có quyền |
| Nhân viên nhận hàng tự miễn mọi điều kiện | Không có căn cứ và nguồn lực để thực hiện cam kết | Chỉ cho ngoại lệ trong phạm vi được phép, có người duyệt và kiểm năng lực |
| Gộp chờ xác minh với không nhận | Không biết phải bổ sung gì; hồ sơ có thể bị bỏ quên | Ghi lý do và công việc cụ thể, chủ xử lý, hạn và điều kiện kết thúc |
| Nhận hai kiện rồi sửa đơn ba kiện thành hai | Che mất nhu cầu chưa thực hiện; COD bị tổng hợp sai | Giữ nhu cầu gốc và kết quả từng phần, liên kết sửa đổi có căn cứ |
| Tải lại một bản quét làm tăng số thực nhận | Sai tồn, tăng COD kế hoạch hoặc tạo tác vụ lặp | Nhận diện cùng sự kiện/kết quả và chỉ áp hiệu lực một lần, giữ lịch sử tải |
| Dùng tiền nộp thiếu để đảo kết quả nhận/giao | Mất dấu hàng và làm sai hồ sơ khách đã thanh toán | Theo dõi điều kiện nhận, kết quả hàng, khoản thu và đối soát tiền riêng |

Một tín hiệu của thiết kế chưa đủ là người vận hành phải mở nhiều nhóm chat để giải thích tại sao kiện được nhận, nhưng hồ sơ chỉ có “PASS”. Khi đó cần bổ sung căn cứ và ownership vào sản phẩm nghiệp vụ, không chỉ thêm nội dung hướng dẫn nhập liệu.

## Bài thực hành

Các bài dưới đây là bốn ca độc lập, không cộng hàng hoặc tiền giữa các ca. Dùng đúng chính sách giả định của từng ca, không tự suy từ ngưỡng trong ví dụ chính.

### Bài 1 — Kiện đạt ở điểm nhận nhưng tuyến chưa đủ

Dịch vụ `S-1` nhận thùng sách không quá 15 kg/kiện. Kiện `K-11` nặng 10 kg, bao bì được xác nhận đạt. Kho P đủ khả năng tiếp nhận; kho đích Q đang ngừng nhận vì khu lưu giữ dành cho dịch vụ này không khả dụng. Tuyến qua kho R chỉ là đề xuất, chưa có xác nhận chặng R–Q. Khách chưa bàn giao kiện.

Hãy lập một dòng kết quả xét gồm điều kiện đã đạt, điều kiện còn thiếu, kết luận hiện tại, bên giữ kiện và hành động tiếp theo. Nêu hai bằng chứng cần có trước khi chốt phương án qua R; không chỉ trả lời “đổi tuyến”.

### Bài 2 — Hai kiện, một lần gửi lại và một phần chưa nhận

Đơn `DH-22` có `K-21` COD 250.000 và `K-22` COD 450.000. Khách đã chấp thuận nhận tách. Nhân viên xác nhận nhận `K-21` lúc 09:00 bằng `NH-21`; `K-22` còn ở cửa hàng chờ xác minh điều kiện dịch vụ. Do mất mạng, `NH-21` được tải lúc 10:00 và gửi lại lúc 10:05. Lúc 10:06 mới đến bản kế hoạch lấy hàng lập lúc 08:50.

Hãy lập bảng phạm vi thực nhận và COD kế hoạch của phần đã nhận tại 10:10. Đề xuất ba tiêu chí nghiệm thu cho việc gửi lại/muộn và một câu trả lời có căn cứ khi khách hỏi “đã lấy hết đơn chưa?”.

### Bài 3 — Đã chấp thuận nhưng hàng thực tế khác dữ kiện

Khách khai `K-31` là thùng sách 12 kg; cấu hình `S-3` chỉ nhận tối đa 14 kg/kiện. Dịch vụ đã chấp thuận dựa trên khai báo, nhưng lúc kiểm thực tế kiện nặng 17 kg. Hàng vẫn ở người gửi. Có sản phẩm `S-4` phù hợp 17 kg trên đúng tuyến, nhưng giao chậm hơn và khách chưa chấp thuận. Nhân viên đề nghị nhập 14 kg để giữ đơn, thu phụ phí 3 kg sau.

Hãy bác bỏ hoặc chấp nhận đề nghị đó bằng lập luận nghiệp vụ; lập kết quả của `S-3` và các điều kiện để chuyển `S-4`. Sau đó xét nhánh độc lập: nếu hãng đã thực sự giữ kiện lúc cân lại thì phải bổ sung hồ sơ gì, không được sửa lịch sử nào?

### Bài 4 — Năng lực bị rút sau khi một kiện đã được nhận ngoại tuyến

Đơn `DH-44` gồm hai thùng sách thông thường: `K-41` nặng 8 kg, COD 200.000 đồng; `K-42` nặng 9 kg, COD 300.000 đồng. Khách đã cho nhận tách. Cấu hình `S-44` phù hợp với cả hai kiện trên tuyến P–Q; nguồn lực được xác nhận trước đó cho phép nhận đến 09:30. Quy tắc giả định: xác nhận nhận giữ có hiệu lực tại thời điểm bên nhận thực sự chấp nhận kiện sau kiểm đạt, không tại lúc tải dữ liệu; chỉ được nhận mới nếu mọi hạn chế đang hiệu lực đều cho phép.

- 09:20: điểm P kiểm đạt và nhận `K-41` bằng `BG-41`, thiết bị đang mất mạng. `K-42` vẫn ở cửa hàng.
- 09:25: vận hành ban hành hạn chế có hiệu lực ngay, tạm ngừng **cả nhận mới lẫn xuất chuyến** của `S-44` trên P–Q. Hạn chế không hủy việc nhận giữ hợp lệ trước 09:25. Phương án qua R chưa được xác nhận; mọi thay đổi lịch hoặc dịch vụ cần khách chấp thuận.
- 10:00 và 10:03: cùng sự kiện nhận `BG-41` được tải hai lần. Chưa có giao hàng hoặc thu COD.
- 10:05: nhân viên đề nghị bỏ bản nhận 09:20, coi cả đơn “chưa nhận” để tránh tồn tại điểm P, rồi nhận `K-42` theo xác nhận cũ có hạn 09:30.

Hãy lập bảng kết quả tại 10:10 cho từng kiện: căn cứ nhận, bên giữ được xác nhận, khả năng xuất/nhận tiếp, COD kế hoạch phần đã nhận và COD thực thu. Bác bỏ hoặc chấp nhận từng phần đề nghị 10:05; chỉ ra hồ sơ và người xử lý tiếp đối với `K-41`. Viết ba tiêu chí nghiệm thu dạng Given–When–Then để kiểm sự kiện đến muộn, hạn chế mới và phương án thay thế. Không cộng dữ liệu ca này vào ví dụ `DH-6101`.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** Kiện đạt nhóm hàng, cân và bao bì, nhưng phương án đến Q chưa đủ khả dụng. Kết luận là chờ xác minh phương án, không nhận giữ; kiện vẫn ở khách. Cần xác nhận chặng R–Q cùng khả năng tiếp nhận của đầu Q theo phương án mới, và căn cứ lịch/nguồn lực cho các chặng ảnh hưởng. Nếu lịch/điều kiện thay đổi thì thêm chấp thuận của khách; xác nhận một xe đến R chưa giải quyết được công đoạn cuối.

2. **Bài 2:** Chỉ K-21 được nhận một lần; COD kế hoạch thuộc phần nhận là 250.000, chưa có dữ kiện thực thu. K-22 vẫn chưa nhận và còn 450.000 trong nhu cầu gửi, không được cộng vào tiền hãng giữ. Ba tiêu chí: gửi lại NH-21 không tăng số kiện/tiền; kế hoạch cũ không kéo K-21 về chờ lấy; vẫn tra được thời điểm sự việc, thời điểm nhận dữ liệu và K-22 đang chờ điều kiện nào. Câu trả lời phù hợp: “Đã nhận K-21; K-22 vẫn ở cửa hàng chờ xác minh điều kiện, chưa lấy hết đơn.”

   Bảng tại 10:10 của Bài 2:

   | Phạm vi | Thực nhận được xác nhận | COD kế hoạch của phần đã nhận | Thực thu có căn cứ |
   |---|---|---:|---:|
   | K-21 | Nhận một lần lúc 09:00 theo NH-21 | 250.000 đồng | Chưa có dữ kiện |
   | K-22 | Chưa nhận, vẫn ở cửa hàng | 0 đồng | Chưa có dữ kiện |
   | Toàn DH-22 | Nhận 1/2 kiện; một kiện còn chờ | 250.000 đồng | Chưa có dữ kiện |

   Không tự điền có thực thu hoặc tiền thiếu nộp: đề mới nêu tiền phải thu và bằng chứng nhận hàng, chưa nêu giao hàng/thu tiền.

3. **Bài 3:** Không được nhập sai cân để đi qua cổng. S-3 không đạt điều kiện kiện thực tế; giữ căn cứ chấp thuận theo khai báo và kết quả kiểm 17 kg, không xóa một trong hai. S-4 cần kiểm đủ điều kiện khác, khả dụng tuyến/lịch, điều kiện cước và chấp thuận mới trước khi nhận. Nếu hãng đã giữ kiện thì phải có xác nhận giữ thực tế/giữ tạm đúng quy trình, người quản lý, địa điểm và công việc xử lý tiếp; không biến hàng đã nhận thành chưa từng nhận hoặc chỉ sửa cân trong hồ sơ gốc để che sai lệch.

4. **Bài 4:** Cả hai đề nghị 10:05 đều sai. Việc đến muộn của bản tin không làm một nhận giữ hợp lệ trước hạn chế biến thành chưa nhận; ngược lại, chấp thuận cũ không miễn hạn chế mới và cũng đã hết hạn nhận. Bảng tại 10:10:

   | Kiện | Căn cứ và nhận giữ | Khả năng thực hiện tiếp | COD kế hoạch của phần đã nhận | Thực thu |
   |---|---|---|---:|---:|
   | K-41 | Kiểm đạt và BG-41 lúc 09:20; điểm P đã nhận một lần | Không xuất theo S-44 khi hạn chế còn hiệu lực; chờ phương án có căn cứ | 200.000 đồng | 0 đồng |
   | K-42 | Chưa bàn giao, vẫn ở cửa hàng | Không nhận mới bằng xác nhận cũ; xét lại sau khi có phương án hợp lệ | 0 đồng | 0 đồng |

   COD 300.000 của K-42 vẫn là yêu cầu chưa được thực hiện, không bị xóa và không được cộng vào COD phần đã nhận. Tổng thực thu bằng 0 nên chưa có tiền thiếu nộp. Hồ sơ K-41 cần giữ BG-41, thời điểm xảy ra/tải lên, hạn chế 09:25, vị trí/người quản lý tại P và công việc tái lập phương án có chủ xử lý cùng hạn phản hồi. Bộ phận vận hành xác minh khả dụng xuyên tuyến; người có quyền và khách chấp thuận thay đổi nếu lịch/dịch vụ bị ảnh hưởng. Không ghi đã chuyển qua R khi chưa có xác nhận, cũng không coi khách đã nhận hoàn chỉ từ một quyết định hoàn.

   Ba tiêu chí mẫu:
   - **Given** BG-41 hợp lệ lúc 09:20 và hai bản gửi lại, **When** tiếp nhận lúc 10:00/10:03, **Then** chỉ một nhận giữ và 200.000 COD kế hoạch phần nhận; lưu cả dấu vết tải, không tạo khoản thu.
   - **Given** hạn chế nhận mới/xuất chuyến hiệu lực từ 09:25, **When** yêu cầu nhận K-42 hoặc xuất K-41 lúc 10:10, **Then** chặn đúng công đoạn, nêu lý do; giữ việc K-41 đã nhận trước đó và K-42 chưa nhận.
   - **Given** luồng qua R chưa được xác nhận, **When** người xử lý đề nghị đổi tuyến, **Then** giữ trạng thái chờ và đầu mối; chỉ chốt phương án sau khi đủ xác nhận các chặng, lịch và chấp thuận thay đổi cần thiết, không tự sinh bàn giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phương án dịch vụ khả thi chưa chứng minh kiện đã được nhận giữ?
2. Một điểm nguồn có xử lý thủ công được có đủ để nhận kiện đi qua toàn mạng không? Cần kiểm thêm gì?
3. Hai kiện cùng đơn có cho phép lấy ngưỡng tổng kg của đơn để bỏ qua ngưỡng từng kiện không?
4. Đính kèm hồ sơ bao bì khác gì với điều kiện bao bì đã được xác minh đạt?
5. Vì sao hạn chế tuyến xuất hiện sau khi nhận không được dùng để xóa lịch sử nhận giữ? Có phải vì vậy mà được tiếp tục xuất hàng không?
6. COD yêu cầu 1.000.000, phần đã nhận và giao thực thu 800.000, quỹ nhận 790.000: khoản nào cần xác minh, và vì sao không gọi 210.000 là thiếu nộp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Khả thi là kết quả xét phương án**, dựa trên dữ kiện và năng lực có hiệu lực; nhận giữ cần thêm kiểm thực tế và bằng chứng chấp nhận đúng kiện của bên nhận. Khách chưa bàn giao thì chưa có sự kiện vật lý để kết luận đã nhận.
2. **Không đủ.** Phải kiểm các chặng và điểm thực sự dùng, năng lực đích, lịch/khả dụng, dịch vụ bổ sung cùng phương án phát/hoàn nếu liên quan. Khả năng thủ công ở nguồn không chứng minh đầu đích hoặc đối tác có nguồn lực tương ứng.
3. **Không.** Điều kiện cấp kiện phải được đối chiếu trên từng kiện cùng đơn vị đo. Tổng đơn đạt không thể làm kiện quá ngưỡng đạt; cấu trúc vật lý cũng không thay đổi khi chia số đo thành nhiều dòng trên biểu mẫu.
4. **Nộp hồ sơ là có dữ liệu để kiểm**, còn kiểm đạt là kết luận của đúng vai trò theo tiêu chí và phạm vi xác định. Phải lưu người kiểm, kết quả, căn cứ và điều kiện còn thiếu; một ảnh tải lên không tự tạo quyền nhận giữ.
5. **Việc đã nhận là sự thật có trách nhiệm đi kèm.** Hạn chế mới có thể chặn công đoạn tương lai nhưng không làm hàng quay về người gửi. Không được tiếp tục xuất nếu điều kiện đang hiệu lực chưa cho phép; giữ nhận giữ và mở công việc khắc phục có người chịu trách nhiệm.
6. **Chênh nộp cần xác minh là 10.000 đồng**, bằng 800.000 thực thu trừ 790.000 quỹ nhận. Phần COD 200.000 chưa từng được thu không phải tiền hãng đang giữ; cần giữ riêng nhu cầu chưa thực hiện, không dùng nó để quy thiếu nộp hoặc tự phân bổ lỗi cho từng người.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết luận nhận gửi chỉ đúng mã kiện/phần hàng, dịch vụ, tuyến và thời điểm xét.
- [ ] Phân biệt nhận dữ liệu, phương án khả thi, chấp thuận dịch vụ, kiểm đạt và nhận giữ.
- [ ] Mọi điều kiện ảnh hưởng quyết định có căn cứ, phiên bản và phạm vi áp dụng tra lại được.
- [ ] Đã kiểm khả dụng của các chặng/điểm thực dùng, không chỉ năng lực kho nguồn.
- [ ] Xác nhận nguồn lực hết hạn hoặc hạn chế mới chặn đúng hành động tương lai, không bị miễn bởi nhãn đặt trước.
- [ ] Nhận tách có chấp thuận, tách được vật lý, giữ phần chưa nhận và phân bổ COD đúng căn cứ.
- [ ] Bản quét chỉ mang hiệu lực mà quy trình quy định; mức kiểm không được suy rộng thành kiểm đủ nội dung.
- [ ] Gửi lại hoặc tải muộn không tăng số thực nhận, không lùi trạng thái đã xác minh và không sinh thu COD.
- [ ] Hồ sơ chờ/không đạt nêu phần thiếu, người xử lý, việc tiếp theo; hàng thực giữ vẫn có nơi/người quản lý.
- [ ] Kết quả nhận/giao, COD kế hoạch, thực thu và chênh nộp được đối chiếu riêng; không sửa số liệu để vượt cổng.

## Ghi nhớ khi chốt cổng nhận gửi

“Được nhận” là một kết luận có phạm vi và điều kiện, không phải đặc tính cố định của tên hàng. Hãy lần lượt xác định **phần hàng nào, dịch vụ nào, tuyến nào, khả dụng lúc nào, ai có quyền chốt và bằng chứng nào đủ để nhận giữ**. Khi chưa có căn cứ, giữ rõ trạng thái chờ cùng người xử lý; khi không có phương án phù hợp, nêu đúng lý do thay vì sửa dữ kiện cho đạt.

Sau khi hàng được nhận, lịch sử đó phải còn nguyên dù tuyến thay đổi, dữ liệu tải muộn hay tiền nộp chưa khớp. Một cổng nhận gửi tốt vừa ngăn cam kết vượt khả năng thực hiện, vừa bảo toàn trách nhiệm đối với phần hàng mà doanh nghiệp đã thực sự nhận.

## Tài liệu tham khảo

- [DHL Express — What Can I Ship](https://www.dhl.com/us-en/home/express/help-and-support/frequently-asked-questions/getting-started/what-can-i-ship.html): tra cứu cách nhà vận chuyển diễn đạt điều kiện theo hàng, điểm đến và yêu cầu xét duyệt. Đây là trang theo thị trường của DHL, không phải chính sách `AC-v4` hoặc danh mục pháp lý áp dụng chung.
- [UPS Việt Nam — Shipping Special-Care or Regulated Items](https://www.ups.com/vn/en/support/shipping-support/shipping-special-care-regulated-items): tham khảo điểm bắt đầu tra cứu điều kiện hàng cần quan tâm riêng và tài liệu nhận gửi của đúng dịch vụ. Không dùng trang tổng quan để tự kết luận một lô hàng cụ thể đã được chấp thuận.
- [GS1 — What is the GS1 Traceability Standard?](https://support.gs1.org/support/solutions/articles/43000734535-what-is-the-gs1-traceability-standard-): đối chiếu khái niệm sự kiện theo dõi và dữ kiện mô tả sự kiện khi thiết kế hồ sơ nhận, bàn giao và truy vết. Không dùng chuẩn truy vết thay cho quy tắc nhận giữ, cam kết giao hoặc COD của doanh nghiệp.
