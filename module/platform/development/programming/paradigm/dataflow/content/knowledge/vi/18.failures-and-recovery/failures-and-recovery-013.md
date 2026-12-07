# Đánh đổi thời gian khôi phục, dung lượng lưu trữ và chi phí vận hành

## 1. Vì sao recovery luôn có chi phí?

Một graph Dataflow chạy lâu ngày sẽ tích lũy state, offset, checkpoint, log, metadata và các phiên bản output. Khi worker hoặc node gặp sự cố, hệ thống phải khôi phục trạng thái cần thiết, xác định input nào cần đọc lại, dựng lại operator state và tiếp tục phát output theo đúng hợp đồng xử lý.

Khôi phục nhanh thường cần chuẩn bị trước: checkpoint thường xuyên hơn, snapshot gần hơn, nhiều bản sao dữ liệu, storage có tốc độ đọc cao, worker dự phòng hoặc capacity dành riêng cho recovery. Những lựa chọn này tăng dung lượng, băng thông, compute hoặc công sức vận hành.

Ngược lại, giảm chi phí lưu trữ bằng cách giữ ít checkpoint, dùng storage rẻ hoặc chỉ dựa vào replay có thể làm thời gian khôi phục dài hơn. Nếu dữ liệu nguồn đã hết retention, snapshot quá cũ hoặc log bị mất, hệ thống thậm chí không thể khôi phục đến điểm nhất quán mong muốn.

Bài này thuộc chương **Lỗi và khôi phục** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích mối quan hệ giữa thời gian khôi phục, dung lượng lưu trữ và chi phí vận hành; lựa chọn checkpoint, snapshot, changelog, replay và replication; xây dựng mô hình ước lượng; rồi kiểm chứng bằng các kịch bản lỗi thực tế.

Sau bài học, bạn có thể:

1. Phân biệt RPO, RTO, recovery duration và time-to-catch-up.
2. Ước lượng dung lượng checkpoint, snapshot, changelog, source log và replica.
3. Giải thích đánh đổi giữa full checkpoint, incremental checkpoint và replay.
4. Chọn checkpoint interval, retention và replication theo mức quan trọng của workload.
5. Tính ảnh hưởng của storage tier, compression, network và restore parallelism.
6. Thiết kế recovery capacity để vừa khôi phục vừa bắt kịp input mới.
7. So sánh chi phí snapshot, standby worker, replica và vận hành thủ công.
8. Xây dựng budget, runbook và bài kiểm thử RTO/RPO có thể đo được.

## 2. Hai mục tiêu phục hồi: RPO và RTO

Hai chỉ số thường dùng để mô tả mục tiêu phục hồi:

- **RPO (Recovery Point Objective):** lượng dữ liệu hoặc khoảng tiến độ tối đa mà tổ chức chấp nhận phải xử lý lại hoặc có thể mất sau sự cố, theo hợp đồng durability của hệ thống.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để dịch vụ phục hồi về mức hoạt động được chấp nhận sau sự cố.

RPO và RTO là mục tiêu nghiệp vụ, không phải thông số tự động được bảo đảm chỉ bằng cách bật checkpoint.

### 2.1. RPO không luôn bằng checkpoint interval

Giả sử checkpoint mỗi 5 phút. Nếu worker lỗi ngay sau checkpoint, runtime có thể phải đọc lại tối đa gần 5 phút input từ source log. Nếu source log còn dữ liệu và sink hỗ trợ exactly-once hoặc idempotent replay, dữ liệu có thể không bị mất; hệ thống chỉ cần xử lý lại phần sau checkpoint.

Vì vậy, cần phân biệt:

- **Replay distance:** lượng input phải đọc lại sau recovery.
- **Potential data loss:** dữ liệu không thể khôi phục từ bất kỳ nguồn durable nào.
- **Duplicate side effect risk:** output đã ghi trước crash nhưng checkpoint chưa commit có thể bị ghi lại khi replay.

Một source log bền vững, retention đủ dài và sink có transaction/idempotency có thể cho phép replay mà không làm mất dữ liệu dù checkpoint không được tạo sau mỗi record. Nếu source không lưu input bền vững, RPO có thể phụ thuộc trực tiếp vào tần suất snapshot/commit.

### 2.2. RTO gồm nhiều giai đoạn

Thời gian phục hồi thường gồm:

\[
T_{recovery} =
T_{detect}
+T_{schedule}
+T_{restore}
+T_{replay}
+T_{catchup}
+T_{verify}
\]

Trong đó:

- Thời gian phát hiện và phân loại sự cố.
- Thời gian cấp worker, volume, network và quyền truy cập.
- Thời gian tải snapshot/checkpoint và dựng state.
- Thời gian đọc lại input sau điểm checkpoint.
- Thời gian xử lý backlog để bắt kịp tốc độ input mới.
- Thời gian xác nhận output, watermark, lag và sink đã ổn định.

Một job có thể khởi động lại nhanh nhưng cần hàng giờ để catch up. Do đó, đo thời gian process start riêng không đủ để đánh giá RTO.

### 2.3. Ví dụ mục tiêu theo workload

| Workload | RPO minh họa | RTO minh họa | Ưu tiên chính |
|---|---:|---:|---|
| Dashboard nội bộ | Vài phút | 15–30 phút | Chi phí thấp, có thể replay |
| Pipeline báo cáo ngày | 15–60 phút | 1–2 giờ | Hoàn tất đúng hạn, có thể chạy lại |
| Phân tích fraud online | Vài giây đến 1 phút | Dưới vài phút | State mới, latency thấp |
| Xử lý thanh toán | Theo durability contract, thường rất chặt | Theo SLA nghiệp vụ | Không mất giao dịch, chống duplicate |
| Telemetry lưu lịch sử | Vài phút | Theo khả năng backfill | Dung lượng và throughput |

Đây chỉ là ví dụ để thảo luận. Mục tiêu thực tế phải được xác định theo hậu quả nghiệp vụ, nguồn dữ liệu có thể replay, cam kết sink và khả năng vận hành.

