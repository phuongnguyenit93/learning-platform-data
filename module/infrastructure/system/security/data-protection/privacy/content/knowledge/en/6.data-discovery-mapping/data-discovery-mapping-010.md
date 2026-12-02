# Kiểm tra bản đồ dữ liệu có bị lỗi thời

Một nền tảng học tập có thể có sơ đồ luồng dữ liệu rất đầy đủ tại thời điểm ra mắt: biểu mẫu đăng ký gửi thông tin đến API, API lưu vào cơ sở dữ liệu, dịch vụ gửi email nhắc lịch và hệ thống phân tích chỉ nhận mã học viên. Sáu tháng sau, nhóm sản phẩm bổ sung trường số điện thoại; một SDK tự ghi nhận IP và mã thiết bị; dữ liệu sự kiện được đưa sang kho phân tích mới; một đối tác CRM nhận thêm danh sách đăng ký. Nếu tài liệu vẫn giữ sơ đồ cũ, tổ chức sẽ **không còn biết chính xác dữ liệu cá nhân đang được xử lý ở đâu, bởi ai và nhằm mục đích gì**.

Bài thuộc chương **Khám phá và lập bản đồ dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung hướng dẫn cách xác định **bản đồ dữ liệu có còn phản ánh thực tế không**, phát hiện và đánh giá sai lệch (*data-map drift*), xác minh bằng chứng, cập nhật có kiểm soát và duy trì bản đồ như một công cụ bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân. Các kỹ thuật liên hệ trực tiếp với việc xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, *Privacy by Design*, chia sẻ với bên thứ ba, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Nguyên tắc cốt lõi:** Bản đồ dữ liệu đáng tin cậy khi nội dung đã khai báo **phù hợp với các luồng và hệ thống thực tế, có bằng chứng gần đây, có người chịu trách nhiệm và có cơ chế phát hiện thay đổi**. “Vừa cập nhật ngày hôm qua” không bảo đảm đúng nếu việc cập nhật chỉ thay ngày; “đã lâu chưa sửa” cũng không tự chứng minh sai nếu hệ thống ổn định và đã được xác minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các lớp thông tin trong bản đồ dữ liệu quyền riêng tư và những dấu hiệu cho thấy nó đã lỗi thời.
2. Phân biệt **độ mới của lần kiểm tra** với **độ đúng so với hệ thống thực tế**.
3. Thu thập bằng chứng từ API, schema, event, kết nối mạng, data catalog, phân quyền, log đã tối thiểu hóa, job ETL và danh mục bên nhận mà không sao chép dữ liệu cá nhân không cần thiết.
4. Phát hiện thay đổi về nguồn dữ liệu, trường dữ liệu, mục đích, người nhận, nơi lưu, thời hạn, quyền truy cập và cơ chế xóa.
5. Tổ chức quy trình đối soát, phân loại mức độ rủi ro, giao người sửa và xác nhận lại bản đồ.
6. Kết hợp kiểm tra theo lịch với trigger khi thay đổi sản phẩm/hạ tầng và kiểm tra tự động trong quy trình phát hành.
7. Thiết kế tiêu chí kiểm chứng, chỉ số theo dõi và tình huống thực hành cho một hệ thống học tập có nhiều dịch vụ.

## 2. “Bản đồ dữ liệu” trong quản trị quyền riêng tư gồm những gì?

Ở đây, **bản đồ dữ liệu** không chỉ là một hình vẽ kiến trúc. Nó là tập thông tin liên kết được về **dữ liệu cá nhân đi từ đâu, qua đâu, được dùng cho mục đích gì, ai chịu trách nhiệm và khi nào phải kết thúc xử lý**.

Các thành phần thường bổ trợ cho nhau:

| Thành phần | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Danh mục dữ liệu** (*data inventory/catalog*) | Những tập dữ liệu, trường và loại thông tin nào tồn tại? | `students.email`, `progress.completion_percent`, `events.device_id` |
| **Sơ đồ luồng dữ liệu** (*data-flow diagram*, DFD) | Dữ liệu chuyển giữa những thành phần và tổ chức nào? | Browser → Enrollment API → Database → Email provider |
| **Data lineage** | Dữ liệu dẫn xuất từ nguồn nào, qua phép biến đổi nào? | Event học tập → ETL → bảng tổng hợp tiến độ |
| **Danh mục hoạt động xử lý** | Hoạt động có mục đích, căn cứ, chủ thể, bên nhận và thời hạn nào? | Ghi danh, cấp chứng nhận, phân tích tiến độ |
| **Bản đồ quyền và chia sẻ** | Ai có thể đọc, sửa, xuất hoặc nhận dữ liệu? | Vai trò giảng viên chỉ xem học viên lớp mình |
| **Bản đồ lưu giữ/xóa** | Dữ liệu còn ở đâu khi hết hạn hoặc có yêu cầu hợp lệ? | Database, cache, index, log, warehouse, backup, đối tác |
| **Bằng chứng xác minh** | Vì sao tin các thông tin trên còn đúng? | Schema version, config, review, kiểm thử, phát hiện thực tế |

Không nhất thiết phải lưu tất cả trong một công cụ. Tuy nhiên, các phần phải **truy vết được với nhau bằng ID ổn định** cho hoạt động xử lý, tập dữ liệu, hệ thống, đường truyền và người phụ trách.

Ví dụ, một người phụ trách cần có khả năng lần theo đường: `P-ENROLL` (hoạt động ghi danh) → `enrollment.email` → `Enrollment API` → `student_db` → `notification_provider` → quy tắc lưu giữ và quy trình xóa. Nếu quan hệ bị đứt, khó xác nhận dữ liệu đã được kiểm soát xuyên vòng đời.

## 3. Khi nào bản đồ bị coi là lỗi thời?

Một bản đồ trở nên **lỗi thời về nội dung** khi mô tả của nó không còn khớp với trạng thái xử lý đang được áp dụng hoặc bỏ sót thay đổi quan trọng.

| Dấu hiệu | Minh họa | Hệ quả quyền riêng tư |
| --- | --- | --- |
| **Thiếu nguồn** | SDK trên trình duyệt thu thập sự kiện mới nhưng không có trong bản đồ | Không đánh giá đủ dữ liệu đang thu |
| **Thiếu nơi nhận** | Thêm CRM hoặc webhook đối tác không ghi nhận | Bỏ sót chia sẻ và đánh giá bên thứ ba |
| **Sai schema** | Event mới có `phoneNumber` nhưng tài liệu chỉ ghi `studentId` | Thu thập/chia sẻ quá phạm vi mô tả |
| **Sai mục đích** | Dữ liệu hỗ trợ bắt đầu dùng để nhắm chiến dịch | Không còn khớp mục đích và thông báo |
| **Sai quyền** | Nhóm phân tích được quyền export bản ghi thô | Nguy cơ truy cập ngoài phạm vi cần thiết |
| **Sai thời hạn** | Job hết hạn ngừng chạy; dữ liệu giữ lâu hơn quy tắc | Không thực hiện giới hạn lưu giữ |
| **Sai vị trí lưu** | Data warehouse hoặc vùng triển khai mới được bổ sung | Bản đồ lưu trữ/chuyển dữ liệu không đầy đủ |
| **Sai khả năng xóa** | Bảng chính có job xóa nhưng search index mới chưa tham gia | Không thể đối soát kết thúc xử lý |
| **Không còn chủ sở hữu** | Nhóm chịu trách nhiệm đã giải thể | Không ai xác nhận thay đổi hoặc sửa sai |
| **Thiếu bằng chứng** | Chỉ có lời xác nhận qua chat, không có đối chiếu gần đây | Không thể chứng minh bản đồ phản ánh thực tế |

### 3.1. Độ cũ theo thời gian và sai lệch thực tế là hai chỉ số khác nhau

Phân biệt ba khái niệm:

- **Tuổi tài liệu:** thời gian kể từ lần sửa nội dung.
- **Tuổi xác minh:** thời gian kể từ khi kiểm tra có bằng chứng đối chiếu với thực tế.
- **Độ lệch:** số lượng và tính nghiêm trọng của khác biệt được phát hiện giữa bản đồ và trạng thái vận hành.

