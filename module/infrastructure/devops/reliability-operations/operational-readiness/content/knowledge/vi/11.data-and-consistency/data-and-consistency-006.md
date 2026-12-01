# Đánh giá tác động của sao chép và độ trễ giữa các bản sao

Nhiều dịch vụ production duy trì nhiều bản sao dữ liệu để tăng khả năng chịu lỗi, mở rộng năng lực đọc hoặc đưa dữ liệu đến gần người dùng. Các bản sao có thể nằm trên node khác, vùng khác, trung tâm dữ liệu khác hoặc một nền tảng lưu trữ riêng. Tuy nhiên, việc có nhiều bản sao không có nghĩa mọi bản sao luôn chứa cùng một trạng thái tại cùng một thời điểm. Khi dữ liệu được sao chép bất đồng bộ, bản sao nhận và áp dụng thay đổi sau bản chính một khoảng thời gian. Khoảng chậm đó được gọi là **replication lag**.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần đánh giá độ trễ sao chép và tác động của nó đến hành trình người dùng, tính đúng đắn của dữ liệu, SLI/SLO, khả năng failover và quy trình khôi phục. Một replica lag vài giây có thể chấp nhận được đối với báo cáo tổng hợp, nhưng có thể gây lỗi nghiệp vụ nếu người dùng vừa tạo đơn rồi đọc trạng thái từ replica chưa nhận thay đổi. Khi failover, một replica tụt lại phía sau còn có thể làm mất các giao dịch đã được primary xác nhận nếu hệ thống không có cơ chế bảo đảm phù hợp.

## Sao chép dữ liệu hoạt động như thế nào?

Replication là quá trình truyền thay đổi từ một node hoặc nguồn dữ liệu sang một hay nhiều bản sao. Tùy công nghệ, thay đổi có thể được truyền dưới dạng log giao dịch, log thay đổi dữ liệu, event, message, block hoặc object update.

Một mô hình primary-replica đơn giản:

~~~text
                    Write requests
                         |
                         v
                    +---------+
                    | Primary |
                    +---------+
                         |
             change log / replication stream
                  /              \
                 v                v
           +-----------+    +-----------+
           | Replica A |    | Replica B |
           +-----------+    +-----------+
                 |                |
             Read traffic     Read traffic
~~~

Primary nhận ghi và phát thay đổi đến các replica. Mỗi replica tiếp nhận, xác minh và áp dụng thay đổi theo cơ chế riêng. Trong lúc truyền hoặc áp dụng chưa hoàn tất, replica có thể trả về dữ liệu cũ hơn primary.

Các mô hình thường gặp:

- **Primary-replica:** một node nhận ghi, các replica phục vụ đọc hoặc dự phòng.
- **Synchronous replication:** primary chỉ xác nhận commit sau khi một hoặc nhiều replica đáp ứng điều kiện xác nhận đã cấu hình.
- **Asynchronous replication:** primary xác nhận ghi trước khi replica hoàn tất nhận hoặc áp dụng thay đổi.
- **Semi-synchronous hoặc quorum-based:** yêu cầu một mức xác nhận từ một số replica, nhưng không nhất thiết mọi replica đều phải hoàn tất.
- **Multi-primary/multi-writer:** nhiều node có thể nhận ghi; hệ thống phải xử lý xung đột, thứ tự và hội tụ.
- **Cascading replication:** một replica tiếp tục truyền thay đổi đến replica khác, tạo thêm tầng trễ và điểm cần giám sát.
- **Event/log replication:** thay đổi được phát thành event hoặc log record để consumer cập nhật hệ thống đích.

Không có mô hình nào tự động phù hợp với mọi workload. Lựa chọn phụ thuộc vào yêu cầu độ trễ ghi, tính nhất quán, khả năng chịu lỗi, khoảng cách địa lý, chi phí và cách ứng dụng đọc dữ liệu.

## Phân biệt synchronous và asynchronous replication

### Sao chép đồng bộ

Với synchronous replication, thao tác ghi phải chờ một hoặc nhiều replica đáp ứng điều kiện xác nhận trước khi primary trả lời commit thành công. Tùy hệ thống, replica có thể xác nhận đã nhận log bền vững hoặc đã áp dụng thay đổi; hai mức này không giống nhau.

Ưu điểm:

- Giảm nguy cơ mất dữ liệu đã được xác nhận khi failover, nếu cơ chế xác nhận và promotion tuân thủ đúng cấu hình.
- Có thể cung cấp mức nhất quán mạnh hơn cho các thao tác đọc từ replica đã xác nhận.
- Hữu ích với dữ liệu hoặc giao dịch có yêu cầu cao về độ bền.

Đánh đổi:

- Thời gian ghi phụ thuộc vào độ trễ mạng và tốc độ phản hồi của replica được yêu cầu xác nhận.
- Replica hoặc đường mạng chậm có thể làm tăng latency ghi hoặc khiến commit bị chặn.
- Nếu quorum không đạt, hệ thống có thể giảm khả năng ghi hoặc ngừng ghi để giữ bảo đảm dữ liệu.
- Sao chép đồng bộ qua khoảng cách địa lý lớn có thể ảnh hưởng đáng kể đến SLO latency.

