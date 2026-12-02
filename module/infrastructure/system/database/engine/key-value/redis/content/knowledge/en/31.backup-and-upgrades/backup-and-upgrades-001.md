# Xác định RPO, RTO và phạm vi dữ liệu cần khôi phục trong Redis

## 1. Vì sao phải xác định trước khi thiết kế backup?

Redis là hệ thống dữ liệu khóa–giá trị có nhiều cấu trúc dữ liệu: `String`, `Hash`, `Set`, `Sorted Set` và `Streams`. Cùng một cụm Redis có thể chứa dữ liệu cache tái tạo được, phiên đăng nhập có TTL, khóa chống xử lý trùng, bộ đếm, bảng xếp hạng và hàng đợi sự kiện. **Không phải dữ liệu nào cũng cần được khôi phục theo cùng một cách.**

Khi Redis gặp sự cố, ba câu hỏi phải được trả lời bằng yêu cầu nghiệp vụ và bằng chứng kiểm thử:

1. **Mất bao nhiêu dữ liệu là chấp nhận được?** Đây là mục tiêu điểm khôi phục, hay **RPO**.
2. **Dịch vụ được phép gián đoạn bao lâu?** Đây là mục tiêu thời gian khôi phục, hay **RTO**.
3. **Chính xác cần khôi phục những gì?** Đây là **phạm vi dữ liệu khôi phục**, bao gồm dữ liệu, trạng thái liên quan, cấu hình và các phụ thuộc cần thiết để ứng dụng hoạt động đúng.

Một bản sao `dump.rdb` hoặc tập tệp AOF chỉ có giá trị vận hành khi xác định được nó khôi phục **được dữ liệu nào, đến thời điểm nào, trong bao lâu**. Điều này đặc biệt quan trọng khi thực hiện backup trước nâng cấp Redis, thay đổi cấu hình persistence, chuyển hạ tầng hoặc chuẩn bị phương án khôi phục sau thảm họa.

Sau bài này, người học có thể lập bảng phân loại dữ liệu Redis, đặt RPO/RTO cho từng kịch bản mất dữ liệu, xác định phạm vi khôi phục ở mức instance/cluster và xây dựng phép thử chứng minh mục tiêu có thể đạt.

## 2. RPO và RTO: định nghĩa, cách tính và cách diễn giải

### 2.1. Recovery Point Objective (RPO)

**RPO** là độ lùi thời gian tối đa của điểm dữ liệu có thể khôi phục so với thời điểm xảy ra sự cố mà nghiệp vụ chấp nhận. Ví dụ, RPO = 5 phút có nghĩa là giải pháp phải có khả năng đưa dữ liệu về một điểm phục hồi không cũ hơn 5 phút trước sự cố, theo đúng phạm vi đã cam kết.

Với một lần diễn tập, có thể đo:

`RPO quan sát = thời điểm xảy ra sự cố − thời điểm cuối cùng có bằng chứng khôi phục được`

Điểm khôi phục phải được xác nhận từ nội dung backup hoặc nhật ký giao dịch/đối soát của ứng dụng. Chỉ nhìn vào tên tệp hay thời điểm bắt đầu sao lưu là chưa đủ. **RPO không phải số lượng bản ghi bị mất**: có thể không có ghi mới trong khoảng đó, nhưng khả năng khôi phục của hệ thống vẫn chỉ đạt đến mốc dữ liệu cũ.

RPO = 0 là yêu cầu **không mất thay đổi đã được ứng dụng xác nhận thành công**. Đây là một cam kết rất mạnh, đòi hỏi xem xét toàn bộ đường ghi và cơ chế lưu bền. Không thể suy ra RPO = 0 chỉ từ việc bật AOF hoặc có replica Redis.

### 2.2. Recovery Time Objective (RTO)

**RTO** là thời gian gián đoạn tối đa được chấp nhận tính từ khi sự cố bắt đầu cho đến khi dịch vụ phục hồi ở **mức hoạt động đã định nghĩa và được kiểm chứng**.

`RTO quan sát = thời điểm dịch vụ đạt tiêu chí phục hồi − thời điểm bắt đầu sự cố`

Thời gian này thường bao gồm phát hiện sự cố, phân loại nguyên nhân, điều phối, chuẩn bị hạ tầng, lấy bản sao, khởi động Redis, nạp dữ liệu, kiểm tra tính đúng đắn, kết nối lại ứng dụng và đưa lưu lượng vào. Thời điểm tiến trình Redis báo `ready to accept connections` chưa chắc đã là thời điểm ứng dụng thực sự phục hồi: nếu khóa thiết yếu thiếu, Streams chưa xử lý được hoặc hệ thống gặp tải lớn do làm nóng cache, RTO nghiệp vụ chưa kết thúc.