## 3. Các loại dữ liệu cần lưu để recovery

Một graph stateful thường cần lưu nhiều hơn một file checkpoint.

| Thành phần | Nội dung | Vai trò khi recovery |
|---|---|---|
| Source position | Offset, sequence, split hoặc cursor | Xác định input đã xử lý đến đâu |
| Operator state | Aggregate, join state, window, keyed state | Tiếp tục tính toán từ trạng thái đã lưu |
| Timer state | Event-time/processing-time timer | Khôi phục hành động được lên lịch |
| Channel/in-flight state | Message đang truyền tại checkpoint | Giữ nhất quán giữa các operator |
| Changelog/WAL | Các thay đổi state theo thứ tự | Dựng lại state từ snapshot cũ |
| Schema/metadata | State schema, operator ID, topology/version | Giải mã và ánh xạ state |
| Sink transaction metadata | Transaction ID, commit marker, output revision | Tránh mất hoặc ghi trùng output |
| Artifact/config | Code version, dependency, config | Khởi chạy lại đúng logic |
| Manifest | Danh sách object, checksum, epoch và source range | Xác nhận checkpoint đầy đủ |

Nếu chỉ lưu operator state mà không lưu source position tương ứng, runtime không biết nên tiếp tục từ input nào. Nếu source position tiến xa hơn state đã commit, một số event có thể bị bỏ qua. Nếu state tiến xa hơn source position, event có thể được xử lý lặp.

### 3.1. Consistent checkpoint

Checkpoint cần đại diện cho một ranh giới nhất quán giữa input position, operator state và output progress. Với graph nhiều input, barrier hoặc protocol tương đương giúp các operator ghi nhận state tại cùng một epoch logic.

Một snapshot hoàn tất về mặt upload nhưng thiếu metadata/manifest hoặc thiếu xác nhận commit chưa chắc đã là recovery point hợp lệ. Chỉ đánh dấu checkpoint usable sau khi tất cả thành phần bắt buộc đã được ghi bền vững và manifest được commit.

### 3.2. Lưu state và lưu code/config

Checkpoint có thể không tương thích với phiên bản operator mới nếu schema hoặc topology thay đổi. Cần lưu state schema version, operator UID/ID ổn định, build artifact và cấu hình liên quan.

Một checkpoint tốt nhưng không thể đọc bằng code hiện tại cũng không đáp ứng RTO. Upgrade cần có chiến lược migration, compatibility test hoặc khả năng quay về artifact cũ.

## 4. Full checkpoint, incremental checkpoint và changelog

Có nhiều cách lưu state. Chúng khác nhau về lượng dữ liệu ghi, metadata, độ phức tạp restore và chi phí lưu giữ.

### 4.1. Full checkpoint

Full checkpoint ghi toàn bộ state cần khôi phục tại một thời điểm.

**Ưu điểm:**
- Recovery độc lập với chuỗi delta trước đó.
- Dễ xác định dung lượng và kiểm tra tính toàn vẹn.
- Có thể đơn giản hóa retention và restore.
- Ít phụ thuộc vào lịch sử thay đổi state.

**Đánh đổi:**
- Ghi nhiều byte nếu state lớn.
- Tốn network và storage.
- Checkpoint thường xuyên có thể cạnh tranh I/O với workload.
- Giữ nhiều full checkpoint làm dung lượng tăng nhanh.

Nếu state có kích thước \(S\), giữ \(N\) bản full và replication factor \(R\), ước lượng đơn giản:

\[
Storage_{full}\approx S\times N\times R
\]

Công thức chưa tính metadata, compression, temporary upload và bản sao phụ. Nếu object storage dùng versioning hoặc retention lock, dung lượng thực tế có thể cao hơn.

### 4.2. Incremental checkpoint

Incremental checkpoint chỉ ghi các phần state thay đổi kể từ snapshot trước, thường bằng immutable file/chunk hoặc state handle có thể tái sử dụng.

Gọi:
- \(B\): kích thước baseline/full snapshot.
- \(D_i\): lượng dữ liệu mới duy nhất của checkpoint thứ \(i\).
- \(N\): số delta được giữ.
- \(R\): replication factor.

Một ước lượng đơn giản:

\[
Storage_{incremental}\approx
(B+\sum_{i=1}^{N}D_i)\times R
\]

Thực tế còn phụ thuộc chunk sharing, deduplication, compaction, retention và cách engine giữ reference. Không nên cộng kích thước logical của mọi checkpoint nếu nhiều checkpoint cùng tham chiếu một chunk vật lý.

**Ưu điểm:** giảm lượng byte phải ghi khi state lớn nhưng thay đổi ít.

**Đánh đổi:** restore có thể phải đọc nhiều chunk/metadata hơn; chain dài làm tăng thời gian dựng state; garbage collection và reference tracking phức tạp hơn. Nếu phần lớn state thay đổi mỗi checkpoint, incremental có thể gần bằng full.

### 4.3. Changelog hoặc write-ahead log

Thay vì tạo snapshot đầy đủ thường xuyên, hệ thống ghi các state mutation vào changelog/WAL theo thứ tự. Khi recovery, tải snapshot gần nhất rồi replay changelog sau snapshot.

Nếu mutation rate là \(m\) byte/giây và giữ log trong \(H\) giây:

\[
Storage_{log}\approx m\times H\times R
\]

Cần cộng index, segment header, compression, replication và retention overhead. Log giúp giảm chi phí snapshot trong một số workload, nhưng recovery phải replay log và có thể chậm nếu snapshot quá cũ hoặc mutation rate cao.

### 4.4. Kết hợp snapshot và changelog

Một chiến lược thường dùng:
- Snapshot tạo base state.
- Changelog lưu thay đổi giữa các snapshot.
- Recovery tải base state rồi replay changelog đến recovery point.
- Compaction tạo snapshot mới và cho phép xóa log cũ sau khi không còn checkpoint nào tham chiếu.

