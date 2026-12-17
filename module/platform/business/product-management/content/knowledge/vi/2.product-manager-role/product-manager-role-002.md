# Phân biệt Product Manager, Product Owner, Project Manager và Business Analyst

> **Trọng tâm bài học:** Phân biệt bốn vai trò qua kết quả phải chịu trách nhiệm, quyền quyết định và bằng chứng cần dùng, thay vì chỉ nhìn tên chức danh. **Nguyên tắc cốt lõi:** Thống nhất một mục tiêu sản phẩm và ranh giới quyết định rõ ràng; một người có thể kiêm nhiều vai trò nhưng không được để trách nhiệm bị bỏ trống hoặc tạo hai luồng ưu tiên cạnh tranh.

## Mục tiêu học tập

- Phân biệt Product Manager, Product Owner, Project Manager và Business Analyst theo trọng tâm trách nhiệm và đầu ra công việc.
- Phân loại một yêu cầu thực tế để xác định người dẫn dắt, người phối hợp và người có thẩm quyền quyết định.
- Thiết kế cách phối hợp PM–PO trong Scrum mà không tạo hai thứ tự Product Backlog hoặc áp đặt Sprint Backlog cho Developers.
- Chuyển một tình huống sản phẩm thành gói quyết định gồm mục tiêu, quy tắc nghiệp vụ, thứ tự công việc và phụ thuộc ra mắt.
- Phát hiện khoảng trống khi một người kiêm nhiệm và đề xuất cách xử lý xung đột dựa trên giá trị, rủi ro và quyền hạn.

Một đội có thể giao sản phẩm đúng hạn, đúng yêu cầu mà vẫn không giải quyết được vấn đề đáng giá của người dùng. Ngược lại, đội có thể chọn đúng vấn đề nhưng không đưa được giải pháp đến tay khách hàng vì phạm vi, phụ thuộc và tiến độ không được quản lý. Bốn vai trò Product Manager, Product Owner, Project Manager và Business Analyst giúp xử lý những phần khác nhau của khoảng cách đó.

Điểm quan trọng không phải là thuộc lòng bốn bản mô tả công việc. Người làm quản lý sản phẩm cần biết ai chịu trách nhiệm về quyết định nào, cần bằng chứng gì trước khi quyết định và phải phối hợp với ai để biến kết quả nghiên cứu thành giá trị thực tế.

## 1. Bốn câu hỏi cốt lõi

| Vai trò | Câu hỏi đại diện | Trọng tâm trách nhiệm | Kết quả cần hướng tới |
| --- | --- | --- | --- |
| Product Manager, viết tắt PM | Chúng ta nên giải quyết vấn đề nào, cho ai và vì sao? | Định hướng sản phẩm, hiểu người dùng, kiểm chứng giả thuyết, ưu tiên đầu tư và theo dõi giá trị | Sản phẩm giải quyết vấn đề có ý nghĩa và phù hợp mục tiêu kinh doanh |
| Product Owner, viết tắt PO | Công việc nào trong Product Backlog cần được làm rõ và đặt trước để tối đa hóa giá trị? | Mục tiêu sản phẩm và quản lý Product Backlog trong bối cảnh Scrum | Đội hiểu công việc cần thiết và có thứ tự ưu tiên phù hợp với giá trị |
| Project Manager, gọi đầy đủ để tránh nhầm với PM | Làm thế nào phối hợp các phần việc để đạt mục tiêu dự án trong các ràng buộc đã thống nhất? | Phạm vi, kế hoạch, tiến độ, ngân sách, rủi ro, nguồn lực và phụ thuộc | Dự án đạt mục tiêu với các đánh đổi được quản lý, thay vì chỉ báo cáo đúng hạn |
| Business Analyst, viết tắt BA | Nhu cầu thực sự là gì, quy trình nào phải thay đổi và các bên cần hiểu thống nhất điều gì? | Phân tích nhu cầu, quy trình, quy tắc nghiệp vụ, dữ liệu và yêu cầu thay đổi | Giảm hiểu sai, làm rõ khả năng tạo giá trị và giúp đánh giá giải pháp |

Đây là các trọng tâm để phân biệt, không phải bốn hàng rào cứng. PM vẫn phải hiểu tiến độ; PO vẫn phải hiểu người dùng; Project Manager vẫn cần biết lợi ích của dự án; BA vẫn có thể tham gia chiến lược và đánh giá hiệu quả sau triển khai.

Trong bài này, **PM luôn có nghĩa là Product Manager**. Một số tổ chức dùng cùng chữ viết tắt cho Project Manager, nên khi giao việc hoặc ghi biên bản cần ghi rõ tên vai trò.

### Sản phẩm và dự án không phải cùng một đơn vị quản lý

- **Sản phẩm** tiếp tục tồn tại, phục vụ người dùng và cần được điều chỉnh qua nhiều lần phát hành. Câu hỏi về giá trị không kết thúc vào ngày ra mắt.
- **Dự án** là một nỗ lực có thời hạn để đạt mục tiêu xác định. Một sản phẩm có thể phát triển qua nhiều dự án, và một dự án có thể tác động đến nhiều sản phẩm hoặc hệ thống.

Ví dụ, xây dựng chức năng đặt lịch là một phần việc có thể tổ chức thành dự án. Dịch vụ đặt lịch vẫn cần được theo dõi, vận hành và cải tiến sau khi dự án bàn giao. Tỷ lệ đặt lịch thành công, số lần hủy và khả năng quay lại của người dùng không tự cải thiện chỉ vì mốc phát hành đã hoàn thành.

### Luồng phối hợp từ vấn đề đến học hỏi

```mermaid
flowchart TD
    A["Bằng chứng về vấn đề người dùng"] --> B["PM dẫn dắt chọn vấn đề và mục tiêu"]
    B --> C["BA cùng đội làm rõ nhu cầu và quy tắc"]
    C --> D["PO sắp xếp một Product Backlog"]
    D --> E["Developers chọn việc và lập kế hoạch Sprint"]
    D --> F["Project Manager điều phối phụ thuộc nếu cần"]
    E --> G["Đội kiểm tra điều kiện ra mắt"]
    F --> G
    G --> H{"Đủ điều kiện chất lượng và vận hành?"}
    H -->|Có| I["Phát hành có kiểm soát và đo kết quả"]
    H -->|Không| C
    I --> J["PM cùng PO và đội đánh giá giá trị"]
    J --> B
```

Đây là luồng thông tin và quyết định minh họa, không phải chuỗi bàn giao bắt buộc hay sơ đồ cấp bậc. Các hoạt động nghiên cứu, phân tích, phát triển và điều phối có thể diễn ra song song; đội nhỏ có thể không cần chức danh Project Manager riêng. Vòng quay về mục tiêu nhấn mạnh rằng phát hành chưa kết thúc trách nhiệm với giá trị sản phẩm.

## 2. Product Manager: chịu trách nhiệm về hướng đi và giá trị sản phẩm

PM kết nối ba nhóm câu hỏi: người dùng cần gì, tổ chức muốn đạt điều gì và đội có thể tạo ra giải pháp nào phù hợp với năng lực cũng như ràng buộc hiện có. PM không đơn thuần tiếp nhận danh sách tính năng từ lãnh đạo hoặc khách hàng rồi chuyển cho kỹ thuật.

### 2.1. Những việc PM cần làm rõ

1. **Vấn đề và phân khúc:** Ai đang gặp khó khăn, trong hoàn cảnh nào, mức độ ảnh hưởng ra sao? Một phàn nàn đơn lẻ có đại diện cho phân khúc cần phục vụ không?
2. **Giả thuyết về giá trị:** Nếu thay đổi sản phẩm, hành vi nào được kỳ vọng sẽ thay đổi? Vì sao thay đổi đó có ích cho người dùng và tổ chức?
3. **Lựa chọn ưu tiên:** So với các vấn đề khác, đây có phải nơi đáng đầu tư thời gian và tiền bạc hơn không? Chi phí cơ hội là gì?
4. **Định vị và hướng phát triển:** Sản phẩm phục vụ ai, khác biệt ở đâu và không cố phục vụ điều gì? Lộ trình thể hiện các lựa chọn này như thế nào?
5. **Đánh giá kết quả:** Sau khi phát hành, cần mở rộng, điều chỉnh, dừng hay tiếp tục thử nghiệm?

