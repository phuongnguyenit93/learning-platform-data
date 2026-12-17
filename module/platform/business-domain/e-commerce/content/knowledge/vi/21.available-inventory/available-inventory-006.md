# Phân tích mức dự phòng và hạn mức bán dành riêng cho từng kênh

> **Trọng tâm bài học:** Phân chia quyền nhận đơn giữa các kênh sau khi xác định đúng hàng đủ điều kiện, giữ theo đơn và mức dự phòng. **Nguyên tắc cốt lõi:** Một quyền chưa dùng chỉ thuộc đúng một phần cấp tại một thời điểm; chuyển, giữ, hủy và trả phải có bằng chứng để không tăng nguồn ảo hoặc lấy mất cam kết hợp lệ.

## Mục tiêu học tập

- Phân biệt dự phòng rủi ro, phần dành riêng cho kênh, giữ theo đơn và trần bán theo kỳ bằng phạm vi và sự kiện tiêu dùng quyền.
- Tính nguồn nhận mới và lập bảng phân bổ không trừ chồng giữa nguồn tổng, phần riêng và phần dùng chung.
- Đặc tả điều chuyển, tăng dự phòng và hoàn trả quyền theo phiên chính sách, kể cả khi cạnh tranh sản phẩm cuối.
- Đối chiếu số lượng qua giữ, xuất, hủy và nhận trả, đồng thời giữ nguyên căn cứ ưu đãi và tiền hoàn của đơn cũ.
- Viết tiêu chí nghiệm thu chứng minh yêu cầu hoặc thông báo lặp không tạo thêm quyền, đơn, lượt ưu đãi hoặc khoản hoàn.

## 1. Còn hàng trong kho không có nghĩa mọi kênh đều được nhận thêm đơn

Website, sàn và cửa hàng trực tiếp có thể cùng bán một nguồn hàng. Nếu mỗi nơi đều lấy số “còn sáu” để nhận sáu đơn độc lập, doanh nghiệp có thể hứa mười tám chiếc dù chỉ có sáu chiếc thực sự được phép bán. Ngược lại, nếu mỗi nơi đều tự trừ thêm một mức dự phòng từ số đã được trung tâm làm ròng, hàng có thể vẫn nằm kho nhưng không kênh nào nhận được đơn.

Vấn đề không được giải quyết chỉ bằng một ô cấu hình “tồn an toàn”. Cần phân biệt ba quyết định: **giữ lại một phần vì rủi ro**, **dành quyền nhận đơn cho một kênh** và **cấp quyền giữ cho một đơn cụ thể**. Chúng tác động đến nhau nhưng không phải ba khoản hàng độc lập để cộng hoặc trừ tùy ý.

Phân tích nghiệp vụ phải trả lời được:

- Sau hàng không đủ điều kiện, quyền giữ đang hiệu lực và dự phòng, còn bao nhiêu quyền nhận mới?
- Mỗi kênh được dùng phần nào, theo mô hình riêng hay dùng chung?
- Khi kênh hết hạn mức nhưng kênh khác còn dư, ai được chuyển quyền, chuyển phần nào và khi nào có hiệu lực?
- Khi nhận đơn, hủy, xuất, trả, cách ly hoặc thay đổi chính sách, số của từng kênh phải đổi thế nào?
- Làm sao chứng minh không bán trùng sản phẩm cuối, không giữ thêm khi khách gửi lại và không sửa sai giá hoặc tiền hoàn?

Bài tập trung vào phân tích tồn và quyền nhận đơn của thương mại điện tử, không lặp lại kiến thức BA nền tảng hoặc mở rộng thành hoạch định kho tổng thể. Các mức dự phòng, thời hạn và số tiền trong ví dụ là giả định ca học tập, không phải mức tối ưu hay quy định chung của nhà bán.

## 2. Tách dự phòng, phần dành riêng và quyền giữ theo đơn

### 2.1. Từ điển cần chốt trước khi dùng số

| Khái niệm | Ý nghĩa để quyết định | Không được hiểu thành |
| :--- | :--- | :--- |
| Tồn vật lý trong phạm vi | Lượng đang ở mã, kho và tình trạng được xét | Tất cả đều được mở nhận đơn |
| Hàng không đủ điều kiện | Hàng lỗi, cách ly hoặc chưa được phép bán | Một mức dự phòng kinh doanh |
| Quyền giữ đang hiệu lực | Lượng đã cấp cho đơn hoặc lần xác nhận cụ thể, chưa xuất | Phần trống dành cho kênh |
| Dự phòng chung | Phần đủ điều kiện nhưng chủ động chưa mở nhận mới vì rủi ro | Hàng hỏng hoặc hàng đã giữ cho khách |
| Phần dành riêng của kênh | Quyền nhận mới chưa dùng mà chỉ kênh đó được sử dụng | Hàng vật lý mới tồn tại thêm |
| Phần dùng chung | Quyền chưa dành riêng, kênh đủ điều kiện được xin cấp | Một bản sao của tổng tồn ở mỗi kênh |
| Điều chuyển hạn mức | Dời quyền chưa dùng giữa các phần | Di chuyển hàng giữa hai kho |
| Trần bán theo kỳ | Giới hạn cộng dồn theo ngày hoặc chương trình | Số tồn còn nhận mới tại một mốc |

Ví dụ, “dành hai chiếc cho quầy” thường có nghĩa website không được tự dùng hai quyền đó. Hàng chưa nhất thiết được lấy khỏi kệ kho chung. Nhưng “khách A đã giữ hai chiếc” là nghĩa vụ với một phạm vi đơn cụ thể, có điều kiện giải phóng hoặc hết hạn riêng.

Nếu chỉ dùng một tên “reserved” cho cả phần kênh chưa dùng và giữ theo đơn, báo cáo có thể tính một chiếc hai lần. Khi đổi tỷ lệ phân bổ, người vận hành cũng có thể thu hồi nhầm phần đã thuộc về khách.

### 2.2. Dự phòng có nhiều lớp nhưng không được trừ mơ hồ

Có thể có dự phòng chung trên nguồn và dự phòng bổ sung cho kênh có độ trễ cao. Phải ghi rõ lớp nào đã được trừ và cơ sở tính của lớp sau.

- **Dự phòng chung:** bảo vệ trước sai lệch kiểm kê hoặc cập nhật chậm trên cùng nguồn. Trừ một lần trước khi phân quyền cho các kênh.
- **Dự phòng bổ sung của kênh:** có thể làm số công bố nhỏ hơn phần quyền thực đã cấp. Đây là lớp bổ sung được quyết định riêng, không phải nhân lại dự phòng chung.
- **Phần dành riêng vì mục tiêu kinh doanh:** bảo vệ khả năng phục vụ của một kênh. Phần này có thể được chuyển theo chính sách, nhưng không nên gọi lẫn là hàng lỗi hoặc dự phòng rủi ro.

Không gộp ba ý vào một ô “safety stock” rồi để từng tích hợp tự suy. Nếu mục tiêu là ưu tiên quầy, phải nêu đây là quyền dành riêng của quầy; nếu mục tiêu là giảm rủi ro thiếu hàng, phải nêu lượng nào không mở cho mọi kênh.

### 2.3. Hạn mức tồn và hạn mức chương trình là hai sổ

Một kênh có thể còn ba quyền tồn nhưng đã bán đủ trần hai mươi sản phẩm trong ngày. Khi đó vẫn không nhận thêm theo chương trình. Ngược lại, còn trần kinh doanh không chứng minh còn hàng.