### 2.3. Ví dụ tính bằng dòng thời gian

~~~text
09:00                  09:14                     09:33
  |                      |                         |
  |-- điểm backup ------>|-- Redis gặp sự cố ------>|-- nghiệp vụ phục hồi
  |<--- 14 phút -------->|<-------- 19 phút ------>|
       RPO quan sát               RTO quan sát
~~~

Giả sử backup lúc 09:00 là điểm dữ liệu mới nhất *thực sự có thể khôi phục*, Redis hỏng lúc 09:14 và ứng dụng hoạt động đạt chuẩn lúc 09:33. Khi đó, độ lùi điểm khôi phục là **14 phút**, thời gian phục hồi là **19 phút**. Hệ thống **không đạt** mục tiêu RPO ≤ 5 phút nhưng **đạt** mục tiêu RTO ≤ 30 phút.

Hai mục tiêu có thể độc lập: khôi phục rất nhanh từ một backup cũ vẫn không đạt RPO; khôi phục đủ dữ liệu nhưng mất hai giờ vẫn không đạt RTO 30 phút.

## 3. Phân loại dữ liệu Redis trước khi chốt mục tiêu

Trước tiên cần xác định Redis đang đóng vai trò **nguồn dữ liệu gốc** hay **bản sao dẫn xuất** từ hệ thống khác. Vai trò đó quyết định mất dữ liệu có thể được bù bằng tải lại, tính lại hoặc đối soát hay không.

| Nhóm dữ liệu | Ví dụ khóa và kiểu | Hậu quả nếu mất | Định hướng khôi phục |
|---|---|---|---|
| Cache tái tạo được | `product:123` dạng `String`, `catalog:*` dạng `Hash` | Cache miss, tăng tải DB gốc, độ trễ tăng | Thường ưu tiên RTO và tốc độ làm nóng cache; RPO của nội dung cache có thể không áp dụng nếu nguồn gốc còn nguyên |
| Session / trạng thái đăng nhập | `session:{id}` dạng `Hash` có TTL | Người dùng bị đăng xuất; nguy cơ phục hồi trạng thái phiên cũ | Xác định có cho phép cấp lại phiên hay không; kiểm tra chính sách vô hiệu hóa token và TTL |
| Idempotency / chống xử lý trùng | `idempotency:payment:{id}` dạng `String` có TTL | Giao dịch có thể bị thực thi lặp lại | Nếu liên quan tiền hoặc đơn hàng, phải có bằng chứng bền vững ở nguồn dữ liệu gốc; không dựa duy nhất vào bản sao Redis |
| Streams và consumer groups | `orders:events` kiểu `Stream` | Mất sự kiện, xử lý trùng hoặc bỏ sót công việc đang chờ | Xác định event ID, consumer group, trạng thái pending, cơ chế phát lại và nơi lưu sự kiện gốc |
| Trạng thái tạm thời / điều phối | `lock:job:123`, bộ đếm rate limit | Khóa treo hoặc hết hiệu lực; thay đổi hành vi giới hạn | Thường cần **hết hạn hoặc thiết lập lại có kiểm soát**, tránh phục hồi mù quáng khóa cũ |
| Dữ liệu tổng hợp | Bảng xếp hạng `Sorted Set`, tập `Set`, bộ đếm `String` | Sai kết quả hiển thị hoặc phân tích | Xem có tính lại được từ sự kiện hay database nguồn không; đặt hạn phục hồi theo tác động nghiệp vụ |

Đây là **định hướng**, không phải mức cam kết mặc định. Ví dụ, cache cho danh mục sản phẩm thường có thể tái tạo; nhưng Redis giữ số dư duy nhất của khách hàng sẽ cần chính sách nghiêm ngặt hơn rất nhiều và kiến trúc lưu bền/đối soát phù hợp.

### 3.1. Hồ sơ tối thiểu cho mỗi nhóm khóa

