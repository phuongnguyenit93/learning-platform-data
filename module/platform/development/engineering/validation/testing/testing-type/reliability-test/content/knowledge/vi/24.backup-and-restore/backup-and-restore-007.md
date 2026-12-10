# Đo thời gian khôi phục và khoảng dữ liệu bị mất

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt RTO và RPO, xác định mốc bắt đầu/kết thúc và phạm vi nghiệp vụ dùng để đo.
- Đo thời gian khôi phục thực tế qua các giai đoạn phát hiện, quyết định, dựng hạ tầng, restore, replay, xác minh và cutover.
- Xác định recovery point nhất quán và khoảng dữ liệu có nguy cơ mất sau sự cố.
- Đối chiếu giao dịch đã được xác nhận trước sự cố với dữ liệu sau phục hồi để định lượng mất mát thực tế.
- Thiết kế bài diễn tập restore/failover có timestamp, watermark, transaction ledger và tiêu chí pass/fail rõ ràng.
- Phân tích sai lệch so với mục tiêu RTO/RPO và đề xuất cải thiện có thể đo lường.

## 1. RTO và RPO trả lời hai câu hỏi khác nhau

Khi một dịch vụ gặp sự cố, có hai câu hỏi quan trọng:

1. **Mất bao lâu để dịch vụ hoạt động đúng trở lại?** Đây là câu hỏi về Recovery Time Objective (RTO).
2. **Dữ liệu mới nhất nào có thể khôi phục và dữ liệu nào có thể bị mất?** Đây là câu hỏi về Recovery Point Objective (RPO).

RTO là mục tiêu thời gian khôi phục dịch vụ sau một sự cố. RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu trước sự cố. Hai mục tiêu có liên quan nhưng không thay thế nhau.

Một database có thể restore trong 10 phút nhưng chỉ khôi phục được dữ liệu tới 30 phút trước sự cố. Khi đó thời gian phục hồi nhanh nhưng khoảng dữ liệu bị mất có thể vượt RPO. Ngược lại, replication đồng bộ có thể giữ được dữ liệu gần như đầy đủ, nhưng nếu việc dựng hạ tầng và xác minh nghiệp vụ mất nhiều giờ thì RTO vẫn không đạt.

RTO/RPO là mục tiêu được xác định trước cho dịch vụ hoặc workload. Kết quả diễn tập phải đo giá trị thực tế rồi so sánh với mục tiêu. Không thể suy ra RTO/RPO từ việc backup job báo thành công hoặc database vừa khởi động.

## 2. Định nghĩa mốc đo trước khi chạy thử

### 2.1 Mốc bắt đầu RTO

Mốc bắt đầu cần được quy định nhất quán. Tùy hợp đồng và kịch bản, có thể là:

- Thời điểm sự cố thực sự làm gián đoạn dịch vụ.
- Thời điểm fault injection được kích hoạt và tác động được xác minh.
- Thời điểm hệ thống phát hiện sự cố.
- Thời điểm người vận hành tuyên bố disaster/recovery event.

Đối với đánh giá năng lực phục hồi end-to-end, nên ghi cả thời điểm sự cố bắt đầu và thời điểm phát hiện/khai báo. Nếu chỉ bắt đầu đồng hồ tại thời điểm đội vận hành nhấn nút restore, thời gian phát hiện và quyết định bị bỏ khỏi kết quả, làm RTO báo cáo thấp hơn trải nghiệm thực tế.

Trong một bài fault injection, cần phân biệt thời điểm gửi lệnh với thời điểm fault thực sự ảnh hưởng tới request hoặc dữ liệu. Dùng metric/probe độc lập để xác nhận mốc tác động.

### 2.2 Mốc kết thúc RTO

Mốc kết thúc không nên chỉ là lúc VM, pod hoặc database process chuyển sang trạng thái running. Dịch vụ chỉ được xem là phục hồi khi điều kiện đã định nghĩa được thỏa mãn, ví dụ:

- Endpoint quan trọng nhận và hoàn tất request đúng.
- Giao dịch ghi/đọc kiểm thử có kết quả chính xác.
- Database, broker và dependency cần thiết đã sẵn sàng.
- Dữ liệu đã đạt recovery point và được đối soát ở mức yêu cầu.
- Queue/backlog nằm trong ngưỡng phục hồi được chấp nhận.
- Traffic có thể được chuyển lại mà không tạo ghi kép hoặc phân nhánh dữ liệu.

