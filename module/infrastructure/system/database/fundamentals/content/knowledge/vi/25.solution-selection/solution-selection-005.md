# Tính sẵn sàng, mở rộng, phục hồi và phạm vi phân tán

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tính sẵn sàng cao (high availability), khả năng phục hồi sau thảm họa (disaster recovery) và khả năng mở rộng (scalability).
2. Giải thích vai trò của replication, failover, backup và phục hồi theo thời điểm (point-in-time recovery).
3. Xác định RPO và RTO từ yêu cầu nghiệp vụ, sau đó dùng chúng để so sánh các kiến trúc.
4. So sánh scale-up, read replica, partitioning, sharding và hệ quản trị phân tán.
5. Nhận diện các đánh đổi về nhất quán, độ trễ, khả năng phục vụ và vận hành khi hệ thống trải rộng qua nhiều máy hoặc nhiều vùng.
6. Đề xuất cách chọn phạm vi triển khai phù hợp với workload, mức tăng trưởng, ngân sách và năng lực vận hành.

Bài thuộc chương **Lựa chọn giải pháp** của module DATABASE_FUNDAMENTALS. Khi chọn một hệ quản trị hoặc kiến trúc dữ liệu, không chỉ cần hỏi hệ thống lưu được bao nhiêu bản ghi hay truy vấn nhanh đến đâu. Cần xác định thêm dịch vụ phải hoạt động liên tục ở mức nào, có thể chấp nhận mất bao nhiêu dữ liệu khi sự cố xảy ra, mất bao lâu để phục hồi và có thật sự cần phân tán dữ liệu qua nhiều máy hay nhiều khu vực không.

Các ví dụ tập trung vào kiến trúc cơ sở dữ liệu quan hệ và PostgreSQL để minh họa. Các khái niệm RPO, RTO, HA, replication và scale-out cũng áp dụng cho những hệ quản trị khác, nhưng chi tiết triển khai phụ thuộc sản phẩm và nền tảng.

## 1. Bốn yêu cầu kiến trúc cần tách biệt

Một hệ thống dữ liệu thường được đánh giá theo bốn câu hỏi:

| Yêu cầu | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Availability – tính sẵn sàng** | Khi một thành phần hỏng, ứng dụng có tiếp tục phục vụ được không? | Một máy database hỏng nhưng standby có thể được promote. |
| **Scalability – khả năng mở rộng** | Khi số người dùng, dữ liệu hoặc lưu lượng tăng, hệ thống có đáp ứng được không? | Thêm CPU/RAM hoặc bổ sung read replica. |
| **Recoverability – khả năng phục hồi** | Sau mất dữ liệu hoặc lỗi nghiêm trọng, có thể khôi phục đến đâu và trong bao lâu? | Restore backup và phát lại WAL tới một thời điểm. |
| **Distribution – phạm vi phân tán** | Dữ liệu và xử lý cần nằm trên một máy, nhiều máy hay nhiều vùng địa lý? | Shard theo khách hàng hoặc triển khai cụm nhiều vùng. |

Các yêu cầu có liên quan nhưng không đồng nghĩa:

- Một database có nhiều replica đọc có thể mở rộng tải đọc, nhưng chưa chắc có failover tự động.
- Một cụm HA có thể chuyển sang node dự phòng nhanh, nhưng vẫn có thể sao chép nhầm thao tác xóa hoặc dữ liệu sai.
- Một backup tốt giúp phục hồi dữ liệu, nhưng không đảm bảo dịch vụ tiếp tục hoạt động trong lúc restore.
- Một hệ thống phân tán có thể tăng năng lực xử lý, nhưng thường làm tăng độ phức tạp về nhất quán, định tuyến, giao dịch và giám sát.

Không nên chọn kiến trúc chỉ vì một thuộc tính nghe có vẻ tốt. Hãy chuyển yêu cầu nghiệp vụ thành mục tiêu có thể đo lường trước.

## 2. Availability: dịch vụ có tiếp tục hoạt động không?

**High availability (HA)** là cách thiết kế để giảm thời gian dịch vụ không thể sử dụng khi một thành phần gặp lỗi. Mục tiêu thường là phát hiện lỗi, chuyển sang thành phần dự phòng và khôi phục phục vụ trong khoảng thời gian chấp nhận được.

Một kiến trúc HA database có thể gồm:

- Primary database nhận ghi.
- Một hoặc nhiều standby/replica nhận dữ liệu thay đổi.
- Cơ chế phát hiện primary lỗi và quyết định failover.
- Cơ chế bảo đảm chỉ một node được quyền ghi (fencing/leader control).
- Endpoint hoặc proxy để ứng dụng kết nối tới primary hiện hành.
- Quy trình đưa node cũ trở lại cụm sau khi sự cố được xử lý.

### 2.1. Mô hình primary và standby

```mermaid
flowchart LR
    APP["Ứng dụng"] --> EP["Database endpoint / proxy"]
    EP --> P["Primary: đọc và ghi"]
    P -->|"WAL / replication"| S1["Standby A"]
    P -->|"WAL / replication"| S2["Standby B"]
    P -. "Primary lỗi" .-> F["Phát hiện lỗi và fencing"]
    F --> S1
    S1 -->|"Promote thành primary"| EP
```

Ứng dụng sử dụng endpoint ổn định thay vì tự giữ địa chỉ của từng node. Khi failover, endpoint/proxy cập nhật đích kết nối; connection pool cần phát hiện kết nối cũ bị mất và tạo kết nối mới.

### 2.2. Failover không chỉ là đổi địa chỉ IP

Một quy trình failover cần xử lý:

1. Phát hiện primary không còn hoạt động hoặc không còn đủ điều kiện làm leader.
2. Xác định standby nào đủ mới và đủ điều kiện được promote.
3. Ngăn primary cũ tiếp tục nhận ghi (fencing).
4. Promote standby thành primary mới.
5. Chuyển endpoint/proxy và cho ứng dụng kết nối lại.
6. Kiểm tra ghi/đọc, replication và các thành phần phụ thuộc.
7. Xử lý node cũ trước khi cho nó tham gia lại với vai trò standby.

