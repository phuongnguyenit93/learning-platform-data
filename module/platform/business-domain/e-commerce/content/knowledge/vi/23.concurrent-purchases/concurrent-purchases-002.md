# Xác định điểm quyết định khách nào được nhận cam kết có hàng

> **Trọng tâm bài học:** Xác định nguồn, sự kiện và bằng chứng quyết định ai được bảo vệ phần hàng đang bị cạnh tranh, rồi phân biệt kết quả đó với cửa chấp nhận cam kết bán. **Nguyên tắc cốt lõi:** Chỉ hứa trong phạm vi quyền còn hiệu lực; thứ tự bấm, số lần gửi lại hay khoản thu đến muộn không tự tạo thêm nguồn hoặc thay người đã được cam kết hợp lệ.

## Mục tiêu học tập

- Phân biệt ảnh chụp khả dụng, tiếp nhận ý định, cấp quyền hàng, chấp nhận đơn và kết quả thanh toán bằng bằng chứng của từng cửa.
- Xác định phần nguồn, phần nhu cầu và chính sách ưu tiên cần dùng để phân xử các yêu cầu cạnh tranh.
- Thiết kế hợp đồng quyết định có đầu vào, điều kiện hiệu lực, kết quả, cách phát lại và xử lý nội dung xung đột.
- Đối chiếu lượng giữ, lượng xuất, lượt ưu đãi và thu/hoàn để phát hiện tác động trùng dù chỉ có một mã đơn.
- Viết tiêu chí nghiệm thu cho mất phản hồi, hết hạn cạnh tranh với chấp nhận và tiền đến sau khi người khác đã có quyền.

## 1. Cùng nhìn thấy “còn một” chưa có nghĩa cùng có quyền mua chiếc cuối

Hai khách có thể cùng mở trang chi tiết và thấy “còn một sản phẩm”, cùng thêm vào giỏ, cùng bấm đặt và cùng mở màn hình thanh toán. Những hành động này mô tả tiến trình của hai ý định mua; tự chúng chưa chứng minh khách nào đã được cửa hàng dành hàng. Nếu mỗi màn hình tự suy ra người thắng từ thông tin nó đang có, hệ thống có thể gửi hai xác nhận cho một chiếc cuối, thu tiền của người không được cấp hàng hoặc thu hồi quyền hợp lệ chỉ vì một thông báo đến chậm.

Bài toán phân tích cần chốt là: **Tại sự kiện nghiệp vụ nào, do nguồn có thẩm quyền nào xác nhận, một phần nguồn hàng đủ điều kiện được dành cho một ý định mua và không còn được hứa đồng thời cho ý định khác?** Sau đó phải trả lời một câu hỏi khác: khi nào cửa hàng chấp nhận cam kết bán với khách dựa trên quyền hàng đó cùng các điều kiện còn lại?

Hai câu hỏi có thể được quyết định trong cùng một cửa nghiệp vụ hoặc ở hai cửa khác nhau. Điều bắt buộc là không để khoảng trống giữa chúng bị hiểu thành hai lời hứa cho cùng nguồn hàng. Một bài phân tích đạt yêu cầu phải xác định được người được cấp quyền, người chưa được cấp, thời hạn, phạm vi số lượng và bằng chứng để kiểm chứng lại kết quả.

Phạm vi bài là quyết định nghiệp vụ khi có nhiều người cạnh tranh cùng nguồn. Bài không chọn công nghệ khóa dữ liệu, giao thức đồng bộ hay kiến trúc triển khai. Các mã đơn, số tiền và thời hạn bên dưới là dữ kiện giả định để làm rõ một hợp đồng có thể nghiệm thu, không phải quy định chung cho mọi cửa hàng.

## 2. Tách năm sự thật trước khi chọn điểm quyết định

### 2.1. Năm sự thật có thể xuất hiện ở năm thời điểm khác nhau

| Sự thật | Câu hỏi nó trả lời | Điều chưa được phép kết luận |
| :--- | :--- | :--- |
| Ảnh chụp khả dụng | Ở mốc và phạm vi nguồn đã công bố, hệ thống đang tính có thể bán bao nhiêu? | Một khách cụ thể đã có quyền trên số đó |
| Ý định mua hợp lệ | Khách đang xác nhận giỏ, địa chỉ, giá và phương án nào? | Có đủ hàng để chấp nhận ý định đó |
| Quyền hàng có hiệu lực | Phần nguồn nào đang được bảo vệ cho phần nhu cầu nào? | Mọi điều kiện tiền, ưu đãi và chấp nhận đơn đã xong |
| Cam kết bán được chấp nhận | Cửa hàng đã nhận thực hiện phần đơn nào theo điều kiện nào? | Hàng đã xuất hoặc đã giao thành công |
| Kết quả thanh toán | Khoản nào đã được cho phép thu, đã thu hoặc đã hoàn? | Khoản thu tự tạo thêm hàng hoặc tước quyền của khách khác |

Một giỏ có đủ số lượng trên ảnh chụp có thể bị từ chối ở cửa cấp quyền. Một quyền giữ tạm có thể hết trước khi đơn được chấp nhận. Một đơn đã chấp nhận có thể cần chuyển nguồn để thực hiện nhưng không vì thế mất lịch sử cam kết. Một khoản thu đến sau khi quyền giữ hết hiệu lực có thể tạo nghĩa vụ xử lý tiền mà không tạo quyền hàng.

### 2.2. Không dùng cùng một nhãn cho các kết quả khác nhau

Những nhãn như `SUCCESS`, “đã đặt”, “đã giữ” hoặc “thanh toán xong” không đủ nếu không nêu rõ đối tượng và phạm vi. Có thể thay một câu mơ hồ bằng các kết quả có kiểm chứng:

- “Đã ghi nhận yêu cầu PI-A, chưa có kết luận cấp hàng.”
- “Đã giữ 1 bình cho PI-A đến hạn D-A; đây là quyền tạm, chưa phải đơn được chấp nhận.”
- “Đã chấp nhận O-A theo bản xác nhận v1, giữ quyền cho 2 áo và 1 bình.”
- “PI-B không được cấp bình; chưa có cam kết giao bình cho B.”
- “Đã thu PAY-B nhưng PI-B không được chấp nhận; đang xử lý nghĩa vụ hoàn.”

Mã theo dõi yêu cầu vẫn hữu ích khi chưa có cam kết bán. Tuy nhiên, giao diện và thông báo không được dùng sự tồn tại của mã đó để ngụ ý hàng chắc chắn thuộc về khách.

## 3. Xác định đúng tài nguyên đang bị cạnh tranh

Điểm quyết định chỉ có nghĩa khi biết chính xác khách đang tranh phần nào. “Sản phẩm cuối” có thể là chiếc cuối của một biến thể tại một kho, một quyền bán trong hạn mức kênh hoặc một cấu phần dùng chung cho nhiều combo. Hai khách mua cùng tên sản phẩm không nhất thiết tranh cùng nguồn; hai khách mua hai sản phẩm khác tên lại có thể dùng cùng một cấu phần.

### 3.1. Phạm vi tối thiểu của nguồn và nhu cầu

| Thành phần | Nội dung cần chốt | Ví dụ |
| :--- | :--- | :--- |
| Mã hàng và đơn vị | Đúng biến thể và đơn vị tính có thể cấp | BT-XANH-500, chiếc; không dùng tồn của màu đen |
| Nguồn đủ điều kiện | Kho, bể nguồn, lô hoặc đợt nguồn nếu có ràng buộc | Kho A, hàng đạt chất lượng, giao được đến địa chỉ đã xác nhận |
| Phần được phép nhận | Loại trừ hàng chặn bán, dự phòng và phần đã bảo vệ | Một bình bán được sau khi trừ các quyền hợp lệ |
| Phần nhu cầu | Lần xác nhận, dòng và số lượng cụ thể | PI-A/v1/L2, số lượng 1 |
| Quan hệ phụ thuộc | Có được nhận một phần hay phải đủ tập hàng? | Mua đủ 2 áo và 1 bình; không tự bỏ bình |
| Cửa hiệu lực | Thời điểm và trạng thái quyền được tính là bảo vệ | Quyền giữ đã được nguồn cấp xác nhận, chưa hết hạn, chưa bị giải phóng hoặc tiêu thụ |

Nếu một quyền cấp kho được phân bổ xuống lô, phải nêu rõ phần phân bổ nằm trong quyền cha hay thay thế quyền cha. Không cộng cả cha và con thành hai lần chiếm hàng. Nếu hai “kho” chỉ là hai tên hiển thị của cùng một bể vật lý, chúng không tạo thêm năng lực để hứa cho hai khách.

