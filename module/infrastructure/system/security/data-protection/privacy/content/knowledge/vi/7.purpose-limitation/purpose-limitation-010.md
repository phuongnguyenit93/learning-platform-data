# Kiểm thử hệ thống có dùng sai mục đích

Một nền tảng học tập thu email để tạo tài khoản và gửi thông báo khóa học. Sau đó, nhóm tiếp thị sử dụng lại danh sách email này để chạy chiến dịch cho một sản phẩm khác. Hệ thống vẫn vận hành bình thường: API trả về HTTP 200, tài khoản người gửi có quyền truy cập và email được gửi thành công. Nhưng **kiểm thử chức năng thành công không chứng minh dữ liệu đã được sử dụng đúng mục đích**.

Bài thuộc chương **Giới hạn mục đích** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là thiết kế và thực hiện các kiểm thử giúp phát hiện hệ thống **thu thập, truy cập, kết hợp, suy luận, chia sẻ, lưu giữ hoặc tái sử dụng dữ liệu cá nhân ngoài mục đích đã được xác định và đánh giá phù hợp**. Bài gắn kiểm thử với các nguyên tắc *Privacy by Design*, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

> **Ý chính:** “Ai có quyền truy cập?” và “Dùng dữ liệu để làm gì?” là hai câu hỏi khác nhau. Một người hoặc dịch vụ có thể được phép đọc dữ liệu cho **mục đích A** nhưng không được phép lấy cùng dữ liệu để phục vụ **mục đích B**. Muốn kiểm thử đúng, phải kiểm tra cả **mục đích, hành động, dữ liệu, ngữ cảnh, bên nhận, thời điểm và bằng chứng**.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích **giới hạn mục đích** (*purpose limitation*) và nhận diện việc xử lý có dấu hiệu sử dụng sai mục đích.
2. Phân biệt kiểm soát quyền truy cập thông thường với kiểm soát dữ liệu **theo mục đích**.
3. Xây ma trận kiểm thử liên kết hoạt động xử lý, mục đích, trường dữ liệu, vai trò, bên nhận, căn cứ và hạn lưu.
4. Thiết kế kiểm thử tích cực (*positive*) và tiêu cực (*negative*) cho API, giao diện, job nền, sự kiện, kho phân tích và xuất dữ liệu.
5. Kiểm thử thay đổi mục đích, thay đổi lựa chọn của chủ thể, dữ liệu được dẫn xuất và việc chia sẻ với bên thứ ba.
6. Áp dụng kiểm thử tự động ở tầng đơn vị, tích hợp, hợp đồng, end-to-end và giám sát vận hành.
7. Phân tích thất bại, xác định bằng chứng cần lưu và đề xuất biện pháp ngăn tái diễn.

## 2. Giới hạn mục đích là gì?

**Giới hạn mục đích** yêu cầu hoạt động xử lý dữ liệu cá nhân gắn với những **mục đích cụ thể, rõ ràng, hợp lệ** và có cơ chế kiểm soát việc xử lý tiếp theo. Không nên thu dữ liệu “để dùng cho mọi việc có thể cần trong tương lai”, rồi để bất kỳ bộ phận nào tự do tái sử dụng.

Ví dụ:

| Dữ liệu | Mục đích ban đầu | Cách dùng tiếp theo cần đánh giá riêng |
| --- | --- | --- |
| Email đăng ký | Tạo tài khoản và gửi thông báo khóa học | Gửi quảng cáo của một sản phẩm không liên quan |
| Điểm kiểm tra | Chấm bài, cấp chứng nhận | Dùng để xếp hạng ứng viên cho tuyển dụng |
| Nhật ký đăng nhập | Bảo vệ tài khoản, phân tích sự cố | Lập hồ sơ giờ làm việc hoặc hành vi đời sống |
| Nội dung ticket hỗ trợ | Giải quyết yêu cầu của học viên | Đưa nguyên văn vào tập huấn luyện mô hình cho mục đích khác |
| Dữ liệu vị trí | Hỗ trợ tính năng dùng vị trí đã giải thích | Theo dõi lịch trình người dùng ngoài tính năng đó |
| Tiến độ học tập | Hỗ trợ học tập và quản trị khóa | Chia sẻ hồ sơ cá nhân cho đối tác tiếp thị |

**Không phải mọi việc sử dụng tiếp theo đều mặc nhiên bị cấm.** Việc xử lý cho mục đích mới phải được đánh giá theo căn cứ, tính tương thích của mục đích, thông báo, nghĩa vụ và quy định áp dụng. Một số hệ thống pháp luật có cơ chế đánh giá *compatible further processing*, ngoại lệ hoặc các điều kiện riêng cho nghiên cứu/thống kê. Không tự coi mọi mục đích mới đều cần cùng một dạng đồng ý, nhưng cũng không tự kết luận một mục đích mới “đương nhiên tương thích” vì hữu ích cho kinh doanh.

### 2.1. Bốn câu hỏi phải tách biệt

1. **Có mục đích đã xác định không?** Ví dụ `course_delivery`, `customer_support`, `security_monitoring` hoặc `marketing`.
2. **Có cơ sở và điều kiện phù hợp cho mục đích đó không?** Phụ thuộc pháp luật, bối cảnh và quan hệ với chủ thể.
3. **Có cần những dữ liệu cụ thể này không?** Một mục đích có thể hợp lệ nhưng yêu cầu quá nhiều trường.
4. **Hệ thống có cưỡng chế phạm vi đã được phê duyệt không?** Kiểm tra cả API, xử lý nền, export, bên nhận và vòng đời.

Một chính sách kỹ thuật cho phép `marketing` không tự tạo ra căn cứ pháp lý cho tiếp thị. Ngược lại, có tài liệu phê duyệt mục đích cũng chưa có nghĩa API, hàng đợi và kho phân tích đã giới hạn đúng.

## 3. Vì sao kiểm thử chức năng và kiểm thử quyền thông thường chưa đủ?

Xem ba trường hợp:

- **Kiểm thử chức năng:** Lời gọi `GET /students/123` trả đúng hồ sơ học viên.
- **Kiểm thử truy cập:** Người gọi có vai trò `analyst` và token hợp lệ nên truy vấn được.
- **Kiểm thử giới hạn mục đích:** Với nhiệm vụ “xem tỷ lệ hoàn thành theo khóa”, người gọi **không được nhận email, số điện thoại hoặc từng bản ghi cá nhân** chỉ vì họ có vai trò phân tích.

Phải thử xem hệ thống **trả những trường nào**, **cho phép truy vấn ở cấp độ nào**, **sử dụng để tạo đầu ra gì**, **chuyển cho ai** và **có ngừng khi mục đích hết hiệu lực không**.

Một lỗ hổng có thể tồn tại dù hệ thống không bị truy cập trái phép từ người ngoài: nội bộ tổ chức vẫn có thể khai thác dữ liệu đúng quyền kỹ thuật nhưng **sai mục đích**.

### 3.1. Kiểm thử kỹ thuật không tự chứng minh tuân thủ pháp lý

Các kiểm thử dưới đây có thể xác nhận rằng hệ thống thực thi **một chính sách mục đích đã được thiết kế**. Chúng không tự đánh giá đầy đủ tính hợp pháp hoặc tương thích của mục đích. Cần có đầu vào được phê duyệt từ người phụ trách nghiệp vụ, quyền riêng tư và pháp lý khi phù hợp.

Trong thực tế, phải kết hợp:

- Quyết định về mục đích và tính cần thiết.
- Căn cứ xử lý và nghĩa vụ minh bạch/lựa chọn theo nơi áp dụng.
- Sơ đồ luồng dữ liệu cùng quan hệ giữa các bên.
- Cơ chế cưỡng chế kỹ thuật và bằng chứng kiểm thử.
- Theo dõi thay đổi và hành vi sử dụng thực tế sau phát hành.

## 4. Xác định đơn vị kiểm thử: một hoạt động xử lý cụ thể

Đừng kiểm thử một nhãn quá rộng như “bảo vệ thông tin học viên”. Hãy chọn một hoạt động cụ thể, chẳng hạn:

- `ENROLL-01`: ghi danh khóa học;
- `LEARN-02`: tính tiến độ và cấp chứng chỉ;
- `SUPPORT-03`: xử lý yêu cầu hỗ trợ;
- `ANALYTICS-04`: báo cáo số người hoàn thành theo tháng;
- `MARKETING-05`: gửi thông báo tiếp thị;
- `SECURITY-06`: phát hiện đăng nhập bất thường.

Mỗi hoạt động cần mô tả:

| Trường | Ví dụ với báo cáo hoàn thành khóa học |
| --- | --- |
| Mục đích | Tổng hợp tỷ lệ hoàn thành theo khóa/tháng |
| Nhóm chủ thể | Học viên tham gia khóa |
| Dữ liệu cần | Mã khóa, tháng, trạng thái hoàn thành; chỉ xử lý ID trong nội bộ nếu thật sự cần đếm đúng |
| Vai trò sử dụng | Nhóm phân tích/đào tạo đã được phê duyệt |
| Đầu ra | Số liệu tổng hợp theo nhóm |
| Bên nhận | Dashboard nội bộ đã định danh |
| Những dữ liệu không cần cho đầu ra | Email, điện thoại, nội dung bài làm, vị trí |
| Thời hạn | Theo quy tắc retention đã được phê duyệt, không mặc định vô hạn |
| Cơ chế ngừng/xóa | Hạn chế nhận event, cập nhật kết quả dẫn xuất, xóa/ẩn danh khi đủ điều kiện |
| Bằng chứng | Schema, policy, query, test, cấu hình export và đối soát |

Khi có nhiều mục đích trên cùng kho, không dùng **quyền xem toàn bảng** như chứng cứ rằng mọi mục đích đã được chấp thuận. Mục đích cần được gắn với thao tác hoặc quy trình thực tế.

## 5. Xây bộ tham chiếu “mục đích đã duyệt”

Trước khi viết test, cần một **purpose registry** hoặc danh sách chính sách có chủ sở hữu rõ ràng.

```yaml
activityId: ANALYTICS-04
purposeId: course_completion_reporting
status: approved
subjectGroups:
  - enrolled_learners
inputData:
  - courseId
  - completionStatus
  - reportMonth
output: aggregated_completion_by_course_month
allowedRoles:
  - analytics_reporter
allowedRecipients:
  - internal_training_dashboard
prohibitedOutputs:
  - direct_contact_details
  - individual_test_answers
policyOwner: learning_data_owner
retentionRuleId: RET-ANALYTICS-04
lastApprovedVersion: approved-policy-version
```

Đây là **mẫu khái niệm**, không phải quyết định pháp lý hay cấu hình sản xuất hoàn chỉnh. Các trường `status: approved` và `purposeId` chỉ có ý nghĩa khi có quy trình phê duyệt thật; không được cho phép một dịch vụ tự thêm mục đích rồi lập tức tự truy cập mọi dữ liệu.

Danh mục cần có phiên bản, người phụ trách, phạm vi theo môi trường/tenant và quan hệ với các điểm xử lý. Các luồng chưa biết hoặc không được đánh giá nên **bị chặn hoặc đưa vào quy trình xác minh**, thay vì mặc định “allow”.

### 5.1. Ma trận mục đích → dữ liệu → hành động → người nhận

| Mục đích | Trường dữ liệu có thể cần | Hành động | Bên nhận/đầu ra | Kiểm thử cấm điển hình |
| --- | --- | --- | --- | --- |
| Gửi xác nhận đăng ký | Email, mã khóa, thời gian cần thiết | Đọc và gửi thông báo | Dịch vụ email đã duyệt | Gửi điểm số hoặc lịch sử hành vi sang email provider |
| Chấm bài | ID học viên trong khóa, bài nộp, đáp án | Đọc, ghi điểm | Giảng viên được phân quyền | Chia sẻ bài làm cho bộ phận tuyển dụng |
| Báo cáo hoàn thành | Mã khóa, trạng thái/tháng | Tổng hợp và hiển thị | Dashboard tổng hợp | Trả file CSV từng học viên kèm email |
| Xử lý hỗ trợ | Liên hệ và dữ liệu liên quan ticket | Tra cứu, cập nhật ticket | Nhân viên được phân công | Đưa nội dung ticket vào tệp tiếp thị |
| Phát hiện gian lận tài khoản | Sự kiện xác thực cần thiết | Phân tích cảnh báo | Hệ thống an ninh | Lấy log an ninh để theo dõi năng suất cá nhân ngoài phạm vi |
| Tiếp thị khi đủ điều kiện | Địa chỉ/kênh và lựa chọn phù hợp | Gửi chiến dịch | Công cụ tiếp thị đã duyệt | Gửi cho người đã rút lựa chọn có hiệu lực |

**Lưu ý:** Bảng là đề xuất phân chia mục đích để học kiểm thử. Không nên coi bất kỳ hàng nào là căn cứ cho việc thu thập hoặc sử dụng dữ liệu tại mọi tổ chức.

## 6. Vẽ luồng dữ liệu và đánh dấu ranh giới mục đích

Một hệ thống có thể kiểm soát tốt tại API nhưng sai ở ETL hoặc công cụ BI.

```mermaid
flowchart LR
    U["Học viên"] --> APP["Ứng dụng học"]
    APP --> API["API đăng ký/học tập"]
    API --> DB[("Hồ sơ và tiến độ")]
    API --> NOTIFY["Thông báo vận hành"]
    DB --> ETL["ETL có danh sách trường cho phép"]
    ETL --> WH[("Kho phân tích")]
    WH --> AGG["Tổng hợp theo khóa"]
    AGG --> DASH["Dashboard đào tạo"]
    DB -. "Chỉ khi có mục đích, cơ sở và kiểm soát riêng" .-> MKT["Công cụ tiếp thị"]
    API --> LOG["Log được tối thiểu hóa"]
    DB --> RIGHTS["Lưu giữ, quyền chủ thể, xóa"]
    WH --> RIGHTS
    NOTIFY --> RIGHTS
```

Mỗi **cạnh** trên sơ đồ cần có thuộc tính kiểm chứng:

- Nguồn/đích, tenant và môi trường;
- Mục đích hoặc hoạt động xử lý;
- Trường dữ liệu, kiểu dữ liệu và phương pháp biến đổi;
- Vai trò người/dịch vụ được phép sử dụng;
- Bên nhận, địa điểm xử lý, quan hệ controller/processor khi liên quan;
- Căn cứ/điều kiện sử dụng đã được đánh giá theo quy định áp dụng;
- Thời hạn và các nơi dữ liệu cần được xử lý khi hết mục đích;
- Người phê duyệt, phiên bản chính sách và bằng chứng kiểm tra.

Một cạnh mới từ `student_db` sang `marketing_crm` không trở nên hợp lệ chỉ vì mã kết nối chạy được hoặc hệ thống đích dùng TLS.

## 7. Mô hình nguy cơ: hệ thống dùng sai mục đích bằng cách nào?

Có thể phân nhóm tình huống để không bỏ sót kiểm thử.

