# Chuẩn bị, đọc độc lập, trao đổi và theo dõi kết quả rà soát

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích của rà soát (review) trong kiểm thử tĩnh và phân biệt review với kiểm thử động, phân tích tĩnh tự động.
2. Chuẩn bị sản phẩm công việc, phạm vi, tiêu chí và người tham gia trước một hoạt động rà soát.
3. Đọc độc lập tài liệu để tìm vấn đề, ghi nhận phát hiện có căn cứ và tránh biến ý kiến cá nhân thành lỗi.
4. Trao đổi phát hiện một cách rõ ràng, tôn trọng và hướng tới cải thiện sản phẩm.
5. Theo dõi việc xử lý, xác minh thay đổi và kết thúc rà soát bằng tiêu chí phù hợp.
6. Sử dụng checklist, truy vết và số liệu rà soát để cải thiện chất lượng của các lần sau.

## 1. Rà soát là gì và vì sao cần một quy trình?

**Rà soát (review)** là hoạt động kiểm tra một sản phẩm công việc bằng cách con người xem xét nội dung để phát hiện vấn đề, đánh giá chất lượng và đề xuất cải thiện. Sản phẩm công việc có thể là yêu cầu, user story, tiêu chí chấp nhận, thiết kế, mã nguồn, test case, kế hoạch kiểm thử, hướng dẫn vận hành hoặc tài liệu người dùng.

Rà soát thuộc **kiểm thử tĩnh (static testing)** vì người tham gia đánh giá sản phẩm mà không cần thực thi chương trình đang được xem xét. Chẳng hạn, đọc một yêu cầu để phát hiện điều kiện mơ hồ, xem thiết kế để tìm thiếu sót về trạng thái hoặc kiểm tra mã nguồn để nhận diện vấn đề trước khi chạy ứng dụng.

Rà soát có giá trị vì lỗi trong yêu cầu hoặc thiết kế có thể lan sang mã nguồn, dữ liệu, test case và tài liệu. Phát hiện sớm giúp nhóm sửa ở nơi nguyên nhân được tạo ra, giảm chi phí làm lại và tránh để nhiều thành phần phụ thuộc vào một cách hiểu sai.

Tuy nhiên, một buổi rà soát chỉ hiệu quả khi có mục tiêu, phạm vi và cách xử lý phát hiện rõ ràng. Nếu người tham gia chỉ đọc lướt, tranh luận không có tiêu chí hoặc không theo dõi kết quả sau buổi họp, nhóm có thể tốn thời gian mà vấn đề vẫn còn nguyên.

### 1.1. Phân biệt review, kiểm thử động và phân tích tĩnh tự động

| Hoạt động | Cách thực hiện | Ví dụ | Bằng chứng tạo ra |
| --- | --- | --- | --- |
| **Rà soát (review)** | Người tham gia đọc, phân tích và trao đổi về sản phẩm công việc. | BA, developer và tester đọc tiêu chí chấp nhận để tìm điều kiện thiếu. | Finding, câu hỏi, quyết định, hành động và kết quả theo dõi. |
| **Phân tích tĩnh tự động (static analysis)** | Công cụ phân tích mã hoặc tạo phẩm mà không thực thi chương trình theo luồng nghiệp vụ. | Linter phát hiện biến không dùng; công cụ kiểm tra kiểu phát hiện kiểu dữ liệu không phù hợp. | Cảnh báo, vị trí mã, mức độ và báo cáo công cụ. |
| **Kiểm thử động (dynamic testing)** | Chạy phần mềm hoặc thành phần với dữ liệu đầu vào và quan sát hành vi. | Gửi yêu cầu đặt lịch và kiểm tra phản hồi, dữ liệu được lưu. | Test result, log, ảnh, request/response và trạng thái thực tế. |

Ba hoạt động bổ sung cho nhau. Một công cụ có thể chỉ ra đoạn mã đáng xem, nhưng người có chuyên môn cần đánh giá cảnh báo có đúng trong bối cảnh nghiệp vụ không. Review có thể phát hiện yêu cầu thiếu tiêu chí, nhưng không thay thế việc chạy phần mềm để xác minh hành vi thực tế.

### 1.2. Những loại sản phẩm có thể được rà soát

- **Yêu cầu:** mô tả nhu cầu, quy tắc nghiệp vụ, user story, acceptance criteria.
- **Thiết kế:** kiến trúc, luồng dữ liệu, mô hình trạng thái, giao diện và hợp đồng API.
- **Mã nguồn:** thay đổi trong pull request, logic xử lý, cấu hình và script.
- **Tài sản kiểm thử:** test plan, test case, dữ liệu, automation script và báo cáo.
- **Tài liệu vận hành:** runbook, hướng dẫn triển khai, quy trình khôi phục và cảnh báo.
- **Tài liệu người dùng:** nội dung hướng dẫn, thông báo và mô tả chức năng.

Mỗi loại sản phẩm cần tiêu chí rà soát phù hợp. Khi đọc yêu cầu, nhóm tập trung vào tính rõ ràng, đầy đủ và khả năng kiểm chứng. Khi đọc mã, nhóm có thể chú ý tính đúng đắn, dễ bảo trì, an toàn và sự phù hợp với thiết kế.

## 2. Quy trình rà soát tổng thể

Một quy trình thường có năm hoạt động chính. Tên gọi và mức độ chính thức có thể khác giữa các tổ chức; nhóm cần điều chỉnh theo quy mô, rủi ro và loại sản phẩm.

