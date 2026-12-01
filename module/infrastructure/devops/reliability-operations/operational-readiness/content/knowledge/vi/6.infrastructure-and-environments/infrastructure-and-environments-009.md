# Chuẩn bị quy trình cập nhật, thay thế và thu hồi tài nguyên

Tài nguyên hạ tầng không tồn tại mãi ở một trạng thái cố định. Máy ảo cần nâng cấp hệ điều hành, node cần thay trước khi hết vòng đời hỗ trợ, database cần tăng dung lượng, chứng thư cần gia hạn, ổ đĩa cũ cần được loại bỏ và tài khoản dịch vụ không còn sử dụng cần được thu hồi. Nếu các thao tác này được thực hiện tùy hứng, dịch vụ có thể mất kết nối, dữ liệu có thể bị xóa nhầm hoặc một quyền truy cập cũ có thể tiếp tục tồn tại sau khi tài nguyên đã ngừng hoạt động.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, quản lý vòng đời tài nguyên là một phần của khả năng duy trì dịch vụ an toàn trong production. Quy trình cần xác định ai sở hữu tài nguyên, lý do thay đổi, phụ thuộc liên quan, cách bảo vệ dữ liệu, phương án khôi phục và bằng chứng xác nhận sau thao tác. Mục tiêu là cập nhật, thay thế hoặc thu hồi tài nguyên theo cách có thể dự đoán, kiểm soát và kiểm tra lại.

Ba loại hoạt động có mục tiêu khác nhau:

- **Cập nhật (update):** thay đổi thuộc tính hoặc phiên bản của tài nguyên đang tồn tại, ví dụ nâng cấp hệ điều hành, tăng dung lượng hoặc đổi cấu hình.
- **Thay thế (replace):** tạo tài nguyên mới, chuyển workload hoặc phụ thuộc sang tài nguyên mới rồi loại bỏ tài nguyên cũ, ví dụ thay node, database instance hoặc certificate.
- **Thu hồi (decommission/retire):** ngừng sử dụng, loại bỏ tài nguyên, thu hồi quyền và xử lý dữ liệu còn lưu theo chính sách.

Một thay đổi có thể kết hợp cả ba. Ví dụ, nâng cấp cụm database có thể tạo instance mới, đồng bộ dữ liệu, chuyển kết nối, xác minh rồi thu hồi instance cũ. Cần quản lý toàn bộ chuỗi như một thay đổi có phạm vi và tiêu chí hoàn tất thống nhất.

## 1. Bắt đầu từ quyền sở hữu và vòng đời tài nguyên

Trước khi thay đổi một tài nguyên, nhóm phải biết tài nguyên đó phục vụ dịch vụ nào, ai sở hữu và hệ thống nào phụ thuộc vào nó. Tài nguyên không có owner rõ ràng rất dễ bị bỏ quên, trong khi một tài nguyên tưởng như không còn sử dụng có thể vẫn phục vụ tác vụ định kỳ hoặc quy trình phục hồi.

### 1.1. Hồ sơ tối thiểu của tài nguyên

Một hồ sơ tài nguyên nên cung cấp:

- **Định danh:** tên, ID nhà cung cấp, loại tài nguyên, tài khoản hoặc subscription, region/zone và môi trường.
- **Quyền sở hữu:** Service Owner, technical owner, đội hỗ trợ và người có quyền phê duyệt thay đổi.
- **Mục đích:** dịch vụ, workload, dữ liệu hoặc chức năng mà tài nguyên đang phục vụ.
- **Phụ thuộc:** tài nguyên gọi đến hoặc được gọi bởi thành phần nào; DNS, route, secret, certificate, volume, backup, queue hay policy nào liên quan.
- **Mức độ quan trọng:** ảnh hưởng đến người dùng, dữ liệu, SLI/SLO và khả năng phục hồi nếu tài nguyên ngừng hoạt động.
- **Vòng đời:** ngày tạo, phiên bản, trạng thái hỗ trợ, ngày hết hạn hoặc mốc cần xem xét lại.
- **Quản lý cấu hình:** repository IaC, module, state hoặc hệ thống cấu hình có thẩm quyền.
- **Dữ liệu và retention:** loại dữ liệu, nơi lưu, thời hạn giữ, yêu cầu legal hold và quy tắc xóa.
- **Quan sát:** dashboard, log, cảnh báo và runbook có liên quan.

Các trường có thể được lưu trong CMDB, inventory, cloud asset catalog hoặc metadata của IaC. Công cụ nào được dùng cũng cần có quy tắc cập nhật và owner chịu trách nhiệm về tính chính xác. Inventory cũ có thể khiến nhóm bỏ sót một phụ thuộc hoặc thu hồi nhầm tài nguyên.

### 1.2. Phân loại tài nguyên theo cách thay đổi

Không phải mọi tài nguyên đều có thể cập nhật hoặc thay thế theo cùng một cách. Cần nhận biết ít nhất các nhóm sau:

| Nhóm tài nguyên | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Stateless compute | Container, application node, worker có thể tạo lại | Gián đoạn traffic, mất tác vụ đang xử lý, capacity thiếu trong lúc thay node |
| Stateful compute | VM chứa dữ liệu cục bộ, appliance, node có local state | Mất dữ liệu, không đồng bộ, khởi động lại lâu hoặc phụ thuộc vào disk riêng |
| Data store | Database, object storage, file system, cache có dữ liệu quan trọng | Mất hoặc sai dữ liệu, migration, tương thích schema, RPO/RTO |
| Network và routing | VPC/VNet, subnet, firewall, route, load balancer, DNS | Mất kết nối, mở rộng bề mặt truy cập, propagation delay |
| Identity và secret | Service account, IAM role, key, token, certificate | Mất quyền hợp lệ, quyền dư thừa, gián đoạn xác thực hoặc lộ credential |
| Shared platform | Cluster, control plane, CI/CD runner, telemetry backend | Ảnh hưởng đồng thời nhiều dịch vụ và đội phụ thuộc |
| Backup và recovery | Snapshot, backup vault, replication target | Không thể phục hồi, retention sai hoặc xóa bản sao cần thiết |

