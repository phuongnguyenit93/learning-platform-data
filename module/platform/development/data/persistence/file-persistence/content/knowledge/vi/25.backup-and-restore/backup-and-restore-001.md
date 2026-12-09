# Phân biệt bản chụp nội bộ và bản sao lưu độc lập

Snapshot và backup đều có thể giúp khôi phục dữ liệu về một thời điểm trước đó, nhưng chúng giải quyết những rủi ro khác nhau. **Snapshot nội bộ** thường tạo một điểm nhìn tại thời điểm xác định trong cùng hệ thống lưu trữ hoặc cùng nền tảng quản lý dữ liệu. **Bản sao lưu độc lập** tạo thêm một bản dữ liệu có thể tồn tại và được khôi phục khi hệ thống nguồn, thiết bị, tài khoản quản trị hoặc control plane gặp sự cố.

Một snapshot có thể được tạo rất nhanh và thuận tiện để rollback sau thao tác lỗi. Tuy nhiên, nếu snapshot nằm trên cùng thiết bị, cùng storage account hoặc cùng quyền quản trị với dữ liệu gốc, một sự cố phá hủy có thể làm mất cả hai. Ngược lại, một backup độc lập có thể phục hồi sau khi storage nguồn bị hỏng, nhưng cần thời gian truyền, xác minh và restore.

Vì vậy, không nên dùng hai khái niệm thay thế cho nhau. Hệ thống lưu trữ bền vững bằng tệp trong Java cần xác định mục tiêu phục hồi, mức độc lập của từng bản sao, tính nhất quán của snapshot, tính toàn vẹn của backup và cách kiểm thử restore.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Nội dung tập trung vào cách phân biệt snapshot nội bộ và backup độc lập, xác định failure domain, tạo bản sao nhất quán, bảo vệ manifest và checksum, tổ chức retention, rồi khôi phục dữ liệu đã được kiểm chứng.

## 1. Snapshot và backup bảo vệ trước những lỗi nào?

Hãy bắt đầu bằng câu hỏi: hệ thống cần phục hồi sau loại sự cố nào?

| Sự cố | Snapshot nội bộ có thể giúp? | Backup độc lập có thể giúp? |
|---|---|---|
| Người dùng ghi nhầm hoặc xóa nhầm | Có, nếu snapshot trước thao tác còn tồn tại | Có, nếu backup trước thao tác còn retention |
| Ứng dụng ghi sai dữ liệu | Có thể rollback về snapshot hợp lệ | Có thể restore bản backup hợp lệ |
| File bị hỏng trên volume nguồn | Có thể không, nếu snapshot cùng volume/failure domain | Có, nếu backup ở miền lỗi khác và đã xác minh |
| Hỏng thiết bị hoặc mất volume | Thường không nếu snapshot nằm trên thiết bị đó | Có, nếu backup độc lập với thiết bị |
| Ransomware xóa hoặc mã hóa dữ liệu | Có thể không nếu attacker xóa cả snapshot | Có thể, nếu backup immutable/offline và credentials tách biệt |
| Tài khoản quản trị storage bị chiếm | Snapshot cùng control plane có thể bị xóa | Backup có control plane/tài khoản riêng có khả năng sống sót |
| Lỗi toàn site hoặc thảm họa vật lý | Snapshot tại site có thể mất cùng site | Backup offsite có thể phục hồi |
| Lỗi logic đã tồn tại trước lúc snapshot/backup | Cả hai có thể chứa dữ liệu lỗi | Cần bản sao lịch sử trước thời điểm lỗi được phát hiện |

Snapshot thường tối ưu cho tốc độ tạo và rollback. Backup độc lập thường tối ưu cho khả năng sống sót qua sự cố rộng hơn và giữ lịch sử theo retention. Không có loại nào tự bảo vệ trước mọi lỗi.

## 2. Snapshot nội bộ là gì?

Snapshot là một biểu diễn trạng thái dữ liệu tại một thời điểm hoặc một generation. Cách triển khai phụ thuộc filesystem, volume manager, storage array hoặc nền tảng lưu trữ.

Một số cơ chế thường gặp:

- Copy-on-write snapshot: giữ block cũ khi dữ liệu nguồn bị thay đổi.
- Redirect-on-write snapshot: ghi block mới sang vùng khác và snapshot giữ mapping cũ.
- Filesystem snapshot: chụp trạng thái filesystem theo cơ chế của filesystem.
- Volume snapshot: chụp một volume hoặc block device.
- Application snapshot: ứng dụng tạo generation bất biến, manifest và tập artifact riêng.

Snapshot nội bộ có thể rất hữu ích cho:
- Rollback sau một lần deploy hoặc migration.
- Khôi phục file bị thay đổi gần đây.
- Tạo điểm nhất quán trước compaction.
- Đọc dữ liệu tại một generation trong khi writer tạo generation mới.
- Hỗ trợ backup bằng cách cung cấp nguồn đọc ổn định.

