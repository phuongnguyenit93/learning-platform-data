# Giữ khả năng đọc trong lúc xây dựng dữ liệu hợp nhất

## Mục tiêu của bài học

Trong hệ thống lưu trữ dạng tệp, dữ liệu thường được ghi thành các segment hoặc generation bất biến. Theo thời gian, cùng một key có thể xuất hiện ở nhiều segment do append, update hoặc delete. Việc hợp nhất (merge/compaction) đọc nhiều segment đầu vào, giải quyết các phiên bản trùng nhau rồi tạo ra một tập dữ liệu mới gọn hơn.

Merge có thể đọc và ghi hàng gigabyte dữ liệu. Nếu khóa toàn bộ kho trong suốt quá trình, reader phải chờ lâu hoặc request bị timeout. Nếu thay thế file đầu vào ngay khi merge đang chạy, reader có thể gặp NoSuchFileException ở lần đọc kế tiếp, manifest không nhất quán hoặc offset trỏ sai generation.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, mục tiêu là để reader tiếp tục đọc một snapshot nhất quán trong khi merge xây dựng generation mới ở nền. Cách tiếp cận phổ biến là giữ segment đầu vào bất biến, cho reader ghim (pin) snapshot mà nó đã chọn, xây output độc lập, rồi công bố manifest mới bằng một điểm commit nguyên tử. Chỉ sau khi không còn reader nào dùng snapshot cũ mới được thu hồi file cũ.

Bài học này trình bày:

- Vì sao merge không nên chặn toàn bộ reader trong suốt quá trình chạy.
- Snapshot, manifest, immutable segment và generation.
- Quy trình reader chọn snapshot và đăng ký pin an toàn.
- Xây dựng output trong khi reader vẫn truy cập input.
- Xử lý record trùng key, tombstone và write mới phát sinh.
- Công bố manifest mới mà không làm mất cập nhật đồng thời.
- Retention, lease và thu hồi segment cũ.
- Recovery khi crash ở từng bước merge.
- Kiểm thử reader/writer/merger đồng thời và đo tác động vận hành.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao merge có thể làm reader gián đoạn?

Giả sử kho có ba segment:

~~~text
store/
  segment-001.data
  segment-002.data
  segment-003.data
  CURRENT
~~~

Reader đang đọc segment-001.data và segment-002.data. Merger bắt đầu hợp nhất cả hai thành segment-004.data.

Nếu merger xóa input ngay sau khi tạo output, reader đang giữ offset trong segment-001.data có thể gặp lỗi ở lần đọc kế tiếp. Nếu merger thay CURRENT trước khi output và index đã hoàn chỉnh, reader mới có thể mở một generation thiếu dữ liệu. Nếu reader mở manifest rồi mới đăng ký sử dụng, cleanup có thể xóa segment cũ trong khoảng đua giữa hai thao tác.

Các vấn đề cần giải quyết độc lập:

- Snapshot consistency: một reader phải nhìn thấy một tập segment và quy tắc precedence nhất quán.
- Availability: reader không phải chờ toàn bộ quá trình merge.
- Publication: reader mới chỉ thấy generation mới sau khi output đã hoàn chỉnh.
- Retention: input cũ tồn tại cho tới khi mọi reader cũ kết thúc.
- Concurrent updates: dữ liệu được ghi trong lúc merge không được mất khi publish.

## 2. Mô hình dữ liệu bất biến

Một cách thiết kế dễ phục hồi là xem mỗi segment đã sealed là bất biến. Writer chỉ append vào active segment; khi segment đạt ngưỡng, nó được seal và writer chuyển sang segment mới.

Ví dụ:

~~~text
store/
  segments/
    seg-001.data
    seg-002.data
    seg-003.data
    seg-004.data
  manifests/
    manifest-0007
    manifest-0008
  CURRENT
~~~

Manifest mô tả chính xác những segment thuộc snapshot:

~~~text
formatVersion=1
generation=8
segments=seg-003,seg-004
lastSequence=920000
manifestSha256=...
~~~

Reader không tự quét thư mục rồi chọn tất cả file có vẻ mới. Nó đọc CURRENT, xác minh manifest được trỏ tới, rồi dùng đúng danh sách segment trong manifest đó.

Tính bất biến có ý nghĩa quan trọng: merger có thể đọc input trong thời gian dài mà writer không sửa byte ở giữa file. Reader khác cũng có thể đọc cùng input mà không cần khóa độc quyền.

## 3. Snapshot là một tập tham chiếu, không phải bản sao dữ liệu

Snapshot có thể chỉ là metadata mô tả:

- Generation ID.
- Danh sách segment.
- Sequence hoặc high-water mark.
- Index và Bloom filter tương ứng.
- Schema/format version.
- Checksum của manifest.
- Metadata precedence hoặc tombstone horizon.

Tạo snapshot không nhất thiết copy toàn bộ file. Nó ghi lại một tập tham chiếu bất biến tới những file đã tồn tại.

Ví dụ:

~~~text
CURRENT -> manifest-0008

manifest-0008:
  generation = 8
  segments = [seg-003, seg-004]
  lastSequence = 920000
~~~

Reader chọn manifest-0008 sẽ đọc đúng hai segment đó trong suốt snapshot của mình, kể cả khi CURRENT sau đó chuyển sang manifest-0009.

Đây là nền tảng để merge chạy song song với read: merger tạo một tập file mới, sau đó đổi metadata trỏ tới tập mới.

## 4. Phân biệt snapshot reader và snapshot merge

Hai loại snapshot có mục đích khác nhau:

| Snapshot | Mục đích | Thời gian tồn tại |
|---|---|---|
| Reader snapshot | Giữ tập dữ liệu mà một request hoặc transaction đang đọc | Trong thời gian reader sử dụng |
| Merge input snapshot | Cố định danh sách segment đầu vào và high-water mark cho một lần merge | Từ lúc bắt đầu merge đến khi publish hoặc abort |

Merge input snapshot phải giữ input ổn định để kết quả có thể tái lập. Reader snapshot phải giữ file cũ tồn tại để thao tác đọc không bị gián đoạn.

Cả hai đều cần tham chiếu tới generation cụ thể. Chỉ lưu tên thư mục hoặc lấy CURRENT lại ở giữa một lượt đọc sẽ khiến reader có thể trộn dữ liệu từ hai generation.

## 5. Reader chọn manifest và pin snapshot

Một protocol reader an toàn cần tránh race giữa lúc đọc CURRENT và lúc đăng ký pin.

Trình tự tham khảo:

1. Lấy metadata lock dùng chung hoặc lock ngắn theo giao thức.
2. Đọc CURRENT và xác minh pointer.
3. Đọc manifest tương ứng, xác minh checksum và generation.
4. Tạo reader pin/lease cho generation đó.
5. Đảm bảo pin đã được công bố theo cách cleanup có thể quan sát.
6. Nhả metadata lock.
7. Mở và đọc các segment trong manifest.
8. Khi hoàn tất, giải phóng pin.

Điểm quan trọng là reader phải đăng ký pin trước khi nhả lock bảo vệ thao tác chọn snapshot. Nếu cleanup lấy exclusive metadata lock, nó chỉ được quyết định xóa sau khi reader đã tạo pin hoặc trước khi reader bắt đầu chọn snapshot. Nhờ đó không có khoảng thời gian file bị xóa trong khi reader đã chọn nhưng chưa đăng ký sử dụng.

### Sơ đồ reader

~~~text
Reader
  |
  v
Shared metadata lock
  |
  +--> read CURRENT
  +--> verify manifest
  +--> create pin for generation 8
  |
  v
Release metadata lock
  |
  v
Read seg-003 and seg-004
  |
  v
Release pin
~~~

Nếu mọi reader đều nằm trong một JVM, pin có thể là reference count trong một registry đồng bộ. Nếu có nhiều process, pin cần cơ chế liên tiến trình như lease file hoặc lock file riêng.

## 6. Pin và lease trong nhiều process

Reference count trong heap chỉ bảo vệ các reader của cùng process. Process khác không nhìn thấy count đó. Với nhiều process, có thể dùng lease file:

~~~text
store/
  leases/
    generation-8/
      reader-process-17-uuid
      reader-process-21-uuid
~~~

Lease có thể chứa:

- Generation ID.
- Process ID hoặc instance ID.
- Lease ID duy nhất.
- Thời điểm tạo.
- Thời điểm hết hạn hoặc thông tin heartbeat.
- Version của lease format.

Reader gia hạn lease khi còn hoạt động và xóa lease khi kết thúc bình thường. Nếu process crash, lease có thể còn sót lại; cleanup cần quy tắc xác định lease hết hạn và xử lý clock skew hoặc process bị pause.

Không xóa lease chỉ vì mtime cũ. Một process có thể bị pause lâu hơn ngưỡng dự kiến. Có thể dùng heartbeat cùng thời hạn, fencing token hoặc xác minh process/session theo môi trường triển khai. Nếu không chứng minh được reader đã dừng, giữ segment cũ an toàn hơn xóa sớm.

## 7. Xây dựng output ngoài đường đọc

Merger không ghi đè input. Nó tạo output mới ở staging hoặc thư mục generation riêng:

~~~text
store/
  segments/
    seg-001.data
    seg-002.data
    seg-003.data
  staging/
    merge-8-to-9/
      output.data.tmp
      output.index.tmp
      MANIFEST.tmp
~~~

Các bước cơ bản:

1. Chọn tập input segment đã sealed.
2. Ghi nhận generation và high-water mark.
3. Pin input cho tới khi merge hoàn tất hoặc abort.
4. Đọc input theo thứ tự key/sequence phù hợp.
5. Giải quyết record trùng key, update và tombstone.
6. Ghi output data vào tệp tạm.
7. Xây index, Bloom filter và metadata tương ứng.
8. Force và xác minh toàn bộ output.
9. Đưa output vào vùng segment/generation bất biến.
10. Publish manifest mới.

