# Đo lường dữ liệu thừa và loại bỏ

Trong chương **Tối thiểu hóa dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, việc giảm dữ liệu không dừng ở khẩu hiệu “chỉ thu những gì cần thiết”. Nhóm sản phẩm và kỹ thuật phải trả lời được: **dữ liệu nào đang dư, đo dư thừa bằng cách nào, ưu tiên xử lý ở đâu và loại bỏ thế nào mà vẫn đáp ứng nghiệp vụ, an toàn thông tin, nghĩa vụ lưu giữ và quyền của chủ thể dữ liệu?**

Một nền tảng học tập có thể chỉ hỏi vài thông tin khi đăng ký, nhưng âm thầm lưu hàng triệu sự kiện click, định danh thiết bị, bản sao trong kho phân tích, log chứa payload, tệp CSV xuất cho nhân viên và các điểm suy diễn hành vi. Không phải mọi bản sao đều sai: sao lưu phục hồi có thể cần thiết; nhật ký kiểm toán tối thiểu có thể phục vụ trách nhiệm giải trình. Vấn đề là **mỗi loại dữ liệu, độ chi tiết, số bản sao, người nhận và thời hạn giữ có lý do phù hợp với mục đích đang thực hiện hay không**.

Bài học trình bày một phương pháp từ **phát hiện → phân loại → đo lường → ưu tiên → ngừng phát sinh → loại bỏ → xác minh → giám sát**. Cách làm này đưa nguyên tắc **Privacy by Design** vào toàn bộ vòng đời dữ liệu cá nhân: mục đích rõ, thu thập ít, sử dụng và chia sẻ có giới hạn, thông báo minh bạch, quyền chủ thể có thể thực hiện, lưu giữ có hạn và đánh giá tác động quyền riêng tư khi cần.

> **Thông điệp chính:** Dữ liệu thừa không chỉ là cột trong cơ sở dữ liệu không được đọc. Đó có thể là **một trường không có mục đích chính đáng, một sự kiện quá chi tiết, một bản sao không còn cần, một quyền xuất quá rộng hoặc một dữ liệu đã hết thời hạn được giữ**. Đo lường phải dẫn đến hành động có thể kiểm chứng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa dữ liệu thừa theo **mục đích, tính cần thiết, độ chi tiết, tần suất, phạm vi chủ thể, nơi nhận và thời gian lưu**, thay vì chỉ theo dung lượng.
2. Tìm ứng viên dữ liệu thừa trong biểu mẫu, API, sự kiện, cơ sở dữ liệu, cache, log, công cụ phân tích, mô hình, bản xuất, sao lưu và hệ thống của đối tác.
3. Thiết lập chỉ số đo như **tỷ lệ trường không có mục đích được xác minh, tỷ lệ payload không cần, số bản sao không kiểm soát, byte-ngày lưu giữ vượt yêu cầu và tỷ lệ tài sản dữ liệu đã được rà soát**.
4. Phân biệt dữ liệu **không sử dụng**, **không cần thiết**, **đang bị lưu quá lâu** và **phải giữ vì nghĩa vụ hoặc chức năng hợp lệ**.
5. Xây dựng kế hoạch loại bỏ từ nơi phát sinh tới kho phụ thuộc, xử lý phiên bản API, lịch giữ, quyền, log, backup và tình huống khôi phục.
6. Đánh giá hiệu quả trước/sau mà không tạo thêm một hệ thống giám sát xâm lấn.
7. Kết nối phép đo và quy trình xóa với quyền của chủ thể dữ liệu, điều kiện pháp lý, Privacy by Design và PIA/DPIA.

## 2. Nhận diện dữ liệu thừa: thừa so với điều gì?

### 2.1. Định nghĩa vận hành

**Dữ liệu thừa** trong một luồng xử lý là dữ liệu hoặc việc xử lý dữ liệu **không có nhu cầu cần thiết và có thể giải thích được cho mục đích hợp lệ đang xét, hoặc vượt quá mức cần thiết về loại, độ chi tiết, tần suất, phạm vi, người nhận hay thời gian giữ**.

Không nên gán nhãn “thừa” chỉ dựa vào việc trường đó không được truy vấn trong 30 ngày; có dữ liệu cần lưu để kiểm toán, giải quyết tranh chấp, an toàn hệ thống hoặc đáp ứng nghĩa vụ pháp luật. Ngược lại, dữ liệu được đọc hàng nghìn lần vẫn có thể là dữ liệu thừa nếu việc đọc phục vụ một mục đích chưa được xem xét phù hợp.

### 2.2. Sáu chiều tối thiểu hóa cần đo

| Chiều | Câu hỏi kiểm tra | Ví dụ dư thừa | Phương án giảm |
| --- | --- | --- | --- |
| **Loại trường** | Trường này có cần để đạt mục đích không? | Yêu cầu ngày sinh cho tính năng chỉ cần xác thực email. | Bỏ trường; dùng cách xác thực phù hợp hơn. |
| **Độ chi tiết** | Cần độ chính xác đến mức nào? | Lưu vị trí GPS khi chỉ cần quốc gia để hiển thị ngôn ngữ. | Chỉ giữ mức khu vực cần thiết hoặc không thu vị trí. |
| **Tần suất** | Cần ghi mấy lần? | Ghi từng lần rê chuột cho tính năng đếm bài đã hoàn thành. | Chỉ ghi sự kiện hoàn thành. |
| **Khoảng thời gian** | Dữ liệu có còn cần sau mốc nào? | Giữ vô hạn sự kiện đã hết tác dụng sau khi tổng hợp. | Hết hạn tự động theo lịch đã phê duyệt. |
| **Phạm vi chủ thể/người nhận** | Ai thực sự liên quan, ai cần được xem? | Gửi dữ liệu mọi học viên cho mọi người hướng dẫn. | Lọc theo khóa/lớp và nhiệm vụ được giao. |
| **Số bản sao** | Mỗi bản sao có chức năng, chủ sở hữu và lịch giữ không? | Tệp CSV trên thư mục cũ ngoài quy trình. | Hạn chế xuất, chuyển về kho được quản trị, xóa bản sao hết nhu cầu. |

Cùng một trường có thể cần cho mục đích A nhưng thừa cho mục đích B. Vì vậy, quyết định tối thiểu hóa nên được ghi ở **cấp mục đích và luồng xử lý**, không chỉ đặt cờ toàn hệ thống “dữ liệu cần/không cần”.

### 2.3. Bốn trạng thái không được nhầm lẫn

- **Không được sử dụng gần đây:** dấu hiệu cần điều tra, chưa đủ để kết luận thừa.
- **Không có mục đích hoặc người chịu trách nhiệm được xác minh:** là khoảng trống quản trị, cần ưu tiên xác minh; không tự suy được phép giữ.
- **Không còn cần cho mục đích nhưng có nghĩa vụ lưu giữ hợp lệ:** không nên tiếp tục dùng rộng rãi; có thể phải giới hạn truy cập, cô lập và lưu đến hết nghĩa vụ.
- **Dữ liệu không còn cần và không có căn cứ giữ tiếp:** là ứng viên cần loại bỏ theo quy trình được phê duyệt.

Một bản sao để khôi phục hệ thống, bản ghi an toàn tối thiểu hay chứng cứ giao dịch không mặc nhiên là “dư”; phải đánh giá lý do, phạm vi và lịch giữ. Ngược lại, ghi lại **toàn bộ payload** trong log chỉ để biết một request thất bại thường là lựa chọn cần xem xét lại.

## 3. Khám phá dữ liệu trước khi đo

Không thể tính được mức dư thừa nếu chỉ đếm số cột trong một bảng chính. Cần có phạm vi kiểm kê rõ ràng và một **data flow map** mô tả dữ liệu đi từ nguồn tới các hệ thống phụ thuộc.

### 3.1. Phạm vi khảo sát