Tuy nhiên, snapshot chỉ là một điểm phục hồi nếu metadata, mapping và block mà nó phụ thuộc vẫn còn truy cập được.

### 2.1. Snapshot có thể phụ thuộc dữ liệu gốc

Một snapshot copy-on-write thường không sao chép toàn bộ dữ liệu ngay tại thời điểm tạo. Nó có thể lưu mapping và giữ block cũ khi block nguồn thay đổi. Điều đó giúp snapshot nhanh và tiết kiệm dung lượng, nhưng snapshot có thể phụ thuộc cùng pool, controller, metadata hoặc thiết bị.

Nếu pool bị mất hoàn toàn, cả volume gốc và snapshot có thể mất. Nếu tài khoản quản trị có quyền xóa volume và snapshot, một credential bị chiếm có thể xóa cả hai.

Do đó, cần đọc tài liệu của nền tảng để biết snapshot nằm ở đâu, phụ thuộc thành phần nào và ai có quyền xóa nó.

## 3. Bản sao lưu độc lập là gì?

Backup độc lập là một bản sao được thiết kế để tồn tại khi hệ thống nguồn hoặc miền quản trị của nguồn bị lỗi. “Độc lập” cần được đánh giá theo nhiều chiều, không chỉ theo việc file nằm ở một thư mục khác.

Tên gọi snapshot hay backup tự nó không quyết định mức độc lập. Một snapshot được sao chép sang vault riêng, có identity và retention độc lập, vẫn có thể là một bản sao độc lập. Ngược lại, một file được đặt tên là backup nhưng nằm trên cùng volume và cùng quyền quản trị với primary thì vẫn chia sẻ failure domain.

Các chiều độc lập gồm:

- **Thiết bị:** nằm trên thiết bị hoặc storage system khác.
- **Failure domain:** không cùng rack, zone, site hoặc vùng có thể bị ảnh hưởng bởi cùng sự cố.
- **Tài khoản:** dùng account hoặc project riêng.
- **Control plane:** quản trị backup không phụ thuộc hoàn toàn vào control plane của nguồn.
- **Credentials:** quyền xóa/ghi backup không dùng chung credential với ứng dụng nguồn.
- **Network:** backup có thể bị cô lập hoặc chỉ mở kết nối theo lịch.
- **Retention:** có bản giữ lịch sử đủ lâu và không bị ghi đè ngay.
- **Khả năng restore:** có công cụ, khóa, manifest và quy trình phục hồi đã được thử nghiệm.

Ví dụ, copy file từ thư mục data/current sang data/backup trên cùng volume chỉ tạo thêm một bản file. Nó có thể giúp phục hồi khi file gốc bị ghi nhầm, nhưng không bảo vệ trước lỗi volume hoặc mất thiết bị.

Tương tự, replica ở một volume khác nhưng cùng storage account và cùng quyền admin có thể vẫn thuộc một miền rủi ro chung. Bản sao độc lập cần được đánh giá theo failure domain và quyền kiểm soát thực tế.

## 4. So sánh snapshot nội bộ và backup độc lập

| Tiêu chí | Snapshot nội bộ | Backup độc lập |
|---|---|---|
| Mục tiêu chính | Rollback nhanh, point-in-time view | Khôi phục sau mất/hỏng hệ thống nguồn |
| Tốc độ tạo | Thường nhanh | Có thể mất thời gian copy/stream |
| Dung lượng | Có thể chỉ lưu block thay đổi | Thường cần dung lượng riêng cho bản sao |
| Phụ thuộc nguồn | Có thể phụ thuộc cùng pool/volume/control plane | Được thiết kế để tách khỏi nguồn |
| Chịu mất thiết bị nguồn | Không chắc | Có nếu backup ở failure domain khác |
| Chịu mất credential nguồn | Không chắc | Tốt hơn nếu identity và quyền xóa độc lập |
| Retention | Thường ngắn, phục vụ rollback | Có thể dài hơn theo policy |
| Khôi phục | Thường rollback tại chỗ | Có thể cần provision hệ thống và restore |
| Kiểm chứng | Kiểm tra snapshot và khả năng revert | Kiểm tra manifest, artifact và restore drill |
| Chi phí | Có thể thấp lúc đầu, tăng theo changed blocks | Chi phí truyền, lưu trữ và quản trị riêng |

Snapshot và backup bổ sung cho nhau. Một hệ thống có thể dùng snapshot để tạo nguồn nhất quán nhanh, sau đó copy dữ liệu từ snapshot sang backup độc lập.

## 5. Hiểu failure domain trước khi tuyên bố backup độc lập

Failure domain là phạm vi các thành phần có thể cùng bị ảnh hưởng bởi một sự cố hoặc một quyền quản trị.

Ví dụ:

~~~text
Application host
   |
   +---- Primary volume
   |        |
   |        +---- Internal snapshot
   |
   +---- Backup agent
             |
             +---- Separate storage account
                       |
                       +---- Immutable backup vault
                                  |
                                  +---- Separate admin identity
~~~

Cần hỏi:
- Primary và snapshot có cùng thiết bị hoặc storage pool không?
- Backup có cùng tài khoản cloud hoặc domain quản trị không?
- Ai có thể xóa cả primary và backup?
- Backup credentials có được lưu trên application host không?
- Ransomware chiếm service account có thể truy cập backup không?
- Backup site có phụ thuộc cùng nguồn điện, mạng hoặc địa điểm không?
- Key mã hóa backup có thể phục hồi khi site chính mất không?

Một bản sao khác thư mục nhưng cùng quyền ghi không đủ để chống attacker có quyền xóa cả thư mục. Một bản sao offsite nhưng dùng cùng tài khoản bị chiếm cũng chưa chắc độc lập.

## 6. Snapshot không tự bảo đảm tính nhất quán của ứng dụng

Snapshot ở tầng block hoặc filesystem có thể tạo trạng thái crash-consistent: tương tự dữ liệu còn lại sau khi máy bị mất điện đột ngột. Điều đó không nhất thiết tương đương application-consistent.

Ví dụ một kho file gồm:
- records.dat: dữ liệu record.
- index.dat: index trỏ tới offset trong records.
- manifest: generation hiện hành.
- journal.log: transaction log.

Nếu snapshot chụp giữa lúc cập nhật:
- records.dat có thể đã chứa record mới.
- index.dat vẫn trỏ theo generation cũ.
- manifest chưa commit.
- journal có transaction chưa hoàn tất.

Các file riêng lẻ đều có thể đọc được, nhưng tập file không biểu diễn một trạng thái logic nhất quán.

### 6.1. Crash-consistent và application-consistent

| Mức | Ý nghĩa | Cần gì |
|---|---|---|
| Crash-consistent | Các block được chụp tại một điểm theo semantics của snapshot; ứng dụng có thể cần recovery journal | Filesystem/storage snapshot và quy trình crash recovery |
| Application-consistent | Ứng dụng đã chốt transaction hoặc quiesce để các artifact cùng biểu diễn một generation hợp lệ | Application hook, lock, checkpoint hoặc backup API |
| Transaction-consistent | Snapshot chỉ chứa giao dịch đã commit theo protocol của ứng dụng | Commit sequence, journal và manifest có semantics rõ |

Không gọi snapshot là application-consistent nếu chưa có phối hợp với ứng dụng.

## 7. Tạo snapshot nhất quán cho kho file Java

Một cách an toàn là tổ chức dữ liệu theo generation bất biến:

~~~text
store/
  generations/
    g104/
      records.dat
      index.dat
      manifest
    g105-staging/
      records.dat.tmp
      index.dat.tmp
      manifest.tmp
  CURRENT
  journal.log
~~~

Quy trình:
1. Chốt high-water mark là sequence cuối đã commit.
2. Đảm bảo writer không thay đổi artifact thuộc generation đang chụp.
3. Force dữ liệu và metadata theo durability contract.
4. Hoàn thiện manifest cho generation.
5. Publish generation bằng commit record hoặc pointer được thay thế an toàn.
6. Snapshot/copy chỉ lấy các artifact đã commit và được manifest tham chiếu.
7. Giữ generation cũ cho tới khi snapshot hoặc backup hoàn tất.

Nếu writer tiếp tục hoạt động, có thể dùng generation immutable: writer ghi generation mới trong khi snapshot reader đọc generation cũ. Cách này giảm thời gian dừng writer và làm nguồn backup ổn định.

### 7.1. Dùng khóa hoặc quiesce

Nếu không có generation bất biến, cần một giao thức chốt dữ liệu:
- Tạm dừng writer.
- Lấy khóa độc quyền hoặc khóa snapshot theo protocol.
- Flush/force các file cần thiết.
- Ghi checkpoint/manifest.
- Tạo snapshot.
- Mở writer trở lại.

Khóa JVM chỉ phối hợp thread trong một process. Nếu nhiều process ghi cùng store, cần FileLock hoặc cơ chế điều phối liên tiến trình mà mọi writer đều tuân thủ.

Không copy file đang được ghi rồi giả định bản copy là snapshot nhất quán.

## 8. Manifest là hợp đồng của một bản backup

Backup cần manifest mô tả chính xác bản sao chứa gì và cách xác minh/restore.

Ví dụ:

~~~text
backupId: BKP-2026-12-09-0042
sourceGeneration: 105
schemaVersion: 3
formatVersion: 2
createdAt: 2026-12-09T02:00:00Z
consistency: APPLICATION_CONSISTENT
highWaterSequence: 880421
artifacts:
  - path: records.dat
    size: 104857600
    digestAlgorithm: SHA-256
    digest: 8a...
  - path: index.dat
    size: 8388608
    digestAlgorithm: SHA-256
    digest: 4c...
