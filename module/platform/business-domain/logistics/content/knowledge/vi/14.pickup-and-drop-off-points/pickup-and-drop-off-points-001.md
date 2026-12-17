# Tiếp nhận hàng khách mang đến bưu cục hoặc điểm gửi

> **Trọng tâm bài học:** Phân tích lần khách bàn giao hàng tại điểm gửi theo từng kiện thực tế, từ quyền tiếp nhận, điều kiện tài chính đến xác nhận với khách. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm giữ hàng khi có căn cứ bàn giao hợp lệ; mã vận đơn, lần quét và số tiền COD dự kiến không tự chứng minh đã nhận đủ hàng hay đã thu tiền.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, giao dịch tiếp nhận và lần giao tại đích trong cùng một chuỗi vận chuyển.
- Thiết kế điều kiện tiếp nhận theo quyền của điểm, tập kiện hiện diện, kết quả kiểm tra và sự chấp thuận của người gửi.
- Lập bộ hồ sơ xác nhận nhận đủ hoặc nhận một phần, thể hiện đúng bên giữ từng kiện và các khoản phí, COD riêng biệt.
- Xác định quy tắc xử lý quét trùng, mất phản hồi và sự kiện đến sai thứ tự mà không nhân đôi bàn giao hoặc hồi quy tồn điểm.
- Tính tồn theo kiện và kiểm chứng tiêu chí nghiệm thu bằng nhật ký quét, xác nhận tiếp nhận, POD và bảng kê COD.

## Phạm vi bài học

Khách đến quầy, đặt ba thùng hàng xuống và đưa một mã đơn trên điện thoại. Nhân viên quét mã thành công chưa có nghĩa là đơn vị vận chuyển đã nhận đủ ba thùng. Mã có thể chỉ là yêu cầu gửi hàng; một thùng chưa được đóng gói phù hợp; điểm gửi có thể chỉ nhận loại dịch vụ đã thanh toán trước. Nếu hệ thống lập tức hiển thị “Đã nhận hàng”, khách và nhân viên có thể đang hiểu khác nhau về số hàng đã bàn giao, tiền phải trả và bên chịu trách nhiệm.

Bài học tập trung vào nghiệp vụ tiếp nhận **hàng thông thường, không nguy hiểm** do khách mang đến bưu cục hoặc điểm gửi. Mục tiêu là xác định được: điểm nào được quyền nhận loại giao dịch nào, chính xác kiện nào đã đổi bên giữ, điều kiện nào làm phát sinh xác nhận nhận hàng, dữ liệu và chứng cứ nào phải lưu, cùng cách xử lý tiếp nhận một phần hoặc sự cố quét mã. Nội dung không thay thế quy định cụ thể của từng đơn vị vận chuyển. Các mã, mức phí, thời hạn và chính sách trong tình huống là giả định học tập.

Tiếp nhận tại quầy kết thúc khi từng kiện có kết quả rõ ràng và khách nhận được xác nhận phù hợp. Chia chọn, trung chuyển, phát hàng và quyết toán COD là những khâu tiếp theo; bài chỉ xét chúng ở mức cần thiết để dữ liệu tiếp nhận không làm sai chuỗi bàn giao sau này.

## 1. Tiếp nhận là một giao dịch bàn giao, không chỉ là thao tác nhập đơn

### 1.1. Các mốc dễ bị đánh đồng

Một lượt khách đến quầy có thể đi qua nhiều mốc độc lập:

1. **Có dữ liệu yêu cầu gửi:** đơn được tạo trước hoặc nhân viên đang nhập tại quầy.
2. **Có mặt tại điểm:** khách và hàng đã đến, có thể đang chờ đến lượt.
3. **Đã kiểm tra điều kiện:** xác định dịch vụ, địa chỉ, đóng gói, số kiện, cân đo và báo phí theo phạm vi điểm được phép làm.
4. **Đã nhận giữ hàng:** bên nhận có thẩm quyền xác nhận giữ những kiện cụ thể theo điều kiện đã thống nhất.
5. **Đã hoàn tất thủ tục giao dịch:** chứng từ được phát hành, tiền phí được ghi nhận đúng trạng thái, các điều kiện còn treo được thể hiện.
6. **Đã bàn giao ra khỏi điểm:** một người hoặc đơn vị tiếp theo nhận thực tế danh sách kiện.

Không nên ép toàn bộ các mốc vào một trạng thái duy nhất. Chẳng hạn, điểm gửi nhận giữ tạm một kiện để chờ xác minh nhãn theo chính sách đã công bố. Khi ấy hàng không còn ở khách, nhưng chưa được xác nhận vào luồng vận chuyển thông thường. Nếu chính sách không cho phép nhận giữ tạm, nhân viên phải trả hàng hoặc chưa nhận, thay vì cất hàng rồi để hệ thống thể hiện “Khách đang giữ”.

**Câu hỏi quyết định khi thiết kế:** sau từng thao tác, ai đang giữ kiện, đã được quyền làm gì với kiện và người gửi đang được hứa điều gì?

### 1.2. Bốn đối tượng nghiệp vụ cần giữ riêng

| Đối tượng | Ý nghĩa tại quầy | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu nghiệp vụ từ bên gửi; có thể được chia thành nhiều đợt gửi | Một đơn không đồng nghĩa một thùng hoặc một vận đơn |
| Kiện hàng | Đơn vị vật lý được nhận, dán hoặc gắn định danh và theo dõi bàn giao | Một lượt quét mã đơn không chứng minh tất cả kiện đã có mặt |
| Vận đơn | Hồ sơ vận chuyển liên kết bên gửi, bên nhận, dịch vụ, tập kiện và điều kiện tài chính đã chấp thuận | Có số vận đơn không đồng nghĩa hàng đã được nhận giữ |
| Lần giao | Một lần thực hiện giao đến người nhận ở khâu phát; có mã, kết quả và bằng chứng riêng | Một lần tiếp nhận tại điểm gửi không phải một lần giao thành công đến người nhận |

Ngoài bốn đối tượng trên, cần một **giao dịch tiếp nhận tại điểm**. Đây là hồ sơ gắn người thao tác, điểm, ca, tập kiện đã kiểm tra, tập kiện nhận thực tế, các khoản phí và xác nhận với người gửi. Nó có thể tham chiếu một hoặc nhiều vận đơn, nhưng không thay thế vận đơn.

Ví dụ: đơn `DH-271` có ba kiện. Hai kiện được tiếp nhận thành vận đơn `VD-271-A`; kiện còn lại khách mang về. Một giao dịch quầy ghi đủ ba kết quả nhưng chỉ hai kiện tham gia bàn giao. Đơn hàng chưa gửi hết không được hiển thị thành “Đã nhận đủ hàng” chỉ vì `VD-271-A` đã được nhận.

### 1.3. Ba sự thật phải khớp

- **Sự thật vật lý:** trên quầy, trong khu chờ và trong khu đã nhận có đúng những kiện nào?
- **Sự thật hồ sơ:** vận đơn và giao dịch tiếp nhận mô tả đúng tập kiện cùng điều kiện đã chấp thuận hay chưa?
- **Sự thật xác nhận:** người gửi đã được thông báo và có thể chứng minh điều gì về lần bàn giao?

Một giao dịch chỉ “đẹp trên màn hình” nhưng không khớp hai sự thật còn lại là chưa hoàn tất an toàn. Vì vậy, tiêu chí nghiệm thu phải kiểm tra cả ba, không chỉ kiểm tra một thông báo thành công.

## 2. Điểm tiếp nhận được phép làm gì?

Bưu cục có nhân viên của đơn vị vận chuyển và điểm gửi do đối tác vận hành có thể có quyền khác nhau. Không suy từ biển hiệu hoặc vị trí trên bản đồ rằng điểm nào cũng được nhận mọi loại vận đơn, thu mọi khoản tiền, sửa mọi thông tin hoặc giải quyết mọi yêu cầu hoàn hàng.

### 2.1. Ma trận năng lực cần xác định

| Chiều kiểm tra | Câu hỏi nghiệp vụ cần trả lời | Tác động nếu không đáp ứng |
|---|---|---|
| Đơn vị và dịch vụ | Điểm có thuộc mạng nhận của vận đơn này? Có nhận dịch vụ đã chọn không? | Chưa nhận vào luồng vận chuyển; giải thích hoặc hướng dẫn lựa chọn hợp lệ |
| Cách tạo yêu cầu | Chỉ nhận nhãn tạo sẵn hay được tạo vận đơn tại quầy? | Không tự tạo thay nếu điểm không có quyền |
| Phạm vi hàng | Có phù hợp giới hạn kích thước, khối lượng, đóng gói và nội dung được nhận tại điểm? | Yêu cầu khắc phục hoặc từ chối với lý do cụ thể |
| Công cụ kiểm tra | Điểm có thể cân, đo, in nhãn, xác minh mã theo quy trình không? | Chọn luồng ngoại lệ được duyệt, không giả định đã kiểm tra |
| Tiền | Có thu phí gửi, nhận COD cho luồng được phép hay chỉ nhận hàng đã trả phí? | Không để thao tác nhận hàng âm thầm tạo khoản thu ngoài thẩm quyền |
| Nhận giữ và bảo quản | Có khu giữ hàng, giới hạn tồn và cơ chế bàn giao trong ca không? | Tạm ngừng nhận hoặc nhận theo giới hạn đã công bố |
| Sự cố kết nối | Có được nhận ngoại tuyến? Ai được quyết định và phát chứng từ nào? | Nếu không có phương án được duyệt thì chưa nhận, không cất hàng không dấu vết |

