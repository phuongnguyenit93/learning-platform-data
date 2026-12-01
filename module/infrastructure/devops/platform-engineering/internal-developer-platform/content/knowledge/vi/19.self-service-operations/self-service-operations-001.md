# Thiết kế hành động vận hành sau triển khai (day-2) theo nhu cầu người dùng

Internal Developer Platform (IDP) thường giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai phần mềm qua các lộ trình chuẩn. Tuy nhiên, công việc của một dịch vụ không kết thúc khi lần triển khai đầu tiên thành công. Trong suốt vòng đời, nhóm còn phải tăng hoặc giảm năng lực, xem log, khởi động lại workload, thay đổi cấu hình, xoay vòng secret, xử lý cảnh báo, khôi phục dữ liệu, rollback phiên bản và kết thúc tài nguyên không còn sử dụng.

Những công việc này thường được gọi là vận hành day-2. Nếu IDP chỉ hỗ trợ tạo và triển khai ban đầu, lập trình viên vẫn phải mở ticket hoặc tự thao tác qua nhiều công cụ khác nhau để duy trì dịch vụ. Một nền tảng self-service tốt đưa các hành động day-2 phổ biến vào một danh mục có kiểm soát, diễn đạt theo mục tiêu của người dùng và thực thi qua workflow an toàn. Nhóm ứng dụng có thể xử lý công việc thường ngày trong phạm vi quyền được cấp; nhóm nền tảng giữ các guardrail, phê duyệt và cơ chế phục hồi cho hành động có rủi ro cao.

## 1. Hiểu phạm vi vận hành day-2

Day-0 thường tập trung vào thiết kế và chuẩn bị nền tảng; day-1 tập trung vào tạo dịch vụ, cấp tài nguyên và đưa phiên bản đầu tiên vào môi trường. Day-2 bao gồm các hoạt động lặp lại sau khi dịch vụ đã đi vào vận hành: duy trì, điều chỉnh, chẩn đoán, phục hồi và thay đổi theo nhu cầu.

| Giai đoạn | Mục tiêu | Ví dụ công việc |
|---|---|---|
| Day-0 | Chuẩn bị khả năng và tiêu chuẩn của nền tảng | Thiết kế template, policy, runtime profile, network và observability |
| Day-1 | Đưa một dịch vụ vào sử dụng | Tạo repository, cấp database, cấu hình pipeline và triển khai lần đầu |
| Day-2 | Duy trì và thay đổi dịch vụ trong vòng đời | Scale, restart, rollback, rotate secret, restore backup, xử lý incident và deprovision |

Day-2 không chỉ là một tập lệnh quản trị. Mỗi hành động tác động đến một dịch vụ, môi trường, tài nguyên hoặc dữ liệu cụ thể và cần có owner, điều kiện trước khi chạy, quyền phù hợp, kết quả có thể quan sát và cách xử lý khi thất bại.

## 2. Bắt đầu từ nhu cầu và vai trò người dùng

Hành động self-service nên được thiết kế theo công việc mà người dùng muốn hoàn thành. Các vai trò khác nhau có nhu cầu và quyền khác nhau:

- **Developer:** xem trạng thái, xem log được phép, chạy kiểm tra, restart workload phát triển hoặc yêu cầu thay đổi cấu hình.
- **Service owner:** điều chỉnh capacity, rollback release, quản lý feature flag và theo dõi SLO của dịch vụ.
- **On-call engineer:** chẩn đoán sự cố, thực hiện thao tác phục hồi khẩn cấp và cập nhật incident.
- **Platform operator:** quản lý runtime, policy, quota, cluster, dịch vụ dùng chung và các hành động quản trị.
- **Security hoặc data owner:** phê duyệt thao tác ảnh hưởng đến secret, dữ liệu nhạy cảm, quyền truy cập hoặc chính sách lưu giữ.

Không nên xây dựng một nút “Admin actions” cho mọi người dùng. Portal cần hiển thị hành động phù hợp với service ownership, environment và quyền hiện tại. Người dùng có thể biết một hành động tồn tại nhưng không có quyền thực hiện; trong trường hợp đó, giao diện cần nêu điều kiện hoặc quy trình yêu cầu quyền mà không tiết lộ thông tin nhạy cảm.

