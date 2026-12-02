# Phân biệt bản sao phục vụ sẵn sàng với bản sao lưu để khôi phục

Giả sử dịch vụ Java lưu đơn hàng trong MongoDB replica set gồm ba node. Khi một node hỏng, ứng dụng chuyển sang node còn hoạt động và tiếp tục phục vụ: đây là **tính sẵn sàng cao (high availability, HA)**. Nhưng nếu một đoạn mã triển khai sai vô tình xóa toàn bộ đơn hàng, lệnh xóa cũng được nhân bản đến các node khác. Ba bản sao nhất quán của dữ liệu **đã bị xóa** không giúp phục hồi đơn hàng ban đầu. Đó là lý do cần **bản sao lưu độc lập (backup)** và quy trình **khôi phục (restore/recovery)**.

Trong chương **Sao lưu và khôi phục** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, bài này phân biệt bản sao phục vụ sẵn sàng với bản sao lưu phục vụ khôi phục. Bối cảnh là ứng dụng Java truy cập các hệ NoSQL gồm **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph), đồng thời phải duy trì tính đúng dữ liệu khi xảy ra lỗi phần cứng, lỗi ứng dụng, sai cấu hình, mất vùng hạ tầng hoặc thao tác phá hoại.

## 1. Hai cơ chế phục vụ hai mục tiêu khác nhau

### 1.1. Bản sao phục vụ sẵn sàng: replication

**Replication** tạo và duy trì nhiều bản sao của dữ liệu trong một topology đang hoạt động. Tùy hệ thống, nó cho phép failover, phân phối đọc, nâng khả năng chịu lỗi của node hoặc trung tâm dữ liệu, và góp phần đáp ứng yêu cầu durability. Các bản sao được cập nhật liên tục hoặc theo cơ chế bất đồng bộ/đồng bộ do engine quy định.

Một số điểm cần hiểu đúng:

- Replica thường nằm trong **cùng miền quản lý và chu kỳ vận hành** với dữ liệu nguồn. Những thay đổi hợp lệ, kể cả xóa nhầm hoặc ghi sai giá trị, có thể được lan truyền.
- Số lượng bản sao không tự bảo đảm mọi ghi đều bền: cần hiểu write concern, consistency level, quorum, acknowledgment và failover của từng hệ.
- Bản sao có thể bị **trễ nhân bản** hoặc chưa đọc thấy giá trị mới; replication lag là vấn đề độ mới, không phải là một lịch sử phiên bản đủ để khôi phục tùy ý.
- Một secondary còn lưu bản ghi cũ trong ít phút không có nghĩa đó là “backup an toàn”: nó có thể bắt kịp và xóa bản ghi vào bất cứ lúc nào.

### 1.2. Bản sao lưu: backup

**Backup** là bản dữ liệu được giữ lại tại một mốc thời gian hoặc một tập mốc phục hồi có chủ đích, cùng metadata và thông tin cần thiết để khôi phục. Backup phải được quản lý theo thời gian lưu giữ, quyền truy cập, tính toàn vẹn, phạm vi lỗi và quy trình restore, thường tách khỏi hệ đang vận hành.

Các dạng thường gặp:

| Cơ chế | Nội dung lưu | Phù hợp với điều gì? | Giới hạn |
| --- | --- | --- | --- |
| **Full backup** | Toàn bộ tập dữ liệu tại mốc sao lưu | Khôi phục từ một điểm nền tương đối đơn giản | Tốn thời gian và dung lượng |
| **Incremental backup** | Chỉ thay đổi từ mốc được định nghĩa | Giảm dữ liệu sao lưu lặp lại | Cần chuỗi bản sao và metadata đầy đủ để phục hồi |
| **Snapshot nhất quán** | Ảnh trạng thái dữ liệu tại một thời điểm logic phù hợp | Phục hồi nhanh một checkpoint | Cần bảo đảm consistency giữa node/shard và dữ liệu ứng dụng |
| **Log/archive + base backup** | Bản nền và log thay đổi liên tục | Có thể hỗ trợ point-in-time recovery (PITR) nếu công cụ hỗ trợ | Log phải đầy đủ, liên tục, cùng phạm vi và khớp với bản nền |
| **Xuất dữ liệu mức logic** | Document, record, graph hoặc đối tượng theo schema | Di chuyển/kiểm tra dữ liệu, chọn phạm vi | Có thể thiếu trạng thái vận hành, metadata hoặc độ nhất quán tại một mốc nếu không phối hợp |

**Backup có file không đồng nghĩa với restore được.** Chỉ nên coi bản sao lưu là có thể sử dụng khi đã chứng minh tính toàn vẹn, có khóa giải mã, metadata, đúng phiên bản công cụ và thực hiện được quy trình khôi phục thử nghiệm.

### 1.3. Sơ đồ dòng dữ liệu và đường phục hồi

~~~text
                      Hoạt động liên tục (HA)

Java application -----> Database primary / node A
                              |
                              |   \__ replicate --> Replica C
                              +------ replicate --> Replica B

              Các thao tác sai cũng có thể được nhân bản
                              |
                              v
                    Sao lưu theo chính sách
                              |
               +--------------+------------------+
               |                                 |
         Backup tại T0                       Backup tại T1
               |                                 |
               +--------> Kho backup độc lập <----+
                                 |
                          Kiểm tra / restore
                                 |
                                 v
                       Môi trường phục hồi
                       (cách ly để xác minh)
