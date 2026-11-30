# Dữ liệu nhạy cảm và dữ liệu đặc biệt

## 1. Vì sao cần phân biệt các loại dữ liệu này?

Một dữ liệu trở nên đặc biệt đáng quan tâm khi việc tiết lộ, sử dụng sai mục đích hoặc suy luận từ nó có thể gây ảnh hưởng đáng kể tới **quyền, sự tự chủ, an toàn, cơ hội hoặc danh dự của một cá nhân**. Thông tin về sức khỏe, sinh trắc học, quan điểm chính trị, đời sống tình dục và các dữ liệu có thể dẫn đến phân biệt đối xử là những ví dụ rõ ràng. Tuy nhiên, ngay cả những trường thông tin tưởng như bình thường cũng có thể tạo rủi ro cao khi được ghép nối, sử dụng để lập hồ sơ hoặc thu thập liên tục.

Trong chương **Dữ liệu cá nhân** của chương trình **SECURITY_DATA_PROTECTION_PRIVACY**, bài học này đặt dữ liệu nhạy cảm và dữ liệu đặc biệt vào toàn bộ vòng đời bảo vệ quyền riêng tư: **xác định mục đích → tối thiểu hóa dữ liệu → thông báo minh bạch → xử lý an toàn → chia sẻ có kiểm soát → lưu giữ và xóa → thực hiện quyền → đánh giá tác động**. Đây cũng là điểm khởi đầu để áp dụng **Privacy by Design** cho các tính năng sản phẩm.

Sau khi học, người học có thể:

1. Phân biệt **dữ liệu cá nhân**, **dữ liệu cá nhân nhạy cảm**, **các nhóm dữ liệu đặc biệt theo luật** và **dữ liệu có rủi ro cao theo ngữ cảnh**.
2. Nhận diện thông tin nhạy cảm **trực tiếp, gián tiếp, được suy luận hoặc hình thành qua kết hợp dữ liệu**.
3. Giải thích vì sao việc xử lý những dữ liệu này cần kiểm tra mục đích, cơ sở pháp lý, điều kiện bổ sung và quyền của cá nhân.
4. Đề xuất biện pháp bảo vệ từ thiết kế đến khi xóa dữ liệu.
5. Đánh giá tình huống trong nền tảng học trực tuyến, đặc biệt khi có trẻ em, thông tin hỗ trợ học tập, sinh trắc học, phân tích hành vi và nhà cung cấp bên ngoài.

> **Lưu ý thuật ngữ:** “Dữ liệu nhạy cảm” và “dữ liệu đặc biệt” không phải hai nhãn pháp lý có định nghĩa giống nhau ở mọi quốc gia. Ví dụ, GDPR của Liên minh châu Âu dùng thuật ngữ *special categories of personal data* (các loại dữ liệu cá nhân đặc biệt), trong khi các quy định của Việt Nam sử dụng thuật ngữ **dữ liệu cá nhân nhạy cảm**. Khi áp dụng thực tế, phải đối chiếu văn bản pháp luật đang có hiệu lực, phạm vi áp dụng và các định nghĩa cụ thể. Các bảng trong bài là khung học tập, không thay thế việc phân loại pháp lý cho một hệ thống cụ thể.

## 2. Bốn khái niệm thường bị nhầm lẫn

### 2.1. Dữ liệu cá nhân

Là thông tin liên quan đến một cá nhân đã được xác định hoặc có thể xác định, theo định nghĩa của luật áp dụng. Cá nhân có thể được xác định **trực tiếp** qua họ tên, thông tin nhận dạng, hoặc **gián tiếp** qua một mã người dùng, lịch sử thiết bị hay sự kết hợp các thuộc tính.

Ví dụ ở nền tảng học tập: tên người học, email, số điện thoại, mã tài khoản, lịch sử đăng nhập, tiến độ học gắn với tài khoản. Không cần phải chứa họ tên mới là dữ liệu cá nhân.

### 2.2. Dữ liệu cá nhân nhạy cảm

Là một nhóm dữ liệu cá nhân mà việc xử lý hoặc lộ lọt có nguy cơ đáng kể ảnh hưởng đến quyền và lợi ích của con người, và có thể được luật xác định bằng một danh mục cụ thể. Một số hệ thống quy định yêu cầu điều kiện, biện pháp và thủ tục bổ sung khi xử lý nhóm này.

Ví dụ có thể gồm dữ liệu sức khỏe, thông tin sinh trắc dùng để nhận dạng, đời sống tình dục, hoặc vị trí được theo dõi liên tục. **Danh sách chính thức phụ thuộc pháp luật áp dụng**: không được tự biến các ví dụ thành định nghĩa luật của mọi nơi.

### 2.3. Các loại dữ liệu cá nhân đặc biệt (*special categories*)

Trong **GDPR, Điều 9**, “special categories” chỉ một danh mục pháp lý cụ thể, gồm dữ liệu tiết lộ chủng tộc hoặc nguồn gốc dân tộc; quan điểm chính trị; tín ngưỡng tôn giáo hoặc triết học; tư cách thành viên công đoàn; dữ liệu di truyền; dữ liệu sinh trắc học được xử lý nhằm nhận dạng duy nhất một người; dữ liệu sức khỏe; và dữ liệu về đời sống tình dục hoặc xu hướng tính dục.

Điểm quan trọng:

- Đây là **thuật ngữ của một khuôn khổ pháp lý**, không phải tên gọi chung cho bất kỳ dữ liệu nào “quan trọng”.
- Dữ liệu về **án tích và hành vi phạm tội** được GDPR điều chỉnh ở **Điều 10**, là chế độ riêng, không tự động nằm trong danh mục Điều 9.
- Thông tin tài chính, số hộ chiếu, vị trí, dữ liệu của trẻ em hoặc điểm học tập có thể tạo rủi ro đáng kể và có yêu cầu bảo vệ riêng, nhưng **không vì thế tự động là dữ liệu thuộc Điều 9 GDPR**.
- Với dữ liệu sinh trắc, **mục đích nhận dạng duy nhất** là yếu tố quan trọng để xác định phạm vi của loại dữ liệu đặc biệt này theo GDPR.

### 2.4. Dữ liệu có rủi ro cao theo bối cảnh

Không phải mọi rủi ro privacy đều xuất phát từ một danh mục luật định. Dữ liệu vị trí của một người trong nhiều tháng, lịch sử tìm kiếm, hồ sơ điểm số, trạng thái vay nợ hoặc quyết định tự động về cơ hội học tập có thể gây hậu quả lớn trong **một cách sử dụng cụ thể**.

Vì vậy, tổ chức phải đánh giá **hai chiều**:

1. **Phân loại pháp lý:** loại dữ liệu này có thuộc danh mục cần điều kiện hoặc nghĩa vụ đặc biệt theo luật áp dụng không?
2. **Phân loại rủi ro:** nếu dữ liệu bị lộ, bị kết hợp, bị suy luận hoặc bị dùng sai mục đích thì cá nhân có thể bị ảnh hưởng thế nào?