Nếu primary cũ vẫn có thể nhận ghi sau khi standby được promote, hai node có thể cùng nhận các thay đổi độc lập. Đây là tình trạng **split-brain**, có nguy cơ tạo hai lịch sử dữ liệu xung đột.

Fencing có thể dựa trên cơ chế hạ tầng như tắt hoặc cô lập máy cũ, thu hồi quyền truy cập storage/network, lease hoặc cơ chế bầu leader có quorum. Chỉ kiểm tra health check rồi promote node khác mà không kiểm soát primary cũ là chưa đủ an toàn.

### 2.3. Availability cần được đo

\[
\text{Availability} =
\frac{\text{Thời gian dịch vụ hoạt động}}
{\text{Tổng thời gian quan sát}} \times 100\%
\]

Ví dụ, nếu trong một khoảng quan sát một tháng, dịch vụ không thể phục vụ tổng cộng 30 phút, thời gian hoạt động xấp xỉ 99,93% (giả sử tháng có 30 ngày).

Các mức availability thường được diễn đạt bằng số lượng thời gian gián đoạn tối đa:

| Mục tiêu availability | Ngân sách gián đoạn xấp xỉ trong 30 ngày |
| ---: | ---: |
| 99% | 7 giờ 12 phút |
| 99,9% | 43 phút 12 giây |
| 99,95% | 21 phút 36 giây |
| 99,99% | 4 phút 19 giây |

Đây là phép quy đổi toán học, không phải cam kết SLA của một nhà cung cấp. Cần xác định rõ cách đo: endpoint database có kết nối được hay không, ứng dụng có hoàn tất giao dịch nghiệp vụ hay không, và có tính thời gian bảo trì theo kế hoạch hay không.

HA cũng không bảo đảm mọi request đều thành công. Ứng dụng vẫn cần timeout, retry có giới hạn, xử lý lỗi và idempotency phù hợp.

## 3. Replication: giữ bản sao dữ liệu ở đâu?

Replication là quá trình truyền thay đổi dữ liệu từ một node hoặc nguồn sang một hay nhiều node đích. Nó có thể phục vụ HA, mở rộng đọc, phân phối dữ liệu hoặc tích hợp hệ thống.

### 3.1. Synchronous và asynchronous replication

| Đặc điểm | Synchronous replication | Asynchronous replication |
| --- | --- | --- |
| Xác nhận commit | Primary chờ standby xác nhận theo mức đồng bộ cấu hình. | Primary có thể xác nhận commit mà không chờ standby áp dụng thay đổi. |
| Độ trễ ghi | Có thể cao hơn do phải chờ mạng và standby. | Thường thấp hơn. |
| Nguy cơ mất giao dịch đã xác nhận khi failover | Có thể giảm mạnh nếu cơ chế đồng bộ và quy trình promote đúng. | Có thể mất các giao dịch chưa tới standby. |
| Khả năng chịu lỗi mạng/standby | Commit có thể bị chậm hoặc chặn nếu không có standby đáp ứng điều kiện đồng bộ. | Primary vẫn có thể ghi khi standby tạm thời chậm hoặc mất kết nối, tùy cấu hình. |
| Phù hợp | Dữ liệu có yêu cầu mất mát rất thấp và chấp nhận chi phí độ trễ. | Workload ưu tiên độ trễ ghi và chấp nhận một mức replication lag/rủi ro đã định. |

Synchronous không có nghĩa mọi node trong hệ thống đều có một bản sao cập nhật cùng lúc. Phải xem số standby cần xác nhận, mức xác nhận (ghi, flush hay replay) và cách hệ thống xử lý khi standby không sẵn sàng.

Asynchronous cũng không đồng nghĩa dữ liệu luôn mất khi failover. Nếu replica đã nhận và phát lại toàn bộ WAL tới giao dịch cuối cùng thì có thể không mất dữ liệu; rủi ro phát sinh khi primary lỗi trước khi phần WAL mới nhất tới node dự phòng.

### 3.2. PostgreSQL streaming replication

PostgreSQL physical streaming replication truyền các thay đổi dưới dạng WAL từ primary tới standby. Standby phát lại WAL để duy trì bản sao gần với primary.

Một số trạng thái và mức xác nhận cần phân biệt:

- **write:** standby đã ghi dữ liệu WAL nhận được vào hệ điều hành.
- **flush:** standby đã flush WAL xuống lưu trữ bền vững.
- **replay:** standby đã áp dụng WAL vào trạng thái database có thể phục vụ truy vấn.

Với cấu hình synchronous replication, **synchronous_commit** ảnh hưởng mức xác nhận mà primary chờ. Ví dụ:

```sql
SHOW synchronous_commit;
SHOW synchronous_standby_names;
```

Các giá trị như **on**, **remote_write**, **remote_apply** có ngữ nghĩa và mức bảo đảm khác nhau. Với synchronous standby, **on** chờ WAL được flush bền vững trên standby; **remote_write** chỉ chờ standby ghi WAL tới hệ điều hành, chưa bảo đảm đã flush xuống thiết bị lưu trữ; **remote_apply** chờ standby phát lại WAL trước khi xác nhận commit và có thể tăng độ trễ hơn. Các giá trị **local** và **off** có hành vi chờ khác, không yêu cầu standby xác nhận. Cần đọc tài liệu đúng phiên bản PostgreSQL và đo tác động trên mạng/hạ tầng thực tế.

### 3.3. Quan sát replication

Trên primary, có thể xem các standby đang kết nối:

```sql
SELECT
    application_name,
    state,
    sync_state,
    write_lag,
    flush_lag,
    replay_lag,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn
FROM pg_stat_replication;
```

