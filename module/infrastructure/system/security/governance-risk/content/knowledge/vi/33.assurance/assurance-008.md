# Theo dõi assurance action

Assurance action là hành động mà đơn vị quản lý cam kết thực hiện để xử lý phát hiện, điểm yếu, khoảng trống kiểm soát hoặc cơ hội cải thiện được ghi nhận qua hoạt động assurance. Hoạt động assurance có thể bao gồm kiểm toán nội bộ, đánh giá tuân thủ, kiểm thử kiểm soát, đánh giá độc lập, rà soát nhà cung cấp hoặc chương trình tự đánh giá có xác minh. Theo dõi assurance action bảo đảm các cam kết được chuyển thành công việc cụ thể, có người chịu trách nhiệm, thời hạn, bằng chứng và bước xác minh trước khi đóng.

Trong chương trình SECURITY_GOVERNANCE_RISK, assurance action tạo cầu nối giữa kết quả đánh giá và việc giảm rủi ro thực tế. Một báo cáo assurance chỉ nêu phát hiện mà không theo dõi hành động sẽ khó chứng minh tổ chức đã xử lý nguyên nhân. Ngược lại, một danh sách action có trạng thái “Completed” nhưng không có bằng chứng hoặc xác minh hiệu lực cũng chưa đủ để kết luận vấn đề đã được giải quyết. Quy trình tốt phải duy trì liên kết từ finding đến nguyên nhân gốc, risk, control, action, owner, mốc thời gian, bằng chứng và quyết định đóng.

## 1. Assurance action là gì?

Assurance action là nhiệm vụ khắc phục hoặc cải tiến được thống nhất để phản hồi kết quả assurance. Hành động có thể nhằm loại bỏ nguyên nhân gốc, sửa một sai lệch, tăng cường kiểm soát, cải thiện quy trình, bổ sung giám sát hoặc giảm mức rủi ro còn lại.

Ví dụ, một cuộc kiểm toán phát hiện tài khoản nhà cung cấp vẫn hoạt động sau khi hợp đồng kết thúc. Action có thể yêu cầu thiết lập quy trình thu hồi quyền theo sự kiện chấm dứt hợp đồng, đối soát danh sách nhà cung cấp hằng tuần, chỉ định owner và kiểm thử hiệu lực sau triển khai.

Một action tốt phải mô tả kết quả cần đạt và cách xác minh. “Tăng cường quản lý truy cập” là mô tả quá chung. “Tích hợp sự kiện kết thúc hợp đồng từ hệ thống quản lý nhà cung cấp vào IAM, thu hồi tài khoản trong SLA đã phê duyệt, lưu log và kiểm thử với mẫu hợp đồng kết thúc” có thể được giao, theo dõi và xác minh.

### 1.1. Phân biệt assurance finding, recommendation, action và risk

Các khái niệm có liên quan nhưng phục vụ những mục đích khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Finding – Phát hiện | Kết quả so sánh bằng chứng với tiêu chí, cho thấy sai lệch hoặc điểm cần cải thiện | Tài khoản nhà cung cấp không bị thu hồi trong thời hạn quy định |
| Root cause – Nguyên nhân gốc | Lý do nền tảng khiến sai lệch xuất hiện hoặc tái diễn | Không có nguồn dữ liệu hợp đồng kết thúc được tích hợp với IAM |
| Recommendation – Khuyến nghị | Đề xuất hướng xử lý của bên assurance | Tự động hóa thu hồi quyền và đối soát định kỳ |
| Management response – Phản hồi quản lý | Quan điểm và cam kết của đơn vị được đánh giá | Đơn vị đồng ý triển khai tích hợp trong quý tới |
| Assurance action | Công việc cụ thể được giao để thực hiện cam kết | Xây tích hợp, định nghĩa SLA, kiểm thử và đưa vào vận hành |
| Risk | Kịch bản không chắc chắn có thể ảnh hưởng mục tiêu | Người không còn nhiệm vụ có thể tiếp tục truy cập và trích xuất dữ liệu |
| Control deficiency | Thiếu sót hoặc điểm yếu trong thiết kế, triển khai hay vận hành kiểm soát | Không có cơ chế xác nhận tài khoản nhà cung cấp đã bị thu hồi |

Một finding có thể tạo ra nhiều action; một action có thể xử lý nhiều finding nếu cùng nguyên nhân và phạm vi. Một risk có thể được hỗ trợ bởi nhiều action. Cần giữ quan hệ và định danh rõ ràng thay vì gộp tất cả vào một trường mô tả.

### 1.2. Assurance action không đồng nghĩa với mọi công việc vận hành

Không phải mọi ticket hoặc nhiệm vụ trong backlog đều là assurance action. Một action được theo dõi trong assurance register khi nó phản hồi một finding, recommendation, control deficiency hoặc cam kết chính thức có nguồn assurance. Các công việc vận hành thông thường có thể nằm trong hệ thống ITSM hoặc project tracker, nhưng cần liên kết về assurance action nếu chúng là phương tiện thực hiện cam kết khắc phục.

## 2. Mục tiêu của việc theo dõi assurance action

Theo dõi action giúp tổ chức biết phát hiện nào đang được xử lý, vấn đề nào quá hạn, ai chịu trách nhiệm, bằng chứng nào đã có và rủi ro còn lại sau khắc phục.

- Bảo đảm phát hiện được chuyển thành kế hoạch xử lý có thể thực hiện.
- Duy trì trách nhiệm của management owner và action owner.
- Theo dõi thời hạn, phụ thuộc, nguồn lực và các mốc trung gian.
- Phát hiện sớm action có nguy cơ trễ hoặc không còn phù hợp.
- Xác minh giải pháp đã được triển khai và thực sự xử lý nguyên nhân.
- Cung cấp thông tin đáng tin cậy cho GRC, lãnh đạo và ủy ban giám sát.
- Hỗ trợ đánh giá lại control effectiveness và residual risk.
- Lưu lịch sử quyết định, gia hạn, chấp nhận rủi ro và đóng action.

