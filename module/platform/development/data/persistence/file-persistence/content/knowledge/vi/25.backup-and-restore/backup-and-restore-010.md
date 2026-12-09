# Diễn tập phục hồi thay vì chỉ kiểm tra tác vụ sao lưu thành công

## 1. Backup thành công chưa chứng minh có thể phục hồi

Một tác vụ backup có thể kết thúc với trạng thái SUCCESS nhưng dữ liệu vẫn không thể dùng lại. File có thể bị thiếu, manifest không khớp, chuỗi incremental bị đứt, khóa giải mã không còn truy cập được hoặc định dạng backup không tương thích với phiên bản ứng dụng đang triển khai.

Một bản backup chỉ có giá trị khi có thể khôi phục thành trạng thái dữ liệu hợp lệ trong thời gian mà nghiệp vụ chấp nhận.

Cần phân biệt ba mức kiểm tra:

- **Backup job success:** tiến trình sao lưu đã hoàn tất theo logic của job.
- **Backup integrity verification:** các đối tượng, kích thước, checksum và metadata có thể đọc, khớp với catalog.
- **Recovery validation:** dữ liệu được restore, giải mã, replay và mở bằng ứng dụng; các invariant nghiệp vụ vẫn đúng và dịch vụ đáp ứng mục tiêu RTO/RPO.

Chỉ mức thứ ba mới chứng minh quy trình phục hồi đã hoạt động trong một tình huống cụ thể. Kiểm tra checksum rất cần thiết nhưng chưa chứng minh ứng dụng có thể đọc dữ liệu hoặc các giao dịch có quan hệ với nhau vẫn nhất quán.

## 2. Diễn tập phục hồi là gì?

Recovery drill là một lần thực hiện có kiểm soát toàn bộ hoặc một phần quy trình khôi phục từ backup. Mục đích là xác minh con người, tài liệu, quyền truy cập, công cụ, dữ liệu và phụ thuộc kỹ thuật đều hoạt động khi cần phục hồi.

Một drill có thể bắt đầu từ một file bị xóa nhầm, một snapshot, một kho dữ liệu đầy đủ hoặc một tình huống mất toàn bộ máy chủ. Phạm vi phải được ghi rõ để kết quả không bị hiểu rộng hơn những gì đã thực sự thử.

Ví dụ:

- Khôi phục một record hoặc file đã xóa.
- Khôi phục một segment và index liên quan.
- Khôi phục snapshot cùng WAL đến một commit sequence.
- Dựng lại toàn bộ data root trên máy mới.
- Khôi phục sau khi credential hoặc key version bị thu hồi.
- Khôi phục từ bản backup immutable sau sự cố ransomware giả lập.

Diễn tập không chỉ là chạy lệnh restore. Nó phải kết thúc bằng việc xác minh dữ liệu và thử vận hành ứng dụng trên môi trường phục hồi.

## 3. Xác định RPO và RTO trước khi diễn tập

Hai mục tiêu quan trọng nhất:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, thường biểu diễn bằng thời gian giữa điểm dữ liệu mới nhất được khôi phục và thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa từ khi bắt đầu phục hồi đến khi dịch vụ trở lại mức hoạt động đã định nghĩa.

Ví dụ, nếu RPO là 15 phút, recovery point được khôi phục không được cũ hơn thời điểm sự cố quá 15 phút. Nếu RTO là 2 giờ, dịch vụ phải trở lại trạng thái chấp nhận workload trong vòng 2 giờ kể từ mốc bắt đầu đo đã thống nhất.

Không chỉ đo thời gian copy file. RTO có thể bao gồm:

1. Phát hiện và xác định phạm vi sự cố.
2. Cấp máy hoặc volume phục hồi.
3. Lấy backup và metadata.
4. Lấy quyền truy cập KMS/secret.
5. Restore dữ liệu.
6. Replay WAL hoặc log.
7. Xác minh và mở ứng dụng.
8. Chạy smoke test và chuyển traffic.

Đặt RPO/RTO theo từng loại dữ liệu hoặc dịch vụ nếu mức độ quan trọng khác nhau. Một cache có thể dựng lại không cần cùng mục tiêu với dữ liệu giao dịch gốc.

