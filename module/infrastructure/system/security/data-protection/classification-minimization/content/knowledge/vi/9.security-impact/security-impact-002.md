# Integrity impact

## 1. Tính toàn vẹn quan trọng như thế nào?

Một nền tảng học tập lưu kết quả kiểm tra, tiến độ, trạng thái hoàn thành khóa học và thông tin cấp chứng chỉ. Nếu một kẻ tấn công sửa điểm số, một lỗi đồng bộ ghi nhầm trạng thái `COMPLETED`, hoặc một pipeline phân tích tính sai số người học đủ điều kiện, dữ liệu có thể vẫn được **giữ bí mật** và hệ thống vẫn **hoạt động**, nhưng quyết định được tạo từ dữ liệu đã không còn đáng tin.

**Integrity impact (tác động đến tính toàn vẹn)** là hậu quả xảy ra khi dữ liệu, trạng thái hoặc kết quả xử lý bị sửa, thêm, xóa, thay thế, sắp xếp hay diễn giải sai so với quy tắc và nguồn tin cậy được xác định. Hậu quả có thể gồm cấp chứng chỉ sai, không ghi nhận kết quả học, tính hóa đơn sai, bỏ sót yêu cầu xóa hoặc đưa ra quyết định bất lợi cho cá nhân.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quản trị dữ liệu không chỉ nhằm tránh lộ thông tin. Việc **kiểm kê, phân loại, xác định mục đích, giảm dữ liệu thu thập, giới hạn chia sẻ, masking, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử** cũng phải duy trì dữ liệu **đúng, nhất quán và có thể kiểm chứng** khi cần. Tối thiểu hóa tốt sẽ giảm bề mặt dữ liệu cần bảo vệ, nhưng tối thiểu hóa thiếu cân nhắc có thể làm mất thông tin thiết yếu để xác minh tính đúng đắn.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tác động đến tính toàn vẹn với tác động đến tính bí mật và tính sẵn sàng.
2. Nhận diện các kiểu sai lệch: thao túng, lỗi nhập, ghi đè, xử lý lặp, mất sự kiện, lệch thời gian, sai phép tổng hợp và phục hồi dữ liệu cũ.
3. Đánh giá mức độ nghiêm trọng của integrity impact theo đối tượng, quyết định nghiệp vụ, phạm vi, khả năng phát hiện và phục hồi.
4. Chỉ ra cách classification và minimization ảnh hưởng đến độ tin cậy của các luồng dữ liệu và sản phẩm dẫn xuất.
5. Đặt kiểm soát tại các điểm nhập, ghi, biến đổi, truyền, chia sẻ, lưu, xóa và khôi phục.
6. Dùng constraint, transaction, versioning, idempotency, đối soát và audit để bảo vệ tính toàn vẹn theo ngữ cảnh.
7. Thiết kế ví dụ quản lý kết quả học tập, phát hiện sai lệch và khôi phục có bằng chứng.

## 2. Integrity trong bộ ba CIA

Trong an toàn thông tin, **CIA** thường dùng để phân biệt ba thuộc tính:

| Thuộc tính | Câu hỏi | Ví dụ sự cố |
| --- | --- | --- |
| **Confidentiality — tính bí mật** | Ai được phép biết dữ liệu? | Email học viên bị gửi cho người không có quyền |
| **Integrity — tính toàn vẹn** | Dữ liệu hoặc thao tác có bị sửa trái phép, sai lệch hoặc mất tính đúng đắn không? | Điểm số bị đổi từ 60 thành 90 hoặc bị gán nhầm người |
| **Availability — tính sẵn sàng** | Dữ liệu và dịch vụ có sẵn khi cần không? | Không thể truy cập kết quả học trong kỳ thi |

Một sự cố có thể ảnh hưởng nhiều thuộc tính. Ví dụ kẻ tấn công chiếm quyền tài khoản quản trị có thể vừa xem dữ liệu nhạy cảm, vừa sửa điểm, vừa làm gián đoạn dịch vụ. Khi phân tích cần tách từng loại hậu quả để chọn kiểm soát phù hợp.

**Tính toàn vẹn không chỉ có nghĩa “không ai sửa dữ liệu”.** Nhiều thao tác sửa là hoàn toàn hợp lệ, như học viên cập nhật tên hiển thị hoặc giảng viên sửa điểm sau phúc khảo. Điều cần bảo vệ là **tính đúng đắn của thao tác, chủ thể có quyền, quy tắc chuyển trạng thái, nguồn dữ liệu và bằng chứng thay đổi**.

### 2.1. Các chiều của tính toàn vẹn dữ liệu

| Chiều | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Accuracy — độ chính xác** | Giá trị có phản ánh đúng sự kiện hoặc nguồn có thẩm quyền? | Điểm 85 phải là kết quả chấm được xác nhận |
| **Completeness — tính đầy đủ** | Các bản ghi/sự kiện bắt buộc có bị thiếu? | Không bỏ sót bài nộp hợp lệ |
| **Consistency — tính nhất quán** | Các bảng và hệ thống liên quan có tuân thủ quy tắc chung? | Chứng chỉ không ghi “đã cấp” nếu điều kiện chưa đạt |
| **Validity — tính hợp lệ** | Giá trị có đúng kiểu, phạm vi và quy tắc nghiệp vụ? | Điểm trong khoảng 0–100 theo thang điểm đã định |
| **Authenticity/provenance — nguồn đáng tin** | Dữ liệu đến từ tác nhân, hệ thống và quá trình nào? | Sự kiện hoàn thành do dịch vụ học tập có quyền phát |
| **Timeliness — tính kịp thời** | Dữ liệu có đủ mới cho quyết định hiện tại? | Địa chỉ giao nhận phải là địa chỉ được xác nhận cho đơn mới nhất |
| **Traceability — khả năng truy vết** | Có thể giải thích ai thay đổi, vì sao và phiên bản trước/sau? | Phúc khảo điểm có ID quyết định, người phê duyệt và thời điểm |

Những chiều này liên quan nhau nhưng không thay thế nhau. Một giá trị có checksum hợp lệ vẫn có thể **sai về nghiệp vụ** nếu nguồn đã nhập sai; một bảng có toàn bộ bản ghi cũng có thể thiếu tính đúng đắn khi gán nhầm bản ghi cho người học.

### 2.2. Integrity kỹ thuật và integrity ngữ nghĩa

- **Integrity kỹ thuật:** dữ liệu không bị thay đổi ngoài dự kiến trong lưu trữ, truyền tải hoặc một phép biến đổi có quy tắc; ví dụ kiểm tra checksum, chữ ký số, ràng buộc database.
- **Integrity ngữ nghĩa/nghiệp vụ:** dữ liệu mang đúng ý nghĩa, áp dụng đúng quy tắc và thể hiện đúng trạng thái thực tế; ví dụ “hoàn thành khóa học” phải được tính theo tiêu chí đã duyệt.

Một chữ ký số hợp lệ chứng minh dữ liệu tương ứng với khóa ký và nội dung được ký chưa bị thay đổi theo cơ chế xác minh; **không chứng minh dữ liệu ban đầu là sự thật**. Tương tự, một giao dịch database thành công bảo đảm những thuộc tính nhất định của giao dịch, không bảo đảm logic cấp chứng chỉ không có lỗi.