Theo dõi không chỉ là cập nhật phần trăm hoàn thành. Một action có thể đạt 100% tiến độ theo báo cáo của nhóm thực hiện nhưng vẫn chưa có bằng chứng, chưa được kiểm thử hoặc chưa giảm rủi ro. Vì vậy, trạng thái tiến độ và trạng thái xác minh cần được phân biệt.

## 3. Nguồn phát sinh assurance action

Action có thể được tạo từ nhiều hoạt động assurance. Cần ghi nguồn để người sử dụng hiểu tiêu chí, phạm vi và mức độ tin cậy của phát hiện.

| Nguồn | Ví dụ kết quả | Loại action có thể phát sinh |
|---|---|---|
| Internal audit | Phát hiện về quản lý quyền, backup hoặc thay đổi hệ thống | Khắc phục quy trình, phân quyền, kiểm soát và bằng chứng |
| External audit | Điểm cần cải thiện trong kiểm soát hoặc báo cáo | Bổ sung tài liệu, thực hiện control và cung cấp bằng chứng |
| Compliance assessment | Sai lệch so với quy định hoặc nghĩa vụ | Sửa quy trình, hệ thống, thông báo hoặc hồ sơ tuân thủ |
| Control testing | Control không đạt mẫu kiểm tra hoặc thiếu bằng chứng | Sửa thiết kế, mở rộng phạm vi, cải thiện vận hành |
| Security assessment | Lỗ hổng, cấu hình yếu hoặc khoảng trống bảo vệ | Vá lỗi, hardening, thay đổi kiến trúc hoặc tăng giám sát |
| Third-party assurance | Nhà cung cấp có điểm yếu hoặc ngoại lệ trong phạm vi dịch vụ | Bổ sung điều khoản, kiểm soát bù trừ hoặc kế hoạch chuyển đổi |
| Incident review | Nguyên nhân gốc hoặc bài học sau sự cố | Ngăn tái diễn, cải thiện phát hiện và ứng phó |
| Management self-assessment | Đơn vị tự nhận diện thiếu sót và có xác minh phù hợp | Cải tiến quy trình, kiểm soát hoặc trách nhiệm |

Với mỗi action, nên lưu engagement ID, report ID, finding ID, tiêu chí liên quan và ngày phát hành kết quả. Nếu phát hiện đến từ nhiều nguồn, cần liên kết tất cả nguồn liên quan nhưng xác định một bản ghi chủ để tránh đếm trùng.

## 4. Từ finding đến action có thể kiểm chứng

Chất lượng action plan phụ thuộc vào chất lượng của finding và phân tích nguyên nhân. Nếu chỉ xử lý triệu chứng, vấn đề có thể tái diễn ở hệ thống hoặc đơn vị khác.

### 4.1. Xác nhận finding

Đọc rõ tiêu chí, tình trạng thực tế, bằng chứng, phạm vi và ảnh hưởng. Đơn vị được đánh giá cần hiểu điều gì chưa đáp ứng, ở đâu và trong thời gian nào. Nếu có ý kiến khác nhau về sự kiện hoặc phạm vi, ghi nhận phản hồi và căn cứ, không xóa nội dung phát hiện đã được phát hành mà không có quy trình sửa đổi.

### 4.2. Phân tích nguyên nhân gốc

Phân biệt nguyên nhân trực tiếp với nguyên nhân hệ thống. Ví dụ, “nhân viên quên thu hồi quyền” có thể là nguyên nhân trực tiếp; nguyên nhân hệ thống có thể là quy trình offboarding không nhận dữ liệu từ HR, không có owner ứng dụng hoặc không có đối soát. Action cần xử lý nguyên nhân có khả năng tái diễn.

Một số kỹ thuật có thể sử dụng:

- Five Whys để lần theo chuỗi nguyên nhân.
- Fishbone/Ishikawa để phân nhóm con người, quy trình, công nghệ, dữ liệu và môi trường.
- Phân tích luồng công việc để xác định điểm bàn giao hoặc kiểm soát bị thiếu.
- Đối chiếu các sự kiện tương tự để tìm nguyên nhân lặp lại.

Không nên dừng ở một câu trả lời quy lỗi cá nhân nếu vấn đề còn liên quan đến thiết kế quy trình, nguồn lực, công cụ hoặc giám sát.

### 4.3. Xác định kết quả cần đạt

Action phải mô tả trạng thái đích có thể xác minh. Ví dụ, thay vì “cải thiện rà soát quyền”, có thể đặt kết quả: “Tất cả tài khoản CRM thuộc phạm vi được đối chiếu với danh sách nhân sự và nhà cung cấp; quyền không còn nhu cầu được thu hồi trong SLA; báo cáo và ticket được lưu để kiểm tra”.

### 4.4. Xác định bằng chứng đóng

Trước khi bắt đầu, cần biết bằng chứng nào sẽ chứng minh action hoàn tất. Có thể gồm cấu hình, quy trình đã phê duyệt, log, ticket, kết quả kiểm thử, báo cáo population, biên bản đào tạo hoặc kết quả kiểm tra độc lập. Nếu không thể xác định bằng chứng đóng, action thường chưa đủ cụ thể.

## 5. Phân loại mức độ và ưu tiên action

Không phải action nào cũng có mức ưu tiên giống nhau. Việc sắp xếp cần dựa trên mức độ nghiêm trọng của finding, residual risk, mức phơi nhiễm, nghĩa vụ, phạm vi và khả năng tái diễn.

### 5.1. Các yếu tố xác định ưu tiên

- Mức độ nghiêm trọng của finding và mức residual risk.
- Tài sản, dịch vụ, dữ liệu hoặc nhóm người bị ảnh hưởng.
- Khả năng khai thác hoặc tái diễn trong thời gian action chưa hoàn tất.
- Nghĩa vụ pháp lý, quy định, hợp đồng và thời hạn bắt buộc.
- Phạm vi kiểm soát bị ảnh hưởng và số đơn vị phụ thuộc.
- Sự cố đã xảy ra hoặc dấu hiệu control failure lặp lại.
- Mức độ phụ thuộc vào nhà cung cấp, dự án hoặc thay đổi kiến trúc.
- Khả năng triển khai biện pháp tạm thời để giảm phơi nhiễm.