### Sao chép bất đồng bộ

Với asynchronous replication, primary có thể xác nhận ghi sau khi commit tại chính nó mà không cần chờ replica áp dụng thay đổi. Replica cập nhật sau đó theo tốc độ truyền và xử lý.

Ưu điểm:

- Độ trễ ghi thường thấp hơn vì không phải chờ replica ở xa.
- Dịch vụ có thể tiếp tục nhận ghi khi một replica chậm hoặc tạm thời mất kết nối, tùy kiến trúc.
- Phù hợp với read scaling, báo cáo, dữ liệu có thể chấp nhận độ cũ trong giới hạn và một số kịch bản khôi phục địa lý.

Đánh đổi:

- Replica có thể trả dữ liệu cũ.
- Khi primary gặp sự cố, replica được promote có thể chưa có các commit gần nhất.
- Lag kéo dài có thể làm sai lệch báo cáo, trạng thái và quyết định nghiệp vụ.
- Cần cơ chế theo dõi, định tuyến đọc và xử lý read-after-write phù hợp.

### So sánh nhanh

| Khía cạnh | Synchronous | Asynchronous |
|---|---|---|
| Thời điểm xác nhận ghi | Chờ điều kiện xác nhận từ replica/quorum | Có thể xác nhận trước khi replica áp dụng |
| Write latency | Có thể cao hơn, phụ thuộc replica và mạng | Thường thấp hơn |
| Độ mới của replica | Có thể gần đồng bộ theo mức xác nhận đã chọn | Có thể trễ; cần đo và đặt giới hạn |
| Khả năng ghi khi replica lỗi | Có thể bị ảnh hưởng nếu replica đó thuộc quorum bắt buộc | Thường linh hoạt hơn, tùy cấu hình |
| Rủi ro mất dữ liệu khi failover | Thấp hơn nếu promotion tuân thủ durability guarantee | Có thể mất các thay đổi chưa được sao chép |
| Use case phù hợp | Giao dịch cần bảo đảm dữ liệu cao và chấp nhận write latency | Read scaling, báo cáo, cache, DR hoặc luồng chấp nhận bounded staleness |

Tên gọi synchronous/asynchronous chưa đủ để kết luận mức bảo đảm. Cần đọc đúng tài liệu của công nghệ: xác nhận ở mức nhận log, flush log, commit hay apply; cần bao nhiêu replica; điều gì xảy ra khi timeout; và node nào đủ điều kiện được promote.

## Replication lag là gì và đo như thế nào?

Replication lag là độ chậm giữa thời điểm thay đổi được ghi nhận tại nguồn và thời điểm thay đổi đó có thể được quan sát hoặc sử dụng an toàn ở bản sao. Một hệ thống có thể có nhiều loại lag khác nhau.

| Loại lag | Ý nghĩa | Ví dụ đo |
|---|---|---|
| Transport/receive lag | Thay đổi chưa được truyền hoặc nhận hết ở replica | Log position/offset chưa nhận, bytes còn đang truyền |
| Apply/replay lag | Replica đã nhận thay đổi nhưng chưa áp dụng xong | Log đã nhận so với log đã replay; số transaction đang chờ |
| Commit/ack lag | Thời gian chờ điều kiện xác nhận từ replica | Thời gian commit ghi nhận ở primary |
| Time lag | Ước lượng độ chênh thời gian của dữ liệu | Thời điểm commit tại nguồn so với thời điểm có thể đọc ở replica |
| Offset/position lag | Chênh lệch vị trí log hoặc sequence | Primary LSN trừ replica replay LSN; producer offset trừ consumer offset |
| Data freshness lag | Tuổi của dữ liệu mới nhất có thể đọc tại hệ thống đích | Tuổi timestamp của record/event mới nhất |

Không nên dùng một con số lag duy nhất nếu kiến trúc có nhiều tầng. Một replica có thể nhận log gần kịp primary nhưng apply chậm; một event consumer có thể đọc message nhanh nhưng xử lý và ghi vào database đích chậm. Cần đo đúng điểm mà dữ liệu trở nên sẵn sàng cho truy vấn hoặc hành trình nghiệp vụ.

### Đo lag theo thời gian

Nếu mỗi thay đổi có timestamp nguồn và đích, có thể ước lượng:

~~~text
Replication time lag =
  thời điểm thay đổi có thể đọc ở replica
  - thời điểm thay đổi được commit tại nguồn
~~~

Phép đo này phụ thuộc đồng hồ giữa các hệ thống. Nếu clock skew hoặc đồng bộ thời gian không tốt, số liệu có thể âm hoặc phóng đại. Dùng đồng hồ đồng bộ, ghi nhận độ sai lệch và ưu tiên timestamp do một nguồn tin cậy tạo ra.

### Đo lag theo log position hoặc offset

Với hệ thống dựa trên log, có thể theo dõi khoảng cách giữa vị trí mới nhất ở nguồn và vị trí replica đã nhận hoặc áp dụng. Ví dụ, trong database có write-ahead log (WAL), cần phân biệt vị trí WAL được gửi, nhận, flush và replay. Trong hệ thống streaming, consumer lag thường là chênh lệch offset giữa log mới nhất và offset đã commit hoặc xử lý.

