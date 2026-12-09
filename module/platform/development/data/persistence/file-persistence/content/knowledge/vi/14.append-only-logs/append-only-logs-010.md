# Xác định thời điểm chuyển phân đoạn và đóng phân đoạn cũ

## Mục tiêu của bài học

Append-only log thường tăng liên tục theo thời gian. Nếu chỉ ghi vào một tệp duy nhất, tệp có thể trở nên rất lớn, recovery phải quét nhiều dữ liệu, backup khó chia nhỏ và việc archive hoặc retention trở nên tốn kém. Chia log thành các phân đoạn (segment) giúp giới hạn kích thước, thời gian phục hồi và phạm vi quản lý.

Tuy nhiên, chuyển sang segment mới không chỉ là đổi tên tệp hoặc mở một tệp khác. Ứng dụng phải xác định thời điểm chuyển, bảo đảm record không bị chia đôi, đóng segment cũ theo một giao thức có thể phục hồi và công bố segment mới sao cho reader biết chuỗi log nào đang có hiệu lực.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, segment rotation phải phối hợp với append-only framing, khóa trong JVM, FileLock liên tiến trình, checksum, force, manifest, recovery và backup. Một segment được tạo trên đĩa chưa chắc đã active; một segment đã ngừng ghi chưa chắc đã sealed; và một segment đã sealed chưa chắc đã đủ điều kiện xóa.

Bài học này trình bày:

- Vì sao cần chia log thành segment và các trạng thái vòng đời.
- Chọn ngưỡng theo kích thước, số record, thời gian và batch.
- Phân biệt ngưỡng mục tiêu, giới hạn cứng và kích thước record tối đa.
- Chuyển segment tại ranh giới record và batch.
- Thiết kế header, footer, sequence và metadata predecessor.
- Công bố segment mới bằng CURRENT pointer hoặc manifest.
- Đóng segment cũ an toàn và xác định điểm commit.
- Phục hồi khi crash ở từng bước rotation.
- Giữ an toàn cho reader, backup, archive và retention.
- Kiểm thử rotation, crash và tính liên tục của log.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao cần chia append-only log thành segment?

Một tệp log duy nhất có ưu điểm là cấu trúc đơn giản. Nhưng khi log tăng lên hàng chục hoặc hàng trăm gigabyte, một số thao tác trở nên khó quản lý:

- Recovery phải quét một vùng dữ liệu rất lớn.
- Backup có thể phải sao chép tệp đang được ghi.
- Archive và retention khó thực hiện theo khoảng thời gian.
- Một lỗi ở phần đuôi có thể làm startup scan kéo dài.
- Công cụ vận hành khó giới hạn dung lượng theo từng đơn vị.
- Một lần di chuyển hoặc kiểm tra integrity có thể ảnh hưởng toàn bộ log.

Segment chia log thành các tệp hữu hạn, mỗi tệp chứa một dải record liên tiếp.

Ví dụ:

~~~text
logs/
  segment-000041.log
  segment-000042.log
  segment-000043.open
  CURRENT
  writer.lock
~~~

Trong ví dụ:

- segment-000041.log và segment-000042.log đã sealed.
- segment-000043.open đang nhận record mới.
- CURRENT xác định segment active.
- writer.lock phối hợp các writer.

Tách segment giúp backup, recovery và retention theo từng đơn vị. Nhưng để reader ghép đúng thứ tự, mỗi segment cần định danh, sequence range và liên kết với segment trước.

## 2. Vòng đời của một segment

Một segment có thể đi qua các trạng thái:

| Trạng thái | Ý nghĩa | Có nhận record mới không? |
|---|---|---|
| Prepared | Tệp mới đã tạo và header đã ghi, chưa được công bố | Chưa |
| Active | CURRENT hoặc manifest trỏ tới segment này | Có |
| Sealing | Writer đã dừng append data record và đang ghi metadata kết thúc | Không |
| Sealed | Footer/manifest đã xác minh và được force | Không |
| Retired | Không còn là segment active, vẫn được giữ để đọc/backup | Không |
| Archived | Đã chuyển sang vùng lưu trữ dài hạn | Không |
| Quarantined | Nội dung hoặc metadata không đủ tin cậy | Không |

Tên file .open hoặc .sealed có thể giúp vận hành nhận diện trạng thái, nhưng tên file không phải bằng chứng duy nhất. Metadata commit, header/footer và CURRENT pointer mới quyết định segment nào active và segment nào đã sealed.

Một tệp .open có thể đã được đóng sau crash nhưng chưa được đổi tên. Một tệp .sealed có thể có footer sai checksum. Recovery phải xác minh nội dung thay vì tin phần mở rộng.

## 3. Rotation là một giao thức commit

Rotation (chuyển phân đoạn) gồm nhiều thay đổi:

1. Dừng nhận record mới vào segment cũ.
2. Đảm bảo mọi record đã xác nhận trong segment cũ đạt durability contract.
3. Tạo segment mới và ghi header.
4. Công bố segment mới là active.
5. Ghi footer cho segment cũ.
6. Force và đóng segment cũ.
7. Đổi tên hoặc cập nhật manifest để biểu diễn trạng thái sealed.

Các bước trên không tự động tạo thành một transaction. Process có thể dừng giữa bất kỳ hai bước nào. Vì vậy, cần xác định rõ điểm commit và quy tắc recovery.

Trong thiết kế của bài này, atomic replace của CURRENT pointer là điểm chuyển active logic. Trước thời điểm đó, segment cũ vẫn active. Sau thời điểm đó, segment mới là active và segment cũ không được nhận thêm data record.

