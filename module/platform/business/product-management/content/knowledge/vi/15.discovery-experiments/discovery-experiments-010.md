# Kiểm soát thiên kiến chọn mẫu, người điều phối và bối cảnh thử

> **Trọng tâm bài học:** Kiểm soát cách tuyển người, mức trợ giúp và bối cảnh thử để bằng chứng khám phá trả lời đúng câu hỏi sản phẩm. **Nguyên tắc cốt lõi:** Luôn gắn kết luận với nhóm người và điều kiện đã quan sát; tăng số phiên hoặc cộng các nhóm không tương đương không tự sửa được thiên kiến.

## Mục tiêu học tập

- Phân biệt thiên kiến chọn mẫu, ảnh hưởng của người điều phối và khoảng cách bối cảnh bằng dấu hiệu quan sát được.
- Thiết kế câu sàng lọc và ma trận tuyển theo hành vi, tình huống cần ra quyết định.
- Phân loại kết quả theo mức trợ giúp, sự cố kỹ thuật và quy tắc hoàn thành đã định trước.
- Lập kế hoạch phiên thử giảm trộn lẫn người điều phối với thiết bị, bối cảnh hoặc phiên bản bản mẫu.
- Viết báo cáo tách quan sát khỏi diễn giải, nêu giới hạn suy rộng và hành động kiểm chứng tiếp theo.

Một nhóm sản phẩm muốn kiểm tra liệu người dùng có tự tạo được đơn nhập hàng trên bản mẫu mới hay không. Nhóm mời những khách hàng thân thiết, để chính người thiết kế hướng dẫn và tổ chức các phiên thử trên máy tính trong phòng yên tĩnh. Hầu hết người tham gia làm được nhiệm vụ. Khi ra mắt, những cửa hàng nhỏ dùng điện thoại giữa giờ bán hàng lại thường bỏ dở.

Kết quả ban đầu có thể đã mô tả đúng những gì xảy ra trong phòng thử. Vấn đề nằm ở bước suy rộng: nhóm đã dùng bằng chứng từ một nhóm người, một cách hỗ trợ và một hoàn cảnh cụ thể để quyết định cho nhóm người và hoàn cảnh khác.

Trong khám phá sản phẩm, kiểm soát thiên kiến giúp Product Manager biết **bằng chứng đang trả lời câu hỏi nào, cho ai, trong điều kiện nào và đủ mạnh để quyết định đến đâu**. Mục tiêu không phải tạo một phiên thử hoàn toàn không có ảnh hưởng của người nghiên cứu. Mục tiêu là giảm các ảnh hưởng có thể tránh, ghi lại phần còn lại và giới hạn kết luận cho đúng.

## 1. Ba nguồn thiên kiến và chuỗi suy luận cần bảo vệ

Thiên kiến là sự lệch có hệ thống trong cách thu thập, quan sát hoặc diễn giải bằng chứng. Nó khác với dao động ngẫu nhiên: tăng số người tham gia có thể làm số đo ổn định hơn nhưng không tự sửa được việc chỉ tuyển sai nhóm người.

| Nguồn | Câu hỏi kiểm tra | Ví dụ trong thử nghiệm khám phá | Quyết định dễ bị lệch |
| --- | --- | --- | --- |
| Chọn mẫu | Ai có cơ hội được mời, đồng ý tham gia và xuất hiện trong dữ liệu cuối cùng? | Chỉ mời khách hàng đang hoạt động, bỏ qua người đã bỏ dùng | Ưu tiên cải tiến cho người thành thạo thay vì xử lý rào cản bắt đầu |
| Người điều phối | Cách giới thiệu, hỏi, phản ứng và trợ giúp làm thay đổi hành vi ra sao? | Nhìn vào nút đúng, gợi ý tên tính năng hoặc khen câu trả lời tích cực | Tưởng giải pháp tự giải thích tốt hoặc nhu cầu mạnh hơn thực tế |
| Bối cảnh thử | Thiết bị, dữ liệu, môi trường và mức độ hệ trọng có giống tình huống cần tìm hiểu không? | Thử trên màn hình lớn, mạng tốt, không có gián đoạn | Đánh giá thấp khó khăn khi sử dụng ngoài thực tế |

Ba nguồn này thường xuất hiện cùng nhau. Tuyển khách hàng thân thiết cũng có thể làm tăng mong muốn làm hài lòng nhóm sản phẩm. Đưa họ vào văn phòng công ty có thể tăng cảm giác đang được đánh giá. Người điều phối biết họ là khách hàng quan trọng có thể trợ giúp nhiều hơn.

Có thể lần theo chuỗi suy luận sau:

```mermaid
flowchart TD
    A["Câu hỏi và quyết định sản phẩm"] --> B["Nhóm người và tình huống cần hiểu"]
    B --> C["Tuyển người và tổ chức phiên thử"]
    C --> D["Ghi hành vi, lời nói, trợ giúp và sự cố"]
    D --> E["Đối chiếu quy tắc kết quả đã định trước"]
    E --> F["Diễn giải và cách giải thích thay thế"]
    F --> G["Giới hạn so sánh và suy rộng"]
    G --> H["Quyết định có điều kiện và kiểm chứng tiếp"]
    H --> A
```

Mỗi bước cần một căn cứ. Quan sát “người tham gia bấm vào mục Báo cáo” chưa chứng minh rằng họ hiểu tên mục đó. Lời nói “tôi sẽ dùng” chưa chứng minh rằng họ sẽ đổi quy trình đang dùng. Hoàn thành sau một gợi ý chưa chứng minh khả năng tự sử dụng.

Cũng cần phân biệt hai loại giới hạn:

- **Giới hạn so sánh:** các nhóm thử khác nhau đồng thời ở nhiều yếu tố, nên chưa biết yếu tố nào giải thích khác biệt.
- **Giới hạn suy rộng:** kết quả có thể đáng tin trong phiên thử nhưng chưa có căn cứ áp dụng cho nhóm người, thiết bị hoặc hoàn cảnh khác.

Một nghiên cứu khám phá nhỏ có thể phát hiện rào cản và gợi ý cơ chế. Nó thường không đủ để ước lượng tỷ lệ gặp rào cản trong toàn bộ thị trường hoặc khẳng định tác động nhân quả.

## 2. Kiểm soát thiên kiến chọn mẫu từ lúc xác định đối tượng

### Bắt đầu bằng hành vi và tình huống, không chỉ chân dung chung

“Chủ cửa hàng từ 25 đến 45 tuổi” là mô tả quá rộng nếu quyết định liên quan đến nhập hàng. Một đối tượng có ích hơn là: “người trực tiếp lập đơn nhập hàng cho cửa hàng nhỏ, đã thực hiện công việc này trong tháng gần đây và dự kiến tự dùng công cụ trên điện thoại”. Đây là ví dụ giả định; khoảng thời gian và điều kiện tuyển phải theo nhịp công việc thật của sản phẩm.

Cần xác định riêng:

- Người sử dụng, người trả tiền và người phê duyệt có phải cùng một người không?
- Nghiên cứu muốn hiểu người mới, người đang dùng, người đã bỏ dùng hay người chưa từng chọn sản phẩm?
- Người tham gia có thực sự từng gặp vấn đề, hay chỉ có ý kiến về ý tưởng?
- Có những hạn chế thiết bị, khả năng tiếp cận hoặc điều kiện làm việc nào ảnh hưởng trực tiếp đến nhiệm vụ?

Trong sản phẩm doanh nghiệp, phỏng vấn người mua không thay thế việc quan sát người vận hành. Trong sản phẩm tiêu dùng, người đăng ký tài khoản chưa chắc đã từng hoàn thành công việc cốt lõi.

### Theo dõi toàn bộ đường đi của mẫu

```text
Nhóm mục tiêu
    → Nguồn có thể tiếp cận
    → Người được mời
    → Người phản hồi và đủ điều kiện
    → Người bắt đầu
    → Người hoàn tất hoặc dừng giữa chừng
    → Những phiên được đưa vào phân tích
```

Tại mỗi bước, hãy hỏi ai đang bị mất đi và vì sao:

| Điểm lệch | Tình huống thường gặp | Biện pháp phù hợp |
| --- | --- | --- |
| Độ bao phủ nguồn tuyển | Danh sách chăm sóc khách hàng không có người đã rời bỏ | Bổ sung nguồn phù hợp nếu quyết định cần hiểu nhóm đã rời bỏ |
| Tự chọn tham gia | Người yêu thích sản phẩm dễ đăng ký hơn | Dùng nhiều kênh tuyển, theo dõi kênh và mức độ gắn bó |
| Không phản hồi | Người làm ca bận không thể dự phiên giờ hành chính | Mở khung giờ, thời lượng và cách tham gia phù hợp hơn |
| Sàng lọc | Câu hỏi tiết lộ nhóm muốn gặp người ghét quy trình hiện tại | Hỏi sự kiện và hành vi trước khi hỏi mức độ hài lòng |
| Bỏ cuộc | Người gặp lỗi sớm rời phiên, chỉ người hoàn tất còn trong báo cáo | Ghi việc dừng, thời điểm và lý do biết được; không xóa âm thầm |
| Chọn lọc khi phân tích | Loại phiên vì người tham gia không thích giải pháp | Dùng quy tắc loại đã định trước, lưu lý do và số phiên bị loại |

Không phản hồi không chứng minh người đó không có nhu cầu. Không nên tự gán lý do cho họ. Có thể ghi “không biết lý do” và xem đó là một giới hạn tiếp cận.

### Lập ma trận tuyển theo rủi ro của quyết định

Ví dụ, khi thử luồng nhập hàng lần đầu trên điện thoại, nhóm có thể cần chủ động bao phủ:

| Chiều cần xem xét | Vì sao có thể thay đổi kết quả? | Cách dùng khi tuyển |
| --- | --- | --- |
| Kinh nghiệm công việc | Người mới và người lâu năm dùng thuật ngữ khác nhau | Có người ở các mức kinh nghiệm liên quan |
| Cách làm hiện tại | Sổ giấy và bảng tính tạo kỳ vọng khác nhau | Ghi công cụ đang dùng, tránh chỉ tuyển một nhóm tiện tiếp cận |
| Điều kiện sử dụng | Có người vừa bán hàng vừa lập đơn | Có phiên phản ánh gián đoạn nếu đó là bối cảnh mục tiêu |
| Thiết bị và khả năng tiếp cận | Kích thước màn hình, cỡ chữ hoặc công cụ hỗ trợ làm thay đổi thao tác | Tuyển theo phạm vi sản phẩm thực sự muốn phục vụ |

Không cần chia mọi thuộc tính thành một ô tuyển. Quá nhiều ô với quá ít người tạo cảm giác bao phủ mà không đủ quan sát để hiểu từng ô. Chọn những chiều có lý do rõ ràng để làm thay đổi hành vi hoặc quyết định sản phẩm.

Hạn ngạch tuyển có chủ đích giúp tìm trải nghiệm khác nhau. Nó **không biến mẫu thuận tiện thành mẫu đại diện thống kê**. Nếu câu hỏi là “bao nhiêu phần trăm khách hàng gặp vấn đề?”, cần một thiết kế đo lường phù hợp hơn với khung lấy mẫu, cách chọn người và mức bất định được nêu rõ.

### Viết câu sàng lọc khó bị đoán đáp án mong muốn

Không nên hỏi: “Bạn có thường xuyên thấy phần mềm nhập hàng hiện tại khó dùng không?” Câu này vừa gợi vấn đề vừa khuyến khích người muốn được tham gia chọn câu trả lời thuận lợi.

Có thể hỏi theo thứ tự:

1. “Lần gần nhất anh/chị lập đơn nhập hàng là khi nào?”
2. “Trong lần đó, anh/chị trực tiếp làm những bước nào?”
3. “Anh/chị dùng công cụ hoặc cách ghi chép nào?”
4. “Thiết bị nào được dùng, nếu có?”
5. “Ai quyết định có dùng công cụ mới cho việc này?”

Nêu trung thực hoạt động nghiên cứu, thời lượng dự kiến, việc ghi âm nếu có và cách sử dụng dữ liệu. Không cần tiết lộ đáp án thao tác hoặc giả thuyết chi tiết trước nhiệm vụ. Khoản cảm ơn, nếu có, không được phụ thuộc vào lời khen hay việc hoàn thành thành công.

Không có một số lượng người cố định bảo đảm hết thiên kiến. Số phiên cần dựa vào câu hỏi, mức đa dạng liên quan, rủi ro quyết định và chất lượng bằng chứng hiện có. Gặp lặp lại một vấn đề trong cùng một nguồn tuyển chưa chứng minh rằng các nhóm bị bỏ sót không có vấn đề khác.

## 3. Giảm ảnh hưởng của người điều phối mà vẫn giữ phiên thử an toàn

### Chuẩn hóa những phần có thể thay đổi kết quả

Một hướng dẫn điều phối tối thiểu cần có:

- Cách giới thiệu mục đích, quyền dừng và việc quan sát hoặc ghi lại.
- Lời giao nhiệm vụ, trạng thái bắt đầu và dữ liệu được phép dùng.
- Những câu hỏi làm rõ được phép hỏi.
- Khi nào chờ, khi nào gợi mở và khi nào trợ giúp.
- Cách đánh dấu can thiệp, sự cố và phần việc không được quan sát.
- Cách kết thúc, giải thích thêm và xử lý dữ liệu cá nhân phát sinh.

Có thể mở đầu: “Chúng tôi đang tìm hiểu cách công cụ hỗ trợ công việc. Đây không phải bài kiểm tra năng lực của anh/chị. Anh/chị có thể dừng hoặc bỏ qua câu hỏi. Tôi có thể chờ đến cuối nhiệm vụ mới giải thích một số phần để không ảnh hưởng đến cách anh/chị sử dụng.”

Không hứa giữ bí mật, xóa dữ liệu hoặc trả thù lao theo cách nhóm chưa có khả năng thực hiện. Các cam kết trong phiên thử phải phù hợp với quy trình nghiên cứu đã được phê duyệt.

### Thay câu dẫn dắt bằng câu dựa vào quan sát

| Cách nói dễ gây lệch | Cách hỏi trung tính hơn | Điều cần giữ |
| --- | --- | --- |
| “Nút này rõ ràng chứ?” | “Theo anh/chị, nút này sẽ làm gì?” | Hỏi kỳ vọng trước khi cho thấy kết quả |
| “Anh/chị thích cách mới hơn đúng không?” | “Cách này khác cách anh/chị đang làm ở điểm nào?” | Cho phép cả ưu điểm và bất lợi |
| “Sao anh/chị không bấm Tiếp tục?” | “Lúc này anh/chị đang tìm điều gì?” | Không tiết lộ thao tác đúng |
| “Tính năng này tiết kiệm nhiều thời gian nhỉ?” | “Trong lần làm việc gần nhất, phần nào mất thời gian? Anh/chị dự đoán cách này thay đổi phần đó ra sao?” | Tách chuyện đã xảy ra khỏi dự đoán |
| “Tốt lắm, đúng rồi!” | Ghi nhận ngắn, giữ phản ứng nhất quán | Không thưởng cho đáp án thuận giả thuyết |

Ngữ điệu, ánh mắt, con trỏ của người chia sẻ màn hình và phản ứng của người quan sát cũng có thể gợi ý. Trung tính không có nghĩa là lạnh lùng; vẫn có thể lịch sự, kiên nhẫn và ghi nhận sự bất tiện mà không xác nhận một lựa chọn là đúng.

### Quy định mức trợ giúp trước phiên đầu

Một hệ mã đơn giản cho nghiên cứu khả năng tự thao tác:

| Mã | Can thiệp | Ví dụ | Ghi nhận kết quả |
| --- | --- | --- | --- |
| H0 | Không chỉ dẫn đường đi hoặc đáp án | Nhắc lại nguyên văn nhiệm vụ, không thêm thông tin | Có thể xét hoàn thành độc lập theo tiêu chí đã định |
| H1 | Gợi mở để người tham gia diễn đạt suy nghĩ | “Anh/chị đang cân nhắc điều gì?” | Đánh dấu đã gợi mở; chỉ gộp với H0 nếu quy tắc nghiên cứu đã cho phép và áp dụng nhất quán |
| H2 | Hướng sự chú ý vào một vùng hoặc bước | “Anh/chị có thể xem khu vực phía dưới” | Không ghi là hoàn thành không trợ giúp |
| H3 | Chỉ thao tác cụ thể hoặc làm thay | “Bấm Thêm mặt hàng” | Ghi hoàn thành có hướng dẫn hoặc tiếp tục nghiên cứu phần sau |

Đây là quy ước minh họa, không phải chuẩn chung bắt buộc. Nếu mục tiêu là đo hoàn thành **hoàn toàn không có gợi mở**, nhóm có thể quy định chỉ H0 được tính. Điều quan trọng là định nghĩa trước, không nới tiêu chí sau khi thấy kết quả xấu.

Ghi thời điểm can thiệp và hành vi trước đó. Nếu cần hướng dẫn để xem phần tiếp theo, có thể chốt kết quả nhiệm vụ hiện tại trước rồi trợ giúp. Không để việc hoàn thành đoạn sau che mất rào cản ở đoạn đầu.

Sửa lỗi đường truyền hoặc mở lại bản mẫu sau khi công cụ thử bị hỏng cần được ghi riêng với gợi ý sử dụng. Một lỗi kỹ thuật có thể làm phiên không còn phù hợp để đo thời gian, nhưng vẫn để lại quan sát hữu ích cho câu hỏi khác.

### Quản lý ảnh hưởng của vai trò và kỳ vọng

Nếu có thể, để người không trực tiếp sở hữu giải pháp điều phối. Người thiết kế hoặc PM quan sát vẫn phải tuân theo quy tắc không chen vào và được người tham gia biết đến khi cần sự đồng ý của họ. Tránh để quản lý trực tiếp ngồi xem nhân viên thực hiện một quy trình dễ gây cảm giác bị đánh giá.

Khi chính PM phải điều phối, có thể giảm rủi ro bằng kịch bản cố định, ghi nguyên văn các can thiệp và nhờ người khác cùng đọc bằng chứng. Người phân tích có thể tạm chưa xem nhãn phương án nếu việc đó khả thi và không làm mất ngữ cảnh cần thiết. Những cách này giảm ảnh hưởng của kỳ vọng, không xóa được mọi thiên kiến.

Tư duy thành tiếng giúp biết người tham gia đang nghĩ gì nhưng cũng có thể làm chậm hoặc thay đổi cách họ làm. Nếu tốc độ tự nhiên là chỉ số chính, cân nhắc quan sát yên lặng rồi hỏi lại sau; ghi rõ hạn chế của hồi tưởng. Không so trực tiếp thời gian giữa phiên liên tục được nhắc nói và phiên không được nhắc như thể hai điều kiện giống nhau.

## 4. Thiết kế bối cảnh thử theo câu hỏi cần trả lời

### Phân biệt cái cần giữ cố định và cái cần chủ động thay đổi

Bối cảnh gồm nhiều lớp:

- **Vật lý:** nơi dùng, tiếng ồn, ánh sáng, tư thế, gián đoạn.
- **Kỹ thuật:** thiết bị, kích thước màn hình, công cụ hỗ trợ, kết nối, phiên bản bản mẫu.
- **Công việc:** dữ liệu, áp lực thời gian, điểm bắt đầu, bước trước và sau nhiệm vụ.
- **Xã hội:** ai có mặt, ai nhìn màn hình, quan hệ quyền lực và nhu cầu xin phê duyệt.
- **Hệ quả:** thao tác có gây trả tiền, gửi thông tin, thay đổi hồ sơ hay tạo cam kết thật không?

Nếu muốn so hai cách đặt tên cho cùng một nút, nên giữ nhiệm vụ, trạng thái bắt đầu và điều kiện thử tương đương. Nếu muốn hiểu việc dùng điện thoại lúc bận bán hàng, loại hết gián đoạn lại bỏ đi một phần quan trọng của câu hỏi.

| Mục tiêu | Nên giữ tương đương | Nên quan sát hoặc biến thiên có chủ đích |
| --- | --- | --- |
| Hiểu tên gọi và điều hướng | Mức chi tiết lời giao nhiệm vụ, dữ liệu, trạng thái bắt đầu | Cách người dùng hiểu và tìm đường |
| Khám phá khó khăn ngoài thực tế | Quy tắc ghi nhận và tiêu chí kết quả | Gián đoạn, thiết bị thật, phối hợp với người khác |
| So hai phương án thiết kế | Đối tượng, nhiệm vụ, mức hỗ trợ và phiên bản ngoài phần cần so | Phương án được xem; kiểm soát thứ tự nếu mỗi người xem cả hai |
| Kiểm chứng nhu cầu hoặc cam kết | Cách mô tả đề nghị và điều kiện tham gia | Đánh đổi, bước tiếp theo có ý nghĩa và rào cản thực tế |

### Nhận diện khoảng cách giữa mô phỏng và sử dụng thật

Dữ liệu mẫu quá sạch có thể làm người tham gia không gặp tên mặt hàng khó phân biệt, đơn bị thiếu hoặc thông tin cần tra lại. Bản mẫu không có độ trễ có thể che mất vấn đề chờ. Nhiệm vụ “hãy dùng bộ lọc để tìm đơn” đã tiết lộ giải pháp; nhiệm vụ dựa vào mục tiêu sẽ là “hãy tìm đơn chưa được giao của nhà cung cấp này”.

Thử ở nơi làm việc thật tăng độ sát thực nhưng khó kiểm soát hơn. Thử trong phòng cho phép quan sát chi tiết nhưng có thể không phản ánh áp lực thực tế. Có thể thực hiện theo hai bước: trước tiên hiểu rào cản thao tác trong điều kiện tương đối ổn định, sau đó kiểm tra những rủi ro bối cảnh quan trọng ở điều kiện sát thực hơn. Không gọi bước đầu là bằng chứng cho mọi hoàn cảnh.

Nếu thao tác thật có thể tạo đơn hàng, thanh toán hoặc chia sẻ dữ liệu, dùng môi trường thử và dữ liệu phù hợp, hoặc xác định rõ điểm dừng trước hành động có hệ quả. Không tạo rủi ro cho người tham gia chỉ để tăng độ chân thực. Khi cần một cam kết thật để kiểm chứng nhu cầu, thiết kế nghiên cứu phải có sự đồng ý phù hợp và tuân theo các ràng buộc liên quan.

### Kiểm soát học trước và ảnh hưởng thứ tự

Khi một người thử phương án A rồi B, họ có thể làm B tốt hơn vì đã hiểu nhiệm vụ. Cũng có thể làm B kém hơn do mệt. Nếu phù hợp, phân bổ một phần người thử A trước và phần khác thử B trước; dùng nhiệm vụ tương đương và ghi thứ tự.

Đổi thứ tự không xóa mọi ảnh hưởng. Người đã biết vị trí thông tin ở A không thể trở lại trạng thái chưa biết. Với câu hỏi về khả năng sử dụng lần đầu, dùng các nhóm người khác nhau có thể phù hợp hơn, nhưng khi đó cần kiểm soát sự khác nhau giữa các nhóm. Nếu chỉ có ít phiên, diễn giải kết quả như khám phá, không gán ngay khác biệt cho thiết kế.

Không nên để toàn bộ phương án A được điều phối bởi PM vào đầu tuần còn phương án B do nhà nghiên cứu thực hiện ở cuối tuần sau khi bản mẫu đã được sửa. Phương án, người điều phối, thời điểm và phiên bản khi đó bị trộn lẫn.

## 5. Quy trình kiểm soát trước, trong và sau phiên thử

### Trước khi tuyển và chạy phiên

