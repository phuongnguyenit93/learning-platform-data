# Quản lý tắt cảnh báo tạm thời có thời hạn và lý do

Trong một đợt bảo trì database, nhóm có thể dự đoán một số cảnh báo latency hoặc connection pool sẽ xuất hiện. Nếu để các cảnh báo này gửi page liên tục dù đã có kế hoạch bảo trì được phê duyệt, người trực dễ bị alert fatigue và có thể bỏ lỡ cảnh báo thật. Tuy nhiên, nếu tắt rule hoặc mute cả service mà không có thời hạn, một lỗi ngoài dự kiến có thể xảy ra trong lúc bảo trì nhưng không ai nhận được thông báo.

**Silence (tạm im lặng cảnh báo)** là một quy tắc tạm thời ngăn việc gửi notification cho các alert khớp với điều kiện đã chọn trong một khoảng thời gian. Trong nhiều nền tảng, alert vẫn được đánh giá và vẫn hiển thị ở trạng thái firing; silence chỉ suppress notification. Hành vi cụ thể cần được xác minh theo alerting platform đang dùng.

Tắt cảnh báo tạm thời cần có phạm vi hẹp, lý do rõ, người chịu trách nhiệm, thời điểm bắt đầu và thời điểm tự hết hạn. Khi hết hạn, notification cho alert còn firing có thể được gửi lại theo group interval, repeat interval và routing policy của nền tảng. Vì vậy, silence là một biện pháp điều phối notification trong một khoảng thời gian có kiểm soát, không phải cách xử lý nguyên nhân gốc hoặc thay thế việc sửa alert rule.

## 1. Phân biệt silence, mute, inhibit và disable rule

Các nền tảng monitoring dùng thuật ngữ khác nhau. Cần thống nhất cách hiểu trong runbook để người trực biết thao tác nào đang thay đổi.

| Cơ chế | Hành vi thường gặp | Trường hợp sử dụng |
|---|---|---|
| Silence | Suppress notification cho alert khớp matcher trong một khoảng thời gian cụ thể | Bảo trì đã lên lịch hoặc điều tra có kiểm soát |
| Mute timing / notification policy | Không gửi notification trong khung thời gian theo lịch | Lịch bảo trì định kỳ hoặc ngoài giờ theo chính sách |
| Inhibition | Suppress alert phụ khi một alert khác đang firing và thỏa điều kiện quan hệ | Không gửi cảnh báo symptom khi đã có cảnh báo nguyên nhân cấp cao |
| Disable alert rule | Ngừng đánh giá hoặc phát sinh alert từ rule | Thay đổi rule có kiểm soát, thường cần quy trình riêng |
| Resolve / close alert | Đánh dấu alert đã hết điều kiện hoặc được đóng theo workflow | Chỉ khi trạng thái sự cố thực sự đã thay đổi hoặc quy trình cho phép |

Silence thường phù hợp cho một ngoại lệ ngắn, có scope và expiry. Mute timing phù hợp với lịch lặp lại đã được phê duyệt. Inhibition biểu diễn quan hệ giữa alert nguyên nhân và alert triệu chứng. Disable rule có thể làm mất khả năng phát hiện và cần được kiểm soát nghiêm ngặt hơn.

Không dùng silence để giả vờ rằng alert đã resolve. Nếu điều kiện alert vẫn đúng, trạng thái firing cần tiếp tục nhìn thấy trên dashboard và có thể được dùng trong điều tra.

## 2. Vì sao silence phải có thời hạn

Silence không có expiry rõ ràng dễ trở thành cấu hình bị bỏ quên. Người tạo có thể chuyển nhóm, change ticket có thể đóng, maintenance có thể kết thúc nhưng notification vẫn bị suppress.

Mọi silence cần có:

- Thời điểm bắt đầu (starts at).
- Thời điểm kết thúc (ends at).
- Thời lượng hoặc TTL được hệ thống tính từ hai mốc này.
- Người tạo và owner chịu trách nhiệm.
- Lý do cụ thể.
- Phạm vi alert được áp dụng.
- Ticket, change hoặc incident liên quan nếu có.
- Người phê duyệt theo mức rủi ro.

