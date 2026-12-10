# Đồng bộ trạng thái và độ trễ của bản sao

Replica giúp duy trì khả năng phục vụ khi một node hoặc một miền lỗi gặp sự cố. Tuy nhiên, có nhiều bản sao không đồng nghĩa mọi bản sao đều chứa cùng trạng thái mới nhất. Một replica có thể nhận dữ liệu chậm, áp dụng transaction chậm hoặc chưa lưu bền vững dữ liệu đã nhận. Nếu failover chọn nhầm một bản sao còn thiếu dữ liệu, dịch vụ có thể hoạt động trở lại nhưng mất các giao dịch đã được xác nhận, trả dữ liệu cũ hoặc tạo ra trạng thái không nhất quán giữa các dịch vụ.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Mục tiêu là hiểu các giai đoạn đồng bộ replica, đo replication lag theo nhiều chiều, xác định mức nhất quán mà nghiệp vụ yêu cầu, kiểm tra điều kiện chọn replica khi failover và thu thập bằng chứng về dữ liệu có thể phục hồi theo RPO.

## 1. Replica và trạng thái được nhân bản

**Replica** là một bản sao của dữ liệu hoặc trạng thái dịch vụ được duy trì để phục vụ đọc, dự phòng, mở rộng năng lực hoặc khôi phục. Replica có thể là node database, bản sao của message log, cache được tái tạo, bản sao object storage hoặc một vùng dịch vụ giữ trạng thái cần thiết.

Replica không nhất thiết luôn đồng bộ tức thời với nguồn chính. Tùy kiến trúc, dữ liệu có thể được gửi và áp dụng:

- Đồng bộ trước khi transaction được xác nhận cho client.
- Bất đồng bộ sau khi transaction ở nguồn chính đã commit.
- Theo lô hoặc theo chu kỳ.
- Theo log sự kiện, transaction log, snapshot hoặc cơ chế CDC.
- Theo từng partition, shard, stream hoặc nhóm dữ liệu.

Khi đánh giá replica, cần nêu rõ bản sao đang bảo vệ loại trạng thái nào và mục đích sử dụng là gì. Một replica có thể đủ mới để phục vụ báo cáo gần thời gian thực nhưng chưa đủ an toàn để promote thành primary mà không mất giao dịch.

### 1.1. Các vai trò thường gặp

| Vai trò | Mục đích | Câu hỏi reliability cần kiểm tra |
|---|---|---|
| Primary/leader | Nhận thao tác ghi hoặc điều phối thứ tự cập nhật | Commit được xác nhận ở mốc nào? |
| Synchronous standby | Nhận và xác nhận dữ liệu theo chính sách đồng bộ | Điều kiện xác nhận có bảo đảm mức bền vững cần thiết không? |
| Asynchronous replica | Nhận dữ liệu sau khi primary commit | Lag tối đa và RPO thực tế là bao nhiêu? |
| Read replica | Phục vụ truy vấn đọc | Có thể trả dữ liệu cũ trong bao lâu? |
| Quorum member | Tham gia xác nhận hoặc bầu leader | Quorum còn hợp lệ khi mất node hoặc phân vùng mạng không? |
| Backup/restore copy | Khôi phục dữ liệu tại một thời điểm | Có độc lập với lỗi được nhân bản và có thể restore không? |

Read replica và backup không thay thế nhau. Read replica thường nhận thay đổi gần như liên tục, nên thao tác xóa nhầm hoặc dữ liệu hỏng có thể được nhân bản. Backup theo thời điểm có thể giữ trạng thái trước lỗi, nhưng cần thời gian restore và kiểm tra tính toàn vẹn.

## 2. Các giai đoạn đồng bộ replica

Đồng bộ thường có nhiều bước. Dữ liệu được tạo ở nguồn, ghi vào log, truyền qua mạng, nhận tại replica, ghi bền vững và áp dụng vào trạng thái có thể đọc hoặc sử dụng.

Một luồng khái quát:

```mermaid
flowchart LR
    A[Transaction tại primary] --> B[Commit log / WAL]
    B --> C[Sender đọc log]
    C --> D[Truyền qua mạng]
    D --> E[Receiver tại replica]
    E --> F[Flush log bền vững]
    F --> G[Apply / replay transaction]
    G --> H[Trạng thái replica có thể đọc]
```

Các mốc quan trọng:

1. **Commit/source position:** transaction được ghi nhận tại primary theo định nghĩa commit của hệ thống.
2. **Send position:** log hoặc event đã được sender lấy ra để truyền.
3. **Receive position:** replica đã nhận dữ liệu.
4. **Durable/flush position:** dữ liệu nhận được đã được lưu bền vững ở replica theo cơ chế lưu trữ.
5. **Apply/replay position:** replica đã áp dụng dữ liệu vào trạng thái phục vụ truy vấn hoặc xử lý.

Một replica có thể đã nhận dữ liệu nhưng chưa apply. Trong trường hợp đó, log đã có trên đĩa nhưng truy vấn đọc vẫn trả trạng thái cũ. Ngược lại, một hệ thống có thể báo apply gần bằng primary nhưng chưa bảo đảm dữ liệu đã được flush theo mức bền vững cần thiết. Vì vậy, một con số lag đơn lẻ thường không đủ để đánh giá.

