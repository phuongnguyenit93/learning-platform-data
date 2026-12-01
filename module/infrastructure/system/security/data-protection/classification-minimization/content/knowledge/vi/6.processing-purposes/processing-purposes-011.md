# Không thu thập “just in case”

## 1. Tình huống mở đầu: một biểu mẫu chứa cả tương lai

Một nền tảng học tập chuẩn bị phát hành tính năng đăng ký tài khoản và học khóa miễn phí. Nhóm sản phẩm dự kiến có thể mở thêm cửa hàng bán sách, chứng chỉ xác minh danh tính và chức năng gợi ý nghề nghiệp trong những năm tới. Vì thế, biểu mẫu đăng ký được đề xuất với email, họ tên pháp lý, ngày sinh, số điện thoại, địa chỉ nhà, nghề nghiệp, thu nhập và ảnh giấy tờ tùy thân.

Lập luận “thu ngay để sau này đỡ phải hỏi lại” nghe có vẻ tiết kiệm công sức, nhưng mang theo những câu hỏi chưa được trả lời: dữ liệu đó dùng cho chức năng nào đang hoạt động, ai cần truy cập, giữ đến bao giờ, xử lý thế nào nếu chức năng dự kiến không bao giờ ra mắt, và vì sao những người chỉ muốn học miễn phí phải cung cấp thông tin không liên quan?

Đây là **thu thập dữ liệu “just in case”**, tức thu trước vì nghĩ *có thể sẽ cần*, chưa có mục đích cụ thể và nhu cầu đã được kiểm chứng. Trong thiết kế bảo vệ dữ liệu, một khả năng tương lai mơ hồ không tự tạo ra lý do để thu thập dữ liệu cá nhân ngay hôm nay.

**Nguyên tắc trọng tâm:** chỉ thu những dữ liệu phù hợp, liên quan và giới hạn ở mức cần thiết cho mục đích đã xác định; thu tại thời điểm cần sử dụng, chia sẻ đúng phạm vi và giữ trong thời hạn có căn cứ. Điều này **không đồng nghĩa cắt bỏ dữ liệu thiết yếu** cho chức năng, an toàn hoặc nghĩa vụ hợp lệ.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài học thuộc chương **Mục đích xử lý** và kết nối việc thiết kế mục đích với **kiểm kê dữ liệu, gắn nhãn nhạy cảm, phạm vi chia sẻ, masking, giới hạn thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử** trong toàn bộ vòng đời.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện lời giải thích “có thể sau này cần”, “để dành cho AI/analytics” hoặc “cứ lưu cho chắc” và chỉ ra vấn đề của chúng.
2. Viết mô tả **mục đích xử lý** đủ cụ thể để kiểm tra một trường dữ liệu có thực sự cần thiết không.
3. Phân biệt nhu cầu hiện tại, nhu cầu tương lai đã có kế hoạch, thử nghiệm có phạm vi và nghĩa vụ lưu giữ thực tế.
4. Đánh giá cách thu ít hơn mà vẫn đáp ứng chức năng, mức an toàn và yêu cầu áp dụng.
5. Thiết kế quy trình thay đổi mục đích và ra mắt tính năng mới mà không biến kho dữ liệu cũ thành nguồn sử dụng tùy ý.
6. Áp dụng giới hạn thu thập trong API, biểu mẫu, event, telemetry, log, data warehouse, backup và dữ liệu thử nghiệm.
7. Dùng bảng mục đích–trường dữ liệu, quy tắc retention và chỉ số để kiểm chứng việc triển khai.

## 2. “Just in case” là gì và vì sao không đủ?

### 2.1. Thu thập và xử lý là hai quyết định liên quan

**Thu thập dữ liệu** là một hoạt động xử lý. Vòng đời xử lý còn bao gồm ghi nhận, tổ chức, lưu trữ, truy vấn, biến đổi, chia sẻ, sử dụng lại, phân tích, hạn chế, xóa và các thao tác khác tùy bối cảnh. Một trường đã thu có thể bị nhân bản sang nhiều nơi dù chức năng ban đầu không dùng tới.

Ví dụ: ngày sinh được thu ở biểu mẫu đăng ký, lưu vào database, truyền qua sự kiện `UserRegistered`, xuất vào warehouse và xuất hiện trong log khi validation lỗi. Đến lúc đội phát triển quyết định không cần ngày sinh, việc xóa cột khỏi biểu mẫu không xóa được toàn bộ những bản sao đã tạo.

Vì vậy, nguyên tắc **purpose limitation (giới hạn mục đích)** và **data minimization (tối thiểu hóa dữ liệu)** phải được xét song song:

| Nguyên tắc | Câu hỏi chủ đạo | Ví dụ |
| --- | --- | --- |
| Xác định mục đích | Ta xử lý dữ liệu để tạo kết quả cụ thể nào? | Gửi liên kết xác minh tài khoản |
| Giới hạn mục đích | Có được dùng dữ liệu cho mục đích khác không và cần đánh giá gì? | Email đăng ký không mặc nhiên trở thành danh sách tiếp thị |
| Tối thiểu hóa | Lượng và độ chi tiết dữ liệu này có thực sự cần không? | Xác minh email không cần ảnh giấy tờ |
| Giới hạn thời gian lưu | Cần giữ bao lâu và điều kiện xóa là gì? | Token xác minh hết hiệu lực thì không còn được sử dụng |
| Phân loại và bảo vệ | Dữ liệu còn lại nhạy cảm thế nào, ai được tiếp cận? | Email cá nhân cần quyền truy cập phù hợp |

Một mục đích có thể hợp lệ mà bộ dữ liệu đề xuất vẫn quá lớn. Ngược lại, chỉ giữ một trường không bảo đảm mục đích sử dụng của trường đó phù hợp.

### 2.2. Những lời giải thích mơ hồ thường gặp

| Lời đề xuất | Vì sao chưa đủ làm căn cứ thu thập? | Cách chuyển thành yêu cầu có thể đánh giá |
| --- | --- | --- |
| “Để dành cho tính năng sau này” | Chưa biết tính năng có ra mắt, khi nào, cần trường nào | Tách kế hoạch tương lai; thu khi chức năng có nhu cầu thực |
| “AI có thể cần càng nhiều dữ liệu càng tốt” | Mục tiêu, đầu ra, chất lượng dữ liệu và rủi ro chưa rõ | Xác định bài toán mô hình, thuộc tính thực sự cần, phép thử có giới hạn |
| “Cứ giữ để debug” | Không rõ lỗi nào cần dữ liệu gốc hoặc giữ bao lâu | Định nghĩa tín hiệu kỹ thuật, retention và đường truy cập chẩn đoán |
| “Phòng trường hợp tranh chấp” | Không chứng minh mọi trường và mọi hồ sơ đều cần giữ vô hạn | Xác định loại chứng cứ, căn cứ và thời hạn cụ thể |
| “Lỡ cần phân tích lại dữ liệu lịch sử” | Lợi ích giả định có thể nhỏ hơn chi phí và rủi ro | Xem có thể giữ chỉ số tổng hợp hoặc snapshot tối thiểu không |
| “Đã có trong form thì cho vào DB luôn” | Khả năng kỹ thuật không quyết định tính cần thiết | Rà soát field contract theo mục đích trước khi tạo schema |
| “Thu dữ liệu tùy chọn thì không sao” | Người dùng vẫn cung cấp, hệ thống vẫn phải xử lý và bảo vệ | Xác định mục đích cho cả trường optional và bỏ nếu không cần |