Footer của segment cũ có thể được ghi sau khi pointer chuyển. Nếu process crash trước khi footer hoàn tất, recovery dùng metadata predecessor trong segment mới để hoàn thiện việc seal segment cũ.

## 4. Chọn tiêu chí chuyển segment

Không có một ngưỡng duy nhất phù hợp cho mọi workload. Các tiêu chí thường dùng:

- Kích thước byte của segment.
- Số record đã ghi.
- Tuổi segment hoặc ranh giới thời gian.
- Kích thước batch sắp ghi.
- Yêu cầu backup, archive hoặc retention.
- Sự kiện vận hành như đổi format version hoặc key.
- Dung lượng đĩa còn lại và chính sách giới hạn kho.

Có thể kết hợp nhiều tiêu chí. Rotation xảy ra khi bất kỳ điều kiện bắt buộc nào đạt ngưỡng, nhưng cần xác định ưu tiên và thời điểm kiểm tra để tránh tạo segment rỗng liên tục.

## 5. Ngưỡng kích thước: target và hard limit

Nên phân biệt hai giới hạn:

- Target size: kích thước mong muốn để bắt đầu rotation.
- Hard limit: kích thước tối đa mà segment được phép đạt theo policy.

Ví dụ:

| Tham số | Giá trị minh họa | Vai trò |
|---|---:|---|
| Target size | 256 MiB | Bắt đầu chuyển trước record tiếp theo |
| Max record | 8 MiB | Không nhận record vượt giới hạn |
| Hard segment limit | 264 MiB | Giới hạn cuối cùng sau khi tính record tối đa |

Các giá trị này chỉ minh họa. Hãy chọn theo thời gian scan, tốc độ ghi, dung lượng backup, memory budget và giới hạn vận hành.

Trong ví dụ policy bên dưới, dataBytes bao gồm header và data frame nhưng không gồm footer. Vì vậy hard limit cần chừa thêm dung lượng cho footer và metadata seal; nếu giới hạn được áp dụng cho toàn bộ file vật lý, hãy cộng footer overhead vào phép tính projected size.

### Tính kích thước dự kiến

Nếu segment hiện tại có currentBytes và frame tiếp theo có nextFrameBytes, hãy tính:

\[
projectedBytes = currentBytes + nextFrameBytes
\]

Dùng phép cộng có kiểm tra tràn như Math.addExact. Nếu segment đã có record và projectedBytes vượt target, hãy rotate trước khi ghi frame tiếp theo.

Không chia một frame giữa hai segment. Mỗi record phải nằm trọn trong đúng một segment.

### Record lớn hơn target

Nếu segment mới chỉ có header và một record hợp lệ lớn hơn phần dung lượng còn lại của target, có thể cho phép record đó nằm trọn trong một segment riêng, miễn là không vượt max record và hard limit. Sau record này, segment sẽ được seal trước record kế tiếp.

Không để một record vượt hard limit chỉ vì muốn tránh rotation. Nếu frame lớn hơn giới hạn cho phép, từ chối trước khi ghi và trả lỗi rõ ràng.

## 6. Ngưỡng số lượng record

Một segment có thể bị giới hạn theo số record dù dung lượng byte còn thấp.

Ví dụ:

~~~text
maxRecordsPerSegment = 1_000_000
~~~

Giới hạn record count có ích khi:

- Mỗi record rất nhỏ.
- Index hoặc reader xử lý theo số record.
- Muốn giới hạn số entry cần xác minh.
- Một segment có yêu cầu kiểm tra hoặc replay theo batch.

Khi recordCount đã đạt ngưỡng, rotate trước record tiếp theo. Không rotate ngay sau khi đạt ngưỡng nếu không có nhu cầu tạo segment mới khi log đang idle; có thể chờ đến lúc có record tiếp theo.

## 7. Ngưỡng thời gian

Một số log cần chia theo giờ, ngày hoặc tháng để backup và retention dễ hơn.

Ví dụ:

~~~text
logs/
  2026-12/
    segment-000001.log
    segment-000002.log
  2027-01/
    segment-000001.log
~~~

Nếu dùng thời gian làm tiêu chí:

- Lưu timestamp theo UTC hoặc quy tắc múi giờ được định nghĩa rõ.
- Không dựa vào giờ địa phương không có timezone.
- Xác định rotation theo thời gian tạo segment hay thời gian của event.
- Xử lý clock skew và việc đồng hồ hệ thống thay đổi.
- Không tạo segment mới mỗi phút chỉ vì scheduler chạy nếu segment hiện tại không có dữ liệu cần đóng.

Với thời gian trôi qua trong một process, System.nanoTime() phù hợp để đo elapsed duration vì không bị ảnh hưởng bởi chỉnh đồng hồ. Với ranh giới ngày/giờ cần lưu bền vững, dùng Instant/UTC và quy tắc lịch rõ ràng. Khi restart, không so sánh trực tiếp giá trị nanoTime đã lưu từ process cũ.

## 8. Kết hợp nhiều tiêu chí

Một policy có thể quy định:

~~~text
Rotate before next record when:
  current record count >= maxRecords
  OR current age >= maxAge
  OR current bytes + next frame bytes > targetBytes
  OR format/key version must change
~~~

Nếu có batch, cần xét tổng kích thước và số record của batch. Nếu batch vượt target, có thể chia batch tại ranh giới record và rotate giữa các batch con. Không chia một frame.