Một tài liệu đã 180 ngày không sửa nhưng mới được đối soát thành công hôm qua có thể vẫn đáng tin hơn tài liệu “vừa cập nhật” nhưng chưa xác minh luồng dữ liệu thực tế. Vì vậy, nên ghi cả `lastReviewedAt`, `evidenceRef`, `verifiedAgainstVersion` và trạng thái các sai lệch, thay vì chỉ nhìn `updatedAt`.

## 4. Bốn câu hỏi để bắt đầu kiểm tra

Với mỗi hoạt động xử lý, kiểm tra theo bốn trục:

1. **Phạm vi:** Bản đồ có liệt kê đủ nguồn, trường dữ liệu, chủ thể, hệ thống xử lý, bản sao và bên nhận không?
2. **Ngữ nghĩa:** Mục đích, căn cứ, quyền truy cập, phân loại dữ liệu và hành động đối với chủ thể còn đúng không?
3. **Vòng đời:** Thời hạn lưu, điểm bắt đầu tính hạn, cơ chế xóa, sao lưu, kết thúc hợp đồng và xử lý quyền của chủ thể còn thực thi được không?
4. **Bằng chứng:** Những thông tin trên được kiểm chứng từ cấu hình, mã nguồn, schema, vận hành và xác nhận của người phụ trách nào, tại thời điểm nào?

Chỉ kiểm tra sơ đồ có vẽ đủ các hộp và mũi tên sẽ bỏ sót những thay đổi **không thấy trên hình**, chẳng hạn thay đổi mục đích sử dụng, quyền của vai trò, thời hạn lưu hoặc trường dữ liệu bên trong cùng một API.

## 5. Xác lập bản đồ gốc có thể so sánh

Muốn phát hiện sai lệch, cần một **baseline đã được xác nhận** cho phiên bản hoặc trạng thái được duyệt. Baseline phải mô tả hệ thống đủ chi tiết để so với bằng chứng thu được về sau.

Một mẫu metadata tối thiểu:

| Trường | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| `processingActivityId` | ID hoạt động xử lý | `P-ENROLL` |
| `purpose` | Mục đích được phê duyệt | Ghi danh khóa học |
| `dataSubjectGroup` | Nhóm chủ thể | Học viên đăng ký |
| `dataFields` | Danh sách loại trường tối thiểu | `studentId`, `email`, `courseId` |
| `sourceSystem` | Nguồn phát sinh | Enrollment form |
| `destinationSystems` | Kho/bên nhận | Enrollment API, student DB, mail provider |
| `transformation` | Biến đổi hoặc giảm định danh | Chuyển user ID thành mã sự kiện theo mục đích |
| `controllerOrOwner` | Bên kiểm soát và người quản trị nghiệp vụ | Chủ sản phẩm/chủ dữ liệu đã xác định |
| `processors` | Nhà cung cấp xử lý liên quan | Dịch vụ gửi thư |
| `accessPolicy` | Phạm vi quyền | Hỗ trợ chỉ xem yêu cầu được phân công |
| `retentionRuleId` | Quy tắc lưu giữ | `R-ENROLL` |
| `deletionTargets` | Những đích cần kiểm tra khi xóa | DB, cache, analytics, processor |
| `review` | Phiên bản, ngày, chủ thể phê duyệt và bằng chứng | `v3`, review ID, kết quả kiểm tra |

Mẫu khai báo khái niệm (không chứa dữ liệu cá nhân thật):

```yaml
processingActivityId: P-ENROLL
purpose: enrollment_management
dataSubjectGroup: course_applicants
dataFields:
  - studentId
  - email
  - courseId
dataFlows:
  - from: enrollment_form
    to: enrollment_api
    approvedFields: [studentId, email, courseId]
  - from: enrollment_api
    to: student_database
    approvedFields: [studentId, email, courseId]
  - from: enrollment_api
    to: notification_provider
    approvedFields: [email, courseId]
retentionRuleId: R-ENROLL
deletionTargets: [student_database, search_index, notification_provider]
ownerRole: enrollment_data_owner
lastReviewedAt: "YYYY-MM-DD"
evidenceRef: review-record-id
```

Không nên coi một file YAML như trên là nguồn chứng minh duy nhất: **khai báo là trạng thái mong muốn**, cần đối chiếu với trạng thái thực của code, schema và tích hợp. Giá trị placeholder phải được thay bằng bản ghi kiểm tra thực tế trước khi sử dụng.

## 6. Những thay đổi nào phải kích hoạt rà soát bản đồ?

Không thể chỉ chờ một cuộc họp kiểm tra định kỳ. Nên có **trigger theo sự kiện thay đổi**.

| Trigger | Thay đổi cụ thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Thêm/sửa trường trong form/API | Thêm `phoneNumber` vào đăng ký | Mục đích, tối thiểu hóa, thông báo, nơi nhận, hạn lưu |
| Thay schema event | Event tiến độ thêm `deviceId` | Mục đích, khả năng liên kết, nhà nhận và dữ liệu dẫn xuất |
| Thêm SDK hoặc tính năng tracking | SDK mới gửi IP và cookie ID | Nguồn dữ liệu, lựa chọn, dữ liệu thu thực tế |
| Thêm database, bucket, warehouse | Đồng bộ hồ sơ sang kho phân tích | Bản sao, phân quyền, retention và xóa |
| Thêm webhook/đối tác | Gửi danh sách học viên tới CRM | Người nhận, căn cứ chia sẻ, hợp đồng và vùng xử lý |
| Sửa IAM/role | Vai trò giảng viên được quyền export | Quyền theo lớp/tenant và khả năng lộ dữ liệu |
| Thay chính sách sản phẩm | Bắt đầu dùng tiến độ để cá nhân hóa quảng cáo | Mục đích, căn cứ, thông báo và đánh giá tác động |
| Thay quy tắc lưu giữ | Tăng giảm hạn giữ bài làm | Mốc tính hạn, xử lý bản sao, legal hold |
| Chuyển khu vực vận hành | Dịch vụ/nhà cung cấp xử lý tại vị trí mới | Nơi xử lý và yêu cầu chuyển dữ liệu nếu liên quan |
| Thay nhà cung cấp | Chuyển dịch vụ email/analytics | Xóa bản sao cũ, hợp đồng mới, danh sách processor |
| Sự cố hoặc yêu cầu xóa lỗi | Tìm ra bản sao chưa được biết tới | Cập nhật inventory và workflow xử lý quyền |
| Hợp nhất hoặc tách hệ thống | Nhiều tenant dùng chung nguồn mới | Phạm vi, quyền, liên kết dữ liệu và trách nhiệm |

**Một thay đổi code rất nhỏ có thể khiến phạm vi dữ liệu đổi đáng kể.** Ví dụ: đổi từ `SELECT course_id, completion` sang `SELECT *` có thể đưa cả email hoặc ghi chú nhạy cảm vào luồng phân tích dù sơ đồ kiến trúc không có thêm mũi tên nào.

### 6.1. Mục đích cũng có thể thay đổi mà code không đổi

Nếu nhóm vận hành bắt đầu dùng dữ liệu học tập để chấm điểm ứng viên thay vì hỗ trợ học viên, **ngữ nghĩa xử lý đã đổi** dù API vẫn gửi cùng dữ liệu. Điều này cần cập nhật bản đồ hoạt động xử lý, đánh giá mục đích/căn cứ, thông báo và người nhận; diff schema đơn thuần sẽ không phát hiện.

Do đó, trigger phải có cả **thay đổi nghiệp vụ**: yêu cầu sản phẩm, chiến dịch mới, hợp đồng, cách sử dụng dashboard, quyết định phân tích và hoạt động của đối tác.

## 7. Tần suất kiểm tra: kết hợp theo lịch và theo thay đổi

Một lịch kiểm tra phù hợp phải dựa trên rủi ro và tốc độ thay đổi, không nhất thiết dùng cùng chu kỳ cho mọi kho.