Tập hợp các trường sau trong bảng kiểm kê:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Chủ sở hữu và nghiệp vụ | Dịch vụ nào ghi/đọc khóa? Mất khóa gây tác động cho ai? |
| Namespace, kiểu dữ liệu | Pattern khóa, `String`/`Hash`/`Set`/`Sorted Set`/`Stream` và vị trí trong instance/cluster nào? |
| Nguồn chân lý | Redis là nguồn gốc, bản sao cache hay nơi lưu trạng thái tạm? Nếu tái tạo được thì dùng nguồn nào? |
| Vòng đời và TTL | Dữ liệu tồn tại bao lâu? Khi khôi phục có cần giữ thời điểm hết hạn cũ không? |
| Tính nhất quán | Khóa nào phải khôi phục cùng nhau? Có quan hệ với PostgreSQL, Kafka, object storage hay hệ thống khác? |
| Hậu quả mất / khôi phục sai | Mất giao dịch, xử lý trùng, đăng xuất, lỗi bảo mật, sai kết quả, tải tăng? |
| Kịch bản sự cố | Mất một process/node, mất AZ, mất vùng, xóa nhầm, dữ liệu lỗi, nâng cấp thất bại? |
| Mục tiêu và bằng chứng | RPO, RTO, tiêu chí chấp nhận, phép đo và người phê duyệt nghiệp vụ? |

Hãy ghi cả **khả năng chấp nhận mất dữ liệu** lẫn **khả năng chấp nhận dữ liệu cũ được đưa trở lại**. Ví dụ, khôi phục phiên đã bị người dùng đăng xuất trước sự cố có thể nguy hiểm hơn việc yêu cầu đăng nhập lại.

## 4. Phạm vi khôi phục gồm những gì?

### 4.1. Phạm vi dữ liệu theo nghiệp vụ

Cần mô tả rõ liệu phải khôi phục toàn bộ instance, một logical database, mọi shard của cluster, một nhóm namespace hay chỉ cần tái tạo dữ liệu từ nguồn khác.

Một bản backup Redis chứa dữ liệu theo cấu trúc của Redis; việc muốn khôi phục **chỉ một pattern khóa** không có nghĩa RDB có thao tác restore chọn lọc sẵn có và an toàn. Cách làm thường là khôi phục bản sao vào môi trường cách ly, kiểm tra dữ liệu rồi chuyển đúng những khóa cần thiết bằng quy trình đã kiểm thử, hoặc thiết kế phân tách instance/cluster từ đầu cho những nhóm có chính sách khôi phục khác nhau.

Đối với **Redis Cluster**, khóa được phân bố theo hash slot trên nhiều primary. Phải xác định tất cả primary/shard liên quan, backup tương ứng, ánh xạ slot và cách khởi dựng topology. Backup của một node không đại diện cho toàn cluster. Nếu backup các shard tại thời điểm khác nhau, khôi phục được từng shard chưa đồng nghĩa với một ảnh chụp giao dịch nhất quán của toàn hệ thống; ứng dụng cần cơ chế đối soát hoặc quy trình phối hợp điểm sao lưu.

Trong Redis đơn instance có nhiều logical database, cần ghi rõ database index. Redis Cluster chỉ hỗ trợ database 0, vì vậy không dùng chỉ số database để mô tả phân vùng dữ liệu trong Cluster.

### 4.2. Trạng thái liên quan đến dữ liệu

Với mỗi nhóm khóa, cần ghi rõ những yếu tố nào phải tồn tại hoặc được tái thiết sau khôi phục:

- **TTL và thời điểm hết hạn:** Redis lưu thông tin hết hạn theo mốc thời gian tuyệt đối. Khóa còn 10 phút TTL ở lúc backup có thể đã hết hạn khi restore sau 20 phút; không được mặc nhiên kỳ vọng thời lượng TTL bắt đầu lại từ đầu.
- **Streams:** ngoài entries và ID còn phải kiểm tra consumer groups, điểm đã giao và pending entries trong bản sao được khôi phục; thiết kế lại quy tắc retry/ack để tránh bỏ sót hoặc thực thi tác vụ hai lần.
- **Tính nhất quán giữa nhiều khóa:** ví dụ `cart:{id}` và `cart_items:{id}`, bộ đếm với bản ghi gốc, khóa idempotency với trạng thái thanh toán; khôi phục chỉ một phía có thể gây lệch dữ liệu.
- **Trạng thái mang ý nghĩa an toàn:** token đã bị thu hồi, danh sách chặn, khóa phân tán, quota; có trường hợp **không được** đưa trạng thái cũ trở lại.

Ngược lại, các kết nối client, subscription Pub/Sub đang mở và thông điệp Pub/Sub đã phát nhưng chưa được lưu riêng không được xem là dữ liệu có thể khôi phục từ RDB/AOF. Script được nạp tạm qua `EVAL`, trạng thái runtime của ứng dụng và bộ nhớ client cũng phải được tải hoặc tạo lại theo cơ chế riêng. Nếu dùng Redis Functions, cần kiểm tra chúng có được lưu và khôi phục đúng với phiên bản/cơ chế persistence được chọn hay không.

