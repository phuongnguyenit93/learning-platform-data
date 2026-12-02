# Xác định điều kiện ra quyết định trước khi triển khai

Khi một release gặp vấn đề, nhóm vận hành thường phải quyết định trong thời gian ngắn: tiếp tục rollout, tạm dừng để điều tra, rollback về phiên bản trước hay roll-forward bằng một bản sửa lỗi. Nếu chỉ bắt đầu thảo luận khi sự cố đã xảy ra, nhóm dễ mất thời gian tìm người quyết định, xác định mức độ ảnh hưởng và kiểm tra xem dữ liệu có còn tương thích với phiên bản cũ hay không.

Vì vậy, quyết định phục hồi cần được chuẩn bị trước khi triển khai. Nhóm phải xác định rủi ro của thay đổi, điều kiện dừng, khả năng rollback, giới hạn dữ liệu, mục tiêu phục hồi, người có quyền quyết định và các bước kiểm chứng. Trong DEVOPS_DEPLOYMENT_FUNDAMENTALS, đây là cơ sở để chọn hành động phù hợp khi rollout không đạt yêu cầu và giảm thời gian hệ thống ở trạng thái không ổn định.

## 1. Vì sao cần xác định điều kiện trước release?

Rollback và roll-forward đều có thể gây thêm rủi ro nếu thực hiện sai thời điểm. Rollback code cũ trong khi schema đã thay đổi có thể khiến ứng dụng không đọc được dữ liệu. Roll-forward một bản sửa nhanh khi nguyên nhân chưa rõ có thể mở rộng phạm vi ảnh hưởng. Tiếp tục rollout khi chỉ số đang xấu có thể đưa lỗi đến nhiều người dùng hơn.

Xác định điều kiện trước release giúp nhóm:

- Nhận biết tín hiệu nào yêu cầu dừng ngay và tín hiệu nào cần quan sát thêm.
- Biết rollback có khả thi về artifact, cấu hình, schema và dữ liệu hay không.
- Chọn roll-forward khi thay đổi dữ liệu không thể đảo ngược hoặc bản cũ không còn tương thích.
- Giới hạn blast radius bằng cách dừng tăng traffic, cô lập cohort hoặc giữ các region chưa triển khai.
- Rút ngắn thời gian ra quyết định nhờ ngưỡng, vai trò và runbook đã thống nhất.
- Đảm bảo có đủ người, quyền truy cập, artifact và tài nguyên để phục hồi.

Một kế hoạch phục hồi tốt không chỉ ghi “có thể rollback”. Nó phải mô tả rollback về trạng thái nào, điều kiện nào cho phép thực hiện, dữ liệu nào có thể bị ảnh hưởng, ai thực hiện và làm sao xác nhận dịch vụ đã phục hồi.

## 2. Phân loại thay đổi và mức độ rủi ro

Trước khi chọn chiến lược rollout, hãy phân loại thay đổi theo tác động nếu có lỗi. Không phải mọi release đều có cùng mức rủi ro.

| Loại thay đổi | Rủi ro cần đánh giá | Bằng chứng cần có trước release |
|---|---|---|
| Thay đổi giao diện hoặc logic ít trạng thái | Lỗi chức năng, hiển thị hoặc tương tác | Smoke test và regression test các luồng chính |
| Thay đổi API hoặc contract | Consumer cũ không tương thích, lỗi tích hợp | Contract test và ma trận phiên bản được hỗ trợ |
| Thay đổi schema hoặc dữ liệu | Mất dữ liệu, sai mapping, rollback không đọc được schema | Migration plan, backup/restore test, compatibility evidence |
| Thay đổi routing hoặc network | Request đi sai backend, mất kết nối hoặc vượt ranh giới môi trường | Route diff, health check và kiểm thử đường đi |
| Thay đổi IAM, secret hoặc policy | Mất quyền hợp lệ hoặc cấp quyền vượt mức | Policy review, kiểm thử access và audit plan |
| Thay đổi nền tảng hoặc runtime | Nhiều service bị ảnh hưởng, khó cô lập nguyên nhân | Compatibility test, capacity check và recovery procedure |

Đánh giá rủi ro cần xem cả xác suất và mức độ hậu quả. Một lỗi hiếm nhưng có thể làm mất dữ liệu giao dịch cần mức kiểm soát cao hơn lỗi hiển thị có thể sửa nhanh. Phạm vi người dùng, số region, mức độ phụ thuộc và khả năng phục hồi cũng ảnh hưởng đến quyết định.

