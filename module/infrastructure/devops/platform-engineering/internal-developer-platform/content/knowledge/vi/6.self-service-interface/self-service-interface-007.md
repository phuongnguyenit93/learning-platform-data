# Cung cấp trạng thái tiến độ, lịch sử và cách tiếp tục khi thao tác bị gián đoạn

Các thao tác tự phục vụ trong Internal Developer Platform (IDP) thường kéo dài hơn một lần tương tác với giao diện. Tạo một dịch vụ có thể cần khởi tạo repository, cấp tài nguyên, kiểm tra chính sách, chờ phê duyệt, cấu hình pipeline và xác minh kết quả. Nếu người dùng đóng trình duyệt, mất mạng hoặc phiên làm việc hết hạn giữa chừng, họ vẫn cần biết yêu cầu đã đi đến đâu và có thể tiếp tục như thế nào.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Giao diện tự phục vụ cần trình bày trạng thái tiến độ, lịch sử và hành động tiếp theo một cách đáng tin cậy. Trạng thái phải phản ánh hoạt động thực tế của workflow; lịch sử cần giúp người dùng hiểu điều đã xảy ra; cơ chế tiếp tục phải tránh tạo tài nguyên trùng hoặc lặp lại tác động ngoài ý muốn.

## 1. Vì sao thao tác tự phục vụ cần trạng thái và lịch sử?

Một thao tác như tạo database hoặc khởi tạo dịch vụ có thể gồm nhiều bước và phụ thuộc vào nhiều hệ thống. Người dùng gửi yêu cầu một lần, nhưng kết quả có thể chỉ xuất hiện sau vài phút hoặc lâu hơn. Trong khoảng thời gian đó, họ cần biết:

- Yêu cầu đã được hệ thống tiếp nhận chưa?
- Hệ thống đang thực hiện bước nào?
- Có đang chờ phê duyệt hoặc thông tin bổ sung không?
- Bước nào đã hoàn tất và bước nào còn lại?
- Nếu thất bại, nguyên nhân là gì và người dùng có thể làm gì?
- Khi quay lại sau khi mất kết nối, làm sao tìm đúng yêu cầu cũ?
- Nếu thao tác đã tạo một phần tài nguyên, trạng thái hiện tại của tài nguyên là gì?

Thiếu thông tin, người dùng thường gửi lại yêu cầu, mở thêm ticket hoặc hỏi đội nền tảng. Việc gửi lặp có thể tạo tài nguyên trùng, làm tăng chi phí và khiến việc điều tra phức tạp hơn. Một giao diện có trạng thái rõ và lịch sử đầy đủ giúp giảm câu hỏi hỗ trợ, đồng thời giúp đội nền tảng tìm nguyên nhân khi workflow gặp lỗi.

Trạng thái và lịch sử còn tạo niềm tin. Người dùng không cần biết mọi chi tiết nội bộ của hệ thống điều phối, nhưng cần thấy yêu cầu đang ở đâu, dữ liệu nào đã được xử lý và hành động tiếp theo thuộc về ai.

## 2. Phân biệt yêu cầu, thao tác và tài nguyên

Để trình bày đúng thông tin, cần phân biệt ba đối tượng:

- **Yêu cầu (request):** ý định của người dùng, gồm dữ liệu đầu vào, người gửi, thời điểm gửi và chính sách áp dụng. Ví dụ: yêu cầu tạo một database thử nghiệm cho dịch vụ `orders-api`.
- **Thao tác (operation):** quá trình thực thi yêu cầu, có mã định danh, trạng thái, các bước, lần thử, sự kiện và kết quả. Một request có thể tạo một hoặc nhiều operation tùy thiết kế.
- **Tài nguyên (resource):** đối tượng được tạo hoặc thay đổi, ví dụ database, namespace, repository hoặc dịch vụ. Tài nguyên có trạng thái và vòng đời riêng sau khi operation kết thúc.

Không nên dùng một trường `status` duy nhất cho cả ba. Request có thể đã được chấp nhận; operation có thể đang chạy; resource được tạo có thể đã sẵn sàng hoặc đang ở trạng thái degraded. Các trạng thái này trả lời những câu hỏi khác nhau.

| Đối tượng | Câu hỏi chính | Ví dụ trạng thái |
|---|---|---|
| Request | Ý định đã được tiếp nhận và xử lý theo quy trình nào? | `submitted`, `accepted`, `rejected`, `withdrawn` |
| Operation | Workflow đang thực hiện đến đâu? | `queued`, `running`, `waiting_for_approval`, `succeeded`, `failed` |
| Resource | Tài nguyên hiện có và đang được quản lý ra sao? | `provisioning`, `active`, `degraded`, `retired` |

Ví dụ, request tạo database có thể được chấp nhận, operation cấp phát đã thành công, nhưng database mới vẫn đang chạy bước kiểm tra kết nối. Giao diện nên thể hiện đúng cả kết quả workflow lẫn trạng thái tài nguyên.

## 3. Thiết kế mô hình trạng thái operation

Trạng thái phải mô tả được các tình huống người dùng cần hiểu và các hành động hệ thống có thể thực hiện. Tên trạng thái có thể khác giữa các nền tảng; điều quan trọng là ý nghĩa và quy tắc chuyển đổi nhất quán.

### 3.1. Các trạng thái thường dùng

