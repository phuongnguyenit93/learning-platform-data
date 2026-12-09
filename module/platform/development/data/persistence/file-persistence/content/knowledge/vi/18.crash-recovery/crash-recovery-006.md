# Xử lý tệp tạm, tệp mồ côi và thế hệ chưa được công bố

Khi ứng dụng ghi dữ liệu theo quy trình an toàn, nó thường tạo tệp tạm, ghi nội dung, xác minh checksum, force dữ liệu rồi mới đổi tên hoặc cập nhật manifest để công bố phiên bản mới. Nếu tiến trình dừng giữa các bước, thư mục có thể còn tệp tạm, tệp dữ liệu đã hoàn chỉnh nhưng chưa được tham chiếu, hoặc cả một generation mới chưa được công bố. Những tệp này không tự động là rác và cũng không tự động là dữ liệu đã commit.

Recovery phải xác định trạng thái giao dịch dựa trên journal, commit marker, manifest generation và các quy tắc đã định nghĩa trước. Nó cần phân biệt tệp đang được writer sử dụng, dữ liệu đã chuẩn bị nhưng chưa commit, dữ liệu đã commit nhưng chưa cập nhật projection, và tệp thật sự không còn dependency. Nếu chỉ xóa mọi tệp có hậu tố .tmp hoặc tự động nhận mọi tệp hoàn chỉnh làm dữ liệu chính, ứng dụng có thể xóa nhầm dữ liệu đang ghi hoặc công bố một thế hệ chưa từng commit.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, chủ đề này kết hợp Path, Files, FileChannel, atomic move, khóa liên tiến trình, checksum, manifest, snapshot và recovery. Mục tiêu là xây dựng quy trình quét, phân loại, roll-forward/rollback và dọn dẹp có thể chạy lặp lại an toàn sau nhiều lần crash.

## 1. Vì sao còn tệp sau crash?

Một quy trình thay thế tệp thường gồm:

~~~text
1. Tạo state.dat.tmp-<transaction-id>
2. Ghi toàn bộ nội dung mới
3. Kiểm tra length và checksum
4. FileChannel.force(...)
5. Move tệp tạm thành generation mới
6. Cập nhật manifest hoặc current pointer
7. Directory sync theo durability policy
8. Xác nhận caller
~~~

Crash có thể xảy ra sau bất kỳ bước nào. Ví dụ:

- Tệp tạm chỉ chứa một phần payload.
- Tệp tạm hoàn chỉnh và đã force nhưng chưa được công bố.
- Generation mới đã được tạo nhưng manifest vẫn trỏ generation cũ.
- Manifest đã đổi nhưng directory sync chưa hoàn tất.
- Manifest đã commit, nhưng tiến trình chưa kịp xóa tệp tạm hoặc generation cũ.

Mỗi trường hợp cần cách xử lý khác nhau. Recovery không thể chỉ nhìn tên tệp hoặc thời gian sửa đổi để quyết định.

## 2. Phân biệt các loại artifact

| Artifact | Ý nghĩa | Cách xử lý ban đầu |
|---|---|---|
| Active temp | Tệp tạm đang được writer tạo | Không đọc/xóa như orphan; xác minh owner/lease |
| Incomplete temp | Tệp tạm thiếu byte hoặc checksum sai | Cách ly hoặc xóa sau khi xác nhận không còn writer |
| Prepared temp | Nội dung hoàn chỉnh, đã xác minh nhưng chưa commit | Chờ commit authority quyết định publish hay rollback |
| Orphan data file | Tệp dữ liệu không được manifest/index/journal tham chiếu | Kiểm tra dependency, backup và transaction trước khi dọn |
| Unpublished generation | Generation mới đã tạo nhưng chưa được current manifest công bố | Roll-forward chỉ khi journal/commit record cho phép |
| Retired generation | Generation cũ đã bị thay thế nhưng reader/backup có thể còn dùng | Giữ đến khi hết mọi dependency |
| Stale manifest temp | Tệp manifest tạm từ lần publish trước | Đối chiếu generation và commit marker |
| Quarantine file | Artifact bị nghi hỏng hoặc không xác định | Giữ riêng để điều tra/recovery |

Orphan chỉ mô tả việc một artifact không được tham chiếu từ cấu trúc hiện hành. Nó không chứng minh artifact có thể xóa: backup, reader cũ hoặc journal chưa checkpoint vẫn có thể phụ thuộc vào nó.