## 3. Xác định blast radius và phạm vi có thể cô lập

Blast radius là phạm vi hệ thống hoặc người dùng có thể bị ảnh hưởng nếu thay đổi gây lỗi. Trước release, cần biết thay đổi sẽ tác động đến:

- Một service hay nhiều service phụ thuộc.
- Một namespace, cluster, region hay toàn bộ production.
- Một cohort, tenant hoặc toàn bộ người dùng.
- Một loại request hay mọi luồng nghiệp vụ.
- Một tập dữ liệu hoặc toàn bộ database.
- Một worker pool, queue hoặc toàn bộ pipeline xử lý nền.

Nếu có thể, rollout nên bắt đầu trong phạm vi nhỏ: một canary pool, một region, một tenant nội bộ hoặc một nhóm node. Điều kiện dừng cần nói rõ cách ngăn mở rộng tiếp theo, chẳng hạn giữ traffic weight, pause controller, ngừng promote region tiếp theo hoặc khóa migration worker.

Không nên coi rollback là biện pháp duy nhất để giảm blast radius. Đôi khi dừng traffic đến backend lỗi, tắt feature flag hoặc cô lập một consumer là cách nhanh và ít rủi ro hơn trong khi nhóm điều tra. Các thao tác này cũng cần được chuẩn bị và kiểm thử.

## 4. Xác định các trạng thái quyết định

Một quy trình release nên định nghĩa rõ những trạng thái có thể chọn khi gặp dấu hiệu bất thường.

| Trạng thái | Khi nào dùng | Hành động chính |
|---|---|---|
| Continue | Các gate đạt, tín hiệu ổn định và mẫu quan sát đủ | Tiếp tục rollout theo kế hoạch |
| Pause | Có bất thường cần điều tra hoặc dữ liệu chưa đủ tin cậy | Dừng mở rộng, giữ nguyên traffic hiện tại và thu thập evidence |
| Stop | Điều kiện quan trọng thất bại hoặc có nguy cơ tăng tác động | Ngăn các bước triển khai tiếp theo và bảo vệ hệ thống |
| Rollback | Phiên bản trước còn tương thích và có thể phục hồi an toàn | Khôi phục artifact/cấu hình/route về trạng thái đã biết tốt |
| Roll-forward | Bản cũ không còn an toàn/tương thích hoặc sửa lỗi nhanh hơn, ít rủi ro hơn | Triển khai bản sửa mới qua các gate cần thiết |
| Mitigate | Có thể giảm tác động mà chưa cần đổi artifact | Tắt tính năng, giảm traffic, cô lập dependency hoặc giới hạn concurrency |

Pause và stop không giống nhau. Pause thường giữ trạng thái hiện tại để điều tra; stop ngăn hành động tiếp theo vì điều kiện đã vượt ngưỡng. Rollback và roll-forward là các phương án phục hồi, cần được chọn dựa trên tính tương thích và trạng thái dữ liệu.

## 5. Đặt guardrail kỹ thuật và nghiệp vụ

Guardrail là điều kiện đo được để quyết định rollout có thể tiếp tục hay phải dừng. Nên kết hợp tín hiệu kỹ thuật với tín hiệu nghiệp vụ.

### Tín hiệu kỹ thuật

- Error rate, timeout và tỷ lệ request thất bại.
- Latency p95/p99 theo route và version.
- CPU, memory, throttling, connection pool và disk I/O.
- Readiness, restart, số replica khả dụng và thời gian startup.
- Queue depth, consumer lag, database lock và replication lag.
- Tỷ lệ smoke test pass/fail và số lỗi contract.

### Tín hiệu nghiệp vụ

- Tỷ lệ thanh toán hoặc tạo đơn thành công.
- Tỷ lệ hoàn tất workflow và số giao dịch bị bỏ dở.
- Số bản ghi trùng, sai trạng thái hoặc bị đưa vào quarantine.
- Tỷ lệ yêu cầu hỗ trợ hoặc khiếu nại tăng sau release.
- Các chỉ số rủi ro đặc thù như giao dịch sai số tiền hoặc truy cập sai tenant.

