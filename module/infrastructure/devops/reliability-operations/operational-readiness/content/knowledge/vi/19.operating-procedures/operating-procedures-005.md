# Đặt điểm dừng và cách xử lý khi kết quả khác dự kiến

Quy trình vận hành thường gồm nhiều bước có quan hệ phụ thuộc: kiểm tra điều kiện, thay đổi cấu hình, triển khai, xác minh, chuyển traffic và bàn giao. Mỗi bước có thể tạo ra tác động khác nhau lên production. Nếu người thực hiện tiếp tục theo danh sách lệnh dù kết quả vừa rồi không giống dự kiến, một sai lệch nhỏ có thể lan thành outage, mất dữ liệu hoặc làm mất khả năng quay lui.

Một quy trình an toàn phải xác định trước **điểm dừng (stop point)**, kết quả mong đợi ở từng bước, điều kiện được phép tiếp tục và cách xử lý khi quan sát thực tế khác kế hoạch. Điểm dừng tạo cơ hội xác minh trạng thái trước khi thực hiện hành động tiếp theo. Khi phát hiện sai lệch, người vận hành cần giữ nguyên bằng chứng, ngăn tác động lan rộng, đánh giá trạng thái và chọn tiếp tục, tạm giữ, hủy hoặc phục hồi theo quyền hạn.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh runbook có các điểm dừng phù hợp với rủi ro, có tiêu chí go/no-go rõ ràng, có người chịu trách nhiệm ra quyết định và có phương án xử lý khi kết quả không như dự kiến.

## 1. Điểm dừng trong quy trình vận hành là gì?

Điểm dừng là ranh giới được xác định trước tại đó người thực hiện phải tạm ngừng chuỗi thao tác để kiểm tra trạng thái và quyết định có được đi tiếp hay không. Điểm dừng có thể xuất hiện:

- Trước hành động có tác động lớn hoặc khó đảo ngược.
- Sau một thay đổi để xác minh hệ thống đã đạt trạng thái mong muốn.
- Trước khi mở rộng phạm vi sang thêm instance, region hoặc tenant.
- Trước khi chuyển traffic hoặc bật tính năng cho người dùng.
- Sau khi phát hiện metric, output hoặc trạng thái khác với dự kiến.
- Trước khi kết thúc change và bàn giao cho ca trực.

Điểm dừng không chỉ là một dòng “kiểm tra lại”. Nó cần nêu rõ:

1. Người thực hiện phải dừng ở bước nào.
2. Trạng thái hoặc bằng chứng nào cần quan sát.
3. Kết quả nào được xem là đạt.
4. Kết quả nào yêu cầu giữ nguyên trạng thái hoặc dừng thay đổi.
5. Ai có quyền quyết định tiếp tục, rollback hoặc escalation.
6. Thời gian chờ và cách xử lý nếu không thể xác minh.

Một điểm dừng tốt biến một quy trình dài thành các chặng nhỏ có thể kiểm chứng. Người thực hiện không phải tự đoán liệu một cảnh báo mới có đủ nghiêm trọng để dừng hay không.

## 2. Phân biệt điểm kiểm tra, điểm dừng và điểm không thể quay lại

Ba khái niệm có liên quan nhưng không giống nhau:

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Checkpoint | Ghi nhận trạng thái hoặc bằng chứng tại một mốc | Lưu migration version và số bản ghi đã xử lý |
| Stop point / hold point | Buộc dừng để đánh giá trước khi đi tiếp | Chờ xác nhận health và error rate sau canary |
| Rollback boundary | Mốc sau đó quay lại trạng thái cũ không còn an toàn hoặc không còn khả thi | Sau khi xóa cột cũ hoặc phát event không tương thích |
| Go/no-go gate | Quyết định chính thức cho phép chuyển sang giai đoạn tiếp theo | Phê duyệt mở rộng rollout từ 5% lên 50% traffic |

Checkpoint cung cấp thông tin; stop point yêu cầu hành động kiểm tra; rollback boundary mô tả giới hạn phục hồi; go/no-go gate ghi nhận quyết định. Một mốc có thể vừa là checkpoint vừa là stop point.