Đối với một nền tảng học tập, nên kiểm tra:

| Vị trí | Dạng dữ liệu | Dấu hiệu cần rà soát |
| --- | --- | --- |
| **Biểu mẫu** | Hồ sơ, tài liệu tải lên, nội dung nhập tự do. | Trường bắt buộc không liên quan chức năng; tệp được giữ sau khi đã xác minh. |
| **API/webhook** | Request, response, payload từ đối tác. | Nhận hoặc trả nhiều trường hơn hợp đồng nghiệp vụ cần. |
| **SDK và sự kiện** | Click, session, định danh thiết bị. | Sự kiện vi mô, tracking mặc định, không có mục đích cụ thể. |
| **Cơ sở dữ liệu nghiệp vụ** | Tài khoản, tiến độ, giao dịch. | Trường cũ, bản ghi trùng, dữ liệu hết thời hạn. |
| **Kho phân tích/AI** | Bảng ETL, feature store, nhãn và điểm suy diễn. | Dữ liệu nguồn sao chép không chọn lọc; đặc trưng không còn dùng; nhãn lỗi thời. |
| **Log và công cụ giám sát** | URL, payload, stack trace, mã tương quan. | Token, email hoặc dữ liệu nhạy cảm xuất hiện ngoài nhu cầu chẩn đoán. |
| **Cache/queue/index** | Bản sao tạm, sự kiện chờ xử lý, chỉ mục. | TTL quá dài, hàng đợi lỗi không được dọn, bản sao ngoài danh mục. |
| **Bản xuất và sao lưu** | CSV, dashboard export, snapshot. | Thiếu chủ sở hữu, thiếu hạn dùng, tồn tại sau khi dự án kết thúc. |
| **Đối tác/nhà cung cấp** | Dữ liệu gửi sang công cụ email, phân tích, hỗ trợ. | Trường gửi thừa, bên nhận chưa rõ, không xác minh được thời hạn và cách xóa. |
| **Môi trường thử nghiệm** | Bản sao dữ liệu sản xuất. | Dùng dữ liệu thật khi dữ liệu giả hoặc dữ liệu giảm định danh phù hợp đã đủ. |

Với dữ liệu phi cấu trúc như tệp đính kèm và văn bản hỗ trợ, nên dùng **kiểm kê metadata, phân loại có kiểm soát và lấy mẫu phù hợp**. Tránh mở rộng quyền đọc hàng loạt nội dung riêng tư chỉ để phát hiện dữ liệu thừa.

### 3.2. Hồ sơ kiểm kê tối thiểu cho một tài sản

Mỗi tập dữ liệu hoặc luồng nên có:

- Mã tài sản/luồng và vị trí hệ thống.
- Chủ sở hữu nghiệp vụ và kỹ thuật.
- Nhóm chủ thể dữ liệu và nhóm trường.
- Mục đích đang được phê duyệt hoặc cần xác minh.
- Nguồn, nơi nhận, phép biến đổi và những bản sao có liên quan.
- Mức nhạy cảm/khả năng nhận diện, phạm vi người truy cập.
- Thời hạn giữ đã được phê duyệt, thời điểm phát sinh và cơ chế xóa.
- Bằng chứng về sự cần thiết, trạng thái xác minh và ngày rà soát.
- Các phụ thuộc cần xử lý nếu trường hoặc bản ghi được ngừng thu/xóa.

Ví dụ cấu trúc metadata minh họa, **không phải chính sách được tự động phê duyệt**:

~~~yaml
asset_id: learning_progress_events
data_subjects: [learner]
business_owner: assigned_learning_product_owner
technical_owner: assigned_progress_service_owner
purpose: maintain_course_completion_progress
source: progress_api
destinations:
  - progress_store
  - scoped_reporting_pipeline
field_inventory:
  - name: learner_internal_id
    necessity: required_for_record_linkage
  - name: course_id
    necessity: required_for_progress
  - name: lesson_id
    necessity: required_for_progress
  - name: device_precise_location
    necessity: no_approved_need_identified
    proposed_action: stop_collecting_and_review_existing_copies
retention_ref: approved_progress_retention_schedule
last_reviewed_at: null
review_status: requires_validation
~~~

Trường **requires_validation** có nghĩa phải đối chiếu với triển khai và người chịu trách nhiệm trước khi quyết định xóa.

## 4. Chuyển “có vẻ thừa” thành bằng chứng

### 4.1. Đặt câu hỏi về nhu cầu

Với mỗi trường dữ liệu, yêu cầu nhóm phụ trách trả lời:

1. Trường phục vụ **mục đích cụ thể** nào?
2. Chức năng nào **thực sự cần** trường đó và ở độ chính xác nào?
3. Có thể đạt mục đích bằng dữ liệu ít hơn, dữ liệu do người dùng chọn cung cấp hoặc tính toán khi cần không?
4. Người dùng có được thông báo và có cơ sở xử lý phù hợp cho hoạt động không?
5. Trường được thu từ nguồn nào; có thuộc dữ liệu nhạy cảm hoặc có thể suy ra thông tin nhạy cảm không?
6. Trường này cần được giữ đến lúc nào; có nghĩa vụ lưu giữ riêng không?
7. Ai nhận/đọc/truy xuất trường; dữ liệu có đi tiếp tới hệ thống phụ thuộc không?
8. Nếu bỏ trường hôm nay, tác động tới tính đúng đắn, an toàn và quyền của cá nhân là gì?

**Không có chủ sở hữu xác nhận** là tín hiệu cần rà soát, không phải giấy phép tự xóa. Việc xóa tùy tiện có thể làm hỏng cơ chế phục hồi, nghĩa vụ hợp đồng hoặc tính toàn vẹn của hồ sơ.

### 4.2. Ma trận quyết định cho dữ liệu

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Cần thiết, đã xác minh** | Mã học viên để liên kết tiến độ đúng người. | Giữ trong phạm vi và thời hạn phù hợp; tiếp tục giảm người nhận/bản sao. |
| **Cần có điều kiện** | Email cho chức năng gửi thông báo khi người dùng chọn kênh email. | Chỉ thu/dùng khi điều kiện liên quan được đáp ứng. |
| **Có thể thay bằng dữ liệu ít chi tiết** | Dấu thời gian đến mili giây trong báo cáo chỉ cần theo ngày. | Giảm độ chính xác sau khi kiểm tra nhu cầu đối soát. |
| **Không rõ nhu cầu** | Trường “thiết bị chi tiết” từ SDK cũ. | Đóng băng mở rộng sử dụng; tìm người phụ trách và bằng chứng. |
| **Không còn cần, không có nghĩa vụ giữ** | Bản xuất của chiến dịch đã kết thúc. | Lập kế hoạch ngừng tạo, xóa hoặc hủy an toàn, xác minh bản sao. |
| **Không còn cần cho nghiệp vụ nhưng phải giữ hợp lệ** | Bản ghi theo nghĩa vụ lưu trữ cụ thể. | Hạn chế sử dụng, tách quyền truy cập, xóa khi hết thời hạn áp dụng. |
| **Dữ liệu phát sinh thiếu căn cứ** | Hồ sơ dự đoán “thiếu trách nhiệm” từ số lần đăng nhập. | Đánh giá mục đích, độ tin cậy, hậu quả; cân nhắc ngừng tạo và loại bỏ. |

### 4.3. Không dùng thống kê truy cập như thước đo duy nhất

Tỷ lệ truy cập bằng 0 trong một khoảng thời gian không chứng minh rằng trường không cần. Ví dụ, dữ liệu phục vụ khôi phục hoặc giải quyết tranh chấp có thể hiếm khi truy cập. Ngược lại, trường email được nhiều dịch vụ sử dụng vẫn có thể xuất hiện ở **những nơi nhận không cần email**.