Không phải mọi dự báo nhu cầu tương lai đều vô giá trị. Chúng hữu ích để **thiết kế hệ thống có thể mở rộng** và chuẩn bị kế hoạch thu thập tại thời điểm thích hợp. Nhưng cần tách khả năng mở rộng kỹ thuật khỏi quyết định **lưu sẵn dữ liệu về con người**.

### 2.3. Vì sao “cứ lưu thêm” tạo rủi ro?

Rủi ro gia tăng qua nhiều chiều:

- **Lộ lọt:** càng nhiều giá trị nhạy cảm được lưu, hậu quả tiềm tàng khi bị truy cập trái phép càng lớn.
- **Sử dụng vượt mục đích:** dữ liệu “đang có sẵn” dễ trở thành đầu vào cho một hoạt động không được thiết kế ban đầu.
- **Khả năng ghép nối:** nhiều thuộc tính kết hợp có thể cho phép nhận diện hoặc suy luận nhạy cảm, ngay cả khi từng trường có vẻ ít rủi ro.
- **Chi phí vận hành:** phải phân loại, mã hóa, phân quyền, sao lưu, hỗ trợ chỉnh sửa/xóa, kiểm toán và quản lý nhà cung cấp cho tất cả trường đã thu.
- **Tính chính xác:** dữ liệu thu trước có thể lỗi thời khi thật sự cần; địa chỉ giao hàng lưu từ hai năm trước có thể không còn đúng.
- **Niềm tin và trải nghiệm:** yêu cầu thông tin không liên quan có thể khiến người dùng bỏ đăng ký hoặc cảm thấy bị theo dõi.

**Mã hóa, RBAC hoặc sự đồng ý không tự chứng minh rằng một trường dữ liệu cần được thu.** Các biện pháp đó giải quyết những câu hỏi riêng và phải được thiết kế kết hợp với minimization.

## 3. Thế nào là một mục đích xử lý đủ cụ thể?

Mục đích phải cho phép nhóm sản phẩm và kỹ thuật kiểm tra **đầu vào cần thiết, kết quả cần đạt, bên sử dụng và thời hạn**. Những cụm chung chung như “nâng cao trải nghiệm”, “cải thiện dịch vụ” hoặc “phục vụ phân tích” thường không đủ để quyết định trường nào thực sự cần.

### 3.1. Viết mục đích thành một phát biểu kiểm chứng được

Một mẫu hữu ích:

> **[Chủ thể hoặc hệ thống]** cần **[dữ liệu/thuộc tính]** để **[hoạt động cụ thể]**, tạo ra **[kết quả có thể quan sát]**, trong **[phạm vi người dùng/giao dịch]**, với **[thời điểm và thời hạn cần thiết]**.

Ví dụ:

- **Cụ thể:** “Dùng email của người học để gửi đường dẫn xác minh trong quá trình tạo tài khoản, sau đó dùng email làm kênh liên hệ liên quan tới tài khoản theo lựa chọn và chính sách hiện hành”.
- **Mơ hồ:** “Thu email và điện thoại để làm marketing, chăm sóc và phát triển các tính năng có thể cần”.
- **Cụ thể:** “Dùng địa chỉ giao nhận của đơn hàng vật lý để chuyển tới đơn vị vận chuyển được chỉ định trong thời gian thực hiện giao hàng và các nghĩa vụ liên quan”.
- **Mơ hồ:** “Thu địa chỉ nhà của mọi người đăng ký vì tương lai có thể bán sản phẩm”.

Một phát biểu cụ thể vẫn phải được đánh giá về tính phù hợp, căn cứ xử lý và mức dữ liệu cần thiết. Viết câu rõ không tự tạo quyền thu thập dữ liệu.

### 3.2. Tách mục đích thành các quyết định

Đối với mỗi mục đích, cần ghi:

1. **Kết quả bắt buộc:** chức năng nào thất bại hoặc rủi ro nào phát sinh nếu thiếu dữ liệu?
2. **Đối tượng và phạm vi:** dữ liệu của ai, giao dịch nào, giai đoạn nào?
3. **Nhóm trường thực sự cần:** giá trị gốc, một phần giá trị hay chỉ kết quả điều kiện?
4. **Cách sử dụng:** đọc, gửi thông báo, xác minh, đối soát, tổng hợp hay tạo báo cáo?
5. **Người nhận:** dịch vụ nội bộ, nhóm nhân sự hay bên thứ ba nào cần thông tin?
6. **Thời điểm thu:** lúc đăng ký, lúc giao dịch phát sinh, khi yêu cầu chức năng đặc biệt?
7. **Lưu giữ:** điều kiện bắt đầu tính hạn, thời điểm hết mục đích, ngoại lệ hợp lệ.
8. **Người chịu trách nhiệm và bằng chứng:** ai phê duyệt, cách kiểm chứng tính cần thiết?

### 3.3. Mục đích khác với căn cứ xử lý

**Mục đích** trả lời “để làm gì”; **căn cứ xử lý** trả lời “trên cơ sở nào hoạt động này được thực hiện theo quy định áp dụng”. Không nên đồng nhất “người dùng đã đồng ý” với “mọi trường đều cần thiết”. Tùy quy định và bối cảnh, hoạt động xử lý có thể dựa trên các căn cứ khác nhau; các quyền và nghĩa vụ tương ứng cũng khác nhau.

Chẳng hạn, địa chỉ giao hàng có thể cần thiết để thực hiện việc giao một cuốn sách, nhưng không vì thế mà được mặc định dùng cho quảng cáo địa phương hoặc theo dõi vị trí dài hạn. Khi xuất hiện mục đích mới, phải đánh giá lại theo chính sách và pháp luật áp dụng.

## 4. Kiểm tra tính cần thiết trước khi thêm trường

Một cách tiếp cận thực dụng là coi mỗi trường dữ liệu như một **quyết định có bằng chứng** thay vì mặc định giữ lại.

### 4.1. Bài kiểm tra sáu bước

**Bước 1 — Mục đích hiện tại là gì?** Phải có tính năng, kiểm soát an ninh hoặc nghĩa vụ cụ thể. Nếu chỉ là giả định tương lai, đưa vào danh sách nhu cầu cần khám phá.