Các trường lag có thể là NULL, nhất là khi không có WAL mới trong khoảng đo. Vì vậy, không nên dùng một giá trị đơn lẻ làm kết luận replica đã hỏng. Cần kết hợp trạng thái kết nối, LSN, lưu lượng WAL, cảnh báo và xu hướng theo thời gian.

Replication slot giúp giữ WAL mà replica hoặc logical consumer chưa nhận, nhưng slot bị bỏ quên hoặc consumer lag kéo dài có thể khiến WAL tích tụ và làm đầy storage trên primary. Cần theo dõi trạng thái slot, lượng WAL được giữ và đặt chính sách xử lý slot không còn sử dụng.

Trên standby, có thể xem khoảng cách giữa WAL đã nhận và WAL đã phát lại:

```sql
SELECT
    pg_last_wal_receive_lsn() AS received_lsn,
    pg_last_wal_replay_lsn() AS replayed_lsn,
    pg_wal_lsn_diff(
        pg_last_wal_receive_lsn(),
        pg_last_wal_replay_lsn()
    ) AS bytes_waiting_for_replay;
```

Truy vấn này đo phần WAL đã nhận nhưng chưa được replay tại thời điểm kiểm tra. Nó không cho biết toàn bộ độ trễ từ primary nếu standby chưa nhận hết WAL; cần so sánh với LSN hiện tại trên primary để đánh giá đầy đủ.

### 3.4. Replication không thay thế backup

Nếu người dùng chạy nhầm DELETE hoặc ứng dụng ghi dữ liệu sai, thay đổi đó có thể được replication sang standby. Replica là bản sao của trạng thái nguồn, không phải lịch sử độc lập để quay lại trạng thái tốt.

Do đó, cần kết hợp:

- Replication để duy trì bản sao gần thời gian thực.
- Backup để phục hồi khi dữ liệu bị mất hoặc hỏng.
- WAL archive/PITR để phục hồi tới thời điểm trước sự cố.
- Kiểm thử restore để xác nhận bản backup thực sự dùng được.

## 4. RPO và RTO: định lượng khả năng phục hồi

Hai mục tiêu quan trọng trong thiết kế HA và disaster recovery:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian dữ liệu.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ sau sự cố.

Ví dụ:

| Kịch bản | RPO mục tiêu | RTO mục tiêu |
| --- | --- | --- |
| Dịch vụ nội bộ ít quan trọng | 24 giờ | 8 giờ |
| Ứng dụng nghiệp vụ chính | 5 phút | 30 phút |
| Giao dịch có yêu cầu rất cao | Gần 0 theo thiết kế được kiểm chứng | Vài phút theo năng lực failover đã thử nghiệm |

Các con số trên chỉ là ví dụ để hiểu cách diễn đạt yêu cầu, không phải mức khuyến nghị chung.

### 4.1. Ví dụ đọc RPO và RTO

Giả sử database gặp sự cố lúc 14:00:

- Backup gần nhất được tạo lúc 02:00.
- WAL được lưu liên tục và có thể phát lại tới 13:58.
- Dịch vụ hoàn tất phục hồi lúc 14:25.

Nếu quá trình restore và replay thành công, điểm phục hồi có thể gần 13:58, tương ứng mất khoảng 2 phút dữ liệu so với thời điểm sự cố. Thời gian phục hồi là 25 phút. RPO thực tế và RTO thực tế cần đo từ sự kiện nghiệp vụ và thời điểm dịch vụ phục vụ trở lại, không suy ra chỉ từ lịch backup.

### 4.2. RPO/RTO ảnh hưởng đến chi phí

RPO càng thấp thường đòi hỏi:

- Replication thường xuyên hoặc đồng bộ.
- WAL được chuyển và lưu trữ bền vững.
- Hạ tầng dự phòng có khả năng nhận dữ liệu nhanh.
- Cơ chế phát hiện và chuyển đổi có độ tin cậy cao.

RTO càng thấp thường đòi hỏi:

- Standby hoặc môi trường phục hồi đã sẵn sàng.
- Tự động hóa failover/restore.
- Endpoint chuyển đổi nhanh.
- Runbook, người trực và kiểm thử thường xuyên.

Mục tiêu rất thấp có thể làm tăng chi phí hạ tầng, mạng, vận hành và độ phức tạp. Hãy chọn theo tác động nghiệp vụ của downtime và mất dữ liệu.

## 5. Backup, PITR và disaster recovery

Disaster recovery (DR) là kế hoạch khôi phục dịch vụ sau sự cố lớn như mất cả vùng hạ tầng, lỗi storage nghiêm trọng, sự cố bảo mật hoặc sai sót vận hành ảnh hưởng nhiều node.

### 5.1. Các loại backup thường gặp

- **Logical backup:** xuất schema và dữ liệu theo đối tượng logic, ví dụ dùng pg_dump. Hữu ích cho di chuyển, chọn lọc đối tượng hoặc phục hồi một phần; thời gian restore có thể dài với database lớn.
- **Physical/base backup:** sao chép cấu trúc lưu trữ database ở mức vật lý, phù hợp phục hồi toàn cụm và kết hợp WAL.
- **WAL archive:** lưu các segment WAL để phát lại thay đổi sau base backup.
- **Snapshot storage/volume:** chụp trạng thái storage theo cơ chế nhất quán được hỗ trợ; cần hiểu yêu cầu quiesce, crash consistency và tích hợp WAL.

Không phải mọi snapshot file system đều là backup database hợp lệ. Cần dùng quy trình được DBMS và nền tảng hỗ trợ, đồng thời thử restore.

### 5.2. Point-in-time recovery (PITR)

PITR cho phép khôi phục database tới một thời điểm mục tiêu bằng cách:

1. Chọn một base backup hợp lệ được tạo trước thời điểm cần phục hồi.
2. Khôi phục base backup vào môi trường phục hồi.
3. Cung cấp chuỗi WAL liên tục từ thời điểm backup tới điểm mục tiêu.
4. Phát lại WAL đến thời điểm hoặc transaction được chọn.
5. Mở database ở trạng thái phục hồi và kiểm tra dữ liệu.
6. Chuyển ứng dụng sang môi trường đã phục hồi sau khi xác nhận.

Ví dụ cấu hình khái niệm trong PostgreSQL:

```text
restore_command = 'cp /archive/%f %p'
recovery_target_time = '2026-12-15 10:30:00+00'
recovery_target_action = 'pause'
```

Đây là ví dụ minh họa; đường dẫn, cách lấy WAL, quyền truy cập và tham số khôi phục phụ thuộc môi trường và phiên bản PostgreSQL. Không dùng lệnh copy đơn giản nếu kho archive cần xác thực, giải mã hoặc tải từ object storage.

### 5.3. Quy tắc backup 3-2-1

Một nguyên tắc phổ biến để giảm rủi ro mất bản sao:

- Có ít nhất 3 bản dữ liệu (tính cả bản chính).
- Lưu trên ít nhất 2 loại phương tiện hoặc miền lỗi độc lập.
- Có ít nhất 1 bản ở vị trí khác địa lý hoặc ngoài miền lỗi chính.

Có thể bổ sung bản backup immutable/offline để giảm nguy cơ bị xóa hoặc mã hóa cùng hệ thống production. Điều quan trọng là kiểm tra quyền truy cập, mã hóa, vòng đời và khả năng restore, không chỉ đếm số bản sao.

### 5.4. Kiểm thử phục hồi

Một backup chưa từng restore chỉ là một giả định về khả năng phục hồi.

Nên định kỳ:

- Restore vào môi trường tách biệt.
- Kiểm tra tính toàn vẹn và khả năng kết nối.
- Đối chiếu số liệu nghiệp vụ quan trọng.
- Đo thời gian phục hồi và so với RTO.
- Xác định điểm dữ liệu phục hồi và so với RPO.
- Kiểm tra khóa mã hóa, tài khoản và tài liệu runbook.
- Ghi lại lỗi và thời gian khắc phục.

Backup cần được giám sát cả việc tạo lẫn việc khôi phục. Một bản backup thành công nhưng thiếu WAL hoặc mất khóa giải mã vẫn có thể không đáp ứng yêu cầu.

## 6. Scale-up: mở rộng theo chiều dọc

Scale-up (vertical scaling) là tăng tài nguyên cho một máy hoặc node database:

- CPU mạnh hơn hoặc nhiều core hơn.
- RAM lớn hơn để tăng khả năng cache và xử lý.
- Storage có IOPS/throughput cao hơn.
- Mạng nhanh hơn.

Ưu điểm:

- Kiến trúc đơn giản, ít thành phần phân tán.
- Không cần chia dữ liệu hoặc định tuyến shard.
- Giao dịch và join trong cùng database dễ quản lý.
- Có thể là bước tối ưu hợp lý khi workload vẫn nằm trong giới hạn một node.

Hạn chế:

- Có giới hạn phần cứng và chi phí tăng theo cấu hình.
- Node lớn vẫn có thể trở thành điểm lỗi cần standby.
- Nâng cấp có thể cần downtime hoặc chuyển đổi.
- Không giải quyết được mọi vấn đề như truy vấn kém, lock contention hoặc thiết kế schema chưa phù hợp.

Trước khi scale-up, cần đo CPU, RAM, cache hit, I/O, lock wait, số connection và kế hoạch truy vấn. Nếu bottleneck là truy vấn quét quá nhiều hàng, thêm RAM/CPU có thể chỉ che vấn đề tạm thời.

## 7. Scale-out: mở rộng theo chiều ngang

Scale-out (horizontal scaling) là bổ sung node để phân phối lưu lượng hoặc dữ liệu. Có nhiều cách, mỗi cách giải quyết một loại giới hạn.

### 7.1. Read replica

Một primary nhận ghi và một hoặc nhiều replica phục vụ truy vấn đọc:

```mermaid
flowchart TD
    APP["Ứng dụng"] --> ROUTER["Read/write routing"]
    ROUTER -->|"INSERT / UPDATE / DELETE"| P["Primary"]
    ROUTER -->|"SELECT có thể chấp nhận stale read"| R1["Read replica A"]
    ROUTER -->|"SELECT có thể chấp nhận stale read"| R2["Read replica B"]
    P -->|"Replication"| R1
    P -->|"Replication"| R2
```

Read replica phù hợp khi workload có nhiều truy vấn đọc và có thể chấp nhận một mức độ trễ replication. Nó không tự động tăng năng lực ghi vì phần lớn thao tác ghi vẫn đi qua primary.

Các vấn đề cần xử lý:

- Replica lag khiến kết quả đọc cũ hơn primary.
- Truy vấn đọc ngay sau khi ghi có thể không thấy dữ liệu vừa ghi (read-after-write).
- Báo cáo dài có thể cạnh tranh tài nguyên với truy vấn đọc khác trên replica.
- Ứng dụng phải định tuyến truy vấn phù hợp và xử lý replica tạm thời không sẵn sàng.

Với nghiệp vụ cần đọc dữ liệu vừa ghi, có thể đọc từ primary hoặc dùng cơ chế chờ replica replay tới một LSN/mốc xác nhận phù hợp. Không nên chuyển mọi SELECT sang replica mà không xem yêu cầu nhất quán.

### 7.2. Partitioning không đồng nghĩa sharding

Partitioning chia một bảng logic thành các partition theo range, list hoặc hash. Trong một PostgreSQL cluster thông thường, các partition vẫn thuộc cùng database cluster và dùng chung tài nguyên máy chủ.

Partitioning có thể giúp:

- Giới hạn truy vấn vào các partition liên quan (partition pruning).
- Quản lý retention bằng cách detach/drop partition.
- Tổ chức dữ liệu theo thời gian hoặc nhóm giá trị.
- Giảm phạm vi bảo trì trên một số workload.

