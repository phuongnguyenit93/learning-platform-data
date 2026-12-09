# Giảm khuếch đại ghi khi cập nhật và hợp nhất dữ liệu

Trong một hệ thống lưu trữ bằng tệp, một thay đổi nhỏ ở tầng nghiệp vụ có thể khiến ứng dụng ghi lại lượng byte lớn hơn nhiều. Ví dụ, cập nhật một tài khoản chỉ đổi vài trường nhưng chương trình serialize lại toàn bộ snapshot hàng gigabyte, rebuild toàn bộ index rồi thay thế cả thư mục generation. Dữ liệu cuối cùng đúng, nhưng lượng I/O, thời gian commit, dung lượng tạm và hao mòn thiết bị đều tăng.

Hiện tượng đó gọi là **write amplification** (khuếch đại ghi): lượng dữ liệu hệ thống thực sự phải ghi lớn hơn lượng dữ liệu logic mà ứng dụng yêu cầu cập nhật. Trong file persistence, write amplification có thể đến từ việc rewrite file lớn, ghi nhiều bản sao qua các tầng merge/compaction, cập nhật index và metadata, hoặc flush quá thường xuyên.

Giảm khuếch đại ghi không có nghĩa là trì hoãn mọi lần ghi hay bỏ qua durability. Mục tiêu là chọn đơn vị cập nhật phù hợp, gom các lần ghi có thể gom, chỉ hợp nhất vùng cần thiết và công bố kết quả bằng một commit point rõ ràng. Bài viết này trình bày cách đo lường, các chiến lược append/delta/batching, cách merge và compaction an toàn, cùng ví dụ Java cho journal batch và quy trình publish generation.

## 1. Write amplification là gì?

Ở tầng ứng dụng, có thể định nghĩa hệ số khuếch đại ghi:

\[
WA_{app} = \frac{\text{Tổng byte ứng dụng ghi vào các file}}{\text{Tổng byte payload logic được cập nhật}}
\]

Ví dụ, một request thay đổi 128 byte dữ liệu logic nhưng khiến ứng dụng ghi 64 KiB journal/index/metadata và 4 MiB snapshot. Khi đó số byte vật lý ở tầng file lớn hơn nhiều payload ban đầu.

Nên phân biệt ba góc nhìn:

- **Logical write:** byte dữ liệu nghiệp vụ thay đổi theo yêu cầu của ứng dụng.
- **Application/file write:** byte mà ứng dụng ghi vào journal, snapshot, index, manifest và file tạm.
- **Device write:** byte mà filesystem, block layer, RAID hoặc flash translation layer thực sự ghi xuống thiết bị.

Chỉ số ứng dụng đo được không nhất thiết bằng write amplification của SSD. Filesystem journal, copy-on-write filesystem, RAID parity và flash translation layer có thể tạo thêm ghi ở các tầng thấp hơn. Dù vậy, giảm byte ứng dụng ghi thường cũng giảm áp lực I/O tổng thể.

### 1.1. Ví dụ cập nhật một record

Giả sử store có:

| Thành phần | Kích thước |
|---|---:|
| Payload logic thay đổi | 128 B |
| Journal record + framing + checksum | 256 B |
| Index delta | 64 B |
| Manifest update | 1 KiB |
| Snapshot rewrite | 256 MiB |

Nếu mỗi update đều rewrite snapshot, hệ thống ghi hàng trăm MiB cho một thay đổi 128 byte. Snapshot có thể cần tạo lại theo chu kỳ, nhưng không nên tự động tạo lại toàn bộ sau mỗi request.

Riêng snapshot 256 MiB đã tương đương 2.097.152 lần payload 128 byte; journal, index và manifest còn làm tổng byte ghi cao hơn. Đây là ví dụ để thấy mức khuếch đại ở tầng file, không phải số đo write amplification của thiết bị.

### 1.2. Các nguồn write amplification thường gặp

- Rewrite toàn bộ file khi chỉ một record thay đổi.
- Copy-on-write cả cây thư mục hoặc snapshot quá thường xuyên.
- Force riêng từng journal record nhỏ, làm tăng số lần I/O cố định và có thể tăng ghi ở tầng filesystem/device.
- Rebuild index đầy đủ sau mỗi batch nhỏ.
- Merge nhiều run khiến cùng một key được ghi qua nhiều tầng.
- Giữ tombstone quá lâu hoặc compact quá thường xuyên.
- Serialize cùng metadata vào nhiều file không cần thiết.
- Ghi temp file, rename, rồi tiếp tục copy lại sang một file khác.
- Retry thao tác không idempotent khiến cùng payload được ghi nhiều lần.

## 2. Đo lường trước khi tối ưu

Không thể biết chiến lược nào hiệu quả nếu không đo cả byte ghi và chi phí đọc/merge đi kèm.

### 2.1. Các chỉ số cần theo dõi

| Chỉ số | Cách hiểu |
|---|---|
| Logical bytes updated | Tổng byte payload nghiệp vụ mới hoặc thay đổi. |
| File bytes written | Tổng byte ghi vào journal, snapshot, index, manifest và temp files. |
| Write amplification | File bytes written chia logical bytes updated. |
| Read amplification | Số byte phải đọc để trả một lượng dữ liệu logic nhất định. |
| Space amplification | Dung lượng file/run cũ, tombstone và bản sao so với dữ liệu live. |
| Compaction bytes read/written | I/O đọc và ghi do merge/compaction tạo ra. |
| Flush/force count | Số lần force và số record được gom trong mỗi lần force. |
| Pending bytes/age | Dung lượng delta chưa merge và tuổi của delta cũ nhất. |
| Compaction backlog | Số segment hoặc byte đang chờ merge. |
| Commit latency | Thời gian từ lúc nhận update đến khi commit được xác nhận. |