PM phối hợp với thiết kế, kỹ thuật, dữ liệu, kinh doanh và vận hành để trả lời các câu hỏi đó. PM không có nghĩa vụ phải tự tạo mọi bản nghiên cứu, tự thiết kế giao diện hay tự ước lượng kỹ thuật.

### 2.2. Đầu ra thường gặp

- Mô tả vấn đề kèm bằng chứng và phân khúc mục tiêu.
- Định hướng, mục tiêu sản phẩm và các giả thuyết cần kiểm chứng.
- Lộ trình theo mục tiêu hoặc cơ hội, cùng lý do ưu tiên và phạm vi chưa làm.
- Kế hoạch thử nghiệm, chỉ số kết quả và các chỉ số bảo vệ chất lượng.
- Định hướng ra mắt và đánh giá kết quả sau ra mắt.

Tài liệu chỉ là phương tiện. Một lộ trình đẹp nhưng không giúp đội chọn việc hoặc kiểm chứng giả thuyết chưa thể hiện trách nhiệm quản lý sản phẩm tốt.

### 2.3. Điều PM không nên tự quyết một mình

PM có thể đề xuất mục tiêu và các đánh đổi về giá trị, nhưng không tự cam kết một ngày giao hàng mà chưa trao đổi với đội thực hiện. Lựa chọn giải pháp cần có thiết kế và kỹ thuật tham gia; các ràng buộc về bảo mật, pháp lý hay vận hành cần đúng người có chuyên môn xác nhận.

Trách nhiệm về giá trị không đồng nghĩa với quyền ra lệnh cho tất cả các vai trò. PM phải làm rõ bằng chứng và giúp các bên quyết định, không dùng chức danh để thay thế lập luận.

## 3. Product Owner: trách nhiệm về giá trị và Product Backlog trong Scrum

Trong Scrum, Product Owner là một trách nhiệm được xác định trong Scrum Team, không chỉ là tên gọi cho người viết user story. PO chịu trách nhiệm tối đa hóa giá trị của sản phẩm từ công việc của Scrum Team và quản lý Product Backlog một cách hiệu quả.

Quản lý Product Backlog bao gồm việc phát triển và truyền đạt mục tiêu sản phẩm, tạo và làm rõ các hạng mục công việc, sắp xếp thứ tự và giúp backlog minh bạch, dễ hiểu. PO có thể nhờ người khác thực hiện một phần công việc đó, nhưng không vì thế mà chuyển hết trách nhiệm của mình cho họ.

### 3.1. Backlog không phải hộp thư tiếp nhận yêu cầu

Giả sử ba bên cùng đề nghị:

- Kinh doanh muốn thêm báo cáo để hỗ trợ khách hàng lớn.
- Vận hành muốn giảm lỗi đối soát.
- Đội sản phẩm muốn kiểm chứng một cải tiến cho người dùng mới.

PO không nên đưa cả ba lên đầu chỉ để làm hài lòng mọi người. Cần làm rõ giá trị, rủi ro, mức khẩn cấp và sự liên hệ với mục tiêu sản phẩm, sau đó thể hiện thứ tự có lý do. Hạng mục còn thiếu thông tin có thể cần được phân tích hoặc thử nghiệm trước khi triển khai.

Backlog cũng không đồng nghĩa với kế hoạch cam kết hoàn thành toàn bộ. Một yêu cầu có mặt trong backlog vẫn có thể được thay đổi, đưa xuống thấp hoặc loại bỏ khi xuất hiện bằng chứng mới.

### 3.2. Quan hệ giữa PO và đội phát triển

PO giúp làm rõ mục tiêu và những kết quả cần đạt. Các thành viên phát triển tham gia làm rõ công việc, đánh giá tính khả thi và quyết định cách tổ chức công việc kỹ thuật. Trong Scrum, Developers xây dựng Sprint Backlog; không nên hiểu PO là người tự phân công mọi tác vụ hoặc áp đặt số lượng công việc phải nhận trong Sprint.

Tiêu chí chấp nhận giúp làm rõ hành vi mong muốn của một hạng mục, nhưng không thay thế tiêu chuẩn chất lượng chung. Một chức năng có thể đúng luồng nghiệp vụ đã mô tả nhưng chưa đáp ứng yêu cầu chất lượng hoặc mục tiêu người dùng. Vì vậy, không nên thu hẹp PO thành người bấm nút nghiệm thu cuối cùng.

### 3.3. PM và PO có phải hai cấp bậc?

Không. PO không mặc định là cấp dưới của PM, và PM không mặc định là phiên bản cao cấp hơn của PO.

- **PM** thường là chức danh nghề nghiệp với phạm vi quản lý sản phẩm rộng, có thể xuất hiện dù tổ chức không dùng Scrum.
- **PO** là một trách nhiệm trong Scrum. Ngoài bối cảnh này, doanh nghiệp có thể dùng tên gọi PO với phạm vi khác, nên phải kiểm tra cách tổ chức thực sự phân quyền.
- Một người có thể đồng thời làm PM và đảm nhận PO.
- Nếu có hai người khác nhau, cần thống nhất mục tiêu, cách ưu tiên và quyền quyết định. Không nên tạo hai danh sách ưu tiên cạnh tranh nhau.

Trong Scrum, PO vẫn có trách nhiệm đối với mục tiêu và giá trị sản phẩm; không thể tách PO thành người chỉ xử lý việc ngắn hạn, hoàn toàn không quan tâm chiến lược. Phân chia “PM nghĩ chiến lược, PO chép yêu cầu” là một mô hình phối hợp yếu, không phải định nghĩa chuẩn của hai vai trò.

## 4. Project Manager: tổ chức thực hiện trong các ràng buộc

Project Manager giúp một nỗ lực có thời hạn đi từ mục tiêu đến kết quả có thể bàn giao. Công việc không chỉ là nhắc hạn hoặc cập nhật biểu đồ tiến độ.

### 4.1. Trách nhiệm điển hình

- Làm rõ mục tiêu, phạm vi và các điều kiện hoàn thành dự án với người có thẩm quyền.
- Lập kế hoạch phù hợp với cách làm của đội; theo dõi tiến độ và chi phí dựa trên dữ liệu thực tế.
- Quản lý phụ thuộc giữa các đội, nhà cung cấp và bên liên quan.
- Nhận diện rủi ro, phân công người xử lý và chuẩn bị phương án ứng phó.
- Làm rõ tác động khi thay đổi phạm vi, thời gian, ngân sách hoặc nguồn lực.
- Điều phối các công việc ra mắt, bàn giao và đóng dự án.

Ví dụ, một đợt ra mắt cần đội ứng dụng, hệ thống thanh toán, chăm sóc khách hàng và đối tác cùng sẵn sàng. Nếu một bên trễ, các bên còn lại có thể vẫn báo “xong phần của tôi” nhưng người dùng chưa sử dụng được dịch vụ. Project Manager làm rõ kế hoạch tổng thể và xử lý những khoảng hở đó.

### 4.2. Giao đúng kế hoạch không đủ để khẳng định sản phẩm thành công

Cần phân biệt hai nhóm kết quả:

- **Kết quả thực hiện:** Hoàn thành phạm vi đã thống nhất, kiểm soát chi phí, xử lý rủi ro, đáp ứng điều kiện bàn giao.
- **Kết quả sản phẩm:** Người dùng hoàn thành công việc tốt hơn, mức sử dụng phù hợp tăng lên, chi phí phục vụ giảm hoặc mục tiêu kinh doanh được cải thiện.