## 3. Định danh giao dịch và quy ước tên tệp

Tên tệp tạm nên có transaction ID hoặc nonce duy nhất:

~~~text
store/
  data/
    state-000041.dat
    state-000042.dat
  tmp/
    state.tmp-tx-8f21c4
  manifest/
    current.json
    current.tmp-tx-8f21c4
  journal/
    transactions.log
~~~

Một transaction ID giúp recovery liên kết temp, generation, journal record và commit marker. Không tái sử dụng ID sau rollback; nếu dùng lại tên, một artifact cũ có thể bị nhầm là kết quả của transaction mới.

Tên tệp không phải nguồn sự thật. Một tệp có tên state-000042.dat chưa chắc đã được commit; một tệp .tmp cũng có thể chứa dữ liệu hoàn chỉnh. Metadata trong header và journal mới quyết định vai trò của nó.

Quy ước tên cần:

- Dùng ID an toàn, không lấy trực tiếp chuỗi tùy ý do người dùng cung cấp.
- Có giới hạn độ dài và ký tự để tránh path traversal.
- Có generation/transaction ID để phân biệt các lần tạo.
- Không ghi đè temp của transaction khác.
- Đặt temp cùng filesystem với đích nếu cần atomic move.
- Ghi transaction ID vào header hoặc metadata để kiểm tra chéo tên file.

## 4. Commit authority: nguồn nào quyết định dữ liệu đã công bố?

Trước khi viết recovery, phải xác định một nguồn sự thật cho trạng thái commit. Các lựa chọn thường gặp:

- **Journal:** record commit được force là bằng chứng transaction đã commit.
- **Commit marker:** một marker bất biến chứa transaction ID, generation và checksum được tạo theo thứ tự đã quy định.
- **Manifest/current pointer:** manifest generation đã commit xác định tập dữ liệu đang hoạt động.
- **Transaction catalog:** catalog lưu state machine và generation đã công bố.

Không nên có nhiều nguồn cùng được xem là thẩm quyền độc lập mà không quy định thứ tự ưu tiên. Ví dụ, nếu journal là commit authority thì manifest có thể được dựng lại từ journal; nếu manifest là commit authority thì temp generation chưa được manifest tham chiếu chưa được coi là đã publish.

Một quy tắc mẫu:

1. Tệp generation mới được ghi và force.
2. Journal ghi PREPARED kèm checksum và generation.
3. Journal ghi COMMIT và force.
4. Manifest được cập nhật để trỏ generation mới.
5. Directory sync hoàn tất theo policy.

Trong mô hình này, journal COMMIT là quyết định logic. Nếu crash sau COMMIT nhưng trước manifest update, recovery roll-forward manifest. Nếu crash trước COMMIT, generation mới chưa được công bố và có thể rollback sau khi xác minh không còn owner.

Một hệ thống khác có thể chọn manifest làm commit authority. Khi đó recovery phải tuân theo quy tắc của hệ thống đó; không được áp dụng máy móc thứ tự ví dụ này.

## 5. State machine cho transaction

Một transaction publish generation có thể có các trạng thái:

~~~text
CREATED
   |
   v
WRITING
   |
   v
PREPARED
   |
   v
COMMITTED
   |
   v
PUBLISHED
   |
   v
ACKNOWLEDGED
~~~

- **CREATED:** transaction ID đã được cấp.
- **WRITING:** writer đang tạo tệp tạm.
- **PREPARED:** tệp đã ghi đủ, checksum hợp lệ và đạt bước force được yêu cầu.
- **COMMITTED:** commit authority xác nhận transaction đã commit.
- **PUBLISHED:** current manifest/pointer đã tham chiếu generation mới.
- **ACKNOWLEDGED:** caller đã được thông báo thành công.

Crash ở mỗi trạng thái tạo ra hành động recovery khác nhau. Đặc biệt, PREPARED không đồng nghĩa COMMITTED, còn COMMITTED có thể chưa đồng nghĩa PUBLISHED nếu manifest là projection cần được roll-forward.

Không ghi trạng thái ACKNOWLEDGED trước khi durability policy đã đạt. Caller nhận IOException cũng không chứng minh transaction chưa commit; lỗi có thể xảy ra sau commit nhưng trước khi response được gửi.

