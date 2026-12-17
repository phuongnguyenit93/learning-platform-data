# Đánh giá hiệu quả quy trình qua thời gian học hỏi và kết quả tạo ra

> **Trọng tâm bài học:** Đánh giá quy trình sản phẩm bằng thời gian chuyển một câu hỏi quan trọng thành quyết định có bằng chứng và bằng kết quả sau hành động. **Nguyên tắc cốt lõi:** Chỉ công nhận cải thiện tốc độ khi giữ được chất lượng kiểm chứng, công khai công việc chưa giải quyết và không đánh đổi các chỉ số bảo vệ.

## Mục tiêu học tập

- Phân biệt hoạt động, đầu ra, học hỏi và kết quả khi đọc báo cáo vận hành sản phẩm.
- Xác định mốc T0–T5, tính thời gian học hỏi và trung vị của các hồ sơ đã có quyết định.
- Lập báo cáo theo nhóm thời gian tiếp nhận, tách hồ sơ còn mở, bị hủy và thiếu dữ liệu.
- Tính chênh lệch điểm phần trăm, mức tăng tương đối và chỉ số hỗ trợ đúng đơn vị.
- Đánh giá quyết định mở rộng bằng chất lượng bằng chứng, cửa sổ quan sát và chỉ số bảo vệ.
- Thiết kế phép thử cải tiến quy trình có người chịu trách nhiệm, điều kiện xem xét lại và giới hạn kết luận nhân quả.

Một nhóm có thể hoàn thành nhiều hạng mục, tổ chức đủ cuộc họp và cập nhật lộ trình đều đặn nhưng vẫn mất rất lâu để biết mình có đang giải quyết đúng vấn đề hay không. Ngược lại, việc dừng một ý tưởng sau một phép kiểm chứng tốt có thể tạo ra nhiều giá trị hơn việc phát hành thêm tính năng đó.

Trong vận hành sản phẩm, đánh giá hiệu quả quy trình là xem cách làm việc có giúp nhóm **giảm bất định để ra quyết định đúng lúc**, rồi **tạo ra kết quả có ích cho người dùng và tổ chức** hay không. Tốc độ xử lý công việc là một phần của bức tranh, không phải kết luận cuối cùng.

Bài học này xây dựng cách đo từ lúc xác định một câu hỏi quan trọng, kiểm chứng giả thuyết, đưa ra quyết định, cho đến theo dõi kết quả sau hành động. Các tình huống và số liệu dưới đây là giả định phục vụ học tập, không phải mức chuẩn của ngành.

## 1. Đo điều gì thay vì chỉ đếm việc đã làm?

Hãy phân biệt bốn lớp thông tin:

| Lớp | Câu hỏi quản lý | Ví dụ | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| Hoạt động | Nhóm đã thực hiện gì? | Phỏng vấn, phân tích dữ liệu, chạy thử nghiệm | Chưa biết bằng chứng có làm thay đổi hiểu biết không |
| Đầu ra | Nhóm đã tạo ra gì? | Báo cáo nghiên cứu, tính năng, quy trình phân loại phản hồi | Chưa biết người dùng có nhận được giá trị không |
| Học hỏi | Nhóm đã bớt bất định ở đâu? | Biết trở ngại chính nằm ở lời mời cộng tác, không phải biểu mẫu đăng ký | Chưa biết hành động dựa trên hiểu biết đó có hiệu quả không |
| Kết quả | Điều gì thay đổi ở người dùng hoặc hoạt động kinh doanh? | Nhiều nhóm mới cộng tác thành công hơn mà không làm tăng quá mức yêu cầu hỗ trợ | Chưa tự chứng minh thay đổi đến từ một cải tiến quy trình cụ thể |

Một bộ chỉ số tốt nối được các lớp này nhưng không đánh đồng chúng. “Đã phỏng vấn 12 người” là hoạt động. “Phát hiện một giả định quan trọng không đúng và hủy kế hoạch xây dựng trước khi phát sinh chi phí lớn” có thể là học hỏi hữu ích. “Giảm thời gian người dùng hoàn thành công việc” là kết quả nếu được đo với định nghĩa và phạm vi rõ ràng.

Đích đến không phải tối đa số lần học hỏi. Đích đến là trả lời những câu hỏi đáng trả lời, với chất lượng bằng chứng tương xứng với mức rủi ro của quyết định.

## 2. Mô hình từ câu hỏi đến tác động

Có thể hình dung chuỗi vận hành như sau:

```mermaid
flowchart TD
    A["Vấn đề hoặc cơ hội của người dùng"] --> B["Câu hỏi quyết định và giả thuyết kiểm chứng"]
    B --> C["Chọn bằng chứng và tiêu chí trước khi thử"]
    C --> D["Thu thập và kiểm tra chất lượng bằng chứng"]
    D --> E{"Đủ căn cứ cho quyết định?"}
    E -->|Chưa đủ| F["Ghi giới hạn và sửa phép kiểm chứng"]
    F --> C
    E -->|Đủ| G["Ghi quyết định tiếp tục, thay đổi hoặc dừng"]
    G --> H["Thực hiện hành động đã chọn"]
    H --> I["Theo dõi kết quả và chỉ số bảo vệ đúng cửa sổ"]
    I --> J["Cập nhật hiểu biết và lộ trình"]
    J --> B
```

Quy trình có thể bị nghẽn tại bất kỳ điểm nào. Nhóm nghiên cứu nhanh nhưng người có quyền quyết định chỉ họp mỗi tháng vẫn có vòng học hỏi dài. Nhóm quyết định nhanh nhưng không theo dõi sau phát hành có thể đang tăng tốc triển khai mà chưa tăng khả năng học từ kết quả.

Khi đánh giá, cần trả lời đồng thời:

- **Nhanh đến đâu:** mất bao lâu từ khi câu hỏi đủ rõ đến khi có quyết định dựa trên bằng chứng?
- **Đáng tin đến đâu:** bằng chứng có phù hợp với câu hỏi, đủ rõ để hỗ trợ quyết định và có nêu giới hạn không?
- **Tạo ra điều gì:** hành động sau quyết định có cải thiện kết quả mục tiêu và giữ được các giới hạn an toàn không?
- **Tốn gì:** thời gian của người tham gia, công sức nhóm, chi phí công cụ và gánh nặng hỗ trợ có hợp lý không?

Không nên nén mọi câu trả lời thành một điểm số duy nhất. Một con số tổng hợp có thể che việc học nhanh hơn bằng cách bỏ qua nhóm người dùng khó tiếp cận hoặc giảm chất lượng kiểm chứng.

## 3. Chọn đơn vị đo: câu hỏi cần ra quyết định

Đơn vị đo hữu ích cho vòng học hỏi là **một câu hỏi hoặc giả thuyết gắn với một quyết định sản phẩm**, không nhất thiết là một vé công việc hay một lần phát hành.

Ví dụ:

> Với các nhóm mới dùng công cụ quản lý dự án, liệu việc giải thích rõ giá trị của lời mời cộng tác có giúp họ bắt đầu cộng tác trong bảy ngày đầu không? Kết quả sẽ quyết định có mở rộng phương án hướng dẫn mới hay không.

Một câu hỏi như vậy có thể cần nhiều vé công việc: dựng nguyên mẫu, chuẩn bị dữ liệu, tuyển người tham gia, phân tích và triển khai thử. Nếu đếm từng vé là một lần học hỏi, nhóm dễ tạo cảm giác tiến bộ chỉ bằng cách chia nhỏ công việc.

### 3.1. Khi nào một câu hỏi được coi là sẵn sàng?

Để bắt đầu đồng hồ đo nhất quán, hồ sơ cần tối thiểu:

- Vấn đề hoặc cơ hội, đối tượng người dùng và bối cảnh liên quan.
- Điều chưa biết có thể làm thay đổi quyết định.
- Những phương án quyết định đang cân nhắc.
- Loại bằng chứng cần có, tiêu chí xem xét và giới hạn quan sát.
- Người chịu trách nhiệm tổng hợp và người có quyền quyết định.