Nhưng partitioning một mình không phân phối dữ liệu qua nhiều máy. Nó không tự tạo thêm CPU, RAM hoặc năng lực ghi độc lập.

### 7.3. Sharding

Sharding chia dữ liệu thành các phần nằm trên nhiều node database. Mỗi shard quản lý một phần khóa hoặc phạm vi dữ liệu.

Ví dụ:

| Shard | Phạm vi khóa khách hàng |
| --- | --- |
| Shard A | customer_id từ 1 đến 1.000.000 |
| Shard B | customer_id từ 1.000.001 đến 2.000.000 |
| Shard C | customer_id từ 2.000.001 đến 3.000.000 |

Đây chỉ là ví dụ chia range; thực tế có thể dùng hash hoặc consistent hashing để giảm lệch tải.

Ưu điểm:

- Có thể phân phối dữ liệu và tải ghi qua nhiều node.
- Tăng tổng dung lượng và năng lực xử lý khi phân vùng tốt.
- Có thể đặt dữ liệu gần khu vực hoặc nhóm người dùng tương ứng.

Chi phí và rủi ro:

- Cần shard key ổn định, phân bố đều và phù hợp truy vấn.
- Query không chứa shard key có thể phải fan-out tới nhiều shard.
- Join và transaction xuyên shard phức tạp hơn.
- Global uniqueness, foreign key và sequence có thể cần thiết kế riêng.
- Rebalance và di chuyển shard có rủi ro vận hành.
- Một shard nóng có thể trở thành bottleneck dù tổng cụm còn tài nguyên.

Không nên sharding chỉ vì database đã lớn. Trước đó cần xem partitioning, index, query design, connection pool, read replica, scale-up và giới hạn thực tế của nền tảng.

## 8. Phạm vi phân tán: một vùng, nhiều vùng và toàn cầu

Phạm vi triển khai ảnh hưởng đến độ trễ, khả năng chịu lỗi, chi phí mạng và yêu cầu dữ liệu.

| Phạm vi | Mô tả | Đánh đổi chính |
| --- | --- | --- |
| Một node | Một máy database, có backup riêng. | Đơn giản và ít độ trễ nội bộ, nhưng downtime khi node lỗi. |
| Một vùng, nhiều node | Primary/standby hoặc cluster trong một vùng/availability zone. | Chịu lỗi node tốt hơn; vẫn có thể bị ảnh hưởng bởi sự cố toàn vùng. |
| Nhiều vùng | Replica hoặc DR site ở vùng địa lý khác. | Tăng khả năng phục hồi theo vùng nhưng có độ trễ mạng và chi phí truyền dữ liệu. |
| Nhiều khu vực chủ động | Nhiều khu vực cùng phục vụ đọc/ghi hoặc xử lý dữ liệu gần người dùng. | Cần giải quyết nhất quán, xung đột ghi, định tuyến và quyền sở hữu dữ liệu. |

### 8.1. Replication liên vùng

Đặt standby ở vùng khác giúp bảo vệ trước một số sự cố mất toàn bộ vùng chính. Tuy nhiên, khoảng cách địa lý làm tăng latency; synchronous replication liên vùng có thể khiến commit chậm đáng kể.

Một số hệ thống chọn:

- Đồng bộ trong vùng gần để giảm mất dữ liệu khi node lỗi.
- Bất đồng bộ sang vùng DR để giảm độ trễ ghi.
- Backup độc lập ở vị trí khác để phục hồi khi replication cũng mang theo dữ liệu sai.

Lựa chọn phụ thuộc RPO/RTO và chi phí có thể chấp nhận.

### 8.2. Active-active và xung đột dữ liệu

Trong kiến trúc active-active, nhiều node hoặc vùng có thể nhận ghi. Nếu hai nơi cùng cập nhật một thực thể, hệ thống cần quy tắc giải quyết xung đột:

- Quyền ghi theo vùng hoặc theo chủ sở hữu dữ liệu.
- Version/vector clock hoặc metadata phiên bản.
- Quy tắc ưu tiên theo nghiệp vụ.
- Hợp nhất dữ liệu (merge) nếu thao tác có thể kết hợp.
- Hàng đợi xử lý xung đột hoặc quy trình can thiệp.

Chiến lược last write wins có thể làm mất một cập nhật hợp lệ nếu timestamp hoặc thứ tự không phản ánh đúng ý nghĩa nghiệp vụ. Active-active chỉ nên chọn khi lợi ích về độ sẵn sàng/địa lý đủ lớn để biện minh cho chi phí xử lý xung đột.

## 9. CAP và nhất quán trong hệ thống phân tán

CAP mô tả một đánh đổi nền tảng khi hệ thống phân tán gặp **network partition** (một phần node không thể liên lạc với phần còn lại):

- **Consistency (C):** các thao tác đọc/ghi tuân theo mô hình nhất quán được định nghĩa; trong cách diễn giải CAP thường nói tới tính nhất quán tuyến tính (linearizability).
- **Availability (A):** mọi yêu cầu tới node không lỗi đều nhận được phản hồi, dù có thể không phải dữ liệu mới nhất.
- **Partition tolerance (P):** hệ thống tiếp tục có hành vi được định nghĩa khi mạng chia cắt.

Trong môi trường phân tán thực tế, không thể giả định mạng luôn hoạt động hoàn hảo. Khi partition xảy ra, một hệ thống phải quyết định có từ chối/chặn một số thao tác để bảo vệ nhất quán hay tiếp tục phục vụ với khả năng trả dữ liệu cũ hoặc tạo xung đột.

CAP không có nghĩa đơn giản là chọn bất kỳ hai trong ba thuộc tính. Partition tolerance là điều kiện lỗi cần tính đến; đánh đổi thực tế thường là mức consistency và availability nào được ưu tiên trong lúc partition, cho loại thao tác nào và ở phạm vi nào.

