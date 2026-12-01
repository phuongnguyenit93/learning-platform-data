# Diễn tập quay lui trước khi cần dùng trong sự cố

Một bản phát hành có thể gây lỗi chỉ sau khi nhận traffic production: latency tăng, tỷ lệ giao dịch thất bại cao, worker không xử lý được message hoặc một thay đổi cấu hình làm dependency mất kết nối. Khi đó, đội vận hành cần đưa dịch vụ về trạng thái an toàn nhanh chóng. Nếu quy trình quay lui (rollback) chỉ tồn tại dưới dạng một dòng trong kế hoạch triển khai mà chưa từng được thực hiện, người trực có thể phát hiện quá muộn rằng artifact cũ không còn, migration không tương thích, quyền truy cập thiếu hoặc traffic không thể chuyển lại.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Diễn tập rollback trước khi xảy ra sự cố giúp chứng minh đội ngũ có thể nhận diện điều kiện cần quay lui, đưa ra quyết định đúng thẩm quyền, khôi phục phiên bản và cấu hình phù hợp, xác minh chức năng, đồng thời bảo vệ dữ liệu đã phát sinh trong thời gian phát hành.

Bài học này hướng dẫn cách phân biệt rollback ứng dụng với phục hồi dữ liệu, chuẩn bị điều kiện tương thích, xây dựng kịch bản diễn tập, thực hiện từng bước, kiểm chứng kết quả, đo thời gian phục hồi và lưu bằng chứng cho Operational Readiness Review (ORR). Mục tiêu là làm cho quy trình quay lui có thể lặp lại, có người chịu trách nhiệm và có giới hạn an toàn rõ ràng.

## 1. Vì sao phải diễn tập rollback?

Rollback là một phương án giảm thiểu tác động khi phiên bản mới, cấu hình hoặc thay đổi hạ tầng gây ra lỗi. Quy trình này cần hoạt động dưới áp lực thời gian, khi người dùng đang bị ảnh hưởng và đội ngũ có thể không truy cập được một số hệ thống.

Diễn tập trước giúp phát hiện:

- Artifact của phiên bản trước không còn trong registry hoặc không thể triển khai lại.
- Manifest, IaC, cấu hình hoặc secret reference của phiên bản cũ đã bị thay đổi.
- Database schema mới không còn tương thích với ứng dụng cũ.
- Traffic routing hoặc load balancer không thể chuyển về pool cũ.
- Người trực không có quyền thực hiện rollback hoặc thiếu quyền phê duyệt.
- Migration đã xóa hoặc biến đổi dữ liệu khiến không thể quay về trạng thái trước.
- Queue chứa message theo schema mới nhưng consumer cũ không đọc được.
- Feature flag đã bật và tạo side effect không thể đảo ngược.
- Runbook thiếu bước xác minh nên đội ngũ tưởng rollback thành công dù lỗi vẫn còn.

Diễn tập cũng giúp thống nhất ngôn ngữ và trách nhiệm giữa service owner, release owner, platform, data, security và on-call. Khi sự cố xảy ra, mọi người biết ai có quyền dừng rollout, ai quyết định rollback, ai thực hiện và ai xác nhận dịch vụ đã phục hồi.

## 2. Phân biệt rollback, roll forward và restore

Các hành động này có thể cùng xuất hiện trong một sự cố nhưng không thể thay thế cho nhau.

| Hành động | Mục tiêu | Ví dụ |
|---|---|---|
| Rollback release | Đưa ứng dụng hoặc cấu hình về phiên bản đã biết ổn định | Triển khai lại image của release trước |
| Roll forward | Sửa lỗi bằng phiên bản mới hơn khi quay về phiên bản cũ không an toàn hoặc không tương thích | Phát hành bản vá tương thích với schema hiện tại |
| Restore data | Khôi phục dữ liệu từ backup hoặc point-in-time recovery | Phục hồi database về một mốc trước khi dữ liệu bị hỏng |
| Traffic failback | Chuyển traffic về vùng, cluster hoặc pool trước đó | Chuyển load balancer về blue environment |
| Compensation | Thực hiện hành động nghiệp vụ bù cho side effect đã xảy ra | Hoàn tiền một giao dịch đã thu nhưng đơn hàng không thể hoàn tất |

Rollback ứng dụng không tự động khôi phục dữ liệu. Triển khai lại image cũ không đảo ngược các bản ghi đã được tạo bởi phiên bản mới, không hoàn tác giao dịch ở provider và không khôi phục cột database đã bị xóa.