Một thứ tự ưu tiên tham khảo:

1. Từ chối frame vượt max record hoặc hard limit.
2. Nếu segment hiện tại có dữ liệu và đã đạt count/time/size threshold, rotate.
3. Nếu record tiếp theo khiến projected size vượt target, rotate.
4. Nếu segment mới vẫn không thể chứa frame trong hard limit, từ chối.
5. Ghi trọn frame vào segment active.

Quy tắc cần được thực hiện dưới writer lock để hai writer không cùng quyết định dựa trên một kích thước cũ.

## 9. Rotation ở ranh giới record

Không rotate giữa header và payload hoặc giữa payload và checksum. Nếu frame được ghi thành nhiều lần FileChannel.write, writer phải giữ khóa qua toàn bộ frame.

Trình tự append:

1. Encode frame và kiểm tra max record.
2. Lấy JVM writer lock.
3. Lấy FileLock nếu có nhiều process.
4. Đọc trạng thái segment active.
5. Tính projected size và các threshold.
6. Nếu cần, rotate trước frame.
7. Ghi đầy đủ frame.
8. Force theo durability policy.
9. Cập nhật trạng thái runtime.
10. Nhả FileLock rồi JVM writer lock.

Nếu dùng single-writer queue, writer thread tự tuần tự hóa các bước. Nếu nhiều process, mọi process phải dùng cùng lock file và protocol.

## 10. Rotation giữa các batch

Group commit có thể ghi nhiều record rồi force một lần. Khi đó, rotation nên diễn ra ở ranh giới batch hoặc giữa các frame trong batch.

Ví dụ:

~~~text
Batch request: R1, R2, R3, R4, R5

Current segment còn đủ chỗ cho R1, R2:
  append R1
  append R2
  force

Rotate segment

New segment:
  append R3
  append R4
  append R5
  force
~~~

Nếu batch phải được commit như một đơn vị nghiệp vụ, không được chia batch qua hai segment trừ khi metadata transaction cho phép reader xác định batch hoàn chỉnh. Nếu batch chỉ là nhóm tối ưu I/O, có thể chia ở ranh giới record và hoàn tất future theo từng nhóm đã force.

Hãy phân biệt batch I/O với transaction nghiệp vụ. Một lần force cho nhiều record không tự biến chúng thành một transaction nguyên tử.

## 11. Định danh và tên segment

Segment cần một ID duy nhất, không phụ thuộc mtime. Có thể dùng sequence tăng dần, UUID hoặc kết hợp partition và sequence.

Ví dụ:

~~~text
segment-00000041.open
segment-00000042.sealed
segment-00000043.sealed
~~~

Nếu dùng sequence:

- Sequence segment tăng đơn điệu.
- Không tái sử dụng ID sau restore hoặc rollback.
- Có quy tắc xử lý overflow.
- Tên file có padding chỉ phục vụ sắp xếp hiển thị, không thay thế metadata.
- Manifest ghi rõ ID và predecessor.

Nếu dùng UUID, cần metadata sequence riêng để xác định thứ tự. Không chọn segment mới nhất bằng tên UUID hoặc timestamp.

## 12. Header của segment

Header xác định định dạng và vị trí của segment trong chuỗi log.

Ví dụ:

~~~text
magic=SEGM
formatVersion=1
segmentId=segment-00000043
createdAt=2026-12-09T03:00:00Z
firstSequence=900001
previousSegmentId=segment-00000042
previousDataEndOffset=268435400
previousLastSequence=900000
previousDigest=sha256:...
headerCrc32c=...
~~~

Header có thể chứa:

- Magic và format version.
- Segment ID.
- Thời điểm tạo.
- Sequence đầu tiên.
- ID segment trước.
- Offset cuối phần data của segment trước.
- Sequence cuối của segment trước.
- Digest của phần dữ liệu đã xác minh ở segment trước.
- Checksum header.

Các trường predecessor giúp recovery xác định segment mới nối tiếp segment nào. previousDataEndOffset xác định ranh giới record cuối cùng của segment trước, không tính footer seal có thể được ghi sau.

Không để header tham chiếu path tuyệt đối do request cung cấp. Reader phải tạo đường dẫn từ segment ID đã validate dưới root log tin cậy.

## 13. Footer đánh dấu segment đã sealed

Khi segment cũ không nhận thêm data record, có thể ghi một footer riêng:

~~~text
magic=END!
segmentId=segment-00000042
recordCount=500000
firstSequence=400001
lastSequence=900000
dataEndOffset=268435400
segmentDigest=sha256:...
footerCrc32c=...
~~~

Footer cho phép reader và recovery xác minh:

- Segment nào được đóng.
- Số record đã ghi.
- Sequence đầu và cuối.
- Offset cuối của data record.
- Digest của vùng dữ liệu.
- Footer không bị cắt hoặc thay đổi.

Footer phải được ghi sau data record cuối cùng và force theo durability contract. Sau khi footer hợp lệ, không append thêm data record vào segment đó.

Nếu crash giữa lúc ghi footer, recovery có thể truncate phần footer dở về dataEndOffset đã xác minh rồi ghi lại footer. Chỉ làm vậy khi metadata rotation chứng minh segment đã retired và không còn writer được phép append.

## 14. CURRENT pointer và manifest

Reader cần một nguồn tin cậy để biết segment nào active.

Ví dụ CURRENT:

~~~text
formatVersion=1
activeSegmentId=segment-00000043
firstSequence=900001
headerSha256=...
pointerCrc32c=...
~~~