## 6. Phân loại temp theo metadata, không chỉ theo phần mở rộng

Recovery nên đọc header hoặc transaction metadata của temp:

- Magic number và format version.
- Transaction ID.
- Generation dự kiến.
- Kích thước payload.
- Checksum.
- Trạng thái hoặc loại artifact.
- Sequence/checkpoint liên quan.

Sau đó đối chiếu journal/manifest để phân loại. Một temp có checksum đúng chỉ chứng minh byte khớp checksum; nó không chứng minh transaction đã commit.

Nếu header không đọc được hoặc format version không hỗ trợ, không tự động xóa. Chuyển artifact sang quarantine hoặc báo lỗi để người vận hành quyết định. Trường hợp cần khôi phục dữ liệu, giữ lại bằng chứng thường tốt hơn dọn sạch quá sớm.

## 7. Không xóa temp đang được writer sử dụng

Một tiến trình khác có thể đang tạo temp khi recovery bắt đầu. Nếu recovery xóa tệp chỉ vì nó cũ hơn một ngưỡng thời gian, writer có thể vẫn đang ghi hoặc đang bị pause.

Trước khi xử lý temp, recovery cần:

1. Lấy recovery/coordination lock dùng chung với writer.
2. Xác minh writer owner hoặc transaction lease không còn hoạt động.
3. Kiểm tra transaction ID và generation.
4. Đối chiếu journal để xác định trạng thái.
5. Chỉ sau đó mới chuyển temp sang rollback, roll-forward hoặc quarantine.

Với nhiều JVM, dùng khóa trong JVM kết hợp FileLock trên lock file ổn định. Mọi writer và recovery process phải tuân theo cùng giao thức. OverlappingFileLockException trong cùng JVM phải được xử lý như xung đột khóa, không phải bằng chứng transaction stale.

Nếu recovery không lấy được khóa hoặc filesystem không xác định được owner, trì hoãn thao tác phá hủy. Timestamp có thể hỗ trợ chẩn đoán nhưng không thay thế lease, lock hay commit record.

## 8. Ma trận crash cho ghi temp và publish

Giả sử journal là commit authority:

| Điểm crash | Artifact còn lại | Quyết định recovery |
|---|---|---|
| Sau CREATE_NEW, trước ghi payload | Temp rỗng hoặc header dở | Xác nhận owner chết, rollback temp |
| Giữa lúc ghi payload | Temp không đủ length/checksum | Cách ly hoặc xóa theo policy sau khi không còn writer |
| Sau ghi xong, trước force | Temp có vẻ hoàn chỉnh nhưng durability chưa xác nhận | Chưa commit; kiểm tra journal, thường rollback nếu không có COMMIT |
| Sau force, trước PREPARED | Temp có thể hợp lệ nhưng journal chưa ghi trạng thái | Đối chiếu transaction; không tự publish |
| Sau PREPARED, trước COMMIT | Temp hợp lệ, transaction chưa commit | Rollback hoặc giữ để retry theo policy; không publish tự động |
| Sau COMMIT, trước manifest update | Generation mới đã commit nhưng chưa được current pointer công bố | Roll-forward manifest |
| Sau manifest update, trước directory sync | Namespace durability chưa xác nhận | Kiểm tra manifest/journal rồi hoàn tất sync hoặc phục hồi |
| Sau directory sync, trước ACK | Dữ liệu đã publish, caller có thể chưa nhận response | Trả trạng thái committed khi retry bằng transaction/idempotency ID |
| Sau ACK, trước cleanup temp cũ | Dữ liệu mới hoạt động, artifact cũ còn | Giữ nếu có dependency; nếu không, dọn theo GC |

Ma trận phải khớp chính xác với commit authority và thứ tự write/force/publish của implementation. Không lấy bảng này làm chuẩn chung cho mọi store nếu protocol thực tế khác.

## 9. Roll-forward và rollback

Recovery thường có hai hướng:

**Roll-forward:** hoàn tất một transaction đã commit. Ví dụ journal đã ghi COMMIT nhưng manifest chưa trỏ generation mới; recovery xác minh generation đích rồi cập nhật manifest.

**Rollback:** loại bỏ hoặc đánh dấu không hoạt động một transaction chưa commit. Ví dụ temp được tạo nhưng journal không có PREPARED/COMMIT và writer đã chết; recovery có thể chuyển temp sang quarantine hoặc xóa theo policy.

