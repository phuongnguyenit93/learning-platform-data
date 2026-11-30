# Sử dụng theo mục đích đã khai báo

> **Chương:** Sử dụng dữ liệu nội bộ  
> **Phạm vi:** Quản trị cách nhân viên, hệ thống, API, bộ phận phân tích và các dịch vụ nội bộ sử dụng dữ liệu cá nhân **đúng mục đích đã xác định và được thông tin phù hợp**, không tự mở rộng sang nhu cầu khác vì dữ liệu có sẵn. Bài học liên kết giới hạn mục đích, tối thiểu hóa, minh bạch, căn cứ xử lý, Privacy by Design/Default, phân quyền, chia sẻ, lưu giữ, xóa, quyền của chủ thể và đánh giá rủi ro privacy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **sử dụng theo mục đích đã khai báo (purpose limitation)** và lý do việc có dữ liệu hoặc quyền đọc không tự tạo quyền dùng dữ liệu cho mục đích bất kỳ.
2. Phân biệt **mục đích được xác định, mục đích đã thông báo, hoạt động xử lý được phê duyệt, căn cứ pháp lý, quyền kỹ thuật và sự đồng ý**; hiểu các thành phần này cần liên kết nhưng không thay thế cho nhau.
3. Mô tả các tình huống dùng dữ liệu nội bộ đúng mục đích, vượt mục đích, sử dụng thứ cấp, sử dụng có điều kiện và tình huống phải tạm dừng để đánh giá.
4. Xây dựng bảng **purpose → activity → field → actor → operation → recipient → retention → rights** cho một ứng dụng thực tế.
5. Đánh giá việc tái sử dụng dữ liệu cho phân tích, báo cáo, marketing, machine learning/AI, kiểm thử, bảo mật hoặc nghiên cứu; biết rằng tính tương thích của mục đích phụ thuộc khung pháp luật và hoàn cảnh.
6. Triển khai kiểm soát **purpose-aware authorization**, field allowlist, DTO, scoped query, policy registry, event/consent gate và audit minimization trong Java/Spring Boot/PostgreSQL.
7. Thiết kế quy trình review khi thêm mục đích, nguồn dữ liệu, người nhận, thuật toán, thời hạn lưu hoặc nhóm chủ thể; phối hợp Data Owner, Privacy Owner, Legal, Security và Engineering.
8. Kiểm thử việc sử dụng đúng mục đích trên UI, API, worker, analytics, log, queue, vendor và backup; xử lý yêu cầu sửa/xóa, phản đối hoặc rút đồng ý trong phạm vi áp dụng.

## 1. Có quyền truy cập không có nghĩa được quyền dùng cho mọi mục đích

Một nền tảng học tập thu **email** để tạo tài khoản, gửi thông tin khóa học, lưu **tiến độ học** để người học học tiếp và ghi **log đăng nhập** để phát hiện bất thường.

Ba nhóm nội bộ cùng muốn sử dụng những dữ liệu đó:

- Nhóm **Learning** muốn hiển thị tiến độ của chính học viên.
- Nhóm **Marketing** muốn ghép tiến độ và email để gửi quảng cáo khóa học.
- Nhóm **Analytics** muốn xuất toàn bộ lịch sử đăng nhập, điểm kiểm tra và các bài học đã xem sang công cụ bên thứ ba để huấn luyện mô hình dự đoán.

Kỹ sư có thể viết một câu SQL lấy dữ liệu từ mọi bảng. Nhưng **khả năng truy cập vật lý/kỹ thuật không chứng minh mục đích mới được phép**. Dữ liệu tiến độ được lưu để hỗ trợ học tập không tự trở thành dữ liệu quảng cáo. Log dùng để phát hiện gian lận không tự được dùng để theo dõi năng suất của từng nhân viên hoặc lập hồ sơ hành vi học viên.

**Nguyên tắc trung tâm:**

> Mỗi lần sử dụng dữ liệu cá nhân phải gắn với **mục đích cụ thể và điều kiện xử lý phù hợp**. Việc dữ liệu đã được thu, đã xuất hiện trong database hoặc được một nhân viên xem hợp lệ ở nhiệm vụ khác **không tự cho phép tái sử dụng cho mục đích mới**.

### 1.1. "Đã khai báo" nghĩa là gì?

Ở đây, “đã khai báo” không chỉ là gõ tên mục đích vào một cột `purpose`. Trong một hệ thống có trách nhiệm, mục đích cần:

- **Xác định:** rõ ràng, cụ thể và được chủ sở hữu nghiệp vụ chứng minh nhu cầu.
- **Đánh giá:** có cơ sở và điều kiện xử lý phù hợp theo pháp luật áp dụng, không giả định mọi mục đích đều dựa vào consent.
- **Minh bạch:** được thông tin cho chủ thể theo nội dung, thời điểm và phương thức luật yêu cầu; thông tin phải khớp luồng thực.
- **Giới hạn:** mỗi dữ liệu, hệ thống, actor, bên nhận và thời hạn dùng tương xứng với mục đích.
- **Thực thi:** policy và code ngăn sử dụng ngoài phạm vi, kể cả ở tác vụ nền.
- **Rà soát:** khi có thay đổi mục đích, công nghệ, người nhận hoặc hoàn cảnh pháp luật.

Việc **công bố** một mục đích rộng không tự làm cho mọi xử lý thuộc mục đích ấy hợp pháp hoặc cần thiết. Cũng không thể âm thầm thực hiện mục đích mới rồi sửa thông báo sau để hợp thức hóa quá khứ.

### 1.2. Kết quả học tập mong muốn

Sau bài này, khi nghe “Team chúng ta đã có dữ liệu đó rồi”, hãy hỏi:

> “Dữ liệu được thu cho mục đích gì, hoạt động mới có thuộc phạm vi được phép không, ai sẽ dùng trường nào và vì sao, người có dữ liệu đã được thông tin thế nào, điều kiện pháp lý và quyền của họ được bảo đảm ra sao?”

## 2. Giới hạn mục đích khác với việc chỉ có một mục đích duy nhất

Một dữ liệu có thể được xử lý cho **nhiều mục đích hợp lệ**, nếu mỗi mục đích có điều kiện và giới hạn phù hợp. Nguyên tắc không phải “email chỉ được dùng một lần”, mà là **không trộn các mục đích và căn cứ khác nhau thành một quyền sử dụng toàn bộ**.

| Dữ liệu | Mục đích ví dụ | Có phải cùng hoạt động? | Điều phải xem |
| --- | --- | --- | --- |
| Email | Xác nhận tài khoản | Một mục đích phục vụ tài khoản | Căn cứ, độ cần thiết, notice và retention |
| Email | Gửi thông báo bài học đã đăng ký | Hoạt động dịch vụ liên quan nhưng cần xác định riêng | Người nhận, tần suất và phạm vi |
| Email | Gửi quảng cáo khóa học không liên quan | Mục đích tiếp thị có điều kiện riêng | Quy định tiếp thị, lựa chọn/phản đối khi áp dụng |
| Tiến độ học | Hiển thị cho chính học viên | Mục đích cung cấp dịch vụ | Object authorization, tính chính xác |
| Tiến độ học | Thống kê số lượt hoàn thành | Hoạt động phân tích có thể giảm định danh | Có thực sự cần ID cá nhân không? |
| Tiến độ học | Chấm điểm khả năng bỏ học | Tạo hồ sơ/suy luận mới | Mục đích, tác động, chất lượng, quyền, PIA/DPIA khi cần |
| Log đăng nhập | Điều tra đăng nhập bất thường | Mục đích an ninh | Trường tối thiểu, hạn lưu và quyền |
| Log đăng nhập | Đánh giá năng suất học viên để xếp hạng | Mục đích khác với an ninh | Không tự coi được phép vì log đã tồn tại |

**Đường biên nằm ở mục đích và hoạt động xử lý**, không nằm đơn thuần ở tên bảng. Một cột email có thể phục vụ hai purpose khác nhau với **những điều kiện và thời hạn xử lý khác nhau**.

### 2.1. Mục đích quá mơ hồ không bảo đảm giới hạn thực chất

Các mô tả như “cải thiện trải nghiệm”, “vận hành doanh nghiệp”, “phát triển dịch vụ” có thể không đủ cụ thể để quyết định:

- Có thật sự cần vị trí chính xác hay chỉ mã khu vực?
- Có thể dùng dữ liệu tổng hợp thay vì hồ sơ cá nhân?
- Có được gửi dữ liệu cho một nhà cung cấp AI mới không?
- Có thể tiếp tục sử dụng sau khi người dùng đóng tài khoản?
- Có tạo ra hồ sơ suy luận làm thay đổi cách đối xử với cá nhân không?

Mục đích hữu ích hơn là: “đếm tỷ lệ hoàn thành bài theo khóa và tuần để điều chỉnh nội dung, ưu tiên dùng dữ liệu tổng hợp” thay vì “phân tích để cải thiện”.

## 3. Phân biệt các lớp quản trị để tránh "đã khai báo" hình thức

| Thành phần | Chức năng | Không chứng minh điều gì? |
| --- | --- | --- |
| **Business purpose** | Vì sao tổ chức muốn xử lý | Chưa đủ để khẳng định xử lý hợp pháp hoặc cần toàn bộ dữ liệu |
| **Processing activity** | Hành động cụ thể: thu, lưu, dùng, phân tích, xuất, chia sẻ | Chưa nói đủ ai được thực hiện và điều kiện nào |
| **Lawful basis/condition review** | Đánh giá căn cứ và điều kiện pháp luật liên quan | Không có nghĩa tự miễn tối thiểu hóa, minh bạch, bảo mật |
| **Privacy notice** | Thông tin cho chủ thể về xử lý và quyền | Không tự cấp quyền dùng dữ liệu hay tạo consent |
| **Consent/preference**, nếu cần | Lựa chọn có điều kiện, phạm vi, bằng chứng và hiệu lực | Không biến mọi dữ liệu/hoạt động thành được phép |
| **Purpose/data catalog** | Mô tả mục đích, trường, nguồn, owner, bên nhận | Metadata không tự chứng minh code hoạt động đúng |
| **Access control** | Ai được đọc/sửa tài nguyên nào | Quyền đọc không tự là quyền sử dụng cho mục đích thứ cấp |
| **Retention policy** | Khi nào dữ liệu không còn cần và xử lý cuối vòng đời | Không thể lấy “cần lưu chứng từ” để giữ dữ liệu marketing vô hạn |
| **PIA/DPIA**, khi áp dụng | Đánh giá rủi ro và biện pháp bảo vệ | Không tự tạo căn cứ pháp lý nếu điều kiện chưa có |

Một quy trình trưởng thành liên kết các lớp này theo **mục đích và hoạt động thực tế**, thay vì điền chung một giá trị `PRIVACY_APPROVED=true`.

### 3.1. Phạm vi pháp luật

Trong GDPR của Liên minh châu Âu, Điều 5(1)(b) mô tả nguyên tắc thu thập vì những mục đích xác định, rõ ràng và hợp pháp, và không xử lý tiếp theo cách không tương thích với các mục đích đó. Các quy tắc về xử lý tiếp, bao gồm việc xem tính tương thích khi có liên quan, có cấu trúc và điều kiện riêng; ví dụ Điều 6(4) cùng các quy định liên quan.