~~~

Mô hình trên là ví dụ cho cơ chế primary–replica. Cassandra không hoạt động theo một primary cố định tương tự, và Redis Cluster/Neo4j cluster cũng có đặc điểm riêng. Điều không đổi là **bản sao phục vụ vận hành không thay thế cho bản sao phục vụ quay lui dữ liệu**.

## 2. So sánh theo mục tiêu, ranh giới lỗi và quyền kiểm soát

| Tiêu chí | Replication / HA | Backup / recovery |
| --- | --- | --- |
| Mục đích chính | Duy trì dịch vụ khi thành viên hỏng, giảm gián đoạn | Khôi phục dữ liệu/trạng thái từ điểm có thể tin cậy |
| Tính cập nhật | Thường gần dữ liệu nguồn; độ trễ phụ thuộc engine | Chậm hơn theo lịch backup, snapshot và log archive |
| Thao tác xóa/ghi sai | Có thể lan sang toàn bộ bản sao | Có thể khôi phục từ mốc trước sự cố, nếu còn bản phù hợp |
| Hỏng phần cứng một node | Replica có thể tiếp quản nếu topology đáp ứng | Thường không phải phương án phục hồi nhanh nhất |
| Hỏng logic, schema sai | Bản ghi lỗi có thể được nhân bản | Có thể quay về dữ liệu sạch hoặc phục hồi chọn lọc |
| Mất cả cụm/vùng | Chỉ chịu được nếu replication thực sự vượt phạm vi lỗi đó | Backup ở miền lỗi độc lập hỗ trợ tái tạo cụm |
| Đáp ứng xâm nhập/ransomware | Có thể bị xóa/sửa bằng cùng danh tính quản trị | Backup bất biến hoặc cách ly, quyền độc lập giúp hạn chế tổn thất |
| Điểm thời gian có thể chọn | Thường không có lịch sử khôi phục tùy ý | Snapshot và PITR cho phép chọn mốc trong giới hạn giữ lại |
| Cách đánh giá | Failover test, tình trạng quorum, availability, consistency | Restore drill, RPO thực tế, RTO thực tế, checksum, kiểm tra nghiệp vụ |

Một hệ thống trưởng thành cần **cả hai** nếu dữ liệu quan trọng: replication giúp giảm gián đoạn khi node hỏng; backup giúp phục hồi khi trạng thái dữ liệu hoặc toàn bộ miền hạ tầng không còn đáng tin.

## 3. Chọn giải pháp theo tình huống lỗi

Đánh giá khả năng đáp ứng theo **kịch bản hỏng** thay vì đặt tên công cụ trước:

| Tình huống | Bản sao HA làm được gì? | Cần gì từ backup? |
| --- | --- | --- |
| Một node chết, những node khác khỏe | Failover/đọc ghi qua thành viên khác theo topology và consistency | Vẫn giữ backup để phòng mất dữ liệu ở mức cụm |
| Mất một availability zone | Có thể hoạt động nếu replica/quorum trải rộng các vùng | Backup độc lập nếu hỏng nhiều vùng hoặc topology không đáp ứng |
| Chạy nhầm lệnh xóa collection/table | Lệnh xóa có thể được nhân bản | Khôi phục từ trước lệnh xóa, có thể restore chọn lọc |
| Deploy ứng dụng mới ghi sai định dạng | Dữ liệu lỗi có thể lan khắp replica | Phục hồi phiên bản dữ liệu sạch và/hoặc dùng sự kiện để sửa |
| Nhiều thành viên bị mất cùng lúc | Có thể mất quorum, không còn phục vụ ghi | Tạo cụm mới từ backup hợp lệ, rồi đồng bộ dữ liệu liên quan |
| Xâm nhập quyền admin xóa dữ liệu | Replica cùng quyền/quy trình dễ chịu chung ảnh hưởng | Backup bất biến, quyền tách biệt, khóa giải mã được bảo vệ |
| Mất mạng tới một replica | Replica còn lại có thể phục vụ, nhưng data freshness thay đổi | Backup vẫn cần dù mạng đã hồi phục |
| Sai dữ liệu tồn tại nhiều tuần mới phát hiện | Replica chứa cùng dữ liệu sai | Retention phải đủ dài và có điểm sạch để khôi phục |

Đặc biệt, **backup đặt cùng host và cùng tài khoản quản trị với production** có thể mất cùng lúc với production. Phải xem lại ranh giới lỗi thực tế: cụm khác cùng region chưa chắc chịu được sự cố region; snapshot bị khóa cùng danh tính quản trị chưa chắc an toàn khi tài khoản ấy bị chiếm.

## 4. RPO, RTO và độ trễ replica là những khái niệm khác nhau

### 4.1. Định nghĩa

- **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa chấp nhận được, đo như khoảng cách thời gian giữa thời điểm sự cố và điểm dữ liệu được khôi phục. Ví dụ RPO 15 phút nghĩa là mục tiêu chỉ mất tối đa 15 phút cập nhật, tùy phạm vi hệ thống đã định.
- **RTO (Recovery Time Objective)** là thời gian tối đa mục tiêu để chức năng được khôi phục đến trạng thái chấp nhận được sau gián đoạn. RTO gồm các bước phát hiện, quyết định, dựng hạ tầng, tải dữ liệu, replay log, kiểm tra và chuyển lưu lượng theo quy định.
- **Replication lag** là mức chậm giữa các replica theo cơ chế đo của engine; nó không tự xác định RPO của bản backup và cũng không bằng RTO.
- **RPO/RTO thực đo** trong drill hoặc sự cố có thể **cao hơn mục tiêu**. Phải báo mục tiêu và kết quả riêng.