Expiry phải được hệ thống thực thi tự động. Không dựa vào lời nhắc trong lịch hoặc việc người tạo nhớ quay lại xóa silence. Khi hết hạn, nền tảng phải loại bỏ trạng thái suppress theo semantics của nó và tiếp tục notification nếu alert vẫn firing.

Không nên tạo silence vô thời hạn rồi dự định xóa thủ công. Nếu cần một chính sách im lặng dài hạn, hãy sửa alert rule, routing hoặc inhibition rule theo quy trình quản lý cấu hình, có review và bằng chứng kiểm thử.

### Chọn TTL theo công việc

TTL cần đủ cho công việc dự kiến nhưng không dài hơn mức cần thiết. Ví dụ tham khảo:

| Tình huống | TTL tham khảo | Điều kiện |
|---|---:|---|
| Restart một instance | 15–30 phút | Chỉ silence alert gắn với instance đó |
| Deploy theo từng nhóm | 30–60 phút | Theo dõi canary và giữ alert ngoài phạm vi |
| Bảo trì database đã lên lịch | 1–2 giờ | Có change window, owner và kiểm tra sau bảo trì |
| Diễn tập DR | Theo thời lượng diễn tập đã duyệt | Có incident commander/exercise lead và monitor độc lập |
| Điều tra false positive | 15–30 phút | Có người theo dõi, ticket sửa rule và thời hạn review |

Các khoảng thời gian chỉ là ví dụ. Tổ chức cần đặt maximum TTL theo loại alert và mức độ nghiêm trọng. Alert liên quan tới an toàn dữ liệu, security incident hoặc mất dịch vụ diện rộng có thể bị cấm silence hoặc cần cấp phê duyệt cao hơn.

Nếu công việc kéo dài, owner phải đánh giá lại trạng thái và tạo gia hạn có lý do trước khi hết hạn. Gia hạn cần có thời điểm kết thúc mới, người chịu trách nhiệm và bằng chứng công việc vẫn đang diễn ra; không tự động kéo dài vô hạn.

## 3. Xác định scope hẹp và chính xác

Scope xác định alert nào bị suppress. Scope càng rộng, càng nhiều tín hiệu có thể bị che khuất.

Matcher thường dựa trên label như:

- alertname.
- service hoặc job.
- environment.
- region hoặc cluster.
- namespace, workload hoặc instance.
- severity hoặc alert class.
- dependency.

Ví dụ, nếu bảo trì một node database trong production, silence nên giới hạn đúng alert liên quan tới node hoặc workload đó. Không nên silence tất cả alert có severity=critical trong toàn bộ production.

### Nguyên tắc viết matcher

1. Ưu tiên matcher chính xác theo alertname và resource identity.
2. Thêm environment/region để không ảnh hưởng staging hoặc vùng khác.
3. Chỉ dùng regex khi label có quy ước rõ và đã kiểm tra tập kết quả.
4. Tránh matcher quá rộng như service=~".*" hoặc severity!="critical" nếu không có lý do được phê duyệt.
5. Kiểm tra alert thực tế nào đang khớp trước khi lưu.
6. Ghi lại scope dự kiến và scope thực tế trong change record.

Matcher trên label không tồn tại hoặc label bị đổi tên có thể khiến silence không khớp alert dự kiến. Ngược lại, matcher regex rộng có thể khớp nhiều alert ngoài dự kiến.

### Kiểm tra tác động trước khi tạo

Trước khi lưu silence, hãy xem trước danh sách alert đang firing hoặc alert có thể khớp. Nếu nền tảng không hỗ trợ preview, dùng query hoặc dashboard để xác minh matcher và ghi lại kết quả.

Không tạo silence rộng chỉ để giảm số notification. Nếu có alert khác cùng service nhưng không liên quan tới bảo trì, alert đó vẫn cần gửi tới người trực.

## 4. Lý do phải mô tả được rủi ro và công việc

Reason/comment không nên chỉ ghi “maintenance”, “noise” hoặc “temporary”. Người trực tiếp nhận ca sau cần hiểu vì sao notification bị suppress và khi nào điều kiện đó kết thúc.

Một lý do tốt trả lời:

- Đang thực hiện công việc gì?
- Vì sao công việc có thể tạo ra alert?
- Alert nào được dự kiến xuất hiện?
- Change/incident/ticket nào phê duyệt hoạt động?
- Ai là owner và liên hệ ở đâu?
- Khi nào công việc kết thúc?
- Điều kiện nào yêu cầu hủy silence sớm?

