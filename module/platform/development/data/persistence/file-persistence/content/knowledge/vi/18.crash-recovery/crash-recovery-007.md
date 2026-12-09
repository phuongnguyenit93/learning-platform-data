# Giữ nguyên bằng chứng hỏng dữ liệu trước khi sửa chữa

Khi ứng dụng phát hiện dữ liệu tệp bị hỏng, phản ứng đầu tiên thường là chạy recovery, xóa tệp tạm, truncate log hoặc khôi phục backup. Những thao tác đó có thể làm mất bằng chứng cần thiết để xác định nguyên nhân và chọn đúng phương án phục hồi. Trước khi sửa chữa, cần giữ nguyên trạng thái đã phát hiện: tệp dữ liệu, journal/WAL, log segment, snapshot, manifest, con trỏ CURRENT, tệp tạm, metadata filesystem và thông tin môi trường.

Mục tiêu của bảo toàn chứng cứ là tạo được một bản ghi đáng tin cậy về những gì đã tồn tại tại thời điểm sự cố, chứng minh bản sao thu thập không bị thay đổi ngoài ý muốn, và cho phép thử nghiệm recovery trên bản sao riêng. Tệp gốc hoặc ảnh lưu trữ gốc được giữ nguyên để có thể kiểm tra lại khi phương án sửa chữa thất bại hoặc khi cần giải thích vì sao một quyết định recovery được đưa ra.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Việc bảo toàn chứng cứ phải phối hợp với ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử. Chủ đề này tập trung vào bước trước recovery: giữ lại trạng thái gốc và bằng chứng đủ để phục hồi có kiểm soát.

Sau bài học, người học có thể:

- Giải thích vì sao phải bảo toàn dữ liệu trước khi chạy repair hoặc replay.
- Phân biệt dữ liệu gốc, ảnh thu thập, bản làm việc và kết quả recovery.
- Đóng băng hoặc cô lập writer mà không vô tình xóa mất trạng thái cần điều tra.
- Thu thập đúng các tệp liên quan như WAL, journal, snapshot, manifest, lock và temporary files.
- Chọn giữa filesystem snapshot, volume snapshot, logical copy và disk image.
- Ghi nhận metadata và tạo checksum để xác minh bản sao.
- Duy trì nhật ký thao tác và chuỗi bàn giao chứng cứ.
- Thử nghiệm sửa chữa trên bản sao và ghi rõ những byte hoặc record bị loại bỏ.
- Xác định điều kiện để đưa dữ liệu đã phục hồi trở lại môi trường hoạt động.

## 1. Vì sao phải giữ chứng cứ trước khi recovery?

Recovery thường làm thay đổi dữ liệu. Một số thao tác có thể không đảo ngược:

- Replay WAL có thể ghi lại page hoặc file đã được cập nhật một phần.
- Truncate log có thể xóa record cuối cùng còn giúp xác định giao dịch nào đã commit.
- Xóa file tạm có thể loại bỏ after-image hoặc dữ liệu mới đã ghi xong nhưng chưa publish.
- Xóa lock file có thể làm mất thông tin về giao thức khóa và trạng thái process.
- Restore backup có thể ghi đè dữ liệu mới hơn hoặc xóa trạng thái còn có thể salvage.
- Chạy công cụ sửa filesystem có thể thay đổi metadata, journal và directory entry.

Nếu chỉ giữ lại kết quả sau sửa chữa, người điều tra khó xác định:

- Dữ liệu hỏng từ trước hay hỏng trong lúc recovery.
- Record cuối cùng nào đã được ghi bền vững.
- Transaction nào có commit marker và transaction nào chỉ có prepare record.
- Snapshot có bao phủ đúng applied position hay không.
- Tệp nào bị thay đổi bởi ứng dụng, hệ điều hành hoặc công cụ repair.
- Backup có được tạo từ cùng một trạng thái nhất quán hay không.

Giữ chứng cứ không có nghĩa là trì hoãn mọi hành động bảo vệ dịch vụ. Có thể cần ngừng writer hoặc cô lập máy ngay để ngăn hỏng thêm. Điểm quan trọng là ghi lại hành động containment, chụp trạng thái cần thiết và không chạy sửa chữa trên bản duy nhất.

## 2. Phân biệt bốn loại bản dữ liệu

