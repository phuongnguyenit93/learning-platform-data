# Chuẩn bị biện pháp cô lập hoặc giảm tác động trước khi sửa triệt để

Khi một dịch vụ gặp sự cố, nhóm vận hành thường chưa thể biết ngay nguyên nhân gốc hoặc cần thời gian để phát triển và kiểm thử bản sửa. Trong khoảng thời gian đó, tác động vẫn có thể lan rộng: request lỗi tăng, queue backlog phình to, dữ liệu tiếp tục sai lệch, dependency bị quá tải hoặc một credential bị lộ vẫn còn quyền truy cập.

Vì vậy, kế hoạch ứng phó cần chuẩn bị trước các biện pháp **containment (cô lập phạm vi ảnh hưởng)** và **mitigation (giảm tác động)** có thể thực hiện an toàn trước khi có permanent fix. Mục tiêu là ngăn sự cố lan rộng, bảo vệ dữ liệu và người dùng, duy trì phần dịch vụ còn hoạt động, đồng thời tạo thời gian để điều tra và sửa nguyên nhân.

Containment không đồng nghĩa với khắc phục triệt để. Một biện pháp tạm thời có thể làm giảm khả năng hoặc mức độ ảnh hưởng nhưng vẫn để nguyên nguyên nhân gốc. Biện pháp đó phải có owner, phạm vi, thời hạn review, rủi ro còn lại và điều kiện tháo bỏ. Trong Operational Readiness Review (ORR), nhóm cần chứng minh các phương án này đã được chuẩn bị, có quyền thực hiện rõ ràng và đã được diễn tập trong phạm vi phù hợp.

## 1. Phân biệt containment, mitigation, eradication và recovery

Các giai đoạn ứng phó có mục tiêu khác nhau:

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| Containment | Giới hạn phạm vi hoặc ngăn sự cố lan sang thành phần khác | Cô lập một workload lỗi, thu hồi credential bị lộ |
| Mitigation | Giảm tác động tới người dùng hoặc hệ thống trong khi điều tra/sửa lỗi | Chuyển traffic, bật read-only mode, giảm tốc độ xử lý |
| Eradication / permanent fix | Loại bỏ nguyên nhân hoặc điểm yếu đã gây ra sự cố | Triển khai bản sửa, thay cấu hình sai, vá dependency |
| Recovery | Khôi phục dịch vụ và dữ liệu về trạng thái được xác minh | Mở lại traffic từng bước, replay dữ liệu đã kiểm tra |
| Validation | Xác nhận hệ thống hoạt động ổn định và không còn tác động tồn dư | Kiểm tra SLI, business invariant và audit trail |

Một sự cố có thể cần containment trước, mitigation song song, rồi mới eradication và recovery. Thứ tự phụ thuộc loại sự cố. Ví dụ, khi nghi ngờ credential bị lộ, thu hồi credential và giới hạn quyền có thể phải thực hiện ngay trước khi hoàn tất điều tra. Với lỗi database, chuyển một số thao tác sang read-only có thể bảo vệ dữ liệu trong khi nhóm xác định nguyên nhân.

Không gọi một biện pháp tạm thời là permanent fix nếu nguyên nhân chưa được loại bỏ và bằng chứng chưa xác nhận. Việc đổi trạng thái incident sang mitigated không có nghĩa incident đã resolved.

## 2. Xác định mục tiêu của biện pháp tạm thời

Trước khi chọn hành động, Incident Commander và Service Owner cần thống nhất điều cần bảo vệ:

- An toàn của người dùng và nhân viên.
- Tính toàn vẹn, tính sẵn sàng và tính bảo mật của dữ liệu.
- Luồng nghiệp vụ quan trọng nhất.
- Các dịch vụ phụ thuộc và khách hàng khác.
- Khả năng quan sát và thu thập bằng chứng.
- Khả năng khôi phục về trạng thái ổn định.

Một biện pháp có thể giảm latency nhưng làm tăng nguy cơ mất dữ liệu; một biện pháp khác có thể ngừng một chức năng phụ nhưng giữ được luồng thanh toán cốt lõi. Cần đánh giá trade-off theo mức độ tác động, nghĩa vụ dịch vụ và rủi ro còn lại.

Nên xác định mục tiêu đo được, ví dụ:

- Ngăn traffic mới tới instance đang gây lỗi.
- Giảm request rate xuống dưới ngưỡng dependency có thể xử lý.
- Dừng consumer gây ghi trùng trước khi backlog tiếp tục tăng.
- Thu hồi token có dấu hiệu bị lộ và xác minh token mới hoạt động.
- Ngăn thay đổi dữ liệu trong khi nhóm kiểm tra tính toàn vẹn.
- Duy trì chức năng đọc trong khi tạm ngừng cập nhật.

Mục tiêu phải mô tả được trạng thái mong muốn sau khi hành động hoàn tất, nguồn dữ liệu dùng để xác minh và người chịu trách nhiệm theo dõi.