Nên dùng thống kê **để phát hiện ứng viên**, rồi đánh giá nhu cầu theo mục đích, hợp đồng, luật áp dụng và phụ thuộc thực tế.

## 5. Các chỉ số đo lường dữ liệu thừa

Một chương trình đo lường tốt kết hợp **chỉ số phạm vi kiểm kê, mức dư thừa, rủi ro, hiệu quả loại bỏ và khả năng duy trì**. Không nên so sánh số liệu giữa các hệ thống nếu định nghĩa và mẫu số khác nhau.

### 5.1. Tỷ lệ trường không có nhu cầu được xác minh

Trên **tập trường đã được rà soát**, định nghĩa:

\[
R_{\text{trường dư}} =
\frac{\text{Số trường được xác nhận không cần cho mục đích đang xét}}
{\text{Tổng số trường đã được rà soát trong cùng phạm vi}}
\times 100\%
\]

Ví dụ một API có **20 trường đã rà soát**, trong đó **5 trường xác nhận không cần**, **3 trường chỉ cần có điều kiện** và **12 trường cần cho mục đích hiện tại**.

- Tỷ lệ trường dư xác nhận: **5/20 = 25%**.
- **Không** tính ba trường có điều kiện là thừa trong mọi tình huống; phải đo xem điều kiện thu và dùng có được thực thi đúng không.
- Nếu hệ thống thực tế có 40 trường mà mới rà soát 20 trường, không được gọi 25% là tỷ lệ dư thừa của toàn hệ thống.

### 5.2. Mức bao phủ kiểm kê và rà soát

\[
R_{\text{bao phủ}} =
\frac{\text{Tài sản/luồng trong phạm vi đã được rà soát theo tiêu chí}}
{\text{Tổng tài sản/luồng đã nhận diện trong cùng phạm vi}}
\times 100\%
\]

Nếu 18/24 luồng đã được xác minh, độ bao phủ là **75%**. Còn sáu luồng chưa rà soát phải được thể hiện như **khoảng trống**, không được mặc định “không có dữ liệu thừa”.

Mẫu số có thể tăng sau khi phát hiện kho mới; tỷ lệ bao phủ giảm không nhất thiết có nghĩa nhóm làm tệ đi, mà có thể phản ánh **kiểm kê chính xác hơn**.

### 5.3. Tỷ lệ payload không cần thiết

Khi thay đổi hợp đồng API hoặc event, có thể đo theo **số byte thực tế** của các trường được xác nhận không cần trong payload:

\[
R_{\text{payload thừa}} =
\frac{\text{Byte của trường không cần trong payload mẫu}}
{\text{Tổng byte payload của cùng mẫu}}
\times 100\%
\]

Cần xác định cách đo: dữ liệu thô hay nén, có tính tên trường và overhead không, có cùng phiên bản payload không. Một trường “ghi chú tự do” có thể lớn hơn mười trường số; vì vậy tỷ lệ **trường** và tỷ lệ **byte** cung cấp những góc nhìn khác nhau.

**Không ghi toàn bộ payload nhạy cảm chỉ để đo.** Có thể đo kích thước/trường ở ranh giới xử lý bằng dữ liệu mẫu, thống kê metadata hoặc kiểm tra có kiểm soát.

### 5.4. Dung lượng giữ vượt thời hạn và byte-ngày

Tỷ lệ bản ghi quá hạn:

\[
R_{\text{quá hạn}} =
\frac{\text{Số bản ghi vượt thời hạn áp dụng, không có ngoại lệ giữ hợp lệ}}
{\text{Số bản ghi thuộc phạm vi lịch giữ đã xác định}}
\times 100\%
\]

Đối với nhiều loại dữ liệu có kích thước khác nhau, **byte-ngày** (byte-days) giúp mô tả lượng dữ liệu tồn tại theo thời gian:

\[
D_{\text{byte-ngày}} =
\sum_i \bigl(\text{kích thước dữ liệu }i \times \text{số ngày tồn tại trong cửa sổ đo}\bigr)
\]

Có thể tách **byte-ngày vượt lịch giữ** để đánh giá lượng dữ liệu không cần tiếp tục tồn tại. Đây là chỉ số kỹ thuật mô tả mức phơi nhiễm và chi phí, **không phải phép định lượng trực tiếp thiệt hại quyền riêng tư**.

Không nên xếp một cơ sở dữ liệu nhỏ chứa dữ liệu cực nhạy cảm là rủi ro thấp chỉ vì dung lượng nhỏ.

### 5.5. Bản sao không kiểm soát và dữ liệu chia sẻ dư

Một số chỉ số bổ sung:

- **Số kho/bản sao thiếu chủ sở hữu hoặc lịch giữ:** đếm những nơi lưu cần giải quyết.
- **Tỷ lệ luồng gửi trường vượt danh sách đã phê duyệt:** số luồng có vi phạm chia cho luồng đã kiểm tra.
- **Số nhóm người nhận ngoài phạm vi cần thiết:** đánh giá theo nhiệm vụ, không chỉ tổng số tài khoản.
- **Tỷ lệ tài sản có đường xóa xác minh được:** số tập dữ liệu đã kiểm tra cách xóa/sửa chia cho số tập dữ liệu cần hỗ trợ chức năng đó.
- **Số điểm tạo dữ liệu suy diễn không có mục đích hoặc thời hạn rõ ràng.**
- **Tỷ lệ yêu cầu thay đổi thu thập có bước xem xét tối thiểu hóa trước phát hành.**

Chỉ số nào cũng cần **định nghĩa, mẫu số, nguồn đo, kỳ đo, người phụ trách và giới hạn diễn giải**.

### 5.6. Không dùng một “điểm dư thừa” để che mọi khác biệt

Có thể xây bảng điều khiển tổng hợp, nhưng tránh cộng 25% trường dư với 10% bản ghi quá hạn để tạo một “35% dữ liệu thừa” vô nghĩa. Những tỷ lệ này có **mẫu số và đơn vị khác nhau**.

Nếu nội bộ muốn xây điểm ưu tiên, hãy nêu rõ đó là **quy tắc sắp xếp công việc do tổ chức tự thiết kế**, không phải chuẩn pháp lý hay phép đo khách quan mức thiệt hại.

## 6. Thu thập số liệu mà không tạo thêm rủi ro riêng tư

Đo lường dữ liệu thừa rất dễ tạo nghịch lý: để chứng minh đang thu quá nhiều, nhóm lại sao chép thêm toàn bộ dữ liệu sang kho phân tích. Nên ưu tiên **đo metadata, cấu trúc và luồng**, với quyền truy cập và thời hạn phù hợp.

### 6.1. Nguồn bằng chứng

- Định nghĩa bảng, schema API, giao thức sự kiện, cấu hình SDK và danh mục trường.
- Data flow map, data lineage, job ETL, đặc tả kho dữ liệu và người nhận.
- Số bản ghi và kích thước theo phân vùng hoặc nhóm thời gian, không nhất thiết xem giá trị từng cá nhân.
- Thống kê quyền truy cập ở mức nhóm dịch vụ/hành động, tránh dùng log người dùng chi tiết nếu không cần.
- Bằng chứng về lịch giữ: TTL, lifecycle policy, cơ chế dọn, bản xuất và sao lưu.
- Kết quả rà soát với chủ sở hữu nghiệp vụ, vận hành, pháp lý/quyền riêng tư.

Nếu phải lấy mẫu dữ liệu, cần giới hạn mục đích, người truy cập, số lượng, thời gian lưu mẫu và cách xử lý mẫu sau đánh giá; ưu tiên dữ liệu giả, dữ liệu đã giảm nhận diện hoặc thống kê tổng hợp khi phù hợp.

### 6.2. Phép đo minh họa bằng SQL tổng hợp

