# Tiếp nhận yêu cầu trả hàng và mã cho phép nhận lại hàng

> **Trọng tâm bài học:** Biến yêu cầu trả hàng thành phạm vi nhận lại có thể thi hành, đối chiếu được với lượng đã giao, RMA, kiện và từng lần lấy. **Nguyên tắc cốt lõi:** Cấp phép không đồng nghĩa đã nhận giữ hay đủ điều kiện hoàn tiền; mỗi thay đổi số lượng và trách nhiệm phải dựa trên sự kiện, bằng chứng và quyết định đúng thẩm quyền.

## Mục tiêu học tập

- Phân biệt yêu cầu trả hàng, RMA, vận đơn chiều về, kiện và lần lấy để xác định đúng đối tượng chuyển trạng thái.
- Tính lượng còn có thể cấp phép theo từng dòng từ lượng đã giao, đã kết thúc và đang được giữ, kể cả khi khách dùng nhiều kênh.
- Thiết kế bộ dữ liệu tiếp nhận và phạm vi RMA nối được với POD, biên nhận lấy hàng và kiểm đếm kho.
- Xây dựng quy tắc xử lý lấy một phần, quét trùng, sự kiện đến muộn và mất kết nối mà không nhân đôi lượng hoặc xóa trách nhiệm nhận giữ.
- Viết tiêu chí nghiệm thu phân tách kết quả nhận hàng với hồ sơ COD và quyết định hoàn tiền.

Một yêu cầu trả hàng thường bắt đầu bằng một câu rất ngắn: “Tôi muốn trả hai món trong đơn này”. Với vận hành logistics, câu đó chưa đủ để điều xe đến lấy hàng. Cần biết hai món nào đã thực sự được giao, ai có quyền yêu cầu, lấy ở đâu, giao về điểm nào, ai chịu trách nhiệm trong từng lần bàn giao và có yêu cầu nào khác đang giữ cùng số lượng hay chưa.

**Mã cho phép nhận lại hàng**, thường gọi là **RMA** (*Return Merchandise Authorization*), là tham chiếu của một quyết định cho phép nhận lại một phạm vi hàng xác định theo các điều kiện đã được chấp thuận. Mã này giúp nối yêu cầu của khách với công việc lấy hàng, vận chuyển ngược và tiếp nhận tại kho. Nó không tự chứng minh rằng hàng đã được lấy, đã được kho kiểm tra hoặc khách đã đủ điều kiện được hoàn tiền.

Bài học tập trung vào nghiệp vụ tiếp nhận và cấp phép trả hàng đối với hàng tiêu dùng thông thường, không nguy hại, không có yếu tố sinh học. Các thời hạn, giá tiền và chính sách trong ví dụ đều là giả định học tập, không phải quy định áp dụng chung.

## 1. Xác định đúng đối tượng trước khi mở yêu cầu

### 1.1. Không dùng “đơn hàng” thay cho mọi đối tượng

| Đối tượng | Ý nghĩa đối với trả hàng | Sai sót cần tránh |
|---|---|---|
| Đơn hàng | Cam kết mua bán và các dòng sản phẩm, số lượng đặt mua | Cho phép trả toàn bộ số lượng đặt dù mới giao một phần |
| Dòng hàng | Sản phẩm, biến thể và số lượng cụ thể cần đối chiếu | Gộp hai kích cỡ hoặc hai màu thành một dòng không phân biệt |
| Kiện hàng | Đơn vị đóng gói vật lý được bàn giao, có thể chứa nhiều dòng hàng | Mặc định một kiện tương đương một sản phẩm hoặc một đơn |
| Vận đơn chiều đi | Tham chiếu vận chuyển hàng đã giao cho khách | Dùng trạng thái vận đơn để kết luận mọi dòng trong đơn đều đã giao |
| Lần giao | Một lần thực hiện công việc giao, có kết quả và bằng chứng riêng | Coi lần giao thất bại là đã bàn giao hàng cho khách |
| Yêu cầu trả hàng | Hồ sơ đề nghị xem xét việc nhận lại hàng | Coi yêu cầu được ghi nhận là đã được cấp phép |
| RMA | Phạm vi nhận lại đã được phê duyệt | Dùng mã RMA làm bằng chứng hàng đã về kho |
| Vận đơn chiều về | Công việc vận chuyển hàng trả với tuyến và trạng thái riêng | Ghi đè lịch sử vận đơn chiều đi để biểu diễn hành trình ngược |
| Lần lấy hàng | Một lần đến lấy theo yêu cầu, có thể thất bại hoặc lấy một phần | Đóng yêu cầu ngay sau khi tạo lịch lấy |

Một đơn có thể có nhiều vận đơn chiều đi, nhiều lần giao và nhiều RMA. Một RMA có thể cần nhiều kiện chiều về hoặc nhiều lần lấy hàng nếu chính sách cho phép. Một lần lấy thất bại không tạo ra một lượng hàng đã trả. Quan hệ nào được hỗ trợ phải được quy định rõ; không mặc định tất cả đều là một-một.

### 1.2. Tách các loại luồng gần giống nhau

- **Khách trả hàng sau khi đã nhận:** xét số lượng được giao thực tế, lý do trả và quyền trả theo chính sách của chủ hàng.
- **Hàng không giao được và chuyển hoàn:** xuất phát từ kết quả giao không thành công, không nhất thiết có yêu cầu trả từ khách. Luồng chuyển hoàn cần tham chiếu riêng, không giả làm một yêu cầu khách trả sau nhận.
- **Đổi hàng:** có chiều nhận lại và chiều giao hàng thay thế. RMA chỉ điều khiển phần nhận lại; việc giao hàng thay thế cần điều kiện phát hành riêng.
- **Thu hồi theo chương trình được chủ hàng phê duyệt:** có thể dùng tham chiếu chương trình và tiêu chí nhận lại khác. Không lấy các điều kiện trả hàng thông thường để tự động từ chối một yêu cầu thuộc chương trình đó.

Trong cả bốn trường hợp, quyết định nghiệp vụ phải đến từ bên có thẩm quyền. Nhân viên vận chuyển không tự mở rộng phạm vi nhận lại chỉ vì có thể quét được một mã.

## 2. Thông tin phải đủ để chuyển từ lời đề nghị sang hồ sơ xử lý

### 2.1. Bộ thông tin tiếp nhận tối thiểu

| Nhóm dữ liệu | Nội dung cần ghi nhận | Mục đích vận hành |
|---|---|---|
| Danh tính tham chiếu | Mã yêu cầu, chủ hàng, mã đơn, nguồn tạo, người yêu cầu và cách xác minh phù hợp | Tránh lấy nhầm hàng hoặc đọc nhầm đơn của chủ hàng khác |
| Phạm vi hàng | Mã dòng, SKU/biến thể, số lượng đề nghị; số sê-ri khi mặt hàng có quản lý | Xác định chính xác hàng nào có thể được nhận lại |
| Bằng chứng giao | Vận đơn chiều đi, kết quả từng lần giao, số lượng giao thực tế, tham chiếu POD | Xác định hàng đã thuộc quyền giữ của khách hay chưa |
| Lý do và mô tả | Nhóm lý do có cấu trúc, ghi chú gốc của khách, hình ảnh nếu chính sách cần | Chọn tuyến xét duyệt, không ép mô tả khách thành kết luận đã kiểm chứng |
| Cách nhận lại | Lấy tại địa chỉ, gửi tại điểm nhận hoặc phương thức được hỗ trợ | Xác định dịch vụ, điểm nhận và trách nhiệm bàn giao |
| Liên hệ và địa điểm | Người bàn giao, địa chỉ đã xác nhận, hướng dẫn tiếp cận cần thiết | Tránh điều phối đến địa chỉ giao cũ khi khách muốn trả ở nơi khác |
| Điều kiện xét duyệt | Chính sách và phiên bản, mốc tính thời hạn, bằng chứng còn thiếu, người quyết định | Giải thích được vì sao cùng một loại hàng có quyết định khác nhau |
| Liên kết tài chính | Phương thức thanh toán, tham chiếu COD và hồ sơ chênh lệch nếu có | Không hứa hoàn một khoản chưa được đối soát |

