# Thu dọn phiên bản lỗi và ghi nhận nguyên nhân sau khi dịch vụ ổn định

Khi một bản phát hành gây sự cố, ưu tiên đầu tiên là khôi phục dịch vụ và hạn chế tác động đến người dùng. Việc chuyển traffic về phiên bản trước, tắt feature flag hoặc phát hành bản sửa có thể giúp hệ thống hoạt động trở lại. Tuy nhiên, sau khi dịch vụ đã ổn định vẫn còn công việc quan trọng: thu dọn trạng thái triển khai còn sót, xử lý tài nguyên tạm, bảo toàn bằng chứng và ghi nhận nguyên nhân để giảm khả năng sự cố lặp lại.

Thu dọn quá sớm có thể xóa mất artifact, log, cấu hình hoặc dữ liệu cần cho điều tra. Thu dọn không đầy đủ có thể để lại route trỏ đến phiên bản lỗi, worker cũ tiếp tục chạy, feature flag bật nhầm hoặc tài nguyên tạm phát sinh chi phí và rủi ro bảo mật. Báo cáo nguyên nhân sơ sài có thể biến sự cố thành một lần sửa nóng mà tổ chức không học được điều gì.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này nối rollback/roll-forward với xác minh sau phát hành, quản lý artifact, cấu hình và vận hành hệ thống. Mục tiêu là chỉ bắt đầu cleanup khi đã có bằng chứng dịch vụ ổn định, giữ lại thông tin cần điều tra, loại bỏ tài nguyên lỗi theo thứ tự an toàn và chuyển kết quả điều tra thành hành động cải thiện có người chịu trách nhiệm.

## 1. Phân biệt khôi phục dịch vụ, thu dọn và học sau sự cố

Ba hoạt động này liên quan nhưng có mục tiêu và thời điểm khác nhau:

- **Khôi phục dịch vụ (recovery):** đưa hệ thống về trạng thái có thể phục vụ người dùng với mức chất lượng chấp nhận được. Ví dụ rollback artifact, chuyển traffic, tắt feature flag hoặc phát hành bản sửa.
- **Thu dọn sau sự cố (cleanup):** loại bỏ hoặc vô hiệu hóa trạng thái tạm và tài nguyên không còn cần thiết sau khi đường phục vụ ổn định. Ví dụ xóa route canary, dừng worker lỗi hoặc giải phóng môi trường preview.
- **Rà soát sau sự cố (post-incident review):** dựng lại timeline, phân tích nguyên nhân và yếu tố góp phần, ghi nhận tác động, rồi tạo hành động phòng ngừa và phát hiện sớm.

Recovery thường cần được thực hiện khẩn cấp. Cleanup và review cần được tiến hành có kiểm soát sau khi rủi ro tức thời đã được xử lý. Không nên coi việc rollback thành công là dấu hiệu mọi công việc của incident đã hoàn tất.

## 2. Khi nào dịch vụ được xem là ổn định?

Một lần health check thành công hoặc vài request trả HTTP 200 chưa đủ để xác nhận dịch vụ đã ổn định. Cần xác định tiêu chí dựa trên SLO, hành trình nghiệp vụ và loại sự cố.

Các bằng chứng có thể gồm:

- Tỷ lệ request lỗi đã trở về trong ngưỡng cho phép.
- p95/p99 latency ổn định trong cửa sổ quan sát đã định.
- Throughput và tỷ lệ giao dịch thành công trở lại mức kỳ vọng.
- Các replica phục vụ đều Ready và chạy đúng revision đã chọn.
- Queue lag giảm về mức có thể kiểm soát; tuổi message cũ nhất không tiếp tục tăng.
- Dependency quan trọng không còn timeout hoặc saturation bất thường.
- Không còn giao dịch trùng, mất dữ liệu hoặc sai lệch nghiệp vụ mới phát sinh.
- Alert nghiêm trọng đã được xử lý hoặc có owner theo dõi.
- Traffic đã được định tuyến đúng về phiên bản đang phục vụ.
- Các job nền và consumer cần thiết đã hoạt động đúng.

Cửa sổ ổn định phải đủ dài để bao phủ chu kỳ tải và hành vi liên quan. Một API có thể hồi phục nhanh nhưng queue worker cần thêm thời gian để xử lý backlog. Một lỗi thanh toán có thể chỉ lộ ra khi giao dịch được đối soát. Hãy định nghĩa tiêu chí trước hoặc trong incident và ghi rõ ai xác nhận trạng thái ổn định.

## 3. Giữ bằng chứng trước khi cleanup