Theo dõi riêng từng loại file. Nếu chỉ đo tổng bytes ghi, sẽ khó biết snapshot rewrite, index rebuild hay journal flush là nguồn khuếch đại chính.

Số lần force và số system call là chi phí I/O riêng, không tự động làm tăng chỉ số byte-based WA ở tầng ứng dụng. Chúng có thể làm giảm throughput và khiến các tầng dưới ghi block/metadata thường xuyên hơn. Vì vậy, hãy theo dõi cả byte count lẫn operation count.

### 2.2. Đo theo cửa sổ thời gian và theo transaction

\[
WA_{window} = \frac{\sum bytesWritten_{window}}{\sum logicalBytesUpdated_{window}}
\]

Và theo transaction:

\[
WA_{tx} = \frac{journalBytes + indexBytes + snapshotBytes + metadataBytes}{logicalPayloadBytes}
\]

Nếu có update tạo/xóa dữ liệu, cần định nghĩa mẫu số nhất quán. Ví dụ, xóa một key có logical payload bằng 0 byte nhưng vẫn phải ghi tombstone. Trong trường hợp đó, nên báo cả byte tuyệt đối và số operation; không chia cho 0 hoặc làm metric mất ý nghĩa.

### 2.3. Đo cả p95/p99 và backlog

Một chiến lược gom ghi có thể giảm write amplification nhưng tăng thời gian chờ trước khi flush. Compaction nền có thể giảm latency request nhưng tạo backlog tăng dần. Hãy đo:

- p50/p95/p99 commit latency.
- Thời gian force và số record mỗi group commit.
- Độ tuổi của delta chưa merge.
- Compaction throughput so với tốc độ ingest.
- Disk free space và dung lượng tạm cần cho compaction.
- Reader latency khi có compaction cạnh tranh I/O.

Tối ưu WA nhưng để backlog tăng không giới hạn chỉ trì hoãn chi phí và tạo rủi ro hết dung lượng.

## 3. Chọn đơn vị cập nhật nhỏ hơn

Nếu ứng dụng rewrite toàn bộ snapshot cho mỗi thay đổi, cách giảm WA hiệu quả nhất thường là tách phần thay đổi khỏi dữ liệu nền.

### 3.1. Append-only journal

Thay vì sửa record tại chỗ, ghi một record mới mô tả thay đổi:

~~~text
SET account/A-100 version=18 balance=720000
SET account/B-200 version=24 balance=410000
COMMIT transaction=tx-781 sequence=9901
~~~

Snapshot cũ vẫn giữ nguyên. Khi đọc, ứng dụng nạp snapshot rồi replay journal tail hoặc tra cứu delta mới nhất. Journal chỉ ghi phần thay đổi, vì vậy update nhỏ không cần rewrite toàn snapshot.

Ưu điểm:

- Ghi tuần tự, thường thân thiện với filesystem và thiết bị lưu trữ.
- Dễ xác định thứ tự cập nhật bằng sequence.
- Có thể khôi phục bằng replay các transaction đã commit.
- Dễ gom nhiều record vào một batch.

Chi phí đi kèm:

- Reader phải tra cứu/replay delta.
- Journal tăng liên tục và cần checkpoint/compaction.
- Phải xử lý duplicate, tombstone, version conflict và commit boundary.

Append-only không loại bỏ write amplification; nó chuyển một phần chi phí từ update đồng bộ sang merge/checkpoint theo đợt.

### 3.2. Delta file cạnh snapshot

Một store có thể dùng snapshot nền và một hoặc nhiều delta:

~~~text
store/
  snapshot-0042.dat
  delta-0043.log
  delta-0044.log
  manifest.json
~~~

Snapshot giữ trạng thái đã checkpoint. Delta chứa update mới hơn. Reader kết hợp snapshot với các delta theo thứ tự generation/sequence. Khi delta đạt ngưỡng, hệ thống hợp nhất một phần hoặc tạo snapshot mới.

Nếu có nhiều delta, lookup cần tìm phiên bản mới nhất của key trong các nguồn liên quan. Index delta hoặc bloom filter có thể giảm số file phải đọc, nhưng bản thân chúng cũng tạo thêm ghi và cần được đo.

### 3.3. Page-level hoặc segment-level copy-on-write

Với dữ liệu có cấu trúc page, thay vì serialize toàn file:

1. Xác định page chứa record thay đổi.
2. Tạo page mới và ghi phiên bản mới.
3. Cập nhật index/manifest trỏ đến page mới.
4. Giữ page cũ đến khi reader không còn dùng.

Nếu một update chỉ thay đổi một page 16 KiB trong file 10 GiB, lượng ghi có thể gần với page size cộng metadata thay vì toàn bộ 10 GiB. Tuy nhiên, nếu page quá nhỏ, số lần ghi và metadata tăng; nếu page quá lớn, update nhỏ vẫn khuếch đại nhiều byte. Chọn page size theo kích thước record, locality và workload.

## 4. Gom nhiều lần ghi thành một batch

Batching giảm chi phí cố định trên mỗi lần ghi: system call, framing, checksum setup, lock acquisition và force. Nó cũng giúp writer tuần tự hóa dữ liệu thành các block lớn hơn. Batching chỉ giảm byte-based WA khi format cho phép chia sẻ block/header/metadata hoặc tránh rewrite phụ trợ; chỉ giảm số lần force thì chủ yếu giảm I/O operation overhead.