POD là bằng chứng giao hàng, chẳng hạn xác nhận người nhận và số lượng bàn giao theo quy trình. Không nên chỉ lưu một ảnh rồi mặc định ảnh đó chứng minh mọi dòng đã giao đủ. Cần biết bằng chứng gắn với lần giao nào và xác nhận được những gì.

Không thu thập dữ liệu nhạy cảm không phục vụ bước này. Khi mở yêu cầu nhận lại, thông tin tài khoản nhận tiền có thể chưa cần thiết nếu bộ phận hoàn tiền thu thập ở bước riêng. Nhật ký vận hành nên chứa tham chiếu tới hồ sơ được phân quyền thay vì sao chép rộng rãi ảnh, số điện thoại hoặc địa chỉ.

### 2.2. Phân biệt lời khai, dữ liệu quan sát và kết luận

Ví dụ khách chọn lý do “giao sai màu”. Hồ sơ nên giữ riêng:

- Lời khai: khách báo áo nhận được màu xanh thay vì màu đen.
- Dữ liệu tham chiếu: dòng đặt hàng ghi màu đen; nhật ký đóng gói ghi SKU màu đen.
- Bằng chứng bổ sung: ảnh nhãn hàng do khách gửi, có thời điểm tiếp nhận.
- Kết luận hiện tại: đủ điều kiện nhận lại để kiểm tra, chưa xác nhận nguyên nhân sai tại kho.

Nếu ghi ngay “kho giao sai”, số liệu lỗi kho và trách nhiệm bồi hoàn có thể bị sai trước khi kiểm tra. Nếu bỏ qua lời khai vì nhật ký đóng gói có vẻ đúng, bộ phận tiếp nhận lại mất dấu vấn đề thực tế của khách.

## 3. Luồng tiếp nhận và ra quyết định cấp phép

### 3.1. Trình tự nghiệp vụ đề xuất

1. **Ghi nhận yêu cầu có mã duy nhất.** Lưu nguồn yêu cầu và mã tham chiếu phía nguồn để có thể nhận ra lần gửi lại.
2. **Đối chiếu chủ hàng, đơn và dòng hàng.** Kiểm tra người yêu cầu có quyền thực hiện theo quy trình được ủy quyền.
3. **Xác định số lượng đã giao thực tế.** Dùng kết quả giao chi tiết và bằng chứng; tách phần chưa giao hoặc đang tranh chấp.
4. **Kiểm tra các yêu cầu và RMA liên quan.** Không chỉ nhìn yêu cầu đang mở trên một kênh, vì khách có thể đồng thời gọi tổng đài và gửi biểu mẫu.
5. **Xét điều kiện chính sách.** Áp dụng đúng phiên bản, mốc thời gian và tuyến phê duyệt; tách lý do tự động chấp thuận, cần bổ sung và cần người có thẩm quyền xem xét.
6. **Chốt phạm vi cấp phép.** Quyết định theo từng dòng và số lượng. Có thể chấp thuận một phần thay vì buộc cả yêu cầu cùng một kết quả.
7. **Phát hành RMA và hướng dẫn bàn giao.** Ghi nơi đến, hạn sử dụng, cách đóng gói theo quy trình thông thường và phương thức nhận được hỗ trợ.
8. **Tạo công việc vận chuyển khi đủ điều kiện.** Chuyển phạm vi RMA sang hệ thống điều phối; nhận lại mã vận đơn và trạng thái tạo công việc.
9. **Theo dõi tới khi kết thúc đúng nghĩa.** Phân biệt đã nhận hàng vật lý, đã kiểm tra và đã chuyển sang xử lý tài chính.

Nếu việc phát hành RMA thành công nhưng tạo vận đơn thất bại, hồ sơ phải thể hiện “đã cấp phép, chưa tạo được công việc lấy”. Không cấp một RMA mới mỗi lần thử tạo lại vận đơn. Cũng không thông báo “đã có lịch lấy” khi chỉ mới có mã cấp phép.

Sơ đồ dưới đây mô tả đường đi của hồ sơ. Nhánh chờ bổ sung không giữ lượng vô thời hạn; nhánh đã nhận kiện cũng chưa xác nhận lượng từng dòng.

```mermaid
flowchart TD
    A["Ghi nhận yêu cầu và mã nguồn"] --> B["Đối chiếu người yêu cầu, dòng và POD"]
    B --> C{"Đủ dữ kiện và có cơ sở xét trả?"}
    C -->|"Thiếu bằng chứng"| D["Chờ bổ sung, có người theo dõi"]
    D --> B
    C -->|"Không đủ điều kiện, không có ngoại lệ"| E["Từ chối có lý do, giữ lịch sử"]
    C -->|"Có"| F["Kiểm tra chính sách và giữ lượng nhất quán"]
    F --> G{"Được cấp phép bao nhiêu?"}
    G -->|"Chưa chốt được"| H["Chờ quyết định có thẩm quyền"]
    H --> F
    G -->|"Chấp thuận từng dòng"| I["Phát hành RMA có phiên bản và hạn"]
    I --> J["Tạo vận đơn chiều về và lần lấy"]
    J --> K["Bàn giao thực tế, ghi biên nhận và lượng"]
    K --> L["Kho nhận kiện rồi kiểm đếm từng dòng"]
    L --> M{"Khớp phạm vi và đủ bằng chứng?"}
    M -->|"Không"| N["Theo dõi sai lệch, giữ trách nhiệm nhận giữ"]
    N --> L
    M -->|"Có"| O["Kết thúc phần hàng, bàn giao hồ sơ tài chính"]
```

### 3.2. Bảng quyết định minh họa

| Tình huống | Quyết định tiếp nhận | Bước tiếp theo |
|---|---|---|
| Xác định đúng dòng đã giao, còn quyền trả và còn số lượng khả dụng | Có thể cấp phép trong thẩm quyền | Giữ số lượng và tạo RMA |
| Đơn mới giao một phần | Xét riêng phần đã giao | Không đưa phần chưa giao vào RMA khách trả sau nhận |
| Có bằng chứng giao mâu thuẫn với lời khai “chưa nhận” | Mở hồ sơ đối chiếu giao nhận | Không tự gán thành khách trả hàng |
| Cùng dòng đã có RMA đang giữ đủ số lượng | Không cấp thêm số lượng trùng | Trả kết quả tham chiếu RMA hiện có hoặc chuyển kiểm tra |
| Thiếu bằng chứng bắt buộc theo chính sách đã áp dụng | Chờ bổ sung | Nêu chính xác thông tin còn thiếu và người theo dõi |
| Ngoài điều kiện tự động nhưng có tuyến ngoại lệ | Chờ người có thẩm quyền quyết định | Lưu lý do và quyết định ngoại lệ |
| Không đủ điều kiện, không có ngoại lệ được duyệt | Từ chối có lý do | Giữ lịch sử, hướng xử lý hoặc kênh xem xét lại theo quy trình |

“Chờ bổ sung” không nên âm thầm trở thành “từ chối”. Nếu có hạn phản hồi hoặc hạn giữ số lượng, cần thể hiện riêng và quy định rõ khi nào quyền giữ được giải phóng.

### 3.3. Quyền quyết định và trách nhiệm

Bộ phận chăm sóc khách hàng ghi nhận và giao tiếp kết quả; chủ hàng hoặc bộ phận được ủy quyền quyết định điều kiện thương mại. Điều phối thực hiện lịch lấy trong phạm vi cấp phép. Nhân viên lấy hàng xác nhận những gì thực nhận và bằng chứng bàn giao. Kho nhận trả kiểm đếm, ghi nhận sai lệch và kết quả kiểm tra. Bộ phận tài chính xử lý đối soát, phí và hoàn tiền theo thẩm quyền.

Cần ghi tên vai trò chịu trách nhiệm khi hồ sơ kẹt ở từng điểm. “Đang xử lý” không cho biết ai phải bổ sung ảnh, xác minh POD hay quyết định số lượng dư. Các trường hợp sửa lượng cấp phép, thay điểm nhận, thu hồi RMA hoặc duyệt ngoại lệ phải có người thực hiện, lý do và lịch sử trước/sau.

## 4. Thiết kế RMA để hàng và chứng từ nối được với nhau