Ví dụ có bảng sự kiện với trường **event_time**, **payload_size_bytes** và trạng thái giữ dữ liệu đã được xác định. Một truy vấn tổng hợp trên dữ liệu được phép đo có thể giúp theo dõi dung lượng mới phát sinh mà không hiển thị bản ghi từng cá nhân:

~~~sql
SELECT
    CAST(event_time AS DATE) AS event_date,
    COUNT(*) AS event_count,
    SUM(payload_size_bytes) AS total_payload_bytes,
    AVG(payload_size_bytes) AS average_payload_bytes
FROM learning_events
WHERE event_time >= :window_start
  AND event_time < :window_end
GROUP BY CAST(event_time AS DATE)
ORDER BY event_date;
~~~

**Lưu ý:** đây là SQL minh họa, cú pháp tham số và cách lưu kích thước tùy hệ quản trị. Truy vấn không tự xác định dữ liệu nào “thừa”; kết luận phải dựa trên danh mục trường và mục đích đã xác minh. Giới hạn quyền chạy, tài nguyên hệ thống và độ chi tiết đầu ra khi các nhóm thống kê quá nhỏ có thể gây tái nhận diện.

### 6.3. Đo cấu trúc sự kiện tại nơi phát sinh

Có thể đo kích thước trường trước khi serialize hoặc ghi nhận một **bản mô tả tập trường** đã được kiểm duyệt, thay vì sao chép giá trị thật.

~~~text
onValidatedEvent(event, approvedSchema):
    names = keys(event)
    unexpected = names - approvedSchema.allowedFieldNames

    measure_count("event_received", 1)
    measure_count("unexpected_field_count", size(unexpected))
    measure_histogram("payload_size_bytes", estimatedSize(event))

    if unexpected not empty:
        reject_or_quarantine_using_approved_policy()
        raise_schema_alert_without_personal_payload()
    else:
        process_approved_fields_only()
~~~

**Điểm quan trọng:** thông báo lỗi không nên in ra giá trị của trường bị từ chối, token hoặc nội dung riêng tư. Việc **từ chối hay loại bỏ trường** phải dựa trên hợp đồng API và chiến lược tương thích được thiết kế; không tự động bỏ trường quan trọng khiến giao dịch sai mà không kiểm thử.

### 6.4. Đo từ bản sao và bên thứ ba

Bản sao phân tán thường không có một API thống kê chung. Cần có **chủ sở hữu và nguồn xác minh** cho từng kho, danh sách đối tác và bản xuất. Ví dụ, kiểm kê số bucket, tiền tố dữ liệu, job sao lưu, lịch hết hạn, quy trình xuất CSV và điều kiện dữ liệu tồn tại tại bên nhận.

Khi chưa xác minh được dung lượng hoặc lịch giữ tại nhà cung cấp, ghi **“chưa xác minh”**, không suy giá trị bằng 0.

## 7. Ví dụ tính toán: sự kiện học tập chứa dữ liệu dư

Nhóm sản phẩm của một nền tảng học tập muốn cập nhật tiến độ sau khi người dùng hoàn thành bài. Hệ thống hiện gửi sự kiện rất lớn do SDK cũ.

### 7.1. Kiểm kê một hợp đồng sự kiện

Giả định **20 trường** đã được nhóm liên quan rà soát trong phạm vi “cập nhật tiến độ”:

| Nhóm kết luận | Số trường | Ví dụ | Quyết định minh họa |
| --- | ---: | --- | --- |
| Cần thiết cho tiến độ | 12 | Mã học viên, mã bài, trạng thái, thông tin phiên bản cần kiểm tra. | Giữ theo hợp đồng nghiệp vụ; tiếp tục hạn chế người nhận. |
| Cần trong một số điều kiện | 3 | Mã lỗi đồng bộ ngoại tuyến, thông tin đối soát khi phát sinh sự cố. | Chỉ phát sinh khi điều kiện tương ứng; không ghi mọi lúc. |
| Xác nhận không cần | 5 | Tọa độ chính xác, chi tiết thiết bị không liên quan, trường theo dõi hành vi thừa. | Ngừng gửi/thu; rà soát bản sao đã có. |
| **Tổng** | **20** | | |

**Tỷ lệ trường dư xác nhận = 5/20 = 25%**. Con số này là kết quả cho **hợp đồng sự kiện và mục đích cụ thể**, không đại diện cho toàn bộ dữ liệu nền tảng.

### 7.2. Tác động tới dung lượng

Giả định nhóm đo được kích thước trung bình **trước là 1.000 byte/sự kiện** và **sau là 350 byte/sự kiện**, trên các phiên bản sự kiện tương đương; lưu lượng trung bình **4 triệu sự kiện/ngày**.

- Tiết kiệm lý thuyết trên mỗi sự kiện: **650 byte**.
- Dung lượng payload giảm theo ngày: **4.000.000 × 650 = 2.600.000.000 byte**, tức khoảng **2,6 GB/ngày** nếu dùng GB thập phân.
- Trong 30 ngày với lưu lượng ổn định: **78 GB payload** giảm phát sinh.

Các con số chỉ **minh họa phép đo, không phải kết quả hệ thống thật**. Đây là dung lượng payload chưa kể nén, chỉ mục, bản sao, chi phí mạng, retry hoặc thay đổi lưu lượng; không được trình bày như mức giảm dung lượng ổ đĩa đã kiểm chứng. Dung lượng giảm cũng không tự động chứng minh mức rủi ro quyền riêng tư giảm tương ứng.

### 7.3. Một bảng kết quả trước/sau nên trông thế nào?

| Chỉ số | Trước thay đổi | Sau thay đổi minh họa | Cách xác minh |
| --- | ---: | ---: | --- |
| Trường trong hợp đồng sự kiện | 20 | 15 tối đa theo trường hợp; ít hơn ở trường hợp thường | Đối chiếu schema và payload mẫu được phép. |
| Trường xác nhận không cần vẫn gửi | 5 | 0 | Kiểm thử contract và quan sát metadata của luồng thật. |
| Payload trung bình | 1.000 byte | 350 byte | Cùng cách đo, cùng phân bố sự kiện. |
| Trường có điều kiện phát sinh sai hoàn cảnh | Cần đo | Mục tiêu 0 | Kiểm thử nhánh nghiệp vụ. |
| Luồng nhận sự kiện có hợp đồng phê duyệt | Cần đo | Đã rà soát | Đối chiếu data flow map và cấu hình. |
| Bản sao cũ đã được xử lý | Chưa rõ | Theo kế hoạch đã kiểm chứng | Kiểm tra từng kho và trạng thái thực thi. |

Để đánh giá công bằng, cần giữ **cùng mẫu số và kỳ đo**, phân biệt dữ liệu mới phát sinh với dữ liệu lịch sử. Loại bỏ trường khỏi event mới **không tự xóa** trường đó khỏi log, báo cáo hoặc dữ liệu quá khứ.

## 8. Từ phép đo đến ưu tiên xử lý

Không thể xử lý mọi ứng viên đồng thời. Thứ tự ưu tiên cần dựa vào **mức tác động tới cá nhân, khả năng phát sinh/tiếp diễn, độ lan truyền, nghĩa vụ và độ khó khắc phục** chứ không chỉ dung lượng.

### 8.1. Các yếu tố ưu tiên

| Yếu tố | Cần xem xét |
| --- | --- |
| **Mức nhạy cảm** | Dữ liệu sức khỏe, trẻ em, định danh nhạy cảm, thuộc tính suy diễn. |
| **Khả năng liên kết người** | Định danh trực tiếp, bút danh có thể nối, dữ liệu tổng hợp nhóm nhỏ. |
| **Mức phơi nhiễm** | Số hệ thống nhận, quyền truy cập, bản sao, đường xuất. |
| **Quy mô và thời gian** | Số người liên quan, tốc độ phát sinh và mức vượt lịch giữ. |
| **Hệ quả sử dụng** | Quyết định, phân nhóm hoặc chia sẻ có thể gây bất lợi cho người. |
| **Tình trạng kiểm soát** | Có chủ sở hữu, lịch xóa, bảo vệ, cách thực hiện quyền hay không. |
| **Nghĩa vụ và phụ thuộc** | Có yêu cầu lưu giữ, điều tra sự cố, kiểm toán hoặc liên kết nghiệp vụ không. |