Hai nhóm có liên quan nhưng không thay thế nhau. Project Manager có thể đóng góp vào việc hiện thực hóa lợi ích, song không nên tự chịu trách nhiệm thay cho mọi quyết định về định hướng sản phẩm. Ngược lại, PM không thể viện lý do “tôi chỉ lo giá trị” để bỏ qua hạn chế thực hiện.

Project Manager không phải một trách nhiệm bắt buộc của Scrum. Một tổ chức vẫn có thể bố trí Project Manager để điều phối các nỗ lực lớn bên ngoài hoặc xuyên qua nhiều đội. Khi đó cần tránh tạo một tuyến chỉ huy làm mất quyền tự quản công việc của Scrum Team.

## 5. Business Analyst: làm rõ nhu cầu và logic thay đổi

BA giúp chuyển các mong muốn còn mơ hồ thành hiểu biết đủ rõ để các bên đánh giá và thực hiện thay đổi. “Khách hàng muốn tính năng X” mới chỉ là điểm khởi đầu. BA cần hiểu công việc hiện tại, khó khăn, quy tắc, dữ liệu và kết quả mà người yêu cầu thực sự cần.

### 5.1. Từ yêu cầu bề mặt đến nhu cầu thực

Ví dụ, bộ phận vận hành đề nghị “thêm nút xuất Excel”. BA có thể tìm hiểu:

- Ai xuất dữ liệu, vào thời điểm nào và để làm quyết định gì?
- Dữ liệu hiện tại thiếu trường nào hoặc chậm ở bước nào?
- Có quy tắc truy cập, quyền riêng tư hoặc đối soát cần tuân thủ không?
- Nếu không có tệp Excel nhưng xử lý được công việc ngay trong hệ thống thì nhu cầu có được đáp ứng tốt hơn không?

Kết quả phân tích có thể cho thấy vấn đề là thiếu một màn hình đối soát, không phải thiếu nút xuất. BA giúp các bên nhìn rõ nhu cầu; PM dùng hiểu biết đó cùng các bằng chứng khác để cân nhắc cơ hội và ưu tiên đầu tư.

### 5.2. Đầu ra thường gặp

- Sơ đồ quy trình hiện tại và quy trình đề xuất.
- Mô hình dữ liệu, thuật ngữ nghiệp vụ và quy tắc xử lý.
- Yêu cầu chức năng, yêu cầu chất lượng, trường hợp sử dụng hoặc user story khi phù hợp.
- Tiêu chí chấp nhận, trường hợp ngoại lệ và tác động đến các bên liên quan.
- Sự liên kết giữa nhu cầu, yêu cầu, giải pháp và cách kiểm tra kết quả.

BA không chỉ ghi biên bản rồi chuyển nguyên văn yêu cầu. Giá trị nằm ở việc đặt câu hỏi, phát hiện mâu thuẫn, làm rõ giả định và giúp các bên thống nhất điều gì cần thay đổi. BA cũng không chỉ xuất hiện trước khi lập trình: phân tích vẫn cần khi có ngoại lệ trong triển khai hoặc dữ liệu sau ra mắt cho thấy giải pháp chưa đáp ứng nhu cầu.

### 5.3. Ranh giới giữa BA và PM

Cả hai đều nghiên cứu vấn đề và làm việc với bên liên quan. Điểm khác biệt thường nằm ở trọng tâm:

- PM phải cân nhắc vấn đề này với các cơ hội khác, gắn với phân khúc, định vị và mục tiêu sản phẩm.
- BA đi sâu vào nhu cầu, quy trình, quy tắc và tác động của thay đổi để giảm khoảng trống hiểu biết.

BA có thể phân tích lựa chọn chiến lược, không chỉ mô tả chi tiết. PM có thể viết yêu cầu, không chỉ vẽ lộ trình. Cần phân công theo năng lực và nhu cầu thực tế thay vì coi một loại tài liệu là tài sản độc quyền của một chức danh.

## 6. Sản phẩm mẫu: gói quyết định cải thiện đặt lịch trên ứng dụng

Các số liệu dưới đây là **dữ liệu giả định để học**, không phải kết quả nghiên cứu thực tế của một sản phẩm.

Một ứng dụng đặt lịch ghi nhận 1.000 người dùng bắt đầu đặt lịch trong một tuần. Chỉ 600 người hoàn tất, tương đương 60%. Phỏng vấn ban đầu gợi ý rằng một số người không biết khung giờ còn khả dụng cho đến bước cuối. Đội chưa biết đây có phải nguyên nhân chính của việc bỏ dở hay không.

Để minh họa cách tính trong ca này, giả định mỗi người có đúng một lượt bắt đầu hợp lệ trong tuần tham chiếu; 600 người hoàn tất tương ứng 600 lượt đặt được xác nhận. Nếu một người có nhiều lượt, phải thống nhất lại đơn vị đo trước khi so sánh.

Mục tiêu giả định là nâng tỷ lệ hoàn tất lên 70% trong một nhóm thử nghiệm phù hợp, đồng thời không làm tăng tỷ lệ đặt trùng. Đây là mục tiêu cần kiểm chứng, chưa phải cam kết rằng một tính năng cụ thể sẽ tạo ra mức tăng đó.

### 6.1. PM xác định vấn đề đáng giải quyết

PM cùng đội kiểm tra cách đo “bắt đầu” và “hoàn tất”, tách người dùng mới với người quay lại, xem lý do bỏ dở và đối chiếu với phản hồi định tính. PM cần tránh kết luận quá sớm rằng tất cả 400 lượt không hoàn tất đều do thông tin khung giờ.

PM đề xuất giả thuyết: “Nếu người dùng thấy khung giờ khả dụng sớm hơn, họ sẽ ít đi vào một luồng đặt lịch không thể hoàn tất.” Sau đó đội cân nhắc cơ hội này với các vấn đề khác như lỗi thanh toán hoặc độ trễ tải trang.

Đầu ra cần có là vấn đề được lựa chọn, căn cứ ưu tiên, mục tiêu và cách kiểm chứng; không chỉ một yêu cầu “thêm màn hình chọn giờ”.

### 6.2. BA làm rõ nghiệp vụ và ngoại lệ

BA phân tích quy trình đặt lịch và xác nhận:

- Khi nào một khung giờ được coi là còn trống?
- Nếu hai người cùng chọn, hệ thống giữ chỗ theo quy tắc nào?
- Dữ liệu từ đối tác cập nhật chậm có ảnh hưởng gì?
- Khi đổi lịch, hủy lịch hoặc hết thời gian giữ chỗ, trạng thái thay đổi ra sao?
- Người dùng cần được thông báo thế nào khi khung giờ vừa hết?

Một yêu cầu “hiển thị giờ còn trống” rất ngắn nhưng có thể che giấu nhiều quy tắc quan trọng. BA giúp làm rõ chúng cùng kỹ thuật và vận hành, thay vì tự bịa cách xử lý rồi ghi thành yêu cầu đã được duyệt.

### 6.3. PO làm rõ và sắp xếp công việc

Trong đội dùng Scrum, PO kết nối công việc với mục tiêu sản phẩm và sắp xếp Product Backlog. Đội có thể cần làm rõ hợp đồng dữ liệu với đối tác trước khi xây giao diện, hoặc chọn một phạm vi nhỏ để học nhanh.

Một lát cắt công việc có thể là hiển thị khung giờ cho một nhóm dịch vụ, kèm đo lường và xử lý trường hợp khung giờ hết trước khi xác nhận. Không nên cắt thành “xong giao diện” rồi coi như đã có giá trị cho người dùng khi dữ liệu và xử lý ngoại lệ vẫn chưa hoạt động.

PO làm việc với BA và Developers để hiểu các hạng mục. Developers đánh giá giải pháp, phụ thuộc kỹ thuật và lượng công việc có thể thực hiện; PO không biến mục tiêu kinh doanh thành mệnh lệnh về số lượng công việc trong Sprint.

### 6.4. Project Manager điều phối các phụ thuộc ra mắt

