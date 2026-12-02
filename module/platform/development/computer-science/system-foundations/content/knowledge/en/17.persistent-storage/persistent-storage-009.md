# Snapshot, sao lưu và bản sao dự phòng phục vụ các mục đích khác nhau

Một hệ thống lưu trữ cần giữ dữ liệu an toàn trước nhiều loại sự cố: thao tác xóa nhầm, cập nhật phần mềm lỗi, hỏng thiết bị, lỗi ứng dụng, ransomware hoặc mất cả một trung tâm dữ liệu. Ba kỹ thuật thường được nhắc tới là **snapshot**, **backup** và **replica**. Cả ba đều tạo ra một dạng bản sao hoặc trạng thái có thể quay lại, nhưng chúng giải quyết những vấn đề khác nhau.

**Snapshot** ghi lại trạng thái dữ liệu tại một thời điểm để có thể xem hoặc quay lại trạng thái đó nhanh chóng. **Backup** tạo bản sao được quản lý để khôi phục dữ liệu sau khi bản chính bị mất, hỏng hoặc bị xâm phạm. **Replica** duy trì một bản dữ liệu khác được cập nhật từ nguồn nhằm tăng tính sẵn sàng, hỗ trợ chuyển đổi dự phòng hoặc mở rộng đọc. Snapshot không mặc nhiên là backup; replica không mặc nhiên bảo vệ khỏi xóa nhầm hay dữ liệu hỏng.

Bài học thuộc chương **Lưu trữ bền vững** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối filesystem, storage, database, replication và khôi phục thảm họa để chọn đúng cơ chế theo mục tiêu. Một thiết kế bền vững thường kết hợp cả ba, đồng thời kiểm tra khả năng restore thay vì chỉ đếm số bản sao đang tồn tại.

Sau bài này, bạn có thể:

- Phân biệt snapshot, backup và replica theo mục đích, thời điểm và failure domain.
- Giải thích snapshot copy-on-write, redirect-on-write và các giới hạn về tính nhất quán.
- Phân biệt crash-consistent, filesystem-consistent và application-consistent snapshot.
- Mô tả backup full, incremental, differential và point-in-time recovery.
- Phân biệt synchronous replication và asynchronous replication.
- Giải thích replication lag, failover, split-brain và quorum ở mức khái niệm.
- Định nghĩa RPO và RTO từ yêu cầu nghiệp vụ.
- Thiết kế retention, immutable/offline/offsite backup và quy tắc 3-2-1-1-0.
- Lập kế hoạch khôi phục dữ liệu và kiểm thử restore định kỳ.
- Chọn cách phối hợp snapshot, backup và replica cho một hệ thống cụ thể.

## 1. Ba kỹ thuật, ba mục tiêu

Snapshot, backup và replica đều tạo ra trạng thái dữ liệu thứ hai, nhưng khác nhau ở câu hỏi mà chúng trả lời.

| Kỹ thuật | Câu hỏi chính | Mục tiêu điển hình |
| --- | --- | --- |
| Snapshot | Có thể quay lại trạng thái tại thời điểm trước không? | Rollback nhanh, tạo checkpoint, kiểm tra thay đổi |
| Backup | Có thể khôi phục sau khi bản chính hoặc môi trường chính bị mất không? | Phục hồi do xóa, hỏng, ransomware hoặc thảm họa |
| Replica | Có bản đang cập nhật để tiếp tục phục vụ khi nguồn gặp sự cố không? | Availability, failover, phân phối tải đọc |

### 1.1. Snapshot lưu lại một điểm trong thời gian

Snapshot biểu diễn trạng thái của một volume, filesystem, máy ảo, database hoặc tập dữ liệu tại một thời điểm xác định. Nó thường được tạo nhanh nhờ ghi lại metadata và chỉ giữ các block thay đổi thay vì sao chép toàn bộ dữ liệu ngay lập tức.

Snapshot hữu ích trước khi nâng cấp hệ điều hành, thay đổi schema, triển khai ứng dụng hoặc chạy một thao tác có rủi ro. Nếu thay đổi thất bại, có thể quay về trạng thái trước đó nhanh hơn việc phục hồi từ một bản backup lớn.

### 1.2. Backup là bản sao để phục hồi

Backup là bản sao được tạo, lưu giữ và quản lý theo chính sách phục hồi. Một backup tốt có thể được khôi phục ngay cả khi hệ thống nguồn, storage pool hoặc tài khoản quản trị của nguồn đã bị xâm phạm.

Backup cần có lịch chạy, retention, kiểm tra tính toàn vẹn, quyền truy cập riêng và quy trình restore đã thử nghiệm. Chỉ có một file được copy nhưng không biết cách giải mã, không có catalog hoặc thiếu một phần phụ thuộc thì chưa phải chiến lược backup đáng tin cậy.

### 1.3. Replica giữ bản dữ liệu cập nhật

Replica nhận các thay đổi từ nguồn theo cơ chế đồng bộ hoặc bất đồng bộ. Nó có thể phục vụ đọc, trở thành primary khi failover hoặc giúp hệ thống tiếp tục hoạt động khi một node/zone gặp sự cố.

Replica thường nhận cả thay đổi hợp lệ lẫn thay đổi không mong muốn. Nếu người dùng xóa nhầm bảng, ứng dụng ghi dữ liệu sai hoặc ransomware mã hóa file, thay đổi đó có thể được truyền sang replica.

### 1.4. Một bản sao có thể phục vụ nhiều mục tiêu, nhưng phải chứng minh được

