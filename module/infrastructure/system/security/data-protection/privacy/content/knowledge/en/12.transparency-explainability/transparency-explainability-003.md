# Giải thích quyết định tự động

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **quyết định tự động** với việc chỉ dùng công cụ để **hỗ trợ con người ra quyết định**, cũng như phân biệt quy tắc cố định, mô hình dự đoán và hệ thống tạo sinh.
2. Mô tả chuỗi dữ liệu, quy tắc/mô hình, ngưỡng, kiểm soát và hành động tạo ra một quyết định có ảnh hưởng tới cá nhân.
3. Thiết kế một **lời giải thích dễ hiểu, đúng với trường hợp cụ thể**: điều gì đã xảy ra, yếu tố nào có liên quan, điều gì còn bất định và cá nhân có thể làm gì tiếp theo.
4. Hiểu giới hạn của các phương pháp giải thích mô hình, nhất là việc nhầm tương quan với nguyên nhân, nhầm độ quan trọng của đặc trưng với lời giải thích đầy đủ hoặc dùng một bản tóm tắt do AI tạo ra mà chưa kiểm chứng.
5. Thiết lập khả năng **kiểm tra, sửa dữ liệu, khiếu nại và được con người xem xét có ý nghĩa** trong những trường hợp cần thiết.
6. Gắn minh bạch và giải thích với **Privacy by Design**, tối thiểu hóa dữ liệu, giới hạn mục đích, quyền chủ thể dữ liệu, nhật ký kiểm toán, thời hạn lưu và đánh giá tác động quyền riêng tư.

> **Thông điệp chính:** Một thông báo “hệ thống đã quyết định” không phải là lời giải thích. Tổ chức cần hiểu **quy trình nào đã tạo kết quả, dữ liệu nào được sử dụng, giới hạn/khả năng sai ở đâu và cách cá nhân có thể kiểm tra hoặc phản hồi**. Mức độ chi tiết, hình thức giải thích và các quyền bắt buộc phụ thuộc vào loại quyết định, tác động và quy định áp dụng.

**Lưu ý về pháp luật:** Các khái niệm như *automated decision-making*, *profiling*, *human intervention* và quyền liên quan được quy định khác nhau giữa các quốc gia và lĩnh vực. Ví dụ, GDPR của Liên minh châu Âu có những quy định riêng liên quan đến quyết định chỉ dựa trên xử lý tự động với hậu quả pháp lý hoặc ảnh hưởng đáng kể tương tự, nhưng **không thể suy ra mọi quyết định có thuật toán đều chịu cùng một cơ chế, hoặc mọi cá nhân ở mọi nơi có một quyền giải thích giống hệt nhau**. Bài học trình bày phương pháp thiết kế và kiểm soát; khi triển khai phải xác định luật, ngoại lệ và nghĩa vụ thực tế.

## 2. Quyết định tự động là gì?

### 2.1. Từ dữ liệu đầu vào đến một kết quả có hiệu lực

**Quyết định tự động** là kết quả mà một hệ thống tạo ra và áp dụng thông qua quy tắc hoặc công nghệ xử lý dữ liệu, có thể không cần con người trực tiếp xem xét từng trường hợp.

Ví dụ:

- Một hệ thống tự động **không cấp chứng chỉ** khi chưa hoàn thành đủ yêu cầu khóa học.
- Một bộ lọc giao dịch **tạm giữ đơn** để xác minh bổ sung khi phát hiện tín hiệu bất thường.
- Một nền tảng tự động **đưa hồ sơ vào hàng chờ** hỗ trợ dựa trên điểm dự đoán.
- Một hệ thống tự động **phân hạng ưu tiên** hoặc đề xuất các lựa chọn cho từng người.
- Một quy trình tự động **từ chối đăng ký dịch vụ** nếu một điều kiện bắt buộc không được đáp ứng.

Không phải mọi kết quả tự động đều có tác động như nhau. Hiển thị gợi ý bài đọc và từ chối cơ hội tuyển dụng đều có thể dùng thuật toán, nhưng rủi ro, nhu cầu giải thích và cơ chế kiểm tra khác biệt đáng kể.

### 2.2. Những dạng xử lý cần phân biệt

| Hình thức | Diễn giải | Ví dụ | Câu hỏi cần đặt ra |
| --- | --- | --- | --- |
| **Tự động hóa quy tắc** | Quyết định theo điều kiện định sẵn | Chưa nộp bài cuối nên chưa cấp chứng chỉ | Quy tắc nào áp dụng, dữ liệu nào được kiểm tra, có ngoại lệ không? |
| **Mô hình dự đoán** | Ước tính xác suất, điểm số hoặc nhóm | Điểm dự đoán khả năng cần hỗ trợ | Mô hình đáng tin cậy tới đâu, kết quả có phải sự thật không? |
| **Phân loại/lập hồ sơ** | Gắn nhãn cá nhân dựa vào dữ liệu | Nhóm người dùng “hoạt động ít” | Nhãn có sai, gây kỳ thị hoặc bị dùng cho mục đích mới không? |
| **Hệ thống gợi ý/xếp hạng** | Sắp xếp nội dung, ưu tiên hoặc cơ hội | Xếp hạng hồ sơ ứng viên cho người tuyển dụng | Xếp hạng có dẫn đến quyết định cuối cùng trên thực tế không? |
| **Hỗ trợ quyết định** | Công cụ cung cấp thông tin để người có trách nhiệm quyết định | Cảnh báo gian lận cho chuyên viên | Người đó có xem xét độc lập hay chỉ nhấn xác nhận? |
| **Quyết định hoàn toàn tự động** | Hệ thống tự đưa ra và áp dụng kết quả trong quy trình | Đơn bị từ chối tự động theo ngưỡng | Có con người can thiệp thực chất trước kết quả không, tác động là gì? |

Một mô hình AI có thể chỉ cung cấp **đầu vào** cho con người, trong khi một bộ quy tắc đơn giản có thể đưa ra **quyết định cuối cùng**. Vì thế, không thể dựa vào tên công nghệ để kết luận mức tự động hóa hoặc nghĩa vụ giải thích.

### 2.3. “Có con người trong quy trình” chưa chắc đã là xem xét có ý nghĩa

Nếu hệ thống tạo điểm và nhân viên chỉ nhấn “Duyệt” trong vài giây mà không có thông tin, thẩm quyền hoặc cơ hội thay đổi kết quả, sự tham gia đó có thể chỉ mang tính hình thức.

Để đánh giá vai trò con người, cần hỏi:

1. Người xem có hiểu logic/giới hạn đủ để kiểm tra trường hợp không?
2. Họ có truy cập được bằng chứng liên quan, không chỉ nhìn thấy điểm số?
3. Họ có thẩm quyền **không đồng ý** với gợi ý của hệ thống?
4. Họ có đủ thời gian, năng lực và hướng dẫn để xem xét?
5. Có dấu vết về lý do quyết định độc lập và trường hợp họ đã thay đổi kết quả không?

**Bản chất thực tế của quy trình** quan trọng hơn việc trên sơ đồ có một hộp ghi “Human review”.

## 3. Minh bạch, giải thích và khả năng kiểm chứng khác nhau thế nào?

Ba mục tiêu có liên hệ nhưng không đồng nhất:

- **Minh bạch (transparency):** Người có dữ liệu biết việc xử lý/ra quyết định đang hoặc có thể diễn ra, mục đích là gì và có những hệ quả, quyền hoặc lựa chọn nào.
- **Khả năng giải thích (explainability):** Có thể trình bày các yếu tố và cơ chế liên quan để hiểu tại sao một kết quả cụ thể được tạo ra ở mức phù hợp.
- **Khả năng kiểm chứng và phản hồi (contestability/accountability):** Có dữ liệu, người chịu trách nhiệm và thủ tục để kiểm tra sai sót, sửa dữ liệu, xem xét khiếu nại và điều chỉnh kết quả khi thích hợp.

Ví dụ, trang chính sách ghi “chúng tôi dùng AI để hỗ trợ phát hiện gian lận” mới chỉ cung cấp một phần minh bạch tổng quát. Khi giao dịch bị giữ, người dùng thường cần biết **trạng thái giao dịch, yêu cầu xác minh có thể thực hiện và kênh yêu cầu hỗ trợ**. Đội kiểm soát nội bộ lại cần thêm thông tin về tín hiệu, ngưỡng, phiên bản và quyền truy cập để thẩm định quyết định.

### 3.1. Giải thích không nhất thiết là công bố toàn bộ mã nguồn

Một cá nhân cần hiểu quyết định có ảnh hưởng đến họ, nhưng không phải mọi mục đích đều cần xem mã nguồn, trọng số của mô hình, dữ liệu của người khác hoặc thông tin có thể giúp vượt qua một biện pháp an toàn.

Một thiết kế tốt tách các mức giải thích: **lời giải thích phù hợp người dùng**, **bằng chứng đủ cho bộ phận xem xét** và **chi tiết kỹ thuật/kiểm toán dành cho người có thẩm quyền**. Sự hạn chế tiết lộ cần được cân bằng với yêu cầu minh bạch và quyền theo luật áp dụng; không nên dùng cụm từ “bí mật thuật toán” để từ chối mọi thông tin có thể giải thích an toàn.

### 3.2. Giải thích không thay cho việc ra quyết định đúng

Một hệ thống có thể giải thích rành mạch rằng “đã từ chối do số ngày hoạt động thấp” nhưng quy tắc đó **không phù hợp mục đích hoặc thiếu công bằng**. Giải thích là điều kiện để người dùng hiểu và phản hồi; nó không tự chứng minh một quyết định là hợp pháp, công bằng hoặc chính xác.

## 4. Tại sao phải giải thích quyết định tự động?

### 4.1. Quyền riêng tư và quyền tự quyết

Khi một hệ thống thu thập dữ liệu, lập hồ sơ và quyết định về người dùng mà họ không biết, cá nhân khó kiểm soát thông tin được dùng để đánh giá mình. Một lời giải thích rõ ràng giúp họ hiểu **phạm vi xử lý và hậu quả** để đưa ra lựa chọn có ý nghĩa khi quyền đó áp dụng.

### 4.2. Phát hiện dữ liệu sai hoặc lỗi thời