Cần giữ một chuỗi liên tục, có checksum và manifest để tránh gap. Xóa log trước khi snapshot mới commit có thể làm mất khả năng dựng state.

## 5. Checkpoint interval: tần suất và chi phí

Checkpoint thường xuyên giúp giảm lượng input phải replay và có thể giảm recovery time. Tuy nhiên, mỗi checkpoint tạo overhead: barrier, snapshot metadata, upload, commit và retention.

Gọi:
- \(I\): checkpoint interval (giây).
- \(T_c\): thời gian/chi phí ảnh hưởng của một checkpoint (giây tương đương compute hoặc mức độ gián đoạn).
- \(S\): state bytes được ghi mỗi checkpoint.
- \(B\): throughput ghi hiệu dụng.
- \(R\): replication factor.

Một mô hình đơn giản về overhead checkpoint:

\[
OverheadFraction\approx\frac{T_c}{I}
\]

Một mô hình gần đúng cho lượng replay tối đa sau crash, nếu checkpoint mới nhất là recovery point hợp lệ:

\[
ReplayWindow_{max}\approx I
\]

Replay trung bình có thể gần \(I/2\) nếu sự cố xảy ra đều theo thời gian và checkpoint đều đặn. Đây là ước lượng, không phải đảm bảo RPO: checkpoint có thể thất bại, bị chậm commit hoặc nguồn có semantics riêng.

### 5.1. Checkpoint quá dày

- Barrier và metadata phát sinh thường xuyên.
- Snapshot upload cạnh tranh network/storage với data path.
- Tăng số object/chunk nhỏ và chi phí request.
- Retention giữ nhiều recovery point hơn.
- Alignment có thể làm tăng latency khi các input lệch tiến độ.

### 5.2. Checkpoint quá thưa

- Replay distance dài hơn.
- Recovery đọc và xử lý lại nhiều input.
- Changelog cần giữ lâu hơn.
- Khi source lag hoặc retention thấp, có thể không replay kịp.
- RPO/RTO mục tiêu có thể không đạt.

### 5.3. Chọn interval theo budget

Đừng chọn interval chỉ theo một con số mặc định. Hãy đo:
- Checkpoint duration và bytes.
- Tỷ lệ checkpoint thành công/thất bại.
- Source replay throughput.
- Chi phí xử lý lại mỗi phút input.
- State mutation rate.
- SLA/RPO/RTO.
- Dung lượng và request cost của storage.

Checkpoint interval phải đủ dài để checkpoint hoàn thành ổn định và đủ ngắn để replay nằm trong budget.

## 6. Retention: giữ bao nhiêu recovery point?

Retention quyết định có thể quay về những thời điểm nào và phải trả bao nhiêu cho storage.

### 6.1. Retention theo số bản

Ví dụ giữ 3 checkpoint gần nhất. Cách này dễ vận hành nhưng khoảng thời gian được bao phủ thay đổi theo checkpoint interval và sự cố.

### 6.2. Retention theo thời gian

Ví dụ giữ 24 giờ hoặc 7 ngày. Cách này phù hợp với nhu cầu rollback theo thời gian, nhưng số bản có thể thay đổi khi checkpoint frequency tăng.

### 6.3. Retention theo loại recovery point

Có thể phân lớp:
- Checkpoint gần nhất: phục hồi nhanh.
- Checkpoint định kỳ trong ngày: rollback sự cố logic.
- Snapshot trước upgrade/schema migration: quay về phiên bản tương thích.
- Archive dài hạn: audit hoặc tái tạo báo cáo.
- Source log: replay input trong khoảng đã cam kết.

Không nên dùng một retention policy cho mọi loại dữ liệu. State snapshot, source log, changelog và output archive có mục đích khác nhau.

### 6.4. Safe deletion và garbage collection

Với incremental checkpoint, nhiều checkpoint có thể tham chiếu cùng một chunk. Chỉ xóa chunk khi không còn checkpoint hợp lệ nào tham chiếu đến nó.

Quy trình an toàn thường gồm:
1. Ghi snapshot/chunk mới.
2. Xác minh checksum và durability.
3. Commit manifest mới.
4. Xác định checkpoint nào hết retention.
5. Cập nhật reference/metadata.
6. Xóa chunk không còn được tham chiếu.
7. Theo dõi orphan object và garbage collection backlog.

Nếu xóa theo tuổi object đơn thuần, có thể xóa nhầm chunk vẫn được checkpoint còn hiệu lực sử dụng.

## 7. Replay từ source log: rẻ khi nào, đắt khi nào?

Replay có thể giảm nhu cầu giữ nhiều snapshot nếu nguồn lưu input bền vững và có thể đọc lại theo offset. Tuy nhiên, replay có chi phí compute, network, thời gian và có thể tạo duplicate side effect nếu sink không idempotent.

### 7.1. Ước lượng thời gian replay

Gọi:
- \(Q\): số record phải replay.
- \(P\): throughput replay hiệu dụng (record/giây).

\[
T_{replay}\approx\frac{Q}{P}
\]

Throughput hiệu dụng phụ thuộc CPU operator, network, source read, state update, sink, partition skew và concurrency. Nếu operator có state lớn hoặc key skew, tăng số worker không làm throughput tăng tuyến tính.

### 7.2. Replay có thể làm tăng backlog

Trong lúc recovery replay dữ liệu cũ, source live vẫn tiếp tục phát dữ liệu mới. Nếu tốc độ replay là \(P_r\), tốc độ input mới là \(P_i\), và \(P_r \leq P_i\), hệ thống không bao giờ bắt kịp.

Muốn catch up, cần capacity sao cho:

\[
P_r>P_i
\]

Nếu tốc độ xử lý bình thường là \(P_n\), recovery capacity có thể cần cao hơn đáng kể để vừa xử lý backlog vừa theo kịp live input. Có thể tạm tăng worker, partition parallelism hoặc giới hạn live intake, tùy semantics và budget.