Mốc thời gian minh họa:

~~~text
10:00       10:15       10:30       10:45       11:00       11:20
  |-----------|-----------|-----------|-----------|-----------|
  Snapshot A              Snapshot B          Sự cố        Dịch vụ trở lại
                          ^                      ^
                    Điểm khôi phục       Dữ liệu mới hơn mốc B

Nếu chỉ có snapshot 10:30 hợp lệ:
  + RPO thực tế tại sự cố 11:00 = 30 phút.
  + RTO thực tế nếu trở lại 11:20 = 20 phút.
~~~

RPO thực tế phải được tính theo **điểm ghi cuối cùng thực sự khôi phục được**, không chỉ theo timestamp của job “backup thành công”. Nếu job lúc 10:45 tạo file thiếu hoặc không giải mã được thì không thể dùng nó để tuyên bố RPO 15 phút. Nếu có log archive liên tục và hỗ trợ PITR, có thể khôi phục đến mốc gần 11:00 hơn; phải xác minh log đã chuyển đến kho bảo vệ đến đâu.

### 4.2. Các thành phần thời gian phục hồi

Một cách lập ngân sách RTO:

~~~text
RTO_thực_tế =
    thời_gian_phát_hiện_và_quyết_định
  + thời_gian_chuẩn_bị_môi_trường
  + thời_gian_tải_và_restore
  + thời_gian_replay_log_hoặc_rebuild_index
  + thời_gian_kiểm_tra_dữ_liệu_và_ứng_dụng
  + thời_gian_chuyển_hướng_lưu_lượng
~~~

Các pha đôi khi chạy song song nên công thức trên là **mô hình lập kế hoạch**, không phải lúc nào cũng cộng máy móc; RTO cuối cùng đo từ mốc sự cố đến khi dịch vụ đáp ứng tiêu chí đã định. Với backup lớn, throughput tải dữ liệu, network và thời gian tạo index có thể chiếm phần lớn thời gian, ngay cả khi thao tác restore được khởi động nhanh.

### 4.3. Ví dụ lựa chọn mục tiêu

Một hệ thống đơn hàng đề xuất (số liệu minh họa):

| Dữ liệu | RPO mục tiêu | RTO mục tiêu | Định hướng xử lý |
| --- | --- | --- | --- |
| Đơn hàng đã xác nhận | 5 phút | 60 phút | Backup nền + lịch sử thay đổi/PITR khi engine và công cụ hỗ trợ |
| Cache sản phẩm Redis có thể dựng lại | 24 giờ hoặc không yêu cầu phục hồi cache | 15 phút để bật lại đường đọc | Có thể làm mới cache từ nguồn dữ liệu chính |
| Cấu hình phiên bản ứng dụng | 1 giờ | 30 phút | Git/artefact/config backup và quy trình khởi tạo lại |
| Dữ liệu graph phục vụ gợi ý | 2 giờ | 4 giờ | Backup hoặc tái tạo từ nguồn, kiểm tra sự nhất quán khi xây lại |

Đây là **giả định để luyện thiết kế**, không phải ngưỡng chuẩn áp dụng cho mọi tổ chức. RPO/RTO được phê duyệt theo nghiệp vụ, loại dữ liệu và nguồn lực thực tế; không thể đặt RTO 15 phút nếu restore drill nhất quán cần 90 phút.

## 5. MongoDB, Redis, Cassandra, Neo4j: bản sao và bản backup vận hành khác nhau thế nào?

### 5.1. MongoDB: replica set giúp failover; snapshot/log phục vụ hồi phục dữ liệu

**Phía HA:** MongoDB replica set gồm primary và các secondary. Theo quy tắc election và write concern, hệ có thể chọn primary mới khi primary cũ mất liên lạc. Tùy read preference, ứng dụng Java có thể đọc từ primary hoặc secondary; write concern ảnh hưởng mức xác nhận. Một lệnh xóa sai vẫn được ghi vào dòng thay đổi mà secondary áp dụng.

**Phía backup:**

- Có thể sử dụng công cụ backup có khả năng tạo snapshot nhất quán, giải pháp snapshot hạ tầng có phối hợp hoặc các tính năng backup của dịch vụ được quản lý.
- `mongodump`/`mongorestore` thích hợp cho một số bài toán backup logic hoặc khôi phục chọn lọc. Đối với dữ liệu lớn, cụm sharded hoặc yêu cầu PITR, cần kiểm tra giới hạn consistency/hiệu năng và chọn công cụ hỗ trợ topology tương ứng.
- Oplog có thể là thành phần giúp tạo bản sao lưu nhất quán hoặc thực hiện phục hồi theo thời gian khi giải pháp hỗ trợ; **oplog còn nằm trong replica set tự nó không phải backup độc lập**. Oplog có giới hạn lưu giữ và không thay thế backup nền.
- Với **sharded cluster**, cần nhất quán giữa các shard và metadata cấu hình. Copy dữ liệu một shard hoặc một thư mục dữ liệu đang chạy một cách tùy tiện không đủ để tạo điểm phục hồi toàn cụm.