CURRENT nên được ghi vào tệp tạm trong cùng thư mục control, force, xác minh rồi atomic replace. Nếu provider không hỗ trợ atomic move, phải có phương án đã được thiết kế và kiểm thử.

Manifest có thể liệt kê nhiều segment:

| Segment ID | First sequence | Last sequence | State |
|---|---:|---:|---|
| segment-00000041 | 1 | 400000 | SEALED |
| segment-00000042 | 400001 | 900000 | SEALED |
| segment-00000043 | 900001 | — | ACTIVE |

Manifest cần version, sequence/generation, checksum và quy tắc cập nhật. Không cập nhật CURRENT và manifest bằng hai thao tác độc lập rồi giả định chúng luôn đồng bộ. Có thể chọn CURRENT làm nguồn active, còn manifest là metadata dẫn xuất có thể tái tạo; hoặc công bố manifest generation bất biến bằng một pointer duy nhất.

## 15. Giao thức rotation an toàn

Một giao thức có thể dùng thứ tự sau. Mọi bước chạy dưới JVM writer lock và FileLock độc quyền nếu có nhiều process.

1. Đọc và xác minh CURRENT cùng segment active.
2. Xác minh tail của segment active đã hoàn chỉnh.
3. Force segment cũ để mọi record đã được xác nhận theo durability policy được đồng bộ.
4. Tính previousDataEndOffset, previousLastSequence, record count và digest.
5. Tạo segment mới với ID duy nhất; header ghi predecessor metadata.
6. Force và xác minh header segment mới.
7. Ghi CURRENT tạm trỏ tới segment mới, force và xác minh.
8. Atomic replace CURRENT. Đây là điểm chuyển active logic.
9. Từ thời điểm này, không writer nào được append data record vào segment cũ.
10. Ghi footer seal vào segment cũ, force và đóng channel.
11. Đổi tên segment cũ từ .open sang .sealed nếu quy ước đặt tên yêu cầu.
12. Cập nhật manifest dẫn xuất và nhả khóa.

Tại bước 8, segment mới trở thành active. Segment cũ đã được force và có predecessor boundary được lưu trong header mới, vì vậy reader có thể xác định phần data hợp lệ ngay cả khi footer chưa được ghi xong.

### Vì sao chuẩn bị segment mới trước khi đổi CURRENT?

Nếu tạo hoặc force segment mới thất bại, CURRENT vẫn trỏ tới segment cũ. Writer có thể tiếp tục hoặc báo lỗi theo policy mà không làm reader trỏ vào một segment chưa hoàn chỉnh.

Nếu process crash sau khi tạo segment mới nhưng trước khi CURRENT được thay, segment mới chưa commit. Recovery xem nó là candidate mồ côi; không tự chọn chỉ vì ID lớn hơn.

### Vì sao seal segment cũ sau khi đổi CURRENT?

Sau khi CURRENT trỏ sang segment mới, writer không còn append data vào segment cũ. Nếu crash trước khi footer hoàn tất, recovery biết segment cũ đã trở thành predecessor của active segment và có thể hoàn tất footer dựa trên boundary đã ghi trong header mới.

Đây là một giao thức mẫu. Nếu hệ thống dùng hai slot CURRENT hoặc manifest generation, điểm commit có thể là atomic replace slot/pointer tương ứng. Cần ghi rõ một điểm commit duy nhất.

## 16. Minh họa trạng thái trong rotation

~~~text
Trước rotation:
  CURRENT -> segment-42.open
  segment-42 nhận record

Chuẩn bị:
  segment-43.open được tạo
  header ghi previousSegmentId=42
  force segment-43 header

Commit:
  CURRENT atomic replace -> segment-43.open

Sau commit:
  segment-43 nhận record mới
  segment-42 không nhận data record nữa
  append SEAL footer vào segment-42
  force + close + rename thành segment-42.sealed
~~~

Reader lấy CURRENT trước commit có thể thấy segment 42 là active tại snapshot của nó. Reader lấy CURRENT sau commit sẽ thấy segment 43 và predecessor metadata chỉ ra ranh giới dữ liệu của segment 42.

## 17. Crash ở từng điểm rotation

| Điểm crash | Trạng thái có thể thấy | Recovery |
|---|---|---|
| Trước khi force segment cũ | Segment cũ vẫn active | Scan tail; xử lý incomplete record theo policy |
| Sau force segment cũ, trước tạo segment mới | CURRENT vẫn trỏ segment cũ | Tiếp tục append vào segment cũ |
| Trong lúc tạo header segment mới | Segment mới thiếu header | Giữ hoặc quarantine candidate; CURRENT cũ vẫn active |
| Sau force segment mới, trước CURRENT | Segment mới hợp lệ nhưng chưa được commit | Không tự kích hoạt; CURRENT cũ vẫn active |
| Trong lúc ghi CURRENT tạm | Pointer tạm có thể thiếu byte | Bỏ qua temp; dùng CURRENT hợp lệ trước |
| Sau atomic replace CURRENT | Segment mới là active logic | Xác minh pointer và header; hoàn tất seal segment cũ |
| Trong lúc ghi footer cũ | Segment cũ có footer dở | Truncate về previousDataEndOffset rồi ghi lại footer |
| Sau force footer, trước close | Footer có thể hợp lệ, channel chưa đóng | Xác minh và đóng lại khi recovery |
| Sau close, trước rename | File cũ vẫn mang suffix .open | Xác minh footer rồi rename |
| Sau rename, trước cập nhật manifest | Segment cũ .sealed, manifest cũ | Tái tạo/cập nhật manifest từ CURRENT và metadata |
| Trong lúc cleanup | Segment cũ có thể còn hoặc đã archive | Không xóa segment còn được snapshot/reader/backup tham chiếu |

