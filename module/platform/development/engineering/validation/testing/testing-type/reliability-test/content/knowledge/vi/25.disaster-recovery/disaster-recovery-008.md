# Kiểm chứng runbook bằng thao tác có thể tái hiện

Runbook khôi phục thảm họa mô tả các quyết định và thao tác cần thực hiện khi hệ thống mất một vùng, database, cụm dịch vụ hoặc một phần dữ liệu. Một tài liệu có các bước nghe hợp lý chưa đủ để chứng minh đội vận hành có thể khôi phục dịch vụ. Runbook chỉ đáng tin khi một người khác có thể thực hiện theo cùng điều kiện, tạo ra kết quả có thể quan sát, biết lúc nào cần dừng và thu được bằng chứng rằng dữ liệu cùng chức năng đã phục hồi.

Kiểm chứng runbook bằng thao tác có thể tái hiện là thực hiện các bước trong môi trường kiểm soát, với đầu vào, trạng thái ban đầu, phiên bản, quyền hạn và tiêu chí kết thúc đã ghi rõ. Kết quả phải có thể lặp lại bởi người khác hoặc trong lần diễn tập tiếp theo. Nếu một bước phụ thuộc vào kiến thức ngầm, thao tác thủ công không ghi nhận, tên tài nguyên mơ hồ hoặc một lệnh chỉ chạy được trên máy của tác giả, runbook chưa đủ khả năng kiểm chứng.

Bài học này trình bày cách chuyển runbook thành quy trình có thể thực thi và kiểm tra: xác định phạm vi sự cố, tiền điều kiện, thứ tự thao tác, lệnh có thể lặp an toàn, điểm kiểm tra, tiêu chí dừng, xác minh dữ liệu và bằng chứng phục hồi. Nội dung gắn với mục tiêu RTO/RPO, failover, restore, reconciliation và diễn tập định kỳ để phát hiện runbook đã lỗi thời trước khi sự cố thật xảy ra.

## 1. Runbook có thể tái hiện là gì?

Một runbook có thể tái hiện mô tả đủ thông tin để một người có năng lực phù hợp thực hiện cùng một quy trình trong môi trường tương đương và xác nhận kết quả bằng tiêu chí khách quan. Tính tái hiện không có nghĩa mọi lần chạy phải dùng cùng một timestamp hoặc cùng ID tài nguyên. Nó có nghĩa các điều kiện, quyết định và kết quả được xác định rõ, còn biến động được ghi nhận.

Một runbook tốt trả lời:

- Sự cố nào kích hoạt quy trình và phạm vi nào được phép tác động?
- Ai có quyền quyết định bắt đầu, tiếp tục, dừng hoặc rollback?
- Môi trường và tài nguyên nào là mục tiêu?
- Trạng thái ban đầu cần có là gì?
- Mỗi thao tác cần đầu vào, quyền và kết quả mong đợi nào?
- Làm sao biết bước đã hoàn tất, đang chạy hay thất bại?
- Khi nào phải dừng để tránh làm hỏng dữ liệu?
- Làm sao xác minh dịch vụ, dữ liệu và dependency sau khôi phục?
- Bằng chứng nào chứng minh RTO/RPO và tiêu chí nghiệp vụ?

Runbook không nên phụ thuộc vào một người nhớ tên cluster, biết lệnh ẩn hoặc tự đoán bước kế tiếp. Mọi giá trị thay đổi theo môi trường phải được tham số hóa và xác thực trước khi thực thi.

## 2. Phân biệt runbook, playbook và tài liệu kiến trúc

| Loại tài liệu | Mục đích | Nội dung chính |
|---|---|---|
| Runbook | Hướng dẫn thao tác cụ thể cho một tình huống vận hành | Lệnh, tham số, thứ tự, điều kiện, kết quả, rollback |
| Playbook | Điều phối phản ứng theo loại sự cố và vai trò | Phân loại, quyết định, giao tiếp, nhánh xử lý |
| Architecture/design document | Giải thích cấu trúc và lựa chọn kỹ thuật | Thành phần, data flow, trade-off, failure domain |
| Checklist | Xác nhận các điều kiện ngắn gọn | Hạng mục pass/fail, owner và bằng chứng |