deletionLedgerWatermark: 241
encryptionKeyReference: backup-key-v7
state: COMMITTED
~~~

Manifest nên chứa:
- Backup ID và source generation.
- Schema/format version.
- Consistency level.
- High-water sequence hoặc transaction ID.
- Danh sách artifact, size và digest.
- Dependency với full/incremental backup.
- Encryption metadata và key reference.
- Retention/immutability metadata.
- Deletion ledger watermark nếu có.
- Trạng thái PREPARED/COMMITTED.
- Phiên bản tool hoặc converter cần cho restore.

Không đưa secret hoặc plaintext key vào manifest. Manifest cần được xác minh và bảo vệ khỏi sửa trái phép. Nếu manifest bị thay đổi, digest artifact có thể bị thay bằng giá trị mới để che giấu corruption.

## 9. Backup full, incremental và differential

Các chiến lược phổ biến:

**Full backup:** sao chép toàn bộ tập dữ liệu cần khôi phục tại một thời điểm.

- Dễ hiểu và thường dễ restore hơn.
- Tốn dung lượng và thời gian tạo.
- Có thể là baseline cho incremental backup.

**Incremental backup:** chỉ lưu thay đổi kể từ backup gần nhất, có thể là full hoặc incremental.

- Tiết kiệm thời gian và dung lượng mỗi lần chạy.
- Restore cần full baseline và toàn bộ incremental chain theo thứ tự.
- Mất một mắt xích có thể làm chuỗi không restore được.

**Differential backup:** lưu thay đổi kể từ full backup gần nhất.

- Restore thường cần full gần nhất và differential mới nhất.
- Differential có thể lớn dần theo thời gian.
- Ít phụ thuộc chuỗi hơn incremental thuần.

| Tiêu chí | Full | Incremental | Differential |
|---|---|---|---|
| Dữ liệu mỗi lần | Toàn bộ | Thay đổi kể từ mốc trước | Thay đổi kể từ full |
| Thời gian tạo | Cao hơn | Thường thấp | Tăng dần |
| Dung lượng mỗi lần | Lớn | Nhỏ hơn | Tăng theo thời gian |
| Restore | Một bản full | Full + mọi phần incremental cần thiết | Full + differential |
| Rủi ro dependency | Thấp | Cao hơn | Trung bình |
| Phù hợp | Baseline, mốc định kỳ | Backup thường xuyên | Cân bằng restore và dung lượng |

Backup incremental không độc lập nếu thiếu baseline hoặc một phần chain. Cần kiểm tra dependency trước khi hết hạn hoặc xóa bất kỳ generation nào.

## 10. Snapshot có thể là nguồn cho backup, nhưng không phải backup cuối cùng

Snapshot nội bộ thường giúp lấy dữ liệu nhất quán mà không phải dừng ứng dụng lâu. Quy trình có thể là:

1. Chốt application generation.
2. Tạo snapshot nội bộ.
3. Đọc các artifact từ snapshot.
4. Copy/stream sang backup storage độc lập.
5. Xác minh size và digest ở đích.
6. Commit manifest backup.
7. Kiểm tra backup có thể đọc và restore.
8. Sau đó mới giải phóng snapshot tạm theo retention.

Snapshot ở bước 2 giúp ổn định nguồn đọc. Backup ở bước 4 tạo bản sao thuộc failure domain khác. Nếu chỉ giữ snapshot bước 2, dữ liệu vẫn có thể mất cùng storage nguồn.

Nếu snapshot là copy-on-write và nguồn bị thay đổi nhiều trong lúc backup, dung lượng snapshot có thể tăng. Cần theo dõi capacity và tránh để snapshot đầy pool gây ảnh hưởng production.

## 11. Java: copy artifact đã commit và xác minh digest

Ví dụ dưới đây minh họa copy một artifact bất biến từ snapshot sang thư mục backup staging, sau đó so sánh SHA-256.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 không khả dụng", ex);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream in = Files.newInputStream(path)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return digest.digest();
}

static void copyAndVerify(Path committedSource, Path backupStaging)
        throws IOException {

    if (!Files.isRegularFile(committedSource)) {
        throw new IOException("Nguồn backup không phải file thường");
    }

    byte[] sourceDigest = sha256(committedSource);
    Files.copy(
        committedSource,
        backupStaging,
        StandardCopyOption.REPLACE_EXISTING
    );

    byte[] backupDigest = sha256(backupStaging);
    byte[] sourceAfterCopy = sha256(committedSource);

    if (!MessageDigest.isEqual(sourceDigest, sourceAfterCopy)
            || !MessageDigest.isEqual(sourceDigest, backupDigest)) {
        throw new IOException("Digest backup không khớp");
    }
}
~~~