### 4.1. Nội dung của một RMA có thể vận hành được

Một RMA nên liên kết được ít nhất các dữ liệu sau:

| Thành phần | Ý nghĩa |
|---|---|
| Mã RMA và phạm vi chủ hàng | Định danh ổn định, không nhầm giữa các đơn vị sử dụng dịch vụ |
| Mã yêu cầu nguồn | Truy vết vì sao phát hành và quyết định nào cho phép |
| Danh sách dòng cấp phép | Dòng đơn gốc, SKU/biến thể, số lượng và tham chiếu định danh riêng nếu có |
| Phương thức và điểm nhận | Lấy tận nơi hoặc gửi tại điểm nhận, kho đích hoặc quy tắc định tuyến đã duyệt |
| Mốc hiệu lực | Thời điểm có hiệu lực, hạn dùng, múi giờ và sự kiện phải xảy ra trước hạn |
| Trạng thái, phiên bản | Biết mã còn được sử dụng hay đã thay đổi, hết hạn hoặc bị hủy |
| Công việc vận chuyển liên quan | Vận đơn chiều về, mã kiện, lịch và kết quả từng lần lấy |
| Bằng chứng và lịch sử | Quyết định duyệt, nhật ký quét, biên nhận, kiểm đếm và sai lệch |

**Mã chỉ là khóa tra cứu; điều kiện cho phép nằm trong hồ sơ và phiên bản hợp lệ.** Mã còn đọc được trên nhãn không có nghĩa phạm vi cấp phép vẫn giữ nguyên. Ngược lại, quét không đọc được nhãn cũng không có nghĩa hàng vô chủ; cần quy trình tra cứu thay thế có kiểm soát.

Không nên để mã chứa trực tiếp họ tên, số điện thoại hoặc thông tin tài chính. Mã cũng không thay thế việc xác minh người bàn giao và phạm vi hàng theo quy trình đã cho phép.

### 4.2. RMA, nhãn kiện và mã vận đơn không đồng nghĩa

Giả sử RMA cho phép nhận hai áo và một sổ. Khách có thể đóng trong hai kiện, mỗi kiện có mã riêng, cùng tham chiếu RMA. Nhãn phải giúp điểm nhận tìm ra dòng nào được kỳ vọng trong kiện nào, nếu quy trình đã khai báo nội dung kiện. Khi chưa biết cách chia kiện, không được bịa trước số lượng thực nhận theo từng kiện.

Nếu một kiện bị hủy trước bàn giao và được in nhãn thay, cần vô hiệu hóa nhãn cũ theo quy trình, nhưng không làm mất liên kết với RMA. Nếu cho phép nhiều lần lấy, hệ thống phải biết phần nào còn được phép lấy; không dùng lại toàn bộ số lượng cấp phép ban đầu ở lần thứ hai.

Có thể giới hạn một vận đơn chiều về cho một RMA để vận hành đơn giản. Nếu cho phép gộp nhiều RMA trong một chuyến hoặc kiện, phải giữ được phân bổ hàng theo từng RMA khi tiếp nhận. Quyết định gộp kiện không được làm tăng lượng đã được cấp phép.

### 4.3. Quy tắc thời hạn cần có sự kiện rõ ràng

Câu “RMA có hạn bảy ngày” chưa đủ. Cần chốt:

- Hạn tính từ lúc phê duyệt hay lúc khách nhận được thông báo?
- Trước hạn phải đặt lịch, bàn giao cho nhân viên lấy hay được kho ghi nhận?
- Khi lần lấy thất bại do đơn vị vận chuyển, quyền trả có được gia hạn không, ai phê duyệt?
- Hàng đã được bàn giao hợp lệ trước hạn nhưng về kho sau hạn có tiếp tục được tiếp nhận không?
- Khi gia hạn hoặc thay phạm vi, nhãn cũ còn dùng được trong trường hợp nào?

Không từ chối một kiện đang do đơn vị vận chuyển giữ chỉ vì thời gian đi đường làm nó tới kho sau hạn. Phải phân biệt hiệu lực cho phép bắt đầu bàn giao và trách nhiệm xử lý hàng đã nhận giữ; áp dụng quyết định của chính sách tương ứng.

## 5. Kiểm soát số lượng và vòng đời mà không đánh đồng các trạng thái

### 5.1. Giữ số lượng để không cấp phép trùng

Với một dòng hàng, tại thời điểm xét một yêu cầu mới, có thể dùng mô hình:

```text
Số lượng còn có thể cấp phép = D - B - H

D: số lượng đã giao được công nhận làm cơ sở xét trả
B: số lượng trả đã được xác nhận và đã kết thúc xử lý theo chính sách
H: số lượng đang được giữ trong các RMA chưa kết thúc tương ứng
```

Trong mô hình này, hàng đã lấy nhưng chưa kiểm tra vẫn nằm trong `H`, không được cộng thêm lần nữa vào `B`. Khi chuyển một đơn vị từ đang xử lý sang đã kết thúc, phải giảm `H` và tăng `B` trong cùng một quyết định được ghi nhận. `B` và `H` là hai nhóm không giao nhau.

Đây là mô hình kiểm soát, không phải công thức áp dụng mù quáng cho mọi chính sách. Nếu một hàng bị từ chối sau kiểm tra nhưng vẫn đang được kho giữ, không tự trả lại quyền cấp phép. Phải chốt hàng đó được gửi trả khách, được xử lý theo thỏa thuận nào và liệu có thể mở yêu cầu mới hay không. Hàng thay thế cũng có tham chiếu và quyền trả riêng, không tự cộng vào số lượng giao của dòng gốc.

Việc kiểm tra lượng khả dụng và giữ lượng phải là một thao tác nghiệp vụ nhất quán. Nếu hai kênh cùng nhìn thấy còn hai áo rồi mỗi kênh cấp hai áo, hệ thống đã cấp bốn áo dù từng màn hình trông có vẻ hợp lệ.

### 5.2. Tách trạng thái yêu cầu, cấp phép và hàng vật lý

| Trục theo dõi | Ví dụ trạng thái | Câu hỏi được trả lời |
|---|---|---|
| Yêu cầu | Mới ghi nhận, chờ bổ sung, chờ duyệt, duyệt một phần, từ chối | Khách đã yêu cầu gì và quyết định ra sao? |
| RMA | Có hiệu lực, dùng một phần, hết hiệu lực, hủy, kết thúc | Còn được nhận lại phạm vi nào? |
| Vận chuyển ngược | Chưa tạo công việc, đã lên lịch, lấy thất bại, lấy một phần, đã lấy, đang vận chuyển | Hàng đã được nhận giữ ở đâu, bởi ai? |
| Kho trả | Chưa tới, nhận kiện, chờ kiểm đếm, có sai lệch, kiểm tra xong | Kho đã xác nhận điều gì? |
| Tài chính | Chưa xác định khoản, chờ đối soát, đủ điều kiện xử lý, đã hoàn hoặc điều chỉnh | Khoản tiền đang ở bước nào? |

Một RMA dùng một phần có thể có một kiện đã về kho và phần khác chưa lấy. Không có một trạng thái tổng duy nhất thay được tất cả chi tiết đó. Nếu cần trạng thái tổng trên màn hình, phải có quy tắc tổng hợp và vẫn xem được trạng thái từng dòng, kiện và lần lấy.

Không dùng sự kiện “in nhãn”, “tạo vận đơn” hoặc “quét tại điểm tập kết” để tăng số lượng kho đã nhận. Khi kho mới nhận kiện còn niêm phong, cần ghi nhận sự kiện nhận kiện; số lượng dòng hàng chỉ được khẳng định sau bước kiểm đếm phù hợp.

### 5.3. Hủy và sửa phạm vi có điều kiện

- Trước khi có bàn giao vật lý, có thể hủy hoặc sửa theo thẩm quyền và giải phóng đúng phần giữ lượng.
- Sau khi đã lấy một phần, chỉ được sửa phần còn lại theo quy trình; không xóa lịch sử phần đã lấy.
- Khi hàng đang trên đường về, hủy yêu cầu không làm hàng biến mất khỏi trách nhiệm nhận giữ. Phải có công việc xử lý tiếp và điểm chịu trách nhiệm rõ ràng.
- Nếu hệ thống nhận một sự kiện bàn giao muộn sau khi đã ghi hủy, chuyển sang đối chiếu ngoại lệ. Không tự loại sự kiện vì trạng thái hiện tại là “hủy”, cũng không tự khôi phục toàn bộ RMA.