Trước khi xóa hoặc tái sử dụng tài nguyên, cần lưu lại bằng chứng giúp điều tra. Những dữ liệu thường hữu ích:

- Release ID, commit SHA, artifact digest và image tag.
- Deployment manifest, values, cấu hình và feature flag tại thời điểm xảy ra lỗi.
- Timeline của deploy, rollout, traffic shift, alert, rollback và recovery.
- Log ứng dụng, log nền tảng, event Kubernetes và audit log.
- Metrics và trace theo revision, region, endpoint hoặc tenant.
- Trạng thái replica, route, load balancer, queue và dependency.
- Kết quả smoke test, health check và business reconciliation.
- Nội dung migration, script hoặc pipeline liên quan.
- Quyết định vận hành, người thực hiện và thời điểm.

Bảo toàn bằng chứng không có nghĩa giữ mọi dữ liệu vô thời hạn. Cần áp dụng retention và quyền truy cập theo chính sách. Redact secret, token, dữ liệu cá nhân và thông tin nhạy cảm trước khi chia sẻ rộng. Không ghi credential thô vào báo cáo incident.

## 4. Xác định phiên bản đang phục vụ và phiên bản cần giữ

Sau rollback hoặc roll-forward, hãy xác định trạng thái thực tế ở mọi nơi:

- Artifact digest nào đang nhận traffic?
- Revision nào còn chạy nhưng không nhận traffic?
- Có instance cũ hoặc pod lỗi còn tồn tại không?
- Route, service selector hoặc load balancer đang trỏ đến nhóm nào?
- Canary weight đã về 0 hay đã được gỡ?
- Feature flag nào đã tắt hoặc thay đổi?
- Worker, cron job và consumer nào đang xử lý dữ liệu?
- Phiên bản nào là known-good để có thể tái triển khai?

Không dựa vào nhãn latest hoặc tên tag mutable để xác định artifact. Dùng digest hoặc release ID bất biến. Lưu lại phiên bản lỗi và phiên bản phục hồi trong release record để việc điều tra và tái hiện có thể thực hiện được.

## 5. Trình tự cleanup an toàn

Một trình tự tổng quát:

1. Xác nhận incident đã qua giai đoạn khẩn cấp và có người chịu trách nhiệm cleanup.
2. Chốt revision và artifact hiện đang phục vụ.
3. Lưu bằng chứng, cấu hình và trạng thái cần điều tra.
4. Đóng băng hoặc vô hiệu hóa đường triển khai đang gây lỗi để tránh tự động phát hành lại.
5. Xác minh traffic không còn đi vào phiên bản lỗi.
6. Dừng worker, job hoặc consumer lỗi theo cách không làm mất message đang xử lý.
7. Gỡ route, canary rule, preview endpoint hoặc tài nguyên tạm không còn cần.
8. Thu dọn replica, pod, task hoặc VM lỗi sau khi xác minh không còn vai trò phục hồi.
9. Xử lý feature flag, config và secret liên quan.
10. Kiểm tra database, queue, cache và dữ liệu do phiên bản lỗi tạo ra.
11. Đối soát chi phí, quota, tài nguyên và cảnh báo.
12. Ghi nhận kết quả cleanup và chuyển sang post-incident review.

Thứ tự cụ thể tùy nền tảng. Không thực hiện một thao tác xóa chỉ vì tài nguyên có tên phiên bản lỗi; hãy kiểm tra selector, traffic, dependency và vai trò rollback trước.

## 6. Thu dọn routing và traffic rules

Sau canary hoặc blue-green deployment, hệ thống có thể còn nhiều cấu hình định tuyến:

- Canary weight hoặc traffic split.
- Load balancer target group.
- Ingress, gateway hoặc service mesh route.
- DNS record và endpoint tạm.
- Sticky session hoặc cookie gắn với revision.
- Rule theo header, tenant hoặc feature flag.
- Preview URL hoặc route dành cho QA.

Cần xác minh traffic thực tế chứ không chỉ nhìn cấu hình khai báo. Một rule cũ có thể còn cache ở gateway hoặc DNS; một client có thể giữ cookie chọn revision; một service mesh có thể áp dụng policy từ controller khác.

Sau khi xác nhận phiên bản lỗi không còn nhận traffic, gỡ rule tạm theo change record. Kiểm tra lại bằng request có định danh revision hoặc trace để xác nhận traffic đi đúng đích. Giữ lại bản cấu hình trước/sau để phục vụ audit.

## 7. Thu dọn replica, pod, task và compute resources