| Nhãn | Xác định bằng gì? | Ví dụ | Hàm ý kiểm soát |
| --- | --- | --- | --- |
| Dữ liệu cá nhân | Liên quan đến người đã hoặc có thể xác định | Email, mã tài khoản | Yêu cầu privacy cơ bản trong toàn bộ vòng đời |
| Dữ liệu nhạy cảm theo luật áp dụng | Định nghĩa và danh mục luật liên quan | Dữ liệu sức khỏe trong nhiều khuôn khổ | Kiểm tra điều kiện và nghĩa vụ bổ sung |
| Dữ liệu đặc biệt theo GDPR | Danh mục tại Điều 9, kèm tiêu chí tương ứng | Dữ liệu di truyền, quan điểm chính trị | Cần cơ sở xử lý theo Điều 6 và điều kiện Điều 9 phù hợp khi GDPR áp dụng |
| Dữ liệu rủi ro cao theo ngữ cảnh | Tác động, quy mô, phương thức và khả năng lạm dụng | Theo dõi vị trí liên tục của trẻ em | Gia tăng biện pháp bảo vệ và xem xét đánh giá tác động |

Một tập dữ liệu có thể đồng thời thuộc nhiều hàng. **Hãy gắn nhãn cả loại dữ liệu và mức độ rủi ro của hoạt động xử lý**, thay vì chỉ dùng một cột “nhạy cảm: có/không”.

## 3. Nhận diện dữ liệu nhạy cảm: thông tin hiển thị và thông tin suy ra

### 3.1. Dữ liệu trực tiếp

Đây là dữ liệu có nội dung tự thân cho thấy một đặc điểm riêng tư:

| Nhóm thông tin | Ví dụ | Rủi ro có thể phát sinh |
| --- | --- | --- |
| Sức khỏe | Bệnh án, chẩn đoán, kết quả xét nghiệm, nhu cầu hỗ trợ liên quan đến sức khỏe | Kỳ thị, phân biệt đối xử, mất riêng tư |
| Sinh trắc học | Mẫu vân tay hoặc mẫu khuôn mặt dùng để xác thực/nhận dạng | Không dễ thay thế nếu bị xâm phạm; nguy cơ theo dõi |
| Di truyền | Dữ liệu phân tích gen liên quan một người | Tiết lộ thông tin sức khỏe, quan hệ gia đình |
| Niềm tin/quan điểm | Tôn giáo, quan điểm chính trị, tư cách công đoàn | Kỳ thị, theo dõi, hạn chế cơ hội |
| Đời sống cá nhân | Dữ liệu về đời sống tình dục hoặc xu hướng tính dục | Lộ thông tin riêng tư, đe dọa an toàn |
| Tài chính và định danh có mức ảnh hưởng cao | Thông tin tài khoản ngân hàng, thông tin thanh toán, giấy tờ định danh | Gian lận, chiếm đoạt, mạo danh |
| Vị trí chi tiết | Lịch sử GPS hoặc vị trí gần như thời gian thực | Theo dõi hành vi, suy luận nơi ở và thói quen |

**Chú ý:** Bảng này mô tả các nhóm cần thận trọng về quyền riêng tư, **không phải một danh sách “special categories” hợp nhất của tất cả hệ thống pháp luật**. Chẳng hạn, vị trí và dữ liệu tài chính không tự động là dữ liệu đặc biệt Điều 9 GDPR.

### 3.2. Dữ liệu được suy luận

Một hệ thống không nhất thiết phải hỏi “Bạn có bệnh gì?” mới xử lý thông tin về sức khỏe. Khi thuật toán dùng lịch sử tìm kiếm, nội dung khóa học đã xem hoặc tương tác của người dùng để **suy đoán tình trạng sức khỏe, niềm tin hoặc đặc điểm nhạy cảm**, kết quả suy đoán có thể tạo rủi ro tương đương thông tin được khai báo.

Ví dụ:

- Người học liên tục truy cập bài học hỗ trợ một chứng bệnh; hệ thống gắn nhãn “có thể mắc bệnh X”.
- Tập dữ liệu về địa điểm lui tới cho phép suy ra nơi sinh hoạt tôn giáo.
- Lịch sử hoạt động và tương tác tạo ra suy đoán về quan điểm chính trị hoặc đời sống riêng tư.
- Điểm số, tần suất đăng nhập và dữ liệu hành vi bị dùng để suy ra “người học có vấn đề tâm lý” mà không có đánh giá chuyên môn.

Những suy đoán **có thể sai** nhưng vẫn gây hậu quả nếu được dùng để ra quyết định hoặc chia sẻ. Vì vậy, không nên coi dữ liệu suy luận là “vô hại” chỉ vì không được người dùng khai báo trực tiếp.

### 3.3. Dữ liệu kết hợp và nguy cơ tái nhận dạng

Một mã học viên riêng lẻ có thể không nói gì về sức khỏe. Nhưng **mã học viên + danh sách khóa học chuyên sâu về một bệnh + lịch sử truy cập + tài khoản liên hệ** có thể tiết lộ thông tin nhạy cảm. Tương tự, dữ liệu đã bỏ tên vẫn có thể liên kết với cá nhân qua các điểm dữ liệu khác.

Phân biệt:

- **Ẩn trường hiển thị (masking):** che một phần trên màn hình; dữ liệu gốc vẫn còn.
- **Bút danh hóa (pseudonymization):** thay định danh trực tiếp bằng mã và kiểm soát thông tin liên kết; dữ liệu vẫn có thể là dữ liệu cá nhân.
- **Ẩn danh hóa (anonymization):** xử lý để không thể nhận dạng cá nhân theo tiêu chí pháp lý và khả năng tái nhận dạng được đánh giá trong hoàn cảnh thực tế; không thể chỉ khẳng định do đã xóa cột tên.
- **Tổng hợp (aggregation):** chỉ hiển thị số liệu theo nhóm; vẫn phải xem nhóm có quá nhỏ hoặc có thể suy ngược cá nhân hay không.

Ví dụ, công bố rằng “100% người học trong nhóm hai người đã tham gia khóa tư vấn sức khỏe” vẫn có thể tiết lộ thông tin, dù không có tên nào trong bảng.

## 4. Vì sao ngữ cảnh quyết định mức độ rủi ro?

Giá trị của cùng một trường dữ liệu thay đổi theo **mục đích, người nhận, thời gian, độ chính xác, quy mô và hậu quả dự kiến**.

| Dữ liệu | Cách sử dụng | Mức quan tâm privacy |
| --- | --- | --- |
| Vị trí | Chọn thành phố học tập do người học chủ động nhập để hiển thị múi giờ | Có thể tương đối giới hạn |
| Vị trí | Thu GPS chính xác mỗi phút và lưu nhiều tháng | Cao: có thể theo dõi lịch trình cá nhân |
| Ảnh | Hình đại diện tự tải lên | Có rủi ro riêng tư, cần kiểm soát truy cập |
| Ảnh | Trích đặc trưng khuôn mặt để nhận dạng duy nhất | Có thể phát sinh chế độ bảo vệ sinh trắc và rủi ro cao hơn |
| Kết quả học tập | Hiển thị điểm cho chính người học | Cần phân quyền phù hợp |
| Kết quả học tập | Dùng điểm và suy luận sức khỏe để phân nhóm cơ hội học tập | Nguy cơ bất công, phân biệt đối xử và lộ suy luận nhạy cảm |

Câu hỏi đánh giá nên bao gồm:

- **Đối tượng:** dữ liệu liên quan tới người lớn, trẻ em hoặc nhóm dễ bị tổn thương?
- **Quy mô:** vài bản ghi hay dữ liệu liên tục của hàng triệu người?
- **Độ chi tiết:** dữ liệu tổng hợp hay vị trí/sự kiện tới từng giây?
- **Khả năng kết hợp:** bên nhận có tập dữ liệu khác để tái nhận dạng hay suy luận không?
- **Quyết định ảnh hưởng:** dữ liệu có ảnh hưởng tới cơ hội học, việc làm, chăm sóc sức khỏe, tài chính hoặc quyền lợi quan trọng?
- **Mức đảo ngược:** nếu thông tin bị lộ, người đó có thể đổi mật khẩu; nhưng có thể “đổi” khuôn mặt, dấu vân tay hoặc dữ liệu di truyền hay không?

Một hệ thống tốt đánh giá rủi ro theo **hoạt động xử lý cụ thể**, không tự động suy ra an toàn từ tên một cột dữ liệu.

## 5. Quy trình phân loại dữ liệu trước khi thiết kế tính năng

Bước phân loại nên diễn ra **trước khi thu thập dữ liệu** và được cập nhật khi mục đích, thuật toán, nhà cung cấp hoặc cách chia sẻ thay đổi.

~~~mermaid
flowchart TD
    A[Trường dữ liệu hoặc kết quả suy luận] --> B{Có liên quan đến cá nhân đã hoặc có thể xác định?}
    B -->|Không| C[Đánh giá khả năng liên kết và tái nhận dạng]
    C --> D{Vẫn có thể xác định cá nhân?}
    D -->|Có| E[Đối xử như dữ liệu cá nhân]
    D -->|Không| F[Kiểm tra rủi ro công bố và suy ngược]
    B -->|Có| E
    E --> G[Đối chiếu danh mục và điều kiện của luật áp dụng]
    G --> H[Đánh giá độ nhạy và rủi ro theo bối cảnh]
    H --> I[Xác định kiểm soát, chủ sở hữu và thời hạn]
    I --> J[Phê duyệt trước xử lý và ghi nhận vào data inventory]
~~~

Thực hiện theo sáu bước:

1. **Mô tả dữ liệu thật:** nguồn, trường dữ liệu, định dạng, độ chính xác, khả năng liên kết và kết quả suy luận được sinh ra.
2. **Xác định cá nhân:** xem có thể nhận dạng trực tiếp hoặc gián tiếp qua hệ thống/bên nhận nào.
3. **Đối chiếu luật:** kiểm tra dữ liệu có thuộc nhóm nhạy cảm, đặc biệt, trẻ em hoặc nghĩa vụ riêng nào trong từng nơi xử lý không.
4. **Đánh giá mục đích và tác động:** xác định việc sử dụng sai có thể gây hậu quả gì, không chỉ ước tính khả năng bị tấn công.
5. **Chọn biện pháp bảo vệ:** giảm dữ liệu, hạn chế mục đích, phân quyền, mã hóa, hạn chế chia sẻ, giới hạn lưu giữ, cơ chế quyền.
6. **Ghi quyết định và rà soát:** lưu người chịu trách nhiệm, cơ sở đánh giá, các điều kiện thực hiện và tình huống phải đánh giá lại.

Một mẫu danh mục thực hành:

~~~yaml
# Mẫu minh họa, không phải định dạng bắt buộc của một hệ thống cụ thể.
dataset: learner_accessibility_requests
data_subjects: ["người học"]
fields:
  - name: requested_accommodation
    may_reveal_health_information: true
  - name: learner_id
    directly_or_indirectly_identifying: true
purpose: "Cung cấp hỗ trợ học tập theo yêu cầu của người học"
classification:
  personal_data: true
  legal_sensitive_category: "Cần đối chiếu luật áp dụng và nội dung thực tế"
  contextual_risk: high
owner: "Bộ phận phụ trách hỗ trợ học tập"
access: "Nhân sự được chỉ định theo nhu cầu công việc"
sharing: "Chỉ bên cần thực hiện hỗ trợ và có điều kiện phù hợp"
retention: "Theo lịch lưu giữ được phê duyệt"
deletion: "Đã xác định quy trình và các hệ thống liên quan"
review_trigger: "Thay đổi mục đích, dữ liệu hoặc nhà cung cấp"
~~~

Nhãn phân loại trong metadata nên theo **tập dữ liệu, trường hoặc luồng xử lý** tùy mô hình quản trị, và cần phản ánh cách sử dụng thực tế. Gắn nhãn ở cấp CSDL mà không xét bản xuất CSV hoặc bản sao lưu dễ để lọt phạm vi kiểm soát.

## 6. Mục đích xử lý, cơ sở pháp lý và điều kiện bổ sung

Tính nhạy cảm **không tự tạo ra quyền xử lý**. Tổ chức phải xác định hoạt động xử lý có mục đích rõ ràng, cơ sở pháp lý phù hợp, đồng thời đáp ứng điều kiện bổ sung nếu luật áp dụng yêu cầu.

### 6.1. Mỗi mục đích cần được đánh giá riêng

Ví dụ một ứng dụng học tập muốn xử lý thông tin liên quan sức khỏe để:

- Cho phép người học yêu cầu hình thức hỗ trợ phù hợp.
- Phân tích thống kê để cải thiện khả năng tiếp cận, với mức dữ liệu tối thiểu.
- Tự động phân loại người học theo “mức độ rủi ro sức khỏe”.
- Chia sẻ hồ sơ với đối tác tiếp thị.

Đây là **bốn mục đích khác nhau**. Việc cá nhân tự gửi yêu cầu hỗ trợ **không tự động cho phép** ba hoạt động còn lại. Việc tiếp tục xử lý cho mục đích mới phải được đánh giá về tính tương thích, cơ sở pháp lý và điều kiện áp dụng, thông báo và lựa chọn của cá nhân.

### 6.2. Đồng ý không phải lời giải mặc định

Trong một số chế độ pháp lý, xử lý loại dữ liệu nhạy cảm yêu cầu **sự đồng ý đáp ứng điều kiện đặc biệt** hoặc căn cứ khác được pháp luật cho phép. Dù có sự đồng ý, tổ chức vẫn phải cân nhắc sự cần thiết, an toàn, lưu giữ và quyền của cá nhân.

Dưới GDPR, khi xử lý dữ liệu thuộc Điều 9, cần xem xét **cơ sở pháp lý theo Điều 6** đồng thời với **một ngoại lệ/điều kiện hợp lệ theo Điều 9(2)**. Ví dụ, “đồng ý rõ ràng” (*explicit consent*) là một trong những điều kiện có thể áp dụng, **không phải điều kiện duy nhất và không tự động đủ cho mọi bối cảnh**. Những điều kiện khác có phạm vi, giới hạn và yêu cầu riêng. Với các chế độ pháp lý khác, phải tra quy định tương ứng, không sao chép nguyên mô hình GDPR.

Hãy kiểm tra:

- Cá nhân có hiểu **loại dữ liệu nhạy cảm nào** được dùng và cho mục đích nào không?
- Căn cứ xử lý có thật sự phù hợp với quan hệ giữa tổ chức và cá nhân không?
- Có điều kiện bổ sung về thông báo, hồ sơ, xác minh, bên nhận hoặc giới hạn xử lý không?
- Người dùng có thể từ chối/rút lại lựa chọn khi có quyền làm như vậy không? Hệ thống có thực thi được không?
- Nếu một mục đích không còn hợp lệ, dữ liệu liên quan có ngừng được sử dụng và được xử lý tiếp theo đúng nghĩa vụ không?

**Tránh giả định:** “Dữ liệu do người dùng tự công khai thì ai cũng được khai thác”, “người dùng đã đăng ký nên mặc nhiên đồng ý xử lý mọi dữ liệu nhạy cảm” hoặc “đã mã hóa thì không cần căn cứ pháp lý”.

## 7. Giảm thu thập ngay từ đầu: Privacy by Design và Privacy by Default

Với dữ liệu nhạy cảm, câu hỏi đầu tiên thường là **có thể đạt mục đích mà không thu thập loại dữ liệu này hay không?**

### 7.1. Các lựa chọn theo mức xâm nhập quyền riêng tư

| Nhu cầu nghiệp vụ | Cách thu thập nhiều dữ liệu | Phương án ít dữ liệu hơn cần xem xét |
| --- | --- | --- |
| Hỗ trợ người học gặp khó khăn về khả năng tiếp cận | Yêu cầu toàn bộ bệnh án | Hỏi trực tiếp loại hỗ trợ cần thiết, không hỏi chẩn đoán nếu không cần |
| Xác nhận độ tuổi đủ điều kiện | Lưu ảnh giấy tờ tùy thân vô thời hạn | Xác nhận đạt ngưỡng tuổi hoặc kết quả xác minh tối thiểu nếu phù hợp |
| Đăng nhập an toàn | Tạo cơ sở dữ liệu trung tâm chứa ảnh khuôn mặt gốc | Xem xét xác thực thiết bị hoặc phương án không lưu mẫu sinh trắc tập trung |
| Theo dõi hiệu quả một khóa học | Lưu mọi thao tác và phiên học vô thời hạn | Lưu sự kiện cần thiết hoặc chỉ số tổng hợp với thời hạn rõ |
| Sắp xếp lịch học theo múi giờ | Theo dõi GPS liên tục | Cho chọn múi giờ hoặc địa phương ở mức đủ dùng |

Phương án ít dữ liệu **không luôn luôn khả thi**, nhưng cần được cân nhắc và ghi lý do trước khi chọn phương án xâm nhập hơn. Khi cần dữ liệu nhạy cảm để phục vụ lợi ích hợp lệ của người học, hãy thiết kế để những người không liên quan không thể nhìn thấy và để mục đích không bị mở rộng tùy tiện.

### 7.2. Mặc định bảo vệ quyền riêng tư

Các mặc định phù hợp có thể gồm:

- Không bật sẵn chức năng cá nhân hóa có xử lý dữ liệu nhạy cảm khi chưa đáp ứng điều kiện áp dụng.
- Không yêu cầu nhập thông tin sức khỏe hoặc định danh chi tiết nếu tính năng cốt lõi không cần.
- Chỉ truy cập dữ liệu khi nhân sự thực hiện đúng nhiệm vụ.
- Không đưa dữ liệu thật vào môi trường thử nghiệm, demo, log gỡ lỗi hoặc công cụ phân tích không được phê duyệt.
- Đặt thời hạn sử dụng/xóa cho dữ liệu tạm thời ngay trong kiến trúc.
- Không chia sẻ dữ liệu với SDK hoặc bên thứ ba nếu chưa kiểm tra luồng, mục đích và nghĩa vụ liên quan.

### 7.3. Bằng chứng thiết kế

Một quyết định Privacy by Design có giá trị khi lưu được: **mục đích, dữ liệu thật, phương án ít dữ liệu hơn, cơ sở xử lý, các kiểm soát, cách kiểm thử và người phê duyệt**. Một ô “đã tuân thủ privacy” không thay thế bằng chứng kỹ thuật rằng chức năng ngừng thu thập khi người dùng tắt lựa chọn tương ứng.

## 8. Kiểm soát kỹ thuật theo nguyên tắc phòng thủ nhiều lớp

Bảo vệ dữ liệu nhạy cảm không thể dựa vào một mật khẩu hoặc một cờ phân loại. Các biện pháp nên tương xứng với tác động có thể xảy ra, loại dữ liệu và kiến trúc.

| Lớp kiểm soát | Câu hỏi kiểm tra | Ví dụ thực thi |
| --- | --- | --- |
| Phân tách dữ liệu | Có cần đặt dữ liệu nhạy cảm cạnh hồ sơ phổ thông? | Kho/bảng riêng, liên kết qua định danh có kiểm soát |
| Phân quyền | Ai thật sự cần đọc/ghi/xuất dữ liệu? | Quyền tối thiểu; kiểm tra quyền ở API và tầng dữ liệu |
| Kiểm soát theo ngữ cảnh | Quyền truy cập có bị giới hạn theo mục đích/case? | Quyền theo nhiệm vụ, có phê duyệt và hết hạn |
| Mã hóa | Dữ liệu được bảo vệ khi truyền/lưu? | TLS phù hợp, mã hóa lưu trữ và quản trị khóa |
| Quản lý khóa/bí mật | Ai có thể giải mã và thay đổi khóa? | Kho quản lý khóa, tách quyền, luân chuyển phù hợp |
| Ghi log | Có phát hiện truy cập bất thường mà không lộ nội dung? | Nhật ký ai, lúc nào, thao tác gì; không log dữ liệu gốc |
| Bảo vệ ở giao diện | Người không liên quan có nhìn thấy nhầm? | Che trường, phân quyền export, ngăn trả thừa dữ liệu qua API |
| Sao lưu và khôi phục | Bản sao có cùng mức bảo vệ? | Mã hóa, giới hạn quyền, vòng đời sao lưu và thử khôi phục |
| Phân tích và ML/AI | Dữ liệu có bị tái sử dụng để suy luận ngoài mục đích? | Hạn chế thuộc tính, đánh giá mô hình, ràng buộc đầu ra và bên nhận |
| Phát triển/kiểm thử | Có dữ liệu nhạy cảm thật trong log hoặc seed? | Dữ liệu tổng hợp/mô phỏng, che dữ liệu theo quy trình |

**Ví dụ thiết kế truy cập:** Một nhân viên hỗ trợ cần biết “người học cần phụ đề”, nhưng không nhất thiết cần biết chẩn đoán hoặc văn bản hồ sơ y tế. Hệ thống có thể lưu riêng bằng chứng hỗ trợ khi thực sự cần và chỉ hiển thị hướng dẫn hỗ trợ cho người thực hiện.

Một cách suy nghĩ khi xét quyền:

~~~text
Được phép đọc dữ liệu nhạy cảm khi và chỉ khi:
  - tài khoản đã được xác thực;
  - vai trò và nhiệm vụ được phê duyệt cho mục đích cụ thể;
  - người đó thực sự có quan hệ công việc với hồ sơ;
  - quyền còn hiệu lực và các điều kiện bổ sung được đáp ứng;
  - hành động truy cập được kiểm soát và ghi nhận phù hợp.