Reader đang dùng manifest cũ tiếp tục đọc input. Reader mới chỉ chuyển sang output sau khi CURRENT được công bố.

## 8. Vì sao không khóa reader trong toàn bộ merge?

Nếu merger giữ exclusive lock trong lúc scan và ghi output, thời gian khóa tỷ lệ với dung lượng input và tốc độ I/O. Một merge lớn có thể kéo dài hàng phút hoặc hàng giờ.

Thay vào đó, chỉ dùng khóa ngắn ở các ranh giới metadata:

- Chọn và pin tập input.
- Kiểm tra manifest hiện hành trước publish.
- Công bố CURRENT.
- Thu hồi file sau khi hết reader lease.

Phần scan, sort, merge và ghi output chạy ngoài exclusive metadata lock. Điều kiện là input bất biến và mọi file cần thiết được pin/retention bảo vệ.

Đây là mô hình copy-on-write ở cấp segment: tạo dữ liệu mới riêng biệt, rồi chuyển tham chiếu sang dữ liệu mới khi đã sẵn sàng.

## 9. Xác định high-water mark của merge

Trong lúc merger đọc segment cũ, writer có thể tiếp tục append vào active segment hoặc tạo segment mới. Merger cần một ranh giới để biết dữ liệu nào thuộc input snapshot.

Một cách phổ biến:

1. Dưới writer/metadata lock, xác định tập segment đã sealed.
2. Ghi lại lastSequence hoặc high-water mark H.
3. Chỉ chọn các segment có toàn bộ record thuộc phạm vi đến H.
4. Giữ active segment và segment mới phát sinh ngoài tập input.
5. Thả khóa để merger xử lý input.

Ví dụ:

~~~text
Merge input snapshot:
  seg-010: sequence 1..1000
  seg-011: sequence 1001..2000
  highWatermark = 2000

Trong lúc merge:
  seg-012: sequence 2001..2500
  seg-013: sequence 2501..3000
~~~

Output của merge chứa dữ liệu đến sequence 2000. Khi publish, manifest mới phải tiếp tục tham chiếu seg-012 và seg-013 để không làm mất các record được ghi trong lúc merge.

Không đưa một active segment đang thay đổi vào merge trừ khi có snapshot boundary rõ ràng và reader/merger có thể đọc tới offset cố định.

## 10. Publish manifest mà không làm mất segment mới

Đây là điểm dễ sai nhất khi có writer chạy đồng thời.

Giả sử merge bắt đầu với CURRENT generation 8:

~~~text
manifest-8:
  [seg-010, seg-011]
~~~

Trong lúc merge, writer tạo seg-012. Khi merger hoàn thành output seg-020, nếu nó chỉ ghi manifest dựa trên snapshot cũ:

~~~text
manifest-9:
  [seg-020]
~~~

thì seg-012 bị bỏ khỏi manifest dù chứa record mới. Dữ liệu có thể tồn tại trên đĩa nhưng không còn được reader nhìn thấy.

Trước khi publish, merger phải lấy metadata lock độc quyền và đọc manifest hiện hành mới nhất. Nó kiểm tra input IDs vẫn còn trong manifest, rồi thay đúng các input đã merge bằng output, giữ nguyên mọi segment mới hơn.

Ví dụ:

~~~text
Manifest hiện tại trước publish:
  [seg-010, seg-011, seg-012]

Merge output thay:
  [seg-010, seg-011] -> [seg-020]

Manifest sau publish:
  [seg-020, seg-012]
~~~

Nếu thứ tự segment quyết định precedence, cần sắp xếp manifest mới theo sequence range. Không ghép danh sách theo thứ tự thư mục hoặc tên file ngẫu nhiên.

## 11. Kiểm tra xung đột khi có nhiều merger

Có thể có hai merger chạy đồng thời với các tập input chồng lấn:

- Merger A chọn seg-010 và seg-011.
- Merger B chọn seg-011 và seg-012.
- A publish trước và loại seg-011 khỏi manifest.
- B hoàn thành sau nhưng input seg-011 không còn là thành viên active.

B không được publish output như thể input vẫn hợp lệ. Trước publish, nó phải xác minh từng input ID và digest vẫn khớp với manifest hiện hành. Nếu bất kỳ input nào đã bị thay thế, merger phải abort hoặc tính lại.

Một chiến lược đơn giản là chỉ cho phép một merge coordinator commit tại một thời điểm. Việc scan và tạo output vẫn có thể chạy song song nếu các job dùng input không chồng lấn và commit kiểm tra membership. Dù chọn cách nào, manifest update cần compare-and-swap logic hoặc exclusive metadata lock.

## 12. Giao thức publish theo manifest generation

Một protocol tham khảo:

1. Merge tạo output data, index và filter trong staging.
2. Force từng tệp output.
3. Xác minh record count, sequence range, checksum và index.
4. Atomic move output vào tên segment bất biến.
5. Lấy exclusive metadata lock.
6. Đọc CURRENT mới nhất và manifest được trỏ tới.
7. Xác minh tất cả input IDs/digests vẫn hiện diện.
8. Tạo manifest generation kế tiếp: loại input đã merge, thêm output và giữ mọi segment khác.
9. Ghi manifest tạm, force và xác minh.
10. Atomic replace CURRENT trỏ tới manifest mới.
11. Nhả metadata lock.
12. Giữ input cũ cho reader/backup/rollback đến khi hết tham chiếu.

Điểm commit là atomic replace CURRENT. Trước đó reader mới vẫn chọn manifest cũ. Sau đó reader mới chọn manifest mới. Reader đã pin manifest cũ tiếp tục đọc input cũ.

Nếu provider không hỗ trợ atomic move cho CURRENT, cần một giao thức pointer khác đã được thiết kế và kiểm thử, chẳng hạn hai slot có sequence và checksum. Không âm thầm thay bằng move thông thường rồi xem đó là atomic.

## 13. Reader không được đọc CURRENT lặp lại giữa một request

Một lỗi phổ biến là reader lấy danh sách segment từ CURRENT, đọc vài record, rồi lại đọc CURRENT để tìm phần tiếp theo. Nếu manifest thay đổi giữa chừng, reader có thể trộn output mới với input cũ hoặc bỏ sót một dải sequence.

Một request nên giữ nguyên manifest snapshot đã pin cho toàn bộ phạm vi đọc của nó. Nếu request cần nhiều trang hoặc nhiều lần lookup, snapshot token cần tồn tại xuyên suốt các lần gọi đó.

Với API phân trang, có thể trả một snapshot token cùng continuation token. Request trang tiếp theo dùng lại snapshot generation cũ nếu lease còn hợp lệ. Nếu snapshot đã hết hạn, API cần trả lỗi/response rõ ràng để client bắt đầu một lượt đọc mới, không tự âm thầm chuyển generation.

## 14. Xử lý record trùng key trong merge

Trong append/update store, một key có thể có nhiều phiên bản:

~~~text
seg-010: customer-42 -> name="An", sequence=100
seg-011: customer-42 -> name="Binh", sequence=240
seg-012: customer-42 -> name="Chi", sequence=310
~~~

Nếu quy tắc là sequence mới nhất thắng, merge giữ record sequence 310. Quy tắc này phải được định nghĩa rõ và áp dụng giống nhau ở lookup trước merge lẫn sau merge.

Các trường hợp cần xử lý:

- Nhiều version của cùng key.
- Hai record có cùng sequence nhưng payload khác nhau.
- Update và delete cạnh tranh.
- Duplicate do retry cùng operation ID.
- Key comparator hoặc normalization thay đổi giữa format version.
- Record nằm ở segment mới hơn ngoài tập input merge.

Không dùng thứ tự file hoặc mtime làm precedence. Dùng sequence, version hoặc transaction order đã được lưu bền vững.

## 15. Tombstone và thời điểm được xóa thật

Delete trong log thường được biểu diễn bằng tombstone:

~~~text
key=customer-42
operation=DELETE
sequence=310
~~~

Merger có thể loại bỏ các phiên bản cũ hơn của key và giữ tombstone. Tuy nhiên, tombstone không phải lúc nào cũng được xóa ngay trong lần merge.

Nếu còn một segment cũ chưa được merge, hoặc một backup/replica có thể được đưa trở lại, việc xóa tombstone có thể khiến record cũ xuất hiện trở lại. Tombstone chỉ được purge khi hệ thống chứng minh mọi dữ liệu cũ hơn đã bị loại khỏi mọi snapshot có thể đọc/restore theo policy.

Một điều kiện purge thường cần xét:

- Tất cả segment có sequence thấp hơn tombstone đã được merge hoặc hết retention.
- Không còn reader snapshot cần version cũ.
- Không còn backup/replica có thể phục hồi dữ liệu cũ mà không có watermark phù hợp.
- Checkpoint hoặc low-water mark đã vượt qua sequence tombstone.
- Chính sách restore đảm bảo tombstone vẫn được áp dụng sau phục hồi.

Nếu không có low-water mark đáng tin cậy, giữ tombstone an toàn hơn xóa sớm.

## 16. Index và Bloom filter của output

Merge không chỉ tạo data file. Nếu mỗi segment có index riêng, output cần index tương ứng với offset mới.

Quy trình:

1. Khi ghi mỗi record output, ghi nhận key, offset và length.
2. Xây sparse/dense index theo policy.
3. Xây Bloom filter từ tập key output.
4. Ghi metadata generation, sequence range và schema version.
5. Force data, index và filter.
6. Xác minh index trỏ tới record hợp lệ trong output.
7. Đưa các file vào manifest mới cùng generation.

Không tái sử dụng index cũ sau merge vì offset đã thay đổi. Không công bố data output mà thiếu index bắt buộc nếu reader manifest giả định index luôn tồn tại.