Guardrail cần có ngưỡng, khoảng thời gian đánh giá, số mẫu tối thiểu và cách xử lý khi telemetry thiếu. Ví dụ, error rate tăng trong vài request đầu có thể do mẫu quá nhỏ; nhưng lỗi authorization xuyên tenant hoặc mất dữ liệu cần dừng ngay dù số lượng ít.

Ngưỡng nên dựa trên SLO, lịch sử vận hành và mức rủi ro của service. Tránh đặt một ngưỡng phần trăm giống nhau cho mọi loại API và mọi nghiệp vụ.

## 6. Phân biệt ngưỡng cảnh báo, ngưỡng dừng và ngưỡng phục hồi

Một số nhóm dùng cùng một con số cho cảnh báo và rollback, khiến quyết định quá nhạy hoặc quá chậm. Nên phân biệt:

- **Warning threshold:** yêu cầu người vận hành xem xét, nhưng chưa nhất thiết dừng rollout.
- **Pause threshold:** dừng mở rộng để điều tra hoặc chờ thêm dữ liệu.
- **Stop/rollback trigger:** điều kiện đủ nghiêm trọng để ngăn release tiếp tục và kích hoạt phương án phục hồi.
- **Recovery threshold:** điều kiện cần đạt sau khi phục hồi để mở lại traffic hoặc tiếp tục vận hành bình thường.

Ví dụ, latency p95 tăng nhẹ có thể tạo warning; tăng kéo dài qua cửa sổ quan sát có thể pause; lỗi giao dịch hoặc vi phạm bảo mật có thể yêu cầu stop ngay. Sau rollback, cần xác nhận error rate và latency trở về vùng chấp nhận, các request mới đi đến phiên bản ổn định và không còn tác vụ nền gây lỗi.

Các điều kiện này phải được định nghĩa trước khi triển khai. Không điều chỉnh ngưỡng sau khi thấy kết quả bất lợi chỉ để release vượt gate.

## 7. Đánh giá khả năng rollback trước khi deploy

Rollback chỉ khả thi khi các thành phần cần khôi phục vẫn tồn tại và tương thích. Trước release, kiểm tra ít nhất:

**Artifact:** phiên bản trước còn trong registry, digest đã biết, chữ ký và nguồn gốc xác minh được, có thể tải về trong thời gian phục hồi yêu cầu.

**Configuration:** cấu hình, manifest, secret reference và routing policy của phiên bản trước được lưu lại và còn hợp lệ.

**Runtime:** nền tảng, API và dependency vẫn hỗ trợ phiên bản cũ; không có thay đổi runtime bắt buộc khiến artifact cũ không thể chạy.

**Data/schema:** phiên bản cũ có thể đọc dữ liệu hiện tại; migration chưa xóa hoặc đổi nghĩa dữ liệu theo cách không thể đảo ngược.

**Capacity:** còn đủ tài nguyên để chạy lại phiên bản cũ, đặc biệt khi rollout mới đã thay đổi replica hoặc resource allocation.

**Stateful work:** session, queue, transaction và job đang chạy có thể được xử lý hoặc tiếp tục an toàn.

**Routing:** có thể chuyển traffic về backend cũ và xác minh propagation qua gateway, load balancer hoặc service mesh.

Nếu một điều kiện không đạt, cần ghi rõ rollback bị giới hạn và chuẩn bị roll-forward hoặc phục hồi dữ liệu tương ứng. Không nên để đến lúc sự cố mới phát hiện artifact cũ đã bị xóa hoặc schema không còn tương thích.

## 8. Đánh giá khả năng roll-forward

Roll-forward là triển khai một bản sửa hoặc phiên bản mới hơn để khắc phục vấn đề. Phương án này thường phù hợp khi:

- Bản cũ không thể đọc dữ liệu đã được chuyển đổi.
- Migration đã thực hiện thay đổi không thể đảo ngược.
- Lỗ hổng bảo mật yêu cầu bản vá mới thay vì quay lại phiên bản dễ bị khai thác.
- Lỗi có thể được sửa bằng thay đổi nhỏ, có thể kiểm thử nhanh và không làm tăng rủi ro.
- Rollback tạo downtime hoặc mất trạng thái lớn hơn so với triển khai bản sửa.