## 3. Vì sao sai lệch dữ liệu dẫn tới tác động bảo mật?

Tác động phụ thuộc **dữ liệu được dùng để quyết định điều gì**, ai chịu hậu quả và liệu sai lệch có lan sang hệ thống khác không.

### 3.1. Tình huống theo tài sản

| Dữ liệu/tài sản | Sai lệch minh họa | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Điểm kiểm tra | Sửa điểm trái phép hoặc gán nhầm bài | Cấp chứng chỉ sai; bất công đối với người học |
| Trạng thái thanh toán | Đánh dấu đã trả khi chưa trả hoặc ngược lại | Giao hàng sai, từ chối quyền lợi, đối soát tài chính sai |
| Thuộc tính phân quyền | Sửa role, nhóm hoặc tenant ID | Mở quyền truy cập trái phép, có thể tiếp tục gây lộ dữ liệu |
| Nhãn phân loại | Đổi `RESTRICTED` thành `PUBLIC` không có căn cứ | Kiểm soát chia sẻ suy yếu, tăng nguy cơ lộ dữ liệu |
| Cấu hình retention | Tăng thời hạn hoặc sai điểm tính hạn | Lưu quá lâu hoặc xóa trước khi hết nghĩa vụ |
| Lịch sử yêu cầu xóa | Ghi nhầm “đã hoàn tất” khi bản sao chưa xử lý | Không đáp ứng đúng yêu cầu, khó chứng minh và khắc phục |
| Địa chỉ giao hàng | Sửa đích nhận ngoài ý muốn | Giao nhầm, thất lạc hoặc tiết lộ thông tin |
| Bảng analytics | Đếm trùng hoặc mất sự kiện | Quyết định sản phẩm và phân bổ nguồn lực sai |
| Log/audit | Xóa hoặc sửa dấu vết truy cập | Khó điều tra và quy trách nhiệm |
| Backup | Bản sao hỏng hoặc chứa trạng thái cũ | Phục hồi sai, tái xuất hiện dữ liệu đã hết hạn |

Một lỗi integrity nhỏ ở một màn hình có thể thành tác động lớn nếu hệ thống downstream coi dữ liệu đó là nguồn đáng tin và tự động hành động. **Data lineage** và **data flow inventory** giúp thấy sự lan truyền này.

### 3.2. Đánh giá mức tác động theo ngữ cảnh

Không có một mức độ cố định cho mọi trường dữ liệu. Ví dụ:

- Sai tên hiển thị ở diễn đàn có thể chỉ gây bất tiện trong một bối cảnh.
- Sai tên pháp lý trên chứng chỉ hoặc hồ sơ thanh toán có thể ảnh hưởng quyền lợi và đối soát.
- Sai nhãn phân loại của dữ liệu giấy tờ định danh có thể gây tác động bảo mật nghiêm trọng vì làm vô hiệu một phần kiểm soát.

Có thể dùng khung câu hỏi sau, không coi là công thức chấm điểm bắt buộc:

1. **Quyết định nào dựa vào dữ liệu?** Hiển thị, giao dịch, cấp quyền, chứng chỉ hay báo cáo?
2. **Sai lệch có thể gây hại gì?** Tổn thất tài chính, mất quyền lợi, xâm phạm riêng tư, vi phạm nghĩa vụ, mất khả năng điều tra?
3. **Phạm vi là bao nhiêu?** Một bản ghi, một tenant, nhiều hệ thống hay toàn bộ dữ liệu lịch sử?
4. **Thời gian tồn tại và phát hiện?** Sai lệch được phát hiện ngay hay sau nhiều tháng?
5. **Có thể khôi phục đúng không?** Có nguồn gốc có thẩm quyền, bản lịch sử tin cậy và quy trình sửa?
6. **Có lan truyền không?** Những bảng dẫn xuất, event, cache, báo cáo và bên thứ ba nào đã dùng dữ liệu sai?

Đây là cơ sở đánh giá tác động; **khả năng xảy ra** là chiều khác dùng trong phân tích rủi ro tổng thể. Đừng gộp “ít có khả năng” với “hậu quả thấp”.

## 4. Phân loại dữ liệu theo tác động tính toàn vẹn

### 4.1. Không đồng nhất mức bí mật với mức integrity