| Phạm vi | Gợi ý thực hành | Điểm cần xét |
| --- | --- | --- |
| Luồng dữ liệu cá nhân nhạy cảm hoặc tích hợp thường thay đổi | Kiểm tra khi có thay đổi và rà soát định kỳ với khoảng ngắn hơn | Số bên nhận, quy mô, mức nhạy cảm, khả năng tái định danh |
| Hệ thống ổn định có lượng dữ liệu hạn chế | Rà soát theo lịch dựa trên đánh giá rủi ro và khi có trigger | Bằng chứng hệ thống không đổi, chủ sở hữu còn hiệu lực |
| Dịch vụ bên thứ ba | Rà soát khi thêm/sửa nhà cung cấp, thay vùng xử lý, hợp đồng và theo lịch | Subprocessor, mục đích, dữ liệu được gửi |
| Quyền truy cập và retention | Rà soát khi sửa role/rule/job và theo kỳ giám sát | Người dùng mới, quyền đặc biệt, xóa quá hạn |
| Bản đồ cấp tổ chức | Tổng hợp các sai lệch, cuộc kiểm tra và phát hiện từ các đội | Phạm vi bao phủ, tình trạng lỗi mở, các rủi ro còn lại |

Số ngày kiểm tra cụ thể là **tham số vận hành do tổ chức phê duyệt**; không có một con số mặc định phù hợp cho tất cả. Dù có lịch theo quý hoặc tháng, những thay đổi rủi ro cao vẫn cần được đánh giá **trước khi đưa vào sử dụng**, theo quy trình thay đổi áp dụng.

## 8. Nguồn bằng chứng: khai báo, cấu hình và quan sát thực tế

Một bản đồ được xác minh tốt cần kết hợp **nhiều nguồn độc lập**. Không có công cụ nào nhìn thấy mọi hệ thống và mọi mục đích nghiệp vụ.

| Nguồn | Thông tin phát hiện được | Giới hạn |
| --- | --- | --- |
| Đặc tả API/OpenAPI | Endpoint, model request/response và thay đổi schema | Không bảo đảm code và dữ liệu truyền thực tế giống tài liệu |
| Schema registry/event contract | Topic, trường, phiên bản sự kiện, producer/consumer | Không tự cho biết mục đích nghiệp vụ hoặc bản sao của consumer |
| Schema database/data catalog | Bảng, cột, phân loại, owner, lineage đã đăng ký | Có thể thiếu dữ liệu ở log, cache, object, SaaS |
| Infrastructure as Code / cấu hình cloud | Bucket, database, region, service, IAM, network route | Tài nguyên tạo thủ công hoặc ngoài hệ thống IaC có thể bị bỏ sót |
| Code review/CI | Thay đổi cách query, serializer, SDK và tích hợp | Không thay thế được kiểm tra cấu hình/hoạt động runtime |
| Telemetry đã giảm dữ liệu | Thống kê kết nối, topic, hệ thống đích, tần suất truyền | Có thể không thể hiện loại dữ liệu trong payload |
| Phân tích dòng dữ liệu/khám phá PII | Dấu hiệu dữ liệu cá nhân xuất hiện ở trường hoặc kho | Có false positive/false negative và yêu cầu bảo vệ mẫu quét |
| DLP, IAM, audit cấu hình | Xuất dữ liệu, quyền và hoạt động bất thường | Quyền có sẵn không chứng minh quyền đã được sử dụng cho mục đích nào |
| Hợp đồng và danh mục nhà cung cấp | Bên nhận, mục đích dự kiến, vị trí, nghĩa vụ hỗ trợ xóa | Mô tả hợp đồng có thể khác đường truyền thực tế |
| Phỏng vấn data owner/product/ops | Cách sử dụng thực tế, quyết định mục đích, quy trình thủ công | Cần kiểm chứng thêm, tránh chỉ dựa vào lời xác nhận |
| Diễn tập quyền chủ thể và xóa | Nơi dữ liệu có thể truy hồi, chỉnh sửa hoặc xóa | Chỉ cho thấy phạm vi được kiểm thử, có thể bỏ sót luồng khác |

### 8.1. Quan sát mà không tạo thêm rủi ro quyền riêng tư

Cần tránh phương pháp “để lập bản đồ, xuất tất cả dữ liệu người dùng về một máy chung”. Việc thu thập bằng chứng cũng là hoạt động xử lý cần được quản trị.

Ưu tiên:

- Thu **metadata**: tên schema, loại trường, hệ thống nguồn/đích, số lượng, thời điểm, phiên bản, thông tin quyền và kết quả đối soát.
- Phát hiện loại dữ liệu bằng các phương pháp có giới hạn và quyền được phê duyệt; không lưu vô thời hạn payload có dữ liệu thật.
- Dùng **dữ liệu giả lập** hoặc dữ liệu đã giảm định danh phù hợp khi kiểm thử flow.
- Giới hạn quyền truy cập báo cáo quét, retention của log và nơi lưu bằng chứng.
- Không đưa token, khóa bí mật, số định danh, nội dung ticket hoặc thông tin cá nhân vào issue/PR mô tả sự cố.
- Ghi rõ mức bao phủ của công cụ; “không phát hiện dữ liệu cá nhân” không có nghĩa “chắc chắn không tồn tại”.

## 9. Kiểm tra theo từng lớp của bản đồ

### 9.1. Lớp thu thập và thông báo

Kiểm tra form, SDK, API gateway, endpoint mobile và event tracking:

- Có trường mới được thu hoặc gắn vào payload dù không hiển thị trên form không?
- SDK có tự thu IP, cookie/device ID, hành vi hoặc vị trí không?
- Có dữ liệu văn bản tự do chứa thông tin cá nhân ngoài dự kiến không?
- Thông báo tại điểm thu có còn phản ánh dữ liệu, mục đích và bên nhận thực tế không?
- Cấu hình lựa chọn/đồng ý khi cần có tương ứng với luồng gửi dữ liệu thật không?

Ví dụ: bản đồ ghi “chỉ thu email để nhắc lịch”, nhưng application logs cho thấy payload còn `fullName` và `deviceId`. Cần xác định trường nào thực sự đi vào từng kho và liệu việc thu có cần thiết hay không.

### 9.2. Lớp xử lý, biến đổi và suy luận

Kiểm tra job ETL, ML feature pipeline, báo cáo và hoạt động phân tích:

- Có join tạo dữ liệu mới có thể định danh hoặc suy ra thông tin nhạy cảm không?
- Một ID giả danh có trở thành khóa liên kết ổn định giữa nhiều mục đích không?
- Có dữ liệu nhập từ bên ngoài chưa ghi trong lineage không?
- Dashboard có cho lọc nhóm quá nhỏ hoặc xuất dữ liệu thô không?
- Việc thay thuật toán hoặc sử dụng kết quả có làm đổi mục đích/ảnh hưởng tới chủ thể không?

Bản đồ cần mô tả cả **dữ liệu dẫn xuất**, không chỉ trường ban đầu. Một tập dữ liệu không chứa email vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết lại với một người.

### 9.3. Lớp lưu trữ và phân quyền

Đối chiếu tài nguyên thực tế với data inventory:

- Database, bucket, search index, cache, data warehouse và môi trường test/staging nào đang có bản sao?
- Có bản dữ liệu thật được đưa vào môi trường thử nghiệm hoặc máy cá nhân trái quy định không?
- Quyền của service account và nhân sự có vượt quá phạm vi đã đăng ký không?
- Tenant/đơn vị nghiệp vụ có tách quyền theo bản ghi, không chỉ theo giao diện không?
- Địa điểm xử lý và hình thức sao lưu có thay đổi không?

Không nên kết luận một nơi có chứa dữ liệu cá nhân chỉ vì tên bảng hoặc bucket gợi ý như vậy, nhưng những điểm chưa rõ cần được xác minh và ghi nhận mức tin cậy.

### 9.4. Lớp chia sẻ và bên thứ ba

Kiểm tra kết nối thực tế tới SaaS, webhook, BI, email gateway và processor/subprocessor:

- Có bên nhận mới, endpoint mới, cấu hình forwarding hoặc tích hợp tự động không?
- Payload cung cấp những trường nào; có nhiều hơn hợp đồng hoặc mục đích được duyệt không?
- Bên nhận có mục đích riêng hay xử lý theo chỉ dẫn?
- Có thay đổi nhà thầu phụ hoặc nơi lưu dữ liệu được nhà cung cấp thông báo không?
- Có cơ chế xóa/trả lại dữ liệu khi hợp đồng kết thúc không?