## 3. Đánh giá blast radius trước khi cô lập

Blast radius là phạm vi thành phần, dữ liệu, khách hàng hoặc luồng nghiệp vụ có thể bị ảnh hưởng bởi sự cố và bởi chính biện pháp ứng phó.

Trước khi thay đổi production, cần xác định:

- Service, workload, instance hoặc region liên quan.
- Tenant, nhóm người dùng hoặc loại giao dịch bị ảnh hưởng.
- Dependency gọi tới và dependency gọi vào.
- Queue, topic, database, object storage hoặc cache liên quan.
- Phiên bản ứng dụng, cấu hình và release đang hoạt động.
- Các luồng nghiệp vụ dùng chung thành phần.
- Thành phần dự phòng hoặc failover có thể bị ảnh hưởng dây chuyền.

Không cô lập toàn bộ service khi chỉ một instance có vấn đề nếu có thể loại instance đó khỏi traffic an toàn. Ngược lại, không cô lập một instance đơn lẻ nếu bằng chứng cho thấy credential, dữ liệu hoặc cấu hình dùng chung đã bị xâm phạm.

Một bản đồ dependency và inventory runtime giúp nhóm chọn phạm vi phù hợp. Khi chưa biết đầy đủ blast radius, nên ưu tiên hành động có thể giới hạn, quan sát được và ít gây tác động phụ; đồng thời escalation để đánh giá phạm vi rộng hơn.

## 4. Nguyên tắc chọn containment và mitigation

Một biện pháp tạm thời tốt cần đáp ứng các nguyên tắc:

1. **Có mục tiêu rõ:** biết tác động nào cần ngăn hoặc giảm.
2. **Phạm vi tối thiểu:** chỉ thay đổi thành phần cần thiết.
3. **Có thể quan sát:** xác minh được hành động đã có hiệu lực.
4. **Có thể đảo ngược:** biết cách khôi phục khi biện pháp gây tác động phụ.
5. **Bảo vệ dữ liệu:** không làm mất bằng chứng hoặc tạo sai lệch khó phục hồi.
6. **Có owner:** một người hoặc nhóm chịu trách nhiệm theo dõi.
7. **Có thời hạn review:** không để biện pháp tạm thời tồn tại vô hạn.
8. **Có điều kiện dừng:** biết khi nào cần rollback biện pháp hoặc escalation.
9. **Có audit trail:** ghi lại actor, thời điểm, lý do, phạm vi và kết quả.
10. **Tương thích với permanent fix:** không làm mất khả năng sửa và phục hồi sau đó.

Không phải biện pháp nào cũng có thể đảo ngược hoàn toàn. Thu hồi một credential bị lộ là cần thiết, nhưng các session hoặc tích hợp dùng credential đó có thể cần cấp lại. Xóa một message độc hại khỏi queue có thể không khôi phục được dữ liệu đã bị xử lý sai. Các hành động như vậy cần đánh giá trước, phê duyệt đúng thẩm quyền và lưu bằng chứng.

## 5. Decision matrix chọn hành động

Runbook nên cung cấp một ma trận giúp người trực chọn hướng xử lý theo loại tác động:

| Tình huống | Biện pháp có thể cân nhắc | Điều cần bảo vệ/kiểm tra |
|---|---|---|
| Một instance lỗi | Đưa instance khỏi load balancer hoặc đánh dấu unhealthy | Capacity còn lại, readiness và traffic distribution |
| Dependency quá tải | Rate limit, queue admission control hoặc circuit breaker | Retry storm, backlog và business priority |
| Lỗi release | Dừng rollout, giữ canary hoặc chuyển traffic về version ổn định | Schema compatibility, data writes và rollback safety |
| Dữ liệu có dấu hiệu sai | Tạm dừng writer hoặc chuyển luồng phù hợp sang read-only | Transaction đang mở, replication và evidence |
| Consumer xử lý lỗi lặp | Pause consumer hoặc cách ly nhóm message liên quan | Ordering, offset, idempotency và backlog |
| Credential nghi bị lộ | Revoke/rotate credential, giới hạn quyền và kiểm tra usage | Service dependency, active sessions và audit |
| Traffic bất thường | Rate limit, block theo policy hoặc bật challenge | Khách hàng hợp lệ, false positive và khả năng bypass |
| Một chức năng phụ gây lỗi | Tắt feature bằng feature flag | Dependency, fallback và hành vi người dùng |
| Region suy giảm | Chuyển traffic theo failover plan | Capacity vùng nhận, dữ liệu và dependency locality |
| Storage cạn dung lượng | Giảm ingestion, dọn dữ liệu theo retention đã duyệt hoặc mở rộng capacity | Không xóa dữ liệu nghiệp vụ/bằng chứng cần giữ |

