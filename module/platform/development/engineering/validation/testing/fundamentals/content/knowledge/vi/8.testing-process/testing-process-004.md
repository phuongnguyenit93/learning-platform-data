# Phân tích căn cứ để xác định điều gì cần kiểm tra

**Chương:** Quy trình kiểm thử  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **căn cứ kiểm thử (test basis)** trong quy trình kiểm thử và phân biệt căn cứ với đối tượng, điều kiện, tình huống và trường hợp kiểm thử.
2. Thu thập, xác định phiên bản và đánh giá chất lượng các nguồn căn cứ như yêu cầu, tiêu chí chấp nhận, thiết kế, hợp đồng API, mô hình dữ liệu, quy định và thông tin vận hành.
3. Phân tích căn cứ để tìm chức năng, quy tắc, trạng thái, dữ liệu, giao diện và đặc tính chất lượng cần kiểm tra.
4. Phát hiện yêu cầu mơ hồ, thiếu, mâu thuẫn hoặc khó kiểm chứng; đặt câu hỏi và ghi nhận giả định, rủi ro có trách nhiệm.
5. Áp dụng phân hoạch tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và phân tích rủi ro để suy ra điều kiện kiểm thử.
6. Liên kết yêu cầu với điều kiện và trường hợp kiểm thử, đánh giá độ bao phủ và cập nhật phạm vi khi căn cứ thay đổi.

## 1. Vì sao cần phân tích căn cứ trước khi viết test case?

Hãy tưởng tượng nhóm phát triển một chức năng đăng ký khóa học trực tuyến. Tài liệu yêu cầu chỉ ghi: “Người học có thể đăng ký khóa học còn chỗ”. Nếu người kiểm thử lập tức viết một test case đăng ký thành công, nhiều câu hỏi quan trọng vẫn chưa được trả lời:

- “Còn chỗ” được tính tại thời điểm người học mở trang hay thời điểm hệ thống ghi nhận đăng ký?
- Nếu hai người cùng đăng ký suất cuối cùng thì ai được nhận?
- Người học chưa xác minh email có được đăng ký không?
- Một người có thể đăng ký hai lần cùng khóa học không?
- Khi khóa học đầy, hệ thống từ chối hay đưa người học vào danh sách chờ?
- Nếu người học hủy, suất học được chuyển cho ai?
- Trên giao diện hiện “còn chỗ” nhưng yêu cầu đăng ký thất bại do người khác vừa lấy suất, hệ thống phải thông báo thế nào?

Những câu hỏi này không thể giải quyết bằng cách tăng số lượng test case. Trước hết cần **phân tích căn cứ kiểm thử** để hiểu sản phẩm phải làm gì, trong điều kiện nào, theo quy tắc nào và có những rủi ro nào.

**Phân tích căn cứ kiểm thử** là hoạt động xem xét có hệ thống các thông tin mô tả sản phẩm và kỳ vọng liên quan, từ đó xác định các khía cạnh có thể kiểm tra, điều kiện cần kiểm tra, tiêu chí đánh giá và những điểm chưa rõ cần làm sáng tỏ. Đây là cầu nối giữa yêu cầu/thiết kế và hoạt động thiết kế, thực thi kiểm thử.

Kiểm thử viên không chỉ đọc tài liệu rồi chuyển từng câu thành một test case. Họ cần hiểu ý nghĩa, quan hệ, ngoại lệ, trạng thái, ranh giới và tác động của quy tắc; đồng thời đánh giá xem căn cứ đã đủ rõ để tạo ra kết quả mong đợi có thể kiểm chứng hay chưa.

## 2. Căn cứ kiểm thử và các khái niệm liên quan

| Khái niệm | Ý nghĩa | Ví dụ trong đăng ký khóa học |
|---|---|---|
| **Test basis — căn cứ kiểm thử** | Thông tin dùng để xác định điều gì cần kiểm tra và kết quả nào được xem là đúng. | Yêu cầu đăng ký, tiêu chí chấp nhận, quy tắc sức chứa, thiết kế danh sách chờ. |
| **Test object — đối tượng kiểm thử** | Sản phẩm, thành phần hoặc tạo phẩm được đánh giá. | Chức năng đăng ký, API ghi danh, dịch vụ quản lý chỗ học. |
| **Test condition — điều kiện kiểm thử** | Khía cạnh có thể kiểm tra được rút ra từ căn cứ. | Không cho phép vượt quá sức chứa khóa học. |
| **Test scenario — tình huống kiểm thử** | Mô tả ở mức luồng hoặc hoàn cảnh cần đánh giá. | Người học cuối cùng đăng ký suất còn lại trong khi một người khác cũng gửi yêu cầu. |
| **Test case — trường hợp kiểm thử** | Tổ hợp điều kiện trước, dữ liệu, bước thực hiện và kết quả mong đợi đủ cụ thể để kiểm tra. | Sức chứa 30, đã có 29 người; hai yêu cầu đồng thời; chỉ một yêu cầu được xác nhận. |
| **Test procedure — thủ tục kiểm thử** | Trình tự thực hiện một hay nhiều test case, gồm chuẩn bị, chạy và kết thúc. | Tạo khóa học thử, tạo 29 đăng ký, gửi hai yêu cầu, kiểm tra DB và dọn dữ liệu. |
| **Test oracle — căn cứ xác định expected** | Cách hoặc nguồn đáng tin cậy để xác định kết quả đúng. | Quy tắc sức chứa đã được chủ sở hữu nghiệp vụ phê duyệt và trạng thái ghi danh theo hợp đồng. |

Một căn cứ có thể tạo ra nhiều điều kiện; một điều kiện có thể được kiểm tra bằng nhiều test case. Ví dụ, điều kiện “không vượt quá sức chứa” cần test ở trường hợp còn nhiều chỗ, còn đúng một chỗ, đã đầy, hai yêu cầu cạnh tranh và khi một người hủy đăng ký.

**Phân tích căn cứ là công việc tư duy, không phải thao tác chép lại tài liệu.** Giá trị của nó nằm ở việc phát hiện những gì chưa được nói rõ, những tổ hợp chưa được xem xét và những rủi ro mà một luồng thành công đơn giản không thể bộc lộ.

