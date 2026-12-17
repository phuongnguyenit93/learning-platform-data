# Lập kế hoạch nghiên cứu theo câu hỏi, quyết định và mức độ bất định

> **Trọng tâm bài học:** Lập một kế hoạch nối quyết định sản phẩm với bất định ưu tiên, câu hỏi nghiên cứu và bằng chứng cần thu thập. **Nguyên tắc cốt lõi:** Chọn phương pháp và người tham gia sau khi xác định điều có thể làm thay đổi quyết định; mức kết luận phải tương xứng với bằng chứng, không với số phiên đã hoàn thành.

## Mục tiêu học tập

- Viết phát biểu quyết định có người chịu trách nhiệm, lựa chọn còn mở, phạm vi và hạn dùng kết quả.
- Phân biệt quan sát, suy luận và giả thuyết để ưu tiên bất định có thể đổi quyết định.
- Chuyển bất định thành câu hỏi trung lập, loại bằng chứng cần có và cách sử dụng câu trả lời.
- Thiết kế phương pháp, cơ cấu tuyển, lịch phân tích và cách bảo vệ người tham gia phù hợp với câu hỏi.
- Xác lập điều kiện dừng, xử lý thiếu nhóm quan trọng và giới hạn kết luận trong bản bàn giao nghiên cứu.

## 1. Nghiên cứu phải phục vụ một quyết định sản phẩm

Trong quản lý sản phẩm, nghiên cứu người dùng không phải là hoạt động thu thập càng nhiều ý kiến càng tốt. Mục đích là giảm một phần bất định để đội ngũ có thể đưa ra quyết định phù hợp: giải quyết vấn đề nào, phục vụ nhóm người dùng nào, kiểm chứng giả thuyết gì, ưu tiên tính năng nào hoặc có nên tiếp tục đầu tư hay không.

Một kế hoạch tốt nối được chuỗi sau:

```mermaid
flowchart TD
    A["Quyết định, người chốt và thời hạn"] --> B["Ưu tiên bất định có thể đổi lựa chọn"]
    B --> C["Câu hỏi nghiên cứu và bằng chứng cần có"]
    C --> D["Chọn phương pháp và cơ cấu người tham gia"]
    D --> E["Thử hướng dẫn, xin đồng thuận và thu thập"]
    E --> F["Phân tích theo câu hỏi và tìm phản chứng"]
    F --> G{"Đủ bằng chứng cho mức cam kết dự kiến?"}
    G -->|Có| H["Bàn giao khuyến nghị, giới hạn và bước tiếp theo"]
    G -->|Chưa| I["Bổ sung có mục tiêu hoặc thu hẹp phạm vi"]
    I --> C
```

Chuỗi này giúp nghiên cứu gắn với việc xác định vấn đề người dùng, kiểm chứng giả thuyết, định vị sản phẩm, ưu tiên tính năng và điều chỉnh lộ trình. Nghiên cứu không tự thay thế quyết định kinh doanh: một nhu cầu có thật vẫn cần được cân nhắc với chiến lược, chi phí, khả năng triển khai và tác động dự kiến.

Ví dụ, yêu cầu “phỏng vấn người dùng về onboarding” chưa đủ để lập kế hoạch. Cần làm rõ đội ngũ sẽ quyết định điều gì sau các cuộc phỏng vấn. Nếu quyết định là chọn giữa cải thiện bước mời đồng đội và xây bộ dự án mẫu, nghiên cứu cần tìm hiểu những trở ngại liên quan đến hai lựa chọn đó, đồng thời để ngỏ khả năng cả hai đều chưa đúng vấn đề.

## 2. Bắt đầu bằng quyết định, không bắt đầu bằng phương pháp

### 2.1. Viết một phát biểu quyết định cụ thể

Một phát biểu hữu ích có năm thành phần:

1. **Người chịu trách nhiệm:** ai chốt quyết định, ai đóng góp ý kiến?
2. **Các lựa chọn thực tế:** làm gì, chưa làm gì, hoặc thử điều gì trước?
3. **Phạm vi:** nhóm người dùng, hành trình và thị trường nào đang được xét?
4. **Thời điểm:** khi nào cần có bằng chứng để còn kịp sử dụng?
5. **Hệ quả:** nếu chọn sai, có thể mất gì và có dễ sửa không?

Mẫu phát biểu:

> Trước buổi lập kế hoạch quý tới, trưởng nhóm sản phẩm cần chọn một hướng thử nghiệm cho trải nghiệm bắt đầu của trưởng nhóm vận hành mới: dự án mẫu, luồng mời đồng đội đơn giản hơn, hoặc chưa xây thêm để tìm hiểu một trở ngại khác. Lựa chọn này quyết định hướng sử dụng một chu kỳ phát triển, chưa phải cam kết triển khai rộng.

Phương án “chưa làm” hoặc “thu hẹp thử nghiệm” cần được xem xét thật sự, không chỉ xuất hiện trên giấy. Nếu đội ngũ đã chốt tính năng và chỉ tìm ý kiến ủng hộ, hoạt động đó không còn kiểm chứng độc lập giả thuyết ban đầu.

### 2.2. Phân biệt mục tiêu kinh doanh và mục tiêu nghiên cứu

| Loại mục tiêu | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Kinh doanh | Giảm tỷ lệ nhóm mới ngừng sử dụng | Định hướng giá trị mà sản phẩm muốn tạo |
| Sản phẩm | Giúp nhóm mới hoàn thành công việc chung đầu tiên | Xác định thay đổi trong hành vi hoặc kết quả người dùng |
| Nghiên cứu | Hiểu vì sao trưởng nhóm trì hoãn mời đồng đội | Xác định điều cần học trong nghiên cứu này |
| Hoạt động | Thực hiện các phiên quan sát và phỏng vấn | Mô tả việc cần làm để có bằng chứng |

“Thực hiện tám cuộc phỏng vấn” là khối lượng công việc, không phải kết quả học tập. Một nghiên cứu hoàn thành đúng số phiên nhưng không trả lời được câu hỏi ra quyết định vẫn chưa đạt mục tiêu.

## 3. Lập bản đồ bất định và chọn điều cần học trước

### 3.1. Tách sự thật, suy luận và giả thuyết

Trước khi tuyển người, tập hợp bằng chứng hiện có từ các nguồn phù hợp như dữ liệu hành vi, phản hồi hỗ trợ, nghiên cứu trước và quan sát của đội ngũ. Với mỗi thông tin, ghi nguồn, thời điểm, phạm vi và giới hạn.

Phân biệt ba loại phát biểu:

- **Quan sát:** điều thực sự xuất hiện trong dữ liệu hoặc phiên nghiên cứu. Ví dụ: “Trong phiên này, người tham gia đóng hộp thoại mời đồng đội sau khi đọc yêu cầu quyền truy cập”.
- **Suy luận:** cách giải thích của người phân tích. Ví dụ: “Có thể người dùng chưa yên tâm về quyền truy cập”.
- **Giả thuyết:** phát biểu cần kiểm chứng thêm. Ví dụ: “Làm rõ quyền truy cập trước khi mời sẽ giúp trưởng nhóm tự tin bắt đầu cộng tác”.

Không biến câu nói từ đội bán hàng thành kết luận đại diện cho toàn bộ khách hàng. Cũng không coi sự vắng mặt của một sự kiện đo lường là bằng chứng chắc chắn rằng hành vi không xảy ra; cần kiểm tra cách ghi nhận và các đường đi khác.

### 3.2. Những loại bất định thường gặp