Ví dụ:

~~~text
CHG-4821: bảo trì primary database tại ap-southeast-1.
Dự kiến restart node db-primary-2 trong 20 phút.
Silence chỉ áp dụng alert DatabaseNodeRestarting và ReplicaLag
cho instance db-primary-2 trong production.
Owner: database-oncall; kiểm tra replica health sau restart.
Kết thúc trước 2026-12-01T11:30:00Z hoặc hủy sớm nếu failover
không hoàn tất theo runbook.
~~~

Không đưa secret, token, thông tin cá nhân hoặc payload nhạy cảm vào comment. Dùng ticket reference và mã tài nguyên đã được phép chia sẻ.

## 5. Metadata và ownership của một silence

Một bản ghi silence nên đủ thông tin để truy vết và bàn giao:

| Field | Ý nghĩa |
|---|---|
| silence_id | Định danh duy nhất do nền tảng cấp |
| matchers | Điều kiện xác định alert bị suppress |
| starts_at | Thời điểm bắt đầu |
| ends_at | Thời điểm tự hết hạn |
| created_by | Tài khoản hoặc service tạo |
| owner | Người/nhóm chịu trách nhiệm theo dõi |
| approver | Người phê duyệt nếu policy yêu cầu |
| reason/comment | Lý do và công việc liên quan |
| ticket_ref | Change, incident hoặc task ID |
| created_at | Thời điểm tạo record |
| status | Pending, active, expired, cancelled hoặc trạng thái tương đương |

Người tạo và owner có thể khác nhau. Ví dụ automation tạo silence theo change window, nhưng database on-call vẫn là owner theo dõi. Không để silence do bot tạo mà không có team hoặc rotation chịu trách nhiệm.

Nếu owner thay đổi ca hoặc bàn giao, cần chuyển trách nhiệm rõ ràng. Không chỉ cập nhật comment mà không có xác nhận người nhận.

## 6. Ví dụ record silence có TTL

Một record minh họa theo dạng trung lập nền tảng:

~~~yaml
silence:
  ticket_ref: CHG-4821
  created_by: change-automation
  owner: database-oncall
  approver: release-manager
  starts_at: "2026-12-01T10:00:00Z"
  ends_at: "2026-12-01T11:30:00Z"
  reason: "Restart database node theo maintenance window"
  matchers:
    - name: alertname
      operator: equals
      value: DatabaseNodeRestarting
    - name: environment
      operator: equals
      value: production
    - name: instance
      operator: equals
      value: db-primary-2
  review_before_expiry: true
~~~

Đây là cấu trúc minh họa, không phải schema cấu hình có thể nạp trực tiếp vào mọi alerting platform. Tên field, operator và cách biểu diễn thời gian cần ánh xạ theo API của công cụ đang sử dụng.

Hai mốc thời gian cần được lưu rõ timezone, ưu tiên UTC. Nếu công cụ nhận local time, cần xác nhận timezone và daylight saving behavior để tránh silence kết thúc sớm hoặc muộn.

## 7. Quy trình tạo silence an toàn

Một quy trình thông thường:

1. Xác định alert dự kiến xuất hiện và nguyên nhân công việc.
2. Kiểm tra change/incident ticket và thời gian được phê duyệt.
3. Chọn matcher hẹp theo alertname, service, environment và resource.
4. Preview các alert bị ảnh hưởng.
5. Xác định TTL và maximum duration theo policy.
6. Ghi reason, owner, approver và ticket reference.
7. Tạo silence và lưu silence ID.
8. Kiểm tra trạng thái active, thời gian hết hạn và tập alert khớp.
9. Thông báo tới observer/on-call liên quan.
10. Theo dõi công việc và các tín hiệu không nằm trong silence.
11. Hủy sớm khi công việc kết thúc hoặc điều kiện an toàn thay đổi.
12. Xác nhận expiry/cancel và lưu kết quả vào change record.

Không nên tạo silence trước quá xa so với thời điểm bắt đầu. Nếu tạo trước, đặt starts_at đúng maintenance window để tránh suppress cảnh báo trong thời gian bình thường.