Ví dụ, một trường thông tin nhạy cảm chỉ xuất hiện trong vài log nhưng được tải về công khai có thể cần xử lý ưu tiên hơn hàng triệu sự kiện không nhạy cảm đang lưu đúng phạm vi.

### 8.2. Chia thành những nhóm công việc

1. **Khẩn cấp/rủi ro cao:** ngừng việc phát sinh hoặc phơi lộ không phù hợp; xử lý sự cố theo quy trình khi cần.
2. **Có thể loại bỏ trực tiếp sau xác minh:** trường API không được dùng và không có nghĩa vụ/phụ thuộc.
3. **Cần chuyển đổi/di trú:** trường cũ còn phụ thuộc trong báo cáo hoặc ứng dụng, phải đổi hợp đồng dần.
4. **Cần đánh giá pháp lý và nghiệp vụ:** dữ liệu có nghĩa vụ giữ, tranh chấp, yêu cầu quyền hoặc mục đích chưa rõ.
5. **Giảm tương lai trước, dọn lịch sử sau:** ngắt dòng dữ liệu mới ngay khi an toàn, rồi xử lý nơi lưu đã có.

Một điểm số ưu tiên nội bộ có thể giúp lập kế hoạch, nhưng cần công khai cách tính và **không xem nó là chuẩn pháp lý hay bảo đảm mức độ rủi ro thực tế**.

## 9. Quy trình loại bỏ an toàn và có thể kiểm chứng

Tối thiểu hóa không đồng nghĩa với một câu lệnh xóa ngay trên cơ sở dữ liệu sản xuất. Cần kiểm soát cả luồng sinh dữ liệu, quan hệ phụ thuộc và nghĩa vụ giữ.

### 9.1. Luồng tổng thể

~~~mermaid
flowchart TD
    A["Kiểm kê dữ liệu và xác định mục đích"] --> B["Đo mức dư thừa theo phạm vi"]
    B --> C["Đánh giá nhu cầu, rủi ro, nghĩa vụ giữ và phụ thuộc"]
    C --> D{"Đủ căn cứ loại bỏ?"}
    D -- "Chưa" --> E["Bổ sung chứng cứ, giới hạn sử dụng trong lúc xem xét"]
    E --> C
    D -- "Có" --> F["Ngừng thu/ghi hoặc chuyển sang dữ liệu ít chi tiết"]
    F --> G["Di trú API, schema, job và hệ thống sử dụng"]
    G --> H["Xử lý dữ liệu lịch sử, cache, log, bản xuất và bên nhận"]
    H --> I["Kiểm tra sao lưu, phục hồi và ngoại lệ giữ"]
    I --> J["Xác minh kết quả; cập nhật bản đồ, lịch giữ và chỉ số"]
    J --> K["Giám sát tái xuất hiện và rà soát định kỳ"]
~~~

### 9.2. Bước 1 — Đóng phạm vi và kiểm tra nghĩa vụ

Trước khi loại bỏ, nhóm cần xác định:

- Trường/bản ghi thuộc mục đích nào, ai chịu trách nhiệm.
- Có nghĩa vụ lưu giữ, yêu cầu tranh chấp, điều tra, bảo mật hoặc ngoại lệ xử lý nào áp dụng không.
- Ai và hệ thống nào đang đọc hoặc tạo kết quả từ dữ liệu đó.
- Có dữ liệu của người thứ ba hoặc kết quả phái sinh liên quan không.
- Loại bỏ có ảnh hưởng đến tính đúng đắn, phục hồi hoặc các quyền khác của cá nhân không.

Trong trường hợp phải giữ hợp lệ nhưng không còn cần cho nghiệp vụ thường ngày, có thể **hạn chế truy cập và sử dụng** thay vì xóa trước thời hạn.

### 9.3. Bước 2 — Ngừng phát sinh trước

Nếu một trường đã xác nhận không cần trong sự kiện, cập nhật **SDK, giao diện, API, webhook, log và job tạo ra trường**. Chỉ xóa dữ liệu cũ trong kho trong khi client vẫn gửi trường hằng ngày sẽ khiến dữ liệu thừa tiếp tục tái xuất hiện.

Các phương án kỹ thuật:

- Chỉ nhận trường trong danh sách được phê duyệt (allowlist) khi phù hợp hợp đồng.
- Giảm độ chính xác như ngày thay vì timestamp mili giây nếu nghiệp vụ cho phép.
- Ghi nhận sự kiện tổng hợp/thành công thay vì toàn bộ hành vi vi mô.
- Tính toán khi cần thay vì duy trì bản sao kết quả theo từng thời điểm.
- Giảm tần suất, phạm vi chủ thể hoặc thời gian quan sát.
- Giới hạn khả năng xuất và số bên nhận.

**Không âm thầm bỏ dữ liệu mà hệ thống khác cần để xử lý đúng hoặc an toàn.** Cần kiểm tra phụ thuộc và chiến lược phiên bản.

### 9.4. Bước 3 — Tương thích API và di trú lược đồ

Một thay đổi schema nên có kế hoạch:

1. Đánh dấu trường không nên dùng mới (deprecated) và thông báo cho chủ sở hữu consumer.
2. Kiểm tra luồng nào còn đọc/ghi trường qua cấu hình và thử nghiệm.
3. Thay đường xử lý bằng dữ liệu tối thiểu hoặc phép tính phù hợp.
4. Dùng phiên bản API/event khi cần để tránh phá vỡ ứng dụng cũ.
5. Chặn ghi mới tại nguồn sau khi hệ thống phụ thuộc đã sẵn sàng.
6. Xóa trường hoặc bản ghi lịch sử khi đủ điều kiện; cập nhật chỉ mục, view, job, báo cáo.
7. Kiểm tra kết quả và giám sát tái xuất hiện.

Đừng xem bước **xóa cột schema** là đủ: bản sao đã truyền sang hệ thống khác, log, snapshot hoặc dữ liệu suy diễn có thể còn thông tin liên quan.

### 9.5. Bước 4 — Xử lý dữ liệu lịch sử và nơi lưu phụ thuộc

Dựa trên **data flow map**, phân loại:

| Nơi chứa dữ liệu | Hành động cân nhắc | Cách xác minh |
| --- | --- | --- |
| **Bảng nguồn** | Xóa trường/bản ghi đủ điều kiện, hoặc áp dụng lịch giữ. | Truy vấn metadata/đếm theo phạm vi sau xử lý. |
| **Bảng phái sinh/feature store** | Tính lại, xóa, hết hạn điểm/nhãn không còn mục đích. | Kiểm tra lineage và danh mục model consumer. |
| **Cache/index/queue** | Vô hiệu bản sao, áp TTL, xử lý dead-letter queue. | Kiểm tra cấu hình và trạng thái luồng. |
| **Log/giám sát** | Loại dữ liệu nhạy cảm ở nguồn; dọn nội dung đã ghi theo lịch và điều kiện. | Kiểm tra quy tắc lọc và nơi lưu thực tế. |
| **Bản xuất thủ công** | Thu hồi liên kết, xóa tệp hết nhu cầu, rà soát nơi nhận. | Chủ sở hữu xác nhận và có bằng chứng phù hợp. |
| **Bên thứ ba** | Thực hiện yêu cầu theo hợp đồng và điều kiện áp dụng; kiểm tra kết quả. | Đối chiếu thông báo/trạng thái được cung cấp, không tự giả định đã xóa. |
| **Sao lưu** | Xem thời hạn, cơ chế bảo vệ, khả năng xử lý trực tiếp hoặc khi phục hồi. | Kiểm thử khôi phục và tái áp dụng quyết định xóa/hạn chế. |