## 6. Nhật ký bàn giao và các tình huống làm sai trạng thái

Một sự kiện vận hành cần đủ để trả lời: đối tượng nào, hành động gì, do ai hoặc điểm nào thực hiện, tại đâu, lúc nào thực hiện, lúc nào hệ thống nhận, số lượng nào và bằng chứng nào. Nên có mã sự kiện nguồn, phiên bản liên quan và mã liên kết công việc. Sửa sai bằng bản ghi điều chỉnh có tham chiếu, không âm thầm ghi đè bằng chứng gốc.

### 6.1. Quét trùng và yêu cầu gửi lại

Có hai loại trùng cần phân biệt:

1. **Trùng truyền tải:** cùng một sự kiện lấy hàng được thiết bị gửi hai lần sau khi chập chờn mạng. Chỉ ghi nhận một tác động lên số lượng và trạng thái; lần gửi lại nhận kết quả tương ứng.
2. **Hai sự kiện thật nhưng có vẻ giống nhau:** cùng kiện được quét tại hai điểm bàn giao, hoặc nhân viên quét lại để xác minh. Cần giữ được lịch sử nghiệp vụ thích hợp, không xóa tất cả sự kiện có cùng mã kiện.

Mã RMA không phải khóa chống trùng cho mọi sự kiện, vì một RMA có thể có nhiều kiện và nhiều lần lấy hợp lệ. Ngược lại, hai yêu cầu gửi từ hai kênh khác nhau không nhất thiết có cùng mã yêu cầu nguồn; vẫn cần cảnh báo trùng theo chủ hàng, đơn, dòng và phần lượng đang được giữ.

### 6.2. Sự kiện đến sai thứ tự

Ví dụ kho đồng bộ sự kiện nhận kiện lúc 16:00, còn sự kiện lấy hàng thực hiện lúc 10:00 mới được thiết bị gửi về lúc 16:10. Có hai thời điểm khác nhau: thời điểm nghiệp vụ xảy ra và thời điểm hệ thống tiếp nhận.

Không đưa trạng thái từ “đã nhận tại kho” lùi thành “đã lấy” chỉ vì thông điệp sau đến muộn. Đồng thời, không dựng một bằng chứng lấy hàng chưa tồn tại để lấp khoảng trống. Có thể hiển thị đã nhận kiện tại kho nhưng thiếu xác nhận lấy hàng, rồi bổ sung liên kết khi sự kiện muộn tới và được đối chiếu. Quy tắc phải xét loại sự kiện, định danh, lượng hàng và quan hệ bàn giao, không chỉ so sánh một con số thứ tự trạng thái.

### 6.3. Mất kết nối tại điểm lấy

Nếu nghiệp vụ cho phép làm việc ngoại tuyến, cần xác định phạm vi được phép dựa trên dữ liệu đã tải, thời điểm tải và phương án xử lý khi dữ liệu quá cũ. Nhân viên chỉ nhận trong phạm vi được ủy quyền; không tự mở rộng RMA khi không kiểm tra được hồ sơ mới nhất.

Biên nhận phải thể hiện được hàng đã thực sự được nhận giữ, kể cả khi xác nhận trên hệ thống còn chờ đồng bộ. Sau khi có mạng:

- Gửi lại cùng định danh sự kiện, tránh nhân đôi số lượng.
- Đối chiếu phiên bản cấp phép dùng tại thời điểm lấy với các thay đổi hoặc lệnh hủy.
- Ghi nhận xung đột và giao người xử lý, không xóa sự thật hàng đã được nhân viên giữ.
- Không tự kích hoạt hoàn tiền chỉ vì thiết bị đã gửi một sự kiện lấy hàng.

Nếu không được phép nhận ngoại tuyến, phải nói rõ với nhân viên và khách trước khi bàn giao. Không dùng nút “đã lấy” sau đó để che một lần nhận hàng không có thẩm quyền.

### 6.4. Hàng thực tế khác phạm vi cấp phép

| Sai lệch | Cách ghi nhận tối thiểu | Không được tự suy ra |
|---|---|---|
| Khách chỉ giao một phần | Lượng thực nhận, phần chưa lấy, lý do và quyết định có lấy tiếp không | Toàn bộ RMA đã được thực hiện |
| Khách đưa dư số lượng | Tách phần trong phạm vi và phần dư; xử lý theo quy trình đã duyệt | Phần dư tự được cấp phép và được hoàn tiền |
| Sai SKU hoặc biến thể | Ghi hàng thực tế và bằng chứng; chuyển điểm kiểm tra ngoại lệ | Thay SKU trong hồ sơ gốc để làm khớp |
| Không có mã hoặc không tra được | Kiểm tra qua tham chiếu thay thế; nếu đã nhận giữ thì theo dõi hàng chưa khớp hồ sơ | Tạo RMA ngược ngày để hợp thức hóa |
| Kiện về kho thiếu hàng so với biên nhận lấy | Giữ liên kết biên nhận, kiện, niêm phong nếu có và các lần bàn giao | Quy ngay trách nhiệm cho khách hoặc nhân viên kho |

Điểm quan trọng là tách **được phép nhận**, **đã nhận giữ vật lý**, **đã khớp với hồ sơ** và **được công nhận cho xử lý tiếp**. Một bản ghi sai lệch không tự giải quyết trách nhiệm, nhưng giữ được dữ kiện để tìm đúng nơi cần đối chiếu.

## 7. Sản phẩm mẫu: trả một phần của đơn giao một phần

### 7.1. Dữ kiện ban đầu

Giả sử chủ hàng áp dụng chính sách cho phép nhận lại để kiểm tra trong bảy ngày từ khi giao; phải bàn giao cho bên vận chuyển trước hạn. Việc cấp RMA không bảo đảm hoàn tiền, không thu thêm tiền tại điểm lấy và việc tính phí được xử lý ở quy trình riêng. Đây là chính sách minh họa đã được phê duyệt cho tình huống.

Đơn `DH-4201` có dữ liệu:

| Dòng | Hàng | Đặt | Đã giao được xác nhận | Chưa giao | Giá mỗi sản phẩm |
|---|---|---:|---:|---:|---:|
| A | Áo, cùng biến thể | 3 | 3 | 0 | 120.000 đồng |
| B | Sổ | 2 | 1 | 1 | 40.000 đồng |

Vận đơn chiều đi `VD-DI-91` và POD của lần giao thành công ghi nhận ba áo, một sổ. Lần giao khác đối với sổ còn lại không thành công; một sổ đó chưa thuộc quyền giữ của khách. Bảng kê COD ghi số phải thu của phần đã giao là `400.000 đồng`, nhưng số nhân viên khai đã thu là `390.000 đồng`. Có hồ sơ đối soát chênh `10.000 đồng` đang mở, chưa kết luận nguyên nhân hoặc bên chịu trách nhiệm.

Khách đề nghị trả hai áo và một sổ. Chưa có lượng trả đã kết thúc hoặc RMA khác đang giữ lượng. Như vậy:

- Khả dụng ban đầu của A là `3 - 0 - 0 = 3`; yêu cầu hai áo nằm trong khả dụng.
- Khả dụng ban đầu của B là `1 - 0 - 0 = 1`; chỉ một sổ đã giao có thể được xét trong luồng này.
- Giá trị hàng đề nghị nhận lại theo giá ví dụ là `2 × 120.000 + 1 × 40.000 = 280.000 đồng`. Đây chưa phải khoản tiền được cam kết hoàn.

### 7.2. Cấp phép và lần lấy đầu tiên

Bộ phận có thẩm quyền chấp thuận `RMA-701`: A hai áo, B một sổ, điểm đến kho trả `KHO-T1`. Sau khi cấp phép, lượng giữ của A là hai, B là một; lượng còn có thể cấp thêm lần lượt là một và không.