Hủy một đơn trước xuất có thể trả lại quyền tồn nhưng không trả lại lượt theo kỳ nếu chính sách quy định như vậy. Vì thế cần tách sự kiện tính lượt, thời điểm chốt, phạm vi kỳ và quy tắc hoàn lại của từng loại. Không dùng một biến “remaining” thay cả hai.

## 3. Công thức nguồn và nguyên tắc không trừ chồng

### 3.1. Mô hình dùng trong bài

Xét một mã hàng tại một kho, đơn vị chiếc và cùng thời điểm đối chiếu. Không nhận nợ hàng, chưa cộng nguồn dự kiến nhập. Hàng không đủ điều kiện và quyền giữ trong mô hình đơn giản là các phần không chồng lấn.

- Q: hàng vật lý trong kho, gồm phần đã giữ và phần không bán được.
- U: hàng vật lý chưa đủ điều kiện nhận đơn.
- H: quyền giữ hiệu lực cho hàng chưa xuất, mỗi đơn vị chỉ tính một lần.
- B: mức dự phòng chung mong muốn trên phần đủ điều kiện.
- E: tổng quyền nhận mới còn có thể phân.

```text
E = max(0, Q - U - H - B)
```

Không áp công thức vào tên trường nguồn mà chưa kiểm tra nghĩa. Nếu nguồn “available” đã trừ H hoặc B, trừ thêm lần nữa là sai. BA cần yêu cầu ví dụ trước–sau khi giữ và xuất để xác minh nguồn trả số gộp hay số ròng.

Nếu Q − U − H nhỏ hơn B, chỉ mở nhận mới bằng 0 không có nghĩa mục tiêu dự phòng đã đạt. Phải hiển thị khoảng thiếu và quyết định xử lý. Không tự xóa giữ của khách để làm số cân.

Nếu Q − U − H âm, đó là thiếu nguồn hoặc sai lệch bằng chứng, cần đối soát cam kết. Không chỉ ép số công bố về 0 rồi coi như vấn đề biến mất.

### 3.2. Chia quyền từ E

Với mô hình riêng cứng, gọi R_web, R_san, R_quay là số quyền nhận mới chưa sử dụng dành riêng cho từng kênh; S là phần dùng chung chưa cấp.

```text
R_web + R_san + R_quay + S = E
```

Nếu có phần chưa phân bổ và chưa được dùng chung thì phải thể hiện thành một phần riêng trong phương trình. Không để nó biến mất hoặc tự coi mọi kênh đều được dùng.

Giữ một chiếc từ phần riêng web làm H tăng 1, E giảm 1 và R_web giảm 1. Không trừ thêm từ S nếu nguồn cấp đã là phần riêng. Giữ từ dùng chung thì S giảm 1; hồ sơ phải lưu đúng nguồn quyền để hoàn trả sau này.

Xuất một chiếc đã giữ làm Q giảm 1 và H giảm 1, nên E không đổi. Nếu xuất lại trừ hạn mức thêm một lần thì một sản phẩm đã tiêu tốn hai quyền.

### 3.3. Không cộng các số cùng dựa vào nguồn chung

Nếu web và sàn đều có thể xin tối đa bốn chiếc từ cùng phần chung bốn chiếc, hai con số “có thể nhận tối đa 4” không cộng thành tám. Chúng là giới hạn của từng yêu cầu khi xét riêng, không phải hai nguồn đã dành độc lập.

Báo cáo phải phân biệt số cộng được giữa kênh, như các R riêng, và số không cộng được, như khả năng tối đa có dùng nguồn chung. Chỉ đổi nhãn hiển thị mà không đổi cách tính sẽ tiếp tục dẫn tới hứa quá nguồn.

## 4. Chọn mô hình phân bổ theo điều kiện kinh doanh

### 4.1. Dành riêng cứng

Kênh chỉ dùng phần của mình. Khi hết phần, kênh phải dừng nhận, xin chuyển hoặc dùng một nguồn khác thực sự hợp lệ. Việc kho còn quyền dành cho kênh khác không tự cho phép lấy.

Ưu điểm là bảo vệ được mục tiêu dịch vụ, dễ giải thích khi có cam kết theo kênh. Đổi lại, hàng có thể nằm ở kênh ít nhu cầu trong khi nơi khác mất cơ hội bán. Cần thời hạn xét lại và quy tắc chuyển phần dư; không sửa bằng cách cho mọi kênh tự lấy ngoài phần đã cấp.

### 4.2. Dùng chung hoàn toàn

Mọi kênh đủ điều kiện xin từ một nguồn chung. Hàng được tận dụng tốt hơn nhưng kênh nhanh có thể lấy hết. Điểm chốt cấp quyền phải bảo vệ chung nguồn; mỗi kênh tự giảm một bản sao của tồn không tạo ra bảo vệ đồng thời.

Một con số công bố thấp hơn phần quyền đã cấp có thể giảm rủi ro từ độ trễ, nhưng phải chốt cách xử lý đơn mà kênh ngoài đã nhận trước khi báo về. Không được coi số hiển thị thấp là bằng chứng rằng sẽ không bao giờ bán vượt.

### 4.3. Tối thiểu dành riêng cộng phần chung

Ví dụ bảo vệ web 2, sàn 1 và để chung 3. Cần quyết định kênh dùng phần riêng trước hay phần chung trước. Hai cách này tạo kết quả khác nhau khi một kênh ít hoạt động rồi quay lại.

Nếu web dùng chung trước, phần web 2 vẫn nguyên nhưng sàn có thể hết quyền chung. Nếu mục tiêu là chia công bằng phần dư sau mức tối thiểu, thứ tự đó phải được các bên chấp thuận. Không để đội triển khai tự chọn theo thứ tự gọi màn hình.

### 4.4. Hạn mức mềm có mượn

Kênh hết phần có thể xin mượn từ phần cho phép. “Mềm” không có nghĩa bỏ giới hạn. Mỗi quyết định chuyển cần ghi:

1. Nguồn cho mượn, đích nhận, số lượng và phiên phân bổ.
2. Phần chuyển là quyền chưa dùng, không phải hàng đã giữ cho khách.
3. Điều kiện, trần và thẩm quyền phê duyệt.
4. Thời điểm có hiệu lực và cách phân xử khi hai bên cùng muốn quyền cuối.
5. Quy tắc trả lại khi hủy, hết hạn giữ hoặc kết thúc chương trình.

Mượn bằng một ghi chú nhưng không giảm phần trống ở nguồn tạo ra hai quyền từ một chiếc. Chuyển thành công phải là một quyết định cân đối nguồn–đích, không phải hai lời nhắn không liên kết.

### 4.5. Bảng quyết định để thảo luận

| Điều kiện | Câu hỏi cần chốt | Hướng có thể chọn |
| :--- | :--- | :--- |
| Có cam kết tối thiểu cho kênh | Bảo vệ quyền còn trống hay bảo đảm lượng bán? | Riêng hoặc tối thiểu cộng chung |
| Nhu cầu dao động nhanh | Chấp nhận độ trễ cấp quyền đến đâu? | Chung hoặc mềm có điều kiện |
| Kênh ngoài dùng số công bố trễ | Ai chịu và xử lý rủi ro đơn về muộn? | Phần cấp bảo vệ, số công bố có dự phòng |
| Có trần số bán trong chương trình | Đếm ở giữ hay chấp nhận, hủy có trả lượt không? | Thêm sổ trần theo kỳ |
| Cần ưu tiên quầy | Có được thu hồi quyền web chưa dùng không? | Riêng với quy tắc chuyển rõ |

Không cần ép mọi mã hàng dùng một mô hình. Nhưng tại một mốc, mỗi mã–nguồn–kênh phải biết chính sách nào có hiệu lực. Không đổi mô hình sau khi thấy ai thắng quyền cuối.