## 8. Quy trình review, gia hạn và kết thúc

Silence có vòng đời. Owner cần xem xét nó như một thay đổi production đang có hiệu lực.

### Trước khi hết hạn

Hệ thống nên cảnh báo owner trước khi expiry, ví dụ trước 15 phút hoặc theo policy. Owner kiểm tra:

- Công việc đã hoàn tất chưa?
- Alert có còn firing không?
- Có lỗi mới nào xuất hiện ngoài phạm vi dự kiến không?
- Có cần gia hạn hay nên để notification trở lại?
- Người trực hiện tại có biết silence đang active không?

Nếu cần gia hạn, phải ghi lý do mới và thời điểm kết thúc mới. Gia hạn không nên được thực hiện chỉ để tránh notification quay lại mà không đánh giá nguyên nhân.

### Kết thúc sớm

Khi maintenance hoặc điều tra hoàn tất, hủy silence sớm để notification hoạt động lại. Sau đó kiểm tra dashboard và alert state. Nếu alert vẫn firing, xác minh đây là tình trạng còn tồn tại hay trạng thái cũ đang được resolve theo chu kỳ đánh giá.

### Sau khi hết hạn

Expiry tự động không thay thế xác minh. Owner cần kiểm tra:

- Silence đã chuyển sang expired hoặc không còn active.
- Alert đang firing có thể phát notification theo routing policy.
- Không có silence khác chồng lấp cùng matcher.
- Ticket/change record ghi nhận kết quả.
- Nếu alert là false positive, đã có action item sửa rule thay vì tạo silence lặp lại.

## 9. Trạng thái alert và notification sau khi silence hết hạn

Silence thường không làm alert chuyển sang resolved. Nếu điều kiện alert vẫn đúng khi silence hết hạn, nền tảng có thể gửi notification theo chu kỳ gửi nhóm, repeat interval hoặc trạng thái notification hiện tại.

Vì thế:

- Không dùng việc silence hết hạn như bằng chứng alert đã được xử lý.
- Không giả định notification sẽ được gửi ngay đúng giây expiry.
- Kiểm tra cấu hình group wait, group interval, repeat interval và notification policy.
- Nếu cần bảo đảm người trực nhận cảnh báo sau expiry, xác minh bằng test hoặc cơ chế notification phù hợp.
- Nếu alert đã resolved trong lúc silence active, không nên tạo notification giả chỉ để báo hết silence.

Runbook cần mô tả hành vi thực tế của nền tảng và cách xác minh notification được khôi phục.

## 10. Silence trong maintenance window

Maintenance window nên được tạo từ change record đã được duyệt. Phạm vi và thời gian phải trùng với công việc thực tế.

Trước khi mở window:

- Liệt kê alert dự kiến bị ảnh hưởng.
- Liệt kê alert không được suppress.
- Xác nhận owner, approver và observer.
- Kiểm tra monitoring độc lập vẫn hoạt động.
- Xác định điều kiện abort hoặc rollback maintenance.
- Đặt starts_at và ends_at theo UTC.
- Thông báo tới on-call và nhóm phụ thuộc.

Trong window:

- Theo dõi health check, synthetic transaction và business metric không bị suppress.
- Quan sát dependency và resource ngoài phạm vi.
- Hủy silence nếu phát hiện tác động vượt dự kiến.
- Ghi nhận tiến độ và thay đổi thời gian.

Sau window:

- Hủy silence còn dư.
- Xác nhận mọi alert quan trọng được route bình thường.
- Kiểm tra trạng thái service và replica.
- Cập nhật change record và action item.

Không nên silence toàn bộ alert của service trong một maintenance window nếu chỉ một thành phần bị ảnh hưởng. Cần giữ các tín hiệu độc lập để phát hiện sự cố ngoài kế hoạch.

## 11. Silence trong incident response

Trong incident, notification storm có thể làm quá tải người xử lý. Tuy nhiên, suppress alert không được che mất thông tin về phạm vi và diễn biến incident.

Nếu cần silence:

- Incident Commander hoặc người được ủy quyền xác định mục tiêu.
- Chỉ suppress alert trùng lặp hoặc symptom đã được bao phủ bởi incident chính.
- Giữ alert có thể chỉ ra tác động mới, mở rộng phạm vi hoặc thất bại của biện pháp giảm thiểu.
- Đặt TTL ngắn và review thường xuyên.
- Gắn incident ID, owner và điều kiện hủy.
- Ghi rõ trong incident timeline.