Nếu một điều kiện không đạt: từ chối và ghi sự kiện an toàn.
~~~

Đây là **mô hình nguyên tắc**, không phải đoạn mã có thể dùng ngay cho mọi hệ thống. Cần đánh giá cả quyền ở màn hình quản trị, API, truy vấn trực tiếp, file export và công cụ báo cáo để tránh đường đi tắt vượt kiểm soát.

## 9. Chia sẻ, chuyển dữ liệu và nhà cung cấp

Dữ liệu nhạy cảm có thể rời hệ thống qua nhiều đường: API, webhooks, tệp CSV, email hỗ trợ, hệ thống phân tích, công cụ giám sát, công cụ AI, dịch vụ đám mây và nhà thầu phụ.

Trước khi chia sẻ, trả lời ít nhất tám câu hỏi:

1. **Bên nhận là ai**, giữ vai trò và trách nhiệm pháp lý nào?
2. **Mục đích nào** yêu cầu chia sẻ? Có cần dữ liệu nhạy cảm thật không?
3. **Trường nào được gửi** và payload có chứa thêm IP, mã thiết bị, token hoặc dữ liệu suy luận không?
4. **Bên nhận ở đâu**, có truy cập hoặc lưu trữ xuyên biên giới không?
5. **Bên nhận được dùng dữ liệu cho mục đích riêng** hoặc dùng để huấn luyện mô hình không?
6. **Nhà thầu phụ** có được phép tiếp cận không, và có cơ chế giám sát không?
7. **Khi cá nhân thay đổi lựa chọn hoặc yêu cầu xóa**, hệ thống và bên nhận xử lý ra sao?
8. **Khi xảy ra sự cố**, bên nào phát hiện, thông báo, khắc phục và cung cấp bằng chứng?

Với nhà cung cấp, cần kiểm tra hợp đồng, điều kiện xử lý dữ liệu, chính sách lưu giữ, biện pháp bảo mật, quyền kiểm tra hoặc báo cáo, hỗ trợ thực hiện quyền, xử lý sự cố và quy trình kết thúc dịch vụ. **Tên thương mại của công cụ không phải bằng chứng** về luồng dữ liệu thực tế; hãy kiểm tra cấu hình và dữ liệu gửi đi.

Ví dụ: Một hệ thống tự động tóm tắt phiếu hỗ trợ học tập bằng dịch vụ AI. Nếu nội dung chứa thông tin sức khỏe, câu hỏi không chỉ là “AI có giỏi tóm tắt không?”, mà là: **có cần gửi thông tin này không; dữ liệu được chuyển tới ai; có được lưu hoặc dùng lại không; điều kiện pháp lý và thông báo đã đáp ứng chưa; có phương án xử lý nội bộ hoặc loại bỏ thông tin nhận dạng không?**

## 10. Lưu giữ, xóa và kiểm soát bản sao

Dữ liệu nhạy cảm thường có chi phí rủi ro cao nếu tồn tại quá lâu. Vì vậy, hãy xác định thời hạn lưu giữ dựa trên mục đích, yêu cầu pháp lý và nhu cầu kiểm chứng, thay vì mặc định “giữ mãi”.

### 10.1. Bản đồ lưu giữ cần đầy đủ

~~~mermaid
flowchart LR
    A[Người cung cấp dữ liệu] --> B[(Kho nghiệp vụ)]
    B --> C[(Hệ thống hỗ trợ)]
    B --> D[(Log và phân tích)]
    B --> E[(Sao lưu)]
    B --> F[Nhà cung cấp được phép]
    C --> G[Quy trình lưu giữ và xóa]
    D --> G
    E --> G
    F --> G
    B --> G
~~~

Các kho này có thể có thời hạn và cơ chế xóa khác nhau, nhưng tất cả cần xuất hiện trong **bản đồ dữ liệu** và **lịch lưu giữ**. Có thể tồn tại nghĩa vụ lưu giữ bắt buộc hoặc ngoại lệ hợp pháp; phải xác minh trước khi kết luận yêu cầu xóa nào cũng được thực hiện ngay và toàn bộ.

### 10.2. Quy trình xóa có thể kiểm chứng

- Tìm tất cả bản chính và bản sao chứa thông tin liên quan.
- Xác định dữ liệu đủ điều kiện xóa, dữ liệu phải tiếp tục giữ theo nghĩa vụ áp dụng, và phần có thể hạn chế xử lý.
- Tự động xóa hoặc vô danh hóa phù hợp khi hết thời hạn; kiểm tra nguy cơ tái nhận dạng.
- Cập nhật chỉ mục, bộ nhớ đệm, báo cáo, hàng đợi và bên nhận nếu có.
- Quản lý chu kỳ bản sao lưu và nguy cơ dữ liệu “sống lại” khi khôi phục.
- Lưu bằng chứng tối thiểu về yêu cầu, bước xử lý, kết quả và ngoại lệ.

**Ẩn một bản ghi khỏi giao diện không có nghĩa là đã xóa.** Tương tự, thay tên người học thành “anonymous” không chứng minh rằng dữ liệu đã trở nên vô danh nếu định danh còn nối được qua hệ thống khác.

## 11. Quyền của chủ thể dữ liệu khi thông tin nhạy cảm được xử lý

Người có dữ liệu cần biết **đang xử lý gì, vì mục đích gì, trong những hệ thống nào và họ có lựa chọn nào theo pháp luật áp dụng**. Tùy khuôn khổ, các quyền có thể gồm được thông tin, truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối và rút lại sự đồng ý khi phù hợp.

Với dữ liệu nhạy cảm, việc thực hiện quyền cần có thêm sự cẩn trọng:

- **Xác minh danh tính tương xứng:** tránh để người khác giả mạo và nhận hồ sơ nhạy cảm; đồng thời không đòi thêm thông tin nhạy cảm không cần thiết để xác minh.
- **Kênh phản hồi bảo mật:** không gửi bệnh án, bản ghi sinh trắc hoặc hồ sơ riêng tư qua email thông thường nếu chưa đánh giá biện pháp bảo vệ phù hợp.
- **Giới hạn người xử lý yêu cầu:** nhân viên hỗ trợ phổ thông có thể theo dõi trạng thái nhưng không nhất thiết thấy nội dung nhạy cảm.
- **Tìm dữ liệu suy luận:** yêu cầu truy cập hoặc xóa có thể liên quan cả nhãn do mô hình tạo và các bản sao liên quan.
- **Đối chiếu ngoại lệ, thời hạn và phạm vi:** không hứa mọi yêu cầu luôn được đáp ứng theo cùng cách hoặc cùng thời gian.
- **Ghi bằng chứng tối thiểu:** ngày tiếp nhận, loại yêu cầu, người thực hiện, hệ thống xử lý, quyết định và phản hồi; tránh tạo một kho hỗ trợ chứa lại toàn bộ dữ liệu nhạy cảm.

Một tình huống thực tế: người học từng gửi thông tin về nhu cầu hỗ trợ học tập và sau đó yêu cầu xóa. Bộ phận hỗ trợ cần biết **nơi nào đang lưu phiếu hỗ trợ, ai tiếp cận, những tài liệu đã chuyển cho bên thứ ba, khả năng xóa và nghĩa vụ lưu giữ**. Chỉ xóa thông báo trong hộp thư hỗ trợ không đủ chứng minh yêu cầu đã được xử lý.