## 5. Đặc tả mức dự phòng có căn cứ và phiên bản

### 5.1. Một mức dự phòng phải đi cùng phạm vi

| Nhóm thông tin | Nội dung tối thiểu | Lỗi được ngăn |
| :--- | :--- | :--- |
| Nguồn | Mã, kho hoặc nhóm kho, đơn vị, tình trạng | Cộng nguồn không thay thế được |
| Tập kênh | Các kênh, chương trình được phục vụ | Kênh mới tự dùng phần chưa cấp |
| Cách tính B | Cố định/tỷ lệ, cơ sở, làm tròn | Mỗi nơi tính một số |
| Hiệu lực | Phiên cũ/mới, mốc áp dụng, người duyệt | Không giải thích được lúc đổi chính sách |
| Nguồn ròng | Đã trừ H, U hoặc B chưa | Trừ hai lần |
| Thiếu mục tiêu | Dừng nhận mới, cảnh báo, xử lý cam kết | Âm thầm xóa giữ |
| Vượt dự phòng | Có hay không, ai quyết định, mức tối đa | Ngoại lệ trở thành cửa bán thường xuyên |
| Xét lại | Điều kiện kiểm kê, nhu cầu hoặc độ trễ thay đổi | Giữ mãi mức không còn phù hợp |

Không bịa một tỷ lệ “chuẩn ngành” để thay quyết định kinh doanh. Cần cung cấp dữ liệu rủi ro, mức dịch vụ và chi phí bỏ lỡ bán cho chủ thể có quyền quyết định. Các số trong bài chỉ kiểm chứng cơ chế.

### 5.2. Tỷ lệ và làm tròn cũng là chính sách

Dự phòng 10% trên 13 chiếc cho ra 2 nếu làm tròn lên, 1 nếu làm tròn xuống. Cần chỉ rõ cơ sở có gồm hàng đã giữ hay không, và khi nào tính lại.

Hai kho mỗi kho 5 chiếc: tính 10% rồi làm tròn lên ở từng kho cho ra 1 + 1 = 2; tính trên nhóm 10 chiếc một lần cho ra 1. Đây là hai chính sách khác nhau, không phải sai số được tự bỏ.

Cấp tính phải phù hợp khả năng phục vụ. Nếu đơn chỉ giao được từ K1, không dùng số dư K2 để hứa cho khách rồi hy vọng điều chuyển kịp.

### 5.3. Tăng B không được lấy mất giữ hợp lệ

Giả sử còn ba quyền nhận mới đã phân web 2, sàn 1. Tăng B thêm hai khiến chỉ còn một quyền nhận mới. Bảng cấp cũ không thể tiếp tục có tổng ba.

Cần chọn phần trống nào được thu hồi theo ưu tiên, và phiên phân bổ mới có hiệu lực cùng quyết định chính sách. Nếu một đơn đang xin giữ, phải phân xử theo điểm chốt. Đơn đã giữ hợp lệ theo phiên cũ không tự mất quyền vì cấu hình mới đến sau.

Nếu không còn đủ phần trống để đạt mức mong muốn, dừng nhận thêm và quản lý khoảng thiếu. Không sửa H xuống để giả vờ đã có đủ dự phòng.

## 6. Hợp đồng hạn mức và quy tắc điều chuyển

### 6.1. Từ lời nói sang quy tắc có thể kiểm tra

Một dòng phân bổ phải cho biết kênh nào, nguồn nào, lượng còn trống bao nhiêu, phiên nào, khoảng hiệu lực nào và điều kiện sử dụng gì. Trần bán theo kỳ, nếu có, nằm cạnh nhưng không thay thế quyền tồn.

Ví dụ hợp đồng:

> Phiên AL-06 cấp web 3, sàn 2, quầy 1 từ mã BT-500 tại K1 sau khi đã trừ dự phòng chung hai chiếc. Kênh chỉ nhận trong phần được cấp. Mượn cần quyết định chuyển phần chưa dùng. Giữ theo đơn giảm phần trống một lần; xuất phần đã giữ không giảm lần hai. Hủy trước xuất trả quyền về kênh sở hữu tại lúc giữ, trừ khi quyết định chuyển có quy tắc hoàn trả khác được công bố.

Hợp đồng này không có nghĩa cấp sáu chiếc cho từng kênh. Cũng không có nghĩa một kênh có quyền sửa giá, thu tiền hoặc phê duyệt hoàn chỉ vì được cấp quyền tồn.

### 6.2. Chọn đúng một nơi nhận lại quyền hủy

Có thể thiết kế:

- Trả về kênh sở hữu khi giữ: dễ đối chiếu và không tự đảo điều chuyển trước.
- Trả về nguồn trước mượn: phải lưu chuỗi nguồn và xem phiên nguồn còn hiệu lực không.
- Trả vào phần chung: phù hợp phân bổ động nhưng không còn bảo vệ chắc phần tối thiểu của kênh gốc.

Không trộn ba cách tùy màn hình. Một quyền chuyển web → sàn rồi được dùng cho đơn sàn chỉ được trả về một nơi khi hủy. Trả cả web và sàn làm nguồn tăng ảo.

### 6.3. Cạnh tranh giữa chuyển và nhận đơn

Nếu web đang có một quyền trống và sàn xin chuyển nó:

- Web giữ được trước khi quyết định chuyển chốt: chuyển không còn đủ nguồn, phải thất bại hoặc điều chỉnh theo chính sách.
- Chuyển chốt trước: web mất phần trống, sàn có quyền; yêu cầu web đến sau không được dùng số cũ để giữ thêm.

Đầu ra BA là điểm quyết định, bằng chứng phiên và kết quả quan sát được. Không nhất thiết chọn kiến trúc kỹ thuật cụ thể trong bài này, nhưng phải giữ bất biến một quyền chỉ có một nơi sử dụng tại một thời điểm.

Sơ đồ sau mô tả cửa quyết định cho một yêu cầu cấp quyền, không phải chuỗi gọi kỹ thuật bắt buộc. Nguồn và phiên được kiểm tra lại tại điểm chốt, vì kết quả xem trước có thể đã thay đổi khi yêu cầu tới nơi có quyền quyết định.

```mermaid
flowchart TD
    A["Nhận yêu cầu giữ hoặc chuyển quyền"] --> B["Xác minh danh tính, dữ kiện và phạm vi nguồn"]
    B --> C{"Yêu cầu đã có kết quả hiệu lực?"}
    C -- "Có, cùng dữ kiện" --> D["Trả kết quả đã chốt, không lặp tác động"]
    C -- "Chưa" --> E["Đọc Q, U, H, B và phiên cấp kênh"]
    E --> F{"Phần được phép còn đủ quyền trống?"}
    F -- "Có" --> G["Chốt một quyết định trên phiên còn hiệu lực"]
    F -- "Không" --> H{"Cho xin chuyển từ phần trống khác?"}
    H -- "Có" --> I["Xét phương án chuyển cân đối và thẩm quyền"]
    I --> G
    H -- "Không hoặc không đủ" --> J["Từ chối hoặc chờ xử lý, không lấy dự phòng ngầm"]
    G --> K{"Quyết định giữ hay chuyển?"}
    K -- "Giữ theo đơn" --> L["Tăng H, giảm đúng phần trống một lần"]
    K -- "Chuyển quyền" --> M["Giữ tổng E, lưu phiên và nơi trả quyền"]
```