### 9.6. Bước 5 — Xử lý dữ liệu sao lưu đúng thực tế

Sao lưu phục vụ tính sẵn sàng và có thể không được thiết kế để xóa ngay từng trường. Cần xác định:

- Tại sao cần sao lưu và thời hạn đã phê duyệt.
- Ai có quyền truy cập và liệu bản sao được cô lập khỏi sử dụng thường ngày không.
- Bản sao có thể được hủy hoặc hết hạn theo lịch mà không phá vỡ nghĩa vụ phục hồi không.
- Sau khi phục hồi từ bản cũ, làm sao **tái áp dụng trạng thái xóa, đính chính hoặc hạn chế xử lý** đã hợp lệ trước sự cố.
- Có trường hợp ngoại lệ giữ dữ liệu theo luật mà cần tài liệu quyết định không.

Không hứa **xóa mọi byte ngay lập tức** nếu chưa đánh giá hệ thống và nghĩa vụ áp dụng; cũng không dùng khó khăn sao lưu làm lý do để bỏ qua kế hoạch xử lý.

### 9.7. Bước 6 — Xác minh và đóng công việc

Cần hai loại bằng chứng:

- **Ngăn tái phát:** giao diện, API, SDK, job và log không còn tạo hoặc gửi trường dư trong phạm vi đã xác nhận.
- **Xử lý tồn đọng:** kho, bản sao và người nhận được xem xét theo kế hoạch, có trạng thái và ngoại lệ minh bạch.

Các dấu hiệu “không thấy dữ liệu trong dashboard” hoặc “đã chạy script xóa” **chưa đủ** để kết luận tất cả nơi lưu đã được xử lý. Nhật ký xác nhận nên vừa đủ chứng minh công việc mà không lưu lại toàn bộ dữ liệu cá nhân đã xóa.

## 10. Chống tái phát bằng Privacy by Design

Tối thiểu hóa bền vững phải được thiết kế thành **quy tắc tạo dữ liệu**, không chỉ chiến dịch dọn dẹp định kỳ.

### 10.1. Hợp đồng dữ liệu theo mục đích

Một event có thể định nghĩa các trường được phép và điều kiện bắt buộc để giảm thu thừa:

~~~yaml
event_type: lesson_completed
purpose: maintain_course_progress
approved_fields:
  - learner_internal_id
  - course_id
  - lesson_id
  - completion_status
conditional_fields:
  - name: offline_sync_reference
    when: offline_reconciliation_required
disallowed_without_new_review:
  - precise_location
  - contacts
  - raw_mouse_movements
  - unrelated_device_identifiers
retention_ref: approved_completion_event_schedule
consumer_review_required_for_new_fields: true
privacy_review_trigger:
  - new_field
  - increased_precision
  - new_recipient
  - new_inference
  - extended_retention
~~~

Mẫu này không khẳng định các trường là tối ưu cho mọi sản phẩm; quyết định cuối cần căn cứ vào chức năng và điều kiện xử lý cụ thể.

### 10.2. Kiểm soát tại các điểm kỹ thuật

| Điểm | Cơ chế phòng ngừa |
| --- | --- |
| **Thiết kế sản phẩm** | Mỗi trường mới có mục đích, căn cứ, trường hợp sử dụng và phương án ít dữ liệu hơn. |
| **UI/form** | Không bắt buộc trường không cần; phân biệt điều kiện và lựa chọn phù hợp. |
| **API/event** | Schema rõ ràng, chỉ nhận trường được phép, kiểm tra phía máy chủ. |
| **SDK/analytics** | Kiểm soát sự kiện và định danh, rà soát mặc định của nhà cung cấp. |
| **ETL/warehouse** | Lọc sớm, hạn chế sao chép nguồn đầy đủ; quản lý data lineage. |
| **AI/ML** | Đánh giá mục đích cho đặc trưng và điểm suy diễn; kiểm soát tập dữ liệu huấn luyện. |
| **Log/quan sát** | Dùng mã tương quan và trạng thái tối thiểu; lọc dữ liệu nhạy cảm trước khi ghi. |
| **Data export** | Phân quyền theo trường, mục đích, thời hạn liên kết và người nhận. |
| **Retention** | Tự hết hạn và xác minh xóa cho loại dữ liệu; có ngoại lệ được quản trị. |
| **Change management** | Không thêm trường/người nhận/thời hạn mới mà bỏ qua bước rà soát. |

### 10.3. Có thể đo sự tuân thủ của hợp đồng

Gợi ý kiểm tra định kỳ:

- Số trường mới được thêm có hồ sơ mục đích đầy đủ.
- Tỷ lệ event bị phát hiện có trường không phê duyệt.
- Số pipeline có nhận dữ liệu ngoài phạm vi được đánh giá.
- Tỷ lệ bản sao mới có chủ sở hữu và lịch giữ.
- Tần suất một trường đã loại bỏ tái xuất hiện sau phát hành.

Đừng lập hệ thống giám sát mới lưu **toàn bộ dữ liệu người dùng** chỉ để phát hiện các trường dư. Có thể dùng dấu hiệu cấu trúc, phép đếm và kiểm thử hợp đồng.

## 11. Kết nối với quyền của chủ thể dữ liệu

Tối thiểu hóa cũng làm giảm số nơi và số biến thể dữ liệu cần xử lý khi có yêu cầu của cá nhân, nhưng **không thay thế** quyền và thủ tục theo luật áp dụng.

### 11.1. Quyền xem và thông báo

Data inventory giúp biết tổ chức giữ những loại dữ liệu nào, vì mục đích gì và ở hệ thống nào. Nếu một trường được xác định không cần nhưng vẫn lưu, phải xử lý sự không phù hợp đó thay vì chỉ che trường khi người dùng hỏi.

**Minh bạch** cần phản ánh hoạt động thật, kể cả dữ liệu được quan sát tự động hoặc suy diễn. Không nên ghi “chỉ thu dữ liệu bạn nhập” nếu hệ thống thực tế ghi định danh và sự kiện hành vi.

### 11.2. Quyền đính chính

Nếu nguồn bị sai, dữ liệu tạo từ nguồn đó cũng có thể sai. Việc xóa một bản sao dư thừa không tự sửa điểm suy diễn được giữ ở hệ thống khác. Cần biết **nguồn gốc và phụ thuộc** để cập nhật hoặc xem xét lại kết quả theo quyền và mục đích áp dụng.

### 11.3. Quyền xóa, hạn chế và lựa chọn

Khi tiếp nhận yêu cầu hợp lệ, cần phân biệt:

- Dữ liệu đủ điều kiện xóa và dữ liệu cần giữ theo nghĩa vụ/ngoại lệ áp dụng.
- Dữ liệu đang được dùng cho mục đích nào và liệu quyền hạn chế/phản đối/rút lại đồng ý có áp dụng không.
- Dữ liệu được tạo hoặc chia sẻ ở đâu, có nơi nhận bên ngoài không.
- Thời hạn và cách xử lý bản sao, log, backup, điểm suy diễn và bản xuất.
- Cách chứng minh xử lý mà không tái thu quá nhiều dữ liệu của người yêu cầu.

Không nên tự áp dụng một quy tắc “mọi yêu cầu xóa đều xóa ngay” hoặc “mọi dữ liệu nghiệp vụ đều được giữ vô hạn”. Phạm vi và ngoại lệ phải được xác định theo luật và hoàn cảnh thực tế.

## 12. Đo lường trong đánh giá tác động quyền riêng tư