## 4. Định nghĩa rõ mốc bắt đầu và kết thúc đo RTO

RTO không có ý nghĩa nếu mỗi lần drill dùng một mốc khác nhau.

Nên xác định:

- T0: thời điểm sự cố được tuyên bố hoặc thời điểm đội phục hồi nhận nhiệm vụ.
- T1: môi trường phục hồi sẵn sàng nhận dữ liệu.
- T2: dữ liệu đã restore và replay xong.
- T3: kiểm tra integrity và invariant đạt.
- T4: ứng dụng mở thành công ở chế độ phục hồi.
- T5: nghiệp vụ kiểm thử thành công và dịch vụ được tuyên bố sẵn sàng.

RTO thường đo T5 trừ T0. Các mốc trung gian giúp xác định thời gian bị tiêu tốn ở hạ tầng, truyền dữ liệu, giải mã, replay hay xác minh.

Không kết thúc đồng hồ ngay khi lệnh restore trả exit code 0. Nếu ứng dụng chưa mở được store hoặc chưa thể đọc/ghi giao dịch thử nghiệm, dịch vụ chưa phục hồi.

## 5. Chọn phạm vi drill theo cấp độ

Một chương trình diễn tập có thể tăng dần độ khó:

| Cấp độ | Phạm vi | Bằng chứng cần đạt |
| --- | --- | --- |
| 1. File/object | Một file hoặc object được chọn | Restore đúng nội dung và metadata |
| 2. Component | Một segment, snapshot hoặc index | Component được ứng dụng đọc đúng |
| 3. Point-in-time | Backup cộng WAL/log đến mốc chọn | Dữ liệu đúng commit sequence và RPO |
| 4. Full service | Data root, config, key access và ứng dụng | Service hoạt động trong môi trường mới |
| 5. Disaster scenario | Mất host/volume hoặc vùng lưu trữ | Khôi phục theo runbook và đạt RTO/RPO |

Không nên chỉ diễn tập cấp độ 1 rồi kết luận đã chứng minh khả năng disaster recovery. Cấp độ cao hơn kiểm tra thêm dependency, network, identity, key management, DNS, cấu hình và phối hợp giữa các nhóm.

## 6. Môi trường phục hồi phải được cô lập

Restore drill cần một target độc lập để tránh ghi đè dữ liệu đang chạy hoặc làm lộ dữ liệu production.

Một bố trí tham khảo:

~~~text
Production:
  /var/lib/app/data/
  /var/log/app/

Recovery drill:
  /srv/recovery-drills/drill-2026-12-09/
    restored-data/
    restored-config/
    reports/
    evidence/
    temporary/
~~~

Môi trường drill nên có:

- Data root riêng.
- Identity riêng với quyền tối thiểu.
- Network rule ngăn truy cập nhầm endpoint production.
- KMS/test key access được phê duyệt.
- Không dùng chung đường dẫn CURRENT, lock file hoặc manifest đang chạy.
- Quota và giới hạn tài nguyên.
- Cleanup policy sau drill nhưng giữ lại bằng chứng cần thiết.

Không chạy lệnh restore trực tiếp lên production data root để thử. Nếu drill cần dùng dữ liệu production, phải có quy trình phê duyệt, bảo vệ dữ liệu nhạy cảm và kiểm soát truy cập của môi trường phục hồi.

## 7. Dữ liệu backup cần đủ thành phần để phục hồi

Một backup file store không chỉ là tập file segment. Có thể cần:

- Data files và segment.
- Snapshot hoặc checkpoint.
- Manifest xác định generation hiện hành.
- WAL/append-only log cần replay.
- Index hoặc thông tin để rebuild index.
- Schema/format version.
- Commit sequence và transaction boundary.
- Encryption envelope, wrapped DEK và key reference.
- Cấu hình tương thích và phiên bản ứng dụng.
- Metadata về backup chain và catalog.

Nếu thiếu manifest, hệ thống có thể không biết segment nào thuộc cùng một snapshot. Nếu thiếu WAL, các giao dịch sau checkpoint có thể mất. Nếu thiếu key reference hoặc quyền KMS, ciphertext có thể không giải mã được.