## 3. Xây dựng danh mục hành động vận hành

Action catalog là danh mục các thao tác day-2 mà IDP hỗ trợ. Mỗi hành động nên có tên theo mục tiêu, mô tả tác động, phạm vi, quyền cần thiết và liên kết đến tài liệu hoặc runbook.

| Nhóm hành động | Ví dụ | Kết quả người dùng mong đợi |
|---|---|---|
| Quan sát và chẩn đoán | Xem trạng thái, logs, events, traces, cấu hình hiệu lực | Hiểu tình trạng và xác định nơi cần điều tra |
| Capacity | Scale replicas, thay runtime profile, điều chỉnh quota trong phạm vi | Đáp ứng tải hoặc giảm chi phí |
| Process/workload | Restart, pause, resume hoặc chạy tác vụ bảo trì | Khôi phục hoặc thực hiện thao tác vận hành cụ thể |
| Release | Rollback, promote, retry rollout hoặc pause rollout | Đưa dịch vụ về phiên bản hoặc trạng thái phát hành mong muốn |
| Configuration | Cập nhật tham số, bật/tắt feature flag, thay endpoint được phép | Thay đổi hành vi dịch vụ có kiểm soát |
| Credential | Rotate secret, renew certificate, thu hồi token hoặc quyền | Duy trì khả năng truy cập an toàn |
| Data protection | Tạo backup, kiểm tra backup, restore hoặc clone dữ liệu | Bảo vệ và phục hồi dữ liệu |
| Maintenance | Chạy migration, reindex, cleanup hoặc job quản trị | Hoàn thành công việc định kỳ hoặc sửa chữa |
| Lifecycle | Archive, decommission hoặc xóa tài nguyên | Kết thúc vòng đời theo quy trình |

Danh mục không nên chỉ phản ánh những lệnh kỹ thuật có sẵn. Hãy gom các bước cần thiết thành hành động có ý nghĩa. Ví dụ, “khôi phục database staging về snapshot” có thể là một workflow gồm chọn snapshot, kiểm tra quyền, xác nhận phạm vi, tạo bản khôi phục, kiểm tra dữ liệu và cập nhật endpoint.

## 4. Phân loại hành động theo mức rủi ro

Không phải mọi thao tác day-2 cần cùng mức kiểm soát. Một thao tác chỉ đọc trạng thái khác với việc restart production, restore database hoặc xóa tài nguyên. Phân loại rủi ro giúp áp dụng đúng số bước xác nhận và approval.

| Mức rủi ro minh họa | Đặc điểm | Ví dụ | Kiểm soát phù hợp |
|---|---|---|---|
| Thấp | Chỉ đọc hoặc tác động có thể đảo ngược, phạm vi nhỏ | Xem trạng thái, mở dashboard, xem log đã lọc | Authentication, authorization và audit truy cập nếu cần |
| Trung bình | Có thay đổi nhưng phạm vi hẹp và có cách phục hồi rõ | Restart một workload `dev`, scale trong quota | Preview, precondition, quyền service owner và audit |
| Cao | Có thể gây gián đoạn, mất dữ liệu hoặc tác động production | Rollback production, restore database, thay đổi network | Approval, xác nhận phạm vi, kiểm tra backup và kế hoạch phục hồi |
| Đặc quyền/khẩn cấp | Vượt guardrail thông thường hoặc ảnh hưởng diện rộng | Thay đổi policy, truy cập break-glass, xóa tài nguyên trọng yếu | JIT access, nhiều lớp phê duyệt, audit tăng cường và review sau hành động |

Mức rủi ro phụ thuộc vào service tier, environment, dữ liệu và phạm vi. Restart một worker thử nghiệm có thể là rủi ro thấp; restart toàn bộ worker production trong giờ cao điểm có thể là rủi ro cao. Vì vậy, policy cần xét ngữ cảnh thay vì gán cố định một mức cho tên hành động.