1. **Viết quyết định cần hỗ trợ.** Ví dụ: có đủ căn cứ tiếp tục phát triển luồng tự nhập hàng cho người mới trên điện thoại hay cần sửa rào cản trước?
2. **Chuyển quyết định thành câu hỏi quan sát được.** Người tham gia có tự tìm được cách thêm mặt hàng và nhận biết đơn đã lưu không?
3. **Xác định phạm vi.** Ai, nhiệm vụ gì, thiết bị nào, bối cảnh nào và những gì chưa định suy rộng.
4. **Lập danh sách lệch có thể làm thay đổi quyết định.** Xếp ưu tiên theo khả năng xảy ra, mức ảnh hưởng và khả năng phát hiện.
5. **Chốt quy tắc vận hành.** Điều kiện tuyển, lời giao nhiệm vụ, mã trợ giúp, tiêu chí kết quả, sự cố và loại dữ liệu.
6. **Chạy thử quy trình.** Kiểm tra nhiệm vụ có lộ đáp án, bản mẫu có hoạt động và cách ghi có đủ dùng không. Nếu sửa thiết kế nghiên cứu, ghi phiên bản; không tự gộp phiên chạy thử với phiên chính thức.

Có thể dùng một sổ rủi ro ngắn:

| Rủi ro thiên kiến | Dấu hiệu cần theo dõi | Kiểm soát | Giới hạn còn lại |
| --- | --- | --- | --- |
| Chỉ tuyển người tích cực | Phần lớn người được mời đến từ nhóm khách hàng thân thiết | Bổ sung kênh và nhóm liên quan | Chưa tiếp cận được người đã bỏ dùng |
| PM vô tình chỉ đường | Nhiều phiên có gợi ý ở cùng một bước | Dùng mã can thiệp và người ghi độc lập | Người tham gia vẫn biết đang gặp đội sản phẩm |
| Phòng thử quá thuận lợi | Không có gián đoạn dù công việc thật thường có | Thêm các phiên sát bối cảnh mục tiêu | Mô phỏng chưa phản ánh đầy đủ hệ quả thật |

### Trong phiên thử

Ghi sự kiện trước khi viết giải thích. Dừng hoặc điều chỉnh khi người tham gia không thoải mái, có nguy cơ lộ dữ liệu hoặc phát sinh hành động có hệ quả ngoài phạm vi đã đồng ý. An toàn và quyền dừng quan trọng hơn việc giữ nguyên một điều kiện nghiên cứu.

Nếu phải thay lời giao nhiệm vụ giữa các phiên, lưu thời điểm và phiên bản thay vì sửa ghi chép cũ cho đồng nhất. Nếu một vấn đề nghiêm trọng buộc phải sửa bản mẫu, coi các phiên sau là nhóm phiên khác cho những so sánh bị ảnh hưởng.

### Sau mỗi phiên và khi tổng hợp

Tách ba lớp thông tin:

| Lớp | Ví dụ |
| --- | --- |
| Quan sát | P04 mở mục Lịch sử, quay lại hai lần, hỏi “đơn mới ở đâu?”; điều phối viên sau đó chỉ vào nút dấu cộng |
| Diễn giải có thể có | Nhãn hoặc vị trí thao tác tạo đơn chưa khớp kỳ vọng; cũng có thể lời giao nhiệm vụ chưa rõ |
| Hành động kiểm chứng | Xem quan sát tương tự ở các phiên không được gợi ý; thử nhãn khác với người mới |

Không ghi ngay “P04 không hiểu sản phẩm” rồi dùng câu đó làm dữ kiện. Lưu các trường tối thiểu: mã người tham gia, nhóm tuyển, nhiệm vụ, phiên bản bản mẫu và kịch bản, thiết bị, bối cảnh, người điều phối, mức trợ giúp, kết quả và sự cố.

Dùng mã thay tên thật trong bảng phân tích khi không cần định danh. Chỉ thu dữ liệu cần thiết, xin phép cho việc ghi lại và giới hạn quyền truy cập theo quy trình nghiên cứu. Kiểm soát thiên kiến không đòi hỏi thu thêm mọi thông tin cá nhân có thể thu được.

## 6. Sản phẩm mẫu: hồ sơ quyết định từ kết quả thử bị thiên lệch

Tất cả dữ kiện dưới đây là giả định để học cách đọc bằng chứng, không phải kết quả của một sản phẩm thật.

Một đội sản phẩm muốn biết: “Người lần đầu sử dụng có thể tự lập đơn nhập hàng trên điện thoại trong hoàn cảnh cửa hàng đang hoạt động không?” Đội chạy 12 phiên:

| Nhóm phiên | Người tham gia | Bối cảnh | Điều phối | Hoàn thành ghi trong nhật ký | Trong số hoàn thành, có chỉ đường H2/H3 |
| --- | --- | --- | --- | --- | --- |
| A, 6 phiên | Khách hàng thân thiết đã được giới thiệu sản phẩm | Máy tính, phòng yên tĩnh | PM, có lúc nêu tên nút cần tìm | 5/6 | 2 |
| B, 6 phiên | Người chưa từng dùng sản phẩm | Điện thoại, tại cửa hàng | Nhà nghiên cứu, không chỉ đường | 2/6 | 0 |

Đội định báo cáo: “7/12 người làm được, nên luồng đã tương đối dễ dùng”. Có ít nhất bốn vấn đề:

1. Nhóm A không phù hợp trực tiếp với câu hỏi về sử dụng lần đầu.
2. Thiết bị, hoàn cảnh, người điều phối và mức trợ giúp cùng thay đổi. Không thể biết yếu tố nào giải thích khác biệt.
3. Hoàn thành có chỉ đường bị trộn với hoàn thành độc lập.
4. Hai nguồn tuyển có thể còn khác nhau ở nhiều đặc điểm chưa ghi nhận.

Nếu quy tắc chỉ tính hoàn thành không chỉ đường, riêng việc đối chiếu sổ ghi cho thấy nhóm A có `5 − 2 = 3` phiên hoàn thành theo điều kiện đó; nhóm B có `2` phiên. Tổng số phiên hoàn thành không chỉ đường là `3 + 2 = 5`. Phép đếm này sửa nhãn trong nhật ký, **không làm các nhóm trở nên tương đương** và không tạo ra tỷ lệ thành công đại diện cho khách hàng mục tiêu. Nếu còn can thiệp H1 mà quy tắc không cho phép, phải kiểm tra riêng trước khi chốt nhãn.

Một kết luận đúng phạm vi hơn:

> Trong sáu phiên với người mới dùng điện thoại tại cửa hàng, hai người hoàn thành theo tiêu chí không được chỉ đường. Các phiên còn lại bộc lộ những điểm cần xem lại. Chưa thể xác định khác biệt với nhóm A do thiết bị, kinh nghiệm, bối cảnh hay cách điều phối. Bằng chứng hiện tại chưa đủ để khẳng định luồng tự sử dụng đã phù hợp cho nhóm mục tiêu.

Cần đính kèm rào cản quan sát được, chẳng hạn không tìm thấy thao tác tạo đơn, thay vì chỉ nêu số đếm. Đồng thời báo cáo cách tuyển và mức độ bao phủ của sáu phiên, không ngầm xem đó là đại diện cho mọi cửa hàng.

### Thiết kế vòng tiếp theo để giảm phần trộn lẫn

Giả sử nhóm quyết định tiếp tục khám phá trên điện thoại, có thể tổ chức một vòng giả định như sau:

- Tuyển người chưa từng sử dụng, có trực tiếp lập đơn nhập hàng trong thời gian phù hợp với nhịp công việc.
- Giữ cùng lời giao nhiệm vụ, dữ liệu, bản mẫu và quy tắc trợ giúp.
- Ghi kinh nghiệm công việc, cách làm hiện tại và mức quen thiết bị để biết mẫu còn thiếu gì.
- Phân bổ cả hai người điều phối vào cả điều kiện yên tĩnh lẫn điều kiện sát công việc; không giao mỗi người một điều kiện duy nhất.
- Chọn một số phiên trong từng điều kiện để xem khó khăn nào xuất hiện, giữ riêng các số đếm theo điều kiện và mức hỗ trợ.
- Nếu không thể phân bổ ngẫu nhiên hoặc tạo các điều kiện tương đương, coi sự khác nhau là tín hiệu cần tìm hiểu thêm, không tuyên bố tác động nhân quả của gián đoạn.