## 3. Những nguồn căn cứ thường dùng

Không phải mọi dự án đều có đủ mọi loại tài liệu. Người kiểm thử cần tìm những nguồn có liên quan và xác định phiên bản áp dụng.

| Nguồn căn cứ | Nội dung có thể khai thác | Điều cần chú ý |
|---|---|---|
| Yêu cầu nghiệp vụ, đặc tả chức năng | Mục tiêu, quy tắc, điều kiện, ngoại lệ | Câu chữ có rõ ràng, nhất quán và kiểm chứng được không? |
| User story, tiêu chí chấp nhận | Nhu cầu và hành vi cần đạt | Tiêu chí có bao gồm trường hợp âm, biên và lỗi không? |
| Wireframe, prototype, thiết kế UI | Trường nhập, thông báo, trạng thái và luồng thao tác | Hình ảnh có phản ánh đúng quy tắc và trạng thái không? |
| Kiến trúc, sơ đồ thành phần, sequence | Thành phần, ranh giới, thứ tự gọi và phụ thuộc | Có điểm lỗi một phần hoặc đường đi thay thế nào? |
| Hợp đồng API, schema, tài liệu tích hợp | Cấu trúc, kiểu dữ liệu, mã phản hồi, phiên bản | Có khác biệt giữa tài liệu và triển khai không? |
| Mô hình dữ liệu, quy tắc lưu trữ | Quan hệ, khóa, ràng buộc, tính duy nhất | Có thể phát sinh bản ghi trùng hoặc trạng thái không hợp lệ không? |
| Quy định, chính sách, tiêu chuẩn | Ràng buộc pháp lý, bảo mật, quyền riêng tư, lưu trữ | Phạm vi áp dụng và phiên bản nào có hiệu lực? |
| SLO/SLA, yêu cầu phi chức năng | Hiệu năng, tính sẵn sàng, phục hồi, dung lượng | Ngưỡng đo và điều kiện đo có cụ thể không? |
| Log, metric, trace và sự cố trước đây | Hành vi thực tế, lỗi thường gặp, điểm yếu vận hành | Dữ liệu có đại diện và đã loại thông tin nhạy cảm chưa? |
| Phản hồi người dùng, hỗ trợ khách hàng | Khó khăn, kỳ vọng, luồng thực tế | Phản hồi có thể đại diện cho nhóm người dùng nào? |
| Sản phẩm hiện tại và hành vi đang chạy | Hành vi tương thích, chức năng cũ, regression risk | Hành vi hiện tại có thể là defect; không tự coi nó là yêu cầu đúng. |

### 3.1. Xác định phiên bản và nguồn gốc

Một test case chỉ có ý nghĩa khi biết nó dựa trên căn cứ nào. Với mỗi nguồn quan trọng, nên ghi:

- Tên hoặc mã tài liệu, người/nhóm sở hữu.
- Phiên bản, ngày hiệu lực, trạng thái phê duyệt hoặc commit liên quan.
- Phạm vi tính năng và môi trường áp dụng.
- Liên kết đến yêu cầu, quyết định hoặc hợp đồng có liên quan.
- Các thay đổi kể từ lần phân tích trước.

Ví dụ, API v1 dùng trường course_status với giá trị OPEN, còn API v2 dùng enrollment_state với giá trị ENROLLING. Nếu không ghi phiên bản, người kiểm thử có thể tạo expected đúng cho tài liệu cũ nhưng sai với bản triển khai đang đánh giá.

### 3.2. Khi các nguồn căn cứ không thống nhất

Giả sử tiêu chí chấp nhận nói khóa học đầy thì người học được vào danh sách chờ, nhưng wireframe lại hiển thị thông báo “Đã hết chỗ” và không có hành động tiếp theo. Mã hiện tại từ chối đăng ký. Không được tự chọn một trong ba nguồn làm chuẩn chỉ vì nó dễ kiểm thử.

Hãy:

1. Ghi rõ các phát biểu mâu thuẫn và nguồn của từng phát biểu.
2. Xác định ảnh hưởng của mỗi cách hiểu đến người dùng, dữ liệu và vận hành.
3. Đặt câu hỏi cho chủ sở hữu nghiệp vụ/thiết kế để có quyết định có thẩm quyền.
4. Ghi nhận quyết định, phiên bản và người phê duyệt; cập nhật căn cứ liên quan.
5. Chỉ hoàn thiện expected khi quy tắc đã đủ rõ.

Trong khi chờ làm rõ, có thể tiếp tục phân tích những phần độc lập và ghi rủi ro/điểm chặn. Không nên biến giả định cá nhân thành yêu cầu chính thức.

## 4. Đánh giá chất lượng của căn cứ

Một căn cứ tốt giúp suy ra hành vi mong đợi có thể kiểm chứng. Khi đọc tài liệu, hãy đánh giá ít nhất các đặc tính sau:

| Đặc tính | Câu hỏi đánh giá | Ví dụ dấu hiệu chưa đạt |
|---|---|---|
| **Đúng đắn** | Quy tắc có phản ánh nhu cầu và quyết định đã được phê duyệt không? | Đặc tả mô tả sai chính sách ghi danh. |
| **Đầy đủ** | Có điều kiện, ngoại lệ, trạng thái và kết quả quan trọng không? | Chỉ mô tả đăng ký thành công, không nói khi khóa học đầy. |
| **Nhất quán** | Các tài liệu và quy tắc có mâu thuẫn không? | Một tài liệu cho phép danh sách chờ, tài liệu khác cấm. |
| **Không mơ hồ** | Người đọc khác nhau có hiểu cùng một nghĩa không? | “Đăng ký nhanh”, “còn chỗ”, “sớm nhất” không có định nghĩa. |
| **Có thể kiểm chứng** | Có thể xác định dữ liệu, hành động và kết quả mong đợi không? | “Hệ thống phải thân thiện” nhưng không có tiêu chí đánh giá. |
| **Có thể truy vết** | Có mã, nguồn và liên hệ với thiết kế/test không? | Không biết quy tắc giới hạn xuất phát từ yêu cầu nào. |
| **Khả thi** | Có thể thực hiện trong môi trường và quyền truy cập hiện có không? | Yêu cầu đo tải nhưng không có môi trường hoặc dữ liệu tải. |
| **Có phiên bản** | Biết căn cứ nào áp dụng cho build/đợt phát hành không? | Tài liệu cũ và mới cùng được chia sẻ, không có trạng thái hiệu lực. |