Một học viên bị đánh dấu “chưa hoàn thành” vì một sự kiện nộp bài chưa đồng bộ. Nếu hệ thống chỉ hiển thị “không đủ điều kiện”, học viên khó biết mình cần làm gì. Nếu hệ thống cho biết **bài nào chưa được ghi nhận**, họ có thể kiểm tra và yêu cầu chỉnh sửa.

### 4.3. Kiểm soát sai lệch của mô hình

Điểm dự đoán có thể bị ảnh hưởng bởi dữ liệu thiếu, thay đổi phân bố người dùng, dấu hiệu đại diện gián tiếp cho đặc điểm nhạy cảm hoặc lựa chọn ngưỡng không phù hợp. Giải thích, kiểm thử và giám sát giúp phát hiện các vấn đề đó.

### 4.4. Trách nhiệm giải trình của tổ chức

Khi người dùng phản đối hoặc cơ quan/đơn vị kiểm toán cần làm rõ một quyết định, đội vận hành phải biết **phiên bản quy tắc/mô hình, dữ liệu tại thời điểm quyết định, người chịu trách nhiệm, kết quả kiểm tra và cách xử lý sai sót**. Nếu chỉ lưu điểm cuối cùng mà không có nguồn gốc, việc điều tra có thể bất khả thi.

### 4.5. Niềm tin và khả năng sử dụng dịch vụ

Lời giải thích đúng trọng tâm giảm nhầm lẫn, giúp cá nhân có bước tiếp theo cụ thể và tránh suy đoán rằng hệ thống đang “đánh giá con người” một cách bí mật. Tuy nhiên, không nên đánh đổi điều đó bằng cách tiết lộ dữ liệu của người khác hoặc tạo ra hồ sơ cá nhân quá chi tiết để giải thích.

## 5. Chuỗi hình thành một quyết định cần được lập bản đồ

Một quyết định tự động không chỉ là mô hình. Nó gồm nhiều bước kỹ thuật và nghiệp vụ:

```mermaid
flowchart TD
    A["Mục đích và chính sách nghiệp vụ"] --> B["Dữ liệu nguồn và điều kiện xử lý"]
    B --> C["Làm sạch / chuẩn hóa / kết hợp"]
    C --> D["Quy tắc, mô hình hoặc điểm số"]
    A --> E["Ngưỡng, điều kiện và ngoại lệ"]
    D --> F["Cơ chế ra quyết định"]
    E --> F
    F --> G["Hành động đối với cá nhân"]
    F --> H["Lý do, phiên bản và bằng chứng cần thiết"]
    G --> I["Thông báo / giải thích phù hợp"]
    H --> I
    I --> J["Sửa dữ liệu, phản hồi hoặc xem xét"]
    J --> K["Kiểm tra và cập nhật kết quả khi phù hợp"]
```

**Giải thích cần phản ánh toàn chuỗi.** Có thể mô hình cho điểm chính xác nhưng dữ liệu đầu vào sai, ngưỡng đặt không phù hợp hoặc một quy tắc hậu xử lý đã quyết định kết quả. Nếu chỉ đưa ra “độ quan trọng đặc trưng của mô hình”, người dùng có thể hiểu sai lý do quyết định cuối cùng.

### 5.1. Cần tách ba câu hỏi

| Câu hỏi | Ví dụ với cấp chứng chỉ | Loại bằng chứng cần |
| --- | --- | --- |
| **Dữ liệu đầu vào nói gì?** | Bài cuối được ghi là chưa nộp | Bản ghi nộp bài và mốc đồng bộ |
| **Quy tắc/mô hình tính gì?** | Phải nộp mọi bài bắt buộc | Phiên bản quy tắc và danh sách yêu cầu |
| **Hệ thống đã làm gì?** | Chưa cấp chứng chỉ, cho phép kiểm tra lại | Log quyết định, thông báo và cơ chế xem xét |

Ba tầng này giúp xác định lỗi nằm ở **dữ liệu**, **quy tắc**, **cách áp dụng** hay **thông báo**.

## 6. Khi nào cần cân nhắc cung cấp lời giải thích?

### 6.1. Trước khi sử dụng hệ thống

Ở giai đoạn thiết kế và thông báo, nên đánh giá cần cung cấp cho cá nhân thông tin gì về:

- Sự tồn tại của xử lý tự động hoặc lập hồ sơ trong phạm vi liên quan.
- Mục đích, nhóm dữ liệu chính, loại kết quả và hậu quả có thể xảy ra.
- Vai trò của hệ thống và của con người trong quyết định.
- Những quyền hoặc lựa chọn được áp dụng, cách liên hệ và yêu cầu xem xét.
- Các bên nhận và thời hạn xử lý ở mức được yêu cầu.

**Đừng đợi đến khi có người bị từ chối** mới xác định hệ thống sẽ giải thích thế nào.

### 6.2. Ngay khi có quyết định ảnh hưởng tới cá nhân

Cần xác định mức thông tin tương xứng với kết quả. Một quyết định đơn giản có thể giải thích bằng điều kiện cụ thể; kết quả có tác động lớn thường đòi thông tin rõ hơn và kênh kiểm tra hiệu quả.

Ví dụ:

- “Chứng chỉ chưa được cấp vì hệ thống chưa ghi nhận bài thực hành số 4” hữu ích hơn “Không đạt”.
- “Đơn đang chờ xác minh; vui lòng kiểm tra thông tin thanh toán và liên hệ bộ phận hỗ trợ” hữu ích hơn “Lỗi 403” nếu chính sách an toàn chỉ cho phép nói ở mức đó.
- “Yêu cầu của bạn chưa thể hoàn tất vì tài liệu bắt buộc bị thiếu” hữu ích hơn “AI không chấp thuận”.

### 6.3. Khi cá nhân đặt câu hỏi hoặc khiếu nại

Hệ thống cần hỗ trợ tra cứu quyết định liên quan, xác minh người yêu cầu và phân tích căn cứ dữ liệu/quy tắc tại thời điểm xử lý. Việc trả lời phải đúng nội dung và các quyền theo pháp luật áp dụng; không nên giả định mọi yêu cầu đều buộc cung cấp mô hình hoặc dữ liệu người khác.

### 6.4. Khi quyết định hoặc mô hình thay đổi

Nếu tổ chức thay quy tắc, dữ liệu nguồn, ngưỡng, mô hình, nhà cung cấp hoặc mục đích, cần rà soát lại **nội dung giải thích và các quyền/kiểm soát**. Một lời giải thích của phiên bản cũ có thể trở nên sai dù giao diện vẫn hiển thị như trước.

## 7. Đánh giá tác động để xác định mức độ giải thích phù hợp

Không nên thiết kế cùng một màn hình và quy trình khiếu nại cho mọi kết quả tự động.

| Loại kết quả | Tác động thường gặp | Trọng tâm giải thích |
| --- | --- | --- |
| Gợi ý bài đọc không ràng buộc | Người dùng chọn hoặc bỏ qua | Vì sao được gợi ý, cách chỉnh sở thích |
| Sắp xếp nội dung | Ảnh hưởng khả năng nhìn thấy thông tin | Tín hiệu chính, cách kiểm soát cá nhân hóa |
| Nhắc nộp bài | Nhắc việc, có thể dễ sửa | Trạng thái đã ghi nhận và cách cập nhật |
| Chưa cấp chứng chỉ | Có thể ảnh hưởng học tập/cơ hội | Tiêu chí, dữ liệu thiếu, thủ tục kiểm tra lại |
| Tạm giữ một giao dịch | Ảnh hưởng sử dụng tài khoản, có yếu tố an toàn | Trạng thái, hướng xác minh, hỗ trợ, giới hạn tiết lộ an toàn |
| Từ chối tuyển dụng hoặc dịch vụ thiết yếu | Có thể ảnh hưởng đáng kể tới quyền/cơ hội | Quy trình, yếu tố có liên quan, điều kiện pháp lý, phản hồi/xem xét thực chất |
| Phân loại nguy cơ trong y tế/giáo dục | Có thể ảnh hưởng an toàn và cách đối xử | Bằng chứng và giới hạn, vai trò chuyên môn, chống tự động hóa quá mức |

**Tác động thực tế mới là điểm xuất phát.** Một quy tắc `if/else` có thể tạo hậu quả lớn; một mạng nơ-ron có thể chỉ dùng để gợi ý tài liệu tham khảo. Rủi ro không phụ thuộc duy nhất vào độ phức tạp thuật toán.

## 8. Một lời giải thích cho cá nhân nên có gì?

Một lời giải thích phù hợp thường tổ chức theo những câu hỏi mà người dùng quan tâm.

### 8.1. Điều gì đã xảy ra?

Nêu rõ **kết quả, phạm vi áp dụng và thời điểm**. Ví dụ: “Chứng chỉ khóa A chưa được cấp vào ngày X”, thay vì “Hồ sơ của bạn không đạt”. Tránh mô tả có thể bị hiểu thành đánh giá toàn diện con người.

### 8.2. Vì sao lại có kết quả đó?

Giải thích những tiêu chí và dữ liệu **thật sự liên quan** đến quyết định cụ thể. Với quy tắc đơn giản, nêu điều kiện chưa đáp ứng. Với mô hình, nên phân biệt **tín hiệu được dùng** với **độ tin cậy của phép suy luận** và vai trò của ngưỡng/quy định nghiệp vụ.

Không dùng nguyên nhân giả định chỉ để câu trả lời nghe thuyết phục. Nếu hệ thống chưa xác định được yếu tố nào thực sự ảnh hưởng, cần thừa nhận giới hạn và chuyển để rà soát, thay vì tự bịa một lời giải thích.

### 8.3. Dữ liệu có thể sai ở đâu?

Nếu quyết định dựa trên **thông tin cụ thể có thể kiểm tra** như ngày nộp bài, tình trạng thanh toán, giấy tờ đã nhận hoặc địa chỉ xác minh, nên cung cấp cách kiểm tra, đối chiếu, cập nhật khi phù hợp.

Không tiết lộ dữ liệu của bên thứ ba hoặc những tín hiệu bảo mật bí mật không cần thiết để sửa một sai sót.

### 8.4. Người dùng có thể làm gì?

Một thông báo hữu ích có **hành động tiếp theo**:

- Kiểm tra hoặc cập nhật thông tin nguồn.
- Bổ sung tài liệu còn thiếu.
- Yêu cầu người có trách nhiệm xem xét lại khi quyền/quy trình áp dụng.
- Gửi phản hồi hoặc khiếu nại qua kênh rõ ràng.
- Tìm thông tin về cách dữ liệu được xử lý và các quyền liên quan.