~~~mermaid
flowchart TD
    A["1. Lập kế hoạch rà soát"] --> B["2. Khởi động và phân phối sản phẩm"]
    B --> C["3. Đọc độc lập, ghi nhận phát hiện"]
    C --> D["4. Trao đổi và phân tích phát hiện"]
    D --> E["5. Sửa, theo dõi và xác minh"]
    E --> F{"Đạt tiêu chí kết thúc?"}
    F -->|"Chưa"| C
    F -->|"Rồi"| G["Đóng rà soát và lưu kết quả"]
~~~

**Lập kế hoạch** xác định mục tiêu, phạm vi, sản phẩm, người tham gia, lịch và tiêu chí kết thúc. **Khởi động** bảo đảm mọi người có cùng phiên bản tài liệu và hiểu cách rà soát. **Đọc độc lập** giúp mỗi người hình thành nhận định riêng trước khi bị ảnh hưởng bởi ý kiến người khác. **Trao đổi** phân loại và làm rõ phát hiện. **Sửa và theo dõi** bảo đảm vấn đề được xử lý hoặc có quyết định rõ ràng.

Trong nhóm linh hoạt, các hoạt động có thể diễn ra ngắn và lặp nhiều lần trong pull request hoặc refinement. Quy trình không nhất thiết phải có một cuộc họp chính thức cho mọi thay đổi. Điều quan trọng là không bỏ mất mục tiêu, trách nhiệm và dấu vết xử lý.

## 3. Bước 1 — Lập kế hoạch rà soát

Trước khi mời người tham gia, cần trả lời: rà soát sản phẩm nào, để đạt mục tiêu gì, phạm vi đến đâu và ai cần đóng góp?

### 3.1. Xác định mục tiêu và phạm vi

Ví dụ, nhóm chuẩn bị rà soát tiêu chí chấp nhận cho chức năng đặt lịch phòng học nhóm. Mục tiêu có thể là:

- Kiểm tra quy tắc về thời lượng, khung giờ và sức chứa có rõ ràng không.
- Tìm các trường hợp biên và ngoại lệ trước khi lập trình.
- Đảm bảo tester có thể viết ca kiểm thử với kết quả mong đợi độc lập.
- Xác định dữ liệu và trạng thái cần quan sát sau khi đặt hoặc hủy lịch.

Phạm vi cần nói rõ phần nào được xem xét và phần nào chưa thuộc lần này. Nếu rà soát chỉ tập trung vào quy tắc đặt lịch, nhóm có thể ghi nhận rằng thiết kế giao diện và nội dung trợ năng sẽ được xem xét ở một hoạt động khác. Ghi phạm vi giúp tránh kết luận rằng toàn bộ tính năng đã được rà soát khi thực tế mới xem một phần.

### 3.2. Chọn sản phẩm và phiên bản

Người điều phối cần xác định:

- Tên và loại sản phẩm công việc.
- Người viết hoặc người sở hữu nội dung.
- Phiên bản, nhánh, commit hoặc mốc cập nhật cần rà soát.
- Liên kết tới yêu cầu, quy tắc hoặc quyết định liên quan.
- Trạng thái sản phẩm: bản nháp, sẵn sàng rà soát hay đã được cập nhật sau góp ý.

Không nên để người tham gia mở các bản khác nhau rồi thảo luận như thể họ đang nhìn cùng một nội dung. Nếu tài liệu thay đổi đáng kể giữa lúc đọc và lúc họp, người điều phối cần xác nhận có phải bắt đầu lại một phần rà soát hay không.

### 3.3. Chọn người tham gia và trách nhiệm

Vai trò có thể được kết hợp tùy nhóm:

| Vai trò | Trách nhiệm chính |
| --- | --- |
| **Tác giả (author)** | Chuẩn bị sản phẩm, giải thích bối cảnh, tiếp nhận phát hiện và thực hiện sửa đổi đã thống nhất. |
| **Người điều phối (moderator/facilitator)** | Chuẩn bị hoạt động, giữ đúng mục tiêu, điều phối trao đổi và xử lý xung đột trong buổi rà soát. |
| **Người rà soát (reviewer)** | Đọc độc lập, tìm vấn đề trong phạm vi chuyên môn và ghi nhận phát hiện có căn cứ. |
| **Người ghi nhận (scribe/recorder)** | Ghi lại finding, quyết định, câu hỏi mở, người phụ trách và hạn xử lý. |
| **Người phụ trách rà soát (review leader)** | Chịu trách nhiệm phạm vi, thành phần, tiến độ và kết quả của hoạt động; ở nhóm nhỏ có thể kiêm điều phối. |

Một người có thể đảm nhiệm nhiều vai trò, nhưng nên tránh để tác giả tự đánh giá toàn bộ sản phẩm mà không có góc nhìn độc lập. Với sản phẩm rủi ro cao, có thể cần người có chuyên môn miền, bảo mật, vận hành hoặc kiến trúc tham gia.

### 3.4. Ước lượng thời gian và khối lượng

Khối lượng rà soát phụ thuộc độ dài, độ phức tạp, mức rủi ro và kinh nghiệm người tham gia. Nếu tài liệu quá dài, nên chia thành phần nhỏ có ranh giới rõ. Nếu mỗi người phải đọc quá nhiều trang trong thời gian ngắn, chất lượng tìm vấn đề thường giảm.

Một số nhóm sử dụng giới hạn tốc độ đọc hoặc thời lượng phiên để duy trì tập trung. Đây là hướng dẫn quản lý tải, không phải tiêu chuẩn chất lượng phổ quát. Người điều phối nên dựa trên dữ liệu thực tế của nhóm và điều chỉnh theo loại sản phẩm.