### 4.1. Dấu hiệu ngôn ngữ cần đặt câu hỏi

Những từ sau thường che giấu điều kiện chưa được định nghĩa:

- “Nhanh”, “dễ dùng”, “ổn định”, “an toàn”, “hợp lý”.
- “Thường xuyên”, “hiếm khi”, “ngay lập tức”, “sớm nhất”.
- “Hợp lệ”, “đủ điều kiện”, “đang hoạt động”, “đã hoàn tất”.
- “Có thể”, “nên”, “thông thường”, “nếu cần”.

Ví dụ “trang phải tải nhanh” chưa đủ để viết performance test. Cần làm rõ phép đo (thời gian phản hồi hay thời gian hiển thị), phân vị (p95/p99), ngưỡng, tải, vùng mạng, thiết bị, trạng thái cache và môi trường.

Tương tự, “người dùng đăng ký hợp lệ” cần được phân rã thành điều kiện như tài khoản đã xác minh, khóa học đang mở, chưa đăng ký trước đó và còn chỗ. Không được tự suy ra các quy tắc nghiệp vụ chưa được xác nhận.

### 4.2. Đánh giá khả năng kiểm thử

Một yêu cầu có khả năng kiểm thử khi có thể xác định:

1. **Điều kiện trước:** trạng thái ban đầu nào cần có?
2. **Tác động:** người dùng, API hay sự kiện thực hiện hành động gì?
3. **Expected:** hệ thống phải trả về, thay đổi hoặc giữ nguyên điều gì?
4. **Quan sát:** kiểm tra ở UI, API, DB, log, metric hay phản hồi người dùng?
5. **Phạm vi:** áp dụng cho vai trò, dữ liệu, thiết bị, môi trường và phiên bản nào?

Nếu thiếu một trong các yếu tố này, hãy ghi câu hỏi hoặc đề xuất tiêu chí để chủ sở hữu xác nhận. Có thể kiểm thử tĩnh ngay trên tài liệu để phát hiện vấn đề trước khi mã được viết.

## 5. Quy trình phân tích căn cứ thành điều kiện kiểm thử

Một quy trình thực hành có thể gồm bảy bước. Tùy dự án, các bước có thể lặp lại khi căn cứ thay đổi.

### Bước 1. Xác định phạm vi và mục tiêu

Làm rõ tính năng, bản phát hành, nhóm người dùng, nền tảng, môi trường và quyết định mà kết quả kiểm thử cần hỗ trợ. Đọc mô tả dịch vụ và tiêu chí phát hành để biết giới hạn.

Ví dụ: phân tích chức năng ghi danh cho web và mobile, trong giai đoạn phát hành phiên bản mới; trọng tâm là đúng sức chứa, quyền truy cập và xử lý đăng ký đồng thời.

### Bước 2. Thu thập căn cứ và kiểm tra phiên bản

Tập hợp yêu cầu, user story, tiêu chí chấp nhận, UI, API contract, mô hình dữ liệu, kiến trúc, chính sách và thông tin sự cố. Xác nhận tài liệu đang hiệu lực và phần nào còn dự thảo.

Không cần đọc mọi tài liệu của dự án. Hãy chọn nguồn có liên hệ trực tiếp với phạm vi và rủi ro; ghi lại nguồn còn thiếu.

### Bước 3. Chia nhỏ căn cứ thành quy tắc và yếu tố có thể kiểm tra

Đánh dấu:

- Tác nhân/vai trò: khách, người học, quản trị viên.
- Đầu vào: khóa học, tài khoản, số lượng, thời điểm.
- Điều kiện: trạng thái khóa học, xác minh tài khoản, sức chứa.
- Hành động: đăng ký, hủy, thêm danh sách chờ.
- Kết quả: trạng thái, thông báo, dữ liệu lưu, sự kiện phát ra.
- Ngoại lệ: hết chỗ, trùng đăng ký, mất kết nối, quyền không hợp lệ.
- Đặc tính chất lượng: hiệu năng, bảo mật, khả năng sử dụng, phục hồi.

Mỗi quy tắc nên có mã hoặc tham chiếu để có thể liên kết với điều kiện và test case sau này.

### Bước 4. Xác định điều kiện kiểm thử

Chuyển quy tắc thành phát biểu có thể đánh giá. Ví dụ:

- Người chưa xác minh email không thể ghi danh.
- Người đã ghi danh không tạo thêm bản ghi ghi danh đang hoạt động cho cùng khóa học.
- Số đăng ký được xác nhận không vượt quá sức chứa.
- Khi khóa học đã đầy, hành vi phải tuân theo chính sách danh sách chờ đã được phê duyệt.
- Hủy đăng ký phải cập nhật trạng thái và giải phóng chỗ theo quy tắc.

Điều kiện nên mô tả một khía cạnh đủ rõ để thiết kế test, nhưng không quá chi tiết đến mức đã trở thành toàn bộ bước thao tác.

### Bước 5. Mở rộng bằng kỹ thuật phân tích

Áp dụng kỹ thuật phù hợp để tìm dữ liệu, tổ hợp, trạng thái và đường đi còn thiếu. Các kỹ thuật chính được trình bày ở phần 6.

### Bước 6. Đánh giá rủi ro và ưu tiên

Ưu tiên theo khả năng xảy ra, tác động, mức độ phơi bày, khả năng phát hiện và chi phí phục hồi. Đặt test điều kiện rủi ro cao vào phạm vi bắt buộc; phần còn lại được sắp xếp theo thời gian và mức rủi ro tồn dư.

### Bước 7. Kiểm tra tính đầy đủ và truy vết

Đối chiếu điều kiện với căn cứ, xem có yêu cầu quan trọng nào chưa có điều kiện kiểm tra hay không, điều kiện nào chưa có test case, và test nào không có căn cứ rõ ràng. Ghi câu hỏi còn mở, giả định được phê duyệt và giới hạn kiểm thử.