### 2.1. Đồng bộ vật lý và đồng bộ logic

**Physical replication** thường truyền thay đổi ở mức log hoặc block theo định dạng nội bộ của hệ quản trị. Nó có thể phù hợp cho standby cùng loại engine và cấu hình tương thích.

**Logical replication** truyền thay đổi ở mức bản ghi, sự kiện hoặc cấu trúc logic. Nó có thể hỗ trợ chọn bảng, tích hợp hệ thống hoặc khác biệt phiên bản, nhưng có thể có giới hạn về DDL, sequence, transaction ordering, schema evolution hoặc các loại dữ liệu đặc biệt.

Khi kiểm thử, cần biết cơ chế đang dùng vì cách đo vị trí đồng bộ và cách phát hiện thiếu dữ liệu khác nhau. Không áp dụng một phép đo LSN của physical log cho một luồng logical event nếu hệ thống không có ánh xạ tương ứng.

## 3. Replication lag là gì?

**Replication lag** là độ trễ giữa trạng thái đã ghi nhận ở nguồn và trạng thái mà replica đã nhận, lưu hoặc áp dụng. Lag có thể biểu diễn theo thời gian, lượng log/event chưa xử lý, vị trí log hoặc số transaction chưa hội tụ.

Các cách đo thường gặp:

- **Time lag:** chênh lệch thời gian giữa một transaction/event tại nguồn và lúc nó đến hoặc được áp dụng tại replica.
- **Log-position lag:** khoảng cách giữa vị trí log của primary và replica, chẳng hạn byte offset hoặc LSN.
- **Queue/backlog lag:** số lượng message, event hoặc transaction đang chờ truyền/áp dụng.
- **Commit visibility lag:** thời gian từ lúc ghi được xác nhận ở nguồn đến khi dữ liệu có thể đọc đúng từ replica.
- **Durability lag:** khoảng cách giữa log đã commit ở nguồn và log đã được flush bền vững ở replica.

Các đại lượng này trả lời câu hỏi khác nhau. Queue depth thấp không nhất thiết chứng minh dữ liệu mới nhất đã apply; log-position lag nhỏ không trực tiếp cho biết thời gian chờ nếu tốc độ sinh log biến động; time lag trung bình có thể che khuất một partition bị kẹt.

### 3.1. Các loại lag cần phân biệt

| Loại lag | Ý nghĩa | Rủi ro |
|---|---|---|
| Transport lag | Dữ liệu chưa được truyền hoặc chưa đến replica | Replica chưa nhận các transaction mới |
| Receive/flush lag | Dữ liệu đã đến nhưng chưa được lưu bền vững | Replica có thể mất phần dữ liệu chưa flush khi node hoặc storage lỗi |
| Apply/replay lag | Log đã nhận nhưng chưa được áp dụng | Read replica trả dữ liệu cũ hoặc không đủ điều kiện promote |
| Visibility lag | Transaction đã apply ở một tầng nhưng chưa nhìn thấy qua đường đọc thực tế | Người dùng đọc sau ghi có thể nhận dữ liệu stale |
| Partition lag | Một shard, partition hoặc stream cụ thể tụt lại | Chỉ một nhóm khách hàng hoặc dữ liệu bị ảnh hưởng |

Không nên chỉ theo dõi lag tổng. Một cụm có thể có lag trung bình thấp nhưng một replica hoặc partition quan trọng bị tụt xa. Cần phân rã theo replica, shard, partition, consumer và loại dữ liệu khi hệ thống hỗ trợ.

## 4. Các chế độ replication và trade-off

### 4.1. Synchronous replication

Trong synchronous replication, transaction chỉ được xác nhận theo điều kiện chờ một hoặc nhiều replica nhận hoặc lưu dữ liệu ở mức đã cấu hình. Cách này có thể giảm khả năng mất dữ liệu khi primary lỗi, nhưng làm tăng latency ghi và khiến availability ghi phụ thuộc vào replica hoặc quorum được yêu cầu.

Không phải mọi chế độ được gọi là synchronous đều có cùng bảo đảm. Cần kiểm tra chính xác ACK xảy ra sau khi replica nhận byte, flush log, commit transaction hay áp dụng transaction. Cấu hình có thể yêu cầu một replica hoặc nhiều replica; một số hệ thống phân biệt synchronous commit, remote write, remote flush và remote apply.

Các câu hỏi cần xác minh:

- Client nhận xác nhận sau mốc nào?
- Replica cần xác nhận bao nhiêu và những node nào đủ điều kiện?
- Nếu replica không phản hồi, ghi sẽ chờ, chuyển sang async hay thất bại?
- Khi primary lỗi ngay sau ACK, transaction đã được lưu bền vững ở đâu?
- Một replica lag hoặc mất kết nối có làm toàn bộ ghi bị chặn không?

### 4.2. Asynchronous replication

