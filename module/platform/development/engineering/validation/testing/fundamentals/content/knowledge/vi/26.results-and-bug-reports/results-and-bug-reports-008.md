# Mức nghiêm trọng và độ ưu tiên xử lý là hai góc nhìn khác nhau

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chính xác Severity (mức nghiêm trọng) và Priority (độ ưu tiên xử lý) đo lường hai khía cạnh khác nhau của một defect.
2. Đánh giá mức tác động của lỗi dựa trên người dùng, dữ liệu, nghiệp vụ, bảo mật, phạm vi và khả năng phục hồi.
3. Đánh giá mức khẩn cấp dựa trên mức phơi nhiễm, thời điểm phát hành, cam kết, workaround, phụ thuộc và rủi ro nếu trì hoãn.
4. Sử dụng thang Severity và Priority nhất quán, có lý do và có bằng chứng.
5. Áp dụng ma trận triage để thảo luận các trường hợp không đi theo quan hệ một-một giữa hai mức.
6. Ghi nhận Severity, Priority, rationale, owner và thời điểm xem xét trong defect report.
7. Tránh các sai lầm thường gặp như tự động gán Priority cao nhất cho mọi lỗi nghiêm trọng hoặc hạ Severity chỉ vì lỗi ít được ưu tiên.

## 1. Vì sao cần hai góc nhìn riêng?

Một lỗi có thể gây hậu quả rất nghiêm trọng nhưng hiện chưa ảnh hưởng người dùng vì chức năng liên quan đang bị tắt. Một lỗi khác chỉ làm sai một dòng chữ nhỏ, nhưng phải sửa trước buổi trình diễn hoặc trước khi gửi tài liệu bắt buộc cho cơ quan quản lý. Nếu nhóm chỉ có một nhãn “mức độ lỗi”, hai tình huống này dễ bị xếp sai thứ tự.

**Severity (mức nghiêm trọng)** trả lời câu hỏi: nếu lỗi xảy ra trong điều kiện liên quan, tác động của nó nghiêm trọng đến mức nào?

**Priority (độ ưu tiên xử lý)** trả lời câu hỏi: nhóm cần xử lý lỗi này sớm đến mức nào và nên xếp nó ở vị trí nào trong kế hoạch?

Hai khái niệm có liên quan nhưng không đồng nghĩa:

- Severity tập trung vào hậu quả của hành vi sai.
- Priority tập trung vào tính cấp thiết và thứ tự xử lý.
- Severity thường ổn định khi chỉ thay đổi lịch phát hành; Priority có thể thay đổi theo thời điểm, mức phơi nhiễm và kế hoạch.
- Severity không tự quyết định ai phải sửa trước; Priority không thay thế đánh giá tác động.

Ví dụ, một lỗi có thể làm lộ dữ liệu nhạy cảm nếu endpoint được bật. Chức năng đó hiện đang bị feature flag tắt ở production nên nhóm có thể có thời gian xử lý trước khi bật lại. Tác động tiềm tàng vẫn rất nghiêm trọng, trong khi thứ tự xử lý cần xem xét mức phơi nhiễm hiện tại và lịch bật tính năng.

Ngược lại, một lỗi chính tả ở trang chủ có Severity thấp nhưng có thể được ưu tiên cao trước một sự kiện ra mắt đã cam kết. Nó cần được sửa sớm vì thời điểm kinh doanh, dù hậu quả kỹ thuật của lỗi nhỏ.

## 2. Severity — mức nghiêm trọng

Severity mô tả mức độ ảnh hưởng của defect tới chất lượng sản phẩm hoặc người sử dụng khi điều kiện gây lỗi xảy ra. Đây là đánh giá về **tác động**, không phải mức độ dễ sửa, số giờ lập trình hay mức độ gây chú ý của người báo lỗi.

Khi đánh giá Severity, cần xem xét:

- **Chức năng:** chức năng quan trọng có bị mất hoặc cho kết quả sai không?
- **Người dùng:** bao nhiêu người hoặc nhóm người có thể bị ảnh hưởng?
- **Dữ liệu:** có mất, sai, lộ, trùng hoặc không thể khôi phục dữ liệu không?
- **Tài chính và nghiệp vụ:** có thể gây thu tiền sai, thất thoát, gián đoạn giao dịch hoặc vi phạm cam kết không?
- **Bảo mật và quyền riêng tư:** có vượt quyền, lộ thông tin hoặc làm suy yếu kiểm soát không?
- **Độ tin cậy:** lỗi có làm hệ thống ngừng hoạt động, treo, mất khả năng phục hồi hoặc suy giảm nghiêm trọng không?
- **Khả năng phục hồi:** người dùng có thể tự khôi phục, có bản sao hoặc workaround an toàn không?
- **Phạm vi:** lỗi ảnh hưởng một trường hợp hẹp hay một luồng cốt lõi trên diện rộng?