Một runbook có thể liên kết đến playbook và tài liệu kiến trúc, nhưng bản thân nó vẫn phải chỉ rõ thao tác cần thực hiện. Không nên thay bước khôi phục bằng câu “làm theo hướng dẫn database” nếu người thực hiện chưa biết tài liệu, phiên bản và mục cần mở.

## 3. Xác định phạm vi và trigger

Trước khi viết lệnh, xác định tình huống mà runbook xử lý. Ví dụ:

- Primary database không còn phục vụ và cần promote replica.
- Một vùng triển khai mất khả năng truy cập.
- Backup cần được restore sang môi trường sạch.
- Một dịch vụ bị mất state tạm và cần dựng lại từ nguồn bền vững.
- Replication lag vượt giới hạn và cần chuyển hướng đọc/ghi.
- Một bản phát hành làm dữ liệu sai và cần khôi phục hoặc chạy reconciliation.

Trigger cần đo được, chẳng hạn health check thất bại liên tục, quorum mất, error budget burn vượt ngưỡng, replication lag vượt giới hạn hoặc người có thẩm quyền xác nhận disaster. Tránh trigger mơ hồ như “database có vẻ chậm”.

Runbook cũng cần nói rõ điều kiện không áp dụng. Ví dụ, quy trình promote replica chỉ phù hợp khi replica đã đạt freshness requirement; nếu dữ liệu replica không đáp ứng RPO, phải dừng và chuyển sang nhánh quyết định có thẩm quyền.

## 4. Đặt mục tiêu RTO, RPO và tiêu chí nghiệp vụ

RTO là thời gian mục tiêu để khôi phục chức năng đã định nghĩa. RPO là mức mất dữ liệu tối đa chấp nhận được, thường biểu diễn bằng khoảng thời gian dữ liệu hoặc điểm khôi phục. Hai mục tiêu này cần gắn với phạm vi nghiệp vụ cụ thể.

| Mục tiêu | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| RTO | Chức năng nào phải hoạt động lại trong bao lâu? | Timestamp bắt đầu sự cố, thời điểm đạt service-restored gate |
| RPO | Có thể mất dữ liệu đến mốc nào? | Backup/replication watermark, transaction ID hoặc log sequence |
| Data integrity | Dữ liệu sau restore có đúng invariant không? | Reconciliation, checksum, constraint và sample kiểm tra |
| SLO | Dịch vụ có đạt chất lượng phục vụ sau khôi phục không? | Success rate, latency, error budget |
| Business recovery | Giao dịch và workflow có tiếp tục đúng không? | Operation status, pending/unknown reconciliation |

Không lấy thời điểm process khởi động làm RTO nếu người dùng vẫn không thể thực hiện chức năng. Không lấy timestamp của backup làm RPO nếu không chứng minh được backup chứa những transaction nào.

Nên tách các mốc: service restored, dữ liệu được xác minh, backlog được drain, redundancy được tái lập và steady state được xác nhận. Runbook cần nói mốc nào là tiêu chí hoàn tất cho từng mục tiêu.

## 5. Cấu trúc chuẩn của một bước runbook

Mỗi bước nên có cùng cấu trúc để người thực hiện và người review dễ kiểm tra:

| Thành phần | Nội dung |
|---|---|
| ID | Mã bước ổn định để tham chiếu trong log và incident report |
| Mục tiêu | Vì sao cần thực hiện bước này |
| Owner | Vai trò chịu trách nhiệm thực hiện hoặc phê duyệt |
| Preconditions | Điều kiện phải đúng trước khi chạy |
| Inputs | Cluster, namespace, backup ID, region, version, deadline |
| Action | Lệnh hoặc thao tác cụ thể |
| Expected result | Trạng thái hoặc output mong đợi |
| Verification | Cách kiểm tra độc lập kết quả |
| Stop condition | Điều kiện phải dừng và escalte |
| Rollback/compensation | Cách quay lại hoặc xử lý nếu bước thất bại |
| Evidence | Log, command output, timestamp, ID hoặc snapshot |

Một bước không có verification thường chỉ chứng minh lệnh đã được gửi, không chứng minh trạng thái mục tiêu đã đạt.

## 6. Tiền điều kiện và kiểm tra đúng mục tiêu

Trước thao tác có thể ảnh hưởng dữ liệu, runbook phải xác nhận:

- Đúng environment, account, project, region và cluster.
- Đúng database, namespace, tenant hoặc resource ID.
- Đúng backup ID, snapshot timestamp và encryption key.
- Đúng phiên bản schema, ứng dụng và công cụ restore.
- Đúng quyền thực hiện và người phê duyệt.
- Đúng trạng thái replication, quorum và replication lag.
- Có đủ dung lượng, network route và quota cho recovery.
- Có nơi lưu evidence và incident ID.

Các bước xác nhận mục tiêu nên hiển thị cả tên dễ đọc và ID bất biến. Không dùng một biến môi trường mặc định có thể trỏ nhầm production hoặc một cluster khác.

### 6.1. Fail closed khi đầu vào không hợp lệ

Nếu thiếu backup ID, không xác định được region hoặc watermark không đáng tin cậy, runbook phải dừng. Không tự chọn backup mới nhất nếu “mới nhất” có thể là bản chưa hoàn tất hoặc thuộc sai hệ thống.

### 6.2. Xác nhận quyền và phê duyệt

Các thao tác như promote replica, đổi routing, restore ghi đè hoặc mở lại traffic cần vai trò và approval rõ ràng. Runbook phải chỉ ra ai được phép phê duyệt và cách ghi nhận quyết định. Không chia sẻ credential trong tài liệu; dùng cơ chế cấp quyền tạm thời theo môi trường.

## 7. Thiết kế thao tác có thể lặp an toàn

Trong diễn tập hoặc khi thao tác bị timeout, người thực hiện có thể không biết lệnh đã hoàn tất hay chưa. Một bước có thể lặp an toàn phải xử lý được trường hợp chạy lại mà không tạo thêm side effect ngoài dự kiến.

Các mẫu hữu ích:

- **Idempotent set:** đặt cấu hình về một giá trị xác định thay vì cộng/trừ tương đối.
- **Create-if-absent:** tạo resource với ID ổn định và kiểm tra resource đã tồn tại.
- **Compare-and-set:** chỉ cập nhật nếu version hiện tại đúng như mong đợi.
- **Operation ID:** gắn một ID cho mỗi thao tác recovery để truy vấn trạng thái.
- **Checkpoint:** ghi nhận bước cuối đã hoàn tất và output xác minh.
- **Reconciliation:** đọc trạng thái thật trước khi quyết định chạy lại.

Không phải thao tác nào cũng idempotent. Promote replica, rotate key, replay message hoặc restore database có thể thay đổi trạng thái theo cách không thể lặp vô điều kiện. Với những thao tác này, runbook cần kiểm tra trạng thái hiện tại và yêu cầu phê duyệt trước khi retry.

## 8. Timeout không chứng minh thao tác thất bại

Một lệnh có thể đã được server nhận và hoàn tất nhưng client mất kết nối trước khi nhận response. Nếu runbook lập tức chạy lại, có thể tạo hai lần promote, hai restore job hoặc hai lần replay.

Quy trình an toàn:

1. Ghi operation ID trước khi gửi lệnh nếu công cụ hỗ trợ.
2. Gửi thao tác với deadline phù hợp.
3. Nếu timeout, truy vấn trạng thái operation bằng ID.
4. Kiểm tra trạng thái tài nguyên thực tế.
5. Chỉ retry khi xác định thao tác chưa được áp dụng hoặc retry được bảo đảm an toàn.
6. Ghi lại attempt, kết quả và quyết định.

Nếu không có operation ID, dùng dấu vết có thể đối chiếu như job ID, audit event, resource version hoặc timestamp từ hệ thống điều khiển. Không coi exit code của client là bằng chứng duy nhất về trạng thái phía server.

## 9. Ví dụ: runbook promote replica

Ví dụ dưới đây minh họa cấu trúc; lệnh thực tế phải được thay bằng công cụ và API đã được kiểm chứng của nền tảng triển khai.

### 9.1. Preconditions

- Primary được xác nhận không còn phục vụ ghi.
- Replica đích có identity và region đúng.
- Replication lag và last-applied sequence được đọc từ nguồn đáng tin cậy.
- Watermark đáp ứng RPO đã phê duyệt.
- Không có một primary khác đang nhận write.
- Người có thẩm quyền phê duyệt failover.

### 9.2. Thao tác

~~~text
recoveryctl replica inspect
  --cluster <cluster-id>
  --target <replica-id>

recoveryctl failover plan
  --cluster <cluster-id>
  --target <replica-id>
  --operation-id <incident-operation-id>

recoveryctl failover execute
  --plan <plan-id>
  --operation-id <incident-operation-id>
~~~

Đây là cú pháp giả định để minh họa; không chạy trực tiếp nếu nền tảng không có CLI tương ứng. Runbook thật phải trỏ đến công cụ được triển khai, phiên bản, schema tham số và output mẫu.

### 9.3. Verification

- Operation ID có trạng thái completed.
- Replica đích trở thành primary theo control plane.
- Chỉ một primary được phép nhận write.
- Endpoint ghi và health check trỏ đến primary mới.
- Read/write smoke test đạt trên dữ liệu kiểm thử.
- Last-applied sequence và transaction reconciliation đáp ứng RPO.
- Audit log ghi nhận actor, target, thời điểm và approval.

### 9.4. Stop conditions

Dừng nếu replica không đạt watermark, control plane báo hai primary, write smoke test không nhất quán hoặc routing không thể xác nhận. Không tiếp tục mở traffic chỉ vì promote command trả success.

## 10. Ví dụ: runbook restore backup vào môi trường sạch

Restore cần xác định rõ backup, điểm khôi phục và cách tránh ghi đè nhầm dữ liệu.

### 10.1. Chuẩn bị

1. Tạo môi trường đích cô lập với ID riêng.
2. Kiểm tra dung lượng, phiên bản database và encryption key.
3. Xác minh backup hoàn tất và checksum hợp lệ.
4. Ghi backup timestamp, log sequence và transaction watermark.
5. Xác định target schema và migration compatibility.
6. Xác nhận không có workload production trỏ vào môi trường đích.

### 10.2. Thực hiện

~~~text
restorectl inspect-backup
  --backup-id <backup-id>

restorectl plan
  --backup-id <backup-id>
  --target <isolated-target-id>
  --point-in-time <recovery-timestamp>

restorectl execute
  --plan-id <plan-id>
  --operation-id <incident-operation-id>
~~~

Các lệnh là ví dụ khái niệm. Runbook thật phải dùng đúng cú pháp công cụ, không để người thực hiện tự đoán tham số.

### 10.3. Xác minh sau restore

- Database mở được và schema đúng phiên bản.
- Checksum hoặc integrity check không báo lỗi.
- Số bản ghi và aggregate quan trọng phù hợp với watermark.
- Các invariant nghiệp vụ đạt.
- Transaction nằm trong khoảng RPO được đối soát.
- Ứng dụng smoke test qua đường đọc/ghi được cô lập.
- Backup và log được bảo toàn để phục vụ điều tra.