Bảo mật đường truyền không tự chứng minh chia sẻ đúng mục đích. Bản đồ cần phân biệt **bên nhận**, **vai trò xử lý** và **phạm vi sử dụng dữ liệu**.

### 9.5. Lớp lưu giữ, xóa và quyền chủ thể

Một map cũ có thể bỏ sót nơi mới mà dữ liệu được nhân bản. Điều này thường chỉ lộ ra khi người dùng yêu cầu xóa hoặc khi job retention thất bại.

Cần kiểm tra:

- Mốc tính hạn và thời hạn theo mục đích đã thay đổi chưa?
- Có kho dẫn xuất, bản export, bản sao lưu hoặc đối tác chưa được đưa vào danh sách đích cần xử lý không?
- Job xóa/ẩn danh hóa và hạn chế xử lý có hoạt động trên schema/ID mới không?
- Việc restore backup hoặc phát lại sự kiện có làm dữ liệu đã xóa xuất hiện lại không?
- Quy trình truy cập/chỉnh sửa/xóa theo yêu cầu hợp lệ có tìm được dữ liệu tại tất cả hệ thống liên quan không?

**Một bài diễn tập yêu cầu xóa với dữ liệu giả lập** thường là phép thử hữu ích cho bản đồ vòng đời: nếu không biết phải xóa ở đâu hoặc bên nào có trách nhiệm, đó là dấu hiệu phải cập nhật map và cải thiện thiết kế.

## 10. Đối chiếu khai báo với quan sát: phương pháp phát hiện drift

Kiểm tra theo ba nguồn trạng thái:

- **Declared:** bản đồ đã duyệt mô tả gì.
- **Observed:** cấu hình/runtime/schema bằng chứng cho thấy gì.
- **Approved change:** có quyết định đã duyệt nhưng chưa hoặc mới triển khai không.

Không nên đánh dấu sai lệch chỉ vì một thay đổi đang ở nhánh phát triển chưa triển khai; ngược lại, một thay đổi đã triển khai thực tế phải có mặt trong bản đồ áp dụng cho môi trường đó.

```mermaid
flowchart TD
    A["Baseline đã duyệt và phiên bản môi trường"] --> C["Bộ đối chiếu"]
    B["Metadata thực tế: schema, config, flow, quyền"] --> C
    D["Thay đổi đã phê duyệt và đang triển khai"] --> C
    C --> E{"Có khác biệt chưa giải thích?"}
    E -->|"Không"| F["Ghi bằng chứng xác minh và thời điểm kiểm tra"]
    E -->|"Có"| G["Phân loại: thiếu node/edge, field, purpose, owner, retention, access"]
    G --> H["Đánh giá rủi ro và người xử lý"]
    H --> I{"Thay đổi thực tế hợp lệ?"}
    I -->|"Có"| J["Cập nhật map, hợp đồng dữ liệu và tài liệu liên quan"]
    I -->|"Không hoặc chưa xác định"| K["Giảm/chặn luồng rủi ro, điều tra và khắc phục"]
    J --> L["Đối soát lại và lưu bằng chứng"]
    K --> L
```

### 10.1. So sánh đường truyền phải đủ cụ thể

Một cạnh trên DFD nên có thuộc tính:

```text
from = enrollment_api
to = notification_provider
environment = production
purpose = course_reminder
dataFields = [email, courseId]
owner = learning_product
retentionRule = R-NOTIFY
reviewVersion = v3
```

Nếu hệ thống còn gửi thêm `phoneNumber`, lỗi có thể nằm ở **tập trường trên cạnh hiện có**, không phải thiếu cạnh. Nếu job chuyển sang `crm_provider` mới, lỗi là **thiếu bên nhận**. Nếu job dùng cùng dữ liệu cho quảng cáo, lỗi là **sai mục đích**, có thể không hiện trong network metadata. Cần cơ chế kiểm tra tương ứng.

### 10.2. Ví dụ code: phát hiện thay đổi nguồn, đích, mục đích và trường

Ví dụ TypeScript sau minh họa đối soát metadata từ hai danh sách luồng. Dữ liệu đầu vào nên là **manifest đáng tin cậy** lấy từ schema/cấu hình đã được chuẩn hóa, không phải payload cá nhân thật.

```ts
type Flow = {
  source: string;
  destination: string;
  purpose: string;
  fields: readonly string[];
};

type Drift =
  | { kind: "UNDECLARED_FLOW"; key: string }
  | { kind: "MISSING_OBSERVED_FLOW"; key: string }
  | { kind: "UNDECLARED_FIELD"; key: string; field: string };

function flowKey(flow: Flow): string {
  return [flow.source, flow.destination, flow.purpose].join("::");
}

function findFlowDrift(
  declared: readonly Flow[],
  observed: readonly Flow[],
): Drift[] {
  const declaredByKey = new Map(declared.map((f) => [flowKey(f), f]));
  const observedByKey = new Map(observed.map((f) => [flowKey(f), f]));
  const result: Drift[] = [];

  for (const [key, flow] of observedByKey) {
    const expected = declaredByKey.get(key);
    if (!expected) {
      result.push({ kind: "UNDECLARED_FLOW", key });
      continue;
    }
    const allowed = new Set(expected.fields);
    for (const field of flow.fields) {
      if (!allowed.has(field)) {
        result.push({ kind: "UNDECLARED_FIELD", key, field });
      }
    }
  }

  for (const key of declaredByKey.keys()) {
    if (!observedByKey.has(key)) {
      result.push({ kind: "MISSING_OBSERVED_FLOW", key });
    }
  }

  return result;
}

const approved: Flow[] = [{
  source: "enrollment_api",
  destination: "notification_provider",
  purpose: "course_reminder",
  fields: ["email", "courseId"],
}];

const actual: Flow[] = [{
  source: "enrollment_api",
  destination: "notification_provider",
  purpose: "course_reminder",
  fields: ["email", "courseId", "phoneNumber"],
}];

const findings = findFlowDrift(approved, actual);
// -> UNDECLARED_FIELD: phoneNumber
```

**Giới hạn của ví dụ:** Đây là hàm minh họa, chưa giải quyết duplicate key, environment/tenant, đổi tên trường, phiên bản hợp đồng, người phê duyệt, độ tin cậy bằng chứng, luồng theo điều kiện hoặc trường thực sự truyền tại runtime. Trạng thái `MISSING_OBSERVED_FLOW` có thể do luồng không phát sinh trong cửa sổ quan sát, không tự chứng minh luồng đã bị xóa. Việc có một trường trong schema cũng không chứng minh hệ thống luôn truyền giá trị của trường đó.

Đặc biệt, **purpose** trong manifest có thể là mục đích được khai báo, không phải mục đích thực tế của người dùng dữ liệu. Cần đối chiếu với chủ sở hữu nghiệp vụ và các sản phẩm/báo cáo đang sử dụng. Trước khi dùng trong CI, phải bổ sung chuẩn hóa dữ liệu, phiên bản môi trường, kiểm tra phạm vi, xử lý lỗi và phân loại mức độ ảnh hưởng.

## 11. Phân loại phát hiện và ưu tiên xử lý

Không phải mọi sai lệch đều cùng rủi ro. Một nhãn owner viết sai khác với một luồng gửi dữ liệu nhạy cảm cho bên thứ ba chưa duyệt.

| Mức ưu tiên minh họa | Tình huống | Phản ứng phù hợp |
| --- | --- | --- |
| **Khẩn cấp/cao** | Có bằng chứng dữ liệu cá nhân đang gửi sang bên nhận chưa được phép, lộ rộng quyền, xử lý ngoài mục đích gây rủi ro đáng kể | Giới hạn/ngừng luồng khi cần, báo đầu mối trách nhiệm, đánh giá phạm vi và biện pháp ứng phó |
| **Cao** | Bỏ sót kho dữ liệu trong quy trình xóa hoặc lưu giữ khiến không thể thực hiện quyền hợp lệ | Giao người khắc phục, điều chỉnh workflow và kiểm tra các yêu cầu đang mở |
| **Trung bình** | Bản đồ thiếu schema field mới chưa phát sinh dữ liệu nhạy cảm; tài liệu chưa phản ánh tích hợp đã duyệt | Xác minh mục đích, cập nhật map và kiểm thử trước/đồng thời với phát hành |
| **Thấp** | Metadata chủ sở hữu phụ chưa cập nhật nhưng có người phụ trách và các luồng đã được xác minh | Sửa tài liệu, cải thiện trigger cập nhật |