Nếu đợt thay đổi có nhiều đội và đối tác, Project Manager làm rõ các mốc tích hợp, người phụ trách, môi trường kiểm thử, điều kiện triển khai và phương án khi có trục trặc. Các việc như hướng dẫn chăm sóc khách hàng hoặc cập nhật quy trình vận hành cần xuất hiện trong kế hoạch, không bị bỏ quên vì không phải mã nguồn.

Giả sử đối tác báo chậm cung cấp dữ liệu. Project Manager chỉ ra tác động tới kế hoạch và đề xuất các lựa chọn phối hợp. PM cùng PO và đội cân nhắc giá trị của việc thu hẹp phạm vi, đổi cách thử nghiệm hoặc dời mốc. Người có thẩm quyền về ngân sách hay cam kết hợp đồng quyết định phần thuộc quyền của mình.

### 6.5. Cùng đánh giá sau phát hành

Sau khi phát hành, đội không chỉ kiểm tra chức năng có chạy hay không:

- PM xem tỷ lệ hoàn tất có cải thiện trong đúng phân khúc hay không và quyết định hướng tiếp theo cùng các bên liên quan.
- PO đưa những gì học được vào thứ tự ưu tiên tiếp theo của backlog.
- BA phân tích những trường hợp nghiệp vụ gây bỏ dở hoặc đặt trùng để đề xuất làm rõ, điều chỉnh.
- Project Manager theo dõi các việc bàn giao, rủi ro còn mở và điều kiện đóng dự án trong phạm vi được giao.

Nếu tỷ lệ hoàn tất tăng nhưng tỷ lệ đặt trùng cũng tăng, không thể tuyên bố thành công chỉ bằng một chỉ số tốt. Nếu tỷ lệ không tăng, cũng chưa đủ căn cứ kết luận cả vấn đề không đáng giải quyết: có thể giả thuyết sai, giải pháp chưa phù hợp, cách đo chưa đúng hoặc thời gian quan sát chưa đủ.

### 6.6. Đầu ra hoàn chỉnh: phiếu quyết định và điều kiện nghiệm thu

Sau bước kiểm chứng ban đầu, giả sử đội chọn thử nghiệm hiển thị khung giờ sớm cho **một loại dịch vụ tại một đối tác có dữ liệu khả dụng**. Các quy tắc dưới đây là thỏa thuận giả định của ca học, cần được người có thẩm quyền nghiệp vụ xác nhận trong dự án thật. Đầu ra dùng chung của bốn vai trò là phiếu sau, không phải bốn tài liệu ưu tiên riêng.

| Trường quyết định | Nội dung đã chốt trong ví dụ | Trách nhiệm và phối hợp |
| --- | --- | --- |
| Vấn đề và giả thuyết | Người đặt lịch có thể chọn phải khung giờ không còn chỗ; hiển thị tình trạng sớm được kỳ vọng giảm bỏ dở. Không quy toàn bộ 400 lượt chưa hoàn tất cho nguyên nhân này | PM dẫn dắt; BA, nghiên cứu, dữ liệu và kỹ thuật kiểm tra bằng chứng |
| Phạm vi thử | Một loại dịch vụ, một đối tác có dữ liệu đủ tin cậy; chưa mở rộng sang đối tác chưa tích hợp | PM đề xuất phạm vi cùng đội; PO phản ánh vào Product Backlog; người có thẩm quyền duyệt cam kết liên quan |
| Đo kết quả | Tỷ lệ hoàn tất = lượt đặt được xác nhận thành công / lượt bắt đầu hợp lệ trong cùng nhóm và kỳ đo. Mục tiêu học tập là từ mức tham chiếu 60% đến 70%; phải kiểm tra lại mức nền của nhóm thử trước khi so sánh | PM cùng dữ liệu xác định cách đo; đội thống nhất loại trừ lượt thử nội bộ và sự kiện lặp |
| Chỉ số bảo vệ | Tỷ lệ đặt trùng = lịch hẹn đã xác nhận nhưng bị ghi nhận trùng cùng một chỗ / tổng lịch hẹn đã xác nhận. Lượt bị từ chối vì hết chỗ không tính là đặt trùng. Không tăng so với mức tham chiếu có cùng định nghĩa; nếu có lỗi đặt trùng đã xác minh, tạm dừng mở rộng để xử lý | PM và PO theo dõi cùng vận hành, BA và kỹ thuật; không đổi mẫu số để làm đẹp kết quả |
| Quy tắc nghiệp vụ | Xem khung giờ không đồng nghĩa giữ chỗ. Khi xác nhận, hệ thống phải kiểm tra lại khả dụng; chỉ trả thành công khi đối tác xác nhận giữ được chỗ; khi phản hồi chưa rõ thì hiển thị chờ kiểm tra, không báo thành công | BA làm rõ với đối tác và vận hành; kỹ thuật thiết kế cơ chế chống xung đột, tránh xác nhận lặp; PO làm rõ yêu cầu |
| Thứ tự Product Backlog | 1. Kiểm chứng hợp đồng khả dụng và xác nhận với đối tác. 2. Lát cắt đặt lịch đầu-cuối cho phạm vi thử, gồm đo lường và ngoại lệ. 3. Mở rộng phạm vi sau khi có bằng chứng. Không phát hành giao diện rời khỏi xác nhận đặt chỗ | PO chịu trách nhiệm về thứ tự; BA và kỹ thuật cung cấp rủi ro, phụ thuộc; Developers tự lập Sprint Backlog |
| Phụ thuộc ra mắt | Đầu mối kỹ thuật chịu trách nhiệm tích hợp và kiểm thử; đầu mối vận hành chuẩn bị hướng dẫn xử lý trạng thái chờ; đầu mối dữ liệu kiểm tra sự kiện. Người điều phối tổng hợp bằng chứng sẵn sàng trước quyết định mở thử | Project Manager theo dõi chủ sở hữu và điểm kiểm tra; các đầu mối xác nhận phần việc; PM/PO cùng đội quyết định trong quyền được giao |
| Khi dữ liệu đối tác trễ | Không đưa đối tác đó vào phạm vi thử và không hiển thị dữ liệu cũ như còn khả dụng; lập lại phương án phạm vi hoặc mốc. Nếu đổi cam kết hợp đồng/ngân sách thì trình đúng người phê duyệt | Project Manager chỉ ra tác động; BA xác minh quy tắc; PM/PO cùng đội chọn phương án trong thẩm quyền |
| Xem lại sau ra mắt | Kiểm tra tín hiệu lỗi và chất lượng dữ liệu hằng ngày trong tuần thử; cuối tuần xem xét cùng đội. Nếu chưa đủ dữ liệu để so sánh thì tiếp tục thu thập, không tuyên bố thành công. Nếu bảo vệ chất lượng không đạt thì dừng mở rộng; nếu đạt mục tiêu và bằng chứng đủ tin cậy thì cân nhắc mở rộng | PM dẫn dắt đánh giá giá trị; PO cập nhật backlog; BA phân tích ngoại lệ; Project Manager theo dõi việc khắc phục và bàn giao |

**Tiêu chí chấp nhận theo Given–When–Then:**

| Mã | Given: điều kiện đầu | When: hành động/sự kiện | Then: kết quả kiểm chứng được |
| --- | --- | --- | --- |
| AC1 | Khung giờ nằm trong phạm vi thử và đối tác trả về còn chỗ | Người dùng xem danh sách | Hiển thị tình trạng còn chỗ; không thông báo rằng chỗ đã được giữ |
| AC2 | Khung giờ còn chỗ tại lúc xác nhận và đối tác xác nhận giữ chỗ thành công | Người dùng xác nhận một yêu cầu hợp lệ | Chỉ một lịch hẹn được ghi nhận cho yêu cầu đó; trả trạng thái thành công và ghi sự kiện hoàn tất một lần |
| AC3 | Khung giờ đã hết chỗ sau lúc xem | Người dùng xác nhận | Không tạo lịch hẹn thành công; thông báo khung giờ vừa hết và cho chọn lại; không ghi sự kiện hoàn tất |
| AC4 | Phản hồi xác nhận của đối tác chưa rõ thành công hay thất bại | Hết thời gian chờ phản hồi | Hiển thị trạng thái đang kiểm tra, đối soát trước khi kết luận; không tự gửi một yêu cầu đặt mới gây trùng và không tính là hoàn tất |