Không nhất thiết mọi tổ chức dùng cùng một công thức. Một số quy trình có thể dùng impact, scope và likelihood để phân cấp. Điều quan trọng là định nghĩa nội bộ phải rõ, nhất quán và có căn cứ.

### 2.1. Ví dụ thang Severity

Thang bốn mức sau là ví dụ tham khảo. Nhóm cần ánh xạ sang định nghĩa chính thức của tổ chức.

| Mức | Tên tham khảo | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| S1 | Critical | Hậu quả rất nghiêm trọng: mất dữ liệu quan trọng, truy cập trái phép dữ liệu nhạy cảm, gián đoạn diện rộng hoặc thiệt hại lớn. | Người dùng tenant này xem được dữ liệu riêng tư của tenant khác; thanh toán bị ghi nhận trùng gây trừ tiền hai lần trên diện rộng. |
| S2 | High | Chức năng cốt lõi hoặc nhóm người dùng đáng kể bị ảnh hưởng; kết quả sai nghiêm trọng hoặc workaround không an toàn/khó thực hiện. | Không thể hoàn tất thanh toán cho một phương thức phổ biến; hệ thống không phát hành vé sau khi đã xác nhận thanh toán. |
| S3 | Medium | Chức năng bị suy giảm hoặc một nhóm trường hợp bị ảnh hưởng; có workaround chấp nhận được và tác động được giới hạn. | Bộ lọc báo cáo sai ở một tổ hợp ngày hiếm gặp nhưng có thể xuất dữ liệu bằng cách khác. |
| S4 | Low | Tác động nhỏ, chủ yếu về trình bày hoặc tiện ích; không làm sai dữ liệu hay cản trở luồng quan trọng. | Khoảng cách giữa hai biểu tượng hơi lệch trên một màn hình phụ. |

Severity cần dựa trên hậu quả có căn cứ, không dựa trên cảm xúc hoặc cách diễn đạt trong ticket.

### 2.2. Tần suất và phạm vi ảnh hưởng

Tần suất có thể làm thay đổi đánh giá tác động tổng thể, nhưng không nên dùng riêng số lần tái hiện để kết luận Severity:

- Một lỗi chỉ xảy ra 1/10.000 lần vẫn có thể rất nghiêm trọng nếu lần xảy ra đó làm lộ dữ liệu hoặc mất tiền.
- Một lỗi xảy ra thường xuyên nhưng chỉ làm lệch một biểu tượng có thể vẫn có Severity thấp.
- Một lỗi ảnh hưởng một khách hàng doanh nghiệp lớn có thể có tác động kinh doanh đáng kể dù số người dùng ít.

Ghi rõ tần suất, phạm vi và điều kiện xảy ra để người triage đánh giá đầy đủ. Nếu quy trình của tổ chức tách Probability/Likelihood thành trường riêng, không trộn nó vào Severity một cách tùy tiện.

## 3. Priority — độ ưu tiên xử lý

Priority xác định mức khẩn cấp và thứ tự một defect cần được xử lý so với các công việc khác. Đây là quyết định quản lý công việc dựa trên rủi ro và bối cảnh hiện tại.

Các yếu tố thường ảnh hưởng tới Priority:

- **Mức phơi nhiễm hiện tại:** lỗi có đang tác động người dùng thật không, hay tính năng chưa bật?
- **Thời điểm:** có release, sự kiện, kỳ chốt số liệu hoặc deadline sắp tới không?
- **Cam kết:** có SLA, hợp đồng, yêu cầu pháp lý hoặc cam kết với khách hàng không?
- **Workaround:** có cách tránh lỗi an toàn, đơn giản và được chấp nhận không?
- **Phạm vi phát hành:** lỗi có chặn release hoặc ảnh hưởng mục tiêu của bản phát hành không?
- **Phụ thuộc:** lỗi có chặn nhiều nhóm hoặc nhiều công việc khác không?
- **Khả năng trì hoãn:** hậu quả có tăng đáng kể nếu chờ thêm không?
- **Mức độ chắc chắn:** bằng chứng đã đủ để hành động khẩn cấp hay cần triage nhanh để xác nhận?