Restore thành công ở tầng storage chưa chứng minh ứng dụng có thể sử dụng dữ liệu. Cần kiểm tra từ đường truy cập của ứng dụng và đối soát nghiệp vụ.

## 11. Kiểm chứng bằng thao tác thật trong môi trường an toàn

Một runbook cần được chạy trong môi trường đủ giống production về kiến trúc, phiên bản, quyền, kích thước dữ liệu và dependency. Không nhất thiết sao chép toàn bộ dữ liệu thật; có thể dùng dữ liệu tổng hợp nhưng phải giữ các đặc tính ảnh hưởng đến thời gian và tính đúng.

Các cấp độ kiểm chứng:

1. **Static review:** kiểm tra logic, thứ tự, tham số, quyền và nhánh lỗi.
2. **Dry run/plan:** công cụ tính toán hành động nhưng chưa thay đổi trạng thái.
3. **Component drill:** kiểm tra từng thao tác trong môi trường cô lập.
4. **End-to-end exercise:** chạy toàn bộ quy trình từ trigger đến verification.
5. **Timed exercise:** đo thời gian và đối chiếu RTO/RPO.
6. **Repeatability exercise:** giao cho người khác hoặc chạy lại với cùng điều kiện.

Dry run không thay thế end-to-end exercise. Nó chỉ chứng minh công cụ có thể tạo kế hoạch, không chứng minh mọi bước thực tế hoàn tất hoặc dữ liệu sau restore đúng.

## 12. Kiểm soát rủi ro khi diễn tập

Trước khi chạy:

- Xác định blast radius và môi trường được phép tác động.
- Dùng account và resource ID riêng cho drill.
- Thiết lập giới hạn tải và ngưỡng dừng.
- Xác nhận rollback hoặc compensation.
- Thông báo cho người tham gia theo quy trình nội bộ.
- Có người điều phối và người quan sát độc lập.
- Bảo đảm không có traffic production bị chuyển nhầm.
- Có phương án kết thúc an toàn nếu drill mất điều khiển.

Với chaos hoặc fault injection, chỉ tạo lỗi trong phạm vi đã được phê duyệt. Bắt đầu ở môi trường staging hoặc một phần nhỏ có thể cô lập; tăng phạm vi sau khi các bước và guardrail đã được xác minh.

### 12.1. Stop-the-line

Runbook phải chỉ ra điều kiện dừng ngay, chẳng hạn:

- Mục tiêu tài nguyên không đúng.
- Backup hoặc watermark không hợp lệ.
- Xuất hiện hai primary hoặc split-brain.
- Dữ liệu có dấu hiệu mất hoặc lùi version ngoài giới hạn.
- Error rate/latency vượt ngưỡng dừng.
- Không thể xác định trạng thái của thao tác có side effect.
- Mất telemetry cần thiết để đánh giá an toàn.

Người thực hiện không nên tự ý bỏ qua stop condition để hoàn thành drill.

## 13. Bằng chứng và audit trail

Mỗi lần chạy runbook cần một execution record có thể truy vết:

- Runbook ID và version/commit.
- Incident hoặc experiment ID.
- Người thực hiện, reviewer và approver.
- Environment, region, cluster và resource ID.
- Phiên bản ứng dụng, schema và công cụ.
- Input đã dùng, có che thông tin nhạy cảm.
- Thời điểm bắt đầu/kết thúc từng bước.
- Operation ID, job ID và command result.
- Verification output và metric liên quan.
- Stop/rollback decision và lý do.
- Kết quả RTO/RPO, reconciliation và SLO.

Không lưu credential, token, private key hoặc dữ liệu cá nhân không cần thiết vào runbook hay execution record. Ghi tham chiếu đến secret manager và danh tính cấp quyền, không ghi giá trị bí mật.

### 13.1. Bằng chứng phải chứng minh trạng thái