Tạo vận đơn chiều về `VD-VE-81`. Lần lấy `L-01` chỉ nhận một áo trong kiện `K-01`; khách chưa bàn giao áo còn lại và sổ. Biên nhận ghi rõ một áo đã nhận, hai đơn vị còn lại chưa lấy. Theo chính sách ví dụ, được giữ phạm vi còn lại tới hạn và tạo lần lấy tiếp.

Lúc này:

- Không tạo lại RMA cho toàn bộ yêu cầu.
- Một áo đã được bên vận chuyển giữ, không có nghĩa kho đã kiểm đếm một áo.
- Lượng giữ vẫn là A hai, B một cho tới khi có quyết định kết thúc hoặc giải phóng từng phần. Một áo đang trên đường là một phần của lượng giữ đó.
- Phạm vi lấy tiếp là A một, B một; không phải A hai, B một.

### 7.3. Ba thông điệp không được tạo ba lần nhận hàng

Thiết bị gửi sự kiện lấy một áo hai lần với cùng mã `EV-L01-01`. Hệ thống chỉ tăng lượng đã lấy một lần. Trước khi thông điệp này được đồng bộ, kho đã nhận kiện `K-01` và ghi nhận chờ kiểm đếm. Sự kiện lấy đến muộn được gắn vào lịch sử, không kéo trạng thái kiện về “đang lấy”.

Kho mở kiện và kiểm đếm thấy đúng một áo. Kết quả này xác nhận lượng thực nhận của kiện, chưa tự kết thúc toàn bộ RMA. Nếu áo được công nhận và kết thúc xử lý theo chính sách, A chuyển một đơn vị từ `H` sang `B`: `B = 1`, `H = 1`, nên phần còn có thể cấp thêm vẫn là `3 - 1 - 1 = 1`.

### 7.4. COD không được sửa ngầm bởi RMA

Chênh lệch COD `10.000 đồng` vẫn cần được đối chiếu bằng bảng kê, bằng chứng thu và trách nhiệm bàn giao tiền. Không sửa số đã thu thành `400.000 đồng` để khớp đơn, không tự trừ `10.000 đồng` vào khoản hoàn cho khách, cũng không coi giá trị RMA `280.000 đồng` là bằng chứng khách đã trả đủ khoản đó.

Hồ sơ RMA có thể chuyển tham chiếu sang bộ phận tài chính với trạng thái “cần đối soát trước quyết định khoản tiền”, trong khi hoạt động nhận hàng vẫn tiếp tục nếu chính sách cho phép. Cần nói riêng hai kết quả: hàng được phép nhận lại và tiền còn chờ quyết định. Không dùng một trạng thái “hoàn tất” để che cả phần hàng lẫn phần tiền chưa giải quyết.

### 7.5. Bộ quy tắc và tiêu chí bàn giao hoàn chỉnh

Sản phẩm bàn giao cho vận hành gồm bảng quy tắc sau, các trạng thái kỳ vọng ở mục 7.2–7.4 và kết quả kết thúc ở mục 7.6. Đây là đặc tả cho chính sách giả định của ca này, không phải chính sách chung cho mọi chủ hàng.

| Mã | Quy tắc được chốt | Bằng chứng/kết quả nghiệm thu |
|---|---|---|
| R1 | Chỉ cấp RMA cho lượng đã giao được xác nhận; kiểm tra và giữ lượng là một quyết định nhất quán | Khi hai kênh xin phần sổ cuối, tổng lượng giữ của B tối đa một; lưu kết quả cho từng yêu cầu |
| R2 | RMA-701 giữ A hai, B một; lần lấy chỉ tiêu thụ phần chưa lấy, không tạo lại toàn bộ quyền | L-01 nhận A một thì phần chờ lấy là A một, B một; H vẫn là A hai, B một |
| R3 | Một sự kiện nguồn chỉ có một tác động lượng trong cùng phạm vi chủ hàng, nguồn và đối tượng | Hai lần gửi EV-L01-01 cùng nội dung trả lại cùng kết quả; cùng mã mà khác lượng phải đối chiếu, không cộng thêm |
| R4 | Nhận kiện và kiểm đếm dòng là hai bước; sự kiện muộn bổ sung lịch sử, không tự lùi thực tế | Kho có thể ghi nhận K-01 chờ kiểm đếm trước khi sự kiện lấy tới; không tự xác nhận cả RMA |
| R5 | Hủy/sửa không xóa hàng đã nhận giữ; xung đột ngoại tuyến phải có người nhận xử lý | Bằng chứng lấy trên phiên bản cũ được lưu cùng phiên bản, biên nhận và hồ sơ xung đột |
| R6 | Chỉ chuyển lượng từ H sang B khi có quyết định kết thúc tương ứng | Khi A một được kết thúc, B_A tăng một và H_A giảm một; khả dụng không tăng sai |
| R7 | Giá trị 280.000 đồng là tham chiếu hàng, không phải lệnh hoàn; chênh COD 10.000 đồng giữ riêng | Hồ sơ tài chính nhận liên kết POD, bảng kê 400.000/390.000, lượng kho công nhận và quyết định thương mại còn chờ |

Các tiêu chí **Given–When–Then** có thể dùng trực tiếp khi kiểm thử nghiệp vụ:

1. **Given** A đã giao ba và chưa có giữ lượng, **When** duyệt nhận lại hai, **Then** RMA giữ A hai và lượng còn cấp thêm là một, không phụ thuộc số kiện sẽ dùng.
2. **Given** L-01 đã nhận A một, **When** gửi lại cùng EV-L01-01, **Then** lượng đã lấy vẫn là một; nhật ký nhận thông điệp cho thấy lần gửi lại không tạo lần bàn giao mới.
3. **Given** kho đã nhận K-01 nhưng chưa kiểm đếm, **When** sự kiện lấy có thời điểm xảy ra sớm hơn tới muộn, **Then** liên kết lịch sử được bổ sung, trạng thái kiện không lùi và lượng kho công nhận vẫn chờ kiểm đếm.
4. **Given** kho kiểm đếm đúng A một và có quyết định kết thúc phần đó, **When** ghi nhận kết quả, **Then** A có B bằng một, H bằng một; B của dòng sổ vẫn bằng không, H bằng một.
5. **Given** bảng kê COD còn chênh 10.000 đồng, **When** chuyển kết quả nhận trả sang tài chính, **Then** hệ thống giữ nguyên số phải thu 400.000 và số khai thu 390.000, không tự tạo hoàn 280.000 hoặc tự khấu trừ chênh lệch.
6. **Given** phát hành RMA thành công nhưng tạo vận đơn không có phản hồi, **When** tra cứu và thử lại theo mã công việc nguồn, **Then** dùng lại RMA-701, xác định công việc cũ đã được tạo hay chưa trước khi phát sinh lịch lấy khác.

**Vì sao chọn thiết kế này:**

- Giữ lượng ở cấp dòng thay vì cấp đơn vì đơn đã giao một phần, còn kiện chỉ là cách đóng gói; việc tách kiện không tạo thêm quyền trả.
- Tách thời điểm xảy ra và thời điểm nhận sự kiện để giữ đúng chuỗi trách nhiệm khi thiết bị gửi muộn; không giả định thông điệp đến sau là thực tế mới hơn.
- Giữ H bao gồm hàng đang trên đường và chưa kết thúc để một lần lấy không mở lại quyền cấp phép cho cùng món hàng.
- Chuyển tài chính bằng hồ sơ liên kết thay vì một số tiền “tự tính” vì bằng chứng giao nhận không chứng minh số tiền thực thu hay quyết định ai chịu chênh lệch.

### 7.6. Đi hết luồng nhận lại và chốt trách nhiệm còn mở

Trong nhánh hoàn tất của ví dụ, L-02 nhận một sổ trong K-02, L-03 nhận áo còn lại trong K-03. Cả hai lần bàn giao đều trước hạn RMA, có biên nhận riêng, được kho nhận kiện rồi kiểm đếm đúng; chủ hàng công nhận và kết thúc từng phần theo chính sách giả định. Không có hàng dư hay sai SKU. Các sự kiện đã gửi lại không được cộng thêm lần nữa.