~~~mermaid
flowchart TD
    A["Xác định phạm vi và mục tiêu"] --> B["Thu thập căn cứ đúng phiên bản"]
    B --> C["Đánh giá chất lượng và điểm chưa rõ"]
    C --> D{"Có mâu thuẫn hoặc thiếu căn cứ quan trọng?"}
    D -- "Có" --> E["Ghi câu hỏi, rủi ro và xin quyết định"]
    E --> C
    D -- "Không / đã làm rõ" --> F["Phân rã quy tắc và trạng thái"]
    F --> G["Suy ra điều kiện kiểm thử"]
    G --> H["Mở rộng bằng kỹ thuật phân tích"]
    H --> I["Ưu tiên theo rủi ro"]
    I --> J["Truy vết và rà soát độ bao phủ"]
    J --> K["Đầu vào cho thiết kế test case"]
~~~

## 6. Kỹ thuật phân tích để tìm điều kiện kiểm thử

Không phải mọi yêu cầu đều cần mọi kỹ thuật. Chọn kỹ thuật theo cấu trúc của quy tắc và rủi ro.

### 6.1. Phân hoạch tương đương (equivalence partitioning)

Chia dữ liệu đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý tương tự. Chọn một hoặc một số đại diện để kiểm tra.

Ví dụ, một biểu mẫu đăng ký yêu cầu tuổi từ 18 đến 65:

| Phân hoạch | Dữ liệu đại diện | Kết quả kỳ vọng |
|---|---:|---|
| Tuổi dưới 18 | 17 | Từ chối theo quy tắc tuổi |
| Tuổi hợp lệ | 30 | Chấp nhận nếu các điều kiện khác đạt |
| Tuổi trên 65 | 66 | Từ chối theo quy tắc tuổi |
| Không phải số/ngày sinh không hợp lệ | Chuỗi không phải ngày | Báo lỗi dữ liệu |
| Thiếu ngày sinh | Rỗng | Báo thiếu trường bắt buộc |

Phân hoạch giúp giảm số lượng test nhưng không bảo đảm mọi giá trị trong nhóm hoàn toàn giống nhau. Nếu có rủi ro ở điểm biên hoặc một giá trị đặc biệt, cần thêm test riêng.

### 6.2. Phân tích giá trị biên (boundary value analysis)

Lỗi thường tập trung ở ranh giới giữa các phân hoạch. Với miền tuổi hợp lệ từ 18 đến 65, cần kiểm tra ít nhất:

- Ngay dưới biên dưới: 17.
- Đúng biên dưới: 18.
- Ngay trên biên dưới: 19.
- Ngay dưới biên trên: 64.
- Đúng biên trên: 65.
- Ngay trên biên trên: 66.

Đối với ngày giờ, số tiền, dung lượng và số lượng, cần xác định đơn vị chính xác, độ chính xác và cách làm tròn. “Một ngày trước hạn” phụ thuộc múi giờ và quy tắc tính ngày; không nên dùng timestamp tùy ý rồi gọi là kiểm tra biên.

### 6.3. Bảng quyết định (decision table)

Khi kết quả phụ thuộc vào nhiều điều kiện kết hợp, bảng quyết định giúp thấy các tổ hợp.

Giả sử quy tắc ghi danh đã được xác nhận:

- Tài khoản phải xác minh.
- Khóa học phải ở trạng thái OPEN.
- Người học chưa có đăng ký đang hoạt động.
- Khóa học phải còn chỗ.
- Nếu đủ ba điều kiện đầu nhưng khóa học đã đầy, hệ thống đưa vào danh sách chờ.

| Điều kiện / Quy tắc | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Tài khoản đã xác minh? | Không | Có | Có | Có | Có |
| Khóa học OPEN? | Có | Không | Có | Có | Có |
| Đã có đăng ký hoạt động? | Không | Không | Có | Không | Không |
| Còn chỗ? | Có | Có | Có | Có | Không |
| **Kết quả** | Từ chối | Từ chối | Từ chối/trả trạng thái hiện có | Ghi danh | Danh sách chờ |

Bảng chỉ minh họa các tổ hợp chính. Trước khi dùng, cần làm rõ thứ tự ưu tiên khi nhiều điều kiện sai cùng lúc, ví dụ tài khoản chưa xác minh và khóa học đã đầy thì thông báo nào được trả về. Nếu thông báo lỗi cũng là yêu cầu, cần kiểm tra quy tắc ưu tiên đó.

### 6.4. Kiểm thử chuyển trạng thái (state transition testing)

Phù hợp khi hành vi phụ thuộc trạng thái hiện tại và sự kiện chuyển trạng thái.

Ví dụ trạng thái ghi danh:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Confirmed: đủ điều kiện và còn chỗ
    Requested --> Waitlisted: đủ điều kiện nhưng đã đầy
    Requested --> Rejected: không đủ điều kiện
    Waitlisted --> Confirmed: được phân chỗ
    Confirmed --> Cancelled: người học hủy
    Waitlisted --> Cancelled: rời danh sách chờ
    Rejected --> [*]
    Cancelled --> [*]
~~~

Các câu hỏi kiểm thử:

- Có thể chuyển từ Cancelled sang Confirmed không? Nếu có, điều kiện nào?
- Sự kiện phân chỗ có thể chạy hai lần không?
- Khi khóa học đóng, người trong Waitlisted được xử lý thế nào?
- Một callback cũ có thể làm trạng thái Confirmed quay về Requested không?
- Ai được phép thực hiện từng chuyển trạng thái?

Không chỉ kiểm tra từng trạng thái; cần kiểm tra chuyển đổi hợp lệ, chuyển đổi bị cấm, trạng thái kết thúc và sự kiện lặp/sai thứ tự.

### 6.5. Phân tích use case và luồng nghiệp vụ

Với một mục tiêu người dùng, xác định:

- Luồng chính.
- Luồng thay thế.
- Luồng ngoại lệ.
- Điểm quyết định.
- Điều kiện trước và sau.

Ví dụ “hủy đăng ký khóa học” có luồng chính hủy thành công; luồng thay thế khi khóa học đã bắt đầu; ngoại lệ khi mạng gián đoạn hoặc yêu cầu hủy được gửi hai lần. Kịch bản luồng giúp kết nối nhiều quy tắc thành hành trình có ý nghĩa.