**Không áp dụng cơ học GDPR cho mọi hệ thống ở Việt Nam**. Phải xác định luật hiện hành, vai trò tổ chức, địa bàn, loại dữ liệu, ngành và thời điểm. Quy tắc về nghiên cứu/lưu trữ/thống kê, dữ liệu đặc biệt, thông báo, consent hoặc hạn chế quyền có thể khác giữa các khung pháp luật. Bài học dạy **phương pháp kiểm soát mục đích**, không đưa ra phán đoán pháp lý cho một dự án cụ thể.

## 4. Cách viết một mục đích đủ tốt để quản trị

Mỗi purpose nên có ít nhất:

1. **Kết quả cụ thể** muốn đạt: gửi vé, duy trì tiến độ, ngăn truy cập trái phép.
2. **Nhóm chủ thể**: học viên, khách đăng ký sự kiện, nhân viên, đối tác cá nhân.
3. **Trường dữ liệu cần** và trường không cần.
4. **Hoạt động**: đọc, cập nhật, tổng hợp, xuất, gửi, phân tích, tạo suy luận.
5. **Người/bộ phận dùng dữ liệu** và các vai trò cần tham gia.
6. **Nguồn và hệ thống** có chứa dữ liệu.
7. **Bên nhận hoặc dùng tiếp** nếu có.
8. **Căn cứ/điều kiện đã rà soát**, notice và lựa chọn/đồng ý nếu cần.
9. **Retention** và cách đáp ứng quyền chủ thể.
10. **Owner, phiên bản, thời điểm hiệu lực và trigger review**.

### 4.1. Từ mô tả chung tới mục đích có thể kiểm chứng

**Mô tả mơ hồ:** “Dùng dữ liệu học viên để tối ưu nền tảng.”

**Mô tả cụ thể hơn:** “Tính số lượng học viên hoàn thành từng bài theo tuần, theo khóa học, để xác định nội dung có tỷ lệ hoàn thành thấp; ưu tiên báo cáo tổng hợp không chứa email hay danh tính khi đủ mục tiêu.”

Mô tả thứ hai cho phép QA hỏi được:

- Tại sao cần email nếu chỉ đếm người?
- Có giới hạn số người trong từng nhóm báo cáo để tránh suy ra danh tính không?
- Nhân viên phân tích có được tải dữ liệu chi tiết hay chỉ xem aggregate?
- Báo cáo có cần giữ mã người học lâu dài không?
- Có mở rộng sang phân loại cá nhân rồi gửi quảng cáo không? Nếu có, đó là hoạt động mới cần review.

### 4.2. Không nhầm mục đích với tên service

Tên service `analytics-service`, `crm-service`, `ai-platform` không phải purpose. Một service có thể thực hiện nhiều hoạt động với **quy tắc riêng**. Ngược lại, một mục đích có thể đi qua nhiều service và bên nhận.

Vì vậy `purpose_id` nên biểu thị **mục tiêu nghiệp vụ được đánh giá**, không chỉ sao chép tên repository hoặc bảng DB.

## 5. Data flow cho thấy dữ liệu thực sự được dùng ở đâu

```mermaid
flowchart TD
    USER[Học viên] --> UI[Web / Mobile]
    UI --> API[Learning API]
    API --> DB[(Profile & Progress DB)]
    API --> LOG[(Security / Operations Logs)]
    DB --> PROGRESS[Hiển thị tiến độ của chính học viên]
    DB --> REPORT[Thống kê tổng hợp theo khóa]
    DB --> MODEL{Mục đích AI mới?}
    MODEL -->|Chưa được rà soát| BLOCK[Chưa chuyển dữ liệu]
    MODEL -->|Đủ điều kiện| APPROVED[Pipeline được phê duyệt]
    DB --> MAIL{Mục đích bản tin?}
    MAIL -->|Chưa đủ điều kiện| STOP[Không gửi]
    MAIL -->|Đủ điều kiện| SENDER[Sender đúng phạm vi]
    DB --> BACKUP[(Backup / Archive)]
    DB --> RIGHTS[DSAR và lifecycle]
    PREG[Purpose + Data Catalog] -.-> API
    PREG -.-> REPORT
    PREG -.-> MODEL
    PREG -.-> MAIL
    PREG -.-> RIGHTS
```

Chỉ kiểm tra bảng dữ liệu chính là chưa đủ:

- UI hoặc SDK có thể thu và gửi thêm dữ liệu trước khi API xử lý.
- Queue có thể chứa payload đầy đủ và worker có thể dùng lại sau khi người dùng rút lựa chọn.
- Warehouse chứa dữ liệu kết hợp từ nhiều purpose.
- APM/log có thể tạo bản sao thông tin ngoài mục đích vận hành.
- Backup hoặc archive có thể giữ dữ liệu sau khi hoạt động chính kết thúc.
- Một nhà cung cấp có thể dùng dữ liệu theo mục đích độc lập nếu không bị kiểm soát.

Một đánh giá mục đích đáng tin cần **đối chiếu sơ đồ với request, event, schema, query và vendor thật**, không chỉ mô tả mong muốn.

## 6. Phân loại sử dụng dữ liệu nội bộ

| Hoạt động | Trạng thái quyết định ban đầu cần xem | Lý do |
| --- | --- | --- |
| Học viên xem tiến độ của mình | Có thể thuộc scope dịch vụ đã đánh giá | Đúng mục đích nhưng vẫn cần xác thực và object authorization |
| Giảng viên được phân công xem tiến độ lớp mình | Có điều kiện theo vai trò và nhóm người | Cần nhiệm vụ thật, giới hạn lớp/field |
| Nhân viên hỗ trợ mở ticket mình đang giải quyết | Có thể thuộc scope hỗ trợ | Không tự cho phép xem ticket của người khác |
| Nhóm vận hành đếm lượt hoàn thành theo tuần | Xem scope báo cáo, khả năng tổng hợp | Không tự cần email, địa chỉ, device ID |
| Nhóm Marketing tải toàn bộ email khách để quảng cáo | Mục đích khác, cần đánh giá riêng | Không được suy từ quyền CRM |
| Data Scientist đưa log vào notebook cá nhân | Cần review nguồn, purpose và nơi xử lý | Môi trường thử nghiệm cũng là sử dụng dữ liệu |
| AI vendor nhận dữ liệu học tập thô | Mục đích/bên nhận mới, đánh giá tương ứng | Không được tự mở vì SDK có nút import |
| Security team phân tích IP để phát hiện tấn công | Có thể thuộc mục đích bảo mật độc lập | Giới hạn trường, quyền và thời hạn |
| Giữ chứng từ phải lưu theo nghĩa vụ đã xác minh | Mục đích/nghĩa vụ riêng | Không dùng chứng từ để tiếp thị |
| Nhân viên xem hồ sơ bạn bè vì tò mò | Không phù hợp nhiệm vụ | Truy cập sai mục đích dù tài khoản có quyền đọc rộng |

**Không dùng một nhãn “internal” để suy tất cả đều an toàn.** Nội bộ là vị trí tổ chức của người truy cập, **không phải căn cứ xử lý**. Cũng không mặc định mọi use case nội bộ là cần consent: điều kiện phải xác định theo purpose và luật áp dụng.

## 7. Ma trận purpose-to-field cho nền tảng học tập

Đây là một mẫu học tập, **không phải kết luận căn cứ pháp lý** cho một sản phẩm cụ thể.

| Purpose ID | Mục đích cụ thể | Dữ liệu có thể cần | Actor/consumer | Những dữ liệu không tự cần |
| --- | --- | --- | --- | --- |
| `account_sign_in` | Xác thực và quản lý phiên | Định danh tài khoản, chứng thực, trạng thái phiên | Auth Service | Tiến độ, thông tin sức khỏe, danh bạ |
| `show_my_progress` | Hiển thị tiến độ học của chủ thể | `learner_ref`, `lesson_id`, `completion_status` | Learning API | Địa chỉ nhà, lịch sử giao dịch khác |
| `teacher_assigned_review` | Giảng viên hỗ trợ người học trong lớp được giao | Dữ liệu tiến độ thuộc lớp phù hợp | Assigned Teacher Service | Toàn bộ học viên của mọi tenant |
| `weekly_course_report` | Đếm hoàn thành theo khóa và tuần | `course_id`, mốc thời gian, số lượng | Reporting Service | Email, số điện thoại, địa chỉ |
| `account_security` | Phát hiện bất thường đăng nhập | Thời điểm, sự kiện, metadata cần theo chính sách | Security Operations | Nội dung học, đơn hàng nếu không cần |
| `optional_newsletter` | Gửi tin về nội dung không thuộc thông báo dịch vụ | Email và lựa chọn/căn cứ riêng | Marketing Sender | Điểm số, thông tin nhạy cảm |
| `dropout_prediction` | Dự đoán nguy cơ bỏ học | Chưa xác định, phải review sự cần thiết | Model Pipeline sau review | Không tự dùng mọi dữ liệu đã thu |
| `vendor_course_statistics` | Cung cấp số liệu tổng hợp theo hợp đồng | Chỉ aggregate được duyệt | Vendor Reporting API | Tập profile cá nhân thô |

Nếu API `/learning-progress` được dùng cho giảng viên và học viên, vẫn phải kiểm tra **mục đích và đối tượng** theo từng caller. Không dùng cùng một DTO chứa toàn bộ dữ liệu cho mọi consumer.

### 7.1. Cùng field nhưng khác quyền và thời hạn

`learner_ref` có thể cần trong DB tiến độ để liên kết bài học, nhưng không cần xuất ra dashboard thống kê. `email` có thể cần cho thông báo dịch vụ, nhưng một chiến dịch tiếp thị có cơ sở, notice, lựa chọn và thời hạn riêng.

Đừng lấy lý do “field này hợp lệ ở purpose A” làm lý do tự động đưa nó vào purpose B.

## 8. Purpose limitation phải đi cùng data minimization

Giới hạn mục đích trả lời **“dùng để làm gì?”**; tối thiểu hóa trả lời **“phải dùng bao nhiêu và chi tiết tới mức nào?”**. Hai nguyên tắc hỗ trợ nhau.

Ví dụ purpose “đánh giá hiệu quả bài học” chưa chứng minh cần:

- Email của từng học viên.
- GPS và thông tin thiết bị.
- Tất cả lịch sử tìm kiếm.
- Dữ liệu thanh toán.
- Dữ liệu sức khỏe hoặc thông tin nhạy cảm.
- Toàn bộ văn bản bài làm có danh tính.

Nếu chỉ cần **số người hoàn thành từng bài**, có thể thiết kế một báo cáo tổng hợp thay cho xuất dữ liệu cá nhân thô. Cần đánh giá nhóm quá nhỏ và khả năng suy ra danh tính nếu kết quả sẽ được chia sẻ rộng.

### 8.1. Giảm dữ liệu theo nhiều chiều

| Chiều | Câu hỏi | Hướng giảm phù hợp |
| --- | --- | --- |
| **Loại trường** | Có cần trường này không? | Bỏ hoặc thay bằng tín hiệu ít thông tin hơn |
| **Độ chính xác** | Có cần chính xác đến từng giây, vị trí GPS? | Nhóm thời gian, khu vực khi đủ mục đích |
| **Tần suất** | Có cần thu mỗi lần click? | Sự kiện cần hoặc tổng hợp theo khoảng |
| **Số chủ thể** | Có cần toàn bộ dân số người dùng? | Chỉ nhóm liên quan/tập mẫu được đánh giá |
| **Phạm vi người xem** | Ai cần biết thông tin thô? | Projection, role/object permission |
| **Thời gian lưu** | Cần dữ liệu định danh bao lâu? | TTL, disposition theo purpose |
| **Bên nhận** | Có phải chuyển nguyên bảng? | Contract, DTO, aggregate hoặc tính toán tại nguồn |