Trong asynchronous replication, primary có thể xác nhận transaction trước khi replica nhận hoặc apply xong. Cách này giảm latency ghi và cho phép primary tiếp tục khi replica chậm, nhưng có cửa sổ mà dữ liệu đã được client xác nhận chưa tồn tại ở replica dự phòng.

Nếu primary lỗi trong cửa sổ đó và replica được promote, các transaction gần nhất có thể mất. RPO thực tế phụ thuộc vị trí log cuối cùng có thể khôi phục và loại ACK đã được gửi cho client. Lag thấp ở một thời điểm không chứng minh mọi transaction vừa commit đã được replica lưu.

### 4.3. Semi-synchronous và quorum-based replication

Một số kiến trúc chờ ít nhất một tập con replica xác nhận, hoặc yêu cầu quorum để commit/bầu leader. Mức bảo đảm phụ thuộc quorum size, quy tắc ghi, failure domain và cơ chế xác định leader.

Ví dụ, cụm ba node có thể yêu cầu hai node xác nhận. Khi một node mất kết nối, cụm còn hai node có thể tiếp tục nếu quorum và quyền ghi vẫn rõ ràng. Khi phân vùng mạng chia thành nhóm 2 và 1, nhóm có quorum có thể tiếp tục theo thiết kế. Tuy nhiên, cần fencing để nhóm thiểu số không tiếp tục nhận ghi độc lập.

Không suy luận consistency chỉ từ số node. Hãy đọc và thử đúng semantics của hệ thống: commit acknowledgment, leader election, lease, fencing, read consistency và behavior khi partition.

## 5. Mức nhất quán và cách đọc dữ liệu từ replica

Đồng bộ replica có liên quan trực tiếp đến consistency model mà người dùng quan sát.

- **Strong consistency/linearizable behavior:** sau khi thao tác ghi được xác nhận, lần đọc tiếp theo theo hợp đồng phải thấy kết quả mới nhất trong phạm vi đã định.
- **Read-your-writes:** người dùng đọc lại dữ liệu mình vừa ghi phải nhìn thấy thay đổi đó.
- **Monotonic reads:** một client không bị lùi về trạng thái cũ hơn sau khi đã quan sát phiên bản mới hơn.
- **Eventual consistency:** nếu không có cập nhật mới và hệ thống tiếp tục hoạt động, các bản sao cuối cùng sẽ hội tụ.
- **Bounded staleness:** dữ liệu được phép cũ trong một giới hạn thời gian hoặc phiên bản xác định.

Không phải hệ thống nào cũng cần strong consistency cho mọi thao tác. Một trang thống kê có thể chấp nhận dữ liệu trễ vài giây; trạng thái thanh toán hoặc số dư tài khoản có thể cần quy tắc chặt hơn. Yêu cầu phải được xác định theo nghiệp vụ và công khai cho client.

### 5.1. Read-after-write và sticky routing

Một cách xử lý read-your-writes là gửi lần đọc sau ghi về primary hoặc về replica đã xác nhận transaction đó. Một cách khác là dùng session token hoặc commit position để replica chỉ trả kết quả khi đã apply đến vị trí tương ứng.

Sticky routing có thể cải thiện trải nghiệm nhưng không thay thế kiểm soát consistency. Nếu primary vừa lỗi và client chuyển sang replica còn thiếu transaction, dữ liệu có thể lùi lại. Cần xác định behavior khi primary không còn khả dụng: chờ replica catch-up, trả trạng thái đang phục hồi hay cho phép đọc stale với cảnh báo rõ ràng.

### 5.2. Stale read và dữ liệu không đơn điệu

Một client có thể đọc phiên bản 105 từ replica A rồi lần sau đọc phiên bản 102 từ replica B. Nếu nghiệp vụ yêu cầu monotonic reads, hành vi này không hợp lệ dù cả hai replica đều đang hoạt động.

Để kiểm tra, ghi version hoặc sequence number vào dữ liệu và gửi chuỗi đọc qua các endpoint/replica khác nhau. Xác minh phiên bản quan sát không lùi theo hợp đồng. Với dữ liệu eventual consistency, đặt deadline hội tụ và kiểm tra mọi replica cuối cùng đạt version mới nhất.

## 6. Đo replication lag bằng transaction marker

Một cách kiểm thử dễ hiểu là ghi transaction marker có ID duy nhất tại primary, ghi lại thời điểm commit và quan sát thời điểm marker xuất hiện tại replica.

Quy trình:

1. Tạo `marker_id` duy nhất cho mỗi transaction thử.
2. Ghi marker và dữ liệu liên quan trong cùng transaction nghiệp vụ cần kiểm tra.
3. Ghi `committed_at` ở nguồn đo đáng tin cậy sau khi nhận ACK.
4. Poll hoặc subscribe ở replica theo chu kỳ đã định để phát hiện marker.
5. Ghi `visible_at` khi marker có thể đọc qua đường truy vấn thực tế.
6. Tính visibility lag và đối chiếu với deadline.
7. Khi failover, kiểm tra marker đã ACK có còn tồn tại và transaction có đầy đủ quan hệ không.

Độ trễ hiển thị có thể tính:

\[
L_{visibility} = t_{visible} - t_{commit\_ack}
\]

Nếu muốn đo durability lag, cần quan sát mốc flush/persist tương ứng ở replica; việc marker có thể đọc được không luôn chứng minh tất cả tầng lưu trữ đã đáp ứng cam kết bền vững. Tên metric và định nghĩa phải nêu rõ đang đo mốc nào.

### 6.1. Tránh sai số đồng hồ

Nếu timestamp ở primary và replica đến từ hai đồng hồ khác nhau, clock skew có thể làm lag âm hoặc sai lệch. Cách đơn giản hơn là dùng một collector nhận event từ cả hai phía và đo thời gian bằng cùng clock, hoặc dùng sequence/log position để so sánh tiến độ.

Với phép đo thời gian phân tán:

- Đồng bộ clock theo cơ chế chuẩn của môi trường.
- Ghi timezone và độ chính xác timestamp.
- Theo dõi clock offset và sai số đồng hồ.
- Dùng monotonic clock để đo duration trong cùng tiến trình.
- Không kết luận lag âm là replica đi trước nếu chưa kiểm tra clock skew và semantics.

### 6.2. Đo theo log position

Với hệ thống có log sequence number hoặc offset, có thể so sánh vị trí nguồn và replica:

\[
L_{position} = Position_{primary} - Position_{replica}
\]

Đơn vị có thể là byte, LSN, offset hoặc sequence. Chỉ so sánh hai vị trí nếu chúng thuộc cùng timeline, stream, partition và cùng quy tắc đánh số. Sau promotion hoặc re-seed, timeline có thể thay đổi; phép trừ trực tiếp giữa các timeline không tương thích có thể không có ý nghĩa.

Log-position lag cần được kết hợp với tốc độ sinh log để ước lượng thời gian. Nếu tốc độ log là 20 MB/giây và lag 100 MB, phép chia đơn giản cho ra khoảng 5 giây trong điều kiện tốc độ ổn định. Khi workload thay đổi mạnh, đây chỉ là ước lượng, không thay thế marker-based measurement.

## 7. Các nguyên nhân khiến replica bị trễ

### 7.1. Network latency hoặc mất kết nối

Đường truyền có độ trễ cao, packet loss, bandwidth thấp hoặc reconnect liên tục có thể làm log/event đến replica chậm. Nếu replication dùng một kết nối dài hạn, reset connection có thể tạo backlog cần truyền lại.

### 7.2. Replica thiếu CPU, memory hoặc I/O

Replica có thể nhận log nhanh nhưng apply chậm vì CPU, disk IOPS, lock contention hoặc memory pressure. Một read replica bị tải truy vấn nặng có thể cạnh tranh tài nguyên với apply worker và làm lag tăng.

### 7.3. Transaction dài hoặc khóa kéo dài

Transaction lớn, DDL, lock hoặc thao tác vacuum/compaction có thể làm apply bị chặn hoặc tạo ra burst log. Một transaction dài có thể khiến replica giữ snapshot hoặc chưa hiển thị thay đổi theo cách mong đợi.

### 7.4. Burst write và backlog

Tốc độ ghi đột biến có thể vượt năng lực truyền hoặc apply. Lag tăng trong lúc burst và giảm sau đó nếu replica có capacity dư để catch up. Nếu tốc độ apply luôn thấp hơn tốc độ sinh log, backlog sẽ tăng liên tục.

### 7.5. Schema hoặc phiên bản không tương thích

Logical replication, CDC hoặc consumer event có thể bị kẹt khi schema thay đổi, event không hợp lệ hoặc phiên bản consumer không tương thích. Cần theo dõi lỗi apply, dead-letter và partition bị dừng; metric lag tổng có thể che giấu một luồng không tiến triển.

### 7.6. Replica bị query quá tải

Read replica phục vụ báo cáo hoặc truy vấn nặng có thể tiêu thụ CPU/I/O và làm chậm apply. Tách workload, giới hạn truy vấn hoặc cấp tài nguyên phù hợp có thể giảm tranh chấp. Cần thử tải đọc và replication cùng lúc, không chỉ kiểm tra riêng.

## 8. Đánh giá lag và RPO

RPO là lượng dữ liệu mất tối đa có thể chấp nhận được sau một sự cố, được xác định theo yêu cầu nghiệp vụ. Replication lag là một tín hiệu quan trọng nhưng không đồng nghĩa trực tiếp với RPO.

Ví dụ, time lag 5 giây có thể tương ứng ít giao dịch trong thời điểm yên tĩnh nhưng rất nhiều giao dịch khi hệ thống đang ghi 20.000 giao dịch/giây. Ngược lại, lag theo byte lớn có thể chứa log nén hoặc thay đổi không ảnh hưởng trực tiếp đến dữ liệu nghiệp vụ quan trọng. Để đánh giá RPO, cần đối chiếu transaction đã được xác nhận ở nguồn với dữ liệu thực sự có thể khôi phục sau failover.

### 8.1. Transaction marker cho RPO