Ma trận chỉ gợi ý hướng xem xét. Lệnh và thứ tự thao tác phải theo runbook của nền tảng cụ thể, có precondition và kiểm tra sau thao tác. Không tự áp dụng một hành động chỉ vì nó xuất hiện trong bảng.

## 6. Dừng lan rộng từ deployment hoặc configuration

Khi lỗi bắt đầu sau một release hoặc thay đổi cấu hình, ưu tiên ngăn phạm vi thay đổi tăng thêm:

- Tạm dừng rollout hoặc promotion.
- Giữ traffic ở tỷ lệ hiện tại nếu canary còn cần quan sát.
- Không triển khai tiếp sang region hoặc tenant khác.
- Đóng băng các thay đổi không liên quan trong thời gian điều tra.
- Xác định artifact digest, config revision và thời điểm thay đổi.
- Đánh giá rollback boundary trước khi chuyển version.

Nếu bản mới có thể gây ghi dữ liệu theo schema mới, rollback ứng dụng có thể không an toàn. Có thể cần roll forward hoặc bật compatibility mode. Trước khi thay đổi, kiểm tra migration state, event đã phát và consumer đang chạy.

Khi thay đổi cấu hình gây lỗi, cần lưu lại revision và diff trước khi sửa. Không ghi đè cấu hình gốc mà không có bản sao và audit trail.

## 7. Cô lập workload hoặc instance bị lỗi

Nếu một instance hoặc worker gây lỗi cục bộ, có thể cô lập nó khỏi luồng phục vụ:

1. Xác định chính xác instance/workload và version.
2. Kiểm tra capacity còn lại có thể nhận tải không.
3. Drain connection hoặc dừng nhận request mới nếu cơ chế hỗ trợ.
4. Đưa instance ra khỏi load balancing hoặc scheduler.
5. Xác minh traffic không còn được route tới instance đó.
6. Theo dõi latency, error rate, saturation và queue lag của phần còn lại.
7. Giữ log, event và trạng thái instance phục vụ điều tra.

Không terminate instance ngay khi vừa phát hiện lỗi nếu cần thu thập memory dump, log cục bộ hoặc bằng chứng volatile. Nếu có nguy cơ tiếp tục gây hại, cần cân bằng giữa bảo toàn bằng chứng và ngăn tác động, theo quy trình incident/security.

Nếu capacity còn lại không đủ, việc loại instance có thể làm phần còn lại quá tải. Khi đó, cần kết hợp giảm traffic, giới hạn chức năng hoặc tăng capacity theo phương án đã được chuẩn bị.

## 8. Giảm tải dependency và ngăn retry storm

Khi dependency chậm hoặc lỗi, caller có thể tạo thêm tải bằng retry liên tục. Mitigation có thể gồm:

- Giới hạn request rate hoặc concurrency.
- Giảm số lần retry và dùng exponential backoff có jitter.
- Áp dụng circuit breaker theo dependency.
- Tách traffic theo priority hoặc tenant.
- Tạm dừng công việc nền không quan trọng.
- Dùng queue để hấp thụ tải trong giới hạn dung lượng.
- Trả degraded response hoặc thông báo chức năng tạm thời không khả dụng.
- Từ chối sớm request mới khi không thể xử lý an toàn.

Queue không phải nơi chứa vô hạn. Cần xác định giới hạn backlog, thời gian lưu, dead-letter policy và hành vi khi đầy. Nếu tiếp tục nhận mọi request trong khi dependency không thể xử lý, backlog có thể gây trễ kéo dài hoặc làm cạn storage.

Khi giảm retry, kiểm tra các client và service khác có retry độc lập hay không. Thay đổi một tầng không đủ nếu các tầng khác vẫn khuếch đại traffic.

## 9. Tạm ngừng hoặc giới hạn xử lý tác vụ bất đồng bộ

Với queue và worker, biện pháp tạm thời có thể là:

- Pause dispatch task mới.
- Giảm concurrency của consumer.
- Tạm dừng consumer group có lỗi.
- Cách ly message theo loại lỗi hoặc schema version.
- Chuyển message lỗi sang dead-letter theo policy.
- Giữ lại message để điều tra thay vì xóa.
- Ưu tiên task quan trọng và trì hoãn batch không khẩn cấp.

Trước khi pause consumer, kiểm tra message đang in-flight, ack semantics, visibility timeout, ordering và checkpoint. Nếu worker commit kết quả nhưng chết trước ack, message có thể được giao lại. Consumer cần idempotency để không tạo side effect trùng.

Không purge queue để giảm backlog trừ khi có quyết định nghiệp vụ và quy trình phục hồi rõ ràng. Message có thể chứa giao dịch hoặc sự kiện không thể tái tạo.

## 10. Chuyển chức năng sang chế độ degraded hoặc read-only

Một số dịch vụ có thể duy trì phần chức năng an toàn khi tạm tắt các thao tác rủi ro:

- Read-only mode khi writer có thể làm hỏng dữ liệu.
- Tắt chức năng phụ thuộc vào hệ thống đang lỗi.
- Dùng cached response với giới hạn độ cũ đã xác định.
- Tắt export hoặc batch để bảo vệ database.
- Chuyển sang quy trình xử lý thủ công có kiểm soát.
- Hiển thị thông báo trạng thái rõ ràng cho người dùng.

Degraded mode cần có semantics nghiệp vụ. Ví dụ, read-only không nên trả response thành công cho request ghi nhưng âm thầm bỏ qua thao tác. API cần trả mã trạng thái và thông báo phù hợp để client không hiểu nhầm giao dịch đã hoàn tất.

Nếu dùng cache cũ, phải xác định dữ liệu nào có thể stale, thời gian tối đa và hành vi với dữ liệu nhạy cảm hoặc giao dịch tài chính. Không dùng stale cache cho thao tác cần số dư hoặc trạng thái giao dịch chính xác nếu chưa có policy.

## 11. Dùng feature flag để tắt chức năng rủi ro

Feature flag có thể tắt nhanh một chức năng gây lỗi mà không cần phát hành lại toàn bộ ứng dụng. Tuy nhiên, flag cần được chuẩn bị trước:

- Có owner và mô tả tác động.
- Xác định giá trị mặc định an toàn.
- Kiểm thử cả nhánh bật và tắt.
- Xác định dependency và side effect đang diễn ra.
- Có metric xác minh sau khi thay đổi.
- Có quyền và audit khi thay đổi trong production.
- Có thời hạn review và kế hoạch gỡ flag tạm thời.

Tắt flag không nhất thiết hủy các request đang chạy hoặc hoàn tác side effect đã xảy ra. Cần kiểm tra in-flight operation và trạng thái workflow. Nếu flag thay đổi hành vi dữ liệu, phải đánh giá khả năng tương thích giữa các phiên bản.

Không dùng một flag toàn cục để tắt rộng hơn phạm vi sự cố nếu có thể dùng scope theo tenant, region hoặc cohort an toàn.

## 12. Cô lập dữ liệu sai lệch và bảo vệ tính toàn vẹn

Khi nghi ngờ dữ liệu bị ghi sai, ưu tiên ngăn sai lệch mới và giữ bằng chứng:

1. Xác định bảng, partition, tenant hoặc loại record liên quan.
2. Xác định writer, job hoặc release có khả năng gây sai.
3. Tạm dừng writer trong phạm vi phù hợp nếu tiếp tục ghi sẽ làm tăng thiệt hại.
4. Giữ transaction log, audit log, event và checkpoint.
5. Đối chiếu số lượng, checksum, business invariant và thời điểm.
6. Xác định dữ liệu nào đã commit và dữ liệu nào chưa rõ trạng thái.
7. Lập kế hoạch repair/replay từ nguồn tin cậy.
8. Chỉ mở lại writer sau khi kiểm thử và phê duyệt.

Không chạy update/delete diện rộng để “sửa nhanh” trước khi xác định tập dữ liệu bị ảnh hưởng. Nếu phải quarantine record, cần giữ mapping tới bản gốc và audit mọi thao tác.

## 13. Cô lập credential hoặc quyền truy cập bị nghi xâm phạm

Khi có dấu hiệu credential bị lộ hoặc bị sử dụng bất thường, ưu tiên ngăn truy cập trái phép:

- Xác định credential, principal, workload và phạm vi quyền liên quan.
- Thu hồi hoặc rotate credential theo quy trình đã chuẩn bị.
- Giới hạn quyền tạm thời nếu chưa thể thu hồi toàn bộ ngay.
- Kiểm tra session, token và credential dẫn xuất còn hiệu lực.
- Xác minh service phụ thuộc đã nhận credential mới.
- Theo dõi audit log để phát hiện hoạt động tiếp tục sau khi rotate.
- Bảo toàn log và bằng chứng theo quy trình security incident.

Credential rotation có thể làm gián đoạn workload nếu secret được cache hoặc không hỗ trợ reload. Cần có thứ tự cấp credential mới, cập nhật consumer, xác minh hoạt động và thu hồi credential cũ. Với trường hợp xâm phạm đang diễn ra, việc chặn truy cập có thể cần ưu tiên hơn tính liên tục; quyết định do Incident Commander/Security Owner theo policy.

Không đưa secret vào incident ticket, chat hoặc log. Dùng secret manager và quy trình cấp phát đã được phê duyệt.

## 14. Giới hạn traffic bất thường hoặc lạm dụng

Traffic spike có thể do lỗi client, retry storm, crawler, bot hoặc hành vi lạm dụng. Các biện pháp có thể cân nhắc:

- Rate limit theo principal, tenant, route hoặc resource.
- Giới hạn concurrency và request body size.
- Áp dụng quota theo tier hoặc mức ưu tiên.
- Dùng WAF/bot control theo policy.
- Tạm thời chặn nguồn đã xác minh là độc hại.
- Giữ luồng giao dịch quan trọng và giảm chức năng ít ưu tiên.

Trước khi block, kiểm tra khả năng false positive, NAT/shared IP, khách hàng lớn và traffic từ partner. Ưu tiên giới hạn hẹp có thể điều chỉnh hơn là chặn toàn bộ dải mạng khi chưa đủ bằng chứng.

Theo dõi tỷ lệ request bị từ chối, business success rate và khiếu nại khách hàng. Rate limit cần có owner, thời hạn và tiêu chí gỡ.

## 15. Chuyển traffic hoặc failover sang vùng khác

Failover có thể giảm tác động khi một region hoặc cluster suy giảm, nhưng cũng có thể chuyển tải và rủi ro sang vùng nhận.

Trước khi failover:

- Xác minh vùng nguồn thực sự không thể phục vụ an toàn.
- Kiểm tra capacity, quota và dependency ở vùng nhận.
- Xác minh replication lag và consistency.
- Kiểm tra routing, DNS, certificate và secret.
- Xác định trạng thái write leader hoặc fencing.
- Đánh giá nguy cơ split-brain hoặc ghi đồng thời.
- Xác định cách failback và điều kiện chuyển lại.

Không failover chỉ vì một health check đơn lẻ thất bại nếu vùng nhận chưa sẵn sàng. Cũng không chuyển traffic trở lại ngay khi vùng nguồn có vẻ khỏe; cần quan sát, đồng bộ dữ liệu và kiểm tra điều kiện failback.

## 16. Bảo toàn bằng chứng trong khi giảm tác động

Containment không được phá hủy bằng chứng cần cho điều tra, audit hoặc security response. Trước khi thay đổi, nếu tình hình cho phép, ghi lại:

- Timestamp và timezone.
- Service, workload, instance, region và version.
- Config/release revision.
- Alert, metric, log, trace và event liên quan.
- Actor và thao tác đã thực hiện.
- Trạng thái trước/sau.
- Ticket, incident và change reference.
- Hash/checksum hoặc bản sao evidence theo policy.

Không trì hoãn hành động khẩn cấp chỉ để thu thập mọi bằng chứng nếu sự cố đang gây hại. Trong trường hợp đó, ghi lại lý do và thực hiện thu thập sau khi đã giới hạn được tác động.

Với sự cố bảo mật, tuân thủ chain of custody và quyền truy cập evidence theo quy trình tổ chức. Không sửa hoặc xóa log gốc để làm dashboard sạch hơn.

## 17. Quyền hạn, phê duyệt và hành động khẩn cấp

Runbook cần xác định hành động nào on-call được tự thực hiện, hành động nào cần Service Owner, Incident Commander hoặc Security Owner phê duyệt.

Một ma trận tham khảo:

| Hành động | Quyền có thể áp dụng | Kiểm soát |
|---|---|---|
| Drain một instance stateless | On-call theo runbook | Xác minh capacity và health |
| Tạm giảm concurrency worker | On-call/Service Owner | Theo dõi backlog và deadline |
| Tắt feature flag đã chuẩn bị | On-call được ủy quyền | Audit, scope và rollback path |
| Chuyển traffic region | Incident Commander/Service Owner | Kiểm tra capacity và consistency |
| Chuyển read-only mode | Service Owner/Incident Commander | Đánh giá business impact và thông báo |
| Revoke credential nghi bị lộ | Security Owner hoặc người được ủy quyền khẩn cấp | Rotate, kiểm tra dependency và audit |
| Xóa dữ liệu/message | Quy trình phê duyệt đặc biệt | Bảo toàn evidence, backup và reconciliation |

Quyền khẩn cấp cần được xác định trước, có phạm vi tối thiểu và được audit. Không đợi tìm người phê duyệt trong lúc sự cố đang lan rộng nếu policy đã trao quyền cho Incident Commander hoặc on-call.

Nếu hành động vượt quyền, người trực phải giữ trạng thái an toàn trong phạm vi được phép và escalation tới người có thẩm quyền. Không chia sẻ credential cá nhân hoặc dùng tài khoản chung để vượt kiểm soát.

## 18. Đánh giá rủi ro của chính biện pháp mitigation

Mỗi biện pháp tạm thời có thể tạo rủi ro mới. Trước khi áp dụng, đánh giá:

- Tác động lên người dùng không thuộc phạm vi sự cố.
- Capacity và failure mode của phần hệ thống còn lại.
- Dữ liệu hoặc giao dịch đang in-flight.
- Tính tương thích giữa version và schema.
- Khả năng khôi phục sau khi tháo biện pháp.
- Tín hiệu monitoring nào có thể bị suppress hoặc mất.
- Hệ thống nào cần cập nhật cấu hình đồng bộ.
- Khả năng automation lặp lại hoặc tạo trạng thái không nhất quán.

