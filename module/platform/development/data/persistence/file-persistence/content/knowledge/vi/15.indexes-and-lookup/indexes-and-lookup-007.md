# Phối hợp ghi dữ liệu và cập nhật chỉ mục

Chỉ mục (*index*) giúp tìm một bản ghi nhanh mà không phải quét toàn bộ tệp dữ liệu. Ví dụ, tệp dữ liệu lưu các bản ghi tài khoản theo thứ tự append, còn chỉ mục ánh xạ `accountId` đến segment, offset, độ dài và revision của bản ghi mới nhất. Khi ghi một bản ghi mới, ứng dụng phải cập nhật cả dữ liệu chính lẫn chỉ mục. Nếu hai thay đổi này không được phối hợp, chỉ mục có thể trỏ đến dữ liệu chưa tồn tại, dữ liệu mới có thể không được tìm thấy, hoặc một lần cập nhật cũ có thể ghi đè chỉ mục của cập nhật mới hơn.

Hai tệp riêng biệt không tự tạo thành một transaction. Ghi dữ liệu thành công rồi crash trước khi cập nhật index có thể để lại index cũ; cập nhật index trước rồi crash khi ghi dữ liệu có thể khiến reader theo một offset không hợp lệ. Vì vậy, cần xác định nguồn dữ liệu chuẩn, ranh giới commit, thứ tự ghi và cách phục hồi. Với file persistence, một thiết kế thường dễ phục hồi là coi data log là nguồn sự thật, còn index là cấu trúc dẫn xuất có thể replay hoặc dựng lại.

Bài học này trình bày cách phối hợp hai phần khi ghi, các cửa sổ crash, write-ahead log, index delta, checkpoint, generation/manifest, khóa đồng thời, đọc có xác minh và quy trình rebuild. Mục tiêu là sau mọi điểm dừng, ứng dụng có thể xác định index đang đồng bộ, đang chậm hay đã hỏng và đưa nó về trạng thái nhất quán với dữ liệu đã commit.

## 1. Dữ liệu chính và chỉ mục có vai trò khác nhau

Trước khi chọn thứ tự ghi, hãy xác định nguồn nào là dữ liệu chuẩn:

- **Data store:** giữ payload hoặc record nghiệp vụ đã commit.
- **Index:** ánh xạ khóa tra cứu sang vị trí record hoặc giá trị dẫn xuất.
- **Checkpoint:** cho biết index đã áp dụng dữ liệu đến sequence nào.
- **Manifest/generation:** xác định cặp data và index nào đang được công bố.

Một index thường có thể dựng lại từ data log, nhưng data log có thể không dựng lại được nếu chỉ còn index. Ví dụ:

```text
data.log:
  seq=41 PUT account-A offset=...
  seq=42 PUT account-B offset=...
  seq=43 PUT account-A offset=...

index:
  account-A -> offset của seq=43
  account-B -> offset của seq=42
```

Index giữ vị trí record mới nhất theo từng khóa. Nếu index bị mất, ứng dụng có thể quét data log theo sequence và dựng lại ánh xạ. Nếu data log bị mất nhưng index còn, index chỉ chứa vị trí và metadata; nó không thay thế payload đã mất.

Quy tắc quan trọng: index không được trỏ đến một record chưa được commit trong data store. Nếu index là dữ liệu dẫn xuất, trạng thái index chậm hơn data có thể chấp nhận được trong thời gian phục hồi, miễn là ứng dụng không phục vụ truy vấn sai mà không phát hiện.

## 2. Một entry chỉ mục cần những trường nào?

Một entry thường cần đủ thông tin để xác định đúng record và kiểm tra nó:

| Trường | Mục đích |
|---|---|
| `key` | Khóa tra cứu, ví dụ `accountId` |
| `segmentId` hoặc generation | Xác định tệp/segment chứa record |
| `offset` | Byte offset bắt đầu record |
| `length` | Số byte cần đọc hoặc giới hạn vùng record |
| `sequence` | Sequence của record được index |
| `revision` | Phiên bản của thực thể, giúp phát hiện ghi cũ |
| `recordChecksum` hoặc fingerprint | Xác minh record đọc được đúng với entry |
| `deleted`/tombstone | Biểu diễn khóa đã bị xóa |

