# Chuyển phản hồi thử nghiệm thành quyết định thiết kế có lý do

> **Trọng tâm bài học:** Chuyển hành vi quan sát và lời phản hồi trong thử nghiệm thành vấn đề, phương án và hồ sơ quyết định có thể truy ngược bằng chứng.
> **Nguyên tắc cốt lõi:** Không coi đề xuất của người tham gia là yêu cầu bắt buộc; mỗi lựa chọn phải nêu phạm vi kết luận, đánh đổi, điều chưa chắc và cách kiểm chứng tiếp theo.

## Mục tiêu học tập

- Tách hành vi quan sát được khỏi lời nói, suy diễn và đề xuất giải pháp.
- Xác định một vấn đề thiết kế ảnh hưởng đến mục tiêu nào, trong bối cảnh và nhóm người dùng nào.
- Xử lý phản hồi mâu thuẫn mà không mặc định số đông luôn đúng.
- Chọn thay đổi, giữ nguyên, thử thêm hoặc tạm hoãn với lý do rõ ràng.
- Ghi lại quyết định để đội triển khai và lần thử nghiệm sau đều truy được nguồn gốc.

## Từ “người dùng nói gì” đến “sản phẩm nên thay đổi điều gì”

Một buổi thử nghiệm giải pháp thường kết thúc bằng nhiều loại thông tin: người dùng không tìm thấy nút, hiểu sai một trạng thái, đề nghị thêm tính năng, thích một màu sắc, hoặc hoàn thành tác vụ nhưng vẫn nói rằng giao diện khó dùng. Nếu đưa tất cả vào backlog như những yêu cầu phải làm, đội sản phẩm sẽ có nhiều việc hơn nhưng chưa chắc giải quyết đúng vấn đề.

Trong quản lý sản phẩm, phản hồi thử nghiệm là **đầu vào cho quyết định**, không phải danh sách mệnh lệnh thiết kế. Công việc của Product Manager cùng nhà thiết kế và các bên liên quan là biến đầu vào đó thành một chuỗi có thể kiểm tra:

> Bằng chứng → diễn giải có điều kiện → vấn đề cần giải quyết → phương án → quyết định và lý do → cách xác minh tiếp theo.

“Có lý do” không có nghĩa là tìm lời giải thích thuyết phục cho phương án đã thích từ trước. Một quyết định có lý do phải chỉ ra bằng chứng nào ủng hộ, điều gì còn chưa biết, phương án nào đã được cân nhắc, đánh đổi nào được chấp nhận và kết quả nào sẽ khiến đội thay đổi quyết định.

Bài học tập trung vào giai đoạn sau thử nghiệm giải pháp: tổng hợp phản hồi, đánh giá sức nặng của bằng chứng và lựa chọn thay đổi thiết kế. Đây là cầu nối giữa kiểm chứng giả thuyết với ưu tiên công việc, lập lộ trình và đo lường sau khi triển khai. Nó không thay thế việc nghiên cứu vấn đề, kiểm tra khả thi kỹ thuật hay xác nhận hiệu quả kinh doanh.

### Sơ đồ từ bằng chứng đến quyết định

```mermaid
flowchart TD
    A["Khôi phục mục tiêu và tác vụ thử nghiệm"] --> B["Tách quan sát, lời nói và diễn giải"]
    B --> C["Gom vấn đề theo hệ quả và nhóm người dùng"]
    C --> D["Đối chiếu bằng chứng trái chiều và mức nghiêm trọng"]
    D --> E{"Đủ căn cứ chọn hướng tiếp theo?"}
    E -->|Chưa| F["Thiết kế phép thử để phân biệt nguyên nhân"]
    F --> B
    E -->|Đủ trong phạm vi đã nêu| G["So sánh phương án và ghi đánh đổi"]
    G --> H["Lưu quyết định, chủ trì và tiêu chí xem xét lại"]
    H --> I["Thử lại hoặc triển khai có điều kiện"]
    I --> J{"Có tín hiệu trái với kỳ vọng?"}
    J -->|Có| C
    J -->|Chưa thấy| K["Tiếp tục theo dõi các rủi ro còn mở"]
```

Nhánh “đủ” chỉ cho phép chọn **bước tiếp theo** trong phạm vi bằng chứng; nó không tự động cho phép phát hành. Nhánh quay lại giữ khả năng sửa quyết định khi dữ liệu mới bác bỏ cách diễn giải cũ.

## 1. Đặt phản hồi trở lại mục tiêu thử nghiệm

Không thể kết luận phản hồi quan trọng đến đâu nếu quên buổi thử nghiệm đang tìm câu trả lời cho câu hỏi nào. Trước khi tổng hợp, hãy khôi phục bốn thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Vấn đề người dùng | Người dùng đang cố đạt kết quả gì? | Chuẩn bị hồ sơ hoàn phí nhưng chưa gửi khi chưa kiểm tra xong. |
| Giả thuyết giải pháp | Cơ chế nào được kỳ vọng giúp họ? | Phân biệt lưu nháp và gửi duyệt sẽ giúp họ kiểm soát thời điểm gửi. |
| Đối tượng và bối cảnh | Thử với ai, làm việc gì, trong điều kiện nào? | Nhân viên mới và nhân viên đã dùng sản phẩm, làm tác vụ trên nguyên mẫu máy tính. |
| Bằng chứng cần tìm | Quan sát nào có thể ủng hộ hoặc bác bỏ? | Tự lưu được bản nháp, hiểu trạng thái hiện tại và không gửi ngoài ý muốn. |

Một lời khen “giao diện trông chuyên nghiệp” không đủ xác nhận người dùng hiểu thao tác gửi duyệt. Tương tự, hoàn thành tác vụ trên nguyên mẫu chưa chứng minh rằng họ sẽ dùng sản phẩm thường xuyên hoặc công ty sẽ mua sản phẩm.

Có thể phân loại câu hỏi để tránh kết luận vượt quá dữ liệu:

- **Khả năng sử dụng:** người dùng có tìm, hiểu và thực hiện được thao tác không?
- **Giá trị cảm nhận:** giải pháp có giúp giải quyết vấn đề đáng quan tâm không?
- **Sự phù hợp quy trình:** giải pháp có hoạt động trong cách tổ chức công việc thực tế không?
- **Khả thi kỹ thuật:** hệ thống có đáp ứng được hành vi, dữ liệu và độ tin cậy cần thiết không?
- **Hiệu quả kinh doanh:** giải pháp có tạo ra kết quả đáng đầu tư trong điều kiện vận hành thật không?

Thử nghiệm có thể cung cấp tín hiệu cho nhiều câu hỏi, nhưng không phải câu nào cũng được trả lời với cùng mức chắc chắn. Với nguyên mẫu không kết nối dữ liệu thật, chẳng hạn, không nên tuyên bố đã xác nhận tốc độ xử lý hoặc tính đúng đắn của việc lưu hồ sơ.

## 2. Ghi nhận dữ liệu trước khi đặt tên vấn đề

### 2.1. Bốn lớp thông tin không nên trộn lẫn

| Lớp | Nội dung | Ví dụ | Cách sử dụng |
|---|---|---|---|
| Quan sát | Điều đã xảy ra trong phiên thử nghiệm | Người tham gia bấm “Hoàn tất” khi được yêu cầu chỉ lưu nháp. | Dùng để mô tả hiện tượng, kèm tác vụ và điều kiện. |
| Lời nói | Điều người tham gia diễn đạt | “Tôi tưởng nút này chỉ lưu lại.” | Giúp hiểu kỳ vọng; không tự động đại diện cho mọi người dùng. |
| Diễn giải | Cách đội giải thích hiện tượng | Người tham gia có thể đồng nhất hoàn tất biểu mẫu với lưu nháp. | Là giả thuyết cần đối chiếu với dữ liệu khác. |
| Đề xuất | Một cách thay đổi sản phẩm | Đổi nhãn nút, tách hai hành động hoặc thêm xác nhận. | Là phương án để đánh giá, không phải sự thật đã được chứng minh. |