| Loại bất định | Câu hỏi điển hình | Bằng chứng có thể hữu ích |
|---|---|---|
| Vấn đề | Người dùng có gặp khó khăn này không, trong hoàn cảnh nào? | Các lần xảy ra gần đây, cách xử lý hiện tại, quan sát công việc |
| Giá trị | Khó khăn có đủ quan trọng để họ thay đổi cách làm không? | Hệ quả, ưu tiên cạnh tranh, công sức hoặc chi phí họ đang bỏ ra |
| Phân khúc và định vị | Nhóm nào có nhu cầu rõ hơn, họ đang so sánh sản phẩm với gì? | Khác biệt về công việc, bối cảnh, công cụ thay thế, cách diễn đạt giá trị |
| Khả năng sử dụng | Người dùng có hiểu và hoàn thành tác vụ không? | Quan sát thực hiện tác vụ với giao diện hoặc nguyên mẫu |
| Hành vi và quy mô | Hiện tượng xảy ra với ai, ở bước nào, thường xuyên đến đâu? | Dữ liệu sự kiện đã kiểm tra, khảo sát có thiết kế lấy mẫu phù hợp |
| Tác động của thay đổi | Can thiệp này có tạo ra kết quả tốt hơn không? | Thử nghiệm hoặc thiết kế đánh giá tác động thích hợp |
| Khả thi và vận hành | Đội ngũ có cung cấp được trải nghiệm đã hứa không? | Đánh giá kỹ thuật, vận hành, hỗ trợ và mô hình kinh doanh |

Nghiên cứu người dùng có thể làm rõ bối cảnh và yêu cầu của nhiều loại bất định, nhưng không thay thế mọi hình thức đánh giá. Phỏng vấn không chứng minh được hệ thống có chịu tải; kiểm thử khả dụng không tự chứng minh mức tăng doanh thu.

### 3.3. Ưu tiên theo tác động của việc biết sai

Với từng giả định, thảo luận:

- Nếu giả định sai, quyết định nào sẽ đổi?
- Mức thiệt hại nếu vẫn hành động dựa trên giả định đó là gì?
- Bằng chứng hiện tại đáng tin đến đâu và còn phù hợp không?
- Có thể học đủ để hành động trước hạn quyết định không?
- Có cách thử nhỏ, rẻ và dễ đảo ngược hơn việc nghiên cứu lớn không?

Có thể dùng mức thấp, vừa, cao để sắp xếp, nhưng không nên nhân các điểm chủ quan rồi coi kết quả là độ chính xác khoa học. Một giả định rất bất định nhưng không ảnh hưởng lựa chọn hiện tại thường chưa phải ưu tiên. Ngược lại, giả định có vẻ hiển nhiên nhưng nếu sai sẽ làm cả hướng sản phẩm mất giá trị cần được kiểm tra sớm.

Độ sâu nghiên cứu nên tương xứng với rủi ro. Một thay đổi nhãn có thể hoàn tác nhanh thường cần cách kiểm tra khác với quyết định định vị lại sản phẩm cho một nhóm khách hàng mới.

## 4. Chuyển bất định thành câu hỏi nghiên cứu

### 4.1. Câu hỏi nghiên cứu không phải câu hỏi hỏi trực tiếp người dùng

**Câu hỏi nghiên cứu** là điều đội ngũ cần trả lời bằng tổng hợp bằng chứng. **Câu hỏi phỏng vấn** hoặc **nhiệm vụ quan sát** là công cụ thu thập bằng chứng đó.

| Tầng | Ví dụ |
|---|---|
| Quyết định | Có ưu tiên cải thiện bước mời đồng đội trong chu kỳ tới không? |
| Câu hỏi nghiên cứu | Điều kiện nào khiến trưởng nhóm sẵn sàng đưa đồng đội vào một công cụ mới? |
| Câu hỏi phỏng vấn | Lần gần nhất anh/chị đưa nhóm vào một công cụ mới diễn ra như thế nào? |
| Câu hỏi đào sâu | Ai cần đồng ý? Anh/chị đã chuẩn bị gì trước khi mời? Có bước nào bị hoãn? |
| Bằng chứng quan sát | Các tài liệu đã chuẩn bị, đường đi thực tế và những thời điểm người dùng dừng lại |

Không hỏi “Anh/chị có muốn tính năng mời dễ hơn không?” rồi dùng câu trả lời “có” để chứng minh ưu tiên. Câu hỏi đó vừa gợi ý giải pháp, vừa không cho biết nhu cầu mạnh đến đâu so với các vấn đề khác.

### 4.2. Đặc điểm của câu hỏi tốt

Câu hỏi tốt có phạm vi rõ, trung lập, có khả năng được trả lời bằng phương pháp dự kiến và có liên hệ với quyết định.

- Quá rộng: “Người dùng nghĩ gì về sản phẩm?”
- Dẫn dắt: “Vì sao luồng mời hiện tại gây khó chịu?”
- Khó kiểm chứng bằng phỏng vấn: “Tính năng này sẽ tăng giữ chân bao nhiêu phần trăm?”
- Có thể hành động: “Trong quá trình thiết lập lần đầu, trưởng nhóm cần chuẩn bị gì trước khi mời đồng đội, và trở ngại nào khiến họ tạm dừng?”

Với một đợt nghiên cứu ngắn, chọn một số ít câu hỏi chính. Tách câu hỏi phụ và câu hỏi ngoài phạm vi. Không đưa mọi điều đội ngũ tò mò vào cùng một hướng dẫn phỏng vấn.

### 4.3. Gắn từng câu hỏi với cách dùng kết quả

Trước khi thực hiện, lập bảng liên kết:

| Câu hỏi | Bằng chứng cần tìm | Kết quả có thể làm thay đổi điều gì? |
|---|---|---|
| Trưởng nhóm cần chuẩn bị gì trước khi mời? | Ví dụ gần đây, trình tự công việc, tài liệu liên quan | Quyết định hỗ trợ chuẩn bị hay chỉ rút ngắn thao tác |
| Người dùng hiểu quyền truy cập ra sao? | Cách họ giải thích quyền, hành động khi gặp tình huống cụ thể | Quyết định sửa cách diễn đạt, thiết lập mặc định hoặc mô hình quyền |
| Trở ngại tập trung ở nhóm nào? | Đối chiếu bối cảnh, vai trò, quy mô nhóm và dữ liệu hành vi | Chọn phạm vi thử nghiệm thay vì triển khai cho mọi người |

Nếu một câu hỏi không có cách sử dụng kết quả, hãy xem xét bỏ khỏi nghiên cứu hiện tại.

## 5. Chọn phương pháp theo loại bằng chứng

Không có một phương pháp tốt nhất cho mọi mục tiêu. Chọn phương pháp bằng cách hỏi: “Cần quan sát điều gì để phân biệt các cách giải thích đang cạnh tranh?”

| Phương pháp | Thích hợp khi cần | Không nên dùng để kết luận riêng lẻ |
|---|---|---|
| Phỏng vấn về trải nghiệm gần đây | Hiểu bối cảnh, động cơ, ràng buộc và cách xử lý hiện tại | Tần suất chính xác trong toàn bộ thị trường hoặc hành vi tương lai chắc chắn |
| Quan sát theo bối cảnh | Hiểu quy trình thực tế, cách phối hợp và thao tác ngầm | Mức phổ biến của hiện tượng chỉ từ vài người quan sát được |
| Kiểm thử khả dụng có điều phối | Xem người dùng hiểu và hoàn thành tác vụ với thiết kế như thế nào | Giá trị thị trường hoặc tác động giữ chân dài hạn |
| Nhật ký theo thời gian | Hiểu trải nghiệm lặp lại, không thường xuyên hoặc trải rộng nhiều ngày | Toàn bộ hành vi không được ghi lại; nhật ký vẫn có thể thiếu và chịu ảnh hưởng tự báo cáo |
| Phân tích hành vi | Xác định bước rơi rụng, phân nhóm, mô hình sử dụng | Nguyên nhân tâm lý hoặc quan hệ nhân quả chỉ từ tương quan |
| Khảo sát | Đo phân bố các câu trả lời đã được định nghĩa rõ trong tập người được tiếp cận | Khám phá sâu một vấn đề chưa hiểu hoặc đại diện thị trường khi mẫu bị lệch |
| Thử nghiệm đối chứng | Ước lượng tác động của một thay đổi khi thiết kế và điều kiện đo lường phù hợp | Giải thích đầy đủ lý do người dùng hành động hoặc đánh giá mọi rủi ro dài hạn |