Đây là **gợi ý ưu tiên dựa trên tác động**, không phải ma trận rủi ro bắt buộc. Mức rủi ro còn tùy độ nhạy cảm, quy mô chủ thể, khả năng định danh, bên nhận, căn cứ, khả năng khắc phục và mức độ thay đổi thực tế.

### 11.1. Phân biệt xác nhận sai lệch với cảnh báo chưa kiểm chứng

Mỗi phát hiện nên có:

- **Mô tả:** trường/luồng/quyền/quy tắc nào có khác biệt?
- **Nguồn bằng chứng:** schema version, cấu hình, kết quả rà soát, thời điểm quan sát.
- **Môi trường/phạm vi:** production/staging, tenant, sản phẩm, thời gian quan sát.
- **Mức tin cậy:** đã kiểm chứng hay cần điều tra; khả năng false positive.
- **Tác động:** dữ liệu cá nhân nào và chủ thể nào có thể bị ảnh hưởng?
- **Người chịu trách nhiệm:** ai xác nhận nghiệp vụ và ai sửa kỹ thuật?
- **Hành động:** cập nhật bản đồ, sửa hệ thống hoặc cả hai.
- **Trạng thái/kết quả:** mở, đang xử lý, chặn phát hành, đã xử lý và đã đối soát.

Một cảnh báo tự động chưa được xác minh **không tự động là bằng chứng có vi phạm**, nhưng cũng không nên bị bỏ qua nếu rủi ro cao.

## 12. Quy trình kiểm tra bản đồ theo từng bước

```mermaid
flowchart TD
    A["Chọn hoạt động và phạm vi kiểm tra"] --> B["Chốt baseline + phiên bản môi trường"]
    B --> C["Thu metadata/bằng chứng tối thiểu từ nguồn thực tế"]
    C --> D["So sánh nodes, edges, fields, purposes, owners, access, retention"]
    D --> E["Xác minh sai lệch cùng data owner và kỹ thuật"]
    E --> F{"Trạng thái thực tế có đúng và được duyệt?"}
    F -->|"Đúng"| G["Cập nhật map và liên kết các tài liệu phụ thuộc"]
    F -->|"Sai"| H["Khắc phục hệ thống/chia sẻ/quyền/lưu giữ"]
    G --> I["Đối soát lại, kiểm tra quyền chủ thể và lưu bằng chứng"]
    H --> I
    I --> J["Công bố phiên bản, owner, ngày xem lại và trigger theo dõi"]
```

### Bước 1 — Xác định phạm vi

Đừng bắt đầu bằng một scan “toàn bộ mọi thứ” khi chưa rõ mục tiêu. Chọn một **hoạt động xử lý** và liệt kê từ nguồn tới bên nhận, cùng các dữ liệu liên quan đến vòng đời. Có thể ưu tiên luồng vừa thay đổi hoặc luồng xử lý dữ liệu nhạy cảm.

### Bước 2 — Chốt baseline

Lấy bản đồ, phiên bản đã phê duyệt, ngày xác minh trước, danh sách hệ thống, chủ sở hữu và quy tắc lưu giữ. Ghi rõ môi trường và thời điểm triển khai để tránh so sánh nhầm phiên bản.

### Bước 3 — Thu bằng chứng thực tế

Lấy metadata từ code/config/schema/lineage/catalog, kết hợp owner xác nhận mục đích nghiệp vụ. Hạn chế tiếp xúc dữ liệu cá nhân thật; nếu cần kiểm tra mẫu, sử dụng quy trình quyền truy cập được duyệt và chỉ lưu kết quả cần thiết.

### Bước 4 — Đối chiếu cả kỹ thuật và ngữ nghĩa

Tìm nguồn và đích mới, trường mới, biến đổi mới, ID có thể liên kết, quyền, bên nhận, khu vực lưu, hạn giữ và khả năng xóa. Xác định những khác biệt là do thay đổi có chủ đích hay do tài liệu thiếu hoặc hệ thống vận hành sai.

### Bước 5 — Phân loại rủi ro và giao xử lý

Với từng phát hiện, chỉ định data owner, system owner và đơn vị quyền riêng tư/an toàn thông tin khi cần. Phát hiện rủi ro cao cần có biện pháp giảm rủi ro kịp thời, không chỉ sửa nội dung sơ đồ.

### Bước 6 — Sửa đúng nơi phát sinh vấn đề

Có hai tình huống cơ bản:

- **Hệ thống hợp lệ, bản đồ sai:** cập nhật map, thỏa thuận, thông báo, ma trận quyền, quy tắc lưu/xóa và tài liệu liên quan; kiểm tra lại.
- **Bản đồ/phạm vi đã duyệt đúng, hệ thống sai:** sửa API/SDK/job/quyền/kết nối, xử lý dữ liệu phát sinh vượt phạm vi, kiểm tra ảnh hưởng và cập nhật bằng chứng.

Có thể cả bản đồ lẫn hệ thống đều phải sửa; không dùng việc cập nhật sơ đồ để hợp thức hóa một luồng chưa được đánh giá.

### Bước 7 — Đối soát và đóng phát hiện

Chỉ đóng khi đã xác nhận hệ thống và bản đồ nhất quán hoặc có **ngoại lệ được phê duyệt, có giới hạn và thời điểm xem xét lại**. Ghi phiên bản, phạm vi kiểm tra, bằng chứng và người xác nhận. Đặt trigger để không tái diễn.

## 13. Khi bản đồ lỗi thời, những quy trình nào bị ảnh hưởng?

### 13.1. Giảm thu thập

Nếu map không ghi `phoneNumber` hoặc `deviceId` vừa được thêm, nhóm sản phẩm khó đánh giá liệu trường đó có thực sự cần thiết. Rà soát phải đi ngược từ **mục đích → trường dữ liệu → nơi xử lý**, yêu cầu giải thích cho từng trường thừa.

### 13.2. Thông báo minh bạch và quyền lựa chọn

Nếu thông báo nói “chỉ dùng email để nhắc lịch” nhưng hệ thống phân tích nhận cả ID thiết bị cho mục đích khác, thông báo có nguy cơ không phản ánh thực tế. Phát hiện drift cần kích hoạt đánh giá căn cứ, nội dung thông báo, lựa chọn/đồng ý khi áp dụng và khả năng dừng luồng.

### 13.3. Truy cập, chỉnh sửa, xóa và các quyền của chủ thể

Khi bản đồ thiếu một kho hoặc bên nhận, yêu cầu hợp lệ của người dùng có thể chỉ được thực hiện một phần. Kiểm tra map phải bao gồm các nơi có thể **truy xuất, chỉnh sửa, xóa hoặc hạn chế xử lý**. Tùy quy định và ngoại lệ áp dụng, không phải mọi yêu cầu đều dẫn đến xóa ngay mọi bản ghi; nhưng phải biết dữ liệu liên quan còn ở đâu để xử lý đúng.

### 13.4. Lưu giữ và kết thúc xử lý

Một bảng mới trong kho phân tích hoặc job sao chép chưa đăng ký có thể khiến dữ liệu được giữ quá hạn. Rà soát cần kiểm tra quy tắc retention, mốc tính hạn, quy trình xóa/hủy, bản sao lưu, khả năng khôi phục và cách chặn dữ liệu bị tạo lại từ event cũ.

### 13.5. Chia sẻ và đánh giá tác động quyền riêng tư

Nếu map thiếu bên nhận hoặc nguồn dữ liệu mới, đánh giá tác động quyền riêng tư có thể bỏ sót khả năng liên kết dữ liệu, chuyển giao hoặc rủi ro mới. Đối với thay đổi đáng kể, cần xem xét đánh giá tác động phù hợp trước khi xử lý; biểu mẫu đánh giá phải dùng bản đồ đã xác minh.