**Bước 2 — Không thu trường này thì điều gì xảy ra?** Xác định tác động đo được: không giao được hàng, không xác minh được điều kiện, không hoàn tất được quy trình hay chỉ mất một khả năng phân tích chưa được yêu cầu.

**Bước 3 — Có dữ liệu thay thế ít hơn không?** Xem xét cờ đúng/sai, khoảng giá trị, mã tham chiếu, dữ liệu tổng hợp, dữ liệu đã giảm định danh hoặc xác minh bởi dịch vụ chuyên trách.

**Bước 4 — Có thể thu muộn không?** Thu khi người dùng dùng tính năng thay vì yêu cầu từ lúc tạo tài khoản.

**Bước 5 — Có cần lưu giá trị gốc không?** Một kết quả tính toán hoặc trạng thái xác minh có thể đủ cho một mục đích; dữ liệu thô có thể xử lý tạm thời nếu phù hợp.

**Bước 6 — Ai được nhận và giữ bao lâu?** Một trường cần cho nghiệp vụ A không đồng nghĩa mọi service, log hay consumer phải có bản sao.

### 4.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Đề xuất thu một trường mới"] --> B{"Mục đích hiện tại hoặc nghĩa vụ cụ thể?"}
    B -->|"Chưa có"| FUTURE["Lưu yêu cầu trong backlog; thiết kế khả năng hỏi sau"]
    B -->|"Có"| C{"Không có trường này thì mục đích bị ảnh hưởng đáng kể?"}
    C -->|"Không"| DROP["Không thu; hoặc bỏ khỏi phạm vi"]
    C -->|"Có"| D{"Có đầu vào ít nhạy cảm/ít chi tiết hơn?"}
    D -->|"Có"| LESS["Chọn phương án ít dữ liệu hơn đủ chức năng"]
    D -->|"Không"| NEED["Thu trường cần thiết"]
    LESS --> WHEN{"Cần ngay lúc này?"}
    NEED --> WHEN
    WHEN -->|"Chưa"| LATER["Chỉ thu khi sự kiện nghiệp vụ xảy ra"]
    WHEN -->|"Có"| POLICY["Gắn mục đích, owner, nhãn, người nhận, retention"]
    LATER --> POLICY
    POLICY --> TEST["Kiểm chứng chức năng, an toàn và rủi ro"]
```

Nhánh “ảnh hưởng đáng kể” cần được phân tích có căn cứ. Chẳng hạn một hệ thống xác minh thanh toán phải giữ đủ dữ liệu cần thiết cho chống gian lận hoặc nghĩa vụ lưu giữ, dù dữ liệu đó không trực tiếp hiển thị cho người dùng.

### 4.3. Ma trận đánh giá từng trường

Giả sử nền tảng học trực tuyến chỉ cung cấp khóa miễn phí và diễn đàn thảo luận:

| Trường đề xuất | Nhu cầu hiện tại | Quyết định minh họa | Khi nào đánh giá lại? |
| --- | --- | --- | --- |
| Email | Tạo tài khoản và gửi thông tin xác minh theo thiết kế | Thu khi đăng ký, bảo vệ và giới hạn chia sẻ | Khi đổi phương thức xác thực hoặc liên hệ |
| Tên hiển thị | Hiển thị trong diễn đàn | Thu một bí danh phù hợp, không mặc định yêu cầu tên pháp lý | Khi triển khai chứng chỉ xác minh |
| Mật khẩu | Chỉ cần nếu chọn xác thực bằng mật khẩu | Chọn phương thức xác thực phù hợp; nếu dùng mật khẩu, không lưu plaintext | Khi đổi kiến trúc xác thực |
| Ngày sinh đầy đủ | Chưa có tính năng giới hạn độ tuổi | Không thu mặc định | Khi có khóa học yêu cầu xác minh điều kiện tuổi |
| Địa chỉ nhà | Chưa bán/ship sách vật lý | Không thu | Khi tạo đơn giao hàng |
| Nghề nghiệp | Chưa có mục đích rõ | Không thu | Khi có khảo sát hoặc dịch vụ phù hợp được đánh giá |
| Ảnh giấy tờ | Chưa có quy trình xác minh bắt buộc | Không thu | Khi có chức năng/ nghĩa vụ xác minh cụ thể |
| GPS chính xác | Không cần cho việc đọc bài học | Không thu | Chỉ đánh giá nếu có nhu cầu phù hợp và cách thay thế |
| Tiến độ học | Cần đánh dấu bài đã hoàn thành | Chỉ giữ trạng thái và định danh cần cho tài khoản | Khi đổi cách tính tiến độ/chứng chỉ |

Bảng chỉ là ví dụ. Nếu sản phẩm có nghĩa vụ đặc biệt liên quan tới trẻ em, xác minh danh tính, kế toán hoặc an toàn, tập dữ liệu cần thiết có thể khác. Phải đánh giá theo bối cảnh thực tế thay vì lấy bảng minh họa làm quy tắc pháp lý.

## 5. Thiết kế cho tương lai mà không thu dữ liệu tương lai

Thiết kế có thể hỗ trợ những chức năng chưa ra mắt **mà không lưu sẵn dữ liệu cá nhân**.

### 5.1. Thu thập theo thời điểm phát sinh nhu cầu

**Progressive collection** là cách chỉ hỏi dữ liệu khi người dùng thực hiện hoạt động cần dữ liệu đó:

- Đăng ký khóa miễn phí: thu thông tin tài khoản cần thiết.
- Đặt sách giấy: lúc tạo đơn mới thu địa chỉ giao hàng.
- Xin chứng chỉ có xác minh: lúc yêu cầu cấp chứng chỉ mới thực hiện quy trình xác minh.
- Đăng ký khóa học có giới hạn tuổi: chỉ thu bằng chứng hoặc trạng thái kiểm tra điều kiện phù hợp.

Nếu người dùng không bao giờ dùng chức năng giao hàng, ứng dụng không cần biết địa chỉ nhà của họ. Điều này cũng tránh sử dụng dữ liệu cũ có thể đã lỗi thời.

### 5.2. Có thể thiết kế schema và giao diện mở rộng trước

Đội phát triển có thể:

- Tách các bước đăng ký, giao hàng và xác minh thành những biểu mẫu/DTO riêng.
- Chuẩn bị module nhận và quản lý địa chỉ nhưng chưa tạo bản ghi địa chỉ cho người dùng chưa đặt hàng.
- Dùng versioned API/schema để thêm thuộc tính khi tính năng được phê duyệt.
- Thiết kế luồng gắn nhãn và retention ngay từ đầu cho các loại dữ liệu có thể xuất hiện.
- Viết test bằng dữ liệu tổng hợp để thử trường hợp tương lai.

Một cột nullable trong thiết kế schema có thể hỗ trợ khả năng mở rộng, nhưng **không nên tự động lấp đầy cột bằng dữ liệu thu từ biểu mẫu hiện tại** khi chưa có mục đích. Việc tạo kho trống vẫn cần xem xét an toàn và quyền truy cập khi sử dụng sau này.

### 5.3. Có thể nghiên cứu nhu cầu tương lai mà không tích lũy dữ liệu thô

Nếu nhóm đang cân nhắc tính năng gợi ý nghề nghiệp, có thể bắt đầu từ nghiên cứu người dùng, dữ liệu tổng hợp có căn cứ, phỏng vấn tự nguyện theo phạm vi nghiên cứu, hoặc dữ liệu giả lập để thử thuật toán. Nếu cần thử nghiệm có dữ liệu cá nhân, phải xác định mục tiêu nghiên cứu, đối tượng, trường cần thiết, thời hạn, bảo vệ và căn cứ xử lý phù hợp.

Không nên dùng câu “sau này có thể huấn luyện AI” để bật mặc định việc ghi toàn bộ tương tác hoặc thu dữ liệu nhạy cảm. Mục đích huấn luyện, đánh giá mô hình và giám sát vận hành có thể yêu cầu tập dữ liệu khác nhau, và cần được thẩm định riêng.

### 5.4. Khi dữ liệu lịch sử có giá trị thật

Đôi khi việc đánh giá xu hướng qua thời gian hoặc phát hiện gian lận có nhu cầu giữ dữ liệu lịch sử. Khi đó không cần phủ nhận nhu cầu; cần mô tả:

1. Câu hỏi phải trả lời bằng dữ liệu lịch sử và lý do không thể trả lời bằng số liệu tổng hợp.
2. Khoảng thời gian và độ hạt cần giữ.
3. Loại dữ liệu nhạy cảm nào có thể bỏ hoặc biến đổi ngay.
4. Quyền truy cập, mục đích, vùng lưu và thời hạn theo chính sách.
5. Cách đánh giá lại định kỳ để tránh việc giữ vô hạn sau khi nhu cầu kết thúc.

“Cần nghiên cứu xu hướng mua hàng ba tháng để dự báo tồn kho” là giả thuyết có thể kiểm chứng. “Giữ mọi giao dịch nguyên bản mãi mãi để sau này làm gì đó” chưa đủ rõ.

## 6. Purpose registry: đưa mục đích thành một phần của quản trị dữ liệu

Một **purpose registry** là danh mục quản lý các mục đích xử lý cùng tài sản, trường dữ liệu, chủ sở hữu, bên nhận và retention. Không có định dạng phổ quát bắt buộc; điều quan trọng là có khả năng truy vết và rà soát khi hệ thống thay đổi.

### 6.1. Ví dụ hồ sơ mục đích

```yaml
purpose:
  id: verify-learner-email
  description: Xác minh quyền sử dụng địa chỉ email khi tạo tài khoản
  owner: identity-team
  trigger: learner_registration
  subjects: [learner]
  required_data:
    - email
    - verification_token_reference
  excluded_data:
    - date_of_birth
    - national_identity_document
    - home_address
  source: registration-form
  recipients:
    - verification-service
    - email-delivery-provider
  classification:
    email: CONFIDENTIAL
    verification_token_reference: RESTRICTED
  retention:
    reference: email-verification-policy
    event: token_expires_or_is_used
  review_trigger:
    - purpose_change
    - new_recipient
    - schema_change
    - new_data_category
  status: approved_for_defined_scope