## 5. Thiết kế hợp đồng cho mỗi hành động

Một action cần có hợp đồng máy có thể kiểm tra, tương tự API sản phẩm. Hợp đồng mô tả đầu vào, mặc định, giới hạn, quyền, điều kiện trước, kết quả và lỗi có thể trả về.

Ví dụ, hành động scale workload có thể nhận:

```yaml
action: workload.scale
target:
  serviceId: svc-orders-api
  environment: staging
  workload: api
parameters:
  replicas: 4
reason: "Tăng capacity để chạy kiểm thử tải"
```

Hợp đồng cần xác định `replicas` là số nguyên trong giới hạn của profile và quota. Các trường `serviceId`, environment và workload phải được xác thực với catalog; người gọi không thể tự khai báo owner hoặc role để nâng quyền. API cần trả request ID, trạng thái workflow, giá trị trước/sau và liên kết theo dõi.

Không nên để portal, CLI và API triển khai logic khác nhau. Các kênh cần gọi cùng dịch vụ thực thi phía máy chủ để authorization, policy, precondition, audit và idempotency nhất quán.

## 6. Kiểm tra precondition trước khi thực thi

Precondition là những điều kiện phải đúng trước khi một hành động được phép chạy. Chúng ngăn thao tác áp dụng vào sai môi trường, sai phiên bản hoặc thời điểm không phù hợp.

Tùy hành động, precondition có thể gồm:

- Người yêu cầu có quyền trên service và environment đích.
- Tài nguyên tồn tại và đang ở trạng thái cho phép thao tác.
- Không có rollout hoặc migration xung đột đang chạy.
- Quota, capacity và budget còn đủ.
- Snapshot hoặc backup hợp lệ và có thể truy cập trước khi restore.
- Artifact đích tồn tại và đã qua kiểm tra bắt buộc trước rollback.
- Maintenance window hoặc approval còn hiệu lực.
- Dependency cần thiết đang sẵn sàng hoặc có phương án suy giảm được chấp thuận.

Precondition cần được đánh giá gần thời điểm thực thi. Nếu trạng thái thay đổi sau khi người dùng xem preview, workflow phải kiểm tra lại trước bước có tác động. Không nên tiếp tục dựa trên một kết quả kiểm tra cũ khi tài nguyên hoặc quyền có thể đã thay đổi.

## 7. Cho người dùng xem preview và tác động dự kiến

Trước khi chạy hành động có thay đổi, IDP nên hiển thị nội dung sẽ được áp dụng. Preview giúp người dùng phát hiện nhầm service, environment, replica count, snapshot hoặc release.

Một preview tốt nên nêu:

- Tài nguyên và môi trường bị tác động.
- Giá trị hiện tại và giá trị dự kiến sau thay đổi.
- Số lượng instance, tenant hoặc dữ liệu có thể bị ảnh hưởng.
- Gián đoạn dự kiến và dependency liên quan.
- Điều kiện đã đạt, chưa đạt hoặc cần approval.
- Cách hủy trước khi thực thi và cách phục hồi sau khi thực thi.

Ví dụ, trước khi scale `orders-api` từ 3 lên 6 replicas, giao diện hiển thị quota còn lại, resource profile, capacity cluster và tác động chi phí ước tính. Trước khi restore database, giao diện phải cho biết snapshot được chọn, database đích, dữ liệu hiện tại có bị thay thế hay không và liệu cần tạo bản sao riêng để kiểm tra.

Preview không phải cam kết rằng trạng thái sẽ không đổi. Hệ thống cần kiểm tra lại precondition ở thời điểm thực thi và thông báo nếu kế hoạch không còn hợp lệ.

## 8. Bảo vệ hành động bằng authorization, policy và approval

Authorization quyết định ai có quyền gọi hành động trên tài nguyên nào. Policy xét thêm môi trường, mức rủi ro, quota, thời gian, trạng thái incident và các yêu cầu của tổ chức. Approval bổ sung quyết định của người có thẩm quyền khi hành động vượt ngưỡng rủi ro.

Các nguyên tắc cần áp dụng:

- Least privilege: chỉ cấp đúng hành động và phạm vi cần thiết.
- Environment-aware access: quyền ở `dev` không tự động mở rộng sang `production`.
- Separation of duties: người yêu cầu không tự phê duyệt các hành động cần kiểm soát độc lập.
- Just-in-time access: cấp quyền đặc biệt trong thời gian và phạm vi giới hạn.
- Approval binding: gắn approval với action, resource, environment và nội dung đã xem trước.
- Revalidation: kiểm tra lại quyền, policy và approval ngay trước bước thực thi nhạy cảm.
- Audit: ghi người yêu cầu, người phê duyệt, lý do, thời điểm, kết quả và phiên bản policy.

Nếu payload thay đổi sau approval, ví dụ snapshot hoặc database đích bị đổi, approval cũ phải mất hiệu lực. Không được dùng một approval chung để cho phép mọi thao tác restore hoặc rollback trong tương lai.

## 9. Thực thi workflow bất đồng bộ và có thể theo dõi

Nhiều hành động day-2 mất vài giây đến vài giờ. API không nên giữ kết nối mở cho đến khi provisioning, restore hoặc migration hoàn tất. Thay vào đó, API tiếp nhận yêu cầu, trả request ID và cung cấp endpoint trạng thái.

Một vòng đời workflow có thể gồm:

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected
    Validating --> AwaitingApproval
    Validating --> Queued
    AwaitingApproval --> Rejected
    AwaitingApproval --> Queued
    Queued --> Running
    Running --> Succeeded
    Running --> Failed
    Running --> Canceling
    Canceling --> Canceled
    Succeeded --> [*]
    Failed --> [*]
    Rejected --> [*]
    Canceled --> [*]