Offset lag không trực tiếp bằng số giây. Nếu producer phát 100 message/giây, chênh 1.000 offset tương đương khoảng 10 giây theo tốc độ đó; khi tốc độ producer thay đổi, cách quy đổi thay đổi. Nên theo dõi cả offset lag, tốc độ xử lý và tuổi message lâu nhất.

### Đo freshness từ góc nhìn người dùng

Một phép đo gần với trải nghiệm là ghi nhận thời điểm một thay đổi nghiệp vụ được xác nhận tại nguồn và thời điểm người dùng có thể đọc đúng thay đổi đó từ đường đọc thực tế. Ví dụ:

- Người dùng cập nhật địa chỉ, sau bao lâu trang hồ sơ hiển thị địa chỉ mới?
- Đơn hàng được tạo, sau bao lâu trang tra cứu trạng thái nhìn thấy đơn?
- Một giao dịch được ghi nhận, sau bao lâu báo cáo và hệ thống đối soát phản ánh giao dịch?

Đây là chỉ số freshness/read-after-write latency. Nó thường hữu ích hơn một metric nội bộ nếu replica lag có thể thay đổi theo route, cache hoặc tầng đồng bộ dữ liệu.

## Nguyên nhân khiến replica tụt lại phía sau

Lag thường hình thành khi tốc độ tạo thay đổi lớn hơn tốc độ truyền hoặc áp dụng thay đổi. Một số nguyên nhân phổ biến:

- **Write volume tăng đột biến:** giao dịch hoặc batch tạo nhiều log hơn khả năng truyền và apply.
- **Mạng chậm hoặc mất gói:** đường truyền giữa primary và replica bị congestion, packet loss hoặc giới hạn bandwidth.
- **Replica thiếu tài nguyên:** CPU, memory, disk I/O hoặc network của replica không đủ để theo kịp.
- **Transaction dài:** transaction lớn hoặc kéo dài có thể làm chậm quá trình replay hoặc giữ tài nguyên.
- **Hot partition/hot key:** một phần dữ liệu nhận quá nhiều cập nhật, khiến một worker hoặc shard trở thành nút thắt.
- **Lock contention:** replica hoặc consumer phải chờ lock, index hoặc tài nguyên dùng chung.
- **DDL hoặc maintenance:** thay đổi schema, vacuum, index rebuild, backup hoặc tác vụ bảo trì làm giảm tốc độ apply.
- **Batch cạnh tranh:** báo cáo, export, backup hoặc truy vấn nặng cạnh tranh I/O với replication.
- **Consumer xử lý chậm:** event handler gọi dependency chậm, retry quá nhiều hoặc ghi database đích không kịp.
- **Cấu hình replication không phù hợp:** số worker, parallel apply, batch size hoặc giới hạn bandwidth quá thấp.
- **Replica bị gián đoạn:** restart, failover mạng, disk full hoặc lỗi storage làm quá trình đồng bộ dừng.

Không phải mọi spike lag đều có cùng nguyên nhân. Cần so sánh tốc độ tạo log ở primary, tốc độ nhận ở replica và tốc độ apply. Nếu receive lag tăng, nghiêng về network/transport; nếu receive theo kịp nhưng replay lag tăng, tập trung vào tài nguyên và khả năng apply.

## Tác động của replication lag đến dữ liệu và người dùng

### Stale reads và read-after-write

Người dùng vừa cập nhật dữ liệu nhưng lần đọc tiếp theo được định tuyến đến replica chưa nhận thay đổi. Họ có thể nhìn thấy trạng thái cũ và tưởng rằng thao tác thất bại.

Ví dụ, người dùng tạo đơn hàng, API trả về thành công, nhưng trang danh sách đơn đọc từ replica chậm vài giây nên chưa hiển thị đơn mới. Nếu người dùng bấm tạo lại, hệ thống có thể tạo đơn trùng nếu không có idempotency.

Các cách xử lý:

- Đọc từ primary sau thao tác ghi quan trọng.
- Duy trì session affinity hoặc session consistency để các lần đọc sau ghi đi đến node đã thấy thay đổi.
- Trả về version, commit token hoặc log position để client/ứng dụng chờ replica bắt kịp trước khi đọc.
- Dùng bounded staleness: chỉ đọc replica khi lag dưới ngưỡng đã định.
- Hiển thị trạng thái “đang đồng bộ” hoặc chấp nhận độ trễ rõ ràng với người dùng nếu nghiệp vụ cho phép.

### Non-monotonic reads

Người dùng có thể đọc dữ liệu mới ở replica A, sau đó request tiếp theo được định tuyến đến replica B đang tụt lại và nhìn thấy dữ liệu cũ hơn. Trải nghiệm này gọi là non-monotonic read.

Có thể hạn chế bằng session stickiness, định tuyến đọc theo token/version, chọn replica có vị trí log đủ mới hoặc gửi các thao tác nhạy cảm về primary. Cần cân nhắc khi load balancer phân phối request giữa nhiều replica có lag khác nhau.

### Sai lệch thứ tự và quan hệ giữa các bản ghi

Một số luồng cần nhiều thay đổi được nhìn thấy theo đúng thứ tự. Nếu hệ thống đích áp dụng event không đúng thứ tự hoặc các replica hội tụ không đồng đều, ứng dụng có thể thấy trạng thái trung gian không hợp lệ.