**Ẩn tên bằng UUID** không tự biến dữ liệu thành vô danh nếu UUID liên kết được tới cá nhân. Cần đánh giá tái nhận diện khi định chia sẻ hoặc xuất bản kết quả.

## 9. Purpose-based authorization: phân quyền không chỉ dựa vào role

Một nhân viên hỗ trợ có thể có `ROLE_SUPPORT`, nhưng không vì vậy được đọc mọi hồ sơ học viên. Một hệ thống có thể cần đồng thời:

- **Actor:** người/service thật, được xác thực.
- **Purpose:** hoạt động đã được xác định.
- **Operation:** đọc, sửa, tổng hợp, export, gửi.
- **Resource:** ticket, lớp, học viên, đơn hàng cụ thể.
- **Fields:** trường thực sự cần cho thao tác.
- **Context:** nhiệm vụ được giao, tenant, thời gian, trạng thái.
- **Condition:** quy tắc privacy, lựa chọn đang có hiệu lực, các yêu cầu riêng.
- **Recipient:** endpoint hoặc bên nhận nếu dữ liệu được chuyển ra ngoài.

### 9.1. Ví dụ “nhân viên có quyền nhưng sai mục đích”

Một nhân viên hỗ trợ có quyền đọc hồ sơ học viên để xử lý ticket. Sau khi giải quyết, họ xuất email và điểm học tập để tạo danh sách tiếp thị riêng.

Ở đây có thể không có sự cố hacker; nhưng hoạt động **thay đổi mục đích sử dụng và vượt phạm vi nhiệm vụ**.

Cần control ở nhiều lớp:

1. Chỉ cho mở hồ sơ đang liên quan nhiệm vụ được giao.
2. Trả đúng trường theo loại ticket.
3. Không cấp quyền export hàng loạt cho mọi nhân viên hỗ trợ.
4. Tách endpoint báo cáo/marketing và kiểm tra policy cho purpose riêng.
5. Audit phù hợp để phát hiện truy cập bất thường mà không log bản sao PII thừa.
6. Quy trình kỷ luật/khắc phục theo chính sách nội bộ khi truy cập sai.

### 9.2. Một JWT có role không mang theo bằng chứng mọi mục đích

JWT hoặc OAuth scope có thể hỗ trợ phân quyền, nhưng **không thay thế quyết định về mục đích xử lý**. `scope=read:users` chưa biết:

- Có nhiệm vụ nào thật?
- Có được đọc tài khoản cụ thể này không?
- Trường nào cần?
- Có được xuất dữ liệu sang đối tác?
- Điều kiện xử lý thay đổi hay bị rút lại chưa?

Không nên coi một token rộng còn hiệu lực là lý do tiếp tục một luồng đã không còn mục đích phù hợp.

## 10. Sử dụng tiếp dữ liệu: không mặc định cấm cũng không mặc định cho phép

**Secondary use/further processing** là việc dùng dữ liệu đã có cho một mục đích khác so với mục đích ban đầu. Phải xem mục đích mới theo **khung luật và các điều kiện thực tế**.

Tình huống thường gặp:

- Email giao dịch → bản tin tiếp thị.
- Dữ liệu học tập → chấm điểm có nguy cơ bỏ học.
- Dữ liệu thanh toán → xếp hạng khách hàng cho quảng cáo.
- Log an ninh → theo dõi năng suất nhân viên.
- Bản ghi chăm sóc khách hàng → huấn luyện mô hình ngôn ngữ.
- Vị trí tìm cửa hàng → tạo lịch sử đi lại lâu dài.
- Dữ liệu được thu cho khảo sát → chia sẻ cho đối tác nghiên cứu.

Không có nguyên tắc “mọi mục đích mới đều cần đồng ý” áp dụng cho mọi hệ thống; cũng không có nguyên tắc “cùng công ty nên dùng tiếp được”. Khi luật có cơ chế đánh giá tính tương thích hoặc căn cứ khác cho sử dụng tiếp, phải **thực sự thực hiện đánh giá**, không tự kết luận dựa vào một từ khóa chung.

### 10.1. Các câu hỏi đánh giá mục đích mới

1. Mục đích ban đầu được mô tả và thông tin thế nào?
2. Mục đích mới cụ thể ra sao, có liên hệ thực chất hay là một mục đích độc lập?
3. Mối quan hệ và hoàn cảnh thu dữ liệu khiến chủ thể **có thể kỳ vọng** việc dùng tiếp đến mức nào?
4. Loại dữ liệu, đặc biệt dữ liệu nhạy cảm, dữ liệu về trẻ em hoặc dữ liệu suy luận, có gì cần quan tâm?
5. Mức ảnh hưởng có thể có tới cá nhân: giám sát, kỳ thị, mất quyền kiểm soát, quyết định bất lợi?
6. Đã có biện pháp bảo vệ nào: giảm trường, giả danh hóa phù hợp, quyền, tách hệ thống, lưu ngắn, tổng hợp?
7. Căn cứ và các điều kiện pháp luật áp dụng cho xử lý tiếp là gì, có quy định đặc thù/ngoại lệ nào?
8. Có phải cập nhật notice, lấy lựa chọn mới hoặc thực hiện quyền liên quan trước khi xử lý không?
9. Có người nhận, địa bàn xử lý, nhà thầu phụ hoặc thuật toán mới không?
10. Ai đã phê duyệt và lưu bằng chứng cho quyết định đó?

**Khi câu trả lời còn thiếu**, không bật luồng xử lý mới chưa được duyệt, thay vì chèn một purpose ID chung `improve_service` để vượt gate.

### 10.2. Lưu ý về nghiên cứu và thống kê

Trong một số khung pháp lý, mục đích lưu trữ vì lợi ích công, nghiên cứu khoa học/lịch sử hoặc thống kê có quy tắc, điều kiện hay biện pháp bảo vệ riêng. **Không gắn nhãn “nghiên cứu” để tự miễn tất cả nghĩa vụ**. Thống kê nội bộ dùng dashboard không mặc nhiên có quyền giữ định danh vô thời hạn. Cần xác định mục đích thật, dữ liệu cần, phương án tổng hợp, các nghĩa vụ và bảo vệ phù hợp.

## 11. Quy trình quyết định khi bộ phận khác xin dùng dữ liệu

```mermaid
flowchart TD
    REQ[Yêu cầu sử dụng dữ liệu] --> SPEC[Mô tả actor, mục đích, hoạt động, field và nhóm chủ thể]
    SPEC --> OWNER[Data Owner kiểm tra nhu cầu và phương án ít dữ liệu]
    OWNER --> EXIST{Đã có processing activity được duyệt phù hợp?}
    EXIST -->|Có| MATCH[Đối chiếu scope/role/field/resource/retention]
    MATCH --> COND{Đáp ứng điều kiện hiện hành?}
    COND -->|Có| ENFORCE[Cho phép đúng phần với kiểm soát runtime]
    COND -->|Không| BLOCK[Không thực thi; làm rõ hoặc review]
    EXIST -->|Không| PRIV[Privacy/Legal xem mục đích mới, luật, notice, quyền, risk]
    PRIV --> RISK{Cần chỉnh thiết kế hoặc bổ sung đánh giá?}
    RISK -->|Có| REDUCE[Giảm dữ liệu / mục đích / người nhận, PIA-DPIA nếu cần]
    REDUCE --> PRIV
    RISK -->|Đủ điều kiện| APPROVE[Quyết định có thẩm quyền, version/effective date]
    APPROVE --> IMPLEMENT[Triển khai policy, DTO, authz, retention và test]
    IMPLEMENT --> ENFORCE
    BLOCK --> SPEC
    ENFORCE --> MONITOR[Audit tối thiểu, rights, theo dõi và review]
```

Lưu đồ là quy trình quản trị minh họa. **Việc đã có một policy** chỉ cho phép xử lý trong đúng phạm vi và khi **những điều kiện tại thời điểm thực hiện còn hiệu lực**. Quyết định `APPROVED` không phải giấy phép lâu dài cho mọi field sẽ xuất hiện trong tương lai.

### 11.1. Kết quả quyết định nên rõ ràng

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `PERMIT_SCOPED` | Dùng đúng mục đích, dữ liệu, người dùng và điều kiện đã duyệt | Thực hiện với field limit, authz và audit phù hợp |
| `CONDITIONAL` | Cần đủ điều kiện bổ sung như lựa chọn hợp lệ hoặc cấp quyền theo nhiệm vụ | Không thực thi trước khi xác minh |
| `REVIEW_REQUIRED` | Mục đích, căn cứ, scope hoặc bên nhận chưa rõ | Đưa qua quy trình đánh giá; không tự cho phép |
| `DENY` | Vượt scope, có điều cấm hoặc không được phép theo quyết định áp dụng | Chặn và cung cấp cách yêu cầu lại nếu phù hợp |
| `SUSPENDED` | Luồng đã có bị đình chỉ do điều kiện/rủi ro | Ngừng trong đúng phạm vi, điều tra và khắc phục |

“Chưa rõ” không có nghĩa “được phép cho thuận tiện” và cũng không tự chứng minh đã có hành vi vi phạm. Nó là tín hiệu phải **giải quyết thông tin thiếu trước khi mở luồng mới**.

## 12. Consent, preference và các căn cứ xử lý độc lập

Giới hạn mục đích **không đồng nhất** với việc có một checkbox “Tôi đồng ý”. Một hệ thống có thể xử lý dữ liệu trong những hoàn cảnh có căn cứ pháp lý khác nhau theo luật áp dụng.

### 12.1. Ba tình huống cần tách

**Thông báo dịch vụ:** Hệ thống gửi email xác nhận đăng ký khóa học trong phạm vi chức năng đã chọn. Cần đánh giá căn cứ, thông tin và các điều kiện liên quan; không tự phụ thuộc vào đồng ý tiếp thị.

**Bản tin tùy chọn:** Nếu hoạt động được thiết kế dựa vào consent, hệ thống cần bằng chứng phù hợp cho **mục đích bản tin**, không suy từ việc người dùng chấp nhận điều khoản tài khoản.

**Log bảo mật:** Một số xử lý bảo mật có thể có cơ sở hoặc nghĩa vụ độc lập. Không tự buộc việc phát hiện tấn công phụ thuộc consent bản tin; vẫn phải giảm trường và giữ đúng hạn.

### 12.2. Một cờ consent không bao trùm mọi purpose

```text
subject_ref + purpose_id + context + effective_state
```

thường hữu ích hơn:

```text
subject_ref + consent=true
```

Một `consent=true` không nói rõ người dùng cho phép mục đích nào, phiên bản nội dung gì, phạm vi nào hoặc đã rút lại một phần chưa.

Tuy nhiên, **không ép mọi hoạt động ghi consent** nếu nó có căn cứ xử lý khác đã được xác minh. Cần **purpose gate** theo từng hoạt động chứ không dùng một điều kiện duy nhất cho toàn bộ hệ thống.

### 12.3. Người dùng rút lựa chọn, worker không được dựa vào cache cũ

Ví dụ:

```text
09:00  Người dùng chọn nhận bản tin
09:05  Hệ thống lên lịch chiến dịch
10:00  Người dùng rút đồng ý hoặc thực hiện lựa chọn ngừng
10:10  Sender chuẩn bị gửi từ queue cũ
```