Một kế hoạch release cần ghi rõ phạm vi rollback: binary/image, cấu hình, feature flag, routing, schema, dữ liệu, queue và dependency. Với mỗi phần, xác định hành động quay lui có khả thi hay cần forward-fix/restore.

## 3. Xác định trigger và quyền quyết định rollback

Rollback cần được kích hoạt theo tiêu chí có thể quan sát, không chỉ dựa vào cảm giác rằng bản phát hành “có vẻ không ổn”.

### Trigger kỹ thuật và nghiệp vụ

Các tín hiệu có thể kích hoạt đánh giá rollback:

- Error rate vượt ngưỡng đã phê duyệt hoặc tăng mạnh so với baseline.
- p95/p99 latency vượt SLO trong thời gian xác định.
- SLI availability hoặc tỷ lệ giao dịch thành công suy giảm.
- Error budget burn rate tăng bất thường.
- Crash loop, startup failure hoặc readiness thất bại trên nhiều instance.
- Queue lag, retry hoặc dead-letter count tăng vượt giới hạn.
- Database lock, connection pool saturation hoặc query latency tăng sau release.
- Sai lệch dữ liệu, giao dịch trùng hoặc lỗi mapping có ảnh hưởng nghiệp vụ.
- Security alert, quyền truy cập ngoài dự kiến hoặc lộ secret.
- Dependency critical không thể truy cập do thay đổi mới.

Ngưỡng cụ thể phải phù hợp với SLI/SLO và mức độ nghiêm trọng của dịch vụ. Một lỗi bảo mật nghiêm trọng hoặc dữ liệu sai có thể yêu cầu dừng phát hành ngay cả khi dashboard availability vẫn xanh.

### Quyền và vai trò

Xác định trước:

- Ai có quyền tuyên bố release cần rollback.
- Ai có quyền dừng rollout hoặc đóng traffic.
- Ai thực hiện thao tác triển khai lại hoặc chuyển routing.
- Ai chịu trách nhiệm về schema và dữ liệu.
- Ai phê duyệt hành động restore hoặc compensation.
- Ai thông báo incident status và cập nhật stakeholder.
- Ai xác nhận điều kiện kết thúc rollback.

Trong sự cố nghiêm trọng, runbook có thể cho phép incident commander hoặc on-call lead dừng rollout ngay để hạn chế blast radius, sau đó hoàn tất phê duyệt theo quy trình. Cần ghi rõ thẩm quyền này thay vì để người trực tự suy đoán.

### Phân biệt stop, rollback và forward-fix

- **Stop rollout:** ngừng đưa phiên bản mới tới thêm instance hoặc traffic.
- **Rollback:** quay lại phiên bản đã biết ổn định khi ứng dụng, cấu hình và dữ liệu tương thích.
- **Forward-fix:** sửa trên trạng thái hiện tại khi rollback có thể gây lỗi hoặc mất dữ liệu.
- **Restore:** phục hồi dữ liệu khi có hỏng/mất dữ liệu và có điểm khôi phục phù hợp.

Không phải mọi sự cố đều cần rollback. Nếu lỗi nằm ở dependency ngoài và phiên bản mới không phải nguyên nhân, rollback có thể làm tình hình phức tạp hơn. Cần đối chiếu timeline, telemetry và thay đổi gần nhất trước khi chọn hành động.

## 4. Chuẩn bị điều kiện rollback trước khi release

Rollback bắt đầu từ thiết kế release. Nếu artifact, cấu hình, schema hoặc dữ liệu không tương thích, việc diễn tập vào phút cuối sẽ chỉ phát hiện một phương án không thể thực hiện.

### Artifact và release metadata

Mỗi release cần có:

- Artifact/image bất biến với version hoặc digest rõ ràng.
- Release manifest xác định chính xác phiên bản đã triển khai.
- Cấu hình và feature flag tương ứng.
- Dependency và runtime version.
- Schema version và migration reference.
- SBOM, chữ ký hoặc bằng chứng kiểm tra artifact theo quy trình bảo mật.
- Hướng dẫn triển khai lại và nguồn artifact dự phòng.

Không dựa vào tag có thể bị ghi đè như latest để xác định phiên bản rollback. Cần dùng digest hoặc version bất biến đã được xác minh.

### Cấu hình và feature flag

Lưu lại cấu hình trước và sau release, bao gồm:

- Endpoint và routing.
- Timeout, retry, pool size và concurrency.
- Feature flag, rollout percentage và audience.
- Secret reference/version và certificate reference.
- Network policy, permission và service identity.
- Autoscaling policy và resource limit.

Nếu cấu hình mới có side effect hoặc thay đổi dữ liệu, tắt feature flag không nhất thiết hoàn tác những gì đã xảy ra. Ghi rõ flag nào chỉ điều khiển đường đi xử lý, flag nào có thể thay đổi hành vi ghi dữ liệu hoặc giao tiếp với hệ thống ngoài.

### Database và schema compatibility

Chiến lược expand-and-contract giúp giữ khả năng chạy song song giữa phiên bản cũ và mới:

1. Expand: thêm schema mới theo cách phiên bản cũ vẫn tương thích.
2. Deploy: triển khai phiên bản hỗ trợ schema mới.
3. Backfill: chuyển đổi dữ liệu và xác minh.
4. Switch: chuyển đọc/ghi sang cấu trúc mới.
5. Observe: theo dõi tính đúng đắn và hiệu năng.
6. Contract: chỉ xóa cấu trúc cũ khi không còn consumer phụ thuộc và rollback window đã kết thúc.

Migration phá hủy dữ liệu hoặc xóa cột trước khi hết thời gian rollback làm phương án quay về phiên bản cũ trở nên không khả thi. Cần tách bước contract khỏi release chính hoặc chuẩn bị forward-fix/restore với rủi ro được phê duyệt.

### Queue và event contract

Nếu phiên bản mới phát message theo schema mới, consumer cũ phải có khả năng đọc hoặc message cần được version hóa. Cần ghi:

- Schema version và compatibility policy.
- Producer/consumer đang chạy ở release nào.
- Message chưa xử lý có thể được consumer cũ đọc không.
- Có thể tạm dừng publish hoặc drain queue không.
- Replay có thể tạo side effect lặp không và idempotency được bảo vệ ra sao.

Không chuyển consumer về phiên bản cũ khi queue còn message mà phiên bản cũ không hiểu, trừ khi có bước chuyển đổi hoặc cách ly message được kiểm chứng.

## 5. Lập kế hoạch diễn tập rollback

Diễn tập cần có mục tiêu, phạm vi và tiêu chí thành công rõ ràng. Có thể bắt đầu bằng walkthrough trên bàn, sau đó thử nghiệm thực tế trong môi trường staging hoặc một phạm vi production được kiểm soát.

### Xác định mục tiêu

Ví dụ:

- Đo thời gian từ quyết định rollback tới khi traffic phục hồi.
- Xác minh artifact trước đó có thể lấy và triển khai.
- Chứng minh cấu hình và secret reference cũ còn khả dụng.
- Kiểm tra routing chuyển về pool ổn định.
- Xác nhận schema mới vẫn tương thích với ứng dụng cũ.
- Kiểm tra worker và queue tiếp tục xử lý đúng.
- Đánh giá quyền truy cập và khả năng phối hợp của người trực.
- Xác minh SLI/SLO phục hồi sau rollback.

### Chọn loại diễn tập

| Loại | Cách thực hiện | Giá trị |
|---|---|---|
| Tabletop | Đi qua runbook và quyết định bằng tình huống giả định | Phát hiện thiếu vai trò, quyền, thông tin và bước xử lý |
| Component rehearsal | Thử rollback một service hoặc worker riêng trong môi trường test | Kiểm tra artifact, config, health check và dữ liệu cục bộ |
| Staging end-to-end | Thực hiện release, tạo traffic thử, kích hoạt trigger và rollback | Kiểm tra toàn bộ đường đi trong môi trường gần production |
| Canary rollback | Dừng hoặc chuyển ngược một phần traffic theo phạm vi nhỏ được duyệt | Kiểm tra hành vi routing và quan sát trong điều kiện thực tế |
| Production exercise | Diễn tập có kiểm soát trên production theo change được phê duyệt | Xác minh quy trình thực tế với blast radius và giám sát nghiêm ngặt |

Không cần bắt đầu bằng production exercise. Chọn mức diễn tập phù hợp với rủi ro, độ trưởng thành và khả năng cô lập. Mọi thử nghiệm production cần phạm vi, người phê duyệt, điều kiện dừng và phương án khôi phục đã được xác nhận.

### Xác định phạm vi và điều kiện an toàn

Trước khi diễn tập, ghi:

- Service, region, cluster, tenant và phần traffic chịu ảnh hưởng.
- Release hiện tại và release đích khi rollback.
- Dữ liệu và dependency có thể bị tác động.
- Người tham gia, người chỉ huy và người quan sát.
- Cửa sổ diễn tập và kênh liên lạc.
- SLI/SLO và ngưỡng dừng thử nghiệm.
- Backup/restore point và phương án khôi phục.
- Các hành động không được thực hiện trong diễn tập.

Không sử dụng dữ liệu thật hoặc gọi provider bên ngoài theo cách tạo giao dịch thật nếu chưa có phê duyệt. Có thể dùng sandbox, synthetic data, test tenant hoặc traffic replay đã được làm sạch.

## 6. Kịch bản diễn tập và tiêu chí thành công

Một kịch bản tốt mô tả tín hiệu ban đầu, điều kiện quyết định, hành động, kết quả mong đợi và bằng chứng phải thu thập.

### Kịch bản mẫu

| Thành phần | Nội dung |
|---|---|
| Tình huống | Release mới làm tỷ lệ lỗi tạo đơn vượt ngưỡng |
| Phát hiện | Alert error rate và synthetic order check |
| Quyết định | Incident commander dừng rollout và phê duyệt rollback |
| Hành động | Chuyển traffic về release trước, giữ schema tương thích |
| Xác minh | Tạo đơn thử, đọc trạng thái, kiểm tra queue và database |
| Theo dõi | Error rate, p95 latency, queue lag và business success |
| Điều kiện hoàn tất | SLI/SLO trở về ngưỡng, không có dữ liệu sai hoặc message mất |
| Bằng chứng | Timeline, deployment event, dashboard, log và sign-off |

### Tiêu chí chấp nhận

- Đội ngũ nhận diện trigger và dừng rollout trong thời gian mục tiêu.
- Người có thẩm quyền đưa ra quyết định đúng theo quy trình.
- Artifact/config cũ được xác định và triển khai đúng.
- Traffic được chuyển về phiên bản ổn định.
- Database và message contract vẫn tương thích.
- Chức năng critical hoạt động đầu cuối sau rollback.
- Không phát sinh side effect trùng, mất dữ liệu hoặc queue message bị xử lý sai.
- SLI/SLO phục hồi trong mục tiêu đã đặt.
- Runbook và bằng chứng được cập nhật từ kết quả thực tế.

Nếu một bước chỉ hoàn tất nhờ người biết trước một lệnh không có trong runbook, ghi nhận đó là gap cần sửa. Mục tiêu là người trực đủ điều kiện có thể thực hiện quy trình từ tài liệu được bàn giao.

## 7. Quy trình rollback tham khảo

Thứ tự cụ thể phụ thuộc nền tảng và kiến trúc. Một quy trình tổng quát có thể gồm:

1. Xác nhận incident, phạm vi ảnh hưởng và release liên quan.
2. Dừng rollout hoặc ngăn traffic mới tới phiên bản lỗi.
3. Ghi lại trạng thái, timeline, metric và bằng chứng trước khi thay đổi.
4. Xác nhận release đích, artifact digest và cấu hình cần khôi phục.
5. Kiểm tra tương thích schema, event và dữ liệu.
6. Thực hiện rollback ứng dụng/config hoặc traffic theo runbook.
7. Chờ startup và readiness đạt; không đưa instance vào traffic chỉ vì process đã chạy.
8. Chạy smoke test và synthetic test trên chức năng critical.
9. Xác minh worker, queue, scheduler và dependency.
10. Theo dõi SLI/SLO, error rate, latency, saturation và business invariant.
11. Quyết định mở lại traffic theo từng đợt hoặc giữ degraded mode.
12. Ghi nhận thời gian, kết quả, ngoại lệ và người xác nhận.

~~~mermaid
flowchart TD
    A[Alert hoặc phát hiện lỗi release] --> B[Đánh giá ảnh hưởng và trigger]
    B --> C{Có cần rollback?}
    C -- Không --> D[Tiếp tục điều tra hoặc forward-fix]
    C -- Có --> E[Dừng rollout và giữ bằng chứng]
    E --> F[Kiểm tra artifact, config và data compatibility]
    F --> G{Rollback an toàn?}
    G -- Không --> H[Chọn forward-fix hoặc recovery plan]
    G -- Có --> I[Triển khai release ổn định]
    I --> J[Readiness và smoke test]
    J --> K{Chức năng và SLI/SLO đạt?}
    K -- Không --> H
    K -- Có --> L[Mở traffic có kiểm soát]
    L --> M[Theo dõi và sign-off]