Runbook cần đánh dấu rõ các bước có tính phá hủy hoặc làm mất khả năng quay lui. Không để người thực hiện đi qua rollback boundary chỉ vì lệnh trước đó trả về exit code 0.

## 3. Thiết kế điểm dừng theo rủi ro

Không phải mọi thao tác đều cần phê duyệt thủ công. Điểm dừng nên tập trung ở nơi có thể gây tác động đáng kể hoặc nơi trạng thái khó quan sát.

Các yếu tố đánh giá:

- Mức độ ảnh hưởng tới người dùng và SLI/SLO.
- Số lượng instance, region, tenant hoặc dữ liệu bị tác động.
- Khả năng đảo ngược và thời gian phục hồi.
- Rủi ro mất hoặc sai lệch dữ liệu.
- Mức độ phụ thuộc vào hệ thống bên ngoài.
- Khả năng phát hiện lỗi trước khi tác động lan rộng.
- Mức độ chắc chắn của kết quả thao tác.
- Quyền hạn cần thiết và khả năng có người thứ hai review.

| Mức rủi ro | Ví dụ | Kiểm soát điểm dừng |
|---|---|---|
| Thấp | Thay đổi dashboard nội bộ không ảnh hưởng paging | Tự động kiểm tra và lưu bằng chứng |
| Trung bình | Restart một worker stateless | Xác minh health, backlog và error rate sau restart |
| Cao | Chuyển traffic, đổi cấu hình database hoặc rotate certificate diện rộng | Hold point, người review độc lập và tiêu chí rollback |
| Rất cao | Migration phá hủy, thay đổi quyền truy cập diện rộng hoặc thao tác dữ liệu không thể đảo ngược | Go/no-go gate được phê duyệt, kiểm tra phục hồi và owner chịu trách nhiệm |

Phân loại phải dựa trên tác động thực tế của hệ thống. Một lệnh ngắn có thể có rủi ro cao nếu nó xóa dữ liệu hoặc thay đổi routing toàn bộ production.

## 4. Xác định kết quả mong đợi trước khi chạy lệnh

Không thể xác định sai lệch nếu quy trình không mô tả trạng thái đúng cần đạt. Mỗi bước quan trọng nên ghi:

- Mục tiêu của thao tác.
- Phạm vi tài nguyên bị tác động.
- Trạng thái trước thao tác.
- Kết quả mong đợi sau thao tác.
- Khoảng thời gian chờ để trạng thái hội tụ.
- Nguồn dữ liệu dùng để xác minh.
- Ngưỡng chấp nhận và ngưỡng phải dừng.
- Bước tiếp theo chỉ được thực hiện khi nào.

Ví dụ, thay vì ghi “restart worker và kiểm tra ổn định”, runbook nên nêu: worker mới phải Ready trong 3 phút; consumer lag không tăng liên tục; không có duplicate processing; số worker healthy đạt mức tối thiểu; error rate và task failure không vượt baseline đã định.

Ngưỡng cần phù hợp với baseline, SLO và đặc tính workload. Không đặt một con số chung cho mọi dịch vụ. Nếu không có baseline hoặc chưa xác định được ngưỡng an toàn, cần ghi rõ giới hạn và yêu cầu người có thẩm quyền đánh giá trước khi thay đổi.

## 5. Phân biệt kết quả thành công, cảnh báo và sai lệch

Một lệnh có thể thành công ở cấp công cụ nhưng không đạt mục tiêu vận hành. Ví dụ, deployment controller chấp nhận manifest nhưng pod mới không Ready; câu lệnh migration hoàn tất nhưng số bản ghi mismatch; health endpoint trả 200 nhưng giao dịch nghiệp vụ thất bại.

Nên phân loại kết quả:

| Kết quả | Dấu hiệu | Hành động |
|---|---|---|
| Expected success | Output và trạng thái thực tế nằm trong tiêu chí đã định | Ghi bằng chứng và đi tới checkpoint kế tiếp |
| Acceptable variance | Khác biệt nhỏ đã được dự liệu và nằm trong giới hạn | Ghi nhận, theo dõi và tiếp tục nếu runbook cho phép |
| Warning / degraded | Hệ thống còn phục vụ nhưng một chỉ số xấu đi hoặc điều kiện chưa đạt hoàn toàn | Hold, đánh giá tác động và quyết định theo tiêu chí |
| Unexpected but contained | Output khác dự kiến nhưng phạm vi được giới hạn, chưa có tác động lan rộng | Dừng chuỗi thao tác, giữ trạng thái và điều tra |
| Failure / unsafe state | Thao tác thất bại hoặc trạng thái có nguy cơ gây hại | Dừng, kích hoạt phương án phục hồi và escalation |
| Unknown | Không đủ bằng chứng để biết thao tác đã thành công hay side effect đã xảy ra | Không lặp lệnh mù quáng; xác minh trạng thái trước hành động tiếp theo |

Trạng thái Unknown cần được xem là một trạng thái vận hành riêng. Timeout của client không chứng minh server chưa thực hiện thao tác. Gửi lại một lệnh tạo tài nguyên hoặc thanh toán có thể gây duplicate nếu lần đầu đã thành công.

## 6. Các quyết định sau một điểm dừng

Khi kết quả khác dự kiến, người vận hành cần chọn một trong các hướng đã được runbook cho phép:

- **Continue:** tiếp tục khi sai lệch nằm trong giới hạn đã chấp nhận và điều kiện tiếp theo vẫn hợp lệ.
- **Hold / pause:** giữ nguyên trạng thái, không mở rộng thay đổi, chờ thêm bằng chứng hoặc người có thẩm quyền.
- **Abort:** dừng phần công việc chưa bắt đầu hoặc hủy kế hoạch nếu chưa tạo tác động cần phục hồi.
- **Rollback:** quay lại trạng thái trước nếu điều kiện tương thích và phục hồi đã được xác minh.
- **Roll forward:** sửa trạng thái hiện tại bằng một thay đổi mới khi rollback không an toàn hoặc không thể thực hiện.
- **Escalate:** chuyển quyết định tới service owner, incident commander, change approver hoặc chuyên gia dependency.

Không phải mọi sai lệch đều cần rollback. Nếu migration đã ghi dữ liệu mới mà code cũ không đọc được, rollback binary có thể làm tình hình xấu hơn. Nếu kết quả một lệnh chưa rõ, hành động đúng có thể là hold và tra cứu trạng thái, không phải chạy lại.

## 7. Quy trình xử lý khi kết quả khác dự kiến

Một quy trình chung có thể áp dụng cho deployment, bảo trì, migration và thao tác phục hồi:

1. **Dừng tại điểm đã định:** không tự động chạy bước kế tiếp.
2. **Giữ trạng thái:** không xóa log, reset dữ liệu hoặc chạy lệnh sửa trước khi hiểu sai lệch.
3. **Ghi nhận thời điểm và phạm vi:** xác định service, region, workload, version và người bị ảnh hưởng.
4. **Thu thập bằng chứng:** lưu command, exit code, output, event, log, metric, trace và trạng thái tài nguyên.
5. **Phân loại kết quả:** success, acceptable variance, degraded, failure hay unknown.
6. **Đánh giá tác động:** kiểm tra SLI, business flow, data integrity và dependency.
7. **Chọn phương án:** continue, hold, abort, rollback, roll forward hoặc escalate theo quyền hạn.
8. **Xác nhận trước khi thao tác tiếp:** kiểm tra precondition và người phê duyệt nếu cần.
9. **Thực hiện từng bước có kiểm soát:** sau mỗi bước quan trọng, quay lại checkpoint để xác minh.
10. **Ghi quyết định và bàn giao:** lưu actor, lý do, bằng chứng, trạng thái cuối và action item.

Nếu có dấu hiệu mất dữ liệu, truy cập trái phép hoặc tác động lan rộng, kích hoạt incident/security process theo runbook tương ứng. Không chờ hoàn tất toàn bộ quy trình change thông thường mới thông báo sự cố.