Nếu index chỉ là dữ liệu dẫn xuất và reader có thể fallback scan/rebuild, manifest cần mô tả rõ trạng thái index. Reader không được đoán.

## 17. Bảo vệ reader cũ sau khi publish

Sau khi CURRENT chuyển sang manifest mới, reader mới không còn cần input cũ. Nhưng reader đã pin manifest cũ vẫn đang đọc chúng.

Ví dụ:

~~~text
Reader A pins manifest-8:
  [seg-010, seg-011]

Merger publishes manifest-9:
  [seg-020, seg-012]

Reader B pins manifest-9:
  [seg-020, seg-012]

Reader A vẫn đọc seg-010/seg-011.
Reader B đọc seg-020/seg-012.
~~~

Hai nhóm reader nhìn thấy hai snapshot khác nhau nhưng mỗi nhóm đều nhất quán. Không được sửa input cũ tại chỗ hoặc xóa chúng ngay sau publish.

Đây là lý do output cần được ghi vào file mới và manifest cần bất biến theo generation.

## 18. Khi nào được thu hồi input cũ?

Một input segment có thể được xóa khi tất cả điều kiện sau được đáp ứng:

- Không còn CURRENT/manifest được phép sử dụng tham chiếu tới nó.
- Không còn reader pin hoặc lease hợp lệ cho generation cũ.
- Không còn merge job khác đang đọc input.
- Backup/replication đã hoàn tất hoặc không cần file đó nữa.
- Rollback window và retention policy cho phép.
- Manifest mới và output đã được xác minh.
- Có thể khôi phục từ backup/checkpoint nếu cần.

Cleanup cần chạy dưới metadata lock hoặc giao thức GC có epoch để tránh race với reader đang tạo pin.

Không chỉ đếm reader đang mở file trong process hiện tại nếu có nhiều process. Cũng không dựa duy nhất vào mtime của segment.

## 19. Reader pin bằng shared lock và cleanup bằng exclusive lock

Một giao thức local đơn giản:

- Reader giữ shared metadata lock khi đọc CURRENT và đăng ký pin.
- Reader nhả metadata lock rồi đọc file; pin vẫn tồn tại.
- Cleanup lấy exclusive metadata lock.
- Cleanup kiểm tra pin/lease và manifest hiện hành.
- Chỉ xóa segment không còn tham chiếu và không có pin.

Exclusive lock bảo đảm cleanup không chạy đúng lúc reader đang trong khoảng chọn manifest nhưng chưa đăng ký pin.

Nếu dùng file lock, các process cần một lock file ổn định và cùng thứ tự lấy khóa. Có thể dùng vùng byte hoặc lock file riêng cho metadata. FileLock thường là advisory; tất cả process phải tuân thủ.

## 20. Merge job lease và hủy job

Merge có thể chạy lâu và bị process dừng giữa chừng. Nên có metadata job:

~~~text
mergeJobId=job-8f31
baseGeneration=8
inputSegments=seg-010,seg-011
highWatermark=2000
state=BUILDING
outputSegment=seg-020
startedAt=...
leaseOwner=process-17
~~~

Các trạng thái có thể gồm:

- PLANNED: đã chọn input.
- BUILDING: đang đọc và ghi output.
- PREPARED: output đã force và xác minh.
- PUBLISHED: CURRENT đã trỏ tới manifest mới.
- ABORTED: job bị hủy.
- FAILED: lỗi cần điều tra.

Job lease giúp recovery phân biệt staging còn hoạt động với candidate mồ côi. Khi process crash, job lease có thể hết hạn; recovery xác minh output và manifest trước khi tiếp tục hoặc dọn.

Không cho cleanup xóa staging chỉ vì thư mục cũ. Nó phải kiểm tra lease/job state và khóa tương ứng.

## 21. Crash recovery theo từng giai đoạn merge

| Điểm crash | Trạng thái có thể thấy | Hành động recovery |
|---|---|---|
| Trước khi chọn input | Manifest cũ vẫn active | Reader tiếp tục bình thường |
| Sau khi pin input, trước output | Input vẫn được giữ | Hết lease thì giải phóng pin/job |
| Trong khi ghi output | Tệp staging thiếu | Không publish; giữ/quarantine hoặc dọn sau xác minh |
| Sau khi force output, trước manifest | Output hoàn chỉnh nhưng chưa commit | Candidate chưa được reader dùng |
| Sau khi atomic move output, trước CURRENT | Output bất biến nhưng chưa được tham chiếu | Giữ làm orphan candidate hoặc dọn theo job policy |
| Trong lúc ghi manifest tạm | Manifest temp có thể dở | Bỏ qua temp; CURRENT cũ vẫn active |
| Sau atomic replace CURRENT | Manifest mới active | Recovery xác minh output và hoàn tất metadata |
| Sau publish, trước cleanup | Input và output cùng tồn tại | Reader cũ tiếp tục; cleanup chờ pin |
| Trong lúc cleanup | Một phần input đã xóa | Chỉ hợp lệ nếu không còn snapshot/lease tham chiếu |