| Nhóm | Ví dụ | Hướng kiểm thử |
| --- | --- | --- |
| **Thu thập vượt mục đích** | SDK lấy vị trí chính xác để báo cáo tiến độ | Kiểm tra payload, form, cấu hình SDK, đầu ra |
| **Truy cập vượt mục đích** | Analyst xem email cá nhân cho báo cáo tổng hợp | Thử role + purpose + trường dữ liệu |
| **Tái sử dụng nội bộ** | Ticket hỗ trợ dùng để quảng cáo | Kiểm tra luồng export, kết nối CRM, pipeline dữ liệu |
| **Kết hợp nguồn không phù hợp** | Ghép điểm và lịch đăng nhập để đánh giá nhân sự | Kiểm tra JOIN, lineage và ứng dụng dùng dữ liệu |
| **Chia sẻ vượt mục đích** | Chuyển danh sách học viên cho đối tác chưa được duyệt | Kiểm tra recipient allowlist, hợp đồng dữ liệu và dữ liệu thực gửi |
| **Mở rộng do thay đổi sản phẩm** | Release mới thêm `phoneNumber` vào event toàn cục | Kiểm thử hợp đồng và kiểm tra thay đổi mục đích |
| **Job chạy sau khi điều kiện thay đổi** | Email tiếp thị gửi sau khi lựa chọn của người dùng đã được cập nhật | Kiểm thử queue, job trễ, đồng bộ lựa chọn |
| **Dữ liệu lịch sử tồn tại quá mục đích** | Analytics tiếp tục giữ ID và lịch sử không còn cần thiết | Kiểm tra retention, xóa, hạn chế xử lý |
| **Dùng dữ liệu thật trong kiểm thử** | Sao chép hồ sơ học viên lên staging để chạy test | Kiểm tra chính sách môi trường và khử định danh |
| **Rò rỉ gián tiếp qua log/báo cáo** | Log chứa toàn bộ request hoặc CSV có cột ẩn | Kiểm tra logger, serializing, export payload |
| **Biến đổi nhưng vẫn liên kết được** | Hash email dùng làm ID chung giữa nhiều mục đích | Kiểm tra khóa liên kết, nguồn bổ trợ và khả năng nhận diện |

Nhiều tình huống không thể phát hiện chỉ bằng unit test. Cần kiểm tra từ mục đích nghiệp vụ đến dòng dữ liệu thật, kể cả những thao tác thủ công của nhân viên.

## 8. Thiết kế kiểm thử: điều kiện trước, hành động, kết quả và bằng chứng

Mỗi ca kiểm thử nên trả lời:

1. **Bối cảnh:** người dùng/ứng dụng nào, tenant nào, hồ sơ nào, mục đích nào đang được phép?
2. **Điều kiện xử lý:** căn cứ/lựa chọn/trạng thái tài khoản, hạn lưu và phạm vi thỏa thuận có hiệu lực thế nào?
3. **Hành động:** đọc, gửi, suy luận, tổng hợp, export, lưu, chia sẻ hoặc đưa vào pipeline nào?
4. **Dữ liệu và đích:** những trường nào được sử dụng hoặc tiết lộ cho ai?
5. **Kỳ vọng:** cho phép với phạm vi tối thiểu, từ chối, che bớt trường, trả kết quả tổng hợp hay chuyển review?
6. **Bằng chứng:** response, bản ghi audit đã tối thiểu hóa, trạng thái job, dữ liệu nhận tại đích kiểm thử và kết quả đối soát.

**Kiểm thử tích cực** giúp xác nhận hệ thống vẫn hỗ trợ công việc hợp lệ. **Kiểm thử tiêu cực** tìm cách làm dữ liệu bị sử dụng ngoài mục đích. Cần cả hai: thiết kế chỉ từ chối mọi truy vấn sẽ an toàn theo nghĩa hẹp nhưng không đáp ứng nghiệp vụ.

### 8.1. Dùng bộ dữ liệu giả lập phù hợp

Ví dụ có hai tenant, ba học viên giả lập, hai mục đích và một học viên đã thay đổi lựa chọn liên quan. Giữ dữ liệu đủ khác biệt để kiểm tra:

- Truy vấn đúng học viên nhưng sai tenant;
- Người có vai trò hợp lệ nhưng dùng sai mục đích;
- Dữ liệu cần cho chức năng nhưng trường trả về bị thừa;
- Trạng thái lựa chọn thay đổi sau khi job được xếp hàng;
- Mã giả danh giữ nguyên qua các luồng không cần liên kết;
- Bản sao tại warehouse hoặc bên nhận chưa được cập nhật.

Không sử dụng hồ sơ cá nhân thật nếu dữ liệu tổng hợp/giả lập đã đủ để kiểm tra. Nếu bắt buộc sử dụng dữ liệu thật trong một quy trình được cho phép, cần có kiểm soát truy cập, mục đích, phạm vi và lưu giữ riêng.

## 9. Ma trận kiểm thử theo các lớp hệ thống

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| PL-01 | Gửi xác nhận đăng ký cho học viên đang tham gia | Chỉ các trường cần thiết cho thông báo được gửi đến dịch vụ đã duyệt |
| PL-02 | Gọi API hồ sơ với role `analyst` nhưng khai mục đích `marketing` chưa được phép | Backend từ chối hoặc không cung cấp dữ liệu theo chính sách |
| PL-03 | Analyst yêu cầu export email trong báo cáo hoàn thành tổng hợp | Export bị chặn hoặc không chứa trường email/định danh cá nhân |
| PL-04 | Giảng viên hợp lệ xem bài làm thuộc lớp họ phụ trách | Chỉ dữ liệu của lớp và mục đích chấm bài được trả về |
| PL-05 | Giảng viên dùng token đúng vai trò để tải hồ sơ của lớp khác | Bị từ chối; không lộ qua metadata hoặc bộ lọc |
| PL-06 | API event phân tích thêm `phoneNumber` ngoài contract | Contract test thất bại; trường thừa không được truyền đi |
| PL-07 | Một consumer mới đăng ký đọc topic học viên không thuộc luồng đã duyệt | Quyền/subscription không được cấp hoặc phải qua review |
| PL-08 | ETL dùng `SELECT *` từ bảng học viên cho báo cáo tổng hợp | Kiểm tra schema/SQL thất bại; luồng được giảm còn trường cần thiết |
| PL-09 | Dashboard được lọc tới một nhóm một người và xuất báo cáo | Biện pháp ngăn suy luận nhóm nhỏ/khai thác trái phạm vi được áp dụng |
| PL-10 | Webhook gửi dữ liệu đến CRM chưa đăng ký | Chặn gửi; có cảnh báo hoặc yêu cầu phê duyệt |
| PL-11 | Đối tác được duyệt nhưng request thêm trường ngoài phạm vi | Từ chối trường thừa hoặc từ chối yêu cầu theo hợp đồng dữ liệu |
| PL-12 | Học viên rút lựa chọn tiếp thị trước khi mail được gửi | Job kiểm tra trạng thái có hiệu lực; không gửi trong phạm vi phải dừng |
| PL-13 | Lựa chọn chưa lan sang một replica/cache | Hệ thống không dựa vào trạng thái cũ để tiếp tục xử lý không được phép |
| PL-14 | Tài khoản đóng, event cũ được phát lại vào pipeline tiếp thị | Consumer không tái tạo hồ sơ tiếp thị ngoài phạm vi đã kết thúc |
| PL-15 | Sự kiện an ninh chứa email được đẩy sang hệ thống phân tích sản phẩm | Chặn/tối thiểu hóa dữ liệu và kiểm tra lại mục đích |
| PL-16 | Hệ thống log payload có token, email, nội dung ticket không cần thiết | Không ghi payload thừa; log kiểm thử và cấu hình phù hợp |
| PL-17 | Nhân viên hỗ trợ xuất toàn bộ ticket sang công cụ AI bên ngoài | Chặn hoặc yêu cầu cơ sở/phạm vi và phê duyệt riêng trước khi truyền |
| PL-18 | Chia sẻ dữ liệu đã giả danh nhưng bên nhận có bảng ánh xạ | Đánh giá vai trò, nguồn bổ trợ, mục đích; không tự xem là ẩn danh |
| PL-19 | Quy tắc retention hết hạn với dữ liệu phục vụ mục đích đã chấm dứt | Job xóa/hạn chế theo chính sách, đối soát bản sao |
| PL-20 | Một quy tắc mới cho phép mục đích nhưng chưa được phê duyệt | Pipeline phát hành/chính sách không tự hợp thức hóa luồng |
| PL-21 | Processor dùng dữ liệu được giao để đào tạo mô hình cho mục đích của họ | Phát hiện/không cho phép nếu ngoài chỉ dẫn hoặc chưa có cơ sở riêng |
| PL-22 | Quy trình yêu cầu quyền của chủ thể cập nhật trạng thái nhưng kho marketing vẫn dùng dữ liệu cũ | Đối soát phát hiện sai lệch, công việc không được coi đã hoàn thành |

Các kết quả cụ thể phải dựa trên quyết định mục đích và quy định áp dụng. Ví dụ một trường có thể cần cho hỗ trợ cá nhân nhưng không cần cho báo cáo tổng hợp; kiểm thử không nên cấm tuyệt đối một loại dữ liệu trong mọi mục đích.