Nếu service health xanh nhưng thanh toán vẫn ở trạng thái không xác định, hoặc consumer chưa xử lý được message, thì luồng nghiệp vụ chưa phục hồi đầy đủ. Hãy xác định rõ mốc kết thúc theo critical user journey và SLO.

### 2.3 Công thức RTO thực tế

Với mốc bắt đầu và kết thúc đã thống nhất:

\[
\text{RTO}_{actual} = t_{service\_restored} - t_{disruption\_start}
\]

Trong đó `t_service_restored` là thời điểm luồng nghiệp vụ quan trọng hoạt động đúng theo tiêu chí đã định. Nếu chính sách đo tính từ thời điểm phát hiện hoặc khai báo sự cố, phải ghi rõ đó là một phép đo khác và không trộn lẫn trong cùng báo cáo.

## 3. Định nghĩa recovery point và RPO

### 3.1 Recovery point là gì?

Recovery point là điểm nhất quán mà dữ liệu có thể được phục hồi tới. Điểm này có thể được xác định bằng:

- Timestamp của snapshot nhất quán.
- Database transaction log position như LSN, WAL hoặc binlog position.
- Broker offset hoặc sequence theo partition.
- Checkpoint của stream processor hoặc batch job.
- Transaction ID cuối cùng đã commit và được xác nhận.
- Consistency marker liên kết nhiều nguồn dữ liệu.

Timestamp backup hoàn tất không nhất thiết là recovery point. Một snapshot có thể được tạo trong một khoảng thời gian và đại diện cho một điểm consistency bên trong khoảng đó. Với PITR, điểm phục hồi còn phụ thuộc vào tính liên tục của transaction log từ backup nền tới thời điểm đích.

### 3.2 Công thức RPO thực tế

Nếu recovery point có timestamp đáng tin cậy và sự cố xảy ra tại `t_disruption`, khoảng cách thời gian danh nghĩa là:

\[
\text{RPO}_{actual} = t_{disruption} - t_{recovery\_point}
\]

Giá trị này thể hiện độ cũ của điểm dữ liệu có thể phục hồi. Nó không tự cho biết chính xác có bao nhiêu giao dịch bị mất. Vì vậy, cần báo cáo thêm số giao dịch đã được xác nhận nhưng không xuất hiện sau restore.

Nếu hệ thống có nhiều nguồn dữ liệu, không lấy timestamp mới nhất của một nguồn làm recovery point chung. Hãy xác định điểm nhất quán của từng nguồn và các quan hệ giữa chúng. Một database ở 10:00:00 nhưng object storage chỉ có dữ liệu đến 09:58:00 có thể tạo trạng thái không nhất quán.

### 3.3 RPO theo thời gian và mất mát nghiệp vụ

RPO thường được biểu diễn bằng thời gian, nhưng số giao dịch nằm trong khoảng đó phụ thuộc workload. Một khoảng 60 giây có thể chứa vài giao dịch vào ban đêm hoặc hàng nghìn giao dịch trong giờ cao điểm.

Báo cáo nên có cả:

- Khoảng thời gian từ sự cố tới recovery point.
- Số transaction/event đã xác nhận bị thiếu.
- Khoảng sequence hoặc log position bị thiếu.
- Loại dữ liệu và tác động nghiệp vụ.
- Số giao dịch unknown/in-flight cần đối soát riêng.

Không kết luận “không mất dữ liệu” chỉ vì RPO time gap nhỏ hoặc bằng zero theo timestamp. Cần đối chiếu receipt/ledger và bất biến nghiệp vụ.

## 4. Tách RTO thành các giai đoạn có thể đo

RTO end-to-end thường gồm nhiều giai đoạn. Chia nhỏ giúp tìm nơi tiêu tốn thời gian và xác định cải thiện có hiệu quả hay không.