Một quy trình rõ ràng nên đặt tên riêng cho từng loại:

| Loại | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| Original/source | Dữ liệu đang có tại nơi xảy ra sự cố | Không chạy repair, truncate hoặc restore trực tiếp |
| Evidence copy/image | Bản thu thập để giữ trạng thái sự cố | Giữ bất biến, có hash và manifest |
| Working copy | Bản sao được dùng để phân tích và thử recovery | Có thể sửa, nhưng mọi thao tác phải được ghi lại |
| Recovered output | Kết quả đã phục hồi và xác minh | Có manifest riêng, không ghi đè evidence |

Ví dụ bố trí:

    incident-2026-042/
      evidence/
        source-image-01/
        files/
        evidence-manifest.json
        acquisition-log.jsonl
      working/
        attempt-001/
        attempt-002/
      recovered/
        candidate-001/
      reports/

Đây là cấu trúc logic để phân tách vai trò. Nơi lưu evidence nên có quyền truy cập hạn chế và chính sách retention riêng. Không đặt working copy bên trong thư mục evidence bất biến.

## 3. Trước hết hãy xác định phạm vi sự cố

Trước khi sao chép, ghi nhận phạm vi dữ liệu có thể liên quan:

- Store root và các thư mục con.
- Tệp dữ liệu hiện hành.
- WAL, journal, append-only log và các segment cũ.
- Snapshot, manifest, checkpoint và CURRENT pointer.
- Tệp tạm, tệp staging và generation chưa publish.
- Lock file, PID/owner metadata và thông tin process.
- Backup local, backup trên volume khác và bản sao từ xa.
- Cấu hình mount, filesystem, quyền truy cập và dung lượng.
- Log ứng dụng, log hệ điều hành và thông tin lỗi I/O.

Không chỉ thu thập tệp đang được ứng dụng gọi là “database”. Một file snapshot có thể không dùng được nếu thiếu manifest; một manifest có thể trỏ đến segment cũ; một transaction journal có thể giải thích vì sao hai file hiện không đồng nhất.

Lập danh sách các file dự kiến cần có và đánh dấu trạng thái từng file: có mặt, thiếu, không đọc được, kích thước bất thường hoặc chưa xác định. Không tạo file thay thế vào thư mục gốc để làm cho danh sách có vẻ đầy đủ.

## 4. Cô lập writer và đóng băng trạng thái

Mục tiêu của containment là ngăn trạng thái tiếp tục thay đổi trong lúc thu thập. Chọn cách ít làm xáo trộn dữ liệu nhất có thể:

1. Nếu ứng dụng còn hoạt động ổn định, chuyển sang maintenance/read-only mode theo quy trình đã thiết kế.
2. Ngăn các client gửi thêm request ghi.
3. Chờ hoặc ghi nhận các transaction đang chạy và trạng thái commit của chúng.
4. Dừng writer một cách có kiểm soát nếu có thể.
5. Xác minh không còn process khác ghi vào store.
6. Chụp filesystem/volume snapshot hoặc thu thập ảnh dữ liệu.

Nếu có dấu hiệu xâm nhập hoặc writer tiếp tục phá hủy dữ liệu, ưu tiên cô lập nguồn gây thay đổi. Khi cần dừng cưỡng bức, ghi lại thời điểm, tín hiệu đã gửi và trạng thái process nếu có thể thu thập an toàn.

Không xóa lock file để “mở khóa” trước khi thu thập. Lock file thường là một phần của bằng chứng. Khóa hệ điều hành có thể được giải phóng khi process kết thúc; file marker vẫn có thể tồn tại và chứa thông tin hữu ích.

## 5. Thu thập trạng thái volatile khi cần

Một số thông tin chỉ tồn tại trong bộ nhớ hoặc trong process đang chạy:

- Transaction đang ở giai đoạn prepare, commit hay rollback.
- Queue các record đã nhận nhưng chưa append.
- Buffer chưa force xuống đĩa.
- Applied position trong RAM.
- Lock owner, thread stack hoặc trạng thái worker.
- File descriptor/handle đang mở và vị trí đọc/ghi.
- Lỗi I/O gần nhất và retry đang chờ.

