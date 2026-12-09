# Hợp nhất dữ liệu để loại bỏ phiên bản cũ và bản ghi xóa

Trong hệ thống lưu trữ bằng tệp, cập nhật một record thường không ghi đè record cũ ngay lập tức. Ứng dụng có thể nối một phiên bản mới vào log hoặc ghi vào segment mới, còn phiên bản cũ vẫn nằm trên đĩa. Khi xóa một key, hệ thống cũng thường ghi một bản ghi xóa (tombstone) để báo rằng các phiên bản cũ hơn không còn được nhìn thấy.

Compaction là quá trình đọc các segment đầu vào, hợp nhất chúng theo thứ tự key và phiên bản, loại bỏ dữ liệu đã lỗi thời theo quy tắc an toàn, rồi ghi ra một generation mới gọn hơn. Compaction có thể giảm dung lượng, số segment cần tra cứu và số lần đọc không cần thiết. Tuy nhiên, xóa nhầm phiên bản hoặc tombstone có thể làm dữ liệu cũ xuất hiện trở lại, phá vỡ snapshot đang được reader sử dụng hoặc khiến recovery không còn đủ thông tin.

Vì vậy, compaction phải hiểu thứ tự phiên bản, ranh giới snapshot, phạm vi segment và điều kiện retention trước khi loại bỏ bất kỳ record nào.

## 1. Vì sao cần compaction?

Giả sử ứng dụng cập nhật cùng một key nhiều lần:

~~~text
segment-01:
  customer-42, seq=10, value="Gold"

segment-02:
  customer-42, seq=18, value="Platinum"

segment-03:
  customer-42, seq=25, value="Diamond"
~~~

Nếu quy tắc đọc chọn sequence mới nhất, giá trị hiện tại là Diamond. Hai phiên bản trước không còn cần cho reader mới nếu hệ thống không hỗ trợ snapshot lịch sử.

Một key đã bị xóa có thể trông như sau:

~~~text
segment-01:
  order-77, seq=12, PUT, value="..."

segment-02:
  order-77, seq=20, PUT, value="..."

segment-03:
  order-77, seq=31, DELETE
~~~

Tombstone ở sequence 31 che các phiên bản PUT cũ. Nếu chỉ xóa tombstone mà để lại PUT ở segment cũ, lần tra cứu tiếp theo có thể trả lại order-77 dù người dùng đã xóa nó. Đây là hiện tượng resurrection (dữ liệu cũ sống lại).

Compaction giải quyết cả hai loại dư thừa:

- Nhiều phiên bản của một key có thể được rút gọn theo chính sách snapshot.
- Tombstone và phiên bản cũ có thể được loại bỏ khi hệ thống chứng minh không còn reader hoặc segment nào cần chúng.
- Nhiều segment nhỏ có thể được hợp nhất thành ít segment lớn hơn.
- Index, Bloom filter và manifest có thể được xây dựng lại đồng bộ với dữ liệu đầu ra.

### Compaction khác với backup và snapshot

| Khái niệm | Mục đích | Có loại bỏ phiên bản cũ không? |
|---|---|---|
| Backup | Giữ bản sao để khôi phục | Không; thường phải giữ đủ dữ liệu cần khôi phục |
| Snapshot | Cho reader một trạng thái nhất quán tại một thời điểm | Không; có thể cần giữ phiên bản lịch sử |
| Compaction | Hợp nhất segment và loại dữ liệu không còn cần | Có, theo retention và snapshot policy |
| Cleanup | Xóa file tạm, generation hết hạn hoặc dữ liệu mồ côi | Có thể xóa file, nhưng cần xác minh ownership và retention |

Compaction không phải thao tác xóa file cũ ngay khi đã tạo file mới. Generation đầu ra phải được xác thực và công bố trước; các segment đầu vào chỉ được xóa sau khi không còn reader, snapshot, backup hoặc quy trình recovery nào cần chúng.