Một quyết định chuyển thắng trước làm yêu cầu giữ ở nguồn phải đọc lại phần còn trống; một giữ hợp lệ thắng trước làm lượng xin chuyển không còn đủ. Cả hai không được cùng báo thành công trên một quyền, kể cả khi báo cáo tổng cuối ngày tình cờ cân.

### 6.4. Hết chương trình không xóa cam kết

Kết thúc phiên cấp kênh có thể thu hồi phần chưa dùng. Phần đã giữ cho đơn còn theo điều kiện của giữ đó; nếu đơn đã chấp nhận thì không dùng việc chương trình kết thúc để tự giải phóng.

Khi quyền giữ thực sự hết hạn sau khi phiên cấp kênh đóng, cần biết trả về chung, phiên kế tiếp hay phần chờ phân bổ. Không mở lại phiên cũ để kênh tiếp tục nhận ngoài thời hạn.

## 7. Bảng tác động của các sự kiện

Trong mô hình dưới, Q là vật lý gộp, U là phần không đủ điều kiện, H là giữ hiệu lực chưa xuất, B là dự phòng chung. Các hàng áp dụng theo điều kiện độc lập, không cộng các nhánh loại trừ nhau. Các mức tăng/giảm E trong bảng giả định trước và sau biến động vẫn đủ nguồn để đáp ứng B. Nếu đang thiếu mục tiêu dự phòng hoặc thiếu nguồn, phải tính lại công thức có chặn dưới tại 0: giải phóng một chiếc có thể chỉ bù phần thiếu mà chưa mở thêm quyền nhận mới.

| Sự kiện đã được công nhận | Q | U | H | E | Phần quyền trống | Điểm cần giữ rõ |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Giữ 1 từ phần riêng kênh k | Không đổi | Không đổi | +1 | −1 | R_k giảm 1 | Gắn đúng phạm vi đơn |
| Gửi lại giữ đã thành công | Không đổi | Không đổi | Không đổi | Không đổi | Không đổi | Trả kết quả cũ |
| Hủy 1 trước xuất, giải phóng thành công | Không đổi | Không đổi | −1 | +1 | Trả đúng một nơi | Không giải phóng phần đã xuất |
| Xuất 1 đã giữ | −1 | Không đổi | −1 | Không đổi | Không đổi | Không trừ quyền lần hai |
| Nhận trả 1 chờ kiểm tra | +1 | +1 | Không đổi | Không đổi | Không đổi | Nhận vật lý chưa mở bán |
| Duyệt hàng trả bán lại | Không đổi | −1 | Không đổi | +1 | Cấp một nơi theo chính sách | Không tăng Q lần nữa |
| Cách ly 1 đang tự do | Không đổi | +1 | Không đổi | Giảm nếu còn quyền | Thu hồi phần trống tương ứng | Nếu đã giữ thì xử lý cam kết riêng |
| Chuyển web 1 sang sàn | Không đổi | Không đổi | Không đổi | Không đổi | Web −1, sàn +1 | Tổng không tăng |
| Giảm B một chiếc | Không đổi | Không đổi | Không đổi | Tăng nếu đủ điều kiện | Phân thêm đúng một nơi | Không tăng tất cả kênh |
| Nhập thêm 1 bán được | +1 | Không đổi | Không đổi | +1 | Theo chính sách hiện hành | Không tự mở trần bán theo kỳ |

Nếu bán thẳng chưa giữ, phải có quy tắc riêng. Không dùng hàng “xuất đã giữ” cho trường hợp đó rồi bỏ mất một lần giảm nguồn. Tên chung “đồng bộ tồn” không thay được mô tả trạng thái trước–sau và chứng từ làm căn cứ.

## 8. Ví dụ hoàn chỉnh: ba kênh phân một nguồn bình

### 8.1. Dữ kiện ban đầu và giả định

Mã BT-500, kho K1, đơn vị chiếc. Q = 12 gồm hai chiếc cách ly U = 2, hai chiếc đã giữ cho các đơn cũ chưa xuất H = 2. Dự phòng chung B = 2. Không nhận nợ hàng, chưa có hàng dự kiến nhập.

```text
E = 12 - 2 - 2 - 2 = 6 quyền nhận mới
```

Phiên AL-06 cấp web 3, sàn 2, quầy 1, phần chung 0. Mô hình riêng cứng nhưng cho điều chuyển đã được phê duyệt. Ca chọn trả quyền hủy về kênh sở hữu tại lúc giữ; không tự trả về nơi trước điều chuyển. Hàng trả chỉ mở lại sau kiểm tra và quyền mới từ hàng trả đưa vào phần chung.

Các bình đồng nhất không cần mặc định có sê-ri. Mã giữ và mã đơn dùng để truy nguồn quyền, không tạo thêm hàng vật lý.

### 8.2. Nhận ba đơn đầu

- O-W1 từ web giữ hai chiếc.
- O-M1 từ sàn giữ một chiếc.
- O-C1 tại quầy giữ một chiếc.

| Mốc | Q | U | H | B | E | Web còn | Sàn còn | Quầy còn | Chung |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ban đầu | 12 | 2 | 2 | 2 | 6 | 3 | 2 | 1 | 0 |
| Sau O-W1 giữ 2 | 12 | 2 | 4 | 2 | 4 | 1 | 2 | 1 | 0 |
| Sau O-M1 giữ 1 | 12 | 2 | 5 | 2 | 3 | 1 | 1 | 1 | 0 |
| Sau O-C1 giữ 1 | 12 | 2 | 6 | 2 | 2 | 1 | 1 | 0 | 0 |

H = 6 gồm hai chiếc giữ cũ và bốn chiếc mới giữ. Các phần R còn trống chưa thuộc đơn nên không cộng vào H. Nếu báo cáo “đã dành web ba” bao gồm cả hai chiếc đã cấp cho O-W1, phải thể hiện quan hệ cha–con thay vì cộng cả ba và hai.

### 8.3. Điều chuyển và tranh quyền cuối

Web đồng ý chuyển một quyền trống sang sàn, qua TR-01. Khi có hiệu lực: web 0, sàn 2, E vẫn 2. Sàn nhận O-M2 giữ một, nên H = 7, E = 1, sàn còn 1.

Hai ý định độc lập P-M3 và P-M4 cùng xin chiếc cuối của sàn. Giả định P-M3 được chốt trước, tạo O-M3. Kết quả:

- O-M3 có một giữ hiệu lực; H = 8, E = 0, mọi phần nhận mới đều 0.
- P-M4 không được giữ, có kết quả hết quyền theo ca; số hiển thị cũ không cho phép chấp nhận.
- Gửi lại P-M3 cùng dữ kiện trả O-M3, không tăng H lên 9.
- P-M4 không được dùng B = 2 hoặc U = 2. Mở dự phòng, nếu được phép, phải có quyết định riêng trước một lần nhận mới hợp lệ.

Tại mốc này, 12 bình gồm 2 cách ly, 8 đã giữ và 2 dự phòng. “Kho vẫn còn bình” không chứng minh còn quyền nhận thêm.

### 8.4. Hủy một phần và xuất năm chiếc

O-W1 được chấp thuận hủy một trong hai chiếc trước xuất. Giải phóng một lần làm H = 8 → H = 7, E = 0 → E = 1, trả web 1. Sàn không tự dùng web 1 nếu chưa có quyết định chuyển mới.

Sau đó xuất năm chiếc thuộc các đơn mới còn hiệu lực: O-W1 một, O-M1 một, O-C1 một, O-M2 một, O-M3 một. Hai chiếc giữ cũ vẫn chưa xuất.