Phiếu này nối đầu vào nghiên cứu với phạm vi, nghiệp vụ, công việc, điều kiện ra mắt và quyết định sau ra mắt. Nó đủ để đội biết phải xác minh điều gì, ai chịu trách nhiệm và khi nào cần điều chỉnh; không thay thế thiết kế kỹ thuật chi tiết hoặc kế hoạch kiểm chứng thống kê.

### 6.7. Vì sao chọn thiết kế phối hợp này?

1. **Một mục tiêu và một thứ tự backlog:** PM cung cấp lý do đầu tư, PO chịu trách nhiệm thứ tự Product Backlog. Cách này giữ rõ trách nhiệm Scrum và tránh việc đội nhận hai yêu cầu trái nhau từ PM và PO.
2. **Tách tình trạng còn chỗ khỏi xác nhận giữ chỗ:** BA cùng kỹ thuật làm rõ thời điểm áp dụng quy tắc. Nhờ đó yêu cầu không hứa sai với người dùng khi hai người cùng chọn một khung giờ.
3. **Gắn kế hoạch với điều kiện sẵn sàng:** Project Manager theo dõi bằng chứng tích hợp, đo lường và hỗ trợ thay vì chỉ ghi một ngày ra mắt. Nếu đối tác chậm, đội có phương án thu hẹp phạm vi thay cho việc đưa phần chưa an toàn vào thử.
4. **Đặt chỉ số bảo vệ bên cạnh chỉ số kết quả:** Tăng tỷ lệ hoàn tất mà làm tăng đặt trùng không được coi là thắng lợi. Quy tắc xem lại giúp kết quả đo dẫn tới quyết định thật, thay vì chỉ kết thúc bằng báo cáo.

### 6.8. Nhánh ngoại lệ: hai người chọn cùng khung giờ

Hai người cùng nhìn thấy một chỗ còn trống; người thứ nhất xác nhận thành công trước. Đến lượt người thứ hai, kiểm tra tại thời điểm xác nhận cho thấy chỗ đã hết: áp dụng AC3, không ghi thành công và hướng dẫn chọn lại. BA làm rõ quy tắc này với người có thẩm quyền; Developers thiết kế và kiểm thử xử lý xung đột; PO bảo đảm lát cắt có ngoại lệ trước khi phát hành. Project Manager xác minh môi trường đối tác cho phép kiểm thử tình huống đó, còn PM xem tỷ lệ người chọn lại và tác động tới hoàn tất. Không vai trò nào được bỏ nhánh này chỉ để giữ mốc ra mắt.

### 6.9. Khép vòng bằng một quyết định sau thử nghiệm

Giả sử tuần thử tiếp theo của phạm vi hẹp có 100 lượt bắt đầu hợp lệ, 68 lịch hẹn được xác nhận và không có lịch hẹn xác nhận trùng được phát hiện. Kết quả mô tả là 68/100 = 68% hoàn tất và 0/68 = 0% đặt trùng quan sát được. Không cộng 100 lượt này vào tuần tham chiếu 1.000 người để báo cáo hiệu quả; hai kỳ và phạm vi khác nhau, chưa có nhóm so sánh phù hợp, nên chưa thể kết luận thay đổi gây ra mức tăng từ 60% lên 68%. Không phát hiện lỗi cũng chưa chứng minh rủi ro bằng không.

**Quyết định minh họa:** Chưa mở rộng vì mức quan sát chưa đạt mục tiêu 70% và bằng chứng so sánh chưa đủ. PM cùng đội ghi nhận điều chưa biết và chuẩn bị phép so sánh phù hợp; BA phân tích các lượt chưa hoàn tất; PO đưa công việc làm rõ đo lường và nguyên nhân bỏ dở vào thứ tự backlog; Project Manager cập nhật kế hoạch mở rộng và chủ sở hữu các phụ thuộc. Như vậy ca học kết thúc bằng quyết định có căn cứ và trách nhiệm tiếp nối, không chỉ một màn hình đã giao.

## 7. Phối hợp bằng quyền quyết định, không chỉ bằng chức danh

### 7.1. Bảng phân công tham khảo

Bảng sau là một **mô hình minh họa** khi tổ chức có đủ bốn vai trò, không phải cấu trúc bắt buộc. Quyền quyết định thực tế cần được thống nhất với cơ chế quản trị của tổ chức; trong Scrum, cần giữ rõ trách nhiệm của PO với giá trị và Product Backlog.

| Chủ đề cần quyết định | Người thường dẫn dắt | Đầu vào không được bỏ qua |
| --- | --- | --- |
| Chọn phân khúc và vấn đề ưu tiên | PM | Nghiên cứu người dùng, chiến lược, dữ liệu, vận hành và giới hạn năng lực |
| Mục tiêu sản phẩm trong Scrum | PO, phối hợp chặt với PM nếu là hai người | Định hướng sản phẩm, người dùng, bên liên quan và Scrum Team |
| Thứ tự Product Backlog | PO | Mục tiêu sản phẩm, giá trị, rủi ro, phân tích BA và đánh giá kỹ thuật |
| Làm rõ quy tắc nghiệp vụ | BA điều phối phân tích | Người có thẩm quyền nghiệp vụ, người dùng, PO, kỹ thuật và kiểm thử |
| Cách thiết kế và xây giải pháp | Thiết kế và kỹ thuật theo chuyên môn | Vấn đề, mục tiêu, yêu cầu, dữ liệu và ràng buộc đã thống nhất |
| Kế hoạch phối hợp, rủi ro và phụ thuộc dự án | Project Manager | Năng lực thực tế của các đội, phạm vi, mốc, ngân sách và đối tác |
| Đánh giá giá trị sau ra mắt | PM, cùng PO và đội | Chỉ số kết quả, chất lượng, phản hồi người dùng và phân tích BA |

“Dẫn dắt” không đồng nghĩa với tự phê duyệt mọi thứ. Ví dụ, BA có thể dẫn dắt việc làm rõ quy tắc hoàn tiền, nhưng quy tắc kinh doanh phải được đúng người có thẩm quyền xác nhận. Project Manager có thể tổng hợp phương án tiến độ, nhưng không tự quyết định cắt một cam kết sản phẩm hoặc tăng ngân sách ngoài quyền hạn.

### 7.2. Thống nhất bốn điều trước khi bắt đầu

1. **Kết quả chung:** Đội đang tối ưu điều gì và không được đánh đổi điều gì?
2. **Quyền quyết định:** Ai quyết định, ai cần được tham vấn và ai xử lý khi có bất đồng vượt thẩm quyền?
3. **Nguồn thông tin chung:** Đâu là nơi thể hiện mục tiêu, backlog, quy tắc nghiệp vụ và các phụ thuộc hiện hành? Ai cập nhật khi quyết định thay đổi?
4. **Nhịp xem xét lại:** Khi nào xem xét bằng chứng mới và điều chỉnh? Sự kiện nào buộc phải bàn lại quyết định sớm hơn?

Không cần mọi vai trò cùng dự mọi cuộc họp. Cần đúng người tham gia trước thời điểm quyết định khó đảo ngược, và bảo đảm thay đổi quan trọng không chỉ nằm trong tin nhắn riêng.

### 7.3. Xử lý xung đột bằng các phương án có đánh đổi

Giả sử PM muốn phát hành sớm để kiểm chứng nhu cầu, BA còn phát hiện ngoại lệ và Project Manager cảnh báo mốc tích hợp sắp trễ. Cách giải quyết không phải là hỏi ai có chức danh cao hơn.

Có thể tổ chức trao đổi theo trình tự:

1. Nêu mục tiêu và rủi ro cụ thể, tách sự thật đã biết khỏi giả định.
2. Phân loại ngoại lệ nào bắt buộc phải xử lý trước, ngoại lệ nào có thể giới hạn bằng phạm vi hoặc cơ chế vận hành phù hợp.
3. Đề xuất các lựa chọn như giảm nhóm người dùng thử nghiệm, giảm loại dịch vụ được hỗ trợ hoặc dời mốc.
4. Với mỗi lựa chọn, nêu giá trị học được, chi phí, rủi ro và người cần phê duyệt.
5. Ghi quyết định, lý do, người chịu trách nhiệm và điều kiện xem xét lại.

Không dùng nhãn “bản tối thiểu” để bỏ qua bảo mật, chất lượng cốt lõi hoặc nghĩa vụ bắt buộc. Thu hẹp phạm vi là một đánh đổi có chủ đích; bỏ sót quy tắc quan trọng là thiếu kiểm soát.

## 8. Các mô hình tổ chức và dấu hiệu hiểu sai

### 8.1. Một người kiêm nhiều vai trò

Trong đội nhỏ, một người có thể vừa làm PM, vừa đảm nhận PO, phân tích nghiệp vụ và điều phối dự án. Điều này không tự động sai. Vấn đề xuất hiện khi không ai nhận ra các trách nhiệm đang cạnh tranh thời gian với nhau.

Nếu người đó dành cả tuần theo dõi tác vụ, không còn thời gian gặp người dùng hoặc đọc dữ liệu, sản phẩm có thể được giao đều nhưng mất định hướng. Ngược lại, chỉ nghiên cứu cơ hội mà không làm rõ backlog và phụ thuộc sẽ khiến đội khó thực hiện.

Cách xử lý là gọi tên các trách nhiệm còn thiếu, sắp xếp thời gian và bổ sung năng lực khi cần; không nhất thiết lập tức tạo thêm chức danh.

### 8.2. Có đủ chức danh nhưng vẫn thiếu trách nhiệm

| Dấu hiệu | Vấn đề có thể đang bị che giấu | Cách làm rõ |
| --- | --- | --- |
| PM và PO đưa hai thứ tự ưu tiên khác nhau | Mục tiêu chung và quyền quyết định chưa rõ | Thống nhất mục tiêu, một thứ tự backlog và cách xử lý thay đổi |
| BA chỉ chép yêu cầu đã được gọi là “chốt” | Không ai kiểm tra nhu cầu và giả định phía sau giải pháp | Cho phép truy vấn lý do, bằng chứng và quy tắc trước khi cam kết |
| Project Manager được yêu cầu bảo đảm ngày giao dù phạm vi thay đổi liên tục | Ràng buộc mâu thuẫn nhưng không có quyết định đánh đổi | Trình bày tác động và đưa các phương án cho đúng người quyết định |
| PO chỉ có quyền viết ticket, không có quyền sắp xếp backlog | Trách nhiệm và quyền hạn không đi cùng nhau | Xác định ai thực sự quyết định thứ tự và sửa cơ chế phân quyền |
| Không ai xem dữ liệu sau ra mắt | Đội đang quản lý đầu ra thay vì giá trị | Giao trách nhiệm đánh giá, lịch xem lại và tiêu chí điều chỉnh |

### 8.3. Cách nhận diện vai trò trong công việc thực tế

Khi đọc mô tả công việc hoặc tham gia một đội mới, đừng chỉ nhìn tiêu đề. Hãy tìm câu trả lời cho các câu hỏi:

- Người này chịu trách nhiệm cho kết quả nào và trong khoảng thời gian nào?
- Họ có quyền quyết định gì, hay chỉ chuẩn bị thông tin cho người khác?
- Họ làm việc với người dùng và số liệu sau ra mắt đến mức nào?
- Họ quản lý một sản phẩm liên tục, một backlog của Scrum Team hay một dự án có điểm kết thúc?
- Nếu hai ưu tiên xung đột, cơ chế ra quyết định là gì?

Một vị trí mang tên PO có thể bao gồm đầy đủ quản lý sản phẩm. Một vị trí mang tên PM có thể chủ yếu điều phối tiến độ. Tên gọi không đủ để kết luận về phạm vi, cấp bậc hoặc mức độ trưởng thành của tổ chức.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| PM tự hứa ngày giao với khách hàng rồi yêu cầu đội theo đúng mốc | Nhầm trách nhiệm về giá trị với quyền quyết định năng lực; tạo cam kết thiếu căn cứ, phải cắt chất lượng hoặc đổi phạm vi muộn | Sai: “Đã hứa nên bắt buộc giao đủ”. Đúng: PM làm rõ giá trị và phạm vi, Developers đánh giá tính khả thi, Project Manager tổng hợp phụ thuộc; trình phương án đánh đổi cho đúng người có thẩm quyền trước khi cam kết |
| PO chỉ viết ticket; PM và trưởng bộ phận cùng gửi hai danh sách ưu tiên trực tiếp cho đội | Trách nhiệm và quyền sắp xếp backlog bị tách rời; đội không biết mục tiêu nào chi phối và dễ đổi việc liên tục | Thống nhất một Product Backlog có thứ tự do PO chịu trách nhiệm; PM và bên liên quan cung cấp căn cứ. Ghi lý do khi thay đổi thứ tự thay vì giữ nhiều “đầu bảng” |
| BA chép “cần xuất Excel” mà không hỏi công việc nào cần hoàn thành | Coi giải pháp được yêu cầu là nhu cầu đã được chứng minh; có thể xây đúng nút nhưng không giải quyết đối soát | BA quan sát quy trình, hỏi ai dùng dữ liệu và quyết định gì, mô tả quy tắc và ngoại lệ. PM cùng đội so sánh màn hình đối soát với xuất tệp trước khi chọn đầu tư |
| Project Manager báo “đã phát hành” và coi đó là bằng chứng sản phẩm thành công | Đánh đồng kết quả thực hiện với kết quả người dùng; bỏ qua việc tỷ lệ hoàn tất không tăng hoặc lỗi tăng | Tách điều kiện bàn giao khỏi chỉ số sản phẩm; giao PM cùng đội xem số liệu sau ra mắt và PO cập nhật backlog theo kết quả |
| PO phân việc từng người và ép Developers nhận toàn bộ hạng mục mong muốn vào Sprint | Hiểu nhầm quyền sắp xếp Product Backlog thành quyền lập Sprint Backlog; làm suy yếu tự quản và dự báo khả thi | PO trao đổi mục tiêu, giá trị và thứ tự; Developers trao đổi với PO để chọn lượng công việc phù hợp và tự lập kế hoạch thực hiện |
| Một người kiêm cả bốn vai trò nhưng chỉ có thời gian theo dõi tiến độ | Không tính tải trách nhiệm; nghiên cứu, ngoại lệ hoặc đánh giá sau ra mắt bị bỏ trống dù chức danh vẫn đủ trên giấy | Liệt kê đầu ra bắt buộc theo vai trò, ước tính thời gian, giao phần điều phối có thể chia sẻ và hoãn việc ít tác động; nêu rõ việc chưa có chủ sở hữu thay vì giả định đã được bao phủ |

## Bài thực hành

Các tình huống thực hành sau là độc lập và dùng dữ liệu giả định; không gộp số liệu giữa các bài.

### Bài 1. Phân loại công việc và phát hiện khoảng trống

Một đội đang xây chức năng đăng ký gói dịch vụ. Có bốn tình huống độc lập:

1. Nhiều khách hàng yêu cầu thêm gói giá rẻ. Chưa có bằng chứng rằng giá là nguyên nhân chính khiến họ không đăng ký.
2. Người dùng đổi gói giữa kỳ, nhưng các bộ phận đang hiểu khác nhau về cách tính phần phí còn lại.
3. Đội dùng Scrum có nhiều yêu cầu quan trọng trong Product Backlog nhưng không rõ mục nào đứng trước.
4. Đợt phát hành phụ thuộc vào một đối tác thanh toán và việc huấn luyện đội hỗ trợ; cả hai chưa có người theo dõi chung.