Ví dụ chỉ phù hợp khi committedSource là artifact bất biến hoặc được bảo vệ khỏi writer trong suốt quá trình copy và hash. Nếu source thay đổi giữa các bước, sourceDigest và backupDigest có thể phản ánh những thời điểm khác nhau. Hãy dùng snapshot ổn định hoặc generation immutable.

Đoạn code cũng chưa commit toàn bộ backup. Hệ thống thực tế cần:
- Tạo thư mục staging duy nhất cho backup ID.
- Copy tất cả artifact trong manifest.
- Xác minh size, digest và metadata.
- Ghi manifest cuối cùng.
- Force dữ liệu theo durability contract.
- Publish backup generation bằng commit marker hoặc manifest state.
- Chỉ sau đó mới đánh dấu backup thành công.

Việc force file không nhất thiết làm directory entry hoặc rename bền vững trên mọi filesystem. Nếu yêu cầu phải chịu mất điện ngay sau publish, cần xác định cách đồng bộ metadata thư mục theo nền tảng triển khai; Java NIO không có một cơ chế directory sync portable áp dụng đồng nhất cho mọi provider.

Files.copy không tạo snapshot nhất quán cho nhiều file đang thay đổi. Nó chỉ copy từng file theo provider semantics.

## 12. Bảo vệ backup khỏi sửa và xóa

Backup độc lập cần bảo vệ cả dữ liệu và quyền quản trị.

Các biện pháp:
- Tài khoản backup riêng, không dùng chung credential với ứng dụng.
- Quyền ghi backup giới hạn theo job hoặc service identity.
- Sau khi commit, chuyển backup sang chế độ immutable nếu nền tảng hỗ trợ.
- Dùng retention lock/WORM theo policy.
- Tách quyền tạo backup khỏi quyền xóa backup.
- MFA và approval cho thao tác purge.
- Alert khi có thao tác xóa hàng loạt hoặc thay đổi retention.
- Không lưu backup credential trong file cấu hình plaintext trên máy nguồn.
- Hạn chế network path và mount backup chỉ trong thời gian cần thiết.
- Kiểm tra quyền restore mà không cấp quyền delete cho cùng principal nếu không cần.

Immutable backup không có nghĩa không ai có thể xóa trong mọi hoàn cảnh. Cần hiểu quyền bypass retention, quyền quản trị cấp cao, thời hạn lock và quy trình xử lý legal hold.

## 13. Offline, offsite và air-gapped backup

Các khái niệm này có ý nghĩa khác nhau:

- **Offsite:** bản backup ở địa điểm hoặc failure domain khác.
- **Offline:** bản backup không luôn được kết nối để hệ thống nguồn có thể ghi/xóa trực tiếp.
- **Air-gapped:** có ranh giới kết nối chặt, không có đường truy cập mạng thông thường từ môi trường nguồn.
- **Immutable:** bản backup không thể bị thay đổi/xóa trong thời hạn lock theo policy.

Một backup offsite nhưng luôn mount read-write từ application host có thể bị ransomware chiếm quyền và xóa. Một backup offline có thể giảm rủi ro truy cập trực tiếp nhưng cần quy trình cập nhật, kiểm kê và restore phù hợp.

Không dùng các thuật ngữ này như từ đồng nghĩa. Ghi rõ cách ly được thực hiện bằng network, identity, hardware hay quy trình vận hành nào.

### 13.1. Quy tắc 3-2-1-1-0

Một cách ghi nhớ thường dùng cho chiến lược backup là:

- **3 bản dữ liệu:** bản production và ít nhất hai bản sao.
- **2 loại phương tiện hoặc hệ thống lưu trữ:** giảm phụ thuộc vào một công nghệ duy nhất.
- **1 bản offsite:** tách khỏi sự cố tại site chính.
- **1 bản offline hoặc immutable:** giảm khả năng attacker dùng quyền production để xóa backup.
- **0 lỗi chưa được phát hiện:** đạt được bằng kiểm tra integrity và restore drill, không phải chỉ nhìn trạng thái job.

Đây là nguyên tắc thiết kế, không phải công thức tự động bảo đảm an toàn. Cần điều chỉnh theo RPO/RTO, chi phí, retention và threat model của hệ thống.

## 14. Mã hóa backup và quản lý khóa

Backup thường chứa toàn bộ dữ liệu nên cần mã hóa khi truyền và khi lưu.

Cần:
- TLS hoặc kênh bảo vệ tương đương khi truyền.
- Encryption at rest với thuật toán và cấu hình được tổ chức phê duyệt.
- Key riêng hoặc key hierarchy phù hợp cho backup.
- Key reference trong manifest, không ghi key material.
- Quyền truy cập KMS tách khỏi quyền đọc object backup nếu cần.
- Rotation có kế hoạch để backup cũ vẫn restore được.
- Backup/escrow của key theo disaster recovery policy.
- Audit việc decrypt và export.

Một backup không thể restore nếu mất khóa giải mã. Ngược lại, người có backup object và key có thể đọc dữ liệu dù primary đã bị khóa. Phải bảo vệ cả hai mặt.