| Trạng thái | Ý nghĩa với người dùng | Hành động tiếp theo có thể có |
|---|---|---|
| `accepted` | Hệ thống đã tiếp nhận yêu cầu và tạo operation | Theo dõi tiến độ hoặc xem chi tiết |
| `queued` | Operation đang chờ worker hoặc tài nguyên xử lý | Chờ; hệ thống cập nhật khi bắt đầu |
| `running` | Các bước tự động đang được thực hiện | Theo dõi bước hiện tại và lịch sử |
| `waiting_for_approval` | Đang chờ người có thẩm quyền quyết định | Người được giao có thể phê duyệt hoặc từ chối |
| `waiting_for_input` | Cần người gửi bổ sung thông tin hoặc thực hiện một hành động | Bổ sung dữ liệu hoặc hoàn thành bước được yêu cầu |
| `retrying` | Hệ thống đang thử lại một bước có thể phục hồi | Theo dõi lần thử và thời điểm thử tiếp theo |
| `paused` | Operation tạm dừng theo quy tắc hoặc yêu cầu hợp lệ | Tiếp tục nếu điều kiện cho phép |
| `succeeded` | Các bước của operation đã hoàn tất theo tiêu chí xác định | Xem tài nguyên và kết quả |
| `failed` | Operation không thể tiếp tục hoặc đã hết điều kiện thử lại | Xem lỗi, sửa nguyên nhân hoặc tạo yêu cầu mới |
| `cancel_requested` | Hệ thống đã nhận yêu cầu hủy và đang xử lý | Theo dõi quá trình hủy hoặc bù trừ |
| `cancelled` | Operation đã dừng và đạt trạng thái hủy được xác nhận | Xem những tác động đã được hoàn tác hoặc giữ lại |

Một số trạng thái là trạng thái chờ, không phải lỗi. `waiting_for_approval` có thể kéo dài vì cần quyết định của con người; `retrying` có thể là phản ứng bình thường trước lỗi tạm thời. Giao diện cần giải thích đang chờ điều gì và ai có thể hành động.

### 3.2. Phân biệt trạng thái đang chạy và trạng thái kết thúc

Có thể xem `accepted`, `queued`, `running`, `waiting_for_approval`, `waiting_for_input`, `retrying`, `paused` và `cancel_requested` là các trạng thái chưa kết thúc. `succeeded`, `failed` và `cancelled` là trạng thái kết thúc của một operation cụ thể.

Nếu người dùng sửa dữ liệu rồi gửi yêu cầu mới sau khi operation thất bại, hệ thống nên tạo operation mới hoặc attempt mới có liên kết rõ ràng. Không nên đổi một operation đã kết thúc trở lại `running` mà không lưu lịch sử và ngữ nghĩa của lần thực hiện trước.

### 3.3. Mô hình chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> accepted
    accepted --> queued
    queued --> running
    running --> waiting_for_approval
    running --> waiting_for_input
    running --> retrying
    running --> succeeded
    running --> failed
    waiting_for_approval --> running: approved
    waiting_for_approval --> failed: rejected
    waiting_for_input --> running: input supplied
    retrying --> running: retry started
    retrying --> failed: retry limit reached
    running --> paused: pause allowed
    paused --> running: resume allowed
    accepted --> cancel_requested
    queued --> cancel_requested
    running --> cancel_requested
    cancel_requested --> cancelled: cancellation completed
    cancel_requested --> failed: cancellation failed
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

Sơ đồ là mô hình tham khảo. Không phải workflow nào cũng hỗ trợ pause, resume hoặc cancel ở mọi bước. Ví dụ, khi một yêu cầu đã gửi lệnh tạo tài nguyên đến nhà cung cấp cloud, thao tác có thể không hủy tức thời được. API và giao diện cần thể hiện khả năng thực tế của từng trạng thái.

### 3.4. Lưu trạng thái có ý nghĩa máy đọc được

Ngoài mã trạng thái, operation nên có các trường như:

- `operationId`: mã định danh ổn định của operation.
- `requestId`: liên kết đến request gốc.
- `state`: trạng thái hiện tại theo enum.
- `currentStep`: bước đang chạy hoặc đang chờ.
- `startedAt`, `updatedAt`, `completedAt`: các mốc thời gian.
- `attempt`: số lần thử đã thực hiện.
- `progress`: thông tin tiến độ nếu đo được.
- `result`: tham chiếu đến kết quả hoặc resource được tạo.
- `error`: mã lỗi an toàn và hướng dẫn khắc phục khi thất bại.
- `availableActions`: những hành động hợp lệ ở thời điểm hiện tại.

Giao diện nên dùng mã trạng thái và dữ liệu có cấu trúc để quyết định cách hiển thị. Không nên suy luận trạng thái từ câu thông báo tự do như “đang làm một chút nữa”.

## 4. Hiển thị tiến độ trung thực và dễ hiểu

### 4.1. Hiển thị giai đoạn và bước hiện tại

Một workflow dài thường gồm nhiều giai đoạn có thể nhận biết, ví dụ:

1. Kiểm tra dữ liệu đầu vào và quyền.
2. Đánh giá policy và hạn mức.
3. Cấp phát tài nguyên.
4. Cấu hình kết nối và secrets.
5. Kiểm tra sức khỏe.
6. Đăng ký kết quả vào service catalog.

Giao diện có thể hiển thị danh sách bước với trạng thái `completed`, `current`, `waiting` hoặc `not_started`. Bước hiện tại cần có mô tả ngắn về việc đang diễn ra và bước tiếp theo nếu biết.

### 4.2. Chỉ dùng phần trăm khi có cơ sở

Phần trăm tiến độ dễ hiểu nhưng có thể gây hiểu nhầm nếu workflow có thời lượng từng bước rất khác nhau hoặc không biết trước thời gian còn lại. Không nên hiển thị 90% chỉ vì chín trong mười bước đã chạy nếu bước cuối thường mất phần lớn thời gian.