### Kết hợp phương pháp có chủ đích

Một chuỗi hợp lý có thể là:

1. Kiểm tra dữ liệu hành vi để xác định điểm cần tìm hiểu.
2. Phỏng vấn và quan sát để xây dựng hoặc bác bỏ các cách giải thích.
3. Kiểm thử nguyên mẫu để xem giải pháp có được hiểu và sử dụng không.
4. Thử nghiệm trên sản phẩm khi cần đo tác động thực tế.

Không bắt buộc nghiên cứu nào cũng đi qua đủ bốn bước. Nếu chỉ cần hiểu một lỗi diễn đạt trước khi phát hành nhỏ, một vòng kiểm thử tập trung có thể đủ. Nếu chưa xác nhận vấn đề có quan trọng hay không, dành toàn bộ thời gian kiểm thử hai giao diện đẹp sẽ giải quyết sai tầng bất định.

## 6. Xác định người tham gia và chiến lược tuyển chọn

### 6.1. Tuyển theo trải nghiệm liên quan

Chân dung người tham gia cần dựa trên công việc và bối cảnh ảnh hưởng đến quyết định, không chỉ tuổi hoặc chức danh chung chung.

Với bài toán bắt đầu sử dụng công cụ cộng tác, các tiêu chí liên quan có thể gồm:

- Vai trò thực tế trong việc chọn, thiết lập và giới thiệu công cụ cho nhóm.
- Thời gian từ lần thiết lập gần nhất, đủ gần để có thể kể lại chi tiết.
- Quy mô nhóm và yêu cầu phối hợp công việc.
- Đã hoàn thành, đang mắc kẹt hay đã bỏ dở quá trình bắt đầu.
- Có hay không có dữ liệu từ công cụ cũ cần chuyển sang.

Người mua, người quản trị và người sử dụng hằng ngày có thể là ba người khác nhau. Kế hoạch cần nói rõ vai trò nào thuộc phạm vi, vì sao, và chưa nghe được tiếng nói của ai.

### 6.2. Tránh chỉ tuyển những người dễ tiếp cận

Chỉ phỏng vấn khách hàng tích cực nhất có thể làm mất dấu nguyên nhân bỏ cuộc. Chỉ tuyển người phản ánh lỗi có thể làm vấn đề trông phổ biến hơn thực tế. Đồng nghiệp nội bộ có hiểu biết và động cơ khác người dùng mục tiêu.

Trong kế hoạch, ghi:

- Các nhóm cần có để so sánh.
- Kênh tuyển và nhóm nào kênh đó dễ bỏ sót.
- Tiêu chí tham gia và tiêu chí loại trừ.
- Cách sàng lọc không tiết lộ câu trả lời mà đội ngũ mong muốn.
- Phương án dự phòng khi khó tiếp cận một nhóm quan trọng.

Một câu sàng lọc trung lập là “Trong tháng vừa qua, anh/chị đã tham gia bước nào khi nhóm bắt đầu dùng công cụ quản lý công việc?”. Tránh câu “Anh/chị có bực mình với việc mời đồng đội không?” vì nó chọn sẵn người có một thái độ cụ thể.

### 6.3. Chọn số người theo mục tiêu, không theo một con số thần kỳ

Với nghiên cứu định tính, quy mô ban đầu phụ thuộc độ hẹp của câu hỏi, mức khác biệt giữa các nhóm, độ phức tạp của trải nghiệm và chất lượng bằng chứng có thể thu được. Có thể tuyển theo từng đợt nhỏ, phân tích xen kẽ và điều chỉnh khi xuất hiện khoảng trống.

Không có quy tắc rằng một số lượng cố định luôn đủ cho mọi nghiên cứu. Nếu chưa tiếp cận được nhóm bỏ dở, việc nghe lặp lại từ nhóm thành công không có nghĩa đã hiểu đầy đủ bài toán. Việc không thấy vấn đề trong một mẫu nhỏ cũng không chứng minh vấn đề không tồn tại.

Với khảo sát hoặc thử nghiệm định lượng, cần thiết kế cỡ mẫu theo mục tiêu ước lượng hoặc so sánh, độ biến thiên, sai số chấp nhận được, mức tác động cần phát hiện và cách lấy mẫu. Một tỷ lệ đẹp trên mẫu thuận tiện không tự trở thành ước lượng đáng tin cho toàn bộ người dùng.

## 7. Viết kế hoạch có thể thực thi

Một kế hoạch gọn nhưng đủ dùng cần có các phần sau:

| Phần | Nội dung cần chốt |
|---|---|
| Bối cảnh | Tín hiệu nào dẫn đến nghiên cứu, nguồn và giới hạn của tín hiệu |
| Quyết định | Ai quyết định, lựa chọn nào đang mở, hạn sử dụng kết quả |
| Mục tiêu và phạm vi | Điều cần học, nhóm người dùng, hành trình, nội dung không nghiên cứu |
| Giả định | Điều đang tin, bằng chứng hiện có và mức bất định |
| Câu hỏi nghiên cứu | Câu hỏi chính, câu hỏi phụ và cách dùng câu trả lời |
| Phương pháp | Hoạt động nào tạo ra bằng chứng phù hợp, vì sao chọn |
| Người tham gia | Tiêu chí, các nhóm cần so sánh, cách tuyển và dự phòng |
| Vận hành | Người phụ trách, lịch, công cụ, ngân sách và phụ thuộc |
| Cách thu thập | Hướng dẫn phiên, nhiệm vụ, ghi chú, ghi âm nếu được đồng ý |
| Bảo vệ người tham gia | Thông tin đồng thuận, dữ liệu cần thu, quyền truy cập và thời gian giữ |
| Phân tích | Cách mã hóa, so sánh nhóm, kiểm tra bằng chứng trái chiều |
| Đầu ra và sử dụng | Bản tổng hợp, phiên ra quyết định, giới hạn và bước tiếp theo |
| Điều kiện điều chỉnh | Khi nào dừng, bổ sung mẫu, đổi phương pháp hoặc báo chưa đủ bằng chứng |

### 7.1. Phân vai và giữ chỗ cho phân tích

Ít nhất cần làm rõ ai điều phối, ai ghi chép, ai tuyển người, ai phân tích và ai ra quyết định. Một người có thể giữ nhiều vai, nhưng không nên vừa điều phối vừa phải ghi lại mọi chi tiết mà không có cách hỗ trợ phù hợp.

Lịch nghiên cứu phải dành thời gian cho tuyển chọn, phiên thử, xử lý dữ liệu, tổng hợp và trao đổi kết quả. “Phỏng vấn xong vào ngày cuối trước buổi chốt lộ trình” thường không còn đủ thời gian để chuyển dữ liệu thành khuyến nghị đáng tin.

### 7.2. Chuẩn bị phiên thử

Thử hướng dẫn nghiên cứu trước khi triển khai đầy đủ để kiểm tra:

- Câu hỏi có trung lập và dễ hiểu không?
- Người tham gia có kể được trải nghiệm cụ thể không?
- Các nhiệm vụ có vô tình chỉ đường đến đáp án không?
- Thời lượng có đủ cho câu hỏi chính không?
- Công cụ, môi trường và cách ghi chú có hoạt động không?

Nếu sửa đáng kể hướng dẫn sau phiên thử, cần ghi nhận phiên đó có được đưa vào cùng tập phân tích hay không và vì sao. Không ghép dữ liệu từ hai cách hỏi khác nhau như thể chúng hoàn toàn tương đương.

### 7.3. Bảo vệ người tham gia ngay từ kế hoạch

Giải thích mục đích, hoạt động, thời lượng, việc ghi âm hoặc ghi hình và cách sử dụng thông tin trước khi xin đồng thuận. Người tham gia cần có thể từ chối trả lời hoặc dừng phiên mà không bị gây áp lực.