Ví dụ:

- Số dư tài khoản cần tránh hai vùng cùng xác nhận các khoản chi vượt số dư. Hệ thống có thể từ chối hoặc chờ khi không thể xác nhận trạng thái nhất quán.
- Bảng tin hoặc bộ đếm lượt xem có thể chấp nhận dữ liệu trễ và hợp nhất sau.
- Hồ sơ người dùng có thể cho phép đọc bản sao gần nhất nhưng cần quy tắc rõ ràng cho cập nhật đồng thời.

Ngoài CAP, cần phân biệt:

- **Strong consistency:** thao tác đọc quan sát được thứ tự cập nhật theo mô hình mạnh đã cam kết.
- **Eventual consistency:** nếu ngừng có cập nhật mới và quá trình đồng bộ hoàn tất, các bản sao cuối cùng hội tụ.
- **Read-your-writes:** người dùng đọc được thay đổi do chính mình vừa ghi.
- **Monotonic reads:** người đọc không bị lùi về phiên bản cũ hơn sau khi đã thấy phiên bản mới hơn.

Ứng dụng cần mô tả yêu cầu nhất quán theo nghiệp vụ, không chỉ dùng từ “consistent” một cách chung chung.

## 10. Quorum và xác nhận trên nhiều bản sao

Một số hệ thống phân tán dùng quorum để quyết định đọc/ghi dựa trên một tập node đủ lớn.

Nếu có N bản sao, hệ thống có thể yêu cầu:

- Write quorum W: số bản sao cần xác nhận ghi.
- Read quorum R: số bản sao cần tham gia đọc.

Trong một mô hình quorum đơn giản, điều kiện R + W > N giúp tập node đọc và tập node ghi có giao nhau. Điều này hỗ trợ đọc được ít nhất một bản sao có cập nhật mới hơn, nhưng bảo đảm cuối cùng còn phụ thuộc vào thuật toán, versioning, cách xử lý concurrent write, membership và failure model.

Không nên áp dụng công thức quorum đơn lẻ như một chứng minh đầy đủ cho mọi database. Hãy xem mô hình nhất quán và tài liệu của hệ thống cụ thể.

## 11. Giao dịch xuyên node và độ phức tạp phân tán

Trong một database đơn, transaction có thể cập nhật nhiều bảng trong cùng một ranh giới ACID. Khi dữ liệu được chia qua nhiều node, một nghiệp vụ có thể cần cập nhật nhiều shard hoặc dịch vụ.

Các lựa chọn thường gặp:

- **Distributed transaction / two-phase commit (2PC):** phối hợp nhiều participant để commit hoặc abort theo giao thức. Nó tăng độ phức tạp và có thể khiến tài nguyên bị giữ trong lúc coordinator hoặc mạng gặp lỗi.
- **Saga:** chia nghiệp vụ thành các bước cục bộ; mỗi bước có hành động bù (compensation) nếu bước sau thất bại. Saga phù hợp khi không cần rollback vật lý toàn bộ và nghiệp vụ chấp nhận trạng thái trung gian.
- **Outbox pattern:** ghi thay đổi nghiệp vụ và sự kiện cần phát trong cùng transaction cục bộ, sau đó worker phát sự kiện tới hệ thống khác. Consumer cần xử lý idempotent vì sự kiện có thể được gửi lại.

Ví dụ chuyển tiền xuyên hai dịch vụ có thể cần đảm bảo không tạo tiền mới hoặc mất tiền. Không thể chỉ gọi hai câu UPDATE độc lập ở hai database rồi hy vọng cả hai cùng thành công. Cần giao thức hoặc mô hình nghiệp vụ xử lý thất bại và đối soát.

Nếu phần lớn giao dịch thường xuyên cần join và cập nhật đồng bộ qua nhiều shard, đó có thể là dấu hiệu shard key hoặc ranh giới dịch vụ chưa phù hợp.

## 12. Chọn kiến trúc theo workload

Trước khi chọn giải pháp, hãy lập hồ sơ workload:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Mô hình dữ liệu | Quan hệ, tài liệu, key-value, time-series hay kết hợp? |
| Tỷ lệ đọc/ghi | Đọc nhiều, ghi nhiều hay cân bằng? |
| Mẫu truy vấn | Có join, transaction nhiều bảng, truy vấn theo thời gian hay tìm kiếm toàn văn? |
| Tính nhất quán | Có cần read-after-write hoặc giao dịch ACID xuyên nhiều thực thể không? |
| Quy mô | Dữ liệu hiện tại và tốc độ tăng trưởng dự kiến? |
| Độ trễ | Mục tiêu phản hồi ở percentile nào và từ khu vực nào? |
| Availability | Dịch vụ được phép gián đoạn bao lâu? |
| RPO/RTO | Có thể mất bao nhiêu dữ liệu và phục hồi trong bao lâu? |
| Địa lý | Dữ liệu cần ở một vùng hay nhiều vùng? |
| Vận hành | Nhóm có năng lực quản lý replication, failover, backup, shard và on-call không? |
| Chi phí | Ngân sách compute, storage, network, license và nhân lực? |
| Tuân thủ | Có yêu cầu về nơi lưu trữ, truy cập, mã hóa hoặc thời hạn dữ liệu không? |

### 12.1. Một số mẫu kiến trúc tham khảo