Tài liệu backup phải chỉ rõ thành phần nào được sao lưu, thành phần nào được tái tạo và thành phần nào cần lấy từ hệ thống khác.

## 8. Chụp backup nhất quán với ứng dụng

Copy file đang được ghi có thể tạo ra một bộ backup không nhất quán. Ví dụ manifest đã được copy sau khi publish generation mới nhưng một segment mới chưa được copy, hoặc WAL bị cắt giữa record.

Một backup có thể được tạo bằng:

- Quiesce writer trong thời gian ngắn và chụp checkpoint.
- Application-level snapshot hoặc manifest bất biến.
- Filesystem snapshot có semantics crash-consistent, kết hợp WAL replay.
- Generation bất biến cùng commit sequence.
- Backup agent đọc một tập file đã được seal.

Crash-consistent snapshot không tự động đồng nghĩa application-consistent snapshot. Nếu ứng dụng cần nhiều file thay đổi theo một commit, snapshot phải giữ được quan hệ giữa chúng hoặc có log đủ để phục hồi.

Ghi nhận snapshot ID, manifest generation, checkpoint sequence và WAL range vào backup catalog.

## 9. Hiểu chuỗi full, incremental và differential backup

Các chiến lược phổ biến:

| Loại | Nội dung | Phục hồi cần |
| --- | --- | --- |
| Full | Toàn bộ dữ liệu tại một điểm | Bản full và metadata liên quan |
| Incremental | Thay đổi kể từ backup gần nhất | Full nền và toàn bộ incremental theo thứ tự |
| Differential | Thay đổi kể từ full gần nhất | Full nền và differential mới nhất |
| Snapshot generation | Một generation bất biến | Manifest và các object thuộc generation |
| WAL archive | Log giao dịch sau checkpoint | Backup nền và log liên tục đến recovery point |

Incremental tiết kiệm dung lượng và thời gian backup nhưng tăng độ phức tạp của restore. Thiếu một mắt xích có thể khiến cả chuỗi không dùng được.

Recovery drill phải thử khôi phục từ đúng chuỗi mà hệ thống sẽ dùng khi sự cố, không chỉ từ bản full dễ nhất. Catalog nên lưu parent backup ID, range, sequence, digest và dependency.

## 10. Kiểm tra tính liên tục của WAL và commit sequence

Với append-only log hoặc write-ahead log, recovery point phụ thuộc vào log liên tục và record hợp lệ.

Cần kiểm tra:

- Checkpoint sequence của backup nền.
- First/last sequence của mỗi WAL archive.
- Không có khoảng trống sequence ngoài policy.
- Không có record bị cắt mà recovery không thể xử lý.
- Commit marker và checksum hợp lệ.
- Thứ tự replay đúng.
- Recovery dừng đúng tại target sequence hoặc timestamp.

Không chỉ ghép file log theo tên hoặc modification time. Dùng sequence, generation và metadata trong header. Nếu có gap hoặc checksum mismatch, drill phải báo recovery point bị giới hạn và tính lại RPO.

## 11. Manifest và inventory là một phần của backup

Manifest mô tả tập hợp object tạo nên một generation. Một entry có thể ghi:

~~~json
{
  "backupId": "backup-2026-12-09-001",
  "storeId": "orders-main",
  "generationId": "gen-000042",
  "checkpointSequence": 918273,
  "formatVersion": 4,
  "createdAt": "2026-12-09T03:30:00Z",
  "objects": [
    {
      "path": "segments/segment-000017.dat",
      "sizeBytes": 73400320,
      "sha256": "..."
    },
    {
      "path": "indexes/index-000017.dat",
      "sizeBytes": 1048576,
      "sha256": "..."
    }
  ]
}
~~~

Manifest cần được bảo vệ integrity và backup cùng với dữ liệu mà nó mô tả. Inventory nên cho biết object nào full, incremental, WAL, metadata hoặc encryption envelope.

Nếu manifest mất nhưng object còn, có thể cần catalog độc lập hoặc quy trình tái tạo có kiểm chứng. Không suy ra generation từ tên file một cách tùy tiện.

## 12. Kiểm tra checksum trước và sau restore

Checksum giúp phát hiện object bị thiếu hoặc thay đổi trong quá trình backup, truyền tải và restore.