Khả năng phục vụ phải được xét theo **điểm, thời điểm và loại giao dịch**. Điểm vẫn mở cửa nhưng chuyến xuất cuối đã rời không nhất thiết phải từ chối hàng; cũng không được hứa hàng đi chuyến đó. Quy tắc nhận sau giờ chốt và lời hứa thời gian vận chuyển cần tách khỏi giờ mở cửa.

### 2.2. Hai luồng khách hàng chính

**Luồng có vận đơn hoặc nhãn sẵn:** tra cứu hồ sơ có hiệu lực, đối chiếu người gửi hoặc quyền bàn giao nếu chính sách yêu cầu, xác định mã nào đại diện cho kiện nào, kiểm tra trạng thái hiện tại và những thông tin được phép sửa. Việc quét nhãn phải kiểm tra cả vận đơn đã hủy, nhãn bị thay thế, kiện đã nhận ở điểm khác hoặc kiện đang thuộc giao dịch chưa rõ kết quả.

**Luồng tạo mới tại quầy:** thu thập thông tin cần thiết, xác định dịch vụ, tạo tập kiện, cân đo, báo phí, chốt người trả và COD nếu có. Chỉ in nhãn sau khi biết hồ sơ nào là bản có hiệu lực. Nếu in thử hoặc in lại, phải phân biệt bản nhãn được dùng với nhãn lỗi để không tạo nhiều định danh cho cùng một kiện.

Hai luồng có thể dùng chung bước nhận giữ vật lý nhưng không nhất thiết dùng cùng điều kiện tài chính. Ví dụ, điểm chỉ nhận nhãn đã trả phí không được coi khách đồng ý trả tiền tại quầy là đủ để mở một dịch vụ mới.

## 3. Thông tin và chứng cứ của một lần tiếp nhận

### 3.1. Dữ liệu đủ để ra quyết định

Không cần sao chép mọi dữ liệu bán hàng vào quầy. Cần biết những dữ kiện ảnh hưởng trực tiếp đến tiếp nhận, chuyển hàng, liên hệ và đối soát.

| Nhóm | Dữ liệu điển hình | Điều cần kiểm soát |
|---|---|---|
| Giao dịch quầy | Mã giao dịch, điểm, ca, nhân viên, thời điểm bắt đầu và kết quả | Truy ra đúng lần nhận, không chỉ tra được số vận đơn |
| Chủ thể | Bên gửi, người mang hàng, bên nhận và thông tin liên hệ cần thiết | Phân biệt người đặt yêu cầu với người thực tế bàn giao; không thu thập dư giấy tờ |
| Vận chuyển | Mã đơn tham chiếu, vận đơn, dịch vụ, địa chỉ và phiên bản hồ sơ | Hạn chế sửa thông tin sau khi đã chốt nhận; sửa phải có dấu vết |
| Kiện | Mã kiện, số thứ tự trong tập kiện, khối lượng và kích thước theo yêu cầu dịch vụ, mô tả hàng | Một kiện vật lý chỉ có một định danh có hiệu lực trong cùng luồng |
| Kiểm tra | Tình trạng ngoài bao bì, kết quả kiểm tra trong phạm vi được phép, lỗi và cách xử lý | Không ghi “nguyên vẹn bên trong” nếu chỉ kiểm tra bên ngoài |
| Tài chính | Phí đã báo, người trả, số phải thu tại quầy, số thực thu, phương thức và trạng thái thanh toán; COD tách riêng | Không cộng COD vào tiền quầy khi chưa phát sinh thu COD |
| Bàn giao | Danh sách kiện nhận, người giao, người nhận, thời điểm, điều kiện hoặc bảo lưu | Kết quả phải khớp danh sách vật lý và nội dung xác nhận với khách |
| Ngoại lệ | Lý do chưa nhận hoặc từ chối, người duyệt, trạng thái giữ hàng và bước tiếp theo | Không để một kiện nằm tại điểm mà không có chủ thể chịu trách nhiệm |

Mô tả tình trạng nên quan sát được: “mép thùng bên phải rách khoảng 4 cm, chưa nhận” rõ hơn “hàng xấu”. Nếu kiện đã được chấp thuận nhận với ghi chú ngoài bao bì, ghi chú đó không tự động trở thành miễn trừ mọi trách nhiệm về sau. Trách nhiệm cụ thể tuân theo điều kiện dịch vụ và thỏa thuận áp dụng; bài học không đặt một quy tắc trách nhiệm chung cho mọi đơn vị.

### 3.2. Một mã quét không đủ nếu không biết nó đại diện cho cái gì

Mã trên điện thoại có thể là mã đặt gửi, mã vận đơn tổng hoặc mã kiện. Trước khi thiết kế “quét để nhận”, phải xác định:

- Mã tìm ra hồ sơ hay đồng thời yêu cầu ghi nhận bàn giao?
- Nếu vận đơn có nhiều kiện, nhân viên phải xác nhận từng kiện bằng cách nào?
- Một mã được in lại có trỏ về cùng kiện không?
- Khi mã không đọc được, quyền nhập tay và cách xác minh thay thế là gì?
- Hệ thống phản hồi số kiện đã có mặt hay số kiện dự kiến trong hồ sơ?

Nếu vận đơn ghi bốn kiện nhưng chỉ có ba kiện được đặt lên quầy, quét mã vận đơn tổng phải đưa ra yêu cầu kiểm đếm hoặc tập kiện để xác nhận. Nó không được tự ghi nhận bốn kiện chỉ vì hồ sơ có số lượng bốn.

### 3.3. Xác nhận tiếp nhận không phải POD ở đích

Xác nhận tại điểm gửi là bằng chứng cho lần người gửi bàn giao hàng vào mạng vận chuyển hoặc vào chế độ nhận giữ đã thỏa thuận. **Bằng chứng giao hàng tại đích (POD)** gắn với việc phát cho người nhận ở một lần giao sau đó. Hai bằng chứng có mục đích, chủ thể và thời điểm khác nhau.

Xác nhận tiếp nhận cần thể hiện được tối thiểu:

- Đúng điểm và thời điểm tiếp nhận theo quy tắc đang áp dụng.
- Mã giao dịch, vận đơn và danh sách hoặc cách nhận diện đầy đủ các kiện đã nhận.
- Kết quả: nhận đủ, nhận một phần, nhận giữ chờ xử lý hay chưa nhận; tránh từ ngữ nhập nhằng.
- Phí tại quầy, trạng thái đã thanh toán hoặc còn phải trả và COD theo hồ sơ đã chốt, trình bày riêng.
- Những điều kiện hoặc bất thường được ghi nhận và kênh tra cứu, phản ánh phù hợp.

Một bản nháp nhãn, ảnh khách đứng cạnh thùng hoặc thông báo “Đã quét” không tự thay thế toàn bộ các nội dung đó. Không yêu cầu ảnh giấy tờ hay ảnh khuôn mặt như một mặc định nếu chúng không cần cho mục đích và quy trình đã được xác định.

## 4. Luồng tiếp nhận từ lúc khách đến đến lúc đóng giao dịch

### 4.1. Chuỗi xử lý chuẩn

| Bước | Công việc tại điểm | Kết quả phải có trước khi chuyển bước |
|---|---|---|
| 1. Nhận yêu cầu | Xác định gửi mới hay có nhãn; số kiện khách khai; loại dịch vụ | Đúng luồng, đúng phạm vi quyền của điểm |
| 2. Đối chiếu hồ sơ | Tra mã có hiệu lực hoặc tạo yêu cầu; xác định người gửi, người nhận, địa chỉ | Hồ sơ đủ dữ liệu, không nhầm đơn hoặc dùng nhãn đã hủy |
| 3. Kiểm tra hàng | Đếm kiện, xem tình trạng, kiểm tra theo phạm vi được phép, cân đo | Mỗi kiện có kết quả riêng, biết kiện nào chưa đạt |
| 4. Chốt điều kiện | Xác nhận dịch vụ, tập kiện, giá và người trả, COD, phương án cho phần không nhận | Người gửi đồng ý đúng phương án có thể thực hiện |
| 5. Gắn định danh | In hoặc đối chiếu nhãn; kiểm tra nhãn gắn đúng từng kiện | Không có kiện không nhãn, nhãn trùng hoặc nhãn của kiện khác |
| 6. Thu phí nếu có | Ghi nhận số phải thu, thực thu và kết quả phương thức thanh toán | Không dùng “đã bấm thanh toán” thay cho kết quả đã được xác nhận |
| 7. Xác nhận nhận giữ | Chốt các kiện thực nhận, người giao nhận và điều kiện | Biết thời điểm và tập kiện chuyển bên giữ; xử lý rõ ngoại lệ nếu bước khác chưa xong |
| 8. Trả xác nhận | Cho khách kiểm tra kết quả và nhận chứng từ hoặc kênh tra cứu | Khách biết kiện nào đã được nhận và kiện nào còn ở mình |
| 9. Đưa vào khu đã nhận | Phân khu, lưu vị trí, chờ bàn giao tiếp | Tồn tại điểm khớp hồ sơ và không lẫn với hàng chưa nhận |