Thông báo không nên nói “liên hệ hỗ trợ” nếu kênh hỗ trợ thực tế không thể xem, giải thích hoặc điều chỉnh quyết định.

### 8.5. Mẫu cấu trúc

> **Kết quả:** Yêu cầu cấp chứng chỉ khóa A chưa được hoàn tất.
>
> **Yếu tố được sử dụng:** Quy tắc hiện tại yêu cầu hoàn thành bài thực hành bắt buộc. Hệ thống chưa ghi nhận bài số 4.
>
> **Điều bạn có thể kiểm tra:** Mở trang tiến độ và đối chiếu trạng thái bài số 4. Nếu bạn đã nộp, hãy gửi yêu cầu kiểm tra bản ghi nộp bài.
>
> **Cách yêu cầu xem xét:** Sử dụng mục “Yêu cầu kiểm tra kết quả” để bộ phận phụ trách xác minh và điều chỉnh nếu phát hiện lỗi.

Đây là ví dụ về quy tắc minh bạch, không phải mẫu pháp lý áp dụng cho mọi quyết định. Mục đích là nói điều **thực sự đã dẫn tới kết quả**, không gán thêm tính cách hay phẩm chất cho học viên.

## 9. Ba tầng giải thích cho ba đối tượng khác nhau

### 9.1. Tầng người dùng

Ngôn ngữ giản dị, nội dung phù hợp người nhận, tránh số liệu khó hiểu và thuật ngữ kỹ thuật không cần. Thông báo nên cho biết kết quả, yếu tố chính, giới hạn đáng chú ý, dữ liệu có thể sửa và kênh phản hồi.

### 9.2. Tầng người xem xét nghiệp vụ

Cần thông tin đủ để **đánh giá độc lập**:

- Dữ liệu liên quan và nguồn/độ tin cậy.
- Quy tắc/ngưỡng hoặc đầu ra mô hình, thời điểm.
- Những điều kiện, ngoại lệ và chính sách đã áp dụng.
- Lịch sử xử lý và thay đổi đã diễn ra.
- Biện pháp cho phép sửa dữ liệu, tính lại hoặc thay đổi kết quả theo thẩm quyền.

Không nên giao cho chuyên viên một điểm số duy nhất và yêu cầu họ “xem xét thủ công”.

### 9.3. Tầng kỹ thuật, kiểm toán và quản trị

Có thể cần phiên bản mô hình, cấu hình, tập đặc trưng, biến đổi dữ liệu, đánh giá sai số, nhật ký quyết định, biện pháp chống sửa, hồ sơ kiểm thử và phân quyền. Chi tiết phải được kiểm soát truy cập, giới hạn mục đích và lưu theo nhu cầu thích hợp.

**Không phải tất cả dữ liệu kỹ thuật đều phải xuất hiện trong lời giải thích gửi cho từng người.** Ngược lại, đội kỹ thuật cũng không nên chỉ có bản tóm tắt thân thiện mà không thể kiểm tra tính đúng đắn.

## 10. Giải thích quy tắc rõ ràng và giải thích mô hình dự đoán

### 10.1. Quy tắc xác định

Với một quy tắc như “cấp chứng chỉ khi các bài bắt buộc đã hoàn tất”, có thể ghi **điều kiện nào không thỏa** và nguồn thông tin được dùng. Điều này thường dễ kiểm tra hơn so với một mô hình dự đoán phức tạp.

Nhưng tính dễ hiểu của quy tắc không tự bảo đảm công bằng: ngưỡng có thể đặt sai, dữ liệu có thể bị thiếu và ngoại lệ có thể chưa được thiết kế.

### 10.2. Mô hình dự đoán

Với mô hình dự đoán, đầu ra có thể là:

- Một **điểm số**.
- Một **xác suất ước lượng**, không tự động là xác suất đã được hiệu chỉnh chính xác.
- Một **nhãn phân loại** theo ngưỡng.
- Một **mức ưu tiên** dựa trên kết quả xếp hạng.

Khi giải thích cần tách:

1. **Mô hình ước lượng điều gì?**
2. **Dữ liệu và khoảng thời gian nào được dùng?**
3. **Quy tắc nghiệp vụ áp kết quả mô hình vào hành động như thế nào?**
4. **Mức độ bất định, sai số và giới hạn đã được đánh giá ra sao?**
5. **Con người có tham gia ở đâu và với thẩm quyền gì?**

Ví dụ, `risk_score=0.72` không có nghĩa “cá nhân chắc chắn có hành vi rủi ro”, và ngưỡng 0.70 không phải ranh giới đạo đức hay sự thật khách quan. Cần biết điểm là gì, được hiệu chỉnh/kiểm thử ra sao và tại sao việc áp ngưỡng ấy được chọn.

### 10.3. Đừng dùng ngôn ngữ định danh con người

Tránh thông báo “Bạn là người thiếu động lực” khi mô hình chỉ dự đoán số ngày hoạt động giảm. Nên mô tả đúng mức: “Hệ thống ước tính có thể cần hỗ trợ bổ sung, dựa trên một số tín hiệu hoạt động trong phạm vi được phép”. Nếu kết quả không đủ đáng tin để đưa ra cho cá nhân, phải thiết kế kênh kiểm tra thay vì gắn nhãn chắc chắn.

## 11. Các phương pháp giải thích mô hình và giới hạn

| Phương pháp/khái niệm | Cung cấp thông tin gì? | Điều không nên suy ra |
| --- | --- | --- |
| **Quy tắc diễn giải được** | Các điều kiện rõ dẫn đến kết quả | Quy tắc rõ ràng tức là hợp lý hoặc dữ liệu đúng |
| **Độ quan trọng đặc trưng toàn cục** | Các biến thường ảnh hưởng mô hình trong một tập dữ liệu | Chúng là nguyên nhân của mọi quyết định cá nhân |
| **Độ quan trọng cục bộ** | Ước lượng biến nào ảnh hưởng đầu ra cho một trường hợp | Đây là lời giải thích pháp lý đầy đủ hoặc quan hệ nhân quả chắc chắn |
| **LIME / SHAP và công cụ tương tự** | Các phép xấp xỉ/đóng góp theo phương pháp cụ thể | Số liệu luôn ổn định, độc lập dữ liệu nền hoặc không có giả định |
| **Ví dụ gần giống** | So sánh với những trường hợp có đặc trưng tương tự | Được tiết lộ dữ liệu thật của người khác hoặc sự tương tự chứng minh công bằng |
| **Counterfactual** | Minh họa một thay đổi giả định có thể đổi đầu ra | Thay đổi đó luôn khả thi, được khuyến nghị hoặc có tác động nhân quả |
| **Mô tả ngôn ngữ tự nhiên** | Chuyển thông tin kỹ thuật sang lời nói dễ hiểu | Một đoạn văn trôi chảy có nghĩa nó đã được kiểm chứng |
| **Model card / tài liệu mô hình** | Mục đích dự kiến, dữ liệu, kiểm thử, giới hạn tổng quát | Tài liệu chung có thể giải thích mọi quyết định cụ thể |

### 11.1. Giải thích toàn cục và cục bộ

**Toàn cục (global)**: “Trong quá trình kiểm thử, mô hình thường sử dụng thông tin về mức hoàn thành, độ gần thời điểm hoạt động và những tín hiệu đã được duyệt.” Đây là mô tả chung.

**Cục bộ (local)**: “Trong trường hợp này, bản ghi nộp bài chưa được ghi nhận đã ảnh hưởng lớn đến việc hệ thống đưa hồ sơ vào danh sách cần kiểm tra.” Đây là giải thích gắn với cá nhân.

Cả hai có ích, nhưng **giải thích toàn cục không thay thế giải thích cho trường hợp cụ thể**. Đồng thời, đầu ra cục bộ của một công cụ xấp xỉ không nhất thiết là cơ chế nội tại chính xác hoặc nguyên nhân thực sự.

### 11.2. Tương quan không đồng nghĩa nguyên nhân

Giả sử hệ thống thấy những người học vào buổi tối có tỷ lệ hoàn thành thấp hơn trong dữ liệu quá khứ. Điều đó không chứng minh học buổi tối **gây ra** kết quả thấp; có thể liên quan tới thời gian làm việc, điều kiện mạng hoặc nhiều yếu tố khác.

Nếu lời giải thích nói “Bạn không đạt vì bạn học vào buổi tối”, hệ thống có thể gán quan hệ nhân quả không được chứng minh và dẫn tới đối xử không phù hợp. Cần phân biệt tín hiệu thống kê, yếu tố dùng trong quyết định và nguyên nhân được chứng minh.

### 11.3. Counterfactual cần thực tế và không gây hại

Một thông điệp “nếu bạn tăng thu nhập thêm X thì kết quả khác” có thể phản cảm, không khả thi hoặc tạo ấn tượng cá nhân kiểm soát được điều kiện thực tế mà họ không kiểm soát. Counterfactual phải được kiểm tra về **khả năng hành động, quan hệ nhân quả, tính nhất quán và ảnh hưởng tới nhóm dễ bị tổn thương**.

Đặc biệt tránh gợi ý cá nhân thay đổi thuộc tính nhạy cảm hoặc đưa thông tin giả nhằm vượt quy tắc. Nếu có thể đưa ra bước hợp lý, nên là việc **sửa dữ liệu sai, bổ sung tài liệu hợp lệ hoặc yêu cầu xem xét**.

### 11.4. Mô hình tạo sinh làm lời giải thích dễ gây nhầm

Một chatbot có thể tạo bản tóm tắt lý do nghe rất thuyết phục nhưng không dựa vào dữ liệu quyết định thật, hoặc thậm chí **bịa ra tiêu chí**. Không nên để mô hình tạo sinh tự suy đoán lý do từ một điểm số hoặc vài trường rời rạc.

Nếu dùng công cụ tạo sinh để diễn đạt giải thích, đầu vào phải là **bằng chứng được hệ thống nguồn cung cấp và kiểm chứng**; cần cơ chế ràng buộc nội dung, rà soát và xử lý khi không đủ bằng chứng. Một lời giải thích không chắc chắn phải được gắn cờ hoặc chuyển người xem xét, không trình bày như sự thật.