Với mỗi tình huống, hãy nêu người nên dẫn dắt, những vai trò cần phối hợp và một đầu ra có thể giúp đội đi tiếp. Không chỉ trả lời bằng tên chức danh. Sau đó chỉ ra điều gì còn thiếu nếu một người phải đảm nhận cả bốn tình huống trong cùng tuần.

**Đầu ra:** Bảng bốn hàng gồm tình huống, vai trò dẫn dắt, người phối hợp và đầu ra; kèm hai biện pháp tránh bỏ trống trách nhiệm khi kiêm nhiệm.

### Bài 2. Ngoại lệ đổi gói chưa có quy tắc

**Đầu vào:** Với một sản phẩm khác, tài chính muốn áp dụng giá gói mới ngay khi người dùng đổi gói giữa kỳ; hỗ trợ khách hàng muốn áp dụng từ kỳ kế tiếp. Chưa có người có thẩm quyền xác nhận chính sách, hệ thống thanh toán chưa triển khai thay đổi và ngày ra mắt dự kiến còn ba ngày. Không có dữ kiện nào cho phép tự chọn công thức tính phí.

**Yêu cầu:** Lập bảng phân công bốn vai trò, liệt kê ba câu hỏi phải được xác nhận và đề xuất cách xử lý nếu hết hạn mà chính sách vẫn chưa được duyệt. **Đầu ra:** Bảng bốn hàng và một quyết định tạm thời có lý do; không tự điền chính sách chưa được xác nhận.

### Bài 3. Một mục tiêu nhưng ba yêu cầu cạnh tranh

**Đầu vào:** Đội dùng Scrum đặt mục tiêu giảm lỗi đăng nhập cho khách hàng hiện tại. Hạng mục A sửa lỗi đang chặn đăng nhập đã được xác minh; B thêm bảng phân tích để kiểm chứng nguyên nhân còn chưa rõ; C đổi màu màn hình theo đề nghị kinh doanh, chưa có bằng chứng giúp mục tiêu này. PM muốn B trước, bộ phận kinh doanh gửi C trực tiếp cho Developers, còn PO đang ưu tiên A. Kỹ thuật xác nhận A có thể xử lý độc lập với B.

**Yêu cầu:** Đề xuất một thứ tự Product Backlog có lý do theo dữ kiện hiện có; nêu ai chịu trách nhiệm quyết định thứ tự, ai cần tham vấn và cách phản hồi yêu cầu gửi thẳng vào Sprint. **Đầu ra:** Một danh sách thứ tự ba mục và một quy tắc thay đổi ưu tiên; không giả định chức danh cao hơn tự động thắng.

### Bài 4. Thiết kế phối hợp khi một người kiêm nhiệm

**Đầu vào:** Trong tuần tới, một người kiêm PM và PO chỉ có 16 giờ cho công việc sản phẩm và phối hợp. Năm gói việc độc lập gồm: xác nhận quy tắc hoàn tiền 4 giờ (điều kiện bắt buộc trước thử nghiệm), chuẩn bị backlog cùng Developers 4 giờ (cần trước Sprint Planning), phỏng vấn người bỏ dở 6 giờ (cần trước khi quyết định mở rộng), theo dõi tài liệu huấn luyện hỗ trợ 4 giờ (cần trước mở thử), làm đẹp bản trình bày lộ trình 4 giờ (không có hạn cam kết). BA có thể chủ trì toàn bộ gói xác nhận quy tắc và trình người có thẩm quyền phê duyệt; điều phối viên có thể nhận toàn bộ việc theo dõi huấn luyện. Giả định việc giao hai gói này đã tính cả trao đổi bàn giao trong ước lượng, không phát sinh thêm giờ cho người kiêm nhiệm.

**Yêu cầu:** Phân bổ người phụ trách, tính giờ còn lại và nêu điều kiện ra mắt, người quyết định backlog, người quyết định chính sách hoàn tiền và người đánh giá kết quả thử nghiệm. **Đầu ra:** Kế hoạch không vượt 16 giờ, một việc nên hoãn với lý do, cùng ba điều kiện xem lại kế hoạch. Không chuyển trách nhiệm PO về thứ tự backlog cho người điều phối.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.**

| Tình huống | Vai trò dẫn dắt | Phối hợp | Đầu ra và lý do |
| --- | --- | --- | --- |
| 1. Yêu cầu gói giá rẻ | PM | Nghiên cứu, dữ liệu, kinh doanh và BA nếu quy trình đăng ký có nhiều bước | Mô tả vấn đề với giả thuyết cạnh tranh và kế hoạch kiểm chứng; chưa quyết xây gói mới vì chưa chứng minh giá là nguyên nhân |
| 2. Đổi gói giữa kỳ | BA | Người có thẩm quyền tài chính/nghiệp vụ, PO, kỹ thuật và kiểm thử | Bảng quy tắc theo trường hợp, ví dụ và tiêu chí chấp nhận đã xác nhận; cần thống nhất cách hiểu trước triển khai |
| 3. Chưa rõ thứ tự backlog | PO | PM nếu có, BA và kỹ thuật | Một thứ tự rõ ràng kèm lý do và thông tin còn thiếu; không bỏ phiếu để mọi yêu cầu đều đứng đầu |
| 4. Phụ thuộc ra mắt thiếu đầu mối | Project Manager hoặc người được giao điều phối | Đối tác, kỹ thuật, vận hành, hỗ trợ và PM/PO | Kế hoạch phụ thuộc có chủ sở hữu, điều kiện sẵn sàng, mốc kiểm tra và phương án khi trễ; tránh mỗi bên chỉ xong phần riêng |

Nếu một người kiêm cả bốn, cần ưu tiên theo tác động và mức khẩn cấp, ủy quyền phần có thể chia sẻ, đồng thời làm rõ quyền hạn. Hai biện pháp cụ thể là giao đầu mối theo dõi phụ thuộc và dành lịch riêng cho kiểm chứng nhu cầu; không mặc định một người vừa nghiên cứu sâu, vừa chốt mọi quy tắc, vừa chuẩn bị backlog, vừa điều phối ra mắt mà không đánh đổi.

**Bài 2.**

| Vai trò | Việc cần làm và ranh giới quyết định |
| --- | --- |
| PM | Đánh giá tác động đến người dùng, đề xuất phạm vi thử và đánh đổi về giá trị; không tự chọn chính sách tính phí chưa được duyệt |
| BA | Chủ trì làm rõ chính sách với tài chính, hỗ trợ, PO và kỹ thuật; trình người có thẩm quyền nghiệp vụ/tài chính xác nhận |
| PO | Làm rõ và sắp xếp lại Product Backlog khi biết quy tắc hoặc điều kiện chặn; không coi chính sách còn tranh luận là yêu cầu sẵn sàng |
| Project Manager | Nêu tác động tới mốc, điều phối các đầu mối và phương án; không tự đổi cam kết hợp đồng ngoài thẩm quyền |

Ba câu hỏi tối thiểu: chính sách có hiệu lực ở thời điểm nào, số tiền kỳ hiện tại được xử lý ra sao, và trường hợp đã bị tính phí theo chính sách cũ được giải quyết thế nào? Nếu chưa được duyệt, tạm không phát hành luồng đổi gói bị ảnh hưởng; đề xuất thu hẹp phạm vi hoặc đổi mốc cho đúng người quyết định. Tự chọn một công thức để kịp hạn sẽ biến bất đồng chưa giải quyết thành rủi ro tính phí thật.

**Bài 3.** Một thứ tự hợp lý là A → B → C: A giải quyết lỗi đã xác minh đang cản mục tiêu, B hỗ trợ học về phần chưa rõ, C chưa có bằng chứng liên quan. PO chịu trách nhiệm thứ tự Product Backlog sau khi tham vấn PM, kỹ thuật, dữ liệu và kinh doanh; PM cần trình lý do nếu muốn đổi A và B. Yêu cầu gửi thẳng không tự trở thành công việc Sprint: đưa vào trao đổi với PO; nếu đang trong Sprint, PO và Developers xem xét thay đổi phạm vi theo điều đã học mà không làm nguy hại Sprint Goal. Thứ tự có thể đổi khi xuất hiện bằng chứng mới, nhưng lý do và tác động phải được làm rõ; không áp đặt bằng cấp bậc.