Có thể chọn cách hiển thị theo mức độ đo lường:

- **Có tiến độ định lượng:** dùng phần trăm khi hệ thống đo được công việc hoàn thành, ví dụ số đối tượng đã xử lý trên tổng số.
- **Có các giai đoạn rõ:** dùng stepper hoặc timeline, không cần phần trăm.
- **Không biết thời lượng:** hiển thị bước hiện tại và trạng thái chờ, tránh đồng hồ đếm ngược không có cơ sở.
- **Chờ con người:** nêu rõ vai trò hoặc nhóm đang cần hành động, nếu người xem có quyền biết thông tin đó.

Nếu có thời gian dự kiến, hãy ghi rõ đó là ước tính, nguồn tính toán và mức độ biến động. Khi không có dữ liệu đáng tin cậy, câu “Đang chờ phê duyệt” hữu ích hơn một dự đoán sai.

### 4.3. Trình bày trạng thái theo ngôn ngữ người dùng

Không nên đưa các trạng thái nội bộ như `WORKER_LEASE_EXPIRED` hoặc `RECONCILIATION_PENDING` lên giao diện như thông báo chính. Hãy ánh xạ sang nội dung người dùng hiểu được, đồng thời giữ mã kỹ thuật trong phần chi tiết dành cho hỗ trợ.

| Trạng thái kỹ thuật | Thông báo thân thiện |
|---|---|
| `QUEUED` | Yêu cầu đã được tiếp nhận và đang chờ xử lý |
| `VALIDATING` | Đang kiểm tra thông tin và quyền truy cập |
| `WAITING_FOR_APPROVAL` | Yêu cầu đang chờ phê duyệt |
| `PROVISIONING` | Đang cấp phát tài nguyên |
| `RETRYING` | Một bước gặp lỗi tạm thời; hệ thống đang thử lại |
| `FAILED` | Không thể hoàn tất yêu cầu; xem nguyên nhân và cách xử lý |
| `SUCCEEDED` | Thao tác hoàn tất; xem tài nguyên đã tạo |

Thông báo cần ngắn gọn, có ngữ cảnh và không tiết lộ thông tin hạ tầng nhạy cảm. Khi cần hỗ trợ, hiển thị operation ID hoặc mã tham chiếu để người dùng gửi cho đội phụ trách.

## 5. Lịch sử hoạt động và dấu vết kiểm toán

Trạng thái hiện tại chỉ cho biết operation đang ở đâu. Lịch sử trả lời câu hỏi nó đã đi qua những bước nào, thay đổi gì và vì sao trạng thái thay đổi.

### 5.1. Event history theo dạng timeline

Mỗi sự kiện nên mô tả một thay đổi có ý nghĩa:

| Thời điểm | Sự kiện | Nội dung hiển thị |
|---|---|---|
| 09:02 | Request submitted | Lập trình viên gửi yêu cầu tạo database thử nghiệm |
| 09:02 | Validation completed | Thông tin đầu vào và quyền truy cập hợp lệ |
| 09:03 | Approval requested | Yêu cầu được chuyển đến nhóm phê duyệt |
| 09:18 | Approval granted | Yêu cầu được phê duyệt |
| 09:19 | Provisioning started | Hệ thống bắt đầu cấp phát database |
| 09:23 | Resource created | Database đã được tạo; đang kiểm tra kết nối |
| 09:25 | Operation succeeded | Kiểm tra hoàn tất và thông tin được đăng ký vào catalog |

Đây là dữ liệu giả định để minh họa cách trình bày. Một timeline hữu ích nên cho biết sự kiện xảy ra khi nào, điều gì thay đổi, actor hoặc hệ thống nào thực hiện và kết quả ra sao.

### 5.2. Các trường của event record

Một event có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `eventId` | Định danh duy nhất của sự kiện |
| `operationId` | Operation mà sự kiện thuộc về |
| `sequence` | Thứ tự tăng dần trong operation |
| `occurredAt` | Thời điểm sự kiện xảy ra |
| `eventType` | Loại sự kiện máy đọc được |
| `actor` | Người, service account hoặc thành phần hệ thống thực hiện |
| `fromState`, `toState` | Trạng thái trước và sau nếu có chuyển trạng thái |
| `stepId` | Bước workflow liên quan |
| `summary` | Nội dung ngắn cho giao diện |
| `detailsRef` | Tham chiếu đến chi tiết có phân quyền |
| `correlationId` | Mã liên kết log, trace hoặc request liên quan |

Event history nên được ghi theo cách chỉ thêm sự kiện mới (append-only) đối với các thay đổi quan trọng. Nếu có sửa metadata hoặc bổ sung thông tin, cần ghi nhận sự kiện hiệu chỉnh thay vì âm thầm viết lại lịch sử đã xảy ra.

### 5.3. Phân biệt timeline người dùng và audit log

Timeline dành cho người dùng tập trung vào tiến trình và quyết định có ý nghĩa. Audit log có thể cần chi tiết hơn để phục vụ kiểm toán và điều tra, chẳng hạn actor ID, quyền được kiểm tra, policy version, thay đổi cấu hình và kết quả xác thực.

Không nên đưa toàn bộ audit log thô lên giao diện. Một số dữ liệu chứa thông tin nội bộ hoặc nhạy cảm. Hãy cung cấp bản tóm tắt cho người dùng và đường dẫn đến chi tiết có kiểm soát quyền cho người vận hành.