| Giai đoạn | Mốc đo | Ví dụ bằng chứng |
| --- | --- | --- |
| Phát hiện | Sự cố bắt đầu → alert được phát | Alert timestamp, probe failure, SLI breach. |
| Đánh giá và quyết định | Alert → recovery được khai báo | Incident timeline, approval/decision record. |
| Truy cập recovery | Khai báo → có quyền và công cụ cần thiết | Recovery identity, KMS access, backup catalog access. |
| Dựng môi trường | Bắt đầu provisioning → hạ tầng sẵn sàng | IaC job, cluster/node/network readiness. |
| Restore dữ liệu | Bắt đầu restore → dữ liệu được nạp tới recovery point | Backup ID, restore logs, WAL/binlog replay position. |
| Replay/convergence | Restore → event, replica, queue đạt watermark | Applied offset, replication lag, outbox/queue age. |
| Xác minh | Dữ liệu sẵn sàng → integrity và business checks pass | Checksum, reconciliation report, synthetic transaction. |
| Cutover | Cho phép ghi/traffic → luồng nghiệp vụ hoạt động đúng | Routing change, successful transaction, SLI. |

Không phải mọi giai đoạn luôn tuần tự. Một số thao tác có thể chạy song song, nhưng timeline cần ghi rõ quan hệ phụ thuộc để tránh cộng thời lượng chồng lấp hai lần. Báo cáo tổng RTO vẫn dùng chênh lệch giữa mốc đầu và cuối; bảng giai đoạn dùng để phân tích nguyên nhân.

### 4.1 RTO kỹ thuật và RTO nghiệp vụ

Có thể đo nhiều mốc:

- **Infrastructure recovery:** compute, network và storage sẵn sàng.
- **Data recovery:** dữ liệu đã restore và vượt qua kiểm tra integrity.
- **Service recovery:** service nhận request và trả kết quả đúng.
- **Business recovery:** critical user journey hoàn tất, side effect và dữ liệu nhất quán.

Hãy chỉ rõ mốc nào được so với RTO chính thức. Nếu mục tiêu RTO của dịch vụ được định nghĩa theo business recovery, không dùng mốc infrastructure recovery để báo đạt.

## 5. Đo RPO bằng transaction ledger và watermark

### 5.1 Ghi nhận giao dịch đã xác nhận

Trước khi tạo sự cố, test harness hoặc audit source độc lập nên ghi lại các giao dịch đã nhận durable acknowledgment. Mỗi record nên có:

- Transaction ID và idempotency key.
- Business key như order ID hoặc payment reference.
- Trạng thái acknowledgment theo hợp đồng.
- Thời điểm xác nhận và nguồn thời gian.
- Commit position, LSN, sequence hoặc broker offset nếu có.
- Hash payload đã chuẩn hóa hoặc thông tin đối chiếu cần thiết.

Không dùng request đã gửi làm bằng chứng giao dịch đã commit. Một request timeout có thể đã được database commit nhưng response bị mất. Phân loại giao dịch thành confirmed, accepted/pending, rejected và unknown/in-flight.

### 5.2 Ghi watermark trước sự cố

Với mỗi nguồn dữ liệu, ghi watermark riêng:

| Nguồn | Watermark có thể dùng | Lưu ý |
| --- | --- | --- |
| Database | LSN/WAL/binlog position hoặc transaction sequence | Chỉ so sánh trong cùng database/log lineage. |
| Message broker | Offset theo topic-partition | Offset giữa partition khác nhau không tạo thứ tự toàn cục. |
| Stream processor | Checkpoint hoặc committed offset | Phải biết checkpoint đã bao gồm output nào. |
| Object storage | Object version, inventory snapshot hoặc consistency marker | Cần liên kết với record tham chiếu trong database. |
| Batch workflow | Job ID, checkpoint, watermark và trạng thái bước | Kiểm tra job không bị bỏ hoặc chạy trùng sau restore. |

Timestamp có thể hỗ trợ diễn giải nhưng không thay thế sequence/commit position nếu clock giữa các thành phần lệch nhau.

### 5.3 Đối chiếu sau restore

Sau khi khôi phục:

1. Lấy tập transaction ID đã xác nhận trước sự cố.
2. Tìm từng transaction trong database và các hệ thống liên quan.
3. Phân loại present once, missing, duplicate, state mismatch và unknown.
4. Đối chiếu watermark phục hồi với watermark trước sự cố.
5. Tính số giao dịch đã xác nhận bị thiếu và khoảng thời gian tương ứng.
6. Đối soát giao dịch unknown trước khi retry hoặc replay.