Priority không phải phép đo mức độ khó sửa. Một lỗi khó sửa không tự động có Priority thấp; một lỗi dễ sửa cũng không tự động có Priority cao. Effort và độ phức tạp có thể ảnh hưởng kế hoạch thực hiện, nhưng không thay thế quyết định về tính cấp thiết.

### 3.1. Ví dụ thang Priority

| Mức | Tên tham khảo | Hướng xử lý |
| --- | --- | --- |
| P1 | Immediate / Urgent | Xử lý ngay; có thể cần dừng release, rollback, tắt tính năng hoặc kích hoạt quy trình incident. |
| P2 | High | Đưa vào bản sửa hoặc chu kỳ gần nhất; có owner và thời hạn rõ. |
| P3 | Normal | Lên kế hoạch trong backlog hoặc release phù hợp; theo dõi rủi ro. |
| P4 | Low / Deferred | Có thể trì hoãn; xử lý khi có năng lực hoặc khi bối cảnh thay đổi. |

Tên và số mức có thể khác giữa các nhóm. Hãy đọc định nghĩa Priority trong workflow của tổ chức trước khi gán nhãn.

### 3.2. Priority có thể thay đổi theo thời gian

Một lỗi chưa ảnh hưởng người dùng hôm nay có thể trở nên cấp bách khi:

- Feature flag sắp được bật.
- Release có phạm vi chứa chức năng lỗi sắp triển khai.
- Workaround không còn khả dụng.
- Một khách hàng lớn bắt đầu sử dụng tính năng.
- Deadline hợp đồng hoặc pháp lý đến gần.
- Một lỗi phụ thuộc làm chặn việc xử lý nhiều lỗi khác.

Khi bối cảnh thay đổi, cần xem xét lại Priority và ghi lý do. Không cần thay đổi Severity nếu bản chất tác động của lỗi không thay đổi.

## 4. So sánh Severity và Priority

| Khía cạnh | Severity | Priority |
| --- | --- | --- |
| Câu hỏi chính | Tác động nghiêm trọng đến đâu? | Cần xử lý sớm đến mức nào? |
| Trọng tâm | Hậu quả khi lỗi xảy ra | Tính cấp thiết và thứ tự công việc |
| Căn cứ | Hành vi sai, người dùng, dữ liệu, bảo mật, nghiệp vụ, phạm vi | Phơi nhiễm, deadline, release, workaround, cam kết, phụ thuộc |
| Người đóng góp | Tester, QA, kỹ thuật, nghiệp vụ, bảo mật | Product owner, triage lead, release owner và các bên liên quan |
| Tính ổn định | Thường ít đổi nếu tác động không đổi | Có thể đổi khi kế hoạch hoặc bối cảnh đổi |
| Ví dụ | Lộ dữ liệu riêng tư có tác động nghiêm trọng | Nếu endpoint đang public, xử lý ngay; nếu chưa bật và có biện pháp khóa chắc chắn, có thể lập kế hoạch trước khi bật |

Một câu kiểm tra hữu ích:

- Nếu bỏ qua lịch phát hành và kế hoạch, hậu quả của lỗi vẫn nghiêm trọng đến đâu? Đó là câu hỏi về Severity.
- Nếu biết release, người dùng, deadline và workaround hiện tại, cần xử lý lỗi này trước việc nào? Đó là câu hỏi về Priority.

## 5. Vì sao Severity cao không luôn đồng nghĩa Priority cao nhất?

Severity cao thường là tín hiệu cần triage nhanh, nhưng Priority còn phụ thuộc mức phơi nhiễm và khả năng kiểm soát rủi ro.

Ví dụ:

**Tình huống:** Một endpoint quản trị có defect cho phép truy cập dữ liệu nhạy cảm khi một điều kiện cấu hình sai. Trong production, endpoint hiện chưa được bật; gateway policy đã chặn đường truy cập và có kiểm tra độc lập xác nhận.

- Severity có thể vẫn S1 hoặc S2 vì nếu điều kiện xảy ra, dữ liệu nhạy cảm có thể bị lộ.
- Priority có thể P2 thay vì P1 nếu biện pháp chặn đã được xác minh, không có phơi nhiễm hiện tại và việc bật tính năng chưa nằm trong release gần.
- Trước khi bật endpoint, Priority cần được nâng lên P1/P2 theo chính sách và điều kiện release.

Điều này không có nghĩa được xem nhẹ lỗi bảo mật. Triage cần ghi rõ biện pháp giảm thiểu, bằng chứng kiểm tra và điều kiện khiến Priority phải thay đổi. Nếu không thể xác minh biện pháp chặn hoặc có dấu hiệu đã bị khai thác, phải xử lý theo quy trình bảo mật khẩn cấp.