### 4.1. Group commit

Thay vì mỗi request tự append và force:

~~~text
Request A ----\
Request B -----+--> Batch writer --> append A+B+C --> force --> ACK A,B,C
Request C ----/
~~~

Một group commit gom nhiều transaction record và commit marker vào cùng một batch, rồi force theo durability contract. Tất cả transaction trong batch chỉ được xác nhận thành công sau khi commit record của chúng đã bền vững theo hợp đồng.

Các tham số cần chọn:

- maxBatchBytes: kích thước batch tối đa.
- maxBatchRecords: số record tối đa.
- maxDelay: thời gian tối đa một request phải đợi để được gom.
- maxQueueBytes: giới hạn bộ nhớ hàng đợi.
- forcePolicy: điều kiện force và metadata có cần đồng bộ hay không.

Batch lớn hơn có thể tăng throughput nhưng cũng tăng latency, bộ nhớ tạm và lượng công việc phải recovery khi crash. Batch phải có giới hạn để tránh một writer chờ mãi khi lưu lượng thấp hoặc queue tăng vô hạn.

### 4.2. Không làm yếu durability ngoài hợp đồng

Group commit không có nghĩa trả success trước khi force. Một request có thể được nhận vào queue nhưng chưa committed. API cần phân biệt:

- Accepted: writer đã nhận request.
- Committed: commit point đã được force và có thể recovery.
- Failed/unknown: lỗi xảy ra trước hoặc trong commit; caller cần tra cứu bằng idempotency key.

Nếu process crash sau khi ghi commit frame nhưng trước khi force trả về, kết quả có thể không rõ đối với caller. Recovery phải scan journal và xác định commit record hợp lệ; caller retry với transaction ID ổn định để tránh áp dụng nghiệp vụ hai lần.

### 4.3. Coalesce update theo key

Nếu một batch có nhiều update cho cùng key và semantics chỉ cần trạng thái cuối cùng, có thể coalesce:

~~~text
SET A=10
SET A=12
SET A=15
~~~

Thay vì ghi ba trạng thái vào snapshot/delta, batch có thể ghi SET A=15. Cách này giảm bytes nhưng chỉ an toàn khi:

- Update là phép gán trạng thái cuối, không phải event cần lưu lịch sử.
- Không có consumer cần quan sát từng intermediate state.
- Các side effect/audit đã được ghi riêng theo yêu cầu.
- Version/sequence và conflict semantics vẫn được bảo toàn.

Không gộp các event như MoneyDeposited, MoneyWithdrawn nếu lịch sử từng event là nguồn sự thật hoặc phục vụ audit.

### 4.4. Batch theo locality

Gom update theo segment, partition hoặc key range có thể giúp ghi index/data theo thứ tự gần nhau. Nhưng việc reorder phải giữ transaction ordering và isolation. Nếu hai update phụ thuộc nhau, không được sắp xếp lại chỉ vì chúng nằm gần nhau trên đĩa.

## 5. Tránh ghi lại index quá thường xuyên

Index là nguồn write amplification phổ biến. Một record mới có thể làm thay đổi nhiều node/page của B-tree hoặc khiến hash index phải rehash.

Các chiến lược:

- Giữ immutable base index và append index delta nhỏ.
- Batch nhiều thay đổi rồi rebuild phần index bị ảnh hưởng.
- Dùng sorted run cho index delta và merge theo key.
- Tách index dẫn xuất khỏi nguồn sự thật; nếu index hỏng, rebuild từ snapshot/journal đã xác minh.
- Chỉ cập nhật page/path liên quan thay vì serialize lại toàn index.
- Dùng bloom filter hoặc sparse index khi lợi ích đọc lớn hơn chi phí ghi bổ sung.

### 5.1. Base index + delta index

~~~text
Base index (immutable)
      +
Delta index 1
      +
Delta index 2
      |
      v
Lookup: tìm delta mới nhất trước, sau đó base
~~~

Khi merge, tạo base index generation mới và publish một manifest trỏ tới base mới cùng delta tail còn lại. Không cập nhật base index tại chỗ trong khi reader đang sử dụng.

Nếu số delta tăng, lookup sẽ đọc nhiều nguồn hơn. Vì vậy cần ngưỡng merge dựa trên read amplification và tuổi delta, không chỉ dựa vào dung lượng.

### 5.2. Không ghi metadata không đổi

Manifest, catalog và checkpoint metadata cũng tạo ghi. Tránh serialize và replace toàn bộ manifest nếu chỉ cần thay đổi một counter mà format hỗ trợ append metadata journal hoặc manifest generation nhỏ. Tuy nhiên, metadata commit point cần đủ atomic/durable; không tách các field liên quan thành nhiều file cập nhật độc lập.

## 6. Merge và compaction là gì?

Khi dùng journal/delta/immutable run, nhiều phiên bản của cùng key có thể tồn tại ở nhiều file. Merge/compaction đọc các nguồn theo thứ tự, chọn phiên bản có hiệu lực và ghi ra một tập file gọn hơn.

Ví dụ:

~~~text
Base snapshot:  A=1, B=2, C=3
Delta 1:        A=4, D=8
Delta 2:        B=5, A=6

Merged view:    A=6, B=5, C=3, D=8
~~~

Compaction giúp:

- Giảm số delta cần tra cứu.
- Loại bỏ phiên bản cũ không còn cần.
- Gộp tombstone khi đã an toàn.
- Rebuild index/sparse metadata cho layout mới.
- Tạo checkpoint giúp recovery nhanh hơn.