Quy trình:

1. Đọc manifest đã được xác minh.
2. Kiểm tra object có tồn tại và kích thước phù hợp.
3. Tính digest trên backup source.
4. Restore object vào target cô lập.
5. Tính digest trên file đã restore.
6. So sánh với digest trong manifest.
7. Ghi kết quả theo từng object.

Checksum của backup source và restored copy bằng nhau chứng minh byte được sao chép chính xác theo digest đó. Nó chưa chứng minh dữ liệu có cấu trúc hợp lệ hoặc ứng dụng có thể sử dụng.

Nếu manifest không đáng tin cậy, checksum trong manifest cũng có thể bị thay. Bảo vệ manifest bằng chữ ký, HMAC hoặc một catalog integrity boundary độc lập.

## 13. Ví dụ Java xác minh file đã restore

Ví dụ Java 17 dưới đây xác minh một file theo relative path, kích thước và SHA-256. Chạy trên recovery target đã cô lập và không cho process khác sửa file trong lúc xác minh.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record RestoreEntry(
        String relativePath,
        long expectedSize,
        String expectedSha256) {
}

final class RestoreVerifier {
    static void verify(Path configuredRoot, RestoreEntry entry)
            throws IOException {

        if (configuredRoot == null || entry == null
                || entry.relativePath() == null
                || entry.expectedSha256() == null) {
            throw new IllegalArgumentException("Thiếu thông tin xác minh");
        }
        if (entry.relativePath().isBlank() || entry.expectedSize() < 0) {
            throw new IOException("Path hoặc kích thước trong manifest không hợp lệ");
        }
        if (!configuredRoot.isAbsolute()
                || Files.isSymbolicLink(configuredRoot)) {
            throw new IOException("Recovery root không hợp lệ");
        }

        Path root = configuredRoot.toRealPath();
        Path relative = Path.of(entry.relativePath());

        if (relative.isAbsolute()) {
            throw new IOException("Manifest path phải là relative");
        }

        Path candidate = root.resolve(relative).normalize();
        if (!candidate.startsWith(root)) {
            throw new IOException("Manifest path thoát khỏi recovery root");
        }
        if (Files.isSymbolicLink(candidate)
                || !Files.isRegularFile(candidate, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Object thiếu hoặc không phải regular file");
        }

        Path realFile = candidate.toRealPath();
        if (!realFile.startsWith(root)) {
            throw new IOException("Object thực nằm ngoài recovery root");
        }

        long actualSize = Files.size(realFile);
        if (actualSize != entry.expectedSize()) {
            throw new IOException("Kích thước file không khớp");
        }

        final byte[] expectedDigest;
        try {
            expectedDigest = HexFormat.of().parseHex(entry.expectedSha256());
        } catch (IllegalArgumentException invalidHex) {
            throw new IOException("SHA-256 trong manifest không phải hex hợp lệ", invalidHex);
        }
        if (expectedDigest.length != 32) {
            throw new IOException("SHA-256 trong manifest phải có 32 byte");
        }

        byte[] actualDigest = sha256(realFile);
        if (!MessageDigest.isEqual(actualDigest, expectedDigest)) {
            throw new IOException("SHA-256 không khớp");
        }
    }

    private static byte[] sha256(Path file) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("JVM thiếu SHA-256", impossible);
        }

        byte[] buffer = new byte[64 * 1024];
        try (InputStream input = Files.newInputStream(file)) {
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        return digest.digest();
    }
}
~~~

Đây là verifier cho một object, không phải toàn bộ restore engine. Manifest reader phải giới hạn độ dài path, số object, kích thước và định dạng digest trước khi gọi verifier. Target cần read-only hoặc không có writer cạnh tranh để tránh TOCTOU trong lúc hash.

Với file rất lớn, có thể stream digest như ví dụ thay vì nạp toàn bộ vào heap. Với dữ liệu chunked, xác minh cả chunk manifest và cấu trúc tổng thể.

## 14. Giải mã dữ liệu trong recovery environment

Nếu dữ liệu được mã hóa, restore cần cả ciphertext lẫn khả năng truy cập khóa:

- Wrapped DEK.
- KEK ID và key version.
- Encryption context hoặc AAD cần thiết.
- Identity được phép unwrap.
- KMS endpoint/network access.
- Thuật toán và format version tương thích.

Không copy plaintext master key vào backup để làm cho restore dễ hơn. Thay vào đó, recovery identity được cấp quyền tối thiểu để truy cập key service theo quy trình kiểm soát.

Diễn tập phải thử cả tình huống key version cũ đã disable, credential hết hạn hoặc KMS không sẵn sàng. Nếu không giải mã được, ghi rõ đây là blocker về key recovery, không kết luận backup byte bị hỏng.

## 15. Khôi phục cấu hình và phiên bản ứng dụng tương thích

Dữ liệu có thể đúng checksum nhưng ứng dụng không mở được vì thiếu config hoặc code tương thích.

Recovery package cần xác định:

- Phiên bản ứng dụng đã tạo backup.
- Format version của record/segment.
- Schema version và migration cần thiết.
- Cấu hình storage root và filesystem.
- Feature flags ảnh hưởng cách đọc.
- Codec, compression và encryption algorithm.
- Dependency ngoài như KMS, identity, DNS và network.
- Phiên bản tool restore và cách kiểm tra checksum.

Không dùng cấu hình production chứa endpoint ghi thật trong môi trường drill. Dùng config riêng trỏ tới restored-data và dependency test.

Nếu phải chạy migration, ghi rõ migration có thay đổi dữ liệu hay không, có thể chạy lại hay không và cách rollback. Giữ bản restored gốc read-only để có thể lặp lại drill.

## 16. Thứ tự phục hồi một file store

Một thứ tự tổng quát:

~~~text
Cấp recovery environment
        |
        v
Mount target storage riêng
        |
        v
Lấy backup catalog + manifest
        |
        v
Xác minh chuỗi backup và object
        |
        v
Khôi phục data files + metadata
        |
        v
Cấp quyền KMS và giải mã
        |
        v
Replay WAL đến recovery point
        |
        v
Xác minh index / rebuild index
        |
        v
Mở store bằng ứng dụng tương thích
        |
        v
Kiểm tra invariant + smoke test
        |
        v
Tuyên bố recovery ready
~~~

Thứ tự thực tế phụ thuộc kiến trúc. Nếu manifest mã hóa, cần key access sớm hơn. Nếu index có thể rebuild, có thể tạo lại sau khi dữ liệu gốc đã được xác minh. Runbook phải mô tả dependency và điều kiện hoàn thành từng bước.

## 17. Phân biệt restore dữ liệu với rebuild dữ liệu có thể tái tạo

Không phải mọi file đều cần backup.

| Loại | Cách phục hồi |
| --- | --- |
| Dữ liệu gốc | Restore từ backup |
| WAL cần cho RPO | Restore và replay |
| Manifest/checkpoint | Restore hoặc tái tạo theo giao thức đã định nghĩa |
| Index có thể dựng lại | Rebuild từ dữ liệu gốc |
| Cache | Warm lại hoặc bỏ qua |
| Temporary file | Không restore, cleanup sau recovery |
| Audit log bắt buộc | Restore theo retention và integrity policy |

Chỉ coi index hoặc metadata là có thể tái tạo nếu đã có quy trình rebuild được thử nghiệm. Nếu manifest là nguồn sự thật, không được bỏ nó như cache.

Trong drill, đo riêng thời gian restore dữ liệu gốc và thời gian rebuild index. Việc rebuild chậm có thể chi phối RTO dù backup data rất nhanh.

## 18. Point-in-time recovery

Point-in-time recovery (PITR) khôi phục dữ liệu đến một thời điểm hoặc commit sequence được chọn, thay vì chỉ lấy bản backup gần nhất.

Quy trình tổng quát:

1. Chọn full backup/checkpoint trước target.
2. Xác minh chuỗi incremental nếu có.
3. Xác định WAL archive liên tục sau checkpoint.
4. Replay record theo thứ tự.
5. Dừng tại transaction boundary được chọn.
6. Xử lý giao dịch đang dở theo recovery protocol.
7. Ghi recovery marker cho target sequence/time.
8. Xác minh trạng thái ứng dụng và invariant.

