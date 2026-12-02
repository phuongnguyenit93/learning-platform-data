# Thông tin tối thiểu trong kế hoạch và phiếu triển khai

Một lần triển khai có thể liên quan đến nhiều nhóm: người phát triển, chủ sở hữu dịch vụ, nhóm nền tảng, vận hành, bảo mật, dữ liệu và bộ phận hỗ trợ người dùng. Nếu mỗi nhóm chỉ có một phần thông tin, họ dễ hiểu khác nhau về phiên bản sẽ phát hành, phạm vi ảnh hưởng, thời điểm thực hiện, điều kiện thành công và cách phục hồi khi có lỗi.

Kế hoạch triển khai và phiếu triển khai (change/deployment ticket) tạo ra một bản ghi chung để các bên phối hợp. Bản ghi này cần đủ thông tin để người có trách nhiệm hiểu **điều gì sẽ thay đổi, thay đổi ở đâu, ai chịu trách nhiệm, thực hiện theo thứ tự nào, dựa vào điều kiện nào để tiếp tục hoặc dừng và xác minh kết quả ra sao**.

“Mức tối thiểu” không có nghĩa là điền càng ít càng tốt. Đó là tập thông tin cần thiết để một người đủ năng lực nhưng không tham gia chuẩn bị vẫn có thể xem xét, thực hiện hoặc giám sát thay đổi mà không phải đoán những quyết định quan trọng. Với thay đổi rủi ro cao, cần bổ sung chi tiết tương xứng; với thay đổi nhỏ, có thể dùng mẫu rút gọn nhưng vẫn phải nhận diện rõ artifact, phạm vi, owner, kiểm tra và phương án xử lý lỗi.

## 1. Kế hoạch triển khai và phiếu triển khai phục vụ việc gì?

Hai tài liệu thường liên quan nhưng có trọng tâm khác nhau:

- **Kế hoạch triển khai (deployment plan):** mô tả cách thực hiện thay đổi kỹ thuật: thứ tự bước, dependency, rollout, kiểm tra, điều kiện dừng, phục hồi và người thực hiện.
- **Phiếu triển khai hoặc change ticket:** ghi nhận yêu cầu thay đổi trong quy trình quản trị: mục đích, phạm vi, rủi ro, thời gian, tác động, owner, đánh giá và quyết định phê duyệt.

Ở tổ chức nhỏ, hai nội dung có thể nằm trong cùng một ticket. Ở hệ thống lớn, ticket có thể tham chiếu đến runbook, release record, pipeline execution và kế hoạch chi tiết. Dù lưu ở đâu, phải có một định danh chung để nối chúng lại.

Một phiếu được phê duyệt không tự chứng minh thao tác đã được thực hiện đúng. Kế hoạch chi tiết cũng không thay thế quyết định phê duyệt nếu quy trình yêu cầu approval. Sau triển khai, cần cập nhật kết quả thực tế và bằng chứng vào cùng bản ghi hoặc liên kết rõ ràng.

## 2. Nguyên tắc thiết kế một bản ghi đủ dùng

Một kế hoạch tốt có năm đặc điểm:

1. **Rõ đối tượng:** xác định chính xác service, môi trường, resource, artifact và cấu hình sẽ thay đổi.
2. **Có owner:** mỗi bước quan trọng có người chịu trách nhiệm và người có quyền quyết định tiếp tục hoặc dừng.
3. **Có thứ tự:** thể hiện prerequisite, dependency, bước thực hiện và checkpoint.
4. **Có tiêu chí đo được:** mô tả trạng thái nào được xem là đạt, ngưỡng nào phải dừng và cần quan sát trong bao lâu.
5. **Có đường phục hồi:** xác định rollback, forward-fix, data recovery hoặc compensation nào khả thi, cùng giới hạn của chúng.

Thông tin phải cụ thể và có thể kiểm chứng. “Deploy bản mới”, “kiểm tra hệ thống” hoặc “rollback nếu có lỗi” không đủ để người khác thực hiện an toàn. Cần nêu version/digest, phép kiểm tra, ngưỡng, owner và hành động tương ứng.

Tránh đưa toàn bộ log, manifest hoặc nội dung kỹ thuật dài vào ticket. Ticket nên tóm tắt quyết định và chỉ đến nguồn chi tiết có kiểm soát. Không đưa mật khẩu, token, private key hoặc giá trị secret vào kế hoạch; chỉ ghi tên tham chiếu secret và hệ thống quản lý nó.

## 3. Định danh thay đổi và xác định phạm vi

Mọi kế hoạch cần một định danh duy nhất và mô tả phạm vi không gây nhầm lẫn.

Các trường tối thiểu:

- Change ID hoặc ticket ID.
- Release ID hoặc pipeline run ID nếu đã có.
- Tên dịch vụ/hệ thống và owner.
- Môi trường đích: development, staging, production hoặc tên môi trường cụ thể.
- Cluster, region, account, namespace, project hoặc resource scope nếu có.
- Loại thay đổi: application, configuration, infrastructure, database, network, security hoặc phối hợp nhiều lớp.
- Phạm vi người dùng/tenant/region chịu tác động.
- Thành phần nằm ngoài phạm vi nhưng có dependency quan trọng.

Mô tả phạm vi phải phân biệt rõ môi trường dự kiến và môi trường đã kiểm thử. Không viết “production” chung chung nếu hệ thống có nhiều region hoặc cluster. Không dùng tên service gần giống nhau mà thiếu namespace hoặc account.

Nếu thay đổi nhiều thành phần, liệt kê từng thành phần và thứ tự liên quan. Một ticket bao gồm API, database migration và worker cần chỉ ra cả ba; nếu chỉ ghi tên API, người xem có thể bỏ qua tác động lên dữ liệu và xử lý nền.

## 4. Artifact và cấu hình phải nhận diện được một cách bất biến

Một trong những thông tin quan trọng nhất là chính xác nội dung nào sẽ được triển khai. Tag hoặc tên release có thể được di chuyển; do đó cần ghi nhận định danh bất biến khi nền tảng hỗ trợ.

Nên có:

- Source repository và commit SHA.
- Build hoặc pipeline run đã tạo artifact.
- Artifact name/version và digest.
- Container image reference theo digest, nếu dùng container.
- Package/chart version và checksum nếu phù hợp.
- SBOM, signature hoặc provenance reference khi quy trình yêu cầu.
- Config revision, manifest commit hoặc release values version.
- Migration bundle/version và checksum nếu có thay đổi dữ liệu.

Không chỉ ghi image tag như latest hoặc v4.8.0 nếu tag có thể bị ghi đè. Release record cần chỉ ra digest thực sự đã kiểm thử và digest sẽ chạy ở môi trường đích.

Nếu cấu hình thay đổi độc lập với binary, phải ghi rõ config revision hoặc các tham số có ảnh hưởng. Không ghi giá trị secret; ghi tên secret reference, version hoặc secret manager path theo quy tắc an toàn của tổ chức.

## 5. Mục đích, nội dung thay đổi và kết quả mong đợi

Ticket cần trả lời ba câu hỏi:

- Vì sao cần thay đổi?
- Chính xác điều gì thay đổi?
- Sau thay đổi, hệ thống phải thể hiện kết quả nào?

Mô tả nên bao gồm:
- Vấn đề hoặc nhu cầu được giải quyết.
- Thành phần, hành vi, API, schema hoặc policy thay đổi.
- Phần không thay đổi nhưng cần lưu ý.
- Kết quả kỹ thuật mong đợi.
- Kết quả nghiệp vụ hoặc trải nghiệm người dùng mong đợi.
- Liên kết đến issue, yêu cầu sản phẩm hoặc incident liên quan.

Không dùng mô tả chung như “cập nhật hệ thống” nếu thực tế có thay đổi API contract, quyền truy cập hoặc cách tính dữ liệu. Các thay đổi ngữ nghĩa cần được nêu rõ vì chúng có thể ảnh hưởng consumer dù schema không đổi.

Nếu thay đổi nhằm xử lý incident, ghi incident ID và trạng thái khẩn cấp. Nếu đây là maintenance hoặc security patch, nêu lý do và mức ưu tiên để người duyệt hiểu vì sao thời điểm phát hành được chọn.

## 6. Người chịu trách nhiệm và quyền quyết định

Một kế hoạch không thể vận hành nếu chỉ có tên nhóm chung chung. Cần chỉ rõ vai trò và người liên hệ trong cửa sổ triển khai.

Các vai trò thường có:

| Vai trò | Trách nhiệm |
|---|---|
| Change owner | Chịu trách nhiệm nội dung và kết quả tổng thể của thay đổi |
| Implementer | Thực hiện các bước kỹ thuật |
| Service owner | Xác nhận hành vi và mức chấp nhận rủi ro của dịch vụ |
| Reviewer/approver | Đánh giá và phê duyệt theo chính sách |
| Release coordinator | Điều phối thời gian, dependency và trạng thái giữa các nhóm |
| Verifier | Kiểm tra kết quả sau triển khai |
| Incident/on-call contact | Nhận cảnh báo và điều phối khi có sự cố |
| Data owner | Đánh giá migration, tính đúng đắn và phục hồi dữ liệu khi cần |
| Security reviewer | Đánh giá thay đổi liên quan identity, secret, network hoặc trust |

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng quyền quyết định cần rõ. Người thực hiện không nên tự đánh dấu các kiểm tra độc lập đã đạt nếu quy trình yêu cầu người xác minh khác.