Ghi các marker có sequence tăng dần hoặc ID duy nhất, kèm trạng thái ACK. Khi giả lập primary failure và promote replica, tìm marker cuối cùng đã được xác nhận trước sự cố và marker cuối cùng còn tồn tại ở replica được promote.

Nếu dùng sequence liên tục và không có khoảng trống hợp lệ, có thể tính số marker mất. Nếu nghiệp vụ quan tâm thời gian, đo khoảng cách từ transaction được xác nhận cuối cùng bị mất đến thời điểm sự cố. Cần xem xét transaction đang in-flight, commit chưa ACK và các thao tác đã ACK nhưng chưa replicate.

Không suy luận RPO từ dashboard lag tại một thời điểm nếu chưa thực hiện failover/restore và đối chiếu dữ liệu. Dashboard là tín hiệu vận hành; bằng chứng phục hồi phải đến từ trạng thái dữ liệu sau sự kiện.

### 8.2. RPO theo dữ liệu và theo nghiệp vụ

Một database row có thể tồn tại nhưng transaction nghiệp vụ chưa hoàn tất vì message liên quan chưa được phát. Ngược lại, message có thể được replicate nhưng bản ghi trạng thái chưa có ở dịch vụ đích. Cần xác định đơn vị RPO là transaction, event, file, object hay một quy trình nghiệp vụ hoàn chỉnh.

Ví dụ với đặt hàng, không chỉ kiểm tra order row. Cần đối chiếu payment reference, inventory reservation, outbox event và ledger entry theo cùng correlation ID. Một order tồn tại nhưng payment hoặc inventory state bị thiếu có thể là một giao dịch không thể phục hồi đúng.

## 9. Chọn replica để promote

Khi primary lỗi, replica được chọn cần đáp ứng điều kiện an toàn và mức dữ liệu mới nhất có thể xác minh. Không phải replica đang khỏe nhất về CPU hoặc network là ứng viên tốt nhất.

Các tiêu chí cần xem xét:

- Replica đã nhận và lưu bền vững đến vị trí log nào?
- Apply position đã theo kịp đến đâu?
- Có transaction đã ACK ở primary nhưng chưa có ở replica không?
- Replica thuộc timeline/epoch hợp lệ và không bị phân nhánh không?
- Quorum hoặc cơ chế leader election xác nhận node này được quyền promote chưa?
- Primary cũ đã bị fencing hoặc mất quyền ghi chưa?
- Các dependency cần thiết như KMS, storage, DNS và identity có sẵn không?
- Sau promote, ứng dụng đọc/ghi có giữ consistency và idempotency không?

Nếu có nhiều replica với vị trí khác nhau, bộ điều khiển cần chọn node phù hợp theo chính sách. Cần tránh tình huống hai node cùng được promote hoặc client tiếp tục ghi vào primary cũ.

### 9.1. Promote replica có lag

Nếu buộc phải promote replica chưa theo kịp, hệ thống có thể chấp nhận mất một phần dữ liệu trong giới hạn RPO hoặc yêu cầu quy trình reconcile. Cần ghi rõ:

- Vị trí dữ liệu cuối cùng đã được phục hồi.
- Những transaction đã ACK có thể bị mất.
- Cách phát hiện giao dịch bị thiếu.
- Cách đối soát với hệ thống ngoài hoặc nguồn sự kiện.
- Cách xử lý request retry để không tạo duplicate side effect.
- Điều kiện cho phép mở lại ghi và thông báo trạng thái cho người dùng.

Không âm thầm xem các giao dịch thiếu là thành công. Nếu không thể chứng minh dữ liệu đầy đủ, giữ trạng thái unresolved và thực hiện đối soát theo quy trình.

### 9.2. Fencing và chống split-brain

Fencing ngăn primary cũ tiếp tục ghi sau khi node mới đã được promote. Có thể dùng lease, quorum, epoch, fencing token hoặc cơ chế thu hồi quyền ghi tùy kiến trúc. Mỗi write path cần kiểm tra quyền hiện hành; chỉ thay đổi routing mà không ngăn node cũ ghi có thể tạo hai lịch sử dữ liệu khác nhau.

Sau promotion, mọi transaction cần được gắn với epoch/timeline phù hợp. Khi node cũ quay lại, không đưa nó vào cluster như một replica bình thường trước khi xác định trạng thái dữ liệu, rewind/reseed hoặc đồng bộ lại theo quy trình an toàn.

## 10. Đồng bộ lại replica sau khi phục hồi

Khi một replica bị mất kết nối hoặc bị loại khỏi cluster, nó có thể tụt lại xa so với primary. Khi quay lại, hệ thống có thể:

- Tiếp tục từ log còn được giữ nếu khoảng thiếu vẫn nằm trong retention.
- Fetch snapshot/base backup rồi áp dụng log tiếp theo.
- Re-seed toàn bộ replica nếu lịch sử log không còn hoặc timeline không tương thích.
- Rebuild index/cache hoặc đồng bộ lại trạng thái dẫn xuất.

Quy trình cần đảm bảo replica không phục vụ đọc hoặc nhận traffic trước khi đủ điều kiện. Readiness phải kiểm tra đúng vai trò và mức catch-up cần thiết. Với read replica, có thể chấp nhận một lag bounded; với standby có thể được promote, tiêu chí thường nghiêm ngặt hơn.