```

Đây là **metadata minh họa**, không phải cú pháp chính sách tự động của Spring Boot hoặc một chuẩn pháp lý. Giá trị `CONFIDENTIAL`, `RESTRICTED` chỉ có ý nghĩa theo taxonomy cụ thể. Mã tham chiếu xác minh cũng phải được bảo vệ theo mức rủi ro; không lưu token thô, bí mật, dữ liệu định danh thực hoặc khóa ánh xạ trong registry.

Mỗi mục đích nên có quan hệ nhiều–nhiều với trường dữ liệu: một trường như email có thể phục vụ các mục đích khác nhau, nhưng **mỗi mục đích cần phạm vi, điều kiện sử dụng và retention phù hợp**. Không nên coi việc một mục đích cho phép xử lý email là quyền mặc định của mọi consumer khác.

### 6.2. Bảng quyết định mục đích–trường dữ liệu

| Purpose ID | Trường | Vì sao cần | Độ chi tiết | Người nhận | Thời điểm | Retention |
| --- | --- | --- | --- | --- | --- | --- |
| `account-registration` | Email | Định danh kênh đăng ký và xác minh | Email đầy đủ cho luồng xác minh | Identity service, provider gửi thư | Đăng ký | Theo vòng đời tài khoản và quy tắc xác minh |
| `course-progress` | `learner_id`, `lesson_id`, trạng thái | Ghi nhận bài học hoàn thành | Chỉ mã và trạng thái cần thiết | Progress service | Khi hoàn thành | Theo chính sách tiến độ/học tập |
| `ship-printed-book` | Địa chỉ giao hàng | Thực hiện chuyến giao sách | Đủ địa chỉ cho vận chuyển | Fulfillment, đơn vị vận chuyển được chỉ định | Khi đặt sách | Theo nghĩa vụ đơn hàng |
| `monthly-completion-report` | Khóa, tháng, số đếm | Đo mức hoàn thành | Tổng hợp theo khóa/tháng | Báo cáo nội bộ | Khi lập báo cáo | Theo chính sách báo cáo |
| `issue-diagnostics` | Mã lỗi, request ID, thời điểm | Tìm nguyên nhân lỗi | Metadata kỹ thuật đã lọc | Operations/SRE | Khi phát sinh lỗi | Retention log ngắn và có căn cứ |

Thời hạn trong bảng được mô tả bằng chính sách thay vì số ngày tùy ý. Các nhóm khác nhau có thể cần retention riêng vì mục đích hoặc nghĩa vụ không giống nhau. Nếu chưa có chính sách, đánh dấu là khoảng trống cần phê duyệt chứ không tự giả định “giữ mãi”.

### 6.3. Liên kết purpose registry với inventory và data lineage

```mermaid
flowchart LR
    REQ["Nhu cầu tính năng hoặc nghĩa vụ"] --> PURPOSE["Purpose registry<br/>mục đích đã xác định"]
    PURPOSE --> FIELD["Field contract<br/>trường cần, loại trừ, độ chi tiết"]
    FIELD --> COLLECT["Form / API / Job thu dữ liệu"]
    COLLECT --> STORE[("Kho dữ liệu có nhãn")]
    STORE --> FLOW["Data flow & lineage<br/>bản sao và đích dẫn xuất"]
    FLOW --> POLICY["Quyền, chia sẻ, retention và xóa"]
    POLICY --> REVIEW["Review khi mục đích/consumer thay đổi"]
    REVIEW --> PURPOSE