Một rollout thất bại có thể để lại ReplicaSet cũ, pod crash-loop, VM, task hoặc node được cấp tạm. Những tài nguyên này có thể tiêu thụ CPU, memory, IP, storage và quota.

Trước khi xóa:

- Kiểm tra tài nguyên có đang nhận traffic hoặc xử lý message không.
- Xác nhận replica phục vụ đã đủ và đúng revision.
- Kiểm tra có job hoặc transaction đang chạy dở không.
- Giữ artifact và metadata cần cho điều tra.
- Xác nhận tài nguyên không phải rollback target hoặc standby cần thiết.
- Kiểm tra volume có chứa dữ liệu cần giữ không.

Với Kubernetes, có thể cần xem Deployment, ReplicaSet, Pod, Job, CronJob, PVC và Event. Không xóa PVC hoặc volume chỉ vì pod lỗi; volume có thể chứa dữ liệu bền vững. Không xóa ReplicaSet ngay nếu chính sách rollout history cần giữ revision trước để rollback hoặc điều tra.

Sau cleanup, xác minh số replica thực tế, quota và trạng thái scheduler. Ghi lại resource ID đã xóa hoặc giữ lại.

## 8. Xử lý worker, queue và background jobs

Một phiên bản lỗi có thể đã đưa message vào queue, xử lý một phần transaction hoặc khởi chạy job nền. Chuyển traffic HTTP về phiên bản cũ không dừng mọi tác động này.

Cần kiểm tra:

- Consumer nào đang chạy revision lỗi?
- Có message bị retry hoặc chuyển vào dead-letter queue không?
- Có message đang được xử lý khi dừng worker không?
- Job có thể chạy lặp và tạo side effect trùng không?
- CronJob hoặc scheduled task có được kích hoạt từ revision lỗi không?
- Backlog có tăng do worker bị dừng không?
- Event đã phát có cần replay hoặc đối soát không?

Dừng worker theo cơ chế graceful shutdown nếu có thể: ngừng nhận việc mới, hoàn tất hoặc trả lại công việc đang xử lý, rồi mới kết thúc process. Kiểm tra idempotency trước khi replay message. Không xóa queue hoặc DLQ để làm dashboard trông sạch hơn; cần xác định và xử lý message theo runbook.

## 9. Xử lý feature flag và cấu hình tạm

Feature flag có thể đã được bật cho canary, một nhóm tenant hoặc một tỷ lệ người dùng. Sau incident, cần:

- Xác định flag nào đã được thay đổi.
- Ghi lại giá trị trước, trong và sau incident.
- Tắt hoặc đặt lại flag theo quyết định đã được xác nhận.
- Kiểm tra mọi region và cache của flag service.
- Xác minh ứng dụng đã nhận cấu hình mới.
- Gỡ flag thử nghiệm hết hạn sau khi không còn code hoặc cohort phụ thuộc.
- Ghi owner và ngày dự kiến xóa flag.

Không xóa flag ngay khi tắt. Flag có thể là kill switch hoặc cần cho một lần rollout tiếp theo. Chỉ xóa sau khi xác minh code path, cấu hình và dữ liệu không còn phụ thuộc. Với cấu hình tạm, phân biệt giá trị phục hồi với giá trị chuẩn để tránh một lần deploy sau đưa lỗi trở lại.

## 10. Artifact lỗi cần được quarantine, không xóa vội

Artifact hoặc container image gây lỗi nên được đánh dấu rõ ràng để không được promote hoặc deploy lại. Tuy nhiên, xóa ngay artifact có thể làm mất bằng chứng quan trọng.

Một quy trình phù hợp:

1. Ghi nhận digest, source revision, builder và pipeline run.
2. Gắn trạng thái hoặc metadata quarantine/blocked trong registry hoặc release catalog.
3. Chặn pipeline promotion và deploy đối với digest đó.
4. Giữ artifact theo retention phục vụ điều tra, audit hoặc tái hiện.
5. Xác định các môi trường khác có đang dùng cùng digest không.
6. Sau khi kết thúc thời hạn điều tra và retention, mới quyết định xóa theo policy.

Không chỉ dựa vào tag để quarantine vì một tag có thể bị thay đổi hoặc trỏ đến digest khác. Policy nên áp dụng theo digest bất biến và release identity. Nếu artifact chứa secret hoặc mã độc, việc lưu giữ phải được cô lập và kiểm soát truy cập.

## 11. Secret, credential và quyền tạm thời

Trong lúc xử lý sự cố, nhóm có thể cấp thêm credential, role hoặc quyền khẩn cấp. Sau khi dịch vụ ổn định, cần kiểm tra:

- Token ngắn hạn đã hết hạn chưa.
- Session hoặc credential có thể thu hồi đã được thu hồi chưa.
- Role tạm thời có được gỡ hoặc thu hẹp không.
- Secret có nguy cơ lộ trong log hoặc artifact không.
- Signing key, deploy key hoặc database password có cần rotation không.
- Quyền break-glass có được ghi audit và đóng lại không.
- Runner hoặc host nghi ngờ bị xâm nhập đã được cô lập chưa.

Không thu hồi credential đang cần cho hệ thống phục hồi trước khi xác minh phụ thuộc. Nếu secret bị lộ, ưu tiên thu hồi hoặc xoay vòng theo incident runbook, đồng thời cập nhật consumer và kiểm tra credential mới hoạt động. Không để quyền khẩn cấp tồn tại vô thời hạn.

## 12. Database migration và dữ liệu do phiên bản lỗi tạo ra

Cleanup code hoặc pod không sửa được dữ liệu đã ghi. Cần phân loại thay đổi dữ liệu:

- Schema có được mở rộng hay thu hẹp?
- Migration đã chạy đến bước nào?
- Phiên bản hiện tại có đọc được dữ liệu mới không?
- Có bản ghi sai, thiếu, trùng hoặc không nhất quán không?
- Có giao dịch hợp lệ phát sinh sau điểm backup không?
- Consumer hoặc job nền đã phát event nào?
- Có side effect ở hệ thống ngoài như thanh toán hoặc gửi thông báo không?

Không chạy migration down một cách tự động chỉ vì rollback code. Migration đảo ngược có thể xóa dữ liệu mới hoặc không khôi phục được thông tin đã biến đổi. Ưu tiên đánh giá tương thích, forward-fix hoặc phục hồi chọn lọc. Nếu cần restore/PITR, xác định rõ giao dịch hợp lệ sẽ mất và kế hoạch tái tạo/đối soát.

Sau khi sửa dữ liệu, lưu số lượng bản ghi, checksum hoặc truy vấn đối soát phù hợp và người xác nhận kết quả. Tránh đưa dữ liệu nhạy cảm vào báo cáo postmortem.

## 13. Cache, CDN và trạng thái phía client

Sau khi đổi phiên bản hoặc cấu hình, cache có thể giữ dữ liệu từ revision lỗi:

- Application cache hoặc distributed cache.
- CDN và reverse proxy cache.
- DNS cache.
- Browser cache và service worker.
- Session hoặc sticky routing state.
- Feature flag cache.
- Cached schema hoặc serialized object.

Không xóa toàn bộ cache một cách tùy tiện. Cache flush diện rộng có thể tạo cache stampede và làm database quá tải. Xác định keyspace, TTL, versioning và phạm vi bị ảnh hưởng trước khi invalidation.

Nếu client giữ session hoặc cookie trỏ đến revision lỗi, cần kiểm tra routing và tương thích. Với schema cache hoặc serialized payload, phải bảo đảm phiên bản phục hồi có thể đọc dữ liệu còn tồn tại hoặc có cơ chế chuyển đổi.

## 14. Thu dọn môi trường preview và tài nguyên thử nghiệm

Incident có thể tạo ra môi trường tạm để tái hiện hoặc xác minh lỗi. Sau khi không còn cần, cần thu dọn có kiểm soát:

- Preview namespace hoặc ephemeral environment.
- Test database và snapshot tạm.
- Load balancer target, DNS record và ingress.
- Temporary secret, service account và role.
- Object storage bucket hoặc file dump.
- Runner, VM và network rule.
- Log bundle hoặc artifact điều tra theo retention.
- Quota, IP và volume đã cấp.

Trước khi xóa, xác nhận môi trường không còn là bản phục hồi hoặc nguồn bằng chứng duy nhất. Nếu giữ lại để điều tra, gắn owner, lý do, ngày hết hạn và quyền truy cập. Mọi tài nguyên tạm nên có TTL hoặc ticket cleanup để không bị bỏ quên.

## 15. Xác minh sau cleanup

Sau khi thu dọn, cần chạy một vòng xác minh:

1. Kiểm tra route và traffic chỉ đến revision được phê duyệt.
2. Kiểm tra replica, task và worker đang phục vụ.
3. Xác minh không còn pod lỗi hoặc job không mong muốn.
4. Kiểm tra queue backlog, retry và DLQ.
5. Xác minh feature flag và config ở mọi môi trường/region liên quan.
6. Kiểm tra credential và role tạm đã hết hạn hoặc được thu hồi.
7. Chạy smoke test kỹ thuật và nghiệp vụ.
8. So sánh latency, error rate, throughput và saturation với SLO.
9. Đối soát giao dịch, dữ liệu và side effect nếu có.
10. Kiểm tra chi phí, quota và tài nguyên còn tồn tại.
11. Ghi nhận cleanup result và ngoại lệ còn mở.

Nếu cleanup làm thay đổi routing hoặc tài nguyên, cần theo dõi metric sau thao tác để phát hiện tác động phụ. Đừng đóng incident chỉ vì danh sách tài nguyên đã sạch; dịch vụ và dữ liệu vẫn phải đạt tiêu chí vận hành.

## 16. Phân biệt nguyên nhân gốc và yếu tố góp phần

Root cause analysis (RCA) tìm hiểu cơ chế khiến sự cố xảy ra và vì sao các lớp phòng vệ không ngăn được hoặc không phát hiện đủ sớm. Một sự cố thường không có duy nhất một nguyên nhân đơn giản.

Ví dụ, một bản deploy gây tăng lỗi có thể liên quan đến nhiều yếu tố:

- Code mới xử lý một kiểu payload chưa được test.
- Contract test không có fixture của consumer cũ.
- Canary chỉ chạy trong thời gian quá ngắn.
- Alert chỉ theo dõi HTTP 5xx, không theo dõi lỗi nghiệp vụ.
- Deployment pipeline cho phép rollout tiếp tục dù guardrail đã xấu.
- Runbook không nêu rõ cách dừng consumer.

Phân biệt:

- **Trigger:** sự kiện trực tiếp làm sự cố bắt đầu, chẳng hạn deploy revision mới.
- **Root cause / causal mechanism:** cơ chế kỹ thuật hoặc quy trình khiến trigger tạo ra tác động.
- **Contributing factors:** điều kiện làm sự cố dễ xảy ra hơn hoặc tăng phạm vi ảnh hưởng.
- **Detection gap:** lý do hệ thống không phát hiện hoặc cảnh báo đủ sớm.
- **Recovery gap:** yếu tố làm quá trình khôi phục chậm hoặc khó khăn.

Ghi nhận tất cả lớp liên quan giúp hành động khắc phục nhắm vào hệ thống và kiểm soát, thay vì chỉ sửa dòng code gần nhất.

## 17. Dựng timeline từ bằng chứng

Timeline là nền tảng để phân tích incident. Nên ghi mốc thời gian theo cùng timezone hoặc chuẩn hóa UTC:

- Thay đổi được tạo, review và merge.
- Pipeline bắt đầu và hoàn tất build.
- Artifact được ký, lưu và promote.
- Deployment bắt đầu.
- Phiên bản mới nhận traffic.
- Metric đầu tiên lệch baseline.
- Alert được kích hoạt và người trực nhận biết.
- Incident được khai báo và phạm vi ảnh hưởng được xác định.
- Rollout bị pause, traffic được chuyển hoặc flag bị tắt.
- Rollback/roll-forward hoàn tất.
- Health check và business verification đạt.
- Cleanup bắt đầu và kết thúc.

Phân biệt timestamp của sự kiện với timestamp ingestion của log. Đồng hồ máy có thể lệch; dùng hệ thống timestamp chuẩn và ghi nguồn. Nếu chưa chắc mốc nào chính xác, đánh dấu ước lượng thay vì trình bày như dữ kiện chắc chắn.

## 18. Đánh giá tác động và phạm vi ảnh hưởng

Post-incident review cần ghi rõ người dùng và hệ thống bị ảnh hưởng:

- Thời gian bắt đầu và kết thúc.
- Dịch vụ, region, tenant hoặc nhóm người dùng liên quan.
- Tỷ lệ request/giao dịch bị lỗi.
- Số bản ghi hoặc message bị ảnh hưởng.
- Tác động đến doanh thu, fulfillment hoặc quy trình.
- Dữ liệu có bị mất, trùng hoặc sai lệch không.
- Side effect bên ngoài có cần compensation không.
- Có vi phạm SLO hoặc error budget không.
- Những hệ thống downstream bị ảnh hưởng.

Không đưa số liệu ước tính thành số liệu chính xác. Ghi rõ phương pháp tính, nguồn và giới hạn. Nếu số liệu còn đang được đối soát, ghi trạng thái chưa hoàn tất và người chịu trách nhiệm cập nhật.

## 19. Phân tích blameless