**Một bản đồ sai có thể làm nhiều kiểm soát cùng sai.** Vì thế, kết quả rà soát nên được liên kết đến danh sách các tài liệu/quy trình phụ thuộc cần cập nhật, thay vì chỉ sửa một file sơ đồ.

## 14. Kết hợp phát hiện tự động với xác nhận của con người

### 14.1. Phần có thể tự động hóa

- So sánh schema event/API và phát hiện trường mới hoặc đổi kiểu.
- So sánh hạ tầng IaC, cloud inventory và kết nối đích mới.
- Kiểm tra quyền IAM thay đổi so với ma trận đã duyệt.
- Phát hiện nguồn dữ liệu chưa có owner/retention metadata.
- Tạo cảnh báo khi job xóa thất bại, data retention quá hạn hoặc processor chưa phản hồi.
- Nhắc rà soát khi quá thời điểm kiểm tra đã được phê duyệt.
- Gắn nhãn yêu cầu review privacy khi PR thêm SDK, endpoint, bảng hoặc integration.

### 14.2. Phần cần xác nhận ngữ nghĩa

- Mục đích kinh doanh thực tế của một báo cáo/luồng phân tích.
- Tính cần thiết và tương xứng của từng loại dữ liệu.
- Vai trò kiểm soát/xử lý của các bên, căn cứ xử lý và yêu cầu thông báo.
- Rủi ro tái định danh từ việc nối nguồn.
- Thời hạn giữ và ngoại lệ theo nghĩa vụ cụ thể.
- Rủi ro còn lại và quyết định phát hành.

Một hệ thống tự động có thể thấy `deviceId` mới xuất hiện nhưng không biết việc thu đã được người dùng thông báo phù hợp chưa. Một người quản lý có thể khẳng định “không chia sẻ dữ liệu” nhưng network/config cho thấy CRM đang nhận webhook. **Hai nguồn kiểm tra phải bổ sung lẫn nhau.**

### 14.3. Tích hợp vào thay đổi phần mềm

Một quy trình có thể hoạt động như sau:

```mermaid
flowchart LR
    PR["Pull request / yêu cầu thay đổi"] --> S["Kiểm tra schema, IaC, tích hợp"]
    S --> C{"Có thay đổi luồng/dữ liệu/quyền?"}
    C -->|"Không"| T["Chạy kiểm thử thông thường"]
    C -->|"Có"| P["Review mục đích, tối thiểu hóa, quyền, map"]
    P --> M["Cập nhật baseline và hợp đồng dữ liệu"]
    M --> V["Kiểm thử và phê duyệt theo mức rủi ro"]
    V --> D["Triển khai"]
    D --> R["Đối soát trạng thái thực tế sau phát hành"]
```

Không nên cấu hình CI “fail tất cả” chỉ vì mọi thay đổi đều cần chữ ký thủ công. Thay vào đó, đặt **quy tắc rõ ràng theo mức rủi ro**, yêu cầu người chịu trách nhiệm thích hợp xác nhận, và lưu kết quả. Những luồng làm tăng chia sẻ hoặc thu dữ liệu nhạy cảm cần cơ chế kiểm soát trước phát hành tương xứng.

## 15. Ví dụ thực hành: bản đồ dữ liệu của hệ thống đăng ký khóa học

### 15.1. Bản đồ ban đầu

Nền tảng sử dụng biểu mẫu đăng ký, Enrollment API, cơ sở dữ liệu học viên và nhà cung cấp email. Bản đồ phiên bản `v2` ghi:

| Từ → đến | Dữ liệu | Mục đích | Người sở hữu |
| --- | --- | --- | --- |
| Form → Enrollment API | Email, mã khóa | Đăng ký | Product Enrollment |
| Enrollment API → Student DB | Email, mã khóa, ID học viên | Quản lý ghi danh | Backend/Data Owner |
| Enrollment API → Email Provider | Email, mã khóa | Gửi xác nhận | Notification Owner |
| Student DB → Reporting | Mã khóa, số người đăng ký tổng hợp | Báo cáo số lượng | Analytics Owner |

### 15.2. Phát hiện khi rà soát

Sau một lần triển khai, metadata/config và trao đổi với owner cho thấy:

1. API nhận thêm `phoneNumber` để đội hỗ trợ gọi lại.
2. SDK analytics gửi `deviceId` và thời điểm truy cập ở mức chi tiết.
3. Một webhook mới chuyển email, số điện thoại và khóa học sang CRM.
4. Job báo cáo lấy `SELECT *` từ bảng đăng ký, dù dashboard chỉ cần tổng số.
5. CRM không có trong danh mục đích xử lý khi người dùng yêu cầu xóa.

Những thay đổi này không nhất thiết có cùng kết luận pháp lý hay mức rủi ro. Nhưng **bản đồ chắc chắn chưa đầy đủ so với bằng chứng mới**; cần xác minh các luồng, đánh giá sự cần thiết và xử lý những hoạt động chưa được duyệt.

### 15.3. Bảng đối soát và hành động

| Phát hiện | Loại drift | Hành động cần làm | Bằng chứng đóng |
| --- | --- | --- | --- |
| `phoneNumber` trên API | Trường mới | Xác minh mục đích hỗ trợ, tính cần thiết, thông báo và nơi lưu | Đặc tả/căn cứ được duyệt, schema và test |
| `deviceId` từ SDK | Nguồn và trường ngoài map | Xác định dữ liệu thực thu, mục đích, quyền lựa chọn và thời hạn | Config SDK, kết quả kiểm tra, bản đồ đã sửa |
| Webhook gửi CRM | Bên nhận mới | Xem cơ sở chia sẻ, giới hạn payload, hợp đồng, quyền và xóa | Danh mục bên nhận, contract test, quyết định review |
| `SELECT *` trong job | Dữ liệu xử lý thừa | Giới hạn cột/truy vấn và truy cập theo nhu cầu | Code review, test tập trường dữ liệu |
| CRM chưa tham gia xóa | Thiếu vòng đời | Thêm thao tác xử lý và đối soát theo vai trò bên nhận | Workflow, diễn tập yêu cầu với dữ liệu giả lập |

**Không nên xử lý bằng cách thêm mọi luồng vào map rồi kết luận hoàn thành.** Nếu `SELECT *` khiến dữ liệu cá nhân bị chuyển vào kho không cần thiết, phải **sửa luồng dữ liệu** và đánh giá dữ liệu đã phát sinh. Bản đồ cần thể hiện **trạng thái thực tế và quyết định khắc phục**, không biến phát hiện thành sự chấp thuận mặc định.

### 15.4. Minh họa bản đồ sau khi xử lý

```mermaid
flowchart LR
    U["Người đăng ký"] --> F["Form với trường cần thiết"]
    F --> API["Enrollment API: allowlist"]
    API --> DB[("Student DB")]
    API --> E["Email provider: payload tối thiểu"]
    DB --> R["Reporting: tổng hợp"]
    API -. "Webhook chỉ khi được duyệt" .-> C["CRM: scope có kiểm soát"]
    DB --> X["Retention & rights workflow"]
    E --> X
    C --> X
    R --> X
```

Trong sơ đồ này, đường CRM được ghi là **chỉ khi được duyệt**: nếu việc chia sẻ không có cơ sở hoặc không cần thiết, lựa chọn đúng là **không triển khai hoặc dừng luồng**, chứ không phải duy trì nó chỉ để sơ đồ đủ đẹp.

## 16. Chủ sở hữu, trách nhiệm và cơ chế phối hợp

Bản đồ thường lỗi thời khi việc cập nhật bị coi là “việc của bộ phận tài liệu”, trong khi người sửa hệ thống và người xác định mục đích không cùng tham gia.

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Chủ hoạt động xử lý / Product Owner** | Xác định mục đích, mức cần thiết của dữ liệu và thông báo trải nghiệm người dùng |
| **Data Owner** | Phê duyệt phân loại, hạn lưu, quyền nghiệp vụ và nơi sử dụng |
| **Engineering/System Owner** | Duy trì thông tin API, job, schema, hạ tầng, tích hợp; cung cấp bằng chứng kỹ thuật |
| **Data Engineering/Analytics** | Duy trì lineage, kho dẫn xuất, truy vấn, phân tích và thao tác xóa |
| **Security/Privacy/Legal** | Đánh giá rủi ro, quyền chủ thể, nghĩa vụ, chia sẻ và yêu cầu đánh giá tác động khi áp dụng |
| **Vendor Management/Procurement** | Danh mục bên xử lý/nhà cung cấp, hợp đồng, thay đổi subprocessor và dữ liệu chuyển giao |
| **QA/Operations** | Kiểm thử thực tế, xử lý sai lệch, theo dõi job retention/xóa và xác nhận bản đồ sau thay đổi |