### 3.2. Không dùng tổng kho để che việc không có phương án thực hiện

Giả sử kho A có một chiếc và kho B có một chiếc, khách cần hai chiếc. Tổng bằng hai chưa đủ để kết luận có thể chấp nhận. Phải xét chính sách chia kho, vùng phục vụ, chất lượng, lô và cam kết thời gian. Nếu đơn bắt buộc giao một kiện từ một kho thì không tồn tại phương án đủ hai chiếc, dù tổng toàn mạng là hai.

Đối với đơn nhiều dòng, điểm quyết định có thể chốt theo từng dòng hoặc theo cả tập phụ thuộc. Nếu cửa hàng chỉ nhận đủ giỏ, một quyền tạm trên áo không cho phép xác nhận toàn đơn khi bình đã hết. Nếu cho mua phần còn hàng, cần một phương án mới với số lượng, giá, ưu đãi, phí và sự xác nhận phù hợp của khách; không tự chuyển thất bại toàn giỏ thành đơn rút gọn.

## 4. Chọn cửa nghiệp vụ, không chọn một dấu thời gian thuận tiện

### 4.1. Các mốc ứng viên và lời hứa mà chúng có thể hỗ trợ

| Mốc ứng viên | Có thể dùng khi nào? | Rủi ro nếu coi đây luôn là điểm quyết định |
| :--- | :--- | :--- |
| Mở trang hoặc thêm giỏ | Chủ yếu cung cấp thông tin; chỉ giữ nếu cửa hàng công bố và thực sự cấp quyền | Giỏ bỏ quên chiếm hàng; một ảnh chụp bị nhầm thành quyền |
| Bắt đầu checkout | Có thể cấp quyền tạm cho tập hàng đủ điều kiện và có hạn | Khách tưởng đã có đơn chắc chắn; giữ nhiều phiên không giới hạn |
| Xác nhận mua | Có thể chốt quyền và chấp nhận nếu mọi điều kiện được đáp ứng tại cửa này | Kiểm tồn trước rồi chốt riêng có thể dựa trên bằng chứng đã hết hiệu lực |
| Xác minh thanh toán | Có thể là điều kiện trước chấp nhận trong mô hình trả trước | Hai khách cùng bị thu tiền nhưng chỉ có một quyền hàng |
| Cửa chấp nhận đơn | Phù hợp để công nhận cam kết bán sau khi kiểm đủ quyền và điều kiện | Mã đơn được tạo sớm bị hiểu nhầm là đã qua cửa này |
| Phân bổ kho hoặc xuất | Phù hợp cho thực hiện sau nhận đơn, không mặc nhiên thay cửa hứa với khách | Hứa không bảo đảm trước đó, rồi mới phát hiện không đủ hàng |

Không có yêu cầu phải đặt tên điểm quyết định giống nhau ở mọi mô hình. Điều cần giữ là lời hứa trên giao diện khớp với bằng chứng đã có. Cửa hàng có thể nhận một yêu cầu chờ xác nhận, nhưng phải nói rõ đó chưa phải cam kết có hàng.

### 4.2. Ba mô hình cần đặc tả khác nhau

**Mô hình A: cấp quyền và chấp nhận tại xác nhận mua.** Cửa quyết định chỉ kết luận thành công khi tập hàng, quyền ưu đãi và điều kiện tiền tương ứng đã hợp lệ theo chính sách. Kết quả chưa rõ phải có đường tra cứu; không mời khách tạo ý định mới ngay.

**Mô hình B: giữ tạm trước, chấp nhận sau.** Cấp quyền tạm quyết định ai được bảo vệ trong một khoảng. Cam kết bán được chấp nhận khi quyền còn hiệu lực và các điều kiện còn lại đã đạt. Chuyển quyền tạm thành quyền theo đơn không làm trừ khả dụng lần thứ hai cho cùng phần hàng. Người đang giữ tạm có quyền có điều kiện, không phải quyền vô hạn.

**Mô hình C: nhận yêu cầu trước, xét khả năng sau.** Hệ thống có thể nhận nhiều yêu cầu nhưng chỉ một số được chấp nhận. Bản xác nhận ban đầu phải diễn đạt “đã tiếp nhận, chờ xác nhận”, không phải “đã bảo đảm hàng”. Nếu có thu tiền trước kết luận, phải công bố và đặc tả riêng cách xử lý yêu cầu không được chấp nhận; tiền không phải bằng chứng thắng nguồn.

Trong mỗi mô hình, cần vẽ ranh giới giữa tiếp nhận, cấp quyền và chấp nhận. Không lấy sơ đồ của mô hình B rồi dùng ngôn ngữ “đơn đã chắc chắn” của mô hình A ở thời điểm giữ tạm.

### 4.3. Sơ đồ quyết định tham chiếu cho mô hình giữ tạm trước

Sơ đồ sau mô tả các cửa nghiệp vụ của mô hình B, không ấn định công nghệ khóa hay thứ tự xử lý nội bộ. Một kết quả chưa rõ phải đi vào tra cứu; nó không được suy thành thất bại để cấp lại quyền độc lập.

```mermaid
flowchart TD
    A["Tiếp nhận danh tính và bản xác nhận mua"] --> B{"Đã có kết luận cho danh tính này?"}
    B -- "Có, cùng nội dung" --> C["Phát lại kết luận gốc kèm trạng thái quyền hiện tại"]
    B -- "Có, khác nội dung" --> D["Báo xung đột và giữ nguyên quyết định cũ"]
    B -- "Chưa có" --> E["Nguồn có thẩm quyền xét phạm vi và thứ tự hợp lệ"]
    E --> F{"Kết quả cấp quyền?"}
    F -- "Chưa rõ" --> G["Tra cứu và đối chiếu đúng ý định, chưa cấp hay nhả lại"]
    F -- "Không đủ nguồn" --> H["Không cấp quyền và không hứa có hàng"]
    F -- "Đủ tập hàng" --> I["Cấp quyền tạm đúng dòng, nguồn, lượng và hạn"]
    I --> J{"Tại cửa chấp nhận: quyền, tiền và ưu đãi còn hợp lệ?"}
    J -- "Chưa đủ bằng chứng" --> G
    J -- "Quyền đã hết hoặc điều kiện không còn" --> K["Chốt hướng không chấp nhận hoặc phương án mới có xác nhận"]
    J -- "Đủ" --> L["Chấp nhận đơn và kế thừa quyền, không chiếm nguồn lần hai"]
    L --> M["Tiêu thụ quyền theo từng lần xuất có chứng từ"]
    K --> N["Đối chiếu tiền và nghĩa vụ bù hoặc hoàn, không tước quyền người khác"]
    H --> N
```

C có thể trả một quyết định từng cấp thành công nhưng quyền hiện đã hết hoặc đã chuyển sang đơn; vì vậy kết luận lịch sử và quyền thao tác hiện tại phải được trình bày riêng. Với K, việc hủy hoặc nhả chỉ áp dụng sau khi xác minh đúng trạng thái, đúng phần chưa tiêu thụ, không nhả “cho chắc”.

## 5. Hợp đồng quyết định: đầu vào, điều kiện, kết quả và bằng chứng

Một điểm quyết định không nên chỉ được mô tả bằng câu “kiểm tra tồn rồi xác nhận”. Cần một hợp đồng đủ rõ để đội sản phẩm, kho, thanh toán và kiểm thử cùng hiểu một kết quả.

### 5.1. Mẫu hợp đồng cho một lần cấp quyền

| Nhóm | Trường hoặc quy tắc cần có |
| :--- | :--- |
| Danh tính | Mã ý định mua, bản xác nhận, chủ thể, cửa hàng và phạm vi thao tác |
| Nội dung ràng buộc | Dòng, biến thể, lượng, phương án nguồn, địa chỉ/phương thức giao nếu làm thay đổi khả năng thực hiện |
| Chính sách | Mô hình nhận đơn, cho phép mua một phần, thứ tự ưu tiên, dự phòng, thời hạn và điều kiện tiền |
| Điều kiện tại lúc chốt | Nhu cầu còn hợp lệ; nguồn đủ điều kiện; không dùng lại quyền đã nhả/xuất; không vượt năng lực có thể hứa |
| Kết quả | Được cấp đủ; được cấp theo phương án chờ xác nhận; không được cấp; hoặc chưa xác định kết quả |
| Bằng chứng | Mã quyết định, mã quyền, phần nguồn, lượng, thời điểm có thẩm quyền, hạn và lý do kết quả |
| Phát lại | Cùng ý định và cùng nội dung trả cùng kết luận gốc, không cấp thêm quyền |
| Xung đột | Cùng danh tính nhưng nội dung đổi không được ghi đè quyết định cũ |
| Hậu quả | Khả dụng thay đổi thế nào; có được mời trả tiền, chấp nhận đơn hoặc chỉ tra cứu tiếp? |