Một postmortem blameless tập trung vào điều kiện và quyết định trong hệ thống, không quy lỗi cá nhân. Người thực hiện thường hành động dựa trên thông tin, công cụ, thời gian và áp lực họ có tại thời điểm đó.

Thay vì viết “người vận hành quên kiểm tra”, hãy hỏi:

- Quy trình có nêu rõ bước kiểm tra không?
- Dashboard có hiển thị tín hiệu cần thiết không?
- Người trực có thể nhận biết trạng thái đúng không?
- Có áp lực thời gian hoặc thiếu thông tin không?
- Pipeline có cho phép bỏ qua guardrail không?
- Runbook có được cập nhật và diễn tập không?
- Quyền và trách nhiệm có rõ ràng không?

Blameless không có nghĩa bỏ qua trách nhiệm. Cần xác định owner cho hành động cải thiện, nhưng mục tiêu là thay đổi quy trình, công cụ, kiểm soát và thiết kế để giảm khả năng lỗi tương tự xảy ra.

## 20. Dùng 5 Whys và sơ đồ nguyên nhân có giới hạn

5 Whys giúp đào sâu từ triệu chứng đến các điều kiện hệ thống. Ví dụ:

1. Vì sao payment request timeout? Vì database connection pool cạn.
2. Vì sao pool cạn? Vì phiên bản mới mở kết nối bổ sung cho mỗi retry.
3. Vì sao retry tạo nhiều kết nối? Vì backoff và giới hạn concurrency không được cấu hình.
4. Vì sao test không phát hiện? Vì load test không mô phỏng dependency lỗi và retry burst.
5. Vì sao rollout không dừng? Vì guardrail chỉ theo dõi HTTP error, không theo dõi connection saturation.

Kết quả không nên dừng ở một câu trả lời đơn lẻ. Có thể dùng sơ đồ nguyên nhân để nhóm các yếu tố theo code, dữ liệu, hạ tầng, quy trình, quan sát và con người. Kiểm tra mỗi giả thuyết bằng log, metric, trace, cấu hình hoặc phỏng vấn người tham gia.

5 Whys không phải bằng chứng tự thân. Nếu chuỗi câu hỏi dựa trên giả định sai, nó có thể tạo một câu chuyện nghe hợp lý nhưng không đúng. Ghi rõ bằng chứng hỗ trợ và phần còn chưa chắc chắn.

## 21. Cấu trúc một post-incident report

Một báo cáo có thể có các phần:

1. **Summary:** mô tả ngắn điều đã xảy ra và trạng thái hiện tại.
2. **Severity and impact:** mức độ, thời gian, dịch vụ và người dùng bị ảnh hưởng.
3. **Detection:** cách sự cố được phát hiện và thời gian phát hiện.
4. **Timeline:** các mốc kỹ thuật và quyết định quan trọng.
5. **Technical details:** revision, artifact digest, config, dependency và log/trace liên quan.
6. **Trigger and causes:** trigger, cơ chế nguyên nhân và yếu tố góp phần.
7. **Response:** biện pháp containment, rollback/roll-forward và recovery.
8. **Cleanup:** tài nguyên đã dọn, artifact đã quarantine và ngoại lệ còn mở.
9. **What went well:** kiểm soát hoặc hành động đã giúp giảm tác động.
10. **What made it harder:** khoảng trống trong phát hiện, điều tra hoặc phục hồi.
11. **Action items:** hành động, owner, priority, due date và cách xác minh.
12. **Follow-up:** thời điểm review lại và bằng chứng hoàn tất.

Báo cáo nên đủ chi tiết để người không tham gia incident hiểu được sự kiện, nhưng không sao chép toàn bộ log hoặc dữ liệu nhạy cảm. Đặt link đến hệ thống lưu bằng chứng có kiểm soát quyền truy cập.

## 22. Chuyển bài học thành corrective actions

Một action item tốt mô tả thay đổi có thể kiểm chứng. Ví dụ:

| Hành động chưa đủ cụ thể | Hành động có thể xác minh |
|---|---|
| Cải thiện monitoring | Thêm alert connection pool saturation theo service và environment, kiểm thử bằng kịch bản tải |
| Cẩn thận hơn khi deploy | Yêu cầu canary guardrail về p95 latency và payment success trước mỗi lần tăng traffic |
| Viết lại runbook | Bổ sung bước dừng consumer, kiểm tra DLQ và xác minh idempotency; diễn tập trong staging |
| Tăng cường test | Thêm contract fixture của payload cũ vào CI và chặn merge khi consumer mới không đọc được |
| Kiểm soát artifact | Quarantine digest bị lỗi và chặn promotion bằng policy registry |