### 6.6. Pairwise và tổ hợp dữ liệu

Khi có nhiều yếu tố cấu hình (trình duyệt, hệ điều hành, vai trò, loại khóa học, ngôn ngữ), số tổ hợp đầy đủ có thể tăng rất nhanh. Pairwise testing chọn tập trường hợp sao cho mọi cặp giá trị giữa các yếu tố xuất hiện ít nhất một lần.

Pairwise có ích để giảm số test cho tổ hợp cấu hình, nhưng không thay thế kiểm tra tổ hợp có rủi ro nghiệp vụ cao hoặc tương tác bậc ba trở lên đã biết. Hãy bổ sung các tổ hợp trọng yếu theo rủi ro.

### 6.7. Phân tích lỗi và kinh nghiệm trước đây

Xem defect, sự cố, log và phản hồi người dùng để xác định:

- Điều kiện nào từng bị bỏ sót?
- Thay đổi nào thường gây regression?
- Thành phần nào hay timeout hoặc thay đổi hợp đồng?
- Dữ liệu nào khó tái hiện trong môi trường thử?
- Có giả định nào thường bị hiểu khác nhau giữa các nhóm?

Kinh nghiệm trước đây là nguồn để tạo giả thuyết và ưu tiên, không phải bằng chứng rằng lỗi cũ chắc chắn sẽ lặp lại.

## 7. Ví dụ xuyên suốt: phân tích căn cứ cho chức năng ghi danh khóa học

### 7.1. Bộ căn cứ giả định đã được phê duyệt

Để minh họa, giả sử chủ sở hữu nghiệp vụ xác nhận các quy tắc sau:

1. Khóa học có sức chứa tối đa **30 người**.
2. Chỉ tài khoản đã xác minh email mới được ghi danh.
3. Chỉ khóa học ở trạng thái **OPEN** mới nhận đăng ký.
4. Mỗi tài khoản chỉ có một đăng ký đang hoạt động cho cùng khóa học.
5. Nếu còn chỗ, yêu cầu hợp lệ được ghi danh và chiếm một chỗ.
6. Nếu đã đủ 30 người, yêu cầu hợp lệ được đưa vào danh sách chờ theo thời điểm tiếp nhận.
7. Khi một người đã xác nhận hủy, chỗ được dành cho người đầu tiên đủ điều kiện trong danh sách chờ.
8. Hệ thống không được xác nhận vượt sức chứa khi nhiều yêu cầu đến đồng thời.

Đây là căn cứ giả định của bài học, không phải quy tắc chung cho mọi nền tảng đào tạo. Một sản phẩm thực tế cần xác nhận các quy tắc về phí, thời hạn hủy, ưu tiên danh sách chờ và quyền quản trị riêng.

### 7.2. Phân rã yêu cầu thành điều kiện

| Mã căn cứ | Quy tắc | Điều kiện kiểm thử rút ra |
|---|---|---|
| ENR-01 | Sức chứa tối đa 30 | Không có thời điểm nào số đăng ký Confirmed vượt 30 |
| ENR-02 | Tài khoản phải xác minh | Tài khoản chưa xác minh không thể tạo đăng ký Confirmed hoặc Waitlisted |
| ENR-03 | Khóa học phải OPEN | Khóa học CLOSED không nhận ghi danh mới |
| ENR-04 | Một đăng ký hoạt động mỗi tài khoản/khóa học | Yêu cầu lặp không tạo đăng ký hoạt động thứ hai |
| ENR-05 | Còn chỗ thì ghi danh | Yêu cầu hợp lệ ở sức chứa 29 tạo một đăng ký Confirmed |
| ENR-06 | Đầy thì vào danh sách chờ | Yêu cầu hợp lệ khi đã có 30 người tạo trạng thái Waitlisted |
| ENR-07 | Hủy giải phóng chỗ cho người đầu tiên đủ điều kiện | Người đầu tiên trong hàng chờ được phân chỗ; trạng thái và thứ tự nhất quán |
| ENR-08 | Yêu cầu đồng thời không vượt sức chứa | Hai yêu cầu cạnh tranh một chỗ không thể cùng được Confirmed |

### 7.3. Thiết kế dữ liệu biên cho sức chứa

| Trạng thái ban đầu | Số yêu cầu mới | Kết quả mong đợi |
|---:|---:|---|
| 0/30 | 1 | 1 Confirmed |
| 29/30 | 1 | 30 Confirmed |
| 30/30 | 1 | 1 Waitlisted |
| 29/30 | 2 yêu cầu đồng thời | Tối đa 1 Confirmed, yêu cầu còn lại theo quy tắc danh sách chờ |
| 30/30, có người hủy | 1 người đủ điều kiện đang chờ | Chỗ được phân cho người đầu tiên theo thứ tự đã xác nhận |

Điểm cần quan sát là số bản ghi Confirmed thực sự, trạng thái từng yêu cầu và thứ tự hàng chờ. Chỉ kiểm tra dòng chữ “Đăng ký thành công” trên giao diện là chưa đủ.

### 7.4. Ví dụ bảng quyết định cho một số điều kiện

| Điều kiện | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| Email đã xác minh | Có | Không | Có | Có | Có |
| Khóa học OPEN | Có | Có | Không | Có | Có |
| Đã có đăng ký hoạt động | Không | Không | Không | Có | Không |
| Còn chỗ | Có | Có | Có | Có | Không |
| **Kết quả** | Confirmed | Rejected | Rejected | Không tạo trùng | Waitlisted |

Từ bảng có thể tạo test case riêng cho từng quy tắc. Cần bổ sung test kết hợp nhiều điều kiện sai để xác minh ưu tiên thông báo nếu sản phẩm có yêu cầu về thông báo cụ thể.

### 7.5. Một test case chi tiết được suy ra