Không silence alert chỉ vì đội ngũ đang bận hoặc không muốn nhận page. Nếu alert báo tác động chưa được xử lý, cần giữ notification tới tuyến có trách nhiệm hoặc điều chỉnh routing theo incident command.

### Phân biệt silence với inhibition

Nếu một alert cấp cao như DatabaseUnavailable đã firing và các alert ConnectionPoolExhausted, QueryTimeout là triệu chứng có quan hệ đã biết, inhibition rule có thể suppress symptom trong lúc nguyên nhân chính tồn tại. Quan hệ này cần được thiết kế và kiểm thử trước.

Silence là ngoại lệ thủ công hoặc tự động có thời hạn. Không biến một sự cố lặp lại thành silence dài hạn nếu vấn đề thực chất là alert dependency cần inhibition hoặc rule tuning.

## 12. Giới hạn quyền và phê duyệt

Không phải ai có quyền xem alert cũng nên có quyền tạo silence rộng hoặc dài hạn.

Một policy có thể quy định:

- On-call được tạo silence ngắn cho resource cụ thể trong giới hạn TTL.
- Release Owner được tạo silence gắn với change đã duyệt trong rollout.
- Silence critical hoặc security alert cần approver riêng.
- Silence nhiều service, toàn region hoặc toàn environment cần phê duyệt cao hơn.
- Silence vượt maximum TTL phải qua review và có lý do bổ sung.
- Chỉ nhóm/platform owner được thay đổi mute timing, inhibition hoặc alert rule dùng chung.

Quyền tạo, gia hạn, hủy và thay đổi matcher cần được audit. Nếu automation có quyền tạo silence, service account phải có scope tối thiểu và giới hạn TTL tương đương người dùng.

Không dùng shared account không truy vết được. Record cần xác định actor thực hiện và automation identity nếu có.

## 13. Tự động hóa silence theo change window

Automation có thể tạo silence khi change được phê duyệt và tự hủy khi kết thúc. Điều này giảm thao tác thủ công nhưng cần kiểm soát dữ liệu đầu vào.

Một workflow an toàn:

1. Nhận change ID, service, resource, start/end time và approved status.
2. Kiểm tra change thuộc đúng environment và có owner.
3. Ánh xạ change scope sang matcher được cho phép.
4. Kiểm tra TTL không vượt maximum policy.
5. Tạo silence bằng service account giới hạn quyền.
6. Lưu silence ID vào change record.
7. Gửi thông báo tới owner và on-call.
8. Cảnh báo trước expiry.
9. Hủy silence khi change hoàn tất hoặc đến expiry.
10. Ghi kết quả tạo/hủy và lỗi automation vào audit log.

Automation phải fail closed khi thiếu owner, scope không rõ hoặc TTL không hợp lệ: không tạo silence rộng theo mặc định. Nếu API alerting không khả dụng, change workflow cần báo lỗi và dùng quy trình dự phòng đã được phê duyệt.

Không tự động silence dựa trên việc một deployment bắt đầu mà không có change context, vì rollout lỗi cũng có thể là lúc cần alert nhất.

## 14. Phát hiện silence quá rộng hoặc bị bỏ quên

Nên có dashboard hoặc báo cáo quản trị silence:

- Số silence đang active.
- Silence sắp hết hạn.
- Silence đã quá maximum TTL hoặc cần phê duyệt.
- Silence không có owner hoặc ticket reference.
- Silence có matcher rộng.
- Silence chồng lấp trên cùng alert.
- Silence do automation tạo nhưng change đã đóng.
- Silence được gia hạn nhiều lần.
- Alert đang firing nhưng notification bị suppress.

Các dấu hiệu cần review:

- Một service luôn có silence active.
- Silence được gia hạn lặp lại mà không có action item.
- Silence không có ticket hoặc owner.
- Matcher dùng regex rộng hoặc bỏ environment.
- Silence kéo dài qua nhiều ca trực.
- Critical alert bị suppress mà không có exception approval.

Những trường hợp này có thể cho thấy alert rule sai, threshold không phù hợp, inhibition thiếu hoặc ownership không rõ.