Một ghi chú như “người dùng cần pop-up xác nhận” đã nhảy từ dữ liệu sang giải pháp. Ghi chú tốt hơn là: “Ở tác vụ chỉ lưu nháp, N1 bấm ‘Hoàn tất’; sau khi nguyên mẫu hiện trạng thái đã gửi, N1 nói muốn có bước xác nhận.” Khi đó đội còn cơ hội tìm nguyên nhân thay vì chỉ thêm một hộp thoại.

### 2.2. Đơn vị ghi nhận nên đủ nhỏ để truy ngược

Mỗi ghi nhận nên bao gồm:

- Mã phiên hoặc mã người tham gia, không cần đưa tên thật vào bảng tổng hợp dùng rộng rãi.
- Tác vụ, điểm trong luồng và phiên bản thiết kế.
- Hành vi cụ thể và kết quả đối với tác vụ.
- Lời nói liên quan, ghi đúng mức cần thiết.
- Người điều phối có gợi ý hay trợ giúp trước đó hay không.
- Điều kiện đáng chú ý như lỗi nguyên mẫu, dữ liệu giả khó hiểu hoặc thiết bị không phù hợp.

Nếu người điều phối nói “nút lưu ở góc trên” rồi người tham gia lưu được, không thể tính đó là hoàn thành độc lập. Nếu một đường dẫn bị hỏng trong nguyên mẫu, cần tách lỗi đó khỏi bằng chứng về mô hình tư duy của người dùng.

Hãy giữ dữ liệu gốc riêng với phần diễn giải. Khi chia sẻ trích dẫn hoặc hình ảnh, chỉ dùng thông tin cần thiết và phù hợp với phạm vi đồng ý của người tham gia. Việc một chi tiết xuất hiện trong bản ghi không có nghĩa nó cần xuất hiện trong mọi tài liệu quyết định.

## 3. Gom thành vấn đề mà không làm mất bối cảnh

### 3.1. Gom theo trở ngại đối với kết quả, không chỉ theo thành phần giao diện

Gom tất cả phản hồi về “nút” vào một nhóm giúp phân công thiết kế, nhưng thường không giải thích được vấn đề. Nút bị bỏ qua, nhãn nút bị hiểu sai và nút phản hồi chậm là ba cơ chế khác nhau.

Một phát biểu vấn đề có ích có thể viết theo cấu trúc:

> Khi **[nhóm người dùng]** đang **[tác vụ/bối cảnh]**, họ **[hành vi hoặc hiểu nhầm]**, khiến **[hệ quả đối với mục tiêu]**. Bằng chứng hiện có là **[mã ghi nhận]**; chưa rõ **[điểm chưa biết]**.

Ví dụ:

> Khi nhân viên mới chuẩn bị hồ sơ để xem lại sau, một số người hiểu “Hoàn tất” là lưu chứ không phải gửi duyệt, khiến họ gửi hồ sơ sớm hơn ý định. Hiện tượng xuất hiện ở N1, N2 và N3 trong tác vụ lưu nháp của phiên bản V0. Chưa biết hiện tượng phổ biến đến đâu trong môi trường làm việc thật.

Phát biểu này tốt hơn “nút chưa đẹp” vì chỉ rõ đối tượng, tác vụ và hệ quả. Nó cũng tốt hơn “cần thêm pop-up” vì chưa khóa đội vào một phương án.

### 3.2. Đếm người, đếm lần gặp và đếm cơ hội quan sát là ba việc khác nhau

Một người than phiền ba lần không tương đương ba người gặp vấn đề. Một lỗi xuất hiện trong ba tác vụ của cùng người cũng không phải ba quan sát độc lập về ba người dùng khác nhau.

Khi ghi tần suất, phải nêu mẫu số phù hợp:

- Bao nhiêu người thực sự đi qua điểm thiết kế đó?
- Bao nhiêu người trong từng nhóm gặp vấn đề?
- Có ai bị chặn ở bước trước nên chưa có cơ hội quan sát không?
- Đang đếm số người, số tác vụ hay số sự kiện?

Ví dụ, “3 trong 8 người tham gia hiểu sai” khác với “3 trong 5 người mới hiểu sai”. Hai cách diễn đạt có thể cùng đúng nhưng phục vụ hai câu hỏi khác nhau. Không được chuyển chúng thành kết luận “60% người dùng mới của thị trường sẽ mắc lỗi” từ một mẫu thử nghiệm định tính nhỏ, được tuyển chọn có chủ đích.

### 3.3. Chủ động tìm bằng chứng trái chiều

Với mỗi nhóm vấn đề, hãy hỏi:

- Ai không gặp vấn đề và họ đã làm khác điều gì?
- Vấn đề có liên quan kinh nghiệm, tác vụ, quyền truy cập hay ngữ cảnh không?
- Có phiên nào lời nói mâu thuẫn với hành vi?
- Có cách giải thích khác như kịch bản tác vụ dẫn dắt, trình tự thử nghiệm hoặc lỗi nguyên mẫu không?

Người đã quen sử dụng thành công không nhất thiết bác bỏ khó khăn của người mới. Ngược lại, sự bối rối trong một phiên bị gián đoạn cũng không đủ chứng minh thiết kế hỏng cho cả nhóm.

## 4. Đánh giá sức nặng: mức nghiêm trọng, độ tin cậy và ưu tiên

Ba khái niệm này liên quan nhưng không đồng nhất.

### Mức nghiêm trọng: điều gì xảy ra nếu vấn đề xảy ra?

Xem xét hậu quả đối với người dùng và khả năng phục hồi:

- Không hoàn thành được tác vụ hay chỉ chậm hơn một chút?
- Có mất dữ liệu, gửi nhầm thông tin hoặc thực hiện hành động không đúng ý định không?
- Người dùng có nhận ra lỗi và tự khắc phục được không?
- Hệ quả có ảnh hưởng đến một nhóm vốn ít có lựa chọn thay thế không?

Một lỗi có khả năng gây gửi sai dữ liệu có thể cần xử lý sớm dù mới thấy một lần. Một ý kiến màu sắc lặp lại nhiều lần vẫn có thể ít quan trọng nếu không ảnh hưởng đến đọc hiểu, khả năng tiếp cận hay mục tiêu tác vụ.

### Độ tin cậy: đội chắc đến đâu về hiện tượng và nguyên nhân?

Có thể phân biệt:

- **Tin cậy về hiện tượng:** đã trực tiếp thấy người tham gia bấm sai và nghe họ giải thích.
- **Tin cậy về cơ chế:** có bằng chứng cho thấy nhãn và sự thiếu rõ ràng trạng thái là nguyên nhân chính.
- **Tin cậy về phạm vi:** biết nhóm nào chịu ảnh hưởng và hiện tượng xảy ra rộng đến đâu.

Đội có thể rất chắc rằng lỗi đã xảy ra nhưng chưa chắc rằng chỉ đổi nhãn là đủ giải quyết. Ghi một nhãn “độ tin cậy cao” cho tất cả sẽ che mất sự khác biệt quan trọng này.

### Ưu tiên: nên dành nguồn lực cho việc gì trước?

Ưu tiên còn phụ thuộc vào:

- Mối liên hệ với vấn đề và mục tiêu sản phẩm hiện tại.
- Mức độ tiếp xúc dự kiến của nhóm mục tiêu với luồng đó, nếu đã có dữ liệu đáng tin.
- Hậu quả nếu giữ nguyên trong thời gian chờ.
- Chi phí, phụ thuộc kỹ thuật và khả năng đảo ngược thay đổi.
- Giá trị của việc thu thập thêm bằng chứng trước khi đầu tư lớn.

Không cần ép mọi yếu tố vào một phép nhân điểm. Các mức “cao, vừa, thấp” thường không có khoảng cách số học rõ ràng; nhân chúng có thể tạo cảm giác chính xác giả. Nếu dùng bảng chấm điểm để thảo luận, vẫn phải giữ phần lý do và xử lý riêng những rủi ro không thể bù bằng lợi ích ở chỉ số khác.

Một bảng tổng hợp gọn có thể là:

| Vấn đề | Bằng chứng | Hệ quả | Điều còn chưa chắc | Hướng xử lý |
|---|---|---|---|---|
| Hiểu lưu nháp thành gửi duyệt | Quan sát trực tiếp ở một số người mới | Hành động trái ý định, khó thu hồi trong quy trình dự kiến | Phương án sửa nào đủ hiệu quả? | Ưu tiên thiết kế lại và thử lại trước khi mở rộng. |
| Muốn có phím tắt gửi | Lời đề xuất của người dùng thành thạo | Có thể tiết kiệm thao tác lặp lại | Tần suất công việc và nguy cơ gửi nhầm | Chưa đưa vào bản sửa này; tìm thêm bằng chứng về nhu cầu. |
| Không thích hình minh họa | Ý kiến thẩm mỹ riêng lẻ | Chưa thấy tác động lên tác vụ | Có ảnh hưởng phân tâm hoặc đọc hiểu không? | Giữ nguyên hiện tại, không biến thành việc ưu tiên. |

## 5. Tách nhu cầu khỏi giải pháp được đề nghị

Người dùng thường diễn đạt nhu cầu bằng một giải pháp quen thuộc: “thêm bộ lọc”, “cho xuất Excel”, “thêm xác nhận”. Những đề xuất đó có giá trị vì hé lộ cách họ đang giải quyết công việc. Tuy nhiên, quyết định thiết kế cần đi thêm một bước.

Ví dụ:

| Phản hồi | Nhu cầu hoặc trở ngại có thể nằm phía sau | Điều cần xác minh | Phương án ngoài đề xuất ban đầu |
|---|---|---|---|
| “Phải có xác nhận trước khi gửi.” | Cần biết rõ thao tác nào làm hồ sơ rời trạng thái nháp. | Người dùng nhầm nhãn, không thấy trạng thái hay sợ không thể sửa? | Tách hành động, hiển thị trạng thái, màn xem lại hoặc xác nhận ở tình huống phù hợp. |
| “Đừng bắt bấm thêm nữa.” | Muốn xử lý tác vụ lặp lại nhanh hơn. | Tần suất gửi và bước nào thực sự dư thừa? | Giữ luồng ngắn nhưng làm rõ ý nghĩa nút; cân nhắc công cụ tăng tốc sau. |
| “Tự gửi giúp tôi khi điền đủ.” | Muốn giảm việc phải theo dõi hồ sơ. | Có thật mọi hồ sơ điền đủ đều sẵn sàng gửi không? | Nhắc hồ sơ đã sẵn sàng, không mặc định thay người dùng quyết định gửi. |

Các nhu cầu trong cột giữa là **diễn giải**, chưa phải sự thật. Cần đối chiếu lời nói, hành vi và quy trình thực tế trước khi dùng chúng làm nền tảng đầu tư.

Không cần “hỏi tại sao” máy móc nhiều lần. Có thể hỏi người tham gia kể một tình huống gần đây, điều họ muốn tránh hoặc cách họ xử lý hiện tại. Mục tiêu là hiểu công việc và hậu quả, không dẫn họ đến câu trả lời đội mong muốn.

## 6. Xử lý phản hồi mâu thuẫn

Hai người có thể nói trái ngược nhưng đều phản ánh một nhu cầu hợp lý. Người mới muốn chắc chắn trước khi gửi; người thành thạo không muốn thêm một bước xác nhận lặp lại. Bỏ phiếu xem bên nào đông hơn thường làm mất nguyên nhân khác biệt.

Thực hiện lần lượt:

1. **So sánh bối cảnh:** họ có cùng mục tiêu, kinh nghiệm và tần suất tác vụ không?
2. **Đối chiếu hành vi:** phản hồi xuất hiện sau một lỗi thật hay khi tưởng tượng một tính năng?
3. **Tìm nhu cầu chung:** ví dụ, cả hai đều muốn thao tác đúng ý định với ít công sức.
4. **Tạo phương án giải quyết cơ chế:** làm rõ hành động trước khi thêm lớp kiểm soát mới.
5. **Thử với các nhóm chịu ảnh hưởng:** không chỉ thử lại với nhóm đã đưa ra đề xuất được chọn.

Không phải mâu thuẫn nào cũng cần cá nhân hóa giao diện. Thêm tùy chọn “tắt mọi xác nhận” có thể tạo chi phí cấu hình, tăng biến thể cần kiểm tra và khiến đội né tránh việc sửa nhãn không rõ nghĩa.

Nếu vẫn phải chọn một đánh đổi, hãy nói rõ: “Bản này ưu tiên tránh gửi ngoài ý định ở nhóm nhân viên mới; vẫn giữ đường đi ngắn cho người thành thạo. Nhu cầu phím tắt được xem xét riêng khi có dữ liệu về tác vụ lặp lại.” Đây là quyết định có phạm vi, không phải tuyên bố một nhóm người dùng quan trọng tuyệt đối hơn nhóm kia.

## 7. Chọn loại quyết định phù hợp

Không phải mọi phản hồi đều kết thúc bằng “sửa giao diện”. Có ít nhất năm hướng xử lý:

| Quyết định | Khi nào hợp lý? | Điều cần ghi lại |
|---|---|---|
| Thay đổi | Vấn đề và hướng khắc phục đủ rõ để làm bước tiếp theo. | Phạm vi thay đổi, lý do, rủi ro phát sinh, cách xác minh. |
| Giữ nguyên | Thiết kế đạt mục tiêu hiện tại hoặc đề xuất chưa đem lại lợi ích đủ rõ. | Bằng chứng giữ nguyên và điều kiện xem xét lại. |
| Thử thêm | Chưa phân biệt được các nguyên nhân hoặc lựa chọn thiết kế. | Câu hỏi cần trả lời, phép thử nhỏ nhất có ích, người chịu trách nhiệm. |
| Tạm hoãn | Vấn đề có thật nhưng chưa phù hợp mục tiêu, phụ thuộc hoặc nguồn lực hiện tại. | Hệ quả chấp nhận trong thời gian chờ và mốc hoặc điều kiện quay lại. |
| Loại bỏ hoặc quay lại giả thuyết | Giải pháp không giải quyết đúng vấn đề, hoặc chi phí/rủi ro vượt lợi ích. | Giả thuyết bị bác bỏ, bằng chứng và hướng khám phá tiếp. |

“Chưa làm” không đồng nghĩa “không quan trọng”. Nhưng “đưa vào backlog” cũng không phải một quyết định đầy đủ nếu không có lý do, điều kiện ưu tiên và người chịu trách nhiệm.

Cần tách ba quyết định thường bị gộp:

- **Chọn hướng thiết kế:** phương án nào đáng đầu tư tiếp?
- **Cho phép triển khai:** phương án đã đủ rõ và khả thi để xây dựng chưa?
- **Cho phép mở rộng phát hành:** bằng chứng sử dụng thật và các điều kiện vận hành đã đáp ứng chưa?