“Chưa xác định” phải là một kết quả có hành vi an toàn, không phải một nhãn để bỏ qua. Nó có nghĩa nguồn xác nhận chưa cung cấp đủ bằng chứng cho bên đang trả lời. Hệ thống phải tra cứu/đối chiếu đúng danh tính trước khi kết luận cấp mới hoặc nhả quyền.

Phát lại kết luận gốc không có nghĩa hiển thị quyền cũ như còn hiệu lực mãi. Cần tách kết quả lịch sử của lần cấp khỏi tình trạng hiện tại: quyền đã được cấp theo quyết định nào, nhưng bây giờ còn giữ, đã chuyển sang đơn, đã hết hay đã tiêu thụ. Trả lại đúng mã quyền mà giấu việc nó đã hết vẫn có thể khiến khách hiểu sai rằng hàng đang được bảo vệ.

### 5.2. Mẫu kết luận nghiệp vụ, không phải thiết kế API bắt buộc

```text
Quyết định D-A-01
Ý định: PI-A, bản xác nhận v1
Phạm vi: L1 = 2 áo AO-TRANG-M; L2 = 1 bình BT-XANH-500
Nguồn: kho A, tập hàng đạt được phép bán
Kết quả: cấp đủ quyền tạm H-A
Hiệu lực: theo đồng hồ và hạn D-A do nguồn cấp quyền công bố
Điều kiện chuyển sang cam kết: quyền còn hiệu lực, đúng v1,
  đủ quyền ưu đãi và có kết quả tiền theo chính sách trả trước
Gửi lại PI-A/v1: trả D-A-01; không cấp thêm H-A-2
Cùng PI-A nhưng thay nội dung v1 bằng v2: xung đột; không sửa D-A-01
Nếu kết quả chưa rõ: tra theo PI-A và mã quyết định, không tạo ý định mới
```

Dữ liệu hiển thị cho người dùng có thể ngắn hơn, nhưng phải truy ngược được kết luận này. Không cần cung cấp thông tin của đối thủ cạnh tranh cho khách thua. “Sản phẩm không còn khả dụng cho lần mua này” cùng phương án hợp lệ là đủ; không tiết lộ tên khách, mã đơn hay nội dung thanh toán của người được cấp hàng.

## 6. Phân biệt quy tắc ưu tiên với việc thực thi không vượt nguồn

### 6.1. “Ai đến trước” phải nói rõ đến đâu và khi nào đủ điều kiện

Nếu chính sách là thứ tự đến trước, cần trả lời:

1. Đến trước được tính tại trình duyệt, cổng tiếp nhận hay nguồn phân xử có thẩm quyền?
2. Chỉ yêu cầu đầy đủ và hợp lệ mới được xếp hạng, hay cả yêu cầu còn thiếu dữ liệu?
3. Một lần gửi lại có giữ danh tính/vị trí cũ không? Yêu cầu đã từ chối có được thử mới theo chính sách nào?
4. Khi không thể phân biệt thứ tự ở độ phân giải đã chọn, dùng quy tắc phân xử nào có thể kiểm chứng?
5. Khách cần trả tiền trước hay sau khi có quyền? Một bước thanh toán chậm có làm mất vị trí đã được bảo vệ không?
6. Khi có ưu tiên cho nhóm khách/kênh, phần nguồn và điều kiện ưu tiên có được định nghĩa trước không?

Không nên hứa “người bấm trước thắng” nếu hệ thống chỉ biết thứ tự yêu cầu hợp lệ được nguồn cấp quyền công nhận. Đồng hồ thiết bị, độ trễ mạng và tab mở trước không phải căn cứ tự động để thu hồi một quyền đã cấp đúng chính sách.

### 6.2. Chính sách công bằng và an toàn nguồn là hai tiêu chí độc lập

| Tiêu chí | Câu hỏi nghiệm thu | Ví dụ sai |
| :--- | :--- | :--- |
| An toàn nguồn | Tổng phần hàng được hứa đồng thời có vượt phần đủ điều kiện không? | Hai quyền cùng giữ chiếc cuối |
| Đúng thứ tự ưu tiên | Người được chọn có đúng quy tắc đã công bố không? | Chọn yêu cầu đến sau dù quy tắc yêu cầu hợp lệ trước |
| Khả năng giải thích | Có bằng chứng cho kết luận và lý do không? | Chỉ còn nhãn “thắng” không biết theo chính sách nào |
| Trải nghiệm nhất quán | Các kênh có nói đúng quyền đang có không? | Trang đơn báo hết hàng trong khi quyền hợp lệ vẫn được bảo vệ |
| Khả năng phục hồi | Mất phản hồi có làm khách mất quyền hoặc phát sinh quyền thứ hai không? | Khách thử lại và được giữ thêm một chiếc |

Một cơ chế không bán vượt vẫn có thể thực hiện sai ưu tiên. Ngược lại, sắp xếp đúng danh sách chờ nhưng không bảo vệ phần nguồn lúc cấp quyền vẫn có thể hứa vượt. Tiêu chí nghiệm thu phải kiểm cả hai thay vì chỉ đếm có đúng một người thành công.

Nếu nghiệp vụ không bảo đảm thứ tự tuyệt đối giữa các yêu cầu đồng thời, phải công bố phạm vi bảo đảm thực tế. Có thể yêu cầu “mỗi phần nguồn chỉ có tối đa một quyền thắng, có thể truy vết quyết định”, thay vì tuyên bố công bằng theo một mốc hệ thống không chứng minh được.

## 7. Bảo vệ các bất biến trước và sau điểm quyết định

### 7.1. Bất biến theo nguồn, dòng và danh tính

Trong ví dụ không có nhận vượt tồn, với một phần nguồn đã loại trừ hàng không bán và dự phòng:

```text
Quyền còn hiệu lực bảo vệ trên nguồn <= Nguồn đủ điều kiện có thể bảo vệ

Phần nhu cầu được hứa phải có đúng nguồn quyền giải thích được.
Phân bổ con nằm trong quyền cha không bị cộng thành quyền thứ hai.
Cùng lần xác nhận + cùng nội dung không tạo thêm quyền khi gửi lại.
Quyền hết/đã nhả/đã tiêu thụ không được tái dùng bằng một bản tin cũ.
```

Công thức cụ thể phụ thuộc mô hình tồn. Không cộng hàng đã xuất vào quyền giữ còn hiệu lực rồi kết luận vượt. Với hàng vật lý đã xuất, phải đối chiếu chứng từ tiêu thụ nguồn riêng. Khi bán theo nguồn tương lai, giới hạn phải theo đợt nguồn và thời điểm đã cam kết, không lấy tồn hiện tại làm mẫu số giả.

### 7.2. Bất biến của chuyển quyền và chấp nhận

- Chuyển giữ tạm sang quyền theo đơn phải giữ quan hệ kế thừa; cùng một đơn vị nhu cầu không bị trừ khả dụng hai lần.
- Chấp nhận chỉ dùng quyền đúng chủ thể, nội dung và phần lượng; không mượn một quyền của tab khác chỉ vì cùng khách.
- Hết hạn và chuyển sang cam kết cạnh tranh phải có một kết quả hiệu lực. Không vừa bảo vệ theo đơn vừa giải phóng cùng phần để khách khác dùng.
- Đổi nguồn có thể cần bảo vệ đích trước khi bỏ nguồn, nhưng phần bảo vệ chuyển tiếp phải có mục đích và không được hiểu thành hai nhu cầu mua độc lập.
- Chấp nhận đơn thất bại không đủ để nhả mọi quyền bằng suy đoán. Phải xác minh trạng thái và phạm vi chưa tiêu thụ của từng quyền.

### 7.3. Hàng, mã ưu đãi và tiền không dùng chung một số đếm

Một lần mua có thể chỉ có một đơn nhưng bị giữ tồn hai lần hoặc trừ hạn mức mã hai lần. Vì vậy phải có các sổ đối chiếu riêng:

| Sổ | Điều cần chứng minh |
| :--- | :--- |
| Ý định và đơn | Một lần xác nhận hợp lệ dẫn tới đúng một kết luận và không tạo thêm đơn được chấp nhận khi gửi lại |
| Quyền hàng | Đúng nguồn, dòng và lượng; chỉ một quyền có hiệu lực cho cùng nhu cầu; không vượt nguồn |
| Quyền ưu đãi | Đúng điều kiện và hạn mức; phát lại không trừ lượt lần hai |
| Thanh toán | Đúng lần thử và khoản thu thực; không khởi tạo thu mới chỉ vì mất kết quả đặt |
| Bù và hoàn | Mỗi nghĩa vụ chỉ được giải quyết đúng số tiền/quyền; kết quả chưa rõ không được nhân thành nghĩa vụ mới |

Việc giải phóng quyền hàng không tự khôi phục lượt mã nếu chính sách không cho. Hoàn tiền không tự nhập hàng về kho. Những quan hệ này cần đặc tả nhưng không được dùng thay bằng chứng quyết định ai đang có quyền hàng.

## 8. Ví dụ hoàn chỉnh: hai khách cùng xác nhận chiếc bình cuối

### 8.1. Dữ kiện và chính sách của ca chính

Cửa hàng có bốn áo AO-TRANG-M và một bình BT-XANH-500 tại kho A, đều đạt chất lượng và được phép bán. Không có dự phòng hoặc quyền khác. Không nhận vượt tồn, không có nguồn thay thế và không dùng kho ảo.

Khách A xác nhận PI-A/v1 gồm hai áo giá 300.000 đồng/chiếc và một bình giá 200.000 đồng. Mã giảm 10% tiền hàng đã đủ điều kiện, giảm 80.000 đồng; phân bổ 60.000 cho dòng hai áo và 20.000 cho bình. Phí giao cả đơn là 30.000 đồng. Tổng phải trả là 750.000 đồng. Mỗi áo thực trả 270.000 và bình thực trả 180.000 đồng.

Khách B xác nhận PI-B/v1 chỉ mua một bình, giá 200.000 đồng và phí giao 20.000 đồng, không dùng mã; tổng 220.000 đồng. A và B cùng thấy ảnh chụp có một bình. Các ca tiền của hai khách được theo dõi độc lập, không cộng thành doanh thu của đơn A.

Chính sách áp dụng cho ca:

- Giữ tạm tại cửa xác nhận mua, trước khi mời thanh toán; chỉ cấp đủ tập đã xác nhận.
- Thứ tự ưu tiên tính theo yêu cầu hợp lệ được nguồn phân xử tiếp nhận, không theo giờ trên trình duyệt.
- Giữ tạm có hạn D do nguồn có thẩm quyền công bố; không tự gia hạn khi gửi lại.
- Chấp nhận đơn trả trước khi quyền còn hiệu lực, đúng bản xác nhận, quyền mã còn hợp lệ và khoản thu đã được xác minh.
- Khi được chấp nhận, quyền tạm được chuyển thành quyền thực hiện của đơn; không áp lại hạn tạm để giải phóng đơn đã nhận.
- Trả một áo đủ điều kiện sau giao được hoàn 270.000; không hoàn phí giao, không tính lại mã trên phần khách giữ. Nhận trả và đánh giá chất lượng là các bước riêng.

### 8.2. Diễn tiến của ca chính

| Mốc | Sự kiện/bằng chứng | Kết luận về quyền | Điều được nói với khách |
| :--- | :--- | :--- | :--- |
| E1 | A và B đọc ảnh chụp cùng có một bình | Chưa ai có quyền chỉ từ ảnh chụp | Số khả dụng tham khảo theo mốc hiển thị |
| E2 | Nguồn nhận PI-A/v1 hợp lệ trước PI-B/v1 | Chưa kết luận nếu chưa chốt cấp | Đang xử lý yêu cầu |
| E3 | D-A-01 cấp H-A cho hai áo và một bình, có hạn D-A | A có quyền tạm; khả dụng áo 2, bình 0 | Đã giữ đúng tập hàng đến hạn đã nêu |
| E4 | Nguồn xét PI-B/v1, không còn bình đủ điều kiện | B không được cấp bình, không có cam kết giao | Bình không còn khả dụng cho lần mua này |
| E5 | Phản hồi E3 về A bị mất; A gửi lại đúng PI-A/v1 | Phát lại D-A-01 và H-A; không cấp thêm | Hiển thị lại đúng quyền, không mời tạo lần mua mới |
| E6 | PAY-A được xác minh đã thu 750.000 trước cửa chấp nhận; H-A và quyền mã còn hợp lệ | Chấp nhận O-A/v1, chuyển cùng quyền sang thực hiện | Đơn đã được chấp nhận theo tập hàng và tổng tiền đã xác nhận |
| E7 | Thông báo thu PAY-A được gửi lại | Không đổi số quyền, số đơn và số thu | Không có khoản thu hay đơn thứ hai |
| E8 | Xuất/giao lần một một áo; lần hai một áo và một bình | Quyền được tiêu thụ theo đúng chứng từ; không nhả thêm khả dụng | Theo dõi hai lần giao, không chia thành hai lần mua |
| E9 | Nhận trả một áo, duyệt hoàn và kiểm tra áo đạt | Hoàn 270.000; nhập bán lại một áo theo bằng chứng kho | Tiến trình trả và hoàn được hiển thị riêng |

E3 là điểm quyết định quyền tạm trên bình cuối trong mô hình đã chọn. E6 là điểm chấp nhận cam kết bán. Không dùng E1, E2, thao tác bấm của A hoặc riêng PAY-A để thay E3/E6. Khi E6 xảy ra, A không cần tranh lại chiếc bình với một ý định mới vì quyền hợp lệ đã được bảo vệ cho chính PI-A/v1.

### 8.3. Sổ hàng theo từng mốc

| Mốc | Áo vật lý | Áo giữ hiệu lực | Áo khả dụng | Bình vật lý | Bình giữ hiệu lực | Bình khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trước E3 | 4 | 0 | 4 | 1 | 0 | 1 |
| Sau cấp H-A | 4 | 2 | 2 | 1 | 1 | 0 |
| Sau chấp nhận O-A | 4 | 2 | 2 | 1 | 1 | 0 |
| Sau xuất lần một | 3 | 1 | 2 | 1 | 1 | 0 |
| Sau xuất lần hai | 2 | 0 | 2 | 0 | 0 | 0 |
| Sau nhận áo trả, còn chờ kiểm tra | 3 | 0 | 2 | 0 | 0 | 0 |
| Sau kết luận áo trả đạt và cho bán lại | 3 | 0 | 3 | 0 | 0 | 0 |

Ở mốc nhận trả chờ kiểm tra, một áo nằm trong hàng chưa được phép bán. Vì vậy áo vật lý bằng ba nhưng khả dụng vẫn hai; không được hiểu bảng này là mọi vật lý trừ giữ đều có thể bán ở mọi trạng thái chất lượng.

Không có tăng khả dụng khi chuyển H-A sang quyền theo đơn. Xuất làm giảm cả vật lý và phần giữ tương ứng, không tạo hàng tự do. Chỉ bước cho bán lại hàng trả mới tăng khả dụng của áo thêm một. Bình của B chưa từng được giữ nên B không có quyền để giải phóng.

### 8.4. Sổ tiền và quyền lợi của O-A

```text
Tiền hàng trước giảm = 2 × 300.000 + 200.000 = 800.000
Giảm được chấp thuận = 80.000
Tiền hàng thực trả = 720.000
Tổng đã thu = 720.000 + 30.000 = 750.000

Hoàn một áo theo phân bổ gốc = 300.000 − 30.000 = 270.000
Thu ròng sau hoàn thành công = 750.000 − 270.000 = 480.000
Giá trị hàng khách giữ = 270.000 + 180.000 = 450.000
450.000 + phí giao không hoàn 30.000 = 480.000
```

Nếu lệnh hoàn đang chờ thì không được ghi thu ròng thực tế đã giảm xuống 480.000. Phải trình bày 750.000 đã thu, 270.000 nghĩa vụ/đang hoàn và kết quả giao dịch hiện có. Gửi lại thông báo hoàn thành công không hoàn lần hai.

### 8.5. Sản phẩm bàn giao để kiểm chứng điểm quyết định