Crash process và mất điện có thể cho trạng thái filesystem khác nhau do cache và metadata directory. force(true) trên file không tự bảo đảm directory entry đã bền vững trên mọi provider. Hãy thử nghiệm durability trên hệ điều hành và filesystem triển khai.

## 18. Recovery sau rotation

Recovery phải chạy trước writer mới và cleanup. Một trình tự tham khảo:

1. Lấy JVM writer lock và FileLock độc quyền.
2. Đọc, parse và xác minh CURRENT.
3. Xác minh header của active segment.
4. Đọc predecessor ID và boundary từ header active.
5. Xác minh segment predecessor đến đúng previousDataEndOffset.
6. Nếu predecessor thiếu footer, xác minh các record trong boundary rồi ghi footer.
7. Nếu footer đã hợp lệ, bảo đảm segment cũ không còn nhận data record.
8. Đổi tên .open thành .sealed nếu cần.
9. Quét active segment và phục hồi tail chưa hoàn chỉnh theo framing policy.
10. Phân loại segment không được CURRENT hoặc manifest tham chiếu.
11. Cập nhật metadata dẫn xuất.
12. Chỉ sau khi recovery hoàn tất mới cho phép append tiếp.

Không chọn segment có số lớn nhất làm active. Segment mới có thể đã được tạo và force nhưng CURRENT chưa được commit.

## 19. Phân loại segment mồ côi

Một segment không được CURRENT tham chiếu có thể là:

- Candidate tạo dở.
- Segment mới đã hoàn chỉnh nhưng chưa commit.
- Segment cũ đã sealed và đang chờ manifest cập nhật.
- Segment được giữ cho rollback hoặc backup.
- Segment bị bỏ lại từ một lần migration.
- Dữ liệu không rõ nguồn gốc.

Cần đối chiếu predecessor chain, manifest, rotation journal và footer. Không xóa chỉ vì segment không phải active.

| Tình huống | Xử lý |
|---|---|
| Header thiếu hoặc sai | Quarantine hoặc xóa theo chính sách sau điều tra |
| Segment mới hợp lệ nhưng CURRENT vẫn trỏ segment cũ | Candidate chưa commit; giữ hoặc dọn sau grace period |
| Segment cũ có footer hợp lệ nhưng tên .open | Hoàn tất rename |
| Segment predecessor thiếu footer nhưng CURRENT mới tham chiếu | Xác minh boundary và hoàn tất seal |
| Segment không nằm trong chain hoặc manifest | Orphan; giữ để điều tra hoặc dọn theo retention |
| Segment checksum sai | Quarantine, không tự ghép vào chain |

## 20. Java: policy quyết định thời điểm rotation

Ví dụ sau minh họa policy theo kích thước, số record và tuổi segment. SegmentState và SegmentPolicy là class dữ liệu do ứng dụng định nghĩa; dataBytes tính cả header nhưng không tính footer.

~~~java
import java.time.Duration;
import java.time.Instant;

final class SegmentPolicy {
    final long targetBytes;
    final long hardLimitBytes;
    final int maxRecordBytes;
    final long maxRecords;
    final Duration maxAge;

    SegmentPolicy(
            long targetBytes,
            long hardLimitBytes,
            int maxRecordBytes,
            long maxRecords,
            Duration maxAge) {
        this.targetBytes = targetBytes;
        this.hardLimitBytes = hardLimitBytes;
        this.maxRecordBytes = maxRecordBytes;
        this.maxRecords = maxRecords;
        this.maxAge = maxAge;
    }
}

final class SegmentState {
    final long dataBytes;
    final long recordCount;
    final Instant createdAt;

    SegmentState(long dataBytes, long recordCount, Instant createdAt) {
        this.dataBytes = dataBytes;
        this.recordCount = recordCount;
        this.createdAt = createdAt;
    }
}

static boolean shouldRotate(
        SegmentState current,
        int nextFrameBytes,
        Instant now,
        SegmentPolicy policy) {

    if (nextFrameBytes < 0
            || nextFrameBytes > policy.maxRecordBytes) {
        throw new IllegalArgumentException("Frame vượt giới hạn");
    }

    long projected = Math.addExact(
        current.dataBytes,
        (long) nextFrameBytes
    );

    if (projected > policy.hardLimitBytes) {
        if (current.recordCount == 0) {
            throw new IllegalArgumentException(
                "Một record không thể vừa hard limit của segment"
            );
        }
        return true;
    }

    if (current.recordCount == 0) {
        return false;
    }

    boolean sizeLimit = projected > policy.targetBytes;
    boolean countLimit = current.recordCount >= policy.maxRecords;
    boolean timeLimit = !now.isBefore(current.createdAt.plus(policy.maxAge));

    return sizeLimit || countLimit || timeLimit;
}
~~~

Policy này không rotate một segment rỗng chỉ vì đã quá tuổi. Với segment rỗng, record đầu tiên được ghi nếu nằm trong hard limit; sau đó điều kiện size/count/time sẽ áp dụng trước record tiếp theo.

Trong ứng dụng thật, nếu shouldRotate trả true, caller cần thực hiện rotation dưới cùng writer lock trước khi ghi frame. Sau rotation, phải tính lại projected size trên segment mới. Nếu một frame vượt hard limit ngay cả khi segment mới chỉ có header, từ chối frame trước khi ghi.