### 5.4. Phân trang và thứ tự sự kiện

Một operation dài có thể tạo ra hàng trăm hoặc hàng nghìn sự kiện. API lịch sử nên hỗ trợ phân trang bằng cursor hoặc sequence, sắp xếp ổn định và chỉ trả về trường mà người dùng được phép xem.

Không nên dựa duy nhất vào timestamp để xác định thứ tự nếu nhiều sự kiện xảy ra gần như đồng thời. `sequence` hoặc event offset giúp giao diện biết sự kiện nào đã nhận và sự kiện nào cần tải tiếp.

## 6. Tiếp tục thao tác sau khi bị gián đoạn

Mất kết nối của trình duyệt không nhất thiết có nghĩa workflow phía máy chủ đã dừng. Giao diện và backend cần tách vòng đời của phiên xem khỏi vòng đời của operation.

### 6.1. Các tình huống gián đoạn thường gặp

| Tình huống | Điều có thể xảy ra | Hành vi cần có |
|---|---|---|
| Người dùng đóng tab hoặc refresh | Trình duyệt mất trạng thái hiển thị tạm thời | Tìm lại operation từ lịch sử hoặc request ID |
| Mất mạng tạm thời | Client không nhận được cập nhật mới | Kết nối lại và lấy trạng thái hiện tại từ server |
| Phiên đăng nhập hết hạn | Người dùng không còn quyền gọi API | Đăng nhập lại rồi kiểm tra quyền trước khi tiếp tục xem hoặc thao tác |
| Request gửi lên bị timeout | Client không biết server đã nhận yêu cầu hay chưa | Tra cứu theo idempotency key hoặc request reference trước khi gửi lại |
| Worker hoặc tiến trình backend khởi động lại | Bước đang chạy có thể bị gián đoạn | Khôi phục từ trạng thái bền vững và checkpoint an toàn |
| Hệ thống phụ thuộc tạm thời lỗi | Operation có thể chờ hoặc thử lại | Hiển thị lỗi tạm thời, lần thử và hành động tiếp theo |
| Người dùng chuyển nhóm hoặc bàn giao | Người khác cần tiếp quản yêu cầu | Lưu owner, quyền truy cập và lịch sử để người đủ quyền tiếp tục |

### 6.2. Lưu operation ở phía máy chủ

Operation phải tồn tại độc lập với trang web hoặc tab trình duyệt. Khi backend tiếp nhận yêu cầu, hệ thống cần lưu operation ID, trạng thái, dữ liệu cần thiết, checkpoint và lịch sử vào nơi lưu trữ bền vững trước khi trả lời client.

Client có thể đóng hoặc mở lại bất cứ lúc nào. Khi quay lại, giao diện truy vấn operation ID và tải trạng thái mới nhất. Không nên chỉ lưu trạng thái operation trong bộ nhớ JavaScript hoặc local storage của trình duyệt rồi xem đó là nguồn sự thật.

### 6.3. Khôi phục khi trình duyệt kết nối lại

Một luồng đơn giản:

1. Client lưu operation ID hoặc nhận ID từ URL/history của tài khoản.
2. Khi mở lại trang, client gọi API lấy trạng thái operation.
3. Server xác thực người xem có quyền truy cập operation.
4. Client hiển thị trạng thái mới nhất và tải các event sau cursor cuối cùng nếu cần.
5. Client tiếp tục polling hoặc kết nối stream để nhận cập nhật.
6. Nếu operation đang chờ người dùng, giao diện hiển thị hành động phù hợp.

Kết quả hiển thị cần được dựng từ dữ liệu server trả về. Nếu client còn giữ một trạng thái cũ, trạng thái server phải được ưu tiên sau khi xác thực và tải lại.

### 6.4. Khôi phục workflow phía backend

Backend cần lưu trạng thái và tiến độ ở các ranh giới an toàn. Khi worker dừng giữa chừng, một worker khác có thể tiếp tục dựa trên checkpoint và trạng thái đã lưu.

Một checkpoint hữu ích thường ghi:

- Bước đã hoàn tất và kết quả đã xác minh.
- Bước đang thực hiện và mã tham chiếu đến hệ thống phụ thuộc.
- Đầu vào đã được chuẩn hóa, không bao gồm secret ở dạng không bảo vệ.
- Số lần thử, thời điểm thử gần nhất và lỗi đã gặp.
- Tài nguyên hoặc side effect đã tạo để tránh thực hiện lặp.
- Điều kiện cần có trước khi tiếp tục.

Không nên giả định một bước đã hoàn tất chỉ vì worker đã gửi request đến nhà cung cấp. Nếu kết quả chưa rõ do timeout, hệ thống cần truy vấn trạng thái theo resource ID hoặc operation reference trước khi gửi lệnh tạo lại.

## 7. Phân biệt resume, retry, restart và cancel

Các hành động này thường bị gọi chung là “thử lại”, nhưng có ngữ nghĩa khác nhau. Giao diện cần sử dụng đúng hành động mà workflow hỗ trợ.

| Hành động | Ý nghĩa | Khi phù hợp |
|---|---|---|
| Resume | Tiếp tục cùng operation từ trạng thái đã tạm dừng hoặc chờ điều kiện | Người dùng đã bổ sung đầu vào hoặc điều kiện chờ đã được đáp ứng |
| Retry | Thực hiện lại một bước hoặc lần thử thất bại theo chính sách | Lỗi tạm thời hoặc lỗi đã được khắc phục và bước có thể lặp an toàn |
| Restart | Bắt đầu một lần thực thi mới từ đầu hoặc từ điểm được quy định | Cần chạy lại quy trình theo một phiên bản hoặc cấu hình mới |
| Cancel | Yêu cầu dừng operation và xử lý các tác động dở dang | Người dùng không còn cần kết quả hoặc yêu cầu phải dừng |