Ví dụ:

- “Lệnh promote đã chạy” chỉ chứng minh client gửi lệnh.
- “Control plane xác nhận primary mới và không có primary thứ hai” chứng minh trạng thái vai trò.
- “Read/write smoke test và reconciliation đạt” bổ sung bằng chứng ứng dụng và dữ liệu.

Mỗi tiêu chí hoàn tất cần có nguồn quan sát đáng tin cậy. Screenshot có thể hỗ trợ, nhưng nên giữ output có timestamp, ID và truy vấn có thể lặp lại.

## 14. Đo thời gian thực hiện runbook

Đo từng bước thay vì chỉ đo tổng thời gian:

| Mốc | Ý nghĩa |
|---|---|
| T0 | Sự cố hoặc drill được kích hoạt |
| T_detect | Trigger được xác nhận |
| T_decide | Quyết định chạy runbook được phê duyệt |
| T_action | Thao tác khôi phục đầu tiên bắt đầu |
| T_service | Chức năng mục tiêu phục vụ trở lại |
| T_data | Dữ liệu được xác minh theo invariant |
| T_backlog | Backlog quan trọng được xử lý hoặc về ngưỡng |
| T_steady | SLI/SLO và resource giữ ổn định trong cửa sổ |

Tổng thời gian có thể chia thành phát hiện, quyết định, thao tác, chờ hệ thống và xác minh. Nếu runbook đạt RTO chỉ khi bỏ qua approval hoặc reconciliation, kết quả không đại diện cho quy trình thực tế.

RPO cần được tính từ transaction watermark hoặc điểm dữ liệu khôi phục, không suy ra từ thời gian chạy lệnh. Ghi rõ khoảng dữ liệu bị thiếu hoặc chưa xác định và cách đối soát.

## 15. Kiểm tra tính tái hiện giữa người thực hiện

Một cách kiểm chứng hữu ích là để người chưa viết runbook thực hiện theo tài liệu trong môi trường drill. Người viết chỉ quan sát và ghi lại điểm người thực hiện phải hỏi thêm hoặc tự suy luận.

Đánh giá:

- Có thể xác định đúng tài nguyên từ tài liệu không?
- Có biết lệnh nào chỉ inspect và lệnh nào thay đổi trạng thái không?
- Có hiểu output mong đợi và cách kiểm tra không?
- Có nhận ra stop condition không?
- Có biết xử lý timeout/unknown operation không?
- Có thể hoàn tất mà không cần kiến thức ngầm từ tác giả không?
- Có thu được evidence đủ để reviewer xác nhận không?

Nếu hai người làm cùng một quy trình nhưng chọn target, backup hoặc thứ tự khác nhau, runbook cần làm rõ tham số và decision gate. Không xem việc người thực hiện “đã biết cách làm” là bằng chứng runbook đầy đủ.

## 16. Kiểm soát thay đổi và độ lỗi thời

Runbook có thể lỗi thời sau khi thay đổi topology, tên resource, API, quyền, schema, backup policy hoặc phiên bản công cụ. Cần gắn runbook với:

- Owner chịu trách nhiệm nội dung.
- Version hoặc commit.
- Ngày kiểm chứng gần nhất.
- Phiên bản hệ thống đã dùng để kiểm chứng.
- Dependency và tài liệu liên quan.
- Chu kỳ review hoặc trigger review theo thay đổi.
- Trạng thái pass/fail và action item của lần drill gần nhất.

Khi deployment thay đổi đường failover hoặc backup format, runbook liên quan cần được đánh giá lại. Không chờ đến lịch review nếu thay đổi đã làm mất tiền điều kiện hoặc lệnh trong tài liệu.

### 16.1. Tránh cấu hình trùng lặp

Giá trị như region, cluster name, bucket, retention hoặc endpoint không nên được copy thủ công ở nhiều nơi nếu có nguồn cấu hình có thẩm quyền. Dùng tham số hoặc inventory đã kiểm soát, nhưng luôn in ra target đã resolve để người thực hiện xác nhận trước thao tác.