## 2. Mô hình record có phiên bản và tombstone

Một record có thể được biểu diễn bằng các trường:

| Trường | Ý nghĩa |
|---|---|
| key | Khóa logic của record |
| sequence | Số thứ tự tăng đơn điệu trong phạm vi log hoặc partition |
| kind | Loại thao tác: PUT hoặc DELETE |
| value | Payload của PUT; DELETE không có payload |
| timestamp | Thời điểm ghi, nếu nghiệp vụ cần |
| checksum | Kiểm tra tính toàn vẹn của record |

Ví dụ:

~~~text
key=account-9, sequence=41, kind=PUT, value="active"
key=account-9, sequence=56, kind=PUT, value="suspended"
key=account-9, sequence=72, kind=DELETE
~~~

Reader hiện tại chọn record có sequence cao nhất cho key. Nếu record thắng là PUT, key tồn tại. Nếu record thắng là DELETE, key được xem như không tồn tại.

Không dùng timestamp đơn lẻ làm thứ tự phiên bản nếu đồng hồ có thể lệch hoặc hai writer có cùng timestamp. Sequence cần được cấp theo một quy tắc nhất quán, ví dụ một sequencer cho partition hoặc sequence tăng theo log. Nếu nhiều partition có sequence độc lập, phải đưa partition ID vào phạm vi so sánh hoặc dùng version vector/metadata khác phù hợp.

### Tombstone là dữ liệu điều khiển

Tombstone không chỉ là một record rỗng. Nó mang ý nghĩa rằng mọi phiên bản cũ hơn của key phải bị che khuất. Khi merge, tombstone phải tham gia thứ tự phiên bản giống PUT.

~~~text
PUT(seq=12) < PUT(seq=20) < DELETE(seq=31)
                              |
                              +-- key bị xóa đối với reader mới
~~~

Tombstone cần tồn tại đủ lâu để mọi segment chứa PUT cũ đã được xử lý hoặc được chứng minh không thể xuất hiện trong lookup. Nếu hệ thống có snapshot lịch sử, tombstone còn cần tồn tại để reader có sequence cũ hơn thời điểm xóa có thể nhìn thấy phiên bản trước đó.

### Xác định thứ tự phiên bản

Một quy tắc phổ biến là sắp xếp theo:

1. Key tăng dần theo comparator được công bố.
2. Sequence giảm dần trong cùng key.
3. Nếu sequence trùng, áp dụng quy tắc tie-break xác định hoặc xem là xung đột dữ liệu.

Không dựa vào thứ tự tên file để chọn phiên bản mới nhất. Tên segment chỉ giúp nhận diện nguồn dữ liệu; sequence trong record mới là thứ tự nghiệp vụ.

Nếu hai record có cùng key và sequence nhưng payload hoặc kind khác nhau, không tự chọn một bản theo thứ tự đọc. Đây có thể là lỗi cấp sequence hoặc corruption; compaction nên dừng và báo lỗi để điều tra.

## 3. Snapshot reader quyết định phiên bản nào được giữ

Nếu ứng dụng chỉ hỗ trợ trạng thái hiện tại, compaction có thể giữ phiên bản mới nhất của mỗi key. Nhưng nếu reader có thể mở snapshot tại sequence cũ, compaction phải giữ đủ phiên bản để phục vụ các snapshot đó.

Giả sử một key có các phiên bản:

~~~text
seq=10 PUT "A"
seq=20 PUT "B"
seq=30 DELETE
seq=40 PUT "C"
~~~

Một reader có snapshot sequence 25 phải thấy B. Reader có snapshot sequence 35 phải thấy key đã bị xóa. Reader có snapshot sequence 45 phải thấy C.

Nếu compaction chỉ giữ seq=40, reader ở sequence 25 sẽ mất dữ liệu đúng theo snapshot của nó.

### Low watermark

Một cách phổ biến là xác định low watermark (ranh giới snapshot cũ nhất còn được phép đọc). Gọi watermark là W:

- Giữ mọi phiên bản có sequence lớn hơn W vì các snapshot mới hơn có thể cần chúng.
- Với mỗi key, giữ thêm phiên bản mới nhất có sequence nhỏ hơn hoặc bằng W, vì nó là phiên bản mà snapshot tại W cần nhìn thấy.
- Có thể loại các phiên bản cũ hơn nữa nếu chúng không cần cho backup, replication hoặc chính sách lịch sử khác.

Ví dụ W = 25:

~~~text
seq=10 PUT "A"      -> có thể loại
seq=20 PUT "B"      -> giữ: phiên bản tại watermark
seq=30 DELETE       -> giữ: snapshot mới hơn 30 cần thấy xóa
seq=40 PUT "C"      -> giữ: snapshot mới hơn 40 cần thấy giá trị mới
~~~

Watermark phải được tính từ các snapshot/reader đang hoạt động và những ràng buộc retention khác. Nếu một reader có thể tiếp tục dùng snapshot sequence 12, W không thể là 25. Hệ thống cần đăng ký snapshot, lease hoặc một chính sách giới hạn tuổi snapshot có thể kiểm chứng.

### Snapshot không được phép sống lâu vô hạn nếu compaction cần giải phóng dung lượng

Một reader giữ snapshot cũ có thể khiến nhiều phiên bản phải tồn tại lâu. Đây là đánh đổi thực tế:

- Cho phép snapshot lâu hơn làm tăng dung lượng giữ lại.
- Giới hạn tuổi snapshot giúp compaction thu hồi dữ liệu sớm hơn.
- Reader hết lease phải được xử lý rõ ràng: từ chối tiếp tục, mở snapshot mới hoặc báo lỗi.
- Không tự ý xóa phiên bản đang được snapshot hợp lệ tham chiếu.

Snapshot retention là một hợp đồng giữa storage engine và reader. Không thể giải quyết bằng cách chỉ kiểm tra thời gian sửa file.

## 4. Khi nào được loại bỏ tombstone?

Có thể loại bỏ tombstone chỉ khi hệ thống chứng minh rằng không còn đường đọc hợp lệ nào có thể nhìn thấy một phiên bản cũ bị tombstone che khuất.

Các điều kiện thường cần đồng thời:

1. Sequence của tombstone không lớn hơn low watermark (sequence <= W), nên không snapshot còn hoạt động nào cần nhìn thấy phiên bản trước thời điểm xóa.
2. Tất cả segment có thể chứa phiên bản PUT cũ hơn đã được đưa vào cùng compaction hoặc đã được chứng minh không còn chứa key đó.
3. Không có segment chưa compact ở tầng khác có thể làm key cũ xuất hiện lại.
4. Backup, replica, export hoặc consumer cần tombstone đã xử lý tới sequence tương ứng.
5. Chính sách retention và khôi phục cho phép loại bỏ thông tin xóa đó.

Nếu compaction chỉ xử lý một số segment, tombstone thường phải được giữ lại. Một segment khác chưa được chọn có thể vẫn chứa PUT cũ. Nếu xóa tombstone quá sớm, lookup qua segment còn lại có thể trả lại dữ liệu đã xóa.

### Ví dụ tombstone chưa được phép purge

~~~text
L0/segment-A: key=x, seq=10, PUT
L0/segment-B: key=x, seq=20, DELETE
L1/segment-C: key=x, seq=5,  PUT

Compaction chỉ merge A và B:
  kết quả: tombstone seq=20

Segment C vẫn còn PUT seq=5.
Nếu loại tombstone seq=20 ngay:
  lookup có thể trả lại PUT seq=5 từ C.
~~~

Tombstone phải được giữ cho tới khi compaction bao phủ segment C hoặc có bằng chứng khác rằng mọi dữ liệu cũ hơn đã bị loại.

### Tombstone ở bottommost level