### 5.2. Ví dụ thang ưu tiên

| Ưu tiên | Mô tả tham khảo | Hướng theo dõi |
|---|---|---|
| Critical | Rủi ro nghiêm trọng, có thể ảnh hưởng tức thời đến mục tiêu trọng yếu hoặc nghĩa vụ bắt buộc | Chuyển cấp ngay, biện pháp tạm thời, giám sát thường xuyên và báo cáo cấp có thẩm quyền |
| High | Sai lệch đáng kể, residual risk cao hoặc control trọng yếu không hoạt động | Kế hoạch được phê duyệt ở cấp quản lý, mốc ngắn và rà soát sát |
| Medium | Điểm yếu có ảnh hưởng đáng kể nhưng phạm vi hoặc khả năng khai thác được giới hạn | Action plan có owner, deadline và rà soát định kỳ |
| Low | Cải tiến có phạm vi hạn chế và hậu quả thấp theo tiêu chí đã duyệt | Theo dõi trong kế hoạch cải tiến, xác minh trước khi đóng |

Tên mức và thời hạn cần theo phương pháp assurance của tổ chức. Bảng trên chỉ minh họa; không nên áp dụng thời hạn chung cho mọi ngành, nghĩa vụ hoặc loại finding.

### 5.3. Phân biệt severity, priority và due date

Severity mô tả mức độ nghiêm trọng của phát hiện; priority phản ánh thứ tự cần xử lý khi xem xét severity cùng tính cấp thiết, phụ thuộc và nguồn lực; due date là thời hạn đã được thống nhất hoặc phê duyệt. Không nên tự động suy ra deadline chỉ từ một nhãn severity nếu chính sách còn yêu cầu xem xét nghĩa vụ hoặc bối cảnh.

## 6. Thiết kế action plan

Action plan cần mô tả công việc đủ cụ thể để có thể giao, thực hiện, theo dõi và xác minh.

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Action title | Công việc cụ thể là gì? |
| Expected outcome | Trạng thái đích cần đạt là gì? |
| Root cause | Nguyên nhân nào được xử lý? |
| Scope | Hệ thống, dữ liệu, quy trình và đơn vị nào thuộc phạm vi? |
| Tasks / milestones | Những bước nào cần hoàn thành và theo thứ tự nào? |
| Action owner | Ai chịu trách nhiệm thực hiện? |
| Management owner | Ai chịu trách nhiệm bảo đảm nguồn lực và kết quả ở cấp quản lý? |
| Due date | Khi nào phải hoàn thành? |
| Dependencies | Phụ thuộc vào ngân sách, nhà cung cấp, kiến trúc hoặc nhóm nào? |
| Resources | Nhân sự, ngân sách và năng lực cần thiết là gì? |
| Interim controls | Làm gì để giảm rủi ro trong thời gian chờ khắc phục? |
| Closure evidence | Bằng chứng nào sẽ chứng minh kết quả? |
| Validation criteria | Ai kiểm tra và tiêu chí chấp nhận là gì? |

### 6.1. Chia action lớn thành các mốc có thể theo dõi

Action như “thay thế nền tảng IAM” có thể kéo dài nhiều tháng. Nên chia thành mốc thiết kế, phê duyệt, cấu hình, kiểm thử, chuyển đổi, xử lý ngoại lệ và xác minh sau triển khai. Mỗi mốc cần có đầu ra, owner và ngày hoàn thành.

### 6.2. Phân biệt action owner và management owner

Action owner trực tiếp điều phối hoặc thực hiện công việc. Management owner chịu trách nhiệm bảo đảm nguồn lực, giải quyết phụ thuộc và chịu trách nhiệm quản lý về việc xử lý finding. Hai vai trò có thể cùng một người ở tổ chức nhỏ, nhưng trách nhiệm cần được ghi rõ.

### 6.3. Đặt deadline có căn cứ

Thời hạn cần phản ánh mức rủi ro, nghĩa vụ, độ phức tạp, phụ thuộc và năng lực thực tế. Nếu cần nhiều mốc, due date cuối cùng không thay thế milestone. Các mốc trung gian giúp phát hiện trễ sớm và tránh dồn toàn bộ công việc vào cuối kỳ.

## 7. Vòng đời theo dõi assurance action

Theo dõi action nên được quản lý từ khi finding được thống nhất đến khi action được xác minh và đóng hoặc được xử lý theo quyết định chấp nhận rủi ro.

```mermaid
flowchart TD
    A[Phát hành assurance finding] --> B[Xác nhận phạm vi và phân tích nguyên nhân]
    B --> C[Thiết kế management response và action plan]
    C --> D[Phê duyệt owner, ưu tiên và deadline]
    D --> E[Thực hiện action và cập nhật milestone]
    E --> F[Thu thập closure evidence]
    F --> G[Assurance validation]
    G --> H{Đạt tiêu chí đóng?}
    H -->|Có| I[Đóng action và cập nhật risk/control]
    H -->|Chưa| J[Yêu cầu bổ sung hoặc mở lại action]
    J --> E
    E --> K{Trễ hạn hoặc risk tăng?}
    K -->|Có| L[Escalation và biện pháp tạm thời]
    L --> E
```

### 7.1. Ghi nhận finding và tạo action

GRC hoặc đầu mối assurance ghi nguồn, tiêu chí, bằng chứng, severity, owner phản hồi và risk liên quan. Nếu finding tạo ra nhiều công việc độc lập, tạo action riêng và liên kết với finding gốc.

### 7.2. Thống nhất management response

Đơn vị được đánh giá phản hồi việc chấp nhận, phản đối hoặc đề xuất phương án khác. Nếu không đồng ý với recommendation, cần nêu căn cứ và phương án thay thế. Bên assurance xem xét phản hồi theo quy trình, bảo đảm rủi ro còn lại và quyết định được trình đúng cấp.