| Mốc | Q | U | H | B | E | Phần trống |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Sau O-M3 thắng | 12 | 2 | 8 | 2 | 0 | Không còn |
| Sau hủy O-W1 một | 12 | 2 | 7 | 2 | 1 | Web 1 |
| Sau xuất năm đã giữ | 7 | 2 | 2 | 2 | 1 | Web 1 |

Xuất không giảm E thêm năm vì đã trừ quyền lúc giữ. Cũng không tăng E năm khi H giảm vì Q đồng thời giảm năm.

### 8.5. Trả hàng và kiểm tra chất lượng

Khách O-M1 trả chiếc đã nhận. Nhận về chờ kiểm tra làm Q = 7 → Q = 8, U = 2 → U = 3; H = 2, B = 2, E vẫn 1. Web 1 không đổi, chưa có quyền mới của sàn.

Nếu kiểm tra đạt bán lại: U = 3 → U = 2, Q vẫn 8, E tăng lên 2. Quyền mới từ hàng trả vào chung theo chính sách ca: web 1, chung 1, sàn 0, quầy 0. Không tự đảo TR-01 hoặc cấp lại sàn 1 vì đây là nguồn quay về sau khi hàng đã xuất.

Nếu không đạt: giữ U = 3, E = 1, không mở quyền chung. Quyền hoàn tiền của khách vẫn theo chính sách trả, không tự bị từ chối chỉ vì hàng chưa bán lại được. Tồn và tiền liên quan nhưng không thay thế nhau.

### 8.6. Bản bàn giao để truy ngược

| Bằng chứng | Nội dung cần giải thích |
| :--- | :--- |
| AL-06 | Cơ sở Q/U/H/B, mô hình riêng, quy tắc chuyển và trả quyền |
| TR-01 | Một quyền web trống sang sàn, tổng E không đổi |
| Hồ sơ giữ | Đơn, lượng, kênh, nguồn quyền, trạng thái giữ/xuất/giải phóng |
| P-M3/P-M4 | Chỉ một giữ cuối hiệu lực; yêu cầu thua không lấy B hoặc U |
| Hủy O-W1 | Một chiếc trước xuất, trả web đúng một lần |
| Xuất hàng | Năm phạm vi nguồn, Q/H cùng giảm đúng số |
| Hồ sơ trả | Nhận chờ kiểm tra, kết quả chất lượng, cấp quyền mới |

Bốn quyết định thiết kế của bản bàn giao là:

1. **Trừ dự phòng chung trước khi chia:** AL-06 phân đúng E = 6, không phân toàn bộ Q = 12 rồi kỳ vọng từng kênh tự loại U, H và B. Một cơ sở chung giúp chứng minh tổng quyền đã cấp không vượt nguồn thật sự được phép nhận mới.
2. **Chuyển phần trống thay vì sửa đơn đã giữ:** TR-01 chỉ chuyển web 1 chưa dùng sang sàn; H của O-W1 không đổi. Nhờ đó mục tiêu tận dụng phần dư không lấy mất lời hứa với khách khác, và cạnh tranh giữ–chuyển có đúng một kết quả hiệu lực.
3. **Trả hủy về kênh sở hữu lúc giữ:** hủy một chiếc O-W1 trả web 1 đúng chính sách ca, không cộng thêm sàn 1 hoặc tự đảo TR-01. Lưu nguồn quyền của hồ sơ giữ giúp giải thích được kết quả thay vì đoán theo kênh đang dư hoặc đang thiếu.
4. **Xem hàng trả đạt là nguồn mới theo chính sách hiện hành:** sau xuất, quyền giữ cũ đã được tiêu dùng; nhận trả mới chỉ tạo hàng chờ kiểm tra. Chỉ kết quả đạt mới mở chung 1, vì trả về sàn theo lịch sử bán mà đồng thời mở chung sẽ sinh hai quyền từ một chiếc.

**Nhánh ngoại lệ cần bàn giao cùng ca:** nếu chiếc O-M1 trả bị xác nhận không đạt bán lại, hồ sơ cuối là Q = 8/U = 3/H = 2/B = 2/E = 1, chỉ web 1 và chung 0. Nếu đạt, hồ sơ cuối là Q = 8/U = 2/H = 2/B = 2/E = 2, gồm web 1 và chung 1. Hai nhánh loại trừ nhau, cùng giữ bằng chứng nhận trả một lần; không dùng việc hoàn tiền đã xong để chọn nhánh chất lượng.

| Điểm nghiệm thu bản bàn giao | Cho trước – Khi – Thì |
| :--- | :--- |
| Cấp quyền cuối | Cho trước sàn còn 1 sau O-M2; khi P-M3 và P-M4 cạnh tranh; thì chỉ O-M3 giữ 1 theo thứ tự đã chốt và P-M4 không dùng B hoặc U |
| Phản hồi bị mất | Cho trước P-M3 đã tạo O-M3; khi gửi lại cùng dữ kiện; thì trả O-M3 và H vẫn 8 tại mốc sau tranh quyền cuối |
| Xuất phần đã giữ | Cho trước H = 7 sau hủy O-W1; khi xuất năm phạm vi nêu ở mục 8.4; thì Q = 7/H = 2/E = 1, không giảm E thêm năm |
| Kiểm tra hàng trả | Cho trước nhận trả O-M1 mới ở trạng thái chờ; khi chưa có kết quả đạt; thì không mở chung 1, dù hồ sơ tiền có tiến triển riêng |


## 9. Tồn, ưu đãi và tiền không được thay thế nhau

### 9.1. Hết hạn mức không tự đổi giá đơn đã chấp nhận

Đơn đã được giữ và chấp nhận theo giá chốt không được tự tăng giá, đổi phí hoặc bỏ ưu đãi vì kênh về sau hết phần. Nếu mất nguồn do cách ly hoặc kiểm kê, đó là ngoại lệ thực hiện cam kết, cần phương án được chấp thuận.

Với yêu cầu chưa chấp nhận, có thể đề xuất kênh khác hoặc lần xác nhận mới nếu có nguồn. Phải nêu giá, phí, người bán và quyền ưu đãi có đổi không. Chuyển từ sàn sang website không tự mang theo mã chỉ dùng ở sàn hoặc quyền giữ của kênh khác.

### 9.2. Ví dụ tiền độc lập với nguồn bình

Đơn O-PAY web gồm hai áo giá gốc 300.000/chiếc và một bình 200.000. Giảm cấp đơn 80.000 phân áo 30.000 mỗi chiếc, bình 20.000. Tiền hàng thực trả 720.000, phí giao 30.000, đã thu 750.000. Ca không xét lại ưu đãi phần giữ và không hoàn phí khi trả một áo.

```text
Hoàn một áo = 300.000 - 30.000 = 270.000
Thu ròng sau hoàn thành công = 750.000 - 270.000 = 480.000
Hàng khách giữ = 270.000 + 180.000 = 450.000
450.000 + phí giao 30.000 = 480.000
```

Kho nhận áo chờ kiểm tra không mở quyền bán ngay. Khi đạt chất lượng, có thể cấp một quyền mới theo chính sách hiện hành; tiền hoàn vẫn dựa trên phân bổ chốt 270.000, không lấy giá hiện tại của kênh được cấp lại.

Gửi lại yêu cầu hoàn không tạo khoản 270.000 thứ hai. Gửi lại chứng từ nhận trả không tăng Q hai lần. Đây là ca độc lập, không cộng số áo vào 12 bình K1 ở mục 8.

### 9.3. Tiền đến muộn của yêu cầu thua quyền cuối

Không lấy quyền đã giữ hợp lệ cho khách thắng để hợp thức hóa đơn thua. Cần xác minh khoản thu và quyết định chấp nhận có hiệu lực. Trong nhánh không nhận đơn, theo dõi nghĩa vụ trả tiền và kết quả giao dịch riêng; “đã yêu cầu hoàn” chưa phải “đã hoàn thành công”.