Một số storage engine chỉ purge tombstone khi compaction đã bao phủ tầng thấp nhất (bottommost level) trong phạm vi key tương ứng. Khi đó, không còn tầng sâu hơn nào chứa phiên bản cũ có thể xuất hiện lại.

Nếu compaction không bao phủ toàn bộ key range, cần kiểm tra range overlap. Tombstone cho key m có thể purge khi mọi segment có thể chứa key m đã được xét; không nhất thiết phải compact toàn bộ database nếu metadata range đủ tin cậy.

### DELETE và expiry không hoàn toàn giống nhau

TTL/expiry có thể tạo ra một trạng thái hết hạn dựa trên thời gian. Nếu reader snapshot cần tái hiện trạng thái tại một thời điểm lịch sử, phải quy định expiry được đánh giá theo thời điểm nào. Không tự chuyển record hết hạn thành tombstone rồi purge nếu các snapshot cũ vẫn cần nhìn thấy giá trị trước khi hết hạn.

Có hai cách diễn giải TTL thường gặp:

- **Expiry theo thời gian đọc:** record hết hạn khi thời điểm đọc lớn hơn hoặc bằng expiresAt; khoảng hiệu lực là [createdAt, expiresAt). Snapshot lịch sử phải biết thời điểm đọc logic của nó để quyết định record còn hiệu lực hay không.
- **Expiry thành một thay đổi dữ liệu:** một tác vụ tạo tombstone tại sequence xác định. Từ đó, expiry tuân theo cùng quy tắc phiên bản và watermark như DELETE.

Không trộn hai cách diễn giải trong cùng một store nếu không có schema/version và quy tắc chuyển đổi rõ ràng. Nếu compaction tự tạo tombstone từ đồng hồ hiện tại, phải ghi nhận sequence hoặc mốc logic có thể tái lập; không dùng wall-clock timestamp làm thứ tự phiên bản thay cho sequence.

## 5. Chọn phạm vi dữ liệu đầu vào

Compaction không được quét một nhóm file tùy ý rồi giả định phần còn lại không chứa phiên bản cũ. Trước khi chạy, cần xác định input set từ manifest/catalog:

- Danh sách segment và generation đang được publish.
- Level hoặc partition của từng segment.
- Key range từ minKey đến maxKey.
- Sequence range từ minSequence đến maxSequence.
- Snapshot/reader watermark nhỏ nhất còn hiệu lực.
- Replica, backup, export hoặc consumer watermark nếu chúng cần tombstone.
- Các segment khác có thể chứa key cũ trong cùng key range.

Mỗi job nên có compaction ID, input generation, danh sách input segment IDs, key range, sequence range và watermark đã chụp tại lúc bắt đầu. Input segment phải immutable trong suốt job; pin hoặc lease ngăn GC xóa chúng trước khi job hoàn tất.

### Chọn input theo level và key range

Trong LSM-style store, segment ở level thấp thường có thể chồng lấn key range, trong khi level cao có thể được tổ chức để các file ít hoặc không chồng lấn. Khi chọn input:

1. Chọn một hoặc nhiều segment cần giảm read amplification.
2. Mở rộng tập input để bao gồm các segment cùng level/range có thể chứa phiên bản cũ của những key liên quan.
3. Kiểm tra overlap với các level sâu hơn trước khi quyết định purge tombstone.
4. Ước lượng kích thước output và dung lượng trống cần thiết.
5. Ghi lại input manifest version để phát hiện thay đổi đồng thời.

Compaction một phần có thể hợp nhất dữ liệu nhưng thường phải giữ tombstone. Chỉ compaction bao phủ toàn bộ nguồn có thể chứa phiên bản cũ trong phạm vi key mới đủ điều kiện loại tombstone.

## 6. Thuật toán merge và giữ phiên bản