### 7.3. Phê duyệt action plan

Xác nhận action owner, management owner, priority, deadline, milestone, nguồn lực, interim control và closure evidence. Action chưa có owner hoặc tiêu chí hoàn thành không nên được xem là kế hoạch đã sẵn sàng.

### 7.4. Theo dõi tiến độ

Action owner cập nhật trạng thái và bằng chứng theo chu kỳ. GRC theo dõi mốc, phụ thuộc, rủi ro trễ và yêu cầu hỗ trợ. Management owner giải quyết vướng mắc vượt thẩm quyền của nhóm thực hiện.

### 7.5. Xác minh hoàn thành

Khi action owner báo hoàn thành, thu thập bằng chứng và thực hiện validation theo tiêu chí. Tùy mức rủi ro, validation có thể là rà soát tài liệu, kiểm tra cấu hình, lấy mẫu, quan sát, phỏng vấn, kiểm thử lại hoặc theo dõi hoạt động trong một khoảng thời gian.

### 7.6. Đóng, mở lại hoặc chấp nhận rủi ro

Đóng khi tiêu chí đã đạt và có phê duyệt theo quy định. Mở lại nếu bằng chứng không đủ, giải pháp không bao phủ hoặc vấn đề tái diễn. Nếu tổ chức quyết định không thực hiện action, cần ghi nhận risk acceptance riêng theo thẩm quyền, phạm vi, điều kiện và thời hạn; việc chấp nhận không đồng nghĩa finding đã được khắc phục.

## 8. Trạng thái action và quy tắc chuyển trạng thái

Trạng thái cần phản ánh chính xác tiến độ và điều kiện xử lý. Nên dùng danh mục thống nhất thay vì cho phép từng đơn vị tự đặt tên.

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp điển hình |
|---|---|---|
| Draft | Action đang được xây dựng | Có mô tả, owner đề xuất và finding liên quan |
| Proposed | Đã trình phương án để xem xét | Management response và kế hoạch được gửi |
| Approved | Action plan được phê duyệt | Owner, priority, deadline và tiêu chí đóng đã xác nhận |
| In progress | Công việc đang thực hiện | Có hoạt động hoặc milestone đang triển khai |
| Blocked | Không thể tiếp tục do phụ thuộc hoặc vấn đề chưa giải quyết | Ghi nguyên nhân, owner xử lý và ngày cần tháo gỡ |
| Pending validation | Owner báo hoàn thành và đã gửi bằng chứng | Đủ artifact để assurance thực hiện xác minh |
| Rework required | Validation chưa đạt, cần bổ sung hoặc sửa | Nêu tiêu chí chưa đạt và hành động cần làm lại |
| Overdue | Đã quá deadline được phê duyệt mà chưa hoàn tất | Tự động hoặc thủ công chuyển theo quy tắc ngày đến hạn |
| Closed | Đã đạt tiêu chí và được đóng hợp lệ | Có bằng chứng, validation và quyết định đóng |
| Risk accepted | Rủi ro được cấp có thẩm quyền chấp nhận theo quy trình | Có hồ sơ acceptance riêng và thời hạn rà soát |
| Cancelled / Superseded | Action bị hủy hoặc thay thế có lý do được phê duyệt | Có liên kết action thay thế hoặc quyết định giải thích |

Một số tổ chức dùng trạng thái “Completed” cho bước owner hoàn thành trước validation. Nếu dùng, phải phân biệt rõ “Completed – pending validation” với “Closed – validated”. Không nên để action owner tự chuyển thẳng sang Closed nếu quy trình yêu cầu assurance hoặc chức năng độc lập xác minh.

## 9. Theo dõi bằng chứng và xác minh đóng action

Closure evidence là cơ sở chứng minh hành động đã được thực hiện và đạt kết quả. Bằng chứng cần được xác định từ đầu, tránh đến cuối mới phát hiện không thể chứng minh.

### 9.1. Các loại bằng chứng thường dùng

- Chính sách, tiêu chuẩn hoặc quy trình đã được phê duyệt và có ngày hiệu lực.
- Cấu hình hệ thống, export, log hoặc kết quả truy vấn.
- Ticket triển khai, thay đổi, xử lý lỗi và phê duyệt.
- Danh sách population và kết quả đối chiếu.
- Kết quả kiểm thử, rescan hoặc kiểm tra mẫu.
- Biên bản đào tạo, xác nhận và đánh giá năng lực khi phù hợp.
- Hợp đồng, phụ lục hoặc xác nhận của nhà cung cấp.
- Biên bản diễn tập, kết quả restore hoặc kiểm tra vận hành.

### 9.2. Kiểm tra thiết kế, triển khai và vận hành

Một action có thể cần ba lớp xác minh:

| Lớp xác minh | Câu hỏi | Ví dụ |
|---|---|---|
| Design | Giải pháp có xử lý đúng nguyên nhân và đạt mục tiêu không? | Quy trình offboarding xác định rõ nguồn sự kiện, SLA và mọi hệ thống thuộc phạm vi |
| Implementation | Giải pháp đã được triển khai trên đúng phạm vi chưa? | Tích hợp HR/IAM đã được cấu hình cho nhân viên, nhà thầu và ứng dụng liên quan |
| Operating effectiveness | Giải pháp có hoạt động nhất quán trong thực tế không? | Lấy mẫu các trường hợp nghỉ việc và kiểm tra quyền được thu hồi đúng hạn |

Với action chỉ liên quan đến việc ban hành chính sách, có thể cần xác minh phê duyệt, truyền thông và hiệu lực. Với action nhằm sửa control vận hành, chỉ có tài liệu mới có thể chưa đủ; cần kiểm tra thực tế.

### 9.3. Độc lập trong xác minh