Ví dụ, sự kiện `OrderCreated` phải được áp dụng trước `PaymentConfirmed`. Nếu consumer xử lý song song mà không bảo đảm thứ tự theo order ID, trạng thái thanh toán có thể đến trước bản ghi đơn hàng. Cần xác định thứ tự ở phạm vi nào được bảo đảm: toàn hệ thống, partition, aggregate hay key.

### Báo cáo và quyết định nghiệp vụ dựa trên dữ liệu cũ

Báo cáo doanh thu, tồn kho, hạn mức hoặc dashboard vận hành có thể phản ánh dữ liệu trễ. Điều này có thể chấp nhận nếu người dùng biết độ mới dữ liệu, nhưng không phù hợp nếu báo cáo được dùng để đưa ra quyết định tức thời.

Với mỗi luồng, cần xác định freshness objective riêng, ví dụ 95% sự kiện xuất hiện ở dashboard trong vòng 60 giây. Không nên dùng một ngưỡng lag cho tất cả dữ liệu chỉ vì chúng nằm trong cùng một pipeline.

### Failover và nguy cơ mất dữ liệu

Với asynchronous replication, primary có thể xác nhận một giao dịch trước khi replica dự phòng nhận hoặc áp dụng giao dịch đó. Nếu primary mất hoàn toàn và replica chưa đồng bộ được promote, các commit cuối có thể không có ở node mới.

Điều này ảnh hưởng trực tiếp đến Recovery Point Objective (RPO). RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được diễn đạt bằng thời gian hoặc phạm vi giao dịch. Nếu replica lag vượt RPO tại thời điểm failover, phương án promotion có thể không đáp ứng mục tiêu khôi phục.

Failover cũng cần tránh split-brain: hai node cùng nghĩ mình là primary và nhận ghi độc lập. Cần fencing, quorum, lease hoặc cơ chế điều phối để bảo đảm chỉ một primary hợp lệ. Sau khi chuyển vai trò, phải ngăn node cũ quay lại ghi cho đến khi được đồng bộ và tái gia nhập an toàn.

### Tác động đến các mục tiêu chất lượng

| Mục tiêu | Tác động có thể xảy ra |
|---|---|
| Availability | Replica lag hoặc lỗi replication có thể làm giảm số node đủ điều kiện phục vụ; failover có thể kéo dài |
| Latency | Đọc từ replica chậm, chờ consistency token hoặc đọc lại primary có thể tăng latency |
| Throughput | Apply backlog, retry, đồng bộ hoặc giới hạn ghi có thể giảm throughput |
| Correctness | Stale read, mất cập nhật sau failover, sai thứ tự event hoặc xung đột multi-writer |
| Freshness | Dashboard, search index, cache hoặc hệ thống báo cáo phản ánh dữ liệu cũ |
| Durability/RPO | Promote replica tụt lại có thể làm mất các thay đổi chưa được sao chép |

Replication lag cần được xem như một tín hiệu chất lượng dịch vụ, không chỉ là metric nội bộ của database.

## Đặt mục tiêu consistency và freshness theo từng luồng

Không phải mọi luồng đều cần dữ liệu nhất quán mạnh ngay lập tức. Nhóm cần xác định mức bảo đảm dựa trên tác động nghiệp vụ.

| Luồng | Yêu cầu thường gặp | Cách định tuyến/kiểm soát gợi ý |
|---|---|---|
| Xác nhận thanh toán | Không được báo trạng thái sai hoặc xử lý trùng | Đọc từ nguồn có bảo đảm mới nhất; dùng transaction/idempotency và đối soát |
| Tạo đơn rồi xem ngay | Read-after-write trong cùng phiên | Primary read hoặc session consistency token |
| Tra cứu danh mục | Có thể chấp nhận dữ liệu cũ trong khoảng ngắn | Replica read nếu lag dưới ngưỡng |
| Dashboard phân tích | Chấp nhận eventual consistency có freshness objective | Theo dõi event age và hiển thị thời điểm cập nhật |
| Tìm kiếm sản phẩm | Có thể chấp nhận index cập nhật chậm, tùy nghiệp vụ | Theo dõi indexing lag và cơ chế reindex |
| Đồng bộ giữa vùng DR | Cần lag nằm trong RPO đã phê duyệt | Giám sát lag, cảnh báo và quy trình promotion |

Các bảo đảm consistency thường được thảo luận:

- **Strong consistency:** sau khi ghi thành công, các lần đọc theo hợp đồng đều thấy giá trị mới nhất theo thứ tự được bảo đảm.
- **Eventual consistency:** nếu không có cập nhật mới và quá trình truyền tiếp tục hoạt động, các bản sao cuối cùng sẽ hội tụ.
- **Read-your-writes:** một client nhìn thấy các thay đổi mà chính nó đã ghi.
- **Monotonic reads:** một client không nhìn thấy dữ liệu lùi về phiên bản cũ hơn sau khi đã đọc phiên bản mới.
- **Bounded staleness:** dữ liệu có thể cũ nhưng độ cũ được giới hạn theo thời gian hoặc số phiên bản.