| Thuộc tính | Nội dung |
|---|---|
| ID | ENR-CAP-002 |
| Căn cứ | ENR-01, ENR-05 |
| Mục tiêu | Xác minh đăng ký cuối cùng không vượt sức chứa |
| Tiền điều kiện | Khóa học OPEN, sức chứa 30; đã có 29 người Confirmed; người thử đã xác minh email và chưa đăng ký |
| Dữ liệu | Một tài khoản hợp lệ chưa ghi danh |
| Bước | Gửi yêu cầu ghi danh; truy vấn trạng thái đăng ký và tổng số người Confirmed |
| Expected | Yêu cầu mới ở trạng thái Confirmed; tổng số Confirmed bằng 30, không lớn hơn 30 |
| Bằng chứng | Response/API, bản ghi đăng ký, số lượng Confirmed, log/trace có correlation ID |
| Dọn dữ liệu | Hủy đăng ký thử hoặc reset khóa học theo quy trình môi trường thử |

Một test case không cần lặp lại mọi thông tin của căn cứ nếu có liên kết rõ ràng tới mã yêu cầu và phiên bản nguồn. Điều quan trọng là người khác có thể biết expected được suy ra từ đâu.

## 8. Phân tích rủi ro để quyết định điều gì cần kiểm tra trước

Không thể kiểm tra mọi tổ hợp trong mọi môi trường. Phân tích rủi ro giúp tập trung vào điều kiện có thể gây tác động lớn.

### 8.1. Đánh giá khả năng xảy ra và tác động

Một thang điểm minh họa:

- Khả năng xảy ra: 1 (thấp), 2 (trung bình), 3 (cao).
- Mức tác động: 1 (nhẹ), 2 (đáng kể), 3 (nghiêm trọng).
- Điểm ưu tiên tham khảo = khả năng × tác động.

| Rủi ro | Khả năng | Tác động | Điểm | Ưu tiên |
|---|---:|---:|---:|---|
| Vượt sức chứa do đăng ký đồng thời | 2 | 3 | 6 | Rất cao |
| Người chưa xác minh vẫn ghi danh | 2 | 2 | 4 | Cao |
| Người đã đăng ký tạo bản ghi trùng | 2 | 2 | 4 | Cao |
| Thông báo email đến chậm vài phút | 2 | 1 | 2 | Thấp hơn, nếu không ảnh hưởng quyền lợi |

Điểm số chỉ giúp nhóm thảo luận và xếp thứ tự. Nếu tác động pháp lý, tài chính hoặc an toàn cao, không nên để điểm số trung bình làm giảm yêu cầu kiểm soát bắt buộc.

### 8.2. Yếu tố làm tăng ưu tiên

- Dữ liệu nhạy cảm, tiền, quyền truy cập hoặc trạng thái không thể khôi phục.
- Tần suất sử dụng cao hoặc số người dùng bị ảnh hưởng lớn.
- Thay đổi gần đây ở thành phần/phụ thuộc quan trọng.
- Lịch sử defect hoặc sự cố tương tự.
- Khó phát hiện khi xảy ra trong production.
- Chi phí phục hồi cao hoặc có tác động dây chuyền.

### 8.3. Ưu tiên không đồng nghĩa với bỏ qua

Điều kiện ưu tiên thấp vẫn có thể cần kiểm tra khi:

- Đó là yêu cầu bắt buộc theo quy định hoặc hợp đồng.
- Một thay đổi mới có thể ảnh hưởng trực tiếp.
- Nó là điều kiện tiền đề cho một luồng quan trọng.
- Có bằng chứng sự cố mới làm thay đổi mức rủi ro.

Khi không đủ thời gian, cần ghi rõ phạm vi đã kiểm tra, chưa kiểm tra và rủi ro tồn dư để người có trách nhiệm ra quyết định.

## 9. Truy vết và đánh giá độ bao phủ căn cứ

Truy vết (traceability) nối nguồn căn cứ với điều kiện và test case. Nó giúp trả lời:

- Yêu cầu nào đã có điều kiện kiểm thử?
- Điều kiện nào đã có test case?
- Test case nào kiểm tra nhiều yêu cầu?
- Thay đổi yêu cầu ảnh hưởng tới test nào?
- Có test nào không còn căn cứ hoặc căn cứ đã lỗi thời?

### 9.1. Ma trận truy vết đơn giản

| Căn cứ | Điều kiện kiểm thử | Test case | Trạng thái |
|---|---|---|---|
| ENR-01 sức chứa | Không vượt quá 30 | ENR-CAP-001, ENR-CAP-002, ENR-CAP-003 | Có test |
| ENR-02 xác minh email | Tài khoản chưa xác minh bị từ chối | ENR-AUTH-001 | Có test |
| ENR-03 trạng thái OPEN | Khóa học CLOSED không nhận đăng ký | ENR-STATE-001 | Có test |
| ENR-04 không đăng ký trùng | Không tạo bản ghi hoạt động thứ hai | ENR-DUP-001 | Có test |
| ENR-07 danh sách chờ | Người đầu tiên đủ điều kiện nhận chỗ sau hủy | Chưa tạo | Thiếu test |
| ENR-08 đồng thời | Không vượt sức chứa khi có yêu cầu cạnh tranh | ENR-CONC-001 | Có test |

Ma trận chỉ là ví dụ. Trong dự án thật có thể dùng công cụ quản lý yêu cầu/test để lưu nhiều-nhiều quan hệ và lịch sử thay đổi.

### 9.2. Các loại độ bao phủ không nên đánh đồng

| Chỉ số | Cho biết | Không chứng minh |
|---|---|---|
| Requirement coverage | Bao nhiêu yêu cầu có liên kết tới test | Test có đủ sâu hoặc yêu cầu có đúng nhu cầu |
| Test condition coverage | Bao nhiêu điều kiện đã có test | Mọi dữ liệu, tổ hợp hoặc trạng thái đều được thử |
| Risk coverage | Rủi ro quan trọng nào đã có hoạt động/bằng chứng kiểm tra | Rủi ro đã biến mất hoàn toàn |
| Code coverage | Mã/nhánh nào được thực thi | Hành vi đã đúng hoặc expected đã phù hợp |
| Scenario coverage | Các luồng nghiệp vụ nào đã được đánh giá | Tất cả biến thể của luồng đã được kiểm tra |

Ví dụ 100% requirement coverage vẫn có thể thiếu kiểm tra giá trị biên, cạnh tranh đồng thời và lỗi phụ thuộc. Độ bao phủ phải đi kèm chất lượng căn cứ, chất lượng test oracle và mức rủi ro.