Người thực hiện action có thể cung cấp bằng chứng và giải thích. Người xác minh cần có năng lực, quyền truy cập và mức độc lập phù hợp với tính chất assurance. Internal Audit hoặc bên assurance không nên nhận trách nhiệm vận hành biện pháp khắc phục thay management; vai trò của họ là đánh giá và xác minh theo thẩm quyền.

### 9.4. Ghi nhận giới hạn

Nếu chỉ kiểm tra một mẫu, ghi rõ population, cách chọn mẫu, kỳ và giới hạn. Nếu chưa có đủ thời gian quan sát hoạt động ổn định, có thể đóng phần triển khai nhưng giữ một action theo dõi hiệu lực sau triển khai nếu phương pháp cho phép. Không nên tuyên bố toàn bộ vấn đề đã được giải quyết khi bằng chứng chỉ bao phủ một phần.

## 10. Quản lý action quá hạn, bị chặn và có nguy cơ trễ

Action trễ hạn có thể làm residual risk kéo dài. Cần phát hiện trước ngày đến hạn và có cơ chế chuyển cấp.

### 10.1. Cảnh báo trước hạn

Lịch cảnh báo có thể gồm các mốc trước hạn, tùy priority và chu kỳ phê duyệt. Ví dụ:

| Mốc | Người nhận | Hành động mong đợi |
|---|---|---|
| Trước 30 ngày | Action owner và management owner | Xác nhận tiến độ, phụ thuộc và khả năng hoàn thành |
| Trước 14 ngày | Risk owner và GRC | Kiểm tra mốc còn lại, bằng chứng và nhu cầu hỗ trợ |
| Trước 7 ngày | Quản lý đơn vị | Xác nhận kế hoạch hoàn tất hoặc trình thay đổi deadline |
| Ngày đến hạn | Action owner, GRC và management owner | Cập nhật kết quả hoặc ghi nhận trễ hạn |
| Sau hạn theo ngưỡng | Cấp quản lý cao hơn / committee | Xem xét escalation và biện pháp tạm thời |

Đây là lịch tham khảo. Action critical có thể cần cảnh báo hằng ngày hoặc theo milestone; action dài hạn có thể cần báo cáo theo tháng.

### 10.2. Xử lý trạng thái Blocked

Khi action bị chặn, cần ghi rõ phụ thuộc, người có thể tháo gỡ, tác động đến deadline và phương án tạm thời. “Đang chờ nhà cung cấp” không đủ nếu không có lịch làm việc, escalation và phương án thay thế.

### 10.3. Escalation

Chuyển cấp khi action critical/high có nguy cơ trễ, management owner không phản hồi, residual risk vượt appetite/tolerance, control bù trừ thất bại hoặc cùng một nguyên nhân xuất hiện ở nhiều đơn vị. Escalation cần nêu vấn đề, tác động, quyết định cần thiết, người nhận và thời hạn phản hồi.

### 10.4. Biện pháp tạm thời

Trong khi chờ action dài hạn, tổ chức có thể giới hạn quyền, tắt chức năng, tăng giám sát, đối soát thường xuyên, yêu cầu phê duyệt bổ sung hoặc cô lập tài sản. Biện pháp tạm thời cần có owner, thời hạn và bằng chứng; không nên biến thành giải pháp lâu dài không được đánh giá.

## 11. Gia hạn deadline và thay đổi action plan

Gia hạn deadline là thay đổi cam kết đã được phê duyệt. Cần có căn cứ, đánh giá lại risk và người có thẩm quyền chấp thuận.

### 11.1. Điều kiện xem xét gia hạn

- Có lý do cụ thể và bằng chứng về nguyên nhân chậm.
- Tiến độ đã hoàn thành và phần việc còn lại được mô tả rõ.
- Risk và tác động của việc trì hoãn đã được đánh giá lại.
- Interim control còn hiệu lực và được kiểm tra.
- Deadline mới gắn với milestone, nguồn lực và tiêu chí hoàn thành.
- Nghĩa vụ pháp lý, hợp đồng và cam kết không bị vi phạm.
- Người phê duyệt có thẩm quyền và quyết định được lưu lại.

### 11.2. Lý do không đủ căn cứ

- “Chưa có thời gian” mà không có phân tích nguồn lực.
- “Dự án đang bận” mà không nêu phụ thuộc và mốc thay thế.
- “Không có sự cố” được dùng làm lý do duy nhất để kéo dài.
- “Nhà cung cấp chậm” nhưng không có escalation hoặc phương án dự phòng.
- “Đã gửi yêu cầu” nhưng chưa được phê duyệt.

### 11.3. Lưu lịch sử thay đổi

Mỗi lần gia hạn hoặc thay đổi phạm vi phải lưu deadline cũ, deadline mới, lý do, người đề xuất, người phê duyệt, risk assessment và điều kiện. Không ghi đè lịch sử để che việc trễ hạn hoặc thay đổi cam kết.

## 12. Đóng action và mở lại khi cần

Action chỉ nên được đóng khi tiêu chí hoàn thành được đáp ứng và có đủ bằng chứng. Việc action owner đánh dấu hoàn thành là một bước trong quy trình, không nhất thiết là quyết định đóng cuối cùng.

### 12.1. Điều kiện đóng

- Đầu ra và phạm vi được phê duyệt đã hoàn thành.
- Bằng chứng đủ tin cậy, liên quan và bao phủ yêu cầu.
- Kết quả xác minh đáp ứng tiêu chí closure.
- Finding hoặc nguyên nhân gốc đã được xử lý ở mức cam kết.
- Control register, risk register và hồ sơ liên quan đã được cập nhật.
- Quyết định đóng có người chịu trách nhiệm và ngày thực hiện.

### 12.2. Trường hợp cần mở lại

- Bằng chứng không xác thực hoặc không bao phủ toàn bộ phạm vi.
- Giải pháp chỉ xử lý triệu chứng, nguyên nhân gốc vẫn tồn tại.
- Control thất bại hoặc không vận hành như thiết kế.
- Vấn đề tương tự tái diễn sau khi đóng.
- Có tài sản hoặc đơn vị liên quan bị bỏ sót.
- Thay đổi mới làm cho giải pháp không còn hiệu lực.