Các chỉ số dư thừa và bản đồ luồng là đầu vào hữu ích khi thực hiện **đánh giá tác động quyền riêng tư** (PIA/DPIA tùy khung pháp luật), đặc biệt với theo dõi hành vi quy mô lớn, dữ liệu nhạy cảm, dữ liệu trẻ em, lập hồ sơ, quyết định tự động hoặc chia sẻ phức tạp.

Cần hỏi:

1. **Mục đích:** dữ liệu và độ chi tiết được chứng minh là cần cho kết quả nào?
2. **Giải pháp thay thế:** có thể đạt cùng mục đích bằng ít trường, ít tần suất, ít thời gian hoặc dữ liệu tổng hợp hơn không?
3. **Chủ thể:** nhóm người nào bị ảnh hưởng, có người dễ chịu tổn hại không?
4. **Rủi ro:** việc giữ/thu quá nhiều có thể gây tiết lộ, theo dõi, tái nhận diện, sai lệch hoặc sử dụng ngoài mục đích không?
5. **Luồng chia sẻ:** ai nhận và dữ liệu còn ở đâu?
6. **Lưu giữ/xóa:** có cơ chế thực hiện và xác minh, bao gồm backup và bên thứ ba không?
7. **Bảo vệ:** phân quyền, mã hóa, giới hạn xuất và kiểm soát log có đủ cho mức rủi ro không?
8. **Rủi ro còn lại:** sau khi giảm dữ liệu, điều gì vẫn có thể gây hại và ai chịu trách nhiệm?

Một tỷ lệ dư thừa giảm từ 25% xuống 0% trong hợp đồng event **không tự bảo đảm rủi ro còn lại bằng 0**. Hệ thống có thể vẫn dùng dữ liệu cần thiết cho mục đích không phù hợp, dự đoán sai hoặc chia sẻ cho bên nhận chưa được đánh giá.

Các ngưỡng và yêu cầu PIA/DPIA chính thức phụ thuộc quy định đang áp dụng; khung này chỉ là công cụ phân tích thực hành.

## 13. Dashboard theo dõi chương trình giảm dữ liệu

Một dashboard tốt nên trả lời **“phạm vi nào đã được hiểu, việc dư thừa nào đã xử lý, dữ liệu mới có tái xuất hiện không?”** hơn là chỉ thể hiện số GB tiết kiệm.

### 13.1. Ví dụ scorecard minh họa

| Chỉ số | Định nghĩa | Mốc cơ sở minh họa | Mục tiêu nội bộ minh họa |
| --- | --- | ---: | --- |
| Bao phủ rà soát luồng | Luồng được xác minh / luồng đã nhận diện. | 18/24 = 75% | Rà soát 6 luồng còn lại. |
| Trường dư của event tiến độ | Trường đã xác nhận thừa / 20 trường đã rà soát. | 5/20 = 25% | 0 trường thừa còn được phát sinh. |
| Payload trung bình | Byte/event theo cách đo cố định. | 1.000 byte | 350 byte nếu nghiệp vụ và kiểm thử cho phép. |
| Kho chưa có lịch giữ | Số kho trong phạm vi chưa có thời hạn được duyệt. | 4 | Xác minh và xử lý đủ 4 kho. |
| Bản xuất tồn đọng | Tệp hoặc đường xuất không có người chịu trách nhiệm. | 7 | Đóng hoặc quản trị từng trường hợp. |
| Luồng có đường xóa kiểm chứng | Luồng phù hợp có bài kiểm tra xóa/đính chính. | 10/24 | Tăng theo kế hoạch và mức rủi ro. |
| Tái xuất hiện trường đã loại | Số lần phát hiện trường cũ trong luồng mới. | Chưa đo | Thiết lập đo ở schema/contract. |

**Toàn bộ số liệu là giả định để luyện tập**, không phải mức chuẩn ngành hay kết quả thực tế. Mục tiêu cần được đặt sau khi đánh giá rủi ro, phạm vi và khả năng triển khai.

### 13.2. Hướng dẫn diễn giải

- **Không đánh đồng giảm dung lượng với giảm rủi ro:** giảm dữ liệu không nhạy cảm có thể ít tác dụng hơn loại bỏ một trường nhạy cảm ở nơi chia sẻ rộng.
- **Không che vùng chưa kiểm kê:** dashboard phải có trạng thái “chưa rõ/đang xác minh”.
- **Không dùng mẫu số bất biến khi danh mục mở rộng:** báo cáo cả số luồng mới phát hiện.
- **Không tạo động cơ sai:** mục tiêu “càng xóa càng tốt” có thể khiến nhóm xóa dữ liệu phải giữ hoặc giảm log bảo mật dưới mức cần thiết.
- **Phân biệt phát sinh mới với tồn đọng lịch sử:** trường đã ngừng thu nhưng vẫn có thể tồn tại trong dữ liệu cũ.
- **Kiểm tra chất lượng dịch vụ:** sau khi giảm trường, chức năng, khả năng giải quyết tranh chấp và phục hồi vẫn phải hoạt động.

## 14. Các hiểu lầm và sai sót thường gặp

| Hiểu lầm | Cách hiểu chính xác |
| --- | --- |
| “Cột không được truy vấn thì xóa ngay.” | Không truy vấn là tín hiệu điều tra; có thể cần giữ cho an toàn, đối soát hoặc nghĩa vụ hợp lệ. |
| “Cột được đọc thường xuyên thì chắc chắn cần.” | Cần xét **mục đích**, người sử dụng và tính tương xứng, không chỉ tần suất đọc. |
| “Tối thiểu hóa chỉ là bớt trường nhập.” | Phải xét cả event, độ chi tiết, tần suất, sao chép, người nhận, lưu giữ và dữ liệu suy diễn. |
| “Một mã thay email nghĩa là đã ẩn danh.” | Mã có thể liên kết lại với người; bút danh hóa không mặc nhiên là ẩn danh. |
| “Giữ lâu hơn luôn tốt vì có thể cần cho AI.” | Mục đích tương lai chưa rõ không tự chứng minh sự cần thiết hoặc điều kiện giữ. |
| “Sau khi xóa ở DB chính là xong.” | Log, cache, data warehouse, bản xuất, đối tác, backup và mô hình có thể còn dữ liệu liên quan. |
| “Xóa một trường trong schema không cần kiểm thử.” | Hệ thống phụ thuộc hoặc nghĩa vụ nghiệp vụ có thể bị ảnh hưởng; cần di trú có kiểm soát. |
| “Giảm 50% GB là giảm 50% rủi ro.” | Dung lượng và tác động quyền riêng tư là hai phép đo khác nhau. |
| “Cứ ghi full payload để dễ debug.” | Có thể giữ mã tương quan, loại lỗi, trạng thái tối thiểu; payload chứa dữ liệu riêng tư cần xem xét riêng. |
| “Có backup nên không thể thực hiện yêu cầu xóa.” | Cần đánh giá nghĩa vụ, lịch backup và cơ chế bảo vệ/tái áp dụng xóa sau phục hồi. |
| “Mọi bản ghi trùng là dữ liệu thừa.” | Có bản sao cần cho phục hồi, hiệu năng hay đối soát; phải xét chức năng, giới hạn và thời hạn. |
| “Cần thu thêm dữ liệu cá nhân để đo được dữ liệu thừa.” | Thường có thể dùng schema, metadata, thống kê tổng hợp và dữ liệu thử nghiệm. |

## 15. Tình huống luyện tập

### Tình huống A — Trường số điện thoại ít được dùng

Biểu mẫu đăng ký khóa học bắt buộc điền số điện thoại. Bộ phận sản phẩm nói chỉ dùng email để xác thực; nhóm hỗ trợ cho biết đôi khi cần liên hệ qua số điện thoại khi học viên chủ động yêu cầu gọi lại.

**Câu hỏi:** Có nên xóa hoàn toàn trường số điện thoại không?