Không chọn hướng chỉ dựa trên việc file có tồn tại hay không. Hãy dựa vào commit authority:

~~~text
Journal says COMMIT
    |
    +-- generation valid --> roll-forward publication
    |
    +-- generation missing/corrupt --> stop and report corruption

Journal has no COMMIT
    |
    +-- active owner/lease --> leave untouched
    |
    +-- no owner, incomplete temp --> rollback/quarantine
    |
    +-- no owner, prepared temp --> follow explicit abort/retry policy
~~~

Nếu journal nói đã commit nhưng generation bị thiếu hoặc checksum sai, không âm thầm quay lại generation cũ như thể chưa có commit. Đây có thể là mất dữ liệu sau commit; cần dừng hoặc dùng repair/backup theo chính sách.

## 10. Thế hệ chưa được công bố

Nhiều store dùng generation bất biến:

~~~text
store/
  generations/
    gen-000041/
    gen-000042/
  CURRENT
~~~

Generation mới được xây dựng trong thư mục riêng. Khi đã hoàn tất, ứng dụng công bố bằng cách thay CURRENT hoặc manifest. Một thư mục generation tồn tại không có nghĩa nó đã active.

Recovery cần phân biệt:

- Generation đang được CURRENT tham chiếu.
- Generation đã commit trong journal nhưng CURRENT chưa cập nhật.
- Generation đang được writer xây dựng.
- Generation hoàn chỉnh nhưng chưa commit.
- Generation cũ đã retire nhưng reader/backup còn phụ thuộc.
- Generation mồ côi không có commit record hoặc dependency.

Nếu commit authority là journal, recovery có thể roll-forward CURRENT cho generation đã commit. Nếu generation chưa commit, không tự chọn nó chỉ vì generation number lớn hơn.

## 11. Cập nhật current pointer an toàn

Một current pointer có thể là tệp nhỏ chứa generation ID và checksum:

~~~text
CURRENT:
generation=42
manifestChecksum=...
~~~

Quy trình publish thường gồm:

1. Ghi manifest của generation 42 vào tệp tạm trong cùng thư mục.
2. Force tệp manifest tạm.
3. Ghi commit record theo protocol.
4. Move tệp manifest tạm thành manifest generation bất biến hoặc thay current pointer.
5. Directory sync theo durability policy.

Nếu dùng ATOMIC_MOVE, phải xử lý AtomicMoveNotSupportedException theo durability contract. Không âm thầm fallback sang copy/delete nếu tính nguyên tử là yêu cầu bắt buộc. Với generation bất biến, có thể publish bằng một pointer nhỏ thay vì thay thế nhiều tệp dữ liệu.

## 12. Tệp mồ côi: khi nào được xóa?

Một file không được manifest hiện tại tham chiếu có thể là:

- Tệp tạm của transaction chưa commit.
- Generation đã commit nhưng manifest projection chưa cập nhật.
- Segment cũ đang được reader sử dụng.
- Tệp thuộc backup hoặc snapshot generation còn hiệu lực.
- Artifact do compaction tạo ra nhưng chưa hoàn tất.
- File bị bỏ lại sau một lần rollback.

Trước khi xóa orphan, kiểm tra:

1. Không còn writer/transaction owner.
2. Không có commit record hoặc manifest generation hợp lệ tham chiếu.
3. Không có reader lease hoặc backup pin.
4. Không có journal/recovery dependency.
5. Tệp không phải nguồn duy nhất để repair.
6. Chính sách retention cho phép xóa.
7. Quyết định dọn dẹp có thể được ghi nhận và chạy lại idempotent.

Nếu không xác định được một dependency, coi file là chưa an toàn để xóa.

## 13. Quarantine thay vì xóa ngay

Với artifact không rõ trạng thái, có thể chuyển vào thư mục quarantine:

~~~text
store/
  quarantine/
    tx-8f21c4.state.tmp
    gen-000043/
~~~

Quarantine giúp tách artifact khỏi luồng lookup thông thường nhưng vẫn giữ dữ liệu để điều tra hoặc repair. Việc move vào quarantine cũng là một thay đổi namespace và phải tuân theo khóa, journal và durability policy.

Không di chuyển một temp đang mở bởi writer. Trước khi quarantine, xác minh transaction owner đã dừng. Nếu rename không atomic trên filesystem mục tiêu hoặc cross-filesystem, không dùng move như thể nó là thao tác tức thời.