Crypto-erasure có thể khiến ciphertext không thể giải mã khi hủy đúng khóa, nhưng nó chỉ hợp lệ nếu mọi bản sao khóa, escrow và recovery package đều được kiểm soát. Không xem việc xóa key reference khỏi manifest là hủy khóa.

## 15. Retention và vòng đời backup

Retention cần đủ để:
- Phát hiện lỗi logic xảy ra muộn.
- Khôi phục sau khi corruption được replicate.
- Phục hồi dữ liệu bị xóa nhầm.
- Đáp ứng RPO/RTO và nghĩa vụ lưu giữ.
- Có ít nhất một số bản backup độc lập ngoài thời gian tồn tại của sự cố.

Một policy có thể quy định:
- Snapshot nội bộ giữ vài giờ hoặc vài ngày.
- Backup daily giữ theo chu kỳ tuần.
- Backup weekly/monthly giữ lâu hơn.
- Một số bản immutable/offline giữ theo yêu cầu đặc biệt.

Đây chỉ là cấu trúc ví dụ. Thời hạn cụ thể cần dựa trên nghiệp vụ, chi phí, pháp lý và thời gian phát hiện corruption.

Không xóa backup cũ nếu nó là dependency của incremental chain còn cần. Khi hết hạn, phải xử lý dependency và shared blob theo manifest/reference graph.

## 16. RPO và RTO

Hai mục tiêu thường dùng để thiết kế backup:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian từ điểm phục hồi tới sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ về mức sử dụng được.

Ví dụ:
- RPO 15 phút: hệ thống cần có điểm backup/replication đủ mới để mất không quá khoảng 15 phút dữ liệu theo cách đo đã định nghĩa.
- RTO 2 giờ: quy trình restore, verify và mở dịch vụ cần đạt trong khoảng 2 giờ.

Snapshot mỗi 5 phút không tự bảo đảm RPO 5 phút nếu snapshot không nhất quán hoặc cùng failure domain. Backup mỗi ngày không thể đáp ứng RPO 15 phút nếu không có log shipping hoặc backup incrementals phù hợp.

RTO phải tính cả:
- Provision hạ tầng.
- Lấy backup và key.
- Restore full/incremental chain.
- Replay journal.
- Rebuild index.
- Verify integrity.
- Áp dụng deletion ledger.
- Cutover và smoke test.

## 17. Restore không chỉ là copy file trở lại

Restore là quy trình tái tạo một trạng thái có thể sử dụng. Copy các file về thư mục đích chỉ là một bước.

Quy trình khuyến nghị:

1. Chọn backup generation phù hợp với RPO và sự cố.
2. Xác minh manifest, dependency và retention.
3. Chuẩn bị môi trường restore cô lập.
4. Lấy key giải mã từ nguồn tin cậy.
5. Restore full baseline.
6. Áp dụng incremental/differential theo đúng thứ tự.
7. Kiểm tra size và digest từng artifact.
8. Đọc manifest/schema và kiểm tra version tương thích.
9. Replay journal hoặc transaction log đến high-water mark.
10. Rebuild index và dữ liệu dẫn xuất nếu cần.
11. Áp dụng deletion ledger/tombstone mới hơn backup.
12. Kiểm tra count, digest, references và business invariants.
13. Chạy smoke test với reader/writer phiên bản dự kiến.
14. Chỉ publish generation khi tất cả kiểm tra bắt buộc đạt.

Không restore trực tiếp đè lên production trước khi kiểm tra. Dùng staging để tránh dữ liệu lỗi hoặc backup không tương thích trở thành trạng thái đang phục vụ.

## 18. Kiểm tra backup trước khi cần dùng

Một job backup thành công không có nghĩa backup có thể restore. Cần kiểm tra nhiều lớp:

- Tất cả artifact trong manifest tồn tại.
- Kích thước khớp.
- Digest khớp.
- Manifest có trạng thái COMMITTED.
- Dependency chain đầy đủ.
- Key reference còn khả dụng.
- Schema và format version có reader tương thích.
- Backup không bị thay đổi ngoài ý muốn.
- Restore thử có thể parse và mở dữ liệu.
- Các invariant quan trọng còn đúng.

Có thể thực hiện verify nhẹ sau mỗi backup và restore drill định kỳ trên một bản sao. Không chỉ đọc manifest rồi coi đó là bằng chứng.

### 18.1. Checksum và tính xác thực

SHA-256 giúp phát hiện thay đổi ngoài dự kiến khi giá trị digest kỳ vọng được bảo vệ. Nhưng nếu attacker có thể sửa cả artifact và manifest, họ có thể tính digest mới và thay manifest.

Để bảo vệ manifest:
- Lưu manifest trong miền quyền khác hoặc immutable.
- Ký manifest bằng khóa riêng được bảo vệ.
- Hoặc dùng MAC với key không nằm cùng backup.
- Audit mọi thao tác thay đổi manifest.
- Giữ bản manifest gốc ở một nơi độc lập.