**Bài 4.** Giao BA chủ trì gói quy tắc 4 giờ, người có thẩm quyền duyệt chính sách; giao điều phối viên theo dõi huấn luyện 4 giờ. Người kiêm PM/PO giữ chuẩn bị backlog 4 giờ và phỏng vấn 6 giờ, tổng 10 giờ, còn 6/16 giờ dự phòng. Hoãn bản trình bày 4 giờ vì không có hạn cam kết và ít ảnh hưởng đến an toàn/lợi ích thử nghiệm hơn; dự phòng là lựa chọn có chủ đích, không cần lấp đầy mọi giờ. Người kiêm nhiệm vẫn chịu trách nhiệm PO về thứ tự Product Backlog và cùng đội đánh giá giá trị dưới vai trò PM. Chỉ mở thử khi quy tắc đã duyệt, luồng được kiểm tra và hỗ trợ sẵn sàng. Ba điều kiện xem lại là quy tắc chưa được duyệt đúng điểm kiểm tra, huấn luyện bị chậm, hoặc phỏng vấn cho thấy giả thuyết giá trị không còn phù hợp. Kế hoạch này giảm tải công việc chứ không chuyển ngầm quyền quyết định cho người nhận bàn giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “giao đúng hạn” chưa đủ chứng minh sản phẩm tạo giá trị? Nêu một chỉ số nên kiểm tra thêm.
2. PM và PO có nhất thiết là hai người và hai cấp bậc khác nhau không? Cần làm rõ điều gì nếu tách hai người?
3. PO nhờ BA mô tả hạng mục backlog có làm BA chịu trách nhiệm thay PO về thứ tự Product Backlog không? Vì sao?
4. Ai lập Sprint Backlog trong Scrum, và khác gì với trách nhiệm sắp xếp Product Backlog?
5. Vì sao BA không nên xem yêu cầu “thêm nút xuất Excel” là mô tả đầy đủ của nhu cầu?
6. Khi tỷ lệ hoàn tất tăng nhưng đặt trùng cũng tăng, bốn vai trò cần phối hợp ra sao trước khi mở rộng?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự kiểm tra</summary>

1. Đúng hạn mô tả kết quả thực hiện, không chứng minh người dùng hoàn thành việc tốt hơn. Có thể kiểm tra tỷ lệ đặt lịch hoàn tất trong đúng phân khúc, kèm lỗi đặt trùng để không đánh đổi chất lượng lấy số hoàn tất.
2. Không. Một người có thể kiêm PM và PO; hai trách nhiệm không mặc định tạo hai cấp bậc. Khi tách hai người, cần thống nhất mục tiêu, quyền quyết định và một thứ tự Product Backlog để tránh ưu tiên cạnh tranh.
3. Không. BA có thể hỗ trợ phân tích và mô tả, nhưng PO vẫn chịu trách nhiệm quản lý Product Backlog hiệu quả, gồm thứ tự. Giao việc thực hiện không đồng nghĩa chuyển trách nhiệm cuối cùng của PO.
4. Developers lập Sprint Backlog và tự quản cách thực hiện. PO chịu trách nhiệm sắp xếp Product Backlog; thứ tự đó là đầu vào để Developers trao đổi cùng PO và chọn việc cho Sprint, không phải mệnh lệnh phân công tác vụ.
5. Đó mới là một giải pháp được đề nghị, chưa mô tả ai cần dữ liệu, quyết định gì và vướng ở quy trình nào. Phân tích nhu cầu cùng quy tắc có thể chỉ ra rằng cải thiện màn hình đối soát phù hợp hơn xuất tệp.
6. Chưa được kết luận thành công hoặc tiếp tục mở rộng chỉ vì một chỉ số tốt. PM cùng đội đánh giá đánh đổi giá trị; BA và kỹ thuật phân tích ngoại lệ, PO sắp xếp xử lý trong backlog, Project Manager điều phối phụ thuộc khắc phục. Với quy tắc ca mẫu, tạm dừng mở rộng khi có lỗi đặt trùng đã xác minh, rồi kiểm tra lại điều kiện chất lượng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi rõ PM trong tài liệu là Product Manager, tránh nhầm với Project Manager.
- [ ] Mỗi vấn đề ưu tiên có phân khúc, bằng chứng hiện có và giả thuyết chưa kiểm chứng được tách riêng.
- [ ] Ghi nhận một mục tiêu sản phẩm chung; không có hai danh sách ưu tiên chỉ đạo đội song song.
- [ ] Xác định PO chịu trách nhiệm thứ tự Product Backlog và Developers lập Sprint Backlog khi đội dùng Scrum.
- [ ] Mỗi quy tắc nghiệp vụ quan trọng có người có thẩm quyền xác nhận, không mặc định BA tự phê duyệt chính sách.
- [ ] Tiêu chí chấp nhận bao gồm luồng thường, hết chỗ và phản hồi chưa rõ kết quả; chỉ ghi thành công khi đủ điều kiện.
- [ ] Kế hoạch phụ thuộc ra mắt có chủ sở hữu, bằng chứng sẵn sàng và phương án khi đối tác trễ.
- [ ] Mỗi chỉ số kết quả và chỉ số bảo vệ có mẫu số, phân khúc, kỳ đo và cách loại sự kiện lặp rõ ràng.
- [ ] Khi một người kiêm nhiệm, đã tính tải công việc, chỉ ra việc hoãn/giao lại và giữ rõ quyền quyết định.
- [ ] Có người dẫn dắt đánh giá sau ra mắt, thời điểm xem lại và điều kiện dừng mở rộng hoặc điều chỉnh backlog.

## Kết luận

Product Manager tập trung vào hướng đi và giá trị sản phẩm. Product Owner có trách nhiệm tối đa hóa giá trị và quản lý Product Backlog trong Scrum. Project Manager tổ chức việc thực hiện để đạt mục tiêu dự án trong các ràng buộc. Business Analyst làm rõ nhu cầu, quy tắc và tác động của thay đổi.

Bốn vai trò có phần giao nhau, nhưng không thay thế hoàn toàn cho nhau. Một đội phối hợp tốt khi có mục tiêu chung, quyền quyết định rõ, bằng chứng được chia sẻ và trách nhiệm theo dõi kết quả sau ra mắt. Khi đó, hiểu vấn đề, ưu tiên tính năng, lập lộ trình, tổ chức ra mắt và dùng số liệu để điều chỉnh trở thành một chuỗi công việc liên kết, thay vì bốn bộ phận chuyển tài liệu cho nhau.

## Tài liệu tham khảo

1. [Scrum Guides — The 2020 Scrum Guide](https://scrumguides.org/scrum-guide.html)
   Tra cứu các mục Product Owner, Developers, Product Backlog và Sprint Backlog để phân biệt trách nhiệm trong Scrum.
2. [Project Management Institute — What Is a Project Manager?](https://www.pmi.org/about/what-is-a-project-manager)
   Tra cứu vai trò điều phối mục tiêu, kế hoạch, công việc và rủi ro dự án; đối chiếu với trách nhiệm về giá trị sản phẩm.
3. [International Institute of Business Analysis — What Is Business Analysis?](https://www.iiba.org/professional-development/career-centre/what-is-business-analysis/)
   Tra cứu phân tích nhu cầu, đề xuất giải pháp và tạo giá trị qua thay đổi; tránh thu hẹp BA thành người ghi chép yêu cầu.
4. [Atlassian — Product Manager: Role and Best Practices](https://www.atlassian.com/agile/product-management/product-manager)
   Tra cứu hướng dẫn thực hành về trách nhiệm PM và quan hệ với PO; đây là góc nhìn nghề nghiệp của nhà cung cấp, không phải quy định bắt buộc về cơ cấu tổ chức.