Timestamp của file không đủ để chọn PITR point. Dùng commit sequence, transaction ID hoặc timestamp do log protocol ghi nhận. Cần xác định rõ thời gian UTC và cách ánh xạ timestamp sang commit boundary.

Drill phải chứng minh target recovery point nằm trong RPO và không chứa giao dịch sau mốc đã yêu cầu.

## 19. Xác minh tính nhất quán sau replay

Sau restore và WAL replay, cần kiểm tra invariant của storage engine:

- Record sequence không bị trùng hoặc đi lùi.
- Mỗi record có framing và checksum hợp lệ.
- Commit marker tham chiếu tới dữ liệu đã có.
- Manifest trỏ tới segment tồn tại.
- Offset/index nằm trong giới hạn file.
- Snapshot sequence không vượt commit sequence hợp lệ.
- Không có record được xác nhận nhưng thiếu payload.
- Quan hệ giữa các file trong cùng generation còn đúng.

Nếu index được rebuild, so sánh số record, key range và kết quả truy vấn với kỳ vọng từ manifest hoặc audit inventory.

Một lần mở file thành công không đủ. Recovery validator nên có các bước structural validation và application-level validation riêng.

## 20. Kiểm tra nghiệp vụ, không chỉ kiểm tra file

Sau khi ứng dụng mở store, thực hiện smoke test trên môi trường drill:

- Đọc một số record đã biết trước.
- Tìm record theo index và xác minh payload.
- Kiểm tra các giao dịch ở sát recovery point.
- Xác minh không có dữ liệu sau target sequence.
- Thực hiện một write thử trong namespace test nếu môi trường cho phép.
- Đóng và mở lại store để xác minh write thử bền vững.
- Chạy invariant check và đối chiếu số lượng.

Dùng test object hoặc tenant riêng. Không gửi email, webhook, thanh toán hay side effect thật từ môi trường phục hồi.

Nếu ứng dụng chỉ có thể khởi động ở read-only mode trong drill, ghi rõ điều đó; không tuyên bố đã chứng minh write path phục hồi nếu chưa thử.

## 21. Đo RPO thực tế

Tính RPO từ dữ liệu nghiệp vụ cuối cùng được xác minh, không chỉ từ timestamp backup.

Ví dụ:

- Thời điểm sự cố giả lập: 10:00.
- Backup checkpoint: 09:30.
- WAL replay hoàn tất đến commit tương ứng 09:54.
- Giao dịch cuối được xác minh: 09:54.
- RPO thực tế: 6 phút.

Nếu WAL có gap và recovery chỉ đến 09:40, RPO thực tế là 20 phút. Nếu mục tiêu là 15 phút, drill không đạt dù backup job báo thành công.

Cần ghi cả recovery point dự kiến và recovery point thực tế, nguồn dữ liệu dùng để xác định thời điểm và sai số của đồng hồ nếu có.

## 22. Đo RTO thực tế

Báo cáo RTO nên có các mốc:

| Mốc | Thời gian | Khoảng thời gian |
| --- | --- | --- |
| T0: bắt đầu drill | 10:00 | — |
| Recovery environment sẵn sàng | 10:12 | 12 phút |
| Backup và metadata sẵn sàng | 10:20 | 8 phút |
| Restore files hoàn tất | 10:48 | 28 phút |
| WAL replay hoàn tất | 11:03 | 15 phút |
| Validation hoàn tất | 11:18 | 15 phút |
| Ứng dụng sẵn sàng | 11:25 | 7 phút |

Trong ví dụ, RTO là 85 phút nếu T0 là 10:00 và T5 là 11:25. So sánh với mục tiêu đã định trước. Không loại thời gian chờ phê duyệt, cấp quyền hoặc khởi tạo hạ tầng khỏi RTO nếu những bước đó sẽ xảy ra trong sự cố thật.

## 23. Diễn tập các dạng sự cố khác nhau