### 10.1. Đo thời gian catch-up

Ghi lại:

- Thời điểm replica mất kết nối.
- Log position cuối cùng trước khi gián đoạn.
- Thời điểm kết nối trở lại.
- Thời điểm bắt đầu truyền bù.
- Tốc độ receive và apply trong giai đoạn catch-up.
- Thời điểm lag về dưới ngưỡng cho phép.
- Thời điểm replica được đánh dấu sẵn sàng cho vai trò dự kiến.

Một replica có thể nhận dữ liệu nhanh nhưng apply chậm. Theo dõi cả hai tốc độ để xác định bottleneck. Nếu nguồn tiếp tục sinh log nhanh hơn tốc độ apply, replica sẽ không bao giờ bắt kịp trong điều kiện tải hiện tại.

### 10.2. Kiểm tra tính toàn vẹn sau catch-up

Không chỉ dựa vào lag bằng 0 hoặc trạng thái `in sync`. Cần đối chiếu marker, row count theo phạm vi phù hợp, checksum, transaction sequence và các bất biến nghiệp vụ. Với logical replication, kiểm tra sequence, schema và dữ liệu có được đồng bộ đầy đủ không. Với dữ liệu lớn, dùng checksum theo partition hoặc range để phát hiện sai lệch mà không phải tải toàn bộ dữ liệu vào một lần.

## 11. Thiết kế kiểm thử đồng bộ và replication lag

Mỗi bài thử cần một giả thuyết, workload, dữ liệu marker, điểm đo và tiêu chí chấp nhận. Nên thử cả điều kiện ổn định lẫn biến động tải.

### 11.1. Baseline replication

Chạy workload ghi đại diện trong điều kiện bình thường. Ghi nhận receive/flush/apply lag, throughput log, transaction commit latency, read-after-write visibility và mức tài nguyên trên primary/replica.

Xác định lag nền và dao động theo chu kỳ. Nếu lag bình thường đã vượt deadline nghiệp vụ, không nên lấy nó làm baseline đạt.

### 11.2. Burst write và soak test

Tăng tốc độ ghi theo các bước, giữ tải trong thời gian đủ dài và quan sát lag có tăng rồi giảm hay tăng liên tục. Chạy thêm soak test để phát hiện backlog tích lũy, transaction dài, disk saturation hoặc consumer bị kẹt.

Ghi nhận thời gian từ khi workload giảm về nền đến khi replica catch up. Một hệ thống có thể chịu burst ngắn nhưng không có đủ headroom để xử lý burst liên tiếp.

### 11.3. Network impairment

Mô phỏng latency, packet loss, bandwidth giới hạn hoặc mất kết nối giữa primary và replica trong phạm vi thử nghiệm. Quan sát replication reconnect, log retention, backlog, commit behavior và cảnh báo. Sau khi mạng hồi phục, đo catch-up và kiểm tra replica không bỏ sót hoặc áp dụng trùng transaction.

### 11.4. Replica resource pressure

Tạo workload đọc nặng trên read replica hoặc giới hạn CPU/I/O trong môi trường thử để xác minh apply lag và user-facing read latency. Kiểm tra cơ chế tách tài nguyên, query limit, alert và hành vi khi lag vượt ngưỡng.

### 11.5. Primary failure và promotion

Trong lúc có transaction marker liên tục, dừng primary hoặc làm mất kết nối theo kịch bản. Ghi vị trí log của các replica, xác định node được promote, đo thời gian mở ghi và đối chiếu tất cả marker đã ACK. Kiểm tra primary cũ bị fencing và không có hai writer đồng thời.

### 11.6. Replica restart và re-seed

Khởi động lại replica sau một khoảng gián đoạn ngắn và một khoảng dài hơn retention log. Kiểm tra trường hợp có thể catch up incremental và trường hợp cần snapshot/re-seed. Đo thời gian, tài nguyên và tính toàn vẹn sau đồng bộ lại.

## 12. Ma trận kịch bản và bằng chứng

| Kịch bản | Mục tiêu | Bằng chứng |
|---|---|---|
| Ghi marker liên tục | Đo visibility lag và tính đầy đủ | Commit time, visible time, marker ID, sequence |
| Tăng write rate | Tìm ngưỡng lag tăng không kiểm soát | Receive/apply throughput, log backlog, CPU/I/O |
| Giảm bandwidth | Đo transport lag và khả năng catch-up | Network metrics, send/receive position, reconnect log |
| Làm chậm apply | Phân biệt receive lag với apply lag | Flush/apply position, worker queue, query visibility |
| Tải đọc nặng trên replica | Kiểm tra tranh chấp tài nguyên | Read latency, CPU/I/O, apply lag và query load |
| Primary dừng đột ngột | Kiểm tra promotion và RPO | Marker đã ACK, replica position, missing transaction, fencing |
| Nhiều replica có lag khác nhau | Kiểm tra chọn ứng viên promote | Vị trí log, quorum, timeline, decision log |
| Replica mất kết nối lâu | Kiểm tra retention và re-seed | Log gap, snapshot, catch-up duration, checksum |
| Node cũ quay lại | Ngăn split-brain và dữ liệu phân nhánh | Epoch, fencing token, rewind/reseed, quyền ghi |
| Đọc sau ghi qua nhiều replica | Kiểm tra consistency contract | Version, read path, stale read và deadline hội tụ |