## 8. Khi nào phải dừng ngay?

Runbook cần có các điều kiện dừng rõ ràng. Ví dụ:

- Error rate, latency hoặc saturation vượt ngưỡng đã định.
- Business success rate giảm hoặc dữ liệu nghiệp vụ sai lệch.
- Số instance Ready thấp hơn mức tối thiểu.
- Replica lag, queue lag hoặc backlog tăng liên tục.
- Migration lock vượt thời gian hoặc tài nguyên tiến gần giới hạn.
- Health check độc lập thất bại.
- Xuất hiện lỗi bảo mật, quyền truy cập bất thường hoặc secret bị lộ.
- Output chứa tài nguyên, tenant hoặc region ngoài phạm vi dự kiến.
- Không xác định được lệnh đã commit hay chưa.
- Bằng chứng cần thiết không có hoặc telemetry không đáng tin cậy.

Điều kiện dừng nên gắn với một hành động cụ thể: dừng mở rộng rollout, ngừng dispatch task mới, giữ traffic ở tỷ lệ hiện tại, khóa bước contract hoặc chuyển sang incident response.

Không nên viết điều kiện mơ hồ như “nếu hệ thống có vẻ không ổn thì dừng”. Hãy chỉ rõ tín hiệu, cửa sổ đo, ngưỡng và người nhận escalation.

## 9. Hold an toàn trong khi điều tra

Hold là giữ thay đổi ở trạng thái hiện tại để tránh làm tình hình phức tạp hơn. Hold không đồng nghĩa với bỏ mặc dịch vụ.

Khi hold:

- Ngừng bước tiếp theo hoặc không tăng phạm vi rollout.
- Giữ các thành phần đang phục vụ nếu trạng thái đó an toàn.
- Không giải phóng tài nguyên hoặc xóa dữ liệu cần điều tra.
- Bảo đảm người trực vẫn nhận cảnh báo quan trọng.
- Ghi rõ ai đang sở hữu việc điều tra.
- Đặt thời điểm review tiếp theo và tiêu chí thoát hold.
- Theo dõi SLI, business metric và dependency trong thời gian chờ.

Nếu không thể giữ nguyên trạng thái an toàn, cần chuyển sang mitigation hoặc phục hồi theo runbook. Ví dụ, một canary gây lỗi có thể cần chuyển traffic về version ổn định; một migration đang giữ lock có thể cần dừng theo quy trình database đã được kiểm thử.

## 10. Kiểm tra trạng thái trước khi retry một lệnh

Retry chỉ an toàn khi biết thao tác trước chưa tạo side effect hoặc thao tác có idempotency được bảo đảm.

Trước khi chạy lại:

1. Kiểm tra command có trả timeout hay lỗi rõ ràng.
2. Tra cứu trạng thái tài nguyên qua API hoặc hệ thống đích.
3. Tìm operation ID, request ID hoặc idempotency key.
4. Xác định thao tác có thể đã commit dù client không nhận response hay không.
5. Kiểm tra có execution khác đang chạy cùng công việc không.
6. Chỉ retry khi trạng thái hiện tại và policy cho phép.

Với lệnh tạo tài nguyên, dùng tên hoặc idempotency key ổn định và kiểm tra tài nguyên đã tồn tại chưa. Với database migration, kiểm tra schema history và transaction state. Với payment hoặc external API, truy vấn trạng thái bằng business reference trước khi gửi lại.

Không dùng retry tự động vô hạn cho thao tác có side effect. Nếu không xác định được trạng thái, giữ ở Unknown và escalation.

## 11. Quyết định rollback hay roll forward

Rollback chỉ phù hợp khi phiên bản trước có thể hoạt động với schema, dữ liệu, cấu hình và dependency hiện tại. Trước khi rollback, xác định:

- Thay đổi nào đã được áp dụng?
- Có dữ liệu mới được ghi theo format mới không?
- Có event hoặc message mới được phát không?
- Có side effect bên ngoài không thể hoàn tác không?
- Schema cũ còn tồn tại và tương thích không?
- Rollback có làm mất giao dịch mới không?
- Có backup/recovery point và RPO/RTO phù hợp không?