Compaction cũng ghi lại dữ liệu live. Nếu compact quá thường xuyên hoặc merge toàn bộ dữ liệu sau mỗi batch, nó có thể trở thành nguồn write amplification lớn nhất.

### 6.1. Merge sorted runs

Nếu mỗi run đã được sắp xếp theo key, có thể dùng k-way merge:

1. Mở iterator cho mỗi run.
2. Đưa record đầu của mỗi run vào priority queue theo key.
3. Lấy key nhỏ nhất.
4. Gom mọi record cùng key từ các run liên quan.
5. Chọn phiên bản mới nhất theo sequence/version.
6. Xử lý tombstone và retention rule.
7. Ghi kết quả vào output run.
8. Đọc record kế tiếp từ iterator vừa dùng và tiếp tục.

K-way merge có chi phí đọc tuyến tính theo tổng số record và bộ nhớ heap tỷ lệ với số run đang merge, không cần nạp toàn bộ dữ liệu vào RAM. Nhưng số run quá lớn làm tăng số file handle, heap entry và random I/O; có thể cần merge theo nhiều pass.

### 6.2. Chọn phiên bản mới nhất

Không chọn record mới nhất dựa trên thời gian file hoặc timestamp máy. Dùng sequence/version do commit protocol cấp và có thứ tự xác định. Nếu cùng key có hai record cùng version nhưng payload khác nhau, đó là conflict/corruption cần xử lý rõ.

Nếu một transaction cập nhật nhiều key, không được merge một phần transaction đã commit rồi công bố output thiếu key còn lại. Compaction phải tôn trọng transaction boundary hoặc đọc một committed source view đã được xác định.

### 6.3. Tombstone và xóa dữ liệu

Xóa một key trong append-only store thường được ghi thành tombstone:

~~~text
PUT customer/42 version=7 ...
DELETE customer/42 version=8
~~~

Tombstone ngăn record cũ trong run nền xuất hiện trở lại. Chỉ có thể loại tombstone khi mọi run/source cũ có thể chứa phiên bản trước đã được compact hoặc đã hết trong retention horizon, và không còn replica/backup/reader cần tombstone đó để diễn giải đúng.

Nếu store hỗ trợ reader pin một snapshot sequence cũ (MVCC), compaction cũng phải giữ phiên bản trước còn cần cho snapshot đó. Không chỉ kiểm tra tombstone: một giá trị cũ có thể vẫn cần thiết để reader đang chạy nhìn thấy đúng historical view. Dùng low-watermark của reader/snapshot/replica làm giới hạn an toàn; chỉ loại version cũ khi mọi consumer có thể cần nó đã vượt qua watermark đó.

Xóa tombstone quá sớm có thể làm dữ liệu đã xóa sống lại sau merge. Giữ quá lâu làm tăng space/read amplification. Cần retention watermark hoặc compaction horizon rõ ràng.

## 7. Chọn chiến lược compaction để cân bằng amplification

Không có chính sách compaction tối ưu cho mọi workload. Hai họ chiến lược thường gặp:

| Chiến lược | Cách hoạt động | Trade-off |
|---|---|---|
| Leveled compaction | Mỗi level giữ các key range ít overlap; run mới merge vào level tiếp theo. | Lookup thường ít run hơn và space amplification thấp hơn, nhưng record có thể được ghi lại nhiều lần qua các level. |
| Tiered/size-tiered compaction | Gom nhiều run có kích thước tương đương rồi merge thành run lớn. | Giảm số lần rewrite trong một số workload, nhưng có thể giữ nhiều bản cũ và tăng read/space amplification. |
| Partial/range compaction | Chỉ merge key range hoặc partition bị ảnh hưởng. | Giảm bytes ghi mỗi lần, nhưng cần quản lý overlap và boundary chính xác. |
| Full compaction | Hợp nhất gần như toàn bộ nguồn thành một generation mới. | Đơn giản hóa lookup/recovery nhưng có thể tạo đợt I/O rất lớn. |

### 7.1. Leveled compaction

Trong mô hình leveled, dữ liệu được tổ chức thành các level có kích thước tăng dần. Khi level nhỏ vượt ngưỡng, một run được merge với vùng key range overlap ở level tiếp theo. Lookup thường cần kiểm tra ít run hơn, nhưng một record có thể bị ghi lại nhiều lần khi đi qua các level.

Leveled phù hợp khi latency đọc và dung lượng lưu trữ là ưu tiên, còn write throughput đủ để chịu chi phí compaction. Nếu write workload rất cao, compaction không theo kịp sẽ tạo backlog.

### 7.2. Tiered/size-tiered compaction

Trong mô hình tiered, hệ thống giữ nhiều run ở các tier và chỉ merge khi có đủ run tương đương kích thước. Một record có thể được rewrite ít lần hơn trong giai đoạn ingest, nhưng lookup phải xét nhiều run và dữ liệu cũ/tombstone tồn tại lâu hơn.

Tiered phù hợp khi write throughput là ưu tiên và ứng dụng có thể chấp nhận read amplification hoặc dùng bloom filter/index để giảm số run phải truy cập.

### 7.3. Partial compaction

Nếu update tập trung ở một partition/key range, merge chỉ vùng đó có thể tiết kiệm I/O. Nhưng manifest phải mô tả chính xác phạm vi key của mỗi run và reader phải biết những run nào có thể chứa key đang tìm.

Không cắt file tùy ý theo byte offset nếu ranh giới record hoặc transaction có thể đi qua vùng bị tách. Chọn boundary theo partition, key range hoặc segment framing.

## 8. Thiết kế compaction không mất update mới