## 13. Chỉ số cần quan sát

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Replication transport | Send/receive bytes, queue, reconnect, network RTT | Dữ liệu có được truyền đến replica đều đặn không? |
| Durability | Flush position, durable commit, log fsync latency | Dữ liệu đã được lưu bền vững ở mốc nào? |
| Apply | Replay/apply position, apply rate, apply errors | Replica đã áp dụng thay đổi đến đâu? |
| Lag | Time lag, byte/LSN lag, event lag, partition lag | Khoảng cách giữa nguồn và bản sao là bao nhiêu? |
| Database | Commit latency, lock wait, transaction age, I/O | Primary hoặc replica có bị nghẽn không? |
| Consistency | Read-after-write success, stale read, version regression | Người dùng có nhìn thấy trạng thái theo hợp đồng không? |
| Failover | Candidate position, promotion time, quorum, fencing | Replica được promote có an toàn không? |
| Recovery | Catch-up duration, re-seed time, checksum, missing marker | Replica phục hồi có đầy đủ và sẵn sàng không? |
| Business data | Missing/duplicate transaction, ledger/order mismatch | Trạng thái nghiệp vụ có được bảo toàn không? |

Theo dõi cả giá trị hiện tại, xu hướng, mức tối đa và tuổi của transaction/event cũ nhất chưa apply. Cảnh báo nên gắn với ngưỡng nghiệp vụ và tốc độ tăng lag, không chỉ một ngưỡng byte cố định. Một lag nhỏ nhưng vượt deadline read-your-writes có thể nghiêm trọng hơn lag lớn ở một luồng báo cáo cho phép dữ liệu cũ lâu hơn.

## 14. Ví dụ: kiểm thử replica cho dịch vụ đặt hàng

Giả sử order service dùng một database primary và hai replica bất đồng bộ ở hai zone khác nhau. Một replica phục vụ truy vấn báo cáo; replica còn lại được cấu hình làm standby để promote. Yêu cầu nghiệp vụ là không mất đơn đã được xác nhận vượt quá RPO đã phê duyệt và các truy vấn đọc sau ghi của người dùng phải thấy đơn trong deadline xác định.

Nhóm chuẩn bị:

- Marker tăng dần cho mỗi đơn thử, kèm operation ID và idempotency key.
- Manifest độc lập lưu marker đã được client nhận xác nhận.
- Dashboard phân biệt receive, flush và apply lag của từng replica.
- Workload gồm tạo đơn, cập nhật trạng thái và truy vấn read-after-write.
- Metric CPU, I/O, network, queue và commit latency trên từng node.

**Bài A — baseline:** chạy tải ổn định, ghi thời điểm commit và thời điểm marker nhìn thấy ở mỗi replica. Xác định lag nền theo thời gian và vị trí log. Kiểm tra read-after-write có được route về primary hoặc chờ replica theo hợp đồng không.

**Bài B — burst write:** tăng tải ghi trong một khoảng xác định. Quan sát lag của standby và read replica. Nếu receive lag thấp nhưng apply lag tăng, bottleneck nằm ở replay/apply; nếu cả receive và apply cùng tăng, cần xem network hoặc tốc độ sinh log.

**Bài C — primary failure:** tiếp tục ghi marker rồi làm primary mất kết nối. Hệ thống chọn standby có vị trí dữ liệu phù hợp, fencing primary cũ và mở quyền ghi ở node mới. Sau promotion, so sánh marker đã ACK với marker tồn tại. Ghi nhận transaction bị thiếu và tính RPO thực tế theo định nghĩa nghiệp vụ.

**Bài D — replica quay lại:** cho primary cũ kết nối trở lại. Không đưa nó vào pool ngay. Xác định timeline, đồng bộ lại hoặc re-seed, kiểm tra checksum và quyền ghi. Chỉ khi replica đã đáp ứng tiêu chí readiness mới cho phép tham gia vai trò dự kiến.

Nếu API tạo đơn tiếp tục trả thành công nhưng marker mới nhất không xuất hiện sau failover, bài thử không đạt yêu cầu dữ liệu dù thời gian phục hồi dịch vụ tốt. Nếu read replica báo lag thấp nhưng người dùng vẫn đọc phiên bản cũ quá deadline, cần kiểm tra đường đọc, cache và consistency semantics.

## 15. Quy trình đánh giá đồng bộ và lag