Tại 10:10, worker phải đánh giá **trạng thái và điều kiện hiện hành** cho purpose bản tin; không tự gửi vì một snapshot được tạo trước lúc rút. Các cơ chế đồng bộ phải có độ mới, retry, idempotency và đối soát nhà cung cấp phù hợp.

## 13. Sử dụng dữ liệu trong phân tích, warehouse và BI

Data warehouse thường gom nhiều nguồn: CRM, hoạt động học, log an ninh, thanh toán và ticket. **Hợp nhất kỹ thuật không hợp nhất mục đích**.

Một nhóm có thể cần tỷ lệ hoàn thành khóa học theo tuần, nhưng warehouse lại cho họ tải email, điểm và lịch sử tương tác chi tiết.

### 13.1. Rule cho báo cáo tổng hợp

Đặt purpose `weekly_completion_statistics`. Nếu mục tiêu chỉ là thống kê, cân nhắc:

```sql
-- Minh họa PostgreSQL:
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completion_count
FROM lesson_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

Truy vấn không xuất email hoặc tên học viên. Tuy vậy, **kết quả cho một nhóm cực nhỏ** có thể vẫn cho phép suy ra một cá nhân qua dữ liệu khác. Nếu công bố ra ngoài hoặc chia sẻ rộng, cần xem khả năng nhận diện lại, điều kiện mục đích và ngưỡng tập hợp phù hợp.

### 13.2. Data mart theo mục đích

Một số biện pháp:

- Tạo **view/materialized view** chỉ chứa trường cần cho báo cáo được duyệt.
- Tách dữ liệu định danh khỏi số liệu phân tích khi nhiệm vụ không cần.
- Giới hạn row/tenant/course mà analyst được truy cập.
- Không cho service account báo cáo truy vấn toàn bộ PII gốc mặc định.
- Kiểm soát export, notebook và copy sang môi trường thử nghiệm.
- Theo dõi thay đổi schema/ETL làm xuất hiện trường nhạy cảm mới.

**Phân quyền ở tầng warehouse chưa đủ** nếu một dataset được xem là “analytics” nhưng được dùng cho nhiều mục đích thứ cấp chưa được đánh giá.

## 14. Sử dụng dữ liệu trong phát triển, kiểm thử và hỗ trợ kỹ thuật

Một mục đích vận hành nội bộ không có nghĩa được đưa dữ liệu cá nhân sản xuất vào mọi môi trường.

### 14.1. Những trường hợp dễ trượt mục đích

- Sao chép DB production vào máy cá nhân để tái hiện bug.
- Gửi ticket chứa ảnh giấy tờ lên công cụ AI hoặc diễn đàn ngoài hệ thống.
- Dùng bản ghi thật để seed môi trường staging.
- Bật full request/response logging khi debug và quên tắt.
- Gửi lỗi chứa token hoặc email vào APM của nhà cung cấp chưa được duyệt.
- Chia sẻ ảnh màn hình hồ sơ người dùng trong chat nhóm quá rộng.
- Giữ các export CSV không có owner hoặc thời hạn.

### 14.2. Biện pháp phù hợp theo mức cần

1. Ưu tiên **dữ liệu giả lập hoặc tổng hợp được kiểm tra** khi có thể tái hiện lỗi.
2. Nếu buộc dùng bản ghi thật, xác định mục đích, trường cần, cơ sở/điều kiện, quyền và môi trường.
3. Thực hiện che/giảm dữ liệu mà không làm mất đặc điểm cần cho test.
4. Cấp quyền **theo nhiệm vụ và thời hạn**, không chuyển file tùy tiện.
5. Theo dõi bản sao phát sinh, không đưa dữ liệu vào repository và log dài hạn.
6. Có quy trình xóa sau khi hoàn tất và kiểm tra bản sao.
7. Với vendor hỗ trợ từ xa, xem lại quyền, địa bàn, hợp đồng và audit.

Một `testData=true` không khiến dữ liệu thật hết là dữ liệu cá nhân. Pseudonym hóa bằng ID vẫn có thể liên kết lại.

## 15. Sử dụng dữ liệu cho AI, profiling và quyết định tự động

Một mô hình được huấn luyện bằng dữ liệu học viên có thể tạo ra **dữ liệu suy luận mới**, ví dụ nguy cơ bỏ học, khả năng chuyển khóa hoặc mức độ quan tâm. Đây có thể vẫn là dữ liệu cá nhân dù không do học viên trực tiếp nhập.

### 15.1. Các câu hỏi trước khi chạy training

| Câu hỏi | Lý do |
| --- | --- |
| Mục đích training cụ thể là gì? | “Cải thiện AI” quá rộng |
| Dữ liệu đầu vào có phù hợp mục đích gốc/điều kiện xử lý tiếp không? | Tránh purpose creep |
| Có cần email hoặc định danh bền vững không? | Giảm liên kết và tiết lộ |
| Có thể dùng dữ liệu tổng hợp, giả lập hoặc học tại nguồn không? | Giảm nhu cầu xuất PII |
| Có dữ liệu trẻ em hoặc thông tin nhạy cảm không? | Điều kiện và rủi ro đặc thù |
| Nhà cung cấp có dùng dữ liệu huấn luyện cho mục đích riêng không? | Vai trò, hợp đồng, onward transfer |
| Mô hình có gây tác động đáng kể đến quyết định liên quan cá nhân không? | Minh bạch, quyền và review theo luật |
| Có cơ chế sửa đầu vào, khiếu nại hoặc xem xét kết quả không? | Hạn chế hậu quả từ dữ liệu sai |
| Dữ liệu training, embedding, log prompt được giữ bao lâu? | Retention theo bản sao và mục đích |
| Có cần PIA/DPIA hoặc review chuyên sâu không? | Screening theo luật và mức rủi ro |

**Không coi mọi AI processing đều bị cấm**, nhưng không coi hợp đồng dịch vụ AI hoặc tính năng import là bằng chứng đủ về mục đích và điều kiện xử lý.

### 15.2. Không lạm dụng nhãn ẩn danh

`SHA256(email)`, UUID lâu dài, vector embedding, chuỗi timestamp và lịch sử học vẫn có thể cho phép nhận diện/ghép nguồn. Phải đánh giá rủi ro tái nhận diện thực tế, không dựa vào việc đã bỏ tên.

## 16. Mục đích bảo mật không phải quyền giám sát vô hạn

Thu IP, metadata phiên hoặc event thất bại đăng nhập có thể phục vụ bảo mật trong phạm vi được đánh giá. Nhưng **mục đích bảo mật không cho phép giữ mọi hành vi người dùng vô thời hạn**.

Ví dụ:

- Để phát hiện đăng nhập đáng ngờ, có thể cần thời điểm và metadata liên quan; không tự cần nội dung bài làm hoặc tin nhắn riêng tư.
- Một log hỗ trợ điều tra không mặc định được dùng để đánh giá năng suất của nhân viên.
- Chức năng chống gian lận không tự mở quyền lấy danh bạ, vị trí liên tục hoặc dữ liệu không có liên hệ rõ.
- Truy cập khẩn cấp/break-glass phải có phạm vi, lý do, thẩm quyền, giới hạn thời gian và review phù hợp.

### 16.1. Trường hợp khẩn cấp và ngoại lệ

Một rule `emergency_access` nội bộ **không phải ngoại lệ pháp lý tổng quát**. Nếu cần bảo vệ an toàn hoặc phục hồi dịch vụ, phải xem các điều kiện thực sự áp dụng, quản lý quyền tối thiểu, audit và thu hồi sau sự kiện. Không cài `purpose=security` để tự vượt toàn bộ kiểm soát privacy.

## 17. Lưu giữ dữ liệu phải gắn với mục đích, không gắn "cứ có tài khoản thì giữ"

Dữ liệu có thể có **nhiều thời điểm kết thúc** vì mỗi mục đích khác nhau.

| Nhóm dữ liệu/hoạt động | Khi nào cần | Điều phải xác định |
| --- | --- | --- |
| Tiến độ học | Khi học viên tiếp tục sử dụng dịch vụ và các điều kiện liên quan còn hiệu lực | Phạm vi tài khoản, nghỉ học, lưu theo chính sách |
| Email bản tin | Khi hoạt động tiếp thị có điều kiện hợp lệ | Ngừng khi không còn điều kiện, suppression khi thật sự cần |
| Log an ninh | Khi cần bảo vệ hệ thống và theo chính sách đã duyệt | Trường cần, quyền truy cập, thời hạn log |
| Hồ sơ giao dịch | Phục vụ giao dịch và nghĩa vụ có thể tồn tại độc lập | Retention và ngoại lệ được xác minh |
| Hồ sơ hỗ trợ | Giải quyết yêu cầu và các nhu cầu hợp lệ liên quan | Giữ bao lâu sau đóng ticket |
| Dữ liệu phân tích | Thống kê hoặc phân tích đã được duyệt | Có thể bỏ định danh/tổng hợp sớm hơn |
| Tập training/embedding | Mục đích mô hình được đánh giá | Quản lý phiên bản, bản sao, xóa/giảm, vendor |
| Backup/archive | Phục hồi hoặc nghĩa vụ lưu riêng | Vòng đời, hạn chế sử dụng và xử lý sau restore |

Một legal hold hợp lệ có thể yêu cầu bảo toàn **một tập chứng cứ cụ thể**. Điều đó không tự cho phép tiếp tục dùng các trường khác cho tiếp thị hoặc phân tích. Khi hết hold, cần rà soát các nghĩa vụ còn lại rồi disposition phù hợp.

### 17.1. Khi backup được phục hồi

Nếu một quyết định xóa hoặc ngừng mục đích đã được thực hiện sau ngày backup, việc restore không nên khiến dữ liệu bị **đưa trở lại hoạt động trái phạm vi**. Cần cơ chế lưu và phát lại các quyết định liên quan hoặc reconciliation trước khi cho hệ thống phục hồi thực thi các luồng có dữ liệu cũ.

Không dùng khó khăn kỹ thuật để tự tạo ngoại lệ pháp lý; cần mô hình kiểm soát thực tế, retention phù hợp và phản hồi trung thực.

## 18. Quyền của chủ thể có thể thay đổi việc sử dụng đang diễn ra

Giới hạn mục đích gắn chặt với quyền của chủ thể dữ liệu, tùy điều kiện pháp luật áp dụng.

### 18.1. Tình huống thực tế

Một học viên yêu cầu sửa thông tin liên hệ và phản đối nhận quảng cáo. Hệ thống có nhiều bản sao:

- DB tài khoản.
- Sender email bản tin.
- Cache tác vụ.
- Warehouse báo cáo.
- Đối tác gửi thư.
- Archive và backup.

Nếu chỉ sửa DB tài khoản, sender có thể tiếp tục dùng email cũ. Vì vậy purpose governance phải xác định **quyền có tác động tới activity nào, hệ thống nào và cách xác nhận đã xử lý**.

| Quyền hoặc sự kiện | Tác động cần đánh giá |
| --- | --- |
| Yêu cầu truy cập | Liệt kê dữ liệu, mục đích, nguồn/bên nhận trong phạm vi luật; bảo vệ người khác |
| Sửa dữ liệu | Xác định bản gốc và bản sao đang dùng cho quyết định |
| Xóa | Xem mục đích đã kết thúc, retention, ngoại lệ cụ thể, vendor/backup |
| Hạn chế xử lý | Ngăn hoạt động thuộc phạm vi hạn chế khi quyền áp dụng |
| Phản đối | Xem quy tắc riêng theo mục đích/căn cứ; không áp dụng một công thức cho mọi hoạt động |
| Rút đồng ý | Ngừng xử lý tương lai dựa vào consent trong phạm vi đã rút; không tự tắt hoạt động có căn cứ độc lập |
| Di chuyển dữ liệu | Xác định loại dữ liệu và điều kiện quyền, không dump toàn bộ entity |
| Xem xét quyết định tự động | Xem điều kiện và biện pháp giải thích/human review theo luật |

Một hoạt động đã được ghi “approved” trước đây **không có nghĩa luôn được phép bất kể lựa chọn, quan hệ và dữ liệu của chủ thể đã thay đổi**.

## 19. Governance: ai quyết định mục đích, ai thi hành giới hạn?

| Hoạt động | Product/Processing Owner | Data Owner | Privacy Owner | Legal/DPO theo vai trò | Engineering | Security/QA |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất purpose mới | **A/R** nghiệp vụ | C | C | C | C | I |
| Chứng minh trường và dữ liệu cần | C | **A/R** | C | C nếu cần | R mapping | C |
| Rà soát căn cứ và điều kiện | C | C | R điều phối | **C/chuyên môn** theo thẩm quyền | I | C |
| Đánh giá notice, rights, privacy risk | C | R dữ liệu thật | **A/R** quy trình review | C | R evidence | C |
| Thiết kế purpose registry, DTO, scope | C | C | C | I | **A/R** | R test |
| Triển khai consent/preference gate nếu cần | C | C | R yêu cầu | C | **A/R** | R test |
| Review sharing/AI/vendor | **A** đề xuất | R field/source | R privacy | C | R kỹ thuật | C |
| Retention/disposition | C | **A** nhu cầu | C quyền privacy | C nghĩa vụ | **R** thực thi | R kiểm tra |
| Kiểm tra internal misuse | C | C | C tác động privacy | C khi cần | R dữ liệu/bằng chứng | **A/R** điều tra kỹ thuật |
| Đáp ứng DSAR theo các purpose | I | R bản sao/nguồn | **A/R** điều phối | C ngoại lệ | R action | C |

RACI là **ví dụ governance nội bộ**, không phải kết luận ai là controller/processor hay DPO theo luật. Nhiệm vụ và thẩm quyền cuối cùng phải được tổ chức xác định; DPO khi có thể có chức năng tư vấn, giám sát và yêu cầu độc lập riêng. **Việc một cấp quản lý chấp nhận rủi ro không thay thế nghĩa vụ pháp luật bắt buộc.**

### 19.1. Mâu thuẫn giữa nhu cầu nghiệp vụ và giới hạn purpose

Nếu Marketing nói “có sẵn email nên lấy được”, Data Owner cần yêu cầu mô tả use case, nhu cầu và phạm vi. Privacy/Legal xem căn cứ, thông báo, quyền và điều kiện. Engineering chứng minh cách cô lập pipeline và kiểm thử. Người có thẩm quyền quyết định theo governance nếu phương án đáp ứng các điều kiện.

Khi chưa có kết luận hợp lệ, **không kích hoạt luồng thứ cấp** chỉ vì thời hạn chiến dịch sắp đến.

## 20. Hồ sơ mục đích: machine-readable không có nghĩa máy tự ra quyết định pháp lý

Một purpose registry có thể giúp nhiều service dùng chung **bộ quy tắc đã được duyệt**, nhưng chính danh mục phải có review và quyền sửa nghiêm ngặt.

### 20.1. Mẫu YAML purpose record

```yaml
purpose_id: weekly-course-completion-report
processing_activity_id: learning-weekly-report
description: Count lesson completions by course and week
approval_status: DRAFT
data_owner: learning-product-owner
processing_owner: learning-analytics-owner
privacy_owner: privacy-program-owner
data_subject_groups:
  - learners