Nếu các thông tin này có giá trị cho việc xác định trạng thái commit, thu thập chúng trước khi dừng process, trong giới hạn an toàn và quyền truy cập. Việc dump bộ nhớ có thể chứa dữ liệu nhạy cảm và bản thân thao tác có thể ảnh hưởng tiến trình; chỉ thực hiện theo quy trình được phép, ghi lại công cụ và thời điểm.

Nếu tiếp tục chạy ứng dụng để thu thập volatile state làm tăng nguy cơ hỏng dữ liệu, cô lập writer và chụp storage trước. Ghi rõ thông tin volatile nào không thể thu thập và vì sao. Không giả định một file log đã force phản ánh mọi dữ liệu đang có trong buffer.

## 6. Chọn cách thu thập: snapshot, logical copy hay disk image

Không phải mọi phương pháp sao chép đều giữ được cùng loại bằng chứng.

| Phương pháp | Giữ được | Giới hạn |
| --- | --- | --- |
| Filesystem/volume snapshot | Trạng thái tại một thời điểm của volume theo khả năng provider | Có thể chỉ crash-consistent; cần kiểm tra application consistency |
| Logical file copy | Nội dung các file được chọn | Có thể bỏ metadata, tạo bản sao ở các thời điểm khác nhau |
| Disk/volume image | Cấu trúc block và nhiều metadata filesystem | Tốn dung lượng, cần công cụ và quyền phù hợp |
| Backup đã có | Trạng thái tại thời điểm backup | Không đại diện chính xác thời điểm sự cố; có thể thiếu log sau backup |
| Remote/server-side snapshot | Trạng thái authoritative của share hoặc volume từ xa | Cần phối hợp phía server và ghi nhận cấu hình client |

Nếu cần điều tra filesystem corruption, disk image hoặc snapshot ở tầng block thường giữ nhiều thông tin hơn logical copy. Nếu mục tiêu là phục hồi ứng dụng từ một tập file nhất quán, snapshot filesystem/application-aware có thể phù hợp hơn.

Chọn phương pháp theo câu hỏi cần trả lời, thời gian cho phép và mức độ hỏng. Không gọi một bản copy vài file là “disk image” hoặc “snapshot nhất quán” nếu nó không có các thuộc tính đó.

## 7. Live copy có thể không nhất quán

Giả sử store gồm:

    CURRENT
    snapshots/snapshot-0042.bin
    wal/segment-0012.log
    data/orders.bin

Nếu copy lần lượt từng file trong khi writer vẫn hoạt động, CURRENT có thể được chụp trước commit, snapshot sau commit và WAL sau khi rotate. Bản sao thu được không tương ứng với bất kỳ thời điểm logic nào.

Một volume snapshot tạo tại một thời điểm thường cho ảnh nhất quán ở cấp filesystem, nhưng có thể không nhất quán ở cấp ứng dụng nếu buffer hoặc transaction chưa được flush. Phân biệt:

- Crash-consistent: giống trạng thái có thể tồn tại sau một lần crash đột ngột.
- Application-consistent: ứng dụng đã được quiesce hoặc phối hợp để các thành phần dữ liệu phản ánh cùng một điểm commit.

Nếu không thể quiesce ứng dụng, hãy ghi rõ snapshot chỉ crash-consistent và dựa vào journal/recovery protocol để phân loại trạng thái dang dở.

## 8. Windows, Linux và storage từ xa

### 8.1. Windows

Trên Windows, volume shadow copy có thể tạo snapshot volume để thu thập file đang mở. Cần phân biệt snapshot có application writer tham gia với snapshot chỉ phản ánh crash-consistent state. Ghi lại volume, thời điểm, provider, trạng thái writer và công cụ tạo snapshot.

Nếu dùng logical copy, lưu ý NTFS có thể có ACL, alternate data streams, hard link, reparse point và metadata khác ngoài nội dung file mặc định. Công cụ copy thông thường có thể không bảo toàn đầy đủ các thuộc tính đó.

### 8.2. Linux

Trên Linux, snapshot có thể được tạo ở tầng filesystem hoặc volume manager tùy cấu hình. Snapshot không tự động có nghĩa ứng dụng đã flush transaction. Ghi lại filesystem type, mount options, thiết bị nguồn, trạng thái read-only và công cụ snapshot.