Không chỉ lưu `key -> offset` nếu log có nhiều segment, compaction hoặc update tại chỗ. Sau khi segment được thay thế, offset cũ có thể trỏ đến record khác. Index cần gắn với generation hoặc segment identity để reader phát hiện entry lỗi thời.

## 3. Các thao tác ghi cần được xem như một giao dịch

Một lần cập nhật khóa `account-A` có thể gồm:

1. Serialize record mới.
2. Append record vào data log.
3. Xác nhận record đã commit theo durability policy.
4. Tạo index delta ánh xạ `account-A` đến offset mới.
5. Ghi index delta hoặc cập nhật index snapshot.
6. Đồng bộ index nếu index được yêu cầu bền vững ngay.
7. Xác nhận thao tác cho caller theo hợp đồng đã chọn.

Nếu chỉ nhìn từng lệnh I/O, đây là hai tệp độc lập. Ở mức nghiệp vụ, chúng là một cập nhật cần một ranh giới commit và một quy trình phục hồi. Java không có transaction nguyên tử portable bao trùm nhiều `Path` chỉ bằng cách gọi `Files.write` hoặc `FileChannel.force` trên từng tệp.

## 4. Vì sao thứ tự ghi quan trọng?

Xem hai cách ghi:

<escape>```text
Index trước, data sau:
  1. index[key] = offset mới
  2. append data tại offset mới

Data trước, index sau:
  1. append data tại offset mới
  2. index[key] = offset mới
```</escape>

Nếu ghi index trước, crash giữa hai bước có thể khiến index trỏ đến byte chưa tồn tại hoặc record chưa hoàn chỉnh. Reader có thể đọc EOF, record cũ ở offset đó hoặc dữ liệu rác.

Nếu ghi data trước, crash sau khi data đã commit nhưng trước khi index cập nhật, record mới tồn tại nhưng truy vấn qua index có thể vẫn trả record cũ. Trường hợp này thường dễ phục hồi hơn nếu data log là nguồn chuẩn: startup có thể replay phần data sau checkpoint của index.

Vì vậy, với index có thể dựng lại, thường chọn thứ tự **commit data trước, cập nhật index sau**. Tuy nhiên, nếu API chỉ được báo thành công khi truy vấn index thấy ngay giá trị mới, caller chỉ nên nhận xác nhận sau khi index đã đạt watermark cần thiết hoặc hệ thống có cơ chế đọc bù từ data log.

## 5. Xác định hợp đồng nhất quán cho reader

Có nhiều mức cam kết:

| Mức | Hành vi được phép | Điều kiện |
|---|---|---|
| Eventual index consistency | Index có thể chậm; reader có thể thấy giá trị cũ trong một khoảng ngắn | Có watermark, replay và giới hạn lag |
| Read-your-writes | Caller thấy giá trị vừa ghi sau khi nhận xác nhận | Chỉ ack sau khi index cập nhật hoặc đọc bù theo sequence |
| Strong lookup consistency | Mọi lookup sau commit thấy bản mới nhất đã commit | Writer và reader dùng cùng giao thức khóa/manifest hoặc snapshot nhất quán |
| Rebuild-before-serve | Không phục vụ lookup khi index chưa khớp data | Startup/recovery hoàn tất trước khi mở truy vấn |

Không nên để reader tự đoán index có mới hay không. Hãy công bố `indexAppliedSequence` và `dataCommittedSequence`, hoặc dùng generation/manifest để biết cặp data-index nào nhất quán. Nếu index lag, ứng dụng có thể chặn truy vấn, trả trạng thái chưa sẵn sàng hoặc fallback scan theo policy.

## 6. Dùng sequence để theo dõi tiến độ index

Mỗi record data có sequence tăng theo thứ tự commit. Index giữ `appliedSequence`, cho biết đã xử lý đến record nào.

Ví dụ:

```text
dataCommittedSequence = 500
indexAppliedSequence  = 497
index lag              = 3 records
```