Roll forward thường phù hợp khi trạng thái mới đã vượt qua rollback boundary hoặc dữ liệu không thể chuyển ngược an toàn. Khi đó, nhóm phát hành bản sửa để đưa hệ thống về trạng thái đúng.

Không thực hiện rollback chỉ vì release có lỗi nếu chưa xác minh khả năng tương thích. Quyết định cần dựa trên trạng thái thực tế và người có quyền phê duyệt.

## 12. Đặt điểm dừng trước thao tác không thể đảo ngược

Các hành động như drop column, xóa dữ liệu, rotate key, thu hồi certificate, chuyển quyền sở hữu hoặc thay đổi routing diện rộng cần có hold point trước khi thực hiện.

Tại hold point, xác minh:

- Đúng môi trường và phạm vi tài nguyên.
- Đúng artifact, version hoặc đối tượng sẽ thay đổi.
- Có backup hoặc recovery path phù hợp.
- Dependency và consumer đã sẵn sàng.
- Có người review độc lập với người thực hiện nếu policy yêu cầu.
- Điều kiện dừng và rollback boundary đã được hiểu.
- Lệnh thực tế khớp với kế hoạch đã phê duyệt.
- Có cách xác minh kết quả sau thao tác.

Với thao tác phá hủy, cần xác nhận hai lần ở cấp lệnh và cấp đối tượng. Ví dụ, trước khi xóa resource, hiển thị ID, environment, owner và dependency thay vì chỉ dựa vào tên ngắn dễ nhầm.

## 13. Kết quả khác dự kiến trong deployment

Ví dụ, một release được rollout tới 10% traffic nhưng p95 latency tăng gấp đôi và payment success giảm.

Tại điểm dừng:

1. Không tăng traffic lên 50%.
2. Ghi lại release ID, artifact digest, region, route và thời điểm bắt đầu.
3. So sánh canary với baseline và phần traffic còn ở version cũ.
4. Kiểm tra trace để xác định dependency hoặc thao tác bị chậm.
5. Xác định có lỗi dữ liệu hoặc side effect không thể đảo ngược không.
6. Nếu rollback an toàn, chuyển traffic về version trước theo runbook.
7. Nếu rollback không an toàn, giữ rollout và phối hợp sửa lỗi/roll forward.
8. Xác minh SLI và business metric phục hồi trước khi đóng change.

Không coi pod Ready hoặc deployment complete là bằng chứng release thành công. Cần kiểm tra luồng nghiệp vụ và tín hiệu của người dùng.

## 14. Kết quả khác dự kiến trong database migration

Một migration thêm index cho bảng lớn nhưng lock wait tăng vượt ngưỡng, replication lag tăng và query latency bắt đầu suy giảm.

Runbook cần quy định trước:

- Ngưỡng lock wait hoặc lag khiến migration phải pause.
- Cách xác định DDL có thể hủy an toàn hay đang ở trạng thái không rõ.
- Cách kiểm tra index đã được tạo hoàn chỉnh hay chưa.
- Cách xử lý index dở dang theo database cụ thể.
- Điều kiện resume hoặc chạy migration mới.
- Người có quyền quyết định tiếp tục trong change window.

Người vận hành không nên kill process tùy tiện nếu database đang xử lý DDL hoặc transaction. Cần dùng công cụ và semantics của hệ quản trị dữ liệu, kiểm tra catalog và log trước khi chạy lại.

Sau khi dừng, xác minh service SLI, replication health và query plan. Nếu đã có tác động người dùng, mở incident song song với change record.

## 15. Kết quả khác dự kiến trong backup và restore

Một restore rehearsal có thể trả về thành công nhưng dữ liệu được khôi phục thiếu một khoảng thời gian hoặc ứng dụng không khởi động vì schema/config không khớp.

Điểm dừng cần kiểm tra:

- Backup set và recovery point đúng nguồn.
- Timestamp và transaction log/binlog đã được áp dụng đủ.
- Checksum hoặc validation của dữ liệu.
- RPO thực tế so với mục tiêu.
- Ứng dụng có thể đọc schema đã khôi phục.
- Secret, certificate và cấu hình tương thích.
- Synthetic transaction và business invariant đạt.

Không chuyển traffic production vào bản restore chỉ vì database process đã khởi động. Nếu kết quả khác dự kiến, giữ môi trường restore cô lập, ghi nhận sai lệch và xác định phương án phục hồi tiếp theo.

## 16. Phân loại sai lệch và bằng chứng cần giữ

Khi có sai lệch, bằng chứng cần đủ để người khác tiếp quản mà không phải tái tạo sự cố.

| Nhóm sai lệch | Bằng chứng cần lưu |
|---|---|
| Command/tool failure | Lệnh, tham số không nhạy cảm, exit code, stdout/stderr, operation ID |
| Runtime/deployment | Release ID, digest, workload, event, readiness và rollout state |
| Performance | Dashboard snapshot, metric window, baseline và traffic mix |
| Data integrity | Query đối chiếu, phạm vi bản ghi, checksum và transaction reference |
| Dependency | Endpoint/service, timeout, response code, trace và trạng thái provider |
| Security | Audit event, actor, resource, thời điểm và incident reference; bảo toàn theo quy trình security |
| Unknown outcome | Request ID, idempotency key, trạng thái hệ thống đích và thời điểm kiểm tra |

Không đưa secret hoặc dữ liệu cá nhân không cần thiết vào ticket. Nếu cần lưu log hoặc trace, dùng link có kiểm soát quyền và retention phù hợp.

## 17. Ghi nhận quyết định go/no-go

Quyết định tiếp tục cần có bằng chứng và người chịu trách nhiệm. Một bản ghi go/no-go có thể gồm:

- Change/operation ID.
- Bước vừa hoàn thành và bước tiếp theo.
- Kết quả mong đợi và kết quả thực tế.
- Metric hoặc query được dùng để xác minh.
- Sai lệch còn tồn tại và mức ảnh hưởng.
- Quyết định: go, hold, abort, rollback, roll forward hoặc escalate.
- Người đề xuất, người phê duyệt và thời điểm.
- Điều kiện để xem xét lại.
- Link tới log, dashboard, trace hoặc artifact.

Nếu quyết định dựa trên ngoại lệ, phải ghi rõ ai chấp nhận rủi ro và thời hạn của exception. Không dùng “đã trao đổi trong chat” làm bằng chứng duy nhất cho một thay đổi production quan trọng.

## 18. Vai trò và quyền quyết định

Vai trò cần được xác định trong service profile và change process:

| Vai trò | Trách nhiệm |
|---|---|
| Procedure Executor | Thực hiện từng bước, dừng đúng hold point và ghi bằng chứng |
| Independent Reviewer | Kiểm tra phạm vi, lệnh và kết quả ở bước rủi ro cao |
| Change Owner | Điều phối change, theo dõi tiến độ và quản lý quyết định go/no-go |
| Service Owner | Chịu trách nhiệm về rủi ro và tác động của dịch vụ |
| On-call Responder | Đánh giá tác động production và thực hiện runbook được ủy quyền |
| Incident Commander | Điều phối ứng phó khi sai lệch trở thành incident |
| Dependency Owner | Xác minh hoặc xử lý thành phần phụ thuộc |

Người thực hiện không tự động có quyền chấp nhận mọi rủi ro hoặc bỏ qua hold point. Nếu người phê duyệt không sẵn sàng và runbook không có người thay thế được ủy quyền, giữ trạng thái hold và escalation.

## 19. Giao tiếp khi phải dừng thao tác

Thông báo ngắn và có cấu trúc giúp các nhóm hiểu điều gì đang xảy ra:

- Change/operation ID và service bị ảnh hưởng.
- Bước đang dừng và thời điểm.
- Kết quả mong đợi so với thực tế.
- Phạm vi tác động đã xác nhận.
- Việc đang được giữ hoặc đã dừng.
- Người đang điều tra và người ra quyết định.
- Thời điểm cập nhật tiếp theo.
- Hỗ trợ cần từ dependency owner hoặc incident team.

Không suy đoán nguyên nhân khi chưa có bằng chứng. Phân biệt rõ “đã xác nhận”, “đang kiểm tra” và “chưa xác định”. Nếu tác động người dùng vượt ngưỡng incident, dùng kênh incident chính thức thay vì chỉ cập nhật trong change chat.

## 20. Mẫu cấu trúc cho một runbook có stop point

Một bước vận hành nên được mô tả theo cấu trúc:

~~~yaml
step:
  id: verify-canary-health
  objective: "Xác minh canary trước khi mở rộng traffic"
  preconditions:
    - "Release đã được phê duyệt"
    - "Dashboard và alert đang hoạt động"
  action:
    - "Giữ canary ở mức traffic hiện tại"
    - "Quan sát SLI và business metric trong observation window"
  expected:
    - "Error rate nằm trong ngưỡng đã duyệt"
    - "p95 latency không vượt giới hạn"
    - "Business success rate không suy giảm"
  stop_conditions:
    - "SLI vượt ngưỡng"
    - "Không đủ telemetry để xác minh"
    - "Xuất hiện lỗi dữ liệu hoặc security"
  on_deviation:
    - "Không tăng traffic"
    - "Giữ bằng chứng và đánh giá rollback safety"
    - "Escalate tới Release Owner và On-call"
  approval:
    continue: "Release Owner"
    rollback: "Người được ủy quyền theo change policy"
  evidence:
    - "Dashboard snapshot"
    - "Release ID và artifact digest"
    - "Decision record"
~~~

Đây là mẫu nội dung, không phải schema máy có thể nạp trực tiếp. Tên trường cần điều chỉnh theo công cụ runbook hoặc change management của tổ chức.

## 21. Không tự ý sửa quy trình khi đang thực hiện

Khi output khác dự kiến, người thực hiện có thể muốn thêm lệnh để “sửa nhanh”. Việc này dễ làm mất khả năng truy vết hoặc vượt phạm vi phê duyệt.

Nguyên tắc:

- Không thêm bước có tác động production nếu chưa đánh giá và phê duyệt theo policy.
- Không đổi tham số để ép lệnh chạy qua lỗi mà chưa hiểu nguyên nhân.
- Không bỏ qua precondition hoặc bước xác minh.
- Không xóa log, event hoặc tài nguyên cần điều tra.
- Không dùng quyền cao hơn chỉ để vượt một guardrail.
- Ghi nhận workaround và giới hạn thời gian nếu được phê duyệt.
- Sau thao tác khẩn cấp, cập nhật change/incident record và review lại runbook.

Trong tình huống cần mitigation khẩn cấp để bảo vệ người dùng hoặc dữ liệu, on-call có thể thực hiện hành động đã được trao quyền trong incident runbook. Phải ghi lại lý do, phạm vi và bằng chứng ngay khi có thể.

## 22. Những lỗi thường gặp

- **Runbook chỉ liệt kê lệnh:** người thực hiện không biết output nào chứng minh thành công.
- **Không có stop point:** chuỗi thao tác tiếp tục dù hệ thống đã lệch khỏi kế hoạch.
- **Ngưỡng kiểm tra mơ hồ:** mỗi ca trực đưa ra quyết định khác nhau.
- **Chỉ dựa vào exit code:** lệnh thành công nhưng mục tiêu vận hành chưa đạt.
- **Retry khi kết quả chưa rõ:** tạo tài nguyên hoặc side effect trùng lặp.
- **Rollback theo phản xạ:** phiên bản cũ không tương thích với schema hoặc dữ liệu hiện tại.
- **Hold không có owner:** thay đổi bị treo nhưng không ai theo dõi.
- **Không lưu bằng chứng:** ca trực sau phải tái tạo điều tra từ đầu.
- **Không phân biệt warning với failure:** tiếp tục trong trạng thái suy giảm hoặc dừng quá mức cần thiết.
- **Bỏ qua rollback boundary:** thực hiện thao tác phá hủy trước khi xác nhận điều kiện phục hồi.
- **Không thông báo dependency owner:** sai lệch ở hệ thống phụ thuộc không được xử lý kịp thời.
- **Đóng change ngay sau command success:** bỏ qua observation window và bàn giao.