### 7.3. Replay retention là một ràng buộc cứng

Nếu checkpoint gần nhất đã cũ hơn source log retention, một số input cần thiết có thể đã bị xóa. Khi đó:
- Dùng checkpoint/snapshot khác còn hợp lệ.
- Khôi phục từ archive hoặc backup nếu có.
- Chạy backfill từ bản dữ liệu gốc.
- Báo PARTIAL/FAILED nếu không thể tái tạo đủ dữ liệu.

Không thể khôi phục chính xác bằng cách replay một log đã mất đoạn.

## 8. Storage tier và vị trí đặt recovery data

Storage nhanh thường đắt hơn; storage rẻ thường có latency cao hơn hoặc throughput phục hồi thấp hơn. Cần đặt recovery point theo thời gian cần khôi phục.

| Tier | Đặc tính thường gặp | Dùng cho |
|---|---|---|
| Local NVMe/SSD | Latency thấp, throughput cao, gắn với node | Scratch, cache hoặc local state cần truy cập nhanh |
| Shared block storage | Persistent, gắn volume, latency tương đối thấp | State backend hoặc checkpoint gần |
| Object storage hot/standard | Bền vững, mở rộng, truy cập qua network | Checkpoint và snapshot phục hồi |
| Object storage cool/nearline | Storage cost thấp hơn, có thể có retrieval fee/latency | Recovery point ít dùng |
| Archive/cold | Rẻ khi lưu lâu, restore chậm hoặc cần thao tác riêng | Audit, disaster recovery dài hạn |

Tên tier và đặc tính cụ thể tùy nhà cung cấp. Cần đo throughput thực tế, request rate, retrieval fee, minimum storage duration và egress.

### 8.1. Local state và remote checkpoint

Local disk giúp operator truy cập state nhanh khi worker còn nguyên. Nhưng nếu node mất hoàn toàn, local disk có thể không còn khả dụng.

Một mô hình phổ biến:
- Local state phục vụ xử lý thường ngày.
- Remote checkpoint bảo vệ state qua node loss.
- Recovery tải remote checkpoint về local state mới.
- Source log hỗ trợ replay phần input sau checkpoint.

Local state giảm latency data path; remote checkpoint tăng độ bền và khả năng phục hồi. Cần tính cả thời gian download và giải nén khi restore.

### 8.2. Tiering recovery point

Có thể giữ:
- Một vài checkpoint gần nhất ở tier hot.
- Snapshot định kỳ ở tier standard.
- Bản trước migration và archive ở tier cold.

Nếu cần RTO thấp, đừng đặt recovery point duy nhất ở archive có thời gian retrieval dài. Hãy kiểm thử restore từ đúng tier và vùng địa lý dự kiến.

### 8.3. Cross-zone và cross-region

Replica cùng zone có thể bảo vệ khỏi lỗi process/node nhưng không bảo vệ khỏi sự cố toàn zone. Replica khác region tăng khả năng disaster recovery nhưng tăng network cost, replication lag và độ phức tạp consistency.

Cần xác định:
- Failure domain cần bảo vệ.
- Replication mode đồng bộ hay bất đồng bộ.
- RPO khi mất region.
- Cách chuyển traffic và fencing writer cũ.
- Chi phí egress, storage và test failover.

## 9. Replication và durability

Replication factor tăng độ bền và availability, nhưng thường tăng dung lượng lưu, network traffic và chi phí vận hành.

Nếu một snapshot có kích thước \(S\), replication factor \(R\):

\[
PhysicalStorage\approx S\times R
\]

Đây là ước lượng cơ bản cho các bản sao đầy đủ độc lập. Erasure coding, compression, deduplication và provider replication có thể làm dung lượng thực khác đi.

### 9.1. Synchronous và asynchronous replication

**Synchronous replication** thường chờ replica xác nhận trước khi coi write hoàn tất theo durability contract. Điều này có thể tăng write latency nhưng giảm cửa sổ mất dữ liệu khi node/zone chính lỗi.

**Asynchronous replication** cho phép writer tiếp tục trước khi replica bắt kịp. Latency thấp hơn, nhưng khi failover có thể mất phần write chưa replicate; RPO phụ thuộc replication lag.

### 9.2. Replica không thay thế checkpoint consistency

Một replica có thể sao chép chính xác dữ liệu đang tồn tại nhưng dữ liệu đó chưa tạo thành một checkpoint nhất quán giữa source offset và operator state.

Cần replicate manifest, metadata và commit marker cùng với các object cần thiết. Chỉ công bố recovery point sau khi mọi phần của checkpoint đạt durability policy.

### 9.3. Backup và replication bảo vệ loại lỗi khác nhau

Replication có thể sao chép cả lỗi logic hoặc dữ liệu bị xóa nhầm sang replica. Backup/snapshot có retention độc lập giúp quay về thời điểm trước sự cố. Với lỗi corruption hoặc operator bug, cần recovery point bất biến và có thể kiểm tra checksum.

## 10. Compression, deduplication và chi phí CPU

Compression giảm bytes lưu và truyền, nhưng cần CPU để nén/giải nén. Với workload CPU-bound, compression mạnh có thể làm checkpoint chậm hoặc kéo dài restore.

| Kỹ thuật | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Compression | Giảm storage và network bytes | CPU, latency encode/decode |
| Deduplication | Tránh lưu nhiều bản chunk giống nhau | Index/reference, GC và metadata |
| Incremental snapshot | Chỉ ghi phần thay đổi | Chain và restore complexity |
| Compaction | Giảm số segment/chunk nhỏ | I/O và CPU nền |
| Erasure coding | Durability với overhead thấp hơn replication đầy đủ trong một số cấu hình | CPU/network, rebuild phức tạp |
| Encryption | Bảo vệ dữ liệu | CPU/KMS dependency và key management |

### 10.1. Chọn compression theo dữ liệu

State có nhiều string lặp, key hoặc cấu trúc tương tự có thể nén tốt. State đã nén hoặc payload entropy cao có thể tiết kiệm ít. Benchmark trên snapshot thật thay vì giả định tỷ lệ nén cố định.