Nếu CURRENT mới được công bố nhưng output không xác minh được, không tự động xóa input cũ. Dừng phục vụ generation mới và chuyển sang fallback/restore theo protocol. Vì input cũ được giữ trong retention window, nó có thể là nguồn phục hồi.

## 22. Java: đọc snapshot và đăng ký pin

Ví dụ sau minh họa thứ tự lock ngắn. SnapshotRegistry là thành phần đồng bộ do ứng dụng triển khai; trong nhiều process, nó phải được thay bằng lease bền vững hoặc cơ chế liên tiến trình.

~~~java
import java.io.IOException;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class SnapshotManager {
    private final ReentrantReadWriteLock metadataLock =
        new ReentrantReadWriteLock();

    private final Lock readLock = metadataLock.readLock();
    private final SnapshotRegistry registry;
    private final CurrentStore currentStore;

    SnapshotManager(
            SnapshotRegistry registry,
            CurrentStore currentStore) {
        this.registry = registry;
        this.currentStore = currentStore;
    }

    PinnedSnapshot openSnapshot() throws IOException {
        readLock.lock();
        try {
            SnapshotManifest manifest = currentStore.readAndVerify();
            SnapshotPin pin = registry.pin(manifest.generation());
            return new PinnedSnapshot(manifest, pin);
        } finally {
            readLock.unlock();
        }
    }
}
~~~

PinnedSnapshot nên triển khai AutoCloseable; close() giải phóng pin đúng một lần. Caller dùng try-with-resources để pin được nhả khi đọc thành công hoặc có exception.

Trong protocol cleanup, cleanup phải lấy write lock tương ứng trước khi kiểm tra registry và xóa file. Như vậy reader không thể chọn snapshot rồi bị cleanup chạy trước khi pin được đăng ký.

## 23. Java: giữ pin trong suốt lượt đọc

~~~java
try (PinnedSnapshot snapshot = snapshotManager.openSnapshot()) {
    SnapshotManifest manifest = snapshot.manifest();

    for (SegmentRef segment : manifest.segments()) {
        readSegment(segment);
    }
}
~~~

Không trả SegmentRef ra ngoài rồi đóng pin trước khi caller đọc xong. Nếu API cần streaming hoặc phân trang, đối tượng stream/cursor phải sở hữu pin và đóng nó khi kết thúc.

Nếu caller quên close, pin có thể tồn tại lâu. Có thể dùng timeout/lease và cảnh báo, nhưng không được tự thu hồi pin đang còn hợp lệ chỉ vì thời gian đọc dài.

## 24. Java: công bố manifest mới