### 3.5. Xác định tiêu chí vào và tiêu chí kết thúc

**Tiêu chí vào (entry criteria)** có thể gồm:

- Sản phẩm có phiên bản ổn định và đủ nội dung để xem xét.
- Mục tiêu, phạm vi và tiêu chí rà soát đã được nêu.
- Tài liệu tham chiếu cần thiết có thể truy cập.
- Người tham gia có thời gian và chuyên môn phù hợp.
- Hướng dẫn ghi nhận finding và nơi lưu kết quả đã thống nhất.

**Tiêu chí kết thúc (exit criteria)** có thể gồm:

- Các phần trong phạm vi đã được đọc theo phương pháp đã chọn.
- Phát hiện quan trọng đã được phân loại và có người phụ trách.
- Câu hỏi mở có chủ sở hữu và thời hạn hoặc được chấp nhận là rủi ro còn lại.
- Sản phẩm đã được sửa và xác minh lại theo phạm vi yêu cầu, hoặc có quyết định rõ về những điểm chưa sửa.
- Kết quả và bài học được lưu lại.

Tiêu chí kết thúc không nhất thiết yêu cầu mọi góp ý đều phải được chấp nhận. Một đề xuất có thể bị từ chối nếu không phù hợp mục tiêu hoặc tạo chi phí lớn hơn lợi ích, nhưng quyết định cần có lý do và người chịu trách nhiệm.

## 4. Bước 2 — Khởi động và chuẩn bị người tham gia

Khởi động (review initiation) giúp mọi người bắt đầu từ cùng một bối cảnh.

### 4.1. Phân phối đúng sản phẩm và tài liệu tham chiếu

Người điều phối cung cấp:

- Liên kết tới đúng phiên bản sản phẩm cần xem.
- Mục tiêu, phạm vi và tiêu chí rà soát.
- Thuật ngữ hoặc quy tắc nghiệp vụ liên quan.
- Hướng dẫn cách ghi nhận finding.
- Thời gian đọc độc lập, thời gian trao đổi và hạn phản hồi.
- Kênh trao đổi và nơi lưu kết quả.

Nếu có nhiều nguồn yêu cầu, cần xác định nguồn nào có thẩm quyền khi nội dung mâu thuẫn. Ví dụ, một mockup cũ không tự động ghi đè quy tắc nghiệp vụ đã được phê duyệt.

### 4.2. Hướng dẫn cách rà soát

Người tham gia cần hiểu:

- Nên tìm loại vấn đề nào.
- Ghi finding ở đâu và gắn với đoạn nào.
- Cách phân biệt defect, câu hỏi, đề xuất và vấn đề ngoài phạm vi.
- Khi nào cần trao đổi trực tiếp thay vì tiếp tục bình luận.
- Quy tắc ứng xử: tập trung vào sản phẩm và bằng chứng, không công kích cá nhân.

Với người ít kinh nghiệm, một ví dụ finding tốt và một checklist ngắn giúp cải thiện chất lượng đóng góp.

### 4.3. Khi nào sản phẩm chưa sẵn sàng?

Nếu tài liệu thiếu phần lớn nội dung, không có mục tiêu hoặc liên tục thay đổi, buổi rà soát có thể bị hoãn. Người điều phối ghi rõ điều kiện còn thiếu và yêu cầu tác giả chuẩn bị lại. Nếu vẫn có giá trị khi xem bản nháp, nhóm có thể rà soát khám phá với mục tiêu tìm câu hỏi, nhưng phải ghi rõ đây chưa phải lần rà soát chính thức.

## 5. Bước 3 — Đọc độc lập và ghi nhận phát hiện

Đọc độc lập (individual review) là lúc mỗi reviewer tự xem xét sản phẩm trước khi thảo luận nhóm. Giai đoạn này giúp có nhiều góc nhìn và giảm nguy cơ mọi người chỉ lặp lại nhận định của người phát biểu đầu tiên.

### 5.1. Đọc theo mục tiêu, không chỉ đọc từ đầu đến cuối

Reviewer nên:

1. Đọc mục tiêu và phạm vi trước.
2. Hiểu đối tượng sử dụng và bối cảnh nghiệp vụ.
3. Xác định cấu trúc và luồng chính của sản phẩm.
4. Đọc kỹ phần thuộc chuyên môn hoặc rủi ro mình phụ trách.
5. Dùng checklist để kiểm tra tính đầy đủ, nhất quán, khả năng kiểm thử và các ngoại lệ.
6. Ghi finding kèm vị trí, bằng chứng, tác động và câu hỏi cần làm rõ.

Đọc độc lập không có nghĩa là không được hỏi ai. Nếu thiếu bối cảnh quan trọng, reviewer có thể ghi câu hỏi hoặc yêu cầu tài liệu tham chiếu. Tránh tự lấp chỗ trống bằng giả định rồi kết luận sản phẩm sai.

### 5.2. Các kỹ thuật đọc

**Đọc theo vai trò (role-based reading):** mỗi người tập trung vào một góc nhìn. Ví dụ tester tìm điều kiện không thể kiểm thử; developer xem tính khả thi và trạng thái; người phụ trách bảo mật xem quyền truy cập và dữ liệu; UX xem luồng và thông tin người dùng.

**Đọc theo checklist:** sử dụng các câu hỏi có cấu trúc để tránh bỏ sót loại vấn đề thường gặp.

**Đọc theo kịch bản (scenario-based reading):** đi theo hành trình của một người dùng, kể cả nhánh lỗi và trạng thái thay đổi.