Một phép đếm tổng số bản ghi không đủ để chứng minh không mất dữ liệu. Cần đối chiếu theo ID, trạng thái, hash và quan hệ nghiệp vụ.

## 6. Ví dụ tính RTO và RPO

Giả sử dịch vụ đơn hàng có mục tiêu:

- RTO: 45 phút.
- RPO: 5 phút.

Trong diễn tập, timeline được ghi như sau:

| Mốc | Thời điểm UTC | Ghi chú |
| --- | --- | --- |
| Sự cố bắt đầu | 10:00:00 | Database primary không còn phục vụ ghi. |
| Alert phát hiện | 10:01:20 | Probe và error rate vượt ngưỡng. |
| Recovery được khai báo | 10:03:00 | Bắt đầu quy trình DR. |
| Môi trường đích sẵn sàng | 10:10:00 | Network, identity và storage sẵn sàng. |
| Restore database hoàn tất | 10:24:00 | Dữ liệu phục hồi tới consistency point. |
| Replay và đối soát hoàn tất | 10:32:00 | Transaction và event đã được kiểm tra. |
| Giao dịch nghiệp vụ thành công | 10:35:00 | Luồng tạo đơn hoạt động đúng; traffic được mở có kiểm soát. |

RTO thực tế tính từ lúc sự cố bắt đầu:

\[
10{:}35{:}00 - 10{:}00{:}00 = 35\text{ phút}
\]

Kết quả đạt mục tiêu 45 phút. Nếu chỉ tính từ lúc khai báo recovery lúc 10:03, con số sẽ là 32 phút; báo cáo cần giữ rõ định nghĩa mốc bắt đầu để không so sánh nhầm.

Giả sử recovery point nhất quán là 09:57:30. Khoảng cách thời gian tới lúc sự cố:

\[
10{:}00{:}00 - 09{:}57{:}30 = 2\text{ phút }30\text{ giây}
\]

RPO thời gian thực tế nằm trong mục tiêu 5 phút. Tuy nhiên, ledger độc lập cho thấy 12 giao dịch đã nhận durable acknowledgment trong khoảng gần nhất không xuất hiện sau restore. Báo cáo phải nêu cả 12 giao dịch này, không chỉ ghi “RPO đạt”. Cần kiểm tra liệu chúng có nằm trong khoảng RPO cho phép, có thể replay an toàn và có giao dịch nào đã tạo side effect ở hệ thống khác hay không.

Các thời điểm và số lượng trên chỉ minh họa cách tính; phép đo thực tế phải dùng timestamp, log position và ledger của hệ thống được thử nghiệm.

## 7. Phân biệt RPO danh nghĩa và mất dữ liệu thực tế

RPO time gap là độ cũ của recovery point so với thời điểm sự cố. Mất dữ liệu thực tế cần được xác định bằng cách so sánh các giao dịch đã xác nhận với dữ liệu phục hồi.

Có thể gặp các trường hợp:

- **Recovery point cũ nhưng không có giao dịch trong khoảng đó:** RPO time gap lớn nhưng không có giao dịch nghiệp vụ bị mất trong lần chạy cụ thể.
- **Recovery point gần nhưng mất một giao dịch quan trọng:** timestamp gap nhỏ nhưng một giao dịch có thể bị mất do lỗi riêng, corruption hoặc consistency gap.
- **Giao dịch đã commit nhưng response bị mất:** client không biết kết quả; không được tự động tính là thất bại hoặc mất dữ liệu.
- **Giao dịch có ở database nhưng thiếu side effect:** order còn nhưng payment/event/object tương ứng không có hoặc sai trạng thái.
- **Giao dịch chưa durable acknowledgment:** cần xử lý theo semantics accepted/pending, không gộp với tập giao dịch confirmed.

Do đó, báo cáo RPO cần có cả recovery point, transaction gap và kết quả cross-system reconciliation. Nếu dữ liệu bị mất nằm ngoài cửa sổ RPO do corruption cũ, phải báo riêng vì nó cho thấy vấn đề integrity chứ không chỉ là độ trễ backup.

## 8. Nhiều nguồn dữ liệu và consistency point

Một dịch vụ có thể ghi vào database, object storage, broker và hệ thống thanh toán. Mỗi hệ thống có thể có recovery point khác nhau. Khôi phục chúng ở các thời điểm độc lập có thể tạo trạng thái không nhất quán.