## 12. Độ chính xác của giải thích phải gắn với dữ liệu nguồn

### 12.1. Data lineage và thời điểm dữ liệu

Để trả lời “vì sao hệ thống ra kết quả này?”, cần biết dữ liệu đã đi qua các bước nào:

- Dữ liệu đến từ biểu mẫu, hệ thống nghiệp vụ, SDK hay đối tác?
- Giá trị đã được chuẩn hóa, làm sạch, kết hợp hoặc suy luận như thế nào?
- Bản ghi có bị trễ đồng bộ, thiếu trường hoặc khác phiên bản không?
- Quyết định được tính tại thời điểm nào, sử dụng cửa sổ lịch sử bao lâu?
- Có dữ liệu cá nhân không còn phù hợp mục đích hoặc đã phải ngừng dùng không?
- Những thay đổi sau thời điểm quyết định có được đưa vào khi tính lại không?

**Không nên lấy dữ liệu hiện tại để giải thích quyết định quá khứ** nếu thông tin đầu vào hoặc quy tắc lúc ấy khác. Cần lưu tham chiếu/phiên bản phù hợp để tái dựng trong phạm vi thời hạn và yêu cầu bảo vệ được phép.

### 12.2. Dữ liệu phát sinh cũng cần nguồn gốc

Một nhãn “người học ít tương tác” có thể bắt nguồn từ việc đếm ngày hoạt động. Nếu học viên gặp sự cố kết nối và sự kiện không gửi về, nhãn có thể sai. Hệ thống cần biết nhãn được tính từ nguồn nào, phiên bản tính nào và cách sửa/tính lại.

Việc tạo nhãn hoặc embedding từ dữ liệu cá nhân **không làm thông tin tự động ẩn danh**. Cơ chế giải thích và quyền chủ thể phải xét cả sản phẩm dẫn xuất còn liên quan đến cá nhân.

### 12.3. Bảo vệ người khác khi giải thích

Nếu điểm của cá nhân được so với một nhóm hoặc phụ thuộc hoạt động của nhiều người, không nên công khai thông tin của các thành viên khác. Có thể dùng số liệu tổng hợp hoặc giải thích nguyên tắc phù hợp, đồng thời tránh tiết lộ từ các nhóm quá nhỏ.

## 13. Thiết kế “reason codes” đúng với quyết định

### 13.1. Reason code là gì?

**Reason code** là một mã có cấu trúc, gắn với điều kiện hoặc yếu tố thực sự liên quan đến kết quả. Ví dụ:

| Mã lý do | Nghĩa nghiệp vụ | Hành động người dùng có thể thực hiện |
| --- | --- | --- |
| `REQUIRED_TASK_MISSING` | Chưa ghi nhận bài bắt buộc | Kiểm tra trạng thái nộp bài, yêu cầu đối soát |
| `DOCUMENT_INCOMPLETE` | Hồ sơ đang thiếu tài liệu theo quy trình | Bổ sung tài liệu hoặc kiểm tra bản đã gửi |
| `SOURCE_DATA_PENDING` | Dữ liệu chưa đồng bộ/xác minh | Kiểm tra trạng thái và gửi yêu cầu hỗ trợ |
| `MANUAL_REVIEW_REQUIRED` | Cần người có thẩm quyền xem xét thêm | Chờ hoặc liên hệ theo quy trình đã công bố |
| `RULE_EXCEPTION_APPLIED` | Có ngoại lệ được áp dụng theo quy định nội bộ phù hợp | Yêu cầu giải thích/kiểm tra ngoại lệ khi cần |

Đây là **mã ví dụ**, không phải danh sách dùng chung. Mã cần có định nghĩa rõ và phiên bản tương ứng; không nên để nhà phát triển đặt một mã “AI_REJECTED” rồi coi đó là giải thích.

### 13.2. Chỉ tạo mã từ bằng chứng

Nếu bản ghi chứa `missing_required_task=true`, hệ thống có thể tạo lý do “thiếu bài bắt buộc” khi đó thực sự là điều kiện của quyết định. Nhưng nếu mô hình học máy tạo một điểm số và không có bằng chứng về tài liệu thiếu, không được bịa mã `DOCUMENT_INCOMPLETE` chỉ để thông báo thân thiện.

**Chất lượng giải thích phải được kiểm thử như chất lượng quyết định**: có đúng lý do, tương ứng phiên bản, ổn định, dễ hiểu và không làm lộ thông tin nhạy cảm không?

### 13.3. Không đưa chi tiết phòng chống lạm dụng ra ngoài

Một hệ thống phát hiện gian lận có thể cần giữ kín một số tín hiệu và ngưỡng để tránh bị khai thác. Tuy nhiên, lý do an toàn không cho phép mọi phản hồi chỉ là “bị từ chối mà không có cách kiểm tra”. Cần thiết kế **thông tin có thể cung cấp an toàn, kênh xác minh và thủ tục xem xét phù hợp** với pháp luật và rủi ro.

## 14. Ghi dấu vết quyết định để có thể giải thích về sau

### 14.1. Tại sao cần decision audit trail?

Nếu hệ thống chỉ lưu kết quả hiện tại, đội vận hành có thể không biết tại sao hồ sơ bị giữ vào tuần trước. Mục tiêu của dấu vết là **khôi phục logic và trạng thái xử lý ở thời điểm ra quyết định**, không phải tích lũy tất cả dữ liệu cá nhân để dự phòng vô thời hạn.

Một hồ sơ minh họa có thể gồm:

| Trường | Công dụng | Nguyên tắc giảm dữ liệu |
| --- | --- | --- |
| `decision_id` | Phân biệt từng lần ra kết quả | Dùng ID giả lập, tránh nội dung nhạy cảm trong mã |
| `subject_ref` | Liên kết có kiểm soát với cá nhân | Không cần lặp lại họ tên/địa chỉ ở mọi event |
| `purpose_id` | Biết mục đích xử lý | Tham chiếu danh mục mục đích được phê duyệt |
| `decision_type` | Phân loại loại quyết định | Không dùng nhãn mang tính kỳ thị |
| `outcome` | Kết quả/hành động đã áp dụng | Phân biệt điểm mô hình và kết quả cuối |
| `reason_codes` | Các lý do có bằng chứng | Chỉ ghi lý do thực sự áp dụng |
| `rule_or_model_version` | Tái dựng cơ chế quyết định | Tham chiếu phiên bản ổn định |
| `input_snapshot_ref` | Đối chiếu dữ liệu lúc ra quyết định | Ưu tiên tham chiếu/metadata tối thiểu, bảo vệ snapshot |
| `decided_at` | Thời gian ra kết quả | Nguồn thời gian đáng tin |
| `human_review_status` | Có kiểm tra lại hay không | Ghi trạng thái và trách nhiệm phù hợp |
| `review_outcome` | Kết quả sửa hoặc giữ quyết định | Hỗ trợ trách nhiệm giải trình |
| `retention_rule` | Điều kiện hết hạn | Không mặc định giữ vô thời hạn |

### 14.2. Ví dụ sự kiện quyết định

```json
{
  "decision_id": "DEC-20261130-1042",
  "subject_ref": "LEARNER-1042",
  "purpose_id": "CERTIFICATE_ELIGIBILITY",
  "decision_type": "certificate_issuance",
  "outcome": "pending_requirement",
  "reason_codes": ["REQUIRED_TASK_MISSING"],
  "rule_version": "certificate-policy-v3",
  "source_snapshot_ref": "learning-state-1042-v17",
  "decided_at": "2026-11-30T03:20:00Z",
  "human_review_status": "not_requested"
}
```

Dữ liệu hoàn toàn giả lập. Event không cần lặp lại toàn bộ bài làm hoặc thông tin định danh. `source_snapshot_ref` phải trỏ tới dữ liệu có khả năng đối chiếu trong giới hạn thời hạn và bảo mật phù hợp, không phải một bản sao vô hạn không quản lý.

### 14.3. Bằng chứng có thể khác lời giải thích

Hồ sơ nội bộ có thể lưu `REQUIRED_TASK_MISSING` và tham chiếu trạng thái bài học; lời giải thích người dùng có thể là “Chưa ghi nhận bài thực hành số 4”. Phải có một **ánh xạ có kiểm soát** giữa hai tầng để bản dịch và giao diện không làm thay đổi ý nghĩa.

## 15. Thực thi bằng một ví dụ quy tắc có thể giải thích

Giả sử một nền tảng chỉ tự động đánh dấu **chưa đủ điều kiện cấp chứng chỉ** khi còn bài học bắt buộc chưa hoàn thành. Đây là ví dụ minh họa, không phải hệ thống đánh giá năng lực người học.

### 15.1. Hàm ra quyết định và bằng chứng

```javascript
// Ví dụ minh họa: không dùng để xác định quyền lợi pháp lý thực tế.
function evaluateCertificate(input) {
  const requiredTasks = ["task-a", "task-b", "task-c"];

  // Chỉ chấp nhận danh sách đã được kiểm tra từ nguồn đáng tin.
  const completed = new Set(input.completedTaskIds);
  const missing = requiredTasks.filter((id) => !completed.has(id));

  if (input.dataSyncStatus !== "confirmed") {
    return {
      outcome: "needs_verification",
      reasonCodes: ["SOURCE_DATA_PENDING"],
      missingTasks: [], // Không kết luận thiếu khi dữ liệu chưa chắc đầy đủ.
      policyVersion: "certificate-policy-v3"
    };
  }

  if (missing.length > 0) {
    return {
      outcome: "pending_requirement",
      reasonCodes: ["REQUIRED_TASK_MISSING"],
      missingTasks: missing,
      policyVersion: "certificate-policy-v3"
    };
  }

  return {
    outcome: "eligible",
    reasonCodes: [],
    missingTasks: [],
    policyVersion: "certificate-policy-v3"
  };
}

const example = evaluateCertificate({
  completedTaskIds: ["task-a", "task-c"],
  dataSyncStatus: "confirmed"
});
// outcome: pending_requirement
// reasonCodes: REQUIRED_TASK_MISSING
// missingTasks: ["task-b"]
```

Ở đây, thông báo về bài thiếu được **suy ra từ cùng điều kiện đã tạo kết quả**, không phải một mô hình ngôn ngữ đoán lý do sau đó. Trường `dataSyncStatus` giúp phân biệt **thực sự thiếu** với **chưa đồng bộ**, tránh từ chối sai do dữ liệu chưa đầy đủ.