## 6. Vì sao Severity thấp vẫn có thể Priority cao?

Priority có thể cao vì thời điểm hoặc cam kết, dù hậu quả kỹ thuật của lỗi nhỏ.

Ví dụ:

**Tình huống:** Trang xác nhận hiển thị sai tên chương trình trong buổi công bố đã được lên lịch vào sáng hôm sau. Chức năng đặt hàng và dữ liệu không bị ảnh hưởng.

- Severity có thể S4 vì lỗi chỉ ảnh hưởng nội dung hiển thị trong một khu vực.
- Priority có thể P1 hoặc P2 theo lịch phát hành vì trang này sẽ được trình diễn công khai và nội dung đã cam kết cần chính xác.

Sau sự kiện, Priority có thể giảm nếu trang không còn được sử dụng. Severity vẫn thấp vì tác động của defect không đổi.

Một ví dụ khác là nội dung pháp lý hoặc thông tin giá bị sai ngay trước khi công bố. Mặc dù lỗi có thể chỉ là một trường văn bản, hậu quả pháp lý hoặc thương mại có thể khiến Severity thực tế cao hơn. Cần đánh giá tác động thật, không mặc định mọi lỗi chữ đều S4.

## 7. Ma trận triage Severity × Priority

Ma trận giúp nhóm thảo luận nhất quán. Đây là hướng dẫn quyết định, không phải công thức tự động. Mỗi tổ chức cần điều chỉnh theo chính sách phát hành, an toàn, bảo mật và mức chấp nhận rủi ro.

| Severity / Priority | P1 — Immediate | P2 — High | P3 — Normal | P4 — Deferred |
| --- | --- | --- | --- | --- |
| **S1 — Critical** | Thường cần xử lý ngay, đánh giá incident và release stop/rollback. | Chỉ khi có biện pháp giảm thiểu đã xác minh và không có phơi nhiễm hiện tại; đặt điều kiện bắt buộc trước khi bật/phát hành. | Ngoại lệ cần phê duyệt rõ, có biện pháp kiểm soát và ngày xem xét. | Rất hiếm; không được trì hoãn nếu còn rủi ro nghiêm trọng chưa kiểm soát. |
| **S2 — High** | Xử lý khẩn nếu luồng cốt lõi, dữ liệu hoặc nhiều người dùng đang bị ảnh hưởng. | Mức thường gặp cho lỗi nghiêm trọng cần sửa trong release gần. | Có thể chấp nhận khi phạm vi hẹp, workaround an toàn và không chặn release hiện tại. | Chỉ khi đã giảm thiểu rủi ro hoặc phạm vi chưa được kích hoạt; phải ghi lý do. |
| **S3 — Medium** | Có thể cần ưu tiên cao do deadline, cam kết hoặc luồng kinh doanh sắp diễn ra. | Cần sửa sớm nếu ảnh hưởng nhóm khách hàng hoặc mốc vận hành quan trọng. | Lên kế hoạch theo backlog và rủi ro. | Có thể trì hoãn khi có workaround và ít tác động. |
| **S4 — Low** | Có thể xảy ra khi lỗi nhỏ nhưng chặn một sự kiện hoặc cam kết tức thời. | Ưu tiên trước mốc trình diễn, nội dung công khai hoặc phát hành cụ thể. | Xử lý trong chu kỳ bình thường nếu có giá trị. | Có thể để backlog nếu không gây tác động đáng kể. |

### 7.1. Cách dùng ma trận

1. Đánh giá Severity từ tác động và bằng chứng.
2. Đánh giá Priority từ mức phơi nhiễm, deadline và bối cảnh.
3. Đặt defect vào ô tương ứng.
4. Kiểm tra xem cặp mức có hợp lý không; nếu khác kỳ vọng thông thường, ghi rationale.
5. Xác định hành động, owner, thời hạn và điều kiện xem xét lại.

Ma trận không thay thế quyết định của người có thẩm quyền. Với lỗi bảo mật, an toàn, mất dữ liệu hoặc nghĩa vụ pháp lý, áp dụng quy trình chuyên biệt của tổ chức nếu có.

## 8. Ví dụ triage thực tế

### 8.1. Lộ dữ liệu giữa hai tenant

**Quan sát:** Tài khoản tenant B gọi API với ID bản ghi của tenant A và nhận được dữ liệu.