Nếu filesystem có journal, journal đó cũng là bằng chứng. Không chạy fsck repair trên nguồn trước khi giữ ảnh hoặc bản sao phù hợp. Kiểm tra chỉ đọc cũng cần ghi lại lệnh và phiên bản công cụ vì một số chế độ kiểm tra có thể có hành vi khác nhau theo filesystem.

### 8.3. NFS và SMB

Với NFS/SMB, một logical copy từ client có thể bị ảnh hưởng bởi cache, reconnect và trạng thái lease/lock. Nếu có thể, tạo snapshot ở phía server hoặc storage backend; đồng thời thu thập log client, log server, cấu hình mount/share và thời điểm mất kết nối.

Không suy ra trạng thái authoritative chỉ từ bản sao ở một client. Ghi rõ dữ liệu được thu thập ở phía nào và trạng thái kết nối tại thời điểm thu thập.

## 9. Giữ nguyên cấu trúc và metadata

Khi thu thập, cân nhắc bảo toàn:

- Nội dung và kích thước file.
- Tên file, đường dẫn tương đối và cấu trúc thư mục.
- Creation time, modification time và access time nếu provider cung cấp.
- Owner, group, permissions và ACL.
- File attributes, extended attributes và alternate data streams.
- Symbolic link, hard link, reparse point và file ID nếu cần điều tra.
- Sparse allocation và các thuộc tính filesystem đặc thù.
- Mount source, filesystem type và mount options.

Logical copy có thể làm thay đổi creation time, access time hoặc file ID ở đích. COPY_ATTRIBUTES chỉ yêu cầu provider sao chép một số thuộc tính được hỗ trợ; không phải bảo đảm forensic copy đầy đủ trên mọi nền tảng.

Ghi riêng metadata của nguồn và metadata của bản sao. Đừng dùng metadata của bản sao để khẳng định thời điểm file gốc được tạo nếu thao tác copy đã tạo một directory entry mới.

## 10. Thu thập các file liên quan đến crash recovery

Trong hệ thống lưu trữ tệp, bộ chứng cứ nên bao gồm các thành phần có quan hệ:

| Thành phần | Lý do cần giữ |
| --- | --- |
| Data files | Nội dung hiện tại, có thể đã ghi một phần |
| WAL/journal | Thứ tự thao tác, commit marker, before/after image |
| Log segments | Record lịch sử và phạm vi LSN |
| Snapshot | Điểm bắt đầu recovery và applied position |
| Manifest | Quan hệ giữa generation và các file |
| CURRENT/pointer | Generation đã được công bố |
| Temp/staging files | Dữ liệu chuẩn bị nhưng có thể chưa commit |
| Lock files | Bằng chứng về giao thức và owner metadata |
| Backup metadata | Thời điểm, chain, full/incremental và checkpoint |
| Application/system logs | Lỗi I/O, crash, restart và thao tác operator |

Không xóa file “.tmp”, “.old”, “.bak” hoặc file không được tham chiếu bởi CURRENT trước khi xác minh. Chúng có thể là bằng chứng duy nhất của một lần publish dở dang.

## 11. Lập manifest chứng cứ

Manifest ghi nhận mỗi artifact đã thu thập và thông tin để xác minh nó. Ví dụ:

    incidentId: incident-2026-042
    collectedAtUtc: 2026-12-09T04:30:00Z
    source:
      host: app-node-03
      storeId: orders-store
      filesystem: NTFS
    artifacts:
      - path: wal/segment-0012.log
        size: 1048576
        sha256: ...
        sourceModifiedTime: ...
        collectedAs: evidence/files/wal/segment-0012.log
      - path: CURRENT
        size: 18
        sha256: ...
        collectedAs: evidence/files/CURRENT

Manifest thực tế có thể dùng JSON, YAML hoặc định dạng record riêng. Cần định nghĩa rõ encoding, timezone, thứ tự field và cách serialize để dễ xác minh.

Các field hữu ích:

- Incident ID và collection ID.
- Nguồn dữ liệu, host, volume, filesystem và store ID.
- Thời điểm bắt đầu/kết thúc thu thập theo UTC.
- Người hoặc process thực hiện thu thập.
- Tool name, version, options và exit code.
- Relative path, size, timestamps và file attributes.
- Hash thuật toán mạnh, ví dụ SHA-256.
- Nơi lưu bản copy/image.
- Lý do file thiếu hoặc không thể đọc.
- Quan hệ giữa các artifact, ví dụ snapshot generation và log segment.