Compaction thường chạy nền trong khi writer tiếp tục nhận request. Nếu chỉ chụp snapshot tại sequence C, merge nguồn đến C rồi publish mà bỏ qua các write C+1 trở đi, dữ liệu mới sẽ biến mất khỏi view.

Một protocol tổng quát:

1. Pin manifest/source generation hiện tại.
2. Chốt committed sequence C bằng commit protocol.
3. Xác định các segment/delta bất biến chứa dữ liệu đến C.
4. Merge chúng thành output generation tạm.
5. Trong lúc merge, writer tiếp tục append vào delta mới sau C.
6. Trước publish, lấy barrier ngắn để chốt sequence mới D.
7. Bảo đảm output chứa mọi update từ nguồn đến C và tail từ C+1 đến D.
8. Force output, index và manifest.
9. Publish manifest/pointer mới theo một commit point.
10. Mở lại writer/reader theo generation mới và chỉ cleanup nguồn cũ khi không còn reader pin.

Nếu compaction có thể merge delta tail trong lúc writer tiếp tục hoạt động, cần protocol bridge/manifest để bảo đảm writer không append vào segment bị coi là đã compact. Một cách đơn giản hơn là tạm dừng writer ngắn tại barrier, rotate segment, chốt D, rồi publish manifest tham chiếu output đến D và segment active sau D.

### 8.1. Watermark phải đến từ commit protocol

Không lấy C hoặc D bằng Files.size() hay timestamp. File có thể chứa byte chưa commit hoặc transaction dở dang. Watermark phải là sequence cuối cùng đã commit và có thể recovery.

### 8.2. Reader pin source generation

Reader đã mở generation cũ phải tiếp tục đọc được các file mà manifest cũ tham chiếu. Cleanup không được xóa file chỉ vì pointer hiện tại đã đổi. Có thể dùng:

- Reference count trong process.
- Reader lease có thời hạn.
- Epoch/grace period.
- Process-level lock/lease metadata.

Với nhiều process, reference tracking phải vượt ranh giới JVM hoặc dùng grace period đủ an toàn theo protocol. Không dựa vào MappedByteBuffer được GC ngay để quyết định cleanup.

## 9. Publish output compaction an toàn

Không merge trực tiếp vào file đang được reader sử dụng. Tạo file mới, xác minh rồi publish manifest:

~~~text
segments/
  run-010.dat
  run-011.dat
  run-012.tmp
  manifest-41.json
  manifest-42.tmp
current.manifest
~~~

Trình tự:

1. Ghi output run vào tên tạm.
2. Force output và metadata cần thiết.
3. Đọc lại/verify record count, checksum, key range và watermark.
4. Đổi tên output sang tên immutable cuối cùng.
5. Tạo manifest mới tham chiếu run mới và tail chưa compact.
6. Force manifest.
7. Atomic replace current pointer/manifest nếu filesystem hỗ trợ; nếu không, dùng protocol commit tương đương.
8. Giữ manifest/run cũ đến hết reader lease và retention.

Nếu crash trước pointer commit, generation cũ vẫn là nguồn hiện hành; output mới là orphan có thể kiểm tra/dọn sau. Nếu crash sau pointer commit, recovery dùng manifest mới. Không xóa source trước khi manifest mới được xác minh và commit.

### 9.1. Metadata và directory durability

FileChannel.force(true) trên file output không nhất thiết đồng bộ directory entry sau rename trên mọi filesystem/provider. Nếu durability contract yêu cầu sống sót qua mất điện, cần kiểm tra cách đồng bộ metadata thư mục trên nền tảng triển khai; Java NIO không cung cấp một bảo đảm portable duy nhất cho mọi filesystem. Ghi rõ giới hạn của platform và kiểm thử crash/power-loss phù hợp.

## 10. Java: group commit cho journal

Ví dụ dưới đây minh họa một journal writer gom nhiều transaction frame vào một buffer, ghi tuần tự rồi force một lần. encodedBatch phải chứa framing, checksum và commit frame cho từng transaction theo format đã định nghĩa. jvmLock phải được chia sẻ bởi mọi writer trong cùng JVM cho journal này; FileLock phối hợp process khác nếu mọi process tuân thủ cùng protocol.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.util.concurrent.locks.ReentrantLock;

final class JournalBatchWriter {
    private final FileChannel channel;
    private final ReentrantLock jvmLock;

    JournalBatchWriter(FileChannel channel, ReentrantLock jvmLock) {
        this.channel = channel;
        this.jvmLock = jvmLock;
    }