Các thuộc tính này cần được mô tả ở mức API/hành trình, không chỉ ở tài liệu database. Một API có thể dùng primary cho ghi, replica cho đọc và cache phía trước; khi đó consistency thực tế phụ thuộc cả ba tầng.

## Thiết kế định tuyến đọc và xử lý lag

Khi có nhiều replica, ứng dụng hoặc proxy cần quyết định request đọc được gửi đến node nào. Một số chiến lược:

### Đọc từ primary cho thao tác nhạy cảm

Đọc từ primary bảo đảm nhìn thấy các thay đổi đã commit tại primary, trong phạm vi consistency của chính primary. Cách này phù hợp với thao tác cần read-after-write hoặc quyết định dựa trên trạng thái mới nhất. Đổi lại, primary chịu thêm tải đọc và có thể trở thành bottleneck.

### Đọc từ replica có điều kiện

Chỉ chọn replica khi lag thấp hơn ngưỡng hoặc replica đã áp dụng đến một log position/token cụ thể. Nếu không có replica đáp ứng, hệ thống có thể đọc primary, chờ trong giới hạn hoặc trả lỗi có ý nghĩa.

### Session consistency

Sau khi ghi, ứng dụng giữ thông tin về version, commit sequence hoặc session token. Lần đọc tiếp theo phải đi đến replica đã đạt ít nhất version đó, hoặc chuyển về primary nếu chưa có replica đáp ứng.

### Bounded staleness và degraded mode

Với luồng chấp nhận dữ liệu cũ, nhóm đặt ngưỡng freshness tối đa. Khi lag vượt ngưỡng, có thể:

- Chuyển đọc về primary nếu còn capacity.
- Tạm dừng một số truy vấn báo cáo hoặc tìm kiếm.
- Hiển thị thời điểm dữ liệu được cập nhật gần nhất.
- Trả trạng thái tạm thời không khả dụng thay vì trả dữ liệu quá cũ cho nghiệp vụ quan trọng.
- Giảm tốc độ ghi hoặc điều chỉnh batch để replica bắt kịp.

Fallback về primary phải được capacity planning. Nếu tất cả replica đồng thời bị lag và mọi request đọc chuyển về primary, primary có thể quá tải đúng lúc đang gặp vấn đề replication. Cần giới hạn, ưu tiên luồng critical và kiểm thử kịch bản này.

## Theo dõi replication lag trong production

Một dashboard hữu ích cần phân biệt lag ở từng giai đoạn và gắn nó với tác động người dùng.

Các chỉ số nên theo dõi:

- Replication lag theo thời gian ở từng replica và từng vùng.
- Log/LSN/offset position tại primary, vị trí đã nhận, flush và apply/replay tại replica.
- Bytes hoặc events đang chờ truyền và đang chờ áp dụng.
- Tốc độ tạo log/event so với tốc độ truyền và tốc độ apply.
- Tuổi của transaction/event/message lâu nhất chưa được áp dụng.
- Replica health, connection state, replication slot và lỗi đồng bộ.
- CPU, memory, disk I/O, network throughput, queue depth của primary và replica.
- Read traffic theo replica, tỷ lệ stale read và số lần fallback về primary.
- Freshness latency của các hành trình nghiệp vụ quan trọng.
- Thời gian replica đạt trạng thái đủ điều kiện failover và RPO ước tính.

Không nên chỉ cảnh báo theo một ngưỡng lag cố định. Ví dụ, 5 giây lag có thể bình thường với pipeline báo cáo nhưng không chấp nhận được với trạng thái thanh toán. Cảnh báo cần theo luồng, SLO, RPO và thời gian phục hồi cần thiết.

### Phân biệt lag tức thời và xu hướng backlog

Lag có thể tăng nhanh trong một đợt burst rồi giảm khi tải bình thường trở lại. Nguy hiểm hơn là backlog tăng liên tục vì tốc độ apply luôn thấp hơn tốc độ phát sinh thay đổi. Khi đó replica sẽ ngày càng tụt lại và có thể không bao giờ bắt kịp nếu tải không giảm.

Theo dõi cả:

- Giá trị hiện tại và phân vị lag theo thời gian.
- Đạo hàm/tốc độ thay đổi của backlog.
- Tỷ lệ apply so với tốc độ tạo thay đổi.
- Thời gian dự kiến để bắt kịp nếu tốc độ hiện tại giữ nguyên.
- Tuổi thay đổi lâu nhất đang chờ.

Nếu tốc độ xử lý lớn hơn tốc độ tạo log trong một khoảng đủ dài, backlog có thể giảm. Nếu tốc độ xử lý thấp hơn, cần điều tra nguyên nhân hoặc giảm tải.

### Thiết kế cảnh báo theo mức độ

Ví dụ minh họa:

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| Warning | Lag của replica đọc vượt freshness objective trong vài cửa sổ liên tiếp | Kiểm tra trend, nguồn tải và chuyển luồng nhạy cảm về primary nếu policy cho phép |
| Critical | Lag vượt giới hạn nghiệp vụ hoặc replica không còn đáp ứng RPO | Báo service owner/SRE, đánh giá khả năng failover và hạn chế thay đổi rủi ro |
| Page/Incident | Replication dừng, backlog tăng không kiểm soát hoặc primary/replica mất kết nối trong luồng critical | Kích hoạt incident runbook và escalation |