Ghi tên hoặc identity liên hệ, kênh trực và cách gọi trong cửa sổ thay đổi theo chính sách nội bộ. Không giả định người tạo ticket luôn là người trực tiếp triển khai hoặc có quyền phê duyệt.

## 7. Đánh giá rủi ro và phạm vi ảnh hưởng

Rủi ro cần được mô tả theo tác động có thể xảy ra, xác suất và khả năng phát hiện/phục hồi. Một nhãn “low/medium/high” hữu ích cho việc phân loại nhưng không thay thế phần giải thích.

Cần đánh giá:

- Availability: có downtime, giảm capacity hoặc gián đoạn traffic không?
- Performance: latency, throughput, resource consumption có thể thay đổi không?
- Data: có migration, backfill, xóa, chuyển đổi hoặc nguy cơ mất/nhân đôi dữ liệu không?
- Security: có thay đổi quyền, credential, certificate, network policy hoặc dependency không?
- Compatibility: client, worker, consumer và service version nào bị ảnh hưởng?
- External dependency: provider, webhook, payment, DNS hoặc đối tác nào liên quan?
- Blast radius: một instance, một tenant, một region hay toàn hệ thống?
- Detectability: có metric và alert đủ để phát hiện sớm không?
- Reversibility: có thể rollback an toàn hay cần forward-fix/compensation?

Mô tả rủi ro bằng tình huống cụ thể. Ví dụ: “Nếu migration xóa cột cũ trước khi worker v3 được triển khai, worker v2 có thể lỗi khi đọc dữ liệu” có giá trị hơn “rủi ro database”.

Với thay đổi rủi ro cao, nêu các biện pháp giảm thiểu, giới hạn traffic, canary cohort, backup/restore hoặc người phê duyệt bổ sung. Nếu chưa biết phạm vi ảnh hưởng, ghi rõ giả định và cách xác minh trước khi mở rộng.

## 8. Dependency, thứ tự và điều kiện tiên quyết

Kế hoạch phải nêu các thành phần cần sẵn sàng trước khi bắt đầu. Dependency có thể là kỹ thuật, dữ liệu, tổ chức hoặc nhà cung cấp.

Ví dụ:
- Database schema cần được mở rộng trước application rollout.
- Consumer cần hỗ trợ schema message mới trước producer.
- Secret hoặc certificate mới cần được phân phối trước khi đổi issuer.
- Firewall/DNS/load balancer cần cập nhật trước khi chuyển traffic.
- Capacity hoặc quota phải sẵn sàng trước khi scale.
- Một nhóm khác phải hoàn tất kiểm thử hoặc phê duyệt.
- Change freeze hoặc maintenance window cần được xử lý.

Nên ghi thứ tự phụ thuộc và điểm kiểm tra, không chỉ liệt kê tên các nhóm. Nếu hai thay đổi độc lập có thể chạy song song, ghi rõ. Nếu có migration hoặc shared resource cần khóa, xác định phạm vi điều phối.

Cũng cần kiểm tra release khác có thể đang tác động cùng resource hay không. Kế hoạch cần nêu concurrency policy: serialize, reject stale release, cancel older operation hoặc cho phép song song có điều kiện.

## 9. Thời gian, cửa sổ thay đổi và điều kiện vận hành

Thông tin thời gian phải có timezone và thời lượng dự kiến. Các trường thường cần:

- Thời điểm bắt đầu và kết thúc dự kiến.
- Timezone, ví dụ ICT (UTC+7).
- Khoảng thời gian chuẩn bị, rollout, xác minh và dự phòng.
- Maintenance window hoặc release freeze liên quan.
- Thời gian có thể gây gián đoạn và mức gián đoạn dự kiến.
- Thời hạn ra quyết định rollback/forward-fix nếu có.
- Người trực trong toàn bộ cửa sổ.

Không chỉ ghi “tối thứ Sáu”. Dùng timestamp hoặc ngày/giờ cụ thể theo chuẩn tổ chức. Nếu thời gian thay đổi, cập nhật ticket và thông báo đến các nhóm liên quan.

Đánh giá yếu tố vận hành:
- Traffic dự kiến và giờ cao điểm.
- Capacity, quota và node availability.
- Batch hoặc settlement đang chạy.
- Backup, maintenance hoặc failover có lịch gần đó.
- Trạng thái dependency và nhà cung cấp.
- On-call coverage và quyền truy cập cần thiết.

Nếu thay đổi kéo dài hơn cửa sổ dự kiến, kế hoạch cần quy định ai quyết định tiếp tục, dừng hoặc chuyển sang thời gian khác.

## 10. Kế hoạch thực hiện phải có bước, owner và kết quả mong đợi

Mỗi bước quan trọng nên có tối thiểu:

- Thứ tự hoặc mốc thời gian.
- Người/role thực hiện.
- Hành động hoặc runbook tham chiếu.
- Resource/target cụ thể.
- Điều kiện bắt đầu.
- Kết quả mong đợi.
- Bằng chứng cần lưu.
- Điều kiện dừng hoặc chuyển bước.

Ví dụ cấu trúc:

| Bước | Owner | Hành động | Kết quả mong đợi | Gate |
|---|---|---|---|---|
| 1. Precheck | Release owner | Xác minh artifact, config và target | Digest/revision khớp ticket | Không khớp thì dừng |
| 2. Data prepare | Data owner | Chạy migration additive | Schema version đạt | Migration lỗi thì giữ rollout |
| 3. Deploy canary | Implementer | Cập nhật nhóm nhỏ | Candidate Ready | Health/metric trong ngưỡng |
| 4. Expand | Release owner | Tăng traffic theo nấc | Cohort mới ổn định | Guardrail đạt |
| 5. Verify | Verifier | Smoke test và đối soát | Kết quả kỹ thuật/nghiệp vụ đạt | Không đạt thì dừng |
| 6. Close | Change owner | Lưu evidence và trạng thái | Ticket phản ánh kết quả thật | Owner xác nhận |

Các lệnh có thể được lưu trong runbook hoặc pipeline thay vì chép toàn bộ vào ticket. Tuy nhiên, phải có liên kết chính xác, quyền truy cập và phiên bản runbook. Không ghi lệnh mơ hồ như “chạy script deploy” mà không chỉ ra pipeline hoặc job cụ thể.

## 11. Pre-deployment checks và bằng chứng sẵn sàng

Trước khi bắt đầu, kế hoạch cần ghi các kiểm tra liên quan và nơi lưu kết quả.

Tùy loại thay đổi, có thể gồm:
- Artifact được tạo từ source revision được phê duyệt.
- Digest, signature, provenance và scan đạt policy.
- Unit, integration, contract và acceptance test đạt.
- Config được validate, secret reference tồn tại và quyền phù hợp.
- Dependency và target environment khỏe.
- Capacity/quota đủ cho rollout.
- Backup hoặc restore point đã được xác minh nếu thay đổi dữ liệu quan trọng.
- Migration được review và tương thích với version đang chạy.
- Rollback/forward-fix đã được đánh giá.
- Dashboard, alert và on-call sẵn sàng.
- Không có release hoặc change khác đang tranh chấp cùng resource.

Không cần chép toàn bộ kết quả test vào ticket. Lưu status, thời điểm, pipeline run và link đến report. Nếu một kiểm tra được bỏ qua, ghi lý do, người chấp nhận rủi ro và biện pháp thay thế theo policy.

## 12. Chiến lược rollout và điều kiện mở rộng

Kế hoạch phải cho biết triển khai sẽ đi theo chiến lược nào và khi nào được phép tăng phạm vi.

Có thể dùng:
- Rolling update.
- Canary theo instance, traffic, tenant hoặc region.
- Blue-green.
- Feature flag hoặc progressive delivery.
- Maintenance window với downtime được thông báo.
- Batch deployment theo nhóm tài nguyên.

Ghi rõ:
- Cohort/traffic ban đầu.
- Các nấc mở rộng và điều kiện giữa các nấc.
- Số replica hoặc phạm vi resource cần cập nhật.
- Cách chuyển traffic và cách dừng mở rộng.
- Thời gian quan sát mỗi checkpoint.
- Metric/guardrail áp dụng.
- Cách xử lý nếu candidate và stable cùng hoạt động.

Không ghi “canary” mà thiếu tỷ lệ, cohort hoặc điều kiện promote. Một canary chỉ có ý nghĩa nếu có cách xác định traffic thực tế đi qua candidate và có đủ dữ liệu để đánh giá.

## 13. Kế hoạch migration và thay đổi dữ liệu

Nếu thay đổi có ảnh hưởng đến schema, dữ liệu, queue hoặc file, phải ghi rõ trong ticket. Đây thường là phần có rủi ro phục hồi cao nhất.

Thông tin tối thiểu:
- Migration ID/version và checksum.
- Database/schema/table hoặc phạm vi dữ liệu.
- Loại thao tác: additive, backfill, rename, constraint, delete hoặc chuyển đổi semantics.
- Thứ tự chạy và điều kiện tiên quyết.
- Cơ chế single runner/lock nếu cần.
- Batch size, checkpoint, throttling và khả năng resume.
- Tương thích với application version cũ/mới.
- Backup/restore hoặc phương án compensation.
- Điều kiện xác minh số lượng và tính đúng đắn dữ liệu.
- Điểm không thể quay lại hoặc thời điểm contract step.