Khi mở lại, cần giữ lịch sử đóng trước đó, ghi lý do và xác định action tiếp theo. Không xóa kết quả xác minh cũ; nó có thể là bằng chứng về giới hạn hoặc sự suy giảm sau triển khai.

### 12.3. Đóng action không có nghĩa risk bằng không

Action có thể hoàn thành nhưng residual risk vẫn còn. Ví dụ, đã triển khai MFA nhưng vẫn còn rủi ro chiếm phiên hoặc tài khoản tích hợp. Cần cập nhật risk assessment và control effectiveness riêng. Nếu residual risk được chấp nhận, phải có quyết định acceptance theo thẩm quyền; không dùng trạng thái Closed của action để ngầm chấp nhận rủi ro.

## 13. Vai trò và trách nhiệm

Theo dõi assurance action cần phân biệt vai trò assurance, quản lý và thực hiện khắc phục.

| Vai trò | Trách nhiệm |
|---|---|
| Assurance provider / auditor | Phát hành finding, giải thích tiêu chí, xem xét phản hồi và xác minh action theo phạm vi độc lập |
| Management owner | Chịu trách nhiệm ở cấp quản lý về phản hồi, nguồn lực và kết quả khắc phục |
| Action owner | Lập kế hoạch chi tiết, điều phối công việc, cập nhật tiến độ và cung cấp bằng chứng |
| Risk owner | Đánh giá risk, theo dõi residual risk và đề xuất xử lý hoặc acceptance |
| Control owner | Thiết kế, triển khai và duy trì control được cải thiện |
| GRC / Assurance coordinator | Quản lý register, deadline, cảnh báo, escalation và báo cáo tổng hợp |
| Legal / Compliance / Privacy | Tham vấn nghĩa vụ, thời hạn và điều kiện xử lý liên quan |
| Senior management / committee | Giám sát action trọng yếu, quyết định nguồn lực và xử lý vấn đề vượt thẩm quyền |

### 13.1. Ma trận RACI tham khảo

| Hoạt động | Assurance provider | Management owner | Action owner | Risk / Control owner | GRC | Lãnh đạo |
|---|---|---|---|---|---|---|
| Phát hành finding | A/R | C | I | C | I | I |
| Phân tích nguyên nhân | C | A | R | R/C | C | I |
| Xây action plan | C | A | R | C | C | I |
| Phê duyệt kế hoạch | I/C | R (trình) | C | C | C | A theo thẩm quyền |
| Thực hiện action | I | A | R | R/C | C | I |
| Theo dõi deadline | I | A | R | C | R | I |
| Xác minh bằng chứng | A/R theo mandate | C | C | C | C | I |
| Đóng action | R (xác minh) | A theo quy trình | C | C | R điều phối | I/A khi cần |
| Chấp nhận residual risk | C | R (trình) | I | R/C | C | A theo thẩm quyền |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Ma trận cần điều chỉnh theo điều lệ assurance và cơ cấu tổ chức. Assurance provider không nên trở thành owner thực hiện remediation mà họ sẽ phải đánh giá độc lập.

## 14. Assurance action register

Action register là nguồn theo dõi tập trung. Có thể triển khai trong GRC platform hoặc công cụ quản lý công việc, nhưng cần giữ ID, quan hệ và audit trail.

| Trường | Nội dung cần lưu |
|---|---|
| Action ID | Mã định danh duy nhất |
| Finding ID / report ID | Finding và engagement/report nguồn |
| Risk ID / Control ID | Risk và control liên quan |
| Action title / description | Công việc và kết quả cần đạt |
| Root cause | Nguyên nhân gốc được xử lý |
| Severity / priority | Mức độ và thứ tự ưu tiên |
| Management response | Cam kết hoặc phương án thay thế được thống nhất |
| Management owner | Người chịu trách nhiệm cấp quản lý |
| Action owner | Người thực hiện |
| Due date / milestones | Hạn cuối và các mốc trung gian |
| Status / progress | Trạng thái và tiến độ thực tế |
| Dependencies / blockers | Phụ thuộc, vướng mắc và cách xử lý |
| Interim controls | Biện pháp tạm thời trong thời gian xử lý |
| Closure criteria | Tiêu chí đóng đã thống nhất |
| Evidence references | Artifact và nơi lưu bằng chứng |
| Validation result | Kết quả xác minh và người xác minh |
| Extension history | Các lần thay đổi deadline và phê duyệt |
| Acceptance decision | Quyết định chấp nhận residual risk nếu có |
| Created / updated / closed | Người thực hiện và thời điểm |

### 14.1. Liên kết nhiều finding với một action

Nếu nhiều finding cùng xuất phát từ một nguyên nhân hệ thống, có thể tạo action cấp chương trình và liên kết các finding liên quan. Cần bảo đảm action bao phủ tiêu chí và phạm vi của từng finding. Không nên hợp nhất chỉ vì tiêu đề giống nhau.

### 14.2. Một finding có nhiều action

Một finding có thể cần action về công nghệ, quy trình, đào tạo và giám sát. Mỗi action nên có owner, deadline và closure criteria riêng. Finding chỉ được coi là xử lý đầy đủ khi tất cả action bắt buộc đã được hoàn thành hoặc có quyết định chấp nhận rủi ro hợp lệ.

## 15. Chỉ số theo dõi và báo cáo assurance action

Dashboard nên giúp lãnh đạo nhìn thấy cả khối lượng action và mức rủi ro mà chúng đại diện. Số lượng action đóng nhiều không nhất thiết có nghĩa rủi ro đã giảm.