## 15. Đo lường chất lượng quản lý silence

Không nên đo thành công bằng việc giảm số notification đơn thuần. Một hệ thống có thể giảm notification vì đã silence quá nhiều cảnh báo.

Các chỉ số có ích:

- Số silence active theo service/environment.
- Tỷ lệ silence có owner, reason và ticket reference hợp lệ.
- Tỷ lệ silence tự hết hạn đúng thời điểm.
- Số silence quá TTL hoặc không có expiry.
- Số lần gia hạn trên một silence.
- Thời gian trung bình từ expiry tới khi owner xác minh trạng thái.
- Số alert firing bị suppress theo severity.
- Số incident phát hiện muộn có liên quan tới silence.
- Số false positive được xử lý bằng sửa rule thay vì silence lặp lại.
- Số notification sau expiry được gửi theo policy khi alert còn firing.

Các chỉ số cần được xem cùng alert quality và incident outcome. Mục tiêu là giảm notification không có giá trị trong khi vẫn duy trì khả năng phát hiện và phản ứng.

## 16. Ví dụ: silence cho bảo trì database

Nhóm database có change CHG-4821 để restart một replica trong 30 phút. Dự kiến alert ReplicaRestarting và ReplicaLag sẽ firing với instance db-replica-2.

Release Owner xác nhận maintenance window từ 10:00 đến 10:45 UTC. Database On-call là owner; Platform On-call là backup. Silence chỉ khớp hai alert dự kiến, environment=production và instance=db-replica-2. Alert DatabasePrimaryUnavailable, ReplicationQuorumLost và SyntheticOrderFailure vẫn hoạt động.

Sau khi tạo silence, observer kiểm tra:

- Matcher chỉ trả về các alert dự kiến.
- starts_at/ends_at đúng UTC.
- Silence ID được ghi vào CHG-4821.
- Dashboard vẫn hiển thị alert firing nhưng notification bị suppress.
- Alert ngoài scope vẫn route tới on-call.

Replica khởi động lại sau 12 phút và lag trở về ngưỡng bình thường. Owner hủy silence sớm, kiểm tra không còn alert firing và ghi kết quả vào change record. Nếu maintenance kéo dài tới expiry, hệ thống sẽ tự kết thúc silence và notification được xử lý theo routing policy; owner phải review trước khi tạo gia hạn.

## 17. Runbook xử lý silence bất thường

Khi phát hiện một alert quan trọng không gửi notification, người trực cần xác minh có silence hoặc mute policy nào đang áp dụng.

Các bước:

1. Xác định alertname, service, environment, region và resource.
2. Kiểm tra alert state: firing, pending hay resolved.
3. Tìm silence đang khớp matcher và notification policy liên quan.
4. Xem silence ID, owner, creator, reason, ticket và ends_at.
5. Xác minh công việc liên quan còn đang diễn ra và được phê duyệt không.
6. Nếu silence sai scope hoặc không còn lý do, hủy theo quyền được cấp.
7. Kiểm tra alert notification sau khi hủy hoặc expiry.
8. Nếu alert đang báo tác động thật, kích hoạt incident process và thông báo tuyến on-call.
9. Ghi audit/timeline và tạo action item sửa automation, policy hoặc rule.

Nếu không thể xác định owner, không mặc định giữ silence. Escalate tới service owner/platform on-call theo runbook và áp dụng chính sách khẩn cấp đã được phê duyệt.

## 18. Những lỗi thường gặp

- **Tạo silence không có expiry:** notification có thể bị suppress vô thời hạn.
- **Reason chỉ ghi “maintenance”:** ca trực sau không biết công việc và điều kiện kết thúc.
- **Matcher quá rộng:** che mất alert không liên quan.
- **Silence toàn service khi chỉ một instance bảo trì:** làm giảm khả năng phát hiện lỗi ở phần còn lại.
- **Coi silence là resolve:** dashboard có thể bị hiểu sai về trạng thái thực.
- **Không có owner:** không ai review, hủy hoặc gia hạn.
- **Gia hạn tự động:** silence tồn tại lâu hơn công việc và không có đánh giá lại.
- **Không kiểm tra alert chồng lấp:** một silence khác tiếp tục suppress notification sau khi silence đầu hết hạn.
- **Tắt alert rule thay vì silence:** mất cả quá trình đánh giá và khả năng quan sát.
- **Silence alert critical trong incident:** có thể che mất tác động mới hoặc lỗi của biện pháp giảm thiểu.
- **Không kiểm tra hành vi notification sau expiry:** alert còn firing nhưng người trực không nhận được page như kỳ vọng.
- **Dùng silence để xử lý false positive kéo dài:** nguyên nhân gốc và chất lượng rule không được sửa.