source_systems:
  - learning-progress-store
required_fields:
  - course_id
  - completion_timestamp
operations:
  - aggregate
permitted_consumers:
  - approved-reporting-worker
permitted_recipients: []
output:
  allowed_granularity: course_and_week
  direct_identifiers_allowed: false
scope:
  tenants: assigned_tenant_only
lawful_basis_review_ref: PENDING_LEGAL_REVIEW
notice_ref: PENDING_NOTICE_CHECK
retention_policy_ref: PENDING_RETENTION_REVIEW
rights_workflow_ref: learner-rights-workflow
pia_dpia_screening_ref: PENDING_SCREENING
evidence_status: NOT_TESTED
review_triggers:
  - change_purpose
  - new_field
  - new_recipient
  - change_retention
  - new_data_subject_group
```

Đây là **mẫu giảng dạy chưa được phê duyệt**. `DRAFT`, `PENDING` và `NOT_TESTED` không thể được hiểu là hoạt động đã hợp lệ. Tổ chức cần phương pháp review thực tế; policy có thể khác theo ngành hoặc luật, và một danh mục không tự quyết định scope của rights.

### 20.2. Metadata cần đủ cho quyết định thực

| Trường | Chức năng |
| --- | --- |
| `purpose_id` | Mục đích cụ thể và phiên bản |
| `processing_activity_id` | Hoạt động thực thi mục đích |
| `data_categories/fields` | Danh sách được phép hoặc cần |
| `actors/operations` | Ai được làm hành động gì |
| `data_subject_groups` | Nhóm người liên quan |
| `record_scope` | Tenant, tài nguyên, thời gian |
| `recipients` | Nhà cung cấp/consumer nhận dữ liệu |
| `basis/conditions` | Tham chiếu đánh giá có hiệu lực |
| `notice_ref` | Văn bản minh bạch tương ứng |
| `choice_rule` | Điều kiện lựa chọn/consent nếu liên quan |
| `retention_ref` | Hạn lưu, legal hold và disposition |
| `rights_workflow_ref` | Quy trình truy cập, sửa, xóa, hạn chế |
| `risk_review_ref` | PIA/DPIA hoặc privacy risk screening khi cần |
| `owner/approver/version` | Trách nhiệm, phê duyệt và lịch sử |
| `runtime_evidence` | Bằng chứng giới hạn thực sự hoạt động |

**Đặc biệt tránh** `purpose=all`, `fields=*` hoặc `recipients=any` cho dữ liệu cá nhân khi không có cơ sở và giới hạn cụ thể.

## 21. Java/Spring Boot: triển khai purpose gate theo ngữ cảnh

Các đoạn mã minh họa Java 17/Spring Boot dưới đây là **lát cắt thiết kế**, không phải một ứng dụng production độc lập. Những interface, nguồn identity, policy catalog và lớp repository còn phải được triển khai. **Policy gate không tự đưa ra kết luận pháp lý**; nó thực thi quy tắc đã được người có thẩm quyền xác minh.

### 21.1. Định nghĩa context và quyết định

```java
import java.util.Set;

public enum PurposeDecision {
    PERMIT,
    DENY,
    REVIEW_REQUIRED
}

public enum DataOperation {
    READ,
    UPDATE,
    AGGREGATE,
    EXPORT,
    SEND
}

public record PurposeUseRequest(
    String actorId,
    String purposeId,
    DataOperation operation,
    String resourceReference,
    String recipientId,
    Set<String> requestedFields
) {}

public record PurposeUseResult(
    PurposeDecision decision,
    String reasonCode,
    String approvedPolicyVersion,
    Set<String> permittedFields
) {}
```

**Không tin `actorId` do client tự nhập.** Trong hệ thống thực, identity phải được lấy từ session, service identity, principal đã xác thực hoặc một nguồn tin cậy tương ứng; `resourceReference` phải được kiểm tra quyền theo đối tượng.

### 21.2. Policy catalog và resource authorization

```java
import java.util.Optional;
import java.util.Set;

public interface PurposePolicyCatalog {
    Optional<ApprovedPurposePolicy> findActive(String purposeId);
}

public interface ApprovedPurposePolicy {
    String version();
    boolean actorAllowed(String actorId);
    boolean operationAllowed(DataOperation operation);
    boolean recipientAllowed(String recipientId);
    Set<String> allowedFields();
    boolean requiresCurrentChoice();
}

public interface ResourceAuthorization {
    boolean isAllowed(
        String actorId,
        String resourceReference,
        DataOperation operation);
}

public interface CurrentChoiceChecker {
    boolean satisfiesRequirement(String actorId, String purposeId);
}
```

`CurrentChoiceChecker` chỉ là giao diện giả định. Trong production, lựa chọn thuộc **chủ thể có dữ liệu**, không nhất thiết cùng identity với `actorId` của worker/service. Cần thiết kế cách nhận diện và xác minh **đúng chủ thể, phạm vi purpose, hiệu lực và bằng chứng**, không dùng `actorId` như ID người học trong mọi trường hợp. Ví dụ bên dưới tập trung vào logic purpose/field gate và ghi chú điểm cần mở rộng.

### 21.3. Service từ chối mục đích chưa phê duyệt và field vượt phạm vi

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class PurposeUsePolicyService {
    private final PurposePolicyCatalog policies;
    private final ResourceAuthorization resources;
    private final CurrentChoiceChecker choices;

    public PurposeUsePolicyService(
            PurposePolicyCatalog policies,
            ResourceAuthorization resources,
            CurrentChoiceChecker choices) {
        this.policies = policies;
        this.resources = resources;
        this.choices = choices;
    }

    public PurposeUseResult evaluate(PurposeUseRequest request) {
        if (request == null || request.purposeId() == null
                || request.operation() == null
                || request.requestedFields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var policy = policies.findActive(request.purposeId())
            .orElse(null);

        if (policy == null) {
            return new PurposeUseResult(
                PurposeDecision.REVIEW_REQUIRED,
                "NO_ACTIVE_APPROVED_PURPOSE",
                "none",
                Set.of());
        }

        if (!policy.actorAllowed(request.actorId())
                || !policy.operationAllowed(request.operation())
                || !policy.recipientAllowed(request.recipientId())) {
            return deny("ACTOR_OPERATION_OR_RECIPIENT_OUT_OF_SCOPE");
        }

        if (!resources.isAllowed(
                request.actorId(),
                request.resourceReference(),
                request.operation())) {
            return deny("RESOURCE_NOT_AUTHORIZED");
        }

        if (!policy.allowedFields().containsAll(
                request.requestedFields())) {
            return deny("FIELD_OUT_OF_SCOPE");
        }

        if (policy.requiresCurrentChoice()
                && !choices.satisfiesRequirement(
                    request.actorId(), request.purposeId())) {
            return deny("CHOICE_NOT_SATISFIED");
        }

        return new PurposeUseResult(
            PurposeDecision.PERMIT,
            "ALL_SCOPED_CHECKS_PASSED",
            policy.version(),
            request.requestedFields());
    }

    private static PurposeUseResult deny(String reason) {
        return new PurposeUseResult(
            PurposeDecision.DENY, reason, "none", Set.of());
    }
}
```

**Giới hạn bắt buộc hiểu trước khi dùng:**