### 9.3. Cập nhật truy vết khi căn cứ thay đổi

Khi yêu cầu hoặc hợp đồng thay đổi:

1. Xác định phiên bản và phần nội dung thay đổi.
2. Tìm điều kiện và test case liên quan.
3. Xem thay đổi có ảnh hưởng tới luồng, dữ liệu, giao diện hoặc rủi ro khác không.
4. Cập nhật expected, dữ liệu và môi trường nếu cần.
5. Đánh dấu test lỗi thời, cần chạy lại hoặc cần bổ sung.
6. Giữ lịch sử để biết test nào được tạo từ phiên bản căn cứ nào.

Không nên sửa test để làm cho nó PASS theo hành vi mới trước khi xác nhận hành vi mới là quyết định được phê duyệt.

## 10. Xử lý điểm chưa rõ, giả định và khoảng trống

### 10.1. Phân biệt câu hỏi, giả định và quyết định

- **Câu hỏi mở:** thông tin cần chủ sở hữu làm rõ; chưa được xem là quy tắc.
- **Giả định:** cách hiểu tạm thời để tiếp tục một phần công việc; phải ghi người chấp nhận, phạm vi và thời hạn xem lại.
- **Quyết định:** câu trả lời đã được người có thẩm quyền thống nhất; cần cập nhật vào căn cứ chính thức.
- **Rủi ro:** khả năng có tác động nếu điểm chưa rõ không được giải quyết.

Ví dụ:

| Loại | Nội dung |
|---|---|
| Câu hỏi | Nếu hai người cùng đăng ký suất cuối, thứ tự được xác định theo thời điểm nhận request hay thời điểm commit DB? |
| Giả định tạm | Dùng thứ tự được hệ thống ghi nhận nguyên tử để kiểm tra prototype nội bộ. |
| Quyết định cần có | Chủ sở hữu nghiệp vụ và kiến trúc xác nhận quy tắc công bằng và cách đo thời điểm. |
| Rủi ro | Hai người đều thấy thành công hoặc người gửi trước bị mất suất. |

### 10.2. Mẫu ghi nhận câu hỏi làm rõ

~~~text
ID: CLARIFY-ENR-004
Nguồn: User story ghi danh khóa học, phiên bản 1.3
Vấn đề: Chưa định nghĩa thứ tự ưu tiên khi hai yêu cầu đồng thời chiếm suất cuối.
Câu hỏi: Hệ thống chọn yêu cầu theo thời điểm nhận tại API, thời điểm ghi DB hay tiêu chí khác?
Ảnh hưởng: Tính đúng đắn, công bằng, dữ liệu đăng ký và khả năng tái hiện test.
Người cần quyết định: Chủ sở hữu nghiệp vụ + kiến trúc sư dịch vụ ghi danh.
Trạng thái: OPEN
Phạm vi bị ảnh hưởng: ENR-01, ENR-08, test concurrency.
~~~

### 10.3. Khi không thể làm rõ ngay

Tiếp tục kiểm thử những điều kiện độc lập đã có căn cứ. Với phần bị chặn:

- Ghi rõ test nào chưa thể thiết kế hoặc chưa thể xác định expected.
- Mô tả tác động nếu hiểu sai.
- Đề xuất lựa chọn và ưu/nhược điểm nếu được yêu cầu.
- Đưa vào danh sách rủi ro và chuyển cấp phù hợp.
- Không âm thầm bỏ qua hoặc tự biến giả định thành tiêu chí phát hành.

## 11. Đầu ra của hoạt động phân tích căn cứ

Kết thúc phân tích, nhóm nên có những đầu ra đủ để bước thiết kế kiểm thử tiếp tục:

| Đầu ra | Nội dung |
|---|---|
| Danh mục căn cứ | Nguồn, phiên bản, trạng thái và chủ sở hữu |
| Danh sách đối tượng/phạm vi | Thành phần, giao diện, nền tảng và luồng liên quan |
| Điều kiện kiểm thử | Các quy tắc và khía cạnh cần đánh giá |
| Rủi ro chất lượng | Khả năng, tác động, ưu tiên và biện pháp dự kiến |
| Câu hỏi/giả định | Điểm mơ hồ, người cần quyết định, trạng thái xử lý |
| Kỹ thuật phân tích | Phân hoạch, biên, bảng quyết định, trạng thái, luồng và tổ hợp |
| Tiêu chí bao phủ | Yêu cầu/điều kiện/rủi ro nào cần được liên kết và kiểm tra |
| Ma trận truy vết | Liên kết giữa căn cứ, điều kiện và test case |
| Giới hạn và phụ thuộc | Môi trường, dữ liệu, quyền truy cập, hệ thống ngoài chưa sẵn sàng |

Đầu ra có thể được lưu trong công cụ quản lý test, tài liệu phân tích, backlog hoặc ma trận truy vết. Điều quan trọng là các nhóm liên quan có thể xem, cập nhật và xác định nguồn gốc của quyết định.

## 12. Những lỗi thường gặp khi phân tích căn cứ

| Cách làm chưa tốt | Vì sao gây vấn đề | Cách cải thiện |
|---|---|---|
| Chỉ đọc luồng thành công | Bỏ sót điều kiện âm, biên, ngoại lệ và trạng thái lỗi | Phân rã từng quy tắc thành điều kiện hợp lệ/không hợp lệ và trạng thái liên quan |
| Chép nguyên câu yêu cầu thành test case | Không có dữ liệu, bước và expected cụ thể | Suy ra điều kiện trước, đầu vào, tác động và bằng chứng |
| Dùng hành vi hiện tại làm chuẩn | Có thể hợp thức hóa defect đang tồn tại | Đối chiếu căn cứ có thẩm quyền và làm rõ xung đột |
| Bỏ qua phiên bản tài liệu | Test có thể dựa trên quy tắc lỗi thời | Ghi nguồn, phiên bản và ngày hiệu lực |
| Tự đoán khi yêu cầu mơ hồ | Expected không được phê duyệt, kết quả test thiếu tin cậy | Tạo câu hỏi làm rõ và ghi giả định/rủi ro |
| Chỉ đo coverage bằng số lượng test | Test trùng lặp vẫn làm tỷ lệ cao | Đánh giá liên kết, chất lượng, rủi ro và điều kiện chưa thử |
| Phân tích quá chi tiết trước khi hiểu rủi ro | Tốn thời gian vào trường hợp ít giá trị | Ưu tiên theo tác động, khả năng và thay đổi |
| Không cập nhật test khi căn cứ đổi | Bộ test không còn đại diện cho sản phẩm được yêu cầu | Dùng traceability và phân tích tác động thay đổi |