**Ví dụ:** khi xóa nhầm một collection, replica set có thể nhanh chóng nhân bản việc xóa. Quy trình đúng là xác định thời điểm trước khi xóa, khôi phục dữ liệu cần thiết từ nguồn backup đã kiểm chứng vào môi trường cách ly, kiểm tra trùng khóa/quan hệ tham chiếu rồi mới tổ chức nhập lại theo chiến lược nghiệp vụ.

### 5.2. Redis: replica không đồng nghĩa với phiên bản cũ có thể phục hồi

**Phía HA:** Redis replication cho phép replica theo dõi primary; Redis Sentinel hoặc Redis Cluster (tùy cấu hình) hỗ trợ phát hiện lỗi và chuyển vai trò. Replication thường bất đồng bộ nên có khả năng mất một số ghi đã được client ghi nhận khi failover; chính sách durability cần được thiết kế và đo lường riêng.

**Phía persistence/backup:**

- **RDB snapshot** là ảnh dữ liệu tại một mốc, phụ thuộc lịch tạo và cách lưu; khoảng giữa hai snapshot có thể mất các cập nhật mới nếu khôi phục từ bản trước.
- **AOF (append-only file)** ghi chuỗi thao tác theo cấu hình persistence; mức bền phụ thuộc cách fsync, rewrite và sự cố. AOF cục bộ hữu ích cho restart/crash recovery nhưng **không mặc nhiên là bản backup độc lập và bất biến**.
- Nếu cần giữ backup Redis, dùng cách sao chép RDB/AOF được hỗ trợ trong quy trình an toàn và chuyển sang miền lưu trữ độc lập, sau đó thử restore. Không copy file đang thay đổi theo một cách không nhất quán.
- Redis dùng làm cache có thể **không cần khôi phục cache cũ** nếu dữ liệu nguồn có đủ và có cơ chế làm nóng lại. Redis dùng làm primary store/queue/session quan trọng thì yêu cầu backup, RPO và phục hồi hoàn toàn khác.

**Ví dụ:** sau khi deploy lỗi đã ghi giá trị cache sai, có thể invalidate cache và dựng lại từ MongoDB. Nhưng nếu Redis nắm dữ liệu phiên làm việc hoặc dữ liệu nghiệp vụ duy nhất, “xóa cache để phục hồi” có thể là mất dữ liệu, cần runbook và backup riêng.

### 5.3. Cassandra: replication theo partition là khả năng chịu lỗi, không phải lịch sử khôi phục

**Phía HA:** Cassandra phân phối partition tới nhiều replica theo replication factor và topology; đọc/ghi được điều phối theo consistency level. Không có một primary duy nhất đại diện cho mọi partition. Hinted handoff và repair hỗ trợ hội tụ replica trong những điều kiện nhất định nhưng không tạo bản sao có phiên bản lịch sử để phục hồi sau khi xóa nhầm.

**Phía backup:**

- Snapshot của Cassandra chứa các tệp SSTable tại thời điểm chụp trên node theo cơ chế công cụ hỗ trợ. Để khôi phục **đầy đủ keyspace/cụm**, cần quản lý snapshot tương ứng trên các node/token range, cùng schema và metadata cần thiết.
- Incremental backup (nếu bật) lưu các SSTable mới theo cơ chế hỗ trợ; snapshot và incremental files cần được chuyển ra nơi lưu giữ riêng theo chính sách.
- Commitlog archiving có thể góp phần phục hồi đến điểm gần hơn nếu triển khai và công cụ phục hồi hỗ trợ; **không giả định có PITR tự động cho mọi cụm Cassandra**.
- Việc chụp snapshot các node độc lập ở những thời điểm khác nhau có thể không tạo ảnh toàn cục nhất quán cho giao dịch liên partition. Nếu nghiệp vụ yêu cầu consistency giữa các bảng/tập dữ liệu, cần thiết kế quiesce, mốc điều phối hoặc logic đối soát ở cấp ứng dụng.

**Ví dụ:** ghi một tombstone do xóa sai có thể lan sang replica và ảnh hưởng dữ liệu trên toàn cụm. Dùng replication factor lớn hơn không khôi phục hàng đã xóa. Sau restore phải kiểm tra schema, token/partition ownership, repair/streaming, mức consistency và dữ liệu thực tế; tránh quy trình chỉ copy SSTable rồi kết luận đã phục hồi thành công.

### 5.4. Neo4j: replica/secondary hỗ trợ phục vụ; backup giữ graph có thể khôi phục

**Phía HA:** tùy phiên bản, edition và kiến trúc cluster, Neo4j hỗ trợ các vai trò máy chủ và đồng bộ transaction để tăng khả năng chịu lỗi/đọc. Cơ chế backup và tên role/metric có thể thay đổi giữa các bản phát hành; cần đối chiếu với phiên bản triển khai thực tế.

**Phía backup:**

- Dùng công cụ **database backup/restore hoặc dump/load** phù hợp với edition, phiên bản và trạng thái online/offline. Snapshot hợp lệ phải bao gồm dữ liệu graph và metadata cần thiết; với backup có hỗ trợ transaction log, quản lý log và điểm phục hồi theo quy trình tương ứng.
- Nếu ứng dụng lưu nhiều database, cần xem phạm vi backup từng database, schema/index/constraint và trạng thái nhất quán của các database liên quan.
- Relationship, node properties, index và constraint đều là phần của hợp đồng graph cần kiểm thử sau restore. Một file có thể load được vẫn chưa đủ chứng minh traversal, unique constraint và query của ứng dụng hoạt động đúng.
- **Bookmark và causal consistency** giúp các phiên đọc trong ứng dụng quan sát kết quả ghi theo chính sách; chúng **không** là backup hoặc lịch sử cho phép quay ngược graph về trạng thái trước khi xóa.