## 19. Đưa quản lý silence vào Operational Readiness Review

ORR cần xác nhận dịch vụ có policy rõ để tạo, phê duyệt, theo dõi và kết thúc silence. Người vận hành phải biết alert nào đang bị suppress và ai chịu trách nhiệm.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Policy | Trường hợp nào được phép silence và trường hợp nào bị cấm? | Alert management policy và severity matrix |
| Expiry | Mọi silence có starts_at, ends_at và maximum TTL không? | Cấu hình/API record và expiry test |
| Scope | Matcher có hẹp và đúng resource/environment không? | Preview kết quả matcher và sample silence |
| Reason | Có reason, ticket, owner và điều kiện kết thúc không? | Change/incident record và audit trail |
| Approval | Ai được tạo/gia hạn silence theo mức độ? | RBAC, approval workflow và permission test |
| Notification | Alert còn firing sẽ được thông báo thế nào sau expiry? | Routing config, repeat/group interval và notification test |
| Monitoring | Có dashboard silence active, sắp hết hạn và quá TTL không? | Silence inventory dashboard và alert |
| Automation | Change automation có kiểm tra scope, TTL và owner không? | Workflow definition, service account permission và test |
| Incident response | Có giữ tín hiệu quan trọng và xử lý notification storm không? | Incident runbook và exercise result |
| Ownership | Ai review, hủy và nhận bàn giao silence? | Service profile, on-call rotation và owner confirmation |

Trước buổi review, Technical Owner nên chuẩn bị policy, ví dụ silence đã được phê duyệt, matcher preview, expiry test, dashboard silence inventory, quyền tạo/hủy và runbook xử lý silence sai. Cần thử cả trường hợp alert vẫn firing sau expiry để chứng minh notification được phục hồi theo routing policy.

Nếu nền tảng không hỗ trợ tự hết hạn hoặc không cung cấp audit metadata cần thiết, cần ghi rõ giới hạn, cơ chế bù có owner và rủi ro còn lại. Không nên xem quy trình thủ công là tương đương expiry tự động nếu chưa có kiểm soát và bằng chứng.

## 20. Checklist trước khi tạo silence trong production

1. Có lý do cụ thể gắn với maintenance, deployment, incident hoặc điều tra đã được phê duyệt.
2. Xác định alert dự kiến và resource bị ảnh hưởng.
3. Matcher hẹp theo alertname, service, environment, region hoặc instance cần thiết.
4. Đã preview và xác nhận tập alert thực tế khớp.
5. Có starts_at, ends_at, timezone và TTL nằm trong maximum policy.
6. Có owner, creator, approver và tuyến escalation.
7. Reason/comment nêu công việc, ticket, tác động dự kiến và điều kiện hủy.
8. Không suppress health check, synthetic monitor hoặc alert độc lập quan trọng ngoài phạm vi.
9. Silence ID được ghi vào change/incident record.
10. Owner và on-call biết silence đang active.
11. Có cảnh báo trước expiry và quy trình gia hạn có review.
12. Có cách hủy sớm khi công việc hoàn tất hoặc rủi ro thay đổi.
13. Đã xác minh hành vi notification khi silence hết hạn.
14. Dashboard thể hiện alert firing bị suppress và inventory silence.
15. Có audit trail cho create, update, extend và cancel.
16. Sau khi kết thúc, đã xác nhận alert routing hoạt động và cập nhật ticket.

Silence có thời hạn và lý do giúp nhóm giảm notification gây nhiễu trong một công việc đã biết trước. Khi scope được giới hạn, owner được chỉ định, expiry được thực thi tự động và trạng thái được audit, nhóm vẫn giữ được khả năng nhìn thấy alert đang firing và khôi phục notification đúng lúc để bảo vệ vận hành production.