Roll-forward không có nghĩa bỏ qua kiểm thử. Bản sửa vẫn cần artifact mới, test phù hợp, compatibility check, review và rollout có kiểm soát. Nếu thời gian cấp bách, có thể dùng một tập kiểm tra rút gọn đã được định nghĩa trước cho hotfix, nhưng không nên bỏ qua kiểm tra bảo mật, dữ liệu hoặc các điều kiện cốt lõi.

Trước release, cần xác định ai có thể phê duyệt hotfix, cách tạo artifact khẩn cấp, cách kiểm tra tối thiểu và điều kiện quay lại quy trình release chuẩn sau sự cố.

## 9. Kiểm tra tương thích dữ liệu và schema

Đây thường là yếu tố quyết định rollback có an toàn hay không. Cần lập ma trận giữa phiên bản ứng dụng và trạng thái schema/dữ liệu trong suốt rollout.

| Trạng thái dữ liệu | Phiên bản cũ | Phiên bản mới | Hướng xử lý |
|---|---|---|---|
| Schema cũ, chưa migration | Có thể tương thích | Chỉ tương thích nếu hỗ trợ schema cũ | Có thể deploy code trước theo expand pattern |
| Schema mở rộng, trường mới tùy chọn | Thường vẫn tương thích nếu không phụ thuộc trường mới | Có thể đọc/ghi trường mới | Duy trì tương thích hai phiên bản |
| Backfill đang chạy | Cần biết dữ liệu nào đã chuyển | Cần xử lý cả bản ghi cũ và mới | Pause worker, giữ checkpoint và xác minh |
| Schema đã contract/xóa trường cũ | Có thể không tương thích | Tương thích với schema mới | Rollback code có thể không an toàn |
| Dữ liệu đã chuyển đổi mất thông tin | Có thể không khôi phục bằng code cũ | Tùy mapping | Cần backup/restore hoặc roll-forward |

Với expand–migrate–contract, nhóm có thể thêm cấu trúc mới theo cách phiên bản cũ vẫn hoạt động, chuyển dữ liệu theo từng phần, chuyển ứng dụng sang đọc cấu trúc mới rồi chỉ xóa cấu trúc cũ sau khi hết cửa sổ rollback. Đây là cách kéo dài khoảng thời gian mà cả hai phiên bản có thể cùng tương thích.

Nếu migration không thể đảo ngược, cần xác định rõ điểm không thể quay lại (point of no return). Sau điểm đó, rollback artifact cũ có thể bị cấm và roll-forward trở thành phương án chính.

## 10. Mục tiêu phục hồi và thời gian ra quyết định

Kế hoạch cần phù hợp với mục tiêu phục hồi của dịch vụ:

- **RTO (Recovery Time Objective):** khoảng thời gian tối đa mong muốn để khôi phục dịch vụ về mức hoạt động chấp nhận được.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian hoặc lượng dữ liệu.
- **Detection time:** thời gian từ khi lỗi xuất hiện đến khi phát hiện.
- **Decision time:** thời gian xác định hành động phục hồi.
- **Execution time:** thời gian thực hiện rollback, roll-forward hoặc mitigation.
- **Verification time:** thời gian xác nhận dịch vụ và dữ liệu đã trở lại trạng thái chấp nhận.

RTO không chỉ là thời gian chạy lệnh rollback. Nó bao gồm phát hiện, quyết định, thực thi và xác minh. Nếu runbook yêu cầu 5 phút để đổi route nhưng mất 30 phút để xác định schema có tương thích hay không, tổng thời gian phục hồi vẫn vượt mục tiêu.

RPO cần được xem xét khi thao tác phục hồi có thể làm mất hoặc bỏ qua giao dịch đã ghi. Với database, cần biết backup, snapshot, replication và transaction log có thể phục hồi đến mốc nào. Không nên tuyên bố rollback không mất dữ liệu nếu chưa kiểm thử restore và đối soát.

## 11. Chuẩn bị người quyết định và quyền thực thi

Trong sự cố, cần biết ai chịu trách nhiệm quyết định dừng rollout, ai có quyền phê duyệt rollback/roll-forward và ai thực hiện thao tác. Có thể phân công:

- **Release owner:** hiểu nội dung thay đổi, artifact và các gate đã chạy.
- **Service owner:** đánh giá tác động nghiệp vụ và mức độ nghiêm trọng.
- **Incident commander hoặc người điều phối:** tổng hợp thông tin và điều phối quyết định khi có incident.
- **Operator:** thực hiện thao tác trong quyền được cấp và xác minh trạng thái.
- **Data owner/DBA:** đánh giá schema, migration, backup và tính toàn vẹn dữ liệu.
- **Security approver:** tham gia khi thay đổi liên quan đến quyền, credential hoặc sự cố bảo mật.