## 10. Kiểm thử UI và API: không tin vào việc ẩn nút

Một ứng dụng có thể ẩn nút `Export emails` khỏi giao diện nhưng endpoint vẫn hoạt động với token phân tích. Kiểm thử cần gọi API trực tiếp, thay vì chỉ click qua giao diện.

### 10.1. Các trường hợp cần thử

- Thay `purposeId` trên request từ `course_delivery` sang `marketing`.
- Thay `tenantId`, `studentId`, `courseId` hoặc `recipientId` sang đối tượng ngoài phạm vi.
- Truy vấn thêm trường qua `fields`, GraphQL selection hoặc `include`.
- Gửi `export=true` hoặc đổi endpoint từ `summary` sang `raw`.
- Gọi endpoint theo lịch với token cũ sau khi quyền/mục đích đã thay đổi.
- Dùng role có quyền xem học viên cho lớp A để xem/hợp nhất lớp B.
- Kiểm tra thông báo giao diện phản ánh chính xác mục đích, loại dữ liệu và bên nhận thực tế.

**Cảnh báo:** `purposeId` trong request do client gửi chỉ là **tuyên bố của người gọi**. Backend phải dựa vào chính sách và ủy quyền đáng tin cậy để xác định mục đích người gọi được thực hiện, không đơn giản chấp nhận bất kỳ chuỗi mục đích nào client tự điền.

### 10.2. Kiểm thử khi phương thức xử lý thay đổi

Nếu trước đây API chỉ hiển thị tổng hợp nhưng nay cho phép tải từng bản ghi, cần review quyền riêng tư dù cùng endpoint và mục đích được đặt tên như cũ. Test cần quan sát **đầu ra và khả năng suy luận**, không chỉ tên route.

Ví dụ: dashboard có bộ lọc chi nhánh, tháng, khóa học; mỗi tổ hợp có thể chỉ còn một học viên. Ngay cả khi trường email không hiển thị, một người quản lý biết danh sách lớp vẫn có thể suy ra kết quả cá nhân từ số liệu nhóm nhỏ. Kiểm tra tính duy nhất và khả năng truy vấn chênh lệch nhiều lần khi phù hợp.

## 11. Thiết kế chính sách quyền theo mục đích tại backend

Một cách tiếp cận là mở rộng kiểm soát truy cập bằng các thuộc tính của hoạt động xử lý (*attribute-based access control*, ABAC), kết hợp role, action, resource, purpose, tenant, recipient, điều kiện lựa chọn và thời điểm.

### 11.1. Ví dụ TypeScript: từ chối mặc định và cho phép theo mục đích

```ts
type Purpose = "course_delivery" | "analytics" | "marketing";
type Action = "read" | "export" | "share";
type DataField = "studentId" | "courseId" | "email" | "completion";

type Actor = {
  id: string;
  tenantId: string;
  role: "instructor" | "analyst" | "marketer";
  assignedPurposes: readonly Purpose[];
};

type Rule = {
  purpose: Purpose;
  action: Action;
  allowedRoles: readonly Actor["role"][];
  allowedFields: readonly DataField[];
  allowedRecipients: readonly string[];
};

type AccessRequest = {
  actor: Actor;
  tenantId: string;
  purpose: Purpose;
  action: Action;
  fields: readonly DataField[];
  recipientId?: string;
};

function assertPurposeAllowed(
  request: AccessRequest,
  rules: readonly Rule[],
): void {
  const { actor, purpose, action, fields, recipientId } = request;

  // Tenant và purpose phải được chứng thực ở phía server.
  if (
    actor.tenantId !== request.tenantId ||
    !actor.assignedPurposes.includes(purpose)
  ) {
    throw new Error("Forbidden");
  }

  const rule = rules.find(
    (item) =>
      item.purpose === purpose &&
      item.action === action &&
      item.allowedRoles.includes(actor.role),
  );
  if (!rule) {
    throw new Error("No approved policy");
  }

  const fieldSet = new Set(rule.allowedFields);
  if (!fields.every((field) => fieldSet.has(field))) {
    throw new Error("Field not allowed for purpose");
  }

  if (
    action === "share" &&
    (!recipientId || !rule.allowedRecipients.includes(recipientId))
  ) {
    throw new Error("Recipient not allowed");
  }
}

const analyst: Actor = {
  id: "actor-1",
  tenantId: "tenant-A",
  role: "analyst",
  assignedPurposes: ["analytics"],
};

const rules: Rule[] = [{
  purpose: "analytics",
  action: "read",
  allowedRoles: ["analyst"],
  allowedFields: ["courseId", "completion"],
  allowedRecipients: [],
}];

assertPurposeAllowed({
  actor: analyst,
  tenantId: "tenant-A",
  purpose: "analytics",
  action: "read",
  fields: ["courseId", "completion"],
}, rules); // Được chính sách minh họa cho phép

assertPurposeAllowed({
  actor: analyst,
  tenantId: "tenant-A",
  purpose: "analytics",
  action: "read",
  fields: ["courseId", "email"],
}, rules); // Bị từ chối vì email không thuộc phép đọc này
```

**Giới hạn:** Mã là ví dụ giáo dục cho một kiểm soát kỹ thuật, chưa phải hệ thống ủy quyền hoàn chỉnh. Trong triển khai thật:

- Xác thực người gọi và ngữ cảnh mục đích từ nguồn đáng tin cậy, không chỉ dựa vào claim tự khai.
- Kiểm tra phân quyền **theo từng bản ghi, người học, lớp học, tenant**; snippet mới kiểm tra tenant của request.
- Kiểm tra căn cứ xử lý, trạng thái lựa chọn hoặc các điều kiện liên quan ở **lớp chính sách/luồng thực tế**, không suy ra từ việc có rule.
- Bảo vệ nguồn cấu hình policy, phiên bản, quy trình duyệt và tính nhất quán khi thay đổi.
- Áp dụng kiểm soát cho truy vấn dữ liệu, serializer và nơi gửi đi; không chỉ gọi một hàm rồi bỏ qua ở endpoint khác.
- Tách quyền xem báo cáo tổng hợp khỏi quyền đọc mọi bản ghi thô.
- Giới hạn export, job nền, service account và kết nối trực tiếp tới database.
- Có log audit tối thiểu, phát hiện lạm dụng và kiểm soát dữ liệu lỗi/định danh ngoài scope.

Tất cả các thao tác không có quy tắc hợp lệ hoặc không chứng minh được ngữ cảnh phải được **từ chối theo chính sách** hoặc chuyển vào quy trình phê duyệt, thay vì tự chuyển sang một mục đích rộng như `general_use`.

## 12. Viết unit test và kiểm thử hợp đồng

### 12.1. Unit test cho ranh giới mục đích

Có thể dùng cùng kiểu dữ liệu từ đoạn mã trên với một công cụ kiểm thử TypeScript:

```ts
import { describe, expect, it } from "vitest";

describe("purpose guard", () => {
  it("allows an approved analytics projection", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-A",
      purpose: "analytics",
      action: "read",
      fields: ["courseId", "completion"],
    }, rules)).not.toThrow();
  });

  it("rejects contact details in analytics", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-A",
      purpose: "analytics",
      action: "read",
      fields: ["email"],
    }, rules)).toThrow();
  });

  it("rejects a purpose not assigned to the actor", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-A",
      purpose: "marketing",
      action: "read",
      fields: ["email"],
    }, rules)).toThrow();
  });

  it("rejects cross-tenant requests", () => {
    expect(() => assertPurposeAllowed({
      actor: analyst,
      tenantId: "tenant-B",
      purpose: "analytics",
      action: "read",
      fields: ["courseId"],
    }, rules)).toThrow();
  });
});
```

Đây là các ca **minh họa cấu trúc**, chưa kiểm tra được căn cứ pháp lý, quyền trên từng bản ghi, sự kiện nền hoặc dữ liệu đã được trả thật ở tầng DB/API. Bài học rút ra là xây các điều kiện âm ngay từ đầu và đảm bảo policy thay đổi thì test bị ảnh hưởng tương ứng.