### 7.1. Resume không đồng nghĩa với gửi lại request ban đầu

Khi operation đang `waiting_for_input`, người dùng có thể bổ sung trường còn thiếu. Khi operation đang `paused`, người có quyền có thể tiếp tục nếu điều kiện cho phép. Client cần gửi đúng hành động hoặc dữ liệu bổ sung gắn với operation ID hiện tại.

Không nên tạo request mới chỉ vì người dùng refresh trang. Nếu operation vẫn đang chạy, giao diện chỉ cần kết nối lại và hiển thị trạng thái.

### 7.2. Retry phải an toàn với side effect

Một bước cấp tài nguyên có thể tạo ra chi phí hoặc thay đổi trạng thái bên ngoài. Retry không an toàn có thể tạo database trùng, cấp hai địa chỉ IP hoặc thêm nhiều quyền giống nhau.

Các biện pháp thường dùng:

- Idempotency key cho yêu cầu tạo operation hoặc thực hiện hành động có thể gửi lặp.
- Idempotent operation ở mức tài nguyên: cùng một ý định cho ra cùng một kết quả hoặc được nhận diện là đã thực hiện.
- Kiểm tra trạng thái hiện tại của tài nguyên trước khi thực hiện lại.
- Lưu resource ID và provider operation ID sau mỗi side effect đã xác nhận.
- Giới hạn số lần retry và dùng backoff có jitter cho lỗi tạm thời.
- Không retry tự động lỗi validation, quyền hoặc policy cho đến khi đầu vào được sửa.

### 7.3. Cancel có thể cần bù trừ

Hủy một operation đang chạy không nhất thiết xóa mọi thứ đã tạo. Ví dụ, repository có thể đã được tạo trước khi bước cấp database thất bại. Hệ thống cần xác định tài nguyên nào giữ lại, tài nguyên nào phải xóa và bước nào cần con người xem xét.

Nếu có quy trình bù trừ (compensation), hãy ghi từng hành động đã thực hiện và kết quả bù trừ. Giao diện nên phân biệt “đã nhận yêu cầu hủy”, “đang dọn dẹp” và “đã hủy hoàn tất”. Không hiển thị `cancelled` trước khi hệ thống xác nhận trạng thái cuối cùng.

## 8. Thiết kế API cho trạng thái, lịch sử và tiếp tục

API nên cung cấp mã định danh ổn định, trạng thái có cấu trúc, khả năng tải lịch sử và các hành động được phép. Ví dụ dưới đây minh họa một thiết kế REST; tên endpoint có thể khác trong từng nền tảng.

### 8.1. Tạo operation bất đồng bộ

Client gửi yêu cầu tạo tài nguyên cùng idempotency key:

```http
POST /api/v1/database-requests
Idempotency-Key: 8b6f1d2a-9d3a-4c12-a33d-4c19a0b12345
Content-Type: application/json
```

```json
{
  "serviceId": "orders-api",
  "environment": "development",
  "databaseProfile": "postgres-small",
  "ownerTeam": "team-order-platform",
  "purpose": "integration-testing"
}
```