Đầu vào đã được sắp xếp theo key và sequence có thể được hợp nhất bằng k-way merge. Mỗi input giữ một cursor; priority queue chọn record kế tiếp theo comparator thống nhất. Bộ nhớ chỉ cần tỷ lệ với số input stream và các phiên bản của key đang xử lý, thay vì nạp toàn bộ dữ liệu vào RAM.

Quy tắc comparator phải ổn định qua mọi phiên bản chương trình:

1. So sánh key bằng comparator đã định nghĩa trong format.
2. Trong cùng key, sequence giảm dần.
3. Nếu sequence bằng nhau, kiểm tra record có giống hệt nhau theo identity/checksum hay không; nếu khác payload hoặc kind thì báo conflict/corruption.

Pseudocode rút gọn:

~~~text
watermark = minimum_active_snapshot_sequence()
inputs = pin_and_open_selected_segments()

for each key in merged_key_order(inputs):
    versions = read_all_versions_for_key_descending_sequence()
    verify_no_conflicting_duplicate_sequences(versions)

    keep all versions where sequence > watermark
    keep newest version where sequence <= watermark

    if newest_at_or_below_watermark is DELETE:
        if all_older_sources_for_key_are_covered
           and no_snapshot_replica_backup_needs_tombstone:
            drop tombstone and older versions
        else:
            keep tombstone

    write retained versions to output segment

finish output, build index/filter, verify checksums
publish new manifest generation
~~~

Đây là logic khái niệm. Triển khai thực tế cần stream từng key, giới hạn số phiên bản cùng key, kiểm tra overflow/record length và xử lý I/O lỗi. Không được bỏ qua record hỏng rồi tiếp tục merge như thể dữ liệu hợp lệ.

### Ví dụ giữ phiên bản theo watermark

Giả sử watermark W = 25 và input set bao phủ đầy đủ các segment liên quan:

| Sequence | Record | Quyết định |
|---:|---|---|
| 10 | PUT A | Loại nếu không có retention khác |
| 20 | PUT B | Giữ làm phiên bản tại W |
| 30 | DELETE | Giữ vì snapshot mới hơn 30 cần thấy trạng thái xóa |
| 40 | PUT C | Giữ vì snapshot mới hơn 40 cần thấy giá trị mới |

Reader tại sequence 25 thấy B; reader tại 35 thấy key đã bị xóa; reader tại 45 thấy C. Nếu có reader sequence 12, watermark thực tế phải thấp hơn hoặc bằng 12 và quy tắc giữ phiên bản sẽ khác.

### Trường hợp duplicate và sequence gap

Hai record cùng key/sequence và cùng nội dung có thể là duplicate do retry, nhưng chỉ được gộp nếu format định nghĩa identity và semantics idempotent. Nếu cùng sequence mà khác kind hoặc payload, dừng compaction và báo lỗi. Sequence gap không nhất thiết là corruption nếu sequence được cấp toàn cục cho nhiều partition; phải so sánh trong đúng phạm vi sequence đã định nghĩa.

## 7. Ghi output và publish generation mới

Compaction không sửa input segment tại chỗ. Output được ghi thành file mới trong staging để crash không làm mất nguồn dữ liệu:

1. Tạo thư mục staging gắn với compaction ID và generation đích.
2. Ghi segment output theo thứ tự key/sequence; mỗi block có length và checksum.
3. Force segment output.
4. Xây index, sparse index, Bloom filter hoặc metadata range từ output; force các file này.
5. Tạo manifest mới tham chiếu output và giữ nguyên các segment không thuộc input set.
6. Kiểm tra manifest, số record, key range, sequence range và digest.
7. Force manifest rồi publish pointer/generation theo commit protocol.
8. Chỉ sau publish bền vững mới đánh dấu input segment là retired.

Manifest mới phải được xây từ manifest hiện hành đã reconcile, không chỉ từ bản chụp lúc compaction bắt đầu. Nếu writer đã append segment mới trong lúc compaction chạy, manifest publish phải giữ các segment mới đó.