Không cần viết tài liệu dài. Một biểu mẫu ngắn có thể đủ, miễn người khác hiểu câu hỏi đang được trả lời. Nếu bắt đầu đo ngay khi xuất hiện một ý tưởng rất mơ hồ, các nhóm có thể đang dùng những mốc khởi đầu hoàn toàn khác nhau.

Đồng thời, không được dùng định nghĩa “sẵn sàng” để giấu thời gian làm rõ vấn đề. Nếu giai đoạn từ lúc tiếp nhận vấn đề đến lúc sẵn sàng thường kéo dài, hãy đo nó thành một khoảng riêng. Tối ưu thời gian sau mốc sẵn sàng không đồng nghĩa toàn bộ hành trình đã nhanh hơn.

### 3.2. Khi nào được đóng một vòng học hỏi?

Một vòng được đóng khi có:

1. Bằng chứng đã thu thập và giới hạn của bằng chứng.
2. Kết luận về điều đã biết, điều chưa biết.
3. Quyết định được ghi nhận, kèm lý do và người chịu trách nhiệm.
4. Hành động tiếp theo hoặc điều kiện mở lại câu hỏi.

“Không đủ bằng chứng để chọn phương án” vẫn có thể là một kết luận trung thực. Tuy nhiên, chỉ đổi nhãn sang “cần nghiên cứu thêm” không tự tạo ra học hỏi có ích. Phải ghi rõ vì sao phép kiểm chứng chưa trả lời được câu hỏi và cách bước tiếp theo khắc phục điểm đó. Nếu không có hiểu biết mới hoặc quyết định thực chất, hồ sơ nên được ghi là chưa giải quyết, không được tô thành thành công.

Nếu tách một câu hỏi thành các câu hỏi con, giữ liên kết với câu hỏi gốc. Một chuỗi năm lần thử không nên biến thành năm hồ sơ “đã học xong” trong khi quyết định gốc vẫn bị treo.

## 4. Đo thời gian học hỏi bằng các mốc có nghĩa

Thống nhất các mốc trước khi so sánh:

| Mốc | Ý nghĩa |
| --- | --- |
| T0: sẵn sàng | Câu hỏi đáp ứng điều kiện tối thiểu để bắt đầu kiểm chứng |
| T1: bắt đầu | Nhóm bắt đầu hoạt động kiểm chứng được chọn |
| T2: có bằng chứng để xem xét | Dữ liệu hoặc kết quả quan sát đã sẵn sàng theo kế hoạch |
| T3: quyết định | Quyết định và lý do được ghi nhận |
| T4: thực thi | Hành động đã được đưa vào phạm vi sử dụng dự kiến |
| T5: kết quả đủ thời gian quan sát | Cửa sổ đo kết quả của đối tượng liên quan đã kết thúc |

Trong bài học này, **thời gian học hỏi từ đầu đến cuối** được quy ước là:

```text
Thời gian học hỏi = T3 - T0
                 = thời gian chờ bắt đầu
                 + thời gian kiểm chứng
                 + thời gian từ khi có bằng chứng đến khi quyết định

Thời gian chờ bắt đầu              = T1 - T0
Thời gian kiểm chứng               = T2 - T1
Thời gian chờ xem xét và quyết định = T3 - T2
```

Đây là quy ước vận hành của bài học, không phải tên gọi bắt buộc cho mọi tổ chức. Giá trị của nó nằm ở việc sử dụng nhất quán và biết rõ mình đang đo đoạn nào.