Index cần áp dụng các record 498, 499 và 500 theo đúng thứ tự. Không nên chỉ lưu timestamp cập nhật cuối vì đồng hồ có thể lệch hoặc lùi. Sequence cùng generation/partition là watermark đáng tin cậy hơn.

Checkpoint index phải được lưu cùng cấu trúc index snapshot hoặc index journal theo một quy trình an toàn. Nếu checkpoint được ghi trước entry tương ứng, ứng dụng có thể tin rằng record đã được index dù entry còn thiếu. Nếu entry được ghi trước checkpoint, replay có thể áp dụng lại; vì vậy thao tác index cần idempotent theo sequence/revision.

## 7. Mẫu đơn giản: data log là nguồn chuẩn, index là dữ liệu dẫn xuất

Một quy trình ghi có thể là:

1. Lấy khóa writer cho logical store.
2. Đọc `lastCommittedSequence` và tính sequence mới.
3. Ghi record có key, sequence, payload và checksum vào data log.
4. Gọi `force` theo chính sách commit.
5. Sau khi data record đã commit, ghi index delta có cùng sequence, key, offset, length và revision.
6. Đồng bộ index delta hoặc cập nhật index snapshot theo policy.
7. Cập nhật watermark index sau khi delta đã được áp dụng bền vững.
8. Nhả khóa và trả kết quả theo hợp đồng nhất quán.

Nếu crash ở bước 5 hoặc 6, data record vẫn là nguồn chuẩn. Khi khởi động, index nhận ra checkpoint thấp hơn sequence data và replay delta còn thiếu. Nếu crash sau khi index delta đã bền vững nhưng trước khi caller nhận phản hồi, lần retry phải nhận diện event/transaction ID để tránh tạo thay đổi nghiệp vụ lần thứ hai.

## 8. Ghi data và index delta bằng append-only journal

Thay vì cập nhật trực tiếp một hash table trên đĩa, có thể ghi index delta vào một tệp journal riêng:

```text
data.log:
  seq=501 PUT account-A offset=12000 length=96 checksum=...

index.log:
  seq=501 SET account-A -> segment-3, offset=12000, length=96
```

Index journal ghi các lệnh `SET`, `DELETE` hoặc `MOVE` theo sequence. Khi khởi động, ứng dụng đọc index snapshot rồi replay index journal sau checkpoint. Nếu index snapshot bị hỏng, có thể dựng lại từ data log.

Ưu điểm:

- Không cần ghi lại toàn bộ index cho mỗi thay đổi.
- Index delta có framing và checksum riêng.
- Có thể xác định chính xác delta cuối đã áp dụng.
- Dễ phát hiện index lag và replay idempotent.

Hạn chế:

- Cần compaction index journal định kỳ.
- Data log và index journal vẫn là hai tệp; cần protocol thứ tự và recovery.
- Phải xác định index delta nào tương ứng với transaction đã commit trong data log.

## 9. Cửa sổ crash khi ghi hai tệp

Giả sử data log là nguồn chuẩn và index có thể rebuild:

| Điểm crash | Trạng thái có thể có | Phục hồi |
|---|---|---|
| Trước khi append data | Không có thay đổi mới | Retry theo request ID |
| Trong khi append data | Tail có thể chưa hoàn chỉnh | Quét framing/checksum, bỏ tail dở theo policy |
| Sau data write, trước force | Byte có thể chưa bền vững | Recovery xác định record hợp lệ/đã commit |
| Sau data force, trước index delta | Data đã commit, index cũ | Replay data sau `indexAppliedSequence` |
| Trong khi ghi index delta | Index journal có tail dở | Truncate index journal về valid prefix rồi replay lại từ data |
| Sau index delta force, trước checkpoint | Delta có thể được áp dụng lại | Áp dụng idempotent theo sequence/revision |
| Sau checkpoint, trước ack caller | Data và index đã cập nhật | Retry phải nhận diện request/event ID |