**Đọc theo góc nhìn đối kháng (adversarial reading):** thử tìm cách dữ liệu sai, thao tác lặp, quyền không hợp lệ hoặc thời điểm biên có thể làm yêu cầu/thiết kế thất bại. Cách đọc này cần giữ mục tiêu cải thiện sản phẩm, không phải tìm lỗi của tác giả.

### 5.3. Checklist rà soát yêu cầu và tiêu chí chấp nhận

| Khía cạnh | Câu hỏi gợi ý |
| --- | --- |
| Đúng mục tiêu | Yêu cầu có giải quyết nhu cầu người dùng đã nêu không? |
| Rõ ràng | Thuật ngữ, thời điểm, đơn vị và trạng thái có nghĩa duy nhất không? |
| Đầy đủ | Có tác nhân, điều kiện, đầu vào, kết quả và nhánh lỗi cần thiết không? |
| Nhất quán | Các phần có mâu thuẫn về giới hạn, trạng thái hoặc quy tắc không? |
| Có thể kiểm thử | Có thể xác định expected result và điểm quan sát không? |
| Truy vết | Yêu cầu có liên kết với mục tiêu, quy tắc, thiết kế và test case không? |
| Khả thi | Có phụ thuộc hoặc giới hạn kỹ thuật chưa được xem xét không? |
| An toàn và riêng tư | Có quy tắc quyền truy cập, dữ liệu và xử lý thông tin nhạy cảm không? |
| Khả năng sử dụng | Người dùng có hiểu trạng thái, thông báo và bước tiếp theo không? |
| Bảo trì | Quy tắc và tài liệu có thể cập nhật mà không tạo nhiều cách hiểu khác nhau không? |

Checklist là gợi ý để định hướng chú ý, không phải bằng chứng rằng đã rà soát hết mọi vấn đề. Nên chọn câu hỏi phù hợp với loại sản phẩm và rủi ro.

### 5.4. Ví dụ đọc độc lập một yêu cầu

Giả sử tài liệu ghi:

> Người dùng có thể đặt phòng học nhóm trong 2 giờ. Nếu phòng không còn chỗ, hệ thống thông báo lỗi.

Reviewer có thể phát hiện:

- “2 giờ” là thời lượng tối đa hay thời lượng mặc định?
- Có cho phép đặt 30 phút hoặc 90 phút không?
- Giờ kết thúc được tính theo giờ bắt đầu hay theo khung giờ có sẵn?
- Nếu hai người cùng đặt chỗ cuối thì ai được xác nhận?
- Người dùng có thể đặt nhiều phòng hoặc nhiều khung liên tiếp không?
- “Không còn chỗ” có nghĩa hết phòng, hết sức chứa hay xung đột với một lịch đã giữ?
- Hệ thống có trả thông tin thời điểm khả dụng tiếp theo không?

Các câu hỏi này không tự động là defect. Chúng là những phát hiện về điểm chưa rõ cần chủ sở hữu nghiệp vụ quyết định. Nếu tài liệu đã có quy tắc ở phần khác, reviewer cần liên kết tới nguồn đó trước khi kết luận thiếu.

### 5.5. Ghi finding có ích

Một finding nên có:

- **Vị trí:** trang, mục, dòng, đoạn, file hoặc đoạn mã.
- **Loại:** defect, câu hỏi, đề xuất cải thiện hoặc vấn đề ngoài phạm vi.
- **Mô tả:** điều gì chưa đúng, chưa rõ hoặc có nguy cơ.
- **Căn cứ:** quy tắc, tiêu chí hoặc ví dụ đối chiếu.
- **Tác động:** điều gì có thể xảy ra nếu không xử lý.
- **Gợi ý hoặc câu hỏi:** điều cần tác giả/nhóm làm rõ, nếu có.

Ví dụ finding:

> **Vị trí:** Tiêu chí AC-03, mục “Đặt phòng”.  
> **Loại:** Câu hỏi làm rõ.  
> **Phát hiện:** Tiêu chí nói “phòng được xác nhận nếu còn chỗ”, nhưng chưa định nghĩa thời điểm kiểm tra sức chứa.  
> **Căn cứ:** Hai người có thể cùng gửi yêu cầu khi chỉ còn một phòng.  
> **Tác động:** Có nguy cơ xác nhận vượt sức chứa nếu kiểm tra và ghi lịch không được xử lý nhất quán.  
> **Cần làm rõ:** Hệ thống xác nhận chỗ tại thời điểm nào và kết quả nào được trả cho yêu cầu còn lại?

Một finding tốt chỉ ra vấn đề và tác động mà không áp đặt cách triển khai khi chưa cần. Reviewer có thể đề xuất hướng xử lý, nhưng người sở hữu nội dung và nhóm kỹ thuật cần cùng đánh giá.

## 6. Bước 4 — Trao đổi và phân tích phát hiện

Sau khi đọc độc lập, nhóm trao đổi để hiểu, phân loại và quyết định cách xử lý. Tùy loại review, hoạt động có thể là họp chính thức, walkthrough, bình luận trong pull request hoặc trao đổi ngắn.

### 6.1. Chuẩn bị buổi trao đổi

Người điều phối tổng hợp finding, loại bỏ trùng lặp khi phù hợp và sắp xếp theo vị trí hoặc mức độ tác động. Tác giả cần có thời gian xem trước để chuẩn bị bối cảnh và câu trả lời. Không nên đưa quá nhiều finding không có vị trí hoặc mô tả rõ vào một cuộc họp.

Mục tiêu buổi trao đổi:

- Xác nhận mọi người đang nói về cùng một phiên bản.
- Hiểu finding và căn cứ của nó.
- Phân biệt lỗi thực sự với câu hỏi hoặc đề xuất.
- Quyết định sửa, làm rõ, chấp nhận, hoãn hoặc chuyển cho người có thẩm quyền.
- Giao người phụ trách và hạn xử lý.

### 6.2. Cách trao đổi tập trung vào sản phẩm

Nên nói:

- “Điều kiện này chưa nêu cách xử lý khi hai yêu cầu đến cùng lúc.”
- “Tôi chưa tìm thấy nguồn xác định thời điểm bắt đầu tính thời hạn.”
- “Nếu người dùng nhập số lượng bằng 0, kết quả mong đợi là gì?”

Tránh nói:

- “Bạn viết yêu cầu sai rồi.”
- “Cách này hiển nhiên không chạy được.”
- “QA luôn phải tự đoán những thứ như thế này.”

Tập trung vào nội dung, vị trí và tác động giúp tác giả tiếp nhận phản hồi dễ hơn. Reviewer cũng cần lắng nghe giải thích: một vấn đề tưởng như thiếu có thể đã được quy định trong một tài liệu tham chiếu.

### 6.3. Phân loại kết quả trao đổi

| Loại kết quả | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **Defect / lỗi trong sản phẩm công việc** | Nội dung sai, mâu thuẫn, thiếu điều kiện bắt buộc hoặc không đáp ứng tiêu chí. | Ghi nhận và giao tác giả sửa; xác định có cần rà soát lại không. |
| **Câu hỏi (question)** | Chưa đủ thông tin để xác định đúng/sai hoặc cần chủ sở hữu quyết định. | Giao người trả lời và thời hạn; cập nhật sản phẩm khi có quyết định. |
| **Đề xuất (suggestion)** | Cải thiện có thể hữu ích nhưng không nhất thiết là lỗi. | Tác giả/người sở hữu cân nhắc, chấp nhận hoặc từ chối có lý do. |
| **Ngoài phạm vi (out of scope)** | Vấn đề thuộc sản phẩm hoặc hoạt động khác. | Ghi lại và chuyển tới nơi phù hợp; không làm mất dấu. |
| **Không phải vấn đề (not an issue)** | Sau khi đối chiếu nguồn tham chiếu, finding không còn đúng. | Ghi căn cứ và đóng finding. |

Không phải mọi bình luận trong review đều cần tạo defect. Việc phân loại giúp nhóm tập trung vào vấn đề cần xử lý và tránh phóng đại số lỗi.

### 6.4. Khi nào cần họp, khi nào dùng bình luận trực tuyến?

- **Review không chính thức:** có thể trao đổi trực tiếp hoặc bình luận nhanh; phù hợp thay đổi nhỏ và rủi ro thấp.
- **Walkthrough:** tác giả dẫn người tham gia đi qua sản phẩm, giải thích mục tiêu và cách hiểu; hữu ích khi cần truyền đạt bối cảnh hoặc thu thập phản hồi.
- **Technical review:** người có chuyên môn đánh giá tính đúng, khả thi và sự phù hợp với tiêu chuẩn kỹ thuật.
- **Inspection:** quy trình có cấu trúc và vai trò rõ, chuẩn bị độc lập, ghi nhận và theo dõi finding chặt chẽ; phù hợp sản phẩm quan trọng hoặc rủi ro cao.

Không có một loại review phù hợp với mọi tình huống. Chọn mức chính thức theo tác động của sai sót, độ phức tạp, yêu cầu tuân thủ và kinh nghiệm nhóm. Một thay đổi nhỏ trong tài liệu nội bộ có thể chỉ cần review không chính thức; quy tắc ảnh hưởng dữ liệu hoặc giao dịch quan trọng có thể cần technical review hoặc inspection có lưu dấu vết.

## 7. Bước 5 — Sửa, theo dõi và xác minh

Trao đổi kết thúc không có nghĩa công việc đã hoàn tất. Finding cần được theo dõi cho tới khi có kết quả rõ.

### 7.1. Ghi nhận quyết định và hành động

Mỗi finding nên có trạng thái, người phụ trách và kết quả:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Open** | Đã ghi nhận, chưa có quyết định cuối cùng. |
| **Accepted** | Nhóm xác nhận đây là vấn đề cần xử lý. |
| **In progress** | Đang sửa hoặc làm rõ. |
| **Resolved** | Tác giả cho biết đã sửa hoặc trả lời. |
| **Verified / Closed** | Người có trách nhiệm đã xác minh kết quả hoặc quyết định đóng có căn cứ. |
| **Rejected** | Không phải vấn đề hoặc không chấp nhận đề xuất; cần ghi lý do. |
| **Deferred** | Hoãn xử lý có chủ đích, kèm người chấp nhận và thời điểm xem xét lại. |

Tên trạng thái có thể khác theo công cụ. Nhóm cần định nghĩa rõ khi nào một finding được coi là đã giải quyết và ai có quyền đóng.

### 7.2. Xác minh sửa đổi

Sau khi tác giả sửa:

1. Xem lại phần đã thay đổi và liên kết tới finding gốc.
2. Kiểm tra sửa đổi có giải quyết đúng vấn đề đã nêu không.
3. Đánh giá tác động tới các phần liên quan; một thay đổi về quy tắc có thể làm các tiêu chí hoặc test case khác không còn đúng.
4. Nếu sửa đổi lớn hoặc ảnh hưởng nhiều phần, yêu cầu review lại phạm vi liên quan.
5. Ghi bằng chứng, người xác minh và quyết định đóng.