Checksum bảo vệ tính toàn vẹn theo digest; chữ ký/MAC bổ sung bằng chứng về nguồn tạo và chống sửa khi khóa vẫn an toàn.

## 19. Snapshot rollback và backup restore khác nhau

Rollback snapshot thường đưa volume hoặc generation về một thời điểm cũ trên cùng hệ thống. Nó có thể nhanh, nhưng có thể:
- Ghi đè dữ liệu hợp lệ được tạo sau snapshot.
- Khôi phục cả lỗi logic đã tồn tại trước snapshot.
- Khôi phục file đã xóa nhưng không khôi phục metadata bên ngoài.
- Không xử lý được hỏng storage hoặc control plane.
- Không đáp ứng yêu cầu chuyển sang site khác.

Backup restore có thể phục hồi sang hệ thống hoặc failure domain khác, nhưng thường mất thời gian hơn và cần kiểm tra đầy đủ dependency.

Trước khi rollback:
- Xác định chính xác generation sẽ quay về.
- Đánh giá giao dịch mới hơn có bị mất không.
- Có bản sao trạng thái hiện tại để điều tra không.
- Kiểm tra lỗi gây ra rollback đã được loại bỏ chưa.
- Xác định cách replay giao dịch hợp lệ sau snapshot nếu cần.

Không dùng rollback như thao tác undo tùy tiện khi chưa biết phạm vi dữ liệu bị thay đổi.

## 20. Java: xác minh danh sách artifact theo manifest

Một validator có thể duyệt các artifact đã khai báo, kiểm tra file tồn tại, size và digest. Ví dụ dưới đây giả định manifest đã được parse và path tương đối đã được kiểm tra.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.List;

final class Artifact {
    final String relativePath;
    final long expectedSize;
    final byte[] expectedDigest;

    Artifact(String relativePath, long expectedSize, byte[] expectedDigest) {
        this.relativePath = relativePath;
        this.expectedSize = expectedSize;
        this.expectedDigest = expectedDigest.clone();
    }
}

static void verifyArtifacts(
        Path backupRoot, List<Artifact> artifacts) throws IOException {

    Path root = backupRoot.toAbsolutePath().normalize();
    if (Files.isSymbolicLink(root)
            || !Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Backup root không phải thư mục tin cậy");
    }

    for (Artifact artifact : artifacts) {
        Path relative = Path.of(artifact.relativePath);
        if (relative.isAbsolute()) {
            throw new IOException("Manifest chứa absolute path");
        }
        for (Path component : relative) {
            if (component.toString().equals("..")) {
                throw new IOException("Manifest chứa path traversal");
            }
        }

        Path file = root.resolve(relative).normalize();
        if (!file.startsWith(root)) {
            throw new IOException("Manifest path thoát khỏi backup root");
        }
        Path current = root;
        for (Path component : root.relativize(file)) {
            current = current.resolve(component);
            if (Files.isSymbolicLink(current)) {
                throw new IOException("Artifact path chứa symbolic link");
            }
        }
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Thiếu artifact: " + artifact.relativePath);
        }
        if (Files.size(file) != artifact.expectedSize) {
            throw new IOException("Sai kích thước: " + artifact.relativePath);
        }

        byte[] actual = sha256(file);
        if (!MessageDigest.isEqual(actual, artifact.expectedDigest)) {
            throw new IOException("Sai digest: " + artifact.relativePath);
        }
    }
}
~~~

Ví dụ này dùng Path.of, có từ Java 11. Kiểm tra symbolic link ở trên là lớp phòng vệ cho provider thể hiện symlink qua API chuẩn; junction/reparse point và mount point có semantics riêng tùy nền tảng. Bảo vệ backup root khỏi sửa đồng thời và xác minh manifest trước khi dùng các path của nó. Nếu attacker có thể thay thư mục trong lúc kiểm tra, cần cô lập quyền ghi hoặc dùng API thao tác tương đối an toàn của provider.

Không để manifest không tin cậy cung cấp path tuyệt đối hoặc thành phần parent traversal. Không follow symlink ra ngoài backup root. Khi cần chống race condition mạnh, dùng directory handle tương đối hoặc cơ chế provider phù hợp, đồng thời bảo vệ quyền ghi của thư mục.

## 21. Kiểm thử restore drill

Restore drill là lần thực hành khôi phục có đo đạc và ghi kết quả. Nó xác minh cả con người, quy trình, quyền truy cập, key và công cụ.

Một drill nên:
- Chọn backup generation đại diện.
- Dùng môi trường cô lập.
- Lấy credentials và key theo quy trình disaster recovery.
- Restore full và incremental chain.
- Replay journal/deletion ledger.
- Verify digest, count và business invariants.
- Mở ứng dụng ở chế độ kiểm tra.
- Đo RTO thực tế.
- Xác định data loss so với RPO.
- Ghi blocker và hành động khắc phục.