Chỉ thu thập dữ liệu cần cho câu hỏi nghiên cứu. Khi quan sát công việc, ưu tiên dữ liệu mẫu hoặc nội dung đã che thông tin không cần thiết; tránh đưa thông tin của đồng nghiệp, khách hàng hoặc tài khoản thật vào bản ghi chỉ vì tiện thao tác. Tách thông tin liên hệ khỏi ghi chú phân tích, dùng mã người tham gia và giới hạn người truy cập dữ liệu gốc. Thống nhất cách lưu, thời hạn giữ và cách xóa với quy trình của tổ chức.

Đối với khoản hỗ trợ tham gia, mô tả minh bạch và không gắn việc nhận hỗ trợ với ý kiến tích cực về sản phẩm. Không hứa chắc sẽ xây tính năng chỉ vì người tham gia đã đề xuất.

## 8. Ví dụ hoàn chỉnh: chọn hướng cải thiện trải nghiệm bắt đầu

### 8.1. Bối cảnh giả lập

Các tên và số liệu dưới đây chỉ phục vụ học tập, không phải dữ liệu thị trường.

Sản phẩm **Nhịp** giúp nhóm vận hành nhỏ phối hợp công việc. Đội sản phẩm đang cân nhắc cải thiện trải nghiệm bắt đầu cho trưởng nhóm mới. Trong một tập 400 không gian làm việc mới đã đủ bảy ngày quan sát, dữ liệu hiện tại ghi nhận:

- 140 không gian có sự kiện tạo dự án, tương ứng 35% tập quan sát.
- 48 không gian có sự kiện hoàn thành mốc “ít nhất một công việc được giao cho thành viên khác”, tương ứng 12% tập quan sát.

Các tỷ lệ trên đều có mẫu số là 400. Chúng mô tả tập đang quan sát, chưa giải thích nguyên nhân và chưa phải tác động của một thay đổi. Trước khi dùng làm phễu, đội cần kiểm tra sự kiện, định danh không gian, quy tắc loại trùng, thời gian quan sát và việc mốc giao việc có bắt buộc đi qua sự kiện tạo dự án được ghi nhận hay không.

Đội có ba cách giải thích ban đầu:

1. Trưởng nhóm chưa biết nên tổ chức dự án đầu tiên ra sao.
2. Trưởng nhóm chưa muốn mời đồng đội khi chưa chuẩn bị xong dữ liệu hoặc chưa hiểu quyền truy cập.
3. Một phần nhóm mới chỉ đang xem thử, chưa có công việc chung cần đưa vào sản phẩm.

Không được bỏ cách giải thích thứ ba chỉ vì hai cách đầu dẫn đến tính năng dễ xây hơn.

### 8.2. Kế hoạch nghiên cứu rút gọn

**Quyết định:** sau hai tuần, chọn một hướng thử nghiệm trong chu kỳ phát triển tới: dự án mẫu, cải thiện bước mời, hoặc hoãn cả hai để xác định lại nhóm và thời điểm có nhu cầu. Trưởng nhóm sản phẩm chịu trách nhiệm chốt, có thiết kế và kỹ thuật tham gia đánh giá.

**Phạm vi:** trưởng nhóm vận hành mới bắt đầu dùng Nhịp trong khoảng ba tuần gần đây, thuộc nhóm từ 3 đến 20 người. Chưa nghiên cứu nhu cầu quản trị ở doanh nghiệp lớn hoặc lý do gia hạn hợp đồng.

**Câu hỏi chính:**

1. Công việc nào thúc đẩy trưởng nhóm tìm đến sản phẩm lúc này?
2. Họ cần hoàn thành những gì trước khi đưa đồng đội vào?
3. Khi tạo dự án và mời người khác, họ hiểu bước tiếp theo và phạm vi quyền như thế nào?
4. Điều gì khác nhau giữa nhóm bắt đầu thành công và nhóm dừng lại?

**Phương pháp:** kiểm tra dữ liệu hành vi hiện có, sau đó kết hợp phỏng vấn về lần thiết lập gần nhất với quan sát tác vụ phù hợp. Để người tham gia kể trải nghiệm trước khi cho xem bất kỳ phương án thiết kế nào. Chỉ dùng nguyên mẫu ở bước sau nếu cần kiểm tra một giả thuyết giải pháp đã rõ hơn.

**Tuyển chọn ban đầu:** dự kiến tám người, gồm bốn trưởng nhóm đã đạt mốc cộng tác và bốn người đã bắt đầu nhưng dừng trước mốc đó. Trong mỗi nhóm, tìm cả người có và không có công cụ cũ cần chuyển dữ liệu. Đây là cơ cấu khởi đầu cho ví dụ, không phải cỡ mẫu chuẩn hay mẫu đại diện. Nếu chỉ tuyển được người đang hoạt động tích cực, phải ghi nhận thiếu nhóm bỏ dở thay vì tự thay thế rồi giữ nguyên phạm vi kết luận.

**Lịch dự kiến:**

| Thời điểm | Hoạt động | Đầu ra |
|---|---|---|
| Đầu tuần 1 | Chốt quyết định, kiểm tra định nghĩa dữ liệu, chuẩn bị và thử hướng dẫn | Kế hoạch thống nhất, hướng dẫn đủ dùng |
| Tuần 1 | Tuyển chọn và thực hiện đợt phiên đầu | Ghi chú có nguồn, khoảng trống cần bổ sung |
| Đầu tuần 2 | Phân tích xen kẽ, thực hiện các phiên còn lại theo nhu cầu | Mẫu hình, ngoại lệ và so sánh nhóm |
| Cuối tuần 2 | Tổng hợp và họp ra quyết định | Hướng thử nghiệm, điều kiện đo lường, bất định còn lại |

**Nguồn lực:** một người điều phối, một người ghi chú theo lịch; thiết kế và kỹ thuật quan sát một số phiên. Dự trù chi phí hỗ trợ tham gia, tuyển chọn và thời gian xử lý dữ liệu; chưa giả định có sẵn người tham gia hoặc công cụ miễn phí.

**Đầu ra:** bảng bằng chứng theo bốn câu hỏi, sơ đồ trình tự thiết lập thực tế, các khác biệt giữa hai nhóm, khuyến nghị thử nghiệm và giới hạn. Không yêu cầu một danh sách dài tính năng chỉ vì đó là định dạng quen thuộc.

### 8.3. Thống nhất cách diễn giải trước khi có kết quả

| Nếu có bằng chứng rằng… | Hướng quyết định đáng cân nhắc | Chưa được kết luận |
|---|---|---|
| Người dùng có công việc thật nhưng không biết dựng cấu trúc ban đầu | Thử cách hỗ trợ tạo cấu trúc, có thể bằng dự án mẫu | Dự án mẫu chắc chắn tăng giữ chân |
| Người dùng đã chuẩn bị nội dung nhưng chưa hiểu quyền và hệ quả của lời mời | Thử cải thiện cách giải thích và kiểm soát trước khi mời | Chỉ giảm số bước là đủ |
| Người dùng dừng chủ yếu vì chưa có tình huống sử dụng phù hợp | Xem lại phân khúc, lời hứa và thời điểm giới thiệu giá trị | Không ai cần sản phẩm |
| Mỗi nhóm vướng một điều khác nhau và bằng chứng còn mỏng | Thu hẹp nhóm hoặc bổ sung kiểm tra có mục tiêu | Chọn phương án được nhiều người nội bộ thích nhất |

Đây là hướng diễn giải, không phải cơ chế tự động chấm phiếu. Khuyến nghị phải dựa trên độ trực tiếp của bằng chứng, sự nhất quán trong bối cảnh và hậu quả của việc chọn sai. Một lỗi nghiêm trọng quan sát được ở một người có thể đáng xử lý, nhưng chưa cho biết lỗi đó phổ biến bao nhiêu.

### 8.4. Vì sao thiết kế kế hoạch như vậy?