Một hệ thống phân loại dữ liệu có thể dùng nhãn tổng hợp như `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. Tuy nhiên, các nhãn đó không luôn phản ánh hết nhu cầu bảo vệ integrity.

Ví dụ, bảng giá niêm yết **công khai** có thể không nhạy cảm về confidentiality nhưng cần integrity cao: nếu bị sửa thành giá thấp ngoài ý muốn, hệ thống có thể nhận đơn sai. Ngược lại, bản nháp riêng tư ít ảnh hưởng đến quyết định nghiệp vụ có thể cần confidentiality cao nhưng integrity impact thấp hơn.

Vì vậy, ngoài nhãn độ nhạy cảm, tổ chức có thể ghi các thuộc tính tác động riêng cho **C/I/A** hoặc các nhóm hậu quả tương đương.

| Tài sản minh họa | Confidentiality | Integrity | Lý do |
| --- | --- | --- | --- |
| Bảng giá công khai | Có thể thấp | Có thể cao | Sai giá ảnh hưởng giao dịch |
| Nội dung hướng dẫn công khai | Thấp nếu vốn được công bố | Trung bình hoặc cao tùy vai trò | Sai nội dung có thể dẫn tới thao tác sai |
| Hồ sơ xác minh danh tính | Cao | Cao | Lộ hoặc bị sửa đều có hậu quả |
| Quy tắc cấp quyền và nhãn dữ liệu | Phụ thuộc nội dung | Rất cao trong hệ thống có quyền nhạy cảm | Thay đổi sai tạo truy cập vượt phạm vi |
| Điểm kiểm tra | Có dữ liệu cá nhân | Cao nếu dùng để xét chứng chỉ | Sai điểm ảnh hưởng quyền lợi |
| Mã lỗi kỹ thuật chung | Có thể thấp | Trung bình tùy vận hành | Sai chỉ số che giấu sự cố |

Các mức chỉ là ví dụ để **luyện phương pháp**, không phải ma trận phân loại chính thức. Doanh nghiệp phải xác định tiêu chí và ngưỡng dựa trên chức năng và nghĩa vụ thực tế.

### 4.2. Phân loại và lineage của dữ liệu dẫn xuất

Giả sử bảng `course_completion_report` được tạo từ dữ liệu học tập. Cột `completed_learners` có thể không chứa email, nhưng nếu pipeline đếm trùng hoặc lọc sai, báo cáo vẫn có integrity impact đáng kể.

Tại mỗi phép biến đổi, cần xem:

- Nguồn đầu vào có đáng tin và đúng phiên bản không?
- Phép lọc, join, mapping, timezone, loại trừ dữ liệu test có được kiểm chứng?
- Output được dùng cho quyết định hay chỉ quan sát?
- Có thể phát hiện input hỏng, thiếu sự kiện hoặc chạy lại không?
- Nhãn phân loại và thuộc tính integrity có được đánh giá lại khi dữ liệu được tổng hợp hoặc ghép nối?

Không nên tự hạ mức integrity impact khi dữ liệu đã được tổng hợp, băm hoặc masking. **Độ nhạy cảm do lộ dữ liệu** và **tác động do dữ liệu sai** là hai phép đánh giá khác nhau.

## 5. Các nguồn gây sai lệch tính toàn vẹn

### 5.1. Thao tác cố ý trái phép

- Tài khoản bị chiếm quyền sửa hồ sơ hoặc trạng thái giao dịch.
- API thiếu kiểm soát authorization cho phép sửa bản ghi người dùng khác.
- Người nội bộ có quyền quá rộng chỉnh dữ liệu hoặc xóa dấu vết.
- Pipeline hoặc khóa dịch vụ bị lạm dụng để phát sự kiện giả, thay kết quả.
- Cấu hình nhãn, quyền hoặc retention bị sửa nhằm che giấu hành vi.

Biện pháp cốt lõi là xác định **chủ thể có quyền thực hiện thao tác nào trên tài nguyên nào, trong ngữ cảnh nào**, áp kiểm soát tại backend, lưu bằng chứng và tách nhiệm vụ cho thay đổi nhạy cảm. Không tin một `learnerId` hoặc `isAdmin` do client tự cung cấp.

### 5.2. Sai lệch vô ý

- Form nhập thiếu validation; dữ liệu không được chuẩn hóa nhất quán.
- Ghi đè do hai người sửa đồng thời, không kiểm tra version.
- Job retry làm tạo bản ghi trùng hoặc thanh toán hai lần.
- Mất event khi service cập nhật database nhưng publish message thất bại.
- Dữ liệu đến không theo thứ tự; bản cập nhật cũ ghi đè trạng thái mới.
- Pipeline dùng timezone, cách làm tròn hoặc định nghĩa nghiệp vụ không nhất quán.
- Xóa nhầm dữ liệu trước thời hạn; restore từ snapshot đưa dữ liệu cũ trở lại.
- Masking hoặc ETL thay giá trị mà không theo quy tắc rõ ràng, làm mất khả năng đối soát.

Trong các tình huống này, không nhất thiết có kẻ tấn công nhưng **hậu quả đối với integrity** vẫn có thể nghiêm trọng.

### 5.3. Nguồn bên ngoài và dữ liệu dẫn xuất

Dữ liệu nhận từ đối tác, webhook hoặc tệp nhập batch có thể không đầy đủ, bị phát lại hoặc thay đổi schema. Tập dữ liệu huấn luyện hoặc tập đánh giá có thể bị thêm bản ghi sai, thiếu trường hoặc không phản ánh đúng phân bố mong đợi.

Một “hợp đồng dữ liệu” tốt mô tả schema, nguồn, quyền gửi, version, định nghĩa giá trị, idempotency key, thời gian hiệu lực và cách xử lý bản ghi lỗi. Mỗi consumer cần biết **đang tin vào loại bằng chứng nào**, chứ không chỉ “message nhận được qua HTTPS”.

## 6. Tác động của tối thiểu hóa dữ liệu đến integrity

Tối thiểu hóa là một nguyên tắc giảm rủi ro quan trọng, nhưng **không được cắt những dữ liệu thiết yếu để xác minh tính đúng đắn**.

### 6.1. Khi minimization giúp nâng integrity

- Ít trường nhập hơn giúp giảm lỗi biểu mẫu và giảm dữ liệu cũ không còn chính xác.
- Ít bản sao hơn giảm nguy cơ nhiều hệ thống giữ các phiên bản mâu thuẫn.
- Giới hạn consumer giúp có ít nơi có thể sửa hoặc tái phát dữ liệu sai.
- Xóa dữ liệu hết mục đích giảm khả năng dùng nhầm dữ liệu lịch sử.
- Thu đúng lúc giúp nhận giá trị mới hơn, như địa chỉ giao hàng ngay trước khi đặt hàng.
- Chỉ chuyển kết quả cần thiết giúp downstream không vô tình dùng trường không liên quan.

Ví dụ, nếu báo cáo số hoàn thành chỉ nhận các chỉ số tổng hợp được tính tại nguồn, nó không cần thêm một bản sao nguyên hồ sơ người học. Điều này vừa giảm lượng PII trong hệ phân tích, vừa giảm nguy cơ consumer tự xử lý các trường ngoài mục đích.

### 6.2. Khi giảm quá mức có thể làm sai dữ liệu

| Mục đích | Dữ liệu có thể bỏ | Dữ liệu/bằng chứng có thể vẫn cần |
| --- | --- | --- |
| Giao sách | Ngày sinh, nghề nghiệp không liên quan | Địa chỉ nhận hợp lệ, định danh đơn, trạng thái giao |
| Xác minh tuổi | Có thể không giữ ngày sinh đầy đủ nếu được phép và có giải pháp thay thế | Kết quả xác minh, ngữ cảnh và bằng chứng tối thiểu theo nghĩa vụ |
| Đếm người hoàn thành duy nhất | Không gửi email sang dashboard | Nguồn có thể cần mã người học để khử trùng lặp trước khi tổng hợp |
| Điều tra lỗi giao dịch | Không ghi toàn bộ request chứa bí mật | Request ID, event ID, trạng thái, thời gian và mã lỗi đủ đối soát |
| Khôi phục dữ liệu | Không giữ mọi snapshot vô hạn | Bản phục hồi còn tin cậy trong thời hạn đã xác định |
| Chứng chỉ | Không cần toàn bộ clickstream | Bằng chứng hoàn thành theo tiêu chí và quyết định cấp chứng chỉ |

Vì vậy, đặt đồng thời hai câu hỏi:

1. **Dữ liệu này có thật sự cần để thực hiện mục đích hoặc kiểm chứng kết quả không?**
2. **Có cách ít nhạy cảm hoặc ít chi tiết hơn mà vẫn kiểm chứng được không?**

Một số trường chỉ cần tại **vùng xử lý nguồn** để tính toán, trong khi đích nhận chỉ cần kết quả cuối. Không phải mọi trường có ảnh hưởng phép tính đều phải lưu ở mọi bản sao dẫn xuất.

### 6.3. Masking và tính chính xác

Masking cần đúng ngữ cảnh. Ví dụ, hiển thị `******1234` có thể giúp người dùng nhận ra số điện thoại đã đăng ký, nhưng không đủ để dùng làm khóa định danh duy nhất vì nhiều số cùng có bốn chữ số cuối.

Một số nhầm lẫn:

- Dùng giá trị đã che để so sánh bằng toàn bộ số → đối sánh sai.
- Ghi đè dữ liệu nguồn bằng placeholder `REDACTED` rồi làm hỏng quy trình có căn cứ cần giá trị gốc.
- Băm không có thiết kế phù hợp rồi giả định có thể kiểm tra mọi trường hợp trùng lặp.
- Ẩn bớt metadata cần cho việc giải thích phép tính khiến số liệu không thể đối soát.

Tốt hơn nên tách **dữ liệu nguồn được bảo vệ** với **phép chiếu đã giảm cho người nhận**, định nghĩa rõ dữ liệu nào là giá trị có thẩm quyền và khi nào có thể xử lý dữ liệu thô.

## 7. Kiến trúc bảo vệ integrity theo vòng đời dữ liệu

### 7.1. Sơ đồ điểm kiểm soát

```mermaid
flowchart LR
    U["Người dùng / nguồn ngoài"] --> V["API: xác thực, ủy quyền,<br/>validation, chống replay"]
    V --> S["Service: quy tắc nghiệp vụ,<br/>idempotency, transition"]
    S --> DB[("DB: constraint,<br/>transaction, version")]
    DB --> O[("Outbox / event")]
    O --> C["Consumer: xác thực nguồn,<br/>dedup, kiểm tra thứ tự"]
    C --> R[("Read model / báo cáo")]
    DB --> B[("Backup có kiểm chứng")]
    S --> A[("Audit được bảo vệ")]
    C --> A
    R --> Q["Đối soát / giám sát chất lượng"]
    Q --> FIX["Điều tra, sửa dữ liệu<br/>theo quy trình"]