Ví dụ, tắt một consumer có thể bảo vệ database nhưng làm queue backlog vượt retention. Chuyển traffic sang region khác có thể làm region đó quá tải. Bật read-only mode có thể ngăn ghi sai nhưng khiến client retry liên tục nếu không nhận mã lỗi phù hợp.

Biện pháp cần được chọn theo tổng tác động, không chỉ lợi ích cục bộ của thành phần đang lỗi.

## 19. Thực hiện mitigation theo từng bước và xác minh

Không nên thực hiện nhiều thay đổi lớn cùng lúc nếu chưa cần thiết, vì sẽ khó biết biện pháp nào có hiệu quả hoặc gây tác động phụ.

Một chu trình kiểm soát:

1. Ghi trạng thái và metric baseline.
2. Xác định hành động, phạm vi, owner và người phê duyệt.
3. Kiểm tra precondition và đường quay lại.
4. Thực hiện thay đổi nhỏ nhất có thể.
5. Xác minh trạng thái cấu hình và runtime.
6. Quan sát SLI, business metric, dependency và error rate.
7. So sánh kết quả với tiêu chí thành công.
8. Tiếp tục, điều chỉnh hoặc rollback biện pháp.
9. Ghi lại quyết định và cập nhật incident timeline.

Nếu metric không cải thiện trong observation window đã định, không tiếp tục mở rộng biện pháp một cách tự động. Đánh giá giả thuyết và escalation khi cần.

## 20. Quản lý biện pháp tạm thời như một thay đổi có thời hạn

Mỗi mitigation cần một record để tránh bị quên sau khi incident kết thúc:

| Trường | Nội dung |
|---|---|
| Incident ID | Sự cố liên quan |
| Action ID | Định danh biện pháp |
| Scope | Service, region, workload, tenant hoặc feature |
| Reason | Lý do và tác động cần giảm |
| Owner | Người/nhóm chịu trách nhiệm |
| Approved by | Người phê duyệt theo policy |
| Started at | Thời điểm bắt đầu |
| Review at | Thời điểm phải đánh giá lại |
| Expiry / target removal | Thời điểm hoặc điều kiện dự kiến gỡ |
| Success criteria | Tín hiệu chứng minh biện pháp có hiệu quả |
| Residual risk | Rủi ro còn lại |
| Rollback/removal plan | Cách tháo hoặc hoàn tác biện pháp |
| Permanent fix reference | Ticket/change xử lý nguyên nhân gốc |

Không để mitigation tồn tại vô thời hạn. Nếu chưa thể gỡ, owner cần gia hạn có lý do, đánh giá lại rủi ro và xin phê duyệt theo policy.

## 21. Giao tiếp với khách hàng và các nhóm liên quan

Thông báo sự cố nên mô tả tác động và hành động đang thực hiện bằng ngôn ngữ rõ ràng:

- Dịch vụ hoặc chức năng nào bị ảnh hưởng.
- Nhóm khách hàng hoặc khu vực nào bị ảnh hưởng nếu đã xác minh.
- Hành vi người dùng có thể gặp.
- Workaround an toàn nếu có.
- Biện pháp giảm tác động đang áp dụng.
- Tác động phụ hoặc giới hạn còn tồn tại.
- Thời điểm cập nhật tiếp theo.

Không công bố nguyên nhân chưa xác minh hoặc chi tiết bảo mật nhạy cảm. Nếu mitigation làm tắt một chức năng, cần nói rõ chức năng nào bị giới hạn và cách khách hàng kiểm tra trạng thái giao dịch.

Nội bộ cần thông báo tới on-call, service owner, dependency owner, security, support desk và vendor theo phạm vi. Một incident record duy nhất nên giữ timeline, quyết định và owner để tránh các nhóm có thông tin mâu thuẫn.

## 22. Điều kiện tháo bỏ containment và mitigation

Không tháo biện pháp chỉ vì alert đã hết firing hoặc một dashboard chuyển xanh. Cần xác minh nguyên nhân và trạng thái hệ thống.

Điều kiện gỡ có thể gồm:

- Permanent fix đã được triển khai hoặc nguyên nhân đã được loại bỏ.
- Test và canary xác nhận hành vi đúng.
- SLI và business metric ổn định qua observation window.
- Dữ liệu được đối chiếu và không còn sai lệch chưa xử lý.
- Dependency và capacity đã sẵn sàng.
- Credential/session cũ đã được thu hồi hoặc hết hiệu lực.
- Backlog được xử lý hoặc có kế hoạch replay.
- Owner và approver đồng ý tháo theo policy.
- Có kế hoạch gỡ theo từng bước và khả năng quay lại mitigation nếu cần.