Phân loại này giúp xác định cách cập nhật. Stateless compute thường phù hợp với thay thế từng đợt; database cần quy trình bảo vệ và chuyển dữ liệu; identity cần kế hoạch chuyển đổi credential; network cần đánh giá đường đi và khả năng rollback.

### 1.3. Xác định trạng thái vòng đời

Tổ chức có thể dùng một tập trạng thái đơn giản:

| Trạng thái | Ý nghĩa |
|---|---|
| Planned | Đã có nhu cầu tạo hoặc thay đổi nhưng chưa được phê duyệt |
| Active | Đang phục vụ workload hoặc phụ thuộc production |
| Updating | Đang áp dụng thay đổi theo kế hoạch đã duyệt |
| Replacing | Tài nguyên mới đang được tạo hoặc chuyển tải từ tài nguyên cũ |
| Retiring | Đã ngừng nhận workload mới nhưng vẫn đang trong thời gian xác minh hoặc giữ lại để khôi phục |
| Decommissioned | Đã ngừng hoạt động, xử lý dữ liệu và thu hồi quyền theo chính sách |
| Exception | Có sai khác hoặc điều kiện đặc biệt cần owner và thời hạn xử lý |

Tên trạng thái có thể khác nhau giữa các tổ chức. Điều quan trọng là mọi người hiểu khi nào tài nguyên còn được phép nhận traffic, khi nào dữ liệu vẫn phải giữ, ai có quyền khôi phục và tiêu chí nào xác nhận thu hồi hoàn tất.

## 2. Lập kế hoạch thay đổi trước khi chạm vào production

Một kế hoạch cập nhật hoặc thu hồi tốt bắt đầu bằng câu hỏi “điều gì sẽ bị ảnh hưởng nếu thao tác này thất bại?”. Người thực hiện cần biết phạm vi, phụ thuộc, điều kiện dừng, cách giảm tác động và ai ra quyết định khi có tình huống ngoài dự kiến.

### 2.1. Mô tả thay đổi và kết quả mong đợi

Yêu cầu thay đổi nên ghi rõ:

- Tài nguyên và môi trường bị ảnh hưởng, bao gồm ID hoặc phạm vi đủ để nhận diện chính xác.
- Lý do thay đổi: vá bảo mật, hết vòng đời hỗ trợ, tăng năng lực, giảm chi phí, thay đổi kiến trúc hay loại bỏ tài nguyên dư thừa.
- Trạng thái hiện tại và trạng thái mong muốn.
- Dịch vụ, khách hàng, vùng và phụ thuộc có thể bị ảnh hưởng.
- Mức độ quan trọng, thời gian gián đoạn tối đa và cửa sổ bảo trì nếu cần.
- Điều kiện thành công có thể kiểm tra, chẳng hạn phiên bản mới hoạt động, SLI/SLO không suy giảm hoặc không còn kết nối đến tài nguyên cũ.
- Người thực hiện, người review, người phê duyệt và incident/change contact.
- Phương án rollback, roll-forward hoặc phục hồi dữ liệu.
- Kế hoạch truyền thông và cập nhật trạng thái cho bên liên quan.

Không nên dùng mô tả chung như “dọn tài nguyên cũ”. Hãy nêu rõ tài nguyên nào, căn cứ nào xác nhận không còn sử dụng và hệ thống nào đã được kiểm tra. Tên hoặc tag không đủ để kết luận một tài nguyên có thể xóa.

### 2.2. Đánh giá tác động và phụ thuộc

Trước khi cập nhật hoặc thu hồi, lập danh sách phụ thuộc theo cả hai chiều:

- Tài nguyên này cần những thành phần nào để hoạt động?
- Những dịch vụ hoặc quy trình nào đang sử dụng tài nguyên này?
- Có job định kỳ, batch, disaster recovery, báo cáo hoặc tài khoản hỗ trợ vẫn truy cập không?
- Có DNS record, secret, certificate, IAM policy, firewall rule, route hoặc pipeline tham chiếu đến tài nguyên không?
- Có backup, snapshot, replica hoặc log archive phụ thuộc vào nó không?
- Có hệ thống ngoài tổ chức hoặc nhà cung cấp cần được thông báo không?

Có thể dùng inventory, cloud dependency graph, log truy cập, flow log, tracing, cấu hình IaC và trao đổi với owner để đối chiếu. Không một nguồn đơn lẻ nào bảo đảm tìm thấy mọi phụ thuộc. Nếu chưa xác định được chủ sở hữu hoặc đường sử dụng, cần coi đó là một điểm chưa rõ và điều tra trước khi thu hồi.

### 2.3. Đánh giá rủi ro và khả năng phục hồi

Phân tích rủi ro nên bao gồm:

- Khả năng gián đoạn và phạm vi người dùng bị ảnh hưởng.
- Nguy cơ mất dữ liệu, sai dữ liệu hoặc mất khả năng truy cập dữ liệu.
- Tác động đến SLI/SLO, capacity, quota, latency và error budget.
- Rủi ro bảo mật do quyền mới, quyền cũ hoặc dữ liệu còn sót lại.
- Tương thích giữa phiên bản cũ và mới, đặc biệt với schema và protocol.
- Khả năng rollback, thời gian phục hồi và điều kiện khiến rollback không còn an toàn.
- Rủi ro từ thao tác đồng thời hoặc thay đổi khác trong cùng cửa sổ.