**Ví dụ:** một job sai xóa nhiều relationship. Replica có thể nhận cùng thay đổi, nên phải lấy graph từ backup trước sự cố, kiểm tra số node/cạnh, nhãn, loại quan hệ và ràng buộc trước khi phục hồi vào production.

### 5.5. Bảng lựa chọn nhanh theo engine

| Engine | Cơ chế HA nổi bật | Hướng backup cần đánh giá | Kiểm tra sau restore |
| --- | --- | --- | --- |
| MongoDB | Replica set, election, shard replication | Backup nhất quán kèm metadata, snapshot phù hợp topology, giải pháp PITR khi hỗ trợ | Collections, index, document, write concern/read path |
| Redis | Replication + Sentinel/Cluster theo triển khai | Bản RDB/AOF được bảo vệ hoặc xây lại cache từ nguồn | Key/value, TTL theo hợp đồng, khả năng đọc/ghi, cache warm-up |
| Cassandra | Replication factor, consistency level, repair | Snapshot/incremental SSTable, schema, commitlog archive khi có | Partition, schema, dữ liệu giữa node/DC, consistency |
| Neo4j | Cluster roles và đồng bộ transaction theo phiên bản | Backup/dump được hỗ trợ kèm logs/metadata cần thiết | Node, relationship, index, constraint, query/traversal |

Tài liệu các nhà cung cấp, công cụ và tên lệnh thay đổi theo version. **Không chạy lệnh dump/snapshot/restore trực tiếp trên production chỉ dựa vào một câu lệnh minh họa**; trước hết xác nhận cách lưu và phạm vi nhất quán theo đúng engine, edition, topology đang vận hành.

## 6. Thiết kế quy trình bảo vệ dữ liệu có thể kiểm chứng

Một chính sách backup phải trả lời được sáu câu hỏi: **lưu cái gì, vào lúc nào, ở đâu, giữ bao lâu, ai được phép can thiệp và kiểm tra phục hồi bằng cách nào?**

### 6.1. Xác định phạm vi sao lưu

Không chỉ lưu file dữ liệu. Tùy mô hình NoSQL, cần lập danh mục:

1. **Dữ liệu chính:** collection, bảng/keyspace, keyspace Redis, graph database và dữ liệu thực sự được coi là nguồn sự thật.
2. **Schema và metadata:** index, unique constraint, collection validation, UDT, keyspace replication settings, shard/config metadata hoặc định nghĩa query/index.
3. **Thông tin tái triển khai:** driver/cấu hình kết nối, mapping DTO và codec, version schema, bản build Java, thứ tự migration.
4. **Bí mật và quyền:** thông tin phục hồi encryption key và credential từ hệ quản lý bí mật an toàn; không đóng gói secret dạng plaintext tùy tiện trong backup.
5. **Log phục hồi:** oplog/AOF/commitlog/transaction log hoặc change archive **nếu** giải pháp phục hồi phụ thuộc chúng và việc lưu trữ được hỗ trợ.
6. **Quan hệ giữa các kho:** định danh nghiệp vụ, version sự kiện, offset CDC, thứ tự tái tạo cache/index/projection để đối soát sau phục hồi.

### 6.2. Đảm bảo độc lập và khả năng chống phá hoại

Một gợi ý phổ biến là **3-2-1**: ba bản dữ liệu, trên hai loại phương tiện/miền lưu trữ, một bản đặt ngoài miền lỗi chính. Với yêu cầu chống phá hoại mạnh hơn, có thể bổ sung **bản bất biến/ngoại tuyến** và **phục hồi thử có kết quả không lỗi**. Không nên máy móc đếm các replica đang vận hành thành “ba backup độc lập”.

Biện pháp kỹ thuật:

- Backup vào kho lưu trữ tách IAM/credential khỏi tài khoản ứng dụng và tài khoản điều hành database; giới hạn quyền xóa.
- Có cơ chế lưu giữ bất biến hoặc khóa thời gian khi đáp ứng yêu cầu; kiểm tra cả quyền quản trị storage lẫn retention.
- Mã hóa khi truyền/lưu, thử giải mã và bảo đảm khả năng tiếp cận khóa tại thời điểm khôi phục.
- Kiểm tra checksum/manifest và đối chiếu kích cỡ, số file, mốc thời gian; có cơ chế phát hiện backup chain bị thiếu.
- Ghi audit cho thay đổi policy, quyền và hành động xóa backup; đặt cảnh báo khi job backup thất bại hoặc không có bản mới.
- Tách quyền sản xuất với môi trường phục hồi để tránh restore nhầm vào dữ liệu đang chạy.

Ví dụ manifest mô tả một bộ backup (không chứa secret):

~~~json
{
  "backupId": "orders-mongodb-2026-05-18T10-00Z",
  "engine": "mongodb",
  "sourceCluster": "orders-prod",
  "dataset": "orders",
  "schemaVersion": 12,
  "baseSnapshotTime": "2026-05-18T10:00:00Z",
  "verifiedRecoverableThrough": "2026-05-18T10:00:00Z",
  "backupKind": "coordinated-snapshot",
  "consistencyScope": "cluster",
  "encryptionKeyReference": "backup-key-ref",
  "checksumManifest": "sha256-manifest.json",
  "retentionUntil": "2026-06-18T10:00:00Z"
}
~~~