```

Sơ đồ này là mô hình khái niệm, không yêu cầu mọi hệ thống phải dùng outbox hay CQRS. Mục tiêu là **mỗi ranh giới nơi dữ liệu có thể thay đổi đều có kiểm soát tương ứng**: nguồn hợp lệ, thao tác đúng quyền, phép biến đổi đúng quy tắc, đủ bằng chứng để phát hiện và sửa sai.

### 7.2. Tại điểm thu thập

- **Validation kiểu và định dạng:** kiểm tra kiểu số, độ dài, phạm vi và cấu trúc trường.
- **Validation ngữ nghĩa:** chỉ cho phép các chuyển trạng thái nghiệp vụ phù hợp.
- **Kiểm tra danh tính và quyền:** người gọi có được tạo/sửa bản ghi này không?
- **Kiểm tra nguồn:** webhook hoặc dữ liệu đối tác có bằng chứng xác thực và chống phát lại thích hợp?
- **Kiểm tra dữ liệu cũ:** không nhận giá trị từ request/phiên đã lỗi thời làm ghi đè trạng thái mới.
- **Giới hạn dữ liệu thu:** tránh nhận/ghi những trường không thuộc API contract.

Ràng buộc `@NotNull` hoặc kiểm tra format chỉ là lớp đầu. Một email đúng định dạng chưa chứng minh người đó sở hữu hộp thư; một điểm `95` đúng phạm vi chưa chứng minh học viên thực sự đạt điểm đó.

### 7.3. Tại nơi lưu

Sử dụng những kiểm soát phù hợp:

- Primary/foreign key, unique constraint, check constraint để giữ những bất biến có thể biểu diễn bằng database.
- Transaction cho các thay đổi phải cùng thành công hoặc cùng thất bại.
- Optimistic locking, version hoặc cơ chế tuần tự hóa phù hợp để tránh ghi đè đồng thời.
- Quyền ghi tối thiểu; phân quyền thay đổi các trạng thái nhạy cảm.
- Lưu lịch sử hoặc audit phù hợp để có thể truy vết thay đổi và sự kiện phê duyệt.
- Kiểm tra tính nhất quán của replication, migration, backup và restore theo mức quan trọng.

Không dùng một `CHECK` constraint để thay mọi quy tắc nghiệp vụ phụ thuộc dữ liệu của nhiều bảng, trạng thái ngoài hệ thống hoặc người phê duyệt.

### 7.4. Khi truyền và xử lý sự kiện

Rủi ro thường gặp là **sự kiện gửi lặp, mất, không theo thứ tự hoặc không đúng nguồn**. Cần xem:

- Event ID ổn định và cơ chế idempotency/deduplication tại consumer.
- Quy tắc xử lý phiên bản và thứ tự theo entity/aggregate khi có yêu cầu.
- Schema version và hợp đồng dữ liệu cho producer–consumer.
- Outbox hoặc thiết kế nhất quán khác khi cập nhật DB và phát event.
- Retry/DLQ có quyền và retention, cùng cơ chế đối soát dữ liệu còn tồn đọng.
- Xác thực và bảo vệ integrity trên đường truyền; không chỉ tin trường “sender” trong payload.

**At-least-once delivery** có thể dẫn đến nhận trùng. Không nên mặc định mỗi message chỉ được xử lý một lần nếu kiến trúc chưa bảo đảm được điều đó; logic nghiệp vụ phải nhận biết và xử lý lặp phù hợp.

### 7.5. Tại kho dữ liệu dẫn xuất

Chú ý dữ liệu sai có thể lan rất nhanh qua pipeline:

```mermaid
flowchart TD
    A[("enrollments<br/>dữ liệu nguồn")]
    B["Lọc trạng thái hợp lệ"]
    C["Khử trùng lặp learner_id"]
    D["Nhóm theo khóa và tháng"]
    E[("monthly_completion_metrics")]
    F["Dashboard / chứng chỉ"]
    A --> B --> C --> D --> E --> F
    B -.-> CHECK1["Kiểm tra định nghĩa trạng thái"]
    C -.-> CHECK2["Kiểm tra khóa dedup"]
    D -.-> CHECK3["Kiểm tra múi giờ & cửa sổ"]
    E -.-> CHECK4["Đối soát số liệu nguồn–đích"]
```

Ở mỗi bước cần ghi nguồn, định nghĩa phép tính, version và kết quả kiểm tra. Một pipeline tạo ra output “đúng schema” vẫn có thể sai nếu điều kiện lọc hoặc thời điểm chốt dữ liệu không được thống nhất.

## 8. Một số kỹ thuật bảo vệ tính toàn vẹn

### 8.1. Constraint và transaction trong SQL

Ví dụ bảng kết quả có các bất biến cơ bản:

```sql
CREATE TABLE assessment_results (
    result_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    assessment_id BIGINT NOT NULL,
    score INTEGER NOT NULL,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT score_range CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT valid_status CHECK (
        status IN ('DRAFT', 'SUBMITTED', 'APPROVED')
    ),
    CONSTRAINT unique_submission UNIQUE (learner_id, assessment_id)
);
```

Các ràng buộc phụ thuộc thiết kế thật: có hệ thống cho phép nhiều lần thi hoặc thang điểm khác 100, khi đó unique constraint và `score_range` phải thay đổi. Không lấy SQL minh họa làm schema chuẩn cho mọi kỳ thi.

Transaction có thể bảo đảm thay đổi kết quả và cập nhật trạng thái liên quan được ghi nhất quán trong một cơ sở dữ liệu. Nhưng nếu cần gửi email hoặc event ra ngoài DB, phải thiết kế riêng sự nhất quán liên hệ giữa DB và hệ thống ngoài.

### 8.2. Optimistic locking để chống ghi đè

Giả sử hai người cùng mở kết quả phiên bản 7. Người thứ nhất sửa điểm, người thứ hai dùng màn hình cũ để cập nhật. Nếu không kiểm tra version, thao tác thứ hai có thể ghi đè thay đổi hợp lệ.

Pseudocode SQL:

```sql
UPDATE assessment_results
SET score = :new_score,
    version = version + 1
WHERE result_id = :id
  AND version = :expected_version;
```

Nếu số hàng được cập nhật bằng 0, cần xác định bản ghi không tồn tại, người gọi thiếu quyền hay version đã thay đổi trước khi trả lỗi phù hợp; **không tự retry với version mới** mà bỏ qua kiểm tra ý định của người dùng.

Ví dụ với JPA:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class AssessmentResult {
    @Id
    private Long id;

    private Integer score;

    @Version
    private Long version;
}
```