Mỗi action item nên có:

- Owner chịu trách nhiệm.
- Priority hoặc mức rủi ro.
- Due date.
- Phạm vi áp dụng.
- Điều kiện hoàn thành.
- Bằng chứng xác minh.
- Dependency hoặc blocker.

Tránh tạo quá nhiều hành động nhỏ không có người theo dõi. Ưu tiên các thay đổi làm giảm khả năng xảy ra, giảm phạm vi ảnh hưởng, tăng khả năng phát hiện hoặc rút ngắn thời gian phục hồi.

## 23. Theo dõi action items và xác minh hiệu quả

Một action item không hoàn tất chỉ vì ticket được đóng. Cần kiểm tra thay đổi đã được triển khai và thực sự giảm rủi ro:

- Test mới có chạy trong CI không?
- Alert có kích hoạt trong tình huống mô phỏng không?
- Runbook có được diễn tập bởi người khác không?
- Quyền production có bị giới hạn như thiết kế không?
- Artifact lỗi có bị chặn promote không?
- Thời gian phát hiện hoặc phục hồi có cải thiện không?
- SLO hoặc guardrail có phản ánh đúng tác động người dùng không?

Có thể đưa action item vào project tracker với owner, due date, trạng thái và link postmortem. Những việc có rủi ro cao nên có người review độc lập. Nếu hành động không thể thực hiện, ghi lý do và chấp nhận rủi ro có chủ sở hữu thay vì âm thầm bỏ qua.

## 24. Cập nhật tài liệu, automation và quy trình release

Sau sự cố, cần cập nhật những nguồn vận hành có liên quan:

- Deployment runbook và rollback procedure.
- Migration playbook và data recovery steps.
- Dashboard, alert và SLO.
- Pipeline policy, branch protection và approval.
- Artifact registry policy và retention.
- Feature flag inventory và owner.
- Dependency map và service ownership.
- Test suite, contract fixture và load test.
- Backup/restore procedure nếu dữ liệu bị ảnh hưởng.

Thay đổi tài liệu cần được gắn với action item và revision cụ thể. Không chỉ ghi “đã cập nhật runbook”; hãy nêu phần nào thay đổi và cách xác minh người trực có thể thực hiện.

## 25. Đóng incident và lưu hồ sơ

Trước khi đóng incident, xác nhận:

- Dịch vụ đáp ứng tiêu chí ổn định trong cửa sổ quan sát.
- Phiên bản phục vụ và traffic routing đã được xác định.
- Tác động dữ liệu và giao dịch đã được đối soát hoặc có owner theo dõi.
- Tài nguyên lỗi đã được dừng, quarantine hoặc cleanup theo kế hoạch.
- Bằng chứng và artifact liên quan được lưu đúng retention.
- Credential tạm đã hết hạn, thu hồi hoặc được thay thế.
- Các action item có owner và thời hạn.
- Post-incident review đã được lên lịch hoặc hoàn tất theo quy trình.
- Các rủi ro còn mở được ghi rõ và chấp nhận bởi người có thẩm quyền.

Đóng incident không đồng nghĩa mọi action item dài hạn phải hoàn thành ngay. Incident có thể được đóng khi dịch vụ và dữ liệu đã ở trạng thái kiểm soát, trong khi các cải tiến được theo dõi riêng. Cần phân biệt rõ trạng thái operational recovery với trạng thái remediation.

## 26. Ví dụ: cleanup sau một canary release lỗi

Một phiên bản mới của order service được đưa vào 10% traffic. Sau vài phút, queue lag tăng, tỷ lệ đơn hàng hoàn tất giảm và worker mới liên tục restart. Nhóm pause rollout, chuyển traffic về revision trước và tắt feature flag liên quan. Sau đó metric phục hồi.

Các bước sau khi ổn định:

1. Ghi release ID, commit, digest và cấu hình canary.
2. Lưu log, trace, metric, pod events và queue state.
3. Xác minh traffic không còn đi vào revision lỗi.
4. Kiểm tra consumer cũ đang xử lý backlog và không có message bị mất.
5. Dừng worker lỗi theo graceful shutdown.
6. Giữ ReplicaSet và artifact lỗi ở trạng thái quarantine để điều tra.
7. Gỡ traffic split và route tạm.
8. Kiểm tra feature flag ở mọi region.
9. Đối soát order event, đơn trùng và đơn chưa hoàn tất.
10. Xác minh SLO và business metrics trong cửa sổ quan sát.
11. Ghi timeline và xác định retry burst cùng connection pool là yếu tố góp phần.
12. Tạo action item cho load test có dependency failure, retry budget và alert queue lag.
13. Chỉ xóa tài nguyên tạm sau khi bằng chứng được lưu và rollback target được xác nhận.