Các ngưỡng thời gian phải được xác định từ yêu cầu thực tế. Cần thêm điều kiện duy trì để tránh alert chớp tắt, nhưng không trì hoãn cảnh báo khi replica đã vượt giới hạn RPO hoặc mất khả năng phục hồi.

## Chẩn đoán khi replication lag tăng

Một quy trình điều tra có thể đi theo các bước:

### 1. Xác định phạm vi và loại lag

- Replica nào bị ảnh hưởng: một node, một vùng hay tất cả?
- Lag tăng ở receive/transport, flush, apply/replay hay freshness phía ứng dụng?
- Lag chỉ xuất hiện ở một partition, shard, bảng hoặc loại event không?
- Bắt đầu sau thay đổi, batch, release, failover hoặc sự kiện tải nào?

### 2. So sánh tốc độ tạo và tốc độ áp dụng

Xem write rate/log generation ở primary, receive rate ở replica và apply rate. Nếu primary tạo log tăng đột biến, cần xác định nguồn ghi. Nếu receive rate thấp, kiểm tra network, replication connection, bandwidth hoặc giới hạn truyền. Nếu receive theo kịp nhưng apply chậm, kiểm tra CPU, I/O, lock, transaction dài và parallel apply.

### 3. Kiểm tra tài nguyên và tác vụ cạnh tranh

- CPU, memory, disk latency, IOPS và network của replica.
- Batch, backup, index rebuild, vacuum, report query hoặc maintenance.
- Long-running transaction và lock contention.
- Disk full, inode, replication slot hoặc WAL retention.
- Thay đổi cấu hình worker, parallelism, compression hoặc bandwidth.

### 4. Kiểm tra trạng thái kết nối và lỗi replication

Xem replication connection, log lỗi, authentication, certificate, network route và trạng thái của agent/consumer. Kiểm tra có restart loop, checkpoint lỗi, schema mismatch, message poison hoặc consumer exception không.

### 5. Đánh giá tác động và biện pháp giảm thiểu

Xác định luồng đọc nào đang thấy dữ liệu cũ, lag có vượt freshness objective hoặc RPO không, và có replica nào đủ khỏe để phục vụ. Biện pháp có thể gồm giảm batch, giới hạn write burst, tăng tài nguyên replica, điều chỉnh worker hoặc chuyển đọc có chọn lọc về primary. Mọi thay đổi phải dựa trên bằng chứng và có phương án rollback.

Không xóa WAL, log replication hoặc message đang chờ chỉ để làm giảm con số lag. Việc đó có thể làm replica không thể bắt kịp hoặc gây mất dữ liệu. Nếu phải rebuild replica, cần đánh giá thời gian, dung lượng, tải lên primary và khả năng đáp ứng RPO trong quá trình rebuild.

## Failover, promotion và RPO

Khi primary gặp sự cố, hệ thống có thể promote một replica thành primary mới. Trước khi promotion, cần xác định:

- Replica nào có log position mới nhất và có thể đọc/ghi an toàn?
- Có bao nhiêu commit đã được primary xác nhận nhưng chưa có trên replica?
- Lag hiện tại tương ứng với bao nhiêu dữ liệu hoặc thời gian?
- RPO được phê duyệt là bao nhiêu và có nguy cơ vượt mục tiêu không?
- Cơ chế fencing/quorum nào bảo đảm primary cũ không tiếp tục nhận ghi?
- Các client, DNS, proxy hoặc connection pool sẽ chuyển sang primary mới như thế nào?
- Node cũ sẽ được đồng bộ lại ra sao trước khi tái gia nhập?

Không chọn replica chỉ dựa trên tên node hoặc vị trí địa lý. Cần dùng log position, trạng thái replication và chính sách promotion đã được kiểm chứng. Nếu phải chọn một replica tụt lại, quyết định cần ghi rõ lượng dữ liệu có thể mất và người có thẩm quyền chấp nhận.

Sau promotion:

1. Xác nhận chỉ có một primary hợp lệ.
2. Kiểm tra database/application health và khả năng ghi.
3. Xác minh dữ liệu cuối cùng đã được nhận trước failover.
4. Chạy đối soát cho giao dịch hoặc event có trạng thái không rõ.
5. Cập nhật endpoint/service discovery và kiểm tra từ client.
6. Thiết lập lại replication từ primary mới.
7. Theo dõi lag, backlog, SLO và các luồng nghiệp vụ.

Replication không thay thế backup. Xóa nhầm dữ liệu hoặc ghi sai có thể được sao chép sang mọi replica. Cần backup độc lập, point-in-time recovery và kiểm thử restore.

## Ví dụ: dịch vụ xử lý đơn hàng có read replica

Giả sử dịch vụ xử lý đơn hàng dùng một primary database để ghi và hai read replica để phục vụ trang danh sách đơn cùng báo cáo. Trang danh sách đơn cần read-after-write trong phiên người dùng; báo cáo có thể chấp nhận dữ liệu cũ tối đa 2 phút. Hệ thống dùng asynchronous replication.

Nhóm xác định các yêu cầu:

| Luồng | Mục tiêu freshness | Hành vi khi lag vượt ngưỡng |
|---|---|---|
| Tạo đơn rồi xem ngay | Thấy đơn vừa tạo trong cùng phiên | Đọc primary hoặc chờ replica đạt session token trong deadline |
| Tra cứu đơn cũ | Dữ liệu không cũ quá 10 giây | Chọn replica đủ mới; fallback primary có giới hạn |
| Báo cáo doanh thu | Dữ liệu cũ tối đa 2 phút | Hiển thị thời điểm dữ liệu gần nhất; cảnh báo khi vượt ngưỡng |
| DR replica ở vùng khác | Lag phải nằm trong RPO đã phê duyệt | Cảnh báo critical và không tự động promote nếu chưa xác minh trạng thái |

Trong một đợt cao điểm, primary tạo WAL nhanh hơn tốc độ replay của replica. Receive lag vẫn thấp nhưng replay lag tăng lên 45 giây. Trang danh sách đơn chuyển sang primary theo session consistency; báo cáo tiếp tục dùng replica và hiển thị thời điểm dữ liệu gần nhất. Dashboard cảnh báo apply backlog tăng và I/O latency cao trên replica.

Nhóm phát hiện batch báo cáo nặng đang chạy đồng thời với replication apply. Họ giới hạn truy vấn báo cáo, tăng tài nguyên I/O cho replica và điều chỉnh lịch batch. Sau đó, replay rate vượt log generation rate, backlog giảm và freshness trở lại trong mục tiêu. ORR lưu kết quả kiểm thử khi batch trùng giờ cao điểm, ngưỡng cảnh báo, quy tắc fallback và owner của quy trình failover.

Ví dụ này cho thấy không cần buộc mọi luồng đọc dùng cùng một consistency policy. Điều quan trọng là mỗi luồng có mục tiêu freshness, hành vi khi vượt ngưỡng và bằng chứng kiểm thử.

## Kiểm thử tác động replication trước production

Kiểm thử cần xác minh dữ liệu, latency, hành vi định tuyến và phục hồi trong các tình huống đại diện:

| Tình huống | Điều cần xác minh |
|---|---|
| Tải ghi bình thường | Replica bắt kịp và freshness nằm trong mục tiêu |
| Burst write hoặc batch lớn | Lag tăng trong giới hạn, sau đó backlog giảm |
| Network latency/loss giữa các vùng | Replication phục hồi khi mạng ổn định; không tạo dữ liệu sai |
| Replica CPU hoặc I/O bị giới hạn | Cảnh báo xuất hiện trước khi freshness/RPO bị vi phạm |
| Transaction dài hoặc lock contention | Lag được phát hiện và có hướng xử lý |
| Replica restart | Node tái đồng bộ đúng và không phục vụ đọc khi chưa đủ mới |
| Primary failover | Promotion chọn đúng replica, RPO được xác minh và tránh split-brain |
| Đọc ngay sau ghi | Read-your-writes được giữ theo policy |
| Replica trả dữ liệu cũ | Ứng dụng fallback hoặc hiển thị trạng thái phù hợp |
| Rebuild replica | Tải rebuild không làm primary suy giảm ngoài giới hạn |
| Consumer xử lý event lỗi | Retry/DLQ không làm mất thứ tự hoặc tạo trùng |

Nên fault-inject độ trễ mạng, ngắt kết nối replication, giới hạn I/O hoặc tạm dừng consumer trong môi trường kiểm thử. Dùng dữ liệu thử có định danh để đối chiếu số bản ghi, thứ tự, version và checksum khi phù hợp. Kiểm thử phải có tiêu chí dừng và bảo vệ dữ liệu; không gây sự cố trên production chỉ để chứng minh khả năng chịu lỗi nếu chưa có kế hoạch được phê duyệt.

## Runbook khi replication lag vượt ngưỡng

### Bước 1: Xác nhận cảnh báo

- Xác định nguồn, replica, vùng, partition hoặc consumer bị ảnh hưởng.
- Kiểm tra metric lag, tuổi event lâu nhất, receive/apply rate và thời điểm bắt đầu.
- Xác định luồng nghiệp vụ và SLO/freshness objective liên quan.
- Kiểm tra thay đổi gần nhất về workload, schema, network, storage hoặc cấu hình replication.

### Bước 2: Đánh giá tác động

- Xác định các request đọc đang được định tuyến đến replica bị lag.
- Kiểm tra stale read, read-after-write và báo cáo có bị ảnh hưởng không.
- Đối chiếu lag với RPO nếu replica là phương án DR.
- Xác định primary còn đủ capacity để nhận một phần read traffic hay không.

### Bước 3: Khoanh vùng nguyên nhân

- So sánh log generation với receive/apply rate.
- Kiểm tra network, replication connection và lỗi transport.
- Kiểm tra CPU, memory, IOPS, disk latency, lock và transaction dài.
- Kiểm tra batch, backup, query nặng, schema migration hoặc consumer retry.
- Kiểm tra WAL/replication slot retention, disk space và queue backlog.

### Bước 4: Giảm tác động