Nếu migration có thể chạy lâu, tách khỏi startup của từng replica. Nếu dữ liệu đã được chuyển đổi, không mặc định rollback binary sẽ khôi phục dữ liệu. Kế hoạch phải mô tả khi nào giữ schema mới và forward-fix là phương án an toàn hơn.

## 14. Tiêu chí thành công phải đo được

“Deploy thành công” có thể mang nhiều nghĩa: lệnh submit thành công, controller đã reconcile, replica Ready, smoke test đạt hoặc nghiệp vụ hoàn tất. Ticket cần chỉ rõ tiêu chí cần đạt trước khi đánh dấu release hoàn tất.

Ví dụ tiêu chí kỹ thuật:
- Đúng artifact digest và config revision đang chạy.
- Đúng số replica cập nhật và available theo policy.
- Không có condition rollout thất bại.
- Readiness và dependency check đạt.
- Error rate, latency và saturation nằm trong ngưỡng.
- Không tăng bất thường restart, retry hoặc queue lag.

Ví dụ tiêu chí nghiệp vụ:
- Tạo/đọc/cập nhật giao dịch thử thành công.
- Không có duplicate charge hoặc duplicate order.
- Đối soát số lượng và tổng giá trị trong giới hạn.
- Consumer xử lý được message schema cần hỗ trợ.
- Job định kỳ hoàn tất đúng thời gian và kết quả.

Với mỗi tiêu chí, ghi nguồn đo, ngưỡng, cửa sổ đánh giá và người xác nhận. Nếu cần chờ sự kiện trễ, ghi rõ thời điểm hoặc chu kỳ phải bao phủ. Khi sample chưa đủ hoặc telemetry degraded, trạng thái nên là hold/observing thay vì pass.

## 15. Kế hoạch rollback, forward-fix và điểm không thể đảo ngược

Một kế hoạch không đầy đủ nếu chỉ ghi “rollback nếu thất bại”. Cần mô tả rollback cụ thể và giới hạn.

Tối thiểu nên ghi:
- Artifact/config revision sẽ quay về.
- Cơ chế chuyển traffic hoặc triển khai lại.
- Owner và quyền thực hiện.
- Thời gian dự kiến.
- Điều kiện kích hoạt.
- Kiểm tra sau rollback.
- Tương thích schema, message, config và dependency.
- Side effect cần đối soát hoặc compensation.
- Trường hợp rollback không an toàn và phương án forward-fix.
- Điểm không thể đảo ngược, ví dụ contract schema hoặc giao dịch đã commit.

Cần phân biệt rollback artifact, traffic, config, data restore và business compensation. Không hứa hẹn phục hồi dữ liệu nếu chưa có backup và quy trình restore được xác minh.

Nếu rollback không an toàn sau một bước, ghi rõ bước đó và cách nhận biết. Có thể cần phê duyệt riêng trước khi vượt qua điểm này. Với thay đổi rủi ro cao, chuẩn bị forward-fix và người có quyền quyết định thay vì phụ thuộc vào một đường rollback duy nhất.

## 16. Kế hoạch giám sát và điều kiện dừng

Ticket cần chỉ ra ai sẽ theo dõi và xem ở đâu. Dashboard nên có service, environment, version/release và cohort tương ứng.

Tối thiểu:
- Error rate và số lỗi tuyệt đối.
- Latency percentile và sample count.
- Request rate/traffic distribution.
- CPU, memory, saturation và restart.
- Dependency health.
- Queue lag, retry, DLQ hoặc job status nếu liên quan.
- Database lock/replication lag và migration status nếu có.
- Metric nghiệp vụ và reconciliation nếu thay đổi liên quan.
- Security/audit signal khi thay đổi quyền hoặc artifact.

Điều kiện dừng cần cụ thể: metric nào, ngưỡng nào, trong bao lâu, owner nào quyết định và hành động tiếp theo. Lỗi nghiêm trọng như mất dữ liệu, truy cập trái phép hoặc charge trùng có thể là hard stop ngay, không chờ đủ sample.

Nếu telemetry không hoạt động, không thể kết luận hệ thống ổn định. Kế hoạch cần có nguồn quan sát thay thế hoặc quy tắc hold cho đến khi khôi phục đo lường.

## 17. Giao tiếp và phối hợp các bên liên quan

Một số thay đổi có thể ảnh hưởng người dùng, hỗ trợ khách hàng, đối tác hoặc nhóm trực vận hành. Kế hoạch cần nêu:

- Nhóm/người cần thông báo trước.
- Thông tin người dùng sẽ thấy và thời gian dự kiến.
- Có downtime, giảm chức năng hoặc giới hạn giao dịch không.
- Kênh cập nhật trạng thái trong cửa sổ.
- Người phát ngôn/đầu mối.
- Cách thông báo khi thay đổi bị dừng hoặc kéo dài.
- Người nhận thông báo hoàn tất và tác động còn lại.