~~~

### Giữ bằng chứng trước khi thay đổi

Trong sự cố, không trì hoãn hành động khẩn cấp chỉ để thu thập quá nhiều dữ liệu. Tuy nhiên, cần giữ tối thiểu:

- Release ID, image digest và deployment timeline.
- Metric/alert tại thời điểm phát hiện.
- Log, trace và correlation ID liên quan.
- Schema version, migration state và queue checkpoint.
- Feature flag/configuration state.
- Quyết định, người phê duyệt và timestamp.

Những thông tin này giúp điều tra nguyên nhân và xác nhận rollback đã xử lý đúng vấn đề.

## 8. Xử lý database migration và dữ liệu phát sinh sau release

Đây là phần thường làm rollback phức tạp nhất. Ứng dụng có thể quay về image cũ trong vài phút, nhưng dữ liệu đã được ghi theo cấu trúc mới có thể không tương thích.

### Trường hợp có thể rollback ứng dụng

Rollback thường khả thi hơn khi:

- Migration chỉ thêm cột hoặc bảng mới mà phiên bản cũ bỏ qua được.
- Default và constraint mới không làm thay đổi hành vi ghi cũ.
- Phiên bản cũ vẫn đọc được các bản ghi do phiên bản mới tạo.
- Event/message schema vẫn tương thích ngược.
- Không có dữ liệu bị xóa hoặc biến đổi không thể đảo ngược.

### Trường hợp không nên rollback trực tiếp

- Cột cũ đã bị xóa hoặc đổi nghĩa.
- Dữ liệu mới chỉ tồn tại trong cấu trúc mới.
- Phiên bản cũ ghi đè hoặc bỏ qua trường mới quan trọng.
- Message mới không tương thích với consumer cũ.
- Migration đã thực hiện side effect bên ngoài hoặc thay đổi ledger.
- Việc restore database về mốc cũ sẽ xóa giao dịch hợp lệ phát sinh sau mốc đó.

Khi đó, cần cân nhắc forward-fix, migration sửa ngược có kiểm soát, dual-read/dual-write tạm thời hoặc restore/PITR sau khi đánh giá dữ liệu có thể mất. Không chạy migration down chỉ vì công cụ có lệnh rollback; migration down có thể không đảo ngược dữ liệu một cách an toàn.

### Phân biệt rollback schema và rollback data

Rollback schema thay đổi cấu trúc database. Rollback data có thể cần biến đổi giá trị hoặc phục hồi từ backup. Hai thao tác có thể có rủi ro và thời gian khác nhau.

Trước khi diễn tập, ghi rõ:

- Migration nào reversible và điều kiện cụ thể.
- Migration nào chỉ có forward-fix.
- Dữ liệu mới phát sinh sau cutover được xử lý ra sao.
- Cách đối soát trước khi chuyển writer.
- RPO, backup point và thời gian restore.
- Người có quyền phê duyệt restore hoặc mất dữ liệu có chủ đích.

## 9. Queue, event và side effect bên ngoài

Rollback release có thể đưa producer hoặc consumer về phiên bản cũ trong khi message đang nằm trong queue được tạo bởi phiên bản mới.

Kiểm tra:

- Producer cũ/mới có tương thích schema với consumer hiện tại không?
- Message chưa xử lý có thể được drain trước khi rollback không?
- Có cần giữ queue, pause consumer hoặc chuyển sang consumer tương thích không?
- Event replay có thể tạo side effect trùng không?
- Inbox/deduplication và idempotency key có còn hiệu lực sau rollback không?
- Outbox event đã publish có cần đối soát không?

Với payment, email, webhook hoặc hệ thống bên ngoài, rollback ứng dụng không thể thu hồi side effect đã xảy ra. Cần dùng operation ID, provider reference và reconciliation để xác định trạng thái; compensation cần được phê duyệt và có idempotency riêng.

Không xóa queue hoặc reset offset như một bước rollback mặc định. Làm vậy có thể mất công việc hoặc xử lý lại side effect. Mọi thay đổi checkpoint cần có phạm vi và bằng chứng.

## 10. Kiểm chứng sau rollback

Rollback chỉ được coi là thành công khi dịch vụ hoạt động đúng ở cấp người dùng và nghiệp vụ. Trạng thái deployment healthy không đủ nếu ứng dụng vẫn đọc sai dữ liệu hoặc worker không xử lý công việc.