1. **Giữ ba cách giải thích cạnh tranh:** câu hỏi về công việc thật được hỏi trước khi giới thiệu giải pháp, để không biến thiếu nhu cầu thành lỗi giao diện. Nhánh chưa xây giúp nghiên cứu thực sự có thể đổi hướng đầu tư.
2. **So sánh nhóm theo hành vi và bối cảnh:** nhóm đạt mốc và nhóm dừng lại giúp tìm khác biệt; việc có công cụ cũ được ghi riêng để không trộn trở ngại chuyển dữ liệu với trở ngại mời. Tám người là cấu trúc tuyển ban đầu, không phải bằng chứng đại diện thị trường.
3. **Tách khám phá nguyên nhân khỏi đo tác động:** phỏng vấn và quan sát giúp xây giải thích, còn kiểm thử nguyên mẫu ở vòng sau đánh giá khả dụng. Kế hoạch chưa hứa tăng tỷ lệ 12% vì chưa có thiết kế đo tác động.
4. **Phân tích xen kẽ trước buổi chốt:** phát hiện thiếu nhóm hoặc câu hỏi dẫn dắt ngay trong tuần đầu còn cho phép điều chỉnh; chờ đến cuối mới tổng hợp có thể khiến kết quả không dùng được đúng hạn.

### 8.5. Sản phẩm đầu ra: bản ghi quyết định có thể bàn giao

Phần tiếp theo là **kết quả giả lập bổ sung cho ví dụ**, không phải nghiên cứu đã thực hiện. Giả sử đội hoàn thành tám phiên theo cơ cấu dự kiến, mã P01–P04 thuộc nhóm đã đạt mốc và P05–P08 thuộc nhóm dừng trước mốc. Các ghi chú minh họa dưới đây được nối về câu hỏi và hướng hành động, không dùng để tính tỷ lệ thị trường.

| Nguồn giả lập | Quan sát hoặc lời kể có bối cảnh | Suy luận cần giữ có điều kiện | Cách dùng trong quyết định |
|---|---|---|---|
| P01, P02, P03; nhóm đạt mốc | Trưởng nhóm đã dùng bảng tính chuẩn bị công việc trước khi thiết lập Nhịp; P03 muốn tránh mời khi nội dung còn trống | Chuẩn bị nội dung có thể là bước quan trọng ngoài sản phẩm | Không mặc định mọi trở ngại đều nằm trên màn hình tạo dự án |
| P05, P06; nhóm dừng | Trong tác vụ với dữ liệu mẫu, họ diễn giải sai ai nhìn thấy nội dung sau lời mời và dừng trước khi gửi | Quyền chưa rõ là một trở ngại đáng kiểm chứng đối với nhóm có việc chung | Ưu tiên kiểm tra cách giải thích quyền và bước xem lại lời mời |
| P07; nhóm dừng | Kể lại việc đăng ký để xem thử, chưa có công việc cần phối hợp | Chưa có tình huống dùng phù hợp khác với không hoàn thành được tác vụ | Không đưa trường hợp này vào bằng chứng rằng giao diện mời khó dùng |
| P04, P08 | Lời kể chưa đủ chi tiết để phân biệt thiếu cấu trúc dự án với ràng buộc nội bộ | Vẫn còn bất định về nhu cầu dự án mẫu | Không kết luận dự án mẫu không có giá trị chỉ từ vòng này |

**Bản ghi chốt cuối tuần 2:**

| Trường bàn giao | Nội dung đã điền cho tình huống giả lập |
|---|---|
| Người ra quyết định và mức cam kết | Trưởng nhóm sản phẩm, sau trao đổi với thiết kế và kỹ thuật; chỉ duyệt một vòng kiểm chứng giải pháp nhỏ |
| Lựa chọn | Kiểm thử nguyên mẫu giải thích quyền và xem lại lời mời với trưởng nhóm có công việc chung; chưa duyệt triển khai rộng, chưa xây bộ dự án mẫu |
| Căn cứ | P05–P06 có hành vi dừng gắn với diễn giải quyền; P07 cho thấy có nhánh chưa có nhu cầu, không thể xử lý chỉ bằng giảm số bước |
| Giới hạn và phản chứng | Mẫu tuyển có chủ đích, chỉ một số trường hợp có bằng chứng trực tiếp; P04 và P08 chưa phân biệt được nguyên nhân; chưa đo tác động lên cộng tác hoặc giữ chân |
| Bước tiếp theo và chủ sở hữu | Thiết kế chuẩn bị nguyên mẫu bằng dữ liệu mẫu; người phụ trách nghiên cứu lập tác vụ trung lập, tuyển người có việc chung và tổng hợp cách hiểu quyền trước buổi duyệt chu kỳ tới |
| Điều kiện xem lại | Nếu người tham gia vẫn không hiểu phạm vi chia sẻ, dừng đề xuất phát hành và xem lại mô hình quyền; nếu trở ngại chủ yếu là chuẩn bị công việc, mở lại câu hỏi về cấu trúc dự án |

Các quy tắc nghiệm thu dưới đây kiểm tra **chất lượng kế hoạch và bản bàn giao**, không phải ngưỡng chứng minh giải pháp có hiệu quả:

- **Given** nhóm dừng là đối tượng cần so sánh, **When** cuối tuần đầu chưa tuyển được nhóm đó, **Then** người phụ trách ghi khoảng trống, đổi kênh tuyển phù hợp hoặc thu hẹp kết luận; không thay bằng người dùng tích cực rồi giữ nguyên khuyến nghị triển khai rộng.
- **Given** người tham gia đồng ý phiên nhưng không đồng ý ghi âm, **When** bắt đầu thu thập, **Then** chỉ dùng ghi chú nếu họ đồng ý riêng với cách đó; nếu không có hình thức thu thập phù hợp, dừng phiên và ghi nhận dữ liệu thiếu.
- **Given** bản tổng hợp đề xuất kiểm thử lời mời, **When** trưởng nhóm sản phẩm duyệt bước tiếp theo, **Then** bản ghi phải chỉ rõ nguồn bằng chứng, phản chứng, phạm vi kiểm thử và điều chưa được kết luận; không mô tả 12% là kết quả của phương án chưa thử.

## 9. Lập kế hoạch phân tích và ra quyết định từ trước

### 9.1. Tổ chức bằng chứng theo câu hỏi

Sau mỗi phiên, tách ít nhất:

- Mã người tham gia và bối cảnh liên quan.
- Hành vi hoặc lời kể cụ thể, kèm nguồn để kiểm tra lại.
- Suy luận của người phân tích.
- Câu hỏi hoặc giả thuyết mà bằng chứng liên quan.
- Bằng chứng trái chiều và điều chưa thể giải thích.

Ví dụ một ghi chú có thể là: “P03 chuẩn bị toàn bộ dự án trong bảng tính trước khi mời nhóm; người này giải thích muốn tránh gửi thông báo khi nội dung còn trống”. Đây là bằng chứng về trường hợp P03. Suy luận “mọi trưởng nhóm đều cần nhập bảng tính” vượt quá dữ liệu đang có.

Khi tổng hợp, so sánh theo bối cảnh và vai trò, không chỉ đếm từ khóa. Hai người cùng nói “khó bắt đầu” có thể đang gặp hai vấn đề khác nhau: không biết tổ chức công việc và không được quyền đưa dữ liệu công ty vào công cụ mới.

### 9.2. Phân biệt tiêu chí chất lượng nghiên cứu và chỉ số sản phẩm

**Tiêu chí của nghiên cứu:** tiếp cận đúng các nhóm quan trọng, có bằng chứng đủ trực tiếp để phân biệt những cách giải thích chính, ghi rõ nguồn và giới hạn, hoàn thành trước thời điểm cần ra quyết định.

**Chỉ số để đánh giá thay đổi sản phẩm sau đó:** ví dụ tỷ lệ nhóm đủ điều kiện hoàn thành mốc cộng tác trong bảy ngày, thời gian đến công việc chung đầu tiên, hoặc các chỉ số bảo vệ như lời mời nhầm và yêu cầu hỗ trợ liên quan đến quyền.