Với dịch vụ quan trọng, kế hoạch cần xác định RTO và RPO liên quan. RTO là thời gian mục tiêu để khôi phục dịch vụ; RPO là mức mất dữ liệu tối đa có thể chấp nhận. Không nên ghi các giá trị này theo cảm tính: chúng cần phù hợp với yêu cầu nghiệp vụ và được kiểm tra qua diễn tập phục hồi.

### 2.4. Chọn cửa sổ và điều kiện dừng

Cửa sổ thay đổi cần cân nhắc thời điểm tải thấp, lịch kinh doanh, đội trực, nhà cung cấp và các thay đổi đang diễn ra. Một thao tác ít ảnh hưởng trong ngày bình thường có thể rủi ro cao trong chiến dịch bán hàng hoặc thời điểm đối soát cuối ngày.

Điều kiện dừng nên được viết trước, ví dụ:

- Tỷ lệ lỗi hoặc độ trễ vượt ngưỡng đã thống nhất.
- Health check hoặc synthetic test không đạt trong thời gian quy định.
- Replica lag, queue age hoặc số connection vượt giới hạn.
- Không thể xác minh tính toàn vẹn dữ liệu.
- Tài nguyên mới không đạt capacity hoặc quyền truy cập cần thiết.
- Phát hiện phụ thuộc chưa được đánh giá hoặc thao tác có thể xóa dữ liệu ngoài phạm vi.

Kế hoạch cần nêu ai có quyền dừng, ai quyết định tiếp tục, kênh liên lạc và cách thông báo. Khi tiêu chí dừng xảy ra, người thực hiện không nên tự ý tiếp tục chỉ để hoàn tất cửa sổ.

## 3. Quy trình cập nhật tài nguyên đang hoạt động

Cập nhật tại chỗ (in-place update) thay đổi tài nguyên hiện hữu. Cách này có thể đơn giản và ít tốn tài nguyên, nhưng có nguy cơ restart, downtime, thay đổi không thể đảo ngược hoặc ảnh hưởng đồng thời đến workload.

### 3.1. Trước khi cập nhật

1. Xác nhận đúng tài nguyên, môi trường, owner và phiên bản hiện tại.
2. Kiểm tra trạng thái sức khỏe, SLI/SLO, capacity và cảnh báo trước thay đổi để có baseline.
3. Xác nhận backup, snapshot hoặc cơ chế phục hồi nếu thao tác có thể ảnh hưởng dữ liệu.
4. Đọc release note, compatibility matrix và các giới hạn của nhà cung cấp.
5. Xác định phụ thuộc, thứ tự cập nhật và yêu cầu tương thích ngược.
6. Tạo change record, plan, review và phê duyệt theo mức rủi ro.
7. Xác nhận người trực, công cụ, quyền truy cập và runbook sẵn sàng.

Baseline cần được lưu để so sánh sau cập nhật. Nếu không biết tỷ lệ lỗi, latency hoặc capacity trước thao tác, nhóm khó xác định liệu thay đổi có gây suy giảm hay không.

### 3.2. Cập nhật theo từng bước

Nếu tài nguyên hỗ trợ rolling update, có thể cập nhật một node hoặc một nhóm nhỏ trước. Sau mỗi đợt, kiểm tra health check, kết nối, logs, metrics và hành vi ứng dụng. Chỉ tiếp tục khi điều kiện chấp nhận đạt.

Với một cụm nhiều node, quy trình có thể gồm:

1. Đánh dấu node sắp cập nhật để không nhận workload mới.
2. Drain kết nối hoặc tác vụ đang chạy theo cơ chế của nền tảng.
3. Cập nhật node hoặc tạo node thay thế theo cấu hình đã duyệt.
4. Kiểm tra node mới sẵn sàng, đúng phiên bản và nhận được cấu hình cần thiết.
5. Đưa node trở lại pool và quan sát tải, lỗi, latency.
6. Lặp lại theo batch, duy trì đủ capacity dự phòng.

Không drain đồng thời quá nhiều node đến mức phần còn lại không đáp ứng tải hoặc mất quorum. Với database cluster, control plane hoặc hệ thống quorum-based, thứ tự cập nhật cần tuân theo hướng dẫn của nền tảng và topology thực tế.

### 3.3. Xác minh sau cập nhật

Xác minh cả tài nguyên và dịch vụ:

- Phiên bản, cấu hình và trạng thái tài nguyên đúng như plan.
- Kết nối từ các thành phần phụ thuộc hoạt động.
- Health check, synthetic test và các luồng nghiệp vụ quan trọng đạt.
- SLI/SLO, error rate, latency, throughput và resource utilization không có suy giảm ngoài ngưỡng.
- Cảnh báo và log tiếp tục được thu thập; không xuất hiện lỗi mới chưa được giải thích.
- Runbook và inventory phản ánh phiên bản, cấu hình mới.

Nếu chỉ số có xu hướng xấu, dừng batch tiếp theo và đánh giá. Đừng đợi đến khi toàn bộ cụm được cập nhật mới xem kết quả. Ghi nhận thời điểm, batch, phiên bản và kết quả để truy vết nếu cần.

## 4. Quy trình thay thế tài nguyên

Thay thế phù hợp khi tài nguyên không thể cập nhật an toàn, cần đổi loại hoặc vùng, sắp hết vòng đời hỗ trợ hoặc cần thay kiến trúc. Thay thế thường tạo ra giai đoạn hai tài nguyên cùng tồn tại, vì vậy phải quản lý chuyển tải và tránh hai bên cùng xử lý một dữ liệu theo cách không nhất quán.