Manifest phải được bảo vệ như một phần của evidence. Nếu manifest có thể bị sửa cùng bản copy, hash trong manifest không tự chứng minh manifest chưa bị thay đổi. Có thể ký manifest hoặc lưu hash của manifest trong hệ thống log độc lập, kiểm soát quyền và audit.

## 12. Hash nguồn và bản sao

Hash giúp xác minh nội dung file tại thời điểm tính hash. Quy trình thông thường:

1. Tính hash artifact nguồn hoặc ảnh thu thập.
2. Copy sang evidence location.
3. Tính hash bản copy.
4. So sánh hai giá trị.
5. Ghi thuật toán, kích thước, thời điểm và công cụ.

Nếu nguồn đang thay đổi trong lúc hash, kết quả có thể không đại diện cho một phiên bản nhất quán. Tốt nhất hash ảnh snapshot hoặc nguồn đã được đóng băng. Nếu buộc phải hash live file, ghi rõ rủi ro và không xem kết quả là bằng chứng của một snapshot đồng thời.

SHA-256 phù hợp để phát hiện thay đổi nội dung trong quy trình này. Hash không chứng minh ai tạo file, thời điểm file được tạo hoặc nội dung đúng về mặt nghiệp vụ. Những điều đó cần metadata, log và chain of custody hỗ trợ.

## 13. Ví dụ Java: tính SHA-256 cho evidence copy

Ví dụ dưới đây chỉ đọc bản copy đã thu thập. Không chạy hash helper trên nguồn đang thay đổi nếu chưa xác định tác động của việc đọc metadata/access time.

    static String sha256(Path path) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 không khả dụng", e);
        }

        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

HexFormat có từ Java 17. Với Java 8 hoặc Java 11, chuyển digest bytes thành chuỗi hex bằng helper tương ứng. Hàm này đọc file theo luồng để không phải nạp toàn bộ file vào RAM.

Nếu cần hash cả thư mục, duyệt theo thứ tự path đã chuẩn hóa và tạo manifest riêng cho từng file. Không chỉ nối nội dung file với nhau mà không ghi boundary/path; hai tập file khác nhau có thể tạo cùng chuỗi byte nối nếu không mã hóa ranh giới.

## 14. Chain of custody: ai đã làm gì với chứng cứ?

Chain of custody là lịch sử kiểm soát và bàn giao artifact từ lúc thu thập đến khi kết thúc điều tra. Nó giúp xác định ai đã truy cập, sao chép, di chuyển hoặc phân tích chứng cứ.

Mỗi sự kiện nên ghi:

- Incident ID và artifact ID.
- Người hoặc service account thực hiện.
- Thời điểm UTC và nguồn đồng hồ.
- Hành động: acquire, verify, copy, mount, inspect, transfer, seal.
- Công cụ, phiên bản và tham số quan trọng.
- Hash trước/sau nếu nội dung có thể thay đổi.
- Vị trí nguồn và đích.
- Kết quả, lỗi và lý do ngoại lệ.
- Người nhận bàn giao và xác nhận.

Log thao tác nên append-only hoặc được lưu trong hệ thống audit độc lập. Nếu phải sửa một bản ghi sai, thêm một correction record; không âm thầm sửa lịch sử.

## 15. Phân quyền và lưu trữ evidence

Evidence có thể chứa dữ liệu khách hàng, thông tin xác thực hoặc dữ liệu cá nhân. Bảo toàn chứng cứ cần đi cùng kiểm soát truy cập:

- Chỉ cấp quyền đọc cho nhóm điều tra cần thiết.
- Mã hóa khi lưu và khi truyền.
- Giữ key encryption tách khỏi bản evidence.
- Ghi log truy cập và export.
- Không gửi file nhạy cảm qua kênh không được phê duyệt.
- Giới hạn thời gian lưu và có quy trình hủy được ghi nhận sau khi hết retention.
- Giữ ít nhất một bản copy tách biệt với hệ thống đang gặp sự cố.