Phỏng vấn xong không đồng nghĩa chỉ số sản phẩm đã tốt hơn. Nếu quyết định thử giải pháp, cần kế hoạch đo lường tiếp theo với định nghĩa chỉ số, tập quan sát và thời gian đánh giá rõ ràng.

### 9.3. Định nghĩa điều kiện dừng và điều chỉnh

Có thể kết thúc một đợt nghiên cứu khi các câu hỏi ưu tiên đã có bằng chứng đủ để hỗ trợ mức cam kết dự kiến, các nhóm quan trọng đã được xem xét và phần chưa biết còn lại không làm thay đổi lựa chọn trước mắt.

Cần điều chỉnh nếu:

- Tuyển nhầm vai trò hoặc thiếu nhóm có thể đảo ngược kết luận.
- Bằng chứng chỉ là nhận xét chung, chưa có trải nghiệm hoặc hành vi cụ thể.
- Các kết quả trái nhau vì đang trộn nhiều tình huống sử dụng.
- Dữ liệu hành vi không đáng tin để xác định nhóm tham gia.
- Xuất hiện rủi ro quan trọng ngoài khả năng đánh giá của thiết kế hiện tại.

Nếu hết thời gian nhưng bằng chứng chưa đủ, ghi rõ “chưa đủ bằng chứng để quyết định triển khai rộng”. Có thể đề xuất một thử nghiệm nhỏ, dễ đảo ngược hoặc bổ sung nghiên cứu tập trung. Không đổi “hết ngân sách” thành “đã hiểu đầy đủ”.

## 10. Mẫu khởi tạo kế hoạch nghiên cứu