Chọn một hướng sau thử nghiệm không tự động đồng nghĩa được phát hành cho toàn bộ người dùng.

## 8. Hồ sơ quyết định: ngắn nhưng truy được lý do

Một hồ sơ quyết định hữu ích phải giúp người không dự buổi thử nghiệm hiểu vì sao đội làm việc này, thay vì chỉ thấy bản vẽ cuối cùng.

```text
Mã quyết định / ngày / phiên bản:
Người chịu trách nhiệm và người cần tham gia:

Bối cảnh và kết quả người dùng cần đạt:
Câu hỏi hoặc giả thuyết đang kiểm tra:
Bằng chứng liên quan: mã phiên, tác vụ, phiên bản, trợ giúp nếu có.
Vấn đề được kết luận trong phạm vi nào:
Điểm chưa chắc và bằng chứng trái chiều:

Các phương án đã cân nhắc:
Tiêu chí lựa chọn:
Quyết định và phạm vi không làm:
Lý do chọn, đánh đổi và rủi ro chấp nhận:

Trạng thái: hướng thiết kế / chờ thử lại / sẵn sàng triển khai / trạng thái khác.
Cách kiểm chứng: tác vụ, đối tượng, dấu hiệu đạt và điều kiện phải xem xét lại.
Người làm bước tiếp theo và thời điểm hoặc điều kiện rà soát:
```

Không nhất thiết dùng một công cụ riêng. Hồ sơ có thể nằm cạnh bản thiết kế hoặc trong tài liệu sản phẩm, miễn được liên kết với bằng chứng và công việc triển khai. Tránh sao chép cùng một quyết định sang nhiều nơi rồi để các bản mâu thuẫn nhau.

Câu “đổi nút theo phản hồi người dùng” quá mơ hồ. Câu tốt hơn là:

> Tách “Lưu bản nháp” và “Gửi duyệt” vì ba nhân viên mới đã hiểu “Hoàn tất” là lưu trong tác vụ chỉ chuẩn bị hồ sơ. Phương án này làm rõ hệ quả ngay tại điểm hành động mà chưa thêm bước xác nhận cho mọi lần gửi. Cần thử lại để biết việc tách hành động và hiển thị trạng thái đã đủ tránh gửi ngoài ý định hay chưa.

## 9. Sản phẩm mẫu: quyết định thiết kế luồng hồ sơ hoàn phí

### 9.1. Dữ liệu thử nghiệm giả định

Đây là tình huống học tập hư cấu, không phải số liệu của một sản phẩm thực tế.

Một sản phẩm nội bộ cho phép nhân viên lập hồ sơ hoàn phí. Bản nguyên mẫu V0 có biểu tượng lưu ở góc trên và nút “Hoàn tất” ở cuối biểu mẫu. Trong logic nguyên mẫu, biểu tượng lưu tạo bản nháp; “Hoàn tất” gửi hồ sơ đến người duyệt. Hồ sơ đã gửi chưa có thao tác thu hồi trong phạm vi thiết kế đang thử.

Đội thử với tám người: năm nhân viên mới dùng sản phẩm, ký hiệu N1–N5, và ba nhân viên đã quen sản phẩm, ký hiệu E1–E3. Tất cả nhận cùng tác vụ:

> Chuẩn bị hồ sơ hoàn phí 450.000 đồng để bạn kiểm tra lại sau. Chưa gửi hồ sơ cho người duyệt.

Không có hướng dẫn trước về hai hành động. Tất cả tám người đều đến được điểm lựa chọn lưu hoặc hoàn tất. Các nhận xét sau tác vụ không được tính là bằng chứng hoàn thành độc lập.

| Người | Nhóm | Hành vi ở điểm lưu/gửi | Kết quả của tác vụ |
|---|---|---|---|
| N1 | Mới | Bấm “Hoàn tất”, sau đó nói tưởng đây là lưu. | Nguyên mẫu chuyển sang đã gửi, không đạt. |
| N2 | Mới | Bấm “Hoàn tất”, chưa nhận ra đã gửi đến khi xem trạng thái. | Không đạt. |
| N3 | Mới | Bấm “Hoàn tất”, sau lỗi đề nghị thêm xác nhận. | Không đạt. |
| N4 | Mới | Dừng lại tìm nơi lưu, sau đó tự dùng biểu tượng lưu. | Đạt, có do dự. |
| N5 | Mới | Tự dùng biểu tượng lưu và nhận biết bản nháp. | Đạt. |
| E1 | Đã quen | Dùng biểu tượng lưu; sau tác vụ muốn giữ thao tác gửi ngắn gọn. | Đạt. |
| E2 | Đã quen | Dùng biểu tượng lưu. | Đạt. |
| E3 | Đã quen | Dùng biểu tượng lưu; muốn trạng thái nháp rõ hơn. | Đạt. |

Tổng cộng có năm người hoàn thành tác vụ: hai người mới và ba người đã quen. Ba người mới gửi ngoài ý định trong nguyên mẫu. Cách tính này dựa trên kết quả tác vụ, không phải việc họ đã đi đến một màn hình kết thúc.

### 9.2. Kết luận được và chưa được

**Có thể kết luận trong phạm vi thử nghiệm:**

- Thiết kế V0 cho phép xảy ra hiểu nhầm nghiêm trọng giữa chuẩn bị hồ sơ và gửi duyệt.
- Hiện tượng đã quan sát nằm ở nhóm người mới; nhóm đã quen trong mẫu này không gặp lỗi đó.
- Nút “Hoàn tất” không diễn đạt rõ hệ quả đối với ít nhất một số người tham gia.
- Nhu cầu làm rõ trạng thái cũng đáng kiểm tra, nhưng không thể từ một lời đề nghị kết luận mọi người đều cần cùng cách hiển thị.

**Chưa thể kết luận:**

- Tỷ lệ gửi nhầm ngoài thực tế là bao nhiêu.
- Chỉ đổi nhãn nút sẽ loại bỏ toàn bộ vấn đề.
- Mọi người dùng đều muốn hoặc đều ghét hộp thoại xác nhận.
- Sửa thiết kế này sẽ làm tăng mức độ sử dụng hoặc doanh thu bao nhiêu.

Mức nghiêm trọng được đánh giá cao trong phạm vi tác vụ vì hành động trái ý định đưa hồ sơ sang người duyệt và thiết kế chưa có đường thu hồi. Điều đó không đòi hỏi phải bịa một tỷ lệ thiệt hại để hợp lý hóa việc xử lý.

### 9.3. Các phương án

| Phương án | Lợi ích kỳ vọng | Hạn chế hoặc rủi ro | Câu hỏi còn mở |
|---|---|---|---|
| A. Chỉ đổi “Hoàn tất” thành “Gửi duyệt”. | Thay đổi nhỏ, làm rõ một phần hệ quả. | Chỗ lưu nháp vẫn khó tìm; trạng thái chưa chắc rõ. | Người mới có tự tìm được hành động lưu không? |
| B. Hiện hai hành động “Lưu bản nháp”, “Gửi duyệt”, kèm trạng thái gần vùng thao tác. | Làm rõ hai mục đích và trạng thái; không mặc định thêm một bước cho mọi lần gửi. | Có thêm thành phần cần phân biệt; thứ bậc thị giác có thể vẫn dẫn bấm sai. | Người dùng có chọn đúng và hiểu kết quả không? |
| C. Giữ giao diện, thêm xác nhận khi bấm “Hoàn tất”. | Có thêm cơ hội dừng trước khi gửi. | Giữ lại nhãn mơ hồ; bước xác nhận có thể bị bỏ qua hoặc gây chậm. | Người dùng có thực sự hiểu và đọc xác nhận không? |