### 4.1. Chọn chiến lược thay thế

| Chiến lược | Cách thực hiện | Phù hợp khi | Rủi ro chính |
|---|---|---|---|
| Rolling replacement | Thay từng node hoặc replica trong một cụm | Có nhiều instance và đủ capacity dự phòng | Thiếu capacity, lỗi quorum hoặc phiên bản không tương thích |
| Blue/green | Tạo môi trường mới song song rồi chuyển traffic | Có thể chạy hai môi trường cùng lúc và chuyển routing | Chi phí tạm thời, dữ liệu hai bên lệch hoặc chuyển traffic quá sớm |
| Canary | Chuyển một phần traffic sang tài nguyên mới rồi tăng dần | Có metric và khả năng phân đoạn traffic | Mẫu nhỏ không đại diện, lỗi chỉ xuất hiện ở tải cao |
| Migration có đồng bộ dữ liệu | Tạo đích mới, replicate dữ liệu, kiểm tra rồi chuyển ghi/đọc | Database, storage hoặc hệ thống có state | Replica lag, dual-write, sai lệch dữ liệu và cutover phức tạp |
| Rebuild và restore | Tạo tài nguyên mới rồi khôi phục từ backup/snapshot | Có thể chấp nhận thời gian phục hồi đã định | Dữ liệu đến sau snapshot, thời gian restore và kiểm tra tính toàn vẹn |

Chọn chiến lược dựa trên loại tài nguyên, khả năng chạy song song, dung lượng, yêu cầu nhất quán và RTO/RPO. Không nên mặc định blue/green luôn an toàn: với dữ liệu có ghi, cần kiểm soát cách hai môi trường chia sẻ hoặc đồng bộ state.

### 4.2. Tạo và kiểm tra tài nguyên mới

Tài nguyên mới nên được tạo từ IaC hoặc quy trình cấu hình chuẩn đã review. Kiểm tra:

- Phiên bản, kích thước, vùng, subnet, route và security policy.
- Quyền IAM, service identity, secret và certificate.
- Encryption, backup, retention, logging và monitoring.
- Quota, capacity, autoscaling và giới hạn kết nối.
- Tương thích protocol, schema, client và các phụ thuộc.
- Khả năng khôi phục và cách truy cập khi có sự cố.

Môi trường mới cần được kiểm tra trước khi nhận dữ liệu hoặc traffic thật. Với tài nguyên lưu trữ, database hoặc message broker, cần xác nhận dung lượng, hiệu năng, quyền và cơ chế đồng bộ.

### 4.3. Chuyển dữ liệu và phụ thuộc

Khi thay database hoặc storage, xác định phương pháp chuyển dữ liệu: backup/restore, snapshot, replication, export/import hoặc migration theo lô. Cần đo thời gian, dung lượng, replica lag, tính toàn vẹn và khả năng xử lý dữ liệu phát sinh trong lúc chuyển.

Một quy trình cutover có thể gồm:

1. Đồng bộ dữ liệu ban đầu sang đích.
2. Bật replication hoặc cơ chế bắt thay đổi để theo kịp dữ liệu mới.
3. Kiểm tra độ trễ đồng bộ và đối chiếu số lượng/checksum hoặc quy tắc nghiệp vụ.
4. Giảm hoặc dừng ghi trong cửa sổ cutover nếu cần để chốt dữ liệu nhất quán.
5. Chuyển kết nối hoặc routing đến tài nguyên mới.
6. Kiểm tra đọc/ghi, giao dịch quan trọng, cảnh báo và SLI/SLO.
7. Giữ tài nguyên cũ ở trạng thái có thể khôi phục trong khoảng thời gian đã định, nếu chính sách cho phép.

Nếu cần dual-write, phải có quy tắc xử lý lỗi một phía, idempotency, đối soát và cách tránh ghi trùng. Dual-write thiếu kiểm soát có thể tạo ra dữ liệu không nhất quán khó phát hiện.

### 4.4. Chuyển traffic an toàn

Với ứng dụng hoặc node, có thể dùng load balancer, service discovery, DNS hoặc feature flag để chuyển dần traffic. Cần biết thời gian cache DNS, thời gian sống của connection, session affinity và cách xử lý request đang chạy. Chuyển 100% traffic ngay lập tức có thể làm lỗi lan rộng nếu cấu hình mới chưa được thử ở tải thật.

Canary nên có tiêu chí tăng traffic rõ ràng, ví dụ giữ tỷ lệ nhỏ trong một khoảng quan sát, sau đó tăng theo các bước. Mỗi bước cần so sánh SLI/SLO, error rate, latency, saturation và kết quả nghiệp vụ giữa nhóm mới và nhóm cũ. Nếu chênh lệch vượt ngưỡng, dừng tăng traffic và chuyển về phương án đã định.

### 4.5. Giữ cửa sổ khôi phục rồi mới loại tài nguyên cũ

Sau cutover, không nên xóa ngay tài nguyên cũ nếu nó còn cần cho rollback, đối soát hoặc yêu cầu retention. Chuyển nó sang trạng thái retiring, chặn nhận workload mới và giới hạn quyền truy cập. Xác định thời hạn giữ, điều kiện kết thúc và người có quyền cho phép decommission.

Trong thời gian giữ, theo dõi xem có client, job hoặc phụ thuộc nào vẫn truy cập tài nguyên cũ không. Nếu phát hiện truy cập, xác định đó là traffic hợp lệ bị bỏ sót, một tiến trình chưa cập nhật hay một hành vi bất thường. Chỉ thu hồi khi các phụ thuộc đã được chuyển hoặc có quyết định rõ ràng.