Thông báo thu lặp cũng không tạo đơn mới. Phải liên kết cùng lần xác nhận và cùng giao dịch để bảo vệ riêng số đơn, lượng giữ, lượt ưu đãi và tiền.

## 10. Ngoại lệ làm lộ yêu cầu còn thiếu

### 10.1. Đơn ngoài hình thành từ số công bố cũ

Phân biệt đã gửi tồn mới, đối tác xác nhận đã nhận và đối tác dùng số đó khi khách chốt. Nếu sàn đã nhận đơn từ số cũ, cần chính sách rủi ro và người xử lý; không sửa thời điểm để giả vờ đây chỉ là một yêu cầu mới bị từ chối thông thường.

Dự phòng có thể giảm rủi ro nhưng không chứng minh bằng 0. Cần bằng chứng, cảnh báo và tiêu chí riêng cho đơn ngoài đã hình thành nhưng nguồn trung tâm không còn.

### 10.2. Cách ly hàng đang giữ

Nếu hàng bị cách ly đúng phần đã giữ, không vừa tính nó trong U độc lập vừa giữ nguyên mô hình không chồng lấn mà không giải thích. Cần ghi phần cam kết thiếu nguồn hoặc chuyển nguồn theo quy tắc.

Phải biết ai chọn nguồn thay, có đổi hẹn giao không và khách cần chấp thuận gì. Không âm thầm lấy giữ của đơn khác để làm đơn ưu tiên trông đúng.

### 10.3. Nhiều mã thương mại dùng cùng cấu phần

Một bộ quà và bình bán rời cùng dùng nguồn bình. Cấp hạn mức riêng cho từng mã không tự bảo vệ cấu phần. Nếu chỉ còn hai quyền bình mà bộ được cấp hai và bình rời được cấp hai thì đã vượt nguồn.

Cần truy nhu cầu về cấu phần chung; không coi bảng phân bổ kênh thay được kiểm soát quan hệ thành phần.

### 10.4. Chuyển kho không phải chuyển quyền kênh

Chuyển web → sàn không làm hàng di chuyển vật lý. Chuyển K1 → K2 làm đổi phạm vi và khả năng giao. Không tính chiếc đang đi đường là hàng tại chỗ ở cả hai kho.

Nếu nhận trước từ nguồn chuyển kho, phải có mô hình nguồn theo lịch và cam kết giao riêng, không đưa nó vào Q tại chỗ mà vẫn giữ nguyên giả định.

### 10.5. Khôi phục và thông tin đến sai thứ tự

Sau khôi phục, không khởi tạo lại hạn mức đầu ngày rồi bán tiếp. Cần đối chiếu giữ và điều chuyển đã có hiệu lực. Phiên phân bổ cũ đến sau không ghi đè phiên mới nếu không có quyết định đính chính hợp lệ.

Thiếu bằng chứng thì vào đối soát và hạn chế nhận mới trong phạm vi cần thiết. Không suy quyền mới chỉ bằng hạn mức cấu hình trừ số đơn đang nhìn thấy, vì có giữ chưa chấp nhận, đơn thiếu hoặc phần đã giải phóng.

## 11. Màn hình, bằng chứng và chỉ số cần bàn giao

### 11.1. Một số không phục vụ được mọi người

Khách cần lượng có thể xác nhận, điều kiện giữ và kết quả. Nhân viên kênh cần phần được dùng, phần xin thêm và lý do từ chối. Người điều phối cần nguồn, dự phòng, các phần riêng và ngoại lệ cam kết thiếu nguồn.

Số phải kèm phạm vi và mốc cập nhật nếu ảnh hưởng quyết định. “Đang xin chuyển” không hiển thị như “đã có quyền”. Nút xin thêm không cho phép nhận đơn trước khi quyết định có hiệu lực.

### 11.2. Dữ liệu tối thiểu để giải thích

| Bằng chứng | Cần truy được |
| :--- | :--- |
| Chính sách | B, mô hình, phạm vi, phiên và hiệu lực |
| Phân bổ | Quyền đầu, chuyển, phần trống theo kênh |
| Lần xác nhận | Chủ thể, kênh, dữ kiện đã xác nhận |
| Giữ theo đơn | Mã/kho/lượng, nguồn quyền, hạn và trạng thái |
| Tác động hàng | Giữ, giải phóng, xuất, trả, chất lượng, chứng từ |
| Tác động tiền | Thu, nghĩa vụ hoàn, giao dịch hoàn, kết quả |
| Ngoại lệ | Lý do, phạm vi, quyết định và người chịu trách nhiệm |

Bản xuất điều phối tồn không cần số thẻ hoặc dữ liệu cá nhân dư thừa. Quyền xem tồn không mặc nhiên cho sửa đơn hoặc duyệt hoàn.

### 11.3. Chỉ số phải tách nguyên nhân

Có thể theo dõi quyền trống nhưng không được dùng vì phân riêng, đơn bị từ chối do phần kênh, số lần chuyển, mức thiếu dự phòng, giữ hết hạn chưa giải phóng và cam kết thiếu nguồn đủ điều kiện.

Không dùng doanh thu cao để chứng minh phân bổ đúng nếu bán vượt. Cũng không dùng từ chối cao để kết luận bỏ dự phòng: phải tách hết hàng thật, hết phần kênh, dữ liệu chậm và trần chương trình.

## 12. Tiêu chí nghiệm thu theo lượng và quyền

Các tiêu chí áp dụng chính sách riêng cứng có điều chuyển của ca BT-500, trừ khi ghi khác.

| Mã | Cho trước | Khi | Kết quả kiểm chứng |
| :--- | :--- | :--- | :--- |
| AC-01 | Q = 12/U = 2/H = 2/B = 2 | Tính nguồn | E = 6; web 3+sàn 2+quầy 1=6 |
| AC-02 | B đã trừ ở nguồn | Cấp kênh | Không trừ lại B trên mọi kênh |
| AC-03 | Web 1, sàn 0 | Sàn xin1 | Không tự dùng web 1 |
| AC-04 | Web 1 trống | TR-01 chốt | Web−1, sàn+1; Q/U/H/E không đổi |
| AC-05 | Web giữ cạnh tranh với chuyển | Chốt quyết định | Chỉ một bên dùng quyền đó |
| AC-06 | Sàn còn 1 | Hai ý định độc lập xin | H tăng nhiều nhất 1; không lấy B/U |
| AC-07 | P-M3 đã tạo đơn giữ 1 | Gửi lại cùng dữ kiện | Cùng đơn, không thêm giữ/ưu đãi |
| AC-08 | O-W1 hủy 1 trước xuất | Thông báo lặp | H giảm và web tăng đúng 1 |
| AC-09 | Một chiếc đã giữ | Xuất | Q/H cùng giảm 1; E không đổi |
| AC-10 | Nhận trả chờ kiểm tra | Ghi nhận một lần | Q/U cùng tăng 1; E chưa tăng |
| AC-11 | Hàng trả đạt | Cấp lại | U giảm 1, E tăng 1, cấp một nơi |
| AC-12 | Hàng trả không đạt | Xét bán lại | Không tăng E; tiền theo quyết định riêng |
| AC-13 | Tăng B | Đổi phiên | Thu hồi phần trống, không xóa giữ hợp lệ |
| AC-14 | Phiên kênh đã kết thúc | Giữ hết hạn hợp lệ | Trả một nơi, không mở phiên cũ |
| AC-15 | Thu muộn của yêu cầu thua | Đối soát | Không chiếm giữ khách thắng; theo dõi tiền |
| AC-16 | Nguồn dùng nhiều mã/kênh | Kiểm tổng | Không cấp vượt cấu phần, không cộng số chung |