Theo policy, chuyển các luồng cần dữ liệu mới về primary có giới hạn, tạm giảm batch hoặc write burst, tăng tài nguyên replica hoặc điều chỉnh worker. Với luồng chấp nhận stale data, hiển thị freshness timestamp và tránh dùng dữ liệu vượt ngưỡng cho quyết định quan trọng.

Không promote replica chỉ để xóa cảnh báo lag. Promotion là hành động có rủi ro dữ liệu và cần theo quy trình failover, kiểm tra log position, fencing và RPO.

### Bước 5: Xác minh bắt kịp

- Receive và apply position tiến gần primary theo tốc độ ổn định.
- Backlog và tuổi thay đổi lâu nhất giảm.
- Freshness của hành trình người dùng trở lại mục tiêu.
- Không có sai lệch dữ liệu, duplicate hoặc event mất thứ tự.
- Replica đủ khỏe để được đưa trở lại read pool hoặc DR pool.

### Bước 6: Ghi nhận và phòng ngừa

Ghi lại nguyên nhân, thời gian vượt ngưỡng, mức lag cực đại, luồng bị ảnh hưởng, biện pháp giảm thiểu và kết quả đối soát. Cập nhật capacity plan, lịch batch, alert, consistency policy hoặc runbook nếu cần.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Sơ đồ replication topology, primary/replica, vùng, luồng log/event và dependency.
- Mô hình synchronous/asynchronous/quorum cùng mức xác nhận thực tế.
- Định nghĩa metric lag: receive, flush, apply, offset, time lag hoặc freshness.
- Freshness objective và consistency requirement cho từng hành trình nghiệp vụ.
- Quy tắc read routing, read-after-write, session consistency và bounded staleness.
- Dashboard về lag, backlog, generation/apply rate, tài nguyên và replica health.
- Cảnh báo theo SLO/RPO, owner, escalation và runbook tương ứng.
- RPO, promotion policy, fencing và bằng chứng tránh split-brain.
- Backup độc lập, point-in-time recovery và kết quả restore test.
- Kết quả load test, network fault injection, replica restart và failover exercise.
- Cơ chế đối soát khi timeout, failover hoặc trạng thái giao dịch không rõ.
- Rủi ro còn lại, người sở hữu, thời hạn và người có thẩm quyền chấp nhận.

Nếu nhóm không biết replica đã áp dụng đến đâu, không có cách đo freshness cho luồng quan trọng hoặc không thể xác định lượng dữ liệu có thể mất khi promotion, dịch vụ chưa có đủ bằng chứng về khả năng chịu lỗi dữ liệu. ORR cần ghi rõ khoảng trống, tác động và điều kiện phải hoàn tất trước khi triển khai.

## Những sai lầm thường gặp

- **Coi mọi replica luôn giống primary:** bỏ qua độ trễ truyền và apply.
- **Chỉ đo một loại lag:** không phân biệt receive lag, replay lag và freshness người dùng.
- **Coi offset lag là số giây:** không xét tốc độ producer và tuổi message.
- **Dùng replica cho mọi thao tác đọc:** gây stale read ngay sau các thao tác ghi quan trọng.
- **Fallback toàn bộ traffic về primary:** có thể làm primary quá tải khi replica cùng lag.
- **Coi synchronous là bảo đảm tuyệt đối:** bỏ qua mức ACK, quorum, durability và promotion policy.
- **Promote replica mà không kiểm tra log position:** có thể làm mất commit đã được primary xác nhận.
- **Không có fencing:** có nguy cơ split-brain và ghi phân kỳ.
- **Không kiểm thử batch trùng giờ cao điểm:** bỏ sót tranh chấp CPU/I/O làm replica tụt lại.
- **Nhầm replication với backup:** thao tác xóa hoặc ghi sai có thể lan sang mọi bản sao.
- **Không có freshness objective:** không biết mức lag nào có thể chấp nhận với người dùng.
- **Không đối soát sau failover:** bỏ sót giao dịch thiếu, trùng hoặc trạng thái chưa rõ.

## Duy trì kiểm soát sau khi triển khai

Service owner cần duy trì consistency policy và freshness objective theo từng luồng. Nhóm database/platform quản lý topology, cấu hình replication, capacity và promotion; nhóm phát triển bảo đảm idempotency, session consistency và read routing; SRE/operations theo dõi lag, cảnh báo, runbook và diễn tập; product/business owner xác nhận mức độ chấp nhận dữ liệu cũ.

Rà soát lại khi tăng write volume, thêm replica hoặc vùng, đổi database engine, thay đổi batch, chuyển read traffic, thay đổi SLO/RPO hoặc bổ sung hệ thống tiêu thụ event. Sau mỗi đợt cao điểm và incident, so sánh lag dự báo với thực tế, xác định nút thắt và cập nhật capacity. Sau failover, đối soát dữ liệu và ghi nhận những commit hoặc event có trạng thái không rõ.

Đánh giá tác động của sao chép và độ trễ giữa các bản sao giúp nhóm hiểu dữ liệu nào có thể cũ, trong bao lâu, luồng nào cần đọc mới nhất và điều gì xảy ra khi phải chuyển primary. Khi topology, consistency policy, freshness objective, RPO, cảnh báo và runbook được kiểm chứng, replication trở thành một cơ chế phục hồi có thể vận hành và đánh giá trong ORR.