### Kiểm tra kỹ thuật

- Deployment đang chạy đúng release ID và image digest mong đợi.
- Replica đủ số lượng và readiness đạt.
- Config, secret reference, certificate và feature flag ở trạng thái đúng.
- Database connection, schema và migration state tương thích.
- Network, proxy và dependency hoạt động.
- Queue consumer, scheduler và worker đã phục hồi.
- Không có crash loop, retry storm hoặc dead-letter tăng bất thường.

### Kiểm tra nghiệp vụ

- Thực hiện synthetic transaction hoặc hành trình thử đã được phê duyệt.
- Kiểm tra dữ liệu được tạo/cập nhật đúng.
- Kiểm tra trạng thái đơn hàng, payment và ledger.
- Kiểm tra event được phát và consumer xử lý.
- Đối soát dữ liệu trong cửa sổ release.
- Xác nhận không có giao dịch trùng hoặc side effect không mong muốn.

### Kiểm tra SLI/SLO

Theo dõi ít nhất:

- Availability và tỷ lệ request thành công.
- p95/p99 latency.
- Error rate theo endpoint và loại nghiệp vụ.
- Throughput và saturation.
- Queue lag, retry và dead-letter count.
- Database lock, query latency và connection pool.
- Error budget burn rate.

So sánh với baseline trước release và mục tiêu SLO. Cần có cửa sổ ổn định đủ dài để tránh tuyên bố phục hồi chỉ từ một vài request thành công.

## 11. Đo thời gian rollback và mức độ phục hồi

Diễn tập nên tạo dữ liệu để đánh giá khả năng đáp ứng mục tiêu phục hồi, thay vì chỉ đánh dấu “đã chạy thành công”.

### Các mốc thời gian

- Detection time: từ lúc lỗi bắt đầu đến khi được phát hiện.
- Decision time: từ lúc phát hiện đến quyết định dừng/rollback.
- Execution time: từ lúc bắt đầu rollback đến khi triển khai hoặc chuyển traffic xong.
- Readiness time: từ khi artifact mới chạy đến khi đủ điều kiện nhận traffic.
- Validation time: thời gian smoke test, synthetic test và kiểm tra nghiệp vụ.
- Recovery time: từ khi sự cố bắt đầu hoặc được xác định theo quy ước đến khi dịch vụ phục hồi đạt tiêu chí.

Định nghĩa mốc bắt đầu và kết thúc trước khi đo. Không so sánh hai lần diễn tập nếu một lần tính tới deployment healthy còn lần kia tính tới chức năng nghiệp vụ phục hồi.

### Chỉ số đánh giá

- Rollback success rate.
- Thời gian rollback p50/p95 qua nhiều lần diễn tập.
- Tỷ lệ bước phải làm thủ công ngoài runbook.
- Tỷ lệ instance/traffic chuyển thành công.
- SLI/SLO degradation trong quá trình rollback.
- Số lỗi dữ liệu hoặc side effect phát sinh.
- Thời gian cần để phát hiện và đối soát dữ liệu sau rollback.
- Mức độ đầy đủ của evidence và sign-off.

So sánh thời gian phục hồi với RTO đã phê duyệt. Nếu thời gian rollback vượt RTO, cần điều chỉnh release strategy, warm capacity, automation, quyền truy cập hoặc phương án forward-fix.

## 12. Các chiến lược phát hành và hành vi rollback

### Rolling deployment

Thay từng nhóm instance bằng phiên bản mới. Khi lỗi xuất hiện, cần triển khai lại phiên bản cũ theo batch và kiểm soát số instance còn phục vụ. Kiểm tra schema và message compatibility trong toàn bộ giai đoạn.

### Blue-green deployment

Duy trì hai môi trường/pool, triển khai phiên bản mới vào pool chưa nhận traffic rồi chuyển routing. Rollback có thể là chuyển traffic về pool cũ nếu pool đó còn hoạt động, dữ liệu tương thích và không có thay đổi không thể đảo ngược. Không xóa pool cũ quá sớm.

### Canary release

Chỉ một tỷ lệ nhỏ traffic đi tới phiên bản mới. Theo dõi metric và business outcome trước khi tăng dần. Nếu trigger xảy ra, dừng tăng tỷ lệ và đưa traffic canary về phiên bản ổn định. Cần kiểm tra session affinity, cache và dữ liệu dùng chung giữa hai phiên bản.