1. **Xác định yêu cầu dữ liệu:** chọn luồng nghiệp vụ, consistency model, read-your-writes, deadline hội tụ và RPO.
2. **Mô tả kiến trúc replication:** primary/replica, sync mode, quorum, log/event transport, apply và đường đọc.
3. **Định nghĩa mốc đo:** commit ACK, send, receive, flush, apply và visible.
4. **Chuẩn bị marker và oracle:** tạo ID/sequence duy nhất và manifest độc lập cho transaction đã xác nhận.
5. **Đo baseline:** thu lag theo nhiều chiều, throughput, tài nguyên, read-after-write và dữ liệu ban đầu.
6. **Chạy workload:** thử tải ổn định, burst, soak và truy vấn đọc đồng thời.
7. **Tiêm lỗi:** làm suy giảm mạng, giới hạn tài nguyên, dừng replica hoặc làm primary lỗi trong phạm vi kiểm soát.
8. **Đo catch-up và failover:** ghi vị trí log, thời gian truyền/apply, candidate promotion và quyền ghi.
9. **Đối soát:** kiểm tra marker, transaction đã ACK, missing/duplicate record, checksum và bất biến nghiệp vụ.
10. **Báo cáo:** so sánh với SLO/RPO, nêu giới hạn, sai lệch và hành động khắc phục.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chốt consistency và RPO] --> B[Mô tả replication path]
    B --> C[Thiết lập marker và oracle]
    C --> D[Đo baseline receive/flush/apply]
    D --> E[Chạy workload và fault injection]
    E --> F[Đo lag, catch-up và promotion]
    F --> G[Đối chiếu marker và dữ liệu nghiệp vụ]
    G --> H{RPO và consistency đạt?}
    H -->|Có| I[Lưu bằng chứng]
    H -->|Không| J[Phân tích gap và khắc phục]
```

## 16. Những sai lầm thường gặp

- **Coi mọi replica đều đồng bộ:** mỗi replica có thể có receive, flush và apply position khác nhau.
- **Chỉ nhìn một metric lag:** lag theo thời gian, byte, event và visibility đo các khía cạnh khác nhau.
- **Coi lag thấp là RPO đạt:** chỉ đối chiếu dữ liệu sau failover/restore mới chứng minh được dữ liệu có thể phục hồi.
- **Coi synchronous luôn có bảo đảm giống nhau:** cần đọc chính xác điều kiện ACK và durability semantics.
- **Coi read replica là backup:** lỗi logic và xóa nhầm có thể được nhân bản.
- **Chỉ đo lag trung bình:** một partition hoặc replica quan trọng có thể bị kẹt.
- **Không phân biệt receive với apply lag:** log đã đến nhưng dữ liệu có thể chưa nhìn thấy qua truy vấn.
- **Không tính clock skew:** timestamp giữa node có thể tạo lag âm hoặc số đo sai.
- **Promote replica mà không kiểm tra timeline/quorum:** có thể chọn node cũ hoặc tạo split-brain.
- **Cho node cũ ghi lại ngay sau khi mạng hồi phục:** có thể phát sinh hai primary hoặc dữ liệu phân nhánh.
- **Không kiểm tra read-after-write:** dịch vụ có thể sẵn sàng nhưng trả dữ liệu stale ngoài hợp đồng.
- **Không đối chiếu transaction nghiệp vụ:** row có thể tồn tại nhưng payment, inventory hoặc event liên quan bị thiếu.

## 17. Tiêu chí hoàn tất và báo cáo

Một bài kiểm thử đồng bộ replica có thể xem xét lại cần ghi:

1. Vai trò từng replica, vị trí triển khai và failure domain.
2. Replication mode, điều kiện ACK, quorum và durability semantics.
3. Consistency contract, read-after-write, bounded staleness và deadline hội tụ.
4. Định nghĩa receive, flush, apply và visibility lag cùng đơn vị đo.
5. Workload, dataset, marker/sequence, manifest và nguồn oracle độc lập.
6. Baseline, lag theo replica/partition, throughput, resource saturation và xu hướng backlog.
7. Kết quả network impairment, burst, soak, primary failure, promotion và catch-up.
8. Transaction đã ACK bị thiếu, dữ liệu trùng, checksum mismatch và kết quả đối soát nghiệp vụ.
9. RTO/RPO thực tế, giới hạn telemetry, clock skew và các giả định chưa kiểm chứng.
10. Hành động khắc phục, owner và tiêu chí chạy lại.

Không kết luận “replica đồng bộ” chỉ vì trạng thái cluster báo healthy hoặc lag tổng bằng 0 tại một thời điểm. Cần chỉ rõ mốc dữ liệu đã đồng bộ, loại lag đã đo, phạm vi replica/partition và bằng chứng từ transaction marker. Nếu chưa thực hiện promotion hoặc restore, báo cáo chỉ có thể kết luận về tín hiệu lag quan sát được, chưa chứng minh RPO thực tế.

Đồng bộ trạng thái và độ trễ của bản sao quyết định liệu một replica có thể phục vụ dữ liệu mới, tiếp quản an toàn hoặc khôi phục giao dịch sau sự cố hay không. Khi phân biệt receive, flush, apply và visibility; đo lag theo nhiều chiều; kiểm tra consistency contract; và đối chiếu marker đã ACK sau failover, nhóm có thể xác định chính xác khoảng thiếu dữ liệu và đưa ra bằng chứng đáng tin cậy cho mục tiêu RPO.