Thông báo cần mô tả tác động thực tế, không chỉ dùng từ “bảo trì”. Nếu không có ảnh hưởng dự kiến, vẫn ghi rõ điều đó và cách hỗ trợ xử lý nếu có vấn đề.

Không gửi thông báo đến người dùng hoặc đối tác chỉ dựa vào một giả định chưa được phê duyệt. Ticket nên ghi người chịu trách nhiệm và thời điểm thực hiện truyền thông.

## 18. Phê duyệt và quản trị thay đổi

Phê duyệt cần dựa trên rủi ro, phạm vi và chính sách của tổ chức. Một thay đổi nhỏ, lặp lại và đã tự động hóa có thể dùng quy trình standard change; thay đổi mới, có downtime hoặc tác động dữ liệu có thể cần đánh giá bổ sung.

Ticket nên ghi:
- Loại change theo phân loại nội bộ.
- Kết quả đánh giá rủi ro.
- Approval cần thiết và người phê duyệt.
- Thời điểm phê duyệt.
- Điều kiện hoặc giới hạn được phê duyệt.
- Trường hợp emergency change và lý do không theo quy trình thông thường.
- Liên kết đến review, test evidence và risk acceptance.

Không coi trạng thái “approved” là vô thời hạn. Nếu artifact, phạm vi, thời gian hoặc phương án thay đổi đáng kể sau phê duyệt, cần đánh giá lại theo policy. Người thực hiện phải kiểm tra ticket vẫn áp dụng cho release đang chạy.

## 19. Bằng chứng, audit và cập nhật sau triển khai

Ticket không nên chỉ mô tả dự định. Sau khi thực hiện, cần ghi kết quả thực tế:

- Bắt đầu/kết thúc lúc nào và timezone.
- Pipeline run, operation ID và release revision.
- Artifact digest/config revision thực tế.
- Người thực hiện và người xác minh.
- Các bước đạt, thất bại, bỏ qua hoặc thay đổi so với kế hoạch.
- Kết quả rollout, smoke test, metric và business verification.
- Migration/data reconciliation nếu có.
- Rollback/forward-fix/compensation đã thực hiện.
- Incident hoặc follow-up được mở.
- Tác động còn lại và người sở hữu hành động tiếp theo.

Nếu triển khai thất bại hoặc bị dừng, ghi trạng thái chính xác: failed, cancelled, partially applied, superseded hoặc needs reconciliation. Không đánh dấu hoàn tất chỉ vì pipeline kết thúc.

Bằng chứng cần có thể truy xuất nhưng không chứa secret. Dùng link đến log, dashboard, test report và audit record có quyền truy cập phù hợp. Giữ lại thông tin theo retention policy.

## 20. Mẫu trường tối thiểu cho một deployment ticket

Mẫu sau là cấu trúc tham khảo. Tổ chức có thể điều chỉnh tên trường nhưng nên giữ đầy đủ ý nghĩa.

~~~yaml
change:
  id: CHG-EXAMPLE-042
  title: Deploy Orders API 4.8.0
  type: standard
  status: proposed
  reason: Fix checkout validation and improve request handling

service:
  name: orders-api
  owner: orders-team
  environment: production
  target:
    cluster: prod-region-a
    namespace: orders

release:
  id: orders-api-4.8.0
  source_commit: "abc123..."
  pipeline_run: "run-842"
  artifact:
    image: "registry.example/orders-api"
    digest: "sha256:..."
  config_revision: "config-2026-12-10.2"

scope:
  included:
    - Orders API deployment
    - Checkout validation behavior
  excluded:
    - Billing worker
  expected_impact: No planned downtime; canary traffic only at first

schedule:
  start: "2026-12-10T20:00:00+07:00"
  end: "2026-12-10T20:30:00+07:00"
  timezone: "Asia/Ho_Chi_Minh"

ownership:
  change_owner: "release-owner"
  implementer: "orders-oncall"
  verifier: "service-verifier"
  approver: "change-approver"

risk:
  level: medium
  main_risks:
    - Increased validation errors for legacy clients
  mitigations:
    - Keep backward-compatible request handling
    - Start with a limited canary cohort

dependencies:
  prerequisites:
    - Staging verification passed
    - Production database schema is compatible
  concurrency_scope: "orders-api/production"

execution:
  runbook: "internal-runbook-reference"
  steps:
    - "Verify artifact digest and config revision"
    - "Deploy to canary cohort"
    - "Observe guardrails"
    - "Expand rollout after approval"
  stop_conditions:
    - "5xx rate exceeds approved threshold"
    - "Checkout correctness check fails"