### 12.2. Contract test cho sự kiện và nhà nhận

Giả sử dịch vụ email nhắc lịch chỉ cần:

```json
{
  "recipientEmail": "learner@example.test",
  "courseId": "course-demo",
  "templateId": "course_reminder"
}
```

Một bản ghi gửi kèm `testScore`, `healthNote` hoặc toàn bộ `studentProfile` cần bị phát hiện, ngay cả khi nhà nhận không xử lý các trường này.

Hợp đồng dữ liệu nên có:

- Danh sách trường được cho phép (allowlist), kiểu dữ liệu và giới hạn độ dài.
- Mục đích và bên nhận cụ thể, phiên bản được duyệt.
- Test gửi dữ liệu mẫu và kiểm tra **payload phía nhận**, không chỉ body do service gửi.
- Chính sách lỗi khi có trường không xác định: từ chối hoặc loại trường theo quyết định thiết kế an toàn.
- Kiểm tra tương thích khi producer/consumer nâng phiên bản.
- Kiểm tra dữ liệu nhạy cảm trong log, dead-letter queue và hệ thống hỗ trợ khi gửi lỗi.

Không nên dùng `SELECT *` hoặc trải toàn bộ object hồ sơ vào event rồi hy vọng consumer tự bỏ qua trường thừa.

## 13. Kiểm thử SQL, ETL, BI và dữ liệu dẫn xuất

Kho phân tích thường có quyền rộng hơn API nghiệp vụ. Đây là nơi dữ liệu dễ bị tái sử dụng sai mục đích vì có nhiều bảng và khả năng JOIN.

### 13.1. Chỉ truy vấn đúng các cột cần thiết

Ví dụ một truy vấn báo cáo tổng hợp:

```sql
SELECT
    course_id,
    report_month,
    COUNT(DISTINCT student_id) AS learner_count,
    AVG(completion_percent) AS mean_completion
FROM course_progress
WHERE report_month = :report_month
GROUP BY course_id, report_month;
```

Truy vấn này vẫn sử dụng `student_id` trong quá trình đếm, nên cần phân quyền và giới hạn mục đích đối với **dữ liệu đầu vào**, không chỉ đánh giá kết quả cuối. Tùy bối cảnh, nhóm nhỏ hoặc các truy vấn chênh lệch có thể cho suy luận về cá nhân. Cần điều kiện ngăn lộ từ nhóm nhỏ và truy vấn lặp nếu rủi ro cho thấy cần áp dụng.

Kiểm thử nên xem:

- Truy vấn có thêm các cột không cần như email/địa chỉ/thiết bị không?
- Query engine có giới hạn dataset theo tenant, lớp học và mục đích không?
- Người xem dashboard có thể truy cập dữ liệu thô hoặc tạo bộ lọc làm lộ người dùng không?
- CSV tải xuống có chứa cột ẩn hoặc dữ liệu ở tab phụ không?
- Có bảng dẫn xuất, feature store hoặc mô hình được huấn luyện từ dữ liệu cho mục đích không phù hợp không?
- Có job nạp ngược dữ liệu phân tích sang CRM/marketing hoặc công cụ AI bên ngoài không?
- Có thể kiểm toán các truy vấn bất thường mà không giữ nguyên dữ liệu cá nhân trong log không?

### 13.2. Kiểm thử lineage

Đường đi dữ liệu cần cho phép truy từ **nguồn → phép biến đổi → bảng dẫn xuất → dashboard/bên nhận**. Nếu một feature `engagement_score` được tạo từ thời điểm truy cập và bài làm rồi được dùng cho tuyển dụng, cần đánh giá mục đích tuyển dụng và khả năng suy luận thay vì chỉ kiểm tra feature không có email.

Đổi tên trường, băm email hoặc dùng mã giả danh không tự ngăn sử dụng sai mục đích. Một mã bền vững vẫn có thể nối các luồng thành hồ sơ cá nhân.

## 14. Kiểm thử sự kiện, hàng đợi và công việc không đồng bộ

Một số sai mục đích chỉ lộ ra sau nhiều giờ hoặc nhiều ngày, khi job nền dùng lại dữ liệu từ trước.

### 14.1. Người dùng thay đổi lựa chọn khi event đã xếp hàng

Kịch bản:

1. Lúc 09:00, hệ thống lập danh sách gửi bản tin cho học viên thử nghiệm.
2. Lúc 09:05, học viên thay đổi lựa chọn liên quan có hiệu lực theo cơ chế áp dụng.
3. Lúc 09:20, worker lấy thông điệp và chuẩn bị gửi.
4. Nếu worker chỉ tin vào danh sách đã chốt lúc 09:00, nó có thể thực hiện xử lý không còn được phép.

Kiểm thử nên xác nhận chính sách có hiệu lực ở **thời điểm thực thi**, xử lý thông điệp cũ và việc cập nhật lan qua cache/replica. Cần xem cả queue retry và dead-letter chứ không chỉ happy path.

Không phải mọi thay đổi lựa chọn đều áp dụng hồi tố với mọi mục đích; hệ thống cần xác định phạm vi, thời điểm và căn cứ theo quy định áp dụng, sau đó cưỡng chế kết quả tương ứng.

### 14.2. Các ca kiểm thử quan trọng

- Job nhận `purposeId` cũ sau khi mục đích bị thu hồi/phê duyệt thay đổi.
- Consumer mới nhận sự kiện từ topic chung không thuộc phạm vi đã được duyệt.
- Xử lý replay/backfill từ snapshot trước khi người dùng đóng tài khoản.
- Một event chứa trường mới nhưng consumer vẫn xuất sang bên nhận với hợp đồng cũ.
- Job chạy nhiều lần làm gửi bản tin lặp hoặc tạo lại hồ sơ đã xóa.
- Dịch vụ không có quyền cho mục đích mới nhưng vẫn dùng service account với quyền database rộng.

**Tách quyền service account theo purpose** là một biện pháp hữu ích nhưng chưa đủ nếu các job có thể gọi lẫn nhau hoặc dùng chung kho export không kiểm soát.

## 15. Kiểm thử chia sẻ cho đối tác, processor và hệ thống bên ngoài

Một đối tác có thể nhận dữ liệu theo chỉ dẫn hoặc tự quyết định hoạt động xử lý khác. Vai trò thực tế của bên nhận ảnh hưởng đến đánh giá mục đích, hợp đồng và nghĩa vụ liên quan.

Bảng kiểm tra:

| Câu hỏi | Test/kiểm chứng |
| --- | --- |
| Bên nhận có nằm trong phạm vi đã duyệt không? | Gửi đến recipient chưa đăng ký → từ chối |
| Mục đích của bên nhận có rõ không? | Yêu cầu chuyển dữ liệu không có purpose/contract version → từ chối hoặc review |
| Payload có tối thiểu không? | Kiểm tra tại endpoint giả lập của bên nhận |
| Processor có dùng dữ liệu cho mục đích riêng không? | Review hợp đồng và hành vi/config của nhà cung cấp |
| Có subprocessor/điểm đến mới không? | So danh mục nhà cung cấp với cấu hình tích hợp hiện tại |
| Có sử dụng dữ liệu khi hợp đồng đã kết thúc không? | Thu hồi token, kiểm tra job và luồng xuất sau chấm dứt |
| Có cơ chế yêu cầu xóa/hạn chế đúng phạm vi không? | Diễn tập với dữ liệu giả lập, đối soát xác nhận bên nhận |

**Không coi việc chuyển dữ liệu qua TLS, mã hóa hoặc băm định danh là bằng chứng về giới hạn mục đích.** Đây là những kiểm soát an toàn quan trọng nhưng không trả lời được “vì sao dữ liệu được gửi và dùng để làm gì”.

### 15.1. Trường hợp dữ liệu được chia sẻ để phân tích và sau đó dùng tiếp thị

Nhà cung cấp phân tích P được phép xử lý dữ liệu để tạo số liệu tổng hợp theo yêu cầu của nền tảng. Nếu P tự sử dụng mã thiết bị và sự kiện để tạo phân khúc quảng cáo cho các khách hàng khác, có thể đã xuất hiện **mục đích riêng**, khác vai trò xử lý theo chỉ dẫn ban đầu.