| Phạm vi | Bằng chứng bắt buộc | Kết quả cuối của ca chính |
| :--- | :--- | :--- |
| Lần xác nhận | PI-A/v1 cùng nội dung đã ràng buộc; PI-B/v1 độc lập | Gửi lại A không thành ý định mới |
| Phân xử bình cuối | D-A-01, thứ tự theo chính sách và nguồn có thẩm quyền | H-A có bình 1; B không được cấp |
| Chấp nhận | O-A/v1 trỏ đúng quyết định, quyền và căn cứ tiền/ưu đãi | Một đơn A được chấp nhận |
| Tiêu thụ quyền | Chứng từ hai lần xuất chỉ đúng phần áo/bình của H-A | Không giải phóng phần đã xuất |
| Hậu mãi | Dòng trả trỏ một áo đã giao; quyết định chất lượng và hoàn riêng | Nhập bán lại 1 áo, hoàn 270.000 |
| Đối chiếu | Các sổ đơn, quyền, mã, thu/hoàn và kho | Không có tác động lặp; tiền ròng 480.000 và áo khả dụng 3 |

Bốn lựa chọn cần giải thích trong buổi chốt yêu cầu:

1. **Ưu tiên tại nguồn phân xử:** tránh dùng giờ máy khách để phủ nhận quyền mà hệ thống đã công nhận hợp lệ.
2. **Ràng buộc quyền với PI-A/v1:** bảo vệ đúng hai áo và một bình, không cho đổi nội dung ngầm rồi dùng lại quyền.
3. **Tách cửa quyền tạm và cửa chấp nhận:** khách biết quyền đang có giới hạn nào; đội tiền không dùng riêng khoản thu để kết luận chắc chắn có đơn.
4. **Kế thừa quyền khi chấp nhận:** hết hạn tạm cũ không được nhả hàng đã cam kết, và chuyển quyền không chiếm nguồn lần hai.

### 8.6. Nhánh kiểm chứng khi tiền đến sau cửa hiệu lực

Tách khỏi ca chính: H-A hết và đã được giải phóng trước cửa chấp nhận; B sau đó được cấp bình và có O-B hợp lệ. Khi PAY-A được xác minh đã thu 750.000, không có nguồn thay và không nhận chờ hàng, kết luận phải là không chấp nhận giỏ gốc của A và xử lý một nghĩa vụ hoàn 750.000. O-B không bị sửa chỉ vì thông báo tiền A đến muộn. Khi hoàn còn chờ, ghi riêng số đã thu và số đang hoàn; chỉ khi thành công mới đối chiếu thu ròng nhánh A bằng 0. Nhánh này không cộng với lần hoàn áo 270.000 của ca chính.

Ba tiêu chí bàn giao cần chứng minh bằng chính các sổ nguồn:

- **Cho trước** D-A-01 đã cấp đúng H-A nhưng phản hồi mất, **khi** nhận lại PI-A/v1 cùng nội dung, **thì** phát lại cùng quyết định và tình trạng hiện tại, không tăng lượng giữ hay lượt mã.
- **Cho trước** ca chính đã qua E6, **khi** nhận công việc hết hạn tạm cũ, **thì** giữ nguyên quyền theo O-A và không mở thêm một bình khả dụng.
- **Cho trước** nhánh A hết quyền và O-B hợp lệ, **khi** nhận hai thông báo cùng PAY-A, **thì** ghi một khoản thu 750.000 và một nghĩa vụ hoàn tương ứng; không tạo đơn A, quyền hàng mới hoặc hai khoản hoàn độc lập.

## 9. Các nhánh ngoại lệ phải tách khỏi ca chính

### 9.1. A hết quyền trước khi chấp nhận, B được cấp sau đó

Trong nhánh độc lập này, H-A đã hết hiệu lực và nguồn xác nhận giải phóng đúng phần chưa tiêu thụ. Sau đó B được cấp chiếc bình và được chấp nhận hợp lệ. PAY-A đến muộn với kết quả thu thành công.

Không lấy thời điểm thu của A, một màn hình thanh toán thành công hoặc số tiền lớn hơn để tước bình của B. A cần được đối chiếu tiền và kết luận theo chính sách đã chọn: nếu không còn nguồn mới hợp lệ, không chấp nhận giỏ gốc; tạo nghĩa vụ hoàn phần đã thu theo đúng hồ sơ. Nếu cho phục hồi bằng nguồn mới, phải có một quyền mới đủ điều kiện và quyết định rõ trước khi cam kết, không “hồi sinh” H-A bằng sửa hạn.

Một phương án chỉ bán áo cho A không phải bản phát lại của PI-A/v1. Phải tính lại giá, mã và phí của tập mới, đưa khách xác nhận nếu chính sách yêu cầu, đồng thời kiểm soát khoản thu cũ. Không vừa hoàn toàn bộ khoản thu gốc vừa dùng cùng khoản đó làm căn cứ thanh toán cho đơn mới mà không có nghiệp vụ điều phối rõ.

### 9.2. A mất phản hồi cấp quyền, cả hai tab đều gửi lại

Không coi hai tab là hai khách mua mới. Nếu cùng PI-A/v1 và nội dung giống nhau, kết quả phải cùng H-A. Nếu một tab đã đổi số lượng thành ba áo nhưng vẫn dùng PI-A/v1, kết luận là xung đột dữ kiện; không sửa quyền cũ và không tạo H-A mới âm thầm.

Nếu kết quả cấp quyền chưa rõ ở cả hai tab, giao diện phải cho tra cứu cùng yêu cầu. Một phản hồi kỹ thuật lỗi không chứng minh nguồn chưa cấp. Yêu cầu nhả “cho chắc” cũng phải kiểm trạng thái; không được nhả một quyền đã chuyển thành cam kết đơn.

### 9.3. B bị thu tiền dù không được cấp hàng

Đây là sai lệch cần xử lý, không phải bằng chứng B thắng. Trong một nhánh riêng, PAY-B đã thu 220.000 nhưng PI-B không được chấp nhận và không có quyền bình. Hồ sơ phải ghi nghĩa vụ hoàn 220.000, theo dõi giao dịch hoàn đến kết quả cuối và không tạo quyền nhả giả cho B.

Đối chiếu cuối nhánh B: đã thu 220.000, đã hoàn thành công 220.000, thu ròng 0; giữ bình 0, xuất bình 0. Các con số này không cộng vào O-A để giải thích tiền của A. Nếu kết quả thu của B mới là ủy quyền chưa thu thì hướng xử lý có thể là hủy quyền thu, không ghi hoàn tiền mặt chưa từng thu.

### 9.4. Quyền hợp lệ nhưng kho phát hiện bình hỏng

Đã quyết định A có quyền không làm chiếc bình hỏng thành nguồn đủ chất lượng. Phải ghi sai lệch nguồn sau cam kết, chặn bán thêm phần không đủ điều kiện và xử lý phương án thay nguồn, chờ, đổi hoặc hủy theo chính sách và sự chấp thuận cần có.

Không sửa lịch sử D-A-01 thành “A chưa từng thắng” để tránh trách nhiệm cam kết. Cũng không tự lấy một quyền đang hợp lệ của khách khác để bù nếu chính sách không cho. Đây là ngoại lệ thực hiện sau quyết định, khác với việc hai yêu cầu cạnh tranh trước cửa cấp quyền.

### 9.5. Ưu đãi hết lượt trong khi còn hàng

Quyền hàng thắng không bảo đảm quyền mã thắng. Nếu bản xác nhận bắt buộc gồm mã và mã không còn được cấp, không được chấp nhận với giá cao hơn mà khách chưa đồng ý. Hướng xử lý phụ thuộc hợp đồng: tiếp tục bảo vệ tạm trong giới hạn cho phép để mời xác nhận phương án mới hoặc giải phóng đúng quyền không dùng.

Cần đối chiếu cả quyền hàng lẫn quyền ưu đãi trong quyết định cuối, không chỉ nói “còn một bình nên đã đặt xong”. Một lần gửi lại không được tiêu thụ thêm lượt mã hoặc làm kéo dài quyền hàng vô hạn.

## 10. Đặc tả phản hồi và quyền thao tác quanh điểm quyết định

### 10.1. Bảng kết quả cho khách và vận hành