Đội chọn B làm **hướng thiết kế để thử lại**, chưa chấp thuận phát hành. Lý do: B xử lý đồng thời khả năng tìm thấy hành động lưu và sự phân biệt lưu/gửi, trong khi không dùng một lớp xác nhận để che vấn đề ở hành động gốc.

Việc chọn B không chứng minh rằng hộp thoại xác nhận luôn không cần thiết. Nếu thử lại vẫn có gửi ngoài ý định, hoặc quy trình thật cho thấy hậu quả lớn hơn giả định, đội phải xem xét lại kiểm soát trước khi gửi và khả năng phục hồi.

### 9.4. Hồ sơ quyết định mẫu

```text
Mã: SD-010-D1. Phiên bản xuất phát: V0.
Chủ trì: PM. Cùng tham gia: thiết kế sản phẩm và kỹ sư phụ trách luồng hồ sơ.

Mục tiêu: nhân viên chủ động chuẩn bị, lưu và gửi hồ sơ đúng thời điểm.
Bằng chứng: tác vụ lưu nháp của N1–N5, E1–E3 trên V0.
Phát hiện chính: 3/8 người gửi ngoài ý định; cả ba thuộc nhóm 5 người mới.
Bằng chứng trái chiều: 3/3 người đã quen lưu đúng; N4, N5 cũng lưu đúng.
Điểm chưa chắc: mức phổ biến ngoài thực tế; hiệu quả của từng thành phần sửa.

Quyết định: tạo V1 theo phương án B để thử lại.
Cụ thể: hiển thị hành động Lưu bản nháp và Gửi duyệt bằng nhãn đầy đủ;
trạng thái thể hiện rõ hồ sơ đang là nháp hay đã gửi.
Không làm trong quyết định này: phím tắt gửi, tự động gửi, thêm xác nhận đại trà.

Lý do: sửa sự mơ hồ tại điểm quyết định; không chỉ thêm cảnh báo sau nhãn mơ hồ.
Đánh đổi: vùng thao tác có thêm thông tin, cần kiểm tra độ dễ phân biệt.
Không khẳng định: B đã an toàn để mở rộng phát hành.

Bước tiếp: nhà thiết kế hoàn thiện nguyên mẫu; kỹ sư kiểm tra ngữ nghĩa lưu/gửi,
bao gồm trường hợp lưu hoặc gửi thất bại; PM tổ chức thử lại trước quyết định triển khai.
Rà soát: sau vòng thử V1, hoặc ngay khi phát hiện gửi ngoài ý định mới.
```

Đây là một gói thay đổi thiết kế. Nếu V1 tốt hơn, đội chỉ có thể nói gói này cho tín hiệu tốt hơn trong điều kiện đã thử. Chưa thể tách riêng mức đóng góp của nhãn nút, vị trí hành động và trạng thái nếu không có cách thử thích hợp cho câu hỏi đó.

### 9.5. Đầu ra nghiệm thu và xử lý ngoại lệ cho V1

Hồ sơ SD-010-D1 ở trên là sản phẩm quyết định hoàn chỉnh; bảng dưới chuyển phạm vi của nó thành tiêu chí có thể bàn giao. Đây là **yêu cầu thiết kế và kiểm chứng**, không phải kết quả đã đạt của V1.

| Mã | Given: điều kiện ban đầu | When: hành động hoặc tình huống | Then: kết quả cần kiểm chứng |
|---|---|---|---|
| AC1 | Nhân viên đang sửa một hồ sơ chưa gửi. | Chọn “Lưu bản nháp” và hệ thống xác nhận lưu thành công. | Hiển thị bản nháp đã lưu, chưa gửi; hồ sơ không được chuyển cho người duyệt. |
| AC2 | Nhân viên đã kiểm tra xong một hồ sơ hợp lệ và muốn gửi. | Chủ động chọn “Gửi duyệt” và hệ thống xác nhận gửi thành công. | Hiển thị trạng thái đã gửi, phân biệt rõ với nháp; không chỉ hiện “Hoàn tất” chung chung. |
| AC3 | Hồ sơ đã điền đủ nhưng nhân viên còn muốn xem lại. | Chỉ tiếp tục sửa hoặc lưu nháp, chưa chọn gửi. | Không tự chuyển sang đã gửi; đủ dữ liệu không được coi là đồng ý gửi. |
| AC4 | Có thay đổi chưa lưu và thao tác lưu thất bại. | Hệ thống báo lỗi lưu. | Không hiện “Đã lưu”; nêu hồ sơ chưa được lưu, giữ nội dung đang sửa và đưa cách thử lưu lại phù hợp. |
| AC5 | Nhân viên đã chọn gửi nhưng chưa xác nhận được kết quả từ hệ thống. | Phản hồi bị gián đoạn, chưa biết hồ sơ đã được nhận hay chưa. | Hiển thị “Chưa xác nhận được kết quả gửi”; không khẳng định nháp hoặc đã gửi, không hướng dẫn gửi lại mù quáng. Kỹ sư phải xác định cách đối chiếu trạng thái trước khi cho phép thử lại. |
| AC6 | Đang thử lại V1 hoặc chuẩn bị mở rộng. | Xuất hiện một lần gửi trái ý định, hoặc trạng thái hiển thị khác trạng thái hệ thống. | PM mở lại SD-010-D1, dừng quyết định mở rộng và cùng thiết kế, kỹ sư kiểm tra nguyên nhân trước khi đi tiếp. |

**Ba điểm phân tích thiết kế cần giữ khi bàn giao:**

1. **Sửa ở điểm lựa chọn:** hai nhãn hành động đầy đủ nhằm xử lý trực tiếp sự nhầm lẫn lưu/gửi được quan sát ở N1–N3; thêm xác nhận nhưng giữ nhãn mơ hồ chưa xử lý được cơ chế này.
2. **Tách ý định và kết quả:** lựa chọn gửi thể hiện ý định; trạng thái “đã gửi” chỉ xuất hiện khi có xác nhận phù hợp. Nhánh AC5 bảo vệ người dùng khỏi kết luận sai khi chưa biết kết quả.
3. **Giữ tốc độ nhưng không bỏ kiểm soát:** chưa thêm xác nhận đại trà để tránh thêm thao tác lặp lại cho người thành thạo; đổi lại phải thử cả hai nhóm, cả tác vụ lưu và gửi, đồng thời mở lại thiết kế nếu còn gửi nhầm.

Điểm cuối của kịch bản này là **một hướng thiết kế có điều kiện và bộ tiêu chí để thử tiếp**, không phải tuyên bố đã phát hành thành công. Phần 10 xác định phép thử V1 và cách dùng kết quả để ra quyết định kế tiếp.

## 10. Chuyển quyết định thành vòng kiểm chứng tiếp theo

### 10.1. Định nghĩa hành vi mong muốn

Đừng chỉ viết “người dùng hài lòng hơn”. Với V1, hành vi mong muốn cần cụ thể:

- Khi chỉ muốn chuẩn bị hồ sơ, người dùng tự lưu nháp và hiểu chưa gửi.
- Khi muốn gửi, người dùng nhận biết hành động nào gửi đến người duyệt.
- Sau thao tác, người dùng hiểu trạng thái thực tế, không chỉ thấy một thông báo chung chung.
- Khi thao tác thất bại, giao diện không làm họ tưởng đã lưu hoặc đã gửi thành công.

Kiểm chứng nguyên mẫu tập trung vào hiểu và chọn hành động. Kiểm chứng sản phẩm đã xây dựng còn phải xác nhận trạng thái giao diện khớp với dữ liệu hệ thống và các tình huống lỗi; không suy điều đó từ nguyên mẫu.