    void appendCommittedBatch(ByteBuffer encodedBatch)
            throws IOException, InterruptedException {
        jvmLock.lockInterruptibly();
        try (FileLock ignored = channel.lock()) {
            ByteBuffer source = encodedBatch.duplicate();
            while (source.hasRemaining()) {
                int written = channel.write(source);
                if (written < 0) {
                    throw new IOException("Unexpected end while writing");
                }
                if (written == 0) {
                    throw new IOException("File write made no progress");
                }
            }

            // Chỉ ACK transaction trong batch sau khi force trả về.
            channel.force(false);
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Mở channel theo một policy nhất quán, ví dụ CREATE, WRITE, APPEND; không để process khác ghi cùng journal mà không lấy lock. FileLock thường mang tính advisory và hành vi trên network filesystem phụ thuộc môi trường. Trong cùng JVM, jvmLock dùng chung giúp tránh OverlappingFileLockException khi nhiều thread cùng yêu cầu lock chồng lấn.

Ví dụ giả định batch đã được serialize đầy đủ trước khi gọi method. Nếu force thất bại hoặc process crash, caller có thể không biết transaction đã tồn tại bền vững hay chưa. Dùng transaction ID/idempotency key ổn định, rồi tra cứu journal sau recovery trước khi retry.

force(false) phù hợp khi file đã tồn tại và thay đổi chỉ nằm ở nội dung; nếu thao tác làm thay đổi metadata cần thiết như tạo file mới, phải chọn durability sequence phù hợp, có thể cần force metadata và đồng bộ directory theo platform. Ví dụ không thay thế format journal, commit protocol hay recovery scanner.

### 10.1. Vì sao batching giảm write amplification?

Batching không nhất thiết giảm số byte payload logic, nhưng có thể giảm:

- Header/framing lặp lại nếu format hỗ trợ block framing.
- Số lần force.
- Số lần cập nhật manifest/checkpoint.
- Số lần lock và system call.
- Số lần tạo/replace file tạm.

Không bỏ checksum hoặc transaction boundary để giảm vài byte. Có thể dùng block checksum cho một nhóm record nhưng vẫn cần xác định record/transaction boundary để recovery không nhận nhầm phần đuôi chưa hoàn chỉnh.

## 11. Java: merge nhiều sorted run theo key

Đoạn code sau minh họa k-way merge ở mức thuật toán. Mỗi RunCursor đọc tuần tự một run đã sắp xếp theo key; priority queue giữ record hiện tại của mỗi run. VersionedRecord có sequence do commit protocol cấp và có thể là tombstone.

~~~java
import java.io.IOException;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

interface RunCursor extends AutoCloseable {
    boolean hasCurrent();
    VersionedRecord current();
    void advance() throws IOException;
    @Override
    void close() throws IOException;
}

final class VersionedRecord {
    final String key;
    final long sequence;
    final boolean tombstone;
    final byte[] payload;

    VersionedRecord(String key, long sequence,
                    boolean tombstone, byte[] payload) {
        this.key = key;
        this.sequence = sequence;
        this.tombstone = tombstone;
        this.payload = payload;
    }
}

interface RecordSink {
    void write(VersionedRecord record) throws IOException;
}

static void mergeRuns(List<RunCursor> cursors,
                      long safeTombstoneWatermark,
                      RecordSink sink) throws IOException {
    PriorityQueue<RunCursor> queue = new PriorityQueue<>(
            Comparator.comparing(cursor -> cursor.current().key));

    for (RunCursor cursor : cursors) {
        if (cursor.hasCurrent()) {
            queue.add(cursor);
        }
    }

    while (!queue.isEmpty()) {
        RunCursor first = queue.poll();
        String key = first.current().key;
        VersionedRecord newest = first.current();
        first.advance();
        if (first.hasCurrent()) {
            queue.add(first);
        }

        while (!queue.isEmpty()
                && queue.peek().current().key.equals(key)) {
            RunCursor sameKey = queue.poll();
            VersionedRecord candidate = sameKey.current();
            if (candidate.sequence > newest.sequence) {
                newest = candidate;
            } else if (candidate.sequence == newest.sequence
                    && !samePayload(candidate, newest)) {
                throw new IOException("Conflicting versions for key " + key);
            }

            sameKey.advance();
            if (sameKey.hasCurrent()) {
                queue.add(sameKey);
            }
        }

        if (newest.tombstone
                && newest.sequence <= safeTombstoneWatermark) {
            continue;
        }
        sink.write(newest);
    }
}

static boolean samePayload(VersionedRecord left,
                           VersionedRecord right) {
    if (left.tombstone != right.tombstone) {
        return false;
    }
    return java.util.Arrays.equals(left.payload, right.payload);
}
~~~

Đây là pseudocode Java để giải thích luồng merge; implementation thực tế cần định nghĩa comparator nhất quán, xử lý nhiều record cùng key trong cùng một run, đóng cursor trong finally/try-with-resources và kiểm tra sequence/transaction semantics. Nếu record cùng key có thể xuất hiện nhiều lần trong một run, vòng lặp phải tiếp tục consume mọi record cùng key từ cursor đó trước khi phát output.

safeTombstoneWatermark không phải một giá trị tùy ý. Chỉ loại tombstone khi mọi source cũ có thể chứa phiên bản trước đã ra khỏi active read view/retention hoặc đã được hợp nhất. Nếu không chứng minh được điều đó, giữ tombstone trong output.

## 12. Điều tiết compaction để không tranh hết I/O

Compaction chạy nền vẫn dùng CPU, memory và disk bandwidth. Nếu tốc độ merge thấp hơn tốc độ ingest trong thời gian dài, số run và read amplification tăng. Nếu compaction chạy quá mạnh, request foreground bị chậm.

Các biện pháp:

- Giới hạn compaction concurrency theo thiết bị và partition.
- Throttle bytes/second hoặc dùng I/O priority phù hợp.
- Ưu tiên run có overlap cao, delta quá cũ hoặc gây read amplification lớn.
- Tránh nhiều compaction cùng đọc/ghi một key range.
- Dành disk headroom đủ cho output mới trước khi xóa source.
- Chặn ingest hoặc tạo backpressure khi backlog vượt ngưỡng an toàn.
- Tách compaction lớn thành range nhỏ nếu manifest/reader protocol hỗ trợ.

### 12.1. Trigger theo nhiều tín hiệu

Không chỉ trigger khi số file đạt một con số cố định. Có thể xét:

- Tổng byte delta so với snapshot/base.
- Số run có thể chứa cùng key range.
- Read amplification quan sát từ lookup.
- Tuổi của delta cũ nhất.
- Tombstone ratio.
- Dung lượng còn trống và tốc độ ingest.
- Compaction backlog và latency foreground.

Ngưỡng phải có hysteresis để tránh bật/tắt compaction liên tục quanh cùng một điểm.

### 12.2. Disk headroom

Trong lúc compaction, source và output cùng tồn tại cho đến khi commit và reader cũ hoàn tất. Vì vậy, dung lượng tạm có thể gần bằng một phần đáng kể của dữ liệu đang merge. Nếu đĩa gần đầy, compaction có thể không ghi xong output, còn source vẫn phải giữ lại.

Trước khi bắt đầu, ước lượng output size và kiểm tra disk headroom. Nếu không đủ, giảm scope, throttle ingest, chọn range nhỏ hoặc từ chối compaction có kiểm soát. Không xóa source để lấy chỗ trước khi output mới được commit.

## 13. Các trade-off: write, read và space amplification

Giảm write amplification thường làm tăng một chi phí khác:

| Cách giảm WA | Lợi ích | Chi phí có thể tăng |
|---|---|---|
| Giữ nhiều delta/run | Ít merge và rewrite hơn trong ngắn hạn. | Read amplification, số file mở và space amplification. |
| Tiered compaction | Ít lần ghi lại cùng record hơn. | Lookup cần xét nhiều run hơn. |
| Batching/group commit | Ít force và metadata operation hơn. | Commit latency và queue memory. |
| Coalesce update cùng key | Bỏ các trạng thái trung gian không cần thiết. | Không giữ được event history nếu nghiệp vụ cần. |
| Page-level update | Chỉ ghi vùng nhỏ bị thay đổi. | Metadata/page fragmentation và read indirection. |
| Nén dữ liệu | Ít byte ghi và lưu trữ hơn. | CPU encode/decode và khả năng random access. |
| Lazy index rebuild | Giảm ghi index đồng bộ. | Lookup phải đọc delta hoặc chờ index cập nhật. |

Mục tiêu là tối ưu tổng chi phí theo SLA, không phải làm WA nhỏ nhất bằng mọi giá. Với hệ thống đọc nhiều, leveled compaction có thể hợp lý dù ghi nhiều hơn. Với hệ thống ingest lớn và chấp nhận lookup qua nhiều run, tiered compaction có thể phù hợp hơn.

### 13.1. Compression

Compression có thể giảm số byte ghi nhưng làm tăng CPU và có thể yêu cầu giải nén cả block để đọc một record. Chọn block size theo locality và random access. Đặt checksum ở đúng lớp: checksum compressed bytes phát hiện hỏng dữ liệu lưu trữ; checksum logical payload có thể xác minh sau giải nén.

Không nén từng record rất nhỏ nếu framing/metadata của codec lớn hơn phần tiết kiệm. Benchmark cả compression ratio, CPU, p99 lookup và compaction throughput.

### 13.2. Delta encoding

Nếu nhiều record liên tiếp chỉ khác một vài field hoặc sequence, delta encoding có thể giảm byte. Nhưng reader phải có base version và replay delta đúng thứ tự. Định kỳ cần checkpoint để tránh chuỗi delta dài khiến read amplification và recovery time tăng.

## 14. Đảm bảo tính đúng đắn khi giảm ghi

Mọi tối ưu batching/merge phải giữ nguyên semantics của transaction và recovery.

### 14.1. Sequence và version

Mỗi update cần sequence/version xác định để merge biết phiên bản nào mới hơn. Không dùng mtime hoặc thứ tự file được liệt kê bởi filesystem. Sequence được cấp bởi writer/commit protocol và chỉ tăng sau khi transaction được xác nhận theo quy tắc.

### 14.2. Idempotency

Sau timeout, caller có thể retry dù lần ghi trước đã commit. Transaction ID ổn định giúp writer/recovery nhận diện duplicate. Nếu coalesce hoặc batch, vẫn phải giữ mapping từ request ID đến transaction ID và kết quả commit.

### 14.3. Multi-record transaction

Nếu một transaction cập nhật nhiều key, không coalesce hoặc compact từng key theo cách làm mất tính nguyên tử. Reader phải thấy toàn bộ transaction hoặc không thấy phần nào, theo journal commit/manifest protocol. Merge có thể ghi output tạm từng record, nhưng chỉ publish output sau khi đã xác minh toàn bộ transaction range.

### 14.4. Tombstone retention

Tombstone chỉ được loại khi mọi nguồn cũ có thể hồi sinh key đã ra khỏi active read view và backup/replica retention cho phép. Nếu backup cũ được restore trực tiếp vào store mới, quy trình restore cần replay tombstone hoặc áp dụng retention watermark tương ứng.

### 14.5. Checksum và output verification

Compaction phải xác minh output:

- Số record và byte count hợp lý.
- Checksum block/file đúng.
- Key range và ordering đúng.
- Sequence/version không bị lùi.
- Transaction boundary không bị chia.
- Index được build từ đúng output generation.

Chỉ sau khi output qua validation mới được tham chiếu trong manifest mới.

## 15. Recovery khi compaction hoặc group commit bị gián đoạn

| Điểm crash | Trạng thái có thể còn lại | Recovery |
|---|---|---|
| Trước khi append batch | Không có batch mới. | Retry bằng transaction ID. |
| Đang append batch | Có tail chưa hoàn chỉnh. | Scan framing/checksum/commit marker; chỉ nhận transaction hợp lệ. |
| Sau ghi commit frame, trước force trả về | Kết quả có thể không rõ với caller. | Recovery xác định frame còn hợp lệ; retry phải idempotent. |
| Đang ghi compaction output | File tạm dở dang. | Không tham chiếu trong manifest; kiểm tra rồi dọn/restart. |
| Output đã force, trước manifest commit | Output orphan nhưng source cũ còn current. | Giữ source; có thể verify và tiếp tục hoặc dọn output. |
| Sau manifest/pointer commit | Generation mới current. | Recovery dùng manifest mới; cleanup source theo reader lease. |
| Trong cleanup source cũ | Một số file cũ còn sót. | Cleanup idempotent; không xóa file được manifest hiện hành tham chiếu. |

Không xóa journal hoặc source run chỉ vì compaction output đã được tạo. Chỉ manifest commit xác định output trở thành read view hiện hành; retention và reader lease quyết định khi nào source có thể xóa.

## 16. Lộ trình tối ưu thực tế

Một lộ trình có kiểm soát:

1. Đo WA theo loại file và theo transaction.
2. Xác định nguồn ghi lớn nhất: snapshot, journal, index, metadata hay compaction.
3. Tách logical update khỏi snapshot nền bằng journal/delta nếu phù hợp.
4. Gom record và group commit trong giới hạn latency/durability.
5. Coalesce update cùng key chỉ khi semantics cho phép.
6. Chuyển index sang base + delta hoặc cập nhật page/range liên quan.
7. Thiết kế merge/compaction theo workload đọc/ghi.
8. Chạy compaction nền có throttle, backlog limit và disk headroom.
9. Publish output bằng immutable generation + manifest commit.
10. Kiểm thử crash, duplicate retry, reader pinning và restore.
11. Theo dõi lại WA, read/space amplification, p99 và compaction backlog.

Thay đổi từng cơ chế một giúp xác định lợi ích và tránh nhiều biến số làm khó điều tra khi hiệu năng hoặc correctness thay đổi.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Rewrite toàn snapshot sau mỗi update | Ghi nhiều byte không liên quan. | Journal/delta hoặc page-level copy-on-write. |
| Force sau từng record nhỏ | Nhiều lần I/O và latency cố định. | Group commit theo batch có giới hạn. |
| Gom mọi update cùng key | Mất event history hoặc side effect. | Coalesce chỉ với state assignment có semantics phù hợp. |
| Merge toàn bộ store quá thường xuyên | Compaction tạo WA rất lớn. | Partial/range compaction và trigger theo nhiều tín hiệu. |
| Để quá nhiều delta | Lookup/recovery phải đọc nhiều nguồn. | Compaction theo read amplification và tuổi delta. |
| Xóa tombstone ngay khi merge một run | Record cũ có thể sống lại từ run khác. | Dùng safe watermark và retention horizon. |
| Publish output trước khi force/verify | Reader có thể thấy file chưa bền vững hoặc sai. | Force, verify, manifest commit rồi publish. |
| Xóa source ngay sau khi đổi pointer | Reader cũ có thể còn dùng source. | Reader lease/reference tracking và grace period. |
| Compaction không replay tail mới | Update phát sinh trong lúc merge bị mất. | Checkpoint/barrier và delta tail protocol. |
| Chỉ đo write bytes | Không thấy read amplification/backlog tăng. | Theo dõi write, read, space và latency cùng lúc. |

## 18. Checklist giảm write amplification

- [ ] Có định nghĩa logical bytes và file bytes để tính WA nhất quán.
- [ ] Đo riêng journal, snapshot, index, manifest và compaction.
- [ ] Không rewrite snapshot lớn cho mỗi update nhỏ.
- [ ] Có journal/delta hoặc page-level update khi workload phù hợp.
- [ ] Batching có giới hạn bytes, records, delay và queue memory.
- [ ] ACK chỉ sau commit/force theo durability contract.
- [ ] Transaction ID hỗ trợ retry idempotent khi kết quả commit chưa rõ.
- [ ] Coalesce chỉ khi không làm mất event/audit semantics.
- [ ] Index có base/delta hoặc incremental update nếu phù hợp.
- [ ] Merge chọn version theo sequence, không theo timestamp file.
- [ ] Tombstone chỉ được bỏ sau safe watermark.
- [ ] Compaction có thể chạy nền nhưng được throttle và có backpressure.
- [ ] Có disk headroom cho source và output cùng tồn tại.
- [ ] Compaction chốt watermark và không bỏ delta mới.
- [ ] Output được force, verify rồi publish bằng manifest commit.
- [ ] Reader cũ giữ được source file đến khi hết lease.
- [ ] Recovery phân biệt output tạm, output committed và source hiện hành.
- [ ] Theo dõi read/space amplification, p99, backlog và disk free.
- [ ] Có test crash, duplicate retry, multi-writer và restore.

## Kết luận

Write amplification xuất hiện khi một thay đổi logic nhỏ khiến ứng dụng ghi lại nhiều byte ở journal, snapshot, index, metadata hoặc các tầng compaction. Hãy đo byte ghi theo từng loại file trước khi tối ưu. Journal/delta, page-level copy-on-write, batching/group commit và incremental index update giúp giảm ghi đồng bộ; merge/compaction gom các phiên bản cũ theo đợt để kiểm soát read amplification và space amplification.

Giảm ghi vẫn phải giữ đúng transaction boundary, sequence, idempotency, tombstone và durability contract. Compaction cần chốt watermark, giữ delta phát sinh mới, ghi output generation riêng, force và verify rồi mới publish manifest. Chỉ cleanup source khi reader cũ không còn sử dụng. Một thiết kế tốt cân bằng write, read và space amplification, giữ backlog trong giới hạn và cho phép recovery xác định rõ dữ liệu nào đã commit sau mọi điểm crash.