| Kết quả hiện có | Khách nên thấy gì? | Hành động được phép tiếp theo | Điều phải tránh |
| :--- | :--- | :--- | :--- |
| Chưa tiếp nhận đủ yêu cầu hợp lệ | Chỉ rõ phần cần xác nhận/sửa | Hoàn thiện bản xác nhận | Giữ hàng vô hạn từ yêu cầu thiếu |
| Đang phân xử, chưa có kết luận | Đang xử lý, có mã tra cứu nếu đã cấp | Tra cứu/gửi lại cùng danh tính | Mời tạo yêu cầu mới vì cho rằng thất bại |
| Đã cấp quyền tạm | Đúng tập hàng và hạn/cửa hiệu lực | Trả tiền hoặc tiếp tục bước được phép | Nói đơn đã chắc chắn nếu còn điều kiện |
| Không được cấp | Tập nào không khả dụng và phương án có thể chọn | Chờ hàng, sửa giỏ hoặc lần mua mới có xác nhận | Tự thu tiền hoặc đổi tập hàng |
| Đã chấp nhận | Bản cam kết và tổng tiền đúng phiên | Theo dõi, sửa/hủy qua luồng riêng | Cho bộ đếm tạm cũ nhả quyền |
| Tiền có nhưng chưa có kết luận đơn | Thông tin trung thực về đang đối chiếu | Tra cứu, hỗ trợ; không ép trả tiền lại | Tuyên bố “chưa trả tiền” hoặc “chắc chắn có hàng” |
| Ngoại lệ sau chấp nhận | Phạm vi ảnh hưởng và phương án xử lý | Quyết định có thẩm quyền, lưu bằng chứng | Xóa lịch sử cam kết hoặc chuyển thiệt hại sang khách khác |

Thông điệp không cần kể toàn bộ cơ chế phân xử, nhưng phải nêu đúng điều khách có thể dựa vào để hành động. Khách đã có quyền tạm không nên được hướng dẫn bấm mua lại bằng khóa mới. Khách đã thua không nên bị hứa chắc sẽ có hàng chỉ vì đã đăng ký nhận tin.

### 10.2. Can thiệp của nhân viên không thay thế quy tắc nguồn

Nhân viên có thể được phép xử lý ngoại lệ, cấp quyền từ nguồn khác, hủy hoặc gia hạn trong hạn mức. Quyền đó phải có phạm vi, lý do, thẩm quyền và dấu vết. Không cho nút “xác nhận thủ công” bỏ qua kiểm soát nguồn hoặc lấy hàng đã bảo vệ cho đơn khác mà không có quyết định được cho phép.

Nếu có chính sách ưu tiên đặc biệt, phải chỉ rõ nguồn dành cho ưu tiên và cách xử lý các quyền đã cấp trước đó. Thay đổi chính sách không mặc nhiên ghi lùi hiệu lực để đổi người thắng của một quyết định đã chốt.

## 11. Tiêu chí nghiệm thu tập trung vào bằng chứng quyết định

Các tiêu chí dưới đây kiểm kết quả nghiệp vụ, không ấn định thuật toán triển khai:

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | Một bình đủ điều kiện, chưa có quyền | Hai ý định hợp lệ cùng xin một bình | Tổng quyền hiệu lực không vượt 1; từng ý định có kết luận hoặc trạng thái chưa rõ truy được |
| AC02 | Chính sách ưu tiên yêu cầu hợp lệ tại nguồn | Yêu cầu A được xếp trước B theo bằng chứng thẩm quyền | Người được chọn tuân thủ chính sách, không dựa giờ trình duyệt |
| AC03 | A đã có H-A hợp lệ, B cũng thấy ảnh chụp cũ | B xin cùng phần nguồn | Không cấp thêm bình dựa trên ảnh chụp cũ |
| AC04 | D-A-01 đã chốt nhưng phản hồi mất | A gửi lại cùng danh tính/nội dung | Trả đúng kết luận gốc, không giữ thêm và không tiêu thụ mã lần hai |
| AC05 | PI-A/v1 đã gắn với hai áo và một bình | Gửi lại cùng mã nhưng ba áo | Báo xung đột; không sửa quyền hay đơn gốc |
| AC06 | Quyền tạm còn hiệu lực và đủ các điều kiện | Chấp nhận đơn theo đúng bản xác nhận | Kế thừa quyền, không trừ khả dụng lần hai |
| AC07 | Quyền tạm cạnh tranh giữa chấp nhận và hết hạn | Hai quyết định được xử lý gần nhau | Chỉ một kết quả hiệu lực cho cùng phần; không vừa nhả vừa bảo vệ theo đơn |
| AC08 | Quyền A đã nhả và B được cấp hợp lệ | Tiền hoặc thông báo cũ của A đến | Không tự tước quyền B; mở hướng phục hồi/hoàn theo bằng chứng |
| AC09 | Tiền A chưa rõ, kết quả cấp quyền cũng chưa rõ | Khách mở lại checkout | Có tra cứu cùng ý định; không tự mở lần thu và quyền giữ độc lập thứ hai |
| AC10 | Mô hình chỉ nhận đủ giỏ | Chỉ cấp được áo, không cấp được bình | Không xác nhận toàn giỏ hoặc tự tạo đơn thiếu bình |
| AC11 | Phương án mua phần còn hàng làm mất mã | Khách đồng ý tập mới | Tính đúng giá/phí/mã của tập mới, gắn đúng lần xác nhận và quyền |
| AC12 | Hàng đã xuất theo quyền đơn | Bản tin hết hạn tạm cũ đến | Không tăng khả dụng bằng cách nhả phần đã xuất |
| AC13 | Hai tên kho dùng cùng một bể nguồn | Hai kênh cạnh tranh | Không cộng đôi nguồn; tổng cam kết vẫn trong năng lực thực |
| AC14 | Một quyền cấp kho có phân bổ lô | Tổng hợp hàng bị bảo vệ | Không cộng cha và con như hai quyền độc lập |
| AC15 | B đã thu 220.000 nhưng không được nhận đơn | Hoàn tiền và nhận bản tin hoàn lặp | Thu ròng B bằng 0, không xuất hàng/nhả quyền giả và không hoàn lần hai |
| AC16 | O-A giao đủ rồi trả một áo đạt | Hoàn theo ca chính | Hoàn 270.000, tiền ròng 480.000, nhập bán lại một áo; không mở lại quyền giữ gốc |
| AC17 | Quyền đã cấp đúng nhưng nguồn phát hiện hỏng | Vận hành xử lý thiếu bảo đảm | Giữ lịch sử cam kết, ghi ngoại lệ và quyết định phương án có thẩm quyền |
| AC18 | Nhân viên được phép xử lý ngoại lệ có hạn mức | Xác nhận thủ công | Vẫn có bằng chứng nguồn và phạm vi; không cho lách bất biến hàng bằng một nhãn |

Bộ kiểm thử phải quan sát đủ danh tính ý định, quyết định, quyền hàng, lượt mã và khoản thu/hoàn. “Chỉ có một mã đơn” chưa chứng minh chỉ giữ một lần hoặc chỉ thu một lần. “Tổng tồn cuối bằng ban đầu trừ giao” cũng chưa chứng minh không từng hứa vượt trong khoảng giữa.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa |
| :--- | :--- | :--- |
| Chọn người thắng theo giờ bấm do trình duyệt gửi | Đồng hồ sai hoặc dữ liệu không đáng tin làm đổi ưu tiên | Chốt mốc và nguồn có thẩm quyền; giữ bằng chứng thứ tự hợp lệ |
| Coi ảnh chụp “còn một” là quyền | Hai khách cùng tin mình được bảo đảm | Tách thông tin tham khảo khỏi kết luận cấp quyền |
| Tạo mã đơn rồi gửi thông báo nhận hàng chắc chắn trước cửa chấp nhận | Lời hứa vượt bằng chứng | Dùng nhãn tiếp nhận/chờ xác nhận đúng mô hình |
| Ai trả tiền trước đều thắng bất kể quyền đã cấp | Tước hàng của người đang được bảo vệ, hoặc hứa vượt | Kiểm cả quyền hiện hành và cửa chấp nhận; xử lý tiền muộn riêng |
| Gửi lại đúng yêu cầu nhưng chạy cấp quyền lần nữa | Giữ gấp đôi hàng và giảm khả dụng giả | Phát lại theo danh tính và nội dung; đối chiếu tác động riêng |
| Cùng khóa, giỏ đổi vẫn sửa quyền cũ | Dùng quyền của tập này cho tập khác, sai giá và lượng | Báo xung đột, tạo luồng xác nhận mới có kiểm soát |
| Chấp nhận bằng quyền đã hết vì khách mở màn hình trước hạn | Cam kết trên nguồn đã cấp cho người khác | Kiểm hiệu lực tại cửa có thẩm quyền; không dùng đồng hồ màn hình làm căn cứ |
| Chuyển giữ tạm sang đơn bằng một lần giữ thêm | Trừ nguồn hai lần cho cùng nhu cầu | Ghi quan hệ kế thừa hoặc thay thế đúng mô hình |
| Hết hạn cũ nhả cả phần đã xuất | Tạo hàng ảo và cho người khác đặt món không còn | Xác định trạng thái quyền và lượng chưa tiêu thụ trước mọi nhả |
| Chỉ kiểm tổng đơn mà bỏ qua lượt mã, quyền và tiền | Một đơn nhưng nhiều tác động trùng | Đối chiếu từng sổ và bằng chứng nguồn |
| Tự rút gọn giỏ vì chỉ giữ được một phần | Khách nhận tập/giá/ưu đãi khác điều đã xác nhận | Lập phương án, tính lại và lấy xác nhận theo chính sách |
| Nhân viên đổi nhãn “đã nhận” để vượt kiểm tra nguồn | Không còn căn cứ giải thích lời hứa, phát sinh tranh chấp | Ràng buộc can thiệp bằng nguồn, quyền, lý do và thẩm quyền |