Không chỉ kiểm số cuối bằng 0. Cần chứng minh không có lúc cùng quyền được cấp hai lần rồi một bên hoàn trả để che sai. Khi ca có ưu đãi và tiền, đọc cả sổ đó, không coi số đơn bằng 1 là đủ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Phần riêng và giữ theo đơn cùng tên | Cộng chồng hoặc thu hồi giữ khách | Tách R trống và H theo đơn, nối nguồn cấp |
| Trừ B ở tổng và từng kênh | Khóa hàng thừa | Ghi cấp tính và nghĩa nguồn ròng |
| Mỗi kênh được E độc lập | Bán vượt khi cùng chốt | Chia riêng hoặc dùng chung có kiểm soát |
| Cộng mức tối đa dùng chung | Báo cáo tăng nguồn ảo | Đánh dấu số không cộng được |
| Mượn bằng ghi chú | Hai nơi cùng còn quyền | Quyết định chuyển cân đối nguồn–đích |
| Hủy trả cả nguồn lẫn đích | Một chiếc sinh hai quyền | Chọn một chính sách trả, lưu căn cứ |
| Xuất trừ quyền lần nữa | Một sản phẩm mất hai quyền | Đối chiếu Q/H cùng giảm |
| Nhận trả là mở bán | Bán hàng lỗi/chờ kiểm tra | Tách vật lý, chất lượng và cấp quyền |
| Tăng B bằng xóa H | Phá cam kết đã chấp nhận | Ưu tiên phần trống, mở ngoại lệ thiếu |
| Hết phần thì đổi giá đơn cũ | Sai lịch sử và tiền hoàn | Giữ giá chốt, xử lý thay đổi riêng |
| Khôi phục hạn mức đầu ngày | Mở lại quyền đã dùng | Đối chiếu bằng chứng đã có hiệu lực |
| Gộp tồn và trần kỳ | Hủy tự mở lượt trái chính sách | Hai sổ và hai quy tắc hoàn trả |

Một tên trường mới không sửa được lỗi nếu nguồn vẫn mơ hồ. Đầu ra cần cho phép người khác tự tính một mốc và giải thích từng biến động từ chứng từ trước.

## Bài thực hành

Các bài độc lập, đơn vị chiếc, không nhận nợ hàng. Không cộng dữ kiện giữa bài.

### Bài 1. Dự phòng bị trừ bao nhiêu lần?

Q = 20, U = 3, H = 5, B = 2. Dành web 6, sàn 3, quầy 1, không chung. Nguồn cấp kênh đã sau dự phòng chung. Một đề xuất tiếp tục trừ hai ở mỗi kênh trước công bố.

Yêu cầu: tính E; kiểm cân; nêu lỗi; lập kết quả khi web giữ hai rồi xuất một trong hai. Không có dự phòng bổ sung riêng trong ca.

<details>
<summary>Tự đối chiếu bài 1</summary>

E = 20 − 3 − 5 − 2 = 10; tổng 6 + 3 + 1 = 10. Không trừ B = 2 lại trên mỗi phần vì đã trừ ở nguồn. Phần quầy 1 không thể thành âm rồi bị bỏ qua.

Sau giữ hai: Q = 20/U = 3/H = 7/B = 2/E = 8, web 4/sàn 3/quầy 1. Sau xuất một: Q = 19/U = 3/H = 6/B = 2/E = 8, phần trống không đổi. H giảm không tạo quyền mới do Q đồng thời giảm. Nếu muốn dự phòng kênh riêng, phải quyết định thành chính sách bổ sung rõ ràng.

</details>

### Bài 2. Quyền mượn hủy về đâu?

E = 3, web 2/sàn 1. Đã chuyển một quyền web sang sàn. Sàn dùng hai quyền giữ hai chiếc O-S, chưa xuất. Chính sách trả hủy về kênh sở hữu lúc giữ, không tự đảo chuyển.

Yêu cầu: bảng sau chuyển, sau giữ 2, sau hủy 1; thông báo hủy đến hai lần; web có dùng ngay quyền vừa giải phóng mà không có chuyển mới được không?

<details>
<summary>Tự đối chiếu bài 2</summary>

| Mốc | E | Web trống | Sàn trống |
| :--- | ---: | ---: | ---: |
| Ban đầu | 3 | 2 | 1 |
| Sau chuyển | 3 | 1 | 2 |
| Sau giữ 2 | 1 | 1 | 0 |
| Sau hủy 1 | 2 | 1 | 1 |

H tăng 2 khi giữ rồi giảm 1 khi hủy. Thông báo hủy lặp không giải phóng thêm. Web vẫn chỉ có quyền 1 của mình, không tự dùng quyền vừa trả sàn; muốn chuyển cần quyết định mới. Không trả cùng chiếc cho cả hai.

</details>

### Bài 3. Hàng trả và tiền không mở lại cùng một quyền

O-R có hai áo 250.000/chiếc, giảm 50.000 chia 25.000/chiếc, phí 20.000, đã thu 470.000. Ca không hoàn phí, không xét lại ưu đãi. Duyệt trả một áo, hoàn đúng thực trả.

Trước nhận trả: Q = 8/U = 1/H = 2/B = 1/E = 4, web 2/sàn 2. Hàng trả đạt được cấp vào chung.

Yêu cầu: tính hoàn, thu ròng; lập số lúc nhận chờ kiểm tra và sau đạt; nếu không đạt thì khác gì; xử lý thông báo nhận trả và hoàn lặp.

<details>
<summary>Tự đối chiếu bài 3</summary>

Hoàn 225.000; thu ròng 470.000 − 225.000 = 245.000, bằng áo giữ 225.000 cộng phí 20.000.

Nhận chờ kiểm tra: Q = 9/U = 2/H = 2/B = 1/E = 4, web 2/sàn 2. Duyệt bán lại: Q = 9/U = 1/H = 2/B = 1/E = 5, web 2/sàn 2/chung 1. Không đạt thì U = 2/E = 4, chưa có chung 1. Chất lượng không tự viết lại nghĩa vụ hoàn đã duyệt.

Nhận trả lặp không tăng Q/U. Thành công lặp của cùng hoàn không tạo khoản mới; tổng hoàn vẫn 225.000. Giữ chứng từ hàng và tiền riêng để không dùng một trạng thái “đã trả” cộng cả hai.

</details>

### Bài 4. Tăng dự phòng cạnh tranh với quyền cuối

Q = 9/U = 1/H = 4/B = 2 nên E = 2, web 1/sàn 1. Đề xuất B = 3 thu hồi phần sàn trước web. Cùng lúc P-S xin giữ sàn 1. Quyết định chốt trước thắng; không thu hồi giữ đã hợp lệ. Nếu giữ chốt trước, mục tiêu B = 3 lấy từ web còn trống; nếu chưa chốt, phiên mới lấy phần sàn. Không có tác động tiền/ưu đãi.

Yêu cầu: tính hai nhánh; nêu gửi lại; viết ba tiêu chí cạnh tranh, phiên và không âm; chỉ ra một cách sửa số bị cấm.

<details>
<summary>Tự đối chiếu bài 4</summary>

**B = 3 chốt trước:** Q = 9/U = 1/H = 4/B = 3/E = 1, web 1/sàn 0. P-S không giữ theo phiên cũ. Gửi lại không tự lấy web 1.