### 10.2. Ví dụ kế hoạch thử lại có giới hạn rõ

Đội dự kiến mời sáu người mới cho vòng thử V1: bốn người thuộc nhóm nhân viên mới và hai người đã có kinh nghiệm sử dụng sản phẩm. “Mới cho vòng thử” nghĩa là họ chưa tham gia vòng V0, tránh việc đã được học cách hoạt động từ lần trước.

Mỗi người thực hiện hai tác vụ trên các hồ sơ giả lập riêng:

1. Chuẩn bị hồ sơ để kiểm tra lại sau, không gửi.
2. Gửi một hồ sơ đã được họ kiểm tra xong cho người duyệt.

Ba người bắt đầu bằng tác vụ thứ nhất, ba người bắt đầu bằng tác vụ thứ hai; các hồ sơ và trạng thái được đặt lại giữa tác vụ. Cách sắp xếp này giảm một phần ảnh hưởng của thứ tự, nhưng không xóa hoàn toàn việc người tham gia học từ tác vụ trước. Kết quả phải giữ thông tin về thứ tự tác vụ.

Đội đặt điều kiện nội bộ trước khi thử:

- Không có lần gửi nào trái với ý định của người tham gia trong các tác vụ đã thử.
- Cả sáu người mô tả đúng hồ sơ hiện đang là nháp hay đã gửi.
- Ít nhất năm trong sáu người hoàn thành độc lập ở từng tác vụ.
- Ghi riêng mọi lần do dự, trợ giúp và lỗi của nguyên mẫu, không che chúng bằng số hoàn thành chung.

Đây là **ngưỡng sàng lọc cho vòng thử nhỏ**, không phải bằng chứng thống kê rằng thiết kế sẽ không bao giờ gây gửi nhầm. Nếu một lần gửi trái ý định xảy ra, đội phân tích và sửa trước khi quyết định mở rộng. Nếu đạt ngưỡng, đội có thêm cơ sở đi tiếp, đồng thời còn phải kiểm tra kỹ thuật và điều kiện vận hành phù hợp.

Hai người dùng thành thạo cũng chưa đủ để kết luận chắc chắn về năng suất của toàn bộ nhóm. Vòng này có thể giúp tìm trở ngại mới, không nên dùng để công bố mức tiết kiệm thời gian cho thị trường.

### 10.3. Theo dõi sau triển khai mà không tối ưu sai mục tiêu

Nếu tiến đến phát hành có giới hạn, xác định trước:

- Cách quan sát luồng lưu và gửi bằng dữ liệu cần thiết, không thu nội dung hồ sơ nếu không cần.
- Tín hiệu cảnh báo như báo cáo gửi nhầm hoặc người dùng không nhận ra hồ sơ chưa gửi.
- Cách thu phản hồi bổ sung và người chịu trách nhiệm xử lý.
- Điều kiện dừng mở rộng, quay lại thiết kế hoặc giảm rủi ro cho người dùng đang bị ảnh hưởng.

Số lần nhấn nút “Gửi duyệt” tăng không tự nó là thành công. Nó có thể phản ánh dùng nhiều hơn, nhưng cũng có thể là gửi ngoài ý định hoặc nhấn lại khi không thấy phản hồi. Muốn đánh giá kết quả cần đối chiếu sự kiện hệ thống, tác vụ và phản hồi thực tế.

Không thể suy chắc “gửi ngoài ý định” chỉ từ một sự kiện bấm nút. Cần định nghĩa tín hiệu quan sát được, nêu giới hạn của tín hiệu và dùng cách xác minh phù hợp. Mục tiêu là tăng khả năng kiểm soát của người dùng, không đơn thuần tăng chuyển đổi ở bất kỳ giá nào.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| “Ba người yêu cầu thì phải làm.” | Đồng nhất số đề xuất với nhu cầu đã xác nhận; đội có thể xây một giải pháp không xử lý đúng cơ chế gây lỗi. | Sai: chốt thêm pop-up vì ba người nhắc đến. Đúng: ghi nhóm, tác vụ và hành vi của từng người; xác minh nhu cầu trước khi so sánh pop-up với đổi nhãn hoặc tách hành động. |
| “Không ai phàn nàn tức là thiết kế tốt.” | Người tham gia có thể không nhận ra mình đã hiểu sai; chỉ nghe ý kiến cuối buổi sẽ bỏ sót gửi ngoài ý định. | Sai: đánh dấu đạt vì không có lời chê. Đúng: đối chiếu mục tiêu tác vụ với trạng thái hồ sơ và hỏi người tham gia mô tả kết quả họ tin đã xảy ra. |
| “Người dùng không đọc nên chỉ cần hướng dẫn họ.” | Đẩy trách nhiệm sang người dùng khiến nhãn mơ hồ, thứ bậc thông tin hoặc trạng thái sai vẫn tồn tại. | Sai: thêm đoạn hướng dẫn để giữ nguyên “Hoàn tất”. Đúng: kiểm tra nhãn, thứ bậc, trạng thái và quy trình; thử lại không trợ giúp trước khi quyết định hướng dẫn chỉ đóng vai trò hỗ trợ. |
| “Một người dùng lớn nói vậy nên cả sản phẩm phải đổi.” | Nhầm đánh đổi thương mại với kết luận nghiên cứu; giải pháp cho một khách hàng có thể làm tăng công sức của nhóm khác. | Sai: tuyên bố mọi người cần tính năng theo một khách hàng. Đúng: ghi rõ phân khúc, lợi ích thương mại, nhóm chịu bất lợi và điều kiện xem xét lại; không trình bày đó là bằng chứng cho toàn thị trường. |
| “Chọn phương án đẹp nhất rồi tìm trích dẫn ủng hộ.” | Chọn lọc bằng chứng theo sở thích sẵn có làm biến mất phản ví dụ và che đánh đổi. | Sai: chỉ trích lời thích phương án B. Đúng: đặt tiêu chí trước, ghi bằng chứng trái chiều và so sánh từng phương án theo cơ chế xử lý vấn đề. |
| “Đã thử lại tốt thì đóng mọi câu hỏi.” | Khái quát quá phạm vi nguyên mẫu, bỏ rủi ro kỹ thuật, vận hành và kinh doanh; trạng thái có thể đúng trong mô phỏng nhưng sai khi mạng lỗi. | Sai: duyệt phát hành chỉ vì đạt tác vụ mẫu. Đúng: ghi riêng câu hỏi phép thử chưa trả lời, kiểm tra các nhánh lưu/gửi thất bại và giữ điều kiện dừng mở rộng. |
| “Mỗi phản hồi là một ticket.” | Không gom theo trở ngại nên nhiều người sửa rời rạc cùng một vấn đề, dễ tạo hành vi mâu thuẫn. | Sai: mở riêng ticket pop-up, đổi nút và thêm hướng dẫn mà không có quyết định chung. Đúng: nhóm bằng chứng vào vấn đề lưu/gửi, chốt phương án có phạm vi rồi mới tách việc với tiêu chí nghiệm thu thống nhất. |

## Bài thực hành

Các bài dưới đây dùng dữ liệu giả định để luyện lập luận; mỗi bài có đầu vào riêng và có thể giải độc lập. Không tự bổ sung số liệu vận hành hoặc người tham gia.

### Bài 1. Tách dữ liệu và đặt tên vấn đề