Tháo dần theo phạm vi nhỏ, quan sát sau mỗi bước. Ví dụ, tăng concurrency worker từ mức thấp lên từng nấc; mở feature flag cho cohort nhỏ trước; chuyển traffic từng phần sau khi xác minh replication.

Nếu triệu chứng quay lại, áp dụng lại containment đã chuẩn bị và đánh giá nguyên nhân. Không coi việc gỡ mitigation thành công một lần là bằng chứng hệ thống đã ổn định lâu dài.

## 23. Ví dụ: giảm tác động khi dependency thanh toán suy giảm

Payment provider bắt đầu timeout và tỷ lệ giao dịch thành công giảm. Retry từ nhiều service làm request rate tăng nhanh hơn năng lực provider.

Nhóm có thể thực hiện:

1. Incident Commander xác nhận phạm vi và giao owner cho payment flow.
2. Giảm retry theo policy, áp dụng backoff và giới hạn concurrency.
3. Mở circuit breaker cho thao tác không thể hoàn tất an toàn.
4. Giữ request có idempotency key và trạng thái pending để tra cứu sau.
5. Tạm dừng batch reconciliation không khẩn cấp nếu chúng làm tăng tải provider.
6. Hiển thị trạng thái giao dịch đang xử lý thay vì báo thành công giả.
7. Liên hệ provider theo kênh hỗ trợ và thu thập request reference.
8. Theo dõi success rate, timeout, pending transaction và duplicate rate.
9. Khi provider phục hồi, kiểm tra trạng thái giao dịch trước khi retry.
10. Xử lý giao dịch chưa rõ kết quả qua reconciliation.

Biện pháp này giảm tải và tránh giao dịch trùng, nhưng không tự giải quyết các giao dịch đã ở trạng thái unknown. Permanent fix có thể là sửa timeout/retry policy hoặc thay đổi adapter; recovery cần đối soát trạng thái provider.

## 24. Ví dụ: cô lập consumer gây ghi dữ liệu sai

Một phiên bản consumer mới xử lý một loại event sai schema và cập nhật trạng thái đơn hàng không chính xác.

Kế hoạch ứng phó:

1. Pause consumer group hoặc routing riêng loại event bị ảnh hưởng.
2. Giữ message và offset; không purge queue.
3. Xác định version consumer, schema version và khoảng thời gian phát sinh.
4. Tạm dừng writer liên quan nếu tiếp tục ghi làm tăng sai lệch.
5. Đối chiếu event source, audit record và dữ liệu đã commit.
6. Chuyển message lỗi vào quarantine/dead-letter theo policy có thể replay.
7. Triển khai consumer đã sửa và kiểm thử trên dữ liệu đại diện.
8. Replay từng phần với idempotency và theo dõi business invariant.
9. Xác minh dữ liệu trước khi mở lại toàn bộ consumer.

Không được chỉ rollback binary nếu message đã được xử lý theo schema mới hoặc database đã nhận trạng thái sai. Cần kế hoạch repair/replay và xác minh dữ liệu.

## 25. Ví dụ: xử lý credential bị nghi xâm phạm

Một token của service account xuất hiện trong log truy cập bất thường. Nhóm cần giới hạn khả năng sử dụng token trong khi điều tra:

1. Security Owner/Incident Commander xác định principal, scope và workload phụ thuộc.
2. Thu thập audit event và request metadata theo quy trình evidence.
3. Thu hồi hoặc rotate token theo emergency credential procedure.
4. Cấp credential mới qua secret manager và cập nhật workload được phép.
5. Xác minh workload hoạt động bằng credential mới.
6. Kiểm tra session hoặc token dẫn xuất còn hiệu lực và revoke theo policy.
7. Theo dõi audit log để phát hiện hoạt động bất thường tiếp tục.
8. Đánh giá dữ liệu hoặc tài nguyên có thể đã bị truy cập.
9. Giữ incident mở cho tới khi phạm vi và hành động tiếp theo được xác định.

Nếu rotate gây gián đoạn dependency, cần ưu tiên theo rủi ro đã được Security Owner đánh giá. Không trì hoãn thu hồi credential đang bị lạm dụng chỉ để giữ mọi chức năng hoạt động.

## 26. Những lỗi thường gặp