Snapshot có thể được dùng làm nguồn tạo backup. Replica có thể được backup độc lập. Một snapshot lưu ở storage khác có thể góp phần vào kế hoạch phục hồi. Tuy nhiên, tên gọi hoặc việc có thêm một bản dữ liệu không tự chứng minh rằng nó độc lập, nhất quán hay có thể restore.

## 2. Snapshot hoạt động như thế nào?

Snapshot ghi nhận trạng thái dữ liệu tại một thời điểm logic. Cách triển khai phụ thuộc storage array, filesystem, volume manager, hypervisor hoặc database.

### 2.1. Copy-on-write

Với **copy-on-write (COW)**, snapshot giữ lại nội dung block cũ trước khi block đó bị ghi đè. Sau khi snapshot được tạo, khi nguồn muốn thay đổi block:

1. Hệ thống đọc hoặc bảo toàn nội dung cũ của block.
2. Ghi bản cũ vào vùng lưu trữ snapshot.
3. Cập nhật block hiện hành.
4. Metadata snapshot tiếp tục trỏ tới nội dung cũ tại thời điểm chụp.

```text
Trước snapshot:
  Volume: [A] [B] [C] [D]

Tạo snapshot S1:
  S1 tham chiếu trạng thái [A] [B] [C] [D]

Sau đó ứng dụng ghi block B:
  Snapshot S1: [A] [B-cũ] [C] [D]
  Volume hiện tại: [A] [B-mới] [C] [D]
```

COW có thể làm tăng chi phí ghi khi lần đầu thay đổi một block sau snapshot, vì cần bảo toàn bản cũ trước. Hiệu năng phụ thuộc thiết kế metadata, kích thước block, số snapshot và tốc độ thay đổi dữ liệu.

### 2.2. Redirect-on-write

Với **redirect-on-write (ROW)**, hệ thống không ghi đè block cũ. Thay đổi được ghi vào block mới, rồi metadata được cập nhật để trạng thái hiện tại trỏ tới vị trí mới; snapshot vẫn trỏ tới block cũ.

```text
Trạng thái ban đầu:
  Metadata hiện tại -> [A] [B] [C] [D]
  Snapshot S1      -> [A] [B] [C] [D]

Ghi block B mới:
  Metadata hiện tại -> [A] [B-mới] [C] [D]
  Snapshot S1      -> [A] [B-cũ]  [C] [D]
```

ROW tránh bước copy block cũ trước khi ghi, nhưng có thể tạo phân mảnh hoặc yêu cầu metadata phức tạp. COW và ROW là hai họ kỹ thuật phổ biến; triển khai cụ thể có thể kết hợp nhiều cơ chế.

### 2.3. Snapshot thường không phải bản sao độc lập hoàn chỉnh

Nhiều snapshot chỉ giữ metadata và các block thay đổi trong cùng storage pool hoặc cùng hệ thống với nguồn. Nếu thiết bị, pool hoặc tài khoản quản trị bị mất, cả volume lẫn snapshot có thể cùng mất.

Snapshot phụ thuộc vào:

- Storage pool hoặc filesystem chứa block.
- Metadata và chuỗi snapshot trước đó.
- Hệ thống điều khiển snapshot.
- Khả năng đọc định dạng và khóa mã hóa.
- Quyền truy cập của tài khoản quản trị.

Vì vậy, snapshot cục bộ rất hữu ích cho rollback nhanh nhưng không thay thế một bản backup độc lập ở failure domain khác.

### 2.4. Snapshot chain và retention

Một số hệ thống lưu snapshot theo chuỗi hoặc theo quan hệ cha-con. Xóa snapshot cũ có thể làm hệ thống phải hợp nhất block, cập nhật metadata hoặc giữ lại dữ liệu được snapshot mới tham chiếu.

Không nên xóa file hoặc block nền bằng thao tác thủ công. Hãy dùng giao diện quản lý của storage và hiểu tác động của việc xóa, merge hoặc consolidate snapshot.

Snapshot giữ càng lâu thì lượng block khác biệt có thể càng lớn. Nếu workload thay đổi nhiều, snapshot lâu ngày có thể chiếm dung lượng đáng kể và làm tăng chi phí quản lý.

## 3. Tính nhất quán của snapshot

Snapshot tại một thời điểm vật lý chưa chắc là trạng thái hợp lệ ở mức ứng dụng. Cần xác định snapshot được chụp ở cấp nào và ứng dụng đã được chuẩn bị ra sao.

### 3.1. Crash-consistent

**Crash-consistent snapshot** giống trạng thái có thể còn lại nếu máy mất điện đột ngột tại thời điểm chụp. Các block được ghi ở một thời điểm gần nhau, nhưng ứng dụng có thể chưa hoàn tất transaction hoặc chưa flush toàn bộ dữ liệu liên quan.

Filesystem hoặc database có thể cần journal/WAL recovery khi khởi động. Cơ chế này có thể đưa dữ liệu về trạng thái nhất quán theo quy tắc riêng, nhưng không bảo đảm snapshot đại diện cho một transaction boundary do ứng dụng chủ động chọn.

### 3.2. Filesystem-consistent

Filesystem-consistent snapshot được phối hợp với filesystem để dữ liệu và metadata ở trạng thái có thể mount hoặc phục hồi theo cơ chế filesystem. Có thể cần freeze/quiesce filesystem trong thời gian ngắn để tạo điểm chụp nhất quán.

Filesystem-consistent không đồng nghĩa mọi ứng dụng đang ghi lên filesystem đều đã hoàn tất transaction. Database hoặc ứng dụng riêng vẫn có thể cần hook hoặc checkpoint.