**Gợi ý:** Cần đánh giá theo mục đích. Có thể không cần bắt buộc lúc đăng ký, nhưng vẫn có thể cần **thu có điều kiện** khi học viên đề nghị gọi lại, với thông báo và điều kiện xử lý phù hợp. Cần kiểm tra nghĩa vụ nếu có, dữ liệu lịch sử, nơi chia sẻ và thời hạn lưu.

### Tình huống B — Log chứa dữ liệu nhạy cảm

Hệ thống ghi toàn bộ request vào log để debug; một request có tệp đính kèm của học viên. Log được gửi tới dịch vụ giám sát bên ngoài.

**Câu hỏi:** Rủi ro nào cao hơn phép đo dung lượng?

**Gợi ý:** Ngoài dung lượng còn có **dữ liệu riêng tư trong log, bên nhận mới, quyền truy cập và lịch giữ**. Cần ưu tiên ngừng ghi payload không cần, kiểm tra việc chia sẻ, dọn dữ liệu tồn đọng theo điều kiện áp dụng, đồng thời giữ thông tin chẩn đoán an toàn tối thiểu.

### Tình huống C — Giảm trường nhưng tính năng bị lỗi

Nhóm xóa trường thời điểm hoàn thành vì báo cáo chỉ hiển thị phần trăm. Sau phát hành, học viên không còn chứng minh được họ đã nộp đúng hạn khi hệ thống đồng bộ muộn.

**Câu hỏi:** Phương pháp đánh giá trước xóa đã thiếu gì?

**Gợi ý:** Thiếu kiểm tra **mục đích đối soát, tính toàn vẹn, tình huống ngoại lệ và phụ thuộc nghiệp vụ**. Có thể cần giữ thời điểm theo độ chính xác, thời hạn và phạm vi phù hợp, nhưng không vì thế giữ tất cả timestamp vô hạn.

### Tình huống D — Dữ liệu đã hết hạn trong nhiều kho

Lịch giữ của một loại sự kiện đã được phê duyệt. Kho chính dọn đúng lịch, còn warehouse và tệp CSV xuất năm trước chưa được kiểm kê.

**Câu hỏi:** Tỷ lệ xóa thành công nên đo như thế nào?

**Gợi ý:** Không chỉ đếm dữ liệu mất ở kho chính. Cần có phạm vi các **nơi lưu và bản sao liên quan**, cách đo theo tài sản/luồng và trạng thái xác minh; xử lý ngoại lệ hợp lệ và những phần chưa rõ riêng biệt.

### Tình huống E — Dung lượng giảm nhưng theo dõi vẫn quá mức

Một SDK nén dữ liệu tương tác từ 1 KB xuống 150 byte mỗi sự kiện, nhưng tiếp tục thu từng lần rê chuột và định danh thiết bị để xây hồ sơ từng người.

**Câu hỏi:** Có thể coi đã tối thiểu hóa thành công không?

**Gợi ý:** Không chỉ dựa vào kích thước. **Tần suất, mức chi tiết, mục đích và dữ liệu suy diễn** có thể vẫn vượt nhu cầu. Cần xem có thể bỏ sự kiện vi mô, giảm thời gian theo dõi và tránh hồ sơ không cần thiết hay không.

### Tình huống F — Dữ liệu cũ trong hệ thống AI

Nhóm ngừng gửi một thuộc tính cá nhân vào pipeline huấn luyện mới nhưng bộ dữ liệu huấn luyện cũ và mô hình đã học vẫn tồn tại.

**Câu hỏi:** Đã hoàn tất loại bỏ chưa?

**Gợi ý:** Chưa thể kết luận. Cần kiểm kê tập dữ liệu và mục đích hiện tại, quyền/điều kiện xử lý, rủi ro mô hình ghi nhớ dữ liệu cá nhân, khả năng truy xuất, lịch giữ và biện pháp giảm thiểu phù hợp. Xóa trường ở pipeline mới **không tự loại ảnh hưởng khỏi mô hình đã huấn luyện**.

## 16. Danh sách kiểm tra áp dụng trong dự án

Trước khi tuyên bố một hạng mục “đã loại bỏ dữ liệu thừa”, nhóm nên xác nhận:

- [ ] Mục đích xử lý và phạm vi đánh giá của tập dữ liệu/luồng đã được xác định.
- [ ] Đã kiểm kê các nguồn thu, hệ thống xử lý, bản sao, dữ liệu suy diễn và nơi nhận quan trọng.
- [ ] Có bằng chứng phân loại **cần thiết / cần có điều kiện / chưa rõ / thừa / phải giữ hợp lệ**.
- [ ] Đã đo theo nhiều chiều: loại dữ liệu, độ chi tiết, tần suất, thời hạn, người nhận và bản sao.
- [ ] Mỗi KPI có đơn vị, mẫu số, kỳ đo, nguồn và giới hạn diễn giải.
- [ ] Số liệu “chưa kiểm kê” và “chưa xác minh” không bị tính như bằng 0.
- [ ] Đã xem xét nghĩa vụ lưu giữ, ngoại lệ, yêu cầu tranh chấp và phụ thuộc nghiệp vụ trước khi xóa.
- [ ] Có kế hoạch ngừng thu/ghi dữ liệu thừa tại **nguồn phát sinh**, không chỉ dọn kho lịch sử.
- [ ] Có kế hoạch tương thích API, schema, job ETL, dashboard và mô hình phụ thuộc.
- [ ] Đã rà soát kho chính, log, cache, queue, chỉ mục, warehouse, bản xuất, backup và bên thứ ba.
- [ ] Có cách bảo vệ/tái áp dụng trạng thái đính chính/xóa/hạn chế khi phục hồi từ sao lưu.
- [ ] Đã cập nhật data flow map, data lineage, chính sách lưu giữ và thông báo khi cần.
- [ ] Đã kiểm thử chức năng, an toàn thông tin và khả năng thực hiện quyền của chủ thể dữ liệu.
- [ ] Kết quả giảm dữ liệu đã được **đối chiếu trước/sau**, phân biệt dữ liệu mới với tồn đọng.
- [ ] Hợp đồng dữ liệu và quy trình phát hành có kiểm soát ngăn trường thừa tái xuất hiện.
- [ ] Đã đánh giá tác động quyền riêng tư khi rủi ro hoặc điều kiện xử lý đòi hỏi.
- [ ] Có chủ sở hữu, bằng chứng xác minh và thời điểm rà soát lại.

## 17. Tổng kết

**Đo lường dữ liệu thừa** là xác định và lượng hóa phần dữ liệu **không cần hoặc vượt nhu cầu** của một mục đích xử lý cụ thể, theo nhiều chiều hơn số trường và dung lượng. Những chỉ số hữu ích gồm tỷ lệ trường thừa trên phạm vi đã rà soát, mức bao phủ kiểm kê, byte payload dư, dữ liệu lưu quá hạn, bản sao không kiểm soát và khả năng xử lý dữ liệu liên quan trong các hệ thống phụ thuộc.

**Loại bỏ dữ liệu thừa** phải đi từ **ngừng thu hoặc tạo dữ liệu mới**, qua di trú phụ thuộc, đến xử lý dữ liệu lịch sử, bản sao, hệ thống bên thứ ba, retention và sao lưu; sau đó **xác minh kết quả và ngăn tái phát**. Quy trình cần tôn trọng những nghĩa vụ giữ hợp lệ, bảo đảm hoạt động đúng và hỗ trợ quyền của chủ thể dữ liệu.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, đây là một cách áp dụng thực chất **Privacy by Design**: chỉ thu và tạo dữ liệu đủ cho mục đích, chia sẻ trong phạm vi cần thiết, minh bạch về hoạt động, lưu giữ có hạn và đánh giá tác động khi cần. **Không phải xóa được bao nhiêu GB là thành công, mà là chứng minh được dữ liệu còn lại có mục đích, giới hạn, người chịu trách nhiệm và thời hạn phù hợp.**