```

Các trạng thái cần có định nghĩa rõ. `Submitted` không có nghĩa đã được chấp thuận; `Queued` không có nghĩa đã bắt đầu; `Succeeded` chỉ nên được ghi khi các bước bắt buộc và kiểm tra hậu điều kiện đạt. Nếu workflow thất bại một phần, cần nêu tài nguyên nào đã thay đổi và bước phục hồi nào cần chạy.

## 10. Hỗ trợ idempotency, retry và hủy an toàn

Portal hoặc CLI có thể mất kết nối sau khi máy chủ đã nhận yêu cầu. Người dùng gửi lại có thể tạo hai thao tác giống nhau. Mỗi action có tác động cần hỗ trợ idempotency key hoặc request identity phù hợp.

Idempotency cần gắn với danh tính, hành động, tài nguyên và nội dung chuẩn hóa. Nếu cùng key được gửi lại với payload khác, API trả lỗi xung đột thay vì âm thầm thực hiện. Khi retry một bước, workflow cần biết bước nào đã hoàn tất để không lặp thao tác gây hại.

Không phải hành động nào cũng có thể hủy tức thì. Một backup đang chạy có thể hỗ trợ cancel; một database restore đã bắt đầu ghi dữ liệu có thể cần dừng theo quy trình riêng hoặc hoàn tất rồi rollback. UI cần nêu rõ hành động hủy có nghĩa gì và trạng thái nào không thể đảo ngược.

## 11. Thiết kế các hành động capacity và workload

Scale, restart, pause và resume là các thao tác phổ biến. Chúng nên được cung cấp với phạm vi cụ thể và giới hạn theo profile.

### Scale

Người dùng chọn số replica hoặc profile trong khoảng được phép. IDP kiểm tra quota, capacity, giới hạn autoscaling và tác động đến dependency. Khi autoscaler đang quản lý replica, cần xác định hành động scale thủ công có tạo desired value tạm thời, thay đổi cấu hình autoscaling hay chỉ áp dụng đến lần reconcile tiếp theo.

### Restart

Restart cần cho phép chọn workload hoặc instance cụ thể, tránh mặc định restart toàn bộ dịch vụ. Với production, có thể dùng rolling restart theo batch và kiểm tra readiness giữa các bước. Nếu replica ít hoặc workload có state, cần đánh giá tác động trước khi chạy.

### Pause và resume

Tạm dừng một worker hoặc consumer có thể hữu ích khi downstream gặp sự cố. Nhưng pause có thể làm queue backlog tăng hoặc khiến message hết hạn. Preview nên hiển thị backlog, thời gian chờ và hậu quả đối với người dùng.

## 12. Thiết kế hành động release và rollback

Rollback là hành động day-2 có rủi ro vì có thể khôi phục mã nhưng không khôi phục được schema hoặc dữ liệu đã thay đổi. IDP cần liên kết release với artifact digest, manifest, migration và cấu hình runtime.

Trước khi rollback, cần kiểm tra:

- Artifact trước đó còn tồn tại và đã được xác minh.
- Phiên bản schema/database có tương thích với artifact đích không.
- Feature flag hoặc cấu hình cần khôi phục có được ghi nhận không.
- Rollout hiện tại có thể dừng an toàn không.
- Người dùng và hệ thống phụ thuộc có bị ảnh hưởng không.
- Approval có cần thiết theo môi trường và service tier không.

Sau rollback, chạy health gate, smoke test và theo dõi SLI/SLO. Không nên đánh dấu rollback thành công chỉ vì controller đã nhận desired revision cũ; cần xác minh workload đã ổn định và hành vi dịch vụ đã phục hồi.

## 13. Quản lý cấu hình, feature flag và thay đổi runtime

Thay đổi cấu hình có thể ít tốn thời gian hơn triển khai code nhưng vẫn có thể gây sự cố. Mỗi thay đổi cần có schema, version, nguồn gốc, giá trị trước/sau và cách quay lại.

Feature flag nên có owner, mục đích, môi trường, thời hạn và điều kiện xóa. Một flag được bật ở production có thể thay đổi luồng nghiệp vụ ngay cả khi artifact không đổi. IDP có thể cho phép service owner điều chỉnh flag trong phạm vi được cấp, nhưng cần audit và approval cho flag có tác động lớn.

Với cấu hình runtime như timeout, concurrency, memory hoặc autoscaling, cần kiểm tra giới hạn và tương tác giữa các tham số. Hiển thị giá trị hiệu lực sau khi policy và profile được áp dụng; không âm thầm thay đổi giá trị người dùng gửi.

## 14. Xoay vòng secret và gia hạn certificate

Secret và certificate có vòng đời riêng, cần thao tác an toàn và có thể theo dõi. Một workflow rotation có thể gồm tạo phiên bản mới, cập nhật quyền truy cập, chuyển workload sang phiên bản mới, xác minh kết nối và thu hồi phiên bản cũ.

Các nguyên tắc:

- Không hiển thị giá trị secret trong portal, CLI output, API response hoặc audit log.
- Dùng secret reference và workload identity thay vì truyền secret trực tiếp.
- Xác định hệ thống nào tạo, lưu, cấp và thu hồi secret.
- Kiểm tra ứng dụng có hỗ trợ overlap hai phiên bản trong giai đoạn chuyển đổi không.
- Xác minh workload đã dùng phiên bản mới trước khi thu hồi phiên bản cũ.
- Có kế hoạch phục hồi nếu rotation làm ứng dụng mất kết nối.
- Với certificate, theo dõi expiry, chain, hostname và việc reload/restart cần thiết.

Không nên xoay vòng bằng cách thay giá trị trong một biến cấu hình rồi giả định mọi instance đã nhận. Cần xác minh từng workload hoặc cơ chế phân phối đã hoàn tất.

## 15. Thiết kế backup, restore và thao tác dữ liệu

Backup chỉ có giá trị khi có thể khôi phục trong thời gian và phạm vi cần thiết. IDP có thể cung cấp hành động tạo backup, xem trạng thái, kiểm tra restore và khôi phục dữ liệu, nhưng cần phân biệt rõ các thao tác không phá hủy và thao tác ghi đè dữ liệu.

Trước khi restore, phải xác định:

- Snapshot hoặc backup ID, thời điểm tạo và trạng thái kiểm tra.
- Database hoặc resource đích.
- Restore tạo tài nguyên mới hay ghi đè tài nguyên hiện tại.
- Phạm vi dữ liệu và tenant bị ảnh hưởng.
- RTO/RPO dự kiến và thời gian gián đoạn.
- Quyền sở hữu dữ liệu, approval và maintenance window.
- Cách xác minh tính toàn vẹn sau restore và kế hoạch rollback.

Một lựa chọn an toàn là restore vào tài nguyên mới hoặc môi trường cách ly để kiểm tra trước, sau đó mới thực hiện cutover. Với thao tác ghi đè production, cần approval phù hợp và xác nhận rõ hậu quả. Không nên coi trạng thái “backup completed” là bằng chứng duy nhất rằng restore sẽ thành công; cần diễn tập restore định kỳ.

## 16. Hỗ trợ bảo trì và công việc định kỳ

Một số công việc day-2 có lịch hoặc điều kiện kích hoạt: chạy database migration, reindex, cleanup dữ liệu hết hạn, rotate certificate, kiểm tra backup hoặc đồng bộ lại catalog. IDP có thể cung cấp workflow chuẩn để người dùng lên lịch hoặc khởi chạy theo quyền.

Mỗi tác vụ cần mô tả:

- Điều kiện trước và phạm vi tài nguyên.
- Có ảnh hưởng đến traffic hoặc dữ liệu không.
- Thời gian chạy dự kiến và timeout.
- Có thể chạy song song với release hoặc migration khác không.
- Cách quan sát tiến độ và log đã lọc dữ liệu nhạy cảm.
- Cách retry, cancel và phục hồi khi thất bại.
- Owner và lịch sử lần chạy.

Với migration database, cần kiểm tra tương thích phiên bản ứng dụng, backup, lock duration và chiến lược expand/contract nếu cần hỗ trợ rollout nhiều phiên bản. Không nên chạy migration phá hủy chỉ vì một nút “Update schema” được nhấn.

## 17. Xử lý lỗi một phần và phục hồi workflow

Workflow nhiều bước có thể thất bại sau khi một số thay đổi đã hoàn tất. Ví dụ, rotation đã tạo secret mới nhưng chưa cập nhật tất cả workload; restore đã tạo database mới nhưng bước kiểm tra dữ liệu thất bại; scale đã tăng một phần replica rồi controller gặp lỗi.

Workflow cần ghi nhận trạng thái từng bước, đầu ra, tài nguyên đã thay đổi và hành động bù trừ (compensation) có thể thực hiện. Không phải lúc nào cũng có rollback tự động. Một số thao tác cần người vận hành quyết định dựa trên trạng thái thực tế.

Một kết quả lỗi tốt nên cho biết:

- Bước nào thành công và bước nào thất bại.
- Tài nguyên nào đã được tạo hoặc thay đổi.
- Hành động có an toàn để retry không.
- Có cần chạy compensation hoặc thủ công can thiệp không.
- Log, event và runbook liên quan nằm ở đâu.
- Ai đang sở hữu việc xử lý tiếp theo.

Không nên trả chung “Operation failed” nếu workflow đã thay đổi một phần hệ thống. Điều đó khiến người dùng retry mù quáng và có thể tạo lỗi thứ cấp.

## 18. Quan sát hành động day-2 và ghi audit

Mỗi action nên tạo một execution record có thể truy vết. Bản ghi cần nối yêu cầu ban đầu, người thực hiện, approval, workflow, tài nguyên bị tác động và kết quả.

Các trường hữu ích:

- `requestId`, `actionId` và `correlationId`.
- Subject/workload identity, vai trò và kênh gọi (portal, CLI, API hoặc automation).
- Service ID, environment, resource ID và owner team.
- Action, tham số đã chuẩn hóa và giá trị trước/sau.
- Policy version, approval ID và người phê duyệt nếu có.
- Thời điểm nhận, bắt đầu, kết thúc và trạng thái từng bước.
- Kết quả, reason code, log reference và hành động phục hồi.

Không ghi access token, password, private key hoặc secret value vào audit. Các log kỹ thuật cần được lọc và phân quyền. Giao diện có thể hiển thị lịch sử hành động cho service owner, trong khi chi tiết nhạy cảm chỉ dành cho vai trò vận hành có thẩm quyền.

## 19. Thiết kế trải nghiệm người dùng cho hành động vận hành

Portal nên trình bày hành động theo ngữ cảnh dịch vụ. Khi người dùng mở trang `orders-api` ở `staging`, họ có thể thấy trạng thái hiện tại, release đang chạy, cảnh báo và các hành động được phép cho môi trường đó.

Một hành trình thao tác có thể gồm:

1. Chọn service và environment.
2. Chọn mục tiêu, ví dụ scale, rollback hoặc rotate secret.
3. Nhập tham số trong schema được công bố.
4. Xem preview, tác động và điều kiện trước.
5. Xác nhận hoặc gửi yêu cầu approval nếu cần.
6. Theo dõi request ID, trạng thái từng bước và log liên quan.
7. Xem kết quả, cấu hình hiệu lực và hành động tiếp theo.

Thông báo cần dùng ngôn ngữ theo mục tiêu người dùng. “Khởi động lại worker `invoice-consumer` ở production theo rolling batch” rõ hơn “Execute restart operation”. Với thao tác nguy hiểm, cần hiển thị rõ môi trường, tài nguyên và hậu quả trước khi xác nhận; tránh dùng nút có nhãn chung như “Continue”.

Giao diện cần hỗ trợ keyboard, screen reader và trạng thái không phụ thuộc màu sắc. Trạng thái `queued`, `running`, `waiting_approval`, `succeeded`, `failed` và `partially_succeeded` cần có nhãn văn bản, thời điểm cập nhật và hướng dẫn tiếp theo.

## 20. Cung cấp API và CLI nhất quán với portal

Mọi hành động self-service nên có API contract ổn định để portal, CLI và automation dùng chung. CLI có thể phù hợp với thao tác lặp lại hoặc script; portal phù hợp với preview và lịch sử; API hỗ trợ tích hợp pipeline hoặc công cụ khác.

Ví dụ giao diện CLI minh họa:

```bash
idp ops scale \
  --service orders-api \
  --environment staging \
  --workload api \
  --replicas 4 \
  --reason "Load test preparation"