Các trường **chỉ là schema minh họa của hệ quản lý backup**, không phải JSON tự sinh bởi MongoDB. `verifiedRecoverableThrough` chỉ được điền bằng mốc đã xác nhận qua công cụ hoặc thử restore; không suy từ thời điểm bắt đầu job. `consistencyScope` phải phản ánh thực tế công cụ đã bảo đảm, đặc biệt khi lưu nhiều shard hoặc nhiều hệ thống.

## 7. Quy trình restore drill: minh chứng backup hoạt động

Mục tiêu của **restore drill** là chứng minh có thể trở lại trạng thái nghiệp vụ được chấp nhận trong phạm vi RPO/RTO, chứ không chỉ xác nhận job backup trả về mã thành công.

~~~text
Chọn tình huống & mục tiêu RPO/RTO
                  |
                  v
Chọn backup nền + log tương thích + metadata
                  |
                  v
Xác minh checksum, quyền truy cập và khóa giải mã
                  |
                  v
Khôi phục trong môi trường cách ly
                  |
                  v
Kiểm tra schema, số lượng, canary, tính đúng nghiệp vụ
                  |
                  v
Chạy ứng dụng Java với config read-only/isolated
                  |
                  v
Đo thời gian, độ mới, đối soát dữ liệu và lập biên bản
~~~

Các bước thực hành cụ thể:

1. **Lấy mốc sự cố giả định:** mô tả dữ liệu nào phải được khôi phục, mốc sạch cuối cùng và thời điểm dịch vụ dự kiến trở lại. Dùng dataset thử nghiệm hoặc bản dữ liệu đã ẩn danh theo quy định.
2. **Chọn bộ backup hợp lệ:** base snapshot, incremental/log tương ứng, metadata/schema, version engine và key giải mã. Chứng minh mọi thành phần có thể đọc được.
3. **Dựng môi trường khôi phục cách ly:** network, account, cluster/database, endpoint và tên namespace riêng; cấm các job viết của production truy cập vào đó.
4. **Thực thi restore theo quy trình của engine:** theo dõi thời gian tải file, import, replay log, rebuild index, trạng thái node/replica và lỗi từng giai đoạn.
5. **Kiểm tra dữ liệu cấp lưu trữ:** collection/table/keyspace/database có mặt, schema/index/constraint đúng, tài liệu/cạnh/row/key mẫu đủ, các đoạn dữ liệu không thiếu.
6. **Kiểm tra bằng ứng dụng Java:** dùng repository/driver đúng phiên bản hoặc phiên bản tương thích; đọc các canary có giá trị đã biết, deserialize, kiểm tra số tiền, timestamp, nested object và tham chiếu giữa các kho.
7. **Đối soát nghiệp vụ:** số lượng giao dịch, tổng tiền, trạng thái thanh toán, quan hệ đơn hàng–khách hàng, số sự kiện đã xử lý; không chỉ dựa vào tổng số record.
8. **Đo RPO/RTO thực tế:** xác định bản ghi cuối đã phục hồi, các ghi cần tái xử lý và thời gian hệ thống đạt tiêu chí phục vụ; báo chênh lệch so với mục tiêu.
9. **Lưu kết quả và sửa quy trình:** ghi manifest, ID thử nghiệm, bước lỗi, logs đã lọc thông tin nhạy cảm, kết quả đo, người xác nhận và bài học cho lần sau.

### Ví dụ bộ canary để xác minh bằng Java

Giả sử trong môi trường thử có ba đơn hàng với ID cố định, được ghi trước mốc snapshot. Sau restore, ứng dụng Java có thể thực hiện một phép kiểm chứng chỉ đọc:

~~~java
import java.math.BigDecimal;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

// orderReader là repository trỏ đến database ĐÃ RESTORE trong môi trường cách ly.
// Đây là đoạn logic assertion; fixture/integration setup triển khai cụ thể.
Map<String, BigDecimal> expected = Map.of(
    "RESTORE-CANARY-01", new BigDecimal("19.99"),
    "RESTORE-CANARY-02", new BigDecimal("105.50"),
    "RESTORE-CANARY-03", new BigDecimal("0.01")
);

for (var item : expected.entrySet()) {
    OrderSnapshot restored = orderReader.findById(item.getKey())
        .orElseThrow(() -> new AssertionError(
            "Missing order after restore: " + item.getKey()));
    assertEquals(0, item.getValue().compareTo(restored.total()));
    assertNotNull(restored.createdAt());
    assertNotNull(restored.customerId());
}
~~~

`OrderSnapshot` và `orderReader` ở ví dụ là thành phần của dự án, không phải API có sẵn; ánh xạ field phải phù hợp model thực tế. **Canary chỉ là một lớp kiểm chứng**, không thay thế kiểm tra thống kê đầy đủ, tính liên tục của transaction log, unique constraint hoặc quan hệ liên bảng/graph.

### Kiểm tra tình huống lỗi logic bằng một mốc sạch

Luyện tập trong staging:

1. Ghi một bộ dữ liệu canary và đánh dấu phiên bản `v1`.
2. Chụp backup tại `T1` sau khi chắc chắn các ghi cần thiết đã bền theo hợp đồng.
3. Thực hiện update/delete sai giả lập tại `T2`; xác minh cả các replica đang phục vụ phản ánh lỗi đó.
4. Restore bản ở `T1` vào một namespace/cụm khác, kiểm tra `v1` vẫn còn.
5. Nếu chạy PITR, thử mốc ngay trước `T2` và xác minh các ghi hợp lệ từ `T1` đến trước `T2` không bị mất.
6. Đo thời gian phục hồi và tổ chức xử lý những sự kiện phát sinh sau mốc restore theo chính sách nghiệp vụ.

Không thực hiện thao tác xóa dữ liệu thử một cách có thể truy cập production; restore drill phải có danh tính, endpoint và dữ liệu cách ly rõ ràng.

## 8. Ứng dụng Java dùng nhiều kho NoSQL: tính nhất quán lúc khôi phục

Một ứng dụng có thể dùng MongoDB làm nguồn sự thật cho đơn hàng, Redis làm cache, Cassandra làm nhật ký sự kiện và Neo4j làm graph quan hệ khách hàng–sản phẩm. Backup từng kho vào những thời điểm khác nhau có thể tạo ra **trạng thái toàn hệ không nhất quán**.

Ví dụ:

~~~text
10:00  MongoDB: đơn hàng O-42 = CONFIRMED
10:01  Cassandra: ghi sự kiện OrderConfirmed(O-42, version 7)
10:03  Neo4j: tạo cạnh khách hàng -> đơn hàng O-42
10:05  Redis: cache chi tiết O-42

Nếu restore:
  MongoDB tại 09:59
  Cassandra tại 10:02
  Neo4j tại 10:04
=> Cassandra và Neo4j đã có O-42 nhưng MongoDB chưa có bản ghi tương ứng.
~~~

Không có “global snapshot” miễn phí chỉ vì mọi kho đều có replica hoặc backup riêng. Cần chọn một chiến lược khôi phục có thể kiểm tra:

- **Nguồn sự thật và dữ liệu tái tạo được:** xác định kho nào giữ dữ liệu bền vững tối cao. Sau khi restore nguồn sự thật, có thể xóa/tái dựng Redis cache hoặc Neo4j projection từ sự kiện/nguồn gốc với cơ chế idempotent.
- **Mốc logic hoặc watermark:** gắn version/offset sự kiện rõ ràng; giữ log thay đổi đủ lâu để replay các projection cho đến điểm nhất quán.
- **Outbox/CDC có lưu giữ:** nếu hệ kiến trúc sử dụng, cần backup trạng thái/offset và khả năng replay mà không mất hoặc xử lý trùng gây lỗi.
- **Đóng băng ghi hoặc điều phối snapshot:** khi yêu cầu nhất quán cross-store rất chặt, có thể cần giới hạn ghi/điểm chụp điều phối, chấp nhận ảnh hưởng thời gian và đánh giá giải pháp chuyên dụng.
- **Đối soát và bù trừ nghiệp vụ:** xác định đơn hàng có thanh toán nhưng chưa được ghi, sự kiện tồn tại nhưng projection thiếu, hành động phải phát lại hay hoàn tiền/đối soát theo quy trình có thẩm quyền.

**Lưu ý:** replay sự kiện cần xử lý trùng lặp. Một event có thể được phát nhiều lần sau restore, vì vậy các handler Java nên có idempotency key, kiểm tra version hoặc trạng thái đã xử lý. Không cho phép job định kỳ, consumer và API ghi dữ liệu lên môi trường đã restore trước khi quy trình đối soát hoàn tất.

## 9. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai | Cách kiểm chứng đúng |
| --- | --- | --- |
| “Có ba replica tức là có ba backup” | Replica thường cùng áp dụng xóa/ghi sai | Thử xóa canary ở staging rồi xem replica; restore từ backup độc lập |
| “Không có replication lag nghĩa là dữ liệu được bảo vệ” | Các replica có thể đã nhất quán trên dữ liệu hỏng | Kiểm tra các điểm khôi phục sạch và retention |
| “AOF của Redis là backup bất biến” | AOF có thể bị rewrite, hỏng, mất cùng host hoặc bị xóa | Sao lưu độc lập và thử restore |
| “Snapshot mỗi node Cassandra là snapshot nhất quán toàn cụm” | Mốc chụp độc lập, giao dịch nhiều partition không có cùng thời điểm logic | Thử restore toàn keyspace và đối soát dữ liệu nghiệp vụ |
| “Backup thành công nên đạt RTO” | Có thể thiếu khóa, thiếu log, restore quá lâu hoặc schema không tương thích | Thực hiện restore drill có đo thời gian và kiểm tra dữ liệu |
| “Mốc phục hồi là thời điểm file backup được tạo” | Backup có thể chụp ở mốc khác hoặc thiếu log | Dùng metadata hợp lệ và canary để xác định điểm hồi phục |
| “Chỉ cần backup database” | Thiếu cấu hình, index, secrets, schema hoặc dữ liệu projection | Lập danh mục phụ thuộc và kiểm tra ứng dụng chạy trên bản khôi phục |
| “Đưa replica khác sang region là đã có DR đầy đủ” | Ghi/xóa lỗi cũng có thể lan qua region; mất quyền chung cũng ảnh hưởng cả hai | Đo failover và restore riêng; giữ backup ngoài miền lỗi/quyền |