- Severity đề xuất: S1 — vi phạm ranh giới dữ liệu và quyền riêng tư.
- Priority đề xuất: P1 — cần chặn truy cập, đánh giá phạm vi và xử lý ngay.
- Hành động: kích hoạt quy trình bảo mật, bảo toàn log, đánh giá dữ liệu đã bị truy cập, chặn đường khai thác và xác minh trên build đã sửa.

Không chờ xác định toàn bộ root cause mới áp dụng biện pháp giảm thiểu nếu nguy cơ vẫn đang mở.

### 8.2. Không thể thanh toán bằng một phương thức phổ biến

**Quan sát:** Payment method phổ biến trả lỗi cho phần lớn khách hàng ở production; các phương thức khác vẫn hoạt động.

- Severity đề xuất: S2 — một luồng cốt lõi bị suy giảm đáng kể.
- Priority đề xuất: P1 hoặc P2 tùy mức doanh thu, phạm vi, workaround và cam kết.
- Hành động: kiểm tra tỷ lệ lỗi, provider status, phương án chuyển hướng và thời hạn khôi phục.

Nếu có workaround an toàn cho khách hàng, Priority có thể khác so với tình huống không có phương thức thanh toán thay thế.

### 8.3. Báo cáo phụ hiển thị sai định dạng ngày

**Quan sát:** Một báo cáo nội bộ hiển thị tháng/ngày thay vì ngày/tháng cho một locale; dữ liệu lưu không bị thay đổi.

- Severity đề xuất: S3 hoặc S4 tùy người dùng và khả năng hiểu sai.
- Priority đề xuất: P3 nếu có thể dùng export khác; P2 nếu báo cáo phải gửi khách hàng vào ngày chốt.
- Hành động: xác minh locale, ảnh hưởng tới diễn giải dữ liệu và thời hạn sử dụng.

Không tự động xem lỗi hiển thị là thấp nếu nó có thể làm người dùng hiểu nhầm ngày hoặc đưa ra quyết định sai.

### 8.4. Lỗi chính tả ở trang giới thiệu sắp công bố

**Quan sát:** Tên chương trình hiển thị sai trên trang công khai sẽ được dùng trong sự kiện ngày mai.

- Severity đề xuất: S4 nếu không làm sai thông tin pháp lý hoặc giao dịch.
- Priority đề xuất: P1/P2 do deadline công bố.
- Hành động: sửa trước thời điểm công bố, xác minh nội dung trên đúng thiết bị và build.

### 8.5. Lỗi ở tính năng chưa bật

**Quan sát:** Một nhánh xử lý trong tính năng beta chưa bật có thể tạo dữ liệu trùng khi retry. Feature flag production đang tắt và chưa có người dùng được cấp quyền.

- Severity đề xuất: S2 nếu dữ liệu trùng gây hậu quả lớn khi nhánh được kích hoạt.
- Priority đề xuất: P2/P3 tùy lịch bật beta và khả năng khóa chắc chắn.
- Hành động: ghi điều kiện không được bật trước khi fix, gắn owner và mốc kiểm tra lại.

Nếu feature flag có thể bị bật ngoài kế hoạch hoặc đường truy cập chưa được khóa, Priority cần tăng.

## 9. Quy trình đánh giá Severity và Priority trong triage

Một quy trình triage nên tách đánh giá tác động khỏi quyết định thứ tự xử lý.

### Bước 1 — Xác minh báo lỗi

- Xác nhận hành vi quan sát được.
- Kiểm tra expected result và nguồn yêu cầu.
- Xác minh build, môi trường, dữ liệu và bước tái hiện.
- Phân biệt defect sản phẩm với lỗi test hoặc môi trường.

### Bước 2 — Đánh giá Severity

Trả lời:

- Người dùng hoặc dữ liệu nào bị ảnh hưởng?
- Luồng nghiệp vụ nào bị sai hoặc ngừng?
- Có mất, lộ, sửa sai hoặc nhân đôi dữ liệu không?
- Có vi phạm bảo mật, an toàn hoặc nghĩa vụ pháp lý không?
- Phạm vi và khả năng phục hồi ra sao?
- Có workaround an toàn không?

Ghi mức Severity cùng rationale, ví dụ “S2 vì phần lớn khách hàng không thể hoàn tất thanh toán qua phương thức mặc định”.

### Bước 3 — Đánh giá Priority

Trả lời:

- Lỗi có đang xảy ra trong production không?
- Có release hoặc deadline gần không?
- Có khách hàng hoặc cam kết cụ thể bị ảnh hưởng không?
- Workaround có thể dùng đến khi sửa không?
- Việc trì hoãn có làm tăng rủi ro không?
- Lỗi có chặn các nhóm hoặc công việc khác không?

Ghi Priority và thời hạn mong muốn, ví dụ “P1 vì đang chặn giao dịch của khách hàng và không có phương thức thay thế”.

### Bước 4 — Đối chiếu ma trận và thảo luận ngoại lệ

Nếu Severity thấp nhưng Priority cao, ghi rõ deadline hoặc cam kết. Nếu Severity cao nhưng Priority không phải mức cao nhất, ghi rõ biện pháp giảm thiểu, phạm vi chưa phơi nhiễm và điều kiện phải nâng mức.

Không thay đổi một trong hai nhãn chỉ để hai nhãn trông “khớp nhau”.

### Bước 5 — Giao owner và hành động

Xác định:

- Người hoặc nhóm chịu trách nhiệm.
- Hành động giảm thiểu ngay nếu cần.
- Build hoặc release mục tiêu.
- Thời hạn xử lý.
- Test retest và regression cần chạy.
- Điều kiện nâng/hạ Priority hoặc xem xét lại.

### Bước 6 — Xem xét lại khi bối cảnh thay đổi

Khi có dữ liệu mới về phạm vi, exploitability, workaround, feature flag hoặc release, cập nhật đánh giá. Giữ lịch sử thay đổi và lý do để người đọc hiểu vì sao thứ tự xử lý thay đổi.

## 10. Ai quyết định Severity và Priority?

Vai trò cụ thể tùy tổ chức, nhưng nên tách người cung cấp bằng chứng với người chịu trách nhiệm quyết định.

| Vai trò | Đóng góp thường gặp |
| --- | --- |
| Tester/QA | Mô tả failure, cung cấp evidence, đề xuất Severity ban đầu và phạm vi test. |
| Developer/Tech lead | Đánh giá thành phần ảnh hưởng, khả năng tái hiện, phạm vi kỹ thuật và phương án giảm thiểu. |
| Product owner/Business owner | Đánh giá tác động nghiệp vụ, khách hàng, cam kết và thứ tự ưu tiên. |
| Security/Privacy/Safety owner | Đánh giá rủi ro chuyên biệt và yêu cầu phản ứng bắt buộc. |
| Triage lead | Điều phối, áp dụng thang đo, ghi quyết định và xử lý bất đồng. |
| Release owner | Quyết định điều kiện phát hành, hoãn, rollback hoặc chấp nhận rủi ro theo thẩm quyền. |

Tester có thể đề xuất cả hai mức nhưng không nên tự giả định có quyền quyết định cuối cùng nếu quy trình quy định người khác phê duyệt.

## 11. Ghi Severity và Priority trong defect report

Không chỉ ghi nhãn. Cần ghi lý do đủ ngắn để người khác hiểu căn cứ.

| Trường | Nội dung |
| --- | --- |
| Severity | Mức và tác động chính: S1/S2/S3/S4 theo thang của nhóm. |
| Severity rationale | Người dùng, dữ liệu, chức năng, phạm vi, khả năng phục hồi và bằng chứng. |
| Priority | Mức khẩn cấp và thứ tự xử lý: P1/P2/P3/P4. |
| Priority rationale | Mức phơi nhiễm, deadline, release, workaround, cam kết và rủi ro trì hoãn. |
| Owner | Nhóm/người chịu trách nhiệm điều tra hoặc sửa. |
| Target | Release, sprint hoặc thời hạn dự kiến. |
| Mitigation | Tắt tính năng, rollback, workaround hoặc biện pháp tạm thời. |
| Review trigger | Điều kiện cần đánh giá lại Severity/Priority. |

### 11.1. Ví dụ ghi nhận

**Defect:** Tài khoản VIEWER truy cập được API báo cáo quản trị.

- Severity: S1 — người dùng không có quyền nhận dữ liệu quản trị; có nguy cơ lộ dữ liệu ngoài phạm vi tenant.
- Priority: P1 — endpoint đang được triển khai và có thể truy cập; cần chặn quyền truy cập và điều tra ngay.
- Owner: nhóm API authorization và security triage.
- Mitigation: áp dụng policy chặn endpoint và xác minh bằng test độc lập.
- Target: bản sửa khẩn theo quy trình bảo mật.
- Review trigger: nếu gateway policy được chứng minh chặn toàn bộ truy cập và endpoint chưa phơi nhiễm, triage có thể xem xét lại thứ tự kỹ thuật nhưng phải duy trì điều kiện không phát hành khi chưa fix.