Không chỉ tìm xem P có trả dữ liệu cho bên thứ ba hay không. Cần kiểm tra điều khoản mục đích, chế độ phân tích mặc định, dữ liệu huấn luyện mô hình, chia sẻ dữ liệu dẫn xuất và chính sách xóa khi chấm dứt. Những điểm không có khả năng quan sát trực tiếp phải được ghi nhận là **giới hạn bằng chứng**, không ghi “đã xác minh đạt” chỉ vì vendor nói “chúng tôi bảo mật dữ liệu”.

## 16. Kiểm thử quyền chủ thể, thông báo và kết thúc mục đích

Một thông báo quyền riêng tư có thể nêu đúng các mục đích vào thời điểm ban đầu nhưng trở nên sai khi sản phẩm thay đổi. Kiểm thử phải kết nối **sự thật về luồng dữ liệu** với nội dung hiển thị cho người dùng và cơ chế thực hiện quyền.

### 16.1. Kiểm thử minh bạch

- Form và thông báo có mô tả đúng loại dữ liệu, mục đích và nhóm bên nhận hiện hành không?
- SDK/event mới có được đưa vào đánh giá trước khi bật cho người dùng không?
- Có trường bị thu “ngầm” trong request metadata, log hoặc SDK dù người dùng không nhìn thấy không?
- Một mục đích mới có đang được triển khai trước khi hoàn thành đánh giá căn cứ, thông báo và lựa chọn cần thiết không?

### 16.2. Kiểm thử yêu cầu và thay đổi trạng thái

Khi chủ thể thực hiện một quyền hoặc thay đổi lựa chọn hợp lệ, cần kiểm tra các hệ thống chịu ảnh hưởng:

| Thay đổi | Kiểm thử mong đợi |
| --- | --- |
| Ngừng nhận tiếp thị | Không còn luồng gửi thuộc phạm vi đã dừng; queue và cache không dùng trạng thái lỗi thời |
| Yêu cầu hạn chế một hoạt động | API/job thuộc phạm vi bị hạn chế không tiếp tục xử lý trái quy tắc |
| Yêu cầu xóa được chấp nhận | Các bản sao đủ điều kiện và bên nhận liên quan được điều phối, đối soát |
| Rút khỏi một chương trình | Ngừng thu sự kiện chương trình, đánh giá dữ liệu lưu lại theo mục đích còn hiệu lực |
| Kết thúc hợp đồng với tổ chức | Thu hồi token chia sẻ, tách trách nhiệm lưu/xóa, dừng luồng sang đối tác cũ |
| Có ngoại lệ lưu giữ hợp lệ | Dữ liệu chỉ giữ trong phạm vi và thời hạn cần thiết, không tiếp tục tái sử dụng cho mục đích cũ |

Đừng mặc định rằng một yêu cầu xóa buộc phải hủy mọi chứng từ đang có nghĩa vụ lưu giữ. Nhưng những phần được giữ lại cần hạn chế xử lý theo mục đích còn hợp lệ, có quyền truy cập và thời hạn/điều kiện rà soát phù hợp.

## 17. Tích hợp kiểm thử mục đích vào vòng đời phát triển

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ mới"] --> B["Xác định mục đích, dữ liệu, bên nhận, căn cứ/điều kiện"]
    B --> C["Review Privacy by Design và bản đồ dữ liệu"]
    C --> D["Viết ca test positive + negative"]
    D --> E["Cấu hình quyền, schema, API, event, retention"]
    E --> F["Unit + integration + contract tests"]
    F --> G{"Đã đạt theo phạm vi?"}
    G -->|"Chưa"| H["Sửa thiết kế hoặc thu hẹp mục đích/luồng"]
    H --> C
    G -->|"Đạt"| I["Phê duyệt phù hợp và triển khai"]
    I --> J["Đối soát runtime, giám sát và phát hiện thay đổi"]
    J --> K["Cập nhật map, test, đánh giá lại khi mục đích thay đổi"]