### Feature flag

Có thể tắt một chức năng mà không triển khai lại toàn bộ ứng dụng. Tuy nhiên, flag chỉ là cơ chế điều khiển hành vi; nó không tự hoàn tác dữ liệu hoặc side effect đã tạo. Cần kiểm thử cả đường bật, đường tắt và trạng thái mặc định khi flag service không khả dụng.

### So sánh

| Chiến lược | Cách quay lui | Điều kiện quan trọng |
|---|---|---|
| Rolling | Triển khai lại bản cũ theo batch | Đủ capacity trong lúc thay thế; schema tương thích |
| Blue-green | Chuyển routing về pool cũ | Pool cũ còn sống và dữ liệu dùng chung tương thích |
| Canary | Chuyển tỷ lệ traffic khỏi canary | Metric đủ nhanh, routing chính xác và không có side effect không đảo ngược |
| Feature flag | Tắt hành vi mới | Flag propagation nhanh và side effect đã được xử lý riêng |

## 13. Runbook và chuẩn bị người thực hiện

Runbook cần đủ rõ để người trực có thể thực hiện dưới áp lực mà không phải tự suy đoán lệnh, quyền hoặc thứ tự.

### Nội dung runbook

- Điều kiện kích hoạt và ngưỡng rollback.
- Release ID/version đích và artifact digest.
- Lệnh hoặc workflow triển khai lại đã được xác minh.
- Cấu hình, secret reference và feature flag cần khôi phục.
- Các kiểm tra schema, migration và queue compatibility.
- Cách dừng rollout, chuyển traffic và drain request.
- Smoke test, synthetic test và business validation.
- Dashboard, alert và ngưỡng xác nhận phục hồi.
- Hành động khi rollback thất bại hoặc không an toàn.
- Escalation, owner và quyền phê duyệt.
- Cách lưu evidence và đóng incident/change.

### Quyền và công cụ

Xác minh người trực có thể truy cập:

- Deployment platform và artifact registry.
- Source of truth của cấu hình và release manifest.
- Secret manager và certificate authority theo quyền cần thiết.
- Cloud/network/load balancer control plane.
- Database migration status và backup catalog.
- Dashboard, log, trace và incident communication channel.

Nếu rollback phụ thuộc một tài khoản break-glass, phải diễn tập quy trình lấy quyền, MFA, approval và audit. Không ghi mật khẩu hoặc token vào runbook.

### Bảo vệ thao tác

Với thao tác có thể gây mất dữ liệu hoặc chuyển traffic production:

- Xác định người thực hiện và người xác nhận.
- Dùng change/incident record để lưu quyết định.
- Hiển thị rõ môi trường, cluster và release đích trước khi chạy.
- Có bước xác nhận trước thao tác destructive.
- Lưu log thực thi và timestamp.
- Có điều kiện dừng nếu trạng thái thực tế khác giả định.

## 14. Ví dụ: diễn tập rollback Order API

Giả sử release mới của Order API thay đổi logic kiểm tra tồn kho. Sau khi canary nhận 10% traffic, synthetic test và dashboard cho thấy tỷ lệ tạo đơn thất bại tăng vượt ngưỡng. Database migration chỉ thêm cột mới, chưa xóa cột cũ; phiên bản trước vẫn có thể chạy với schema hiện tại.

Nhóm thực hiện:

1. On-call xác nhận alert, lưu release ID, dashboard và trace mẫu.
2. Release owner dừng rollout ở 10% và incident commander quyết định rollback.
3. Kiểm tra image digest của release trước, config và feature flag.
4. Chuyển traffic canary về pool ổn định hoặc triển khai lại phiên bản trước.
5. Chờ readiness, chạy synthetic order và kiểm tra database write.
6. Xác minh worker, queue, payment operation và inventory reservation.
7. Đối soát các đơn được tạo trong khoảng canary; kiểm tra idempotency và trạng thái tồn kho.
8. Theo dõi error rate, p95 latency, queue lag và tỷ lệ tạo đơn thành công trong cửa sổ ổn định.
9. Ghi thời gian từ quyết định đến phục hồi, các bước thủ công và vấn đề phát hiện.
10. Cập nhật runbook, mở defect cho logic tồn kho và yêu cầu review trước lần release tiếp theo.