### 16.2. Quản lý secret và quyền

Hướng dẫn phải nêu tên role hoặc permission cần thiết, thời hạn cấp quyền và nơi lấy credential. Secret không được nhúng vào command mẫu, shell history hoặc log. Kiểm chứng runbook cũng phải xác minh quyền tối thiểu đủ để thực hiện và audit được actor.

## 17. Kịch bản kiểm thử runbook

| Kịch bản | Cách thực hiện | Điều cần xác minh |
|---|---|---|
| Backup restore | Restore backup vào target cô lập | Chọn đúng backup, integrity và RPO |
| Replica failover | Promote replica đã kiểm tra watermark | Không split-brain, write path đúng |
| Command timeout | Làm mất response sau khi server nhận thao tác | Truy vấn operation trước khi retry |
| Partial failure | Làm một bước giữa quy trình thất bại | Stop condition và compensation hoạt động |
| Wrong target input | Cố ý truyền resource ID không khớp | Runbook fail closed trước side effect |
| Permission failure | Thu hồi một quyền cần thiết | Lỗi rõ, không để trạng thái nửa hoàn tất |
| Stale runbook | Dùng môi trường có version khác | Phát hiện mismatch và dừng |
| Missing telemetry | Làm mất một nguồn metric quan trọng | Không xác nhận recovery khi thiếu bằng chứng |
| Operator handoff | Người thứ hai tiếp tục từ checkpoint | Trạng thái và bước tiếp theo rõ ràng |
| Repeat execution | Chạy lại cùng drill hoặc operation ID | Không tạo duplicate side effect |
| RPO boundary | Khôi phục từ watermark gần giới hạn | Transaction mất/giữ được đối soát |
| RTO timing | Đo từ trigger đến các gate phục hồi | Không dùng process-start làm mốc hoàn tất |

## 18. Ví dụ: checklist xác minh runbook restore

Một checklist có thể gồm:

### Trước khi restore

- [ ] Runbook ID/version và incident ID được ghi.
- [ ] Target environment và resource ID được xác nhận.
- [ ] Backup ID, timestamp, checksum và encryption key hợp lệ.
- [ ] Phiên bản database/schema tương thích.
- [ ] Dung lượng và quyền đã được kiểm tra.
- [ ] Không có traffic production trỏ vào target cô lập.

### Sau khi restore

- [ ] Restore operation hoàn tất và có job ID.
- [ ] Database mở được và integrity check đạt.
- [ ] Schema/migration ở trạng thái dự kiến.
- [ ] Watermark xác định được RPO thực tế.
- [ ] Invariant nghiệp vụ được đối soát.
- [ ] Smoke test ứng dụng đạt.
- [ ] Evidence có timestamp và người xác nhận.
- [ ] Target được giữ cô lập cho đến khi có quyết định chuyển traffic.

Checklist không thay thế chi tiết thao tác. Nó giúp reviewer xác nhận các điều kiện trọng yếu đã được kiểm tra.

## 19. Tiêu chí đạt

Một runbook có thể được xem là đã kiểm chứng kỹ thuật khi:

- Trigger, phạm vi, owner và quyền được xác định.
- Tiền điều kiện xác nhận đúng environment và resource.
- Mỗi bước có action, expected result, verification và stop condition.
- Thao tác có thể lặp an toàn hoặc có quy trình kiểm tra trước khi retry.
- Timeout/unknown outcome được xử lý bằng operation status hoặc reconciliation.
- Restore/failover được xác minh ở control plane, application và business data.
- RTO/RPO được đo theo mốc và watermark đã định nghĩa.
- Evidence có thể truy vết và tái lập.
- Người khác có thể thực hiện mà không phụ thuộc kiến thức ngầm.
- Các nhánh lỗi, partial failure và rollback/compensation đã được diễn tập.
- Version và owner của runbook được duy trì.