### 4.3. Phạm vi vận hành để ứng dụng thực sự hoạt động

Backup dữ liệu thường không đủ để dựng lại một triển khai Redis. Hồ sơ khôi phục còn cần:

- Phiên bản Redis tương thích với RDB/AOF, modules và kiểu dữ liệu đang dùng; với bài toán nâng cấp, **thử cả đường restore và phương án quay về bản trước** trên môi trường riêng.
- `redis.conf` hoặc cấu hình dịch vụ managed, thiết lập persistence, giới hạn bộ nhớ và `maxmemory-policy`, ACL/quyền truy cập, cấu hình TLS và cách lấy lại secrets/certificates qua hệ thống quản lý bí mật.
- Topology Sentinel/Cluster, replicas, hash slots, endpoint, DNS hoặc cấu hình kết nối Java client; thứ tự mở lưu lượng sau khi khôi phục.
- Vị trí backup, quyền truy xuất, phiên bản, checksum, chính sách lưu giữ, bản sao ngoài vùng sự cố và thủ tục giải mã nếu backup được mã hóa.
- Những phụ thuộc bên ngoài cần đồng bộ lại: database chính, message broker, object storage, dịch vụ xác thực và cơ chế tái tạo cache.

Lưu cả **runbook** khôi phục và người chịu trách nhiệm; nếu chỉ một nhân sự hoặc một credential dùng được khi sự cố xảy ra, RTO được ghi trên giấy có thể không thực hiện được.

## 5. Ghép RPO/RTO với kịch bản lỗi và công nghệ Redis

RPO/RTO phải được đặt theo **cặp (loại sự cố, nhóm dữ liệu)**. Một cấu hình có thể đủ cho lỗi một node nhưng không đủ cho xóa nhầm hoặc mất cả vùng.

| Tình huống | Cơ chế phù hợp | Điểm cần kiểm tra về RPO | Điểm cần đo về RTO |
|---|---|---|---|
| Redis process hoặc primary hỏng | Restart; Sentinel/Cluster tự bầu primary mới nếu đủ điều kiện | Redis replication là **bất đồng bộ**: một số write đã ACK có thể chưa đến replica; không mặc định RPO = 0 | Phát hiện, quorum, failover, cập nhật route, reconnect Java client, xác nhận ứng dụng phục hồi |
| Xóa nhầm bằng `DEL`/`FLUSHALL`, lỗi ứng dụng ghi sai | Backup từ **trước lỗi**, bản sao độc lập, replay có kiểm soát | Lệnh xóa cũng có thể được nhân bản sang replicas và ghi AOF; cần chọn điểm khôi phục sạch | Khoanh vùng lỗi, chọn mốc sạch, restore cách ly, trích xuất/đối soát dữ liệu đúng |
| Mất disk/host chứa Redis và backup cục bộ | Bản sao backup ngoài host hoặc ngoài vùng lỗi | Điểm backup gần nhất **đã chuyển và kiểm tra thành công** mới quyết định độ lùi | Cấp tài nguyên, tải backup, khôi phục, chạy xác nhận |
| Mất toàn AZ/vùng | DR ở vùng khác, dữ liệu và cấu hình sẵn sàng theo mục tiêu | Replication/backup phải thực sự nằm ngoài phạm vi sự cố; xét độ trễ truyền và sự nhất quán các shard | Kích hoạt vùng dự phòng, cấu hình mạng và secrets, chuyển traffic, kiểm tra phụ thuộc |
| Nâng cấp thất bại hoặc thay đổi schema/serialization | Backup và phương án rollback đã diễn tập | Backup trước upgrade bảo toàn mốc trước nâng cấp, **không** bảo toàn mặc định các write sau đó | Thời gian dừng/rollback và tương thích dữ liệu giữa các phiên bản |

### 5.1. RDB, AOF và replication tác động thế nào?