Trong diễn tập, nhóm cũng thử một tình huống phụ: nếu migration đã xóa cột cũ, phiên bản trước có thể không chạy được. Khi đó, quy trình phải dừng rollback tự động và chuyển sang forward-fix hoặc kế hoạch restore đã được đánh giá, thay vì tiếp tục triển khai một binary không tương thích.

## 15. Bằng chứng cần có trong Operational Readiness Review

ORR cần xem bằng chứng cho thấy rollback đã được chuẩn bị và diễn tập trong điều kiện đại diện.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Rollback policy | Trigger, thẩm quyền, phạm vi và lựa chọn rollback/forward-fix |
| Release inventory | Artifact digest, manifest, config và phiên bản trước |
| Compatibility assessment | Schema, data, event, queue và dependency compatibility |
| Rehearsal plan | Mục tiêu, phạm vi, người tham gia, điều kiện dừng và môi trường |
| Rehearsal report | Timeline, bước thực hiện, kết quả và sai lệch |
| Validation evidence | Smoke test, synthetic test, business check và SLI/SLO |
| Data safety evidence | Migration state, backup point, idempotency và reconciliation |
| Runbook | Lệnh/workflow, quyền, escalation và hành động khi thất bại |
| Monitoring | Alert, dashboard và điều kiện xác nhận phục hồi |
| Ownership/sign-off | Người phê duyệt, người thực hiện và người xác nhận |

### Câu hỏi ORR

- Có thể xác định chính xác release ổn định trước đó và artifact của nó không?
- Trigger rollback gắn với SLI/SLO và rủi ro nghiệp vụ chưa?
- Ai có quyền dừng rollout, rollback và quyết định forward-fix?
- Schema/data/event có tương thích với phiên bản trước không?
- Các migration phá hủy có được trì hoãn tới sau rollback window không?
- Queue và side effect bên ngoài có phương án đối soát không?
- Rollback đã được diễn tập và đo thời gian chưa?
- Smoke test và business validation có chứng minh chức năng phục hồi không?
- Runbook có thể được người trực thực hiện bằng quyền hiện có không?
- Các gap từ diễn tập đã có owner và deadline chưa?

Nếu rollback chỉ được mô tả trên giấy hoặc chưa kiểm tra tương thích dữ liệu, ORR cần ghi nhận gap và xác định phương án giảm thiểu trước khi chấp nhận release.

## 16. Checklist trước khi bàn giao

Trước khi xác nhận quy trình rollback sẵn sàng:

- [ ] Có trigger và ngưỡng rollback rõ ràng.
- [ ] Quyền quyết định, thực hiện và xác nhận đã được phân công.
- [ ] Artifact và release manifest trước đó còn truy cập được, định danh bất biến.
- [ ] Cấu hình, feature flag, secret reference và routing có thể khôi phục.
- [ ] Schema, migration, dữ liệu và event contract đã được đánh giá tương thích.
- [ ] Có kế hoạch riêng cho forward-fix/restore khi rollback không an toàn.
- [ ] Queue, worker, idempotency và side effect bên ngoài được xem xét.
- [ ] Diễn tập đã bao phủ stop rollout, rollback, readiness và business validation.
- [ ] Có điều kiện dừng, blast radius và phương án phục hồi cho buổi diễn tập.
- [ ] SLI/SLO, error rate, latency và business outcome được theo dõi sau rollback.
- [ ] Thời gian rollback được đo và so sánh với RTO.
- [ ] Runbook, quyền truy cập, dashboard và escalation đã được kiểm tra.
- [ ] Bằng chứng diễn tập, gap, owner và deadline được lưu.
- [ ] Các hành động contract/destructive chỉ diễn ra sau khi rollback window kết thúc.

## Kết luận

Rollback chỉ đáng tin cậy khi đội ngũ đã chuẩn bị artifact, cấu hình, quyền, tính tương thích dữ liệu và cách xác minh kết quả. Diễn tập cần đi qua toàn bộ quá trình từ nhận diện trigger, dừng rollout, chọn hành động, chuyển traffic hoặc triển khai lại, tới kiểm tra chức năng và SLI/SLO.

Khi diễn tập phát hiện migration không thể đảo ngược, queue không tương thích hoặc side effect bên ngoài chưa được đối soát, nhóm có thể thiết kế forward-fix và recovery path trước khi xảy ra sự cố. Ghi lại thời gian, bằng chứng, gap và người chịu trách nhiệm giúp Operational Readiness Review đánh giá khả năng phục hồi dựa trên thực tế thay vì giả định.