| Chỉ số | Cách hiểu | Ý nghĩa quản trị |
|---|---|---|
| Open actions | Số action chưa đóng | Khối lượng tồn đọng |
| Overdue action rate | Action quá hạn / tổng action đang mở | Kỷ luật thực hiện và nguy cơ kéo dài rủi ro |
| High/Critical overdue | Số action ưu tiên cao đã quá hạn | Tập trung vấn đề cần chuyển cấp |
| On-time closure rate | Action đóng đúng hạn / action đến hạn trong kỳ | Khả năng hoàn thành cam kết |
| Average action age | Tuổi trung bình của action đang mở | Nhận diện tồn đọng kéo dài |
| Repeat finding rate | Finding lặp lại / tổng finding trong phạm vi | Đánh giá hiệu quả xử lý nguyên nhân gốc |
| Reopened action rate | Action mở lại / action đã đóng trong kỳ | Chất lượng giải pháp và validation |
| Extension rate | Action có gia hạn / action đang mở hoặc đến hạn | Phát hiện kế hoạch thiếu khả thi |
| Validation pass rate | Action đạt validation / action được xác minh | Chất lượng thực hiện và bằng chứng |
| Evidence completeness | Action có đủ bằng chứng / action chờ validation hoặc đóng | Khả năng giải trình |
| Risk reduction outcome | Mức thay đổi residual risk sau remediation | Đánh giá kết quả quản trị thực tế |

### 15.1. Công thức minh họa

Giả sử trong kỳ có 40 action đến hạn. Có 30 action được đóng đúng hạn, 6 action đóng trễ và 4 action vẫn mở quá hạn.

\[
\text{On-time closure rate} = \frac{30}{40} \times 100\% = 75\%
\]

Tỷ lệ quá hạn tại ngày báo cáo có thể được tính riêng trên số action đang mở. Cần định nghĩa mẫu số thống nhất, phân biệt action đến hạn trong kỳ với action đang mở và không tính một action nhiều lần do gia hạn.

### 15.2. Phân tầng dashboard

Nên phân tích theo severity, đơn vị, management owner, assurance source, risk domain, tuổi action, số lần gia hạn và trạng thái validation. Báo cáo cần nêu action nào có residual risk cao, action nào bị chặn và quyết định nào cần lãnh đạo hỗ trợ.

### 15.3. Tránh KPI tạo động cơ đóng action hình thức

Nếu chỉ thưởng theo số action đóng, đơn vị có thể chia action nhỏ, chọn deadline dài hoặc đánh dấu hoàn thành trước khi có bằng chứng. Cần kết hợp on-time closure với validation pass rate, reopened rate, repeat finding rate và thay đổi residual risk. Mục tiêu là giải quyết vấn đề, không phải làm đẹp số liệu.

## 16. Ví dụ thực tế: khắc phục phát hiện về quyền truy cập nhà cung cấp

Một hoạt động assurance phát hiện một số tài khoản nhà cung cấp còn hoạt động sau khi hợp đồng kết thúc. Tiêu chí yêu cầu quyền truy cập phải được thu hồi khi quan hệ hợp đồng chấm dứt. Bằng chứng cho thấy danh sách nhà cung cấp và danh sách tài khoản IAM không được đối chiếu thường xuyên.

### 16.1. Finding và nguyên nhân

**Finding:** Quyền truy cập của một số tài khoản nhà cung cấp không được thu hồi đúng thời hạn sau khi hợp đồng kết thúc.

**Nguyên nhân trực tiếp:** Đơn vị vận hành không nhận được thông báo đầy đủ về thời điểm kết thúc hợp đồng.

**Nguyên nhân hệ thống:** Quy trình quản lý nhà cung cấp và IAM chưa tích hợp; không có owner chịu trách nhiệm đối soát độc lập.

**Risk liên quan:** Người không còn nhiệm vụ có thể tiếp tục truy cập hệ thống, xem hoặc trích xuất dữ liệu, dẫn đến xâm phạm confidentiality và nghĩa vụ hợp đồng.

### 16.2. Action plan

| Action | Owner | Mốc | Closure evidence |
|---|---|---|---|
| Chuẩn hóa trường ngày kết thúc và owner trong danh mục nhà cung cấp | Vendor management owner | Hoàn thành thiết kế dữ liệu | Data dictionary, danh sách vendor và xác nhận owner |
| Tích hợp sự kiện kết thúc hợp đồng với IAM/ITSM | IAM product owner | Thiết kế, build, test, production | Change record, integration log và kết quả test |
| Thiết lập SLA thu hồi quyền và quy trình ngoại lệ | Security/IAM control owner | Phê duyệt quy trình | Quy trình được duyệt, RACI và SLA |
| Đối soát danh sách vendor với tài khoản đang hoạt động | IAM operations owner | Chạy lần đầu và theo lịch | Population, kết quả đối chiếu và ticket thu hồi |
| Kiểm thử hiệu lực sau triển khai | Assurance / chức năng độc lập | Sau thời gian vận hành đủ để lấy mẫu | Mẫu hợp đồng kết thúc, timestamp event và log thu hồi |

### 16.3. Theo dõi tiến độ

GRC theo dõi milestone và phụ thuộc tích hợp. Management owner chịu trách nhiệm xử lý vấn đề về nguồn dữ liệu hoặc ngân sách. Trong thời gian chờ tích hợp, đơn vị có thể thực hiện đối soát thủ công theo lịch ngắn hơn, lưu danh sách và ticket thu hồi. Nếu phát hiện tài khoản còn hoạt động, cần đánh giá mức truy cập, nhật ký sử dụng và khả năng dữ liệu bị xem hoặc tải xuống.

### 16.4. Xác minh và đóng

Sau khi tích hợp, người xác minh chọn mẫu các hợp đồng đã kết thúc trong kỳ, kiểm tra sự kiện được gửi, IAM nhận đúng, quyền bị thu hồi trong SLA và log có thể truy xuất. Cũng cần kiểm tra trường hợp event thất bại hoặc thiếu dữ liệu. Nếu chỉ chứng minh pipeline đã được triển khai mà chưa có hoạt động thực tế, action có thể ở trạng thái chờ validation vận hành.

Khi kết quả đạt tiêu chí, action được đóng. Risk owner cập nhật residual risk và control register. Nếu còn rủi ro do tài khoản dịch vụ hoặc hệ thống ngoài IAM, cần tạo action bổ sung hoặc ghi nhận kế hoạch xử lý riêng.