Một kế hoạch drill cần bao phủ nhiều failure mode:

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Xóa nhầm một file | Khôi phục object mà không ghi đè dữ liệu khác |
| Hỏng một segment | Phục hồi từ backup và replay log |
| Mất manifest | Lấy catalog hoặc metadata dự phòng |
| WAL archive bị thiếu | Phát hiện recovery point bị giới hạn |
| Mất toàn bộ volume | Restore sang storage mới |
| Mất host | Dựng môi trường trên host khác |
| KMS không truy cập được | Quy trình cấp identity/key hoạt động |
| Key version bị disable | Phục hồi theo key governance |
| Backup bị sửa | Integrity verification phát hiện |
| Ransomware giả lập | Lấy bản immutable sạch và cô lập môi trường |
| Schema mới không tương thích | Dùng phiên bản ứng dụng hoặc migration phù hợp |

Không cần mô phỏng phá hủy production để thử các kịch bản này. Dùng bản sao, sandbox, test key và fault injection được kiểm soát.

## 24. Kiểm tra backup immutable và khả năng chống ransomware

Backup immutable giúp ngăn tài khoản bị xâm nhập sửa/xóa bản backup trong thời gian retention. Nhưng immutable không có nghĩa là backup chắc chắn có thể restore.

Drill cần xác minh:

- Recovery identity có thể đọc object immutable.
- Catalog và manifest còn nguyên.
- Backup chain đầy đủ.
- Malware scan hoặc quy trình xác minh nguồn sạch được áp dụng.
- Restore target nằm trong network segment cô lập.
- Credential production bị thu hồi hoặc không được mount vào môi trường drill.
- Bản phục hồi không tự kết nối endpoint ghi production.

Một backup bị mã hóa bởi ransomware hoặc chứa dữ liệu đã hỏng từ trước vẫn có thể được lưu immutable. Cần xác định recovery point sạch và kiểm tra application-level integrity.

## 25. Bảo vệ dữ liệu nhạy cảm trong recovery drill

Bản restore có thể chứa toàn bộ dữ liệu production. Vì vậy môi trường drill cần:

- Quyền truy cập theo danh sách người tham gia.
- Mã hóa storage và network.
- Audit truy cập.
- Mask hoặc anonymize dữ liệu nếu không cần dữ liệu thật.
- Cấm public endpoint.
- Tách secret và credential của production.
- Chính sách xóa môi trường drill sau khi giữ bằng chứng cần thiết.
- Không đưa plaintext vào log hoặc báo cáo.

Nếu dùng dữ liệu đã anonymize, phải bảo đảm quá trình biến đổi không làm mất các đặc tính cần kiểm thử, ví dụ quan hệ record, kích thước dữ liệu hoặc phân bố khóa.

## 26. Runbook phục hồi phải có thể làm theo

Runbook cần đủ cụ thể để người trực không phải đoán:

- Điều kiện kích hoạt recovery.
- Người có quyền tuyên bố sự cố và phê duyệt.
- Backup ID/recovery point cần dùng.
- Vị trí catalog và manifest.
- Storage target và mount options.
- KMS identity, key ID/version và quy trình cấp quyền.
- Lệnh restore và replay theo thứ tự.
- Cách xác minh checksum, record count và invariant.
- Cách mở ứng dụng ở recovery mode.
- Cách ngăn traffic ghi nhầm production.
- Tiêu chí đạt RPO/RTO.
- Cách chuyển dịch vụ hoặc rollback.
- Liên hệ và escalation khi một dependency thất bại.

Không ghi secret trực tiếp vào runbook. Dùng secret manager hoặc quy trình cấp credential có audit.

Runbook phải có version và ngày kiểm tra gần nhất. Một tài liệu chưa từng được dùng trong drill không phải bằng chứng rằng quy trình có thể thực hiện.

## 27. Bằng chứng và báo cáo sau drill

Mỗi lần diễn tập nên tạo một report bất biến hoặc được bảo vệ integrity, gồm:

- Drill ID, thời điểm, người tham gia và kịch bản.
- Backup ID, generation và recovery point.
- Phiên bản ứng dụng, schema và công cụ restore.
- Môi trường target và cấu hình liên quan.
- Số object dự kiến, đã restore, thiếu hoặc lỗi.
- Checksum/integrity results.
- Kết quả giải mã và key access.
- WAL replay range và sequence cuối.
- Invariant và business smoke test.
- RPO/RTO thực tế so với mục tiêu.
- Các bước thủ công hoặc dependency bị chậm.
- Findings, owner và due date.