Một phương án bố trí 16 phiên để minh họa việc không trộn người điều phối với bối cảnh là: hai điều kiện bối cảnh, mỗi điều kiện tám phiên; trong mỗi điều kiện, mỗi người điều phối phụ trách bốn phiên. **Con số 16 chỉ minh họa cách bố trí**, không phải cỡ mẫu mặc định hay bảo đảm đủ lực thống kê. Việc phân bổ này cũng không tự giải quyết thiên kiến từ nguồn tuyển.

Sau vòng này, nếu nhóm muốn biết rào cản phổ biến đến đâu hoặc thay đổi có cải thiện kết quả không, cần thiết kế bước đo tiếp theo phù hợp, thay vì kéo dài kết luận của nghiên cứu khám phá.

### Đầu ra hoàn chỉnh: hồ sơ quyết định và quy tắc ghi nhận

Hồ sơ dưới đây sử dụng đúng 12 phiên A/B ở trên. Kế hoạch 16 phiên là **vòng tương lai riêng**, chưa có kết quả và không cộng vào số đã quan sát.

| Trường hồ sơ | Nội dung đã điền để nhóm sử dụng |
| --- | --- |
| Quyết định cần hỗ trợ | Có triển khai rộng luồng tự nhập hàng cho người lần đầu dùng điện thoại tại cửa hàng đang hoạt động hay không? |
| Bằng chứng hiện có | A: 6 phiên, 5 hoàn thành, trong đó 2 có H2/H3. B: 6 phiên, 2 hoàn thành, không có H2/H3 trong hai phiên hoàn thành. |
| Chuẩn hóa nhãn | A có 3 phiên hoàn thành không chỉ đường; B có 2. Chỉ gọi là không chỉ đường theo dữ kiện này, không đổi thành hoàn toàn không gợi mở nếu chưa kiểm tra H1. |
| Phạm vi liên quan trực tiếp | Sáu phiên B gần câu hỏi mục tiêu hơn; nguồn tuyển và mức bao phủ vẫn phải ghi cùng kết quả. Không lấy 5/12 làm tỷ lệ thành công đại diện. |
| Giới hạn so sánh | A và B khác kinh nghiệm sản phẩm, thiết bị, môi trường và người điều phối. Không quy chênh lệch cho riêng điện thoại hay gián đoạn. |
| Quyết định hiện tại | Chưa dùng nghiên cứu này để phê duyệt triển khai rộng với tuyên bố tự phục vụ. Rà quan sát gốc, ưu tiên sửa rào cản có bằng chứng và thiết kế vòng kiểm chứng tiếp. |
| Vòng kiểm chứng tiếp | Dùng người mới và điện thoại; cùng dữ liệu mẫu, lời giao nhiệm vụ và phiên bản. Bố trí mỗi người điều phối ở cả hai điều kiện bối cảnh như kế hoạch 16 phiên minh họa. |
| Chủ thể và điểm rà soát | PM ghi quyết định; người phụ trách nghiên cứu khóa kịch bản và quy tắc trước khi tuyển. Rà lại sau khi có quan sát của vòng mới; chưa đặt ngưỡng triển khai bằng tỷ lệ từ mẫu cũ. |

Các tiêu chí **Given–When–Then** sau là quy tắc vận hành cho vòng mới, không áp ngược để tạo dữ kiện mà nhật ký vòng cũ chưa ghi. Vòng mới chọn tiêu chí nghiêm: chỉ H0 mới đủ điều kiện hoàn thành độc lập.

| Mã | Given: điều kiện | When: sự kiện | Then: ghi nhận và xử lý |
| --- | --- | --- | --- |
| AC1 | Người đủ điều kiện, bản mẫu hoạt động và nhiệm vụ không lộ đường đi | Người tham gia hoàn tất các bước, nhận biết đơn đã lưu, chỉ có H0 | Ghi hoàn thành độc lập; lưu bằng chứng hành vi và phiên bản. |
| AC2 | Phiên hợp lệ nhưng đã có H1, H2 hoặc H3 | Người tham gia hoàn thành | Ghi hoàn thành có trợ giúp và mức can thiệp cao nhất; không gộp vào độc lập vì vòng này chỉ chấp nhận H0. |
| AC3 | Bản mẫu hỏng trước bước lưu và không thể quan sát phần còn lại | Người tham gia buộc phải dừng | Ghi kết quả chưa quan sát được do công cụ; giữ phiên trong luồng nghiên cứu và các quan sát trước lỗi. Không suy thành người dùng không biết lưu. |
| AC4 | Người tham gia không muốn tiếp tục hoặc có nguy cơ lộ dữ liệu thật | Phát sinh yêu cầu dừng hay nguy cơ ngoài phạm vi đã đồng ý | Dừng an toàn, ghi lý do ở mức cần thiết; không ép hoàn tất để đủ dữ liệu. Xử lý bản ghi theo thỏa thuận đã thông báo. |

### Vì sao chọn thiết kế này?

1. **Giữ riêng A và B:** sửa số đếm không xóa khác biệt đầu vào, nên quyết định phải dựa trên phạm vi liên quan thay vì một tỷ lệ gộp đẹp.
2. **Khóa quy tắc trợ giúp trước vòng mới:** phân biệt H0 với H1–H3 ngăn việc nới tiêu chí sau khi thấy khó khăn. Cách phân loại nghiêm này phục vụ câu hỏi tự sử dụng, không phải chuẩn áp dụng cho mọi nghiên cứu.
3. **Cho cả hai người điều phối xuất hiện ở cả hai bối cảnh:** giảm việc người điều phối trùng hoàn toàn với điều kiện thử. Phân bổ cân bằng vẫn không bảo đảm các nhóm tương đương hoặc tạo kết luận nhân quả.
4. **Tách sự cố công cụ và quyền dừng khỏi thất bại thao tác:** bảo vệ người tham gia, đồng thời không biến dữ liệu thiếu thành bằng chứng giả về khả năng sử dụng.

**Nhánh biên:** nếu P09 gặp lỗi bản mẫu ngay trước khi lưu, nhóm vẫn ghi những bước P09 đã làm nhưng để kết quả lưu là chưa quan sát được theo AC3. Nếu chạy lại sau khi sửa, tạo bản ghi liên kết với phiên cũ và đánh dấu đã tiếp xúc nhiệm vụ; không xem lần chạy lại là một người mới độc lập. Chưa đủ người mới ở một ô tuyển thì ghi thiếu bao phủ hoặc tuyển bổ sung theo kế hoạch, không âm thầm thay bằng khách hàng thân thiết.

## 7. Chuyển bằng chứng thành quyết định sản phẩm có điều kiện

PM thường phải quyết định khi bằng chứng chưa hoàn hảo. Cách làm hữu ích là nêu rõ điều đã biết, điều chưa biết và cái giá của việc đoán sai.

### Tách tín hiệu phát hiện vấn đề khỏi ước lượng độ phổ biến

Một phiên có thể làm lộ lỗi nguy hiểm hoặc một rào cản tiếp cận đáng xử lý ngay. Không cần chờ đủ số người tùy ý mới ghi nhận. Tuy vậy, từ một phiên không thể kết luận phần lớn thị trường gặp lỗi đó.

Ngược lại, nhiều lời khen trong mẫu thiên lệch chưa chắc đủ lý do để ưu tiên một tính năng. Cần hỏi lời khen có gắn với vấn đề cụ thể, hành vi gần đây, đánh đổi hay cam kết phù hợp không, và người nói có thuộc nhóm quyết định đang nhắm tới không.

### Tìm bằng chứng làm yếu giả thuyết

Trước khi tổng hợp, viết cả các điều có thể khiến nhóm đổi ý:

- Người đúng đối tượng vẫn dùng cách hiện tại dù đã hiểu giải pháp mới.
- Rào cản chỉ biến mất khi được điều phối viên hướng dẫn.
- Khó khăn chỉ xuất hiện với dữ liệu thật hoặc trong điều kiện mạng của môi trường mục tiêu.
- Những người không thích giải pháp có cùng một đặc điểm mà mẫu đang thiếu.