## 17. Quản lý thông tin nhạy cảm trong assurance action

Action register có thể chứa chi tiết lỗ hổng, cấu hình, sự cố, nhà cung cấp, dữ liệu cá nhân và quyết định chấp nhận rủi ro. Cần bảo vệ thông tin theo mức nhạy cảm.

- Phân quyền theo vai trò và nhu cầu biết.
- Giới hạn quyền sửa trạng thái, deadline, severity và kết quả validation.
- Ghi audit trail cho thay đổi và phê duyệt.
- Lưu bằng chứng tại repository được kiểm soát, tránh đính kèm bản sao không cần thiết.
- Che hoặc giảm thiểu dữ liệu cá nhân trong báo cáo nếu người nhận không cần chi tiết.
- Xác định retention cho finding, action, evidence và quyết định.
- Bảo vệ thông tin khi chia sẻ với nhà cung cấp hoặc bên ngoài.
- Rà soát quyền truy cập định kỳ và khi nhân sự thay đổi vai trò.

## 18. Sai lầm thường gặp

- **Chỉ ghi recommendation chung chung:** không có công việc, owner hoặc tiêu chí hoàn thành.
- **Xử lý triệu chứng thay vì nguyên nhân gốc:** vấn đề tái diễn ở kỳ assurance sau.
- **Không liên kết finding với risk:** lãnh đạo không hiểu mức phơi nhiễm khi action chậm.
- **Dùng action owner thay cho management owner:** thiếu người chịu trách nhiệm giải quyết nguồn lực và phụ thuộc.
- **Không có interim control:** rủi ro tiếp tục tồn tại trong thời gian chờ khắc phục.
- **Đánh dấu Completed là Closed:** bỏ qua bước xác minh bằng chứng và hiệu lực.
- **Tự xác minh mà không có độc lập phù hợp:** kết luận closure thiếu khách quan.
- **Gia hạn nhiều lần mà không chuyển cấp:** action kéo dài nhưng không có quyết định quản trị.
- **Đóng finding khi chỉ một action hoàn thành:** các action bắt buộc khác vẫn còn mở.
- **Không giữ lịch sử:** mất thông tin deadline cũ, người phê duyệt và lý do thay đổi.
- **Đếm action thay cho mức giảm rủi ro:** dashboard đẹp nhưng residual risk không đổi.
- **Không mở lại khi vấn đề tái diễn:** bỏ qua bằng chứng cho thấy giải pháp chưa hiệu quả.

## 19. Tự kiểm tra chất lượng assurance action tracking

Khi rà soát action register, hãy tự hỏi:

- Mỗi action có finding, engagement và tiêu chí nguồn rõ ràng không?
- Finding có được liên kết với risk, asset và control liên quan không?
- Nguyên nhân gốc đã được phân tích và action có xử lý nguyên nhân đó không?
- Kết quả cần đạt có cụ thể, đo được và kiểm chứng được không?
- Action owner và management owner có được chỉ định rõ không?
- Priority và deadline có căn cứ từ severity, residual risk và nghĩa vụ không?
- Milestone, phụ thuộc, nguồn lực và interim control đã được ghi nhận chưa?
- Closure evidence và validation criteria đã được xác định từ đầu chưa?
- Trạng thái “Completed” có được phân biệt với “Closed – validated” không?
- Action quá hạn hoặc bị chặn có được cảnh báo và chuyển cấp không?
- Gia hạn có đánh giá lại risk, bằng chứng và phê duyệt đúng thẩm quyền không?
- Quyết định đóng hoặc chấp nhận risk có lịch sử và người chịu trách nhiệm không?
- Residual risk và control register đã được cập nhật sau remediation chưa?
- Có cơ chế mở lại action nếu giải pháp không hiệu quả hoặc vấn đề tái diễn không?

## 20. Bài tập áp dụng

Một cuộc đánh giá assurance phát hiện rằng bản sao lưu cơ sở dữ liệu khách hàng được tạo hằng ngày nhưng chưa từng kiểm thử khôi phục trong 12 tháng. Đơn vị vận hành phản hồi rằng backup job luôn báo thành công và đề xuất đóng finding. Tuy nhiên, hệ thống lưu trữ đã thay đổi cấu hình hai lần trong kỳ, còn hợp đồng dịch vụ quy định thời gian khôi phục mục tiêu.

Hãy thực hiện:

1. Viết finding và xác định risk scenario liên quan.
2. Phân tích nguyên nhân gốc có thể khiến tổ chức không kiểm thử restore.
3. Xây dựng các assurance action để xử lý cả quy trình, kỹ thuật và trách nhiệm.
4. Chỉ định management owner, action owner, control owner và người xác minh.
5. Xác định milestone, deadline, phụ thuộc và interim control.
6. Nêu closure evidence cần thiết để chứng minh backup có thể khôi phục trong điều kiện mục tiêu.
7. Giải thích vì sao trạng thái backup job thành công chưa đủ để đóng finding.
8. Đề xuất chỉ số theo dõi action và cách xử lý nếu lần kiểm thử restore không đạt.

Một phương án tốt cần phân biệt bằng chứng tạo backup với bằng chứng khôi phục thành công, kiểm tra khả năng đáp ứng mục tiêu khôi phục, giữ vai trò xác minh phù hợp và cập nhật residual risk sau khi action hoàn thành.

Theo dõi assurance action là cơ chế biến phát hiện thành cải thiện có thể kiểm chứng. Khi mỗi action được liên kết với finding, nguyên nhân gốc, risk và control; có owner, thời hạn, mốc, bằng chứng và xác minh độc lập phù hợp, tổ chức có thể biết vấn đề nào thực sự đã được xử lý và rủi ro nào còn tồn tại. Chất lượng của assurance không chỉ nằm ở việc phát hiện sai lệch mà còn ở khả năng theo dõi đến kết quả, giải trình quyết định và ngăn vấn đề tái diễn.