## 5. Quy trình thu hồi và decommission tài nguyên

Thu hồi tài nguyên không chỉ là nhấn nút delete. Cần chứng minh tài nguyên không còn phục vụ chức năng cần thiết, dữ liệu được xử lý đúng chính sách, quyền được thu hồi và các tham chiếu còn lại không gây lỗi.

### 5.1. Xác nhận tài nguyên có thể ngừng sử dụng

Trước khi thu hồi, xác minh:

- Service Owner và technical owner xác nhận mục đích tài nguyên đã kết thúc hoặc được chuyển sang nơi khác.
- Không còn workload, kết nối, request, job, cron, consumer hoặc batch sử dụng.
- Không còn DNS record, route, firewall rule, secret, certificate, IAM binding hoặc pipeline tham chiếu.
- Backup, snapshot, archive và log đã được phân loại theo retention.
- Không có legal hold, yêu cầu kiểm toán hoặc nghĩa vụ hợp đồng yêu cầu giữ dữ liệu.
- Không còn phụ thuộc trong disaster recovery, failover hoặc môi trường dự phòng.
- Có kế hoạch xử lý nếu phát hiện một consumer bị bỏ sót sau khi ngừng.

Quan sát không có traffic trong vài phút không đủ để chứng minh tài nguyên không còn sử dụng. Có thể có job chạy hàng tháng, quy trình cuối kỳ hoặc đường DR chỉ hoạt động khi sự cố xảy ra. Cần quan sát đủ lâu theo chu kỳ nghiệp vụ và đối chiếu với owner.

### 5.2. Ngừng nhận workload trước khi xóa

Một trình tự an toàn thường gồm:

1. Thông báo lịch thu hồi và xác nhận các đội phụ thuộc.
2. Ngừng tạo workload hoặc kết nối mới đến tài nguyên.
3. Drain request, hoàn tất hoặc chuyển tác vụ đang chạy.
4. Chuyển traffic, job, DNS hoặc cấu hình đến đích mới nếu có.
5. Theo dõi một khoảng thời gian để phát hiện truy cập còn sót.
6. Tắt hoặc cô lập tài nguyên theo cách có thể khôi phục trong giai đoạn retiring.
7. Xác nhận không có tác động đến SLI/SLO, quy trình nghiệp vụ hoặc backup.

Với database, không chỉ kiểm tra kết nối ứng dụng chính. Cần xem cả user quản trị, job ETL, báo cáo, replica, backup agent và quy trình đối soát. Với identity, phải xác nhận credential không còn được dùng trước khi thu hồi để tránh làm gián đoạn workload chưa chuyển đổi.

### 5.3. Xử lý dữ liệu và bản sao

Phân loại dữ liệu trước khi xóa:

- Dữ liệu cần chuyển sang tài nguyên mới.
- Dữ liệu phải giữ theo retention hoặc yêu cầu pháp lý.
- Dữ liệu có thể xóa sau khi owner xác nhận.
- Secret, key, certificate hoặc token cần revoke/rotate.
- Snapshot, replica, backup và bản sao lưu cần giữ hoặc xóa theo chính sách.

Xóa tài nguyên chính không có nghĩa dữ liệu đã biến mất khỏi snapshot, backup, cache, log hoặc bản sao ở region khác. Quy trình cần ghi rõ phạm vi xóa, thời hạn dữ liệu còn tồn tại trong backup và cách xử lý yêu cầu xóa dữ liệu nếu áp dụng. Nếu dữ liệu phải giữ, chuyển nó đến kho lưu trữ được phê duyệt, áp dụng quyền tối thiểu và kiểm tra khả năng truy xuất khi cần.

Với dữ liệu nhạy cảm, cần xác định liệu xóa logic có đủ hay cần cryptographic erasure, thu hồi key hoặc quy trình xóa an toàn theo tiêu chuẩn của tổ chức. Chỉ người có thẩm quyền mới xác nhận việc xóa dữ liệu hoàn tất.

### 5.4. Thu hồi quyền và kết nối

Sau khi xác nhận không còn phụ thuộc, thu hồi các quyền và cấu hình liên quan:

- IAM role, service account, access key, token và credential.
- Certificate, private key và secret không còn sử dụng.
- Firewall rule, security group, route, peering và VPN.
- DNS record, load balancer target, service discovery và endpoint.
- Monitoring target, alert rule, backup policy, schedule và pipeline binding.
- License, subscription hoặc tài nguyên tính phí không còn cần thiết.

Thực hiện theo thứ tự để không khóa chính đội đang cần truy cập nhằm hoàn tất thu hồi. Ghi nhận ai đã thu hồi, thời điểm, hệ thống liên quan và kết quả kiểm tra. Với credential có khả năng bị lộ, cần xử lý theo quy trình ứng phó bảo mật thay vì chờ lịch decommission thông thường.

### 5.5. Xóa tài nguyên và xác minh hoàn tất

Khi các điều kiện đã đạt và phê duyệt đầy đủ, thực hiện xóa theo IaC hoặc quy trình chuẩn. Sau đó kiểm tra:

- Tài nguyên không còn ở trạng thái active trong tài khoản hoặc region liên quan.
- Không còn workload, kết nối, DNS, route hoặc policy tham chiếu.
- Backup, snapshot và dữ liệu được giữ/xóa đúng quyết định.
- Credential và quyền truy cập cũ đã bị revoke.
- Chi phí định kỳ, license và reservation được cập nhật phù hợp.
- Inventory, CMDB, IaC, sơ đồ phụ thuộc, runbook và danh bạ được cập nhật.
- Các cảnh báo hoặc job liên quan không tạo lỗi giả hoặc che khuất tài nguyên mới.