Không tìm được trường hợp phản bác trong một mẫu hẹp không chứng minh giả thuyết đúng. Có thể cần chủ động tìm một nhóm có khả năng gặp trở ngại mà nghiên cứu trước đã bỏ sót.

### Đối chiếu nhiều nguồn nhưng không bỏ qua thiên kiến của từng nguồn

Quan sát phiên thử có thể giúp giải thích điểm bỏ dở trong nhật ký sử dụng. Phỏng vấn người rời bỏ có thể gợi ý lý do mà dữ liệu hành vi không thể hiện. Dữ liệu hỗ trợ khách hàng có thể cho thấy cách người dùng mô tả lỗi.

Mỗi nguồn vẫn có vùng mù: nhật ký thường không có người chưa vào được hệ thống; người gọi hỗ trợ không đại diện cho người âm thầm bỏ đi; lời kể hồi tưởng có thể thiếu chính xác. Đối chiếu có giá trị khi các nguồn bổ sung góc nhìn, không phải khi cộng số người từ các nguồn chồng lặp để làm bằng chứng có vẻ lớn hơn.

### Ghi quyết định theo mức độ đảo ngược và rủi ro

| Tình trạng bằng chứng | Hành động có thể phù hợp | Giới hạn cần ghi |
| --- | --- | --- |
| Có rào cản rõ, thay đổi nhỏ và dễ đảo ngược | Sửa và kiểm tra lại nhiệm vụ liên quan | Chưa biết tác động trên toàn bộ người dùng |
| Kết quả phụ thuộc nhiều vào trợ giúp | Sửa hướng dẫn, nhãn hoặc quy trình; thử lại không chỉ đường | Chưa chứng minh khả năng tự phục vụ |
| Nhu cầu chỉ xuất hiện ở nhóm tuyển thuận tiện | Mở rộng sang nhóm mục tiêu còn thiếu | Chưa có cơ sở tăng quy mô đầu tư |
| Quyết định tốn kém hoặc khó đảo ngược | Thu thêm bằng chứng đúng rủi ro trước khi cam kết lớn | Nêu rõ điều kiện để tiếp tục hoặc dừng |

Không cần đợi mọi thiên kiến bằng không. Cần tránh để một giới hạn có thể làm đảo ngược quyết định bị giấu sau một con số tổng hợp đẹp.

## 8. Mẫu thiết kế và báo cáo có thể dùng lại

Mẫu dưới đây giúp gắn kiểm soát thiên kiến với quyết định, thay vì chỉ kiểm tra hình thức sau nghiên cứu.

```text
QUYẾT ĐỊNH CẦN HỖ TRỢ
- Sau nghiên cứu, nhóm cần chọn hoặc thay đổi điều gì?
- Nếu kết luận sai, thiệt hại hoặc chi phí chính là gì?

PHẠM VI BẰNG CHỨNG
- Nhóm mục tiêu và hành vi đủ điều kiện:
- Người dùng, người trả tiền, người phê duyệt:
- Nhiệm vụ, thiết bị, bối cảnh cần hiểu:
- Những nhóm hoặc hoàn cảnh chưa được bao phủ:

TUYỂN NGƯỜI
- Nguồn tuyển và các hạn ngạch có lý do:
- Câu sàng lọc dựa vào hành vi gần đây:
- Số được mời, phản hồi, đủ điều kiện, bắt đầu, dừng và hoàn tất:
- Những lý do không tham gia hoặc dừng mà thực sự biết được:

ĐIỀU PHỐI
- Kịch bản và tiêu chí kết quả, kèm phiên bản:
- Mã trợ giúp và quy tắc tính hoàn thành độc lập:
- Ai điều phối, ai quan sát, cách thông báo cho người tham gia:
- Điều kiện dừng và xử lý sự cố:

BỐI CẢNH
- Yếu tố giữ tương đương và yếu tố chủ động thay đổi:
- Trạng thái bắt đầu, dữ liệu, thiết bị, kết nối:
- Thứ tự nhiệm vụ hoặc phương án:
- Khoảng cách giữa mô phỏng và tình huống thật:

TỔNG HỢP VÀ QUYẾT ĐỊNH
- Quan sát, mức trợ giúp, sự cố và các trường hợp trái giả thuyết:
- Diễn giải chính và cách giải thích thay thế:
- Quy tắc loại dữ liệu; phiên bị loại và lý do:
- Kết luận áp dụng cho ai, trong điều kiện nào:
- Hành động tiếp theo, rủi ro còn lại và bằng chứng cần bổ sung:
```

Một báo cáo ngắn vẫn phải giữ được ngữ cảnh. Có thể dùng cấu trúc: “Trong [nhóm và nguồn tuyển], khi làm [nhiệm vụ] ở [điều kiện], chúng tôi quan sát [hành vi, số đếm và mức trợ giúp]. Điều này gợi ý [diễn giải]. Chưa thể kết luận [giới hạn]. Nhóm sẽ [hành động] và kiểm tra [bất định quan trọng nhất].”

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ mời người đang khen sản phẩm rồi kết luận cho toàn bộ người dùng | Nguồn tuyển bỏ sót trải nghiệm trái chiều và người đã rời bỏ; tăng số phiên từ cùng nguồn vẫn giữ vùng mù | Sai: “20 khách hàng thân thiết xác nhận nhu cầu”. Đúng: nêu phạm vi nguồn, tuyển thêm đúng nhóm quyết định còn thiếu và không tự nhận mẫu đại diện. |
| Hỏi “Anh/chị có hay khó chịu với quy trình hiện tại không?” để sàng lọc | Người muốn tham gia đoán đáp án mong muốn; nhóm tuyển người đồng tình thay vì người thực sự có hành vi liên quan | Hỏi lần gần nhất thực hiện công việc, bước trực tiếp làm và công cụ đã dùng; chỉ dùng mức hài lòng sau khi xác định hành vi. |
| Nói tên nút trong nhiệm vụ hoặc chỉ đường rồi ghi hoàn thành độc lập | Nhiệm vụ đã cung cấp một phần lời giải; kết quả phản ánh khả năng làm theo hướng dẫn | Giao mục tiêu không nêu thao tác, ghi nguyên văn can thiệp và mã H0–H3; chỉ tính độc lập theo tiêu chí khóa trước. |
| Giao người điều phối thứ nhất chạy A, người thứ hai chạy B | Người điều phối và phương án bị trộn lẫn, nên không biết khác biệt đến từ đâu | Cho mỗi người điều phối chạy cả hai phương án theo kế hoạch phù hợp; giữ kịch bản, phiên bản và cách ghi nhất quán, vẫn nêu giới hạn chọn mẫu. |
| Thử trên máy tính yên tĩnh rồi phê duyệt cho điện thoại ngoài hiện trường | Bỏ qua màn hình, gián đoạn và điều kiện công việc có thể làm đảo ngược quyết định | Ghi rõ kết luận chỉ áp dụng điều kiện đã thử; thêm phiên trên điện thoại trong bối cảnh liên quan, dùng dữ liệu thử và điểm dừng an toàn. |
| Xóa phiên dừng hoặc lỗi công cụ, chỉ báo người hoàn tất | Thiếu dữ liệu bị che; mẫu số thay đổi khiến thành công trông cao hơn và mất tín hiệu về khó khăn | Giữ số bắt đầu, hoàn tất, dừng và chưa quan sát được; công khai quy tắc loại. Lỗi công cụ không mặc nhiên là thất bại của người dùng. |

## Bài thực hành

Bốn bài sau có dữ kiện giả định độc lập với nhau và với sản phẩm mẫu. Mỗi bài phải nêu giới hạn bằng chứng, không tự thêm kết quả chưa được cung cấp.

### Bài 1. Sửa tiêu chí và nguồn tuyển

Một nhóm muốn khám phá rào cản lập đơn lần đầu trên điện thoại cho người trực tiếp nhập hàng. Cửa hàng mục tiêu thường nhập hàng hằng tuần. Nhóm hiện có danh sách 30 khách hàng thân thiết đã dùng sản phẩm ít nhất ba tháng và chỉ tổ chức phiên từ 9 đến 11 giờ tại văn phòng.