Thứ tự chi tiết giữa thu phí và nhận giữ có thể khác theo chính sách. Điều bất biến là không để trách nhiệm vật lý biến mất giữa các bước. Nếu khách đã rời mà thanh toán còn chờ, hệ thống phải thể hiện rõ “điểm đang giữ hàng, thanh toán chờ xử lý” theo luồng được duyệt, không được xóa giao dịch vì chưa thu được tiền.

### 4.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Khách mang hàng đến"] --> B["Xác định luồng và quyền của điểm"]
    B --> C{"Điểm được tiếp nhận?"}
    C -->|Không| D[Giải thích lý do; chưa nhận giữ]
    C -->|Có| E[Tra hoặc tạo hồ sơ có hiệu lực]
    E --> F["Đếm và kiểm tra từng kiện"]
    F --> G{"Tất cả kiện đạt?"}
    G -->|Có| H[Chốt tập kiện và điều kiện]
    G -->|Không| I[Phân loại kiện đạt và chưa đạt]
    I --> J{"Được nhận một phần và khách đồng ý?"}
    J -->|Không| K[Khắc phục hoặc chưa nhận; ghi kết quả]
    J -->|Có| H
    H --> L["Đối chiếu nhãn và khoản phí"]
    L --> M{"Đủ điều kiện chốt nhận?"}
    M -->|Không| N[Chờ xử lý theo chính sách; xác định bên giữ]
    M -->|Có| O[Xác nhận từng kiện thực nhận]
    O --> P["Phát xác nhận đúng tập kiện"]
    P --> Q["Chuyển khu đã nhận và ghi tồn"]
    Q --> R["Đối chiếu và bàn giao chuyến sau"]