verification:
  checks:
    - "Expected image digest is running"
    - "Readiness and smoke tests pass"
    - "Checkout synthetic journey succeeds"
  observation_window: "30 minutes after final traffic step"
  dashboard: "orders-api-production-dashboard"

recovery:
  strategy: "Revert image/config if compatibility checks pass"
  forward_fix: "Prepared hotfix path"
  data_recovery: "No destructive migration in this change"
  decision_owner: "service-owner"

communications:
  stakeholders:
    - "Orders on-call"
    - "Customer support"
  user_impact: "No planned downtime"

approvals:
  required:
    - "Service owner"
  records:
    - "Approval reference"

evidence:
  test_report: "test-report-reference"
  deployment_run: "pipeline-run-reference"

result:
  state: pending
  actual_start: null
  actual_end: null
  deployed_digest: null
  verification: pending
  follow_up: []
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Giá trị phải được thay bằng thông tin thật của release. Không dùng các giá trị giả như digest hoặc approval reference trong ticket production.

## 21. Ví dụ: kế hoạch triển khai Orders API có thay đổi tương thích

Giả sử Orders API 4.8.0 bổ sung một trường optional trong request checkout và cải thiện xử lý validation. Không có migration phá vỡ; schema hiện tại đã hỗ trợ dữ liệu cần thiết. Release được triển khai theo canary ở một region.

**Thông tin trong ticket:**

- Mục đích: sửa lỗi validation và hỗ trợ client mới.
- Phạm vi: Orders API production, region A.
- Artifact: image digest cụ thể được build từ commit đã review.
- Cấu hình: revision được pin, secret chỉ tham chiếu qua secret manager.
- Owner: service owner, implementer, verifier và approver.
- Rủi ro: client cũ có thể gửi payload không chuẩn; tỷ lệ checkout validation error có thể tăng.
- Dependency: database schema và payment API đã được kiểm tra.
- Thời gian: cửa sổ có timezone, on-call đã xác nhận.
- Chiến lược: canary cohort nhỏ, sau đó tăng traffic theo checkpoint.
- Tiêu chí dừng: lỗi 5xx hoặc checkout correctness vượt guardrail đã phê duyệt.
- Phục hồi: chuyển traffic về revision trước nếu contract và dữ liệu còn tương thích; nếu không, tắt nhánh validation mới và forward-fix.
- Xác minh: đúng digest, readiness, smoke journey, error rate, latency và tỷ lệ checkout hoàn tất.
- Bằng chứng: pipeline run, dashboard snapshot, test report và người xác nhận.

**Kết quả sau triển khai:** ticket ghi thời gian thực tế, digest đã chạy, từng checkpoint, số liệu quan sát, xác minh nghiệp vụ và trạng thái cuối. Nếu canary bị dừng, ghi rõ traffic đã chuyển về đâu và có tác động còn lại nào cần xử lý.

Ví dụ này cho thấy ticket không cần chứa mọi lệnh của pipeline, nhưng phải giúp người xem truy xuất được lệnh, artifact, trạng thái, owner và bằng chứng của release cụ thể.

## 22. Ví dụ: thay đổi có migration và điểm không thể quay lại

Giả sử release Billing cần thêm cột mới, backfill dữ liệu và sau đó chuyển code sang đọc trường mới. Đây là thay đổi có rủi ro cao hơn một lần cập nhật image đơn lẻ.

Kế hoạch cần ghi:
1. Migration ID, checksum và schema scope.
2. Database owner và migration runner.
3. Backup/restore point đã xác minh.
4. Expand step có tương thích với application version hiện tại.
5. Backfill batch, checkpoint, throttling và điều kiện resume.
6. Số bản ghi dự kiến, cách đối soát và tiêu chí dữ liệu đạt.
7. Phiên bản app đọc được cả trường cũ và mới.
8. Thời điểm chuyển đường đọc/ghi.
9. Điều kiện contract step và ai phê duyệt xóa trường cũ.
10. Rollback limit: sau khi xóa trường cũ, binary cũ có thể không còn chạy được; forward-fix là phương án phục hồi ưu tiên.

Nếu ticket chỉ ghi “deploy Billing v5” và “rollback v4 nếu lỗi”, người thực hiện không biết rollback có còn tương thích sau migration hay không. Ghi rõ điểm không thể đảo ngược giúp người phê duyệt đánh giá rủi ro trước khi thực hiện.

## 23. Các lỗi thường gặp khi lập kế hoạch và phiếu triển khai