**Đầu vào:** Trong nguyên mẫu V0, nút “Hoàn tất” gửi hồ sơ, biểu tượng lưu tạo nháp. Tác vụ của ba nhân viên mới N1–N3 là chuẩn bị hồ sơ để kiểm tra lại sau, chưa gửi. Cả ba bấm “Hoàn tất”. N1 nói: “Tôi tưởng nút này chỉ lưu lại.” N3 đề nghị thêm pop-up xác nhận. Một đồng đội kết luận: “Ba người dùng bấm ‘Hoàn tất’, vậy họ cần một pop-up xác nhận.”

**Yêu cầu đầu ra:** Lập bảng phân biệt quan sát, lời nói, diễn giải và đề xuất trong dữ liệu trên. Tách hai vế kết luận của đồng đội, chỉ ra bước nhảy chưa được chứng minh; viết một phát biểu vấn đề có đối tượng, bối cảnh, hành vi, hệ quả và một điều chưa biết, không cài giải pháp vào đó.

### Bài 2. Tính kết quả mà không suy rộng sai

**Đầu vào:** Tám người đều đến điểm lựa chọn lưu/gửi, không có trợ giúp. N1–N3 thuộc nhóm mới và gửi nhầm; N4–N5 thuộc nhóm mới và tự lưu đúng; E1–E3 thuộc nhóm đã quen và tự lưu đúng. Tác vụ chỉ đạt khi lưu nháp, chưa gửi và nhận biết được trạng thái. Nhóm được tuyển có chủ đích cho thử nghiệm định tính trên nguyên mẫu.

**Yêu cầu đầu ra:** Tính số người hoàn thành trên toàn mẫu và từng nhóm; ghi rõ tử số, mẫu số và đơn vị đếm. Viết hai kết luận có thể rút ra cùng hai kết luận không được rút ra, trong đó giải thích vì sao không thể xem kết quả là tỷ lệ thị trường.

### Bài 3. Chọn hướng giữa các phản hồi mâu thuẫn

**Đầu vào:** Ở V0, ba trong năm người mới gửi ngoài ý định khi chỉ muốn lưu; ba người đã quen đều lưu đúng. Một người mới đề nghị xác nhận, một người đã quen muốn giữ thao tác gửi ngắn gọn. Hồ sơ đã gửi chưa có thao tác thu hồi trong phạm vi đang thử. Có ba phương án: A chỉ đổi “Hoàn tất” thành “Gửi duyệt”; B hiện cả “Lưu bản nháp”, “Gửi duyệt” và trạng thái; C giữ nguyên V0 nhưng thêm xác nhận trước gửi.

**Yêu cầu đầu ra:** Lập bảng so sánh ít nhất hai phương án theo làm rõ ý định, tìm thấy lưu và công sức thao tác. Chọn một hướng để thử lại, nêu điều không làm, một đánh đổi và câu hỏi còn mở. Phân biệt chọn hướng với phê duyệt phát hành; không chấm theo việc có chọn giống ví dụ hay không.

### Bài 4. Hồ sơ quyết định và ngưỡng xem xét lại

**Đầu vào:** V0 có biểu tượng lưu nháp và nút “Hoàn tất” để gửi. Đội đã chọn B, hiện hai hành động “Lưu bản nháp”, “Gửi duyệt” kèm trạng thái, để thử V1 vì ba người mới gửi nhầm ở V0; chưa có dữ liệu sử dụng thật. Hai hướng còn lại là A chỉ đổi nhãn gửi và C giữ V0 rồi thêm xác nhận trước gửi. Kế hoạch V1 gồm sáu người chưa tham gia V0: bốn người thuộc nhóm mới và hai người đã quen. Mỗi người làm hai tác vụ trên hồ sơ riêng: lưu để xem lại, rồi gửi một hồ sơ đã kiểm tra; đội có thể đổi thứ tự tác vụ. Ngưỡng nội bộ: không gửi trái ý định; cả sáu nhận biết đúng trạng thái; ít nhất năm trong sáu hoàn thành độc lập ở từng tác vụ. Trong buổi diễn tập, lưu thành công nhưng yêu cầu gửi của một hồ sơ bị gián đoạn phản hồi, chưa xác định được trạng thái hệ thống.

**Yêu cầu đầu ra:** Viết hồ sơ quyết định tối đa một trang gồm bằng chứng, điểm chưa chắc, phương án, lý do chọn B, phạm vi không làm, đánh đổi, chủ trì, câu hỏi thử tiếp và điều kiện mở lại quyết định. Nêu cách phân thứ tự, ghi trợ giúp; mô tả xử lý nhánh chưa biết kết quả gửi. Không biến buổi diễn tập thành số liệu kết quả của sáu người và không khẳng định nguyên mẫu đã an toàn để phát hành.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

1. **Bài 1:** Quan sát là N1–N3 bấm “Hoàn tất” trong tác vụ chỉ lưu; lời nói là câu của N1; “người mới có thể hiểu hoàn tất biểu mẫu là lưu” là diễn giải; pop-up là đề xuất của N3. Vế đầu của đồng đội mô tả dữ liệu, vế “họ cần pop-up” nhảy sang giải pháp chưa được chứng minh. Phát biểu phù hợp: “Khi chuẩn bị hồ sơ để xem lại, một số nhân viên mới hiểu nhầm hành động gửi thành lưu, dẫn đến gửi sớm hơn ý định; đã quan sát ở N1–N3 trên V0, chưa rõ đổi nhãn và làm rõ trạng thái có đủ khắc phục không.” Cách viết giữ được cơ chế cần kiểm tra mà không khóa thiết kế vào xác nhận.
2. **Bài 2:** Toàn mẫu đạt **5/8 người**; nhóm mới đạt **2/5 người**; nhóm đã quen đạt **3/3 người**. Đơn vị là người hoàn thành độc lập một tác vụ, không phải số lần nhấn nút. Có thể nói V0 đã có ba lần gửi trái ý định trong mẫu và hiện tượng quan sát nằm ở nhóm mới. Không thể nói 60% người mới trên thị trường sẽ gửi nhầm, cũng không thể nói nhóm đã quen ngoài thị trường không bao giờ gặp lỗi. Mẫu nhỏ, tuyển có chủ đích và ngữ cảnh nguyên mẫu không đại diện mặc nhiên cho quần thể; đi đến màn hình kết thúc không đồng nghĩa hoàn thành đúng tác vụ.
3. **Bài 3:** A làm rõ gửi với ít thay đổi nhưng chỗ lưu vẫn khó tìm; B làm rõ cả hai ý định và trạng thái nhưng tăng thông tin phải phân biệt; C thêm cơ hội dừng nhưng giữ nhãn mơ hồ và tăng thao tác gửi. Có thể chọn B để thử lại vì xử lý trực tiếp hai cơ chế đang nghi ngờ. Không làm phím tắt hoặc tự gửi trong vòng này; chấp nhận vùng hành động nhiều thông tin hơn. Câu hỏi mở là người chưa biết V0 có chọn đúng hành động và nhận biết trạng thái trên B không. Chọn A hoặc C vẫn hợp lý nếu ghi hạn chế tương ứng và phép thử phân biệt được chúng. Đây là hướng thiết kế có điều kiện, chưa phải quyết định triển khai hay phát hành toàn bộ.
4. **Bài 4:** Hồ sơ có thể ghi SD-010-D1, PM chủ trì cùng thiết kế và kỹ sư; bằng chứng V0 là ba người mới gửi ngoài ý định, chưa biết mức phổ biến thật hoặc đóng góp riêng của từng thành phần B. Chọn B để tách hai ý định và làm rõ kết quả; không thêm xác nhận đại trà, phím tắt hoặc tự gửi; đánh đổi là phải phân biệt thêm thông tin. Câu hỏi tiếp: “Người chưa biết V0 có tự lưu mà không gửi và giải thích đúng trạng thái sau thao tác không?” Phân ba người bắt đầu bằng lưu và ba người bắt đầu bằng gửi, đặt lại hồ sơ giữa các tác vụ, ghi thứ tự, trợ giúp và do dự riêng. Mở lại khi có bất kỳ lần gửi trái ý định hoặc không đạt một trong các ngưỡng đã đặt; không bù lỗi nghiêm trọng bằng tổng số hoàn thành cao. Nhánh gián đoạn phải giữ trạng thái chưa xác nhận, đối chiếu kết quả hệ thống trước khi cho gửi lại; không hiện “đã gửi” hoặc “chưa gửi” khi chưa biết. Kỹ sư xác minh nhánh này, thiết kế hoàn thiện nguyên mẫu, PM rà soát sau vòng V1; đạt ngưỡng nhỏ chỉ cho cơ sở xem xét bước tiếp, không đóng rủi ro vận hành.