## 12. Đánh giá tác động quyền riêng tư (PIA/DPIA)

**Privacy Impact Assessment (PIA)** là cách có cấu trúc để đánh giá một hoạt động xử lý ảnh hưởng thế nào đến cá nhân và cần giảm thiểu rủi ro ra sao. **Data Protection Impact Assessment (DPIA)** là thuật ngữ có yêu cầu pháp lý cụ thể ở một số khuôn khổ, ví dụ GDPR đối với một số hoạt động có rủi ro cao. Không phải mọi hoạt động có dữ liệu nhạy cảm đều tự động tuân theo cùng một mẫu hoặc ngưỡng DPIA ở mọi nơi.

Những tín hiệu cần sàng lọc sớm gồm:

- Xử lý dữ liệu sức khỏe, sinh trắc hoặc dữ liệu khác có tính nhạy cảm cao.
- Dữ liệu liên quan đến trẻ em hoặc những người dễ bị tổn thương.
- Quy mô lớn, kéo dài hoặc theo dõi có hệ thống.
- Kết hợp nhiều nguồn tạo suy luận về đặc điểm nhạy cảm.
- Phân loại, chấm điểm hoặc ra quyết định tự động ảnh hưởng đáng kể đến cá nhân.
- Chia sẻ qua nhiều bên, chuyển dữ liệu xuyên biên giới hoặc triển khai công nghệ mới làm thay đổi khả năng theo dõi/nhận dạng.

Các bước đánh giá:

1. **Mô tả xử lý:** mục đích, loại dữ liệu, đối tượng, vai trò, luồng, thời hạn, hệ thống và nhà cung cấp.
2. **Xem tính cần thiết và tương xứng:** có cách đạt mục tiêu với ít dữ liệu hơn hoặc mức nhận dạng thấp hơn không?
3. **Xác định tổn hại tiềm năng:** phân biệt đối xử, lộ bệnh án, gian lận, theo dõi, hạn chế quyền hoặc rủi ro thể chất.
4. **Phân tích khả năng và mức độ ảnh hưởng:** xét cả quy mô, năng lực bên nhận, khả năng kết hợp và tính khó đảo ngược.
5. **Đề xuất kiểm soát:** kỹ thuật, quy trình, pháp lý, hợp đồng, lựa chọn và phương án thay thế.
6. **Ghi rủi ro còn lại và quyết định:** ai chấp thuận, điều kiện phát hành, lịch xem xét lại, nghĩa vụ tham vấn nếu có theo luật.

### Minh họa sổ rủi ro

| Sự kiện | Tổn hại có thể xảy ra | Hành động giảm thiểu |
| --- | --- | --- |
| Ảnh khuôn mặt và mẫu sinh trắc bị truy cập trái phép | Khó thu hồi đặc trưng sinh học, nguy cơ mạo danh hoặc theo dõi | Xem lại nhu cầu sinh trắc; tránh lưu tập trung nếu có thể; giới hạn và giám sát truy cập |
| Hệ thống suy luận tình trạng tâm lý từ hành vi học tập | Gắn nhãn sai, kỳ thị và ảnh hưởng cơ hội học | Không suy luận nếu không cần; giới hạn mục đích và kiểm tra tác động |
| Hồ sơ hỗ trợ học tập được xuất qua CSV | Dữ liệu sức khỏe hoặc nhu cầu riêng tư lan rộng | Giới hạn quyền export, làm sạch cột, quản lý thời hạn và kênh chuyển |
| Nhà cung cấp dùng dữ liệu cho mục đích không được phê duyệt | Mất kiểm soát hoặc tái sử dụng thông tin nhạy cảm | Giới hạn hợp đồng, xác minh cấu hình và giám sát bên nhận |

Đừng chỉ dán nhãn “rủi ro thấp/trung bình/cao”. Một đánh giá tốt nêu **đối tượng bị ảnh hưởng, cách tổn hại có thể diễn ra, bằng chứng về kiểm soát và quyết định xử lý**. Nếu rủi ro còn lại không thể được xử lý hoặc chấp nhận hợp lệ theo quy trình áp dụng, phải đưa ra quyết định ở cấp có thẩm quyền trước khi triển khai.

## 13. Các tình huống điển hình trong nền tảng học tập

### Tình huống A: Ghi nhận yêu cầu hỗ trợ học tập

Người học đề nghị cung cấp phụ đề hoặc thêm thời gian làm bài vì lý do sức khỏe. Nhân viên gợi ý tải lên toàn bộ hồ sơ bệnh án để tiện xác minh.

**Vấn đề:** hồ sơ có thể chứa nhiều thông tin sức khỏe không cần thiết; nếu đưa vào hệ thống hỗ trợ chung, dữ liệu có thể tiếp cận được bởi nhiều nhân viên.

**Cách xử lý theo Privacy by Design:**

1. Xác định chính xác **thông tin cần để quyết định hình thức hỗ trợ**; xem có thể tiếp nhận yêu cầu hỗ trợ mà không cần chẩn đoán không.
2. Nếu bằng chứng nhạy cảm thực sự cần thiết, xác định căn cứ/điều kiện xử lý và thông báo rõ ai xem, vì sao, giữ bao lâu.
3. Đặt quyền hạn chế, dùng kênh tiếp nhận phù hợp, tránh đưa nội dung y tế vào ghi chú phổ thông.
4. Thiết kế lịch xóa hoặc rà soát khi mục đích hỗ trợ đã kết thúc, có xét ngoại lệ pháp lý.
5. Kiểm tra khả năng trả lời yêu cầu truy cập, chỉnh sửa hoặc xóa.

### Tình huống B: Xác thực bằng khuôn mặt

Nhóm kỹ thuật muốn dùng khuôn mặt để đăng nhập. Giải pháp dự kiến lưu ảnh gốc và mẫu nhận dạng của tất cả người học trên máy chủ trung tâm.

**Vấn đề:** dữ liệu khuôn mặt được dùng để nhận dạng duy nhất có thể thuộc chế độ xử lý dữ liệu sinh trắc đặc biệt. Việc lộ mẫu có tác động khó đảo ngược; giải pháp cũng có thể gây bất tiện hoặc loại trừ một số người học.

**Cần hỏi:**

- Có phương án đăng nhập đủ an toàn mà không lập kho sinh trắc tập trung không?
- Mẫu được tạo và xử lý ở đâu? Bên thứ ba có truy cập hoặc lưu bản sao không?
- Mục đích có giới hạn ở xác thực hay còn dùng để điểm danh, phân tích cảm xúc hoặc theo dõi?
- Có phương án thay thế cho người không muốn hoặc không thể dùng sinh trắc không?
- Các điều kiện pháp lý, đánh giá tác động, vòng đời dữ liệu và cơ chế xóa đã được xác định chưa?

### Tình huống C: Gợi ý nội dung từ lịch sử học tập

Hệ thống ghi lại các bài người học xem. Nhóm phân tích dự kiến dùng mô hình để suy luận “người học có khả năng bị trầm cảm” từ việc xem nội dung về sức khỏe tâm thần.