Nếu một bước chỉ được đánh dấu pass vì command exit code bằng 0 nhưng không có kiểm tra trạng thái, runbook chưa đạt tiêu chí verification. Nếu môi trường drill không tương đương production ở một yếu tố quan trọng, phải ghi giới hạn thay vì khẳng định đã chứng minh khả năng phục hồi production.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ mô tả ý định, không có lệnh hoặc thao tác | Người thực hiện phải tự suy luận | Ghi action và input cụ thể |
| Dùng target mặc định | Tác động nhầm cluster/region | Xác nhận ID và fail closed |
| Chỉ kiểm tra command exit code | Không biết trạng thái server thực tế | Verify qua control plane và ứng dụng |
| Retry ngay sau timeout | Có thể chạy side effect hai lần | Query operation status trước |
| Không ghi stop condition | Người thực hiện tiếp tục trong trạng thái không an toàn | Định nghĩa điểm dừng và escalation |
| Dùng backup mới nhất mà không inspect | Chọn nhầm bản chưa hoàn tất hoặc không đúng | Kiểm tra ID, checksum và watermark |
| Đo RTO đến lúc process start | Báo cáo phục hồi sớm hơn thực tế | Đo đến service/data/steady-state gate |
| Không đối soát dữ liệu | Dịch vụ chạy nhưng nghiệp vụ sai | Kiểm tra invariant và transaction |
| Chỉ tác giả chạy drill | Kiến thức ngầm không bị phát hiện | Đổi người thực hiện |
| Không version hóa runbook | Hướng dẫn cũ tiếp tục được dùng | Owner, version và review trigger |
| Ghi secret vào tài liệu | Rò rỉ credential và khó audit | Dùng secret manager và role tạm |
| Không lưu execution evidence | Không thể chứng minh hoặc cải tiến | Lưu timestamp, IDs, output và kết quả |

## 21. Checklist trước khi kết luận

- [ ] Runbook có ID, owner, version và phạm vi sự cố rõ.
- [ ] Trigger và điều kiện không áp dụng được định nghĩa.
- [ ] SERVICE/region/cluster/resource/backup được xác nhận bằng ID.
- [ ] Tiền điều kiện, quyền và approval được ghi rõ.
- [ ] Mỗi bước có mục tiêu, input, action và expected result.
- [ ] Mỗi bước có verification độc lập và stop condition.
- [ ] Thao tác có idempotency hoặc quy trình kiểm tra trước khi retry.
- [ ] Timeout không bị coi mặc định là thất bại.
- [ ] Có rollback/compensation hoặc quyết định dừng rõ.
- [ ] Restore/failover được kiểm tra cả control plane, application và data.
- [ ] Invariant nghiệp vụ và transaction reconciliation đạt.
- [ ] RTO/RPO được tính theo mốc và watermark có bằng chứng.
- [ ] Người khác đã thực hiện hoặc review theo runbook.
- [ ] Có kịch bản partial failure, wrong target và missing telemetry.
- [ ] Evidence được lưu an toàn, không chứa secret.
- [ ] Runbook được version hóa và có trigger kiểm tra lại khi hệ thống thay đổi.

Runbook chỉ đáng tin khi thao tác được mô tả đủ rõ để thực hiện lại, kết quả được kiểm tra độc lập và các nhánh lỗi có điểm dừng an toàn. Kiểm chứng bằng diễn tập có kiểm soát giúp phát hiện tham số thiếu, kiến thức ngầm, lệnh lỗi thời và khoảng trống trong xác minh dữ liệu. Khi từng bước gắn với operation ID, timestamp, expected result, stop condition và evidence, đội vận hành có thể lặp lại quy trình, đo RTO/RPO thực tế và cải thiện khả năng khôi phục dựa trên dữ liệu thay vì phỏng đoán.