## Bài thực hành

Các bài dưới đây là bốn tình huống độc lập. Chính sách, giá và nguồn của một bài không tự chuyển sang bài khác.

### Bài 1. Người bấm sớm và người được tiếp nhận hợp lệ trước

**Dữ kiện.** Có một bình đủ điều kiện, không dự phòng. Chính sách cấp quyền tạm theo thứ tự yêu cầu hợp lệ tại nguồn có thẩm quyền. A bấm lúc thiết bị hiển thị 09:00:01, B bấm lúc thiết bị hiển thị 09:00:02. Nguồn xác nhận B/v1 hợp lệ trước A/v1 và cấp H-B cho một bình. Chưa có khoản thu nào.

**Yêu cầu đầu ra.** Chọn ai có quyền tạm; nêu hai điều chưa được kết luận; viết phản hồi ngắn cho A và B; chỉ ra bằng chứng phải giữ. Có nên thu hồi H-B chỉ vì ảnh chụp giờ trên máy A không?

<details>
<summary>Tự đối chiếu bài 1</summary>

B có quyền tạm theo H-B vì chính sách dùng thứ tự hợp lệ tại nguồn, không dùng giờ máy khách. Chưa được kết luận B có đơn đã chấp nhận nếu còn điều kiện; cũng chưa được kết luận A đã thu tiền hoặc có quyền trên bình.

Có thể báo B: “Đã giữ một bình cho lần xác nhận B/v1 đến hạn nguồn công bố; tiếp tục bước thanh toán.” Báo A: “Bình không còn khả dụng cho lần mua này; bạn có thể chọn phương án khác.” Phải giữ B/v1, kết luận cấp H-B, phạm vi, nguồn, hiệu lực, chính sách và kết luận của A. Ảnh giờ máy A không đủ căn cứ thu hồi quyền đã cấp đúng hợp đồng; nếu muốn một chính sách ưu tiên khác, cần thay chính sách cho phạm vi hiệu lực phù hợp chứ không đổi kết quả cũ tùy ý.

</details>

### Bài 2. Phản hồi cấp quyền mất và một tab đổi số lượng

**Dữ kiện.** Nguồn có ba áo đủ điều kiện. PI-C/v1 xin hai áo, đã được cấp H-C số lượng 2 nhưng phản hồi về khách mất. Tab T1 gửi lại PI-C/v1 với hai áo. Tab T2 gửi cùng PI-C/v1 nhưng ba áo. Không có giao dịch tiền hoặc quyền khác.

**Yêu cầu đầu ra.** Lập bảng kết quả cho T1/T2; tính khả dụng sau từng phản hồi; nêu liệu có được tạo H-C-2 hoặc sửa H-C thành 3 không. Viết hai tiêu chí nghiệm thu.

<details>
<summary>Tự đối chiếu bài 2</summary>

| Đầu vào | Kết quả | Quyền hàng sau xử lý | Khả dụng |
| :--- | :--- | :--- | ---: |
| T1 đúng PI-C/v1, hai áo | Phát lại kết luận gốc | H-C vẫn 2 | 1 |
| T2 cùng danh tính, ba áo | Xung đột nội dung | H-C vẫn 2 | 1 |

Không tạo H-C-2 vì T1 không phải ý định mới. Không sửa thành 3 vì quyền đã ràng buộc với bản xác nhận hai áo. Muốn mua thêm phải đi qua luồng có xác nhận và kiểm nguồn hiện tại; không khẳng định luôn mua thêm được.

- Cho trước H-C đã cấp, khi T1 gửi lại, thì mã quyết định/quyền gốc được trả về và tổng lượng giữ vẫn 2.
- Cho trước PI-C/v1 đã ràng buộc hai áo, khi T2 đổi thành ba, thì có kết quả xung đột và không thay số giữ, giá hoặc đơn gốc.

</details>

### Bài 3. Tiền đến sau khi quyền hết và chiếc cuối đã thuộc người khác

**Dữ kiện.** Một bình. H-D đã hết và được giải phóng trước khi có đơn chấp nhận. Sau đó H-E được cấp và O-E đã được chấp nhận hợp lệ. PAY-D được xác minh đã thu 220.000 đồng, thông báo đến sau kết luận của O-E. Không có nguồn thay, không nhận chờ hàng; chính sách nhánh này hoàn toàn bộ nếu không thể chấp nhận ý định D. Hệ thống nhận hai bản tin thành công cho cùng PAY-D.

**Yêu cầu đầu ra.** Nêu kết luận nguồn và cam kết cho D/E; thiết kế hồ sơ tiền tối thiểu; tính tiền ròng D khi hoàn xong; nêu điều không được làm khi hoàn đang chờ. Bản tin thu thứ hai có làm thay người thắng không?

<details>
<summary>Tự đối chiếu bài 3</summary>

E giữ cam kết hợp lệ. D không được chấp nhận trên H-D đã hết; PAY-D không làm hồi sinh quyền hoặc tước hàng của E. Hồ sơ tối thiểu liên kết ý định D, H-D và bằng chứng hết, PAY-D 220.000 đã thu, quyết định không chấp nhận và một nghĩa vụ hoàn 220.000 cùng các lần thử/kết quả.

Khi hoàn thành công, thu D 220.000 trừ hoàn 220.000 bằng 0. Khi hoàn đang chờ, phải giữ nghĩa vụ và hạn mức đang xử lý, không tạo một nghĩa vụ mới hoặc một lệnh hoàn độc lập chỉ vì chưa thấy tiền về. Hai thông báo cùng PAY-D chỉ xác nhận một khoản thu; không tăng số thu lên 440.000 và không đổi quyền E.

</details>

### Bài 4. Bàn giao cả quyết định tranh hàng và hậu mãi của đơn thắng

**Dữ kiện.** Kho có sáu cốc và một bình, tất cả được bán. F xác nhận ba cốc giá 100.000 đồng/chiếc và một bình giá 200.000 đồng; mã giảm 50.000 được phân bổ 30.000 cho cốc và 20.000 cho bình. Phí cả đơn 20.000. G cũng xin bình nhưng được nguồn phân xử sau F. F được giữ đủ, trả tiền và chấp nhận khi quyền còn hiệu lực. Sau đó giao đủ; F trả một cốc, được hoàn theo phân bổ gốc, không hoàn phí, không tính lại mã. Cốc trả được xác nhận đạt và cho bán lại. Có một lần gửi lại xác nhận mua và một bản tin hoàn lặp.

**Yêu cầu đầu ra.** Bàn giao: (1) hai cửa quyết định và bằng chứng; (2) kết quả cho F/G; (3) bảng nguồn trước giữ, sau giữ, sau xuất, sau trả đạt; (4) số đã thu, hoàn, ròng và giá trị khách giữ; (5) bốn tiêu chí kiểm chứng chống tác động lặp và không đổi cam kết sai.

<details>
<summary>Tự đối chiếu bài 4</summary>

Cửa cấp quyền chốt H-F cho ba cốc và một bình theo PI-F/v1; cửa chấp nhận O-F kiểm cùng quyền còn hiệu lực và điều kiện tiền/mã. H-F không phải một đơn chắc chắn trước cửa thứ hai. G không được cấp bình; không tự động có đơn được chấp nhận. Cần giữ mã quyết định, chính sách thứ tự, nội dung xác nhận, nguồn, quyền/hạn, căn cứ tiền và liên kết kế thừa khi chấp nhận.

| Mốc | Cốc vật lý | Cốc giữ | Cốc khả dụng | Bình vật lý | Bình giữ | Bình khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ban đầu | 6 | 0 | 6 | 1 | 0 | 1 |
| Sau giữ | 6 | 3 | 3 | 1 | 1 | 0 |
| Sau xuất đủ | 3 | 0 | 3 | 0 | 0 | 0 |
| Sau trả đạt và cho bán lại | 4 | 0 | 4 | 0 | 0 | 0 |