### 3.3. Application-consistent

**Application-consistent snapshot** được tạo sau khi ứng dụng phối hợp để đưa dữ liệu về điểm nhất quán. Ví dụ:

- Database flush/checkpoint hoặc dùng backup API.
- Ứng dụng tạm dừng ghi trong khoảng ngắn.
- Filesystem được freeze sau khi application đã flush.
- Các volume liên quan được snapshot trong một nhóm có tính nguyên tử theo khả năng nền tảng.

Với database, snapshot ở mức volume có thể cần kết hợp WAL hoặc transaction log để phục hồi đúng. Cần tuân theo quy trình backup/snapshot của database thay vì giả định chụp ổ đĩa là đủ.

### 3.4. Snapshot nhiều volume

Một ứng dụng có thể lưu data file, log và metadata trên nhiều volume. Nếu từng volume được snapshot tại các thời điểm khác nhau, tập snapshot có thể không tương ứng với cùng một thời điểm logic.

Hãy dùng cơ chế group snapshot hoặc application quiescing được nền tảng hỗ trợ, và xác minh cách phục hồi toàn bộ tập volume.

## 4. Backup: bản sao để khôi phục

Backup nhằm khôi phục dữ liệu sau khi dữ liệu nguồn bị xóa, ghi sai, hỏng hoặc không còn truy cập được. Bản backup cần được quản lý như một tài sản độc lập.

### 4.1. Full backup

**Full backup** sao chép toàn bộ phạm vi dữ liệu được chọn tại thời điểm chạy. Restore thường đơn giản hơn vì không cần ghép nhiều bản tăng dần.

Đổi lại, full backup tiêu tốn thời gian, băng thông và dung lượng. Nhiều hệ thống dùng full backup định kỳ rồi xen kẽ incremental hoặc differential.

### 4.2. Incremental backup

**Incremental backup** lưu những thay đổi kể từ lần backup trước đó, có thể là full hoặc incremental gần nhất tùy công cụ.

Ưu điểm:

- Mỗi lần chạy thường nhỏ hơn full backup.
- Giảm lượng dữ liệu phải truyền và lưu cho các chu kỳ thường xuyên.

Nhược điểm:

- Restore có thể cần full backup và tất cả incremental trong chuỗi.
- Một mắt xích bị hỏng hoặc thiếu có thể làm điểm phục hồi phía sau không dùng được.
- Cần quản lý catalog và thứ tự ghép chuỗi chính xác.

### 4.3. Differential backup

**Differential backup** lưu các thay đổi kể từ full backup gần nhất. Mỗi differential sau đó có thể lớn dần cho tới lần full tiếp theo.

Restore thường cần full backup và differential được chọn, nên chuỗi phụ thuộc ít mắt xích hơn incremental liên tiếp. Đổi lại, dung lượng differential có thể tăng theo thời gian.

### 4.4. So sánh các kiểu backup

| Kiểu | Dữ liệu lưu | Thành phần thường cần khi restore | Đánh đổi |
| --- | --- | --- | --- |
| Full | Toàn bộ phạm vi | Một full set | Dễ restore hơn, tốn tài nguyên tạo |
| Incremental | Thay đổi kể từ backup trước | Full + chuỗi incremental cần thiết | Tiết kiệm khi backup, restore phức tạp hơn |
| Differential | Thay đổi kể từ full gần nhất | Full + differential được chọn | Restore ít mắt xích hơn, bản differential lớn dần |

Tên gọi và cách tính thay đổi có thể khác giữa các sản phẩm. Cần đọc tài liệu công cụ và kiểm tra chuỗi restore thực tế.

### 4.5. Logical và physical backup

Với database:

- **Logical backup** xuất schema và dữ liệu ở mức đối tượng hoặc câu lệnh logic. Nó linh hoạt khi chuyển phiên bản hoặc nền tảng, nhưng restore lớn có thể chậm.
- **Physical backup** sao chép file dữ liệu hoặc block ở định dạng của database engine. Nó thường phù hợp khôi phục hệ thống lớn nhanh hơn, nhưng phụ thuộc phiên bản, cấu trúc và quy trình engine.

Một số hệ quản trị hỗ trợ backup online và point-in-time recovery bằng cách kết hợp full/base backup với transaction log hoặc WAL. Hãy dùng công cụ native của database để bảo đảm consistency.

## 5. Point-in-time recovery

**Point-in-time recovery (PITR)** khôi phục hệ thống về một thời điểm cụ thể thay vì chỉ về thời điểm của bản full backup gần nhất.

### 5.1. Cách hoạt động khái quát

Một quy trình database PITR thường kết hợp:

1. Một base/full backup hợp lệ.
2. Các transaction log hoặc WAL phát sinh sau base backup.
3. Khôi phục base backup.
4. Phát lại log tới thời điểm mục tiêu.
5. Mở database ở trạng thái đã chọn và xác minh dữ liệu.

```mermaid
flowchart LR
    A["Full/base backup"] --> B["WAL / transaction logs"]
    B --> C["Khôi phục base"]
    C --> D["Replay log tới thời điểm T"]
    D --> E["Database tại T"]
```

PITR hữu ích khi một thao tác xóa hoặc cập nhật sai xảy ra lúc 14:35 và cần khôi phục dữ liệu tới ngay trước sự kiện đó. Phải có log liên tục và được lưu giữ đầy đủ từ base backup tới thời điểm mục tiêu.

### 5.2. Chọn thời điểm phục hồi