- `findActive` phải chỉ trả policy có **review, hiệu lực và quyền phê duyệt đáng tin cậy**, không cho client sửa registry rồi trở thành `APPROVED`.
- `actorAllowed`, `resourceAuthorization` và `allowedFields` cần xử lý **tenant, owner, phân công công việc, số lượng bản ghi, tần suất, vùng xử lý và dữ liệu suy luận** theo use case.
- `choices.satisfiesRequirement(actorId, purposeId)` trong ví dụ là **rút gọn**: ứng dụng thực cần xác minh lựa chọn của **chủ thể dữ liệu liên quan**, không phải chỉ service đang gọi, với scope/evidence/version/timestamp khi cần.
- **Không dùng lựa chọn/consent gate cho mọi hoạt động**: `requiresCurrentChoice` chỉ đúng khi chính sách cụ thể xác định nó là điều kiện xử lý.
- Một kết quả `PERMIT` phải được **thực thi trong query/DTO/recipient adapter**, không serialize nguyên entity.
- Không dùng policy cache cũ sau khi quyền, trạng thái chủ thể hoặc purpose thay đổi; thiết kế fail-safe và giám sát phù hợp.
- Khi tìm không ra policy, `REVIEW_REQUIRED` **không phải PERMIT**; nhưng cũng không được dùng lỗi của preference marketing để tự làm ngừng chức năng có điều kiện độc lập và policy riêng.

### 21.4. DTO riêng cho màn hình học viên

```java
import java.util.UUID;

public record MyProgressResponse(
    UUID lessonId,
    String lessonTitle,
    String completionStatus
) {}
```

DTO tối thiểu giúp tránh việc `LearningProgressEntity` thêm `healthFlag`, `deviceId`, `riskPrediction` rồi tự lộ ở API. Tuy nhiên DTO **không thay** object-level authorization: người học A không được đọc dữ liệu của B chỉ vì response có ba field.

### 21.5. Endpoint gắn purpose nhưng không tin purpose từ request

```java
import java.util.Set;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/progress")
public class MyProgressController {
    private final PurposeUsePolicyService purposePolicy;
    private final LearningProgressService progress;

    public MyProgressController(
            PurposeUsePolicyService purposePolicy,
            LearningProgressService progress) {
        this.purposePolicy = purposePolicy;
        this.progress = progress;
    }

    @GetMapping("/{lessonId}")
    public MyProgressResponse get(
        @PathVariable UUID lessonId,
        @CurrentActor AuthenticatedActor caller
    ) {
        var request = new PurposeUseRequest(
            caller.id(),
            "show_my_progress",
            DataOperation.READ,
            lessonId.toString(),
            null,
            Set.of("lessonId", "lessonTitle", "completionStatus")
        );

        var decision = purposePolicy.evaluate(request);
        if (decision.decision() != PurposeDecision.PERMIT) {
            throw new AccessDeniedForPurposeException();
        }

        return progress.readOwnLessonProgress(caller, lessonId);
    }
}
```

`@CurrentActor`, `AuthenticatedActor`, `LearningProgressService` và `AccessDeniedForPurposeException` là thành phần ứng dụng giả định. Mã cố định purpose `show_my_progress` **ở phía server**; không cho client tự đổi purpose sang `security_investigation` để xin quyền rộng hơn.

Service `readOwnLessonProgress` còn phải lọc **đúng học viên, tenant và bài học**. Policy service trong ví dụ không tự chứng minh quyền của caller đối với dữ liệu đó.

## 22. PostgreSQL: quản lý purpose và kiểm tra việc sử dụng

Một schema quản trị có thể theo dõi mục đích, field được phép, actor/operation và những đánh giá đã được duyệt.

```sql
CREATE TABLE privacy_purpose (
    purpose_id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    processing_owner TEXT NOT NULL,
    data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN (
            'DRAFT', 'UNDER_REVIEW', 'APPROVED',
            'SUSPENDED', 'RETIRED'
        )
    ),
    lawful_basis_review_ref TEXT,
    notice_ref TEXT,
    retention_policy_ref TEXT,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE purpose_field_rule (
    purpose_id TEXT NOT NULL
        REFERENCES privacy_purpose(purpose_id),
    field_key TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    actor_scope TEXT NOT NULL,
    allowed BOOLEAN NOT NULL,
    PRIMARY KEY (
        purpose_id, field_key, operation_name, actor_scope
    )
);

CREATE TABLE purpose_use_decision_event (
    event_id UUID PRIMARY KEY,
    purpose_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    policy_version TEXT,
    decision TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    correlation_reference TEXT
);
```

Đây chỉ là **schema giảng dạy**. Production cần bổ sung version/approval history, tenant, recipient, data subject group, subject-right state, mapping giữa policy và resource, quyền thay đổi, data retention cho audit và ràng buộc/truy vấn phù hợp với độ lớn dữ liệu.

**Chính bản ghi audit cũng có thể là dữ liệu cá nhân** nếu tham chiếu tới nhân viên/học viên; không cần lưu full request hoặc toàn bộ nội dung hồ sơ để chứng minh đã từ chối một mục đích ngoài phạm vi.

### 22.1. Truy vấn tìm purpose đã phê duyệt nhưng thiếu thông tin kiểm soát

```sql
SELECT purpose_id, processing_owner, data_owner
FROM privacy_purpose
WHERE approval_state = 'APPROVED'
  AND (
    lawful_basis_review_ref IS NULL
    OR notice_ref IS NULL
    OR retention_policy_ref IS NULL
    OR effective_from IS NULL
  );
```

Kết quả là **cảnh báo metadata**, không tự kết luận hoạt động bất hợp pháp. Có những hoạt động có điều kiện thông báo khác nhau; registry thực tế nên cho phép `NOT_APPLICABLE_WITH_REASON` theo review thay vì để mọi trường hợp bắt một loại notice giống nhau.

### 22.2. Truy vấn phát hiện field không có mapping

```sql
SELECT field_key, COUNT(*) AS rule_count
FROM purpose_field_rule
WHERE allowed = TRUE
GROUP BY field_key
ORDER BY rule_count DESC;
```

Truy vấn chỉ đưa ra **những field đang có ít nhất một allow rule** và số rule tương ứng; nó **không phát hiện được field hoàn toàn không có mapping**, vì field ấy không xuất hiện trong bảng. Để phát hiện field chưa có rule, cần có **data catalog/schema inventory** đáng tin cậy rồi so khớp, ví dụ:

```sql
-- Giả định đã có data_catalog_field(field_key).
SELECT c.field_key
FROM data_catalog_field AS c
LEFT JOIN purpose_field_rule AS r
  ON r.field_key = c.field_key AND r.allowed = TRUE
WHERE r.field_key IS NULL;
```

`data_catalog_field` là bảng catalog **giả định**, không có trong DDL phía trên. Ví dụ minh họa cách tránh một kiểm tra tưởng rằng toàn diện nhưng thực ra bỏ qua dữ liệu chưa được ghi vào rule.

### 22.3. Hạn hiệu lực của purpose phải đến runtime

```sql
SELECT purpose_id, effective_until
FROM privacy_purpose
WHERE approval_state = 'APPROVED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Rule hết hạn trên registry **không được tiếp tục cho phép ở service** nếu thời hạn đã qua. Ngược lại, mọi rule tắt quá mức có thể làm gián đoạn hoạt động thiết yếu; cần phân biệt theo purpose và điều kiện.

## 23. Kiểm thử JUnit: không cho phép purpose hoặc field không được duyệt

Các kiểm thử sau nhấn mạnh **hành vi gate**, không chứng minh kết luận pháp lý.

### 23.1. Unit test với stub policy giả định

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class PurposeUsePolicyServiceTest {

    @Test
    void unknownPurposeIsNotPermitted() {
        PurposePolicyCatalog emptyCatalog =
            purposeId -> Optional.empty();

        ResourceAuthorization allowResource =
            (actorId, resourceRef, op) -> true;

        CurrentChoiceChecker allowChoice =
            (actorId, purposeId) -> true;

        var service = new PurposeUsePolicyService(
            emptyCatalog, allowResource, allowChoice);

        var request = new PurposeUseRequest(
            "report-worker",
            "new-unreviewed-marketing",
            DataOperation.EXPORT,
            "learner-dataset-ref",
            "unreviewed-recipient",
            Set.of("email", "learningProgress"));

        var result = service.evaluate(request);

        assertNotEquals(PurposeDecision.PERMIT, result.decision());
        assertEquals(
            "NO_ACTIVE_APPROVED_PURPOSE", result.reasonCode());
    }
}
```

Đây là test **đối với catalog không có rule**, không phải test hệ thống thật đầy đủ. Test tích hợp phải kiểm tra quyền người gọi, phạm vi row, field và recipient, trạng thái lựa chọn theo **đúng chủ thể**, TTL của chính sách, dữ liệu khi cache lỗi, logic SQL/DTO và các luồng xuất dữ liệu.

### 23.2. Ma trận kiểm thử tích hợp

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| Học viên A xem tiến độ A | Cho phép trong phạm vi đã đánh giá |
| Học viên A đổi ID sang tiến độ B | Từ chối; không tiết lộ bản ghi B |
| Nhân viên hỗ trợ không có ticket | Không mở hồ sơ chỉ vì có role Support |
| Analyst muốn aggregate theo khóa | Trả đúng chỉ số; không mặc định trả email |
| Analyst yêu cầu thêm trường điểm sức khỏe | Chặn/review nếu field ngoài purpose |
| Marketing xin dữ liệu tiến độ để quảng cáo | Không cho phép chỉ vì dữ liệu có sẵn |
| Purpose mới chưa có policy | `REVIEW_REQUIRED` và không chạy pipeline |
| Purpose đã approved nhưng hết hiệu lực | Không dùng rule cũ để permit |
| Vendor mới thay recipient | Review contract/role/notice và test field scope |
| Học viên rút lựa chọn bản tin | Sender/queue không dùng trạng thái cũ |
| Audit log ghi quyết định | Không chứa toàn bộ request/PII thừa |
| AI training thêm dữ liệu nhạy cảm | Kích hoạt review, không mặc nhiên inherit purpose |
| Chuyển tenant hoặc đổi phân công giảng viên | Quyền theo lớp/tài nguyên được kiểm tra lại |
| Restore backup cũ | Không làm sống lại dữ liệu đã xóa hoặc lựa chọn đã rút vào luồng hoạt động |
| Dữ liệu cũ có mục đích không rõ | Không tự gắn mục đích mới để “hợp lệ” |
| Tính năng đóng/ngừng hoạt động | Dừng access và áp dụng retention/disposition phù hợp |

**Dùng dữ liệu giả lập khi kiểm thử**, không nhân bản hồ sơ cá nhân thật sang môi trường thiếu kiểm soát.

## 24. Kịch bản vi phạm thường gặp: mục đích hợp lệ bị mở rộng trong code

### 24.1. Anti-pattern: deserialize và serialize toàn bộ entity

```java
// Phản ví dụ: xuất entity đầy đủ khi báo cáo chỉ cần tổng số.
@GetMapping("/reports/learning")
public List<LearningProgressEntity> report() {
    return repository.findAll();
}
```

Nếu entity có email, điểm suy luận, log thiết bị và ghi chú nhạy cảm, endpoint báo cáo tự phát tán ngoài nhu cầu. Giải pháp là **query/projection cho purpose báo cáo**, giới hạn người gọi và DTO có danh sách field đã được review.

### 24.2. Anti-pattern: log là kho dữ liệu dùng cho mọi phân tích

**Sai cách nghĩ:** “Log hệ thống đã có timestamp và IP, nên dùng chúng để đo ai làm việc chăm chỉ.”