| Thiếu sót | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi tên release/tag | Không xác định được artifact thực tế | Ghi digest và source revision |
| Không nêu target cụ thể | Có thể deploy nhầm cluster/region | Ghi environment, account, namespace |
| Không có owner từng bước | Không ai chịu trách nhiệm khi gate thất bại | Gán implementer, verifier và decision owner |
| Rủi ro chỉ ghi “low” | Người duyệt không hiểu tác động | Nêu tình huống, blast radius và mitigation |
| Không có dependency/order | Thành phần triển khai sai thứ tự | Vẽ hoặc liệt kê prerequisite |
| Chỉ ghi giờ bắt đầu | Không biết timezone và thời lượng | Ghi start/end, timezone và buffer |
| Runbook không có link/version | Người thực hiện dùng hướng dẫn cũ | Tham chiếu tài liệu có version |
| “Kiểm tra hệ thống” không có tiêu chí | Không thể quyết định pass/fail | Ghi metric, ngưỡng và cửa sổ |
| “Rollback nếu lỗi” | Không biết dữ liệu có tương thích không | Nêu artifact, data và compensation plan |
| Không có kế hoạch truyền thông | Người dùng/support không được chuẩn bị | Ghi stakeholder và owner |
| Không lưu kết quả thực tế | Không thể audit hoặc học từ release | Cập nhật evidence và outcome |
| Ticket được phê duyệt nhưng release đã đổi | Phê duyệt không còn khớp artifact/phạm vi | Re-review khi scope hoặc digest thay đổi |
| Lưu secret trực tiếp trong ticket | Lộ credential qua hệ thống quản lý thay đổi | Chỉ dùng secret reference |
| Đánh dấu success khi pipeline kết thúc | Bỏ qua rollout hoặc business failure | Xác minh runtime và outcome |

## 24. Checklist thông tin tối thiểu trước khi phê duyệt

Trước khi phê duyệt một thay đổi, hãy xác nhận:

- [ ] Có Change ID/release ID và mô tả mục đích rõ ràng.
- [ ] Service, owner, environment và target resource được xác định.
- [ ] Source commit, artifact digest và config revision có thể truy xuất.
- [ ] Phạm vi bao gồm/không bao gồm và nhóm chịu tác động được nêu.
- [ ] Người thực hiện, verifier, approver và incident contact được chỉ định.
- [ ] Rủi ro, blast radius và biện pháp giảm thiểu được giải thích.
- [ ] Dependency, prerequisite và thứ tự triển khai được ghi.
- [ ] Start/end time, timezone, maintenance window và on-call coverage rõ ràng.
- [ ] Runbook/pipeline được tham chiếu đúng phiên bản.
- [ ] Pre-deployment checks và evidence đã có.
- [ ] Rollout strategy, cohort và checkpoint được định nghĩa.
- [ ] Migration, backfill, backup và data compatibility được mô tả nếu liên quan.
- [ ] Success criteria, guardrail và observation window đo được.
- [ ] Rollback, forward-fix, compensation và điểm không thể đảo ngược được đánh giá.
- [ ] Monitoring dashboard, alert owner và stop conditions được nêu.
- [ ] Stakeholder communication và user impact được chuẩn bị.
- [ ] Approval khớp với artifact, scope và thời gian thực tế.
- [ ] Không có secret hoặc credential trực tiếp trong ticket.

## 25. Checklist đóng phiếu sau triển khai

Sau khi thực hiện, người sở hữu thay đổi cần xác nhận:

- [ ] Trạng thái cuối là succeeded, failed, cancelled, partial hoặc needs reconciliation.
- [ ] Thời gian bắt đầu/kết thúc thực tế và timezone đã ghi.
- [ ] Artifact digest, config revision và target thực tế khớp kế hoạch hoặc sai khác đã được giải thích.
- [ ] Các bước đã chạy, bỏ qua hoặc thay đổi có ghi nhận.
- [ ] Rollout, readiness và smoke test đã có kết quả.
- [ ] Metric và business verification đã đạt hoặc có ngoại lệ được chấp nhận.
- [ ] Migration/data reconciliation đã hoàn tất nếu có.
- [ ] Rollback/forward-fix/compensation được ghi lại nếu đã thực hiện.
- [ ] Log, dashboard, test report và approval evidence có thể truy xuất.
- [ ] Incident hoặc follow-up có owner và thời hạn.
- [ ] Tác động còn lại và thông báo hoàn tất đã được cập nhật.
- [ ] Ticket được đóng bởi người có trách nhiệm theo quy trình.

Một kế hoạch triển khai và phiếu triển khai có giá trị khi chúng nối được ý định, quyết định, thao tác và kết quả. Người đọc phải biết chính xác release nào sẽ chạy ở đâu, ai chịu trách nhiệm, thay đổi phụ thuộc vào điều gì, điều kiện nào cho phép tiếp tục và phương án nào khả thi nếu có lỗi. Khi bằng chứng sau triển khai được cập nhật vào cùng chuỗi hồ sơ, tổ chức có thể phối hợp nhất quán, truy vết sự cố và cải thiện chất lượng các lần phát hành tiếp theo.