Ví dụ:

- Database có order record nhưng object storage chưa có tệp hóa đơn được tham chiếu.
- Broker đã giữ event nhưng database restore lùi về trước transaction tạo event.
- Payment provider đã charge thành công nhưng order database chưa có trạng thái `PAID`.
- Consumer checkpoint đã tiến lên nhưng output database chưa được phục hồi tương ứng.

Hãy xác định consistency boundary cho từng luồng nghiệp vụ. Có thể cần transaction ID, outbox ID, event sequence, object version hoặc payment reference để liên kết các nguồn.

Nếu không thể tạo snapshot nhất quán xuyên nhiều hệ thống, hãy xác định quy trình reconciliation/replay sau restore. Mục tiêu là chứng minh hệ thống có thể đưa dữ liệu về trạng thái hợp lệ mà không tạo duplicate side effect.

## 9. Thiết kế bài diễn tập đo RTO/RPO

### 9.1 Trước khi chạy

1. Chọn kịch bản: database failover, mất node/zone, PITR, mất storage hoặc sự cố region.
2. Chốt RTO/RPO, service boundary và critical user journey.
3. Xác định chính xác mốc bắt đầu RTO và điều kiện kết thúc.
4. Chọn nguồn timestamp và kiểm tra đồng bộ thời gian; dùng monotonic clock để đo duration trong cùng process.
5. Tạo transaction ledger độc lập và ghi watermark theo từng nguồn.
6. Ghi baseline SLI, traffic, queue, replication lag và trạng thái dữ liệu.
7. Xác nhận backup chain, log range, key, credential, recovery identity và runbook có thể truy cập.
8. Đặt điều kiện dừng và người chịu trách nhiệm cho từng bước.

### 9.2 Trong khi chạy

- Ghi timestamp của sự cố, detection, declaration và mọi chuyển trạng thái quan trọng.
- Ghi backup ID, recovery point, transaction log range và vị trí replay.
- Ghi thời gian từng giai đoạn, không chỉ thời gian tổng.
- Theo dõi SLI, error rate, latency, queue age, replication lag và resource pressure.
- Lưu mọi lỗi thao tác, lần retry, thời gian chờ quyền và dependency bên ngoài.
- Không mở traffic ghi trước khi xác minh fencing, consistency và quyền ghi duy nhất.

### 9.3 Sau khi chạy

1. Xác định thời điểm business recovery đạt điều kiện đã định.
2. Tính RTO thực tế và so sánh với mục tiêu.
3. Xác định recovery point nhất quán và tính RPO time gap.
4. Đối chiếu transaction ledger, missing/duplicate/state mismatch và side effect.
5. Xác minh queue, consumer, object và dependency đã hội tụ.
6. Ghi các bước vượt ngân sách, chờ thủ công và lỗi không dự kiến.
7. Lập action item có owner, deadline và metric xác minh sau cải thiện.

## 10. Dùng timestamp và monotonic clock đúng cách

Để đo timeline giữa nhiều máy, cần timestamp wall-clock có timezone rõ ràng, thường lưu UTC. Đồng hồ giữa các node cần được đồng bộ và offset được ghi lại. Nếu clock skew lớn, thứ tự log theo timestamp có thể sai.

Trong cùng một process, dùng monotonic clock để đo elapsed duration vì wall clock có thể nhảy tiến hoặc lùi. Không so sánh trực tiếp giá trị monotonic giữa hai máy khác nhau; monotonic clock chỉ có ý nghĩa trong phạm vi clock domain của nó.

Một báo cáo tốt lưu cả:

- Wall-clock UTC timestamp cho mốc sự kiện có thể đối chiếu giữa thành phần.
- Monotonic elapsed time cho thời lượng đo cục bộ.
- Host/instance ID và nguồn timestamp.
- Clock offset hoặc trạng thái đồng bộ thời gian tại thời điểm thử.
- Correlation ID, transaction ID và sequence/LSN để dựng quan hệ nhân quả.

Không dùng timestamp do client gửi làm bằng chứng duy nhất về commit time. Ưu tiên commit record, sequence hoặc log position từ nguồn có thẩm quyền.

## 11. Điều kiện pass/fail

Kết quả nên được phân loại theo từng mục tiêu:

| Tiêu chí | Pass | Fail hoặc cần điều tra |
| --- | --- | --- |
| RTO | Business recovery hoàn tất trong mục tiêu đã định. | Service chỉ online nhưng luồng nghiệp vụ chưa đúng, hoặc thời gian vượt mục tiêu. |
| RPO | Recovery point và transaction reconciliation nằm trong giới hạn chấp nhận. | Khoảng mất dữ liệu vượt mục tiêu hoặc có giao dịch confirmed bị mất ngoài phạm vi cho phép. |
| Data integrity | Không có missing/duplicate/state mismatch chưa xử lý trong luồng quan trọng. | Bất biến dữ liệu bị phá hoặc side effect không thể đối soát. |
| Consistency | Database, object, event và checkpoint tương thích theo consistency contract. | Các nguồn phục hồi ở điểm không tương thích và không có repair path. |
| SLI/SLO | Luồng quan trọng đạt ngưỡng sau cutover và ổn định theo cửa sổ đã định. | Error rate, latency hoặc queue tiếp tục vi phạm mục tiêu. |
| Evidence | Có timeline, recovery point, ledger, log và kết quả kiểm tra có thể truy vết. | Thiếu nguồn độc lập hoặc không xác định được mốc đo. |

Có thể RTO đạt nhưng RPO không đạt, hoặc ngược lại. Không gộp thành một kết quả pass chung nếu một trong hai mục tiêu quan trọng thất bại. Nếu thiếu bằng chứng để xác định kết quả, ghi `inconclusive` thay vì suy đoán.

## 12. Phân tích nguyên nhân khi RTO/RPO không đạt

### 12.1 RTO vượt mục tiêu

Phân tích giai đoạn chiếm nhiều thời gian:

- Detection chậm vì alert thiếu hoặc ngưỡng không phù hợp.
- Recovery identity, quyền KMS hoặc backup catalog khó truy cập.
- Provisioning hạ tầng phụ thuộc thao tác thủ công.
- Restore chậm do dữ liệu lớn, thiếu parallelism hoặc storage throughput thấp.
- WAL/binlog replay kéo dài.
- Replication catch-up hoặc queue drain chậm.
- Reconciliation cần xử lý nhiều giao dịch unknown.
- Cutover chậm vì chưa có fencing hoặc quy trình phê duyệt.

Mỗi cải thiện cần có mục tiêu đo lại, chẳng hạn giảm thời gian truy cập backup từ 8 xuống 2 phút hoặc tự động hóa provisioning để giảm 10 phút. Không chỉ ghi “tối ưu restore” mà không có bước và metric cụ thể.

### 12.2 RPO vượt mục tiêu

Điều tra:

- Tần suất backup và độ trễ hoàn tất upload.
- WAL/binlog archive có gap hoặc không được replicate không.
- Replication mode là synchronous hay asynchronous và lag tại thời điểm sự cố.
- Snapshot có consistency point rõ không.
- Backup catalog hoặc metadata có chỉ đúng chain cần restore không.
- Object/event có retention đủ dài để phục hồi tới cùng điểm không.
- Transaction đã được xác nhận trước khi dữ liệu durable hay không.

Một giải pháp tăng tần suất backup có thể giảm RPO nhưng tăng chi phí và tải. Cần đánh giá cùng replication, log shipping, retention và khả năng restore thực tế.

### 12.3 RTO đạt nhưng hệ thống chưa ổn định

Nếu endpoint vừa phục hồi nhưng queue tiếp tục tăng, error rate cao hoặc dữ liệu stale, mốc kết thúc RTO có thể đã được định nghĩa quá sớm. Hãy xem lại business recovery criteria và cân nhắc thêm stability window hoặc điều kiện backlog/consistency.

## 13. Mẫu báo cáo RTO/RPO

```text
Recovery exercise:
  Scenario:
  Environment / release:
  RTO objective:
  RPO objective:

Timeline:
  Disruption start:
  Detection:
  Recovery declaration:
  Infrastructure ready:
  Data restore complete:
  Replay / reconciliation complete:
  Business recovery:

RTO:
  Start definition:
  End definition:
  Actual duration:
  Objective met: yes/no

RPO:
  Disruption timestamp:
  Consistent recovery point:
  Actual time gap:
  Confirmed transactions missing:
  Unknown / in-flight transactions:
  Objective met: yes/no

Integrity and service:
  Missing / duplicate / mismatch:
  Cross-system reconciliation:
  SLI/SLO after cutover:

Evidence:
  Backup ID / log range:
  Ledger / watermark:
  Restore logs / metrics:
  Limitations and follow-up actions:
```