```

Sơ đồ thể hiện vòng phản hồi quản trị. Một thay đổi ở bước cuối có thể khiến nhóm cần bỏ trường khỏi form ban đầu, chuyển bước thu thập sang thời điểm khác hoặc xóa bản sao không còn mục đích.

## 7. Đưa nguyên tắc vào API và sự kiện

### 7.1. Tách request theo từng mục đích

Không nên dùng một `UserProfileRequest` chứa mọi trường dự kiến tương lai cho tất cả endpoint. Ví dụ, để đăng ký khóa miễn phí có thể dùng DTO rõ ràng:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RegisterLearnerRequest(
    @NotBlank @Email String email,
    @NotBlank @Size(max = 80) String displayName
) {}
```

Đối với một nghiệp vụ khác, chẳng hạn đặt sách vật lý, định nghĩa request khác với những trường có liên quan:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record PlacePrintedBookOrderRequest(
    @NotBlank String bookId,
    @NotNull @Valid DeliveryAddress deliveryAddress
) {}

public record DeliveryAddress(
    @NotBlank String recipientName,
    @NotBlank String street,
    @NotBlank String locality,
    @NotBlank String countryCode
) {}
```

Đây là ví dụ thiết kế; một đơn hàng thực tế có thể cần mã bưu chính, số liên hệ hoặc thuộc tính địa chỉ phù hợp khu vực. Mục đích là **không buộc người chỉ đăng ký tài khoản cung cấp địa chỉ giao hàng**. DTO, Bean Validation và schema giúp giới hạn đầu vào nhưng không tự giải quyết xác thực, phân quyền, chống lạm dụng hoặc căn cứ xử lý.

Ở backend nên sử dụng danh sách trường được phép, tránh ánh xạ request tùy ý sang entity chứa cả dữ liệu nhạy cảm. Với các trường không thuộc schema, hệ thống có thể từ chối theo chính sách hoặc xử lý một cách được kiểm soát; tuyệt đối không âm thầm lưu mọi thuộc tính chưa được phê duyệt.

### 7.2. Dùng projection khi trả dữ liệu và chia sẻ

Một trang danh sách khóa học có thể chỉ cần:

```sql
SELECT
    course_id,
    course_title,
    completion_percent