**Đầu ra:** viết ba câu sàng lọc trung tính; lập ma trận hai chiều có liên quan trực tiếp đến nhiệm vụ; chỉ ra hai thay đổi về cách tiếp cận và một giới hạn vẫn còn. Không tự đặt số người cần tuyển như một bảo đảm đại diện.

### Bài 2. Phân loại trợ giúp và dữ liệu thiếu

Vòng thử mới chấp nhận **chỉ H0** cho hoàn thành độc lập; H1–H3 là có trợ giúp. Nhật ký đầy đủ của sáu phiên hợp lệ lúc bắt đầu:

| Phiên | Can thiệp cao nhất | Điều đã quan sát |
| --- | --- | --- |
| P01 | H0 | Tạo đơn và nhận biết đã lưu |
| P02 | H1 | Tạo đơn và nhận biết đã lưu |
| P03 | H2 | Tạo đơn và nhận biết đã lưu |
| P04 | H3 | Tạo đơn và nhận biết đã lưu |
| P05 | H0 | Dừng vì quay lại bán hàng, chưa hoàn tất |
| P06 | H0 | Bản mẫu hỏng trước bước lưu, phần còn lại không quan sát được |

**Đầu ra:** gán mỗi phiên vào một trong bốn nhóm: hoàn thành độc lập, hoàn thành có trợ giúp, dừng chưa hoàn tất, chưa quan sát được do công cụ. Viết bản tóm tắt số đếm có tổng bằng sáu; nêu vì sao không được gọi P06 là thất bại thao tác hay báo “4/4 người dùng thành công”.

### Bài 3. Bố trí bối cảnh mà không trộn người điều phối

Nhóm có nguồn lực cho tám phiên với người mới, hai người điều phối M1/M2 và hai điều kiện: điện thoại trong phòng yên tĩnh, điện thoại tại quầy có công việc xen kẽ. Mỗi người điều phối có thể tham gia cả hai điều kiện. Mục tiêu là khám phá rào cản, không ước lượng tác động nhân quả của gián đoạn.

**Đầu ra:** lập ma trận phân bổ đủ tám phiên; nêu ba yếu tố cần giữ tương đương, một điểm dừng an toàn và một giới hạn chưa giải quyết được. Giải thích tại sao phân bổ cân bằng chưa đủ để kết luận bối cảnh gây ra chênh lệch.

### Bài 4. Kiểm toán báo cáo triển khai rộng

Một nhóm thử tính năng nhắc việc cho nhân viên bán hàng. Tất cả dữ kiện dưới đây là giả định, độc lập với ví dụ nhập hàng phía trên:

- Mời tám người từ nhóm cộng đồng thường xuyên góp ý tích cực; sáu người tham gia.
- Cả sáu đều đã được đội sản phẩm giới thiệu ý tưởng trước đó.
- Phiên thử dùng máy tính trong phòng họp, dù nhóm định ra mắt trước cho điện thoại khi nhân viên đi gặp khách.
- Người thiết kế điều phối và nói: “Hãy mở mục Nhắc việc để đặt lịch chăm sóc khách hàng”.
- Năm người hoàn thành; trong đó ba người được chỉ vào nút lưu.
- Một người bỏ dở vì phải quay lại công việc. Người này bị bỏ khỏi bảng tổng hợp.
- Báo cáo cuối ghi: “5/5 người dùng hoàn thành, đủ cơ sở để triển khai toàn bộ”.

Hãy làm bốn việc:

1. Chỉ ra rủi ro chọn mẫu, ảnh hưởng điều phối và khoảng cách bối cảnh.
2. Sửa cách mô tả kết quả mà không tự bịa dữ kiện về người không phản hồi hoặc người dừng giữa chừng.
3. Chọn ba thay đổi nghiên cứu quan trọng nhất trước khi quyết định triển khai rộng.
4. Viết một kết luận ngắn nêu rõ điều có thể và chưa thể khẳng định.

## Câu hỏi tự kiểm tra

1. Thiên kiến có hệ thống khác dao động ngẫu nhiên ở điểm nào khi tăng số người tham gia?
2. Vì sao hạn ngạch có chủ đích không tự làm mẫu thuận tiện trở thành mẫu đại diện thống kê?
3. Khi nào H1 có thể được tính cùng H0, và vì sao không được quyết định điều đó sau khi xem kết quả?
4. Một phiên dừng do bản mẫu hỏng khác gì một phiên người tham gia không tìm được đường đi?
5. Đổi thứ tự A/B giúp kiểm soát điều gì và vì sao chưa chắc phù hợp với câu hỏi sử dụng lần đầu?
6. Một rào cản xuất hiện ở một người có thể dẫn đến sửa sản phẩm không? Khi đó nhóm chưa được khẳng định điều gì?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

Ba câu hỏi có thể dùng: “Trong hai tuần vừa qua, lần gần nhất anh/chị lập đơn nhập hàng là khi nào?”; “Trong lần đó, anh/chị trực tiếp thực hiện những bước nào?”; “Anh/chị dùng công cụ và thiết bị nào?”. Khoảng hai tuần là lựa chọn minh họa theo nhịp nhập hằng tuần đã cho, không phải chuẩn cố định; câu hỏi hỏi việc đã làm thay vì gợi người tham gia nói họ khó chịu.

Ma trận có thể dùng hai chiều: **cách làm hiện tại** (sổ giấy/bảng tính) và **điều kiện làm việc** (có thời gian riêng/vừa bán hàng vừa lập đơn). Cả hai có lý do ảnh hưởng đến kỳ vọng và hành vi; tuyển người chưa dùng sản phẩm nhưng có trực tiếp thực hiện công việc, dự kiến dùng điện thoại. Ghi những cách làm khác nếu thực tế xuất hiện thay vì ép người vào hai nhóm minh họa.

Hai thay đổi: bổ sung nguồn tiếp cận người chưa dùng sản phẩm nhưng đúng hành vi; mở lịch và hình thức tham gia phù hợp giờ làm thay vì chỉ tại văn phòng. Giới hạn còn lại là người đồng ý tham gia vẫn có thể khác người không phản hồi; ma trận này không cung cấp xác suất chọn mẫu để suy rộng tỷ lệ.

### Bài 2

- Hoàn thành độc lập: P01, **1 phiên**, vì đạt đầu ra và chỉ có H0.
- Hoàn thành có trợ giúp: P02, P03, P04, **3 phiên**, vì quy tắc vòng này loại cả H1 khỏi nhóm độc lập.
- Dừng chưa hoàn tất: P05, **1 phiên**, với lý do đã biết là quay lại bán hàng, không suy thành thiếu nhu cầu.
- Chưa quan sát được do công cụ: P06, **1 phiên**, vì bản mẫu hỏng trước khi quan sát kết quả lưu.

Tổng `1 + 3 + 1 + 1 = 6` phiên bắt đầu. Có bốn phiên quan sát thấy hoàn tất, trong đó ba có trợ giúp. P06 không cho biết người tham gia có tự lưu được hay không; báo “4/4” vừa che hai phiên còn lại vừa che mức hỗ trợ. Nếu báo chỉ số trên một tập con, phải nêu rõ tiêu chí tập con, số bị loại và lý do, đồng thời giữ đầy đủ luồng sáu phiên.

### Bài 3

| Bối cảnh | M1 | M2 | Tổng |
| --- | --- | --- | --- |
| Điện thoại trong phòng yên tĩnh | 2 | 2 | 4 |
| Điện thoại tại quầy | 2 | 2 | 4 |
| Tổng | 4 | 4 | 8 |

Giữ tương đương: lời giao nhiệm vụ và tiêu chí hoàn thành; dữ liệu cùng trạng thái bắt đầu; phiên bản bản mẫu cùng quy tắc trợ giúp. Mỗi người chỉ thử một phiên để tránh học trước nếu điều kiện nguồn lực cho phép. Dừng khi có nguy cơ lộ dữ liệu khách hàng thật, không dùng giao dịch thật để tạo áp lực.