~~~mermaid
flowchart TD
    A[Pin input generation and segments] --> B[Merge into staging]
    B --> C[Force output segments and indexes]
    C --> D[Build and validate new manifest]
    D --> E{Base manifest still compatible?}
    E -->|Yes| F[Publish new generation]
    E -->|No| G[Rebase metadata or retry]
    F --> H[Retire input segments]
    H --> I[Wait for reader and backup pins]
    I --> J[Garbage collect old files]
~~~

Nếu publish thất bại hoặc kết quả không xác định, không xóa input. Startup recovery phải đối chiếu CURRENT, manifest và compaction ID để biết output đã được publish hay vẫn chỉ là staging.

## 8. Writer đồng thời và chống mất cập nhật

Compaction thường chạy nền trong khi writer tiếp tục append. Cần phân biệt:

- **Input data:** segment immutable đã được pin khi job bắt đầu.
- **Concurrent writes:** segment mới hoặc journal mới được tạo sau input generation.
- **Manifest publication:** thay đổi metadata phải giữ cả output compaction và concurrent writes.

Một quy trình an toàn có thể:

1. Chụp base manifest version và pin input segment.
2. Merge input mà không khóa writer trong toàn bộ thời gian dài.
3. Khi chuẩn bị publish, lấy lock ngắn cho metadata/manifest.
4. Đọc lại CURRENT và manifest mới nhất.
5. Xác minh input segment vẫn còn được tham chiếu và không có compaction khác đã thay thế chúng.
6. Tạo manifest mới bằng cách loại đúng input segment, thêm output và giữ mọi segment được append sau base version.
7. Nếu điều kiện không còn đúng, rebase có kiểm soát hoặc bỏ output để chạy lại.
8. Publish pointer nguyên tử theo protocol.

Không publish một manifest cũ chỉ vì compaction đã hoàn tất. Làm vậy có thể xóa khỏi catalog những segment được writer tạo trong lúc merge, gây mất dữ liệu logic dù file vật lý vẫn còn.

Tombstone purge cần thận trọng hơn merge thông thường. Nếu một segment mới được thêm hoặc một input bị bỏ khỏi job có thể chứa phiên bản PUT cũ hơn, không purge tombstone cho key/range đó. Khi không chứng minh được phạm vi bao phủ, giữ tombstone và để lần compaction rộng hơn xử lý sau.

## 9. Crash recovery trong compaction

Compaction cần có trạng thái bền vững hoặc có thể suy ra từ manifest:

| Điểm crash | Trạng thái có thể còn lại | Recovery |
|---|---|---|
| Trước khi ghi output | Chỉ input segment | Bỏ job hoặc chạy lại |
| Giữa lúc ghi segment | Temp/staging không hoàn chỉnh | Không tham chiếu; quarantine/xóa sau khi xác minh |
| Sau force output, trước manifest | Output hoàn chỉnh nhưng orphan | Có thể bỏ hoặc resume nếu job metadata đủ tin cậy |
| Sau manifest staging, trước publish | Output và manifest chưa active | Giữ input; reconcile transaction |
| Sau publish, trước retire input | Generation mới active, input còn nguyên | Xác minh manifest rồi đánh dấu input retired |
| Sau retire, trước GC | Input chưa bị xóa | GC tiếp tục sau khi kiểm tra reader/backup pin |
| Giữa GC | Một phần file cũ đã xóa | Đọc manifest hiện hành; chỉ tiếp tục xóa file không còn được tham chiếu |

Recovery không dựa vào tên file hoặc timestamp để đoán trạng thái. Dùng generation ID, compaction ID, manifest digest và commit record. Xóa file phải là bước cuối và có thể chạy lại an toàn.

Nếu output đã publish nhưng event log vận hành chưa ghi, manifest/CURRENT là nguồn xác định trạng thái commit. Log giúp điều tra; nó không thay thế commit metadata.