Đối với review tài liệu, xác minh có thể là đọc lại câu đã sửa và đối chiếu với quy tắc. Đối với mã nguồn, review lại thay đổi có thể kết hợp phân tích tĩnh và kiểm thử động. Một review đã đóng không có nghĩa hệ thống chạy đúng; nó chỉ cho biết sản phẩm công việc được xem xét đã đáp ứng tiêu chí rà soát trong phạm vi đó.

### 7.3. Khi finding không được sửa

Một finding có thể được hoãn hoặc chấp nhận nếu người có thẩm quyền đánh giá tác động và quyết định rủi ro. Cần ghi:

- Lý do không sửa hoặc hoãn.
- Tác động/rủi ro còn lại.
- Người chấp nhận quyết định.
- Thời điểm hoặc điều kiện xem xét lại.
- Các tài liệu, test case hoặc nhóm cần được thông báo.

Không nên đóng finding chỉ vì hết thời gian họp hoặc vì tác giả không đồng ý. Nếu chưa có quyết định, giữ trạng thái mở hoặc chuyển thành câu hỏi có người phụ trách.

## 8. Ví dụ hoàn chỉnh: rà soát tiêu chí đặt phòng học nhóm

### 8.1. Sản phẩm cần rà soát

Nhóm nhận được yêu cầu:

> Người học có thể đặt phòng học nhóm trong tối đa 2 giờ. Nếu phòng không còn chỗ, hệ thống thông báo lỗi.

Mục tiêu review là xác định yêu cầu đủ rõ để phát triển và kiểm thử.

### 8.2. Kết quả đọc độc lập

| ID | Reviewer | Phát hiện | Phân loại ban đầu |
| --- | --- | --- | --- |
| F-01 | Tester | Chưa định nghĩa thời lượng tối thiểu và các giá trị được phép. | Câu hỏi |
| F-02 | Developer | Chưa mô tả xử lý hai người cùng đặt chỗ cuối. | Rủi ro/thiếu quy tắc |
| F-03 | BA | “Không còn chỗ” chưa nói rõ tính theo phòng, số người hay khung giờ. | Câu hỏi |
| F-04 | UX | Chưa có trạng thái khi yêu cầu đang xử lý hoặc khi hết thời gian chờ. | Đề xuất/câu hỏi |
| F-05 | Tester | Không có expected result cho đặt trùng hoặc gửi lại request. | Thiếu tiêu chí kiểm chứng |

### 8.3. Trao đổi và quyết định

Nhóm thống nhất ví dụ quy tắc cho lần triển khai:

- Mỗi lượt đặt từ 30 đến 120 phút, theo bước 30 phút.
- Một phòng có sức chứa 6 người; tổng số người trong các lịch đã xác nhận ở cùng khung giờ không vượt 6.
- Nếu hai yêu cầu cạnh tranh chỗ cuối, chỉ yêu cầu được ghi nhận thành công trước trong giao dịch hợp lệ được xác nhận.
- Cùng một request ID gửi lại không tạo lịch thứ hai.
- Phản hồi thành công phải có mã đặt phòng và khoảng thời gian đã xác nhận.

Đây là quy tắc minh họa được nhóm giả định đã phê duyệt. Trong dự án thật, Product Owner hoặc người sở hữu nghiệp vụ cần xác nhận các giá trị và chính sách.

### 8.4. Sản phẩm sau khi làm rõ

~~~gherkin
Scenario: Đặt phòng khi còn đủ sức chứa
  Given người học đã đăng nhập
  And phòng P-01 đã được công bố cho khung giờ được chọn
  And tổng số người đã xác nhận trong khung giờ là 4 trên sức chứa 6
  When người học đặt 2 người trong 60 phút
  Then hệ thống tạo đúng một lịch đã xác nhận
  And tổng số người đã xác nhận là 6
  And phản hồi chứa mã đặt phòng
~~~

~~~gherkin
Scenario: Từ chối khi yêu cầu làm vượt sức chứa
  Given người học đã đăng nhập
  And phòng P-01 đã có 5 người được xác nhận trong khung giờ
  When người học đặt thêm 2 người
  Then hệ thống từ chối yêu cầu
  And tổng số người đã xác nhận vẫn là 5
  And không tạo lịch mới được xác nhận
~~~

### 8.5. Theo dõi finding

| Finding | Quyết định | Người phụ trách | Xác minh |
| --- | --- | --- | --- |
| F-01 | Chấp nhận; bổ sung khoảng 30–120 phút, bước 30 phút. | BA/Product Owner | Tester kiểm tra giá trị biên và số phút không hợp lệ. |
| F-02 | Chấp nhận; thêm quy tắc xử lý cạnh tranh sức chứa. | Developer/Product Owner | Tester đề xuất ca đồng thời và điểm quan sát dữ liệu. |
| F-03 | Chấp nhận; định nghĩa sức chứa theo tổng người đã xác nhận trong cùng khung giờ. | BA | Đọc lại quy tắc và bảng ví dụ. |
| F-04 | Đưa vào yêu cầu UX riêng, không chặn quy tắc nghiệp vụ. | UX | Review nội dung và trạng thái giao diện ở vòng liên quan. |
| F-05 | Chấp nhận; thêm tiêu chí chống tạo lịch trùng. | Developer/Tester | Kiểm tra gửi lại cùng request ID. |

Kết quả của review không chỉ là danh sách lỗi. Nhóm có yêu cầu rõ hơn, các quyết định được ghi lại và các ca kiểm thử có thể bắt đầu được thiết kế.

## 9. Các loại rà soát và mức độ chính thức