`@Version` hỗ trợ phát hiện xung đột cập nhật trong cách làm việc phù hợp với JPA, nhưng không thay thế kiểm tra authorization, state transition, validation và xử lý ngoại lệ transaction. Đặc biệt với bulk update hoặc câu SQL tùy biến, cần bảo đảm cơ chế version thực sự được áp dụng.

### 8.3. State machine cho thay đổi nhạy cảm

Ví dụ quy trình điểm:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: nộp kết quả
    SUBMITTED --> APPROVED: người có thẩm quyền duyệt
    SUBMITTED --> DRAFT: trả lại để sửa
    APPROVED --> CORRECTION_PENDING: yêu cầu phúc khảo
    CORRECTION_PENDING --> APPROVED: phê duyệt bản điều chỉnh
```

Không cho phép cập nhật trực tiếp `APPROVED → DRAFT` chỉ bằng một câu lệnh từ người không có quyền. Mỗi transition phải ghi ai yêu cầu, căn cứ nghiệp vụ, phiên bản và kết quả phê duyệt. Nếu chức năng có kiểm tra độc lập hoặc chữ ký điện tử, áp các yêu cầu cụ thể theo chính sách.

### 8.4. Idempotency và xử lý lặp

Nếu service nhận cùng một sự kiện “hoàn thành bài” hai lần, bộ đếm không nên tự tăng hai lần khi mục đích là đếm người hoàn thành duy nhất.

Ví dụ logic khái niệm:

```text
handle(event):
    verifySourceAndSchema(event)
    beginTransaction()
    if processedEventStore.contains(event.id):
        commit()
        return ALREADY_PROCESSED

    validateBusinessTransition(event)
    updateProgressOnce(event.learnerId, event.lessonId)
    processedEventStore.insert(event.id)
    commit()
    return ACCEPTED