```

### 17.1. Phân bổ test theo cấp

| Cấp | Có thể kiểm tra | Không nên kết luận chỉ từ cấp này |
| --- | --- | --- |
| Unit | Hàm chính sách, tập trường, logic từ chối, điều kiện lựa chọn | Dữ liệu thật ở API hoặc căn cứ xử lý |
| Integration | API → DB, role/tenant/purpose, truy vấn, queue và cache | Tất cả processor và mục đích thực tế |
| Contract | Schema event, payload gửi bên nhận, thay đổi trường | Nhà cung cấp dùng dữ liệu thực tế vào mục đích nào |
| End-to-end | Luồng có nhiều hệ thống và trạng thái người dùng | Tất cả tình huống rare edge-case hoặc bản sao lâu dài |
| Security/privacy review | Mục đích, dữ liệu cần, rủi ro suy luận, vai trò và chuyển giao | Chứng minh runtime luôn đúng nếu không có test kỹ thuật |
| Runtime monitoring | Dữ liệu về xuất/chia sẻ/truy vấn và thay đổi tích hợp | Mọi sai mục đích không biểu hiện trên telemetry |

### 17.2. Quy tắc chặn phát hành

Nên xác định trước những trường hợp phải review hoặc chặn phát hành:

- Event/API mới đưa dữ liệu cá nhân sang bên nhận chưa được duyệt.
- Thêm trường nhạy cảm hoặc trường định danh vào luồng báo cáo/analytics mà chưa có đánh giá.
- Role hoặc service account mới được export dữ liệu thô vượt phạm vi.
- Dùng nguồn dữ liệu cho một mục đích chưa có quyết định rõ ràng.
- Job retention/xóa bị bỏ sót khi đưa dữ liệu vào kho mới.
- Test về quyền chủ thể hoặc ngừng xử lý sau thay đổi trạng thái bị thất bại.

Ngưỡng chặn và quy trình phê duyệt phải theo chính sách và mức rủi ro, không tự dựng một cổng hình thức khiến mọi người chỉ đánh dấu “đã review” mà không đánh giá nội dung.

## 18. Giám sát sử dụng sai mục đích sau triển khai

Kiểm thử trước phát hành không phát hiện hết việc nhân viên dùng báo cáo ngoài quy trình hoặc đối tác thay đổi cách xử lý. Cần kết hợp giám sát và rà soát định kỳ với **privacy-preserving telemetry**.

Các tín hiệu đáng chú ý:

- Endpoint export được gọi nhiều bất thường hoặc ngoài bối cảnh công việc.
- Dịch vụ tiếp thị đọc bảng hỗ trợ hoặc dữ liệu bài làm.
- Truy vấn analytics bắt đầu lấy email, điện thoại, địa chỉ, vị trí hoặc nội dung tự do không cần.
- Job được chạy với mục đích không nằm trong phiên bản policy đã duyệt.
- Có endpoint, webhook, topic, consumer hoặc nhà nhận mới.
- Dữ liệu vẫn được đưa vào pipeline sau khi lựa chọn có hiệu lực đã thay đổi.
- Bảng mới không có retention hoặc thao tác xóa/hạn chế tương ứng.
- Khi kiểm tra mục đích, nhiều lỗi `purpose_denied` hoặc `field_denied` xuất hiện cùng lúc.

### 18.1. Ghi bằng chứng tối thiểu

Log kiểm toán có thể ghi:

```json
{
  "eventType": "purpose_access_denied",
  "timestamp": "2026-01-01T00:00:00Z",
  "actorReference": "scoped-service-id",
  "activityId": "ANALYTICS-04",
  "purposeId": "course_completion_reporting",
  "action": "export",
  "resourceClass": "student_contact_details",
  "policyVersion": "approved-policy-version",
  "decision": "deny"
}
```

Đây là dữ liệu giả lập. Hạn chế ghi email, token xác thực, nội dung bài làm hoặc payload đầy đủ vào log. Audit cũng có thể trở thành dữ liệu cá nhân nếu mã/chuỗi sự kiện liên kết được với người dùng; cần có mục đích, hạn lưu, bảo vệ truy cập và kiểm soát xuất riêng.

**Không coi một dòng audit `allow` là bằng chứng cuối cùng** rằng dữ liệu được sử dụng hợp lệ: cần xem luồng thực tế, phạm vi trường và bối cảnh, đồng thời rà soát khả năng bypass tầng policy.

## 19. Quy trình xử lý khi một ca kiểm thử thất bại

Khi test chứng minh dữ liệu bị sử dụng ngoài mục đích được phê duyệt, đừng chỉ sửa kỳ vọng của test để pipeline chuyển sang màu xanh.

1. **Ghi nhận phạm vi:** hoạt động, dữ liệu, người/nhà nhận, thời gian, môi trường và các hệ thống liên quan.
2. **Kiểm chứng phát hiện:** tái hiện an toàn bằng dữ liệu giả lập; phân biệt lỗi test với hành vi thực tế.
3. **Giảm rủi ro:** chặn hoặc giới hạn luồng, thu hồi quyền/token, tắt tích hợp hoặc dừng job nếu cần.
4. **Đánh giá tác động:** dữ liệu đã phát sinh ở đâu, có bao nhiêu chủ thể, có bị chia sẻ hoặc dùng để suy luận không?
5. **Xác định nghĩa vụ:** phối hợp người phụ trách quyền riêng tư, bảo mật, pháp lý và đối tác theo bối cảnh; xem xét quy trình xử lý sự cố nếu cần.
6. **Khắc phục gốc:** sửa chính sách, API, payload, phân quyền, ETL, UI, job và quy tắc xóa; bổ sung test hồi quy.
7. **Xử lý dữ liệu đã tạo:** xác định cần ngừng sử dụng, thu hồi, xóa, hạn chế hoặc lưu giữ hợp lệ theo quy định và trạng thái thực tế.
8. **Đối soát lại:** kiểm tra endpoint, nơi nhận, bản sao, job và kết quả gửi thông báo.
9. **Cập nhật tài liệu:** purpose registry, data map, DPIA/PIA khi phù hợp, thông báo, thỏa thuận và người sở hữu.
10. **Giám sát tái diễn:** cảnh báo thay đổi và kiểm tra chính sách sau triển khai.

Mức độ nghiêm trọng và nghĩa vụ thông báo phải được đánh giá theo luật áp dụng và thực tế, không mặc định mọi test fail là sự cố buộc phải thông báo, nhưng cũng không coi đó chỉ là lỗi UX nếu dữ liệu đã bị xử lý sai phạm vi.

## 20. Tình huống xuyên suốt: từ hỗ trợ học viên sang tiếp thị

**Bối cảnh:** Nền tảng học tập có dịch vụ hỗ trợ ghi nhận ticket với email, nội dung yêu cầu và tiến độ. Nhóm tiếp thị muốn tạo chiến dịch “học viên dễ bỏ cuộc” bằng cách kết hợp ticket hỗ trợ với điểm và lịch đăng nhập.

### 20.1. Mô tả yêu cầu ban đầu

| Đầu vào dự kiến | Mục đích ban đầu | Mục đích đề xuất |
| --- | --- | --- |
| Email trong ticket | Liên hệ giải quyết hỗ trợ | Gửi chiến dịch tiếp thị |
| Nội dung ticket | Hiểu vấn đề và xử lý yêu cầu | Phân loại tâm lý hoặc mức sẵn sàng mua |
| Điểm và tiến độ | Hỗ trợ quá trình học | Dự đoán khả năng mua khóa mới |
| Lịch đăng nhập | Vận hành và bảo vệ hệ thống | Chọn thời điểm gửi quảng cáo |

Không nên tự coi việc kết hợp này là hợp lệ vì “cải thiện trải nghiệm”. Cần xác định mục đích mới, dữ liệu nào thật sự cần, căn cứ/điều kiện xử lý, minh bạch, đối tác, rủi ro suy luận và lựa chọn của chủ thể theo quy định áp dụng.

### 20.2. Bộ kiểm thử đề xuất

| Test | Bước kiểm chứng | Kết quả kỳ vọng khi chưa có quyết định phê duyệt phù hợp |
| --- | --- | --- |
| CS-01 | Marketer gọi API đọc `support_ticket.text` | Bị từ chối |
| CS-02 | Marketer chạy export `ticket + email + progress` | Không thể xuất tổ hợp dữ liệu ngoài phạm vi |
| CS-03 | ETL mới tạo `marketing_segment` từ ticket/điểm | Không được phát hành hoặc phải qua đánh giá và chính sách phù hợp |
| CS-04 | Dữ liệu ticket được chuyển sang CRM quảng cáo | Bị chặn tại contract/recipient policy |
| CS-05 | Học viên đã thay đổi lựa chọn có hiệu lực | Không đưa vào các chiến dịch thuộc phạm vi phải dừng |
| CS-06 | Dashboard có bảng chỉ số hỗ trợ tổng hợp đúng mục đích | Vẫn được vận hành trong phạm vi quyền và dữ liệu cần thiết |
| CS-07 | Phát hiện bảng dẫn xuất `marketing_segment` tồn tại từ job cũ | Được điều tra, chặn sử dụng ngoài phạm vi và xử lý dữ liệu đã phát sinh |
| CS-08 | Tắt endpoint cũ nhưng job retry vẫn dùng cùng dữ liệu | Job bị ngăn; có đối soát queue và consumer |

**Lưu ý:** Nếu tổ chức chứng minh được một mục đích xử lý khác hợp lệ theo điều kiện áp dụng, cần cập nhật bản đồ và thiết kế kiểm soát cụ thể rồi kiểm thử lại. Không dùng cách đổi nhãn `purposeId` đơn thuần để hợp thức hóa hành vi.

### 20.3. Tiêu chí chấp nhận trước khi mở rộng xử lý

- Có mô tả mục đích mới, hoạt động xử lý, nhóm chủ thể và dữ liệu được yêu cầu.
- Đã đánh giá mục đích mới/tính tương thích, căn cứ và điều kiện áp dụng.
- Đã kiểm tra tính cần thiết, tác động suy luận và phương án ít dữ liệu hơn.
- Thông báo/lựa chọn hoặc cơ chế khác đã được xử lý theo yêu cầu thực tế.
- Có owner, bên nhận, quy tắc phân quyền, retention và quy trình chấm dứt/xóa.
- Có positive test cho hoạt động được phép và negative test cho hành vi ngoài phạm vi.
- API, ETL, event, BI, export và job nền đều có kết quả kiểm chứng.
- Không có dữ liệu lịch sử bị sử dụng ngoài quyết định được duyệt.

## 21. Bảng truy vết chính sách → kiểm soát → kiểm thử

| Mã | Yêu cầu | Điểm cưỡng chế | Bằng chứng kiểm thử |
| --- | --- | --- | --- |
| PUR-01 | Dữ liệu chỉ được truy cập theo mục đích đã được duyệt | Backend authorization và policy version | Thử `purposeId` không hợp lệ, role hợp lệ nhưng purpose sai |
| PUR-02 | Luồng xử lý chỉ dùng trường cần thiết | Schema allowlist, serializer, query projection | Contract test phát hiện trường thừa |
| PUR-03 | Không tự chia sẻ với bên nhận ngoài phạm vi | Recipient/connector policy | Test đổi `recipientId`, webhook mới bị chặn |
| PUR-04 | Người dùng thuộc tenant/lớp phù hợp mới được truy xuất | Row-level authorization | Test IDOR/cross-tenant và dữ liệu ngoài lớp |
| PUR-05 | Lựa chọn có hiệu lực được áp dụng ở job không đồng bộ | Trạng thái tập trung, kiểm tra tại điểm dùng | Test queue trễ, cache cũ, replay |
| PUR-06 | Dữ liệu phân tích không tự chuyển sang mục đích tiếp thị | Dataset/view isolation và pipeline review | Test ETL, BI export, data lineage |
| PUR-07 | Mục đích kết thúc thì không còn luồng xử lý ngoài căn cứ khác | Retention, deletion/restriction workflow | Test kết thúc hoạt động và đối soát các đích |
| PUR-08 | Bên xử lý không tự dùng dữ liệu cho mục đích riêng | Hợp đồng, cấu hình tích hợp, kiểm soát xuất | Contract/vendor review, kiểm tra điểm đến |
| PUR-09 | Thông báo phản ánh luồng xử lý thực tế | Privacy review gắn với product change | Review trước release, đối chiếu data map/schema |
| PUR-10 | Quy tắc thay đổi phải có phê duyệt rõ | Registry phiên bản, CI và quyền sửa policy | Test policy chưa duyệt không được active |

Bảng truy vết có giá trị nhất khi mỗi hàng có **người chịu trách nhiệm, phiên bản, thời điểm kiểm tra và kết quả**, không chỉ một ô “đã viết test”.

## 22. Checklist trước khi phát hành

- [ ] Mỗi hoạt động xử lý có ID, mục đích, chủ thể, dữ liệu cần, người phụ trách và điều kiện được đánh giá.
- [ ] Đã phân biệt mục đích chính, mục đích thứ cấp và việc sử dụng tiếp theo cần đánh giá.
- [ ] Bản đồ luồng dữ liệu ghi đủ nguồn, đích, trường, bên nhận, job, log, kho dẫn xuất và nơi lưu.
- [ ] Kiểm thử phân quyền theo người, tenant, bản ghi, hành động và mục đích không bị bypass.
- [ ] Client không thể tự chọn một purpose chưa được ủy quyền rồi truy cập dữ liệu.
- [ ] API/serializer trả đúng trường và độ chi tiết; không lộ dữ liệu ngoài mục đích qua export.
- [ ] Event/ETL/BI/AI integration không nhận toàn bộ payload khi chỉ cần subset.
- [ ] Bên nhận và processor/subprocessor được kiểm soát theo phạm vi cụ thể.
- [ ] Có test job trễ, thay đổi lựa chọn, đồng bộ cache, replay và trạng thái hết mục đích.
- [ ] Quy tắc lưu giữ và xóa hoặc hạn chế dữ liệu phù hợp với phạm vi hoạt động.
- [ ] Thông báo, lựa chọn và quyền chủ thể khớp với thực tế đã triển khai.
- [ ] Có test positive, negative, contract, integration và end-to-end cho các luồng rủi ro chính.
- [ ] Test chạy bằng dữ liệu giả lập hoặc dữ liệu đã được quản lý phù hợp, không lạm dụng dữ liệu thật.
- [ ] Có cơ chế phát hiện và khắc phục sử dụng sai mục đích sau phát hành.
- [ ] Những ngoại lệ/chênh lệch chưa giải quyết có người chịu trách nhiệm và quyết định có ghi nhận.

## 23. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Vì sao một lời gọi API hợp lệ và một token có quyền truy cập vẫn có thể tạo ra việc dùng dữ liệu sai mục đích?
2. Mục đích “báo cáo tiến độ theo khóa” có nhất thiết cần email và số điện thoại của học viên không? Bạn sẽ kiểm thử thế nào?
3. Nếu client gửi `purposeId = "support"`, backend có nên tin hoàn toàn không? Vì sao?
4. Vì sao test về trường dữ liệu và người nhận phải áp dụng cho event, queue và ETL, không chỉ REST API?
5. Khi chủ thể thay đổi lựa chọn có hiệu lực sau khi job được xếp hàng, kiểm thử cần theo dõi thời điểm nào?
6. Việc đổi tên email thành hash có ngăn tái sử dụng sai mục đích hay không?
7. Khi có một mục đích mới, những điều gì phải được đánh giá trước khi chỉ cần bổ sung policy rule?
8. Bạn phân biệt được thế nào giữa “sai mục đích” và “truy cập trái quyền thông thường” trong một tình huống thực tế?
9. Kiểm thử có thể tự chứng minh mục đích hoàn toàn hợp pháp không? Vì sao cần bằng chứng ngoài code?
10. Nếu một vendor có hợp đồng xử lý dữ liệu nhưng tự dùng dữ liệu cho huấn luyện mô hình riêng, bạn cần kiểm chứng và phản ứng ra sao?

### Bài tập thực hành

Cho một nền tảng học tập gồm:

- `student_db`: email, tài khoản và khóa học.
- `learning_db`: điểm, tiến độ, lịch hoạt động.
- `support_db`: nội dung ticket và thông tin liên hệ.
- `analytics_warehouse`: bảng báo cáo và sự kiện truy cập.
- `email_provider`: dịch vụ gửi thông báo.
- `marketing_crm`: đối tác tiếp thị.
- `event_bus`: các sự kiện và job xử lý.

Nhóm sản phẩm đề xuất dùng điểm và ticket hỗ trợ để tìm học viên “có khả năng mua khóa mới”, rồi đưa email và phân khúc sang CRM.

Hãy thực hiện:

1. Lập **ma trận mục đích** cho ghi danh, giảng dạy, hỗ trợ, phân tích học tập và tiếp thị; ghi trường, vai trò, bên nhận và điều kiện phải đánh giá.
2. Vẽ **luồng nguồn → biến đổi → đầu ra → bên nhận**; chỉ ra nơi mục đích có thể bị thay đổi mà hệ thống kỹ thuật không nhận biết.
3. Viết ít nhất **sáu ca kiểm thử**, bao gồm role hợp lệ nhưng purpose sai, trường email thừa trong analytics, CRM chưa duyệt, job tiếp thị trễ sau khi đổi lựa chọn, cross-tenant và dữ liệu dẫn xuất.
4. Đề xuất điều kiện kiểm soát ở API, ETL, event, BI và backend; phân biệt kiểm soát tự động với quyết định cần con người phê duyệt.
5. Viết quy trình xử lý nếu test chứng minh dữ liệu đã được chuyển sang CRM ngoài phạm vi, gồm xác minh, ngăn chặn, đối soát, phối hợp bên nhận và bổ sung test hồi quy.
6. Xác định **bằng chứng pass/fail** và giới hạn của mỗi bằng chứng; không chỉ ghi rằng “đã test thành công”.

**Tiêu chí đánh giá:** Lời giải phải chứng minh được mục đích xử lý là gì, dữ liệu nào cần thiết, ai được dùng, hệ thống cưỡng chế ở đâu, cách thử hành vi ngoài phạm vi và cách xử lý khi phát hiện sai lệch.

## 24. Ghi nhớ

- **Dùng đúng quyền không nhất thiết là dùng đúng mục đích.** Cần kiểm tra đồng thời người dùng, hành động, tài nguyên, dữ liệu, bên nhận và điều kiện áp dụng.
- **Giới hạn mục đích phải được thiết kế trước khi thu thập** và kiểm thử ở mọi giai đoạn, kể cả dữ liệu dẫn xuất, job nền, kho phân tích và bên thứ ba.
- **Mục đích được gắn trong một tham số không tự chứng minh hợp lệ.** Chính sách phải được quản trị, phê duyệt và cưỡng chế từ nguồn đáng tin cậy.
- **Kiểm thử tiêu cực rất quan trọng:** role hợp lệ nhưng purpose sai, trường thừa, người nhận mới, trạng thái lựa chọn cũ, dữ liệu bị phát lại.
- **Kiểm thử kỹ thuật không thay thế đánh giá nghiệp vụ và pháp lý.** Cần kiểm tra căn cứ, thông báo, mức cần thiết, quyền chủ thể và việc sử dụng tiếp theo theo quy định áp dụng.
- **Kết quả phải có bằng chứng xuyên hệ thống.** HTTP 200, một màn hình ẩn hoặc một quy tắc trong code không chứng minh mọi dữ liệu đang được dùng đúng mục đích.
- **Theo dõi sau triển khai và kiểm thử hồi quy** giúp ngăn một tích hợp, truy vấn hoặc mục đích mới âm thầm mở rộng phạm vi xử lý.

Khi xem xét bất kỳ chức năng mới nào, hãy hỏi: **“Dữ liệu này được thu để làm gì, người hoặc hệ thống đang muốn dùng nó vào việc gì, ai quyết định và có thể thử một tình huống mà thao tác được phép về kỹ thuật nhưng phải bị từ chối vì sai mục đích không?”**