### 10.2. Đo tổng thời gian, không chỉ dung lượng

Nếu compression giảm storage 60% nhưng restore CPU tăng gấp đôi, RTO có thể xấu đi. Cần đo:
- Bytes trước/sau compression.
- CPU time encode/decode.
- Upload/download throughput.
- Checkpoint duration.
- Restore duration.
- Cost per GB-month và per request.

## 11. Tăng tốc restore: parallelism, cache và standby

Restore nhanh không chỉ là tải file nhanh. State phải được phân phối về đúng operator/key group, deserialize, rebuild index và khởi động task.

### 11.1. Parallel restore

Có thể chia state theo partition/key group để nhiều worker tải và dựng song song. Tuy nhiên:
- Storage/network có thể bị saturate.
- Một số key group lớn tạo skew.
- Metadata/list request có thể thành bottleneck.
- Worker khởi động đồng thời có thể tạo thundering herd.
- Parallelism quá cao có thể tăng contention và làm restore chậm hơn.

Đo throughput tổng và thời gian hoàn thành partition chậm nhất, không chỉ throughput trung bình.

### 11.2. Cache và prewarm

Giữ checkpoint gần nhất trên local SSD hoặc cache nóng có thể giảm download. Cache phải có checksum/version và invalidation rõ ràng. Không coi cache là recovery source duy nhất nếu nó nằm cùng failure domain với worker.

### 11.3. Warm standby và hot standby

| Kiểu dự phòng | Mô tả | RTO tương đối | Chi phí |
|---|---|---|---|
| Cold standby | Chỉ cấp worker khi có sự cố | Cao hơn | Thấp |
| Warm standby | Hạ tầng/volume đã chuẩn bị, cần restore/start | Trung bình | Trung bình |
| Hot standby | Replica xử lý hoặc giữ state gần đồng bộ | Thấp | Cao |

Hot standby có thể giảm thời gian khởi động và restore nhưng tiêu tốn compute, storage và replication bandwidth liên tục. Chỉ dùng khi lợi ích RTO tương xứng hậu quả downtime.

### 11.4. Recovery capacity và catch-up

Sau khi restore, job cần xử lý backlog trong khi live input vẫn đến. Nếu chỉ cấp đủ capacity cho throughput bình thường, recovery có thể kéo dài vô hạn.

Có thể dự trữ headroom, autoscale có giới hạn hoặc tạm ưu tiên replay. Cần tránh tăng worker quá mức khiến storage, network hoặc sink trở thành bottleneck mới.

## 12. Mô hình ước lượng dung lượng và thời gian phục hồi

Một mô hình sơ bộ giúp so sánh phương án trước khi triển khai.

### 12.1. Dung lượng lưu trữ

Với full checkpoint:

\[
S_{total}\approx S_{checkpoint}\times N_{retained}\times R
\]

Với incremental:

\[
S_{total}\approx
(S_{base}+\sum D_i+S_{metadata})\times R
\]

Với changelog:

\[
S_{log}\approx mutationRate\times retentionSeconds\times R
\]

Cộng thêm:
- Source log retention.
- Snapshot trước upgrade.
- Backup độc lập.
- Temporary upload và orphan objects.
- Manifest, index và metadata.
- Replica khác zone/region.
- Output archive và dead-letter queue.

### 12.2. Thời gian restore và replay

\[
T_{restore}\approx
T_{metadata}
+\frac{Bytes_{restore}}{EffectiveReadThroughput}
+T_{deserialize}
+T_{rebuild}
\]

\[
T_{replay}\approx
\frac{Records_{replay}}{EffectiveReplayRate}
\]

\[
T_{recovery}\approx
T_{detect}+T_{schedule}+T_{restore}
+T_{replay}+T_{catchup}+T_{verify}
\]

EffectiveReadThroughput là throughput thực tế sau khi tính giới hạn network, storage, decompression và parallelism. Không lấy bandwidth danh nghĩa của một node làm throughput restore toàn graph.

### 12.3. Chi phí vận hành tổng thể

Một cách chia chi phí theo tháng:

\[
Cost_{total} =
Cost_{storage}
+Cost_{requests}
+Cost_{network}
+Cost_{compute}
+Cost_{standby}
+Cost_{operations}
+Cost_{downtime}
\]

Cost_operations gồm thời gian kỹ sư, kiểm tra backup, diễn tập recovery, xử lý cảnh báo, nâng cấp và quản lý key/credential. Cost_downtime là tổn thất nghiệp vụ khi RTO không đạt; có thể lớn hơn chi phí hạ tầng.

Đừng tối ưu riêng storage bill nếu phương án làm tăng downtime hoặc công sức trực vận hành quá nhiều.

## 13. Ví dụ Java 17: ước lượng storage và recovery time

Ví dụ dưới đây so sánh một phương án full checkpoint với phương án baseline + incremental delta. Nó cũng ước lượng thời gian tải snapshot và replay record.

Các con số là input giả định để so sánh, không phải benchmark hay báo giá của nhà cung cấp.