**Vấn đề:** đây có thể là suy luận về thông tin sức khỏe, có khả năng sai và gây tổn hại nếu dùng để phân loại người học.

**Cách tiếp cận:** xem có thể đề xuất bài tiếp theo từ **chủ đề người học chủ động chọn** mà không suy đoán bệnh lý hay không; nếu không thực sự cần, **không tạo nhãn nhạy cảm**. Nếu một hoạt động suy luận nhạy cảm vẫn được xem xét, phải đánh giá mục đích, điều kiện xử lý, tính chính xác, nguy cơ tác động, minh bạch, quyền của cá nhân và sự cần thiết của DPIA/PIA.

### Tình huống D: Người học là trẻ em

Một khóa học phục vụ người chưa thành niên, sử dụng tên, email, hình ảnh, vị trí và lịch sử tương tác.

**Vấn đề:** thông tin trẻ em cần được bảo vệ theo các quy định và bảo đảm bổ sung có thể áp dụng. **Dữ liệu của trẻ em không mặc nhiên thuộc mọi danh mục “special categories”** nhưng đối tượng dễ bị tổn thương có thể làm tăng mức rủi ro.

**Cách tiếp cận:** xác định độ tuổi, quyền và cơ chế tham gia của người đại diện khi pháp luật yêu cầu; dùng giao diện phù hợp lứa tuổi; giảm trường thông tin, tránh theo dõi chi tiết không cần thiết; hạn chế hồ sơ hóa và chia sẻ; đặt thời hạn lưu phù hợp.

### Tình huống E: Báo cáo tổng hợp dễ suy ngược

Một dashboard công bố tỷ lệ người học cần hỗ trợ sức khỏe theo từng lớp. Có lớp chỉ ba người và một người duy nhất có nhu cầu hỗ trợ.

**Vấn đề:** báo cáo không có tên vẫn có thể giúp người khác suy ra danh tính và thông tin nhạy cảm.

**Cách tiếp cận:** xem xét ngưỡng nhóm tối thiểu, gộp nhóm, giảm chi tiết hoặc không công bố phân đoạn quá nhỏ; kiểm tra kết hợp với dữ liệu công khai khác. Không tuyên bố dữ liệu đã “vô danh” chỉ vì dashboard không có cột tên.

## 14. Xử lý sự cố liên quan đến dữ liệu nhạy cảm

Cùng một lỗi kỹ thuật có thể gây hậu quả khác nhau tùy loại dữ liệu bị ảnh hưởng. Lộ danh sách email của người học khác với lộ dữ liệu về sức khỏe hoặc mẫu sinh trắc gắn với định danh.

Một quy trình ứng phó cần bảo đảm:

1. **Ngăn chặn và bảo toàn bằng chứng:** chặn truy cập/chia sẻ sai, cô lập hệ thống nếu cần, tránh phát tán thêm dữ liệu trong quá trình điều tra.
2. **Xác định nội dung và đối tượng bị ảnh hưởng:** không chỉ đếm số bản ghi; xem loại dữ liệu, khả năng kết hợp, mức chi tiết và người tiếp nhận.
3. **Đánh giá hậu quả đối với cá nhân:** nguy cơ kỳ thị, gian lận, mạo danh, xâm hại, bị theo dõi hoặc mất cơ hội.
4. **Quyết định nghĩa vụ thông báo:** đối chiếu thời hạn, ngưỡng và hình thức theo pháp luật áp dụng và hợp đồng liên quan; không mặc định một mốc thời gian duy nhất cho mọi nơi.
5. **Hỗ trợ cá nhân:** hướng dẫn biện pháp bảo vệ thực tế khi cần, cung cấp thông tin chính xác và kênh hỗ trợ phù hợp.
6. **Khắc phục nguyên nhân:** sửa phân quyền, xóa luồng dữ liệu không cần, giảm dữ liệu trong log, rà soát nhà cung cấp và kiểm tra lại.
7. **Lưu hồ sơ tối thiểu:** quyết định, dòng thời gian, chứng cứ, biện pháp và người phê duyệt.

Trong báo cáo sự cố, tránh đính kèm tràn lan chính dữ liệu nhạy cảm để chứng minh sự cố. Có thể dùng mã hồ sơ, số liệu tổng hợp, bản đã che dữ liệu và kho chứng cứ được giới hạn quyền.

## 15. Các hiểu lầm cần tránh

| Nhận định sai | Điều cần nhớ |
| --- | --- |
| “Nhạy cảm và đặc biệt là hai từ đồng nghĩa ở mọi nơi.” | Thuật ngữ và danh mục phụ thuộc luật; phải ánh xạ theo khuôn khổ áp dụng. |
| “Số căn cước hoặc tài chính luôn thuộc Điều 9 GDPR.” | Có thể có rủi ro và nghĩa vụ riêng, nhưng không tự động là special categories Điều 9. |
| “Dữ liệu án tích nằm trong Điều 9 GDPR.” | GDPR quản lý dữ liệu về kết án và hành vi phạm tội tại Điều 10. |
| “Ảnh chân dung luôn là dữ liệu sinh trắc đặc biệt.” | Cần xét cách xử lý; theo GDPR, dữ liệu sinh trắc nhằm nhận dạng duy nhất có tiêu chí riêng. |
| “Bỏ họ tên là dữ liệu vô danh.” | Còn phải đánh giá khả năng nhận dạng gián tiếp và liên kết. |
| “Không hỏi sức khỏe thì hệ thống không thể có dữ liệu sức khỏe.” | Mô hình hoặc phép kết hợp có thể tạo thông tin suy luận về sức khỏe. |
| “Người dùng đồng ý thì có thể lưu mãi hoặc chia sẻ cho bất kỳ ai.” | Đồng ý, nếu hợp lệ, không xóa bỏ nguyên tắc mục đích, giảm thiểu và lưu giữ phù hợp. |
| “Thông tin trẻ em tự động là mọi loại dữ liệu đặc biệt.” | Trẻ em cần bảo vệ cao hơn theo nhiều quy định; phân loại pháp lý vẫn phải dựa trên định nghĩa cụ thể. |
| “Mã hóa là đủ để xử lý dữ liệu nhạy cảm.” | Mã hóa là một lớp bảo vệ, không thay căn cứ pháp lý, kiểm soát mục đích và quyền cá nhân. |
| “Quyền truy cập đã khóa ở UI nên xuất CSV an toàn.” | API, báo cáo, log, backup và công cụ quản trị cũng cần kiểm soát. |

## 16. Checklist kiểm tra trước khi triển khai

Sử dụng checklist này cho một tính năng có khả năng xử lý dữ liệu nhạy cảm hoặc dữ liệu rủi ro cao. Trả lời **“chưa rõ”** cũng là kết quả hữu ích, vì cho thấy vấn đề cần được giải quyết trước khi phát hành.