## 10. Retention, backup và replication

Snapshot watermark chỉ là một trong các giới hạn giữ dữ liệu. Trước khi purge version hoặc tombstone, tính cả:

- Snapshot/reader đang hoạt động.
- Backup snapshot và thời gian retention.
- Replica hoặc follower chưa nhận tới sequence tương ứng.
- Consumer/export job cần đọc log lịch sử.
- Audit hoặc chính sách khôi phục yêu cầu giữ record xóa.
- Migration job đang đọc generation cũ.

Backup nhất quán phải pin generation hoặc snapshot cùng manifest và journal boundary. Nếu backup chỉ sao chép một số segment trong lúc compaction publish, nó có thể tạo bản sao không đầy đủ. Tombstone có thể cần giữ lâu hơn low watermark của reader nếu backup/replica vẫn cần nó.

Nếu replication có lag, cần một replication watermark. Tombstone chỉ có thể purge khi mọi replica bắt buộc đã tiến qua sequence xóa và không còn cơ chế bootstrap nào cần segment cũ. Với replica offline quá lâu, policy phải quy định snapshot rebuild hay từ chối catch-up; không giữ tombstone vô hạn mà không có giới hạn vận hành.

## 11. Scheduling, dung lượng và backpressure

Compaction tiêu thụ CPU, memory, disk bandwidth và dung lượng tạm. Trong lúc output chưa publish, input và output cùng tồn tại; dung lượng đỉnh có thể gần bằng input cộng output và overhead.

Các tín hiệu để lập lịch:

- Số segment nhỏ ở level thấp.
- Read amplification hoặc số file phải mở cho một lookup.
- Tỷ lệ byte/version đã lỗi thời.
- Tombstone density và số key đã xóa.
- Compaction debt hoặc tuổi segment.
- Dung lượng trống và tốc độ tăng dữ liệu.
- Snapshot/replica watermark đang giữ lại nhiều dữ liệu.

Điều khiển tải:

- Giới hạn số compaction đồng thời theo disk/partition.
- Throttle read/write bytes mỗi giây.
- Ưu tiên job giảm read amplification hoặc ngăn hết dung lượng.
- Dừng tạo job mới khi disk reserve thấp.
- Tránh nhiều job chọn cùng input range.
- Hủy hoặc retry job khi input manifest đã thay đổi không tương thích.
- Đặt quota cho staging và dọn orphan sau reconcile.

Không chạy compaction chỉ theo timer cố định mà bỏ qua workload. Cũng không trì hoãn vô hạn: compaction debt tăng có thể làm read latency và disk usage tăng cho tới khi store không còn đủ chỗ ghi output.

## 12. Metrics và log vận hành

Mỗi job nên có compaction ID, input generation, output generation, danh sách input segment, key range, watermark, start/end time và outcome.

Metrics hữu ích:

| Metric | Ý nghĩa |
|---|---|
| compaction_duration_seconds | Thời gian một job |
| compaction_input_bytes_total | Byte đọc từ input |
| compaction_output_bytes_total | Byte ghi ra output |
| compaction_records_dropped_total | Phiên bản cũ bị loại |
| compaction_tombstones_kept_total | Tombstone phải giữ lại |
| compaction_tombstones_purged_total | Tombstone đủ điều kiện purge |
| compaction_pending_segments | Số segment chờ compact |
| compaction_debt_bytes | Ước lượng dữ liệu cần compact |
| compaction_staging_bytes | Dung lượng output chưa publish |
| compaction_failures_total | Job thất bại theo error code |
| snapshot_oldest_sequence | Watermark snapshot cũ nhất |
| replication_low_watermark | Tiến độ replica chậm nhất |

Không dùng key hoặc segment ID làm metric label nếu cardinality không được giới hạn; các ID chi tiết nằm trong structured log. Alert khi compaction debt tăng liên tục, staging chiếm nhiều dung lượng, watermark bị giữ quá lâu hoặc tombstone purge bị trì hoãn bất thường.