| Workload | Phương án thường đáng xem xét trước | Khi nào cần tiến xa hơn |
| --- | --- | --- |
| Ứng dụng nhỏ, dữ liệu quan hệ, tải vừa | Một primary, backup có kiểm thử, giám sát tốt. | Khi downtime của node vượt mục tiêu, thêm standby/HA. |
| OLTP nhiều đọc | Primary + read replica, cache phù hợp, index và query tuning. | Khi tải ghi hoặc dung lượng vượt khả năng node, đánh giá sharding/distributed SQL. |
| OLTP nhiều ghi trên một miền dữ liệu | Tối ưu transaction, schema, index, scale-up và partitioning. | Khi primary trở thành giới hạn đã đo được, xem xét phân vùng ghi. |
| Dữ liệu sự kiện theo thời gian | Partitioning, retention, archive và read replica cho báo cáo. | Khi ingestion hoặc truy vấn phân tích cần nhiều node, cân nhắc hệ thống phân tán hoặc warehouse. |
| Ứng dụng nhiều vùng địa lý | Primary/replica liên vùng, routing theo vùng và DR. | Active-active khi yêu cầu nghiệp vụ thật sự cần ghi tại nhiều vùng. |
| Hệ thống cần truy vấn quan hệ phức tạp | RDBMS có transaction và join phù hợp. | Tách workload phân tích hoặc cache khi truy vấn gây ảnh hưởng OLTP. |

Đây là điểm bắt đầu để đánh giá, không phải công thức áp dụng cho mọi tổ chức. Cần đo bằng workload đại diện và kiểm thử giới hạn trước khi quyết định.

## 13. Ví dụ ra quyết định: ứng dụng bán hàng

Giả sử ứng dụng có:

- Nhiều truy vấn đọc danh mục và lịch sử đơn hàng.
- Ghi đơn hàng, thanh toán và cập nhật tồn kho cần tính nhất quán.
- Người dùng chủ yếu ở một khu vực.
- Doanh nghiệp cần khôi phục trong 30 phút và mục tiêu mất dữ liệu không quá 5 phút.

Một hướng thiết kế ban đầu có thể là:

1. Dùng RDBMS làm nguồn dữ liệu giao dịch để hỗ trợ transaction và ràng buộc.
2. Một primary nhận ghi; standby trong cùng vùng hỗ trợ failover.
3. WAL archive và backup độc lập phục vụ PITR/DR.
4. Read replica phục vụ truy vấn lịch sử hoặc báo cáo chấp nhận độ trễ.
5. Các request cần đọc ngay sau khi ghi được định tuyến về primary.
6. Theo dõi replication lag, backup age, restore test, failover time và lỗi kết nối.
7. Chỉ cân nhắc sharding khi đã đo được primary không đáp ứng tải ghi/dung lượng sau khi tối ưu truy vấn, index, transaction và tài nguyên.

Mục tiêu RPO 5 phút và RTO 30 phút phải được kiểm chứng bằng thử nghiệm. Nếu asynchronous replica có thể lag hơn 5 phút trong tình huống lỗi, kiến trúc chưa đáp ứng RPO dù cấu hình ghi WAL mỗi giây. Nếu restore thực tế mất 2 giờ, backup hiện tại chưa đáp ứng RTO 30 phút.

## 14. Kiểm thử failover và DR

Không nên đợi sự cố thật mới biết failover hoạt động ra sao. Có thể tổ chức diễn tập có kiểm soát trong staging hoặc theo lịch production đã phê duyệt.

### 14.1. Kiểm thử HA

- Mô phỏng node primary mất kết nối hoặc dừng dịch vụ theo quy trình.
- Xác minh cơ chế phát hiện lỗi không promote nhầm khi chỉ có lỗi mạng tạm thời.
- Kiểm tra fencing ngăn primary cũ nhận ghi.
- Đo thời gian promote và thời gian ứng dụng kết nối lại.
- Kiểm tra giao dịch cuối cùng đã xác nhận và mức mất dữ liệu.
- Xác minh replica còn lại và quá trình tái gia nhập node cũ.

### 14.2. Kiểm thử DR

- Khôi phục backup vào môi trường cô lập.
- Lấy WAL từ kho archive và thực hiện PITR.
- Kiểm tra dữ liệu tại mốc mục tiêu.
- Đo thời gian tới khi ứng dụng có thể phục vụ.
- Kiểm tra endpoint, secret, DNS, quyền, job nền và tích hợp bên ngoài.
- Ghi nhận các bước thủ công, thời gian chờ và lỗi trong runbook.

### 14.3. Failback

Failback là chuyển dịch vụ từ môi trường dự phòng trở lại môi trường chính sau khi sự cố được xử lý. Cần xác định:

- Node nào hiện là nguồn dữ liệu có thẩm quyền.
- Cách đồng bộ dữ liệu phát sinh trong thời gian DR.
- Có cần rebuild node cũ từ primary mới hay không.
- Thời điểm chuyển endpoint và cách tránh hai primary cùng ghi.
- Cách xác minh dữ liệu trước/sau chuyển đổi.

Không bật lại node cũ như primary chỉ vì máy đã hoạt động. Nó có thể chứa lịch sử dữ liệu đã lỗi thời hoặc xung đột.

## 15. Các chỉ số nên theo dõi

| Nhóm | Chỉ số hoặc tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Availability | Tỷ lệ request database thành công, thời gian failover, thời gian kết nối lại | Đo trải nghiệm dịch vụ thực tế. |
| Replication | Replica lag, WAL receive/replay, trạng thái standby, replication slot | Phát hiện nguy cơ RPO và WAL tích tụ. |
| Backup/DR | Thời điểm backup thành công gần nhất, WAL archive gap, lần restore test gần nhất, restore duration | Kiểm tra khả năng phục hồi thật. |
| Performance | Query latency, throughput, CPU, memory, I/O, lock wait | Phát hiện bottleneck và nhu cầu scale. |
| Capacity | Dung lượng bảng/index, storage growth, connection count | Dự báo thời điểm chạm giới hạn. |
| Distributed workload | Shard utilization, hot key, cross-shard query, network latency | Phát hiện phân bố tải không đều. |

Đặt cảnh báo dựa trên mục tiêu nghiệp vụ. Ví dụ, cảnh báo replication lag cần gắn với RPO; cảnh báo backup cần tính đến chu kỳ và thời gian restore; cảnh báo dung lượng cần đủ sớm để còn thời gian xử lý.