```java
public class RecoveryTradeoffCalculator {
    record Plan(
        String name,
        double baseGiB,
        double deltaGiB,
        int retainedDeltas,
        double restoreGiB,
        int replicationFactor,
        double readGiBPerSecond,
        long replayRecords,
        double replayRecordsPerSecond,
        double metadataSeconds,
        double detectAndScheduleSeconds,
        double catchupSeconds,
        double verifySeconds
    ) {}

    static double storedGiB(Plan plan) {
        double logicalGiB = plan.baseGiB()
            + plan.deltaGiB() * plan.retainedDeltas();
        return logicalGiB * plan.replicationFactor();
    }

    static double restoreSeconds(Plan plan) {
        return plan.metadataSeconds()
            + plan.restoreGiB() / plan.readGiBPerSecond();
    }

    static double replaySeconds(Plan plan) {
        return (double) plan.replayRecords()
            / plan.replayRecordsPerSecond();
    }

    static double totalRecoverySeconds(Plan plan) {
        return plan.detectAndScheduleSeconds()
            + restoreSeconds(plan)
            + replaySeconds(plan)
            + plan.catchupSeconds()
            + plan.verifySeconds();
    }

    static void print(Plan plan) {
        System.out.printf(
            "%s: storage=%.1f GiB, restore=%.1f s, replay=%.1f s, total=%.1f s%n",
            plan.name(),
            storedGiB(plan),
            restoreSeconds(plan),
            replaySeconds(plan),
            totalRecoverySeconds(plan)
        );
    }

    public static void main(String[] args) {
        Plan full = new Plan(
            "Full checkpoints",
            0.0, 500.0, 3, 500.0, 2,
            2.0,
            1_000_000, 20_000.0,
            8.0, 30.0, 120.0, 20.0
        );

        Plan incremental = new Plan(
            "Baseline plus deltas",
            500.0, 35.0, 3, 605.0, 2,
            2.0,
            1_000_000, 20_000.0,
            15.0, 30.0, 120.0, 20.0
        );

        print(full);
        print(incremental);
    }
}
```

Lưu thành **RecoveryTradeoffCalculator.java**, biên dịch bằng **javac RecoveryTradeoffCalculator.java** và chạy **java RecoveryTradeoffCalculator** với JDK 17 trở lên.

### 13.1. Cách đọc mô hình

- Full checkpoint giữ ba bản state đầy đủ, mỗi bản 500 GiB, với replication factor 2; một lần restore tải một bản 500 GiB.
- Phương án incremental giữ baseline 500 GiB và ba delta, mỗi delta 35 GiB, với replication factor 2; một lần restore đọc baseline cùng ba delta.
- Cả hai phương án dùng cùng giả định replay một triệu record và cùng throughput replay.
- Incremental có ít byte hơn trong mô hình, nhưng metadata time cao hơn để minh họa chi phí quản lý chuỗi delta.
- Mô hình đang giả định các delta cần thiết đều được đọc; nó chưa mô phỏng chunk sharing, compaction, compression, parallel restore hoặc cache.
- catchupSeconds được nhập cố định để minh họa; production cần tính từ backlog live và recovery capacity.

Với các giả định trên, full checkpoint cần khoảng 3.000 GiB storage vật lý và đọc 500 GiB khi restore; incremental cần khoảng 1.210 GiB storage vật lý và đọc 605 GiB khi restore. Mô hình cho tổng thời gian lần lượt khoảng 478 giây và 537,5 giây. Đây là kết quả minh họa: incremental tiết kiệm storage nhưng không nhất thiết restore nhanh hơn.

### 13.2. Giới hạn cần nhớ

Công thức cộng thời gian là mô hình tuần tự bảo thủ. Trong runtime thực, tải state, replay partition và khởi động worker có thể chồng lấp. Ngược lại, bottleneck ở key group, network, metadata store hoặc sink có thể làm thời gian dài hơn. Dùng mô hình để sàng lọc phương án, sau đó đo bằng restore drill trên dữ liệu gần production.

## 14. Chọn chiến lược theo yêu cầu nghiệp vụ

| Chiến lược | RPO/RTO kỳ vọng | Storage | Compute/network | Độ phức tạp |
|---|---|---|---|---|
| Checkpoint thưa + replay | RPO/replay window dài hơn, RTO có thể cao | Thấp hơn | Replay compute cao | Thấp đến vừa |
| Full checkpoint thường xuyên | Replay ngắn, restore độc lập | Cao | Upload/download cao | Vừa |
| Incremental checkpoint | Ít byte khi delta nhỏ | Thường thấp hơn full | Metadata/restore chain cao hơn | Cao hơn |
| Snapshot + changelog | Restore phụ thuộc snapshot age và log replay | Vừa đến cao | Log write và replay | Cao |
| Warm standby | RTO giảm | Vừa | Compute dự phòng một phần | Vừa đến cao |
| Hot standby/replica | RTO thấp | Cao | Replication liên tục | Cao |
| Cross-region DR | Bảo vệ sự cố vùng, RTO/RPO tùy replication | Cao | Network/egress cao | Cao |

### 14.1. Workload có thể replay dễ dàng

Nếu source log bền vững, retention dài và transform deterministic, có thể chọn checkpoint thưa hơn, replay nhiều hơn và giữ ít snapshot. Tuy nhiên, phải tính thời gian catch up và chi phí đọc log.

### 14.2. Workload có state lớn và mutation thấp

Incremental checkpoint hoặc snapshot có structural sharing có thể giảm bytes. Cần theo dõi delta size, chain depth, metadata lookup và thời gian restore; định kỳ tạo full baseline/compact để tránh chain kéo dài.

### 14.3. Workload có state lớn và mutation cao

Nếu phần lớn state thay đổi ở mỗi checkpoint, incremental có thể không tiết kiệm đáng kể. Full snapshot có thể dễ dự đoán hơn; hoặc tách state theo key/partition, dùng changelog và compaction.

### 14.4. Workload có RTO rất chặt

Cân nhắc warm/hot standby, local cache có bản remote durable, parallel restore và checkpoint gần. Đo chi phí duy trì capacity dự phòng trong cả thời gian bình thường, không chỉ lúc recovery.

### 14.5. Workload yêu cầu disaster recovery

Replica cùng node/zone không đủ cho mất region. Cần bản sao ngoài failure domain, backup có retention độc lập, key/credential truy cập ở region DR và diễn tập failover thực tế.

## 15. Exactly-once, replay và chi phí correctness

Recovery không chỉ là dựng lại state; phải bảo đảm output sau replay không bị mất hoặc nhân đôi ngoài hợp đồng.

### 15.1. At-least-once

At-least-once cho phép một message được xử lý lại sau failure. Cách này thường đơn giản hơn nhưng sink và operator cần idempotency hoặc dedup để tránh side effect trùng.