Nếu evidence được lưu trên cùng volume bị hỏng, một lỗi filesystem hoặc thiết bị có thể làm mất cả nguồn và bản sao. Nơi lưu cần có failure domain độc lập phù hợp.

## 16. Tạo working copy và nguyên tắc phân tích

Sau khi evidence copy được xác minh:

1. Giữ một bản evidence read-only hoặc immutable.
2. Tạo working copy riêng từ evidence.
3. Ghi hash ban đầu của working copy.
4. Chạy công cụ kiểm tra trên working copy.
5. Ghi lại mọi thay đổi và output.
6. Nếu thử một chiến lược khác, tạo attempt mới từ evidence thay vì tiếp tục trên bản đã bị sửa.

Ví dụ:

    evidence/files/
    working/attempt-001/
    working/attempt-002/
    recovered/candidate-001/

Không dùng một working copy cho nhiều chiến lược recovery không liên quan. Nếu attempt đầu truncate log sai, attempt sau có thể mất dữ liệu cần thiết mà không nhận ra.

## 17. Kiểm tra cấu trúc trước khi repair

Trên working copy, kiểm tra từ ít xâm lấn đến có thay đổi:

1. Kích thước, tên và metadata file.
2. Magic bytes, format version và header.
3. Length field và ranh giới record.
4. Checksum từng record hoặc từng block.
5. Sequence/LSN và tính liên tục.
6. Commit marker, transaction ID và trạng thái prepare/commit.
7. Snapshot applied position và log tail.
8. Manifest, generation và CURRENT pointer.
9. Quan hệ tham chiếu giữa các file.
10. Invariant nghiệp vụ sau khi diễn giải dữ liệu.

Phân loại vấn đề:

- Corrupt tail: record cuối chưa hoàn chỉnh.
- Corruption ở giữa: record hỏng nhưng còn dữ liệu hợp lệ phía sau.
- Missing segment: thiếu một phần lịch sử.
- Metadata mismatch: pointer hoặc manifest trỏ sai generation.
- Checkpoint mismatch: snapshot position không khớp payload.
- Filesystem-level error: lỗi directory, allocation hoặc metadata.

Không áp dụng cùng một cách sửa cho mọi loại. Truncate tail có thể phù hợp với một record cuối chưa commit theo format, nhưng không phải cách xử lý an toàn cho corruption ở giữa log.

## 18. Phân biệt phát hiện corruption và sửa chữa corruption

Một công cụ kiểm tra có thể có hai chế độ:

- Read-only/verify: đọc và báo lỗi, không sửa.
- Repair/rebuild: thay đổi dữ liệu hoặc metadata để tạo trạng thái có thể sử dụng.

Tên lệnh có chữ check hoặc verify không tự bảo đảm chế độ read-only. Kiểm tra tài liệu của đúng phiên bản công cụ và xác minh tham số. Nếu không chắc, chạy trên working copy.

Không chạy repair filesystem trên volume gốc trước khi có image phù hợp. Một công cụ repair có thể sửa directory entry, allocation bitmap hoặc journal, làm mất trạng thái trước đó. Kết quả repair có thể hữu ích cho vận hành nhưng không thay thế evidence gốc.

## 19. Đánh giá WAL, journal và snapshot trên bản sao

Khi phân tích store, đối chiếu các thành phần:

| Artifact | Câu hỏi |
| --- | --- |
| WAL tail | Record cuối có đủ header, payload và checksum không? |
| Commit marker | Transaction nào có bằng chứng commit bền vững? |
| Applied position | Snapshot đã áp dụng đến LSN nào? |
| Snapshot checksum | Payload và metadata có toàn vẹn không? |
| CURRENT | Pointer trỏ generation nào? |
| Manifest | Các file được liệt kê có tồn tại và đúng checksum không? |
| Temp files | Có generation hoặc after-image chưa publish không? |
| Backup chain | Full và incremental có đúng thứ tự/phụ thuộc không? |

Không chỉ dựa vào timestamp để quyết định file nào mới hơn. Đồng hồ có thể lệch, metadata có thể được copy hoặc thay đổi, và một file được ghi sau chưa chắc đã được commit.

Dùng transaction ID, LSN, generation, checksum và commit protocol làm bằng chứng logic. Timestamp là dữ kiện bổ sung, không phải thứ tự commit tuyệt đối.