Ví dụ này cho thấy cleanup không chỉ là xóa pod lỗi. Cần xử lý traffic, worker, queue, flag, artifact, dữ liệu và hồ sơ incident.

## 27. Những lỗi thường gặp sau khi dịch vụ hồi phục

**Xóa artifact lỗi ngay lập tức:** mất bằng chứng, digest và khả năng tái hiện. Nên quarantine trước và áp dụng retention.

**Gỡ rollback target quá sớm:** làm mất khả năng phục hồi nếu phiên bản đang chạy lại gặp lỗi.

**Chỉ xóa pod:** route, worker, scheduled job hoặc consumer vẫn có thể chạy phiên bản lỗi.

**Xóa queue/DLQ để làm sạch dashboard:** làm mất message cần điều tra hoặc xử lý lại.

**Chạy migration down theo phản xạ:** có thể xóa dữ liệu hợp lệ hoặc làm schema không tương thích.

**Giữ quyền khẩn cấp sau incident:** tạo đường truy cập rộng không còn cần thiết.

**Xóa cache toàn bộ:** có thể tạo cache stampede và gây sự cố thứ cấp.

**Đóng incident ngay sau smoke test:** bỏ qua backlog, dữ liệu sai lệch và chỉ báo nghiệp vụ có độ trễ.

**RCA quy lỗi cá nhân:** không phát hiện lỗ hổng trong quy trình, tooling và guardrail.

**Action item không có owner hoặc bằng chứng:** bài học không chuyển thành thay đổi thực tế.

## 28. Checklist cleanup và post-incident review

Trước cleanup:

- [ ] Xác nhận tiêu chí dịch vụ ổn định và người chịu trách nhiệm.
- [ ] Ghi nhận revision, artifact digest, config và feature flag.
- [ ] Lưu log, metric, trace, event và timeline.
- [ ] Xác nhận phiên bản phục hồi và rollback target.
- [ ] Chặn tự động promote/deploy lại artifact lỗi.

Trong cleanup:

- [ ] Xác minh traffic không còn đến revision lỗi.
- [ ] Gỡ route, canary weight và endpoint tạm.
- [ ] Dừng worker/job lỗi theo cách an toàn.
- [ ] Xử lý queue, retry và DLQ theo runbook.
- [ ] Quarantine artifact lỗi trước khi xóa.
- [ ] Kiểm tra replica, pod, VM, volume và tài nguyên tạm.
- [ ] Xác minh feature flag, config và secret.
- [ ] Đánh giá schema, migration và dữ liệu đã ghi.
- [ ] Thu hồi credential hoặc quyền khẩn cấp không còn cần.

Sau cleanup và review:

- [ ] Smoke test kỹ thuật và nghiệp vụ đạt.
- [ ] SLO, queue và business metrics ổn định.
- [ ] Dữ liệu và side effect được đối soát.
- [ ] Timeline có nguồn và timezone rõ.
- [ ] Trigger, nguyên nhân, yếu tố góp phần và detection gap được ghi.
- [ ] Review theo hướng blameless.
- [ ] Action item có owner, priority, due date và tiêu chí hoàn thành.
- [ ] Runbook, pipeline, dashboard và test được cập nhật.
- [ ] Rủi ro còn mở có người chấp nhận và theo dõi.

## Kết luận

Sau rollback hoặc roll-forward, cần xác minh dịch vụ và dữ liệu ổn định trước khi thu dọn. Hãy bảo toàn release metadata, log, metric, trace, cấu hình và trạng thái cần điều tra; xác nhận traffic đã rời phiên bản lỗi; xử lý worker, queue, route, flag, credential và tài nguyên tạm theo thứ tự an toàn. Artifact lỗi nên được quarantine và giữ theo retention trước khi xóa.

Post-incident review cần dựng timeline, đánh giá tác động, phân biệt trigger với nguyên nhân và yếu tố góp phần, đồng thời tìm khoảng trống trong phát hiện và phục hồi. Cách phân tích blameless giúp chuyển sự cố thành hành động cải thiện có owner, thời hạn và bằng chứng xác minh. Khi cleanup và remediation được theo dõi riêng, nhóm vừa khôi phục vận hành có kiểm soát vừa giảm khả năng lặp lại cùng một loại sự cố.