## 16. Những sai lầm thường gặp

**Sai lầm 1 — “Có replica là đã có backup.”**  
Không. Replica có thể nhận cả thao tác xóa hoặc dữ liệu hỏng; cần backup và khả năng PITR độc lập.

**Sai lầm 2 — “Synchronous replication đồng nghĩa không bao giờ mất dữ liệu.”**  
Không. Bảo đảm phụ thuộc cấu hình xác nhận, số standby, quy trình failover, lỗi storage và failure model.

**Sai lầm 3 — “Failover chỉ cần promote standby.”**  
Không. Cần fencing primary cũ, endpoint chuyển đổi, kết nối lại và kiểm tra trạng thái dữ liệu để tránh split-brain.

**Sai lầm 4 — “Read replica tăng tốc ghi.”**  
Không. Nó chủ yếu phân phối tải đọc; primary vẫn xử lý ghi trong mô hình primary/replica thông thường.

**Sai lầm 5 — “Partitioning là sharding.”**  
Không. Partitioning tổ chức bảng thành các phần; sharding phân phối dữ liệu qua nhiều node.

**Sai lầm 6 — “CAP nghĩa là luôn chọn hai trong ba.”**  
Không. Khi network partition xảy ra, hệ thống phải xác định mức nhất quán và khả năng tiếp tục phục vụ cho từng loại thao tác.

**Sai lầm 7 — “Multi-region luôn tốt hơn một vùng.”**  
Không. Nó tăng khả năng chịu lỗi địa lý nhưng làm tăng độ trễ, chi phí mạng và độ phức tạp đồng bộ.

**Sai lầm 8 — “Sharding là cách đầu tiên để xử lý database lớn.”**  
Không. Cần đo bottleneck và đánh giá scale-up, query tuning, index, partitioning, read replica trước.

**Sai lầm 9 — “Backup thành công nghĩa là khôi phục được.”**  
Không. Phải thử restore, kiểm tra WAL, khóa giải mã và đo RPO/RTO.

**Sai lầm 10 — “Active-active không cần quy tắc xung đột.”**  
Không. Nhiều nơi cùng ghi có thể tạo cập nhật xung đột; phải có quyền sở hữu dữ liệu hoặc chiến lược hợp nhất.

## 17. Bài tập tự kiểm tra

**Câu 1.** HA và DR khác nhau ở mục tiêu chính nào?

*Gợi ý đáp án:* HA giảm gián đoạn khi thành phần lỗi; DR khôi phục sau sự cố lớn ảnh hưởng hệ thống hoặc vùng triển khai.

**Câu 2.** RPO và RTO lần lượt đo điều gì?

*Gợi ý đáp án:* RPO là mức mất dữ liệu có thể chấp nhận; RTO là thời gian mục tiêu để khôi phục dịch vụ.

**Câu 3.** Vì sao asynchronous replication có thể làm mất một số giao dịch đã được primary xác nhận khi failover?

*Gợi ý đáp án:* Primary có thể xác nhận trước khi WAL của giao dịch tới hoặc được lưu bền vững trên standby.

**Câu 4.** Vì sao synchronous replication có thể làm tăng độ trễ ghi?

*Gợi ý đáp án:* Primary phải chờ standby xác nhận theo mức đồng bộ cấu hình qua mạng.

**Câu 5.** Vì sao replica không thay thế backup?

*Gợi ý đáp án:* Lỗi logic và thao tác xóa nhầm có thể được sao chép; backup/PITR cung cấp đường phục hồi độc lập.

**Câu 6.** Read replica phù hợp với workload nào và có hạn chế gì?

*Gợi ý đáp án:* Phù hợp workload nhiều đọc; có thể trả dữ liệu cũ do replication lag và không tăng năng lực ghi của primary.

**Câu 7.** Partitioning khác sharding như thế nào?

*Gợi ý đáp án:* Partitioning chia bảng thành các phần trong cùng database cluster; sharding phân phối dữ liệu qua nhiều node.

**Câu 8.** Split-brain là gì và vì sao fencing quan trọng?

*Gợi ý đáp án:* Hai node cùng được xem là primary và nhận ghi; fencing ngăn node cũ tiếp tục ghi sau failover.

**Câu 9.** Vì sao CAP không đơn giản là chọn hai trong ba thuộc tính?

*Gợi ý đáp án:* Khi partition xảy ra, hệ thống phải quyết định ưu tiên consistency hay availability cho thao tác cụ thể; partition tolerance là điều kiện lỗi cần tính đến.

**Câu 10.** Cần kiểm thử gì để biết backup đáp ứng RPO/RTO?

*Gợi ý đáp án:* Restore và replay WAL thực tế, kiểm tra điểm dữ liệu phục hồi, đo thời gian khôi phục và so sánh với mục tiêu.

## Tổng kết

Kiến trúc database cần bắt đầu từ yêu cầu về availability, khả năng mở rộng, phục hồi và phạm vi phân tán. HA dùng replica và failover để giảm gián đoạn; backup cùng WAL/PITR bảo vệ khả năng phục hồi; RPO và RTO biến kỳ vọng nghiệp vụ thành mục tiêu đo được. Scale-up thường đơn giản hơn, read replica phân phối tải đọc, partitioning hỗ trợ quản lý dữ liệu và sharding phân phối tải qua nhiều node với chi phí vận hành cao hơn.

Khi triển khai nhiều node hoặc nhiều vùng, cần xác định mô hình nhất quán, xử lý partition mạng, ngăn split-brain, định tuyến truy vấn và quản lý giao dịch xuyên node. Không có kiến trúc mạnh nhất cho mọi workload. Giải pháp phù hợp là giải pháp đáp ứng mục tiêu nghiệp vụ đã đo lường, có thể vận hành bởi đội ngũ hiện có và đã được kiểm chứng qua thử nghiệm failover, restore và tải đại diện.