| Cơ chế | Giá trị với khôi phục | Giới hạn cần đưa vào RPO/RTO |
|---|---|---|
| **RDB snapshot** | Ảnh chụp dữ liệu tại một mốc; thường thuận tiện khi tải lại dataset lớn | Write sau điểm snapshot có thể mất; khoảng cách giữa **các snapshot thành công** và độ trễ đưa backup sang nơi an toàn quyết định mốc thật sự khôi phục được |
| **AOF** | Ghi lại các thao tác thay đổi dữ liệu để tái phát khi khởi động; có thể thu hẹp độ lùi phục hồi | `appendfsync everysec` thường giới hạn mất ghi ở mức khoảng một giây trong nhiều tình huống, **không phải SLA RPO ≤ 1 giây hay RPO = 0 tuyệt đối**; phụ thuộc thời điểm fsync, loại lỗi và sự toàn vẹn file |
| **RDB + AOF** | Phối hợp tốc độ tải snapshot với lịch sử thao tác và lựa chọn phương án phù hợp | Cần diễn tập với đúng cấu hình và version; thời gian nạp/replay AOF, kiểm tra file và độ lớn dataset có thể chi phối RTO |
| **Replica / Sentinel / Cluster** | Tăng tính sẵn sàng và tự động failover một số lỗi | Replica có thể trễ và sao chép cả thao tác xóa nhầm; **replication không thay thế backup** và không tự cung cấp điểm phục hồi lịch sử |

Khi dùng Redis 7 trở lên với AOF nhiều phần (base/incremental AOF cùng manifest), phải bảo toàn **bộ tệp nhất quán theo manifest**, tránh sao chép một tệp riêng lẻ khi hệ thống đang rewrite hoặc ghi. Với RDB, cần chắc chắn bản snapshot đã hoàn tất, kiểm tra trạng thái tạo snapshot, checksum/hash và thử nạp; chỉ nhìn thấy đường dẫn `dump.rdb` không chứng minh backup dùng được.

Một số phép quan sát an toàn trên instance thử nghiệm:

~~~bash
# Trạng thái persistence và lần snapshot/AOF gần đây.
redis-cli -h redis.internal -p 6379 INFO persistence
redis-cli -h redis.internal -p 6379 LASTSAVE

# Vai trò và tình trạng nhân bản; kết quả chỉ là một thời điểm quan sát.
redis-cli -h redis.internal -p 6379 INFO replication

# Nếu là Redis Cluster, khảo sát các node và phân bố slots.
redis-cli -h redis-node.internal -p 6379 CLUSTER NODES

# Sau restore, kiểm tra TTL và trạng thái consumer group mẫu.
redis-cli -h redis.internal -p 6379 PTTL session:example
redis-cli -h redis.internal -p 6379 XINFO GROUPS orders:events
~~~

Đọc các trường như `rdb_last_bgsave_status`, `aof_enabled`, `aof_last_write_status`, thời điểm `LASTSAVE` và trạng thái replica để phát hiện dấu hiệu rủi ro. Các lệnh này **không chứng minh** backup bên ngoài host đã hoàn tất, không đo được RPO của toàn cluster và không thay được thử restore. Cần kết hợp log, manifest, checksums và bài kiểm thử nghiệp vụ.

### 5.2. Độ lớn dữ liệu ảnh hưởng RTO

Một RTO khả thi phải được đo với kích thước dataset, số shard và tải gần sản xuất. Nạp RDB/AOF, khởi dựng indexes/cấu trúc dữ liệu, replay AOF, kiểm tra dữ liệu và làm nóng cache đều tốn thời gian. Dung lượng backup tăng hoặc phải tải qua mạng chậm có thể khiến thời gian phục hồi vượt dự toán.

Ví dụ phân rã **RTO mục tiêu 30 phút** cho khôi phục ở môi trường thử:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| Phát hiện, xác định phạm vi và quyết định restore | 4 phút |
| Cấp instance, chuẩn bị cấu hình và quyền | 5 phút |
| Tải, xác minh, giải mã và nạp backup | 12 phút |
| Kiểm tra dữ liệu, kết nối Java client và smoke test | 6 phút |
| Chuyển lưu lượng và dự phòng thời gian | 3 phút |
| **Tổng** | **30 phút** |

Đây là các con số **giả định để lập kế hoạch**, không phải tốc độ mặc định của Redis. Cần đo lại trong diễn tập; nếu p95 thời gian restore thực tế vượt ngân sách, phải thay thiết kế (replica nóng, backup gần vùng DR hơn, tăng băng thông, chia nhỏ dữ liệu, tối ưu thao tác phục hồi...) hoặc điều chỉnh mục tiêu với chủ nghiệp vụ.

## 6. Ví dụ thiết lập mục tiêu cho hệ thống đặt hàng

Giả sử một dịch vụ Java dùng PostgreSQL lưu đơn hàng và dùng Redis cho cache sản phẩm, phiên đăng nhập, khóa idempotency và `Stream` xử lý tác vụ. Ma trận sau **chỉ là ví dụ được đàm phán với nghiệp vụ**, không phải khuyến nghị cố định:

| Phạm vi | Tình huống | RPO mục tiêu | RTO mục tiêu | Cách đảm bảo / khôi phục |
|---|---|---:|---:|---|
| Cache `catalog:*` | Mất Redis node | Không áp dụng cho nội dung cache | 10 phút | Tạo Redis mới, cache miss đọc PostgreSQL; kiểm soát tải thác đổ |
| Session `session:*` | Mất dữ liệu Redis | Cho phép mất session; không phục hồi phiên đã thu hồi | 15 phút để chức năng đăng nhập bình thường | Người dùng đăng nhập lại; kiểm tra cơ chế vô hiệu hóa token |
| `idempotency:checkout:*` | Mất khóa / xóa nhầm | Không chấp nhận thanh toán trùng | 30 phút | Bảng giao dịch duy nhất trong PostgreSQL có unique constraint và logic idempotency; Redis là lớp tăng tốc |
| `orders:events` Stream | Mất node hoặc khôi phục từ backup | Không bỏ sót sự kiện nghiệp vụ đã xác nhận | 30 phút | Event/outbox bền vững ở database hoặc broker phù hợp; replay và dedupe theo ID |
| Bảng xếp hạng `ranking:*` | Mất vùng Redis | 60 phút | 2 giờ | Tái tính từ giao dịch/sự kiện lưu bền và kiểm tra thứ hạng |

Ở hai dòng idempotency và Streams, thay vì gắn một số RPO nhỏ cho riêng Redis, yêu cầu nghiệp vụ được phát biểu theo **bất biến**: không thanh toán trùng, không mất sự kiện đã xác nhận. Nếu thiết kế hiện tại chỉ có Redis giữ dữ liệu gốc và chỉ dùng replication bất đồng bộ/AOF thông thường, chưa có cơ sở cam kết những bất biến đó. Cần thay đổi luồng ghi, nguồn lưu bền hoặc cơ chế đối soát trước khi chấp nhận mục tiêu.

### 6.1. Ví dụ sự cố vùng: một backup tồn tại chưa đủ

Giả sử backup RDB được tạo mỗi 15 phút nhưng chỉ được chuyển sang vùng DR mỗi 30 phút. Vùng chính mất kết nối lúc **12:22**; bản ở vùng DR gần nhất đã kiểm tra được có điểm dữ liệu **12:00**. Dịch vụ được khôi phục và kiểm tra đạt lúc **12:58**.

- RPO quan sát tại vùng DR = 12:22 − 12:00 = **22 phút**.
- RTO quan sát = 12:58 − 12:22 = **36 phút**.
- Nếu cam kết RPO ≤ 15 phút và RTO ≤ 30 phút thì **cả hai đều không đạt**, mặc dù lịch snapshot cục bộ chạy mỗi 15 phút.

Nếu số liệu lấy từ tên file mà chưa từng restore, đây mới là *ước tính*. Để kết luận phải xác nhận backup sạch, nạp được và đối chiếu mốc cuối cùng của dữ liệu/transaction ID. Ví dụ này minh họa vì sao **lịch tạo backup**, **thời điểm backup đến vùng an toàn** và **điểm dữ liệu phục hồi được** là ba mốc cần ghi riêng.

## 7. Xây dựng phép thử và runbook phục hồi

### 7.1. Chốt tiêu chí thành công trước khi diễn tập

Một phép thử tốt cần có đầu vào kiểm soát được. Trước khi chụp backup, ghi lại tập khóa mẫu với đủ kiểu dữ liệu, TTL, Stream IDs, consumer groups và các ID giao dịch tại hệ thống nguồn. Chọn một số write làm mốc sau snapshot. Với Cluster, ghi manifest gồm shard/primary, phiên bản, mốc backup, vị trí lưu và checksum của từng phần. Đồng bộ đồng hồ của các máy và định nghĩa nguồn thời gian chuẩn để phép tính RPO/RTO có thể kiểm tra lại.

Định nghĩa **tiêu chí phục hồi nghiệp vụ**: API đọc/ghi đúng, khách hàng có thể đăng nhập hoặc được cấp lại session hợp lệ, không phát sinh duplicate payment, Stream có thể tiếp tục xử lý với cơ chế retry/dedupe, TTL và chính sách bảo mật đúng, tỉ lệ lỗi và độ trễ trong giới hạn. Sẵn sàng TCP hoặc chỉ thành công lệnh `PING` là chưa đủ.

### 7.2. Runbook mẫu