Với dịch vụ nhỏ, một người có thể đảm nhận nhiều vai trò; tuy nhiên, quyền production và điều kiện phê duyệt vẫn phải rõ. Nếu có break-glass, cần điều kiện kích hoạt, thời hạn, audit và review sau sự cố.

Runbook phải nêu đường liên lạc và escalation path. Không nên để nhóm phải tìm người có quyền database hoặc người sở hữu dependency lần đầu tiên ngay trong lúc release đang gây lỗi.

## 12. Runbook và bằng chứng cần chuẩn bị

Trước release, nên chuẩn bị một bộ thông tin có thể dùng ngay khi cần phục hồi:

- Release ID, artifact digest hiện tại và digest của phiên bản trước.
- Deployment plan, target ID, scope và routing policy revision.
- Cấu hình trước/sau và secret reference tương ứng.
- Migration ID, checkpoint, watermark và trạng thái backfill.
- Backup/snapshot reference cùng bằng chứng restore gần nhất.
- Dashboard, log query, trace query và smoke test cần chạy.
- Lệnh hoặc thao tác pause, stop, rollback, roll-forward và mitigation.
- Điều kiện xác nhận phục hồi và người chịu trách nhiệm.

Runbook nên được kiểm thử trong staging hoặc diễn tập phù hợp. Một lệnh có trong tài liệu nhưng không còn quyền thực thi, tham số sai hoặc phụ thuộc vào một artifact đã hết hạn không phải phương án phục hồi đáng tin cậy.

## 13. Ma trận quyết định mẫu

Ma trận dưới đây minh họa cách chuyển tín hiệu thành hành động. Ngưỡng cụ thể cần được điều chỉnh theo SLO và mức rủi ro của từng dịch vụ.

| Tình huống quan sát | Kiểm tra bổ sung | Hành động ưu tiên |
|---|---|---|
| Smoke test critical thất bại trước khi mở traffic | Xác minh target, version, dependency và test harness | Stop rollout; sửa cấu hình hoặc chọn rollback nếu phiên bản mới không thể phục hồi |
| Canary latency tăng nhẹ, error rate ổn định, mẫu nhỏ | Tăng thời gian quan sát, phân đoạn route và workload | Pause, chưa tăng traffic |
| Error rate vượt guardrail kéo dài và có trace chỉ ra lỗi code | Xác minh artifact trước, schema và dữ liệu có tương thích không | Rollback nếu tương thích; nếu không, roll-forward có kiểm soát |
| Lỗi authorization hoặc truy cập chéo tenant | Xác minh phạm vi, audit và mức độ phơi lộ | Stop ngay, cô lập route/feature và kích hoạt quy trình security incident |
| Migration đã contract schema, phiên bản cũ không đọc được | Kiểm tra backup/restore và trạng thái dữ liệu | Ưu tiên roll-forward hoặc phục hồi dữ liệu có kiểm soát |
| Dependency bên ngoài lỗi đồng thời ở cả hai version | So sánh stable/canary, health dependency và retry pressure | Mitigate dependency, pause rollout; không rollback code nếu không liên quan |
| Một region lỗi, các region khác ổn định | Xác định lỗi hạ tầng hay artifact và khả năng cô lập region | Dừng promotion region lỗi, giữ vùng khỏe và phục hồi riêng |

Ma trận là điểm khởi đầu cho thảo luận, không thay thế đánh giá incident. Khi có dấu hiệu mất dữ liệu, truy cập trái phép hoặc ảnh hưởng an toàn, ưu tiên giới hạn tác động và bảo toàn bằng chứng trước khi thực hiện thay đổi có thể phá hủy trạng thái hiện tại.

## 14. Ví dụ: quyết định sau khi rollout Orders API

Giả sử `orders-api` phiên bản `4.3.0` được triển khai theo canary 5%. Trong vài phút đầu, p99 latency tăng và tỷ lệ tạo đơn thành công giảm. Nhóm đã chuẩn bị trước ba điều kiện:

- Nếu lỗi chỉ xuất hiện trên canary và schema vẫn tương thích với `4.2.1`, có thể dừng traffic canary và rollback.
- Nếu migration đã chuyển dữ liệu sang định dạng mới mà `4.2.1` không đọc được, không rollback code trực tiếp; cần roll-forward hoặc phục hồi dữ liệu theo kế hoạch.
- Nếu có lỗi phân quyền hoặc sai lệch dữ liệu nghiêm trọng, dừng mở rộng ngay và kích hoạt incident process bất kể tỷ lệ request bị ảnh hưởng.

Nhóm pause rollout, giữ 95% traffic ở stable và thu thập trace. Trace cho thấy lỗi xảy ra khi ghi trường `delivery_state`; kiểm tra schema xác nhận migration đã thêm trường mới nhưng chưa xóa trường cũ. Phiên bản `4.2.1` vẫn có thể đọc dữ liệu hiện tại, vì vậy rollback code và route là khả thi. Nhóm xác minh artifact cũ, chuyển traffic về stable, chạy smoke test và đối soát số đơn được tạo trong cửa sổ canary.

Nếu thay vào đó migration đã xóa trường cũ và dữ liệu không thể chuyển ngược, nhóm sẽ giữ rollout ở trạng thái dừng, đánh giá khả năng phục hồi từ backup và ưu tiên một bản sửa tương thích với schema hiện tại. Quyết định đã được chuẩn bị trước giúp nhóm chọn phương án dựa trên dữ liệu thực tế thay vì phản ứng theo cảm tính.

## 15. Diễn tập và cập nhật điều kiện sau mỗi release

Điều kiện rollback/roll-forward có thể lỗi thời khi artifact, schema, dependency, quyền hoặc kiến trúc thay đổi. Cần kiểm tra lại chúng ở mỗi release có rủi ro đáng kể và diễn tập định kỳ.

Một buổi diễn tập nên kiểm tra:

- Nhóm có phát hiện tín hiệu trong thời gian mục tiêu không?
- Dashboard có phân biệt đúng release và target không?
- Người điều phối có tìm được approver và operator không?
- Artifact cũ và cấu hình tương ứng có tải được không?
- Rollback có hoạt động khi dữ liệu ở trạng thái hiện tại không?
- Nếu rollback không thể thực hiện, roll-forward có thể hoàn tất trong RTO không?
- Backup có thể restore và dữ liệu có đối soát được không?
- Smoke test và recovery checks có xác nhận đúng trạng thái không?

Sau diễn tập hoặc sự cố, cập nhật runbook, ngưỡng, danh sách owner và các dependency. Ghi nhận điều kiện nào không rõ hoặc không thể thực thi để khắc phục trước release tiếp theo.

## 16. Checklist ra quyết định trước khi triển khai

Trước khi phê duyệt release, hãy xác nhận:

- Đã phân loại thay đổi và mức độ rủi ro.
- Blast radius, phạm vi canary và cách cô lập đã rõ.
- Warning, pause, stop, rollback và recovery thresholds được định nghĩa.
- Có số mẫu tối thiểu và cửa sổ quan sát cho các guardrail.
- Artifact, cấu hình và routing của phiên bản trước vẫn sẵn sàng.
- Schema, dữ liệu và migration tương thích với rollback hay đã xác định điểm không thể quay lại.
- Backup/restore hoặc roll-forward plan đã được kiểm tra phù hợp.
- Capacity và dependency đủ cho cả rollback lẫn roll-forward.
- RTO/RPO và thời gian phát hiện, quyết định, thực thi, xác minh được hiểu rõ.
- Người quyết định, approver, operator và data owner đã được xác định.
- Runbook có thao tác pause, stop, mitigation, rollback và roll-forward.
- Dashboard, log, trace và smoke test đủ để xác nhận phục hồi.
- Break-glass và audit được chuẩn bị nếu release có rủi ro cao.
- Điều kiện hoàn tất phục hồi và cách đối soát dữ liệu đã được ghi rõ.

Xác định điều kiện ra quyết định trước khi triển khai giúp nhóm biết khi nào nên tiếp tục, khi nào cần dừng và phương án phục hồi nào thực sự khả thi. Khi guardrail, tương thích dữ liệu, mục tiêu phục hồi, người chịu trách nhiệm và runbook được chuẩn bị cùng release plan, rollback hoặc roll-forward trở thành quyết định có bằng chứng và có thể thực thi trong thời điểm áp lực cao.