Một thay đổi có thể có **hai người xác nhận khác nhau**: system owner xác nhận “trường mới thực sự được truyền” và data owner xác nhận “trường đó có cần thiết cho mục đích được duyệt không”. Không nên thay thế hai xác nhận này bằng một dấu “đã xem” chung.

### 16.1. Ma trận hành động gợi ý

| Công việc | Người chủ trì | Người phải phối hợp | Kết quả |
| --- | --- | --- | --- |
| Phát hiện drift schema | Engineering/Data Engineering | Product/Data Owner | Danh sách sai lệch và bằng chứng |
| Xác minh thay đổi mục đích | Product/Data Owner | Privacy/Legal/Security | Quyết định và phạm vi xử lý |
| Sửa API/event/quyền | Engineering | QA/Security | Code/config và kiểm thử |
| Bổ sung nơi nhận | Product + Vendor Management | Privacy/Engineering | Bên nhận, vai trò, payload và hợp đồng |
| Sửa retention và xóa | Data Owner + Engineering | Operations/Privacy | Quy tắc, đích xử lý và đối soát |
| Xác nhận bản đồ hiện hành | Data Owner | System Owner/Privacy | Phiên bản map, ngày và evidence ref |

## 17. Quản lý phiên bản và hồ sơ bằng chứng

Một bản đồ là “tài liệu sống” nếu có thể chứng minh lịch sử thay đổi và trạng thái được áp dụng. Một bản ghi rà soát nên có:

```yaml
mapId: MAP-LEARNING-ENROLLMENT
environment: production
baselineVersion: v3
reviewId: REVIEW-EXAMPLE-2026-01
reviewedAt: "YYYY-MM-DD"
activityOwner: enrollment_data_owner
technicalOwner: enrollment_system_owner
evidence:
  - schema-contract-reference
  - infrastructure-inventory-reference
  - access-review-reference
  - retention-job-reference
findings:
  - id: DRIFT-001
    kind: UNDECLARED_FIELD
    status: resolved_and_verified
  - id: DRIFT-002
    kind: NEW_RECIPIENT
    status: investigation_required
overallStatus: needs_attention
nextReviewTrigger: deployment_or_vendor_change
```

Mẫu này minh họa **cấu trúc bằng chứng**, không phải một tiêu chuẩn bắt buộc. Nếu còn `investigation_required`, không nên ghi `overallStatus: verified_current`. Phải phân biệt từng phần đã xác minh, phần còn chưa rõ và rủi ro tồn đọng.

### 17.1. Đánh giá chất lượng bằng chứng

| Mức tin cậy | Ví dụ | Giới hạn |
| --- | --- | --- |
| Mạnh cho thuộc tính kỹ thuật cụ thể | Schema thực tế + cấu hình runtime + kiểm thử đường truyền cùng phiên bản | Không tự chứng minh căn cứ/mục đích nghiệp vụ |
| Trung bình | Code và cấu hình đã duyệt nhưng chưa kiểm tra deployment hiện hành | Có thể khác môi trường thực |
| Yếu | Tài liệu lâu chưa rà soát hoặc câu “chắc là vẫn như cũ” | Không đủ để kết luận khớp thực tế |
| Không xác định | Hệ thống SaaS không có telemetry, thiếu hợp đồng/bằng chứng | Cần xác minh nhà cung cấp và ghi giới hạn |

Ghi **bằng chứng nào chứng minh nhận định nào**, tránh lời kết chung “mọi dữ liệu đã được map” khi chưa có độ bao phủ tương ứng.

## 18. Chỉ số để biết chương trình lập bản đồ đang khỏe hay không

| Chỉ số | Cách hiểu | Rủi ro nếu chỉ nhìn con số |
| --- | --- | --- |
| Tỷ lệ hoạt động có owner và map | Phạm vi tài sản/hoạt động đã đăng ký | Đã đăng ký chưa chắc đúng |
| Tỷ lệ map được xác minh theo lịch | Có kiểm tra đúng chu kỳ được duyệt không | “Đã review” có thể chỉ thay ngày |
| Số luồng/trường chưa khai báo | Sai lệch được phát hiện so với baseline | Số thấp có thể do quan sát kém |
| Thời gian phát hiện → phân loại | Khả năng nhận diện sai lệch và giao việc | Nhanh nhưng phân loại sai vẫn nguy hiểm |
| Tuổi phát hiện chưa khắc phục | Tồn đọng theo mức rủi ro | Cần ưu tiên tác động, không chỉ FIFO |
| Tỷ lệ thay đổi có cập nhật map | Tính liên kết giữa release và tài liệu | Cập nhật sơ đồ không chứng minh luồng hợp lệ |
| Tỷ lệ yêu cầu xóa có đủ đích xử lý | Độ bao phủ bản đồ vòng đời | Cần kiểm tra kết quả thực thi, không chỉ danh sách |
| Số bên nhận không có owner/hợp đồng rõ | Rủi ro quản trị chia sẻ | Có thể thiếu trong danh mục do không phát hiện |
| Tỷ lệ phát hiện tái diễn | Hiệu quả sửa nguyên nhân và trigger | Số giảm có thể do ít kiểm tra hơn |

Chỉ số nên phân tách theo mức rủi ro, môi trường và người phụ trách. Ngưỡng cảnh báo hoặc thời hạn xử lý phải được **quy định theo chính sách nội bộ và nghĩa vụ hiện hành**, không tùy tiện lấy một con số làm bảo đảm quyền riêng tư.

### 18.1. Quy tắc xác nhận “bản đồ còn hiệu lực”

Một bản đồ có thể được đánh dấu **đã xác minh trong phạm vi xác định** khi:

1. Có owner và mục đích của hoạt động xử lý được xác nhận.
2. Các hệ thống, trường, đường truyền và bên nhận trong phạm vi đã được đối chiếu với bằng chứng phù hợp.
3. Những khác biệt đã được giải thích, khắc phục hoặc có ngoại lệ được phê duyệt và theo dõi.
4. Quy tắc truy cập, lưu giữ và khả năng xử lý quyền của chủ thể đã được kiểm tra tương xứng.
5. Có phiên bản, thời điểm, môi trường, người xác nhận, bằng chứng và trigger rà soát lần sau.
6. Hạn chế về độ bao phủ và thông tin chưa kiểm chứng được công khai trong hồ sơ quản trị nội bộ.

Không cần tuyên bố “không có bất kỳ luồng nào chưa phát hiện”; một kết luận tốt nêu rõ **những gì đã kiểm tra và phần nào vẫn chưa thể xác minh**.

## 19. Những phản mẫu thường gặp