Khôi phục toàn bộ database tới thời điểm trước lỗi có thể làm mất các transaction hợp lệ xảy ra sau thời điểm đó. Trong một số trường hợp, có thể restore vào môi trường riêng, trích xuất các record cần thiết rồi đưa trở lại hệ thống hiện hành theo quy trình nghiệp vụ.

Không nên replay log qua một transaction gây lỗi nếu mục tiêu là tránh chính thay đổi đó. Cần xác định thời điểm và transaction boundary chính xác.

### 5.3. PITR không thay thế backup

Log không tự đủ để khôi phục nếu base backup bị hỏng hoặc thiếu. Cần kiểm tra cả base backup, log chain, catalog, khóa và phiên bản công cụ.

## 6. Replica và replication

**Replication** là quá trình truyền thay đổi từ nguồn sang một hoặc nhiều bản sao. Replica có thể nằm trên cùng máy, cùng rack, khác zone hoặc khác region; vị trí quyết định loại sự cố mà nó có thể chịu được.

### 6.1. Mục đích của replica

- Duy trì khả năng phục vụ khi node chính gặp sự cố.
- Tăng availability bằng failover.
- Phân phối truy vấn đọc sang read replica.
- Đưa dữ liệu tới vị trí địa lý gần người dùng.
- Hỗ trợ bảo trì hoặc nâng cấp với thời gian gián đoạn thấp hơn.

Replica được thiết kế để theo kịp dữ liệu nguồn, vì vậy nó thường không giữ lịch sử độc lập đủ lâu để quay về trước một thao tác sai.

### 6.2. Synchronous replication

Với **synchronous replication**, thao tác ghi chỉ được xác nhận sau khi điều kiện đồng bộ đã được đáp ứng ở replica hoặc quorum theo thiết kế.

Ưu điểm:

- Có thể giảm lượng dữ liệu mất khi primary gặp sự cố đột ngột.
- Có thể bảo đảm các write đã được xác nhận tồn tại trên số bản sao yêu cầu, theo semantics của hệ thống.

Đánh đổi:

- Thêm độ trễ mạng và thời gian chờ xác nhận.
- Nếu replica hoặc liên kết không sẵn sàng, write có thể bị chặn hoặc hệ thống giảm availability.
- Phải xác định rõ ack có nghĩa dữ liệu đã bền vững ở đâu và bao nhiêu bản sao.

Synchronous không tự động bảo đảm zero data loss trong mọi tình huống. Kết quả phụ thuộc quorum, failure domain, durability của từng node và cách hệ thống xử lý split-brain.

### 6.3. Asynchronous replication

Với **asynchronous replication**, primary có thể xác nhận write trước khi replica nhận hoặc lưu bền vững thay đổi đó.

Ưu điểm:

- Giảm độ trễ write so với chờ replica từ xa.
- Có thể tiếp tục ghi khi replica hoặc liên kết tạm thời chậm.

Đánh đổi:

- Replica có thể bị trễ (*replication lag*).
- Nếu primary mất trước khi log được truyền, các write gần nhất có thể mất khi promote replica.
- Read từ replica có thể trả dữ liệu cũ hơn primary.

### 6.4. So sánh

| Đặc điểm | Synchronous | Asynchronous |
| --- | --- | --- |
| Xác nhận write | Chờ điều kiện replica/quorum | Có thể xác nhận trước khi replica bắt kịp |
| Write latency | Thường cao hơn | Thường thấp hơn |
| Rủi ro mất write mới nhất khi primary hỏng | Có thể thấp hơn theo semantics đã cấu hình | Có thể cao hơn do replication lag |
| Availability khi link/replica lỗi | Có thể bị ảnh hưởng | Primary thường vẫn có thể tiếp tục ghi |
| Read replica | Có thể gần primary hơn nhưng vẫn phụ thuộc hệ thống | Có thể stale do lag |

### 6.5. Replication lag

Replication lag là khoảng trễ giữa thay đổi ở nguồn và thời điểm replica áp dụng hoặc hiển thị thay đổi đó. Lag có thể tăng do network, tốc độ ghi, apply throughput, lock hoặc replica quá tải.

Nếu ứng dụng đọc ngay sau khi ghi nhưng đọc từ replica bất đồng bộ, nó có thể chưa thấy thay đổi vừa thực hiện. Ứng dụng cần chính sách read-your-writes, sticky session, đọc từ primary hoặc chờ replica catch up tùy yêu cầu consistency.

## 7. Failover, quorum và split-brain

Replica hỗ trợ availability khi có sự cố, nhưng chuyển đổi dự phòng phải tránh hai node cùng nhận quyền ghi primary.

### 7.1. Failover

**Failover** là chuyển vai trò phục vụ từ node chính sang node dự phòng khi điều kiện kích hoạt được thỏa mãn. Có thể là:

- Manual failover do người vận hành chủ động.
- Automatic failover do hệ thống giám sát phát hiện primary không còn khả dụng.

Failover cần kiểm tra replica có đủ dữ liệu, đã apply log tới đâu, có thể nhận traffic và có đủ capacity không.

### 7.2. Failback

**Failback** đưa hệ thống trở lại topology hoặc node ban đầu sau khi sự cố được xử lý. Việc này cần đồng bộ dữ liệu ngược, xác định node nào là nguồn sự thật và thực hiện chuyển vai trò có kiểm soát.

Không nên đơn giản khởi động lại primary cũ rồi cho nó nhận write ngay; nó có thể đã stale so với primary mới.

### 7.3. Quorum