### 15.2. Cần thêm gì trước khi dùng trong sản phẩm?

Ví dụ trên cố tình đơn giản. Hệ thống thật còn cần:

- Xác định mục đích và cơ sở/điều kiện xử lý phù hợp.
- Kiểm tra quyền, nguồn và tính toàn vẹn dữ liệu đã nộp.
- Quản lý phiên bản yêu cầu theo khóa học và thời điểm đăng ký.
- Kiểm tra các ngoại lệ hợp lệ, ví dụ học viên được miễn một bài theo quy trình.
- Bảo vệ mã định danh và thông tin tiến độ khỏi truy cập trái phép.
- Cơ chế người dùng đối chiếu và yêu cầu sửa dữ liệu sai.
- Lưu dấu vết quyết định với thời hạn và quyền truy cập phù hợp.
- Không biến `pending_requirement` thành đánh giá về thái độ hoặc năng lực tổng thể của học viên.

### 15.3. Mẫu thông báo từ kết quả có cấu trúc

```json
{
  "status": "pending_requirement",
  "summary": "Chứng chỉ chưa được cấp vì còn yêu cầu chưa ghi nhận hoàn tất.",
  "details": [
    {
      "requirement_id": "task-b",
      "message": "Bài thực hành B chưa được ghi nhận hoàn thành."
    }
  ],
  "next_steps": [
    "Kiểm tra trang tiến độ.",
    "Yêu cầu xác minh nếu bạn đã hoàn thành bài này."
  ]
}
```

Nội dung này chỉ phù hợp khi `task-b` là một bài học người dùng được phép xem và thực sự là lý do áp dụng. Không nên dùng chung bản thông báo với trường hợp mô hình dự đoán hoặc dữ liệu nguồn chưa đồng bộ.

## 16. Giải thích điểm dự đoán: tình huống khó hơn

Một nền tảng học trực tuyến có mô hình dự đoán học viên nào **có thể cần hỗ trợ bổ sung** dựa trên lịch sử hoạt động đã được đánh giá cho mục đích thích hợp. Hệ thống tạo `support_score` từ một số tín hiệu.

### 16.1. Những điều phải định nghĩa trước

- **Đầu ra là gì?** Điểm 0–1, nhóm ưu tiên hay xác suất đã được kiểm định?
- **Mục tiêu mô hình là gì?** Dự đoán cần hỗ trợ, khả năng hoàn thành hay hành vi khác?
- **Dữ liệu nào được dùng?** Kết quả bài, tần suất đăng nhập, phản hồi tự nguyện, dữ liệu thiếu?
- **Quy tắc quyết định là gì?** Khi điểm vượt ngưỡng, hệ thống chỉ đưa vào danh sách xem xét hay tự động hạn chế quyền?
- **Ai bị ảnh hưởng?** Trẻ em, người học có kết nối Internet yếu, người có hoàn cảnh khó khăn?
- **Độ tin cậy ra sao?** Sai số, khả năng phân biệt các trường hợp, hiệu chỉnh, tình trạng thay đổi chất lượng theo thời gian?
- **Có phương án ít xâm lấn hơn không?** Người dùng chủ động yêu cầu hỗ trợ hoặc tự chọn nội dung phù hợp?

### 16.2. Ví dụ lời giải thích cần thận trọng

Không nên nói:

> “AI kết luận bạn thiếu nỗ lực nên bạn bị đưa vào nhóm nguy cơ.”

Có thể xem xét cách diễn đạt trung tính hơn, **chỉ nếu những tín hiệu và mục đích thật sự được kiểm chứng**:

> “Hệ thống nhận thấy một số bài học gần đây chưa được ghi nhận hoàn tất và có thể đề xuất hỗ trợ bổ sung. Đây là gợi ý từ dữ liệu hoạt động, không phải đánh giá chắc chắn về khả năng của bạn. Bạn có thể kiểm tra tiến độ hoặc trao đổi với người hỗ trợ.”

Nếu công cụ chỉ cung cấp điểm mơ hồ và không có bằng chứng về bài chưa hoàn tất, **không được sử dụng câu giải thích này**. Phải kiểm tra cơ chế và dữ liệu quyết định thật trước khi xuất nội dung ra giao diện.

### 16.3. Không tự động tạo bất lợi từ một dự đoán chưa chắc chắn

Một danh sách đề xuất hỗ trợ có thể được dùng cho **hoạt động trợ giúp tự nguyện và không kỳ thị**, trong khi việc tự động từ chối học bổng hoặc cơ hội học tập dựa trên điểm ấy có mức rủi ro lớn hơn nhiều.

Khi chuyển mục đích hoặc cách dùng kết quả, phải đánh giá lại **cơ sở xử lý, mức cần thiết, minh bạch, sai lệch, quyền, sự tham gia của con người và nghĩa vụ pháp lý liên quan**. Một lời giải thích tốt không thể hợp thức hóa cách dùng có hại.

## 17. Vai trò của người xem xét và thủ tục phản hồi

### 17.1. Xem xét phải có ý nghĩa

Trong những trường hợp cần hoặc được thiết kế có con người xem xét, người đó phải có khả năng:

1. Truy cập thông tin nguồn đã được phép xem và bằng chứng về quyết định.
2. Hiểu bản chất của điểm số/mô hình, sai số và những yếu tố không chắc chắn.
3. Tiếp nhận thông tin mới hoặc phản hồi của cá nhân.
4. Đánh giá độc lập, **không chỉ xác nhận máy móc**.
5. Sửa dữ liệu, yêu cầu chạy lại hoặc thay đổi kết quả khi phù hợp với thẩm quyền.
6. Ghi lý do kết luận, bao gồm khi giữ nguyên quyết định và khi thay đổi.
7. Thông báo kết quả và cách khiếu nại/kiểm tra tiếp theo nếu áp dụng.

Nếu người phụ trách không đủ thông tin hoặc không có quyền thay đổi, việc thêm một bước “duyệt thủ công” có thể chỉ che đi quy trình tự động thực tế.

### 17.2. Thiết kế kênh phản hồi

Một kênh hữu ích nên:

- Dễ tìm ngay trong hoặc gần thông báo quyết định.
- Cho người dùng mô tả dữ liệu sai hoặc tình tiết cần xem xét.
- Không bắt buộc gửi giấy tờ nhạy cảm nếu có phương thức kiểm tra ít dữ liệu hơn.
- Cho phép xem trạng thái yêu cầu và biết khi nào có kết quả theo chính sách.
- Chuyển yêu cầu cho người có khả năng kiểm tra **trường hợp cụ thể**, không phải chỉ chatbot lặp lại kết luận cũ.
- Không gây cản trở bất hợp lý, đặc biệt với trẻ em và người khó tiếp cận dịch vụ.

Thời hạn xử lý, quyền được xem xét hoặc biện pháp khắc phục cụ thể phụ thuộc lĩnh vực và pháp luật áp dụng; không tự đặt một thời hạn pháp lý chung.

### 17.3. Sơ đồ rà soát

```mermaid
flowchart TD
    A["Cá nhân nhận quyết định và giải thích"] --> B["Yêu cầu kiểm tra hoặc sửa dữ liệu"]
    B --> C["Xác minh yêu cầu tương xứng"]
    C --> D["Truy xuất dữ liệu/quy tắc/mô hình tại thời điểm quyết định"]
    D --> E["Người có thẩm quyền xem xét độc lập"]
    E --> F{"Phát hiện lỗi hoặc cần thay đổi?"}
    F -- "Có" --> G["Sửa dữ liệu, tính lại hoặc điều chỉnh kết quả"]
    F -- "Không" --> H["Ghi lý do giữ nguyên và thông tin phản hồi"]
    G --> I["Thông báo kết quả và cập nhật hệ thống phụ thuộc"]
    H --> I
    I --> J["Lưu dấu vết cần thiết và rà soát chất lượng"]
```

Một số yêu cầu có thể đòi biện pháp khác theo luật, như tạm dừng một hoạt động trong khi xem xét. Việc có hay không và áp dụng thế nào cần được xác định theo trường hợp cụ thể.

## 18. Quyền của chủ thể dữ liệu liên quan thế nào?

Quyền của cá nhân có thể liên quan tới **thông tin về hoạt động ra quyết định, dữ liệu nguồn, hồ sơ suy luận, khả năng chỉnh sửa hoặc xóa, phản đối hoặc hạn chế xử lý, và việc con người xem xét kết quả** theo những điều kiện luật định.

### 18.1. Quyền được thông tin

Tùy yêu cầu áp dụng, cá nhân có thể cần biết rằng hệ thống sử dụng xử lý tự động/lập hồ sơ, những mục đích và hệ quả chính, cũng như cách thực hiện quyền. Thông báo không nên che khuất bằng thuật ngữ kỹ thuật hoặc tuyên bố quá rộng như “mọi quyết định đều có thể do AI hỗ trợ”.

### 18.2. Truy cập và chỉnh sửa dữ liệu

Nếu điểm đánh giá dựa trên ngày sinh sai, trạng thái đơn đã được sửa hoặc bài học chưa đồng bộ, cá nhân có thể cần cách yêu cầu kiểm tra dữ liệu nguồn. Hệ thống phải có **data lineage** để xác định những đầu ra và quyết định nào phụ thuộc nguồn bị thay đổi.

### 18.3. Phản đối, hạn chế, xóa và rút lại lựa chọn

Khi cá nhân thực hiện quyền hoặc rút lại đồng ý hợp lệ cho một mục đích, cần xác định **những pipeline, bản sao, mô hình hoặc quyết định tiếp theo** bị ảnh hưởng trong phạm vi pháp luật. Không được coi yêu cầu đối với dữ liệu nguồn chỉ là thao tác đổi cờ giao diện.

### 18.4. Đặc biệt thận trọng với “quyền được giải thích”

Cụm từ **“quyền được giải thích”** được dùng theo nhiều nghĩa trong học thuật, quản trị và pháp lý. Không nên tuyên bố rằng mọi hệ thống AI đều phải cung cấp mã nguồn hoặc một lời giải thích cá nhân hóa giống nhau, hoặc rằng một điều luật nhất định luôn tạo quyền giải thích tuyệt đối.