| Phản mẫu | Vì sao không đủ | Cách cải thiện |
| --- | --- | --- |
| “Có sơ đồ kiến trúc từ lúc go-live là đủ” | Luồng và mục đích thay đổi liên tục | Kiểm tra theo trigger và lịch |
| “Cập nhật ngày hôm nay nghĩa là map còn mới” | Chỉ sửa timestamp không xác minh thực tế | Yêu cầu evidence ref và phạm vi đối soát |
| “Không có bảng mới nên dữ liệu không đổi” | Trường, mục đích và nơi nhận có thể đổi trong cùng hệ thống | So schema, payload contract, nghiệp vụ và bên nhận |
| “Tool scan không phát hiện PII nên không có dữ liệu cá nhân” | Scan có điểm mù, dữ liệu gián tiếp định danh khó nhận ra | Kết hợp catalog, lineage và xác nhận owner |
| “Mọi vấn đề drift chỉ cần sửa tài liệu” | Có thể là luồng không được phép và cần ngừng/sửa | Đánh giá hợp lệ, xử lý nguyên nhân thực tế |
| “Chỉ engineering chịu trách nhiệm” | Code không nói đầy đủ về mục đích và căn cứ | Phối hợp product/data/privacy |
| “Chỉ kiểm tra production database” | Bỏ sót SDK, log, queue, SaaS, backup, export | Bản đồ xuyên vòng đời và bên nhận |
| “Đã map dữ liệu nhưng không map quyền” | Người dùng nội bộ có thể truy cập vượt phạm vi | Liên kết ma trận quyền và test backend |
| “Quá hạn review nghĩa là chắc chắn có vi phạm” | Độ cũ là tín hiệu cần kiểm tra, không tự chứng minh sai | Phân loại chưa xác minh và thực hiện đối soát |
| “Mục đích không đổi nếu API không đổi” | Cách dùng dữ liệu có thể thay đổi do quyết định nghiệp vụ | Trigger review từ sản phẩm/hợp đồng |
| “Không có cảnh báo là an toàn” | Có thể chưa bao phủ các hệ thống hoặc nguồn bằng chứng | Đo coverage, kiểm thử điểm mù |
| “Xóa dữ liệu không liên quan đến map” | Không biết mọi nơi có bản sao sẽ bỏ sót xóa | Liên kết map với retention và quyền chủ thể |

## 20. Checklist rà soát bản đồ dữ liệu

Đánh dấu **có bằng chứng** cho từng câu hỏi:

- [ ] Đã chọn phạm vi hoạt động, chủ thể dữ liệu và môi trường cụ thể.
- [ ] Có baseline đã duyệt, phiên bản, data owner và system owner rõ ràng.
- [ ] Đã kiểm tra nguồn thu dữ liệu ở form, SDK, API, mobile và log phù hợp.
- [ ] Schema field và event thực tế được đối chiếu với danh mục dữ liệu đã khai báo.
- [ ] Data lineage và kho dẫn xuất phản ánh biến đổi/join dữ liệu.
- [ ] Các đích lưu trữ, cache, search, queue, backup, export và môi trường phụ đã được xem xét.
- [ ] Danh mục bên nhận, webhook, processor/subprocessor và địa điểm xử lý được cập nhật.
- [ ] Quyền truy cập và xuất dữ liệu được đối soát với vai trò và mục đích.
- [ ] Mục đích xử lý, tính cần thiết của từng loại dữ liệu và thông báo minh bạch còn phù hợp.
- [ ] Quy tắc lưu giữ, ngoại lệ, cơ chế xóa/ẩn danh và các đích xử lý quyền chủ thể còn đầy đủ.
- [ ] Có trigger kiểm tra khi thêm trường, mục đích, bên nhận, hệ thống hoặc thay đổi chính sách.
- [ ] Phát hiện tự động đã được xác minh, phân loại rủi ro và có người xử lý.
- [ ] Bản đồ và hệ thống thực tế đã được sửa/đối soát, không chỉ thay ngày rà soát.
- [ ] Bằng chứng không chứa dữ liệu cá nhân vượt mức cần thiết và được bảo vệ phù hợp.
- [ ] Kết quả nêu rõ trạng thái, phần đã kiểm tra, hạn chế, bằng chứng và thời điểm/trigger kiểm tra tiếp.

## 21. Câu hỏi tự kiểm tra

1. Vì sao `updatedAt` của bản đồ không đủ để kết luận bản đồ còn đúng? Phân biệt tuổi tài liệu, tuổi xác minh và drift.
2. Một API giữ nguyên tên endpoint nhưng gửi thêm `phoneNumber` sang CRM. Bản đồ có thể sai ở những thành phần nào?
3. Những nguồn bằng chứng nào giúp kiểm tra một sự kiện `EnrollmentSubmitted` đã thêm trường hoặc bên nhận?
4. Một data catalog không phát hiện dữ liệu cá nhân mới. Có thể suy ra hệ thống không có rủi ro không? Vì sao?
5. Nếu mục đích sử dụng dữ liệu thay đổi mà schema không đổi, trigger kiểm tra đến từ đâu?
6. Việc thấy `MISSING_OBSERVED_FLOW` trong lần quan sát có đủ để xóa một cạnh khỏi bản đồ không? Giải thích yếu tố thời gian và lưu lượng.
7. Tại sao kiểm tra freshness map phải gắn với quyền chủ thể dữ liệu, retention và backup?
8. Một đối tác SaaS thay nhà xử lý phụ. Những trường metadata và quyết định nào cần được xem lại?
9. Khi nào nên sửa bản đồ, khi nào nên sửa hệ thống thực tế, và khi nào cần cả hai?
10. Một cuộc rà soát đã được đóng với ba luồng “chưa kiểm chứng”. Cách mô tả trạng thái tổng thể nào trung thực hơn?

### Bài tập thực hành

Giả sử một nền tảng học tập đang có bản đồ đã duyệt:

- `learning_web` → `enrollment_api`: `email`, `courseId`;
- `enrollment_api` → `student_db`: `studentId`, `email`, `courseId`;
- `enrollment_api` → `email_provider`: `email`, `courseId`;
- `student_db` → `monthly_dashboard`: chỉ số tổng hợp theo khóa.

Một bản kiểm tra cấu hình và trao đổi với product phát hiện: app có thêm SDK theo dõi hoạt động, API nhận số điện thoại, một CRM nhận webhook, dashboard có nút xuất CSV chi tiết và một kho phân tích mới chưa có job xóa.

Hãy thực hiện:

1. Lập bảng **declared vs observed** cho từng nguồn, trường, đường truyền, bên nhận, mục đích, quyền và quy tắc xóa.
2. Đánh dấu phát hiện nào có đủ bằng chứng kỹ thuật, phát hiện nào cần hỏi owner về mục đích hoặc nhà cung cấp.
3. Đánh giá rủi ro và ưu tiên ba phát hiện quan trọng nhất; giải thích dựa trên dữ liệu, chủ thể và khả năng ảnh hưởng.
4. Đề xuất hành động sửa **hệ thống**, **bản đồ** hoặc cả hai và những tài liệu phụ thuộc phải cập nhật.
5. Viết ít nhất **năm tiêu chí pass/fail**, trong đó có kiểm tra payload API, webhook CRM, phân quyền export, job xóa và trạng thái sau triển khai.
6. Thiết kế bản ghi review gồm phiên bản map, môi trường, owner, bằng chứng, phát hiện còn mở và trigger kiểm tra tiếp theo.

**Tiêu chí đánh giá:** Người học phải chỉ ra được **bản đồ lệch ở đâu, bằng chứng nào chứng minh, dữ liệu và quyền của chủ thể bị ảnh hưởng ra sao, ai xử lý, điều gì phải thay đổi và cách xác nhận đã khớp thực tế**.

## 22. Ghi nhớ

- Bản đồ dữ liệu là **cơ chế quản trị liên tục**, không phải sơ đồ chỉ làm một lần khi triển khai.
- Kiểm tra lỗi thời phải đối chiếu **khai báo và thực tế** cho cả nguồn, đích, trường dữ liệu, biến đổi, mục đích, quyền, bên nhận và vòng đời.
- **Độ mới của timestamp khác độ đúng của nội dung.** Cần có bằng chứng xác minh và phạm vi rõ ràng.
- Phát hiện drift bằng **cả tự động và xác nhận nghiệp vụ**; công cụ scan không nhìn thấy mọi mục đích hoặc rủi ro liên kết.
- Khi có sai lệch, phải xác định **sửa map hay sửa luồng thực tế**; cập nhật sơ đồ không tự hợp thức hóa xử lý sai.
- Bản đồ đáng tin giúp giảm thu thập, thông báo minh bạch, quản lý chia sẻ, thực hiện quyền chủ thể, xóa dữ liệu và đánh giá tác động quyền riêng tư.
- Chủ sở hữu, trigger khi thay đổi, lịch rà soát phù hợp, kiểm thử và bằng chứng đối soát giúp ngăn bản đồ tiếp tục lỗi thời.

Khi xem một sơ đồ dữ liệu, hãy hỏi: **“Nếu triển khai một trường mới, thay bên nhận, đổi mục đích hoặc có yêu cầu xóa ngay hôm nay, chúng ta có phát hiện được nơi bản đồ không còn khớp thực tế và chứng minh được việc đã xử lý không?”**