## 20. Ghi nhận quyết định recovery

Trước khi chạy một thao tác thay đổi working copy, ghi recovery plan:

- Mục tiêu: salvage, replay, rollback, rebuild hoặc restore.
- Input artifact IDs và hashes.
- Snapshot/generation được chọn.
- Log range dự kiến replay.
- Record hoặc segment bị bỏ qua và lý do.
- Thứ tự thao tác.
- Công cụ và phiên bản.
- Tiêu chí thành công.
- Cách rollback attempt nếu thất bại.

Ví dụ:

    attemptId: attempt-002
    sourceEvidence: evidence-01
    baseSnapshot: snapshot-0042
    appliedThroughLsn: 8120
    replayFromLsn: 8121
    expectedLogTail: 8175
    operation: replay-validated-wal
    output: recovered/candidate-002

Nếu phát hiện LSN 8134 bị hỏng, không tự ý ghi replayFromLsn = 8135 rồi tiếp tục. Phải xác định record đó có thể tái tạo từ nguồn khác, có transaction phụ thuộc hay không, và trạng thái nghiệp vụ sau khi bỏ qua có còn hợp lệ không.

## 21. So sánh recovered output với bằng chứng gốc

Sau recovery, tạo manifest cho output:

- Hash tất cả file output.
- Ghi generation và checkpoint mới.
- Ghi log range đã replay.
- Ghi record bị loại bỏ hoặc salvage.
- Ghi invariant đã kiểm tra và kết quả.
- Ghi những dữ liệu không thể khôi phục.

So sánh:

- Số record trước/sau.
- LSN đầu/cuối và các khoảng sequence.
- Tổng số transaction commit/abort.
- Checksum hoặc digest chuẩn hóa.
- Tổng số dư, số lượng hoặc invariant nghiệp vụ.
- Quan hệ tham chiếu giữa các file.

Một output có thể vượt qua checksum nhưng vẫn sai logic. Ngược lại, một số metadata hoặc timestamp thay đổi do quá trình recovery có thể là dự kiến. Báo cáo cần phân biệt byte-level difference với semantic difference.

## 22. Khi nào được đưa dữ liệu đã phục hồi trở lại hoạt động?

Không publish recovered output chỉ vì công cụ recovery kết thúc với exit code 0.

Điều kiện tối thiểu nên gồm:

1. Output có manifest và hash.
2. Format version và schema hợp lệ.
3. Tất cả file thuộc transaction unit đều có mặt.
4. Checksum và record framing hợp lệ.
5. Log range và checkpoint nhất quán.
6. Invariant nghiệp vụ quan trọng đã được kiểm tra.
7. Các record bị mất hoặc salvage đã được báo cáo.
8. Có backup hoặc đường rollback trước khi cutover.
9. Writer cũ đã bị ngăn ghi vào store cũ hoặc store mới ngoài giao thức.
10. Có kế hoạch giám sát và dừng nếu phát hiện sai lệch sau cutover.

Nếu có dữ liệu không thể phục hồi, cần có quyết định nghiệp vụ về mức mất dữ liệu chấp nhận được. Không tự che giấu phần thiếu bằng cách tạo giá trị mặc định mà không ghi nhận.

## 23. Cutover và giữ lại bản gốc

Khi recovered output được phê duyệt:

- Giữ evidence gốc bất biến theo retention.
- Tạo backup của trạng thái trước cutover.
- Đặt recovered output vào một generation mới.
- Validate manifest và checksum lần cuối.
- Publish qua một commit point đã thiết kế.
- Chỉ mở writer sau khi xác minh pointer và lock protocol.
- Theo dõi lỗi đọc/ghi, checksum và invariant trong giai đoạn đầu.

Không xóa source hoặc working attempts ngay sau cutover. Chúng có thể cần để điều tra sai lệch phát hiện muộn hoặc chứng minh output được tạo từ những artifact nào.

## 24. Kiểm thử quy trình bảo toàn chứng cứ