Lưu bằng chứng xóa hoặc decommission theo chính sách. Với một số dịch vụ cloud, tài nguyên có thể chuyển sang trạng thái soft-deleted hoặc còn tồn tại trong thời gian retention. Cần phân biệt “đã yêu cầu xóa”, “không còn phục vụ traffic” và “đã xóa vĩnh viễn theo chính sách”.

## 6. Quản lý cấu hình và tự động hóa vòng đời

IaC và pipeline giúp biến quy trình vòng đời thành thao tác có thể review và lặp lại. Tuy nhiên, tự động hóa cần phản ánh đúng điều kiện an toàn và quyền sở hữu.

### 6.1. Thay đổi qua mã và pipeline

Với tài nguyên được quản lý bằng IaC, thay đổi nên được thực hiện trong repository, qua pull request, plan, review và apply. Tài nguyên cần xóa phải được thể hiện rõ trong diff/plan. Reviewer cần kiểm tra resource replacement, destroy, dependency graph và tác động đến state.

Không nên chạy apply chỉ vì pipeline thành công. Trước khi áp dụng, phải xác nhận đúng workspace, account, region, state và môi trường. Với production, quyền apply cần được giới hạn và có audit log. Nếu thao tác thủ công khẩn cấp, phải ghi nhận và đồng bộ thay đổi về mã sau khi ổn định.

### 6.2. Ví dụ kế hoạch thay thế một node

Ví dụ YAML dưới đây minh họa thông tin cần quản lý cho một đợt thay thế node; đây không phải schema chuẩn của một công cụ cụ thể:

```yaml
change_id: CHG-2048
service: checkout
environment: production
resource:
  type: application-node-pool
  current_version: "node-image-2026.10"
  target_version: "node-image-2026.12"
strategy: rolling_replacement
scope:
  batch_size: 1
  minimum_healthy_nodes: 3
preconditions:
  - "Capacity dự phòng đáp ứng tải dự kiến"
  - "Pod disruption budget và health check hợp lệ"
  - "Runbook và người trực đã xác nhận"
stop_conditions:
  - "Error rate vượt ngưỡng thay đổi"
  - "SLO burn rate vượt mức cho phép"
  - "Số node healthy thấp hơn giới hạn"
verification:
  - "Node mới đúng image và cấu hình"
  - "Workload sẵn sàng và nhận traffic"
  - "SLI/SLO và resource saturation ổn định"
rollback:
  action: "Dừng batch, giữ node cũ và chuyển workload về pool khỏe"
  owner: platform-on-call
approval:
  service_owner: checkout-service-owner
  operations: production-operations
```

Giá trị `batch_size`, số node tối thiểu và ngưỡng dừng phải được tính theo capacity và topology thực tế. Một ví dụ cấu hình không thay thế việc xác minh quorum, disruption budget và tải.

### 6.3. Tự động hóa thu hồi có guardrail

Tự động phát hiện tài nguyên không có tag hoặc không có hoạt động có thể giúp tìm ứng viên thu hồi, nhưng không nên tự động xóa ngay. Một quy trình an toàn có thể:

1. Tạo danh sách ứng viên dựa trên inventory, tag, metrics và tuổi tài nguyên.
2. Gửi yêu cầu xác nhận đến owner đã đăng ký.
3. Đánh dấu tài nguyên retiring và ngừng nhận workload mới.
4. Quan sát trong thời gian phù hợp với chu kỳ sử dụng.
5. Chạy kiểm tra phụ thuộc, backup, retention và quyền.
6. Yêu cầu phê duyệt trước khi xóa.
7. Thực hiện xóa và xác minh sau thao tác.

Tài nguyên không có owner hoặc có dữ liệu nhạy cảm cần được chuyển cấp để điều tra. Thiếu tag không phải bằng chứng rằng tài nguyên có thể xóa.

## 7. Phân công trách nhiệm trong thay đổi vòng đời

Thay đổi tài nguyên thường cần nhiều đội. Phân công phải cho biết ai sở hữu quyết định, ai thực hiện, ai tham vấn và ai nhận thông báo.

| Hoạt động | Service Owner | Development | Operations | Platform/Infrastructure | Security/Data Owner |
|---|---:|---:|---:|---:|---:|
| Xác định lý do và phạm vi thay đổi | A | R | C | R | C |
| Đánh giá phụ thuộc ứng dụng | A | R | R | C | I |
| Lập kế hoạch thay đổi hạ tầng | C | C | C | A/R | C |
| Xác định cửa sổ và điều kiện dừng | A | C | R | R | C |
| Backup, migration và xác minh dữ liệu | C | R | C | R | A/C theo chính sách dữ liệu |
| Phê duyệt quyền và kiểm soát bảo mật | I | R | C | R | A |
| Thực hiện cập nhật/thay thế | C | R theo ứng dụng | C | A/R theo tài nguyên | I |
| Điều phối sự cố trong thay đổi | I | R | A | R | C |
| Xác nhận không còn phụ thuộc trước thu hồi | A | R | R | R | C |
| Phê duyệt xóa dữ liệu hoặc tài nguyên nhạy cảm | C | I | C | R | A |
| Cập nhật inventory, IaC và runbook | A | R theo ứng dụng | R | R | C |

Đây là ma trận tham khảo; tổ chức cần chỉ định một A duy nhất cho từng hoạt động theo thẩm quyền thực tế. Với hoạt động dữ liệu, quyền phê duyệt xóa có thể thuộc Data Owner hoặc người chịu trách nhiệm pháp lý, không nhất thiết là Security. Security tư vấn và xác nhận kiểm soát bảo mật theo phạm vi của mình.