| Điểm chốt | A: áo | B: sổ | Kết quả hồ sơ |
|---|---:|---:|---|
| Tổng đã lấy và kho kiểm đếm đúng trong RMA-701 | 2 | 1 | K-01, K-02, K-03 nối được về đúng dòng và lần lấy |
| Lượng đã kết thúc B | 2 | 1 | Có quyết định công nhận cho từng phần |
| Lượng còn giữ H | 0 | 0 | Không còn phần chờ lấy hay hàng trả chưa kết thúc trong ca này |
| Lượng còn có thể cấp thêm D - B - H | 1 | 0 | Một áo còn ở khách có thể được xét trong yêu cầu khác nếu vẫn đủ chính sách |

RMA-701 kết thúc **phần nhận lại hàng** với đúng ba sản phẩm; sổ chưa từng giao trong đơn gốc không được cộng vào RMA và tiếp tục theo luồng giao/chuyển hoàn riêng. Hồ sơ chuyển tài chính chứa quyết định nhận lại, kết quả kiểm đếm, tham chiếu COD và người phụ trách đối soát. Chênh COD vẫn mở cho đến khi có bằng chứng và quyết định riêng; trạng thái hiển thị là “Nhận lại hàng xong; tiền chờ đối soát”, không phải “Đã hoàn tiền”. Như vậy luồng tiếp nhận–cấp phép–lấy–nhận kho–kết thúc phần hàng đã có đầu ra và bên nhận trách nhiệm rõ ràng, mà không bịa kết quả tài chính.

## 8. Tiêu chí nghiệm thu cho hồ sơ và điểm bàn giao

Các tiêu chí dưới đây tập trung vào hành vi vận hành quan sát được. Thời gian phản hồi và thời hạn xử lý phải được thỏa thuận với đơn vị vận hành, không tự gán một con số chung.

| Ca kiểm tra | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Giao một phần | Đơn đặt hai sổ nhưng chỉ giao một; yêu cầu trả hai | Chỉ một sổ có cơ sở xét trong luồng khách trả sau nhận; phần còn lại được giải thích rõ, không cấp trùng |
| Gửi lại yêu cầu | Kênh nguồn gửi lại cùng mã yêu cầu sau khi mất phản hồi | Nhận lại hồ sơ đã tạo, không sinh thêm RMA hoặc giữ thêm lượng |
| Hai kênh đồng thời | Cả hai cùng xin trả phần số lượng cuối cùng của một dòng | Tổng lượng được giữ không vượt khả dụng; hồ sơ còn lại nhận kết quả đối chiếu rõ ràng |
| Duyệt một phần | Chỉ một số dòng đủ điều kiện | RMA chứa đúng dòng và lượng được duyệt; các dòng khác giữ quyết định riêng |
| Lấy một phần | Cấp phép hai áo nhưng chỉ nhận một | Biên nhận và lượng đã lấy là một; phần còn lại còn quyền hay được giải phóng theo quyết định minh bạch |
| Quét trùng | Gửi lại cùng sự kiện lấy một kiện | Không tăng lần hai lượng đã lấy; vẫn truy ra các lần nhận thông điệp |
| Hai quét hợp lệ | Cùng kiện được quét khi lấy và khi vào kho | Giữ hai sự kiện với hai ý nghĩa, không coi chúng là trùng chỉ vì cùng mã kiện |
| Đến sai thứ tự | Sự kiện kho đến trước sự kiện lấy | Không lùi trạng thái vật lý; chỉ ra thiếu liên kết cho tới khi đối chiếu xong |
| Mất kết nối | Nhân viên nhận theo phạm vi ngoại tuyến được duyệt rồi đồng bộ | Có biên nhận, một tác động số lượng; xung đột phiên bản chuyển người xử lý |
| Hết hạn khi đang vận chuyển | Bàn giao hợp lệ trước hạn, kho nhận sau hạn | Không tự hủy trách nhiệm nhận giữ hoặc từ chối chỉ vì ngày đến kho |
| Hủy trước khi lấy | Hủy hợp lệ khi chưa có bàn giao | Ngăn tạo công việc mới, giải phóng đúng lượng và xử lý lịch lấy đã tạo |
| Sự kiện muộn sau hủy | Có bằng chứng hàng đã được lấy nhưng gửi về sau | Giữ sự kiện, mở đối chiếu trách nhiệm, không tự bỏ qua hoặc tự hoàn tiền |
| COD lệch | Bảng kê phải thu khác số khai đã thu | Giữ nguyên các số liệu gốc và hồ sơ chênh; không tự sửa số hoặc bù trừ qua RMA |
| Nhận kiện chưa kiểm đếm | Kho quét một kiện còn đóng | Thể hiện đã nhận kiện, chưa khẳng định số lượng và kết quả kiểm tra từng dòng |

Để nghiệm thu được, mỗi ca cần kiểm tra cả màn hình tác nghiệp, số lượng giữ/đã nhận, lịch sử sự kiện và thông tin chuyển sang bước tiếp theo. Chỉ kiểm tra thông báo “thành công” không phát hiện được việc giữ lượng hai lần hoặc hoàn tất nhầm toàn bộ yêu cầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cấp trả hai sổ vì đơn đặt hai dù POD chỉ giao một | Dùng lượng đặt thay lượng đã bàn giao; giữ quyền cho món khách chưa nhận | Sai: lấy số đặt làm D → Đúng: D lấy từ lượng giao được công nhận theo dòng; phần chưa giao sang luồng phù hợp |
| Khách gọi kênh khác thì mở RMA mới cho cùng lượng | Chỉ tra theo mã yêu cầu từng kênh; hai hồ sơ cùng chiếm một quyền trả | Đối chiếu chủ hàng–đơn–dòng và lượng đang giữ; xử lý kiểm tra/giữ nhất quán, trả tham chiếu hồ sơ cũ khi xác nhận trùng |
| Dùng RMA làm mã kiện hoặc khóa chống trùng cho mọi lần quét | Một RMA có nhiều kiện và bàn giao; mất sự kiện hợp lệ hoặc tăng lượng lặp | Tách RMA, kiện, vận đơn, lần lấy và mã sự kiện; cùng sự kiện gửi lại chỉ tác động một lần, hai bàn giao thật vẫn giữ riêng |
| Sau khi nhận một áo, giảm H ngay dù chưa kết thúc | Lượng đang trên đường biến thành khả dụng mới, có thể bị cấp trùng | Giữ áo đó trong H tới quyết định kết thúc; chuyển H sang B cùng lúc, không giảm H chỉ vì đã lấy |
| Ghi kho đã nhận đủ từ lần quét kiện kín, hoặc cho trạng thái lùi khi nhận sự kiện muộn | Nhầm bằng chứng cấp kiện với cấp dòng và nhầm thứ tự nhận tin với thứ tự nghiệp vụ | Ghi “nhận kiện/chờ kiểm đếm”; bổ sung sự kiện muộn có đối chiếu mà không tự lùi tình trạng vật lý |
| Hủy RMA trên màn hình rồi bỏ sự kiện lấy ngoại tuyến tới muộn | Hàng vẫn do nhân viên giữ nhưng bị mất người chịu trách nhiệm | Giữ biên nhận và phiên bản ngoại tuyến; mở hồ sơ xung đột, xác định hàng đang ở đâu và ai quyết định xử lý tiếp |
| Đặt khoản hoàn bằng giá trị RMA, trừ luôn số COD thiếu | Trộn giá trị hàng, tiền thực thu và quyết định tài chính; dễ hoàn sai hoặc quy trách nhiệm sai | Giữ từng số gốc và hồ sơ chênh; chỉ chuyển yêu cầu xử lý tiền kèm bằng chứng, chờ quyết định có thẩm quyền |

## Bài thực hành

Các bài độc lập, không cộng dồn số lượng hay sự kiện giữa các bài. Bài 3 dùng lại một mốc của sản phẩm mẫu nhưng ghi đủ trạng thái đầu vào; không lấy kết quả hoàn tất ở mục 7.6 làm trạng thái bắt đầu.

### Bài 1. Xác định phạm vi được cấp phép

**Đầu vào:** Đơn DH-510 có dòng C đặt bốn cốc cùng biến thể; POD xác nhận đã giao ba, một chưa giao. Trong ba cốc đã giao, một cốc đã trả và kết thúc, một cốc đang được RMA khác giữ; hai nhóm không giao nhau. Khách xin trả thêm hai cốc, danh tính và các điều kiện chính sách khác đều hợp lệ.