Mẫu này nên được điều chỉnh theo dịch vụ. Không đưa password, token, private key hoặc dữ liệu cá nhân không cần thiết vào báo cáo. Dùng ID đã được phép và tham chiếu tới nơi lưu bằng chứng có kiểm soát truy cập.

## 14. Những lỗi thường gặp khi đo RTO/RPO

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Bắt đầu RTO khi người vận hành nhấn nút restore | Bỏ qua thời gian phát hiện và quyết định. | Ghi disruption, detection và declaration riêng; dùng mốc theo hợp đồng. |
| Kết thúc RTO khi process online | Chưa chứng minh nghiệp vụ và dữ liệu hoạt động đúng. | Kết thúc tại business recovery criteria. |
| Dùng thời điểm backup hoàn tất làm recovery point | Có thể nhầm snapshot time với consistency point. | Dùng snapshot metadata, LSN/WAL/binlog hoặc checkpoint. |
| Chỉ báo RPO theo thời gian | Bỏ qua số giao dịch confirmed bị mất. | Đối chiếu ledger và báo cả count/ID cùng time gap. |
| Chỉ kiểm tra database | Bỏ qua object, event, payment hoặc checkpoint không nhất quán. | Reconciliation xuyên các nguồn dữ liệu. |
| Dùng wall clock không đồng bộ | Timeline và khoảng thời gian có thể sai. | Đồng bộ UTC, ghi clock offset và dùng monotonic cho duration cục bộ. |
| Bỏ qua thao tác thủ công | RTO báo cáo thấp hơn quy trình thực tế. | Tính cả quyền truy cập, phê duyệt và thời gian chờ. |
| Restore thành công một lần rồi kết luận chung | Không phản ánh biến động dữ liệu, tải hoặc failure domain. | Lặp lại với kịch bản và quy mô dữ liệu đại diện. |
| Đánh dấu pass dù thiếu ledger | Không thể chứng minh giao dịch đã xác nhận còn đầy đủ. | Ghi inconclusive hoặc bổ sung nguồn bằng chứng độc lập. |

## 15. Checklist trước khi chấp nhận kết quả

- [ ] RTO/RPO objective và service boundary đã được xác định trước.
- [ ] Mốc bắt đầu RTO và điều kiện kết thúc business recovery được ghi rõ.
- [ ] Timeline có detection, declaration, provisioning, restore, replay, validation và cutover.
- [ ] Recovery point dựa trên snapshot consistency point hoặc log/sequence có semantics rõ.
- [ ] Transaction ledger độc lập ghi các giao dịch đã được xác nhận.
- [ ] Watermark theo database, broker, object và workflow được ghi lại.
- [ ] RPO có cả time gap và số giao dịch confirmed bị thiếu.
- [ ] Giao dịch unknown/in-flight được đối soát trước retry/replay.
- [ ] Dữ liệu cross-system và bất biến nghiệp vụ được kiểm tra.
- [ ] Timestamp UTC, clock offset và monotonic duration được sử dụng đúng.
- [ ] SLI/SLO sau cutover đạt mục tiêu và ổn định theo cửa sổ quy định.
- [ ] Sai lệch RTO/RPO có nguyên nhân, action item và metric xác minh cải thiện.
- [ ] Bằng chứng đủ để người khác tái dựng timeline và kiểm tra kết luận.

## Kết luận

Đo RTO cần tính từ mốc gián đoạn đã thống nhất tới thời điểm luồng nghiệp vụ quan trọng hoạt động đúng; đo RPO cần xác định recovery point nhất quán và đối chiếu giao dịch đã được xác nhận trước sự cố. Hãy ghi timeline theo từng giai đoạn, dùng log position/watermark cùng transaction ledger, báo cả khoảng thời gian lẫn số giao dịch thiếu và kiểm tra consistency giữa các hệ thống. Chỉ khi có bằng chứng về dữ liệu, nghiệp vụ và SLI/SLO sau cutover mới có thể kết luận mục tiêu phục hồi đã đạt.