Không đồng nhất T3 − T0 với mọi cách dùng thuật ngữ *Time-to-Learn*. [Evidence-Based Management Guide của Scrum.org](https://www.scrum.org/resources/online-evidence-based-management-guide) mô tả phạm vi học hỏi bao gồm cả đưa cải tiến đến người dùng và học từ việc sử dụng. Ở đây T3 chỉ đóng câu hỏi quyết định ban đầu; kết quả sau hành động vẫn phải theo dõi đến T5.

### 4.1. Thời gian trôi qua khác với công sức làm việc

Một phép kiểm chứng kéo dài 14 ngày có thể chỉ dùng 10 giờ công nhưng phải chờ hành vi sử dụng đủ hai tuần. Một phép khác mất ba ngày nhưng dùng 60 giờ công từ nhiều người. Vì vậy, nên giữ riêng:

- **Thời gian theo lịch:** trải nghiệm chờ đợi từ góc nhìn của quyết định.
- **Công sức:** nguồn lực thực sự được dùng để hoàn thành công việc.

Chọn ngày theo lịch hoặc ngày làm việc rồi ghi rõ. Không đổi đơn vị giữa các kỳ để làm số liệu đẹp hơn. Không tự loại cuối tuần hoặc thời gian chờ người tham gia nếu định nghĩa ban đầu là thời gian theo lịch.

### 4.2. Không rút ngắn phần quan sát bắt buộc để đạt chỉ tiêu

Nếu câu hỏi liên quan đến việc người dùng quay lại sau 28 ngày, không thể kết luận về chỉ số đó sau ba ngày chỉ vì cần đóng hồ sơ trong tuần. Có thể dùng một chỉ báo sớm để quyết định bước tạm thời, nhưng phải ghi rõ đó chưa phải kết luận về hành vi dài hạn.

Tương tự, thời gian từ T4 đến T5 không phải toàn bộ là lãng phí. Một phần là độ trễ tự nhiên của kết quả. Nên tìm cách giảm chờ đợi do bàn giao hoặc thiếu người quyết định, thay vì xóa bỏ thời gian cần thiết để có bằng chứng hợp lệ.

### 4.3. Đo cả công việc chưa hoàn tất

Chỉ xem các hồ sơ đã đóng sẽ bỏ qua những câu hỏi khó đang nằm lâu trong hàng đợi. Báo cáo cần có:

- Số câu hỏi được mở trong cùng một nhóm thời gian tiếp nhận.
- Số đã có quyết định, số còn mở, số hủy và lý do.
- Tuổi của câu hỏi còn mở, tính từ T0 đến ngày báo cáo.
- Phân bố thời gian của nhóm đã đóng, có ghi rõ mẫu số này.

Không coi câu hỏi bị hủy là “học hỏi trong không ngày”. Không tự gán ngày báo cáo thành ngày hoàn thành cho hồ sơ còn mở. “Đang mở 45 ngày” cho biết thời gian thực tế ít nhất là 45 ngày, chưa cho biết nó sẽ kết thúc vào ngày thứ bao nhiêu.

Đối chiếu [The Kanban Guide](https://kanbanguides.org/the-kanban-guide): tuổi việc đang mở và thời gian chu kỳ của việc đã hoàn tất trả lời hai câu hỏi khác nhau. Khi áp dụng ở đây, phải khai báo đơn vị là câu hỏi quyết định và mốc sẵn sàng T0; không mặc định một câu hỏi tương đương một vé kỹ thuật.

## 5. Đánh giá chất lượng học hỏi trước khi ca ngợi tốc độ

Học nhanh chỉ hữu ích khi câu trả lời đủ đáng tin cho quyết định tương ứng. Có thể kiểm tra hồ sơ bằng các câu hỏi sau:

| Khía cạnh | Câu hỏi kiểm tra | Dấu hiệu cần xem lại |
| --- | --- | --- |
| Đúng câu hỏi | Phép kiểm chứng có trả lời bất định ảnh hưởng đến quyết định không? | Khảo sát mức thích giao diện để kết luận người dùng sẵn sàng trả tiền |
| Đúng đối tượng | Người tham gia hoặc dữ liệu có thuộc phân khúc đang quyết định không? | Dùng hoàn toàn người dùng lâu năm để kết luận về người dùng lần đầu |
| Bằng chứng phù hợp | Cách quan sát có phù hợp với điều muốn biết không? | Dùng ý định được nói ra để khẳng định hành vi thực tế đã thay đổi |
| Tiêu chí rõ | Nhóm đã xác định cách diễn giải kết quả trước khi xem số liệu chưa? | Thay chỉ số thành công sau khi thấy kết quả không thuận lợi |
| Giới hạn minh bạch | Còn những giải thích khác nào chưa loại trừ? | Viết kết luận chắc chắn dù chỉ có vài quan sát không đại diện |
| Gắn với quyết định | Bằng chứng dẫn đến lựa chọn hoặc thay đổi gì? | Có báo cáo nhưng không ai biết phải làm gì tiếp |

Mức bằng chứng cần tương xứng với rủi ro và khả năng đảo ngược. Một thay đổi nội dung nhỏ trong phạm vi hẹp có thể cần cách kiểm chứng khác với thay đổi định vị, giá hoặc luồng xử lý dữ liệu quan trọng. Không áp cùng một nghi thức nặng nề cho mọi câu hỏi, nhưng cũng không dùng nhãn “thử nhanh” để bỏ qua rủi ro.

Kết quả phủ định giả thuyết không phải thất bại của quy trình. Nếu phép kiểm chứng tốt giúp nhóm dừng phương án không phù hợp, quy trình đã làm đúng chức năng. Ngược lại, tỷ lệ giả thuyết “được xác nhận” quá đẹp có thể là lý do cần xem lại cách đặt câu hỏi, cách chọn mẫu và áp lực báo cáo.

## 6. Nối học hỏi với kết quả người dùng và sản phẩm

Mỗi quyết định quan trọng cần có một đường nối đủ rõ:

```text
Bằng chứng → quyết định → hành động → thay đổi hành vi → kết quả mục tiêu
```

Ví dụ với sản phẩm quản lý dự án cho các nhóm nhỏ:

- **Bằng chứng:** nhóm mới chưa hiểu lời mời cộng tác sẽ giúp hoàn thành công việc gì.
- **Quyết định:** kiểm chứng hướng dẫn dựa trên công việc chung thay vì thêm trường thông tin khi đăng ký.
- **Hành động:** thử một cách hướng dẫn mới trong giai đoạn bắt đầu sử dụng.
- **Thay đổi hành vi dự kiến:** người tạo nhóm gửi lời mời có ngữ cảnh; người được mời thực hiện hành động trong dự án.
- **Kết quả mục tiêu:** nhiều nhóm mới trải nghiệm được giá trị cộng tác sớm hơn.

Đường nối này cho biết cần đo ở đâu và khi nào. Nó cũng giúp phát hiện trường hợp nhóm đang theo dõi một chỉ số không còn liên quan đến quyết định ban đầu.

### 6.1. Định nghĩa chỉ số kết quả đủ cụ thể

“Cải thiện kích hoạt” là chưa đủ để đo. Có thể quy định:

> Tỷ lệ kích hoạt bảy ngày là tỷ lệ không gian làm việc mới, đủ điều kiện đo, tạo được dự án đầu tiên và có ít nhất một thành viên khác người tạo thực hiện hành động hợp lệ trong dự án trong vòng bảy ngày kể từ khi tạo không gian làm việc.

Cần bổ sung trong hợp đồng dữ liệu nội bộ:

- Hành động nào được tính là hợp lệ; có loại tài khoản thử nội bộ hay không.
- Một không gian làm việc được tính một lần hay nhiều lần.
- Cửa sổ bảy ngày bắt đầu tại sự kiện nào, theo múi giờ nào.
- Nhóm nào đã đủ thời gian quan sát; nhóm nào chưa được đưa vào mẫu số cuối cùng.
- Dữ liệu đến từ đâu, khi nào được cập nhật và ai chịu trách nhiệm định nghĩa.

Không đưa toàn bộ lượt đăng ký hôm qua vào mẫu số của tỷ lệ kích hoạt bảy ngày rồi kết luận hiệu quả giảm. Những đối tượng đó chưa có đủ cơ hội đạt kết quả.

Hướng dẫn [Measuring the success of your service của GOV.UK](https://www.gov.uk/service-manual/measuring-success/measuring-the-success-of-your-service) cũng nhấn mạnh kết hợp số liệu hiệu suất với nghiên cứu người dùng để đánh giá dịch vụ có đáp ứng nhu cầu không. Tỷ lệ kích hoạt trong bài là một định nghĩa tình huống, không phải chỉ số bắt buộc cho mọi sản phẩm.

### 6.2. Dùng chỉ số bảo vệ để tránh thắng một mặt, thua mặt khác

Chỉ số bảo vệ là những khía cạnh không được xấu đi quá giới hạn đã chấp nhận. Trong ví dụ trên, có thể xem:

- Số yêu cầu hỗ trợ phát sinh trên mỗi 100 không gian làm việc mới.
- Lỗi khi gửi và chấp nhận lời mời.
- Phản hồi về lời mời gây phiền hoặc thiếu ngữ cảnh.
- Hành vi quay lại ở cửa sổ dài hơn khi dữ liệu đã đủ thời gian.

Giới hạn cần được thống nhất cho từng tình huống, không sao chép máy móc từ ví dụ. Một chỉ số chính tăng không tự cho phép bỏ qua tổn hại ở một nhóm người dùng hoặc một gánh nặng vận hành mới.

### 6.3. Kết quả phòng tránh cũng có giá trị nhưng phải báo cáo thận trọng

Dừng một ý tưởng có thể tránh chi phí triển khai và giảm rủi ro. Tuy nhiên, “tiết kiệm 500 giờ” thường dựa trên ước lượng về công việc chưa xảy ra. Hãy trình bày đó là **chi phí dự kiến được tránh**, nêu căn cứ và khoảng ước lượng; không cộng thẳng với doanh thu thực thu để tạo một con số giá trị đã đạt.

Không phải mọi quyết định dừng đều cần quy đổi thành tiền. Việc ghi rõ giả định đã bị bác bỏ và phần kế hoạch được thay đổi thường có ích hơn một con số tài chính thiếu căn cứ.

## 7. Thiết kế một bảng theo dõi gọn nhưng cân bằng

Một bảng theo dõi phục vụ quyết định có thể gồm các nhóm sau:

| Nhóm đo | Cách đọc | Quyết định có thể hỗ trợ |
| --- | --- | --- |
| Dòng câu hỏi | Số mở, đóng, còn mở; tuổi câu hỏi chưa giải quyết | Có cần giới hạn số việc đang làm hoặc xử lý tồn đọng không? |
| Thời gian | Trung vị thời gian học hỏi và các khoảng chờ; phân bố theo loại câu hỏi | Nút thắt nằm ở chuẩn bị, kiểm chứng hay quyền quyết định? |
| Chất lượng bằng chứng | Tình trạng thiếu dữ liệu, sai đối tượng, kết luận không gắn với quyết định | Cần sửa công cụ đo, cách nghiên cứu hay tiêu chí sẵn sàng? |
| Kết quả | Chỉ số mục tiêu theo nhóm người dùng và cửa sổ quan sát | Nên mở rộng, chỉnh sửa, dừng hay tiếp tục chờ kết quả? |
| Bảo vệ và công sức | Tác dụng phụ, yêu cầu hỗ trợ, giờ công và chi phí | Lợi ích có đánh đổi quá nhiều nguồn lực hoặc trải nghiệm không? |

Trung vị là giá trị ở giữa sau khi sắp xếp; với số lượng quan sát chẵn, lấy trung bình hai giá trị giữa. Nó giúp mô tả trường hợp điển hình khi thời gian có vài giá trị rất dài. Tuy nhiên, trung vị có thể che phần đuôi chậm. Khi có đủ dữ liệu, nên xem thêm phân vị cao hoặc biểu đồ phân bố; khi mẫu nhỏ, hiển thị từng hồ sơ thường rõ hơn một phân vị tạo cảm giác chính xác giả.

Đừng cộng các trung vị thời gian thành phần rồi cho rằng kết quả luôn bằng trung vị thời gian toàn vòng. Hãy tính toàn vòng cho từng hồ sơ trước, sau đó mới tổng hợp.

### Mẫu hồ sơ quyết định tối giản

```text
Mã câu hỏi:
Vấn đề, phân khúc, bối cảnh:
Quyết định cần hỗ trợ:
Giả thuyết và điều có thể làm thay đổi lựa chọn:
Tiêu chí bằng chứng, cửa sổ quan sát, chỉ số bảo vệ:
T0 / T1 / T2 / T3:
Nguồn bằng chứng và giới hạn:
Kết luận, quyết định, lý do:
Người chịu trách nhiệm và hành động tiếp theo:
T4, nhóm được áp dụng, T5 dự kiến:
Kết quả khi đủ thời gian và điều kiện xem xét lại:
```

Chỉ thu thập dữ liệu cần thiết cho việc đánh giá; hạn chế đưa thông tin nhận diện cá nhân của người tham gia vào bảng theo dõi chung. Có thể dẫn đến nơi lưu bằng chứng có phân quyền thay vì sao chép toàn bộ nội dung nhạy cảm.

## 8. Sản phẩm mẫu: quy trình nhanh hơn đã đủ tốt hơn chưa?

Một nhóm sản phẩm thay đổi cách làm việc: giới hạn số câu hỏi đang kiểm chứng cùng lúc, dùng biểu mẫu câu hỏi ngắn và chỉ định người quyết định ngay từ đầu. Họ muốn biết thay đổi này có giúp học nhanh hơn và tạo ra kết quả tốt hơn không.

### 8.1. So sánh thời gian của các hồ sơ đã đóng

Nhóm lấy hai nhóm hồ sơ trước và sau thay đổi. Mỗi nhóm có tám câu hỏi, mỗi câu hỏi được theo dõi tối đa 45 ngày từ T0. Sáu câu hỏi trong mỗi nhóm đã có quyết định; hai câu hỏi còn lại chưa giải quyết tại mốc 45 ngày. Bảng dưới đây chỉ hiển thị thời gian của sáu hồ sơ đã đóng trong mỗi nhóm, cùng đơn vị ngày theo lịch.

| Hồ sơ trong từng nhóm | Trước thay đổi | Sau thay đổi |
| --- | ---: | ---: |
| 1 | 13 | 10 |
| 2 | 15 | 11 |
| 3 | 19 | 13 |
| 4 | 21 | 14 |
| 5 | 26 | 17 |
| 6 | 32 | 19 |

Các dòng chỉ là thứ tự sắp xếp trong từng nhóm, không phải các cặp câu hỏi tương đương.

```text
Trung vị nhóm đã đóng trước thay đổi = (19 + 21) / 2 = 20 ngày
Trung vị nhóm đã đóng sau thay đổi   = (13 + 14) / 2 = 13,5 ngày

Mức giảm trên nhóm đã đóng = (20 - 13,5) / 20 = 32,5%
```

Cách phát biểu đúng:

> Trong sáu hồ sơ đã đóng của mỗi nhóm, trung vị giảm từ 20 xuống 13,5 ngày. Mỗi nhóm vẫn có hai trong tám câu hỏi chưa giải quyết sau 45 ngày. Đây là tín hiệu cần kiểm tra thêm, chưa phải bằng chứng rằng toàn bộ quy trình đã tốt hơn 32,5%.

Không nên viết: “Hiệu quả sản phẩm tăng 32,5%.” Thời gian học hỏi không phải hiệu quả sản phẩm, và phép tính trên chưa phản ánh đầy đủ các câu hỏi chưa giải quyết.

Nhóm tiếp tục xem thời gian thành phần của từng hồ sơ, mức độ khó của câu hỏi, phân khúc được nghiên cứu và chất lượng bằng chứng. Nếu nhóm sau chủ yếu gồm chỉnh sửa nội dung nhỏ còn nhóm trước gồm quyết định định vị phức tạp, so sánh tổng hợp sẽ gây hiểu nhầm.

### 8.2. Theo dõi một kết quả sản phẩm liên quan

Trong cùng giai đoạn, nhóm thực hiện một thử nghiệm hướng dẫn bắt đầu sử dụng. Giả sử các không gian làm việc đủ điều kiện được phân ngẫu nhiên ở cấp không gian làm việc, theo cùng cửa sổ quan sát; các thành viên của một không gian không bị chia vào hai phương án. Tất cả đối tượng trong bảng đã đủ bảy ngày quan sát.

| Chỉ số | Phương án hiện tại | Phương án hướng dẫn mới |
| --- | ---: | ---: |
| Không gian làm việc mới đủ điều kiện | 1.000 | 1.000 |
| Không gian đạt định nghĩa kích hoạt bảy ngày | 320 | 380 |
| Yêu cầu hỗ trợ trong bảy ngày đầu | 50 | 65 |

```text
Tỷ lệ kích hoạt hiện tại = 320 / 1.000 = 32%
Tỷ lệ kích hoạt mới      = 380 / 1.000 = 38%

Chênh lệch tuyệt đối = 38% - 32% = +6 điểm phần trăm
Mức tăng tương đối  = (38% - 32%) / 32% = 18,75%

Yêu cầu hỗ trợ hiện tại = 50 / 1.000 × 100 = 5 yêu cầu / 100 không gian
Yêu cầu hỗ trợ mới      = 65 / 1.000 × 100 = 6,5 yêu cầu / 100 không gian
Chênh lệch              = +1,5 yêu cầu / 100 không gian
```

“Yêu cầu hỗ trợ” là số yêu cầu, không phải tỷ lệ không gian có liên hệ hỗ trợ; một không gian có thể gửi nhiều yêu cầu. Phải giữ đúng đơn vị khi báo cáo.

Giả sử trước thử nghiệm nhóm đã thống nhất: nếu yêu cầu hỗ trợ tăng hơn một yêu cầu trên 100 không gian mới, chưa mở rộng tự động mà phải xem lại nguyên nhân. Kết quả quan sát đã vượt ngưỡng xem xét đó. Chỉ số quay lại sau 28 ngày cũng chưa đủ thời gian quan sát.

Một quyết định hợp lý ở đây là **chưa mở rộng ngay**, tìm nguyên nhân tăng hỗ trợ, kiểm tra chất lượng đo và độ bất định của ước lượng, rồi quyết định sửa hay tiếp tục thử trong phạm vi phù hợp. Không thể chỉ dựa vào chênh lệch điểm để khẳng định phương án mới chắc chắn tốt hơn cho mọi phân khúc. Ví dụ chưa cung cấp phân tích độ bất định hoặc đầy đủ điều kiện để kết luận thống kê.

### 8.3. Tách hai câu hỏi nhân quả

Thử nghiệm sản phẩm, nếu thiết kế và thực hiện đúng, giúp đánh giá tác động của **phương án hướng dẫn**. Nó không tự chứng minh **quy trình vận hành mới** là nguyên nhân làm tăng kích hoạt.

Thay đổi quy trình diễn ra trước và sau theo thời gian, có thể đồng thời với thay đổi nhân sự, quy mô câu hỏi hoặc mùa vụ. Nhóm cần tích lũy nhiều trường hợp tương đương, xem cơ chế giảm chờ đợi và kiểm tra các giải thích khác. Có thể nói quy trình mới “đi kèm tín hiệu cải thiện” khi bằng chứng chỉ cho phép đến đó.

Kết luận quản lý của ví dụ:

- Có tín hiệu thời gian của nhóm đã đóng giảm, nhưng tồn đọng khó vẫn còn.
- Có tín hiệu tích cực ở kích hoạt cho một thay đổi sản phẩm cụ thể.
- Chỉ số hỗ trợ cần xử lý trước khi mở rộng; kết quả dài hạn chưa chín.
- Chưa đủ căn cứ để quy toàn bộ kết quả sản phẩm cho cải tiến quy trình.

### 8.4. Đầu ra hoàn chỉnh: bản ghi đánh giá và quyết định

Sau khi phân tích các bảng trên, nhóm lưu một bản ghi chung, thay vì chỉ gửi biểu đồ tốc độ. Các vai trò dưới đây được phân công cho tình huống giả định này.

| Trường của bản ghi | Nội dung đã hoàn tất |
| --- | --- |
| Mã đánh giá và phạm vi | OPS-08; đánh giá thay đổi cách tổ chức câu hỏi và thử nghiệm hướng dẫn cộng tác cho không gian làm việc mới |
| Câu hỏi quy trình | Giới hạn câu hỏi đang làm, biểu mẫu ngắn và chỉ định người quyết định có đi kèm giảm thời gian đến quyết định mà vẫn giữ chất lượng không? |
| Bằng chứng quy trình | Hai nhóm tiếp nhận, mỗi nhóm tám câu hỏi, theo dõi tối đa 45 ngày; sáu câu hỏi đóng và hai còn mở ở mỗi nhóm; trung vị phần đã đóng 20 → 13,5 ngày |
| Giới hạn kết luận quy trình | Giảm 32,5% chỉ trên phần đã đóng; chưa chứng minh nguyên nhân, chưa giải quyết phần tồn đọng và cần so độ khó cùng chất lượng hồ sơ |
| Câu hỏi sản phẩm riêng | Hướng dẫn mới có tăng kích hoạt bảy ngày mà không vượt giới hạn hỗ trợ không? |
| Bằng chứng sản phẩm | Mỗi nhánh 1.000 không gian đã đủ bảy ngày; kích hoạt 32% → 38%; hỗ trợ 5 → 6,5 yêu cầu trên 100 không gian |
| Quyết định hiện tại | Chưa mở rộng hướng dẫn mới vì hỗ trợ tăng 1,5, vượt ngưỡng xem xét 1 yêu cầu trên 100; chưa khẳng định hiệu quả dài hạn |
| Phân công xử lý | PM chịu trách nhiệm quyết định; nhà phân tích kiểm tra phân nhóm, sự kiện và độ bất định; phụ trách hỗ trợ phân loại nguyên nhân tăng yêu cầu; Product Ops kiểm tra hồ sơ và phần chờ quyết định |
| Hành động tiếp theo | Xác định nguyên nhân tăng hỗ trợ và sửa phương án nếu cần; tiếp tục quan sát nhóm đã tiếp xúc theo chính sách an toàn đã duyệt, không tự mở thêm phạm vi |
| Điều kiện xem xét lại | Có báo cáo nguyên nhân hỗ trợ, kiểm tra dữ liệu, đánh giá độ bất định và kết quả quay lại sau 28 ngày của đúng nhóm; nếu thiếu thì ghi rõ phần chưa biết |
| Bảo vệ dữ liệu | Bảng chung chỉ giữ số liệu tổng hợp và mã hồ sơ; bằng chứng nghiên cứu chi tiết nằm ở nơi có phân quyền |

Bảng quyết định đi kèm giúp người nhận biết phải làm gì khi trạng thái dữ liệu thay đổi:

| Điều kiện quan sát | Hành động | Điều không được kết luận |
| --- | --- | --- |
| Dữ liệu hợp lệ nhưng hỗ trợ tăng hơn 1 yêu cầu trên 100 | Giữ quyết định chưa mở rộng; điều tra nguyên nhân và đánh giá rủi ro phạm vi đang thử | Kích hoạt tăng đủ để bỏ qua hỗ trợ |
| Phát hiện lỗi đếm hỗ trợ hoặc phân nhóm thử nghiệm | Tạm ngừng diễn giải tác động, sửa dữ liệu và tính lại theo định nghĩa đã thống nhất | Tự loại các yêu cầu bất lợi để đưa chỉ số về ngưỡng |
| Kích hoạt đã đủ bảy ngày nhưng quay lại chưa đủ 28 ngày | Báo riêng kết quả sớm và kết quả đang chờ; theo dõi đến khi cửa sổ kết thúc | Người dùng được giữ lại tốt hơn trong dài hạn |
| Đã xử lý hỗ trợ, đủ cửa sổ và bằng chứng đủ cho rủi ro quyết định | PM xem xét mở rộng có kiểm soát hoặc thử lại, ghi rõ lý do | Quy trình vận hành mới đã được chứng minh gây ra toàn bộ cải thiện |

### 8.5. Vì sao chọn thiết kế này và xử lý ngoại lệ

1. **Tách hai câu hỏi trong cùng bản ghi:** Nhóm vẫn nhìn được đường nối từ cách làm việc đến sản phẩm, nhưng không lấy thử nghiệm hướng dẫn làm bằng chứng nhân quả cho thay đổi quy trình.
2. **Giữ mẫu số cùng phần chưa đóng:** Ghi sáu trên tám thay vì chỉ sáu thời gian đẹp giúp người xem thấy hai câu hỏi khó chưa biến mất. So sánh độ khó và chất lượng tránh thưởng cho việc chỉ chọn câu hỏi dễ.
3. **Cho chỉ số bảo vệ quyền chặn mở rộng:** Ngưỡng đã thống nhất trước khiến quyết định nhất quán ngay cả khi chỉ số kích hoạt tăng. Bảng dùng đúng đơn vị yêu cầu hỗ trợ, không gọi nhầm là tỷ lệ người cần hỗ trợ.
4. **Gắn người phụ trách với điều kiện quay lại:** Mỗi phần chưa biết có người kiểm tra và điều kiện đánh giá tiếp, tránh hồ sơ mang nhãn “chờ thêm” vô thời hạn.

**Ngoại lệ cụ thể:** Nếu sau đó phát hiện 15 trong 65 yêu cầu hỗ trợ của nhánh mới bị đếm trùng, không xóa âm thầm rồi tuyên bố đạt ngưỡng. Nhà phân tích phải xác minh quy tắc khử trùng áp dụng được cho cả hai nhánh, lưu phiên bản sửa và tính lại toàn bộ số liên quan. Dù số hỗ trợ sau sửa không còn vượt ngưỡng, kết quả 28 ngày và độ bất định vẫn chưa được thay thế bởi một con số bảy ngày; quyền mở rộng vẫn thuộc lần xem xét quyết định tiếp theo.

## 9. Đọc dữ liệu qua thời gian mà không tự đánh lừa mình

### 9.1. So sánh cùng loại việc và cùng cách tính

Nên phân nhóm khi khác biệt có ý nghĩa: nghiên cứu vấn đề mới, kiểm chứng giải pháp, quyết định ra mắt hoặc xử lý phản hồi sau ra mắt. Không cần chia đến mức mỗi nhóm chỉ còn một hồ sơ, nhưng phải biết thành phần công việc có thay đổi không.

Ghi chú các thay đổi về nhân sự, quyền quyết định, công cụ đo và tiêu chí sẵn sàng. Nếu cách tính thay đổi, đánh dấu thời điểm và giữ khả năng đọc lại dữ liệu cũ; không nối hai chuỗi số khác nghĩa thành một đường xu hướng liền mạch.

### 9.2. Dùng nhóm theo thời điểm bắt đầu, không chỉ theo thời điểm đóng

Nhìn “các hồ sơ đóng trong tháng” có thể khiến tháng dọn tồn đọng trông chậm bất thường vì nhóm vừa giải quyết nhiều hồ sơ cũ. Nhìn “các hồ sơ bắt đầu trong tháng” giúp theo dõi cùng một nhóm qua thời gian, nhưng phải công khai phần còn mở và thời gian theo dõi.

Hai góc nhìn phục vụ hai câu hỏi khác nhau. Có thể dùng cả hai, nhưng không tráo đổi khi so sánh.

### 9.3. Kiểm tra dữ liệu trước khi giải thích xu hướng

Nếu thời gian giảm đột ngột, kiểm tra trước:

- Có thay đổi mốc bắt đầu hoặc bỏ mất thời gian chờ không?
- Có đóng hàng loạt hồ sơ hành chính mà chưa có quyết định thật không?
- Có thiếu sự kiện, thiếu ngày hoặc ghi nhầm múi giờ không?
- Có chuyển câu hỏi khó sang bảng khác khiến chúng biến mất khỏi báo cáo không?
- Chỉ số kết quả đã đủ cửa sổ quan sát và cùng định nghĩa chưa?

Đây là kiểm tra tính đo lường được, không phải tìm lý do phủ nhận mọi cải thiện. Khi dữ liệu hợp lệ, nhóm mới bàn đến giải thích chuyên môn và thay đổi cách làm.

### 9.4. Đánh giá xu hướng cùng hồ sơ cụ thể

Với ít trường hợp, một câu hỏi đặc biệt có thể làm thay đổi mạnh số tổng hợp. Xem các hồ sơ điển hình giúp phân biệt chờ đợi cần thiết với chờ đợi có thể loại bỏ. Khi lượng dữ liệu tăng, biểu đồ theo thời gian và phân bố giúp nhận ra thay đổi có bền vững hay chỉ là dao động ngắn hạn.

Không dùng số liệu thời gian để xếp hạng cá nhân. Một người nhận câu hỏi phức tạp hoặc rủi ro cao có thể mất lâu hơn nhưng đang xử lý phần việc quan trọng hơn. Mục đích là cải thiện hệ thống phối hợp và quyết định, không khuyến khích chọn việc dễ để bảo vệ thành tích.

## 10. Biến đánh giá thành cải tiến quy trình

Một phiên xem xét quy trình nên kết thúc bằng một thay đổi có thể kiểm chứng, không chỉ một biểu đồ mới.

### Bước 1: Chọn vấn đề vận hành cụ thể

Ví dụ: “Các câu hỏi đã có bằng chứng thường chờ thêm nhiều ngày vì không rõ ai có quyền quyết định.” Tránh chẩn đoán mơ hồ như “nhóm cần nhanh nhẹn hơn”.

### Bước 2: Viết giả thuyết cải tiến

> Nếu chỉ định người quyết định ngay khi câu hỏi sẵn sàng và thống nhất cách xử lý khi họ vắng mặt, thời gian từ T2 đến T3 sẽ giảm mà không làm tăng việc mở lại quyết định do bỏ sót bằng chứng quan trọng.

Giả thuyết nêu cơ chế, đoạn thời gian muốn thay đổi và một rủi ro cần bảo vệ. Không chỉ đặt mục tiêu giảm số ngày bất kỳ.

### Bước 3: Thử trong phạm vi phù hợp

Chọn một dòng công việc hoặc nhóm câu hỏi đủ tương đồng; ghi ngày bắt đầu và những thay đổi khác có thể ảnh hưởng. Khi có thể, chỉ thay một vài yếu tố chính để dễ hiểu điều gì tạo tác dụng. Đừng triển khai đồng thời hàng loạt nghi thức mới rồi cố quy công cho một nghi thức riêng lẻ.

### Bước 4: Xem cả thời gian, chất lượng và kết quả

Kiểm tra liệu giảm chờ quyết định có làm người xem xét bỏ qua giới hạn dữ liệu hay không. Theo dõi việc phải mở lại quyết định vì bằng chứng bị bỏ sót, nhưng phân biệt với mở lại do có dữ kiện mới hợp lệ. Học hỏi tốt không có nghĩa quyết định không bao giờ thay đổi.

### Bước 5: Giữ, sửa hoặc dừng cách làm mới

Ghi lý do và điều kiện áp dụng. Một biểu mẫu giúp câu hỏi phức tạp rõ hơn có thể gây thừa thủ tục với chỉnh sửa nhỏ. Cải tiến tốt là cách làm phù hợp với mục tiêu và bối cảnh, không phải càng nhiều bước càng chuyên nghiệp.

### Bước 6: Theo dõi tiếp đúng độ trễ

Có thể xem hàng đợi thường xuyên, nhưng kết quả sản phẩm phải đợi cửa sổ đo tương ứng. Lịch xem xét nên nêu rõ lần tới sẽ biết điều gì: thời gian chờ, kết quả bảy ngày hay hành vi quay lại sau 28 ngày. Không hứa kết luận tất cả trong một kỳ báo cáo ngắn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đặt mục tiêu tăng số thử nghiệm bằng mọi giá | Khuyến khích câu hỏi nhỏ, ít ảnh hưởng hoặc lặp lại thay cho bất định quan trọng | Với từng câu hỏi, ghi quyết định nào sẽ đổi nếu kết quả khác kỳ vọng; bỏ phép thử không ảnh hưởng lựa chọn |
| Xem tỷ lệ giả thuyết đúng là thước đo chất lượng nhóm | Tạo động cơ chọn giả thuyết hiển nhiên hoặc diễn giải thiên lệch | Rà bằng chứng, giới hạn và quyết định đã thay đổi; ghi nhận cả lần dừng ý tưởng nhờ bằng chứng phủ định |
| Chỉ tính thời gian từ khi bắt đầu nghiên cứu | Giấu hàng đợi trước đó, khiến nút thắt tuyển người hoặc ưu tiên không được xử lý | Hiển thị T0 đến T3 cùng T1 − T0, T2 − T1, T3 − T2; không đổi mốc giữa kỳ |
| Xóa hồ sơ treo khỏi mẫu đo | Làm quy trình trông nhanh giả tạo vì chỉ giữ việc dễ đóng | Báo cáo số tiếp nhận, đã đóng, còn mở kèm tuổi, bị hủy kèm lý do; ghi mẫu số của trung vị |
| Lấy số tính năng phát hành thay cho kết quả | Đầu ra không cho biết người dùng có hoàn thành công việc tốt hơn không | Gắn từng đầu ra với hành vi mục tiêu, định nghĩa mẫu số và cửa sổ; ví dụ đo cộng tác thực sự thay vì chỉ đếm lời mời |
| Coi tăng sáu điểm phần trăm là tăng 6% tương đối | Nhầm mẫu số làm người đọc đánh giá sai mức tác động | Với 32% → 38%, viết +6 điểm phần trăm và +18,75% tương đối, kèm hai tỷ lệ gốc |
| Chỉ nhìn số trung bình toàn bộ người dùng | Có thể che phân khúc bị ảnh hưởng xấu hoặc phần đuôi hồ sơ rất chậm | Xem các nhóm đã xác định trước, chỉ số bảo vệ và phân bố thời gian; với ít hồ sơ, hiển thị từng giá trị |
| Khẳng định quy trình mới gây ra mọi cải thiện sau đó | Bỏ qua nhân sự, mùa vụ và các thay đổi sản phẩm đồng thời | Viết “đi kèm cải thiện” cho so sánh trước–sau; tách tác động thử nghiệm sản phẩm khỏi giả thuyết về quy trình |
| Đưa mọi phép đo vào bảng theo dõi | Tăng gánh nhập liệu mà không đổi quyết định, có thể lộ thêm thông tin cá nhân | Với mỗi chỉ số, chỉ định người đọc và hành động khi vượt ngưỡng; loại trường không phục vụ quyết định hoặc không cần chia sẻ |

## Bài thực hành

### Bài 1. Tính thời gian và báo cáo phần chưa đóng

Một nhóm có bốn câu hỏi đã đóng với thời gian thành phần như sau. Tất cả dùng ngày theo lịch và cùng định nghĩa T0 đến T3. Bài này độc lập với các bài sau.

| Câu hỏi | Chờ bắt đầu | Kiểm chứng | Chờ quyết định |
| --- | ---: | ---: | ---: |
| A | 3 | 8 | 2 |
| B | 2 | 10 | 4 |
| C | 5 | 6 | 3 |
| D | 1 | 12 | 1 |

Cùng nhóm thời gian tiếp nhận còn hai câu hỏi chưa đóng, đang mở lần lượt 20 và 24 ngày. Chưa có thông tin cho biết chúng sẽ hoàn thành khi nào.

**Đầu ra cần nộp:** Bảng tổng thời gian cho A–D; phép tính trung vị; một đoạn báo cáo đủ sáu câu hỏi; một giả thuyết cải tiến quy trình có đoạn thời gian mục tiêu và chỉ số bảo vệ. Không suy diễn thời gian hoàn thành của hai câu hỏi còn mở.

### Bài 2. Kiểm tra kết quả và quyền chặn của chỉ số bảo vệ

Một thử nghiệm sản phẩm khác có hai phương án, mỗi phương án có 200 không gian làm việc đủ thời gian quan sát. Phương án hiện tại có 60 không gian kích hoạt và tám yêu cầu hỗ trợ; phương án mới có 70 không gian kích hoạt và 12 yêu cầu hỗ trợ. Ngưỡng xem xét trước khi mở rộng là không tăng quá một yêu cầu hỗ trợ trên 100 không gian. Chưa có phân tích độ bất định của kết quả và chưa mô tả cách phân nhóm.

**Đầu ra cần nộp:** Bảng tỷ lệ kích hoạt, chênh lệch tuyệt đối, mức tăng tương đối, số yêu cầu hỗ trợ trên 100 không gian của từng phương án và chênh lệch; kết luận có mở rộng ngay không cùng ít nhất ba nội dung cần kiểm tra thêm. Giữ đúng đơn vị yêu cầu, không đổi thành số không gian có liên hệ hỗ trợ.

### Bài 3. Xử lý hồ sơ bị hủy và mốc thời gian bị thiếu

Ngày báo cáo là ngày 30 theo cùng một trục ngày theo lịch. Đây là toàn bộ bốn hồ sơ của nhóm tiếp nhận, không phải dữ liệu của Bài 1.

| Hồ sơ | T0 | T1 | T2 | T3 | Trạng thái tại ngày 30 |
| --- | ---: | ---: | ---: | ---: | --- |
| E | 0 | 2 | 8 | 10 | Đã ghi quyết định hợp lệ |
| F | 0 | 3 | 9 | Chưa có | Còn chờ người quyết định |
| G | 0 | 1 | Chưa có | Chưa có | Hủy ngày 5 vì vấn đề không còn thuộc phạm vi; không có kết luận kiểm chứng |
| H | Bị thiếu | 4 | 12 | 14 | Đã ghi quyết định nhưng chưa xác minh được T0 |

**Đầu ra cần nộp:** Phân loại từng hồ sơ vào tính thời gian đã đóng, tuổi còn mở, hủy hoặc lỗi dữ liệu; tính những khoảng có thể tính hợp lệ; viết chú thích mẫu số và cách xử lý H. Không tự thay T0 bị thiếu bằng T1 và không coi hủy là quyết định học hỏi thành công.

### Bài 4. Thiết kế phép thử cải tiến quy trình

Một nhóm có 14 câu hỏi cùng loại: 10 đã đóng với trung vị T3 − T0 là 18 ngày và trung vị T3 − T2 là sáu ngày; bốn câu hỏi còn mở đều có tuổi 40 ngày. Hai quyết định trong 10 hồ sơ đã đóng từng phải mở lại vì bỏ sót bằng chứng đã có. Đây là hai trung vị được tính riêng, không phải các đoạn có thể cộng trừ để suy ra trung vị khác.

Nhóm nghi nút thắt là quyền quyết định không rõ. PM có thể dành hai phiên xem xét ngắn mỗi tuần và chỉ định một người thay thế. Kết quả sản phẩm của các hành động liên quan được đo bằng kích hoạt bảy ngày và quay lại 28 ngày. Chưa có dữ liệu kết quả hai chỉ số này. Bằng chứng nghiên cứu có thể chứa thông tin cá nhân.

**Đầu ra cần nộp:** Một kế hoạch tối đa một trang gồm giả thuyết cơ chế, phạm vi nhóm câu hỏi tiếp theo, cách xử lý bốn hồ sơ cũ, mốc đo, chỉ số chất lượng bảo vệ, người quyết định, lịch xem xét và bảng giữ/sửa/dừng cách làm mới. Tự chọn ngưỡng vận hành minh họa và ghi rõ đó là đề xuất, không phải chuẩn ngành; nêu điều chưa được phép kết luận khi chưa đủ 28 ngày.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** A = 3 + 8 + 2 = 13 ngày; B = 2 + 10 + 4 = 16 ngày; C = 5 + 6 + 3 = 14 ngày; D = 1 + 12 + 1 = 14 ngày. Dãy sắp xếp 13, 14, 14, 16 có trung vị (14 + 14) / 2 = **14 ngày**. Báo cáo sáu câu hỏi được tiếp nhận, bốn đã có quyết định và hai còn mở với tuổi 20, 24 ngày. Không gọi 14 là trung vị hoàn thành của cả sáu vì chưa biết thời điểm kết thúc hai hồ sơ còn lại. Một giả thuyết phù hợp: chỉ định người quyết định từ T0 để giảm T3 − T2 mà không tăng quyết định phải mở lại do bỏ sót bằng chứng đã có. Cần xem nguyên nhân chờ của B trước khi áp dụng rộng vì bốn hồ sơ là mẫu nhỏ.

**Bài 2.** Kích hoạt hiện tại = 60 / 200 = 30%; mới = 70 / 200 = 35%. Chênh lệch **+5 điểm phần trăm**, mức tăng tương đối = (35% − 30%) / 30% ≈ **16,67%**. Hỗ trợ hiện tại = 8 / 200 × 100 = 4; mới = 12 / 200 × 100 = 6 yêu cầu trên 100 không gian, tăng **2 yêu cầu trên 100**, vượt ngưỡng 1. Chưa mở rộng chỉ dựa trên kích hoạt vì chỉ số bảo vệ không đạt. Cần kiểm tra nguyên nhân hỗ trợ, định nghĩa/sự kiện đo, cách phân nhóm, độ bất định và kết quả khác đúng cửa sổ. Chưa biết cách phân nhóm nên chưa được khẳng định chênh lệch là tác động nhân quả của phương án mới.

**Bài 3.** E đủ điều kiện: T3 − T0 = 10 ngày, gồm chờ bắt đầu 2, kiểm chứng 6, chờ quyết định 2. F đã chờ bắt đầu ba ngày và kiểm chứng sáu ngày nhưng chưa đóng: tuổi = 30 − 0 = **30 ngày**; thời gian chờ quyết định đang diễn ra ít nhất 30 − 9 = **21 ngày**, không phải thời gian hoàn thành. G thuộc nhóm hủy: ghi năm ngày từ sẵn sàng đến hủy, trong đó một ngày chờ bắt đầu và bốn ngày từ lúc bắt đầu đến hủy; phân tích riêng, không đưa vào phân bố thời gian quyết định. H tính được kiểm chứng T2 − T1 = 8 ngày, chờ quyết định T3 − T2 = 2 ngày, tổng từ bắt đầu đến quyết định là 10 ngày, nhưng chưa tính được toàn vòng T3 − T0; yêu cầu chủ hồ sơ xác minh nguồn mốc T0, lưu vết sửa. Tại kỳ báo cáo: bốn hồ sơ gồm một đã quyết định đủ mốc, một còn mở, một bị hủy và một đã quyết định nhưng thiếu mốc. Chỉ một thời gian toàn vòng hợp lệ là 10 ngày; không dùng số này làm đại diện vững chắc cho quy trình. Cách tách này không làm H hay G biến mất khỏi mẫu tiếp nhận.

**Bài 4.** Một phương án đạt yêu cầu:

- **Giả thuyết:** Chỉ định PM và người thay thế ở T0, đồng thời có hai phiên xem xét mỗi tuần, sẽ giảm chờ T2 → T3 mà không tăng bỏ sót bằng chứng.
- **Phạm vi:** Thử với 14 câu hỏi cùng loại được tiếp nhận tiếp theo; đối chiếu nhóm cũ với cùng định nghĩa và theo dõi ít nhất đến tuổi 40 ngày mỗi hồ sơ. Công khai phần chưa đóng thay vì ép phải hoàn tất để đủ số liệu. Bốn hồ sơ cũ được ưu tiên rà nguyên nhân và báo tuổi riêng, không chuyển chúng thành câu hỏi mới để đặt lại đồng hồ.
- **Đo lường:** Ghi T0–T3 theo ngày lịch, các khoảng chờ và tuổi việc mở; rà chất lượng mọi hồ sơ đã quyết định. Theo dõi tỷ lệ mở lại do bằng chứng đã có bị bỏ sót, tách khỏi mở lại vì phát hiện mới. Mức nền là 2/10, chỉ dùng làm tín hiệu đối chiếu vì mẫu nhỏ; không coi 20% là chuẩn chấp nhận chung.
- **Người và lịch:** Product Ops tổng hợp hằng tuần; PM quyết định, người thay thế xử lý khi PM vắng; nhà phân tích kiểm tra dữ liệu. Theo dõi kết quả bảy ngày và 28 ngày theo từng nhóm đủ tuổi quan sát. Bảng chung dùng mã hồ sơ, dẫn đến nguồn bằng chứng có phân quyền thay vì sao chép thông tin cá nhân.

| Quyết định về cách làm | Điều kiện đề xuất | Hành động |
| --- | --- | --- |
| Giữ để thử thêm | Trung vị chờ quyết định của phần đủ mốc giảm từ sáu xuống không quá bốn ngày, hồ sơ đủ bằng chứng và không thấy tăng bỏ sót | Duy trì trong phạm vi thử; vẫn rà từng hồ sơ và phần còn mở |
| Sửa | Người thay thế không hoạt động hoặc tồn đọng tiếp tục già đi | Sửa phân quyền, lịch xem xét hoặc giới hạn việc đang làm; ghi rõ thay đổi |
| Tạm dừng cách làm mới | Có quyết định rủi ro cao do bỏ qua bằng chứng hoặc không bảo đảm phân quyền | Khắc phục lỗ hổng trước khi thử tiếp, không chờ đủ số hồ sơ |

Ngưỡng bốn ngày chỉ là đề xuất cho bài này, cần thống nhất trước khi thử; “giữ để thử thêm” chưa phải kết luận đã chứng minh hiệu quả.

Phải báo rằng so sánh trước–sau chưa chứng minh nhân quả; lịch họp có thể trùng thay đổi nhân sự hoặc độ khó câu hỏi. Chưa có dữ liệu quay lại đủ 28 ngày thì không tuyên bố cải thiện giữ chân. Đây là kế hoạch thu thập bằng chứng, không phải kết quả đã đạt.

</details>

## Câu hỏi tự kiểm tra

1. “Đã phỏng vấn 12 người” và “đã dừng một phương án không giải quyết vấn đề” thuộc những lớp đo nào? Điều kiện nào khiến phát biểu thứ hai có giá trị?
2. Vì sao cần đo riêng thời gian từ lúc tiếp nhận vấn đề đến T0 nếu đồng hồ học hỏi chính bắt đầu ở T0?
3. Một giả thuyết bị bác bỏ có đồng nghĩa quy trình kém hiệu quả không? Vì sao?
4. Thử nghiệm hướng dẫn ngẫu nhiên cho thấy cải thiện có tự chứng minh rằng biểu mẫu câu hỏi mới làm quy trình tốt hơn không?
5. Tại sao tổng trung vị các khoảng thành phần có thể khác trung vị tổng thời gian từng hồ sơ?
6. Chỉ số chính tăng nhưng chỉ số bảo vệ vượt giới hạn, hoặc kết quả dài hạn chưa đủ cửa sổ: nhóm nên xử lý hai tình trạng đó khác nhau thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phỏng vấn là **hoạt động**; dừng phương án có thể là **học hỏi gắn với quyết định**. Phải chỉ ra bằng chứng và giới hạn, giả định nào bị bác bỏ và kế hoạch nào thay đổi; chỉ dừng vì hết ngân sách chưa chứng minh học hỏi.
2. Nếu không giữ khoảng trước T0, nhóm có thể đẩy việc làm rõ câu hỏi ra ngoài phép đo để báo nhanh giả tạo. Hai khoảng riêng cho thấy nút thắt thật mà vẫn giữ định nghĩa khởi đầu nhất quán.
3. Không. Phép kiểm chứng phù hợp có thể giúp tránh triển khai sai và chuyển nguồn lực sang vấn đề khác. Đánh giá chất lượng bằng chứng và quyết định, không thưởng riêng tỷ lệ giả thuyết đúng.
4. Không. Đơn vị phân nhóm trong thử nghiệm là không gian làm việc nhận hướng dẫn, không phải cách vận hành câu hỏi. Muốn đánh giá quy trình phải có bằng chứng riêng và xét các thay đổi đồng thời.
5. Các giá trị ở giữa của từng thành phần có thể thuộc các hồ sơ khác nhau. Ví dụ hai thành phần của ba hồ sơ lần lượt là (1, 9), (9, 1), (9, 9): tổng trung vị thành phần là 18, còn trung vị tổng của 10, 10, 18 là 10. Do đó tính tổng cho từng hồ sơ trước rồi mới lấy trung vị.
6. Vượt giới hạn đã đặt là tín hiệu không đạt điều kiện mở rộng, cần xử lý nguyên nhân và rủi ro. Chưa đủ cửa sổ là **chưa biết**, cần chờ hoặc thu thập đúng thời điểm, không gán thành không đạt hay thành công. Hai trạng thái đều phải xuất hiện rõ trong quyết định tạm thời.

</details>

## Checklist nghiệm thu

- [ ] Mỗi câu hỏi được theo dõi gắn với một quyết định cụ thể, có chủ hồ sơ và người có quyền quyết định.
- [ ] Điều kiện T0, T1, T2, T3 được ghi rõ; dùng cùng đơn vị ngày và quy tắc thời gian giữa các kỳ.
- [ ] Khoảng làm rõ trước T0 được theo dõi riêng nếu có thể tạo nút thắt; không dùng nó để giấu chờ đợi.
- [ ] Tính thời gian toàn vòng cho từng hồ sơ trước khi tổng hợp; báo đúng mẫu số và phần đuôi chậm.
- [ ] Báo cáo đủ số tiếp nhận, đã có quyết định, còn mở kèm tuổi, bị hủy kèm lý do và hồ sơ thiếu dữ liệu.
- [ ] Hồ sơ đóng có bằng chứng, giới hạn, kết luận, quyết định, người chịu trách nhiệm và điều kiện mở lại.
- [ ] Chỉ số kết quả có tử số, mẫu số, đối tượng, nguồn đo và cửa sổ đủ tuổi quan sát.
- [ ] Chênh lệch điểm phần trăm, tăng tương đối và đơn vị yêu cầu hỗ trợ được tính, ghi nhãn chính xác.
- [ ] Có ngưỡng bảo vệ thống nhất trước và hành động cụ thể khi vượt ngưỡng hoặc dữ liệu không hợp lệ.
- [ ] Kết luận tách tác động thay đổi sản phẩm khỏi tác động cải tiến quy trình; không suy nhân quả từ trước–sau.
- [ ] Kế hoạch xem xét tiếp có người phụ trách, phần chưa biết và mốc đủ điều kiện đo kết quả dài hạn.
- [ ] Bảng chung chỉ chứa dữ liệu cần thiết; bằng chứng cá nhân được lưu và dẫn chiếu với quyền truy cập phù hợp.

## Điều cần giữ lại

Hiệu quả quy trình sản phẩm không nằm ở việc nhóm bận rộn đến đâu, mà ở khả năng biến câu hỏi quan trọng thành quyết định có cơ sở và kết quả có ích.

Hãy đo thời gian từ một mốc sẵn sàng rõ ràng đến quyết định, tách các khoảng chờ để tìm nút thắt, giữ phần công việc còn mở trong bức tranh và xem chất lượng bằng chứng trước khi ca ngợi tốc độ. Sau quyết định, tiếp tục theo dõi kết quả đúng đối tượng, đúng cửa sổ thời gian và cùng các chỉ số bảo vệ.

Một quy trình tốt không bắt mọi giả thuyết phải đúng. Nó giúp nhóm biết sớm hơn điều gì đáng làm, điều gì nên dừng, hành động khi nào và cần đổi hướng dựa trên bằng chứng nào.

## Tài liệu tham khảo

1. [Scrum.org — Online Evidence-Based Management Guide](https://www.scrum.org/resources/online-evidence-based-management-guide)  
   Tra cứu cách nối mục tiêu, giả thuyết, thử nghiệm và giá trị; đối chiếu phạm vi Time-to-Learn với quy ước T0–T3 riêng của bài.
2. [Kanban Guides — The Kanban Guide](https://kanbanguides.org/the-kanban-guide)  
   Tra cứu định nghĩa thời gian chu kỳ, tuổi việc đang mở và cách đọc dòng công việc; áp dụng sau khi khai báo đơn vị câu hỏi quyết định.
3. [GOV.UK Service Manual — Measuring the success of your service](https://www.gov.uk/service-manual/measuring-success/measuring-the-success-of-your-service)  
   Tra cứu cách đánh giá dịch vụ bằng chỉ số hiệu suất kết hợp nghiên cứu người dùng, thay vì chỉ đếm đầu ra đã tạo.