Ví dụ dưới đây thể hiện atomic replace của CURRENT sau khi manifest tạm đã được ghi và force. Việc ghi/parse manifest cần định dạng version, checksum và kiểm tra path.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishCurrent(
        Path controlDirectory,
        Path currentPath,
        byte[] encodedPointer) throws IOException {

    Files.createDirectories(controlDirectory);
    Path temporary = Files.createTempFile(
        controlDirectory,
        "CURRENT-",
        ".tmp"
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(encodedPointer);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi CURRENT không tiến triển");
                }
            }
            channel.force(true);
        }

        verifyPointerFile(temporary);

        try {
            Files.move(
                temporary,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException(
                "Không hỗ trợ atomic replace CURRENT", e
            );
        }

        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Ví dụ này chỉ thực hiện publication. Caller phải giữ exclusive metadata lock trong khi đọc manifest hiện hành, kiểm tra input membership, ghi manifest generation mới và gọi publishCurrent. Không gọi hàm này trước khi output data/index đã force và xác minh.

force(true) đồng bộ nội dung và metadata của tệp theo khả năng provider; durability của directory entry sau atomic move có thể cần cơ chế đặc thù nền tảng. Không coi ví dụ là cam kết portable chống mọi tình huống mất điện.

## 25. Merge ngoài khóa và publish trong khóa

Một kiến trúc tổng quát:

~~~text
Coordinator
   |
   +--> chọn immutable inputs + highWatermark
   +--> pin merge inputs
   |
   v
Merger worker (không giữ exclusive metadata lock)
   |
   +--> scan input segments
   +--> resolve versions/tombstones
   +--> write output + index + filter
   +--> force + verify
   |
   v
Publish phase (exclusive metadata lock)
   |
   +--> reload latest manifest
   +--> verify input IDs/digests vẫn còn
   +--> preserve segments được ghi mới
   +--> write new manifest
   +--> atomic replace CURRENT
   |
   v
Reader mới dùng output
Reader cũ tiếp tục dùng input
   |
   v
GC sau khi hết reader/merge/backup pins
~~~

Exclusive metadata lock chỉ giữ trong lúc kiểm tra và publish metadata. Thời gian scan/sort/write output không giữ khóa đó.

## 26. Backpressure và giới hạn merge

Nếu writer tạo segment mới nhanh hơn tốc độ merge, số segment cần lookup có thể tăng không giới hạn. Hệ thống cần theo dõi:

- Số segment chưa merge.
- Tổng byte pending compaction.
- Tốc độ tạo dữ liệu mới.
- Throughput merge.
- Số merge job đang chạy.
- Dung lượng staging và output tạm.
- Số snapshot cũ đang giữ file.

Khi backlog vượt ngưỡng, có thể giảm tốc writer, tăng worker merge, ưu tiên merge theo level hoặc từ chối một số tác vụ bảo trì. Không chạy quá nhiều merge chồng lấn khiến cùng input bị đọc và ghi lặp lại, gây I/O amplification.

## 27. Chọn input merge và tránh starvation

Nếu luôn chọn segment mới nhất, segment cũ có thể không bao giờ được merge. Nếu luôn chọn segment cũ nhất, segment mới có thể tạo fan-out lớn trong thời gian dài.

Một policy có thể xét:

- Số lượng segment trong một level.
- Tổng kích thước input.
- Tỷ lệ overlap key range.
- Tuổi segment.
- Tần suất lookup vào segment.
- Tombstone density.
- Mức ưu tiên retention.
- Dung lượng trống cần thiết cho output.

Merge cần đủ dung lượng đĩa cho input cũ và output mới cùng tồn tại. Nếu không có headroom, compaction có thể thất bại giữa chừng. Hãy ước lượng worst-case output size và reserve capacity trước khi bắt đầu.

## 28. Kiểm tra output trước khi publish

Trước khi output được đưa vào manifest mới, xác minh:

- Header và format version hợp lệ.
- Record count đúng.
- Sequence range đúng high-water mark.
- Key order đúng comparator.
- Không có duplicate đã được merge sai.
- Tombstone được giữ theo retention horizon.
- Checksum data khớp.
- Index offset/length trỏ đúng record.
- Bloom filter được tạo từ tập key output.
- Manifest metadata tham chiếu đúng file và digest.
- Không có path thoát khỏi root store.

Nếu một kiểm tra thất bại, output không được publish. Giữ input cũ nguyên vẹn để reader tiếp tục và merger có thể retry sau khi sửa lỗi.

## 29. Backup, restore và snapshot retention

Backup có thể tham chiếu một manifest generation cùng các segment bất biến. Để backup nhất quán:

1. Chọn manifest snapshot.
2. Pin generation và mọi segment được tham chiếu.
3. Sao chép manifest cùng data/index/filter.
4. Xác minh checksum sau copy.
5. Ghi metadata backup hoàn tất.
6. Giải phóng pin sau khi backup không còn cần input.

Restore phải khôi phục đúng manifest và file mà nó tham chiếu. Không ghép manifest mới với segment cũ cùng tên nếu digest hoặc generation khác.

Nếu compaction chạy trong lúc backup, pin bảo vệ input cũ cho tới khi backup hoàn tất. Backup có thể tiếp tục từ snapshot cũ ngay cả khi CURRENT đã chuyển sang generation mới.

## 30. Quan sát reader và merge

Các metric hữu ích:

- Reader count theo generation.
- Tuổi snapshot reader lâu nhất.
- Số lease hết hạn hoặc heartbeat trễ.
- Dung lượng segment đang được pin.
- Merge input bytes và output bytes.
- Merge duration và throughput.
- Số record bị loại do version cũ hoặc tombstone.
- Số lần publish conflict/abort.
- Số segment backlog và fan-out lookup.
- Số candidate orphan.
- Thời gian giữ metadata lock.
- Số lần cleanup bị trì hoãn do reader pin.
- Dung lượng staging và disk headroom.

Log nên có generation ID, merge job ID, input segment IDs, output ID, high-water mark và lý do abort. Tránh log payload nhạy cảm.

## 31. Ma trận kiểm thử reader trong lúc merge

| Kịch bản | Kết quả mong đợi |
|---|---|
| Reader mở snapshot trước merge | Đọc đủ input cũ tới khi đóng pin |
| Reader mở snapshot sau publish | Chỉ đọc output và segment mới |
| Reader pin trong lúc CURRENT thay đổi | Chọn trọn một manifest, không trộn generation |
| Cleanup chạy đồng thời reader open | Không xóa input giữa chọn snapshot và pin |
| Writer tạo segment trong lúc merge | Segment mới vẫn có trong manifest sau publish |
| Hai merger có input overlap | Chỉ job còn input membership hợp lệ được publish |
| Merge output checksum sai | Không publish; reader cũ tiếp tục |
| Crash trước CURRENT replace | Manifest cũ vẫn active |
| Crash sau CURRENT replace | Manifest mới active; input cũ vẫn giữ cho reader cũ |
| Reader process crash | Lease được thu hồi theo expiry/fencing policy |
| Reader chạy lâu | Segment cũ không bị xóa khi pin còn hợp lệ |
| Tombstone purge | Không làm record cũ sống lại từ segment/backup còn tồn tại |
| Restore snapshot cũ | Manifest và mọi file tham chiếu khớp digest |

Nên dùng fault injection để dừng merger trước và sau từng bước publish, đồng thời chạy reader liên tục. Test phải xác minh payload và sequence, không chỉ kiểm tra file còn tồn tại.

## 32. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Merge ghi đè input | Reader cũ có thể đọc dữ liệu bị thay đổi | Output sang file mới bất biến |
| Giữ exclusive lock trong cả merge | Reader bị chặn lâu | Merge ngoài khóa, publish trong khóa ngắn |
| Reader đọc CURRENT nhiều lần trong một request | Trộn hai generation | Pin một snapshot xuyên suốt lượt đọc |
| Cleanup trước khi reader đăng ký pin | Race xóa file | Chọn manifest và pin trong cùng metadata lock |
| Publish manifest dựa trên snapshot cũ | Mất segment được writer tạo mới | Reload manifest mới nhất và preserve delta |
| Hai merger publish không kiểm tra input | Output chứa dữ liệu đã bị thay thế | Validate input IDs/digests trước commit |
| Xóa tombstone quá sớm | Record cũ xuất hiện trở lại | Dùng low-water mark và retention horizon |
| Xóa input ngay sau publish | Reader/backup cũ thất bại | Lease/pin và grace period |
| Chọn segment theo tên hoặc mtime | Chọn nhầm candidate chưa commit | Dùng CURRENT/manifest có checksum |
| Reuse index cũ sau merge | Offset trỏ sai record | Rebuild index theo output |
| Dùng reference count trong JVM cho nhiều process | Cleanup không thấy reader khác | Lease liên tiến trình |
| Không reserve disk headroom | Merge thiếu chỗ giữa chừng | Ước lượng và reserve dung lượng trước |

## 33. Quy trình triển khai

Khi xây dựng merge không gián đoạn reader:

1. Chuyển segment đã sealed thành immutable.
2. Định nghĩa manifest generation và CURRENT pointer làm nguồn snapshot.
3. Xây protocol reader chọn manifest và pin trước khi nhả metadata lock.
4. Xây merge job ghi nhận input IDs, digest và high-water mark.
5. Giữ input bằng merge pin trong suốt thời gian xây output.
6. Merge data, index, Bloom filter và tombstone ngoài exclusive metadata lock.
7. Force và xác minh output đầy đủ.
8. Lấy exclusive metadata lock và reload manifest mới nhất.
9. Xác minh input membership, giữ segment mới phát sinh và tạo manifest generation mới.
10. Atomic replace CURRENT để commit.
11. Reader mới dùng generation mới; reader cũ tiếp tục dùng generation cũ.
12. Cleanup input chỉ khi không còn reader, merge, backup hoặc rollback tham chiếu.
13. Kiểm thử crash, publish conflict, lease expiry, tombstone và restore.
14. Đo merge backlog, reader pin age, disk headroom và lock duration.

## Checklist thiết kế

Trước khi đưa merge vào vận hành, hãy xác nhận:

- Segment đầu vào có bất biến trong suốt merge không?
- Reader có giữ một manifest snapshot cho toàn bộ lượt đọc không?
- Reader có pin snapshot trước khi nhả metadata lock không?
- Merge job có ghi lại input IDs, digest và high-water mark không?
- Output được ghi riêng và force trước publish không?
- Index và Bloom filter có được xây lại cho offset mới không?
- CURRENT/manifest có một điểm commit rõ ràng không?
- Publish có reload manifest mới nhất để giữ write mới không?
- Có phát hiện hai merge job dùng input chồng lấn không?
- Tombstone có low-water mark trước khi purge không?
- Cleanup có xét reader lease, merge job, backup và rollback không?
- Có quy tắc xử lý lease mồ côi và process pause không?
- Có đủ disk headroom để input và output cùng tồn tại không?
- Recovery có phân biệt output candidate với generation đã publish không?
- Có integration test reader/writer/merger nhiều process không?

## Kết luận

Giữ khả năng đọc trong lúc merge dựa trên ba nguyên tắc: input bất biến, reader giữ snapshot đã pin và output chỉ được công bố sau khi hoàn chỉnh. Merger có thể scan, sort và ghi output ngoài đường đọc; exclusive metadata lock chỉ cần cho việc xác minh manifest mới nhất và publish CURRENT.

Khi writer tiếp tục tạo segment trong lúc merge, bước publish phải reload manifest hiện hành, thay đúng input đã merge và giữ các segment mới hơn. Reader cũ tiếp tục đọc input cũ cho tới khi nhả pin; reader mới đọc output sau điểm commit. Chỉ cleanup khi không còn reader, merge, backup hoặc rollback tham chiếu.

Kết hợp manifest version, high-water mark, lease, tombstone horizon, checksum, recovery và fault-injection tests sẽ giúp merge giảm số segment mà vẫn giữ được snapshot nhất quán và khả năng phục vụ reader liên tục.