Metadata quarantine nên ghi lý do, transaction ID, thời điểm phát hiện, checksum nếu đọc được và generation liên quan. Không ghi payload nhạy cảm vào log.

## 14. Ví dụ quét thư mục temp bằng Java NIO

Ví dụ sau chỉ liệt kê candidate temp trong một thư mục được chỉ định. Nó không xóa hoặc công bố file. Ví dụ dùng List.copyOf nên yêu cầu Java 10 trở lên:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

static List<Path> findTempCandidates(Path tempDirectory) throws IOException {
    if (tempDirectory == null || !tempDirectory.isAbsolute()) {
        throw new IllegalArgumentException("tempDirectory phải tuyệt đối");
    }
    if (!Files.isDirectory(tempDirectory, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Thư mục temp không hợp lệ: " + tempDirectory);
    }

    List<Path> candidates = new ArrayList<>();
    try (DirectoryStream<Path> stream =
                 Files.newDirectoryStream(tempDirectory, "*.tmp-*")) {
        for (Path candidate : stream) {
            if (Files.isRegularFile(candidate, LinkOption.NOFOLLOW_LINKS)) {
                candidates.add(candidate);
            }
        }
    }
    return List.copyOf(candidates);
}
~~~

Hàm này lọc regular file và không theo symbolic link. Nó chỉ tạo danh sách để bước recovery phân loại tiếp; không được suy ra candidate nào là stale từ tên hoặc tuổi file. Nếu thư mục chứa số lượng rất lớn, xử lý theo batch để giới hạn bộ nhớ.

## 15. Xác minh candidate trước khi xử lý

Với mỗi candidate:

1. Đọc BasicFileAttributes bằng NOFOLLOW_LINKS.
2. Xác nhận loại file và giới hạn kích thước trước khi cấp phát bộ nhớ.
3. Đọc header theo định dạng đã biết.
4. Kiểm tra magic, version, transaction ID và generation.
5. Kiểm tra length và checksum.
6. Đối chiếu journal/manifest/commit marker.
7. Kiểm tra writer lease, reader lease và backup dependency.
8. Chọn roll-forward, rollback, quarantine hoặc defer.

Không dùng Files.exists() làm bằng chứng duy nhất. Phương thức này có thể trả false khi trạng thái không xác định do quyền hoặc lỗi I/O. Khi thao tác cụ thể, xử lý NoSuchFileException và các lỗi I/O tương ứng.

Nếu metadata không hợp lệ, không dùng length lấy từ file để cấp phát không giới hạn. Đặt giới hạn tối đa cho header, payload và tổng frame; kiểm tra overflow khi tính kích thước.

## 16. Idempotency: recovery phải chạy lặp lại được

Recovery có thể crash giữa chính quá trình recovery. Ví dụ nó đã ghi trạng thái ROLLBACK_STARTED nhưng chưa xóa temp, hoặc đã cập nhật CURRENT nhưng chưa ghi PUBLISHED.

Một recovery protocol tốt phải cho phép chạy lại:

- Roll-forward một generation đã commit nhiều lần vẫn dẫn đến cùng CURRENT.
- Rollback temp đã xóa không làm lỗi transaction khác.
- Quarantine không di chuyển cùng một artifact sang nhiều tên khác nhau ở mỗi lần chạy.
- Cleanup orphan chỉ xóa đúng transaction/generation đã được xác nhận.
- Commit marker và manifest generation không bị tái sử dụng.
- Recovery log có transaction ID và sequence để nhận biết bước đã hoàn tất.

Các thao tác nên có kết quả rõ như ALREADY_PUBLISHED, ALREADY_QUARANTINED, ALREADY_DELETED hoặc RETRY_REQUIRED, thay vì coi mọi trường hợp không tồn tại là lỗi nghiêm trọng.

## 17. Thứ tự recovery khi khởi động

Một startup recovery có thể theo thứ tự:

1. Lấy exclusive recovery lock; bảo đảm không có writer khác đang thay đổi store.
2. Đọc và xác minh current manifest/commit authority.
3. Đọc journal và xác định transaction đã commit đến sequence nào.
4. Xác minh generation hiện hành và các dependency cần thiết.
5. Roll-forward các transaction đã commit nhưng projection chưa cập nhật.
6. Đánh dấu hoặc quarantine transaction chưa commit đã hết owner.
7. Xác minh index/snapshot tham chiếu đúng generation.
8. Lập danh sách orphan candidate.
9. Chỉ dọn artifact đủ điều kiện; giữ lại những artifact chưa rõ.
10. Force/công bố metadata recovery theo durability policy.
11. Nhả recovery lock và cho phép writer hoạt động.

Không cho writer bắt đầu trước khi recovery hoàn tất nếu writer có thể tái sử dụng tên file, generation hoặc offset đang được recovery kiểm tra.

## 18. Recovery lock và phối hợp nhiều process

Nếu hai process cùng chạy startup recovery, chúng có thể đồng thời xóa temp hoặc thay manifest. Dùng một lock file riêng và ổn định:

~~~text
store/
  locks/
    recovery.lock
  journal/
  tmp/
  generations/
~~~

Trong cùng JVM, dùng một ReentrantLock dùng chung; giữa các process, dùng FileLock trên recovery.lock nếu filesystem hỗ trợ. Không xóa lock file sau khi release. Nếu tryLock() trả null, process khác đang recovery; chờ hoặc báo store đang bận theo policy.

FileLock không thay thế durability. Recovery vẫn phải force các file được cập nhật và đồng bộ directory entry theo yêu cầu. Với NFS/SMB hoặc volume container, kiểm thử semantics lock và rename trên môi trường triển khai.

## 19. Không dùng mtime làm quyết định duy nhất

Một số hệ thống dùng quy tắc “xóa temp cũ hơn 24 giờ”. Quy tắc này có thể hữu ích để tạo danh sách kiểm tra, nhưng không đủ để xóa tự động:

- Writer có thể bị pause lâu hơn ngưỡng.
- Đồng hồ có thể thay đổi.
- File có thể được copy/restore làm thay đổi timestamp.
- Backup hoặc công cụ repair có thể giữ file lâu.
- Một transaction đã commit nhưng chưa được projection có thể trông cũ.

Dùng mtime như tín hiệu để ưu tiên kiểm tra, không phải commit authority. Kết hợp transaction lease, lock, journal, generation và dependency catalog.

## 20. Crash matrix cho generation chưa công bố

| Trạng thái generation | Current pointer | Commit authority | Hành động |
|---|---|---|---|
| Đang ghi | Trỏ generation cũ | Chưa commit | Đợi owner; nếu owner chết thì rollback/quarantine |
| Hoàn chỉnh, checksum đúng | Trỏ generation cũ | Chưa commit | Không tự publish; theo abort/retry policy |
| Đã commit | Trỏ generation cũ | Commit mới | Roll-forward pointer sau khi xác minh generation |
| Đã commit và publish | Trỏ generation mới | Commit mới | Giữ generation mới; dọn artifact cũ khi hết dependency |
| Generation mới hỏng | Trỏ generation cũ hoặc mới | Commit mới | Dừng và báo corruption; dùng repair/backup, không tự chọn generation cũ |
| Generation cũ đã retire | Trỏ generation mới | Commit mới | Chờ reader/backup dependency trước GC |

Một generation number lớn hơn không có nghĩa nó mới hơn theo nghĩa đã commit. Hãy kiểm tra journal/manifest sequence và checksum.

## 21. Xử lý manifest tạm và manifest hỏng

Manifest thường là metadata quan trọng nhất để tìm generation. Một manifest temp có thể được ghi dở hoặc hoàn chỉnh nhưng chưa được công bố.

- Nếu manifest hiện hành hợp lệ và manifest temp không có commit record, giữ hoặc dọn temp theo policy; không thay thế current manifest.
- Nếu journal xác nhận generation mới đã commit nhưng manifest hiện hành vẫn cũ, dựng manifest mới từ journal và generation đã xác minh.
- Nếu manifest hiện hành hỏng nhưng journal và generation đủ để dựng lại, rebuild theo commit authority.
- Nếu cả manifest và journal đều không đủ căn cứ, dừng recovery và yêu cầu repair/backup.

Không chọn manifest có số generation cao nhất trong thư mục nếu không xác minh commit authority. Nó có thể là tệp thử nghiệm, temp hoặc artifact chưa publish.

## 22. Các giới hạn của atomic move và directory sync

Files.move(..., ATOMIC_MOVE) yêu cầu provider thực hiện move nguyên tử nếu hỗ trợ. Nếu source và target ở khác filesystem, atomic move thường không khả dụng. Temp nên nằm cùng thư mục hoặc cùng filesystem với đích khi cần atomic replace.

Nếu provider ném AtomicMoveNotSupportedException, ứng dụng phải theo durability contract đã định:

- Nếu atomic publication là bắt buộc, dừng và báo lỗi.
- Nếu cho phép fallback, phải có protocol copy/verify/commit riêng và recovery tương ứng.
- Không giả vờ rằng copy rồi delete có cùng tính nguyên tử với rename.

FileChannel.force(true) đồng bộ nội dung và metadata của file theo hợp đồng API, nhưng không tự force entry của thư mục sau create, rename hoặc delete. Java SE không cung cấp API directory force khả chuyển trên mọi nền tảng. Cần native/platform-specific implementation hoặc công bố giới hạn durability.

## 23. Ví dụ phân loại quyết định recovery

Một kết quả phân loại nên thể hiện rõ hành động:

~~~java
enum RecoveryAction {
    DEFER_ACTIVE,
    DEFER_POLICY,
    ROLL_FORWARD,
    ROLLBACK,
    QUARANTINE,
    NO_ACTION,
    STOP_AND_REPORT
}

enum CommitState {
    UNKNOWN,
    PREPARED,
    COMMITTED,
    PUBLISHED
}

static RecoveryAction decide(
        boolean ownerActive,
        boolean artifactValid,
        CommitState commitState,
        boolean referencedByCurrentManifest,
        boolean preparedAbortAuthorized) {

    if (ownerActive) {
        return RecoveryAction.DEFER_ACTIVE;
    }
    if (commitState == CommitState.UNKNOWN) {
        return RecoveryAction.STOP_AND_REPORT;
    }
    if (commitState == CommitState.COMMITTED) {
        if (!artifactValid) {
            return RecoveryAction.STOP_AND_REPORT;
        }
        return referencedByCurrentManifest
                ? RecoveryAction.NO_ACTION
                : RecoveryAction.ROLL_FORWARD;
    }
    if (commitState == CommitState.PUBLISHED) {
        return referencedByCurrentManifest
                ? RecoveryAction.NO_ACTION
                : RecoveryAction.STOP_AND_REPORT;
    }
    if (!artifactValid) {
        return RecoveryAction.QUARANTINE;
    }
    if (commitState == CommitState.PREPARED) {
        return preparedAbortAuthorized
                ? RecoveryAction.ROLLBACK
                : RecoveryAction.DEFER_POLICY;
    }
    return RecoveryAction.STOP_AND_REPORT;
}
~~~

Đây chỉ là ví dụ về cách biểu diễn kết quả; implementation thật phải kiểm tra thêm transaction ID, generation, backup/reader dependency, journal sequence và commit authority. UNKNOWN phải dừng và báo lỗi nếu journal không đọc được hoặc có lỗi I/O; không được coi nó là transaction chưa commit. PREPARED chỉ được rollback khi transaction protocol hoặc operator policy cho phép abort; nếu chưa có quyết định, giữ nguyên và defer.

## 24. Kiểm thử recovery

Các test nên bao gồm:

1. Crash sau tạo temp nhưng trước ghi header.
2. Crash giữa payload và checksum.
3. Crash sau ghi xong nhưng trước force.
4. Crash sau force nhưng trước PREPARED.
5. Crash sau PREPARED nhưng trước COMMIT.
6. Crash sau COMMIT nhưng trước manifest publication.
7. Crash sau manifest move nhưng trước directory sync.
8. Crash sau publish nhưng trước ACK.
9. Writer đang giữ temp trong khi recovery khởi động; recovery phải chờ hoặc defer.
10. Hai process cùng khởi chạy recovery; chỉ một process được thực hiện.
11. Generation hoàn chỉnh nhưng chưa commit không được tự động publish.
12. Generation đã commit nhưng pointer cũ được roll-forward.
13. Manifest temp có checksum sai được quarantine.
14. Orphan còn backup pin hoặc reader lease thì không bị xóa.
15. Recovery crash giữa rollback/cleanup rồi chạy lại vẫn cho kết quả đúng.
16. AtomicMoveNotSupportedException, force failure và directory sync failure được xử lý theo policy.
17. Tệp symlink hoặc path không nằm trong storage root bị từ chối.
18. Journal/manifest không đọc được thì recovery dừng an toàn.

Test crash có thể đặt hook tại từng ranh giới để dừng process rồi khởi động lại. Kill process không mô phỏng đầy đủ mất điện; kiểm thử power-loss cần filesystem và thiết bị lưu trữ mục tiêu.

## 25. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Xóa mọi file .tmp khi startup | Xóa nhầm temp của writer đang chạy | Recovery lock, owner lease và transaction ID |
| Publish temp chỉ vì checksum đúng | Công bố transaction chưa commit | Đối chiếu commit authority |
| Chọn generation có số lớn nhất | Chọn nhầm generation chưa commit | Kiểm tra journal/manifest sequence |
| Xem file không được manifest trỏ là rác | Bỏ sót backup/reader/journal dependency | Kiểm tra toàn bộ dependency |
| Dùng mtime để kết luận stale | Xóa nhầm writer bị pause | Dùng lock/lease và commit metadata |
| Rollback khi journal đã COMMIT | Mất một thay đổi đã commit | Roll-forward theo commit authority |
| Roll-forward khi generation hỏng | Công bố dữ liệu không hợp lệ | Dừng, quarantine và repair |
| Chạy recovery đồng thời với writer | Race khi xóa/rename temp | Exclusive recovery coordination |
| Bỏ qua directory sync | Namespace chưa đạt durability policy | Sync theo nền tảng hoặc công bố giới hạn |
| Recovery không idempotent | Crash trong recovery làm store khó khởi động lại | Ghi state/intent và thiết kế thao tác lặp an toàn |

## 26. Checklist triển khai

- [ ] Mỗi transaction có ID duy nhất và generation rõ ràng.
- [ ] Quy định commit authority duy nhất và thứ tự PREPARED/COMMIT/PUBLISH.
- [ ] Temp có header, format version, length và checksum.
- [ ] Temp được tạo bằng tên duy nhất, không ghi đè transaction khác.
- [ ] Writer và recovery dùng chung coordination lock.
- [ ] Không xóa temp khi owner/lease còn hoạt động hoặc trạng thái chưa rõ.
- [ ] Phân biệt prepared, committed và published.
- [ ] Roll-forward chỉ khi commit authority xác nhận.
- [ ] Rollback chỉ khi transaction chưa commit và không còn owner.
- [ ] Orphan được kiểm tra reader, backup, journal và retention dependency.
- [ ] Generation chưa publish không được chọn chỉ vì số lớn hơn.
- [ ] Artifact không rõ trạng thái được quarantine hoặc giữ lại.
- [ ] Recovery chạy lặp lại được và có transaction/GC intent.
- [ ] Kiểm thử mọi crash window, nhiều process và filesystem mục tiêu.

## 27. Tự kiểm tra

1. Vì sao một tệp temp có checksum đúng vẫn chưa chắc đã được commit?
2. Commit authority có vai trò gì trong quyết định roll-forward hoặc rollback?
3. Phân biệt trạng thái PREPARED, COMMITTED và PUBLISHED.
4. Vì sao không được xóa temp chỉ dựa vào hậu tố .tmp hoặc mtime?
5. Khi nào một generation hoàn chỉnh nhưng chưa công bố có thể được roll-forward?
6. Vì sao recovery cần exclusive lock trước khi quét và dọn artifact?
7. Tệp orphan có thể còn phụ thuộc vào những thành phần nào?
8. Nếu journal ghi COMMIT nhưng generation đích bị hỏng, recovery nên làm gì?
9. Vì sao recovery cần idempotent khi chính recovery cũng có thể crash?
10. FileChannel.force(true) có bảo đảm directory entry sau rename đã bền vững không?

Tệp tạm, tệp mồ côi và generation chưa công bố là kết quả bình thường của một quy trình ghi nhiều bước bị gián đoạn. Recovery đáng tin cậy phải khóa đúng phạm vi, xác minh owner và metadata, rồi đối chiếu commit authority trước khi quyết định roll-forward, rollback, quarantine hay cleanup. Không xóa chỉ vì một file có vẻ cũ hoặc không được manifest hiện tại tham chiếu; chỉ dọn khi transaction và mọi dependency đã được xác định. Thiết kế idempotent giúp cùng một quy trình có thể tiếp tục sau khi recovery lại bị gián đoạn.