Đây là ví dụ minh họa; mức chính thức phải theo thang và quy trình của tổ chức.

## 12. Báo cáo và điều phối công việc sau triage

Sau triage, cần biến đánh giá thành hành động có thể theo dõi:

1. Cập nhật Severity và Priority cùng rationale.
2. Gắn owner và nhóm chịu trách nhiệm.
3. Ghi thời hạn hoặc release mục tiêu.
4. Ghi workaround hoặc biện pháp giảm thiểu.
5. Xác định điều kiện cần trước khi release hoặc bật tính năng.
6. Liên kết test case, run, requirement và incident liên quan.
7. Xác định retest và regression scope.
8. Đặt mốc xem xét lại nếu chưa xử lý ngay.

Không dùng Priority như một lời hứa tuyệt đối về ngày hoàn thành nếu nhóm chưa cam kết. Hãy phân biệt mức ưu tiên, mục tiêu kế hoạch và thời hạn đã được phê duyệt.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm tốt hơn |
| --- | --- | --- |
| Severity cao thì luôn tự động P1 | Bỏ qua mức phơi nhiễm và biện pháp giảm thiểu | Đánh giá tác động và tính cấp thiết riêng. |
| Severity thấp thì luôn P4 | Bỏ lỡ deadline, cam kết hoặc nội dung công khai | Xem xét thời điểm và hậu quả nếu trì hoãn. |
| Gán Severity theo độ khó sửa | Nhầm effort kỹ thuật với tác động | Severity dựa trên hậu quả đối với người dùng và hệ thống. |
| Gán Priority theo người báo lỗi nói to nhất | Quyết định thiếu nhất quán | Dùng bằng chứng, rủi ro và quy trình triage. |
| Hạ Severity vì đã có workaround | Có thể làm sai hồ sơ tác động vốn có | Ghi workaround trong rationale; chỉ thay Severity nếu định nghĩa nội bộ cho phép và có căn cứ về tác động. |
| Giữ Priority cũ dù release thay đổi | Thứ tự công việc không còn phù hợp | Đánh giá lại theo lịch và phơi nhiễm hiện tại. |
| Không ghi lý do cho mức đã chọn | Người khác không thể review hoặc phản biện | Ghi rationale ngắn, cụ thể và có evidence. |
| Dùng một ma trận như luật tuyệt đối | Bỏ qua bối cảnh đặc biệt | Dùng ma trận làm hướng dẫn và ghi ngoại lệ. |
| Đưa Severity/Priority vào title thay cho mô tả | Tiêu đề không nói hành vi sai | Dùng trường riêng cho hai mức. |
| Không xác định owner và mốc xem xét | Defect nằm trong backlog mà không có hành động | Gắn owner, target và review trigger. |

## 14. Checklist triage Severity và Priority

### Severity

- [ ] Hành vi sai và expected result đã được xác minh.
- [ ] Tác động tới chức năng và người dùng được mô tả.
- [ ] Rủi ro dữ liệu, tài chính, bảo mật và quyền riêng tư được xem xét.
- [ ] Phạm vi và điều kiện xảy ra được ghi nhận.
- [ ] Khả năng phục hồi và workaround được mô tả.
- [ ] Severity có rationale dựa trên bằng chứng.

### Priority

- [ ] Mức phơi nhiễm hiện tại được xác định.
- [ ] Release, deadline và cam kết được xem xét.
- [ ] Workaround có an toàn và khả dụng không?
- [ ] Rủi ro nếu trì hoãn được đánh giá.
- [ ] Phụ thuộc và công việc bị chặn được xác định.
- [ ] Priority có owner, target và rationale.

### Quyết định và theo dõi

- [ ] Severity và Priority được ghi thành hai trường riêng.
- [ ] Ma trận được dùng như hướng dẫn, không phải công thức máy móc.
- [ ] Ngoại lệ có lý do và người phê duyệt.
- [ ] Có biện pháp giảm thiểu nếu chưa sửa ngay.
- [ ] Có điều kiện xem xét lại khi bối cảnh thay đổi.
- [ ] Retest và regression scope được xác định.

## 15. Bài tập thực hành

### Tình huống 1 — Lỗi bảo mật nhưng tính năng chưa bật

Một endpoint quản trị có thể trả dữ liệu nhạy cảm cho vai trò VIEWER nếu được bật. Trong production, feature flag đang tắt và gateway policy chặn endpoint. Release bật tính năng dự kiến sau ba tuần.