### 15.2. Exactly-once

Exactly-once thường cần phối hợp source offset, operator state và sink commit qua checkpoint/transaction protocol. Nó tăng yêu cầu về transaction metadata, commit latency, coordinator và khả năng recovery.

Exactly-once không có nghĩa hàm xử lý được gọi đúng một lần trong mọi trường hợp. Một task có thể chạy lại; điều cần bảo đảm là hiệu ứng quan sát được theo contract không bị nhân đôi.

### 15.3. Idempotent sink

Nếu sink không hỗ trợ transaction xuyên hệ thống, có thể dùng:
- Event ID hoặc idempotency key.
- Upsert theo result key và revision.
- Unique constraint.
- Transactional outbox.
- Dedup state có retention đủ dài.

Dedup cũng tốn storage. Nếu xóa dedup key trước khi source có thể replay lại event tương ứng, duplicate có thể xuất hiện sau recovery.

## 16. Chi phí vận hành và độ phức tạp

Hạ tầng là một phần của chi phí. Mỗi chiến lược recovery còn tạo thêm quy trình phải vận hành.

| Hạng mục | Chi phí phát sinh |
|---|---|
| Nhiều checkpoint | Theo dõi failure, retention, upload và GC |
| Incremental snapshot | Quản lý reference, compaction, orphan chunk |
| Changelog | Theo dõi segment, replay lag và truncation |
| Multi-region replica | Đồng bộ, failover, fencing và kiểm tra consistency |
| Warm/hot standby | Patch, capacity, credential và drift |
| Encryption/KMS | Key rotation, quyền truy cập và dependency lúc restore |
| Backup archive | Kiểm tra retrieval, manifest và restore time |
| Exactly-once sink | Transaction coordinator, timeout và commit recovery |
| Nhiều recovery profile | Runbook, alert, training và diễn tập |

Một cấu hình rẻ nhưng chỉ một người hiểu cách restore là rủi ro vận hành. Tự động hóa restore, lưu manifest, kiểm tra checksum và diễn tập định kỳ có thể giảm thời gian kỹ sư dù làm tăng một ít chi phí hạ tầng.

### 16.1. Runbook cần thực thi được

Runbook nên nêu:
1. Cách xác định failure domain.
2. Checkpoint/manifest nào được chọn.
3. Source offset/range cần replay.
4. Artifact/config/schema version tương thích.
5. Cách cấp worker và storage.
6. Cách fencing writer cũ.
7. Cách restore state và replay.
8. Cách xác nhận sink commit và output consistency.
9. Cách xử lý partition bị thiếu hoặc checkpoint hỏng.
10. Điều kiện mở lại traffic và kết thúc incident.

### 16.2. Tự động hóa và manual recovery

Tự động hóa giảm thao tác và RTO, nhưng cần tránh retry vô hạn hoặc chọn checkpoint sai. Manual approval có thể phù hợp cho disaster recovery lớn, nhưng phải có quy trình rõ, quyền truy cập sẵn sàng và mục tiêu thời gian được tính cả thời gian chờ con người.

## 17. Kiểm thử recovery và đo RTO/RPO thực tế

Một backup chưa từng restore chỉ chứng minh rằng dữ liệu đã được ghi ở đâu đó. Nó chưa chứng minh có thể khôi phục đúng hoặc đủ nhanh.

### 17.1. Các bài kiểm thử cần có

| Kịch bản | Cách thử | Điều cần xác nhận |
|---|---|---|
| Worker process crash | Dừng một worker khi job đang chạy | Task/state được phục hồi |
| Node loss | Mất node chứa local state | Remote checkpoint có thể restore |
| Checkpoint upload lỗi | Ngắt storage trong lúc snapshot | Checkpoint chưa commit không được chọn |
| Corrupt chunk | Kiểm tra checksum thất bại | Chọn recovery point khác hoặc báo lỗi |
| Source replay | Phát lại từ offset checkpoint | Không mất/nhân đôi output ngoài contract |
| Sink commit timeout | Làm commit phản hồi chậm | Recovery xử lý trạng thái commit không rõ |
| Incremental chain dài | Restore từ nhiều delta | RTO nằm trong budget |
| Storage throttling | Giới hạn throughput đọc | Đo restore dưới capacity thực |
| Region loss | Chuyển sang DR region | Replica, key, artifact và network sẵn sàng |
| Schema upgrade | Restore checkpoint cũ bằng code mới | Migration/compatibility đúng |
| Retention cleanup | Xóa checkpoint hết hạn | Không xóa chunk còn được tham chiếu |
| Catch-up load | Tăng live input khi replay | Recovery vẫn bắt kịp backlog |

### 17.2. Đo đúng các mốc

Ghi timestamp:
- Failure injected.
- Failure detected.
- Recovery initiated.
- Worker ready.
- Snapshot loaded.
- Replay started/completed.
- Live lag returned to target.
- Sink commit verified.
- Service declared healthy.

Từ đó tính:
- Detection time.
- Restore time.
- Replay time.
- Catch-up time.
- Total RTO.
- Replay distance/RPO thực tế.
- Dung lượng bytes đọc/ghi và chi phí compute/network.

### 17.3. Diễn tập theo failure domain

Không chỉ kill một process. Cần thử node loss, zone loss, storage throttling, network partition, credential/KMS outage và corruption. Mỗi failure domain có thể làm mất những thành phần khác nhau.

## 18. Các lỗi thiết kế thường gặp

**Chọn checkpoint interval mà không đo checkpoint duration.** Checkpoint chưa hoàn tất trước lần tiếp theo có thể gây overlap, backlog hoặc failure liên tục.

**Cho rằng checkpoint mỗi phút nghĩa RPO luôn một phút.** Checkpoint có thể thất bại, source log có thể mất hoặc sink commit không nhất quán.

**Giữ quá ít source log.** Checkpoint cũ không thể replay nếu input cần thiết đã hết retention.