Service Owner điều phối thay đổi xuyên đội và bảo đảm các điều kiện readiness được đáp ứng. Platform/Infrastructure Owner chịu trách nhiệm kỹ thuật với tài nguyên nền tảng. Development chịu trách nhiệm về cách ứng dụng sử dụng tài nguyên và xử lý tương thích. Operations điều phối cửa sổ, giám sát và ứng phó. Data Owner quyết định xử lý dữ liệu theo chính sách được ủy quyền.

## 8. Runbook và kế hoạch truyền thông

Runbook cho cập nhật, thay thế hoặc thu hồi cần đủ chi tiết để người trực có thể thực hiện đúng ngay cả khi người thiết kế ban đầu không có mặt.

Một runbook nên có:

- Mục đích, phạm vi, môi trường và tài nguyên liên quan.
- Điều kiện tiên quyết, kiểm tra trước thao tác và bằng chứng baseline.
- Người thực hiện, người phê duyệt, người trực và kênh chuyển cấp.
- Lệnh hoặc thao tác theo thứ tự, kèm đầu ra mong đợi và cách xác minh.
- Điều kiện dừng, cảnh báo và tiêu chí rollback/roll-forward.
- Cách xử lý tác vụ đang chạy, connection drain, replication lag và dữ liệu phát sinh.
- Cách xác minh dịch vụ, quyền truy cập, backup, SLI/SLO sau thay đổi.
- Các bước cập nhật inventory, IaC, dashboard, cảnh báo và tài liệu.
- Điều kiện hoàn tất và bằng chứng cần lưu.

Kế hoạch truyền thông cần xác định ai được thông báo trước, trong và sau thay đổi; nội dung thông báo; kênh cập nhật; và ai phát thông báo khi phải dừng hoặc rollback. Với thay đổi ảnh hưởng khách hàng, Product hoặc đầu mối truyền thông cần biết tác động và trạng thái dịch vụ.

Runbook cần được thử trong môi trường phù hợp. Nếu quy trình yêu cầu quyền mà đội trực không có, hoặc lệnh không còn đúng với phiên bản hiện tại, cần cập nhật trước khi xem là bằng chứng readiness.

## 9. Liên kết thay đổi tài nguyên với Operational Readiness Review

ORR cần xem xét liệu dịch vụ có thể tiếp tục được vận hành sau thay đổi hay không. Bằng chứng không chỉ chứng minh thao tác đã chạy, mà còn cho thấy dịch vụ vẫn đáp ứng kỳ vọng và đội hỗ trợ biết cách xử lý tình huống.

| Giai đoạn | Bằng chứng cần lưu | Câu hỏi ORR |
|---|---|---|
| Trước thay đổi | Change record, owner, dependency map, baseline SLI/SLO, risk assessment | Có hiểu phạm vi và tác động không? |
| Chuẩn bị | Backup/restore test, plan, approval, runbook, lịch trực | Có thể thực hiện và khôi phục không? |
| Trong thay đổi | Pipeline run, log thao tác, batch, replication/traffic status | Có kiểm soát được tiến trình và điều kiện dừng không? |
| Sau thay đổi | Health check, SLI/SLO, capacity, access test, data validation | Dịch vụ và dữ liệu có hoạt động đúng không? |
| Retiring | Xác nhận không còn workload, kết nối, phụ thuộc hoặc job | Có thể ngừng nhận traffic an toàn không? |
| Decommission | Phê duyệt xóa, chứng từ xử lý dữ liệu, revoke quyền, inventory update | Tài nguyên đã được thu hồi theo chính sách chưa? |

Với thay đổi ảnh hưởng lớn, có thể cần một ORR bổ sung hoặc review lại phần bị ảnh hưởng. Ví dụ, thay database cần đánh giá lại backup, RPO/RTO, SLI giao dịch, cảnh báo replication lag và runbook phục hồi. Thay một node stateless có thể chỉ cần xác minh capacity, rollout và health check nếu các giả định khác không đổi.

### Checklist trước khi cập nhật hoặc thay thế

- [ ] Xác định đúng tài nguyên, môi trường, owner và phiên bản.
- [ ] Lập danh sách phụ thuộc và các dịch vụ bị ảnh hưởng.
- [ ] Ghi baseline SLI/SLO, capacity và trạng thái sức khỏe.
- [ ] Xác nhận backup, snapshot hoặc replication nếu có dữ liệu.
- [ ] Đánh giá tương thích, quota, quyền và yêu cầu bảo mật.
- [ ] Chọn chiến lược update/replacement và batch/cutover.
- [ ] Định nghĩa điều kiện dừng và phương án phục hồi.
- [ ] Phê duyệt change record và xác nhận người trực.
- [ ] Chuẩn bị thông báo và runbook.
- [ ] Xác định bằng chứng cần lưu sau thao tác.

### Checklist trước khi thu hồi

- [ ] Service Owner và owner kỹ thuật xác nhận tài nguyên không còn mục đích sử dụng.
- [ ] Đã kiểm tra traffic, job định kỳ, phụ thuộc DR và truy cập từ hệ thống ngoài.
- [ ] Đã chuyển hoặc lưu dữ liệu theo retention và legal hold.
- [ ] Đã xác nhận backup/snapshot cần giữ và quy tắc xóa bản sao.
- [ ] Đã drain workload và quan sát giai đoạn retiring.
- [ ] Đã thu hồi credential, certificate, IAM, network, DNS và các tham chiếu.
- [ ] Đã có phê duyệt xóa từ đúng người có thẩm quyền.
- [ ] Đã xác minh tài nguyên không còn active và dữ liệu được xử lý đúng.
- [ ] Đã cập nhật IaC, inventory, CMDB, runbook, dashboard và chi phí.
- [ ] Đã lưu bằng chứng decommission và đóng change record.