## 23. Đưa stop point vào Operational Readiness Review

ORR cần kiểm tra runbook có thể được thực hiện nhất quán bởi người trực, kể cả khi kết quả khác dự kiến.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Stop points | Các điểm dừng nằm ở bước rủi ro nào? | Runbook có hold point và checkpoint rõ |
| Expected results | Mỗi bước có output, trạng thái và ngưỡng chấp nhận không? | Acceptance criteria và dashboard/query |
| Stop conditions | Điều kiện nào bắt buộc dừng? | Threshold, alert và decision table |
| Unknown outcome | Làm gì khi timeout hoặc không rõ thao tác đã commit? | Operation lookup, idempotency và reconciliation procedure |
| Recovery | Rollback/roll-forward có an toàn với schema và dữ liệu không? | Recovery plan, rehearsal và rollback boundary |
| Authority | Ai được go/no-go, hold, abort hoặc rollback? | RACI, approval matrix và escalation |
| Evidence | Cần lưu log, metric, trace và output nào? | Evidence checklist và change record |
| Communication | Ai cần được thông báo khi dừng? | Contact tree, incident channel và update template |
| Handover | Hold hoặc action item được bàn giao ra sao? | Owner, due date và next review time |
| Training | Người trực đã diễn tập sai lệch và phục hồi chưa? | Tabletop, runbook exercise và review result |

Trước buổi review, Technical Owner nên chuẩn bị ít nhất một ví dụ runbook có stop point, một tình huống output khác dự kiến, decision record mẫu và bằng chứng rollback/recovery. Nên diễn tập cả trường hợp kết quả Unknown, không chỉ trường hợp lệnh thất bại rõ ràng.

Nếu quy trình chưa có tiêu chí tiếp tục hoặc người có quyền quyết định, ORR cần ghi nhận khoảng trống và điều kiện phải hoàn tất trước khi đưa thao tác đó vào production.

## 24. Checklist trước khi thực hiện quy trình production

1. Mục tiêu, phạm vi và owner của thao tác đã rõ.
2. Precondition và trạng thái ban đầu đã được xác minh.
3. Các bước rủi ro có stop point hoặc go/no-go gate.
4. Kết quả mong đợi, thời gian chờ và nguồn xác minh được ghi cụ thể.
5. Ngưỡng continue, hold và stop phù hợp với SLI/SLO và business metric.
6. Người có quyền tiếp tục, abort, rollback hoặc roll forward đã được xác định.
7. Rollback boundary và hành động không thể đảo ngược được đánh dấu.
8. Có cách kiểm tra trạng thái trước khi retry lệnh có side effect.
9. Khi kết quả Unknown, quy trình giữ trạng thái và tra cứu trước khi hành động tiếp.
10. Bằng chứng log, metric, trace, command output và resource state được lưu.
11. Hold có owner, thời điểm review và tiêu chí thoát hold.
12. Sai lệch nghiêm trọng có escalation và incident path.
13. Có communication template và contact route.
14. Sau phục hồi, SLI và business flow được xác minh trước khi đóng change.
15. Quyết định go/no-go, exception và action item được ghi vào change record.
16. Bàn giao nêu trạng thái hiện tại, rủi ro còn lại và người nhận trách nhiệm.

Đặt điểm dừng và xác định cách xử lý sai lệch giúp quy trình vận hành không phụ thuộc vào phán đoán tùy hứng của người thực hiện. Khi mỗi bước có kết quả mong đợi, điều kiện dừng, quyền quyết định và bằng chứng, nhóm có thể phát hiện sai lệch sớm, giới hạn tác động và phục hồi production theo cách có thể kiểm chứng.