## 13. Bài tập vận dụng

### Bài tập 1 — Tìm điểm mơ hồ trong yêu cầu

**Yêu cầu:** “Hệ thống phải gửi thông báo sớm cho người học khi khóa học sắp bắt đầu.”

Hãy chỉ ra ít nhất năm điểm cần làm rõ trước khi viết test case và nêu một điều kiện kiểm thử có thể tạo sau khi có quyết định.

**Gợi ý đáp án:**

- “Sắp bắt đầu” là trước bao lâu? 24 giờ, 1 giờ hay theo cấu hình?
- Múi giờ lấy theo khóa học, người học hay máy chủ?
- Gửi qua email, push hay cả hai?
- Nếu thông tin liên hệ thiếu hoặc người học tắt push thì xử lý thế nào?
- Gửi lặp có được phép không? Cách nhận biết đã gửi?
- Khóa học đổi lịch hoặc bị hủy sau khi thông báo thì gửi cập nhật ra sao?
- Có yêu cầu về độ trễ, tỷ lệ gửi thành công hoặc retry không?

Sau khi quyết định, một điều kiện có thể là: “Với khóa học bắt đầu sau đúng 24 giờ theo múi giờ đã quy định, người học đủ điều kiện nhận đúng một thông báo qua kênh đã đăng ký trong khoảng thời gian SLA đã thống nhất.”

### Bài tập 2 — Chọn kỹ thuật phân tích

**Tình huống:** API đổi mật khẩu yêu cầu mật khẩu mới dài 12–64 ký tự, phải có ít nhất một chữ hoa và một chữ số; token xác minh phải còn hiệu lực và chưa sử dụng.

Chọn kỹ thuật để suy ra điều kiện và đề xuất dữ liệu kiểm thử.

**Gợi ý đáp án:**

- Phân hoạch tương đương: mật khẩu hợp lệ/không hợp lệ, token hợp lệ/hết hạn/đã dùng/không tồn tại.
- Giá trị biên: độ dài 11, 12, 13, 63, 64, 65 ký tự; xác định cách đếm Unicode nếu yêu cầu chưa rõ.
- Bảng quyết định: mật khẩu đạt/không đạt kết hợp token hợp lệ/không hợp lệ.
- Trạng thái: token chuyển từ chưa dùng sang đã dùng; lần dùng thứ hai phải bị từ chối.
- Expected phải gồm cả kết quả API và việc mật khẩu có thực sự được cập nhật; không ghi mật khẩu/token thật vào log.

### Bài tập 3 — Đánh giá độ bao phủ

**Tình huống:** Một story có 8 yêu cầu. Ma trận truy vết cho thấy cả 8 yêu cầu đều có test case, nhưng test chỉ chạy luồng thành công và không có test về timeout, phân quyền hoặc dữ liệu biên.

Hãy đánh giá có thể kết luận đã bao phủ đầy đủ chưa và cần làm gì tiếp theo.

**Gợi ý đáp án:**

Không thể kết luận đầy đủ chỉ từ requirement coverage. Cần phân rã mỗi yêu cầu thành điều kiện, rủi ro và trường hợp âm/biên; bổ sung kiểm thử phân quyền, timeout và dữ liệu biên theo căn cứ; xác định expected và bằng chứng; cập nhật ma trận truy vết và ghi rõ rủi ro còn lại.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Căn cứ kiểm thử và đối tượng kiểm thử khác nhau thế nào?  
**Đáp án:** Đối tượng là thứ được đánh giá; căn cứ là thông tin dùng để xác định điều gì cần kiểm tra và kết quả đúng.

**Câu 2.** Vì sao không nên dùng hành vi hiện tại của hệ thống làm test oracle duy nhất?  
**Đáp án:** Hành vi hiện tại có thể chứa defect hoặc chưa phù hợp với yêu cầu đã phê duyệt.

**Câu 3.** Khi yêu cầu “phải nhanh” không có ngưỡng, cần làm gì?  
**Đáp án:** Làm rõ phép đo, ngưỡng, phân vị, tải, thiết bị/mạng và môi trường trước khi xác định expected hiệu năng.

**Câu 4.** Phân tích giá trị biên có tác dụng gì?  
**Đáp án:** Tập trung vào ranh giới giữa các phân hoạch, nơi điều kiện so sánh và xử lý ngưỡng thường sai.

**Câu 5.** 100% requirement coverage có nghĩa là mọi rủi ro đã được kiểm tra không?  
**Đáp án:** Không. Một yêu cầu có thể cần nhiều điều kiện, dữ liệu, trạng thái và rủi ro; cần đánh giá chiều sâu và chất lượng test.

**Câu 6.** Khi hai tài liệu mâu thuẫn, kiểm thử viên nên tự chọn cách hiểu dễ kiểm thử nhất không?  
**Đáp án:** Không. Phải ghi nhận mâu thuẫn, xác định chủ sở hữu có thẩm quyền và xin quyết định trước khi chốt expected.

## Ghi nhớ

Phân tích căn cứ kiểm thử giúp trả lời câu hỏi **“điều gì cần kiểm tra và vì sao?”** trước khi nhóm quyết định viết test case hoặc chọn công cụ. Hãy xác định nguồn và phiên bản, đánh giá tính đúng đắn/đầy đủ/nhất quán/khả năng kiểm chứng, phân rã quy tắc thành điều kiện, mở rộng bằng kỹ thuật phân tích và ưu tiên theo rủi ro.

Một bộ test đáng tin cậy cần truy vết được về căn cứ có thẩm quyền, có expected rõ ràng và thể hiện cả phạm vi đã kiểm tra lẫn phần còn chưa biết. Khi căn cứ thay đổi, điều kiện, test case và đánh giá bao phủ cũng phải được xem xét lại.