| Loại review | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Informal review** | Ít thủ tục, trao đổi nhanh, có thể không có vai trò chính thức. | Thay đổi nhỏ, góp ý sớm, nội dung rủi ro thấp. |
| **Walkthrough** | Tác giả trình bày sản phẩm, dẫn người tham gia qua nội dung và nhận phản hồi. | Giới thiệu quy trình, chia sẻ kiến thức, làm rõ cách hiểu. |
| **Technical review** | Người có chuyên môn đánh giá tính đúng, phù hợp kỹ thuật và tiêu chuẩn. | Thiết kế, API, kiến trúc, mã nguồn hoặc tài liệu kỹ thuật. |
| **Inspection** | Quy trình chính thức hơn, vai trò, chuẩn bị, tiêu chí và theo dõi được quy định rõ. | Sản phẩm quan trọng, rủi ro cao hoặc cần dấu vết kiểm soát chặt. |

Tên gọi có thể khác giữa tổ chức. Cần đánh giá hoạt động thực tế theo cách chuẩn bị, vai trò, cách đọc, cách trao đổi và theo dõi, không chỉ dựa vào tên cuộc họp.

## 10. Đo lường và cải thiện hoạt động rà soát

Số liệu giúp nhóm nhận ra nơi quy trình đang có ích hoặc gây lãng phí. Tuy nhiên, không nên dùng số finding để xếp hạng cá nhân; điều đó có thể khuyến khích tạo nhiều bình luận nhỏ thay vì tìm vấn đề quan trọng.

Một số chỉ số có thể theo dõi:

| Chỉ số | Cách hiểu | Câu hỏi cải thiện |
| --- | --- | --- |
| Số finding theo loại/mức độ | Nhìn loại vấn đề thường được phát hiện. | Checklist hoặc yêu cầu có đang bỏ sót một nhóm vấn đề không? |
| Tỷ lệ finding được xác nhận | Tỷ lệ phát hiện được nhóm xác nhận là vấn đề cần xử lý. | Hướng dẫn reviewer có đủ rõ không? |
| Thời gian từ mở đến đóng finding | Thời gian xử lý vấn đề sau review. | Có thiếu người quyết định hoặc phụ thuộc làm chậm không? |
| Tỷ lệ finding tái xuất hiện | Vấn đề tương tự lặp lại qua các lần rà soát. | Cần cải thiện mẫu, checklist, đào tạo hoặc quy trình? |
| Số vấn đề phát hiện trước khi triển khai | Cho biết vấn đề được phát hiện sớm ở mức nào. | Review có tham gia đủ sớm không? |
| Thời gian và khối lượng reviewer | Nguồn lực dùng cho hoạt động. | Phạm vi có quá lớn hoặc tài liệu chưa sẵn sàng không? |

Các chỉ số cần được đọc cùng bối cảnh, loại sản phẩm và độ rủi ro. Nhiều finding không nhất thiết có nghĩa review tốt hơn; ít finding cũng không chứng minh sản phẩm hoàn hảo. Có thể nhóm đang xem sản phẩm đã được chuẩn bị tốt, hoặc phương pháp đọc chưa đủ hiệu quả.

### 10.1. Học từ kết quả

Sau một đợt review quan trọng, nhóm có thể trao đổi ngắn:

- Vấn đề nào được phát hiện sớm và giúp tránh làm lại?
- Finding nào gây hiểu nhầm hoặc bị lặp?
- Tài liệu tham chiếu nào còn thiếu?
- Checklist nào cần cập nhật?
- Reviewer có cần hướng dẫn thêm về một loại sản phẩm?
- Có thể rút ngắn quy trình mà vẫn giữ được bằng chứng cần thiết không?

Mục tiêu là cải thiện sản phẩm và quy trình, không tìm người để quy trách nhiệm.

## 11. Những lỗi thường gặp khi rà soát

| Cách làm chưa hiệu quả | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Không xác định phiên bản | Mọi người góp ý trên nội dung khác nhau. | Chốt phiên bản hoặc commit trước khi đọc. |
| Không nêu mục tiêu và phạm vi | Thảo luận lan man, bỏ sót nội dung trọng yếu. | Nêu rõ mục tiêu, phần được xem và phần ngoài phạm vi. |
| Chỉ họp, không đọc trước | Ít thời gian suy nghĩ độc lập; người nói đầu tiên ảnh hưởng cả nhóm. | Phân phối trước và dành thời gian đọc cá nhân. |
| Finding không có vị trí hoặc căn cứ | Tác giả khó hiểu và khó sửa. | Gắn vị trí, quy tắc, tác động và ví dụ. |
| Biến mọi đề xuất thành defect | Tăng nhiễu và tạo cảm giác bị phê bình. | Phân loại lỗi, câu hỏi và đề xuất riêng. |
| Tranh luận về tác giả thay vì sản phẩm | Làm giảm hợp tác và che khuất vấn đề. | Dùng ngôn ngữ trung lập, tập trung bằng chứng. |
| Không có người quyết định | Finding treo hoặc mỗi người hiểu theo một cách. | Giao owner và thời hạn cho từng câu hỏi. |
| Không theo dõi sửa đổi | Vấn đề được nói đến nhưng không được giải quyết. | Dùng trạng thái, người phụ trách và xác minh đóng. |
| Đóng review khi còn vấn đề quan trọng chưa có quyết định | Rủi ro bị che giấu. | Giữ mở hoặc ghi nhận quyết định chấp nhận rủi ro có thẩm quyền. |
| Dùng số finding để đánh giá cá nhân | Khuyến khích số lượng thay vì chất lượng. | Đánh giá giá trị, tác động và cải thiện quy trình. |