Không chỉ lưu ảnh chụp màn hình của job SUCCESS. Giữ log có cấu trúc, report, manifest đã dùng và kết quả kiểm tra có thể tái lập; loại bỏ secret và plaintext khỏi bằng chứng.

## 28. Metrics theo dõi khả năng phục hồi

Một số chỉ số hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| backup_last_success_timestamp | Lần backup thành công gần nhất |
| backup_chain_verified | Chuỗi backup đã được kiểm tra |
| restore_drill_last_success_timestamp | Lần restore drill đạt gần nhất |
| restore_objects_expected | Số object dự kiến |
| restore_objects_verified | Số object đã xác minh |
| restore_checksum_failures_total | Số object sai checksum |
| restore_key_access_failures_total | Lỗi truy cập khóa |
| restore_wal_replay_sequence | Sequence replay cuối |
| restore_rpo_seconds | RPO thực tế |
| restore_rto_seconds | RTO thực tế |
| restore_validation_failures_total | Lỗi validation |
| restore_drill_findings_open | Số finding chưa xử lý |

Không dùng một metric duy nhất như backup_last_success để đại diện cho recoverability. Cần theo dõi cả độ mới của backup, tính liên tục của chain, key availability và kết quả restore gần nhất.

## 29. Lịch diễn tập và xử lý finding

Tần suất drill phụ thuộc mức độ quan trọng và tốc độ thay đổi của hệ thống. Một kế hoạch tham khảo:

- Hàng tuần: tự động kiểm tra inventory, checksum mẫu và tính liên tục của backup chain.
- Hàng tháng: restore một tập object hoặc component.
- Hàng quý: full restore trên môi trường cô lập và đo RPO/RTO.
- Sau thay đổi lớn: diễn tập lại khi đổi format, encryption, KMS policy, backup provider hoặc recovery runbook.
- Hàng năm hoặc theo yêu cầu: diễn tập disaster scenario có nhiều nhóm tham gia.

Mỗi finding cần có mức độ nghiêm trọng, owner, hạn xử lý và bằng chứng đóng. Nếu drill thất bại, không chỉ chạy lại đến khi xanh; cần tìm nguyên nhân gốc và xác minh biện pháp khắc phục bằng một drill mới.

## 30. Checklist trước khi tuyên bố khả năng phục hồi đã được chứng minh

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Có RPO/RTO được định nghĩa không? | Mục tiêu và cách đo rõ |
| Drill có target cô lập không? | Không ghi đè production |
| Backup có nhất quán không? | Snapshot/manifest/checkpoint hợp lệ |
| Backup chain có đầy đủ không? | Full/incremental/WAL liên tục |
| Manifest/catalog có sẵn không? | Inventory và generation được xác minh |
| Khóa mã hóa có truy cập được không? | Unwrap và decrypt thành công |
| Object có checksum đúng không? | Source/restore digest khớp |
| WAL replay có đúng điểm không? | Sequence và transaction boundary hợp lệ |
| Schema/format có tương thích không? | Ứng dụng mở được store |
| Invariant dữ liệu có đạt không? | Structural và business validation |
| Ứng dụng có hoạt động không? | Smoke test đọc/ghi theo scope |
| RPO/RTO thực tế có đạt không? | Có timestamp và report |
| Runbook có thể làm theo không? | Người trực thực hiện được |
| Findings có owner và due date không? | Có theo dõi đến khi đóng |
| Đã diễn tập nhiều failure mode chưa? | Có bằng chứng theo cấp độ |

Backup job thành công chỉ chứng minh một tác vụ đã chạy xong theo logic của nó. Diễn tập phục hồi kiểm tra cả chuỗi từ backup catalog, manifest, dữ liệu, WAL, khóa mã hóa và cấu hình đến khi ứng dụng có thể phục vụ nghiệp vụ. Khi đo RPO/RTO thực tế, xác minh integrity và invariant, chạy trong môi trường cô lập và theo dõi findings đến khi khắc phục, tổ chức mới có bằng chứng đáng tin cậy rằng dữ liệu có thể được phục hồi khi sự cố xảy ra.