```

Trong triển khai thực tế, kiểm tra và ghi dấu idempotency phải bảo đảm an toàn với cạnh tranh đồng thời (ví dụ unique constraint/transaction) và có chính sách retention phù hợp. Event ID cũng phải có phạm vi duy nhất theo hợp đồng; không tin một ID tùy ý có thể bị thao túng từ nguồn không đáng tin.

### 8.5. Hash, MAC, chữ ký số và kiểm tra tính toàn vẹn

| Cơ chế | Có thể giúp gì? | Không chứng minh được điều gì? |
| --- | --- | --- |
| **Checksum/hash** | Phát hiện file/payload khác với giá trị tham chiếu tin cậy | Không tự xác thực nguồn; kẻ sửa được cả file lẫn hash có thể qua mặt |
| **HMAC/MAC** | Kiểm tra integrity và tính xác thực theo khóa bí mật chia sẻ | Không chứng minh riêng rẽ người gửi nào trong nhóm cùng dùng khóa |
| **Chữ ký số** | Xác minh nội dung được ký bằng khóa tương ứng và không bị đổi sau khi ký, nếu quản lý khóa đúng | Không bảo đảm thông tin ban đầu đúng về nghiệp vụ |
| **TLS** | Bảo vệ truyền tải giữa các đầu cuối được xác thực theo cấu hình đúng | Không giải quyết việc đầu cuối gửi giá trị sai hoặc consumer xử lý sai |
| **Audit có bảo vệ** | Phát hiện/truy vết thay đổi và hỗ trợ điều tra | Không mặc nhiên ngăn thao tác sai hoặc phục hồi dữ liệu |

Ví dụ khi chuyển một bản sao lưu ra kho ngoài, có thể kiểm tra hash với **giá trị tham chiếu được lưu và bảo vệ độc lập**. Đối với webhook, xác minh chữ ký/HMAC theo quy tắc chính thức của nhà cung cấp nếu có, kết hợp kiểm tra thời gian, chống phát lại và nguồn. Không tự thiết kế thuật toán mật mã.

## 9. Integrity và dữ liệu metadata bảo mật

Không chỉ dữ liệu nghiệp vụ mới có integrity impact. **Metadata điều khiển cách hệ thống bảo vệ dữ liệu** đôi khi có mức tác động cao hơn.

### 9.1. Nhãn phân loại

Nếu dữ liệu xác minh danh tính được gắn nhãn `RESTRICTED` nhưng một job đồng bộ tự đổi thành `INTERNAL`, việc phân quyền downstream có thể cho phép người không phù hợp xem dữ liệu. Sự thay đổi nhãn là một **integrity event** cần kiểm soát.

Biện pháp:

- Nhãn hoặc tag được gắn tại nguồn có owner.
- Khi sao chép, kế thừa kiểm soát phù hợp; phép biến đổi cần đánh giá lại rủi ro.
- Hạ nhãn phải có quy trình phê duyệt và bằng chứng, không để consumer tự chọn.
- Audit thay đổi phân loại, phát hiện trường nhạy cảm thiếu nhãn.

### 9.2. Mục đích xử lý và scope chia sẻ

Nếu một bản ghi `purpose_id` bị đổi từ `account_verification` thành `marketing` chỉ để cho một pipeline mới đọc dữ liệu, mục đích đã bị thao túng. Purpose registry và hợp đồng dữ liệu cần có quản lý phiên bản, owner, phê duyệt và kiểm tra phát hành.

Một quyết định “đã được phép chia sẻ” không nên là trường boolean do client hoặc worker thiếu thẩm quyền tự ghi. Quyền truy cập phải được thực thi bởi điểm chính sách tin cậy và kiểm tra theo tài nguyên, thao tác, danh tính, mục đích và bối cảnh.

### 9.3. Retention và trạng thái xóa

Sai lệch integrity ở chính sách xóa có thể dẫn đến hai chiều hại:

- **Xóa quá sớm:** mất dữ liệu còn cần cho nghĩa vụ hoặc chức năng hợp lệ.
- **Xóa quá muộn/ghi sai hoàn tất:** giữ dữ liệu ngoài mục đích hoặc tạo tuyên bố sai về việc đã xử lý yêu cầu.

Với yêu cầu xóa hợp lệ, cần liên kết dữ liệu nguồn, bản sao, cache, index, log, backup và bên nhận theo inventory/lineage. Trạng thái `COMPLETED` phải có nghĩa rõ: hệ thống nào đã xử lý xong, bản nào còn theo ngoại lệ, và có chứng cứ nào hỗ trợ. Không dùng việc đổi trạng thái ở bảng yêu cầu làm bằng chứng duy nhất rằng mọi bản sao đã biến mất.

## 10. Bảo vệ log và audit trước tác động integrity

### 10.1. Log có thể vừa là chứng cứ vừa là nguồn dữ liệu nhạy cảm

Log giúp xác định thao tác nào đã sửa bản ghi, nhưng nếu log chứa toàn bộ request, password, token, nội dung hồ sơ, nó tạo thêm nguy cơ lộ thông tin.

Ví dụ không nên:

```java
// Không log toàn bộ đối tượng; có thể chứa dữ liệu cá nhân và bí mật.
log.info("Updated assessment result: {}", request);
```

Thay bằng sự kiện có schema:

```java
log.info(
    "assessment_change resultId={} requestId={} actorId={} action={} outcome={}",
    resultId,
    requestId,
    actorId,
    "APPROVE_CORRECTION",
    outcome
);
```

Các định danh như `actorId` hoặc `resultId` vẫn cần được xem xét theo phạm vi bảo vệ và có thể là dữ liệu cá nhân khi liên kết được với người dùng. Audit nên chứa metadata đủ cho điều tra (ai, hành động, tài nguyên, thời điểm, kết quả, phiên bản, tham chiếu quyết định), nhưng **không giữ nội dung thô nếu không cần**.

### 10.2. Bảo đảm integrity của chính audit

- Hạn chế quyền sửa/xóa log; phân tách tài khoản ứng dụng và tài khoản quản trị log.
- Chuyển sự kiện quan trọng tới vùng ghi nhận được kiểm soát độc lập hoặc cơ chế khó sửa theo kiến trúc.
- Đồng bộ thời gian theo chính sách; ghi nguồn và correlation ID để đối chiếu.
- Cảnh báo khi thiếu sự kiện hoặc luồng log đột ngột dừng.
- Có retention đủ cho mục đích điều tra nhưng không lưu vô hạn vì “just in case”.
- Kiểm thử việc tái hiện lịch sử từ sự kiện và backup, không chỉ dựa vào thông tin hiển thị UI.

Các cơ chế append-only hoặc tamper-evident giúp tăng khả năng phát hiện sửa đổi, nhưng vẫn phải quản lý quyền cấp cao, khóa, xóa theo chính sách và khả năng giám sát mất sự kiện.

## 11. Backup, restore và tính toàn vẹn dữ liệu

### 11.1. Một bản backup “có file” chưa phải là bản backup tin cậy

Có ít nhất bốn câu hỏi:

1. Có thể đọc và giải mã bản sao theo quy trình đã ủy quyền không?
2. File/đối tượng có còn nguyên vẹn so với thời điểm tạo không?
3. Dữ liệu bên trong có nhất quán giữa bảng, transaction và hệ thống liên quan không?
4. Bản phục hồi có phản ánh đúng **trạng thái cần phục hồi**, bao gồm thay đổi quyền, nhãn, retention và yêu cầu xóa đã phát sinh sau snapshot không?

**Hash khớp không đủ** để trả lời câu 3 và 4: nó chỉ giúp xác nhận nội dung so với mốc tham chiếu tin cậy.

### 11.2. Rủi ro tái xuất hiện dữ liệu sau phục hồi

Ví dụ một yêu cầu xóa đã được thực hiện tại database chính hôm nay, nhưng backup từ tuần trước còn dữ liệu. Khi restore để khắc phục sự cố, trạng thái cũ có thể tái xuất hiện.

Quy trình phục hồi cần có cơ chế đối chiếu các thay đổi **sau thời điểm snapshot**, gồm yêu cầu xóa/hạn chế xử lý, cập nhật phân quyền, sửa dữ liệu sai, sự kiện thu hồi token và chính sách retention. Điều này không có nghĩa mọi backup đều có thể xóa từng bản ghi ngay; cần quản lý hạn backup, quyền truy cập và cách đưa dữ liệu phục hồi về trạng thái phù hợp trước khi dùng lại.

### 11.3. Thử khôi phục là một phần kiểm chứng

Nên có các kiểm tra phù hợp mức quan trọng:

- Verify checksum/chữ ký theo cơ chế đã thiết kế.
- Khôi phục thử trong môi trường được kiểm soát; kiểm tra ràng buộc, số bản ghi và tính nhất quán.
- Đối chiếu các bất biến nghiệp vụ, không chỉ xem database có mở được.
- Kiểm tra việc áp lại thay đổi sau snapshot hoặc cơ chế replay/đối soát.
- Xác minh rằng dữ liệu test/restore được bảo vệ và xóa theo vòng đời.

Không thực hiện thử restore chứa dữ liệu sản xuất nhạy cảm vào môi trường kém bảo vệ nếu không có đánh giá và kiểm soát phù hợp. Dữ liệu tổng hợp và bộ kiểm thử chuyên biệt có thể hỗ trợ nhiều mục tiêu integrity mà không cần bản copy production.

## 12. Tình huống thực hành: chứng chỉ bị cấp sai do event trùng

### 12.1. Bối cảnh

Nền tảng học tập có các thành phần:

- `learning-service` cập nhật kết quả bài học.
- `progress-db` lưu tiến độ của từng học viên.
- `event-bus` truyền sự kiện `lesson_completed`.
- `certificate-service` tính điều kiện hoàn thành khóa.
- `analytics` tính số người hoàn thành.
- `audit-service` nhận sự kiện thay đổi.

Một ngày, hệ thống retry hàng đợi sau lỗi mạng. Một số `lesson_completed` được gửi và xử lý hai lần. Consumer analytics tăng bộ đếm hai lần; certificate-service cũng xử lý lặp và cấp chứng chỉ khi một học viên chưa đủ điều kiện theo chính sách.

### 12.2. Phân tích tính toàn vẹn

| Thành phần | Điều gì có thể sai? | Hậu quả | Điểm kiểm soát cần kiểm tra |
| --- | --- | --- | --- |
| Learning service | Gửi sự kiện khi transaction chưa commit | Event không tương ứng trạng thái nguồn | Thiết kế nhất quán DB–event |
| Event bus | Gửi ít nhất một lần; có replay | Consumer nhận trùng | Event ID, retention, hợp đồng giao nhận |
| Certificate consumer | Tăng tiến độ khi thấy event trùng | Cấp sai chứng chỉ | Idempotency, điều kiện cấp, kiểm tra bản ghi nguồn |
| Analytics consumer | Đếm lượt thay vì đếm người | Báo cáo tăng sai | Định nghĩa metric, dedup, đối soát |
| Audit | Bỏ mất ID sự kiện hoặc không ghi quyết định cấp | Khó giải thích nguyên nhân | Event/decision audit đủ và có kiểm soát |
| Backup/restore | Khôi phục về trước khi sửa trạng thái | Sai lệch xuất hiện lại | Replay/đối soát sau khôi phục |

Mấu chốt là phân biệt **nhận event** với **phát sinh một kết quả nghiệp vụ mới**. Một message lặp không đồng nghĩa một học viên vừa hoàn thành thêm lần nữa.

### 12.3. Đặt kiểm soát theo từng bước

**Bước 1 — Xác định nguồn sự thật.** Quy định progress DB và quy tắc chứng chỉ nào là nguồn có thẩm quyền; trạng thái “đủ điều kiện” phải dựa trên các bằng chứng hoàn thành cần thiết, không chỉ số lần nhận event.

**Bước 2 — Định nghĩa idempotency.** Mỗi sự kiện có ID tin cậy; consumer ghi nhận những ID đã xử lý theo transaction hoặc cơ chế tương đương chống cạnh tranh đồng thời.

**Bước 3 — Bảo vệ state transition.** Không cấp chứng chỉ nếu điều kiện chưa được xác minh; chuyển trạng thái chỉ qua service được ủy quyền, có version và audit.

**Bước 4 — Đối soát.** So sánh các chứng chỉ đã cấp với tập học viên đủ điều kiện ở nguồn theo kỳ, phiên bản tiêu chí và dữ liệu thời điểm có liên quan.

**Bước 5 — Giới hạn dữ liệu chia sẻ.** Certificate service có thể cần `learner_id` và bằng chứng tiến độ; analytics có thể chỉ cần chỉ số tổng hợp. Không gửi email, địa chỉ hoặc dữ liệu xác minh thừa vào mọi event.

**Bước 6 — Khắc phục sai lệch.** Xác định chứng chỉ sai, tạm dừng tác động mới nếu cần, đánh giá người chịu ảnh hưởng, thực hiện điều chỉnh theo quy trình nghiệp vụ và lưu bằng chứng. Không âm thầm xóa lịch sử để che việc cấp sai.

**Bước 7 — Kiểm tra đường tồn dư.** Event cũ trong DLQ, snapshot, cache và bảng dẫn xuất có thể tiếp tục tạo sai lệch nếu được replay; cần kiểm soát version và đối soát sau sửa.

### 12.4. Phân tích theo classification và minimization

| Câu hỏi | Quyết định đề xuất |
| --- | --- |
| Có cần giữ toàn bộ payload ban đầu trong mọi consumer? | Không; chọn trường theo mục đích từng consumer |
| Có thể bỏ `learner_id` khỏi mọi nơi? | Không nếu nguồn/consumer có nhiệm vụ xác minh hoặc khử trùng lặp theo cá nhân; có thể bỏ khỏi báo cáo tổng hợp |
| Có thể mask `learner_id` trước khi tính chứng chỉ? | Chỉ nếu cơ chế thay thế vẫn định danh đúng và được thiết kế phù hợp |
| Cần giữ event ID bao lâu? | Theo thời gian có thể replay/retry, yêu cầu đối soát và chính sách; không ấn định số ngày tùy tiện |
| Khi sửa số liệu, có cần ghi nhận lỗi? | Có bằng chứng thích hợp để giải thích thay đổi, không ghi payload nhạy cảm thừa |
| Điểm tích hợp nào có integrity impact cao? | Luồng quyết định cấp chứng chỉ, cập nhật tiến độ và dữ liệu được dùng để xác minh điều kiện |

### 12.5. Kiểm thử chấp nhận

Một bộ ca thử có thể bao gồm:

1. Gửi lại cùng một event ID nhiều lần, kết quả nghiệp vụ không tăng sai.
2. Gửi hai event khác ID nhưng cùng hành động nghiệp vụ; kiểm tra quy tắc loại trùng theo ngữ nghĩa.
3. Đảo thứ tự event cập nhật trạng thái; hệ thống không trở lại trạng thái cũ trái quy tắc.
4. Ngắt broker ngay sau khi database commit; pipeline vẫn có cơ chế phát/đối soát sự kiện.
5. Chạy lại batch tháng trước với cùng input và phiên bản; số liệu khớp theo quy tắc xác định.
6. Sửa tiêu chí cấp chứng chỉ; impact analysis chỉ ra những kết quả cần tính lại hoặc xem xét.
7. Restore một snapshot có dữ liệu cũ; kiểm tra dữ liệu đã sửa hoặc đã xóa không bị đưa lại vào sử dụng trái chính sách.
8. Kiểm tra không có password, token, giấy tờ hay dữ liệu không cần trong log, event và bộ kiểm thử.

Có thể thực hiện bằng dữ liệu giả lập/synthetic và các luồng thử nghiệm cô lập; không cần sao chép nguyên dữ liệu người học thật để kiểm tra logic event trùng.

## 13. Đo lường, giám sát và ứng phó integrity incident

### 13.1. Một số chỉ số hữu ích

| Chỉ số | Phát hiện vấn đề gì? |
| --- | --- |
| Tỷ lệ bản ghi không vượt qua validation | Nguồn nhập hoặc schema sai |
| Số xung đột version khi cập nhật | Ghi đồng thời, thay đổi màn hình cũ hoặc quy trình truy cập |
| Số sự kiện bị xử lý trùng/ngăn lặp | Idempotency và hành vi retry |
| Độ trễ và số lượng DLQ chưa xử lý | Event bị mắc kẹt, thiếu dữ liệu downstream |
| Chênh lệch số liệu nguồn–báo cáo | Sai phép tính, mất/trùng event, timezone khác |
| Số bản ghi vi phạm bất biến nghiệp vụ | Lỗ hổng state transition hoặc logic ghi |
| Số thay đổi nhãn/quyền/retention ngoài quy trình | Rủi ro thao túng metadata điều khiển |
| Tỷ lệ restore test thành công cùng kết quả đối soát | Khả năng phục hồi dữ liệu đúng |
| Thời gian phát hiện và sửa sai có bằng chứng | Khả năng ứng phó hậu quả |

Số lượng lỗi cao có thể phản ánh việc hệ thống phát hiện tốt hơn, không nhất thiết mức rủi ro đang tăng. Cần diễn giải với bối cảnh, phạm vi và mức nghiêm trọng.

### 13.2. Quy trình xử lý nghi ngờ dữ liệu bị sai lệch

```mermaid
flowchart TD
    DETECT["Phát hiện chênh lệch / sửa đổi bất thường"] --> TRIAGE["Xác định tài sản, phạm vi và quyết định bị ảnh hưởng"]
    TRIAGE --> CONTAIN["Ngăn tiếp tục lan truyền hoặc ghi sai"]
    CONTAIN --> EVIDENCE["Bảo toàn bằng chứng tối thiểu và kiểm soát quyền"]
    EVIDENCE --> SOURCE["Đối chiếu nguồn có thẩm quyền, lineage, audit"]
    SOURCE --> PLAN["Phê duyệt phương án sửa và thông báo liên quan"]
    PLAN --> REPAIR["Sửa bản ghi / replay / tính lại output"]
    REPAIR --> VERIFY["Kiểm tra bất biến, downstream và bản sao"]
    VERIFY --> FOLLOWUP["Khắc phục nguyên nhân và cập nhật kiểm soát"]