Điểm quan trọng là không được để checkpoint index đi trước nội dung index đã xác minh. Nếu checkpoint và index entry nằm trong cùng snapshot, hãy công bố chúng cùng nhau. Nếu index journal append-only, checkpoint có thể được suy ra từ sequence cuối hợp lệ hoặc lưu trong snapshot generation.

## 10. Không cập nhật index trước khi data commit

Một index entry hợp lệ phải trỏ đến record đã tồn tại và được xác nhận. Nếu index được ghi trước data, crash có thể tạo dangling pointer.

Nếu vì lý do hiệu năng cần tạo index entry trong bộ nhớ trước khi data commit, entry đó chỉ là trạng thái pending nội bộ, không được reader bên ngoài sử dụng. Chỉ công bố sau khi data record đã commit. Có thể giữ entry pending trong transaction context rồi chuyển sang visible khi commit marker được ghi và force thành công.

Nếu index được cập nhật trực tiếp tại chỗ, hãy cân nhắc checksum hoặc generation cho từng page/bucket để phát hiện torn write. Nếu index không thể rebuild và phải được bảo vệ như dữ liệu chính, cần WAL hoặc giao thức copy-on-write cho chính index.

## 11. Write-ahead log cho cập nhật index

Write-ahead logging (WAL) ghi thông tin cần thiết để phục hồi trước khi ghi đè các cấu trúc dữ liệu chính. Một record WAL có thể chứa:

- Transaction ID và sequence.
- Khóa cần cập nhật.
- Giá trị index cũ hoặc mới, tùy redo/undo protocol.
- Offset/length của record data.
- Checksum và commit marker.

Quy tắc cơ bản của WAL là log mô tả thay đổi phải được ghi bền vững trước khi dữ liệu mà log bảo vệ được coi là đã cập nhật. Khi recovery, ứng dụng xác định transaction đã commit rồi redo hoặc undo theo protocol.

Với một data log append-only là nguồn chuẩn, data log tự nó có thể đóng vai trò write-ahead source cho index: index chỉ là projection được rebuild từ các record đã commit. Không cần thêm một WAL thứ ba nếu log đã chứa đủ thông tin để tái tạo index. Nếu index chứa trạng thái không thể suy ra từ data log, phải ghi thêm index delta hoặc WAL tương ứng.

## 12. Ghi index theo copy-on-write generation

Nếu index snapshot lớn và cần thay thế toàn bộ, có thể tạo generation mới:

```text
store/
├── data-0008.log
├── index-0008.dat
├── data-0009.log
├── index-0009.dat
└── CURRENT
```

Quy trình:

1. Giữ writer/maintenance lock.
2. Tạo data/index generation mới hoặc snapshot index mới từ data đã commit.
3. Ghi và force các tệp generation.
4. Đọc lại, kiểm tra checksum, sequence và các entry index.
5. Ghi `CURRENT.tmp` trỏ đến generation mới.
6. Force manifest tạm và publish bằng atomic move nếu provider hỗ trợ.
7. Reader mới mở generation được manifest chỉ định.
8. Chỉ xóa generation cũ khi không còn reader/backup cần dùng.

Manifest là điểm công bố duy nhất. Reader không tự chọn file có timestamp mới nhất vì có thể có generation mới chưa hoàn tất. Nếu crash trước khi manifest mới được công bố, generation cũ vẫn là bản hiện hành. Nếu crash sau khi công bố, reader có thể xác minh generation mới.

Atomic move và `force` vẫn có giới hạn theo provider; `force` trên tệp không tự đồng bộ directory entry. Hãy kiểm thử hành vi manifest trên filesystem mục tiêu và ghi rõ mức durability được cam kết.

## 13. Cập nhật index theo key và tránh lost update

Hai writer có thể cập nhật cùng một key gần như đồng thời:

1. Writer A đọc entry revision 8.
2. Writer B cũng đọc revision 8.
3. A ghi data revision 9 và index trỏ revision 9.
4. B ghi data revision 9 khác và ghi index đè entry của A.

Kết quả có thể mất một cập nhật hoặc index trỏ đến record không phải record cuối theo thứ tự commit.

Các cách điều phối:

- Một writer thread xử lý tất cả append và index delta theo thứ tự.
- Khóa toàn store khi thao tác đọc-sửa-ghi.
- Khóa theo key/partition để nhiều key khác nhau chạy song song.
- Dùng revision compare-and-set để phát hiện writer dựa trên trạng thái cũ.

Nếu nhiều key cùng một transaction, cần khóa theo thứ tự toàn cục để tránh deadlock và chỉ công bố index khi transaction đã commit.

## 14. Khóa phải bao trùm ranh giới nhất quán

Nếu chỉ khóa khi append data nhưng nhả khóa trước khi index delta được ghi, writer B có thể append sequence tiếp theo và cập nhật index trước writer A. Điều đó có thể làm index checkpoint nhảy qua record A dù entry A chưa được áp dụng.

Hãy xác định ranh giới khóa theo hợp đồng:

- Nếu một writer queue tuần tự hóa data log, index applier có thể là consumer riêng và duy trì checkpoint riêng.
- Nếu API yêu cầu read-your-writes, writer cần chờ index applier tới sequence vừa commit hoặc tự cập nhật index trong cùng vùng điều phối.
- Nếu dùng nhiều lock file, thống nhất thứ tự lấy khóa và nhả theo thứ tự ngược.
- Dùng một stable lock file cho logical store; không khóa chính data file nếu nó sẽ bị atomic replace.

Khóa trong JVM (`ReentrantLock`) và `FileLock` giữa các process có phạm vi khác nhau. Cần phối hợp local lock trước rồi mới lấy file lock để tránh `OverlappingFileLockException` trong cùng JVM.

## 15. Xử lý delete bằng tombstone

Xóa một khóa không nhất thiết có nghĩa xóa ngay record cũ khỏi data log. Với append-only store, ghi một tombstone:

```text
seq=520 PUT account-A offset=...
seq=538 DELETE account-A
```

Index cập nhật `account-A` thành deleted hoặc loại khỏi map lookup nhưng vẫn cần lưu tombstone/sequence đủ lâu để replay và replication không làm sống lại record cũ.

Nếu xóa index entry ngay mà không ghi tombstone vào nguồn chuẩn, khi rebuild từ data log cũ ứng dụng có thể khôi phục lại key đã xóa. Tombstone chỉ được loại bỏ khi compaction đã xác nhận mọi snapshot/consumer cần thiết đã đi qua sequence xóa.

## 16. Reader cần xác minh index entry

Một lookup không nên tin offset một cách mù quáng. Reader có thể:

1. Đọc entry index và kiểm tra generation/segment ID.
2. Kiểm tra offset, length nằm trong kích thước segment.
3. Đọc record bằng positional I/O.
4. Kiểm tra framing, checksum và key bên trong record.
5. So sánh sequence/revision của record với entry.
6. Nếu mismatch, đánh dấu index suspect và fallback scan/rebuild theo policy.

Việc xác minh key trong record đặc biệt quan trọng khi index bị hỏng hoặc offset lỗi. Nếu entry `account-A` trỏ đến record `account-B`, reader phải báo corruption; không trả payload của B dưới key A.

Để giảm chi phí, có thể xác minh checksum khi mở segment hoặc theo page/block, rồi chỉ kiểm tra entry metadata trên mỗi lookup. Mức kiểm tra phải phù hợp với threat model và hậu quả của việc trả sai dữ liệu.

## 17. Phát hiện index stale hoặc index ahead

So sánh watermark:

| Điều kiện | Diễn giải | Hành động |
|---|---|---|
| `indexAppliedSequence < dataCommittedSequence` | Index stale | Replay data log sau checkpoint |
| `indexAppliedSequence == dataCommittedSequence` | Watermark khớp | Vẫn kiểm tra generation/checksum khi cần |
| `indexAppliedSequence > dataCommittedSequence` | Index có thể thuộc generation khác hoặc đã ghi sai | Không dùng index; xác minh manifest/backup |
| Watermark bằng nhưng generation khác | Có thể là index của log khác | Từ chối hoặc rebuild |
| Entry sequence lớn hơn watermark | Entry chưa được commit trong index snapshot | Không công bố entry |