## 10. Bài thực hành: thiết kế và chứng minh kế hoạch phục hồi

**Bài toán:** một dịch vụ Java dùng MongoDB replica set để lưu đơn hàng, Redis Cluster làm cache, Cassandra lưu sự kiện và Neo4j giữ quan hệ phục vụ đề xuất. Dịch vụ cần tiếp tục hoạt động khi một node lỗi và khôi phục được dữ liệu đơn hàng bị xóa do deploy sai.

**Nhiệm vụ:**

1. **Vẽ topology:** chỉ ra bản sao HA của mỗi engine, vai trò, consistency, miền lỗi, dữ liệu nguồn và dữ liệu có thể tái tạo.
2. **Định nghĩa hai sự cố:** (A) một node database chết; (B) code mới xóa nhầm đơn hàng. Ghi rõ replica và backup giải quyết từng sự cố ở bước nào.
3. **Chọn RPO/RTO mục tiêu:** cho dữ liệu đơn hàng, cache, sự kiện và graph; giải thích nhu cầu PITR hay chỉ snapshot, lịch sử cần giữ và giới hạn chi phí.
4. **Xây backup manifest:** backup ID, engine/version, dataset, schema/config, thời điểm/điểm khôi phục, checksum, nơi lưu, khóa giải mã và retention.
5. **Tập restore vào môi trường cách ly:** chọn một bản đã sao lưu, khôi phục, chạy Java read-only canary test và đối soát ít nhất ba chỉ số nghiệp vụ.
6. **Thử lỗi xóa nhầm trong staging:** ghi và backup dữ liệu, xóa có chủ đích trong dữ liệu thử, quan sát replica cũng chịu thay đổi rồi restore trước sự cố.
7. **Đo và báo kết quả:** thời điểm ghi cuối có thể khôi phục, thời gian phát hiện, restore, validation, chuyển traffic giả lập; so RPO/RTO thực tế với mục tiêu.
8. **Lập kế hoạch phục hồi đa kho:** thứ tự khôi phục nguồn sự thật, tái tạo cache/graph, replay sự kiện, kiểm soát idempotency và chuyển ứng dụng trở lại trạng thái ghi được.

Mẫu bảng biên bản:

| Hạng mục | Mục tiêu minh họa | Kết quả cần ghi |
| --- | --- | --- |
| HA khi một node MongoDB hỏng | Dịch vụ đáp ứng lại trong 2 phút nếu quorum còn đủ | Thời gian failover, request lỗi, dữ liệu có bị mất không |
| RPO đơn hàng khi xóa nhầm | ≤ 5 phút | Mốc dữ liệu cuối **thực tế** khôi phục được |
| RTO đơn hàng | ≤ 60 phút | Tổng thời gian tới lúc API đọc/ghi đạt tiêu chí đã định |
| Backup integrity | 100% tệp cần thiết kiểm tra được | Checksum, manifest, khóa giải mã, chuỗi log đầy đủ |
| Đối soát dữ liệu | Không thiếu canary, không sai tổng tiền | Kết quả JUnit/integration test và phép đối soát |
| Dữ liệu Redis cache | Khởi tạo lại từ nguồn sự thật | Cache warm-up, hit ratio và độ trễ sau phục hồi |

Các thời lượng và tỷ lệ trong bảng **chỉ là mục tiêu giả lập** cho bài tập; không phản ánh cam kết của bất kỳ engine hoặc hệ thống cụ thể nào. Nếu failover nhanh nhưng đơn hàng vẫn bị mất, cần báo rõ sự khác biệt giữa availability và durability. Nếu restore thành công nhưng validation còn lỗi, không được tính là hệ thống đã phục hồi đạt RTO.

### Câu hỏi tự kiểm tra

1. Vì sao xóa nhầm một collection trên MongoDB primary vẫn có thể xóa dữ liệu ở mọi secondary?
2. Replica Redis và RDB/AOF khác nhau ở mục tiêu, ranh giới lỗi và độ mới dữ liệu như thế nào?
3. Vì sao tăng replication factor trong Cassandra không tạo lịch sử để phục hồi một bảng đã bị xóa?
4. Có thể lấy bookmark của Neo4j làm bản sao lưu không? Vì sao?
5. Khi có backup tại 10:30, sự cố lúc 11:00 và ứng dụng phục vụ lại 11:20, RPO/RTO thực tế là bao nhiêu nếu không có log phục hồi bổ sung?
6. Vì sao không nên khẳng định đã đạt RPO 5 phút chỉ vì backup job chạy mỗi 5 phút?
7. Nếu MongoDB phục hồi về 09:59 nhưng Cassandra đã lưu event lúc 10:01, ứng dụng phải xử lý sự chênh lệch này thế nào?
8. Một restore drill cần kiểm tra những gì ngoài số lượng document/row/key/node?

Điểm cần nắm vững là **replication bảo vệ khả năng tiếp tục phục vụ; backup bảo vệ khả năng quay về dữ liệu tin cậy**. Trong hệ NoSQL dùng Java, cả hai phải được thiết kế theo consistency, topology, giới hạn engine, miền lỗi và mục tiêu RPO/RTO cụ thể. Chỉ khi định kỳ **thực hiện restore drill và xác minh dữ liệu nghiệp vụ**, nhóm mới có bằng chứng rằng kế hoạch khôi phục thực sự hoạt động.