1. **Phát hiện và ghi mốc sự cố:** lưu thời gian bắt đầu, triệu chứng, nhóm dữ liệu bị ảnh hưởng, tuyến lưu lượng và người quyết định khôi phục.
2. **Khoanh vùng nguyên nhân:** nếu là xóa nhầm/ghi sai, dừng nguồn tiếp tục phát tán lỗi; không khôi phục mù quáng lên môi trường đang nhận write.
3. **Chọn phương án và điểm phục hồi:** failover/restart, rebuild từ nguồn gốc hay restore backup; xác minh backup nằm ngoài phạm vi sự cố, timestamp, checksum, retention và quyền truy cập.
4. **Chuẩn bị môi trường cô lập:** dựng Redis đúng phiên bản/cấu hình/modules, bí mật truy cập và topology phù hợp; thử tải RDB/AOF theo cách đã diễn tập, giữ khả năng quay lại nếu cần.
5. **Đối soát nội dung:** kiểm tra số khóa và mẫu khóa theo từng namespace, cấu trúc dữ liệu, TTL, Stream ID/consumer groups/pending, độ nhất quán với database và danh sách khóa an toàn không được hồi sinh.
6. **Đưa ứng dụng hoạt động:** khởi tạo Java client, kiểm tra retry và connection pool, chạy smoke test, làm nóng cache có giới hạn, chuyển dần traffic và quan sát lỗi, latency, replication lag.
7. **Chốt mốc và ghi bằng chứng:** thời điểm cuối cùng dữ liệu khôi phục được, thời điểm ứng dụng đạt tiêu chí, RPO/RTO thực đo, chênh lệch so với mục tiêu và vấn đề cần khắc phục.

Không chạy thử khôi phục trên môi trường production để đánh giá quy trình. Dùng bản sao cách ly và dữ liệu được xử lý theo chính sách bảo mật; nếu phải diễn tập chuyển hướng thật, cần một kế hoạch vận hành riêng đã được phê duyệt.

### 7.3. Biểu mẫu mục tiêu và bằng chứng

~~~yaml
# Ví dụ tài liệu chính sách cho một nhóm dữ liệu (không phải redis.conf)
workload: checkout
owner: ordering-team
redis_role: derived-state
key_patterns:
  - "idempotency:checkout:*"
authoritative_source: postgresql-orders
recovery_scope:
  - redis-key-namespace
  - database-transaction-records
  - application-idempotency-logic
incident: regional-outage
rpo_target_seconds: 300
rto_target_seconds: 1800
acceptance:
  - "Không xử lý trùng thanh toán khi replay"
  - "API checkout hoạt động và độ trễ đạt ngưỡng"
evidence:
  - "backup manifest, mốc cuối phục hồi được, checksum"
  - "restore log và thời điểm hoàn tất smoke test"
  - "đối soát transaction ID giữa ứng dụng và database"
~~~

Trong ví dụ này, `rpo_target_seconds: 300` là mục tiêu phải kiểm tra; **không** có nghĩa bản backup Redis tự bảo đảm 5 phút. Tiêu chí “không xử lý trùng thanh toán” phải được chứng minh bởi hệ thống giao dịch và logic ứng dụng, ngay cả khi Redis mất toàn bộ khóa idempotency.

### 7.4. Báo cáo sau diễn tập

| Chỉ số cần ghi | Minh chứng |
|---|---|
| Sự cố giả lập và phạm vi ảnh hưởng | Incident ID, thời điểm lỗi, danh sách namespace/shard |
| Điểm dữ liệu mới nhất khôi phục được | Marker write/transaction ID, timestamp đã đối soát; không dựa riêng vào mtime của file |
| RPO thực đo | Chênh lệch giữa mốc lỗi và điểm dữ liệu phục hồi được, so với mục tiêu từng nhóm |
| RTO thực đo | Chênh lệch giữa mốc lỗi và thời điểm đạt smoke test + lưu lượng/độ trễ yêu cầu |
| Trạng thái TTL, Streams, dữ liệu chéo hệ thống | Kết quả kiểm tra có thể tái lập, lỗi phát hiện và cách xử lý |
| Độ tin cậy backup và khôi phục | Manifest, checksums, version, khả năng giải mã và nhật ký tải thành công |
| Kết quả | Đạt/không đạt, nguyên nhân, hành động sửa và ngày diễn tập lại |

Đo thử ở nhiều kịch bản phù hợp: mất một node, mất dữ liệu trên host, xóa nhầm, mất vùng và rollback sau nâng cấp. Các kịch bản này có thể yêu cầu **điểm phục hồi và quy trình khác nhau** nên phải có kết quả riêng.