## 12. Checklist thực hành cho một lần rà soát

### Trước khi đọc

- [ ] Đã xác định mục tiêu, phạm vi và loại review.
- [ ] Đã chốt sản phẩm và phiên bản cần xem.
- [ ] Đã có tài liệu tham chiếu và quy tắc có thẩm quyền.
- [ ] Đã xác định tác giả, người điều phối, reviewer và người ghi nhận khi cần.
- [ ] Đã thống nhất cách ghi finding, kênh trao đổi và thời hạn.

### Khi đọc độc lập

- [ ] Đã đọc mục tiêu và bối cảnh trước khi đánh giá chi tiết.
- [ ] Đã xem xét theo vai trò/chuyên môn và checklist phù hợp.
- [ ] Finding có vị trí, loại, căn cứ và tác động.
- [ ] Câu hỏi chưa rõ được ghi thành câu hỏi, không tự suy đoán.
- [ ] Đã tránh lặp lại finding đã có hoặc góp ý ngoài phạm vi mà không nêu rõ.

### Khi trao đổi và theo dõi

- [ ] Đã xác nhận hiểu đúng finding và nguồn tham chiếu.
- [ ] Đã phân loại lỗi, câu hỏi, đề xuất và ngoài phạm vi.
- [ ] Mỗi hành động có người phụ trách và thời hạn.
- [ ] Sửa đổi đã được xem lại theo mức độ ảnh hưởng.
- [ ] Finding còn mở hoặc được hoãn có lý do và người chấp nhận.
- [ ] Kết quả review và bài học được lưu.

## 13. Bài tập thực hành

### Bài tập 1 — Chọn loại review

Một thay đổi nhỏ sửa lỗi chính tả trong hướng dẫn nội bộ. Một thay đổi khác điều chỉnh quy tắc phân quyền truy cập dữ liệu khách hàng. Hãy đề xuất loại review phù hợp và giải thích.

**Gợi ý tự đối chiếu:** Sửa chính tả có thể dùng informal review hoặc quy trình kiểm tra nội dung đơn giản. Thay đổi phân quyền có rủi ro cao hơn, cần technical review có người hiểu nghiệp vụ và bảo mật; có thể cần inspection hoặc quy trình chính thức theo yêu cầu tổ chức.

### Bài tập 2 — Viết finding có căn cứ

Yêu cầu ghi: “Người dùng được đặt phòng nếu còn chỗ.” Hãy viết một finding nêu vị trí, vấn đề, tác động và câu hỏi cần làm rõ.

**Gợi ý tự đối chiếu:** Vị trí: tiêu chí đặt phòng. Vấn đề: chưa định nghĩa sức chứa và thời điểm kiểm tra. Tác động: hai yêu cầu đồng thời có thể vượt sức chứa. Câu hỏi: hệ thống xác nhận chỗ tại thời điểm nào và xử lý yêu cầu cạnh tranh ra sao?

### Bài tập 3 — Phân loại bình luận

Phân loại các bình luận sau: (a) “Mốc 10 phút tính từ khi nào?”; (b) “Nên thêm ví dụ cho số lượng bằng 0”; (c) “Tài liệu ghi tối đa 4 vé nhưng bảng ví dụ cho phép 5”; (d) “Phần màu sắc nút thuộc thiết kế chưa nằm trong phạm vi review này”.

**Gợi ý tự đối chiếu:** (a) câu hỏi; (b) đề xuất; (c) defect/mâu thuẫn cần sửa; (d) ngoài phạm vi, có thể chuyển tới review thiết kế.

### Bài tập 4 — Theo dõi sau review

Finding được tác giả đánh dấu Resolved nhưng người review chưa xem phần sửa. Có thể đóng review chưa? Cần làm gì?

**Gợi ý tự đối chiếu:** Chưa nên coi finding đã Verified/Closed nếu quy trình yêu cầu xác minh. Reviewer hoặc người được giao cần đọc phần sửa, đối chiếu finding và ghi kết quả. Nếu không cần xác minh độc lập theo quy trình, quyết định đóng vẫn phải có căn cứ và người chịu trách nhiệm.

### Bài tập 5 — Đọc số liệu

Một review có 18 finding: 4 defect được xác nhận, 7 câu hỏi, 5 đề xuất và 2 finding ngoài phạm vi. Có thể kết luận sản phẩm có 18 lỗi không? Hãy đề xuất cách báo cáo.

**Gợi ý tự đối chiếu:** Không. Chỉ 4 finding được xác nhận là defect trong phân loại này; 7 câu hỏi cần trả lời, 5 đề xuất cần cân nhắc, 2 finding được chuyển hoặc ghi nhận ngoài phạm vi. Báo cáo nên nêu phân loại, mức độ, trạng thái xử lý và rủi ro còn lại.

## Ghi nhớ để áp dụng

Một hoạt động rà soát hiệu quả có năm phần liên kết: **lập kế hoạch, khởi động, đọc độc lập, trao đổi và phân tích, sửa và theo dõi**. Mỗi finding cần vị trí, căn cứ, tác động và kết quả xử lý; mỗi quyết định cần người chịu trách nhiệm.

Rà soát giúp phát hiện vấn đề trước khi chương trình được thực thi, nhưng không chứng minh sản phẩm không còn lỗi. Hãy chọn cách rà soát theo rủi ro, giữ trao đổi tập trung vào sản phẩm và xác minh các sửa đổi quan trọng. Khi kết quả được lưu và dùng để cải thiện checklist, tài liệu và cách phối hợp, review trở thành một phần thiết thực của chất lượng phần mềm.