Ví dụ trong hệ thống GDPR, việc cung cấp thông tin về logic liên quan, tầm quan trọng/hệ quả dự kiến và các biện pháp bảo vệ đối với một số quyết định tự động phải được xem trong **đúng phạm vi điều khoản và bối cảnh**. Nghĩa vụ khác còn có thể phát sinh từ quy định ngành, quyền dữ liệu, hợp đồng, tiêu chuẩn vận hành và luật ở địa điểm liên quan.

## 19. Minh bạch mà không tạo thêm rủi ro quyền riêng tư

Một quy trình giải thích có thể vô tình làm tăng rủi ro:

- Lưu mọi dữ liệu đầu vào và bản sao để “có thể giải thích bất cứ lúc nào”.
- Công khai ví dụ thật của người khác làm mốc so sánh.
- Gửi dữ liệu nhạy cảm của người dùng tới mô hình tạo sinh bên ngoài chỉ để viết lời giải thích.
- Cho nhân viên hỗ trợ truy cập cả lịch sử riêng tư không liên quan vụ việc.
- Lưu nhật ký giải thích vô thời hạn.
- Tiết lộ logic an toàn quá chi tiết, tạo điều kiện vượt kiểm soát.
- Khẳng định nguyên nhân không có bằng chứng, làm tăng tổn hại từ suy luận sai.

### 19.1. Các lựa chọn giảm dữ liệu

| Nhu cầu | Cách gây rủi ro | Phương án cần cân nhắc |
| --- | --- | --- |
| Tái dựng quyết định | Sao chép nguyên hồ sơ cá nhân vào mọi log | Lưu ID, phiên bản và tham chiếu dữ liệu có kiểm soát |
| Nêu lý do | Dùng chatbot đoán từ điểm số | Sinh thông báo từ reason codes được kiểm chứng |
| Đối chiếu trường hợp | Cho người dùng xem hồ sơ tương tự | Thống kê tổng hợp hoặc mô tả quy tắc phù hợp |
| Giải thích qua đối tác | Gửi toàn bộ dữ liệu thật cho bên thứ ba | Chỉ gửi bằng chứng tối thiểu khi có căn cứ và biện pháp phù hợp |
| Theo dõi khiếu nại | Ghi mọi hội thoại lâu dài | Chỉ giữ nội dung liên quan, thời hạn và quyền theo nhu cầu |
| Kiểm soát model drift | Tích lũy toàn bộ hành vi của mọi người | Thiết kế chỉ số kiểm thử tổng hợp và mẫu dữ liệu có kiểm soát |

**Privacy by Design** đòi hỏi lời giải thích hữu ích được tạo từ dữ liệu cần thiết, không phải từ một kho dữ liệu riêng tư mới không có giới hạn.

## 20. Chia sẻ dữ liệu và quyết định do bên thứ ba thực hiện

Một quyết định có thể phụ thuộc vào:

- Điểm số do nhà cung cấp đánh giá.
- SDK thu hoặc xử lý tín hiệu sử dụng.
- Mô hình được gọi qua API.
- Quy tắc nghiệp vụ tại tổ chức.
- Một đối tác thực hiện xác minh và trả về trạng thái.

Khi thiết kế phải xác định **đơn vị nào quyết định mục đích, bên nào xử lý dữ liệu theo hướng dẫn, bên nào cung cấp mô hình và ai chịu trách nhiệm về kết quả cuối cùng** theo pháp luật và hợp đồng áp dụng.

### 20.1. Đánh giá trước khi tích hợp nhà cung cấp

Nên hỏi:

1. Nhà cung cấp trả về những đầu ra nào và định nghĩa ra sao?
2. Có tài liệu về điều kiện sử dụng, sai số, nhóm người bị ảnh hưởng và giới hạn không?
3. Có thể tái dựng kết quả theo phiên bản mô hình, đầu vào và thời gian không?
4. Nhà cung cấp có cung cấp reason codes hoặc cơ chế hỗ trợ khiếu nại đáng tin không?
5. Dữ liệu gửi sang họ có tối thiểu, phù hợp mục đích, được bảo vệ và có thời hạn không?
6. Họ có dùng lại dữ liệu để huấn luyện, cải thiện sản phẩm riêng hay chia sẻ tiếp không?
7. Nếu mô hình hoặc điều khoản thay đổi, ai đánh giá lại lời giải thích và tác động?
8. Ai chịu trách nhiệm sửa sai khi kết quả bên thứ ba sai nhưng tổ chức đã dùng để từ chối người dùng?

**“Nhà cung cấp không cho biết thuật toán nên chúng tôi không thể giải thích gì”** là rủi ro thiết kế cần được phát hiện trước khi tích hợp, nhất là với quyết định có tác động lớn. Có thể cần chọn giải pháp khác, yêu cầu khả năng kiểm toán hoặc giới hạn vai trò của mô hình ở mức hỗ trợ.

## 21. Công bằng, sai lệch và giải thích với nhóm dễ bị tổn thương

### 21.1. Sai lệch từ dữ liệu và mục tiêu

Một mô hình dự đoán “ít tương tác” có thể gắn nhãn người dùng truy cập ít vì **thiết bị dùng chung, công việc theo ca, kết nối yếu hoặc nhu cầu hỗ trợ đặc biệt**. Nếu hệ thống coi nhãn là thiếu động lực và tự động cắt hỗ trợ, nó có thể tạo tác động không công bằng.

Cần xem xét độ chính xác, tính phù hợp của mục tiêu, khả năng sử dụng tín hiệu đại diện gián tiếp và tác động thực tế với các nhóm người dùng.

### 21.2. Không giải thích bằng thuộc tính nhạy cảm khi không có nhu cầu và điều kiện phù hợp

Một lời giải thích không nên tự tiết lộ hoặc suy đoán tình trạng sức khỏe, đời sống gia đình, hoàn cảnh tài chính hay thuộc tính nhạy cảm chỉ vì mô hình có thể suy luận. Nếu những yếu tố ấy liên quan tới quyết định, phải đánh giá đặc biệt kỹ tính cần thiết, căn cứ xử lý, tác động và cách giải thích an toàn.

### 21.3. Trẻ em và người dùng có nhu cầu tiếp cận khác nhau

Một thông báo như “Bạn thuộc nhóm dự báo thấp” có thể gây ảnh hưởng tâm lý, nhất là với trẻ em. Nên ưu tiên ngôn ngữ **trung tính, không kỳ thị**, cung cấp hỗ trợ và khả năng trao đổi. Quyền đại diện, thông báo phù hợp lứa tuổi và khả năng tự quyết cần được xử lý theo quy định và ngữ cảnh; không mặc định phụ huynh luôn được xem mọi thông tin riêng tư của trẻ.

### 21.4. Đo mức độ hữu ích của giải thích

Có thể kiểm tra xem người nhận có hiểu **quyết định, dữ liệu liên quan, giới hạn và bước tiếp theo** hay không. Nên có phương thức kiểm thử tiếp cận (accessibility), ngôn ngữ, khả năng đọc và kênh hỗ trợ. Không thu thêm dữ liệu nhạy cảm không cần thiết chỉ để đo người dùng “đã hiểu” ra sao.

## 22. Đánh giá tác động quyền riêng tư (PIA/DPIA)

### 22.1. Khi nào cần sàng lọc đánh giá sâu?

Những trường hợp đáng chú ý bao gồm:

- Quyết định tự động có thể ảnh hưởng đáng kể đến quyền, cơ hội, tài chính hoặc tiếp cận dịch vụ.
- Theo dõi, lập hồ sơ hoặc kết hợp nhiều nguồn dữ liệu ở quy mô lớn.
- Suy luận thông tin nhạy cảm hoặc dùng dữ liệu trẻ em.
- Sử dụng dữ liệu sức khỏe, sinh trắc hoặc thông tin có mức bảo vệ đặc biệt theo luật áp dụng.
- Triển khai mô hình mới, thay đổi ngưỡng hoặc kết hợp mô hình của đối tác.
- Dùng kết quả dự đoán để quyết định thay vì chỉ gợi ý hỗ trợ.
- Mở rộng người được xem, nơi xử lý hoặc thời hạn lưu hồ sơ quyết định.
- Có dấu hiệu sai lệch, khiếu nại hoặc chất lượng mô hình giảm.

Nghĩa vụ bắt buộc về **PIA, DPIA hoặc đánh giá tương đương** phụ thuộc chế độ pháp lý và bối cảnh. Việc đánh giá tác động không thay thế xác định cơ sở/điều kiện xử lý và không biến hoạt động không phù hợp thành hợp lệ.

### 22.2. Những câu hỏi chính

| Nhóm | Câu hỏi |
| --- | --- |
| **Mục đích** | Quyết định được tự động hóa để làm gì? Có thật sự cần tự động hóa ở mức này không? |
| **Căn cứ xử lý** | Dữ liệu nguồn và suy luận có đáp ứng điều kiện xử lý áp dụng không? |
| **Nguồn và chất lượng** | Dữ liệu đến từ đâu, sai lệch/mất bản ghi/độ trễ ra sao? |
| **Đầu ra và tác động** | Hành động cuối cùng là gì? Ai chịu ảnh hưởng và mức độ nào? |
| **Giải thích** | Có thể giải thích trung thực, cụ thể và dễ hiểu không? |
| **Khả năng khiếu nại** | Cá nhân có thể sửa sai, phản hồi và được xem xét đúng thẩm quyền không? |
| **Sai lệch** | Độ chính xác và tác động với nhóm người dùng khác nhau được đánh giá thế nào? |
| **Minimization** | Có thể không lập hồ sơ, giảm dữ liệu hoặc dùng quy tắc ít xâm lấn hơn không? |
| **Bảo mật/chia sẻ** | Ai được xem dữ liệu/mô hình; nhà cung cấp nhận và dùng gì? |
| **Vòng đời** | Log, bản sao, model output và dữ liệu dẫn xuất được lưu/xóa thế nào? |
| **Giám sát** | Ai theo dõi khiếu nại, model drift và hiệu lực của giải thích? |

### 22.3. Đánh giá sau khi triển khai

Hệ thống có thể thay đổi do người dùng mới, dữ liệu mới hoặc khác biệt hành vi thực tế. Nên theo dõi kết quả sai, tỷ lệ yêu cầu xem xét, số quyết định bị sửa, các trường hợp không giải thích được, cảnh báo drift và các sự kiện ảnh hưởng nhóm dễ bị tổn thương. Thực hiện theo **mức tổng hợp phù hợp** khi đủ cho quản trị.