Nếu dùng time boundary theo ngày UTC thay vì elapsed age, thay maxAge bằng logic xác định partition date. Không dùng timestamp local không có timezone.

## 21. Java: trình tự rotation ở mức coordinator

Các thao tác I/O phụ thuộc định dạng cụ thể nên được tách thành helper. Đoạn dưới thể hiện thứ tự và điểm commit; các helper cần triển khai bằng FileChannel, checksum, force(true) và atomic move theo provider mục tiêu.

~~~java
void rotateActiveSegment() throws IOException {
    // Caller đã giữ JVM writer lock và FileLock độc quyền.

    SegmentMetadata old = loadAndVerifyCurrentSegment();

    old.channel().force(true);
    long previousDataEndOffset = old.channel().size();
    long previousLastSequence = old.lastSequence();
    byte[] previousDigest = digestDataRegion(
        old.channel(),
        previousDataEndOffset
    );

    SegmentMetadata next = createPreparedSegment(
        nextSegmentId(),
        old.segmentId(),
        previousDataEndOffset,
        previousLastSequence,
        previousDigest,
        Math.addExact(previousLastSequence, 1)
    );

    next.channel().force(true);
    verifySegmentHeader(next);

    Path currentTemp = writeForcedCurrentTemp(next);
    verifyCurrentTemp(currentTemp, next);

    // Điểm commit: từ đây segment mới là active.
    atomicReplaceCurrent(currentTemp);

    // Không append data record vào old sau điểm này.
    old.channel().position(previousDataEndOffset);
    appendSealFooter(old, previousDataEndOffset, previousLastSequence);
    old.channel().force(true);
    old.channel().close();

    renameToSealed(old);
    updateDerivedManifest(next);
}
~~~

Các helper trong ví dụ phải tuân thủ các yêu cầu:

- loadAndVerifyCurrentSegment xác minh pointer, header và tail.
- digestDataRegion chỉ hash vùng data đã xác minh, không gồm footer.
- createPreparedSegment tạo tên duy nhất và header có predecessor metadata.
- writeForcedCurrentTemp tạo tệp tạm trong cùng thư mục control.
- atomicReplaceCurrent dùng atomic move và báo lỗi nếu provider không hỗ trợ.
- appendSealFooter ghi footer sau previousDataEndOffset.
- updateDerivedManifest không được trở thành nguồn active thứ hai mâu thuẫn với CURRENT.

Đoạn code giả định sequence chưa overflow. Thực tế phải dùng Math.addExact(previousLastSequence, 1) và xử lý overflow bằng lỗi hoặc migration format. Nếu bước atomic replace CURRENT thất bại, segment cũ vẫn là active; segment mới là candidate chưa commit. Không tiếp tục ghi footer vào segment cũ trước khi biết pointer mới đã được công bố.

## 22. Đóng channel không thay thế force

FileChannel.close() giải phóng tài nguyên và đóng channel. Nó không thay thế yêu cầu force(true) nếu ứng dụng cần đồng bộ dữ liệu trước khi đóng.

Với segment cũ:

1. Dừng nhận record mới.
2. Force data record cuối cùng.
3. Ghi footer seal.
4. Force footer.
5. Đóng channel.
6. Rename hoặc cập nhật metadata sealed.

Nếu footer được ghi nhưng chưa force, crash có thể làm footer mất hoặc thiếu. Recovery cần dựa trên boundary trong segment mới để xác minh và tạo lại footer.

## 23. Reader đọc chuỗi segment

Reader có thể bắt đầu bằng cách đọc CURRENT một lần, sau đó đi theo predecessor chain từ segment active về segment cũ.

~~~text
CURRENT
   |
   v
segment-43 (active)
   |
   +--> previous = segment-42
                 |
                 +--> previous = segment-41
~~~

Để tránh đọc một trạng thái thay đổi giữa chừng:

- Reader lấy snapshot của CURRENT.
- Đọc header active và predecessor metadata.
- Dùng previousDataEndOffset để xác định phần data của segment trước.
- Với segment active, có thể snapshot kích thước tại thời điểm bắt đầu đọc.
- Nếu cần snapshot nhất quán xuyên nhiều segment, dùng manifest generation bất biến hoặc reader lease.
- Không phụ thuộc vào mtime để sắp xếp.

Nếu reader đang dùng segment cũ, cleanup không được xóa nó cho đến khi reader hoàn tất hoặc lease hết hạn theo protocol.

## 24. Reader và writer cùng hoạt động

Segment cũ sau khi CURRENT chuyển sang segment mới không còn nhận data record, nhưng footer có thể vẫn đang được ghi. Reader cần biết ranh giới data độc lập với footer.

Có thể dùng previousDataEndOffset trong header segment mới để reader chỉ đọc vùng data của segment trước. Footer có thể được đọc thêm để xác minh trạng thái sealed nhưng không làm thay đổi phạm vi record.

Với segment active, reader có thể đọc đến size snapshot và chỉ xử lý frame hoàn chỉnh. Nếu gặp EOF ở giữa frame cuối, chờ lần đọc tiếp theo hoặc xem đó là tail chưa hoàn chỉnh theo API. Reader không tự truncate; chỉ recovery writer độc quyền mới được phép sửa tail.

## 25. Retention và xóa segment cũ

Rotation tạo segment mới; retention quyết định khi nào segment cũ được xóa. Hai chính sách này không nên bị trộn lẫn.