**Tốt hơn:** Xác định đây có phải mục đích độc lập không, có điều kiện nào áp dụng, có thể dùng số liệu tổng hợp không, cần minh bạch và quyền gì, và ai thực sự được truy cập.

### 24.3. Anti-pattern: mục đích từ client

```json
{
  "purpose": "security_investigation",
  "subjectId": "other-user-id",
  "exportAll": true
}
```

Không cho client tự khai mục đích ưu tiên và vượt chính sách. Purpose cho endpoint/tác vụ phải được hệ thống **ràng buộc với năng lực đã phê duyệt**; quyền trên chủ thể và tài nguyên phải được kiểm tra độc lập.

### 24.4. Anti-pattern: policy và hành vi không nhất quán

Notice nói “dùng dữ liệu để hiển thị tiến độ”, nhưng event pipeline vẫn gửi lịch sử bài học sang SDK marketing. Đây là **chênh lệch giữa thông tin và thực tế**, không thể giải quyết chỉ bằng sửa một đoạn văn hoặc nói rằng “SDK được cài cho tiện”.

Cần thay data flow/giới hạn, đánh giá căn cứ và minh bạch theo nghĩa vụ, xem tác động của hoạt động đã xảy ra và áp dụng biện pháp khắc phục phù hợp.

## 25. Khi thay đổi purpose, ai cần làm gì?

Một request thay mục đích không nên chỉ là một ticket “thêm cột email vào export”.

### 25.1. Change review tối thiểu

1. **Product/Processing Owner:** giải thích mục đích mới và giá trị thực tế; tránh `business_analytics` chung chung.
2. **Data Owner:** xác định nguồn, trường, tính cần, độ chính xác, nguồn dữ liệu thay thế và data lineage.
3. **Privacy/Legal:** kiểm tra căn cứ/điều kiện pháp luật, đánh giá xử lý tiếp khi có liên quan, nghĩa vụ notice/choice, quyền và giới hạn.
4. **Security:** kiểm tra an ninh, phân quyền và dữ liệu đặc biệt.
5. **Vendor Owner:** xem vai trò, hợp đồng, onward transfer, địa bàn và retention nếu có bên nhận.
6. **Engineering:** tạo policy/field allowlist/DTO, đánh dấu version, tách pipeline, worker và audit.
7. **QA:** kiểm thử luồng chưa đủ điều kiện, trường thừa, recipient, quyền theo đối tượng, rút lựa chọn, backup/restore.
8. **Approver theo thẩm quyền:** quyết định phạm vi và các điều kiện, không ký thay kết luận luật.
9. **Operations:** giám sát thực thi, lịch review, sự cố và phản hồi quyền của chủ thể.

### 25.2. Ghi nhận một quyết định còn chờ

```yaml
change_request_id: purpose-change-example-027
current_purpose: show_my_progress
proposed_purpose: dropout_prediction
data_owner: learning-product-owner
requested_data:
  - lesson_completion_history
  - lesson_timing
  - stable_learner_reference
alternatives_considered:
  - course_level_aggregate
  - limited_feature_set
  - local_processing
legal_review: PENDING
privacy_risk_review: PENDING
notice_change_assessment: PENDING
rights_effect_assessment: PENDING
vendor_review: NOT_APPLICABLE_PENDING_CONFIRMATION
decision: NOT_APPROVED
execution_enabled: false
```

Không thay `execution_enabled` thành `true` chỉ vì mục đích đã có tên. Cần xác minh người duyệt, kết luận, scope, test và thời điểm hiệu lực.

## 26. Quy tắc khi mục đích đã khai báo không còn phù hợp

Một dự án có thể đổi hướng hoặc ngừng hoạt động:

- Chức năng SMS bị bỏ.
- Chiến dịch bản tin kết thúc.
- Nhà cung cấp analytics bị thay.
- Một thuật toán dự đoán không còn dùng.
- Người dùng đóng tài khoản.
- Data Owner chuyển sang bộ phận khác.
- Số liệu báo cáo chuyển sang mô hình tổng hợp.

Khi mục đích không còn, cần đánh giá:

1. Những luồng thu, xử lý, chia sẻ nào phải dừng?
2. Bên nhận nào còn bản sao hoặc xử lý thay mặt tổ chức?
3. Hạn lưu/ngoại lệ cụ thể nào còn hiệu lực?
4. Có thể xóa, giảm định danh hoặc chuyển sang dữ liệu tổng hợp đúng nghĩa không?
5. Những purpose khác **có cơ sở độc lập** nào còn cần dữ liệu?
6. Phải cập nhật notice, registry, hợp đồng, quyền hoặc cấu hình người dùng không?
7. Làm sao kiểm chứng dữ liệu không tái xuất hiện qua queue/restore?

**Đóng một purpose không đồng nghĩa xóa tất cả các bản ghi ở mọi hệ thống nếu vẫn có nghĩa vụ hoặc mục đích khác hợp lệ.** Ngược lại, còn một nghĩa vụ lưu không cho phép tiếp tục sử dụng cho mục đích đã kết thúc.

## 27. Giám sát và bằng chứng thực thi đúng mục đích

| Chỉ số/kiểm soát | Phát hiện điều gì? | Cần nhớ |
| --- | --- | --- |
| Tỷ lệ activity có purpose và owner | Khoảng trống quản trị | Có tên không chứng minh đúng purpose |
| Tỷ lệ field trong API/warehouse có mapping | Field thừa hoặc thiếu giải trình | Cần kiểm thử data flow thực tế |
| Số request `REVIEW_REQUIRED` được xử lý | Nhu cầu mới chưa hoàn tất review | Không mặc định coi request là vi phạm |
| Số truy cập ngoài ticket/phân công | Internal misuse | Audit cần tránh sao chép nội dung hồ sơ |
| Tỷ lệ DTO exact-field tests đạt | Không tự thêm PII khi entity thay đổi | Không thay kiểm tra quyền theo bản ghi |
| Số recipient ngoài sharing register | SDK/vendor drift | Cần network và contract review |
| Số purpose hết hiệu lực vẫn có event | Cấu hình/runtime không khớp | Kiểm tra cả worker, queue và schedule |
| Tỷ lệ rút lựa chọn có hiệu lực trên sender | Kiểm soát marketing/choice thực tế | Cần send-time check và vendor reconciliation |
| Số bản sao không có retention mapping | Dữ liệu còn lại không rõ lý do | Backup, APM, DLQ, notebook thường bị bỏ sót |
| Tỷ lệ DSAR phối hợp đầy đủ | Purpose/lineage hỗ trợ quyền không? | ACK không đồng nghĩa hành động hoàn thành |
| Rủi ro privacy cao chưa có mitigation | Hoạt động có thể gây hậu quả cho cá nhân | Tính điểm không thay căn cứ pháp lý |
| Số thay đổi purpose sau release không review | Kiểm soát thay đổi bị bỏ qua | Cần nối review với CI/CD và feature flags |

### 27.1. Không dùng audit quá mức để chống dùng quá mức

Để phát hiện sai purpose, không nhất thiết lưu mọi câu query kèm toàn bộ kết quả cá nhân. Có thể lưu **actor reference, purpose ID, operation, resource group, outcome, policy version, timestamp và correlation ID**, được bảo vệ với retention phù hợp.

Bản thân audit trail có thể phản ánh hành vi của nhân viên hoặc cá nhân, vì vậy cần quản lý mục đích, quyền xem và thời gian lưu riêng.

## 28. Privacy risk và PIA/DPIA khi sử dụng dữ liệu cho mục đích mới

Một hoạt động dùng dữ liệu nội bộ vẫn có thể gây **privacy harm** ngay cả khi không bị hack: theo dõi quá mức, đánh giá sai, phân biệt đối xử, mất quyền tự quyết hoặc tiết lộ dữ liệu cho người không có nhu cầu.

Ví dụ sử dụng tiến độ học tập để dự đoán “không phù hợp học tiếp” có thể ảnh hưởng cơ hội học của người dùng. Cần xem:

- Mục đích và phương án ít xâm lấn hơn.
- Nguồn dữ liệu, chất lượng, khả năng lỗi và thiên lệch.
- Nhóm trẻ em hoặc dễ bị tổn thương.
- Độ tin cậy và cách sử dụng kết quả.
- Có con người xem xét thực chất không khi điều kiện yêu cầu?
- Điều kiện minh bạch, quyền truy cập/sửa/phản đối/xem xét theo luật.
- Dữ liệu suy luận, mô hình và vendor giữ thông tin bao lâu.
- Đánh giá PIA/DPIA khi luật hoặc rủi ro yêu cầu.

**Không tự đặt ngưỡng “điểm rủi ro 15 mới cần DPIA”** nếu không dựa trên quy định phù hợp. Điểm số nội bộ chỉ giúp thảo luận; pháp luật và đặc điểm xử lý quyết định những nghĩa vụ cụ thể.

## 29. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách xử lý |
| --- | --- | --- |
| “Dữ liệu do công ty thu nên dùng thế nào cũng được” | Dữ liệu cá nhân có mục đích và giới hạn | Gắn purpose, căn cứ, rights và owner |
| “Đã ghi trong privacy notice nên chắc chắn hợp lệ” | Minh bạch không tự tạo quyền xử lý | Review điều kiện, tính cần và scope |
| “Có consent một lần là dùng cho mọi việc” | Đồng ý có phạm vi/điều kiện và có thể rút | Purpose-specific choice khi áp dụng |
| “Cùng một công ty thì không cần review” | Sử dụng nội bộ cũng có thể đổi mục đích | Review processing activity mới |
| “Có quyền đọc DB là được export” | Authz khác purpose | Field/object/purpose/recipient gate |
| Gộp mọi analytics vào `improve_service` | Không kiểm tra được dữ liệu cần | Mô tả use case cụ thể, giảm dữ liệu |
| Dùng log bảo mật để đánh giá năng suất | Đổi mục đích mà không review | Xác định purpose mới, điều kiện và tác động |
| Trả entity đầy đủ ở API báo cáo | Thông tin ngoài mục đích bị lộ | Projection/DTO exact-field |
| SDK gửi dữ liệu trước consent khi cần | UI không kiểm soát luồng nền | Chặn SDK, kiểm thử network |
| Cache consent 15 phút rồi gửi ngay | Không tôn trọng trạng thái hiện hành | Send-time validation và reconciliation |
| Dùng dữ liệu production để test mọi công cụ | Tạo bản sao/bên nhận không cần | Dữ liệu giả lập, môi trường kiểm soát |
| Mở `purpose=security` để vượt mọi quyền | Lạm dụng mục đích bảo mật | Scope, authz, TTL, review |
| Gọi UUID là vô danh | Có thể tái liên kết | Đánh giá thực tế, minimization |
| Giữ dữ liệu vì “có thể dùng cho AI sau” | Không có purpose cụ thể và retention | Không thu/giữ ngoài nhu cầu được đánh giá |
| Một rule `APPROVED` áp dụng vĩnh viễn | Điều kiện/mục đích có thể thay đổi | Version/effective date/trigger review |
| Chỉ sửa notice khi SDK đã chạy | Hệ thống vẫn xử lý ngoài điều kiện | Chỉnh data flow, xem tác động và khắc phục |
| Đã gửi yêu cầu xóa vendor nên báo xong | Chưa xác nhận thực thi | Theo dõi theo từng bên/hệ thống |
| Chấp nhận rủi ro để bỏ qua luật | Risk acceptance không hợp thức hóa xử lý | Dừng/điều chỉnh, review có thẩm quyền |
| Chỉ kiểm tra backend, bỏ SDK/queue | Mục đích có thể mở rộng trong luồng phụ | Kiểm kê và E2E/network test |
| Không kiểm tra khi purpose bị kết thúc | Dữ liệu/worker còn dùng ngoài nhu cầu | Disable, retention, xóa và đối soát |