**Yêu cầu đầu ra:** Tính D, B, H và lượng còn có thể cấp phép; viết quyết định theo số lượng cho yêu cầu mới và nêu căn cứ xử lý phần không được cấp.

### Bài 2. Tách hiệu lực RMA khỏi trách nhiệm hàng đang giữ

**Đầu vào:** Chính sách minh họa yêu cầu bàn giao cho bên vận chuyển trước 18:00 ngày 12/06, giờ Việt Nam. RMA-820 cho phép hai sổ; L-11 nhận một sổ có biên nhận lúc 17:00 ngày 12/06, sổ còn lại chưa bàn giao. Kho nhận kiện lúc 09:00 ngày 13/06, chưa mở kiện. Không có gia hạn; phần chưa bàn giao hết hiệu lực lúc 18:00. Việc giải phóng phần hết hiệu lực phải được ghi thành quyết định, hàng chưa kết thúc vẫn nằm trong H. Ban đầu D bằng hai, B bằng không, H bằng hai.

**Yêu cầu đầu ra:** Lập bảng sau mốc hết hạn cho hai phần lượng: hiệu lực lấy tiếp, trách nhiệm đang giữ, H/B sau khi ghi quyết định giải phóng phần chưa lấy và bằng chứng còn cần tại kho. Nêu hành vi phải chặn nếu khách dùng nhãn cũ để đưa sổ thứ hai vào ngày 13/06.

### Bài 3. Lấy một phần, quét lặp và yêu cầu từ kênh khác

**Đầu vào:** Ảnh chụp độc lập của DH-4201/RMA-701: dòng A đã giao ba áo, đã kết thúc một, đang giữ một; dòng B đã giao một sổ, chưa kết thúc và đang giữ một. Phần đã kết thúc là một áo đã kiểm tra/công nhận sau L-01. Phần chưa lấy của RMA là một áo và một sổ; được nhận từng phần tới hạn. COD phải thu 400.000 đồng, khai thu 390.000 đồng, chênh lệch vẫn chưa kết luận.

Ở lần lấy L-02, khách chỉ giao một sổ. Thiết bị ghi EV-L02-01, bị mất mạng và gửi lại cùng sự kiện đó hai lần khi kết nối trở lại. Trong lúc chờ đồng bộ, khách gọi kênh khác yêu cầu mở RMA mới cho một sổ cùng dòng B. Chưa có quyết định giải phóng phần đang giữ của RMA-701.

**Yêu cầu đầu ra:** Viết một bảng kết quả gồm năm dòng, lần lượt trả lời:

1. Có cấp thêm RMA cho sổ qua kênh mới không? Dữ liệu nào quyết định?
2. Sau các lần gửi, số lượng sổ đã lấy tăng bao nhiêu?
3. Phạm vi chưa lấy còn gì? Một áo chưa giao cho nhân viên có được tự đánh dấu đã trả không?
4. Sự kiện lấy sổ có làm hết chênh lệch COD hoặc xác định được khoản hoàn tiền không?
5. Những bằng chứng và liên kết nào phải có để kho biết đang chờ món gì?

### Bài 4. Thiết kế xử lý xung đột ngoại tuyến và hủy

**Đầu vào:** RMA-930 phiên bản 1 cho phép nhận hai áo; D bằng hai, B bằng không, H bằng hai. Quy trình cho phép lấy ngoại tuyến theo bản đã tải nhưng yêu cầu đối chiếu xung đột khi đồng bộ. Nhân viên đã tải phiên bản 1 lúc 08:00, nhận một áo trong K-93 lúc 10:00, có biên nhận và EV-930-01. Văn phòng chưa thấy sự kiện lấy, ghi hủy phiên bản 2 lúc 10:05 và giải phóng cả hai lượng giữ. Kho nhận K-93 lúc 11:00, chưa kiểm đếm; EV-930-01 được gửi hai lần lúc 11:10. Khách đề nghị hoàn ngay 240.000 đồng. COD tham chiếu phải thu 240.000 đồng, khai thu 230.000 đồng; chưa kết luận chênh 10.000 đồng. Chưa có yêu cầu trả mới nào khác được cấp sau khi giải phóng.

**Yêu cầu đầu ra:** Đề xuất sáu tiêu chí Given–When–Then phủ quét trùng, sai thứ tự, xung đột phiên bản, ngăn cấp trùng lượng, trạng thái kho và tài chính. Chỉ rõ bằng chứng cần giữ, người chịu trách nhiệm xử lý xung đột và thông tin có thể báo khách; không tự bịa quyết định chủ hàng có công nhận lần lấy hay không.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** D bằng ba, B bằng một, H bằng một nên lượng còn có thể cấp phép là một. Có thể cấp một trong hai cốc đề nghị và giữ thêm đúng một khi chấp thuận; cốc còn lại không được cấp thêm vì hết lượng khả dụng, không phải vì toàn bộ đơn không được trả. Một cốc chưa giao không thuộc D và cốc đang ở RMA khác không được dùng lần nữa.

**Bài 2.**

| Phần lượng | Hiệu lực lấy tiếp sau 18:00 | Trách nhiệm và lượng giữ |
|---|---|---|
| Một sổ đã bàn giao lúc 17:00 | Đã bàn giao trong hạn; không cần tạo lại quyền lấy cho cùng món | Bên vận chuyển/kho tiếp tục chịu trách nhiệm theo biên nhận; giữ H một đến khi kiểm đếm và kết thúc |
| Một sổ chưa bàn giao | Hết hiệu lực, không dùng nhãn cũ để nhận mới | Ghi quyết định giải phóng H một; không phát sinh hàng đã nhận hay B |

Sau quyết định, D vẫn hai, B không, H một; khả dụng một chỉ là trần số lượng, không tự khôi phục quyền dùng RMA hết hạn. Kho mới xác nhận một kiện đang giữ, chưa xác nhận số sổ đúng bên trong; cần mở kiểm đếm, liên kết biên nhận và quyết định xử lý. Muốn trả sổ còn lại phải được xét/cấp phép hoặc gia hạn theo chính sách, không sửa ngày bàn giao và không từ chối kiện thứ nhất chỉ vì tới kho sau hạn.

**Bài 3.**

1. Không cấp thêm lượng sổ. Dòng B có D một, B không, H một nên khả dụng bằng không; kiểm tra lượng giữ trên mọi kênh thay vì chỉ tra kênh gọi mới.
2. Lượng sổ đã lấy tăng một, vì mọi lần gửi có cùng EV-L02-01 và cùng dữ kiện. Lần gửi lại không phải lần lấy thứ hai.
3. Còn một áo chưa lấy. Sổ đã nhận giữ không còn thuộc lượng cần lấy tiếp nhưng vẫn ở H tới quyết định kết thúc. Áo chưa bàn giao không được đánh dấu đã trả; giữ hay giải phóng phải có điều kiện và quyết định rõ.
4. Không. Nhận hàng và đối soát tiền là hai chuỗi bằng chứng khác nhau; giữ số phải thu 400.000, khai thu 390.000 và hồ sơ chênh 10.000, không tự quyết khoản hoàn.
5. Cần yêu cầu, RMA/phiên bản, dòng B, vận đơn chiều về, lần lấy L-02, mã kiện thực tế, lượng thực nhận, bên bàn giao/nhận giữ, thời điểm xảy ra/đồng bộ và tham chiếu biên nhận. Kho phải thấy một áo còn chưa lấy để không nhầm kiện sổ là toàn bộ phần còn lại.

**Bài 4.** Một bộ sáu tiêu chí phù hợp:

1. **Given** EV-930-01 đã được xử lý, **When** nhận lại cùng sự kiện và nội dung, **Then** lượng nhận giữ chỉ là một áo; lưu dấu gửi lại, không sinh bàn giao mới.
2. **Given** kho đã nhận K-93, **When** sự kiện lấy xảy ra 10:00 tới lúc 11:10, **Then** bổ sung lịch sử lấy trước kho theo bằng chứng, không kéo kiện từ đã nhận kho về đang lấy.
3. **Given** sự kiện dùng phiên bản 1 trong khi hồ sơ hiện là hủy phiên bản 2, **When** đối chiếu, **Then** giữ cả hai phiên bản, thời điểm tải và biên nhận; giao bộ phận quản lý trả hàng được chủ hàng ủy quyền quyết định xung đột, điều phối/kho xác nhận hàng đang giữ. Không tự kết luận lần lấy được công nhận hay xóa lệnh hủy.
4. **Given** hai lượng đã bị giải phóng trước khi thấy bằng chứng giữ một áo, **When** phát hiện xung đột, **Then** chặn cấp mới phần một áo đang giữ bằng trạng thái chờ đối chiếu có kiểm soát. Ghi điều chỉnh có tham chiếu quyết định giải phóng; nếu dùng mô hình H để kiểm soát thì đưa một áo tranh chấp vào H có lý do, không âm thầm ghi đè H. Không phục hồi quyền lấy cả hai áo và chưa kết thúc lượng nào vào B.
5. **Given** kho mới quét kiện kín, **When** hiển thị K-93, **Then** trạng thái là nhận kiện/chờ kiểm đếm và chờ quyết định xung đột; chỉ xác nhận lượng bên trong sau kiểm đếm, không gán đã trả đủ hai áo.
6. **Given** chưa có quyết định kiểm tra và COD còn chênh, **When** khách xin hoàn 240.000, **Then** không tự hoàn hay trừ 10.000; giữ hai số tiền gốc và chuyển tài chính đối soát. Có thể báo khách đã ghi nhận việc nhận giữ một áo theo biên nhận, kho đang kiểm tra và hồ sơ cấp phép/tiền đang được người phụ trách đối chiếu; không hứa kết quả chưa được duyệt.

Bộ bằng chứng tối thiểu gồm phiên bản 1/2 và lịch sử thay đổi, bản tải 08:00, biên nhận 10:00, EV-930-01, K-93, vận đơn/lần lấy liên quan, xác nhận kho 11:00, dấu nhận tin 11:10, bảng kê COD và hồ sơ xử lý xung đột có chủ trách nhiệm. Giữ đồng thời sự thật vật lý và quyết định cấp phép là cần thiết vì “đã hủy” không làm mất hàng đã nhận giữ.

</details>

## Câu hỏi tự kiểm tra

1. Mã RMA hợp lệ tự nó chứng minh được điều gì, và chưa chứng minh được điều gì?
2. Vì sao một lần giao thất bại không đủ làm cơ sở mở luồng khách trả hàng sau nhận?
3. Khi nào hai lần quét cùng mã kiện là hai sự kiện nghiệp vụ hợp lệ thay vì trùng truyền tải?
4. Vì sao chuyển một đơn vị từ H sang B khi kết thúc không làm tăng lượng còn có thể cấp phép?
5. Nếu lời khai “giao sai màu” mâu thuẫn nhật ký đóng gói, hồ sơ nên giữ những lớp thông tin nào trước khi quy trách nhiệm?
6. Vì sao cần định nghĩa sự kiện phải xảy ra trước hạn RMA thay vì chỉ ghi “có hạn bảy ngày”?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. RMA cho biết hồ sơ đang cho phép nhận lại phạm vi nào theo phiên bản/hiệu lực tương ứng. Nó chưa chứng minh đã lấy, kho kiểm đếm đúng, lỗi thuộc ai hay được hoàn tiền vì các kết luận đó cần sự kiện và quyết định khác.
2. Lần giao thất bại chưa chứng minh khách giữ hàng. Cần xét luồng giao lại/chuyển hoàn hoặc đối chiếu giao nhận, không lấy số đặt hoặc vận đơn tồn tại làm lượng khách có thể trả.
3. Quét khi nhận từ khách và quét khi bàn giao vào kho có hành động, điểm trách nhiệm và bằng chứng riêng nên đều hợp lệ. Chỉ cùng sự kiện nguồn được gửi lại mới không có tác động lượng mới; mã kiện không thể thay mã sự kiện.
4. Vì B tăng một đồng thời H giảm một nên tổng B + H không đổi. Nếu chỉ giảm H mà chưa ghi nhận lượng đã kết thúc tương ứng, hệ thống tạo ra khả dụng giả cho cùng món hàng.
5. Giữ lời khai gốc, dữ liệu đặt/đóng gói, bằng chứng bổ sung và kết luận tạm thời riêng. Nhận lại để kiểm tra không có nghĩa đã xác nhận kho giao sai; cách tách này tránh làm sai trách nhiệm và số liệu chất lượng.
6. Đặt lịch, bàn giao và kho nhận là các mốc khác nhau. Định nghĩa rõ mốc, múi giờ và tuyến gia hạn giúp xử lý công bằng trường hợp đã bàn giao đúng hạn nhưng về kho muộn mà không xóa trách nhiệm đang giữ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng yêu cầu tham chiếu đúng chủ hàng, đơn, biến thể và lượng giao được công nhận qua POD/lần giao.
- [ ] Tính D - B - H theo dòng, xác nhận B/H không trùng nhau và hai kênh đồng thời không giữ vượt lượng.
- [ ] Tách được RMA, kiện, vận đơn chiều về và lần lấy; nhãn thay thế không tạo thêm quyền trả.
- [ ] RMA ghi rõ phiên bản, điểm đến, sự kiện phải hoàn thành trước hạn, múi giờ và thẩm quyền gia hạn/hủy.
- [ ] Chấp thuận một phần, lấy một phần và phần còn lại đều có lượng, lý do và người xử lý cụ thể.
- [ ] Sự kiện gửi lại không tác động lượng lần hai; cùng mã sự kiện khác nội dung được đưa ra đối chiếu.
- [ ] Sự kiện muộn giữ cả thời điểm xảy ra và thời điểm nhận, không tự lùi thực tế hay dựng bằng chứng thiếu.
- [ ] Quy trình ngoại tuyến quy định dữ liệu được dùng, biên nhận, phạm vi ủy quyền và xử lý xung đột sau đồng bộ.
- [ ] Nhận kiện kín không xác nhận đã kiểm đếm dòng; sai SKU, thiếu/dư hoặc hàng chưa khớp có hồ sơ riêng.
- [ ] Hủy/giải phóng lượng không xóa trách nhiệm với hàng đã giữ; bản điều chỉnh truy được lý do và người quyết định.
- [ ] Hồ sơ COD giữ nguyên số phải thu, khai thu và chênh lệch; kết quả RMA không tự sinh hoàn tiền hay bù trừ.
- [ ] Quyền truy cập bằng chứng và thông tin liên hệ chỉ dành cho vai trò cần dùng; mọi hồ sơ còn mở có người nhận trách nhiệm.

## Ghi nhớ

**Điểm chốt:** tiếp nhận tốt không chỉ tạo được mã RMA. Hồ sơ phải khóa được phạm vi nhận lại, nối được hàng với bằng chứng bàn giao, giữ đúng số lượng qua các ngoại lệ và chuyển trách nhiệm rõ ràng sang vận chuyển, kho và tài chính mà không kết luận vượt quá dữ kiện.

## Tài liệu tham khảo

- [Microsoft Learn — Dynamics 365 Supply Chain Management, mục Sales returns](https://learn.microsoft.com/): Tra cứu khái niệm lệnh trả hàng, tham chiếu đơn gốc, tiếp nhận và xử lý hàng trả; tìm đúng mục theo tên tài liệu trên cổng chính thức. Tên và trạng thái cụ thể của sản phẩm không thay thế chính sách chủ hàng.
- [Oracle Help Center — Oracle Fusion Cloud SCM, Using Order Management, mục Return Orders](https://docs.oracle.com/): Tra cứu phạm vi dòng trả, liên kết giao dịch nguồn và các bước xử lý trả hàng trong hệ thống quản lý đơn; đối chiếu phiên bản sản phẩm trước khi áp dụng.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện quan sát và chia sẻ dữ liệu truy vết, thời điểm sự kiện cùng bối cảnh nghiệp vụ; dùng làm căn cứ thiết kế nhật ký bàn giao, không coi sự kiện quét là quyết định thương mại cho phép hoàn tiền.