## 23. Tình huống thực hành: Nền tảng học tập và cấp chứng chỉ

### 23.1. Bối cảnh

Một nền tảng đào tạo trực tuyến dùng quy tắc tự động cấp chứng chỉ sau khi hoàn tất các bài bắt buộc. Một học viên hoàn thành đủ bài nhưng chưa được cấp chứng chỉ. Giao diện chỉ hiển thị “Không đạt điều kiện” và không có hướng giải quyết.

Hệ thống có:
- Bảng tiến độ chính.
- Hàng đợi cập nhật kết quả nộp bài.
- Một quy tắc yêu cầu hoàn thành tất cả bài bắt buộc.
- Một bản cache trạng thái cấp chứng chỉ.
- Công cụ gửi thông báo cho học viên.

### 23.2. Những câu hỏi cần điều tra

1. Bài nào được hệ thống ghi là chưa hoàn thành?
2. Học viên có bằng chứng đã nộp bài hoặc thao tác vừa gửi chưa kịp đồng bộ không?
3. Quy tắc và danh sách bài bắt buộc thuộc phiên bản nào?
4. Có quy trình miễn, gia hạn hoặc điều chỉnh hợp lệ không?
5. Dữ liệu ở cache có lỗi thời không?
6. Tại sao thông báo không đưa ra hành động tiếp theo?
7. Ai được phép kiểm tra và điều chỉnh trạng thái khi dữ liệu sai?

### 23.3. Giải pháp

- Phân biệt trạng thái “chưa hoàn thành”, “chưa đồng bộ” và “cần xem xét”.
- Sinh reason code từ điều kiện ra quyết định.
- Hiển thị danh sách yêu cầu còn thiếu khi người dùng có quyền xem.
- Cho phép yêu cầu kiểm tra bản ghi nộp bài.
- Ghi phiên bản quy tắc và dấu vết việc sửa/tính lại.
- Kiểm tra cache và cập nhật downstream sau khi quyết định đổi.
- Thiết lập thời hạn và quyền truy cập cho log giải thích, không sao chép toàn bộ bài làm vào mọi nơi.

**Kết luận tình huống:** Có thể cải thiện minh bạch bằng quy tắc rõ và data lineage mà không cần triển khai mô hình AI phức tạp. Quy trình giải thích phải giúp **phát hiện lỗi và sửa hậu quả thực tế**.

## 24. Tình huống thực hành: Điểm dự đoán hỗ trợ học viên

### 24.1. Bối cảnh

Nền tảng triển khai mô hình dự đoán nhu cầu hỗ trợ dựa trên tiến độ học và hoạt động gần đây. Ban đầu điểm chỉ dùng để **gợi ý giáo viên liên hệ hỗ trợ**. Sau đó một nhóm đề xuất tự động không cho học viên nhận học bổng nếu `support_score` vượt ngưỡng.

### 24.2. Tại sao đây là thay đổi lớn?

| Khía cạnh | Đề xuất hỗ trợ | Tự động hạn chế cơ hội |
| --- | --- | --- |
| **Mục đích** | Phân bổ nguồn trợ giúp | Đưa ra kết quả ảnh hưởng quyền lợi |
| **Hậu quả** | Có thể mở thêm lựa chọn hỗ trợ | Có thể gây thiệt hại cơ hội |
| **Sai số** | Có thể được giáo viên kiểm tra và điều chỉnh | Lỗi có thể dẫn đến kết quả bất lợi tự động |
| **Giải thích** | Giải thích vì sao được mời hỗ trợ | Cần khả năng làm rõ tiêu chí và thủ tục phản hồi phù hợp hơn |
| **Con người** | Giáo viên có thể chủ động đánh giá nhu cầu | Cần đánh giá yêu cầu xem xét có ý nghĩa và điều kiện pháp lý |
| **Privacy** | Dữ liệu phục vụ hỗ trợ | Có nguy cơ dùng lại dữ liệu ngoài mục đích ban đầu |

Không nên coi việc đổi một ngưỡng hoặc thêm một dòng code tự động từ chối là “thay đổi nhỏ” nếu hậu quả với cá nhân đã khác.

### 24.3. Phương án tiếp cận có trách nhiệm

1. **Tạm dừng dùng điểm cho quyết định bất lợi** cho đến khi đánh giá mục đích, căn cứ, tác động và các điều kiện áp dụng.
2. Phân tích độ tin cậy, sai số, tín hiệu gián tiếp và tác động với các nhóm học viên khác nhau.
3. Xác định tiêu chí học bổng độc lập, minh bạch và phù hợp, không mặc định dùng điểm dự đoán nhu cầu hỗ trợ làm tiêu chí.
4. Nếu sử dụng mô hình trong một vai trò phù hợp, giới hạn ở mức **tham khảo** hoặc hỗ trợ có kiểm soát; người có thẩm quyền phải hiểu dữ liệu và có khả năng quyết định độc lập.
5. Thiết kế thông báo và cơ chế phản hồi an toàn, tránh gắn nhãn học viên là “không có khả năng” dựa trên điểm mô hình.
6. Xem lại việc thu dữ liệu, thời hạn, bản sao, chia sẻ và các quyền chủ thể dữ liệu liên quan.

**Bài học:** Một mô hình được giải thích tốt vẫn có thể bị dùng cho mục đích không phù hợp. Giải thích phải gắn với **quản trị mục đích và cách hành động từ kết quả**, không chỉ chất lượng thuật toán.

## 25. Tình huống thực hành: Xác minh giao dịch và bảo vệ quy tắc an toàn

Một ứng dụng tài chính tạm giữ giao dịch có dấu hiệu bất thường để xác minh. Người dùng hỏi “Tại sao giao dịch của tôi bị chặn?”. Đội bảo mật lo rằng giải thích mọi ngưỡng phát hiện có thể giúp kẻ lạm dụng vượt kiểm soát.

### 25.1. Hai nhu cầu cần cân bằng

- **Nhu cầu minh bạch và phản hồi:** Người dùng cần biết trạng thái, cách xác minh, thời gian hoặc kênh hỗ trợ phù hợp và khả năng sửa dữ liệu sai.
- **Nhu cầu an toàn:** Không để lộ tín hiệu phát hiện gian lận, dữ liệu của người khác hoặc chi tiết làm giảm hiệu quả kiểm soát.

### 25.2. Thiết kế lời giải thích nhiều tầng

**Cho người dùng:** “Giao dịch đang chờ xác minh bổ sung theo quy trình an toàn. Bạn có thể kiểm tra các thông tin giao dịch và hoàn tất bước xác minh trong ứng dụng hoặc liên hệ bộ phận hỗ trợ qua kênh chính thức.” Chỉ dùng câu này khi đó thật sự là trạng thái hệ thống.

**Cho người xem xét có thẩm quyền:** Lưu reason code nội bộ, đặc trưng cần thiết, nguồn dữ liệu, phiên bản mô hình/quy tắc và bằng chứng kiểm tra.

**Cho kiểm toán:** Xác định mục đích, điều kiện xử lý, hiệu lực kiểm soát, sai số, trường hợp bị giữ sai và cơ chế sửa/khôi phục khi cần.

Không có một mức tiết lộ phù hợp với mọi quyết định tài chính. Những nghĩa vụ thông báo hoặc quyền giải thích riêng theo ngành cần được đánh giá trước khi quyết định thông tin có thể giữ kín.

## 26. Checklist thiết kế giải thích quyết định tự động

- [ ] Đã xác định **quyết định cuối cùng** và tác động tới cá nhân, không chỉ tên thuật toán/mô hình.
- [ ] Đã phân biệt quy tắc, mô hình dự đoán, gợi ý hỗ trợ và quyết định hoàn toàn tự động theo **vai trò thực tế**.
- [ ] Mục đích, cơ sở/điều kiện xử lý, nguồn dữ liệu và cách sử dụng kết quả đã được đánh giá.
- [ ] Chỉ thu, sử dụng và lưu các trường cần thiết; không tạo hồ sơ hoặc log thừa chỉ để dự phòng giải thích.
- [ ] Có sơ đồ dữ liệu nguồn, phép biến đổi, ngưỡng, quy tắc/model và hành động cuối.
- [ ] Có phiên bản dữ liệu/rule/model phù hợp để đối chiếu quyết định quá khứ trong phạm vi thời hạn được phép.
- [ ] Reason codes, khi được dùng, xuất phát từ **điều kiện/bằng chứng thật**, không phải văn bản do AI tự suy đoán.
- [ ] Lời giải thích phân biệt dữ kiện, suy luận, xác suất và giới hạn.
- [ ] Không khẳng định quan hệ nhân quả khi chỉ có tín hiệu tương quan hoặc độ quan trọng đặc trưng.
- [ ] Có thông tin về kết quả, yếu tố liên quan, dữ liệu có thể kiểm tra và bước tiếp theo.
- [ ] Lời giải thích dễ đọc, phù hợp ngôn ngữ, khả năng tiếp cận và nhóm người nhận.
- [ ] Đã phân tầng thông tin cho người dùng, người xem xét và kiểm toán, kiểm soát quyền ở từng tầng.
- [ ] Có cơ chế yêu cầu sửa dữ liệu, khiếu nại hoặc con người xem xét **thực chất** khi cần.
- [ ] Người xem xét có bằng chứng, đào tạo, thời gian và thẩm quyền để thay đổi kết quả khi phù hợp.
- [ ] Đã xem xét sai lệch, dữ liệu thiếu, độ trễ, model drift và tác động với trẻ em/nhóm dễ bị tổn thương.
- [ ] Có quy trình phối hợp với nhà cung cấp mô hình, bên xử lý dữ liệu và bộ phận nghiệp vụ khi quyết định bị phản đối.
- [ ] Đã giới hạn dữ liệu được cung cấp trong giải thích để tránh lộ thông tin của người khác hoặc phá vỡ biện pháp an toàn.
- [ ] Đã quản lý lưu giữ, phân quyền, bản sao, dữ liệu dẫn xuất và xóa của nhật ký quyết định.
- [ ] Đã xem xét nhu cầu PIA/DPIA hoặc đánh giá tương đương khi rủi ro hoặc tác động tăng.
- [ ] Có người sở hữu quyết định, người sở hữu mô hình và lịch kiểm tra định kỳ nội dung giải thích.