Nếu yêu cầu được tiếp nhận để xử lý bất đồng bộ, server có thể trả `202 Accepted` cùng operation reference:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-7f2a91
Retry-After: 3
```

```json
{
  "requestId": "req-2026-0184",
  "operationId": "op-7f2a91",
  "state": "queued",
  "statusUrl": "/api/v1/operations/op-7f2a91",
  "historyUrl": "/api/v1/operations/op-7f2a91/events"
}
```

`202 Accepted` có nghĩa server đã nhận yêu cầu để xử lý, không có nghĩa tài nguyên đã sẵn sàng. Nếu client timeout trước khi nhận response, client nên tra cứu bằng idempotency key hoặc request reference theo hợp đồng API trước khi gửi lại.

### 8.2. Truy vấn trạng thái hiện tại

```http
GET /api/v1/operations/op-7f2a91
```

```json
{
  "operationId": "op-7f2a91",
  "requestId": "req-2026-0184",
  "state": "running",
  "currentStep": {
    "id": "verify-connectivity",
    "label": "Kiểm tra kết nối database"
  },
  "progress": {
    "mode": "steps",
    "completed": 3,
    "total": 5
  },
  "attempt": 1,
  "startedAt": "2026-12-01T09:19:00+07:00",
  "updatedAt": "2026-12-01T09:24:10+07:00",
  "availableActions": [],
  "result": null,
  "error": null
}
```

`progress.mode` cho biết loại tiến độ. Với `steps`, số bước đã hoàn tất là tín hiệu mô tả; không nhất thiết tương đương tỷ lệ thời gian còn lại. Nếu không có phép đo đáng tin cậy, có thể bỏ trường `progress` và chỉ trả `currentStep`.

### 8.3. Lấy lịch sử sự kiện

```http
GET /api/v1/operations/op-7f2a91/events?after=12&limit=50
```

```json
{
  "items": [
    {
      "eventId": "evt-13",
      "sequence": 13,
      "occurredAt": "2026-12-01T09:24:10+07:00",
      "eventType": "step_started",
      "stepId": "verify-connectivity",
      "summary": "Đang kiểm tra kết nối database"
    }
  ],
  "nextCursor": "13",
  "hasMore": false
}
```

Cursor giúp client tải các sự kiện mới mà không phải tải lại toàn bộ lịch sử. Server cần xác thực quyền xem từng operation và từng trường chi tiết.

### 8.4. Resume, retry hoặc cancel

Các hành động có thể được biểu diễn bằng endpoint riêng, ví dụ:

```http
POST /api/v1/operations/op-7f2a91/resume
POST /api/v1/operations/op-7f2a91/retry
POST /api/v1/operations/op-7f2a91/cancel
```

Server phải kiểm tra trạng thái hiện tại, quyền của actor và điều kiện hợp lệ trước khi chấp nhận. Nếu hành động không hợp lệ, trả lỗi có mã và thông tin giải thích; không để client tự thay đổi trạng thái hiển thị.

### 8.5. Polling, streaming và tải lại

Có ba cách phổ biến để cập nhật giao diện:

- **Polling:** client gọi GET theo khoảng thời gian. Cách này dễ triển khai và phù hợp với số operation vừa phải. Nên tăng khoảng chờ khi operation kéo dài, dừng polling khi trạng thái kết thúc và tôn trọng `Retry-After`.
- **Server-Sent Events (SSE):** server đẩy sự kiện một chiều. Client có thể kết nối lại từ event ID hoặc cursor cuối cùng nếu server hỗ trợ.
- **WebSocket:** phù hợp khi cần trao đổi hai chiều liên tục, nhưng làm tăng yêu cầu quản lý kết nối và phục hồi.

Dù dùng cách nào, endpoint truy vấn trạng thái vẫn cần tồn tại để client có thể đồng bộ lại sau khi mất kết nối. Kênh streaming là phương tiện cập nhật nhanh; nguồn trạng thái bền vững ở server mới là căn cứ để khôi phục.

## 9. Thiết kế trải nghiệm người dùng khi thao tác bị gián đoạn

### 9.1. Lưu và tìm lại operation

Giao diện nên cung cấp một nơi để xem các yêu cầu gần đây hoặc đang hoạt động. Có thể hỗ trợ tìm theo tên dịch vụ, loại tài nguyên, thời gian, trạng thái và người gửi trong phạm vi quyền được cấp.

Trang chi tiết operation cần có URL ổn định để người dùng có thể lưu lại, chia sẻ với thành viên cùng nhóm hoặc mở từ thông báo. Khi người dùng không còn quyền xem, giao diện cần giải thích quyền truy cập đã thay đổi và hướng dẫn liên hệ owner phù hợp, không tiết lộ nội dung operation.

### 9.2. Hiển thị hành động tiếp theo

Mỗi trạng thái nên trả lời “bây giờ tôi cần làm gì?”. Ví dụ:

| Trạng thái | Hành động giao diện |
|---|---|
| Đang chờ xử lý | Hiển thị thời điểm tiếp nhận và thông tin theo dõi |
| Đang chạy | Hiển thị bước hiện tại và cập nhật mới nhất |
| Chờ phê duyệt | Hiển thị nhóm hoặc vai trò cần phê duyệt; người có quyền thấy nút xử lý |
| Chờ bổ sung đầu vào | Hiển thị trường thiếu, lý do và cách gửi bổ sung |
| Đang thử lại | Hiển thị lý do tạm thời và thời điểm dự kiến thử tiếp theo nếu có |
| Thất bại | Hiển thị nguyên nhân an toàn, mã tham chiếu và hướng khắc phục |
| Thành công | Hiển thị liên kết đến resource, tài liệu và bước tiếp theo |
| Đang hủy | Giải thích hệ thống đang dừng hoặc dọn dẹp phần đã tạo |

Các nút Resume, Retry và Cancel chỉ xuất hiện khi server cho phép hành động đó. Giao diện không được suy luận rằng mọi operation đều có thể tiếp tục hoặc hủy.

### 9.3. Xử lý timeout mà không tạo yêu cầu trùng

Khi người dùng bấm “Tạo tài nguyên” và trình duyệt timeout, không nên lập tức hiển thị “thất bại”. Server có thể đã nhận yêu cầu và workflow vẫn chạy. Giao diện nên báo rằng chưa xác định được kết quả gửi, sau đó tra cứu operation theo idempotency key hoặc cho người dùng kiểm tra danh sách yêu cầu gần đây.

Chỉ cho phép gửi lại khi hệ thống đã xác định yêu cầu trước chưa được tiếp nhận hoặc hợp đồng idempotency bảo đảm request lặp sẽ trả về cùng kết quả. Điều này đặc biệt quan trọng với thao tác tạo tài nguyên có chi phí.

### 9.4. Hỗ trợ bàn giao giữa các thành viên

Một yêu cầu có thể được tạo bởi một lập trình viên nhưng cần người khác tiếp tục xử lý khi họ nghỉ phép hoặc chuyển nhóm. Operation cần gắn với team/resource context và quyền theo vai trò, không chỉ gắn với phiên trình duyệt của người tạo.

Người tiếp quản cần xem được lịch sử, trạng thái, điều kiện đang chờ và hành động được phép. Các thao tác phê duyệt hoặc thay đổi nhạy cảm vẫn phải xác thực actor hiện tại và ghi audit event.

### 9.5. Khả năng tiếp cận và thông báo

Trạng thái không nên chỉ được thể hiện bằng màu sắc. Dùng nhãn văn bản và biểu tượng phù hợp; cập nhật tiến độ cần được thông báo cho công nghệ hỗ trợ mà không làm người dùng bị đọc lặp liên tục. Timeline phải có thứ tự dễ hiểu, thời gian theo múi giờ rõ ràng và nội dung lỗi có thể sao chép mã tham chiếu.

Thông báo qua email, chat hoặc in-app nên dẫn đến operation detail page. Không đưa secret, dữ liệu nhạy cảm hoặc toàn bộ nội dung lỗi nội bộ vào thông báo bên ngoài.

## 10. Ví dụ end-to-end: tiếp tục yêu cầu tạo môi trường thử nghiệm

Giả sử lập trình viên gửi yêu cầu tạo database thử nghiệm cho `orders-api`.

### 10.1. Khi gửi yêu cầu

Giao diện gửi request với idempotency key và nhận `202 Accepted` cùng `operationId`. Trang chi tiết mở ra với trạng thái “Đã tiếp nhận, đang chờ xử lý”. Request ID và operation ID được lưu để người dùng có thể quay lại.

### 10.2. Khi workflow đang chạy

Operation chuyển qua các bước:

1. Xác thực người gửi và quyền tạo tài nguyên.
2. Kiểm tra quota, policy và metadata owner.
3. Chờ phê duyệt nếu loại tài nguyên yêu cầu.
4. Gửi yêu cầu cấp database đến nhà cung cấp.
5. Lưu resource ID và kiểm tra kết nối.
6. Đăng ký database vào catalog và liên kết dashboard/runbook.

Giao diện hiển thị bước đã hoàn tất, bước hiện tại và sự kiện gần nhất. Nếu operation đang chờ phê duyệt, người dùng thấy rõ trạng thái chờ và nhóm chịu trách nhiệm.

### 10.3. Khi trình duyệt mất kết nối

Người dùng đóng tab trong lúc nhà cung cấp đang cấp database. Workflow vẫn chạy độc lập trên server. Khi mở lại trang yêu cầu, client tải operation hiện tại và các event sau cursor cuối cùng. Nếu database đã được tạo nhưng bước kiểm tra kết nối đang chạy, giao diện hiển thị đúng trạng thái đó.

Nếu client gửi lại thao tác do không nhận được response ban đầu, idempotency key giúp server nhận diện yêu cầu trùng và trả về operation hiện có theo hợp đồng API. Không tạo database thứ hai.

### 10.4. Khi một bước thất bại

Giả sử bước kiểm tra kết nối gặp timeout. Hệ thống kiểm tra xem database đã tồn tại và có thể truy vấn trạng thái provider operation hay không. Nếu lỗi tạm thời và bước có thể lặp an toàn, workflow chuyển sang `retrying`, ghi lịch sử và thử lại theo chính sách.

Nếu hết số lần thử, operation chuyển sang `failed` với mã lỗi có thể hỗ trợ, ví dụ `DATABASE_CONNECTIVITY_CHECK_TIMEOUT`. Giao diện giải thích rằng tài nguyên đã được tạo nhưng chưa hoàn tất xác minh, hiển thị resource reference nếu người dùng có quyền và hướng dẫn liên hệ nhóm vận hành. Không nên mô tả toàn bộ operation là “không có gì được tạo” khi side effect đã xảy ra.

### 10.5. Khi người dùng tiếp tục

Nếu lỗi được khắc phục và operation hỗ trợ retry, người có quyền có thể chọn “Thử lại bước kiểm tra”. Server xác thực trạng thái và quyền, ghi một event mới rồi tiếp tục từ checkpoint an toàn. Lịch sử giữ nguyên lần thất bại và lần thử tiếp theo để người dùng và đội hỗ trợ hiểu toàn bộ diễn biến.

## 11. Bảo mật và độ tin cậy của trạng thái

Trạng thái và lịch sử là dữ liệu vận hành có thể tiết lộ cấu trúc hạ tầng, tên tài nguyên, actor, chính sách hoặc thông tin sự cố. Vì vậy, cần bảo vệ cả API và giao diện.

- Xác thực người xem và kiểm tra quyền ở cấp operation, request, resource và từng trường nhạy cảm.
- Không xem operation ID là bí mật hoặc cơ chế phân quyền; ID khó đoán không thay thế authorization.
- Không đưa secret, token, nội dung cấu hình nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào event summary.
- Ghi nhận actor, thời điểm, hành động và kết quả đối với phê duyệt, resume, retry, cancel và thay đổi quyền.
- Bảo đảm trạng thái được lưu bền vững và cập nhật có thứ tự; xử lý event trùng hoặc đến muộn.
- Dùng cơ chế kiểm soát truy cập và thời hạn lưu trữ cho event history, log và audit data.
- Không để thông báo lỗi nội bộ tiết lộ credential, endpoint riêng tư hoặc chi tiết có thể hỗ trợ tấn công.

Về độ tin cậy, operation state nên được quản lý bởi backend và workflow engine. Client chỉ hiển thị trạng thái nhận được; không tự suy ra `succeeded` từ việc một bước giao diện đã hoàn tất. Khi các thành phần gửi event không đúng thứ tự hoặc gửi lặp, server cần xử lý theo operation ID, sequence và quy tắc chuyển trạng thái hợp lệ.

## 12. Đo lường chất lượng trạng thái và khả năng phục hồi

Một giao diện có nhiều trạng thái chưa chắc giúp người dùng hiểu tiến độ. Cần đo xem thông tin có chính xác, cập nhật kịp thời và giúp người dùng tự giải quyết vấn đề hay không.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Minh bạch tiến độ | Tỷ lệ operation có current step và state hợp lệ | Cho biết workflow có cung cấp trạng thái đủ dùng không |
| Độ mới trạng thái | Độ trễ từ event backend đến khi giao diện cập nhật | Phản ánh mức độ kịp thời của thông tin |
| Khả năng khôi phục client | Tỷ lệ người dùng quay lại và tải được operation đang chạy | Đo khả năng phục hồi sau refresh hoặc mất mạng |
| An toàn gửi lặp | Tỷ lệ request lặp được nhận diện và không tạo side effect trùng | Đánh giá idempotency của luồng tự phục vụ |
| Phục hồi workflow | Tỷ lệ operation tiếp tục thành công sau worker restart hoặc lỗi tạm thời | Đánh giá checkpoint và cơ chế recovery |
| Khả năng giải thích lỗi | Tỷ lệ lỗi có mã, nguyên nhân và hành động tiếp theo | Cho biết thông báo lỗi có hỗ trợ xử lý không |
| Giảm nhu cầu hỗ trợ | Số ticket hỏi trạng thái trên mỗi 100 operation | Đánh giá mức độ tự phục vụ về thông tin |
| Chất lượng lịch sử | Tỷ lệ operation có event sequence đầy đủ và không có khoảng trống không giải thích được | Đánh giá tính toàn vẹn của timeline |

Hãy phân tích các chỉ số theo loại operation, môi trường và mức độ quan trọng. Một workflow cấp tài nguyên production có yêu cầu khác với một sandbox ngắn hạn. Cũng cần kết hợp số liệu với phỏng vấn hoặc usability test để hiểu người dùng có thực sự hiểu trạng thái hay chỉ nhìn thấy nhiều thông tin hơn.

## 13. Những sai lầm thường gặp

- **Chỉ hiển thị spinner:** người dùng không biết thao tác đang chạy, chờ hay đã bị treo. Hãy cung cấp trạng thái và bước hiện tại.
- **Phần trăm tiến độ không có cơ sở:** thanh tiến độ tăng đều nhưng không phản ánh công việc thật sẽ làm giảm niềm tin. Chỉ hiển thị phần trăm khi đo được.
- **Đồng nhất timeout với thất bại:** client không nhận response không có nghĩa server chưa tiếp nhận yêu cầu. Hãy tra cứu operation trước khi gửi lại.
- **Gắn operation với tab trình duyệt:** refresh hoặc đóng tab làm mất khả năng theo dõi. Operation cần tồn tại bền vững phía server.
- **Không có lịch sử:** trạng thái hiện tại không giải thích được điều đã xảy ra. Hãy lưu event có thứ tự và mã tham chiếu.
- **Retry toàn bộ workflow một cách mù quáng:** side effect đã tạo có thể bị lặp. Cần checkpoint, idempotency và kiểm tra trạng thái tài nguyên.
- **Hiển thị nút Resume/Cancel ở mọi trạng thái:** không phải mọi bước đều có thể tiếp tục hoặc hủy an toàn. Server phải cung cấp hành động hợp lệ.
- **Báo hủy trước khi dọn dẹp xong:** tài nguyên có thể vẫn tồn tại. Hãy phân biệt cancel requested, cleanup và cancelled.
- **Đưa lỗi nội bộ nguyên văn lên giao diện:** có thể lộ thông tin nhạy cảm và khó hiểu. Hãy ánh xạ sang thông báo an toàn, có mã tham chiếu.
- **Không hỗ trợ bàn giao:** operation chỉ gắn với người tạo khiến nhóm khó tiếp quản. Cần quyền theo team và audit actor.

## 14. Checklist cho giao diện theo dõi operation

Trước khi phát hành một luồng tự phục vụ có thao tác dài, hãy xác nhận:

- [ ] Request, operation và resource có định danh cùng trạng thái riêng.
- [ ] Mô hình trạng thái có ý nghĩa rõ, chuyển trạng thái hợp lệ và trạng thái kết thúc xác định.
- [ ] Giao diện hiển thị bước hiện tại, trạng thái chờ và hành động tiếp theo.
- [ ] Phần trăm tiến độ chỉ xuất hiện khi có dữ liệu đo lường đáng tin cậy.
- [ ] Event history có event ID, sequence, timestamp, actor và nội dung phù hợp.
- [ ] Timeline người dùng không làm lộ audit detail hoặc thông tin nhạy cảm.
- [ ] Operation được lưu bền vững phía server và có thể tải lại sau khi refresh hoặc mất mạng.
- [ ] API có endpoint truy vấn trạng thái và phân trang lịch sử.
- [ ] Polling hoặc streaming hỗ trợ reconnect và đồng bộ lại từ server.
- [ ] Request có cơ chế idempotency để xử lý timeout và gửi lặp.
- [ ] Resume, retry, restart và cancel có ngữ nghĩa cùng điều kiện riêng.
- [ ] Workflow có checkpoint, kiểm tra side effect và quy trình bù trừ khi cần.
- [ ] Hành động nhạy cảm được xác thực quyền và ghi audit.
- [ ] Thông báo lỗi nêu nguyên nhân an toàn, mã tham chiếu và cách tiếp tục.
- [ ] Có chỉ số đo độ mới trạng thái, khả năng khôi phục và tỷ lệ side effect trùng.

Trạng thái tiến độ, lịch sử và khả năng tiếp tục là một phần của hợp đồng giữa IDP với người dùng. Khi operation tồn tại độc lập với trình duyệt, lịch sử phản ánh đúng sự kiện và các hành động phục hồi có ngữ nghĩa rõ, lập trình viên có thể rời đi rồi quay lại mà vẫn hiểu điều gì đã xảy ra. Đội nền tảng cũng có đủ dấu vết để hỗ trợ, điều tra và cải tiến độ tin cậy của quy trình tự phục vụ.