Có thể thực hiện nhiều loại drill:
- File-level restore một artifact.
- Record-level recovery nếu format hỗ trợ.
- Full store restore.
- Site-level disaster recovery.
- Restore sau ransomware simulation.
- Restore backup cũ có schema version khác.
- Restore có tombstone/deletion ledger mới hơn backup.

Một lần restore thành công trên backup nhỏ không chứng minh hệ thống có thể restore production volume trong RTO.

## 22. Những lỗi thường gặp khi dùng snapshot thay backup

- Snapshot nằm cùng volume và bị mất khi volume hỏng.
- Snapshot và primary dùng chung admin credential.
- Ransomware có quyền xóa snapshot.
- Snapshot được tạo giữa transaction nhiều file.
- Copy file đang mở mà không có snapshot hoặc lock.
- Snapshot giữ block cũ làm pool đầy.
- Retention snapshot quá ngắn so với thời gian phát hiện lỗi.
- Không thử revert snapshot.
- Chỉ có snapshot mới nhất nên lỗi logic đã replicate vào snapshot.
- Không có bản backup offsite hoặc immutable.

## 23. Những lỗi thường gặp trong backup và restore

- Backup job exit code 0 nhưng thiếu artifact.
- Không lưu manifest hoặc manifest không có digest.
- Digest và manifest nằm cùng nơi có thể bị sửa.
- Incremental chain bị thiếu một mắt xích.
- Backup được mã hóa nhưng key không thể phục hồi.
- Credentials backup lưu trên host nguồn.
- Backup online luôn writable từ production.
- Restore không replay journal hoặc deletion ledger.
- Restore bỏ qua schema/format version.
- Rebuild index nhưng không đối chiếu với dữ liệu nguồn.
- Không tính thời gian provision và verify vào RTO.
- Chưa từng thử restore bản backup thực tế.
- Backup hết hạn nhưng shared blob vẫn còn reference.
- Restore trực tiếp lên production trước khi kiểm tra.

## 24. Checklist thiết kế snapshot và backup

**Snapshot nội bộ**
- Xác định snapshot nằm trên thiết bị, pool và control plane nào.
- Biết snapshot phụ thuộc block/mapping nào.
- Chốt application consistency hoặc ghi rõ chỉ crash-consistent.
- Gắn snapshot với generation/high-water mark.
- Có retention và capacity monitoring.
- Kiểm thử rollback và xác định dữ liệu mới hơn sẽ bị ảnh hưởng thế nào.

**Backup độc lập**
- Có failure domain riêng với primary.
- Tách identity, credentials và quyền xóa.
- Có offsite, offline hoặc immutable copy phù hợp threat model.
- Manifest ghi generation, artifact, size, digest, version và dependency.
- Có mã hóa và quy trình khôi phục key.
- Retention và backup chain được quản lý.
- Có restore drill và số liệu RPO/RTO thực tế.
- Restore vào staging, verify trước publish.

## 25. Những nguyên tắc cần giữ trong mã nguồn

- Snapshot nội bộ và backup độc lập là hai lớp bảo vệ khác nhau.
- Snapshot cùng volume hoặc control plane không đủ để chống mất toàn bộ nguồn.
- Backup độc lập cần tách failure domain, identity và quyền xóa.
- Snapshot phải có consistency level và generation rõ ràng.
- Không copy file đang thay đổi rồi gọi đó là snapshot nhất quán.
- Dùng manifest để liệt kê artifact, schema, sequence, size và digest.
- Backup full/incremental/differential phải có dependency graph và restore order.
- Bảo vệ manifest bằng quyền riêng, immutable storage hoặc chữ ký/MAC.
- Giữ backup credential và encryption key ngoài phạm vi compromise của host nguồn.
- Không coi backup job thành công là bằng chứng restore thành công.
- Restore vào staging, verify integrity và business invariants trước publish.
- Replay journal và deletion ledger theo đúng watermark.
- Đo RPO/RTO bằng restore drill, không chỉ theo lịch backup.
- Theo dõi capacity snapshot và retention của backup.
- Kiểm thử lỗi thiết bị, credential, thiếu incremental và key unavailable.

Snapshot nội bộ giúp rollback nhanh và cung cấp một điểm nhìn ổn định, nhưng có thể chia sẻ failure domain với dữ liệu gốc. Backup độc lập tạo thêm khả năng sống sót khi volume, site, tài khoản hoặc control plane nguồn bị sự cố. Một chiến lược đáng tin cậy thường dùng snapshot để chốt dữ liệu nhất quán, sau đó chuyển artifact sang backup độc lập, xác minh manifest/digest và định kỳ thực hành restore. Chỉ khi bản sao đã được kiểm chứng và có thể khôi phục trong mục tiêu RPO/RTO, hệ thống mới có bằng chứng thực tế về khả năng phục hồi.