## 27. Những hiểu nhầm thường gặp

**“Dùng AI thì chắc chắn có quyết định tự động hoàn toàn.”** Không đúng. AI có thể chỉ hỗ trợ; cũng có quy tắc đơn giản đưa ra kết quả cuối cùng. Phải xem vai trò con người và hệ quả thực tế.

**“Có nút người duyệt là không còn quyết định tự động.”** Không thể mặc định. Nếu người đó không có quyền, thời gian hoặc thông tin để xem xét độc lập, sự tham gia có thể chỉ hình thức.

**“Giải thích mô hình nghĩa là công khai toàn bộ mã nguồn.”** Không nhất thiết. Nên xác định mức thông tin thật sự cần để người dùng hiểu kết quả và thực hiện quyền, đồng thời bảo vệ dữ liệu người khác và các lợi ích hợp lệ.

**“SHAP hoặc LIME cho biết nguyên nhân thật sự của quyết định.”** Không tự động. Đây là phương pháp giải thích với giả định/giới hạn; độ đóng góp hoặc xấp xỉ không chứng minh quan hệ nhân quả.

**“Mô hình có độ chính xác cao nên không cần giải thích.”** Không đúng. Cần xem độ tin cậy trong từng nhóm/bối cảnh, tác động, nguồn dữ liệu, quyền và khả năng sửa sai.

**“Một điểm rủi ro là sự thật về con người.”** Không đúng. Điểm là đầu ra tính toán/suy luận, có thể sai và không nên trở thành nhãn chắc chắn.

**“Có reason code trong database tức là người dùng đã hiểu.”** Không đúng. Cần chuyển nghĩa thành lời giải thích đúng, dễ đọc, phù hợp ngữ cảnh và có kênh hỗ trợ.

**“Dùng chatbot viết lời giải thích thì lúc nào cũng thân thiện và chính xác.”** Không đúng. Chatbot có thể bịa lý do nếu không được ràng buộc vào bằng chứng thật.

**“Quyết định tự động luôn phải chịu cùng một quyền giải thích ở mọi quốc gia.”** Không đúng. Nghĩa vụ cụ thể phụ thuộc luật, lĩnh vực, mức tác động và loại xử lý.

**“Minh bạch có nghĩa phải tiết lộ mọi ngưỡng gian lận.”** Không thể kết luận như vậy. Cần cân bằng yêu cầu giải thích/quyền với bảo vệ an toàn và nghĩa vụ ngành trong trường hợp áp dụng.

**“Lưu toàn bộ hồ sơ mãi mãi sẽ giúp giải thích tốt hơn.”** Không đúng. Truy vết phải đi cùng tối thiểu hóa và giới hạn thời hạn, bảo vệ dữ liệu.

**“Nếu mô hình nói rõ lý do, quyết định chắc chắn công bằng.”** Không đúng. Một quyết định có thể giải thích được mà vẫn dựa vào mục đích, dữ liệu hoặc tiêu chí không phù hợp.

**“Khiếu nại chỉ cần chạy lại mô hình với dữ liệu cũ.”** Không đủ. Cần xem xét dữ liệu mới, sai sót, ngoại lệ, mục đích và thẩm quyền quyết định độc lập khi cần.

## 28. Câu hỏi tự kiểm tra

1. Phân biệt một công cụ chỉ **gợi ý** với một quy trình **tự động quyết định** theo kết quả thực tế. Vì sao cần xem vai trò con người?
2. Một hệ thống không cấp chứng chỉ. Bạn cần những thông tin nào để giải thích đúng lý do cho học viên?
3. Vì sao phải lưu phiên bản quy tắc/mô hình và tham chiếu dữ liệu tại thời điểm quyết định thay vì chỉ xem trạng thái hôm nay?
4. Giải thích toàn cục khác giải thích cục bộ như thế nào?
5. Một công cụ đưa ra SHAP value cao cho tín hiệu học tối. Có thể nói học tối **gây** kết quả thấp không? Vì sao?
6. Nếu mô hình dự đoán khả năng cần hỗ trợ là 0.72, tại sao không nên nói người học “chắc chắn yếu kém”?
7. Reason code được tạo từ nguồn nào để bảo đảm đúng với quyết định?
8. Một chatbot tạo câu “bạn thiếu bài 4” nhưng pipeline không hề sử dụng số bài đã nộp. Vấn đề là gì?
9. Người dùng đã nộp bài nhưng hệ thống báo thiếu. Bạn cần kiểm tra những thành phần nào?
10. Những đặc điểm nào khiến một quy trình con người xem xét được xem là có ý nghĩa thay vì chỉ hình thức?
11. Vì sao cần phân biệt lời giải thích người dùng với bằng chứng cho kiểm toán?
12. Quy trình khiếu nại nên hỗ trợ những hành động nào ngoài hiển thị một câu thông báo?
13. Khi điểm dự đoán vốn dùng để mời hỗ trợ được chuyển sang tự động từ chối học bổng, điều gì phải đánh giá lại?
14. Làm sao giải thích một giao dịch đang được xác minh mà vẫn bảo vệ những tín hiệu an toàn cần giữ kín?
15. Có thể giữ log quyết định và hồ sơ đầu vào vô thời hạn để giải thích trong tương lai không? Điều gì cần xem xét?
16. Khi nhà cung cấp mô hình không thể đưa ra lý do đáng tin, tổ chức nên đánh giá những phương án nào?
17. Vì sao phải kiểm tra tác động với người có kết nối Internet yếu, trẻ em hoặc người dùng có điều kiện tiếp cận khác nhau?
18. Lời giải thích có thể làm tăng rủi ro quyền riêng tư bằng những cách nào?
19. Đánh giá tác động quyền riêng tư có thay thế việc xác định cơ sở xử lý không?
20. Nêu các thành phần tối thiểu của một thông báo quyết định giúp cá nhân biết **điều gì xảy ra, vì sao và làm gì tiếp**.

**Gợi ý trả lời:**

1. Gợi ý không nhất thiết là kết quả cuối, còn quyết định tự động có thể tác động trực tiếp; người tham gia phải có khả năng xem xét/điều chỉnh thực chất nếu được coi là bước quyết định.
2. Trạng thái bài bắt buộc, dữ liệu đã nộp, phiên bản quy tắc, độ trễ đồng bộ, ngoại lệ và kênh kiểm tra.
3. Nguồn/quy tắc có thể đổi theo thời gian; dữ liệu hiện tại không tự giải thích quyết định quá khứ.
4. Toàn cục mô tả hoạt động chung; cục bộ mô tả yếu tố của trường hợp cụ thể.
5. Không. Mức đóng góp/xấp xỉ không chứng minh quan hệ nhân quả.
6. Điểm là ước lượng với sai số/giới hạn, không phải kết luận toàn diện về cá nhân.
7. Từ các điều kiện, dữ liệu và bước áp dụng có bằng chứng thực tế, gắn với phiên bản quyết định.
8. Lời giải thích đã bịa nguyên nhân, có thể khiến người dùng hiểu sai và không thể sửa đúng vấn đề.
9. Nguồn tiến độ, hàng đợi, phiên bản rule, cache, thời gian và event nộp bài.
10. Có thông tin, đào tạo, thời gian, quyền không đồng ý, xem xét độc lập và dấu vết lý do.
11. Người dùng cần thông tin dễ hiểu và hành động; kiểm toán cần chi tiết kỹ thuật được bảo vệ và có thể tái dựng.
12. Sửa dữ liệu, gửi bằng chứng phù hợp, chuyển người có thẩm quyền, nhận kết quả và được thông tin tiếp theo theo quy trình.
13. Mục đích, căn cứ, hậu quả, sai số, công bằng, quyền và yêu cầu xem xét của con người.
14. Cho biết trạng thái và kênh xác minh; lưu chi tiết phát hiện nội bộ cho người có thẩm quyền.
15. Không mặc định; cần mục đích lưu, căn cứ, thời hạn, minimization, phân quyền và xử lý yêu cầu quyền.
16. Yêu cầu bằng chứng/kiểm toán, giới hạn ở vai trò tham khảo, chọn giải pháp khác hoặc không triển khai cho quyết định tác động lớn.
17. Dữ liệu thiếu hoặc tín hiệu gián tiếp có thể làm mô hình sai và gây tác động bất cân xứng.
18. Ghi quá nhiều dữ liệu, lộ thông tin người khác, gửi cho bên tạo sinh, lưu lâu hoặc tiết lộ tín hiệu nhạy cảm.
19. Không. PIA/DPIA đánh giá tác động, không tự tạo căn cứ pháp lý.
20. Kết quả và thời điểm, yếu tố chính có căn cứ, giới hạn đáng chú ý và cách kiểm tra/sửa/đề nghị xem xét.

## 29. Ghi nhớ

- **Quyết định tự động** phải được đánh giá theo **vai trò thực tế và hậu quả** đối với cá nhân, không chỉ xem có dùng AI hay không.
- **Giải thích hữu ích** nói đúng kết quả, dữ liệu/tiêu chí có liên quan, giới hạn của mô hình và bước tiếp theo; không dùng lời giải thích nghe hợp lý nhưng không dựa trên bằng chứng.
- **Giải thích kỹ thuật không đồng nghĩa quan hệ nhân quả.** Điểm số, nhãn và độ quan trọng đặc trưng không phải sự thật chắc chắn về con người.
- **Quyền phản hồi và xem xét có ý nghĩa** cần dữ liệu, người có trách nhiệm và khả năng sửa kết quả khi phù hợp; một nút duyệt hình thức không đủ.
- **Minh bạch phải đi cùng Privacy by Design**: giới hạn dữ liệu nguồn, bảo vệ log/bản sao, tránh tiết lộ thông tin của người khác, quản lý bên nhận và vòng đời dữ liệu.
- **Nghĩa vụ cụ thể phụ thuộc pháp luật và tác động**, đặc biệt với xử lý chỉ dựa trên tự động hóa, trẻ em, dữ liệu nhạy cảm hoặc quyết định ảnh hưởng đáng kể.
- Câu hỏi kiểm tra cuối cùng: **“Một người chịu ảnh hưởng có thể hiểu điều gì đã được quyết định, vì sao, thông tin nào có thể sai và họ thực sự có thể làm gì để yêu cầu kiểm tra hoặc sửa kết quả hay không?”**