- [ ] Đã xác định **mục đích cụ thể** của từng trường dữ liệu và từng suy luận sẽ được tạo ra.
- [ ] Đã chứng minh **cần thiết và tương xứng**; đã xem xét cách đạt mục tiêu với ít dữ liệu hơn.
- [ ] Đã xác định dữ liệu có liên quan cá nhân trực tiếp hoặc gián tiếp, kể cả bản sao và dữ liệu suy luận.
- [ ] Đã đối chiếu **danh mục pháp lý và nghĩa vụ bổ sung** tại các nơi quy định áp dụng.
- [ ] Đã đánh giá cơ sở pháp lý, điều kiện xử lý riêng và tính hợp lệ của lựa chọn/đồng ý khi cần.
- [ ] Đã cung cấp **thông báo minh bạch**, nhất quán với hành vi thực tế của sản phẩm.
- [ ] Đã có **phân quyền tối thiểu**, phương án kiểm soát truy cập và bảo vệ khi truyền/lưu.
- [ ] Đã kiểm tra **log, công cụ phân tích, môi trường thử nghiệm, API và quyền xuất dữ liệu**.
- [ ] Đã lập danh sách nhà cung cấp, dữ liệu họ tiếp nhận, vị trí xử lý, mục đích và trách nhiệm.
- [ ] Đã thiết kế cách xử lý **yêu cầu của chủ thể dữ liệu** cho dữ liệu gốc, bản sao và suy luận.
- [ ] Đã xác định lịch **lưu giữ, xóa và xử lý bản sao lưu** với người chịu trách nhiệm.
- [ ] Đã sàng lọc nhu cầu **PIA/DPIA**, xử lý rủi ro và lưu quyết định trước phát hành.
- [ ] Đã kiểm tra kịch bản sự cố và nghĩa vụ thông báo liên quan đến loại dữ liệu này.
- [ ] Đã đặt sự kiện cần **đánh giá lại**: đổi mục đích, thêm trường, đổi mô hình, SDK hoặc bên nhận.

## 17. Câu hỏi luyện tập

**Câu 1 — Phân loại.** Dữ liệu nào dưới đây tự động là “special categories” theo Điều 9 GDPR khi đáp ứng các điều kiện nêu trong luật: (a) lịch sử GPS, (b) quan điểm chính trị, (c) số tài khoản ngân hàng, (d) dữ liệu sinh trắc xử lý để nhận dạng duy nhất?

**Gợi ý đáp án:** (b) và (d). (a) và (c) có thể có rủi ro cao, nghĩa vụ pháp lý khác hoặc được phân loại khác tại một khuôn khổ khác nhưng không tự động thuộc danh mục Điều 9.

**Câu 2 — Suy luận.** Một hệ thống không lưu bệnh án nhưng gắn nhãn “có nguy cơ mắc bệnh X” từ tương tác của người học. Có cần đánh giá về dữ liệu sức khỏe và rủi ro đặc biệt không?

**Gợi ý đáp án:** Có. Nội dung suy luận, khả năng liên kết cá nhân, tác động và mục đích dùng nhãn đều phải được đánh giá. Việc nhãn chỉ là dự đoán không làm nó vô hại.

**Câu 3 — Tối thiểu hóa.** Để cấp phụ đề cho một người học, có cần mặc định yêu cầu tải lên toàn bộ hồ sơ y tế không?

**Gợi ý đáp án:** Không. Trước hết xem có thể cấp hỗ trợ dựa trên lựa chọn/nhu cầu chức năng mà không thu chẩn đoán; nếu phải xác minh, chỉ thu bằng chứng cần thiết theo điều kiện áp dụng.

**Câu 4 — Sinh trắc.** Vì sao lưu ảnh chân dung làm avatar và trích đặc trưng khuôn mặt để xác thực có thể có cách phân loại khác nhau?

**Gợi ý đáp án:** Mục đích và phương thức xử lý khác nhau. Trong GDPR, dữ liệu sinh trắc được xử lý cho việc nhận dạng duy nhất thuộc trường hợp được chỉ rõ trong danh mục đặc biệt; ảnh avatar thông thường không tự động thỏa điều kiện đó, dù vẫn là dữ liệu cá nhân.

**Câu 5 — Quyền riêng tư.** Một báo cáo đã bỏ tên nhưng nhóm hiển thị chỉ có hai người. Có thể tuyên bố “đã ẩn danh hoàn toàn” không?

**Gợi ý đáp án:** Chưa. Cần đánh giá nguy cơ suy ngược hoặc kết hợp với dữ liệu khác để xác định cá nhân, cũng như tác động từ thông tin được tiết lộ.

**Câu 6 — Vòng đời.** Hệ thống đã xóa hồ sơ sức khỏe ở CSDL chính nhưng còn dữ liệu trong kho báo cáo và bản xuất ở nhà cung cấp. Điều gì cần sửa?

**Gợi ý đáp án:** Cập nhật data inventory, phạm vi và cơ chế thực thi xóa; xác minh nghĩa vụ/ngoại lệ; thực hiện đối với các bản sao và bên nhận liên quan; lưu bằng chứng hoàn tất.

## 18. Bài tập tình huống tổng hợp

**Đề bài:** Một nền tảng học trực tuyến đề xuất tính năng “Hỗ trợ học tập thích ứng”. Người học có thể khai báo tình trạng sức khỏe, tải giấy xác nhận hỗ trợ, bật xác thực khuôn mặt và nhận gợi ý bài học dựa trên lịch sử tương tác. Sản phẩm dùng một SDK phân tích sự kiện của bên thứ ba.

Hãy lập phương án privacy gồm:

1. Danh mục dữ liệu **người dùng khai báo, dữ liệu hệ thống tự ghi và dữ liệu hệ thống có thể suy luận**.
2. Phân loại nhóm thuộc **dữ liệu cá nhân**, nhóm có khả năng **nhạy cảm/đặc biệt theo luật**, và nhóm **rủi ro cao do ngữ cảnh**. Ghi rõ luật nào cần đối chiếu.
3. Mục đích cụ thể, căn cứ và điều kiện xử lý dự kiến cho từng nhóm.
4. Ít nhất **ba giải pháp giảm thu thập** mà vẫn giữ được lợi ích cho người học.
5. Sơ đồ bên nhận, nguyên tắc phân quyền, thời hạn lưu, cơ chế xóa và thực hiện quyền.
6. Hai nguy cơ tổn hại đáng kể đối với người học cùng phương án xử lý trong PIA/DPIA.
7. Các bằng chứng phải có trước khi chấp thuận phát hành.

**Tiêu chí đánh giá:** Câu trả lời đạt yêu cầu khi có **quyết định cụ thể cho từng luồng dữ liệu**, giải thích được lý do cần hay không cần thu thập, tránh mặc định dữ liệu nhạy cảm được phép sử dụng cho mọi mục đích và cho thấy hệ thống có thể thực thi đúng điều đã thông báo.

## 19. Ghi nhớ

**Dữ liệu nhạy cảm** chỉ ra thông tin cần đặc biệt thận trọng; **dữ liệu đặc biệt** có thể là một danh mục pháp lý được định nghĩa chặt chẽ, tùy khuôn khổ; **rủi ro cao** còn có thể phát sinh từ cách sử dụng hoặc kết hợp bất kỳ dữ liệu cá nhân nào. Để bảo vệ quyền riêng tư, tổ chức cần phân loại theo đúng pháp luật và bối cảnh, thu thập ít nhất có thể, chọn cơ sở xử lý hợp lệ, minh bạch với cá nhân, kiểm soát truy cập và chia sẻ, có lịch lưu giữ/xóa và đánh giá tác động trước khi tạo ra hậu quả khó đảo ngược.