Trong một cụm nhiều node, **quorum** là số phiếu tối thiểu cần có để đưa ra quyết định hoặc xác nhận trạng thái theo giao thức. Quorum giúp tránh một nhóm node nhỏ tự nhận quyền lãnh đạo khi mạng bị phân vùng.

Ví dụ cụm 3 node có thể yêu cầu 2 phiếu để bầu leader. Nếu mạng chia thành nhóm 2 và nhóm 1, nhóm có 2 node có quorum; nhóm đơn lẻ không thể tự hợp thức hóa một leader khác theo quy tắc đó.

Quorum chỉ có ý nghĩa trong một giao thức được thiết kế đúng; không phải cứ có ba bản sao là tự động an toàn.

### 7.4. Split-brain

**Split-brain** xảy ra khi hai node hoặc hai nhóm node cùng tin rằng mình là primary và nhận ghi độc lập. Khi kết nối được khôi phục, dữ liệu có thể xung đột và khó hợp nhất.

Các biện pháp phòng ngừa có thể gồm:

- Quorum/consensus để bầu một leader.
- Fencing hoặc STONITH để ngăn node cũ tiếp tục ghi.
- Lease/epoch/term để phân biệt quyền lãnh đạo cũ và mới.
- Quy trình failover có xác minh trạng thái và fencing.

Fencing rất quan trọng trong một số hệ thống shared storage: chỉ chuyển quyền primary sau khi chắc chắn node cũ không còn khả năng ghi vào dữ liệu dùng chung.

## 8. Vì sao replica không thay thế backup?

Replication ưu tiên giữ bản sao gần với trạng thái hiện tại. Đó là điều tốt cho failover nhưng cũng là rủi ro khi thay đổi sai được truyền sang bản sao.

### 8.1. Xóa nhầm được nhân bản

Nếu người quản trị xóa một bảng trên primary, lệnh xóa có thể được replica áp dụng gần như ngay sau đó. Khi failover sang replica, bảng vẫn đã bị xóa.

### 8.2. Dữ liệu hỏng logic được nhân bản

Một bug ghi sai dữ liệu hoặc migration làm biến đổi hàng loạt record có thể được replication chuyển tới tất cả replica. Replica vẫn khỏe về mặt hạ tầng nhưng nội dung đã sai.

### 8.3. Ransomware và credential bị xâm phạm

Nếu attacker có quyền ghi hoặc xóa trên nguồn và replica dùng cùng miền quyền, thao tác mã hóa hoặc xóa có thể lan sang replica. Replica cùng tài khoản quản trị hoặc cùng vùng mạng có thể không bảo vệ được trước việc xâm phạm credential.

### 8.4. Bảng so sánh theo sự cố

| Sự cố | Snapshot gần nhất | Backup độc lập | Replica đang cập nhật |
| --- | --- | --- | --- |
| Deploy lỗi cần rollback nhanh | Thường hữu ích | Có thể khôi phục nhưng chậm hơn | Không nhất thiết giúp |
| Xóa nhầm được phát hiện muộn | Hữu ích nếu còn snapshot trước khi xóa | Hữu ích nếu retention còn bản sạch | Thường đã nhân bản thao tác xóa |
| Storage nguồn hỏng hoàn toàn | Có thể mất cùng nguồn | Hữu ích nếu ở failure domain khác | Hữu ích nếu replica độc lập và có thể promote |
| Ransomware có quyền vào cả nguồn và replica | Có thể bị xóa/mã hóa cùng nguồn | Có thể bảo vệ nếu immutable/offline và quyền tách biệt | Có nguy cơ nhận dữ liệu đã mã hóa |
| Primary ngừng hoạt động đột ngột | Không tự động phục vụ thay primary | Dùng để restore | Hỗ trợ failover |

## 9. Failure domain và vị trí lưu bản sao

Một bản sao chỉ bảo vệ được trước loại sự cố mà nó độc lập với nguồn.

### 9.1. Failure domain

Failure domain là phạm vi mà một sự cố có thể ảnh hưởng đồng thời tới nhiều thành phần. Ví dụ:

- Một ổ đĩa.
- Một storage array hoặc storage pool.
- Một máy chủ hoặc rack.
- Một availability zone.
- Một region hoặc trung tâm dữ liệu.
- Một tài khoản cloud hoặc miền quản trị.
- Một bộ credential hoặc hệ thống danh tính.

Snapshot trên cùng storage array có thể bảo vệ khỏi lỗi ứng dụng nhưng không nhất thiết bảo vệ khỏi mất array. Replica ở cùng zone có thể giúp khi một node hỏng nhưng không đủ khi cả zone mất.

### 9.2. Offsite

Offsite backup được lưu ở vị trí vật lý hoặc vùng hạ tầng khác để giảm rủi ro mất cùng nguồn. Tuy nhiên, khác region nhưng dùng cùng tài khoản và cùng credential quản trị vẫn có thể bị xóa bởi một sự cố bảo mật.

### 9.3. Offline và immutable

- **Offline backup:** bản sao được ngắt kết nối hoặc không thể truy cập thường xuyên từ hệ thống nguồn.
- **Immutable backup:** bản sao bị khóa chống sửa/xóa trong một thời gian hoặc theo chính sách lưu trữ.

Immutable không có nghĩa dữ liệu không thể bị mất trong mọi tình huống. Cần bảo vệ quyền thay đổi retention, tài khoản quản trị, khóa mã hóa và quy trình xóa sau khi hết thời hạn.

### 9.4. 3-2-1-1-0

Quy tắc thực hành phổ biến:

- 3 bản dữ liệu: bản chính và ít nhất hai bản sao.
- 2 loại phương tiện hoặc hệ thống lưu trữ khác nhau.
- 1 bản ở offsite.
- 1 bản offline hoặc immutable.
- 0 lỗi backup chưa được phát hiện thông qua kiểm tra/verify và thử restore.

Đây là hướng dẫn thiết kế, không phải công thức bảo đảm tuyệt đối. Hệ thống cần điều chỉnh theo mức quan trọng, chi phí, compliance và khả năng phục hồi.

## 10. RPO và RTO

Backup và replica cần được đánh giá bằng mục tiêu phục hồi, không chỉ dung lượng hay số lượng bản sao.

### 10.1. RPO — Recovery Point Objective

**RPO** là lượng dữ liệu tối đa mà tổ chức chấp nhận mất, thường biểu diễn bằng thời gian tính từ thời điểm sự cố tới điểm dữ liệu phục hồi gần nhất.

Ví dụ RPO 15 phút nghĩa là kế hoạch cần cho phép khôi phục dữ liệu với khoảng mất dữ liệu không vượt quá 15 phút trong kịch bản đã xác định.

RPO ảnh hưởng tới:

- Tần suất backup.
- Tần suất hoặc kiểu replication.
- Tần suất archive transaction log.
- Khả năng lưu trữ log liên tục.
- Cách kiểm tra replication lag.

### 10.2. RTO — Recovery Time Objective

**RTO** là thời gian tối đa mục tiêu để khôi phục dịch vụ hoặc quy trình nghiệp vụ sau sự cố.

RTO bao gồm nhiều bước: phát hiện, quyết định, cấp tài nguyên, restore hoặc failover, kiểm tra tính đúng đắn, chuyển traffic và xác nhận ứng dụng hoạt động.

Replica có thể rút ngắn RTO khi failover tự động và đã kiểm thử. Restore từ backup lớn có thể cần nhiều thời gian để truyền, giải nén, replay log và xác minh.

### 10.3. Ví dụ yêu cầu

| Hệ thống | RPO giả định | RTO giả định | Hướng thiết kế |
| --- | ---: | ---: | --- |
| Cache có thể tái tạo | 1 giờ | 2 giờ | Snapshot tùy nhu cầu, tái tạo từ nguồn |
| File nội bộ | 4 giờ | 8 giờ | Backup định kỳ, bản offsite |
| Database đơn hàng | 5 phút | 30 phút | Backup + log/PITR + replica |
| Giao dịch thanh toán | Gần 0 theo yêu cầu đã định nghĩa | Vài phút | Replication/quorum phù hợp + backup độc lập + quy trình đối soát |

Các giá trị là ví dụ. RPO/RTO phải được thống nhất với chủ sở hữu nghiệp vụ và kiểm chứng bằng diễn tập.

### 10.4. RPO/RTO không tự nói lên tính đúng đắn

Khôi phục trong 5 phút nhưng đưa dữ liệu sai trở lại không phải phục hồi thành công. Tiêu chí phục hồi cần bao gồm tính toàn vẹn, consistency, quyền truy cập và khả năng tiếp tục nghiệp vụ.

## 11. Chính sách backup và retention

Một bản backup chỉ hữu ích khi còn tồn tại tại thời điểm cần phục hồi và có thể truy cập được.

### 11.1. Lịch backup

Chọn lịch theo tốc độ thay đổi dữ liệu và RPO:

- Full backup theo ngày/tuần tùy kích thước và khả năng vận hành.
- Incremental hoặc differential theo chu kỳ ngắn hơn.
- Transaction log/WAL archive liên tục hoặc thường xuyên cho PITR.
- Snapshot ngắn hạn trước thay đổi lớn để rollback nhanh.

Không nên dùng lịch backup theo thói quen nếu nó không đáp ứng RPO. Dữ liệu thay đổi nhanh có thể cần log liên tục thay vì chỉ full backup mỗi đêm.

### 11.2. Retention

Retention quy định thời gian giữ từng loại bản sao:

- Snapshot theo giờ/ngày để rollback gần.
- Backup ngày/tuần để phục hồi sự cố gần đây.
- Backup tháng/quý để đáp ứng kiểm toán hoặc yêu cầu lưu trữ dài hạn.
- Bản archive theo thời hạn pháp lý hoặc nghiệp vụ.

Retention quá ngắn có thể không còn bản sạch khi phát hiện lỗi muộn. Retention quá dài làm tăng chi phí và phạm vi dữ liệu nhạy cảm cần bảo vệ.

### 11.3. GFS retention

Một cách tổ chức phổ biến là Grandfather-Father-Son (GFS):

- Son: bản theo ngày.
- Father: bản theo tuần.
- Grandfather: bản theo tháng hoặc năm.

GFS giúp giữ nhiều độ phân giải thời gian khác nhau. Cần xác định lịch, ngày hết hạn, bản nào immutable và cách kiểm soát chi phí.

### 11.4. Mã hóa và quản lý khóa

Backup thường chứa dữ liệu nhạy cảm. Cần mã hóa khi truyền và khi lưu, giới hạn quyền đọc/ghi, audit truy cập và quản lý khóa độc lập với nơi lưu backup.

Nếu chỉ có một bản backup mã hóa nhưng mất khóa, dữ liệu vẫn không thể phục hồi. Nếu attacker chiếm quyền của cả nguồn và khóa backup, bản sao có thể bị xóa hoặc mã hóa lại. Cần bảo vệ key, credential và retention policy theo failure domain riêng.

## 12. Quy trình restore và kiểm thử

Backup chưa được kiểm thử restore chỉ chứng minh rằng một thao tác ghi đã chạy, không chứng minh hệ thống có thể phục hồi.