Trước khi xóa một segment, xác minh:

- Segment đã sealed và checksum hợp lệ.
- Không còn CURRENT hoặc manifest snapshot tham chiếu.
- Không còn reader lease.
- Không thuộc backup đang chạy.
- Không nằm trong rollback window.
- Checkpoint hoặc snapshot mới đã đủ để phục hồi dữ liệu cần giữ.
- Chính sách retention theo thời gian/dung lượng cho phép xóa.

Nếu segment chain dùng predecessor ID, muốn xóa segment cũ cần một anchor/checkpoint hoặc manifest mới để chuỗi còn lại không bị đứt theo quy tắc reader. Không xóa segment chỉ vì nó không phải active.

## 26. Backup và archive

Segment sealed là đơn vị phù hợp để backup và archive vì nội dung không còn thay đổi. Quy trình tham khảo:

1. Xác minh footer và digest.
2. Sao chép segment sealed.
3. Kiểm tra kích thước và checksum bản backup.
4. Ghi manifest backup gồm segment ID, sequence range và digest.
5. Chỉ đánh dấu backup hoàn tất sau khi metadata backup được công bố.
6. Thử restore định kỳ vào một root riêng.

Không copy segment active như thể nó bất biến. Nếu phải backup active, cần snapshot/lock hoặc một cơ chế xác định offset snapshot và xử lý tail.

## 27. Nhiều process và thứ tự khóa khi rotation

Rotation thay đổi cả segment file lẫn CURRENT, vì vậy phải dùng cùng protocol khóa với append:

1. Lấy JVM lock dùng chung cho log path.
2. Lấy FileLock độc quyền trên lock file ổn định.
3. Đọc CURRENT và trạng thái segment sau khi đã khóa.
4. Thực hiện kiểm tra threshold và rotation.
5. Ghi record vào segment active mới nếu cần.
6. Force theo durability contract.
7. Nhả FileLock rồi JVM lock.

Không lấy FileLock rồi gọi một helper chờ JVM lock nếu append path làm ngược lại. Hai lớp khóa có thể tạo deadlock.

Mọi process phải dùng cùng lock path chuẩn hóa. Không xóa lock file trong khi có thể còn process giữ khóa. Trên network filesystem, cần xác minh FileLock có semantics phù hợp trước khi dùng làm cơ chế phối hợp.

## 28. Khi rotation thất bại

Một số lỗi cần xử lý rõ:

| Lỗi | Trạng thái | Hành động |
|---|---|---|
| Hết dung lượng khi tạo segment mới | CURRENT vẫn cũ | Giữ segment cũ active; báo lỗi và backpressure |
| Không force được header mới | Candidate không đáng tin | Không publish CURRENT |
| Atomic move CURRENT thất bại | Segment cũ vẫn active | Giữ candidate để recovery/quarantine |
| Force footer cũ thất bại sau commit | Segment mới đã active | Chặn append nếu cần recovery; giữ segment cũ và sửa sau |
| Rename .open sang .sealed thất bại | Footer có thể đã hợp lệ | Recovery xác minh rồi hoàn tất rename |
| Manifest dẫn xuất không cập nhật | CURRENT đã commit | Tái tạo manifest từ chain/pointer |
| Checksum segment cũ sai | Không đủ bằng chứng seal | Dừng và quarantine, không xóa |
| FileLock mất hoặc lỗi I/O | Trạng thái thao tác có thể không chắc chắn | Không tiếp tục ghi cho đến khi recovery |

Nếu CURRENT đã được commit sang segment mới, không quay lại append segment cũ chỉ vì seal footer gặp lỗi. Segment mới vẫn là active theo điểm commit. Hãy giữ dữ liệu cũ và hoàn tất recovery.

## 29. Quan sát và đo lường rotation

Các metric hữu ích:

- Số segment active, sealed, orphan và quarantined.
- Kích thước trung bình, lớn nhất và phân vị segment.
- Số record mỗi segment.
- Tuổi segment khi rotation.
- Lý do rotation: size, count, time, format hoặc manual.
- Thời gian prepare segment mới.
- Thời gian force data, header và footer.
- Thời gian publish CURRENT.
- Số lần recovery hoàn thiện footer.
- Số candidate orphan.
- Dung lượng retention/archive.
- Thời gian reader giữ segment cũ.
- Số lần rotation thất bại và lỗi disk full.

Log vận hành nên có segment ID, previous ID, sequence range, operation ID, reason và điểm commit. Không log payload nhạy cảm.

## 30. Kiểm thử rotation

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Size threshold | Record tiếp theo làm vượt target | Rotate trước record |
| Hard limit | Frame vượt max record | Từ chối trước khi ghi |
| Empty segment | Record đầu lớn hơn target nhưng dưới hard limit | Ghi trọn frame; không chia record |
| Record count | Đạt maxRecords | Rotate trước record kế |
| Time threshold | Segment quá tuổi | Rotate ở ranh giới record |
| Batch | Batch vượt target | Chia tại ranh giới record hoặc rotate trước batch |
| Sequence | Segment mới bắt đầu | First sequence nối tiếp last sequence cũ |
| Predecessor | Header segment mới | Trỏ đúng ID, offset và digest segment trước |
| CURRENT | Atomic replace thành công | Reader thấy segment mới active |
| Candidate orphan | Crash trước CURRENT replace | Không tự chọn segment mới |
| Seal footer | Crash giữa footer | Recovery viết lại từ boundary đã xác minh |
| Rename | Crash sau footer force | Recovery hoàn tất rename |
| Manifest | Crash sau CURRENT trước manifest | Manifest được tái tạo |
| Reader snapshot | Reader đang đọc segment cũ | Cleanup không xóa sớm |
| Retention | Segment còn trong backup/rollback | Không xóa |
| Multi-process | Hai process append và rotate | Chỉ một rotation commit tại một thời điểm |
| Disk full | Tạo segment mới thất bại | CURRENT cũ không đổi |
| Restore | Restore nhiều segment | Chain, sequence và digest hợp lệ |