**Yêu cầu:**

1. Đề xuất Severity.
2. Đề xuất Priority hiện tại.
3. Nêu bằng chứng cần xác minh trước khi giữ Priority thấp hơn mức khẩn cấp nhất.
4. Xác định điều kiện khiến Priority phải tăng.

**Gợi ý tự đối chiếu:** Severity có thể S1/S2 vì tác động khi endpoint bị truy cập trái phép là nghiêm trọng. Priority có thể P2 nếu việc tắt flag và gateway block được xác minh độc lập, không có đường truy cập khác và chưa có phơi nhiễm. Trước khi bật tính năng phải có fix và retest phân quyền. Nếu policy không chắc chắn, endpoint có thể truy cập hoặc release được đẩy sớm, Priority tăng lên P1.

### Tình huống 2 — Lỗi hiển thị trước sự kiện

Tên chương trình trên trang công khai bị sai một ký tự. Không ảnh hưởng giao dịch hoặc dữ liệu. Trang sẽ được trình chiếu trong buổi công bố ngày mai.

**Yêu cầu:** Đề xuất Severity, Priority và hành động.

**Gợi ý tự đối chiếu:** Severity thường S4 nếu chỉ là lỗi trình bày và không làm sai thông tin pháp lý/giá. Priority có thể P1/P2 do deadline công bố. Sửa và xác minh trên đúng build trước sự kiện.

### Tình huống 3 — Thanh toán trùng

Khi provider gửi lại callback cùng event ID, một số giao dịch tạo hai lần ghi nhận thanh toán. Lỗi đã tái hiện trên production ở một nhóm khách hàng.

**Yêu cầu:** Đề xuất Severity, Priority và các hành động giảm thiểu.

**Gợi ý tự đối chiếu:** Severity S1 hoặc S2 tùy phạm vi và mức thiệt hại; Priority thường P1 vì có rủi ro tài chính đang xảy ra. Cần ngăn tác động trùng, đối soát giao dịch, bảo toàn evidence, xử lý khẩn và kiểm tra idempotency/retry sau fix.

### Tình huống 4 — Báo cáo nội bộ sai định dạng ngày

Một báo cáo nội bộ hiển thị ngày theo MM/DD thay vì DD/MM. Dữ liệu lưu đúng, người dùng có thể đổi locale hoặc export CSV. Kỳ chốt báo cáo còn một tháng.

**Yêu cầu:** Đề xuất Severity, Priority và điều kiện xem xét lại.

**Gợi ý tự đối chiếu:** Severity S3/S4 tùy nguy cơ hiểu nhầm và người dùng. Priority có thể P3 nếu workaround đủ an toàn và deadline còn xa. Nâng Priority nếu báo cáo bắt đầu gửi ra khách hàng hoặc workaround không còn khả dụng.

### Tình huống 5 — Thực hành triage theo ma trận

Chọn một defect trong dự án hoặc tình huống giả định. Viết:

- Title mô tả hành vi quan sát.
- Expected và Actual.
- Severity cùng rationale.
- Priority cùng rationale.
- Mức phơi nhiễm và workaround.
- Owner, target release và review trigger.
- Retest và regression scope.

**Gợi ý tự đối chiếu:** Hai mức phải có căn cứ riêng. Nếu Severity và Priority cùng cao, nêu hậu quả và tính cấp thiết. Nếu khác nhau, nêu rõ bối cảnh khiến thứ tự xử lý không trùng với mức tác động. Người review phải có thể hiểu vì sao nhóm chọn mức đó mà không cần suy đoán.

## Ghi nhớ để áp dụng

Severity mô tả mức tác động của defect; Priority mô tả mức khẩn cấp và thứ tự xử lý. Hai mức thường có liên hệ nhưng không có quan hệ một-một. Một lỗi nghiêm trọng có thể được kiểm soát tạm thời và có kế hoạch trước khi phơi nhiễm; một lỗi tác động nhỏ vẫn có thể cần sửa gấp vì deadline hoặc cam kết.

Trong triage, hãy xác minh hành vi và bằng chứng trước, đánh giá hậu quả để chọn Severity, rồi xem xét phơi nhiễm, thời điểm, workaround và rủi ro trì hoãn để chọn Priority. Ghi rationale, owner, target và điều kiện xem xét lại. Mục tiêu là để nhóm hiểu cả mức độ nguy hiểm của lỗi lẫn việc cần hành động khi nào, dựa trên cùng một bức tranh rủi ro.