Không chỉ so sánh sequence số học khi có nhiều partition hoặc generation. Watermark phải được gắn với log ID, partition ID, epoch và generation.

## 18. Rebuild index từ data log

Nếu data log là nguồn chuẩn, rebuild có thể thực hiện bằng cách quét từ sequence đầu của generation:

1. Lấy recovery/maintenance lock để ngăn writer thay đổi nguồn trong lúc scan, hoặc dùng snapshot/segment đã đóng.
2. Tạo index generation tạm mới.
3. Đọc record data theo thứ tự sequence.
4. Bỏ qua record chưa commit hoặc transaction thiếu commit marker.
5. Với mỗi `PUT`, cập nhật key sang offset/length/revision mới nhất.
6. Với mỗi `DELETE`, áp dụng tombstone.
7. Ghi `indexAppliedSequence` tại ranh giới commit đã xử lý.
8. Force và xác minh index mới.
9. Publish generation bằng manifest.
10. Chỉ sau đó mới mở lookup bằng index mới.

Rebuild cần deterministic: cùng một data log và cùng schema phải tạo ra cùng mapping. Nếu thứ tự hoặc luật chọn record mới nhất không rõ, rebuild có thể tạo index khác với lần chạy trước.

## 19. Replay index delta phải idempotent

Nếu index delta có sequence 601 được áp dụng rồi nhưng ứng dụng crash trước khi checkpoint index được lưu, startup có thể replay delta 601 lần nữa. Hành động `SET key -> entry` có thể idempotent nếu cùng sequence và cùng payload; hành động `increment count` hoặc thêm một node duplicate vào danh sách thì không.

Mỗi delta nên chứa sequence và revision. Khi áp dụng:

- Nếu delta sequence nhỏ hơn watermark, bỏ qua theo policy.
- Nếu bằng watermark, xác minh delta identity; cùng sequence nhưng payload khác là corruption.
- Nếu đúng sequence kế tiếp, áp dụng.
- Nếu vượt sequence mong đợi, báo gap hoặc tìm lại delta thiếu.

Nếu index snapshot và checkpoint được công bố cùng một generation, crash trước publish giữ generation cũ; crash sau publish giữ cả mapping và watermark mới.

## 20. Nhiều record trong một transaction

Một giao dịch cập nhật nhiều key có thể cần thay đổi nhiều entry index:

```text
BEGIN tx-91
  PUT account-A
  PUT account-B
  DELETE account-C
COMMIT tx-91
```

Nếu reader thấy index A mới, B cũ và C chưa xóa, trạng thái có thể vi phạm invariant nghiệp vụ. Hãy chỉ áp dụng index delta của transaction sau khi commit marker data hợp lệ. Với index được publish bằng generation, tạo generation chứa toàn bộ delta rồi đổi manifest một lần.

Nếu index cập nhật từng entry tại chỗ, cần WAL/transaction protocol để recovery redo hoặc undo toàn bộ transaction. Đừng giả định `force()` từng entry làm các thay đổi nhiều key trở thành nguyên tử.

## 21. Compaction data và index

Compaction có thể di chuyển record sang segment mới, khiến offset thay đổi. Index cũ khi đó không còn hợp lệ dù key và payload không đổi.

Một quy trình an toàn:

1. Chọn snapshot sequence `S` và giữ compaction lock.
2. Tạo segment data mới chứa record còn hiệu lực đến `S`.
3. Tạo index mới trỏ đến offset của segment mới.
4. Xác minh mọi entry trỏ đến record đúng key/revision.
5. Force data và index generation.
6. Publish manifest chứa generation mới và sequence `S`.
7. Giữ generation cũ đến khi reader cũ kết thúc và backup policy cho phép xóa.

Không cập nhật index trỏ sang offset mới trước khi segment data mới được công bố hợp lệ. Reader cần dùng manifest snapshot để không trộn index generation mới với data generation cũ.

## 22. Kiểm thử các điểm crash và consistency