Ma trận giảm trộn lẫn hoàn toàn người điều phối với bối cảnh vì cả M1/M2 xuất hiện ở cả hai. Người tham gia vẫn có thể khác kinh nghiệm, thiết bị hoặc nguồn tuyển; việc phân bổ chưa được mô tả là ngẫu nhiên và tám phiên chỉ là nguồn lực cho trước. Vì thế khác biệt chỉ gợi giả thuyết, không chứng minh gián đoạn gây ra kết quả hay mẫu đã đủ lực thống kê.

### Bài 4

**Về mẫu:** nguồn tuyển hẹp và thiên về người tích cực; sáu người đã biết ý tưởng nên chưa đại diện cho trải nghiệm lần đầu. Hai người không tham gia có lý do chưa biết. Người dừng giữa chừng phải còn trong luồng tuyển và báo cáo phiên, dù một số chỉ số có thể không tính được cho họ.

**Về điều phối:** lời giao nhiệm vụ tiết lộ đúng mục cần mở. Ba người được chỉ nút lưu không được coi là hoàn thành độc lập theo tiêu chí không chỉ đường. Người thiết kế sở hữu giải pháp có rủi ro kỳ vọng, nhưng chỉ từ vai trò này chưa thể khẳng định người đó cố tình gây lệch.

**Về bối cảnh:** máy tính và phòng họp không kiểm tra việc thao tác trên điện thoại khi đi gặp khách. Sự khác nhau có thể liên quan đến màn hình, di chuyển, gián đoạn hoặc công việc xen kẽ; chưa có dữ liệu để chọn một nguyên nhân.

**Về số liệu:** giữ ghi nhận sáu phiên bắt đầu, năm hoàn thành và một dừng do quay lại công việc. Trong năm phiên hoàn thành, ba có chỉ đường ở bước lưu. Hai phiên còn lại không có chỉ đường được ghi nhận ở bước đó, nhưng không được gọi là hoàn thành hoàn toàn độc lập: nhiệm vụ đã gợi đúng mục cần dùng từ đầu, và chưa có thông tin đầy đủ về các can thiệp khác. Không dùng “5/5” để che người dừng hoặc để suy rộng ra toàn bộ người dùng.

**Ba thay đổi ưu tiên có thể chọn:** tuyển thêm đúng người dùng mục tiêu chưa được giới thiệu ý tưởng từ nguồn phù hợp hơn; dùng lời giao nhiệm vụ theo mục tiêu công việc và mã trợ giúp nhất quán; kiểm tra trên điện thoại trong các hoàn cảnh liên quan với quy tắc dừng an toàn. Nếu quyết định triển khai có rủi ro lớn, vòng sau cần bổ sung bằng chứng theo rủi ro đó thay vì chỉ lặp lại cùng loại phiên với nhiều người hơn.

Một kết luận phù hợp: “Năm trong sáu người đã bắt đầu phiên hoàn thành nhiệm vụ trong điều kiện phòng họp, với lời giao nhiệm vụ nêu sẵn mục cần mở; ba trong năm người hoàn thành còn được chỉ nút lưu. Có một phiên dừng vì công việc. Nghiên cứu chưa cho biết người dùng mục tiêu có tự thực hiện được trên điện thoại ngoài thực tế hay không. Cần kiểm tra lại tuyển mẫu, lời giao nhiệm vụ và bối cảnh trước khi dùng kết quả để quyết định triển khai rộng.”

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Tăng số phiên có thể giảm dao động ngẫu nhiên khi thiết kế phù hợp, nhưng không tự thay đổi nhóm bị bỏ sót hoặc lời hỏi dẫn dắt. Một mẫu lớn từ cùng nguồn lệch vẫn có thể cho kết quả ổn định mà sai phạm vi.
2. Hạn ngạch giúp chủ động bao phủ các trải nghiệm đã chọn, nhưng không làm mọi người trong quần thể có cơ hội được chọn được biết rõ hoặc xử lý tự chọn và không phản hồi. Vì vậy không tự cho phép ước lượng tỷ lệ đại diện.
3. Chỉ khi định nghĩa nghiên cứu cho phép loại gợi mở H1 đó, chốt trước và áp dụng nhất quán. Chọn lại sau khi xem kết quả làm tiêu chí chạy theo bằng chứng mong muốn và phá khả năng so sánh.
4. Lỗi bản mẫu có thể ngăn quan sát khả năng của người dùng, nên kết quả là dữ liệu thiếu do công cụ ở bước bị ảnh hưởng. Không tìm được đường đi trong điều kiện hợp lệ là quan sát về rào cản thao tác; vẫn cần kiểm tra nhiệm vụ và điều phối trước khi giải thích nguyên nhân.
5. Đổi thứ tự giúp giảm việc lợi thế học trước hoặc mệt mỏi luôn rơi vào cùng một phương án. Tuy nhiên người đã thử A không còn là người chưa từng thấy nhiệm vụ khi thử B, nên câu hỏi sử dụng lần đầu có thể cần những nhóm người khác nhau và kiểm soát khác biệt nhóm.
6. Có, nếu rào cản rõ và rủi ro hoặc chi phí sửa hợp lý, nhất là vấn đề an toàn hay tiếp cận. Một quan sát vẫn không cho biết tỷ lệ gặp lỗi trong thị trường, và việc sửa cần kiểm tra lại thay vì mặc nhiên coi đã cải thiện kết quả chung.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nghiên cứu nêu rõ quyết định, nhóm người, nhiệm vụ và bối cảnh cần hiểu.
- [ ] Tiêu chí tuyển dựa vào hành vi gần đây phù hợp nhịp công việc, không chỉ tuổi hay lời khen.
- [ ] Ma trận tuyển giải thích vì sao mỗi chiều ảnh hưởng đến quyết định và đánh dấu nhóm chưa bao phủ.
- [ ] Sổ tuyển giữ được số được mời, phản hồi, bắt đầu, hoàn tất và dừng; lý do chưa biết không bị đoán thêm.
- [ ] Lời giao nhiệm vụ không tiết lộ tên nút hoặc đường đi đang cần kiểm tra.
- [ ] Mã trợ giúp và tiêu chí hoàn thành được khóa trước; mọi can thiệp được ghi cùng phiên.
- [ ] Người điều phối, thiết bị, bối cảnh và phiên bản không bị trộn hoàn toàn trong so sánh mà không nêu giới hạn.
- [ ] Sự cố công cụ, dữ liệu thiếu và phiên chạy lại có quy tắc riêng, không âm thầm xóa hoặc tính thành người mới.
- [ ] Người tham gia được thông báo phù hợp; có quyền dừng, dữ liệu thử an toàn và giới hạn truy cập bản ghi.
- [ ] Báo cáo tách quan sát khỏi diễn giải, giữ mẫu số cùng mức hỗ trợ và nêu bằng chứng cần thêm trước quyết định lớn.

## Ghi nhớ

Thông điệp cốt lõi là giữ liền nhau **người tham gia, cách điều phối, bối cảnh và kết luận**. Khi một trong ba điều kiện đầu thay đổi, PM phải xem lại mức độ bằng chứng còn hỗ trợ quyết định sản phẩm.

## Tài liệu tham khảo

- [GOV.UK Service Manual — User research](https://www.gov.uk/service-manual/user-research)
  Tra cứu hướng dẫn chính thức về tuyển người tham gia, lập kế hoạch, thử khả năng sử dụng có điều phối và nghiên cứu theo bối cảnh công việc.
- [Nielsen Norman Group — Thư viện nghiên cứu trải nghiệm người dùng](https://www.nngroup.com/articles/)
  Tra cứu các chủ đề “moderated usability testing”, “facilitating usability tests” và “recruiting participants” để thiết kế nhiệm vụ trung tính và quản lý ảnh hưởng điều phối.
- [American Association for Public Opinion Research — AAPOR](https://aapor.org/)
  Tra cứu “Best Practices for Survey Research” và hướng dẫn về mẫu phi xác suất để phân biệt độ bao phủ, không phản hồi và giới hạn suy rộng; không dùng hướng dẫn khảo sát để tự gán tính đại diện cho nghiên cứu khám phá nhỏ.