Kiểm thử cần xác nhận cả tính toàn vẹn lẫn khả năng tái lập:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Live copy khi writer vẫn chạy | Đánh dấu không nhất quán hoặc dùng snapshot/quiesce |
| Copy từ snapshot đã đóng băng | Hash nguồn snapshot và evidence copy khớp |
| Thiếu WAL segment | Manifest ghi rõ thiếu; recovery không giả vờ đầy đủ |
| File temp chưa publish | Evidence giữ lại; reader production không coi là committed |
| Hash copy sai | Từ chối working copy |
| Working attempt bị sửa | Hash evidence gốc vẫn giữ nguyên |
| Repair tool crash | Evidence gốc không đổi; tạo attempt mới |
| Hai người cùng phân tích | Mỗi attempt và thao tác có owner/audit riêng |
| Restore output | Manifest và invariant được kiểm tra trước cutover |
| Evidence bị truy cập trái phép | Audit/access control phát hiện hoặc ngăn chặn |

### 24.1. Fault injection trước và sau mỗi ranh giới

Tạo bộ dữ liệu thử có:

- Snapshot với applied position đã biết.
- WAL có record commit và record chưa commit.
- Manifest trỏ đến nhiều file.
- CURRENT trỏ generation cũ.
- Một temp file hoàn chỉnh nhưng chưa publish.
- Một file bị cắt hoặc checksum sai.

Mô phỏng crash, sau đó chạy quy trình acquisition. Xác minh evidence giữ nguyên đúng các artifact và recovery chỉ chạy trên working copy. Lặp lại với lỗi trong lúc copy, lỗi thiết bị và lỗi permission.

## 25. Những thao tác dễ phá hủy chứng cứ

Trước khi có evidence copy đã xác minh, tránh các thao tác sau trên nguồn:

- Xóa file tạm, file backup hoặc log segment cũ.
- Truncate WAL hoặc log.
- Chạy repair/rebuild/compact tại chỗ.
- Restore backup ghi đè store hiện hành.
- Đổi tên hoặc di chuyển file để “dọn thư mục”.
- Xóa lock file hoặc PID marker.
- Chạy công cụ sửa filesystem.
- Thay quyền, owner hoặc ACL khi chưa ghi nhận.
- Đồng bộ thư mục qua dịch vụ cloud hoặc công cụ tự động có thể ghi đè/conflict-resolve.
- Khởi động lại writer mà chưa hiểu recovery startup sẽ tự thay đổi những gì.

Nếu một thao tác containment buộc phải thay đổi nguồn, ghi lại chính xác lệnh, người thực hiện, thời điểm và lý do. Bảo toàn chứng cứ là quy trình có kiểm soát, không phải yêu cầu bất khả thi rằng nguồn không bao giờ được chạm tới trong mọi tình huống.

## 26. Checklist bảo toàn chứng cứ

- [ ] Tạo incident ID và ghi thời điểm phát hiện theo UTC.
- [ ] Ghi host, store ID, volume, filesystem và cấu hình mount.
- [ ] Xác định writer và reader còn hoạt động.
- [ ] Chặn write mới và ghi lại cách containment.
- [ ] Thu thập volatile state nếu cần và an toàn.
- [ ] Chụp snapshot hoặc image trước khi repair.
- [ ] Thu thập data, WAL, journal, snapshot, manifest, CURRENT, temp và lock files.
- [ ] Ghi metadata, quyền, timestamps và cấu trúc thư mục.
- [ ] Tạo evidence manifest và SHA-256 cho artifact.
- [ ] So sánh hash sau khi copy.
- [ ] Giữ evidence bất biến, tách khỏi working copy.
- [ ] Ghi chain of custody và audit access.
- [ ] Tạo recovery attempt mới từ evidence.
- [ ] Chỉ chạy repair/replay trên working copy.
- [ ] Ghi record/segment bị bỏ qua và lý do.
- [ ] Xác minh output bằng checksum, sequence và invariant nghiệp vụ.
- [ ] Giữ source và evidence theo retention sau cutover.

Bảo toàn bằng chứng hỏng dữ liệu giúp recovery có thể được giải thích, kiểm tra lại và thử nhiều lần mà không phá hủy trạng thái ban đầu. Khi writer được cô lập có kiểm soát, toàn bộ artifact liên quan được thu thập, bản sao được xác minh bằng hash và mọi thao tác sửa chữa diễn ra trên working copy riêng, ứng dụng có cơ sở vững chắc hơn để khôi phục dữ liệu mà vẫn giữ được dấu vết của sự cố.