| Điểm lỗi | Trạng thái có thể có | Tiêu chí kiểm thử |
|---|---|---|
| Crash trước data append | Không có record mới | Retry không tạo thay đổi ngoài ý muốn |
| Crash giữa data record | Tail chưa hoàn chỉnh | Recovery nhận diện và bỏ tail theo protocol |
| Sau data force, trước index delta | Data mới, index cũ | Rebuild/replay index tìm được record mới |
| Giữa index delta | Index journal có tail dở | Truncate index journal và replay lại |
| Sau index delta, trước checkpoint | Delta có thể được replay lần nữa | Apply idempotent, không tạo entry trùng |
| Checkpoint trước entry (fixture lỗi) | Index watermark ahead | Recovery từ chối index hoặc rebuild |
| Index trỏ nhầm key/offset | Lookup có thể trả sai record | Reader xác minh key, sequence và checksum |
| Hai writer cùng key | Lost update có nguy cơ | Lock/revision ngăn cập nhật cũ ghi đè |
| Crash giữa nhiều key trong transaction | Index một phần | Recovery áp dụng toàn bộ hoặc loại bỏ transaction |
| Compaction giữa publish | Data/index generation không khớp | Manifest giữ generation cũ hoặc mới nhất quán |

Kiểm thử nên tiêm lỗi tại từng ranh giới ghi, force, checkpoint và publish. Process kill không mô phỏng đầy đủ OS crash hoặc power loss; nếu yêu cầu độ bền ở các mức đó, kiểm thử riêng trên VM/filesystem/thiết bị mục tiêu.

## 23. Quan sát và vận hành

Các metric hữu ích:

- `dataCommittedSequence`.
- `indexAppliedSequence`.
- `indexLagRecords` theo từng log/partition.
- Số lookup phải fallback scan.
- Số entry checksum/key/revision mismatch.
- Thời gian replay và rebuild index.
- Generation hiện hành và generation đang được reader sử dụng.
- Số tombstone còn giữ và watermark retention.
- Số lần index bị rebuild sau startup.

Nếu index lag tăng, kiểm tra tốc độ data writer và index applier. Nếu lookup mismatch tăng, kiểm tra compaction, offset arithmetic, generation và concurrent update. Nếu rebuild thường xuyên, cần tìm nguyên nhân gốc như checkpoint không bền vững, index journal bị cắt hoặc protocol publish sai.

Không log payload nhạy cảm. Key có thể cần hash hoặc redaction; sequence, generation, offset và error category thường đủ cho chẩn đoán.

## 24. Checklist triển khai

Trước khi phát hành cơ chế ghi dữ liệu và index, hãy xác nhận:

- Đã xác định data store hay index là nguồn sự thật chưa?
- Index có thể rebuild từ data log không?
- Record data được commit trước khi index trỏ đến nó chưa?
- Index delta có sequence, revision, offset, length và generation không?
- `indexAppliedSequence` được lưu cùng index state một cách an toàn không?
- Reader có xác minh key/checksum/revision của record tại offset không?
- Index stale có quy trình replay/fallback rõ ràng không?
- Index ahead hoặc generation mismatch có bị từ chối không?
- Writer và index applier có khóa và thứ tự cập nhật thống nhất không?
- Giao dịch nhiều key có commit marker và recovery protocol không?
- Tombstone được giữ đến khi retention/compaction an toàn không?
- Compaction publish data và index bằng cùng generation/manifest không?
- Có kiểm thử crash ở từng điểm ghi và checkpoint không?
- Có backup và quy trình rebuild/restore đã được thử nghiệm không?

Phối hợp data và index cần một nguồn dữ liệu chuẩn, một thứ tự ghi và một ranh giới commit rõ ràng. Với index có thể dựng lại, hãy commit data log trước, rồi áp dụng index delta theo sequence; checkpoint chỉ tiến sau khi mapping tương ứng đã được xác minh. Khi cần thay toàn bộ index, dùng generation mới và manifest làm điểm công bố. Kết hợp khóa, idempotency, validation khi lookup và rebuild từ data log giúp hệ thống phục hồi được sau crash mà không để index trỏ đến dữ liệu chưa commit hoặc làm mất cập nhật mới.