```

Lệnh cần gửi request qua API có xác thực, không chứa secret trực tiếp và trả request ID để theo dõi. API cần hỗ trợ idempotency, validation, reason code và truy vấn trạng thái. Automation phải dùng workload identity có quyền tối thiểu, không dùng token cá nhân dài hạn được chia sẻ.

## 21. Xử lý tình huống khẩn cấp và break-glass

Trong incident nghiêm trọng, quy trình approval thông thường có thể làm chậm việc khôi phục. Break-glass cho phép người có thẩm quyền thực hiện hành động khẩn cấp trong phạm vi hẹp, nhưng phải có kiểm soát tăng cường.

Một cơ chế break-glass nên có:

- Điều kiện kích hoạt và loại sự cố được phép sử dụng.
- Danh tính đặc quyền riêng, MFA và thời hạn truy cập ngắn.
- Phạm vi service/environment/action tối thiểu.
- Ghi audit không thể chỉnh sửa tùy tiện và cảnh báo tức thời.
- Lý do, incident ID và người chịu trách nhiệm.
- Thu hồi quyền ngay khi hết nhu cầu.
- Review sau sự cố để xác minh hành động, tác động và các bước tiếp theo.

Break-glass không nên trở thành đường tắt thường ngày hoặc một role admin dùng chung. Nếu thao tác khẩn cấp thường xuyên lặp lại, đó là tín hiệu cần cải thiện golden path, quyền vận hành hoặc tự động hóa.

## 22. Đo hiệu quả của self-service operations

IDP cần đo xem hành động day-2 có giúp người dùng giải quyết công việc nhanh và an toàn hơn không. Một số chỉ số hữu ích:

- Tỷ lệ hành động hoàn tất thành công theo loại và môi trường.
- Thời gian từ lúc gửi yêu cầu đến lúc hoàn tất.
- Tỷ lệ yêu cầu cần can thiệp thủ công hoặc chuyển ticket.
- Tỷ lệ thất bại một phần, retry và rollback workflow.
- Thời gian phục hồi sau các thao tác thường gặp.
- Tỷ lệ hành động có preview, approval và audit đầy đủ theo policy.
- Số lần thao tác bị từ chối do thiếu quyền hoặc precondition.
- Số sự cố do hành động self-service và mức độ tác động.
- Mức sử dụng các action catalog và phản hồi của developer.

Tỷ lệ sử dụng cao không tự động chứng minh trải nghiệm tốt. Một hành động có thể được dùng nhiều vì workflow thường xuyên thất bại hoặc người dùng phải restart để xử lý triệu chứng. Cần đọc usage cùng kết quả dịch vụ, incident, ticket và phản hồi người dùng.

## 23. Ví dụ: xử lý suy giảm dịch vụ qua day-2 workflow

`orders-api` ở production có latency p95 tăng và error rate vượt SLO. Dashboard cho thấy một dependency database chậm, nhưng các replica của API vẫn hoạt động. Service owner mở trang dịch vụ trong IDP và chọn hành động “Chuyển về release ổn định trước đó”.

IDP xác định release hiện tại, artifact digest trước đó, environment và quyền của người yêu cầu. Hệ thống hiển thị preview gồm revision đích, thay đổi cấu hình liên quan, trạng thái migration và tác động dự kiến. Vì đây là production action, policy yêu cầu approval của người trực khác. Sau khi được duyệt, workflow kiểm tra lại approval, artifact và điều kiện rollback.

Workflow dừng rollout hiện tại, áp dụng release trước, chờ controller reconcile, kiểm tra readiness và chạy smoke test. Sau đó IDP theo dõi latency, error rate và SLO trong cửa sổ xác minh. Nếu health phục hồi, request hoàn tất và lịch sử lưu release, người thực hiện, approver và kết quả. Nếu health không phục hồi, workflow báo rõ các bước đã hoàn tất và liên kết runbook để tiếp tục điều tra dependency.

Ví dụ này cho thấy một hành động day-2 cần kết nối quyền, preview, approval, thực thi, health verification và audit. Chỉ gửi lệnh rollback thành công chưa đủ để chứng minh dịch vụ đã phục hồi.

## 24. Mẫu rà soát trước khi công bố một hành động day-2

Trước khi thêm action vào IDP, nhóm nền tảng và nhóm sở hữu dịch vụ có thể dùng mẫu sau:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| User outcome | Người dùng muốn hoàn thành công việc gì? |
| Scope | Service, environment và resource nào bị tác động? |
| Owner | Ai sở hữu hành động và kết quả sau khi chạy? |
| Risk | Rủi ro phụ thuộc vào môi trường, dữ liệu và phạm vi ra sao? |
| Contract | Schema, default, giới hạn và reason code đã rõ chưa? |
| Authorization | Vai trò nào được gọi hành động trên phạm vi nào? |
| Precondition | Điều kiện nào phải đúng trước và ngay lúc thực thi? |
| Preview | Giá trị trước/sau, tác động và gián đoạn có được hiển thị không? |
| Approval | Có cần phê duyệt, separation of duties hoặc break-glass không? |
| Execution | Workflow có async, idempotent và theo dõi từng bước không? |
| Recovery | Retry, cancel, compensation và rollback được xử lý thế nào? |
| Observability | Có request ID, trạng thái, log reference và audit không? |
| UX/API | Portal, CLI và API có dùng cùng quy tắc không? |
| Measurement | Có chỉ số thành công, thời gian và tác động không? |

Thiết kế hành động vận hành day-2 theo nhu cầu người dùng giúp IDP hỗ trợ toàn bộ vòng đời của dịch vụ. Khi danh mục hành động có mục tiêu rõ, hợp đồng kiểm tra được, mức rủi ro phù hợp, preview minh bạch và workflow có thể truy vết, nhóm ứng dụng có thể tự xử lý công việc thường ngày mà vẫn giữ được quyền kiểm soát, khả năng phục hồi và trách nhiệm vận hành.