Ngoài unit test, nên có integration test chạy nhiều process trên filesystem mục tiêu. Dùng fault injection để dừng process sau mỗi bước của rotation và khởi động lại recovery.

## 31. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Rotate sau khi ghi dở một frame | Record bị chia giữa hai segment | Chỉ rotate ở ranh giới frame |
| Dựa vào mtime để chọn active | Chọn nhầm candidate chưa commit | Dùng CURRENT/manifest |
| Đổi CURRENT trước khi header mới force | Reader trỏ tới segment thiếu header | Force và xác minh candidate trước |
| Seal cũ trước khi có cách recovery | Crash có thể để CURRENT trỏ segment đã đóng nhưng không biết bước tiếp | Ghi predecessor boundary và recovery protocol |
| Xóa segment cũ ngay sau rotation | Reader hoặc backup đang dùng bị lỗi | Lease, snapshot và retention |
| Để manifest và CURRENT cùng là nguồn chân lý | Hai metadata có thể lệch nhau | Chọn một commit pointer; manifest còn lại là dẫn xuất hoặc generation |
| Rotate theo thời gian bằng local clock không timezone | Boundary không nhất quán | Dùng UTC và quy tắc rõ |
| Dùng target như hard limit | Record hợp lệ lớn bị từ chối không cần thiết | Phân biệt target, max record và hard limit |
| Đóng channel mà không force | Dữ liệu/footer có thể chưa bền vững | Force theo durability contract trước close |
| Quét toàn bộ log mỗi lần rotation | Rotation ngày càng chậm | Checkpoint, segment digest và index |
| Coi .sealed là bằng chứng duy nhất | File có thể hỏng hoặc rename dở | Xác minh footer và digest |

## 32. Quy trình triển khai

Khi triển khai segment rotation:

1. Xác định mục tiêu recovery time, backup window và retention.
2. Chọn target size, hard limit, max record, max record count và time policy.
3. Định nghĩa segment ID, header, data frame và seal footer.
4. Xác định sequence range và predecessor metadata.
5. Chọn CURRENT pointer hoặc manifest generation làm nguồn active duy nhất.
6. Viết policy kiểm tra threshold trước record/batch.
7. Thực hiện rotation dưới cùng writer lock và FileLock như append.
8. Force và xác minh segment mới trước khi publish CURRENT.
9. Xác định atomic replace CURRENT là điểm commit.
10. Seal, force, close và rename segment cũ sau commit.
11. Xây recovery cho từng crash point.
12. Bảo vệ reader snapshot, backup và retention.
13. Đo thời gian force, rotation latency và kích thước segment.
14. Kiểm thử disk full, multi-process, crash, restore và cleanup.

## Checklist thiết kế

Trước khi đưa segment rotation vào vận hành, hãy xác nhận:

- Có lý do vận hành rõ ràng cho việc chia segment không?
- Target size và hard limit có được phân biệt không?
- Max record có nhỏ hơn giới hạn segment cho phép không?
- Rotation có diễn ra ở ranh giới record/batch không?
- Segment ID và sequence có ổn định, không tái sử dụng không?
- Header có version, first sequence và predecessor metadata không?
- Footer có record count, last sequence, data end offset và digest không?
- CURRENT có phải nguồn quyết định segment active duy nhất không?
- Header segment mới đã được force trước khi publish CURRENT chưa?
- Điểm commit rotation có được định nghĩa không?
- Recovery có xử lý crash trước/sau CURRENT và giữa footer không?
- Segment cũ có được force trước khi chuyển active không?
- Reader có snapshot boundary hoặc lease không?
- Retention có giữ segment đang được backup hoặc reader tham chiếu không?
- Có kiểm thử nhiều process, disk full và restore chain không?

## Kết luận

Segment rotation giúp giới hạn kích thước log, rút ngắn recovery và chia nhỏ backup/retention. Thời điểm chuyển nên được quyết định từ kích thước dự kiến của frame kế tiếp, record count, tuổi segment hoặc ranh giới thời gian. Mọi quyết định phải diễn ra tại ranh giới record và dưới cùng protocol khóa với append.

Đóng segment cũ cần một giao thức có điểm commit rõ ràng. Chuẩn bị và force segment mới trước, công bố CURRENT bằng atomic replace, rồi seal, force và đóng segment cũ. Header của segment mới lưu predecessor boundary để recovery có thể hoàn tất footer nếu crash xảy ra sau khi CURRENT đã chuyển.

Không dùng tên file, mtime hoặc sự tồn tại của segment mới để suy ra trạng thái active. Hãy xác minh pointer, header, footer, sequence và digest; giữ segment cũ cho reader/backup/rollback; chỉ xóa khi retention chứng minh không còn tham chiếu. Kết hợp threshold policy, manifest, recovery và fault-injection tests sẽ giúp chuỗi append-only log tiếp tục nhất quán qua nhiều lần chuyển phân đoạn.