```

Tùy mức nghiêm trọng, quá trình có thể cần tham gia của owner dữ liệu, an ninh, vận hành, pháp chế/privacy và nhóm nghiệp vụ. Không tự động “sửa bằng giá trị mới nhất” nếu chưa xác định nguồn nào đáng tin hoặc dữ liệu nào đang bị thao túng.

### 13.3. Bằng chứng và quyền riêng tư khi điều tra

Điều tra integrity thường cần so sánh trạng thái trước/sau, nguồn sự kiện và thao tác của người dùng. Tuy nhiên, điều đó không cho phép thu toàn bộ dữ liệu cá nhân ngoài mục đích. Hãy giữ bản ghi cần thiết, phiên bản, log metadata đã lọc, mã tham chiếu và liên kết tới chứng cứ trong kho có quyền.

Nếu cần mở rộng thu thập hoặc thời hạn lưu trong một vụ việc cụ thể, phải áp quy trình đánh giá ngoại lệ có giới hạn và có người chịu trách nhiệm. Chỉ đổi nhãn `incident` cho dữ liệu không tự làm mọi hoạt động xử lý trở nên phù hợp.

## 14. Những nhầm lẫn thường gặp

| Nhận định sai | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Có mã hóa là dữ liệu đã toàn vẹn.” | Mã hóa chủ yếu giải quyết bảo mật dữ liệu theo cơ chế; ứng dụng vẫn có thể ghi sai | Cần xác thực, validation, quy tắc nghiệp vụ và đối soát |
| “Hash khớp là dữ liệu đúng.” | Hash xác nhận phù hợp mốc tham chiếu, không chứng minh nguồn là sự thật | Kiểm tra nguồn, phép biến đổi và ý nghĩa nghiệp vụ |
| “Integrity chỉ bị phá khi có hacker.” | Race condition, retry, ETL và restore cũng có thể làm sai | Đánh giá cả sai lệch cố ý và vô ý |
| “Tối thiểu hóa là xóa mọi trường phụ.” | Có trường cần để khử trùng lặp, xác minh hoặc đối soát | Giữ lượng dữ liệu nhỏ nhất vẫn đủ cho nhiệm vụ |
| “Báo cáo tổng hợp không có integrity impact.” | Chỉ số sai có thể dẫn đến quyết định sai | Kiểm chứng pipeline và định nghĩa metric |
| “Masking luôn làm dữ liệu an toàn và đúng.” | Giá trị đã che có thể không đủ để đối sánh chính xác | Dùng masking đúng mục đích, không làm hỏng nguồn |
| “Log càng chi tiết càng tốt.” | Payload nhạy cảm tạo thêm rủi ro và có thể bị sửa | Thu audit tối thiểu nhưng đủ, bảo vệ integrity log |
| “Backup tồn tại là phục hồi được.” | Backup có thể hỏng, không nhất quán hoặc chứa trạng thái đã lỗi thời | Kiểm tra và restore thử, đối soát sau phục hồi |
| “Trạng thái xóa hoàn tất nghĩa là dữ liệu không còn ở đâu.” | Cache, queue, export, backup có thể còn | Theo dõi từng nơi và cung cấp trạng thái trung thực |
| “Chỉ cần khóa bảng thì khỏi kiểm tra quyền.” | Quyền rộng và logic sai vẫn có thể sửa dữ liệu | Authorization, transaction, versioning và audit bổ trợ nhau |
| “Đổi nhãn data classification là thay đổi tài liệu nhỏ.” | Nhãn có thể chi phối quyền và chia sẻ | Kiểm soát tính toàn vẹn của metadata chính sách |

## 15. Bài tập ứng dụng

Một dịch vụ giao sách kết hợp khóa học trực tuyến lưu `order_id`, `learner_id`, `delivery_address`, `payment_status`, `shipment_status`, `course_completion_status` và `certificate_issued_at`. Các sự kiện cập nhật có thể đến từ webhook thanh toán, đối tác vận chuyển, Learning Service và Certificate Service. Đội sản phẩm muốn giảm dữ liệu trong mọi message và xóa bản ghi theo retention.

Hãy thực hiện:

1. Phân loại từng trường theo **tác động confidentiality** và **tác động integrity**, giải thích tại sao các mức không luôn giống nhau.
2. Chỉ ra hậu quả nếu `payment_status` sai, `delivery_address` bị thay hoặc `certificate_issued_at` bị ghi trước khi điều kiện hoàn thành đạt.
3. Thiết kế các bất biến và state transition cho thanh toán/giao hàng/chứng chỉ.
4. Xác định những event cần event ID, chữ ký hoặc xác thực nguồn, chống phát lại và idempotency.
5. Chọn các trường tối thiểu mỗi consumer cần nhận; phân biệt trường dùng xác minh tại nguồn với trường cần chia sẻ.
6. Thiết kế một phép đối soát giữa DB nghiệp vụ và bảng dashboard.
7. Cho biết cách masking địa chỉ khi nhân viên chỉ cần xác nhận khu vực; lúc nào phải xem địa chỉ đầy đủ để giao hàng.
8. Viết cách kiểm chứng dữ liệu khi restore từ snapshot cũ, tính đến trạng thái giao dịch và yêu cầu xóa đã phát sinh.
9. Xác định log tối thiểu đủ điều tra việc sửa trái phép `payment_status` mà không ghi thông tin thẻ hoặc payload bí mật.
10. Đề xuất chỉ số cảnh báo và quy trình xử lý nếu nhiều đơn bị chuyển sai sang `SHIPPED`.

**Gợi ý đối chiếu:** trạng thái thanh toán và chứng chỉ có integrity impact cao vì chi phối quyền lợi, tiền và quyết định nghiệp vụ. Địa chỉ giao hàng cần được bảo vệ cả confidentiality lẫn integrity. Dashboard có thể chỉ cần số đơn theo trạng thái; không cần toàn bộ địa chỉ. Webhook cần xác thực theo giao thức provider và chống xử lý lặp. Restore phải đối chiếu các sự kiện sau snapshot, đặc biệt là sửa dữ liệu và thay đổi retention/xóa.

### Checklist rà soát integrity cho một dataset hoặc flow

- [ ] Mục đích và quyết định nghiệp vụ sử dụng dữ liệu được xác định.
- [ ] Có đánh giá tác động integrity riêng, không suy ra chỉ từ độ bí mật.
- [ ] Nguồn có thẩm quyền và owner của dữ liệu rõ ràng.
- [ ] Schema, validation, ràng buộc và quy tắc chuyển trạng thái được kiểm soát.
- [ ] Mỗi thao tác ghi có xác thực, authorization và giới hạn đúng tài nguyên.
- [ ] Có cơ chế xử lý ghi đồng thời, retry, event lặp và thứ tự khi cần.
- [ ] Pipeline dữ liệu dẫn xuất có lineage, version, phép kiểm tra và đối soát.
- [ ] Masking, tổng hợp và minimization không làm mất thông tin thiết yếu để kiểm chứng.
- [ ] Nhãn phân loại, quyền, purpose và retention metadata được bảo vệ integrity.
- [ ] Log/audit đủ khả năng điều tra nhưng không ghi payload nhạy cảm thừa.
- [ ] Backup được kiểm tra và restore thử, có xử lý trạng thái thay đổi sau snapshot.
- [ ] Đã kiểm tra cache, queue, DLQ, export, bản sao test và dữ liệu đối tác.
- [ ] Có chỉ số cảnh báo, người chịu trách nhiệm và quy trình sửa dữ liệu sai có bằng chứng.

## 16. Kết luận

**Integrity impact là hậu quả khi dữ liệu hoặc trạng thái xử lý không còn đúng, đầy đủ, nhất quán hoặc đáng tin theo mục đích.** Nó có thể xuất phát từ tấn công, sai sót con người, lỗi lập trình, dữ liệu bên thứ ba, pipeline phân tích hay khôi phục không phù hợp. Mã hóa và giữ bí mật không tự giải quyết các lỗi này.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy kết hợp **kiểm kê và xác định nguồn sự thật → phân loại tác động bảo mật → thu thập vừa đủ → kiểm soát thao tác ghi và biến đổi → hạn chế chia sẻ, masking → đối soát lineage → retention/xóa có kiểm chứng → bảo vệ log, backup và dữ liệu thử nghiệm**. Mục tiêu là mỗi dữ liệu còn được giữ đều có lý do, đủ tin cậy cho mục đích và có cách phát hiện, truy vết, khắc phục khi sai.

**Tài liệu tham khảo định hướng:** NIST SP 800-53 về các nhóm kiểm soát integrity, audit, truy cập và khôi phục; NIST SP 800-60 về phân loại tác động đối với thông tin và hệ thống; NIST Privacy Framework về quản trị rủi ro dữ liệu cá nhân; OWASP Logging Cheat Sheet về dữ liệu cần và không cần trong log. Các bảng đánh giá và đoạn mã trong bài mang tính minh họa; mức tác động và kiểm soát chính thức phải được xác định theo hệ thống, chính sách tổ chức và nghĩa vụ áp dụng.