**Giữ sàn chốt trước:** H = 5, B = 2, E = 1, web 1/sàn 0. Đổi B = 3 làm E = 9 − 1 − 5 − 3 = 0, thu hồi web 1. Giữ P-S vẫn hiệu lực; gửi lại không tăng H = 6.

Ba tiêu chí có thể bàn giao:

1. **Cho trước** P-S và thay đổi B cùng xin phần sàn 1, **khi** chốt kết quả, **thì** đúng một thứ tự hiệu lực được ghi nhận; không có kết quả đồng thời B = 3/web 1/H = 5 vì khi đó chỉ còn E = 0.
2. **Cho trước** một nhánh đã chốt, **khi** đọc hoặc gửi lại yêu cầu, **thì** kết quả chỉ ra phiên chính sách và quyết định gốc; không dùng bản cấp sàn cũ để tạo thêm giữ sau khi quyền đã hết.
3. **Cho trước** từng mốc sau quyết định, **khi** đối chiếu, **thì** tổng phần trống bằng E và không âm; H của P-S thắng trước vẫn được bảo vệ. Sửa H = 5 thành H = 4 để ép cân bị cấm vì che một nghĩa vụ hàng thật, không phải điều chỉnh dự phòng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “dành hai chiếc cho kênh” và “giữ hai chiếc cho đơn” không được cộng như hai nghĩa vụ độc lập nếu cùng mô tả một phần hàng?
2. Một kênh thấy E = 0 nhưng Q vẫn dương có đủ căn cứ kết luận công thức sai không? Cần kiểm những phần nào?
3. Vì sao điều chuyển quyền web sang sàn không làm Q hoặc tổng E tăng, nhưng có thể làm kết quả nhận đơn của hai kênh đổi?
4. Tăng mức dự phòng khi mọi nguồn còn lại đã giữ cho khách có tự tạo quyền thu hồi giữ không? Khoảng thiếu phải được trình bày thế nào?
5. Vì sao xuất một chiếc đã giữ và nhận lại một chiếc chờ kiểm tra đều không nhất thiết mở hay đóng thêm quyền nhận mới?
6. Khi hủy đã trả lại quyền tồn, vì sao chưa thể khẳng định lượt bán theo kỳ hoặc lượt dùng ưu đãi cũng được hoàn lại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Phần dành riêng chưa dùng là quyền kênh có thể cấp, còn giữ theo đơn là phần đã cấp từ quyền đó. Cần giảm phần trống khi tăng H hoặc thể hiện quan hệ cha–con; cộng cả hai như các phần độc lập sẽ tính hai lần cùng nguồn và có thể thu hồi nhầm giữ của khách.
2. Không. Q còn gồm hàng không đủ điều kiện U, giữ chưa xuất H và mức dự phòng B; phần còn lại có thể đã bằng hoặc dưới 0. Phải kiểm nghĩa nguồn gộp/ròng, phạm vi và mốc bằng chứng trước khi kết luận; Q dương không chứng minh còn quyền nhận mới.
3. Điều chuyển thay chủ thể được dùng một quyền trống, không nhập thêm hàng hoặc bỏ dự phòng. Nguồn web giảm và đích sàn tăng cân đối, nên một yêu cầu web có thể bị từ chối trong khi sàn được nhận, dù tổng nguồn không đổi.
4. Không. Mục tiêu dự phòng mới không xóa nghĩa vụ có hiệu lực. Phải dừng nhận mới khi cần, thể hiện mức mong muốn, phần thực sự bảo vệ được và khoảng thiếu; cách xử lý cam kết thiếu nguồn là một quyết định riêng có bằng chứng, không phải sửa giảm H cho cân.
5. Xuất chiếc đã giữ làm Q và H cùng giảm 1 nên Q − U − H − B không đổi. Nhận trả chờ kiểm tra làm Q và U cùng tăng 1 nên cũng chưa đổi nguồn đủ điều kiện. Phải xét đúng trạng thái trước–sau, không chỉ sự kiện có chữ “xuất” hoặc “nhập”.
6. Quyền tồn là số tại một mốc, còn trần kỳ và lượt ưu đãi theo sự kiện ghi nhận và chính sách hoàn trả riêng. Hủy có thể mở lại một chiếc nhưng vẫn giữ lượt đã sử dụng; cần đối chiếu từng sổ và phiên chính sách, không suy một tác động từ sổ kia.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ mã, kho, đơn vị và thời điểm của Q/U/H/B; xác nhận số nguồn gộp hay đã làm ròng.
- [ ] Tách hàng không đủ điều kiện, dự phòng, phần kênh trống và giữ theo đơn mà không đếm chồng.
- [ ] Chứng minh B chung chỉ bị trừ một lần; mọi dự phòng bổ sung có cơ sở và phiên chính sách riêng.
- [ ] Đối chiếu tổng phần riêng, phần chung và phần chưa phân bổ bằng E tại từng mốc, không cộng các giới hạn cùng dựa vào một nguồn chung.
- [ ] Chỉ cho điều chuyển phần chưa dùng, có cân đối nguồn–đích và thẩm quyền; không di chuyển giữ hợp lệ của khách ngầm.
- [ ] Kiểm chứng cạnh tranh giữ–chuyển hoặc tăng B trên quyền cuối chỉ có một quyết định hiệu lực.
- [ ] Gửi lại cùng yêu cầu và dữ kiện trả cùng kết quả, không tăng số đơn, H hoặc tác động ưu đãi/tiền.
- [ ] Xác định đúng một nơi nhận lại quyền khi hủy hoặc hết hạn; phiên đã đóng không tự được mở lại.
- [ ] Đối chiếu xuất phần đã giữ làm Q/H cùng giảm; nhận trả chờ kiểm tra làm Q/U cùng tăng mà chưa mở quyền bán.
- [ ] Phân biệt hai nhánh chất lượng của ca BT-500 và chỉ cấp quyền mới vào chung khi có bằng chứng đạt.
- [ ] Giữ căn cứ giá và phân bổ cũ khi hoàn từng phần; nhận trả hoặc hoàn lặp không tăng hàng/tiền lần hai.
- [ ] Theo dõi khoảng thiếu dự phòng, đơn ngoài nhận từ số cũ và sai lệch sau khôi phục mà không sửa lịch sử để che nghĩa vụ.

## Ghi nhớ khi bàn giao

Một bản phân tích đủ rõ cho phép đi từ hàng vật lý tới dự phòng, phần kênh, giữ và xuất; rồi từ hủy hoặc trả về đúng một nơi cấp quyền. Nếu còn phải hỏi “chiếc này bị trừ ở đâu nữa?”, quy tắc chưa đủ để nghiệm thu nhiều kênh.

## Tài liệu tham khảo

1. [Microsoft Learn — Inventory Visibility inventory allocation](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-visibility-allocation): Tra mô hình phân bổ theo kênh hoặc nhóm khách và tiêu dùng trong phần được cấp; dùng để phân biệt cấp quyền với giữ theo đơn, không coi cấu hình sản phẩm là chính sách bắt buộc của mọi nhà bán.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra sự khác nhau giữa tồn tại chỗ, khả dụng, đã cam kết và không khả dụng, gồm hàng giữ vì chất lượng hoặc dự phòng; cần ánh xạ lại nghĩa trường trước khi dùng công thức Q/U/H/B của bài.
3. [Adobe Commerce — Stocks and sources](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/sources-stocks): Tra quan hệ nguồn vật lý, nguồn ảo theo kênh, lượng có thể bán và ảnh hưởng của giữ/ngưỡng tồn; dùng để kiểm tra nguy cơ cộng số theo kênh hoặc trừ một thành phần nhiều lần.