## 13. Kiểm thử tính đúng đắn của merge

Tạo một reference model đơn giản trong bộ nhớ để tính kết quả kỳ vọng tại từng snapshot sequence. Sinh chuỗi thao tác PUT/DELETE ngẫu nhiên, chia thành nhiều segment, rồi so sánh kết quả trước và sau compaction.

Các nhóm test cần có:

1. Nhiều PUT cùng key: chỉ giữ các version cần cho watermark.
2. DELETE mới nhất: key không xuất hiện với reader mới.
3. Snapshot cũ: reader vẫn thấy phiên bản đúng tại sequence của nó.
4. Tombstone và PUT cũ nằm ở các segment khác nhau: không resurrection.
5. Partial compaction: tombstone phải được giữ khi segment cũ còn ngoài input.
6. Bottommost compaction: purge tombstone chỉ khi key range được bao phủ đầy đủ.
7. Duplicate key/sequence giống nhau: xử lý theo identity policy.
8. Duplicate key/sequence khác payload: compaction phải fail.
9. Sequence gap: đánh giá trong đúng phạm vi partition.
10. Concurrent append: manifest publish không làm mất segment mới.
11. Hai compaction chọn input chồng lấn: chỉ một job được publish theo base version hợp lệ.
12. Reader giữ snapshot: GC không xóa segment đang pin.
13. Backup/replica lag: tombstone chưa bị purge.
14. Crash tại từng bước staging, force, manifest, publish, retire và GC.
15. Checksum hỏng ở input: dừng compaction, không tạo output được coi là hợp lệ.
16. Disk full hoặc I/O error: input còn nguyên và job có thể retry.

Property test nên kiểm tra rằng với mọi snapshot còn hiệu lực, kết quả lookup trước và sau compaction giống nhau. Nếu store chỉ hỗ trợ trạng thái hiện tại, property có thể giới hạn ở latest committed sequence nhưng vẫn phải kiểm tra tombstone không làm key cũ sống lại.

## 14. Checklist trước khi publish compaction

- [ ] Input segment lấy từ manifest hợp lệ và đã được pin.
- [ ] Key comparator và sequence ordering ổn định.
- [ ] Duplicate key/sequence conflict được phát hiện.
- [ ] Watermark bao gồm reader/snapshot đang hoạt động.
- [ ] Backup, replica và consumer watermark đã được tính.
- [ ] Tombstone chỉ purge khi mọi nguồn chứa phiên bản cũ được bao phủ.
- [ ] Output segment có length/checksum và được force.
- [ ] Index/filter được xây từ đúng output generation.
- [ ] Manifest mới giữ các segment được writer thêm đồng thời.
- [ ] Base manifest được kiểm tra lại trước publish.
- [ ] CURRENT publish theo atomic/durability protocol đã kiểm chứng.
- [ ] Input chỉ retire sau khi output generation active.
- [ ] GC đợi reader, backup và replica pin được giải phóng.
- [ ] Crash recovery và retry job là idempotent.
- [ ] Metrics/log ghi compaction ID, watermark, bytes và outcome.

## 15. Kết luận

Compaction phải giữ nguyên kết quả đọc của mọi snapshot còn hiệu lực trong khi loại bỏ phiên bản không còn cần thiết. Với mỗi key, giữ các version mới hơn low watermark và phiên bản mới nhất tại hoặc trước watermark. Tombstone chỉ được purge khi toàn bộ segment có thể chứa PUT cũ đã được bao phủ, không còn snapshot/replica/backup cần nó và retention policy cho phép. Ghi output thành generation mới, xác minh và publish manifest trước khi retire input; GC chỉ xóa file khi không còn reference hoặc pin. Nếu không chứng minh được phạm vi input, watermark hay trạng thái commit sau crash, hãy giữ tombstone/input và chạy compaction an toàn hơn ở lần sau.