## 30. Bài tập tình huống

### Bài tập 1 — Email học viên và quảng cáo khóa mới

**Bối cảnh:** Email được thu để đăng nhập và gửi thông báo khóa học đã tham gia. Marketing muốn tự gửi quảng cáo khóa mới cho tất cả người học.

**Yêu cầu:** Phân biệt purpose gốc và mới, trường cần, điều kiện cần đánh giá, notice và lựa chọn khi luật yêu cầu. Viết một risk statement từ góc nhìn cá nhân.

*Gợi ý:* Có email không chứng minh được phép tiếp thị. Tách sender dịch vụ/bản tin, lựa chọn theo scope và quyền phản đối/rút khi áp dụng.

### Bài tập 2 — Analyst có quyền warehouse rộng

**Bối cảnh:** Nhóm báo cáo chỉ cần số học viên hoàn thành từng bài theo tuần, nhưng được cấp quyền đọc tất cả bảng chứa email, điểm và IP.

**Yêu cầu:** Viết purpose-to-field map, đề xuất query/view tối thiểu, authz và cách kiểm thử export.

*Gợi ý:* Tách aggregate khỏi PII, kiểm tra nhóm nhỏ, hạn chế notebook/export, không dựa duy nhất vào quyền `SELECT`.

### Bài tập 3 — Log đăng nhập được dùng đánh giá nhân viên

**Bối cảnh:** Security lưu log đăng nhập để phát hiện bất thường. Một quản lý muốn dùng timestamp để chấm năng suất theo giờ.

**Yêu cầu:** Giải thích vì sao có khả năng đây là purpose mới, câu hỏi pháp lý/quản trị nào cần kiểm tra và phương án thay thế.

*Gợi ý:* Không viện `purpose=security` như quyền dùng vô hạn; xem kỳ vọng của nhân viên, nghĩa vụ thông tin và tác động theo luật áp dụng.

### Bài tập 4 — Đưa ticket hỗ trợ lên công cụ AI

**Bối cảnh:** Nhân viên hỗ trợ muốn tóm tắt ticket bằng chatbot bên ngoài. Ticket chứa email, lịch sử thanh toán và lời kể sức khỏe.

**Yêu cầu:** Vẽ luồng dữ liệu, xác định recipient/purpose mới, đánh giá data minimization, vendor, log prompt, retention và PIA/DPIA screening.

*Gợi ý:* Dữ liệu thật có thể không cần; cân nhắc redaction, mô hình nội bộ, đầu vào tối thiểu và contract review.

### Bài tập 5 — Quyền truy cập không đồng nghĩa đúng mục đích

**Bối cảnh:** Nhân viên `ROLE_SUPPORT` mở hồ sơ của người quen mà không có ticket, sau đó tải CSV.

**Yêu cầu:** Thiết kế kiểm soát actor-purpose-resource-field-operation và audit tối thiểu; lập kế hoạch phát hiện, khắc phục và ngăn tái diễn.

*Gợi ý:* Object authorization, nhiệm vụ được giao, quyền export tách riêng; audit không chứa full profile.

### Bài tập 6 — Consent đã rút nhưng worker tiếp tục gửi

**Bối cảnh:** Người dùng tắt nhận bản tin; web cập nhật đúng, nhưng sender lấy dữ liệu từ queue đã chuẩn bị nhiều phút trước.

**Yêu cầu:** Đề xuất trạng thái và giao thức đồng bộ, quy tắc send-time, retry/alert, bằng chứng và phản hồi.

*Gợi ý:* Phân biệt quyền marketing với email dịch vụ, kiểm tra trạng thái đủ mới theo purpose và đúng chủ thể.

### Bài tập 7 — Purpose gốc hết hiệu lực

**Bối cảnh:** Nền tảng dừng dịch vụ SMS. Số điện thoại người học vẫn có trong CRM, log, warehouse và vendor SMS.

**Yêu cầu:** Lập kế hoạch ngừng purpose: các luồng cần dừng, retention, bên nhận, các mục đích khác có căn cứ độc lập và xử lý backup.

*Gợi ý:* Không mặc định xóa tất cả hoặc giữ tất cả; quyết định theo từng tập, mục đích và nghĩa vụ thực tế.

### Bài tập 8 — Mô hình dự đoán bỏ học

**Bối cảnh:** Nhóm AI muốn dùng tiến độ, điểm, clickstream và tuổi để tự xếp học viên thành các nhóm nguy cơ và quyết định mức hỗ trợ.

**Yêu cầu:** Viết purpose mới, trường thật sự cần, tác động đến chủ thể, phương án ít dữ liệu, cơ chế phản hồi và PIA/DPIA screening.

*Gợi ý:* Dữ liệu suy luận vẫn có thể là dữ liệu cá nhân; xem tính chính xác, thiên lệch, quyền và mục đích độc lập.

### Bài tập 9 — SDK phân tích tự gửi dữ liệu mới

**Bối cảnh:** Sau cập nhật app, một SDK gửi cả URL chứa mã tài khoản và thuộc tính học tập dù tài liệu nội bộ chỉ duyệt thống kê tổng hợp.

**Yêu cầu:** Nêu sai lệch policy với network, bước chặn xử lý, đối soát nhà cung cấp và điều kiện trước khi bật lại.

*Gợi ý:* Cần kiểm tra thực tế, không chỉ sửa notice; nếu dữ liệu đã truyền, xem nghĩa vụ xử lý sự cố và khắc phục tương ứng.

## 31. Checklist sử dụng dữ liệu nội bộ đúng mục đích đã khai báo

- [ ] Hoạt động có **mục đích cụ thể**, owner và kết quả nghiệp vụ rõ.
- [ ] Mục đích đã được đánh giá về căn cứ/điều kiện pháp luật thực sự áp dụng.
- [ ] Thông báo và cách thu dữ liệu phản ánh hoạt động xử lý thực tế.
- [ ] Không dùng câu “đã công bố” làm giấy phép thu hoặc dùng mọi dữ liệu.
- [ ] Dữ liệu/field được map với purpose và đã thử phương án ít xâm lấn hơn.
- [ ] Actor, thao tác, nhóm chủ thể, tenant, tài nguyên và phạm vi thời gian được xác định.
- [ ] Quyền đọc hệ thống được tách khỏi quyền sử dụng cho mục đích mới.
- [ ] API dùng DTO/projection theo consumer, không serialize nguyên entity.
- [ ] Query/report chỉ truy xuất cột và bản ghi cần; dữ liệu tổng hợp được đánh giá tái nhận diện.
- [ ] Tác vụ thứ cấp (analytics, marketing, AI, profiling) không tự kế thừa căn cứ từ mục đích ban đầu.
- [ ] Có quy trình review khi thay đổi mục đích, nguồn, field, luật, đối tác hoặc vùng xử lý.
- [ ] Purpose registry có phiên bản, hiệu lực, owner, reviewer và quyền phê duyệt đáng tin cậy.
- [ ] `REVIEW_REQUIRED` và thiếu policy không được diễn giải thành `PERMIT`.
- [ ] Consent/preference (khi cần) được kiểm tra theo **đúng chủ thể và mục đích** tại thời điểm xử lý.
- [ ] Hoạt động thiết yếu có căn cứ độc lập không bị phụ thuộc nhầm vào lựa chọn marketing.
- [ ] Nhân viên hỗ trợ và giảng viên chỉ xem dữ liệu trong nhiệm vụ/tài nguyên được giao.
- [ ] Tài khoản service không có quyền export/bulk ngoài nhu cầu cụ thể.
- [ ] SDK, log, APM, queue, DLQ, cache, notebook, warehouse và backup đều nằm trong bản đồ dữ liệu.
- [ ] Vendor/recipient, subprocessor và onward transfer được xem xét về vai trò, mục đích, trường và retention.
- [ ] Không đưa PII thật vào AI/test/staging ngoài phạm vi được đánh giá.
- [ ] Dữ liệu suy luận/embedding/định danh giả danh hóa được xem xét khả năng liên kết.
- [ ] Retention/disposition theo mục đích, bản sao và nghĩa vụ cụ thể; legal hold có phạm vi và review.
- [ ] Quyền truy cập, sửa, xóa, phản đối, hạn chế hoặc rút lựa chọn được triển khai trên các hệ thống liên quan theo luật áp dụng.
- [ ] Restore không hồi sinh dữ liệu hoặc hoạt động đã được dừng/xóa hợp lệ.
- [ ] Privacy risk/PIA/DPIA được xem xét khi luật và rủi ro yêu cầu.
- [ ] Có exact-field, authz, network, choice, worker, export và retention integration tests.
- [ ] Audit có purpose/actor/operation/decision nhưng tránh log nội dung cá nhân thừa.
- [ ] Có cơ chế phát hiện truy cập sai mục đích, dừng, điều tra và khắc phục.
- [ ] Khi purpose kết thúc, có owner quyết định ngừng luồng, điều phối bản sao và xem lại điều kiện còn hiệu lực.
- [ ] Mọi ngoại lệ được phân quyền và giới hạn; không dùng risk acceptance thay nghĩa vụ pháp lý.

## 32. Tổng kết

1. **Sử dụng theo mục đích đã khai báo là thực thi giới hạn mục đích trên dữ liệu thực**, không phải chỉ đưa một câu chung vào privacy notice.
2. **Có dữ liệu, có quyền đọc, có hợp đồng hoặc có consent ở mục đích A không tự cho phép mục đích B.** Mỗi hoạt động phải có điều kiện và phạm vi tương ứng.
3. **Mục đích phải cụ thể để kiểm tra được:** ai sử dụng, trường gì, làm gì, trên tài nguyên nào, chia sẻ cho ai, giữ bao lâu và người có dữ liệu có quyền gì.
4. **Sử dụng thứ cấp cần được đánh giá**, không mặc định bị cấm hoặc được phép; xem pháp luật, mối liên hệ mục đích, hoàn cảnh thu, tác động và biện pháp bảo vệ.
5. **Policy phải đi vào runtime:** purpose gate, object authorization, field allowlist, DTO, consent/choice khi cần, audit minimization và test E2E.
6. **Nội bộ cũng có thể sử dụng sai mục đích**: analyst, marketing, support, AI, log và staging đều cần phạm vi rõ ràng.
7. **Data Owner, Privacy Owner, Legal, Security và Engineering cùng chịu phần trách nhiệm khác nhau**, có phê duyệt và bằng chứng khi thay đổi.
8. **Mục đích có vòng đời**: khi thay đổi hoặc kết thúc phải ngừng luồng không còn điều kiện, rà soát retention, bên nhận và quyền, tránh phục hồi dữ liệu cũ vào hoạt động đã dừng.

> **Câu hỏi quan trọng nhất ở design/code review:** “Hành động đang dùng *dữ liệu nào*, để thực hiện *mục đích cụ thể nào* đã được đánh giá và thông tin phù hợp, bởi *ai* trên *tài nguyên nào*, với *điều kiện và bên nhận nào* — và bằng chứng thực tế nào cho thấy không có luồng nội bộ, SDK, báo cáo hoặc worker nào đang **âm thầm sử dụng dữ liệu ngoài phạm vi đó**?”