### 12.1. Kiểm tra tính toàn vẹn

Có thể kiểm tra:

- Checksum hoặc hash của file/segment.
- Catalog và metadata backup.
- Khả năng giải mã.
- Sự đầy đủ của full/incremental/differential chain.
- WAL/transaction log liên tục.
- Phiên bản database engine và công cụ restore.

Checksum phát hiện một số dạng hỏng dữ liệu nhưng không chứng minh database logic hợp lệ hoặc ứng dụng có thể sử dụng dữ liệu.

### 12.2. Restore test

Thực hiện restore vào môi trường cô lập:

1. Chọn một recovery point cụ thể.
2. Lấy đầy đủ backup, log, catalog và key.
3. Khôi phục vào storage/máy đích.
4. Replay log nếu cần.
5. Kiểm tra filesystem/database consistency.
6. Chạy truy vấn hoặc kiểm tra nghiệp vụ mẫu.
7. Đo thời gian restore và ghi lại sai lệch so với RTO.

### 12.3. Recovery drill

Recovery drill mô phỏng một sự cố thực tế: mất volume, xóa nhầm dữ liệu, hỏng database hoặc mất một zone. Bài diễn tập cần có vai trò, checklist, quyền truy cập, thứ tự hành động và tiêu chí kết thúc.

### 12.4. Kiểm tra restore có chọn lọc và toàn hệ thống

- File-level restore kiểm tra khả năng lấy lại một file hoặc thư mục.
- Database object restore kiểm tra bảng/schema hoặc record theo quy trình phù hợp.
- Full-system restore kiểm tra khả năng phục hồi toàn bộ dịch vụ cùng dependency.

Một file restore thành công không bảo đảm hệ thống phân tán có thể phục hồi đầy đủ. Cần thử theo mức độ quan trọng của hệ thống.

## 13. Ví dụ thiết kế: database đơn hàng

Giả sử một dịch vụ đơn hàng có database chính, read replica và yêu cầu RPO 5 phút, RTO 30 phút. Nhóm vận hành cũng cần rollback nhanh trước khi triển khai migration.

### 13.1. Snapshot cho rollback

Trước migration, tạo application-consistent snapshot theo quy trình database/storage hỗ trợ. Snapshot giúp quay lại trạng thái trước migration nếu migration thất bại ngay sau triển khai.

Snapshot này được giữ ngắn hạn và không được xem là bản bảo vệ duy nhất trước mất storage hoặc ransomware.

### 13.2. Backup cho phục hồi dữ liệu

- Full/physical backup định kỳ.
- Incremental hoặc differential theo chính sách.
- WAL/transaction log được archive đủ thường xuyên để đạt RPO.
- Bản backup được copy tới failure domain khác, có immutable retention.
- Catalog, khóa và hướng dẫn restore được bảo vệ riêng.

Nếu cần khôi phục về trước một transaction lỗi, dùng base backup cùng log để PITR tới thời điểm phù hợp.

### 13.3. Replica cho availability

Read replica nhận dữ liệu để phân phối truy vấn đọc. Một standby có thể được dùng cho failover theo cơ chế đồng bộ hoặc bất đồng bộ đã chọn.

Nhóm vận hành giám sát replication lag, trạng thái apply log, quorum và khả năng promote. Khi primary lỗi, failover cần xác định node có dữ liệu phù hợp và ngăn primary cũ tiếp tục ghi.

### 13.4. Ba cơ chế bổ trợ

```mermaid
flowchart TD
    P["Primary database"] --> S["Snapshot trước thay đổi"]
    P --> B["Backup + WAL archive"]
    P --> R["Standby / read replica"]
    S --> RS["Rollback nhanh"]
    B --> RB["Restore / PITR sau mất hoặc hỏng dữ liệu"]
    R --> RF["Failover / phân phối đọc"]
```

Mỗi nhánh cần kiểm tra riêng: snapshot có consistency không, backup có restore được không, replica có thể promote mà không split-brain không.

## 14. Chọn kỹ thuật theo tình huống

| Tình huống | Cơ chế ưu tiên | Lý do |
| --- | --- | --- |
| Cần quay lại trước khi cài bản cập nhật | Snapshot | Tạo điểm rollback nhanh |
| Người dùng xóa file và phát hiện sau vài ngày | Backup có retention phù hợp | Có lịch sử độc lập |
| Một node database hỏng và cần tiếp tục phục vụ | Replica + failover | Có bản cập nhật để chuyển vai trò |
| Ransomware chiếm quyền trên hệ thống nguồn | Immutable/offline backup, credential tách biệt | Giảm khả năng attacker sửa/xóa mọi bản |
| Cần khôi phục database trước một transaction lỗi | Backup + WAL/PITR | Chọn recovery point chính xác |
| Cần đọc gần người dùng ở nhiều vùng | Read replica | Phân phối truy vấn đọc |
| Mất cả availability zone | Replica/DR ở zone hoặc region khác và backup độc lập | Tách failure domain |

### 14.1. Câu hỏi quyết định

Trước khi chọn, hãy hỏi:

1. Cần rollback thay đổi hay phục hồi sau mất dữ liệu?
2. Sự cố nào cần chịu được: process, host, storage, zone, region hay credential compromise?
3. RPO và RTO là bao nhiêu?
4. Dữ liệu có cần application-consistent không?
5. Bản sao có độc lập với nguồn về storage, network, identity và quyền xóa không?
6. Có thể restore hoặc promote trong thời gian mục tiêu không?
7. Ai được phép tạo, xóa và thay đổi retention?