FROM learner_course_progress
WHERE learner_id = :authorized_learner_id;
```

`authorized_learner_id` phải được xác định từ danh tính và phạm vi đã kiểm tra ở backend, không tin giá trị do người dùng tự gửi. Phép chiếu chỉ những cột cần thiết là **minimization**; kiểm tra quyền xem bản ghi là **authorization**. Cả hai đều cần thiết.

Không gửi toàn bộ đối tượng tài khoản đến frontend rồi chỉ ẩn những trường như ngày sinh hoặc số điện thoại bằng giao diện. Khi payload đã đến browser, dữ liệu có thể bị xem qua công cụ phát triển, lưu cache hoặc truyền tiếp.

### 7.3. Sự kiện nghiệp vụ không phải bản sao toàn bộ entity

Một thiết kế “để dành cho mọi consumer”:

```json
{
  "event": "learner_registered",
  "learner": {
    "id": "L-28",
    "email": "learner@example.test",
    "phone": "example-phone",
    "address": "example-address",
    "dateOfBirth": "1999-03-12",
    "preferences": {"marketing": false}
  }
}
```

Nếu consumer chỉ cần thống kê số tài khoản được tạo theo ngày, có thể tổng hợp tại nguồn rồi phát:

```json
{
  "metric": "daily_registrations",
  "date": "2026-11-30",
  "count": 52
}
```

Một consumer xác minh tài khoản có thể cần email và mã tham chiếu riêng; consumer chăm sóc khách hàng có thể cần một tập trường khác. **Thiết kế hợp đồng dữ liệu theo mục đích của từng consumer** thay vì phát sự kiện “toàn bộ hồ sơ” cho mọi người nhận.

Khi giảm payload, phải kiểm tra consumer thực sự dùng gì, hỗ trợ version/migration và xử lý các bản event cũ còn trong broker, retry hoặc dead-letter queue. Việc thay event mới không tự xóa dữ liệu đã gửi trước đó.

## 8. Các điểm thu thập “just in case” ngoài biểu mẫu

### 8.1. Logging và telemetry

Một middleware có thể ghi toàn bộ request hoặc response “để sau này debug”. Điều này biến log thành kho dữ liệu cá nhân thứ hai, đôi khi với quyền truy cập rộng hơn database nghiệp vụ.

Ví dụ cần tránh:

```java
// Request có thể chứa email, token và dữ liệu nhạy cảm.
log.info("incoming request: {}", request);
```

Thay bằng log có mục đích rõ, giới hạn trường:

```java
log.info(
    "registration_result requestId={} outcome={} errorCode={}",
    requestId,
    outcome,
    safeErrorCode
);
```

Mã request và các giá trị kỹ thuật vẫn phải được phân loại phù hợp với khả năng liên kết và bối cảnh. Nên rà soát cả exception, APM, distributed tracing, session replay, crash reporting và analytics SDK: việc không tự viết dòng log không chứng minh rằng dữ liệu không bị thu qua công cụ tích hợp.

Nếu một mục đích an ninh thực sự cần tín hiệu như địa chỉ IP, thiết bị hoặc tần suất yêu cầu, hãy xác định tín hiệu tối thiểu, độ chính xác, quyền truy cập và retention riêng. Không được xóa bỏ yêu cầu an toàn hợp lệ chỉ để tối ưu số lượng trường.

### 8.2. Analytics và mục đích nghiên cứu

Một dashboard về tỷ lệ hoàn thành theo khóa có thể chỉ cần `course_id`, tháng, số người bắt đầu và hoàn thành. Không nên mặc định đưa email, số điện thoại, vị trí chính xác và nội dung bài làm vào data warehouse chỉ vì “sau này nhà phân tích sẽ muốn drill down”.

Nếu cần đếm người học duy nhất, hệ thống nghiệp vụ có thể xử lý `learner_id` trong vùng có kiểm soát để khử trùng lặp rồi chỉ phát kết quả tổng hợp. Tuy nhiên, dữ liệu tổng hợp ở nhóm quá nhỏ vẫn có thể tạo rủi ro suy luận; cần đánh giá kỹ cách lọc, công bố và kết hợp các báo cáo.

### 8.3. Backup, cache và dữ liệu thử nghiệm

Tối thiểu hóa phải bao phủ cả nơi dữ liệu **tình cờ tồn tại**:

| Nơi | Biểu hiện “just in case” | Cách xử lý phù hợp |
| --- | --- | --- |
| Cache | Giữ toàn bộ hồ sơ nhiều tuần dù chức năng chỉ cần trạng thái | Cache các trường cần thiết, có TTL và cơ chế vô hiệu hóa |
| Queue/DLQ | Payload chứa đủ PII, retry giữ vô thời hạn | Giảm payload, hạn chế truy cập và retention cho đường lỗi |
| Backup | Giữ mọi snapshot mãi để dự phòng | Chính sách chu kỳ, thời hạn, quyền phục hồi và xử lý bản cũ |
| Data lake | Copy nguyên bảng vì chưa biết câu hỏi phân tích | Chỉ đưa dataset đã có mục đích/hợp đồng, ưu tiên projection và aggregate |
| Dev/test | Sao chép production vì “test sẽ giống thật hơn” | Ưu tiên dữ liệu tổng hợp; nếu cần dữ liệu thực phải đánh giá và bảo vệ riêng |
| File export | Người dùng tải CSV toàn bộ để sau này dùng | Xuất theo phạm vi và trường yêu cầu, có thời hạn và quyền phù hợp |

Backup có thể có yêu cầu kỹ thuật riêng về thời gian xóa. Không tuyên bố “xóa hoàn toàn” khi dữ liệu còn trong bản phục hồi; cần quản lý vòng đời backup và ngăn việc khôi phục đưa dữ liệu đã hết hạn trở lại sử dụng ngoài chính sách.

## 9. Khi mục đích mới thật sự xuất hiện

Minimization không ngăn phát triển sản phẩm. Nó yêu cầu **quy trình đánh giá mới** trước khi thu thêm hoặc sử dụng lại dữ liệu.

### 9.1. Quy trình thay đổi mục đích

1. **Mô tả tính năng/nhu cầu mới:** đầu ra, đối tượng, phạm vi, thời điểm triển khai, lý do dữ liệu hiện tại chưa đủ.
2. **Liệt kê trường và nguồn:** dữ liệu có sẵn, dữ liệu cần hỏi mới, dữ liệu có thể suy ra hoặc chỉ dùng dạng tổng hợp.
3. **Kiểm tra tính cần thiết:** có phương án ít dữ liệu hoặc ít nhạy cảm hơn mà vẫn đạt kết quả không?
4. **Đánh giá tính phù hợp của việc dùng lại:** mục đích mới có tương thích với việc xử lý ban đầu và căn cứ áp dụng không; có yêu cầu thông báo, đồng ý hoặc biện pháp khác không?
5. **Phân loại và kiểm soát:** nhãn, phân quyền, đối tác nhận, mã hóa, masking, lưu giữ và khả năng xóa.
6. **Cập nhật inventory/data flow/lineage:** xác định những đường mới, bản sao và dữ liệu dẫn xuất.
7. **Thử nghiệm có phạm vi:** dùng dữ liệu tổng hợp/giả lập trước khi cần dữ liệu cá nhân; kiểm tra nghiệp vụ và rủi ro privacy.
8. **Phê duyệt, triển khai và rà soát:** có owner, bằng chứng và trigger đánh giá lại.

Sự phù hợp của việc sử dụng lại dữ liệu phụ thuộc pháp luật và hoàn cảnh. Không có quy tắc chung rằng mọi mục đích mới luôn bắt buộc xin lại đồng ý, hoặc chỉ cần cập nhật thông báo là đủ. Nhóm phụ trách privacy/pháp chế cần xác định yêu cầu khi liên quan.

### 9.2. Có nên dùng dữ liệu cũ khi thêm tính năng?

Ví dụ nền tảng mở dịch vụ gợi ý nghề nghiệp. Hệ thống đã có lịch sử học và kết quả bài tập để phục vụ học tập. Câu hỏi không chỉ là “dữ liệu đã có sẵn chưa?” mà còn:

- Người học có được thông tin về mục đích gợi ý nghề nghiệp và phạm vi xử lý không?
- Kết quả cần dùng tất cả câu trả lời hay chỉ kỹ năng/nhóm chủ đề đã tổng hợp?
- Phép suy luận có tạo thông tin nhạy cảm hoặc tác động đáng kể tới cá nhân không?
- Có thể cho người dùng chọn tham gia và sử dụng bộ dữ liệu hạn chế không?
- Nhóm hoặc nhà cung cấp mô hình nào nhận dữ liệu, giữ bao lâu và có dùng lại để huấn luyện không?

Đánh giá theo các câu hỏi này trước khi mở đường dữ liệu mới. Đừng mặc định “có sẵn trong DB” là lý do để sử dụng lại.

### 9.3. Ngoại lệ và nhu cầu giữ dữ liệu có thật

Các tình huống như kế toán, an ninh, chống gian lận, điều tra sự cố hoặc yêu cầu lưu giữ phục vụ tranh chấp có thể có căn cứ để giữ dữ liệu trong phạm vi nhất định. Điều này khác với “để dành cho chắc” nếu tổ chức:

- Chỉ ra căn cứ hoặc rủi ro cụ thể.
- Xác định dữ liệu nào là cần thiết, không gom mọi trường.
- Có chính sách lưu giữ và ngoại lệ có thời hạn/điều kiện phù hợp.
- Hạn chế việc sử dụng thông thường đối với dữ liệu được giữ cho nghĩa vụ đặc biệt.
- Rà soát và xử lý hết hạn, gồm bản sao và hệ thống nhận dữ liệu.

Không lấy một nhu cầu lưu giữ hợp lệ làm lý do giữ vô thời hạn toàn bộ thông tin của mọi người dùng.

## 10. Tình huống thực hành: hai giai đoạn của một nền tảng học tập

### 10.1. Giai đoạn A: sản phẩm chỉ có khóa học trực tuyến

Yêu cầu đang hoạt động:

- Đăng ký và xác minh tài khoản.
- Xem bài học, lưu tiến độ, tham gia thảo luận.
- Báo cáo số người hoàn thành khóa theo tháng.
- Vận hành an toàn và hỗ trợ lỗi cơ bản.

Đề xuất ban đầu:

| Dữ liệu | Lý do đề xuất | Vấn đề cần làm rõ |
| --- | --- | --- |
| Email | Đăng ký, xác minh | Có phương thức xác thực khác không? Email được dùng cho những thông báo nào? |
| Tên hiển thị | Thảo luận | Có cần họ tên pháp lý không? |
| Ngày sinh | “Sau này mở khóa học cho trẻ em” | Tính năng chưa có; có cần kiểm tra tuổi khi mở khóa cụ thể không? |
| Địa chỉ nhà | “Sau này sẽ giao sách” | Chưa có đơn hàng vật lý |
| Ảnh giấy tờ | “Sau này có chứng chỉ xác minh” | Chưa có yêu cầu xác minh ở phiên bản hiện tại |
| GPS | “Sau này làm bản đồ người học” | Mục đích chưa rõ; thống kê vùng có cần GPS chính xác không? |
| Lịch sử click từng giây | “Để AI phân tích” | Chưa có bài toán, mức dữ liệu và retention xác định |
| Tiến độ học | Đánh dấu bài đã hoàn thành | Cần trong phạm vi tài khoản và tính năng học |

Quyết định có thể là **chỉ thu email, tên hiển thị và dữ liệu tiến độ cần thiết**, cộng thông tin xác thực/an ninh phù hợp với kiến trúc. Những trường phục vụ chức năng tương lai chưa được thu. Analytics dùng các chỉ số đã tổng hợp nếu đủ cho báo cáo.

### 10.2. Giai đoạn B: ra mắt bán sách và chứng chỉ

Sáu tháng sau, công ty thực sự phát hành hai tính năng:

1. **Sách bản in:** người dùng đặt sách, nhập địa chỉ giao nhận ở bước checkout, được thông báo mục đích và phạm vi chia sẻ với đơn vị vận chuyển.
2. **Chứng chỉ xác minh:** chỉ người dùng yêu cầu chứng chỉ thuộc loại cần xác minh mới đi qua quy trình định danh phù hợp; dữ liệu/ bằng chứng được quản lý theo phạm vi, nhãn và retention riêng.

Đây là thời điểm phù hợp để thiết kế và thu dữ liệu bổ sung. Nếu người dùng không đặt sách hoặc không xin chứng chỉ, họ vẫn không phải cung cấp các trường đó.

### 10.3. So sánh hai mô hình

| Tiêu chí | Thu ngay “just in case” | Thu theo mục đích phát sinh |
| --- | --- | --- |
| Dữ liệu của người chỉ học miễn phí | Có thể gồm địa chỉ và giấy tờ | Chỉ dữ liệu phục vụ học trực tuyến |
| Độ chính xác lúc giao sách | Địa chỉ có thể cũ | Hỏi địa chỉ gần thời điểm giao |
| Số bản sao nhạy cảm cần bảo vệ | Dễ tăng ngay từ ngày đầu | Chỉ phát sinh ở luồng tính năng tương ứng |
| Thời gian dữ liệu tồn tại | Có thể kéo dài trước khi dùng | Bắt đầu khi nhu cầu có thật |
| Khả năng giải thích mục đích | Mơ hồ, dựa trên dự báo | Có nghiệp vụ và hợp đồng dữ liệu cụ thể |
| Chi phí tích hợp tương lai | Ít phải thêm form, nhưng nhiều nghĩa vụ dữ liệu | Cần bổ sung luồng thu lúc triển khai, song phạm vi rõ |

Không có nghĩa mọi sản phẩm luôn có thể chờ đến phút cuối để thu dữ liệu. Nếu quy trình hợp lệ đòi hỏi chuẩn bị trước, cần chỉ ra mốc thời gian thật sự cần, độ chi tiết phù hợp và thời hạn lưu; đó vẫn là quyết định dựa trên mục đích cụ thể.

### 10.4. Một thay đổi ở analytics

Nhóm sản phẩm muốn biết khóa nào có tỷ lệ bỏ học cao để chỉnh nội dung. Họ đề xuất ghi email, số điện thoại, vị trí và toàn bộ clickstream vào warehouse.

Có thể bắt đầu bằng cách đo số người bắt đầu và hoàn thành theo khóa, thời điểm ở mức cần thiết, cùng thông tin bước học bị gián đoạn. Nếu cần khử trùng lặp, xử lý định danh tại nguồn rồi xuất số đếm. Chỉ khi mục tiêu cụ thể chứng minh cần dữ liệu cấp cá nhân mới xem xét thiết kế một luồng có quyền, thời hạn và mức bảo vệ riêng.

Nguy cơ suy luận từ các nhóm nhỏ phải được đánh giá. Giảm trường không đồng nghĩa mọi bảng thống kê đều vô danh hoặc không cần kiểm soát.

## 11. Đánh giá và đo lường

Không nên chỉ đếm số trường bị xóa. Thiết kế tốt phải đạt cả **mức tối thiểu** và **mức đủ cho nghiệp vụ**.

| Chỉ số | Cách đánh giá | Câu hỏi đi kèm |
| --- | --- | --- |
| Tỷ lệ trường có purpose ID và owner | Rà soát schema và registry | Mục đích có cụ thể hay chỉ ghi “analytics”? |
| Số trường “future use” được thu | Kiểm kê form, API, database | Tại sao trường chưa phục vụ tính năng lại tồn tại? |
| Số thuộc tính PII trong event và export | Đối chiếu consumer contract | Consumer nào thực sự cần giá trị đó? |
| Số trường không được truy vấn trong thời gian dài | Đối chiếu usage một cách phù hợp | Không dùng có nghĩa bỏ được hay đang cần cho nghĩa vụ? |
| Tỷ lệ tài sản có retention và trigger xóa | Kiểm tra bảng, queue, cache, log, backup | Có dữ liệu hết hạn chưa xử lý không? |
| Số payload nhạy cảm phát hiện trong log/test | Kiểm tra có giới hạn và theo quyền | Có công cụ nào thu ngoài thiết kế không? |
| Tỷ lệ hoàn tất nghiệp vụ, lỗi do thiếu trường | Theo dõi trước/sau thay đổi | Giảm dữ liệu có làm giảm chất lượng/an toàn không? |
| Số mục đích mới được rà soát trước triển khai | Review thay đổi product và data contract | Có hoạt động sử dụng lại dữ liệu chưa phê duyệt không? |

Một trường ít được truy vấn không tự động là dữ liệu thừa: nó có thể phục vụ sự cố hiếm hoặc nghĩa vụ cụ thể. Nhưng trường không có owner, không có mục đích và không có lịch sử dùng rõ ràng là tín hiệu cần điều tra.

### 11.1. Quy trình rà soát định kỳ

1. Chọn một tính năng hoặc một tập dữ liệu nhiều trường.
2. Liệt kê mỗi trường cùng mục đích, owner và người nhận.
3. Kiểm tra bằng chứng sử dụng thực tế và những yêu cầu an toàn/nghĩa vụ.
4. Xác định trường chỉ tồn tại vì giả thuyết tương lai.
5. Đề xuất bỏ, giảm chi tiết, thu muộn hoặc giới hạn retention/chia sẻ.
6. Đối chiếu impact qua data flow và lineage, kể cả consumer và bản sao.
7. Thử nghiệm thay đổi với dữ liệu phù hợp; đánh giá chức năng và rủi ro.
8. Xóa/giảm các bản sao tồn dư theo chính sách, cập nhật registry và tài liệu.

Không xóa dữ liệu đang phục vụ mục đích/ nghĩa vụ hợp lệ chỉ vì không có truy vấn trong một khoảng thời gian ngắn. Quyết định phải có người chịu trách nhiệm và đánh giá phụ thuộc.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Không thu just in case là không được chuẩn bị cho tương lai.” | Trộn thiết kế mở rộng với thu dữ liệu cá nhân sẵn | Chuẩn bị kiến trúc, API và test; thu khi có mục đích thực |
| “Người dùng đồng ý là có thể thu tất cả.” | Không giải quyết tính cần thiết và giới hạn mục đích | Đánh giá căn cứ, mục đích, dữ liệu tối thiểu riêng biệt |
| “Trường optional thì không cần lý do.” | Dữ liệu vẫn đi vào kho, log và các bên nhận | Mọi trường đều cần mục đích rõ và vòng đời phù hợp |
| “Đã mã hóa thì không có rủi ro.” | Dữ liệu có thể được giải mã, dùng sai mục đích hoặc giữ quá lâu | Mã hóa cùng minimization, phân quyền và retention |
| “Xóa trường khỏi UI là đã ngừng thu.” | SDK, server, event và log vẫn có thể ghi dữ liệu | Kiểm kê và sửa tất cả đường thu/nhân bản |
| “Dữ liệu hiện có thì cứ dùng cho mục đích mới.” | Có thể vượt phạm vi và kỳ vọng ban đầu | Đánh giá hoạt động xử lý mới, căn cứ và biện pháp phù hợp |
| “Không cần dữ liệu lịch sử trong bất kỳ trường hợp nào.” | Một số mục đích an ninh và nghĩa vụ cần dữ liệu lịch sử | Giữ đúng phạm vi, thời hạn và kiểm soát có căn cứ |
| “Tổng hợp đồng nghĩa hoàn toàn ẩn danh.” | Nhóm nhỏ hoặc đối chiếu nhiều báo cáo có thể tiết lộ cá nhân | Đánh giá tái nhận diện và suy luận |
| “Dữ liệu bị xóa ở database chính thì đã hết.” | Backup, cache, export, queue, log, test còn dữ liệu | Dùng data map/lineage và quy trình xử lý bản sao |

## 13. Bài tập tự đánh giá

Một ứng dụng đặt lịch tư vấn trực tuyến yêu cầu email, tên hiển thị, số điện thoại, địa chỉ nhà, ngày sinh, tình trạng nghề nghiệp, ghi chú tự do và ảnh giấy tờ ngay khi đăng ký. Ứng dụng hiện chỉ cho phép đặt cuộc gọi video và nhận thông báo. Trong roadmap có ba ý tưởng: giao bộ tài liệu bản in, phân tích năng lực nghề nghiệp và cấp chứng nhận xác minh danh tính.

**Yêu cầu thực hành:**

1. Viết hai mục đích xử lý cụ thể đang hoạt động (đặt lịch và thông báo), tách khỏi các mục đích dự kiến.
2. Tạo bảng `purpose_id / field / why_needed / collection_time / recipient / retention` cho ít nhất sáu trường.
3. Đánh dấu trường nào đang được thu chỉ vì “just in case”; giải thích vì sao.
4. Đề xuất lúc thu địa chỉ giao hàng, dữ liệu xác minh danh tính và dữ liệu nghề nghiệp nếu từng tính năng thật sự ra mắt.
5. Phác thảo request JSON tối thiểu cho thao tác đặt lịch, nêu kiểm soát xác thực/phân quyền cần thiết.
6. Chỉ ra dữ liệu nào nên bị loại khỏi email provider, công cụ analytics, error log và môi trường kiểm thử.
7. Nếu sau sáu tháng nhóm muốn dùng ghi chú tự do để huấn luyện mô hình phân loại nhu cầu, cần đánh giá lại những gì?
8. Xác định cách đo xem phiên bản giảm dữ liệu vẫn đảm bảo tỷ lệ đặt lịch thành công và chất lượng thông báo.

**Gợi ý đối chiếu:** dữ liệu cần để đặt lịch có thể gồm thời điểm, kênh liên hệ và tên hiển thị theo thiết kế; thông tin pháp lý, địa chỉ, nghề nghiệp và ảnh giấy tờ cần được chứng minh bằng chức năng riêng nếu có. Ghi chú tự do có thể chứa thông tin nhạy cảm nên cần hướng dẫn nhập và giới hạn mục đích; việc tái dùng cho AI là mục đích mới cần đánh giá riêng. Cần kiểm tra bối cảnh tư vấn cụ thể vì một số lĩnh vực có nghĩa vụ hoặc điều kiện xác minh đặc biệt.

### Checklist trước khi phê duyệt một trường dữ liệu

- [ ] Có purpose ID cụ thể, kết quả nghiệp vụ và người chịu trách nhiệm.
- [ ] Đã chứng minh vì sao trường cần cho chức năng, an toàn hoặc nghĩa vụ.
- [ ] Đã xem xét phương án không thu, thu muộn, giảm độ chi tiết hoặc chỉ lưu kết quả.
- [ ] Thu thập theo đúng phạm vi người dùng và thao tác cần sử dụng.
- [ ] Có nhãn phân loại và xác định các loại dữ liệu nhạy cảm/ nghĩa vụ liên quan.
- [ ] Biết chính xác API, service, provider và nhân sự nào nhận dữ liệu.
- [ ] Event, log, tracing, analytics, backup, test và file export không tạo bản sao vượt phạm vi.
- [ ] Có thời hạn retention, sự kiện kết thúc mục đích và cách xóa/ẩn danh hóa phù hợp.
- [ ] Có quy trình đánh giá lại khi mục đích, consumer hoặc nguồn dữ liệu thay đổi.
- [ ] Đã kiểm chứng chức năng vẫn đạt yêu cầu sau khi cắt trường thừa.

## 14. Ghi nhớ

Thu thập “just in case” chuyển những nhu cầu chưa xác định thành rủi ro và nghĩa vụ bảo vệ ngay ở hiện tại. **Khả năng một tính năng sẽ xuất hiện trong tương lai là lý do để chuẩn bị thiết kế, chưa phải căn cứ tự động để lưu trước dữ liệu về con người.** Khi nhu cầu rõ ràng xuất hiện, có thể bổ sung bước thu thập theo mục đích, kiểm tra mức dữ liệu đủ, căn cứ xử lý, nhãn và vòng đời phù hợp.

Đối với `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy tắc thực hành là: **mục đích rõ → chỉ trường cần → thu đúng lúc → chia sẻ đúng bên → bảo vệ theo phân loại → retention có căn cứ → xóa và kiểm soát bản sao**. Cần áp dụng chuỗi đó không chỉ cho giao diện mà cả API, event, log, analytics, backup và dữ liệu thử nghiệm.

**Tài liệu tham khảo định hướng:** OECD Privacy Guidelines về giới hạn thu thập và đặc tả mục đích; NIST Privacy Framework về quản trị rủi ro quyền riêng tư; nguyên tắc purpose limitation và data minimisation trong GDPR Điều 5(1)(b), 5(1)(c) khi thuộc phạm vi áp dụng; OWASP Logging Cheat Sheet về hạn chế dữ liệu nhạy cảm trong log. Ví dụ và mẫu chính sách trong bài mang tính giáo dục, cần được hiệu chỉnh theo bối cảnh và yêu cầu pháp lý thực tế.