**Giữ mọi checkpoint vô thời hạn.** Storage, request và metadata cost tăng không kiểm soát.

**Dùng incremental mà không compact.** Chain dài làm restore chậm và GC phức tạp.

**Xóa chunk theo tuổi.** Có thể xóa object vẫn được checkpoint còn hiệu lực tham chiếu.

**Chỉ replicate trong cùng failure domain.** Không bảo vệ khỏi mất cả zone/region.

**Dùng archive cho recovery nóng.** Retrieval latency và thao tác restore có thể phá RTO.

**Compression quá mạnh.** Tiết kiệm bytes nhưng CPU decode trở thành bottleneck.

**Chỉ đo process startup.** Job đã chạy nhưng chưa catch up và sink chưa ổn định.

**Tăng parallelism không giới hạn.** Storage/network/metadata có thể bị quá tải khi restore đồng loạt.

**Không test key rotation và KMS.** Backup tồn tại nhưng không giải mã được khi cần.

**Không tính dedup retention.** Replay cũ có thể tạo duplicate sau khi dedup key đã bị xóa.

**Đánh dấu checkpoint usable trước khi manifest commit.** Recovery có thể chọn một snapshot chưa hoàn chỉnh.

**Không có người chịu trách nhiệm runbook.** Quy trình tồn tại trên giấy nhưng không thực thi được trong incident.

## 19. Bài thực hành: chọn recovery profile cho pipeline telemetry

### Bối cảnh

Một pipeline telemetry có 2 TB keyed state, nhận trung bình 80.000 event/giây. Source log giữ được 48 giờ. State thay đổi khoảng 3% mỗi 5 phút. Sink hỗ trợ upsert theo event ID và output revision. Đội vận hành có hai yêu cầu:

- Dashboard có thể phục hồi trong 20 phút.
- Dữ liệu lịch sử phải có khả năng tái tạo trong 24 giờ nếu có lỗi lớn.

### Yêu cầu

Thiết kế hai recovery profile:
- **Operational recovery:** tối ưu RTO cho node/worker failure.
- **Disaster/backfill recovery:** tối ưu khả năng tái tạo và chi phí lưu trữ dài hạn.

### Các bước triển khai

1. Xác định RPO/RTO cho từng failure domain.
2. Đo kích thước full snapshot và delta thực tế.
3. Ước lượng checkpoint interval dựa trên checkpoint duration, replay rate và RPO.
4. Chọn số recovery point hot và retention dài hạn.
5. Đánh giá incremental checkpoint vì mutation rate tương đối thấp.
6. Định nghĩa chu kỳ full baseline/compaction để giới hạn restore chain.
7. Chọn source log retention và xác nhận 48 giờ đủ cho recovery/backfill.
8. Chọn replication cùng zone và ngoài zone/region theo rủi ro.
9. Tính restore throughput, replay throughput và live catch-up capacity.
10. Đo compression CPU/network trade-off.
11. Kiểm tra sink idempotency và dedup retention.
12. Viết runbook cho worker loss, node loss và region loss.
13. Diễn tập restore từ hot checkpoint và từ archive.

### Tiêu chí nghiệm thu

- RTO dashboard được đo từ lúc inject failure đến khi lag và sink trở về ngưỡng khỏe.
- Source log đủ retention cho replay trong phạm vi đã cam kết.
- Checkpoint chỉ usable sau khi manifest và mọi object được commit.
- Incremental chain có giới hạn và có compaction.
- Replica nằm trong failure domain phù hợp.
- Restore có thể chạy với throughput storage/network thực tế.
- Replay không tạo duplicate side effect.
- Recovery có thể giải mã dữ liệu khi KMS/key rotation đã thay đổi.
- Dung lượng hot, warm, cold và backup nằm trong budget.
- Runbook được diễn tập và người trực có quyền truy cập cần thiết.

## 20. Checklist trước khi chọn chiến lược recovery

1. **Business target:** RPO/RTO cho từng loại sự cố là bao nhiêu?
2. **State size:** state hiện tại, tốc độ tăng và mutation rate là bao nhiêu?
3. **Checkpoint:** full hay incremental; duration và success rate thực tế?
4. **Replay:** source log giữ bao lâu và replay throughput bao nhiêu?
5. **Changelog:** cần giữ bao lâu; chain được compact thế nào?
6. **Retention:** cần bao nhiêu recovery point hot/warm/cold?
7. **Replication:** bảo vệ node, zone hay region; sync hay async?
8. **Storage tier:** retrieval latency, request cost và egress có phù hợp RTO?
9. **Compression:** tiết kiệm bytes có làm tăng CPU/restore time không?
10. **Parallel restore:** bottleneck là storage, network, CPU hay key skew?
11. **Catch-up:** recovery capacity có lớn hơn live input rate không?
12. **Correctness:** source offset, state, timer và sink commit có cùng checkpoint boundary?
13. **Idempotency:** replay và retry có tạo duplicate side effect không?
14. **Security:** credential, encryption key và KMS có sẵn trong DR environment?
15. **Operations:** runbook, alert, ownership và quyền truy cập đã sẵn sàng?
16. **Validation:** đã restore thử từ đúng tier và failure domain chưa?
17. **Cost:** đã tính storage, request, network, compute, standby, operations và downtime?

Thời gian khôi phục, dung lượng lưu trữ và chi phí vận hành luôn tác động lẫn nhau. Checkpoint thường xuyên, replica gần và standby giúp giảm RTO hoặc replay distance nhưng tiêu tốn tài nguyên liên tục. Incremental snapshot, changelog, replay và storage tier rẻ có thể giảm dung lượng, nhưng làm restore phụ thuộc nhiều hơn vào metadata, chuỗi delta, source retention và throughput. Hãy bắt đầu từ RPO/RTO theo nghiệp vụ, đo state mutation và replay thực tế, rồi kiểm chứng bằng recovery drill. Một recovery point chỉ có giá trị khi có thể đọc, dựng state, replay đúng, commit output và hoàn thành trong thời gian đã cam kết.