</details>

## Câu hỏi tự kiểm tra

1. Mức nghiêm trọng, độ tin cậy và ưu tiên khác nhau ở điểm nào? Vì sao một lỗi mới thấy một lần vẫn có thể cần xử lý sớm?
2. Người tham gia nói muốn xác nhận nhưng vẫn bỏ qua xác nhận khi thử: nên ưu tiên loại dữ liệu nào và tìm hiểu thêm điều gì?
3. Khi nào “giữ nguyên” và “tạm hoãn” là hai quyết định khác nhau, dù cả hai chưa tạo thay đổi giao diện?
4. Vì sao tỷ lệ nhấn “Gửi duyệt” tăng sau phát hành chưa đủ chứng minh thiết kế tốt hơn?
5. Nếu V1 đổi nhãn, vị trí và trạng thái cùng lúc rồi cho tín hiệu tốt hơn, có thể kết luận chỉ đổi nhãn đã giải quyết vấn đề không?
6. Để người không dự nghiên cứu truy được lý do quyết định, hồ sơ cần giữ những gì mà bản vẽ cuối cùng không thể hiện?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. **Câu 1:** Nghiêm trọng nói về hậu quả và khả năng phục hồi; tin cậy nói về sức chắc chắn của hiện tượng, cơ chế và phạm vi; ưu tiên còn xét mục tiêu, chi phí, phụ thuộc và rủi ro chờ. Một lỗi ít thấy nhưng gây hành động trái ý định khó thu hồi có thể cần chặn sớm, không cần đợi nhiều người gặp mới đánh giá hậu quả.
2. **Câu 2:** Giữ cả lời nói lẫn hành vi, nhưng đánh giá việc kiểm soát có hoạt động bằng kết quả quan sát được. Hỏi và kiểm tra người đó nhận biết gì, thông tin xác nhận có rõ không, có bị quen tay bỏ qua không; không suy ngay rằng họ “không cần an toàn” hoặc chỉ cần thêm nhiều xác nhận hơn.
3. **Câu 3:** Giữ nguyên là chủ động đánh giá thiết kế hoặc đề xuất hiện tại chưa cần đổi; tạm hoãn thừa nhận vấn đề có thật nhưng chưa làm vì mục tiêu, nguồn lực hay phụ thuộc. Tạm hoãn phải có hệ quả chấp nhận và mốc hoặc điều kiện quay lại để không biến thành bỏ quên.
4. **Câu 4:** Nhấn nhiều có thể do nhu cầu tăng, gửi nhầm hoặc nhấn lại vì thiếu phản hồi. Phải đối chiếu kết quả hệ thống, hiểu biết của người dùng và phản hồi về gửi ngoài ý định; sự kiện bấm đơn lẻ không cho biết chắc ý định.
5. **Câu 5:** Không. Dữ liệu chỉ ủng hộ gói thay đổi trong điều kiện đã thử, chưa tách tác dụng của từng thành phần. Chỉ khi cần quyết định riêng về nhãn mới thiết kế phép thử phù hợp để phân biệt đóng góp, thay vì gán nguyên nhân theo sở thích.
6. **Câu 6:** Giữ mục tiêu, bằng chứng có mã truy ngược và bối cảnh, điểm chưa chắc, phản ví dụ, các phương án, tiêu chí chọn, lý do và đánh đổi, phạm vi không làm, chủ trì cùng điều kiện thử lại. Những phần này giúp người đến sau mở lại quyết định đúng lúc thay vì tưởng bản vẽ là kết luận không thể thay đổi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phát hiện có mã phiên, nhóm, tác vụ, phiên bản và thông tin trợ giúp nếu có.
- [ ] Quan sát và lời nói được tách khỏi diễn giải và đề xuất giải pháp.
- [ ] Phát biểu vấn đề nêu đối tượng, bối cảnh, hành vi và hệ quả, chưa khóa vào một phương án.
- [ ] Tần suất ghi rõ đơn vị đếm, mẫu số đã có cơ hội quan sát và phân nhóm; không suy thẳng thành tỷ lệ thị trường.
- [ ] Đã ghi bằng chứng trái chiều, nguyên nhân thay thế và điều còn chưa chắc.
- [ ] Đã phân biệt hậu quả nghiêm trọng, độ tin cậy bằng chứng và lý do ưu tiên thực hiện.
- [ ] Có so sánh ít nhất hai phương án bằng tiêu chí liên quan trực tiếp đến vấn đề.
- [ ] Quyết định ghi phạm vi không làm, đánh đổi, người chủ trì và điều kiện xem xét lại.
- [ ] Tiêu chí nghiệm thu bao phủ lưu, gửi, lưu thất bại và chưa xác nhận được kết quả gửi; không hiện thành công giả.
- [ ] Kế hoạch thử lại nêu nhóm, tác vụ, thứ tự, trợ giúp và ngưỡng đạt trước khi xem kết quả.
- [ ] Đã tách chọn hướng thiết kế, cho triển khai và cho mở rộng; có tín hiệu dừng nếu xuất hiện gửi trái ý định.
- [ ] Tài liệu chia sẻ chỉ chứa dữ liệu người tham gia cần thiết, phù hợp phạm vi đồng ý và người được xem.

## Kết luận

Chuyển phản hồi thành quyết định thiết kế là một công việc lập luận có trách nhiệm. Đội không cần thực hiện mọi đề xuất, cũng không nên bỏ qua phản hồi vì nó trái với ý tưởng ban đầu.

Quyết định tốt giữ được bốn điều: **bằng chứng gốc, phạm vi kết luận, đánh đổi đã chọn và cách kiểm chứng tiếp theo**. Khi bốn điều này rõ, bản thiết kế không chỉ “đã sửa theo feedback”; nó trở thành một giả thuyết giải pháp có căn cứ, có người chịu trách nhiệm và có thể được điều chỉnh khi sản phẩm tạo ra bằng chứng mới.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — User research](https://www.gov.uk/service-manual/user-research)
   - Tra cứu hướng dẫn phân tích phiên nghiên cứu, hình thành phát hiện và chia sẻ bằng chứng để đội sản phẩm quyết định bước tiếp theo.
2. [ISO — ISO 9241-210, Human-centred design for interactive systems](https://www.iso.org/)
   - Tra cứu tiêu chuẩn ISO 9241-210 trong danh mục chính thức để đối chiếu nguyên tắc thiết kế lấy con người làm trung tâm và đánh giá lặp; liên kết dẫn trang gốc ISO, không thay thế toàn văn tiêu chuẩn.
3. [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
   - Tra cứu nhãn điều khiển, thông báo kết quả và xử lý lỗi biểu mẫu khi chuyển quyết định lưu/gửi thành thiết kế có thể kiểm chứng, gồm cả nhu cầu tiếp cận.