## 8. Sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Có replica là không mất dữ liệu” | Replication Redis bất đồng bộ; write gần thời điểm lỗi có thể chưa được replica nhận và xóa nhầm có thể lan sang replica |
| “AOF everysec bảo đảm RPO = 1 giây” | Đây là chế độ fsync, không phải bảo đảm tuyệt đối dưới mọi lỗi; phải đo và có biện pháp bổ sung khi nghiệp vụ yêu cầu mạnh hơn |
| “Backup 15 phút một lần là RPO 15 phút” | Phải tính **backup thành công và dùng được**, thời điểm chuyển an toàn, replica lag (nếu lấy backup từ replica) và khả năng nạp |
| “PING thành công nghĩa là đạt RTO” | RTO chỉ dừng khi dịch vụ và dữ liệu quan trọng đạt điều kiện sử dụng thực tế |
| “Khôi phục toàn bộ Redis là phương án an toàn nhất” | Có thể hồi sinh token đã thu hồi, khóa cũ hoặc ghi đè dữ liệu mới; phạm vi phải được lựa chọn theo tính đúng đắn của nghiệp vụ |
| “Khôi phục một shard là đủ cho Cluster” | Dữ liệu phân bố trên các primary; cần manifest đầy đủ, topology và kiểm tra nhất quán liên shard |
| “Backup trước upgrade bảo đảm rollback được” | Phải kiểm tra tương thích version/format, modules, các write sau nâng cấp và đường phục hồi trong môi trường thử |

## 9. Bài tập áp dụng

Một hệ thống có Redis Cluster gồm 3 primary, 3 replicas. Trong Redis có `cache:product:*` (dẫn xuất từ PostgreSQL), `session:*` (TTL 30 phút), `idempotency:order:*` (TTL 24 giờ) và `orders:events` (Redis Streams). RDB được tạo 20 phút/lần và chuyển sang vùng khác 40 phút/lần; AOF bật `appendfsync everysec`. Lúc 16:30 vùng chính mất hoàn toàn, điểm backup ngoài vùng gần nhất có thể nạp chứa dữ liệu đến 16:00; hệ thống mới phục vụ được đơn hàng lúc 17:15.

Hãy xác định:

1. RPO và RTO **quan sát được trong tình huống mất vùng** là bao nhiêu? Có thể dùng AOF hoặc replicas đang nằm trong vùng đã mất để tự tuyên bố RPO một giây không?
2. Những namespace nào có thể tải lại từ nguồn khác? Với `idempotency:order:*`, cần cơ chế gì để không tạo đơn hàng trùng?
3. Cần lấy backup của những primary nào? Các kiểm tra nào cần thực hiện để khẳng định dữ liệu Stream có thể tiếp tục xử lý đúng?
4. Nếu đặt RPO ≤ 10 phút và RTO ≤ 30 phút cho kịch bản mất vùng thì thiết kế và quy trình hiện tại cần thay đổi ở đâu?

**Gợi ý kiểm tra:** RPO quan sát là **30 phút** (16:30 − 16:00); RTO quan sát là **45 phút** (17:15 − 16:30). Cả hai không đạt hai mục tiêu mới. Tính toán trên giả định điểm 16:00 đã được xác minh khôi phục được; với sự cố mất vùng, dữ liệu chỉ nằm ở vùng chính không đáp ứng yêu cầu DR. Cần đánh giá nguồn giao dịch bền vững, bản sao ngoài vùng, độ trễ sao lưu, backup đủ shard, cơ chế replay/dedupe và diễn tập restore thực tế.

## 10. Ghi nhớ để vận dụng

- **RPO** đặt giới hạn độ lùi của điểm dữ liệu phục hồi; **RTO** đặt giới hạn thời gian gián đoạn đến khi nghiệp vụ sử dụng được.
- Định nghĩa yêu cầu theo **nhóm dữ liệu và tình huống lỗi**; trước đó phải biết Redis là nguồn chân lý hay bản sao có thể tái tạo.
- Phạm vi khôi phục bao gồm khóa/kiểu/TTL, Streams và trạng thái liên quan, toàn bộ shard cần thiết, cấu hình, quyền truy cập, version và những phụ thuộc ứng dụng.
- **Failover, replication, RDB, AOF và backup độc lập giải quyết các phần khác nhau của bài toán.** Chỉ một thử nghiệm phục hồi có đối soát nghiệp vụ mới chứng minh được cam kết.
- Mọi mục tiêu phải đi kèm bằng chứng: mốc dữ liệu khôi phục, thời gian hoàn thành smoke test, checksums/manifest, lỗi phát hiện và kết quả đạt hay không đạt.