## 15. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Snapshot chính là backup.” | Snapshot thường phụ thuộc storage/metadata nguồn; backup cần bản sao và quy trình phục hồi độc lập. |
| “Replica bảo vệ khỏi xóa nhầm.” | Thay đổi xóa nhầm có thể được replication truyền sang replica. |
| “Có ba bản sao là đủ an toàn.” | Cần xét failure domain, quyền truy cập, tính nhất quán, retention và khả năng restore. |
| “Snapshot luôn nhất quán với ứng dụng.” | Có thể chỉ crash-consistent; database có thể cần checkpoint, WAL hoặc quiescing. |
| “Synchronous replication luôn không mất dữ liệu.” | Còn phụ thuộc quorum, durability, failure domain và semantics xác nhận write. |
| “Asynchronous replica luôn có thể promote ngay.” | Có thể lag và mất các write chưa được truyền; cần đánh giá recovery point. |
| “Backup chạy thành công nghĩa là restore được.” | Phải kiểm tra chain, key, catalog và thử restore thực tế. |
| “Incremental backup chỉ cần bản gần nhất.” | Thường cần full/base cùng chuỗi incremental phụ thuộc. |
| “Immutable backup không cần bảo vệ tài khoản.” | Credential và quyền thay đổi retention vẫn cần được tách biệt, kiểm soát. |
| “Failover và backup giải quyết cùng một việc.” | Failover ưu tiên availability; backup phục hồi dữ liệu sau mất/hỏng hoặc thay đổi sai. |
| “RPO là thời gian khôi phục dịch vụ.” | RPO giới hạn lượng dữ liệu có thể mất; RTO là thời gian mục tiêu để phục hồi dịch vụ. |
| “Restore một file là đủ chứng minh DR.” | Cần diễn tập toàn hệ thống và các dependency quan trọng theo kịch bản. |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Snapshot, backup và replica khác nhau ở mục tiêu nào?

**Trả lời:** Snapshot tạo điểm trạng thái để rollback nhanh; backup tạo bản sao phục hồi độc lập; replica duy trì dữ liệu cập nhật để availability, failover hoặc read scaling.

**Câu 2.** Vì sao snapshot trên cùng storage array không đủ thay backup?

**Trả lời:** Sự cố array hoặc quyền quản trị có thể làm mất cả volume lẫn snapshot; snapshot không nhất thiết độc lập về failure domain.

**Câu 3.** Copy-on-write bảo toàn block cũ như thế nào?

**Trả lời:** Trước khi ghi đè block sau snapshot, hệ thống lưu nội dung cũ vào vùng snapshot rồi mới cập nhật block hiện tại.

**Câu 4.** Phân biệt crash-consistent và application-consistent snapshot.

**Trả lời:** Crash-consistent giống trạng thái sau mất điện đột ngột; application-consistent được phối hợp với ứng dụng để tạo điểm chụp tại trạng thái logic hợp lệ hơn.

**Câu 5.** Incremental và differential backup khác nhau thế nào?

**Trả lời:** Incremental lưu thay đổi kể từ lần backup trước; differential lưu thay đổi kể từ full backup gần nhất.

**Câu 6.** Synchronous và asynchronous replication khác nhau về thời điểm xác nhận write ra sao?

**Trả lời:** Synchronous chờ điều kiện replica/quorum; asynchronous có thể xác nhận trước khi replica áp dụng thay đổi, nên có replication lag.

**Câu 7.** Vì sao replica không bảo vệ tốt trước ransomware hoặc xóa nhầm?

**Trả lời:** Vì thay đổi sai có thể được replication truyền sang replica; cần backup có lịch sử, immutable/offline và quyền tách biệt.

**Câu 8.** RPO và RTO là gì?

**Trả lời:** RPO giới hạn lượng dữ liệu có thể mất; RTO là thời gian mục tiêu để khôi phục dịch vụ hoặc quy trình.

**Câu 9.** Quorum giúp hạn chế split-brain như thế nào?

**Trả lời:** Quorum yêu cầu đủ phiếu để xác nhận quyết định hoặc leader, giúp một nhóm node thiếu đa số không tự nhận quyền ghi độc lập.

**Câu 10.** Điều gì chứng minh một backup có thể sử dụng khi sự cố xảy ra?

**Trả lời:** Có thể truy cập catalog và key, xác minh dữ liệu, khôi phục đầy đủ trong môi trường thử nghiệm, kiểm tra consistency và đạt mục tiêu RPO/RTO.

## Ghi nhớ

Snapshot, backup và replica phục vụ ba mục tiêu khác nhau. Snapshot tạo điểm trạng thái để rollback nhanh nhưng có thể phụ thuộc storage nguồn và cần consistency phù hợp. Backup là bản sao được giữ theo retention, tách failure domain và có quy trình restore được kiểm thử. Replica giữ dữ liệu cập nhật để failover hoặc phân phối đọc, nhưng có thể truyền cả thao tác xóa nhầm và dữ liệu hỏng.

Hãy thiết kế theo failure domain, consistency, RPO và RTO. Kết hợp snapshot ngắn hạn, backup độc lập có offline/immutable protection và replica phù hợp với yêu cầu availability. Bảo vệ catalog, khóa và credential; theo dõi replication lag; dùng quorum/fencing để tránh split-brain; kiểm thử restore và diễn tập phục hồi định kỳ. Một hệ thống chỉ thực sự có khả năng phục hồi khi bản sao có thể được khôi phục đúng dữ liệu trong thời gian đã cam kết.