- **Chờ permanent fix mới hành động:** tác động tiếp tục lan rộng trong lúc điều tra.
- **Cô lập quá rộng:** một thành phần lỗi làm gián đoạn toàn bộ service.
- **Cô lập quá hẹp:** credential hoặc dữ liệu dùng chung vẫn bị ảnh hưởng.
- **Không đánh giá capacity sau failover:** vùng nhận trở thành điểm quá tải mới.
- **Retry liên tục khi dependency lỗi:** tạo retry storm và tăng outage.
- **Purge queue để giảm backlog:** mất giao dịch hoặc bằng chứng cần replay.
- **Tắt feature flag mà không kiểm tra in-flight operation:** side effect vẫn xảy ra sau khi flag đã tắt.
- **Chuyển read-only nhưng không thông báo client:** client retry hoặc hiểu nhầm giao dịch thành công.
- **Rotate secret không theo thứ tự:** workload hợp lệ bị mất kết nối hoặc credential cũ vẫn còn hiệu lực.
- **Không giữ evidence:** khó xác định nguyên nhân và phạm vi ảnh hưởng.
- **Không đặt expiry cho mitigation:** biện pháp tạm thời trở thành cấu hình vĩnh viễn.
- **Tháo mitigation quá sớm:** triệu chứng quay lại khi tải tăng.
- **Không có owner:** không ai chịu trách nhiệm review và gỡ biện pháp.
- **Đánh dấu incident resolved sau mitigation:** nguyên nhân và action item vẫn còn.

## 27. Đưa containment và mitigation vào Operational Readiness Review

ORR cần xác nhận dịch vụ có phương án giới hạn tác động cho các failure mode quan trọng và đội trực biết cách thực hiện.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Failure scenarios | Các tình huống cần containment đã được xác định chưa? | Risk register, dependency map và incident scenario |
| Blast radius | Có xác định được workload, tenant, region và data scope không? | Runtime inventory và impact map |
| Available controls | Có thể drain, rate limit, pause, read-only, failover hoặc revoke không? | Runbook, feature flag/config và permission |
| Safety | Hành động có precondition, giới hạn và rollback path không? | Change record, test result và approval matrix |
| Data integrity | Có bảo vệ transaction, message, checkpoint và evidence không? | Reconciliation plan, backup và audit trail |
| Security | Credential compromise và access containment được xử lý thế nào? | Emergency rotation procedure và access audit |
| Observability | Có thể xác minh mitigation đã có hiệu lực không? | SLI dashboard, business metric, log và trace |
| Ownership | Ai ra quyết định và ai theo dõi biện pháp tạm thời? | Incident RACI, on-call roster và action owner |
| Expiry/removal | Có review date, expiry và điều kiện gỡ không? | Mitigation record và expiry reminder |
| Communication | Khách hàng và dependency owner được thông báo ra sao? | Status update template và contact tree |
| Exercise | Nhóm đã diễn tập containment chưa? | Tabletop, game day và exercise findings |

Trước buổi review, Service Owner nên chuẩn bị ít nhất một runbook cho failure mode có tác động cao, ví dụ dependency outage, bad release, queue poison message hoặc credential compromise. Cần chứng minh thao tác được thực hiện bởi người có quyền, có thể xác minh kết quả và không phá hủy dữ liệu cần phục hồi.

Nếu một biện pháp chưa thể tự động hóa hoặc chưa được kiểm thử, ghi rõ giới hạn, người có thể thực hiện, thời gian cần thiết và rủi ro còn lại. Không xem một lệnh được ghi trong tài liệu là bằng chứng biện pháp đã sẵn sàng.

## 28. Checklist chuẩn bị containment và mitigation

1. Failure mode và mục tiêu giảm tác động đã được xác định.
2. Blast radius gồm service, workload, region, tenant, data và dependency đã được mô tả.
3. Biện pháp containment/mitigation có scope tối thiểu và owner.
4. Precondition, quyền thực hiện và approval path đã rõ.
5. Có thể xác minh biện pháp đã có hiệu lực bằng runtime state và telemetry.
6. Đã đánh giá tác động phụ lên capacity, backlog, data consistency và người dùng khác.
7. Có phương án bảo vệ transaction, message, checkpoint và evidence.
8. Retry, rate limit, circuit breaker và queue controls có giới hạn được kiểm thử.
9. Degraded/read-only mode và feature flag có semantics nghiệp vụ rõ.
10. Credential rotation/revocation có thứ tự, owner và dependency validation.
11. Failover có kiểm tra capacity, replication, fencing và failback.
12. Mitigation record có reason, incident ID, owner, approval, start time và review/expiry.
13. Có điều kiện dừng, rollback hoặc escalation khi mitigation gây tác động phụ.
14. Có kế hoạch permanent fix và recovery riêng.
15. Điều kiện tháo mitigation được xác định và có thể xác minh.
16. Hành động, quyết định và evidence được ghi trong incident timeline/audit trail.
17. Người trực đã diễn tập các tình huống quan trọng và biết giới hạn quyền của mình.
18. ORR ghi nhận khoảng trống, residual risk và người chấp nhận rủi ro.

Chuẩn bị containment và mitigation trước khi sự cố xảy ra giúp nhóm giảm tác động trong khoảng thời gian chưa thể sửa triệt để. Khi phạm vi được giới hạn, dữ liệu và bằng chứng được bảo vệ, hành động có owner và điều kiện tháo bỏ rõ ràng, đội vận hành có thể duy trì phần dịch vụ an toàn, điều tra nguyên nhân và phục hồi production theo từng bước có kiểm chứng.