```

Nút “chờ xử lý” không phải một bãi chứa vô thời hạn. Mỗi lý do cần người chịu trách nhiệm, giới hạn chờ và kết quả hết hạn: tiếp tục nhận, trả lại khách hoặc chuyển cấp xử lý. Chỉ chuyển sang nhánh khác khi có đủ điều kiện và dấu vết.

## 5. Nhận đủ, nhận một phần, chưa nhận và nhận giữ tạm

### 5.1. Không dùng một cờ thành công cho mọi kiện

Có thể mô hình hóa kết quả từng kiện trước, rồi tính kết quả giao dịch từ danh sách đó.

| Kết quả của kiện tại quầy | Bên giữ sau thao tác | Điều kiện quan trọng |
|---|---|---|
| Chưa nhận | Khách, nếu hàng được trả hoặc chưa bàn giao | Không phát xác nhận đã tiếp nhận vận chuyển |
| Đang kiểm tra | Phải ghi rõ khách hay điểm đang giữ trong quá trình xử lý | Chưa được suy ra đã nhập mạng |
| Nhận giữ chờ xử lý | Điểm | Chỉ có nếu được phép, có xác nhận giữ tạm và bước xử lý tiếp |
| Đã tiếp nhận | Điểm | Có quyền nhận, định danh và điều kiện đã chốt, sự kiện bàn giao hợp lệ |
| Đã trả lại người gửi tại quầy | Khách | Có xác nhận trả sau khi điểm từng nhận giữ; không đơn thuần xóa sự kiện cũ |

“Đã từ chối” là kết quả quyết định dịch vụ; “đang ở khách” là tình trạng bên giữ. Chúng liên quan nhưng không đồng nhất: nhân viên có thể đã quyết định từ chối trong khi kiện vẫn nằm ở khu kiểm tra. Công việc chưa khép lại cho đến khi xử lý việc trả hoặc giữ có căn cứ.

### 5.2. Điều kiện nhận một phần

Nhận một phần không chỉ là bỏ chọn một dòng trong màn hình. Phải trả lời được:

1. Hợp đồng hoặc dịch vụ cho phép tách tập kiện không?
2. Hệ thống nguồn có thể phân biệt phần đã gửi và chưa gửi không?
3. Vận đơn hiện tại được sửa trước nhận hay cần tách vận đơn mới?
4. Nội dung, phí, ưu đãi và COD thay đổi thế nào cho phần được nhận?
5. Người gửi đã đồng ý kết quả mới chưa?
6. Kiện không nhận đang ở đâu và nhãn đã tạo của nó được xử lý thế nào?

Nếu không thể chia COD hoặc không được tách dịch vụ, không được tự nhận hai trong ba kiện rồi vẫn giữ toàn bộ số thu hộ như cũ. Phương án có thể là chờ đủ, tạo các lô vận chuyển mới sau khi được chấp thuận hoặc chưa nhận toàn bộ. Không có một đáp án áp dụng chung cho mọi nhà vận chuyển.

### 5.3. Khi khách đổi ý

- **Trước khi nhận giữ:** hủy yêu cầu nháp và hoàn nguyên phí nếu có theo luồng phù hợp; không tạo lịch sử vận chuyển giả.
- **Sau khi nhận giữ nhưng kiện còn tại điểm:** cần giao dịch trả tại quầy có quyền phê duyệt và xác nhận người nhận lại hàng; giữ nguyên lịch sử nhận rồi trả.
- **Sau khi bàn giao ra khỏi điểm:** không cho nhân viên tại quầy chỉ bấm “hủy nhận” để làm kiện biến mất khỏi hành trình. Chuyển sang yêu cầu chặn hoặc hoàn theo thẩm quyền, chưa hứa chắc sẽ lấy hàng lại ngay.

Xóa nhãn trên màn hình không trả được một kiện vật lý. Tương tự, hoàn tiền cước không chứng minh đã trả lại hàng.

## 6. Nhật ký quét mã và quy tắc chuyển trạng thái

### 6.1. Một sự kiện cần nói đủ điều gì?

Nhật ký dùng để phân biệt sự kiện thực với một lần gửi lại dữ liệu. Các trường sau là mô hình tham khảo, không phải yêu cầu áp dụng một định dạng kỹ thuật cụ thể:

| Trường | Vai trò nghiệp vụ |
|---|---|
| Mã sự kiện | Nhận diện một việc đã xảy ra; dùng lại khi gửi lại cùng việc |
| Mã giao dịch tiếp nhận | Gom các kiện trong cùng lần làm việc tại quầy |
| Mã kiện và vận đơn | Chỉ rõ đối tượng vật lý và hồ sơ vận chuyển |
| Loại sự kiện | Kiểm tra, nhận giữ, trả tại quầy, bàn giao ra chuyến hoặc điều chỉnh |
| Điểm, nhân viên, thiết bị hoặc phiên thao tác | Xác định nguồn và thẩm quyền ghi nhận |
| Thời điểm nghiệp vụ và thời điểm hệ thống nhận | Phân biệt lúc xảy ra với lúc dữ liệu đến máy chủ |
| Bên giao, bên nhận và kết quả | Cho biết trách nhiệm được chuyển như thế nào |
| Phiên bản hồ sơ hoặc tham chiếu bị thay thế | Tránh ghi nhận trên một nhãn hoặc tập kiện đã hết hiệu lực |
| Tham chiếu chứng cứ và lý do ngoại lệ | Cho phép kiểm tra lại mà không nhồi mọi chứng cứ vào chuỗi trạng thái |

Không phải mọi trường đều do nhân viên nhập tay. Quan trọng là dữ liệu phục vụ truy vết và quyết định, không biến quầy thành nơi điền biểu mẫu không cần thiết.

### 6.2. Quét trùng có ít nhất ba nghĩa

**Gửi lại cùng sự kiện:** máy mất phản hồi nên gửi lại sự kiện `EV-R01` cho kiện `K-271-01`. Hệ thống trả lại kết quả đã ghi trước đó; không tăng số kiện, không phát sinh phí thứ hai, không tạo thêm bàn giao.

**Quét lại cùng kiện để kiểm tra:** một nhân viên quét mã ở màn hình tra cứu. Đây có thể chỉ là truy vấn hoặc một dấu vết kiểm tra, không phải lần nhận mới.

**Nhận trùng có xung đột:** cùng mã kiện được điểm khác hoặc giao dịch khác xác nhận nhận, hoặc có hai kiện vật lý mang cùng nhãn. Đây không còn là lỗi gửi lại thông thường. Cần chặn kết luận tự động, giữ dấu vết cả hai nguồn và xác minh kiện thật. Không chọn ngẫu nhiên sự kiện đến sau làm sự thật.

Vì vậy, quy tắc chống trùng phải xét **mã sự kiện, mã kiện, loại nghiệp vụ và giao dịch**, không chỉ xét “hai lần quét cách nhau dưới vài giây”.

### 6.3. Dữ liệu đến sai thứ tự

Giả sử kiện được nhận ở quầy, sau đó bàn giao cho chuyến trung chuyển. Do một thiết bị chậm đồng bộ, sự kiện nhận tại quầy đến máy chủ sau sự kiện xuất điểm. Nếu cập nhật theo thông báo đến cuối, kiện có thể bị kéo ngược từ “đang trung chuyển” về “tại điểm gửi”.

Cách phân tích đúng là:

- Giữ cả thời điểm xảy ra và thời điểm hệ thống nhận, cùng nguồn ghi nhận.
- Xác định sự kiện nhận muộn có bổ sung được chuỗi bàn giao hay mâu thuẫn với nó.
- Nếu chuỗi được chứng minh hợp lệ, bổ sung sự kiện vào lịch sử mà không hồi quy vị trí hiện tại.
- Nếu chưa đủ căn cứ, đưa vào đối chiếu; không tự sửa giờ hoặc lặng lẽ bỏ sự kiện.

Trạng thái hiển thị phải được suy ra từ chuỗi sự kiện hợp lệ và quy tắc ưu tiên nghiệp vụ, không đơn thuần lấy nội dung của bản ghi mới nhận nhất. Thời gian trên thiết bị cũng có thể sai; dấu thời gian một mình không giải quyết mọi mâu thuẫn.

### 6.4. Mất kết nối và kết quả chưa rõ

Có hai tình huống khác nhau:

1. **Chưa gửi được xác nhận:** thiết bị biết sự kiện chưa đến hệ thống trung tâm.
2. **Đã gửi nhưng mất phản hồi:** máy chủ có thể đã ghi nhận, thiết bị chưa biết kết quả.

Trong tình huống thứ hai, tạo một giao dịch mới ngay có thể gây nhận trùng. Trước hết phải tra hoặc gửi lại bằng cùng định danh sự kiện theo phương án được thiết kế.

Nếu được phép nhận ngoại tuyến, phương án nghiệp vụ cần quy định trước: nhân viên nào được làm, giới hạn loại hàng và dịch vụ, cách cấp mã không trùng, xác nhận đưa cho khách, danh sách hàng đang giữ, việc giữ hoặc bàn giao hàng trước khi đồng bộ, người xử lý xung đột và thời điểm phải kiểm lại. Nhãn hoặc chứng từ cần cho khách hiểu đúng trạng thái đã xác nhận được, không giả làm xác nhận trực tuyến của trung tâm.

Nếu không được phép nhận ngoại tuyến, giải pháp không phải “cứ để hàng ở đây rồi tính”. Điểm phải thông báo chưa thể hoàn tất nhận hoặc thực hiện một cơ chế nhận giữ khác đã được duyệt. Trong mọi trường hợp, việc mất mạng không làm mất nghĩa vụ ghi rõ ai đang giữ hàng.

## 7. Phí gửi, tiền tại quầy và COD

### 7.1. Ba khoản phải tách

- **Phí gửi được chốt:** chi phí dịch vụ vận chuyển theo tập kiện và điều kiện đã thống nhất. Người trả có thể là người gửi, người nhận hoặc tài khoản hợp đồng tùy dịch vụ.
- **Tiền thực thu tại quầy:** số tiền thực tế điểm đã nhận trong giao dịch này, kèm phương thức, trạng thái và chứng từ.
- **COD dự kiến thu ở người nhận:** nghĩa vụ thu hộ của các lần phát sau; chưa phải tiền điểm gửi đã thu.

Ví dụ phí gửi 42.000 đồng do người gửi trả, COD 600.000 đồng thu ở người nhận. Nếu khách đã trả đủ phí, tiền quầy ghi nhận là 42.000 đồng, không phải 642.000 đồng. Màn hình có thể hiển thị cả hai khoản để kiểm tra nhưng phải có nhãn và mục đích riêng.

Đơn có người nhận trả cước cần phân biệt cước phải thu ở đích với tiền hàng thu hộ. Không mặc định hai khoản được gộp vào một số COD, cũng không thu lại một khoản đã được thanh toán. Cấu trúc khoản phải thu phụ thuộc điều kiện dịch vụ đã chọn và phải truyền rõ cho khâu phát.

### 7.2. Đổi tập kiện làm thay đổi điều kiện tiền

Khi thiếu một kiện, biểu phí có thể thay đổi theo khối lượng, số kiện, dịch vụ hoặc cơ sở tính được áp dụng. Không thể luôn lấy tổng phí cũ chia đều theo số kiện. COD cũng không tự giảm theo tỷ lệ khối lượng.

Trước khi nhận một phần, cần chốt lại:

- Tập kiện và hàng hóa được vận chuyển trong đợt này.
- Phí được tính lại và người chấp thuận mức mới.
- Số COD hợp lệ cho phần được gửi; nếu cho phép giao một phần tại đích thì có cần phân bổ COD tới từng phần không.
- Phần còn lại sẽ được gửi sau, hủy hay xử lý ngoài giao dịch hiện tại.
- Cách vô hiệu hóa nhãn hoặc yêu cầu cũ để tránh nhận lại sai tập kiện.

Chênh lệch giữa báo phí và tiền thực thu phải có kết quả: còn nợ, thu bổ sung, hoàn lại hoặc giao dịch không tiếp tục theo chính sách. Không sửa số phải thu cho bằng số tiền đang có chỉ để đóng quầy.

### 7.3. Từ dữ liệu quầy đến đối soát sau phát

Đầu vào tại quầy phải đủ để sau này đối chiếu **nghĩa vụ thu theo hồ sơ đã chốt**, **kết quả từng lần giao và POD**, **số nhân viên giao khai đã thu**, cùng **số thực nộp và bảng kê COD**.

Nếu POD xác nhận giao một phần, chỉ được suy ra khoản phải thu theo quy tắc đã phê duyệt cho phần đó. Nếu dịch vụ không cho giao một phần, không được tự nghĩ ra phân bổ ngay tại thời điểm giao. Nếu bảng kê thiếu tiền so với số đã khai thu, tạo sai lệch tài chính cần xác minh; không đổi trạng thái giao thành công thành thất bại để làm mất khoản chênh.

Quầy nhận hàng không cần thực hiện thay toàn bộ đối soát COD, nhưng phải truyền được số COD và lịch sử thay đổi có căn cứ. Một giá trị sai lúc tiếp nhận có thể khiến nhân viên phát thu sai mà vẫn tưởng mình làm đúng.

## 8. Bàn giao khỏi điểm và khép vòng tiếp nhận

Nhận hàng vào điểm không có nghĩa hàng đã rời điểm. Sau khi khách rời, trách nhiệm quản lý tồn của điểm vẫn tiếp tục cho đến một lần bàn giao hợp lệ.

### 8.1. Đối chiếu tồn theo kiện

Trong một khoảng đối soát xác định:

> Tồn cuối tại điểm = Tồn đầu + Kiện nhận vào thực tế + Kiện được bàn giao quay lại điểm − Kiện bàn giao ra thực tế − Kiện trả lại người gửi thực tế.

Mỗi số hạng phải được lọc theo đúng loại nghiệp vụ và tập kiện. Số lần quét không phải số kiện nhận vào. Kiện nhận giữ chờ xử lý vẫn thuộc hàng đang ở điểm nhưng nên được phân khu và tách danh sách với hàng đủ điều kiện xuất.

Chênh lệch giữa danh sách và hàng thực tế có thể là thiếu quét, quét trùng, nhãn sai, bàn giao chưa xác nhận hoặc mất hàng. Không chọn sẵn một nguyên nhân chỉ để cân số. Tại thời điểm chốt ca, ghi nhận đúng kết quả kiểm đếm, người chịu trách nhiệm xử lý và điều kiện cho phép chuyển ca.

### 8.2. Bàn giao phải dựa trên danh sách thực tế

Danh sách dự kiến chuyến đi không tự thành bằng chứng đã giao. Khi xe hoặc nhân sự nhận hàng đến, cần đối chiếu những kiện thực đưa ra, kiện người nhận xác nhận và kiện bị giữ lại. Nếu chuyến chỉ nhận một trong hai kiện, chỉ kiện đó được chuyển bên giữ; kiện còn lại vẫn thuộc tồn tại điểm.

Trong ca đổi nhân viên cũng cần phân biệt bàn giao quyền quản lý khu hàng với bàn giao vận chuyển ra khỏi điểm. Một nhân viên mới nhận ca không khiến hành trình của kiện thành “đang trung chuyển”.

Đây là lý do việc ghi chính xác định danh, tình trạng bao bì và danh sách nhận lúc đầu có giá trị: khi có tranh chấp sau đó, có thể xác định bất thường xuất hiện trước hay sau một lần bàn giao, thay vì suy đoán từ trạng thái tổng.

## 9. Sản phẩm mẫu: nhận hai trong ba kiện tại quầy

### 9.1. Dữ kiện và chính sách giả định

Cửa hàng An Bình mang hàng văn phòng phẩm thông thường đến điểm `DG-07`. Người mang hàng là chị Lan, được cửa hàng giao thực hiện gửi hàng. Đơn nguồn `DH-271` có ba kiện:

| Kiện dự kiến | Nội dung khái quát | Giá trị tiền hàng tương ứng | Tình trạng khi đến |
|---|---|---:|---|
| `K-271-01` | Sổ tay | 250.000 đồng | Bao bì đạt kiểm tra ngoài |
| `K-271-02` | Bút và hộp đựng | 350.000 đồng | Bao bì đạt kiểm tra ngoài |
| `K-271-03` | Tập giấy | 300.000 đồng | Thùng rách, chưa đạt yêu cầu tiếp nhận |
| Tổng đơn nguồn | Ba kiện | 900.000 đồng | Chưa bàn giao |

Để bài toán xác định được, giả định chính sách của dịch vụ trong ca này như sau:

- `DG-07` được tạo vận đơn, nhận hàng và thu phí gửi của dịch vụ này.
- Được tách đơn nguồn thành nhiều vận đơn nếu người gửi chấp thuận; hệ thống nguồn ghi được phần đã gửi và chưa gửi.
- Vận đơn đang ở bản nháp, chưa có kiện nào được nhận giữ. Tập kiện và COD được chốt lại trước khi phát hành xác nhận.
- Phí cho hai kiện đầu sau cân đo là 42.000 đồng do người gửi trả tại quầy. Đây là kết quả báo phí giả định, không suy từ bảng giá của đơn vị thực tế.
- COD chỉ gồm tiền hàng; hai kiện đầu mang COD lần lượt 250.000 và 350.000 đồng, tổng 600.000 đồng.
- Dịch vụ giả định cho phép giao một phần ở đích theo phân bổ từng kiện đã chấp thuận này. Không dùng giả định đó cho dịch vụ khác.
- Điểm không nhận giữ tạm kiện thứ ba trong tình huống này. Chị Lan mang kiện đó về đóng gói lại; chưa có cam kết sẽ nhận nó vào đợt sau.

### 9.2. Ra quyết định ở quầy

Nhân viên không xác nhận vận đơn gồm cả ba kiện rồi mới sửa sau. Trước hết, nhân viên ghi kết quả kiểm tra riêng từng kiện và đưa ra hai phương án được phép: chị Lan khắc phục để gửi đủ, hoặc gửi hai kiện đạt trong một vận đơn riêng. Chị Lan chọn phương án thứ hai, chấp thuận phí 42.000 đồng và COD 600.000 đồng.

Giao dịch `TN-271` vì thế có kết quả kiểm tra ba kiện nhưng tập nhận thực tế chỉ gồm `K-271-01` và `K-271-02`. Vận đơn `VD-271-A` chứa đúng hai kiện đó. Tham chiếu của `K-271-03` trong phần kiểm tra không phải bằng chứng đã nhận kiện; nó có kết quả “chưa nhận, khách mang về”. Đơn nguồn còn 300.000 đồng tiền hàng chưa gửi.

Nhân viên đối chiếu mã trên từng nhãn với từng thùng, nhận 42.000 đồng và ghi kết quả thanh toán đã xác nhận. Chỉ sau khi hoàn tất các điều kiện, nhân viên chốt nhận giữ hai kiện. Xác nhận cho chị Lan thể hiện hai mã kiện, phí đã thanh toán 42.000 đồng, COD dự kiến 600.000 đồng và không mô tả “đã nhận ba kiện”.

### 9.3. Dòng sự kiện và những gì được phép cập nhật

| Thứ tự nghiệp vụ | Sự kiện | Kết quả hợp lệ |
|---|---|---|
| 1 | Kiểm tra ba kiện, phát hiện kiện 03 chưa đạt | Chưa kiện nào tự chuyển sang đã nhận |
| 2 | Chị Lan chấp thuận gửi hai kiện, chốt `VD-271-A` | Tập vận đơn là 01 và 02; COD 600.000 đồng |
| 3 | Thu phí gửi 42.000 đồng và xác nhận thanh toán | Sổ quầy tăng 42.000 đồng; COD thực thu vẫn bằng 0 |
| 4 | Sự kiện `EV-R01` xác nhận nhận kiện 01 | Kiện 01 ở điểm; số kiện nhận duy nhất là 1 |
| 5 | Thiết bị gửi lại `EV-R01` vì mất phản hồi | Trả lại kết quả đã có; số kiện nhận vẫn là 1 |
| 6 | Sự kiện `EV-R02` xác nhận nhận kiện 02 | Kiện 02 ở điểm; tổng nhận duy nhất là 2 |
| 7 | Phát xác nhận `TN-271` cho chị Lan | Xác nhận đúng hai kiện và số tiền đã chốt |
| 8 | Bàn giao ra chuyến cả hai kiện, có xác nhận bên nhận | Tồn tại điểm giảm 2; không cộng một “lần nhận” mới |
| 9 | Bản sao dữ liệu nhận kiện 02 đến muộn sau bản tin xuất điểm | Bổ sung hoặc xác định trùng trong lịch sử; không kéo kiện 02 về tồn điểm |

Sổ kiểm đếm tại thời điểm ngay trước khi xuất chuyến có hai kiện, không phải ba kiện do ba lần nhận bản tin quét, và cũng không phải ba kiện dự kiến ban đầu. Kiện 03 đi cùng chị Lan, không nằm trong tồn điểm hoặc danh sách thiếu hàng của chuyến.

### 9.4. Kiểm tra tác động tới lần giao và COD

Ở đích, lần giao `LG-271-1` giao thành công kiện 01, còn kiện 02 chưa giao được. Theo đúng chính sách giả định đã chốt, POD của lần này chỉ xác nhận kiện 01; khoản COD phát sinh phải thu là 250.000 đồng. Không có căn cứ thu toàn bộ 600.000 đồng chỉ vì vận đơn tổng có số đó.

Lần giao `LG-271-2` sau đó giao kiện 02, POD ghi riêng kiện 02 và khoản COD phải thu là 350.000 đồng. Khi cả hai lần đều đã thu đúng, tổng COD khai thu là:

> 250.000 + 350.000 = 600.000 đồng.

Giả sử bảng kê sau đó thể hiện thực nộp 250.000 đồng cho lần đầu và 340.000 đồng cho lần sau. Kết quả đối chiếu là:

| Chỉ tiêu | Số tiền |
|---|---:|
| COD phải thu của hai kiện đã giao | 600.000 đồng |
| COD nhân viên phát khai đã thu | 600.000 đồng |
| Tiền thực nộp theo hai dòng bảng kê | 590.000 đồng |
| Chênh lệch cần xác minh | Thiếu 10.000 đồng |

Không lấy 42.000 đồng phí gửi đã thu tại quầy để bù thiếu COD. Không thay COD gốc thành 590.000 đồng hoặc xóa POD để khớp tiền. Hồ sơ cần giữ nguyên các sự thật khác nhau và mở xử lý sai lệch ở đúng khâu. Nếu chưa rõ người nhận thực trả 350.000 hay 340.000 đồng, đó chính là điều phải xác minh bằng chứng cứ thu tiền, không kết luận chỉ từ một trạng thái “đã giao”.

Toàn bộ chuỗi cho thấy lợi ích của việc chốt đúng tại quầy: biết phần nào của đơn đã vào mạng, COD nào thuộc đợt gửi này, kiện nào được phát ở lần nào và khoản nào không được đem cộng trừ tùy tiện.

### 9.5. Bộ hồ sơ đầu ra hoàn chỉnh tại thời điểm đóng giao dịch

Các bảng dưới là mẫu đầu ra nghiệp vụ của `TN-271` ngay sau khi nhận hai kiện, trước khi xuất chuyến. Chúng mô tả kết quả cần có, không bắt buộc hệ thống dùng đúng tên cột này.

| Thành phần hồ sơ | Giá trị đã chốt |
|---|---|
| Giao dịch và điểm | `TN-271` tại `DG-07`; kết quả nhận một phần của đơn nguồn `DH-271` |
| Bên bàn giao | Chị Lan, đại diện gửi hàng của cửa hàng An Bình |
| Vận đơn có hiệu lực | `VD-271-A`; đúng hai kiện `K-271-01` và `K-271-02` |
| Bằng chứng nhận | `EV-R01` và `EV-R02` liên kết người nhận, điểm, thời điểm nghiệp vụ và tham chiếu xác nhận `TN-271`; bản gửi lại `EV-R01` không tạo bằng chứng nhận thứ hai |
| Phí quầy | Phải thu 42.000 đồng; đã xác nhận thực thu 42.000 đồng; không còn khoản cước quầy treo trong giao dịch này |
| COD | Dự kiến 600.000 đồng: kiện 01 là 250.000 đồng, kiện 02 là 350.000 đồng; COD thực thu tại quầy bằng 0 |
| Phần chưa gửi | `K-271-03`, 300.000 đồng tiền hàng; chưa nhận; chị Lan giữ; không nằm trong vận đơn hay tồn điểm |
| Xác nhận cho khách | Đã nhận 01 và 02; phí đã trả 42.000 đồng; COD dự kiến 600.000 đồng; ghi rõ 03 chưa được nhận; có kênh tra cứu theo `TN-271` và `VD-271-A` |

| Mã kiện | Kết quả tiếp nhận | Bên giữ lúc đóng giao dịch | Được đưa vào danh sách xuất | Tham chiếu nghĩa vụ COD |
|---|---|---|---|---:|
| `K-271-01` | Đã tiếp nhận | `DG-07` | Có, sau kiểm tra điều kiện chuyến | 250.000 đồng |
| `K-271-02` | Đã tiếp nhận | `DG-07` | Có, sau kiểm tra điều kiện chuyến | 350.000 đồng |
| `K-271-03` | Chưa nhận, khách mang về | Chị Lan | Không | Không thuộc `VD-271-A` |

Bộ hồ sơ dùng ba quy tắc đóng giao dịch: (1) tập kiện xác nhận phải bằng tập kiện nhận có hiệu lực; (2) mọi kiện đã kiểm tra phải có kết quả và bên giữ rõ ràng; (3) số tiền trên xác nhận phải đối chiếu được với sổ phí quầy và phân bổ COD, không cộng hai loại tiền. Nếu một đầu ra chưa khớp, giao dịch còn chờ xử lý theo thẩm quyền, không phát xác nhận nhận đủ rồi sửa ngầm.

### 9.6. Vì sao chọn thiết kế này?

1. **Tách kết quả kiểm tra khỏi tập vận đơn:** giữ được dấu vết kiện 03 từng xuất hiện mà không đưa nó vào tồn hoặc buộc khâu phát tìm một kiện chưa từng nhận.
2. **Tách nghĩa vụ COD khỏi tiền thực thu:** 600.000 đồng là nghĩa vụ ở đích; 42.000 đồng mới là tiền quầy đã nhận. Thiết kế này cho phép phát hiện thiếu 10.000 đồng sau phát mà không bù nhầm bằng cước.
3. **Giữ định danh sự kiện khi gửi lại:** phản hồi có thể mất nhưng bàn giao vật lý chỉ xảy ra một lần; vì vậy gửi lại `EV-R01` phải trả kết quả gốc, không tăng tồn hoặc thu thêm phí.
4. **Tách bằng chứng tiếp nhận và POD theo lần giao:** xác nhận hai kiện ở quầy không chứng minh người nhận đã nhận hai kiện. POD của `LG-271-1` và `LG-271-2` vẫn cần tập kiện và khoản phải thu riêng.

**Nhánh ngoại lệ:** nếu chị Lan không đồng ý mức phí hoặc COD sau khi tách, không dùng bộ hồ sơ trên để nhận mặc định. Vì chưa có kiện nào được nhận giữ trước quyết định, hai kiện đạt cũng vẫn chưa được nhận; nhân viên ghi kết quả không tiếp tục, trả rõ từng kiện cho chị Lan và không tăng tồn điểm. Nếu phát sinh thay đổi sau khi đã nhận giữ thì dùng luồng điều chỉnh hoặc trả tại quầy có dấu vết, không xóa `EV-R01`/`EV-R02`.

## 10. Tiêu chí nghiệm thu ở mức nghiệp vụ

Các tiêu chí dưới đây mô tả kết quả có thể quan sát, không ép một cách triển khai màn hình hoặc công nghệ.

| Mã | Bối cảnh và thao tác | Kết quả cần kiểm chứng |
|---|---|---|
| TN-01 | Quét mã vận đơn có ba kiện nhưng chỉ đặt hai kiện lên quầy | Không tự xác nhận đủ ba; yêu cầu xác định tập hiện diện và kết quả từng kiện |
| TN-02 | Điểm chỉ nhận nhãn trả trước, khách yêu cầu tạo mới và trả tiền tại quầy | Không mở quyền tạo mới hoặc thu tiền trái phạm vi; thông báo lý do chưa nhận |
| TN-03 | Hai kiện đạt, một kiện không đạt; dịch vụ không cho tách | Không chốt nhận một phần như luồng thường; đưa ra phương án được phép và ghi rõ bên giữ từng kiện |
| TN-04 | Dịch vụ cho tách và khách chấp thuận | Tập kiện vận đơn, phí, COD, xác nhận cho khách và dữ liệu đơn nguồn cùng phản ánh phần được nhận |
| TN-05 | Gửi lại đúng mã sự kiện nhận do mất phản hồi | Chỉ một lần nhận có hiệu lực, một khoản phí tương ứng; phản hồi cho biết kết quả gốc |
| TN-06 | Hai giao dịch khác nhau nhận cùng mã kiện | Đánh dấu xung đột cần xác minh, không âm thầm ghi nhận như hai kiện hợp lệ |
| TN-07 | Nhãn được in lại cho một kiện | Vẫn cùng định danh có hiệu lực; không tăng số kiện dự kiến hoặc đã nhận |
| TN-08 | Sự kiện nhận đến sau sự kiện xuất điểm đã được chứng minh hợp lệ | Lịch sử có đủ dấu vết; vị trí và tồn hiện tại không bị hồi quy chỉ vì thứ tự bản tin |
| TN-09 | Điểm mất mạng và không được phép nhận ngoại tuyến | Không phát xác nhận trung tâm giả; không giữ hàng không hồ sơ; có thông báo kết quả phù hợp |
| TN-10 | Điểm được nhận ngoại tuyến theo phương án được duyệt | Có mã, danh sách giữ hàng, xác nhận đúng nghĩa và hàng chờ đồng bộ; thử nghiệm được cả gửi lại và xung đột |
| TN-11 | Khách trả 42.000 đồng cước, vận đơn có COD 600.000 đồng | Sổ tiền quầy ghi 42.000 đồng; COD được truyền riêng, chưa ghi đã thu 600.000 đồng |
| TN-12 | Khách hủy sau khi điểm đã nhận giữ nhưng hàng còn ở quầy | Có giao dịch trả thực tế và người nhận lại; lịch sử nhận không bị xóa |
| TN-13 | Danh sách dự kiến xuất hai kiện nhưng bên nhận chuyến chỉ xác nhận một | Một kiện đổi bên giữ; kiện còn lại ở tồn điểm với lý do và xử lý tiếp |
| TN-14 | Chứng từ đã phát nhưng người gửi phát hiện ghi sai tập kiện | Có luồng điều chỉnh được phép, dấu vết bản trước và bản có hiệu lực; không sửa âm thầm |
| TN-15 | POD và số khai thu khớp 600.000 đồng nhưng thực nộp 590.000 đồng | Giữ kết quả phát và COD gốc; tạo sai lệch 10.000 đồng, không bù từ sổ phí quầy |

Ví dụ viết sâu hơn cho `TN-04`:

- **Cho trước:** ba kiện của cùng đơn nguồn; kiện 03 chưa đạt; chính sách cho tách; chưa có bàn giao nhận giữ; người gửi đồng ý gửi 01 và 02 với phí và COD đã báo lại.
- **Khi:** nhân viên xác nhận nhận hai kiện và đóng giao dịch.
- **Thì:** vận đơn chỉ chứa 01 và 02; trạng thái đơn nguồn là đã gửi một phần theo quy tắc của nguồn; kiện 03 có kết quả chưa nhận và người gửi giữ; xác nhận cho khách không nói đã nhận kiện 03; COD không chứa giá trị kiện 03; tồn điểm tăng đúng hai.
- **Không đạt nếu:** màn hình quầy hiển thị đúng hai nhưng dịch vụ theo dõi khách hàng, bảng kê xuất hoặc dữ liệu chuyển sang khâu phát vẫn chứa ba kiện.

Nghiệm thu cần đi xuyên qua các đầu ra chịu tác động. Kiểm tra một màn hình đúng chưa chứng minh hệ thống vận hành đúng.

## 11. Chỉ số theo dõi và các cách hiểu sai

| Chỉ số gợi ý | Định nghĩa cần thống nhất | Dấu hiệu cần tìm nguyên nhân |
|---|---|---|
| Thời gian phục vụ tại quầy | Từ lúc bắt đầu giao dịch đến khi có kết quả; tách thời gian chờ khách quyết định nếu cần | Tăng do cân đo, nhãn lỗi, thanh toán hay quyền điểm không rõ? |
| Tỷ lệ tiếp nhận một phần | Giao dịch có cả kiện đã nhận và chưa nhận trên cùng yêu cầu được đối chiếu | Nhận một phần hợp lệ hay lỗi dữ liệu tập kiện? |
| Tỷ lệ kiện không nhận theo lý do | Đếm kiện có kết quả chưa nhận, không đếm số lần nhân viên bấm từ chối | Bao bì, dịch vụ hay hướng dẫn trước khi khách đến chưa rõ? |
| Chênh lệch tồn theo kiện | Sai khác giữa tồn có căn cứ và kiểm đếm thực tế tại mốc đối soát | Thiếu quét bàn giao, nhãn trùng hay thất lạc? |
| Sự kiện trùng được xử lý | Phân biệt gửi lại cùng sự kiện với xung đột nhận cùng kiện | Lỗi phản hồi kỹ thuật hay cùng nhãn dán lên hai thùng? |
| Giao dịch chờ đồng bộ quá ngưỡng | Chỉ tính các giao dịch đủ điều kiện ngoại tuyến, theo ngưỡng đã thống nhất | Có hàng đang giữ mà chưa lên hệ thống trung tâm không? |
| Xác nhận cần đính chính | Số chứng từ phải sửa tập kiện, tiền hoặc thông tin trọng yếu | Có bước chốt lại với người gửi trước khi nhận không? |

Không đặt chỉ tiêu giảm thời gian quầy bằng cách bỏ qua kiểm đếm hoặc ghi nhận hết hàng trước rồi sửa sau. Khi đo năng suất, nên nhìn đồng thời lỗi tiếp nhận, tồn lệch và phản ánh của khách. Một giao dịch nhanh nhưng chuyển sai COD hoặc nhận nhầm kiện có thể làm tăng công việc ở nhiều khâu phía sau.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Quét mã tổng rồi nhận đủ số kiện dự kiến, dù quầy chưa có đủ | Đánh đồng hồ sơ với vật lý; tạo tồn ảo và lời xác nhận sai cho người gửi | Sai: hồ sơ 4 kiện nên nhận 4. Đúng: đối chiếu từng mã kiện hiện diện, chốt phương án cho phần thiếu rồi mới xác nhận tập thực nhận |
| Ghi tiền quầy bằng phí gửi cộng COD dự kiến | Nhầm nghĩa vụ thu ở đích với khoản đã nhận; gây thu trùng và sai sổ ca | Tách phải thu cước, thực thu cước, COD dự kiến và COD thực thu. Với phí 42.000 đồng và COD 600.000 đồng, quầy thu cước đủ thì ghi 42.000 đồng, không ghi 642.000 đồng |
| Mất phản hồi nên tạo giao dịch mới để nhận lại kiện | Không biết kết quả máy chủ nhưng coi là thất bại; có thể tạo hai lần nhận và hai khoản thu | Giữ mã giao dịch, mã kiện và mã sự kiện gốc để tra hoặc gửi lại; trong lúc chờ vẫn ghi bên đang giữ kiện và ngăn xuất trái chính sách |
| Lấy trạng thái từ bản tin đến cuối cùng | Nhầm thứ tự nhận dữ liệu với thứ tự bàn giao; kiện đã xuất bị kéo về tồn điểm | Đối chiếu chuỗi bằng chứng cùng hai loại thời điểm; bổ sung sự kiện nhận đến muộn nhưng không hồi quy vị trí đã chứng minh, chuyển xác minh nếu mâu thuẫn |
| Khách lấy hàng lại thì xóa lần nhận ban đầu | Coi hủy hồ sơ là trả vật lý; mất dấu khoảng thời gian điểm chịu trách nhiệm | Giữ sự kiện nhận, lập giao dịch trả tại quầy có tập kiện, người nhận lại, thời điểm và xử lý phí; chỉ giảm tồn khi có bằng chứng trả thực tế |
| Thấy cùng mã kiện ở hai giao dịch thì bỏ bản sau như bản gửi lại | Chỉ chống trùng bằng mã kiện; có thể che mất hai thùng dùng chung nhãn hoặc hai điểm cùng khai nhận | Phân biệt cùng mã sự kiện gửi lại với hai nguồn nhận khác nhau; giữ cả dấu vết, cách ly kết luận tự động và xác minh kiện thật trước khi điều chỉnh |

## Bài thực hành

### Bài 1: Chốt một giao dịch nhận đủ

**Dữ kiện.** Điểm `DG-12` được nhận nhãn đã trả phí của dịch vụ S. Vận đơn `VD-120` đang hợp lệ, có hai kiện `K-120-01` và `K-120-02`; cả hai hiện diện, nhãn đúng, kiểm tra ngoài và điều kiện dịch vụ đều đạt. Hệ thống xác nhận cước 18.000 đồng đã được người gửi thanh toán trực tuyến. COD dự kiến 400.000 đồng chỉ thu tiền hàng ở đích; không có khoản nào khác phải thu tại quầy. Người gửi đồng ý bàn giao, nhân viên có quyền chốt nhận và chưa có sự kiện nhận trước đó.

**Yêu cầu đầu ra.** Lập kết quả tiếp nhận cho hai kiện, bên giữ sau khi chốt, số tiền thực thu tại quầy và COD thực thu tại quầy. Nêu tối thiểu bốn nội dung phải có trong xác nhận cho người gửi và giải thích vì sao xác nhận đó chưa phải POD.

### Bài 2: Quét mã tổng và nhận một phần

**Đề bài.** Một vận đơn nháp có bốn kiện, tổng COD 1.200.000 đồng. Khách mang đến ba kiện; kiện thứ tư vẫn ở cửa hàng. Điểm được tạo vận đơn mới nhưng chưa biết dịch vụ có cho tách tập kiện hay không. Nhân viên đề xuất quét mã vận đơn rồi đánh dấu “Đã nhận đủ”, ghi chú rằng còn thiếu một kiện.

Hãy xác định:

1. Vì sao phương án này không đạt?
2. Cần hỏi rõ những quyết định nào trước khi chốt nhận?
3. Nếu được phép tách, tối thiểu những hồ sơ hoặc đầu ra nào phải cập nhật cùng nhau?

**Gợi ý.** Đừng chỉ sửa số lượng hiển thị. Xem xét bên giữ kiện, nhãn có hiệu lực, phí, COD, đơn nguồn và nội dung xác nhận cho khách.

### Bài 3: Mất phản hồi sau thao tác nhận

**Đề bài.** Nhân viên quét nhận kiện `K-X09` trong giao dịch `TN-X`, thiết bị hiện “Chưa nhận được phản hồi”. Kiện đã được đưa vào khu hàng đã nhận. Nhân viên muốn tạo giao dịch `TN-Y` và nhận lại kiện để chắc chắn có trạng thái trên màn hình. Điểm có phương án xử lý kết quả chưa rõ nhưng không được tự xóa giao dịch.

Hãy đề xuất luồng xử lý và hai tiêu chí nghiệm thu. Làm rõ thông tin nào cần giữ khi tra cứu hoặc gửi lại, tình trạng kiện trong lúc chờ và cách xử lý nếu phát hiện đã có sự kiện nhận thành công.

**Gợi ý.** “Không có phản hồi” khác với “máy chủ chưa ghi”. Một kiện không trở thành hai kiện chỉ vì có hai yêu cầu.

### Bài 4: Đối chiếu tồn và tiền

**Đề bài.** Đầu ca điểm giữ 5 kiện đủ điều kiện xuất. Trong ca nhận thực tế 8 kiện mới, trong đó một sự kiện nhận bị gửi lại hai lần. Điểm bàn giao thực tế 9 kiện cho chuyến và trả lại 1 kiện đã từng nhận cho người gửi, có đủ xác nhận. Không có kiện quay lại điểm trong ca. Phí gửi phải thu tại quầy của các giao dịch trong ca là 168.000 đồng, đã xác nhận thực thu 168.000 đồng. COD dự kiến của các vận đơn mới nhận là 2.400.000 đồng, chưa có lần giao ở đích.

Hãy tính tồn cuối, tiền phí thực thu, COD thực thu tại điểm gửi theo dữ kiện và nêu hai việc không được làm khi hệ thống báo tồn 5 kiện.

**Gợi ý.** Tính kiện duy nhất theo sự kiện có hiệu lực. Sự kiện gửi lại không phải hàng mới, COD dự kiến chưa phải tiền đã thu.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Cả `K-120-01` và `K-120-02` được ghi đã tiếp nhận sau sự kiện bàn giao hợp lệ; bên giữ là `DG-12`, tồn nhận mới tăng hai kiện duy nhất. Tiền thực thu tại quầy là **0 đồng**, COD thực thu tại quầy cũng **0 đồng**: cước đã trả trực tuyến còn COD chưa đến khâu thu ở đích. Xác nhận cần mã giao dịch/vận đơn; điểm và thời điểm cùng người nhận; tập hai mã kiện và kết quả nhận đủ; cước 18.000 đồng đã trả trực tuyến, không thu lại; COD dự kiến 400.000 đồng trình bày riêng và kênh tra cứu. Đây là bằng chứng người gửi bàn giao cho điểm, chưa phải bằng chứng người nhận cuối đã nhận hàng trong một lần giao nên chưa phải POD.

**Bài 2.** “Đã nhận đủ” tạo xác nhận sai về kiện đang ở cửa hàng; ghi chú không khắc phục được một trạng thái có thể làm khâu sau lập danh sách sai. Cần xác định quyền tách, khả năng cập nhật nguồn, tập kiện và nhãn, cách báo lại phí, cách chốt COD cùng sự đồng ý của người gửi. Chỉ khi phương án hợp lệ mới nhận. Nếu tách, các đầu ra gồm vận đơn hoặc phiên bản có hiệu lực, kết quả từng kiện, đơn nguồn, điều kiện tiền, tồn điểm, danh sách chuyển khâu và xác nhận cho khách. Không tự chia COD 1.200.000 đồng thành bốn phần bằng nhau nếu không có căn cứ về giá trị và quy tắc thu.

**Bài 3.** Giữ `TN-X`, mã kiện và định danh sự kiện gốc để tra hoặc gửi lại theo cơ chế đã có. Ghi rõ kiện đang do điểm giữ, không đưa lại trạng thái “khách giữ” và không giao ra chuyến nếu chính sách chưa cho phép. Nếu đã nhận thành công, lấy lại kết quả đó; nếu chưa có, thực hiện luồng tiếp tục có kiểm soát; nếu xung đột, chuyển xác minh. Hai tiêu chí mẫu: gửi lại cùng sự kiện không tăng số kiện hoặc phí; lấy lại kết quả thành công không tạo thêm một lần chuyển bên giữ. Thử nghiệm thêm sự kiện gốc đến muộn sau lần tra để bảo đảm không nhân đôi kết quả.

**Bài 4.** Tồn cuối = 5 + 8 − 9 − 1 = **3 kiện**. Sổ phí quầy ghi thực thu **168.000 đồng**. COD thực thu tại điểm gửi trong dữ kiện là **0 đồng**; 2.400.000 đồng là khoản dự kiến thu ở đích. Nếu hệ thống báo tồn 5, không tạo hai lần xuất giả và không xóa hai kiện khỏi lịch sử để cân số. Cần đối chiếu kiện cụ thể, kiểm tra chống trùng và các xác nhận bàn giao hoặc trả tại quầy, rồi điều chỉnh có căn cứ nếu phát hiện sai.

</details>

## Câu hỏi tự kiểm tra

1. Có số vận đơn hợp lệ khác với đã nhận giữ kiện ở điểm gửi như thế nào?
2. Vì sao phải tách trạng thái “nhận giữ chờ xử lý” khỏi “đã tiếp nhận vào luồng vận chuyển”?
3. Quét lại mã kiện ở màn hình tra cứu có được tính là một lần nhận hàng mới không? Cần dựa vào đâu?
4. Vì sao chỉ so thời điểm ghi trên thiết bị chưa đủ để xử lý hai sự kiện nhận và xuất mâu thuẫn?
5. Điểm vẫn mở cửa sau khi chuyến xuất cuối đã đi có đồng nghĩa phải từ chối mọi khách mang hàng đến không?
6. Xác nhận tiếp nhận nên mô tả tình trạng bao bì tới mức nào nếu nhân viên chỉ được kiểm tra bên ngoài?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Vận đơn hợp lệ chứng minh có hồ sơ vận chuyển có hiệu lực, không chứng minh kiện đã hiện diện hay đã đổi bên giữ. Cần sự kiện nhận hợp lệ gắn kiện thực tế, điểm, người và bằng chứng tương ứng mới kết luận đã nhận giữ.
2. Hai trạng thái tạo lời hứa khác nhau: điểm có thể đang giữ vật lý nhưng còn chờ xác minh nhãn hoặc điều kiện dịch vụ. Tách chúng giúp chỉ rõ trách nhiệm bảo quản, giới hạn chờ và quyền bàn giao tiếp thay vì ngầm hứa đã vào luồng thường.
3. Không tự tính thêm lần nhận. Cần biết màn hình đang truy vấn hay tạo sự kiện nghiệp vụ, loại sự kiện, giao dịch và việc bàn giao thực; dấu vết kiểm tra không được tăng tồn hay thu phí.
4. Đồng hồ thiết bị có thể sai hoặc dữ liệu đến chậm. Phải đối chiếu thẩm quyền nguồn, mã kiện, phiên bản hồ sơ và bằng chứng bàn giao hai bên; thiếu căn cứ thì chuyển xác minh, không chọn trạng thái chỉ bằng một dấu thời gian.
5. Không nhất thiết. Nếu chính sách cho phép và điểm còn năng lực giữ thì có thể nhận cho chuyến sau, nhưng phải báo đúng kỳ vọng thời gian; giờ mở cửa không bảo đảm kịp chuyến đã rời.
6. Chỉ ghi điều quan sát và phạm vi kiểm tra, chẳng hạn “ngoài bao bì không thấy rách tại lúc nhận”. Không ghi “hàng bên trong nguyên vẹn” khi không kiểm được, vì như vậy tạo xác nhận vượt quá bằng chứng.

</details>

## Checklist nghiệm thu

- [ ] Có ma trận quyền theo điểm và dịch vụ, gồm tạo mới, nhận nhãn sẵn, thu tiền, nhận một phần và nhận ngoại tuyến; thử được cả tình huống được phép và bị chặn.
- [ ] Mỗi kiện thực tế có định danh có hiệu lực, liên kết vận đơn và giao dịch; quét mã tổng không tự nhận các kiện chưa hiện diện.
- [ ] Kết quả từng kiện ghi rõ bên giữ; kiện chưa nhận và kiện giữ tạm không bị trộn vào danh sách đủ điều kiện xuất.
- [ ] Nhận một phần chỉ chốt sau khi kiểm tra quyền tách, sự đồng ý của người gửi và việc đồng bộ tập kiện, phí, COD, đơn nguồn cùng nhãn có hiệu lực.
- [ ] Thử gửi lại cùng sự kiện và nhận cùng mã kiện từ hai giao dịch khác nhau; ca đầu không tăng tồn hoặc phí, ca sau được giữ dấu vết và đưa xác minh.
- [ ] Thử sự kiện nhận đến sau xuất; lịch sử bổ sung được nhưng tồn hiện tại không hồi quy nếu chuỗi bàn giao đã được chứng minh hợp lệ.
- [ ] Mất kết nối có nhánh xử lý được duyệt, chứng từ phản ánh đúng mức xác nhận, người chịu trách nhiệm và danh sách hàng chờ đối chiếu; không để hàng giữ không hồ sơ.
- [ ] Xác nhận cho khách khớp tập kiện thực nhận, điểm, thời điểm, phí và COD riêng biệt; không bị mô tả thành POD giao tới người nhận.
- [ ] Tồn cuối tính bằng kiện duy nhất và bàn giao thực tế; trả tại quầy có chứng cứ, không xóa lịch sử nhận hoặc thêm xuất giả để cân số.
- [ ] Sổ phí quầy và bảng kê COD tách riêng; kiểm thử thiếu tiền sau POD tạo sai lệch tài chính, không sửa kết quả giao hay bù bằng cước; chứng cứ chỉ thu thập và cho người có quyền truy cập theo mục đích cần thiết.

## Kết luận

Một luồng tiếp nhận tốt phải trả lời được cho từng kiện: điểm có quyền nhận không, điều kiện đã được chấp thuận chưa, ai đang giữ, bằng chứng nhận là gì và dữ liệu nào được chuyển sang khâu sau. Chốt đúng tập kiện và tiền tại quầy giúp chuỗi quét mã, bàn giao, POD và bảng kê COD kể cùng một câu chuyện, ngay cả khi nhận một phần, mất phản hồi hoặc dữ liệu về muộn.


## Tài liệu tham khảo

Các nguồn sau hỗ trợ định danh, truy vết và kiểm tra quy trình nhận tại điểm. Quyền nhận, giới hạn kiện, phí và trách nhiệm phải đối chiếu thêm điều kiện dịch vụ đúng quốc gia, mạng điểm và hợp đồng đang áp dụng; không suy một chính sách chung từ một thương hiệu.

1. [GS1 – EPCIS](https://www.gs1.org/standards/epcis)
   Tra cứu mô hình sự kiện truy vết theo đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ để đặc tả nhật ký nhận, giữ và bàn giao kiện.
2. [GS1 – Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)
   Tra cứu nguyên tắc định danh đơn vị logistics để phân biệt kiện vật lý với đơn hàng, vận đơn và số lần quét; không có nghĩa mọi điểm gửi bắt buộc dùng SSCC.
3. [DHL – Cổng thông tin dịch vụ chính thức](https://www.dhl.com/)
   Chọn quốc gia và mảng dịch vụ, sau đó tra ServicePoint, hướng dẫn chuẩn bị kiện và điều kiện nhận gửi để xác minh khả năng của điểm, nhãn, đóng gói và xác nhận bàn giao trong dịch vụ cụ thể.