Tiền hàng gốc 500.000, giảm 50.000 còn 450.000; cộng phí 20.000, thu 470.000 đồng. Mỗi cốc thực trả 90.000; hoàn một cốc 90.000, thu ròng 380.000. Khách giữ hai cốc 180.000 và bình 180.000, tổng 360.000; cộng phí 20.000 bằng 380.000 đồng.

Bốn tiêu chí mẫu:

1. Cùng PI-F/v1 và nội dung gửi lại trả đúng H-F/O-F, không tạo thêm đơn, giữ hàng hoặc trừ mã.
2. Khi chuyển sang cam kết, khả dụng cốc/bình vẫn 3/0; không giảm thành 0 hoặc âm do giữ lần hai.
3. Sau xuất, bản tin hết hạn tạm cũ không nhả ba cốc và một bình đã tiêu thụ; quyền G không được tạo từ hàng ảo.
4. Bản tin hoàn lặp vẫn chỉ ghi hoàn 90.000; nhập bán lại một cốc chỉ dựa chứng từ chất lượng, không dựa số thông báo tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chỉ một người được cấp quyền” vẫn chưa chứng minh hệ thống làm đúng chính sách ưu tiên?
2. Trong mô hình giữ tạm trước, bằng chứng nào phân biệt quyền có điều kiện với cam kết bán đã chấp nhận?
3. Tại sao trả đúng mã quyết định gốc nhưng không cho biết quyền hiện đã hết vẫn có thể gây sai nghiệp vụ?
4. Hai tên kho cùng trỏ một bể nguồn ảnh hưởng thế nào đến việc xác định điểm phân xử?
5. Vì sao tổng tiền hoặc thời điểm thu sớm hơn không tự cho phép thay người đang có quyền hợp lệ?
6. Sau khi đơn đã xuất đủ, vì sao bản tin hết hạn tạm và kết quả hoàn tiền đều không phải căn cứ tự tăng tồn khả dụng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Một người thắng chỉ chứng minh một phần điều kiện an toàn nguồn. Hệ thống vẫn có thể chọn sai người so với thứ tự hợp lệ hoặc nhóm ưu tiên đã công bố. Cần đối chiếu quyết định với nguồn thời gian, tập yêu cầu đủ điều kiện và phiên chính sách, không chỉ đếm số người thành công.
2. Quyền tạm có mã quyền, phần nguồn, lượng và cửa hiệu lực; nó chưa chứng minh tiền hoặc quyền mã đã đủ. Cam kết bán cần quyết định chấp nhận đơn gắn đúng bản xác nhận, quyền còn hiệu lực và bằng chứng các điều kiện còn lại. Sự tồn tại của mã đơn sớm không thay quyết định này.
3. Kết luận gốc trả lời lần cấp từng xảy ra thế nào; trạng thái hiện tại trả lời còn được thanh toán, chấp nhận hay phải tra cứu nữa không. Che việc hết quyền có thể khiến khách trả tiền dựa trên một bảo đảm không còn, dù hệ thống không tạo quyền thứ hai.
4. Phải phân xử trên bể nguồn thật dùng chung thay vì cho từng tên kho tự hứa độc lập. Nếu không hợp nhất phạm vi quyền để đối chiếu, hai cửa có thể đều cấp chiếc cuối. Tên hiển thị không tạo thêm năng lực nguồn; các phân bổ trong cùng quyền cũng không được cộng đôi.
5. Tiền chứng minh tác động tài chính, không chứng minh còn hàng đúng phạm vi. Dùng nó để đổi người thắng có thể tước cam kết hợp lệ hoặc bán vượt. Khi quyền hết, cần nguồn mới và quyết định phục hồi hợp lệ, hoặc xử lý nghĩa vụ tiền theo chính sách, thay vì sửa lịch sử người thắng.
6. Quyền đã tiêu thụ bởi chứng từ xuất không còn là lượng có thể nhả. Hoàn tiền chỉ giải quyết nghĩa vụ tài chính, không chứng minh hàng đã về hoặc được bán lại. Muốn tăng nguồn bán phải có chứng từ nhận trả và kết luận chất lượng/phát hành bán tương ứng, hoặc một biến động nguồn khác có căn cứ.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ phần nhu cầu, biến thể, lượng, bể nguồn và điều kiện chất lượng/giao để biết các yêu cầu có thật sự tranh cùng hàng không.
- [ ] Tách được tiếp nhận, cấp quyền và chấp nhận; mỗi nhãn trên giao diện trỏ đúng bằng chứng đã có.
- [ ] Định nghĩa mốc ưu tiên tại nguồn có thẩm quyền, điều kiện đủ hợp lệ và cách xử lý khi không phân biệt được thứ tự.
- [ ] Chứng minh đồng thời tổng quyền không vượt nguồn và người được chọn đúng chính sách đã công bố.
- [ ] Mỗi quyền ràng buộc đúng chủ thể, bản xác nhận, dòng, lượng, phạm vi nguồn và cửa hiệu lực.
- [ ] Cùng danh tính/cùng nội dung phát lại kết luận gốc kèm trạng thái hiện tại; nội dung đổi có kết quả xung đột, không sửa ngầm quyền cũ.
- [ ] Kết quả chưa rõ có đường tra cứu/đối chiếu, không tự cấp quyền mới, nhả quyền hoặc khởi tạo thu mới vì mất phản hồi.
- [ ] Chuyển quyền tạm sang đơn không trừ nguồn lần hai; cạnh tranh hết hạn/chấp nhận có đúng một kết quả hiệu lực cho cùng phần.
- [ ] Ca người khác đã được chấp nhận không bị lật chỉ bởi tiền đến muộn; nghĩa vụ hoàn theo nguồn thu được theo dõi đến kết quả cuối.
- [ ] Đối chiếu riêng ý định/đơn, lượng giữ/xuất, lượt ưu đãi và thu/hoàn; một mã đơn không che được tác động trùng ở sổ khác.
- [ ] Các ca thiếu một phần, kho ảo và phân bổ cha/con không tạo lời hứa vượt nguồn hoặc tập hàng/giá mà khách chưa xác nhận.
- [ ] Xuất, nhận trả, chất lượng và tiền hoàn có căn cứ riêng; khách thua không được xem thông tin riêng của người thắng qua phản hồi hoặc tra cứu.

## 12. Chốt yêu cầu bằng một câu có thể chứng minh

Thay vì “khách đặt trước sẽ được hàng”, một kết luận bàn giao rõ hơn là:

> Với từng lần xác nhận hợp lệ và tập nguồn đủ điều kiện, nguồn phân xử công nhận một quyết định cấp quyền theo chính sách đã công bố. Quyền chỉ bảo vệ đúng chủ thể, nội dung, số lượng và thời hạn của nó. Cam kết bán chỉ được chấp nhận tại cửa đã định khi các điều kiện cần còn đúng; gửi lại không tạo tác động mới, tiền đến muộn không tự thay người đã được cam kết hợp lệ.

Để kiểm chứng câu này, người đọc phải đi được từ một lời hứa trên màn hình về đúng quyết định và quyền nguồn, rồi đi tiếp tới số lượng đã xuất, phần giải phóng, hàng trả và các khoản tiền liên quan. Ngược lại, từ một quyền bình cuối cũng phải biết nó phục vụ ý định nào, đã chuyển sang đơn hay đã hết, và vì sao những yêu cầu cạnh tranh khác không được nhận cùng lời hứa.

Điểm quyết định không chỉ là một dấu thời gian để chọn người thắng. Nó là ranh giới trách nhiệm giữa điều khách yêu cầu, phần nguồn cửa hàng thực sự bảo vệ và cam kết cửa hàng cho phép khách tin cậy.

## Tài liệu tham khảo

1. [commercetools — Carts API, InventoryMode](https://docs.commercetools.com/api/projects/carts): Tra các chế độ kiểm tồn và giữ theo giỏ để đối chiếu thời điểm bảo vệ nguồn; không coi cấu hình một nền tảng là chính sách ưu tiên chung.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra phân biệt khả dụng, cam kết, không được bán và hàng đang về khi xác định phạm vi nguồn có thể hứa.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra nhận diện yêu cầu gửi lại và nội dung xung đột; cơ chế chống lặp thanh toán không thay bằng chứng cấp quyền hàng hoặc lịch sử cam kết của nhà bán.