```text
Tên nghiên cứu:
Người phụ trách / người ra quyết định:
Hạn cần có kết quả:

1. Quyết định cần hỗ trợ:
   - Các lựa chọn còn mở:
   - Hệ quả nếu chọn sai / khả năng đảo ngược:

2. Bằng chứng hiện có:
   - Nguồn, thời điểm, phạm vi:
   - Điều đã quan sát / suy luận / giả thuyết:

3. Bất định ưu tiên:
   - Điều chưa biết có thể thay đổi quyết định:

4. Câu hỏi nghiên cứu:
   - Câu hỏi chính:
   - Bằng chứng cần có:
   - Cách dùng kết quả:

5. Phạm vi và người tham gia:
   - Vai trò, trải nghiệm, tiêu chí chọn và loại trừ:
   - Nhóm cần so sánh, cách tuyển, khoảng trống có thể có:

6. Phương pháp và vận hành:
   - Vì sao phương pháp phù hợp:
   - Hướng dẫn phiên, phiên thử, lịch, người phụ trách, chi phí:
   - Đồng thuận, thu thập tối thiểu, lưu giữ và truy cập dữ liệu:

7. Phân tích và đầu ra:
   - Cách đối chiếu nguồn và tìm bằng chứng trái chiều:
   - Mức kết luận được phép và giới hạn:
   - Phiên ra quyết định và bước kiểm chứng tiếp theo:

8. Điều kiện dừng hoặc điều chỉnh:
   - Khi nào bằng chứng đủ cho mức cam kết hiện tại:
   - Khi nào phải bổ sung, thu hẹp hoặc báo chưa đủ:
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Bắt đầu bằng “làm khảo sát” | Chọn phương pháp trước loại bằng chứng nên dễ thu nhiều ý kiến mà không phân biệt được nguyên nhân | Sai: “khảo sát về onboarding” → Đúng: viết lựa chọn cần chốt, câu hỏi về trở ngại rồi mới chọn phỏng vấn, quan sát hay khảo sát |
| Tìm người ủng hộ một tính năng đã chọn | Chỉ thu bằng chứng xác nhận, loại bỏ khả năng chưa có nhu cầu | Ghi ít nhất một giải thích cạnh tranh và dấu hiệu bác bỏ; hỏi về công việc gần đây trước khi cho xem giải pháp |
| Hỏi người dùng chọn lộ trình thay đội sản phẩm | Người dùng không có toàn bộ ràng buộc và chiến lược; phiếu thích dễ biến thành cam kết sai | Thay “chọn tính năng nào?” bằng câu hỏi về khó khăn, hệ quả và cách xử lý thực tế; người chốt sản phẩm cân đối với chi phí và chiến lược |
| Coi ý định là hành vi | Lời hứa dùng trong phiên có thể khác hành động thật sau đó | Thay “anh/chị sẽ dùng chứ?” bằng kể lại lần gần nhất và quan sát tác vụ; muốn đo tác động phải có đánh giá tiếp theo |
| Coi số người nhắc đến là tỷ lệ thị trường | Mẫu định tính tuyển có chủ đích không bảo đảm suy rộng; đội có thể ưu tiên nhầm quy mô vấn đề | Báo số trường hợp trong đúng phạm vi phiên, kèm cách tuyển; nếu cần tỷ lệ thị trường, thiết kế lấy mẫu và phép đo phù hợp riêng |
| Chỉ nghe khách hàng dễ liên hệ | Bỏ sót người ngừng sử dụng nên thiếu nguyên nhân có thể đảo ngược quyết định | Lập cơ cấu nhóm thành công / dừng lại, theo dõi ô còn thiếu; chưa tuyển được thì thu hẹp kết luận, không thay nhóm âm thầm |
| Không dành thời gian tổng hợp | Chuyển thẳng từ câu nói gây ấn tượng sang ưu tiên; phản chứng không được so sánh | Đặt lịch tổng hợp sau từng đợt phiên và buổi chốt sau phân tích; mỗi khuyến nghị phải nối về ghi chú nguồn và giới hạn |
| Không xác định người dùng kết quả | Báo cáo được gửi nhưng không có người chịu trách nhiệm hành động | Điền người chốt, hạn dùng bằng chứng, các lựa chọn và đầu ra vào kế hoạch; chốt một bước kiểm chứng cùng chủ sở hữu trong buổi bàn giao |

## Bài thực hành

Tất cả dữ kiện trong bốn bài dưới đây là giả lập; các bài độc lập, không cộng gộp mẫu hoặc kết quả giữa các bài.

### Bài 1. Từ tín hiệu sang quyết định có phạm vi

**Đầu vào:** sản phẩm Báo Giá ghi nhận 18 trong 120 tài khoản mới đã gửi báo giá đầu tiên sau bảy ngày quan sát đầy đủ. Sự kiện đã được kiểm tra, nhưng chưa biết lý do các tài khoản khác dừng. Trưởng nhóm sản phẩm cần chọn sau năm ngày giữa thử mẫu báo giá, sửa cách nhập khách hàng hoặc chưa xây để xác định lại trở ngại. Một bên liên quan đề nghị “khảo sát cho đủ 50 người”.

**Đầu ra:** viết một phát biểu quyết định đủ năm thành phần ở mục 2.1; phân loại tín hiệu đã biết và hai giả thuyết chưa biết; chọn một bất định cần học trước và giải thích điều gì trong câu trả lời có thể đổi lựa chọn. Không suy tỷ lệ dừng thành nguyên nhân.

### Bài 2. Nối câu hỏi với phương pháp và giới hạn

**Đầu vào:** đội của sản phẩm Ca Làm có ba câu hỏi: (a) Vì sao quản lý hoãn công bố lịch? (b) Quản lý có nhận ra bước kiểm tra xung đột trên nguyên mẫu không? (c) Thay đổi đó có làm giảm số lịch bị sửa sau công bố không? Đội có thể tiếp cận quản lý vừa công bố lịch trong tuần trước, nguyên mẫu có dữ liệu mẫu và dữ liệu sự kiện hiện có; chưa triển khai biến thể sản phẩm.

**Đầu ra:** lập ba hàng, mỗi hàng có loại bất định, bằng chứng cần có, phương pháp phù hợp và một điều không thể kết luận. Với (a), viết thêm một câu hỏi phỏng vấn trung lập. Với (c), nêu bước chuẩn bị còn thiếu trước khi tuyên bố tác động, không tự đặt mức giảm.

### Bài 3. Xử lý thiếu nhóm và từ chối ghi âm

**Đầu vào:** nghiên cứu về thiết lập công cụ cộng tác cần so sánh ba người đã thành công và ba người dừng lại. Đến hết ngày thứ ba, đội chỉ tuyển được ba người thành công; lịch bàn giao còn hai ngày. Một người đồng ý tham gia nhưng từ chối ghi âm. Chưa có dữ liệu nào đủ xác định nguyên nhân nhóm dừng.

**Đầu ra:** viết một bản điều chỉnh gồm khoảng trống mẫu, phương án thu thập hợp lệ khi không ghi âm, một hành động tuyển bổ sung có mục tiêu, mốc kiểm tra lại và phạm vi khuyến nghị nếu vẫn không tuyển được nhóm dừng. Nêu một điều kiện phải dừng thu thập và một kết luận không được đưa ra. Không gửi lời mời thật trong bài tập.

### Bài 4. Thu hẹp một yêu cầu nghiên cứu mơ hồ

**Đầu vào:** Nhịp là công cụ cộng tác cho nhóm vận hành 3–20 người. Tập 400 không gian mới đã đủ bảy ngày quan sát có 140 không gian tạo dự án và 48 không gian đạt mốc giao ít nhất một công việc cho thành viên khác; chưa xác minh đầy đủ quan hệ giữa hai sự kiện để coi là phễu. Một bên liên quan đề nghị: “Hỏi người dùng xem thích dự án mẫu hay mời đồng đội nhanh hơn, rồi chọn tính năng được thích nhiều nhất”. Nhóm chỉ có hai tuần và chưa chắc tuyển được những người đã ngừng sử dụng. Bài này chưa có các kết quả giả lập ở mục 8.5.

**Đầu ra:** viết một kế hoạch ngắn đáp ứng sáu yêu cầu:

1. Viết lại quyết định cần đưa ra, bao gồm cả lựa chọn chưa xây.
2. Chọn hai bất định quan trọng nhất và giải thích vì sao chúng có thể đổi quyết định.
3. Viết ba câu hỏi nghiên cứu trung lập, mỗi câu gắn với một loại bằng chứng.
4. Chọn phương pháp và cơ cấu người tham gia ban đầu; nêu điều không thể kết luận từ mẫu đó.
5. Đề xuất cách xử lý nếu không tiếp cận được nhóm đã ngừng sử dụng.
6. Xác định đầu ra, người quyết định và một điều kiện phải báo chưa đủ bằng chứng.

Không tự thêm số liệu hiệu quả của hai tính năng. Dữ liệu hiện có chưa đo tác động của bất kỳ phương án nào.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- **Quyết định mẫu:** “Sau năm ngày, trưởng nhóm sản phẩm chọn thử mẫu báo giá, sửa nhập khách hàng hoặc chưa xây cho tài khoản mới trong hành trình gửi báo giá đầu tiên; chỉ cam kết vòng kiểm chứng nhỏ, tránh đầu tư chu kỳ phát triển vào sai trở ngại”. Câu này có người chốt, lựa chọn, phạm vi, hạn và hệ quả / khả năng đảo ngược.
- **Đã biết:** 18/120 = 15% tài khoản trong tập quan sát có sự kiện gửi báo giá. **Giả thuyết:** người dùng thiếu nội dung để bắt đầu; hoặc bị kẹt khi nhập thông tin khách hàng. Chưa được gọi hai giả thuyết là nguyên nhân đã xác nhận.
- **Bất định ưu tiên:** điều kiện nào khiến tài khoản chưa gửi được báo giá đầu tiên. Ví dụ, nếu trở ngại là chưa có khách hàng thật thì cả mẫu và giao diện nhập đều có thể chưa đúng; nếu có khách hàng nhưng mắc ở nhập dữ liệu, hướng sửa nhập đáng kiểm chứng trước. “Đủ 50 người” không tự bảo đảm trả lời được sự khác biệt đó.

### Bài 2

| Câu | Bất định và bằng chứng | Phương pháp | Giới hạn và bước tiếp theo |
|---|---|---|---|
| (a) | Bối cảnh / giá trị: lần hoãn gần nhất, người cần duyệt, tài liệu chuẩn bị | Phỏng vấn trải nghiệm gần đây, quan sát quy trình nếu được đồng ý | Không suy tần suất toàn thị trường. Câu trung lập: “Lần gần nhất anh/chị chuẩn bị công bố lịch diễn ra như thế nào, từ lúc bắt đầu đến lúc công bố hoặc tạm dừng?” |
| (b) | Khả dụng: quản lý có tìm, hiểu và dùng bước kiểm tra xung đột hay không | Kiểm thử tác vụ trên nguyên mẫu bằng dữ liệu mẫu, không chỉ sẵn vị trí nút | Việc hoàn thành tác vụ chưa chứng minh giảm lịch phải sửa ngoài thực tế |
| (c) | Tác động: số / tỷ lệ lịch bị sửa sau công bố theo cùng định nghĩa, thời gian và tập đủ điều kiện | Chuẩn bị thử nghiệm đối chứng hoặc thiết kế đánh giá tác động phù hợp khi biến thể đã triển khai được | Dữ liệu trước thay đổi không cho biết tác động của phương án chưa có. Trước thử cần định nghĩa “bị sửa”, phân biệt sửa vì nhu cầu thay đổi với lỗi, kiểm tra sự kiện, cách phân nhóm và cỡ mẫu / thời gian đánh giá |

Cách ghép này đúng vì mỗi câu cần loại bằng chứng khác nhau; không dùng một cuộc phỏng vấn để thay cả ba phép kiểm chứng.

### Bài 3

- Ghi rõ **đã có 3 người thành công, thiếu 3 người dừng**; đây là thiếu một bối cảnh quyết định, không chỉ thiếu số lượng. Không tuyển thêm người thành công để lấp ô còn thiếu.
- Hỏi người từ chối ghi âm có đồng ý với ghi chú bằng mã tham gia và nội dung đã giải thích hay không. Chỉ tiến hành theo phần được đồng ý; nếu họ không đồng ý hình thức thu thập nào phù hợp hoặc muốn dừng, dừng thu thập, không bật ghi âm để “ghi nội bộ”.
- Trong ngày thứ tư, thử tuyển từ danh sách dừng thiết lập đã kiểm tra và kênh liên hệ được phép của tổ chức, cùng tiêu chí sàng lọc trải nghiệm gần đây; đây là phương án kế hoạch, không phải giao tiếp thật đã được thực hiện.
- Kiểm tra lại cuối ngày thứ tư để còn thời gian phân tích ngày thứ năm. Nếu vẫn thiếu, bàn giao quan sát của nhóm thành công, đánh dấu chưa trả lời được lý do dừng và đề xuất nghiên cứu bổ sung có mục tiêu.
- Không được kết luận “người dừng không gặp trở ngại” hoặc duyệt triển khai rộng để xử lý lý do dừng chỉ từ ba người thành công, vì nguồn bằng chứng đó không quan sát nhóm cần giải thích.

### Bài 4

1. **Quyết định:** cuối hai tuần, trưởng nhóm sản phẩm chọn hướng kiểm chứng tiếp theo cho trưởng nhóm vận hành mới: dự án mẫu, cải thiện bước mời hoặc chưa xây để tìm trở ngại khác. Chưa lấy phiếu thích để cam kết triển khai rộng.
2. **Hai bất định:** người dùng có công việc chung cần giải quyết ngay hay chỉ xem thử; và trở ngại nằm ở chuẩn bị nội dung hay sự sẵn sàng mời người khác. Bất định đầu có thể dẫn đến xem lại nhóm / thời điểm dùng, bất định sau có thể đổi hướng từ dự án mẫu sang giải thích quyền.
3. **Ba câu hỏi nghiên cứu:** (i) Công việc nào thúc đẩy trưởng nhóm tìm công cụ lúc này? Cần câu chuyện gần đây và tài liệu công việc đã che thông tin. (ii) Họ cần chuẩn bị những gì trước khi mời? Cần trình tự thực tế và điểm dừng. (iii) Khác biệt nào giữa nhóm đạt mốc và nhóm dừng liên quan đến cách hiểu quyền? Cần quan sát tác vụ trung lập và so sánh bối cảnh hai nhóm. Các câu này tìm điều kiện và hành vi, không gợi sẵn giải pháp.
4. **Phương pháp và mẫu:** kiểm tra định nghĩa sự kiện / quan hệ hai mốc trước; phỏng vấn kết hợp quan sát lần thiết lập gần đây. Dự kiến tám trưởng nhóm, bốn đạt mốc và bốn dừng; tìm cả bối cảnh có và không chuyển dữ liệu cũ. Mẫu có chủ đích giúp so sánh giải thích, chưa chứng minh tỷ lệ thị trường hay tác động giữ chân của tính năng.
5. **Dự phòng:** đánh giá khoảng trống tuyển cuối tuần đầu, thử kênh tuyển phù hợp khác; nếu vẫn thiếu nhóm bỏ dở, thu hẹp phạm vi báo cáo về nhóm đã tiếp cận. Người đang sử dụng tích cực không là người thay thế tương đương.
6. **Bàn giao:** bảng bằng chứng / phản chứng theo câu hỏi, trình tự thiết lập, khuyến nghị có giới hạn và bước kiểm chứng, đưa vào buổi chốt của trưởng nhóm sản phẩm cuối tuần hai. Nếu thiếu nhóm bỏ dở có thể đảo ngược lựa chọn, hoặc dữ liệu sự kiện không đủ xác định nhóm, báo chưa đủ bằng chứng để khuyến nghị triển khai rộng. Không biến hết thời gian thành đã hiểu đầy đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “hoàn thành tám cuộc phỏng vấn” chưa phải là mục tiêu nghiên cứu đủ tốt?
2. Câu hỏi nghiên cứu khác câu hỏi phỏng vấn ở điểm nào? Cho một cặp ví dụ ngắn.
3. Vì sao một giả định rất bất định vẫn có thể không đáng nghiên cứu trước?
4. Điều gì xảy ra nếu nhóm đã đạt mốc đều trả lời giống nhau nhưng chưa nghe được nhóm bỏ dở?
5. Có thể dùng tỷ lệ 12% ở ví dụ Nhịp để khẳng định dự án mẫu sẽ tăng cộng tác không? Vì sao?
6. Khi câu hỏi điều phối thay đổi đáng kể sau phiên thử, phải xử lý dữ liệu phiên thử thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Số phiên là khối lượng hoạt động. Mục tiêu phải nêu điều cần học để hỗ trợ lựa chọn, ví dụ xác định điều kiện khiến trưởng nhóm sẵn sàng mời; đủ tám phiên vẫn có thể không có bằng chứng trả lời câu hỏi đó.
2. Câu hỏi nghiên cứu dành cho đội tổng hợp bằng chứng; câu hỏi phỏng vấn gợi người tham gia kể một trải nghiệm. Ví dụ “Điều kiện nào khiến họ tạm dừng thiết lập?” được tìm hiểu bằng “Lần gần nhất anh/chị bắt đầu dùng công cụ mới đã diễn ra thế nào?”. Một câu trả lời riêng lẻ không tự giải quyết câu hỏi nghiên cứu.
3. Nếu câu trả lời khác đi vẫn không đổi lựa chọn hiện tại hoặc mức cam kết, việc biết thêm có ít giá trị quyết định trước mắt. Ưu tiên dựa vào hậu quả khi giả định sai và khả năng học kịp hạn, không chỉ mức chưa biết.
4. Sự lặp lại có thể phản ánh riêng nhóm đạt mốc; thiếu nhóm bỏ dở vẫn là khoảng trống có thể đảo ngược kết luận. Cần tuyển bổ sung có mục tiêu hoặc thu hẹp phạm vi, chưa được tuyên bố đã hiểu lý do bỏ dở.
5. Không. 12% là 48/400 không gian trong tập quan sát, không có so sánh can thiệp; chưa giải thích nguyên nhân và chưa đo phương án dự án mẫu. Cần kiểm chứng giải pháp và thiết kế đánh giá tác động riêng.
6. Ghi lại phiên bản hướng dẫn, phần đã đổi và quyết định có dùng phiên thử trong phân tích hay không, cùng lý do. Nếu cách hỏi làm bằng chứng không còn tương đương, tách phiên hoặc chỉ dùng phần so sánh được thay vì gộp như cùng điều kiện.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu quyết định có người chốt, lựa chọn thực tế gồm chưa xây, phạm vi và hạn cần kết quả.
- [ ] Từng bất định ưu tiên nêu được lựa chọn nào sẽ đổi nếu giả định sai.
- [ ] Mỗi câu hỏi nghiên cứu nối với bằng chứng cần tìm và cách sử dụng câu trả lời; câu hỏi ngoài phạm vi đã được tách.
- [ ] Phương pháp có lý do phù hợp và ghi rõ điều không thể kết luận từ loại dữ liệu đó.
- [ ] Cơ cấu tuyển mô tả trải nghiệm, nhóm cần so sánh, kênh tuyển và cách xử lý ô mẫu còn thiếu.
- [ ] Hướng dẫn đã được thử; câu hỏi trung lập, nhiệm vụ không chỉ sẵn đáp án, phiên bản sửa được ghi lại.
- [ ] Lịch có thời gian tuyển, thu thập, phân tích xen kẽ và buổi chốt; từng việc có chủ sở hữu.
- [ ] Đồng thuận mô tả hoạt động, hình thức ghi nhận và quyền dừng; có phương án khi không được ghi âm.
- [ ] Kế hoạch chỉ thu dữ liệu cần thiết, tách liên hệ khỏi ghi chú, quy định người được truy cập, thời hạn giữ và cách xóa.
- [ ] Bản bàn giao phân biệt quan sát / suy luận, gắn nguồn cho khuyến nghị và giữ lại bằng chứng trái chiều.
- [ ] Điều kiện dừng / bổ sung / thu hẹp nêu rõ cách xử lý thiếu nhóm, nguồn sự kiện không đáng tin và hết thời gian.
- [ ] Khuyến nghị không suy rộng mẫu có chủ đích, không gọi ý định là hành vi và không tuyên bố tác động sản phẩm khi chưa đo.

## Kết luận

Kế hoạch nghiên cứu có giá trị khi nêu rõ quyết định nào đang chờ, điều chưa biết nào có thể làm thay đổi quyết định và bằng chứng nào đủ cho mức cam kết sắp tới. Hãy chọn người tham gia và phương pháp từ câu hỏi, thay vì chọn câu hỏi để hợp với một phương pháp quen thuộc. Kết quả tốt không phải lúc nào cũng là “xây tính năng này”; đôi khi đó là thu hẹp nhóm phục vụ, kiểm tra lại lời hứa sản phẩm hoặc tránh một khoản đầu tư chưa có cơ sở.

## Tài liệu tham khảo

- [GOV.UK Service Manual — Plan user research for your service](https://www.gov.uk/service-manual/user-research/plan-user-research-for-your-service): Tra cứu cách gắn kế hoạch nghiên cứu với các ưu tiên học hỏi của đội dịch vụ.
- [GOV.UK Service Manual — Plan a round of user research](https://www.gov.uk/service-manual/user-research/plan-round-of-user-research): Tra cứu việc lập một vòng nghiên cứu từ câu hỏi, người tham gia đến hoạt động thực hiện.
- [GOV.UK Service Manual — Finding participants for user research](https://www.gov.uk/service-manual/user-research/find-user-research-participants): Tra cứu các cách tiếp cận người tham gia phù hợp và tránh bỏ sót nhóm cần tìm hiểu.
- [GOV.UK Service Manual — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research): Tra cứu thông tin cần giải thích và việc ghi nhận đồng thuận trước nghiên cứu.