## 10. Ví dụ: thay thế database cho dịch vụ checkout

Giả sử database production hiện tại sắp hết vòng đời hỗ trợ. Đội nền tảng đề xuất tạo database instance mới với phiên bản được hỗ trợ, còn đội phát triển chịu trách nhiệm tương thích schema và ứng dụng.

**Khảo sát:** Service Owner xác định luồng checkout và các dịch vụ phụ thuộc. Development lập danh sách schema, query, extension và client version. Platform kiểm tra capacity, network, encryption, backup và replication. Operations xác định SLI/SLO, cửa sổ cutover, lịch trực và điều kiện dừng. Data Owner xác nhận phân loại dữ liệu, retention và yêu cầu bảo vệ.

**Chuẩn bị:** tạo instance mới bằng IaC, cấu hình quyền, network, monitoring và backup. Chạy kiểm thử tương thích và hiệu năng với dữ liệu đại diện. Thực hiện restore thử hoặc replication thử, đo thời gian đồng bộ và xác nhận quy trình khôi phục. Runbook chỉ rõ cách dừng ghi, chuyển endpoint, kiểm tra giao dịch và quay lại nếu điều kiện cho phép.

**Chuyển đổi:** đồng bộ dữ liệu ban đầu, theo dõi replication lag, đối chiếu số lượng và checksum hoặc kiểm tra nghiệp vụ. Trong cửa sổ cutover, dừng hoặc giới hạn ghi theo kế hoạch, chờ đồng bộ đến điểm nhất quán, chuyển kết nối ứng dụng sang endpoint mới rồi chạy smoke test. Nếu kiểm tra giao dịch hoặc SLI không đạt, incident commander điều phối dừng rollout và thực hiện phương án đã duyệt.

**Theo dõi:** giữ database cũ ở trạng thái retiring, không nhận ghi mới nhưng còn khả năng truy cập giới hạn trong thời gian đối soát. Theo dõi lỗi kết nối, latency, query performance, replica status và kết quả nghiệp vụ. Chỉ khi Service Owner, Operations, Development và Platform xác nhận các tiêu chí đạt mới chuyển sang bước thu hồi.

**Thu hồi:** xác nhận không còn client hoặc job sử dụng endpoint cũ; lưu hoặc xóa dữ liệu theo quyết định của Data Owner; thu hồi credential, network rule, DNS và monitoring target cũ; xóa instance theo change record; cập nhật IaC, inventory và runbook. Lưu plan, approval, replication report, kết quả đối soát, kiểm tra SLI/SLO và bằng chứng xóa.

Ví dụ này cho thấy thay database không chỉ là tạo instance mới. Đó là một chuỗi thay đổi có phụ thuộc dữ liệu, ứng dụng, mạng, quyền, backup và vận hành. Nếu một trong các phần chưa được xác minh, tài nguyên cũ cần tiếp tục ở trạng thái retiring theo thời hạn và quyền kiểm soát đã định.

## 11. Những sai lầm thường gặp

- **Xóa tài nguyên chỉ vì không thấy traffic gần đây:** có thể bỏ sót job định kỳ, DR, báo cáo hoặc truy cập cuối kỳ. Quan sát đủ chu kỳ và xác nhận với owner.
- **Cập nhật toàn bộ node cùng lúc:** có thể làm thiếu capacity hoặc mất quorum. Chia batch và kiểm tra sau từng đợt.
- **Thay thế nhưng không xác minh dữ liệu:** tài nguyên mới có thể thiếu giao dịch hoặc không tương thích schema. Đối chiếu và kiểm tra nghiệp vụ trước cutover.
- **Chuyển traffic trước khi kiểm tra đích:** lỗi cấu hình hoặc quyền có thể lan đến toàn bộ người dùng. Thử nghiệm và canary trước khi tăng tỷ lệ.
- **Xóa tài nguyên cũ ngay sau cutover:** có thể mất phương án rollback hoặc dữ liệu cần đối soát. Dùng giai đoạn retiring có thời hạn và điều kiện rõ.
- **Chỉ xóa instance mà quên quyền và tham chiếu:** credential, DNS, route, IAM hoặc firewall cũ có thể tồn tại. Dùng checklist decommission toàn diện.
- **Coi xóa tài nguyên là xóa hết dữ liệu:** snapshot, backup và log có thể vẫn còn. Áp dụng retention và quy trình xóa dữ liệu tương ứng.
- **Không cập nhật IaC sau thao tác khẩn cấp:** trạng thái mã và thực tế sẽ lệch nhau. Đồng bộ thay đổi, kiểm tra drift và lưu dấu vết.
- **Không có người ra quyết định khi phải dừng:** người thực hiện có thể tiếp tục trong khi SLI/SLO suy giảm. Chỉ định incident/change commander và quyền dừng trước khi bắt đầu.
- **Đóng thay đổi khi pipeline báo thành công:** pipeline chỉ xác nhận thao tác theo phạm vi của nó. Cần kiểm tra dịch vụ, dữ liệu, quyền, telemetry và inventory sau thao tác.

Quy trình cập nhật, thay thế và thu hồi tài nguyên cần nối liền từ quyền sở hữu đến bằng chứng hoàn tất. Khi nhóm biết tài nguyên phục vụ ai, phụ thuộc vào đâu, dữ liệu phải được xử lý thế nào, ai có quyền quyết định và cách xác minh sau thao tác, vòng đời hạ tầng có thể được quản lý chủ động. Điều đó giúp dịch vụ duy trì mức sẵn sàng vận hành trong suốt các thay đổi và giúp ORR đánh giá được cả trạng thái hiện tại lẫn khả năng hỗ trợ sau này.
