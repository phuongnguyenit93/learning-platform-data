# Xác định phạm vi dữ liệu, manifest, nhật ký và khóa cần sao lưu

Một bản backup chỉ hữu ích khi nó chứa đủ thành phần để dựng lại đúng trạng thái đã commit của ứng dụng. Sao chép riêng file snapshot có thể làm mất các transaction mới hơn còn nằm trong journal. Sao chép dữ liệu đã mã hóa mà không giữ được khóa giải mã có thể khiến backup không thể phục hồi. Sao chép các file dữ liệu nhưng thiếu manifest, schema version hoặc cấu hình format cũng có thể khiến chương trình không biết phải mở file nào và diễn giải byte ra sao.

Với ứng dụng Java lưu trữ bền vững bằng tệp, phạm vi backup phải được xác định từ mô hình storage: file nào là nguồn sự thật, file nào là dữ liệu dẫn xuất, committed watermark nằm ở đâu, manifest tham chiếu generation nào, journal chứa transaction nào, và khóa mã hóa được quản lý ở hệ thống nào. Bản backup phải đại diện cho một read view nhất quán tại một điểm commit xác định, kể cả khi ứng dụng vẫn đang chạy.

Bài viết này hướng dẫn lập backup inventory, phân biệt storage manifest với backup manifest, xác định snapshot/journal/index/metadata cần sao lưu, quản lý khóa mã hóa và cấu hình phục hồi, cùng cách tạo bản backup có checksum và kiểm thử khả năng restore.

## 1. Mục tiêu của backup scope

Backup scope trả lời bốn câu hỏi:

1. **Dữ liệu nào phải có?** Bao gồm payload, transaction log, metadata và mọi dependency cần để đọc lại dữ liệu.
2. **Dữ liệu thuộc thời điểm nào?** Xác định generation, committed sequence và transaction boundary.
3. **Cần thông tin gì để diễn giải?** Bao gồm format/schema version, cấu hình codec, key reference và layout.
4. **Phục hồi bằng cách nào?** Xác định thứ tự restore, journal replay, index rebuild, key access và validation.

Một backup hoàn chỉnh không nhất thiết phải chứa mọi file trong storage directory. Nó phải chứa mọi file được read view tại backup point tham chiếu, cộng các dependency cần để giải mã, xác minh và phục hồi read view đó.

### 1.1. Phân biệt nguồn sự thật và dữ liệu dẫn xuất

| Thành phần | Vai trò | Chính sách backup |
|---|---|---|
| Snapshot đã commit | Trạng thái nền tại một sequence/checkpoint. | Bắt buộc nếu được dùng làm điểm bắt đầu restore. |
| Journal/WAL đã commit | Các transaction sau snapshot. | Bắt buộc đến committed watermark đã chọn. |
| Commit metadata | Chứng minh transaction nào hoàn tất và thứ tự commit. | Bắt buộc nếu không được nhúng đầy đủ trong journal. |
| Storage manifest | Chỉ ra generation, snapshot, segment và watermark hiện hành. | Bắt buộc hoặc phải có bản đóng băng tương đương trong backup manifest. |
| Index | Dữ liệu dẫn xuất giúp lookup nhanh. | Có thể backup để giảm thời gian restore; nếu rebuild được thì không phải nguồn sự thật. |
| Bloom filter/cache | Tăng tốc truy vấn. | Thường có thể bỏ và dựng lại. |
| Temp file chưa publish | Output dở dang hoặc orphan. | Thường không thuộc backup hợp lệ. |
| Cleanup/compaction intent | Trạng thái công việc nền. | Chỉ cần nếu restore phải tiếp tục workflow; nếu không, cần quy tắc khởi tạo lại an toàn. |
| Encryption key material | Cho phép giải mã payload. | Phải có quy trình khôi phục key riêng và được kiểm thử. |
| Schema/format metadata | Cho biết cách parse và migrate dữ liệu. | Bắt buộc ở dạng version/capability hoặc có thể tái tạo chính xác từ artifact được lưu giữ. |
| Configuration/ACL | Xác định đường dẫn, permission và chính sách đọc. | Backup phần cần thiết để phục hồi, tránh sao chép secret không cần thiết. |

Không đánh đồng “có thể rebuild” với “không quan trọng”. Index có thể không cần cho correctness nhưng nếu thiếu, restore có thể mất nhiều giờ để rebuild. Ghi rõ thành phần nào là required, optional để tăng tốc, hoặc được tái tạo.

## 2. Lập inventory cho storage root

Trước khi viết backup job, hãy lập danh mục file và vai trò của từng file. Không suy luận chỉ từ extension hoặc tên thư mục; manifest và format header mới là nguồn mô tả có thẩm quyền.

Ví dụ một storage root:

~~~text
data/
  current.manifest
  manifests/
    manifest-0042.json
  generations/
    gen-0042/
      snapshot-0042.dat
      index-0042.idx
      journal/
        segment-0098.log
        segment-0099.log
      metadata/
        commit-state.bin
  active/
    journal-active.log
  locks/
    writer.lock
  tmp/
    snapshot-0043.tmp
~~~

Trong ví dụ này, current.manifest trỏ đến generation 42. Snapshot và journal segment đã seal trong generation là dữ liệu bất biến. journal-active.log có thể vẫn đang được ghi. writer.lock phục vụ đồng bộ liên process. snapshot-0043.tmp là output chưa publish.

Backup không được tùy tiện copy toàn bộ thư mục tại một thời điểm rồi giả định các file thuộc cùng một trạng thái. Nó cần xác định current manifest, committed sequence, active journal boundary và các file mà manifest tham chiếu.

### 2.1. Nhóm file theo vai trò

Hãy phân loại ít nhất:

- **Authoritative data:** snapshot, journal, event log, transaction commit records.
- **Reference metadata:** storage manifest, generation catalog, segment map, checkpoint metadata.
- **Derived data:** index, bloom filter, cache, lookup table có thể rebuild.
- **Runtime coordination:** lock file, PID file, heartbeat, lease và trạng thái process.
- **Transient artifacts:** temp file, partial output, compaction đang chạy.
- **Recovery dependencies:** schema registry, codec configuration, encryption key reference, ACL và format documentation.

Nhóm file runtime coordination không mặc nhiên thuộc backup. Một lock file đang tồn tại không có nghĩa restore phải khôi phục trạng thái “đang bị khóa”; thường cần khởi động process mới và thiết lập lock mới. Nếu file lease có ý nghĩa về mặt dữ liệu hoặc fencing epoch, hãy backup phần epoch/metadata cần thiết theo protocol, không copy trạng thái OS lock đang giữ.

### 2.2. Backup inventory nên có gì?

Mỗi entry trong inventory nên ghi:

| Trường | Mục đích |
|---|---|
| Relative path | Vị trí tương đối trong backup. |
| Role | Snapshot, journal, manifest, index, key metadata... |
| Required | Bắt buộc phục hồi hay chỉ tăng tốc. |
| Generation | Generation chứa file. |
| Format/schema version | Cách parse nội dung. |
| Size | Đối chiếu khi copy/restore. |
| Checksum | Xác minh tính toàn vẹn. |
| Sequence range | Khoảng dữ liệu mà journal/segment chứa. |
| Encryption key reference | Khóa cần để giải mã, không phải plaintext key. |
| Source identity | File/generation identity để tránh nhầm file cùng tên. |

Inventory phải được tạo từ manifest đã xác minh, không phải từ một directory scan không phân biệt file tạm và file hiện hành.

## 3. Snapshot, journal và committed watermark

Snapshot là trạng thái đã checkpoint tại một sequence C. Journal chứa các transaction sau checkpoint. Một backup cần ghi rõ snapshot nào được chọn và journal nào phải replay để đạt trạng thái nhất quán.

~~~text
Snapshot at sequence 500
       |
       +-- segment 501..650
       +-- segment 651..800
       +-- active journal through committed sequence 827
                                      |
                                      v
                           Backup consistency point = 827
~~~

Nếu backup chỉ lấy snapshot sequence 500 mà không lấy journal 501..827, các update đã commit sau snapshot sẽ bị mất khi restore. Nếu copy cả active journal đến EOF vật lý, backup có thể chứa transaction dở dang hoặc byte chưa commit.

### 3.1. Committed sequence khác file size

Không dùng Files.size() làm committed watermark. File có thể chứa:

- Record đã append nhưng chưa có commit marker.
- Transaction nhiều record mới ghi được một phần.
- Byte được ghi vào buffer hoặc page cache nhưng chưa force theo durability policy.
- Tail bị cắt do crash.

Committed watermark phải được xác định bởi journal/transaction protocol: commit marker hợp lệ, sequence liên tục theo quy tắc và durability contract được thỏa mãn.

### 3.2. Những gì cần lấy từ journal

Backup phải giữ đủ:

- Segment chứa các transaction đã commit sau snapshot.
- Record framing và checksum để recovery scan.
- Commit marker hoặc transaction status metadata.
- Sequence/transaction ID và ordering information.
- Schema/event version của từng record nếu version có thể khác nhau.
- Encryption/compression metadata cần giải mã.
- Journal segment header và footer nếu chúng chứa sequence range hoặc seal status.

Nếu journal chia nhiều segment, backup manifest phải mô tả chính xác segment nào liên tiếp và segment cuối được chốt ở sequence nào. Không lấy một segment cũ và một segment mới tùy ý nếu thiếu phần ở giữa.

### 3.3. WAL chưa commit có cần backup không?

Thông thường backup logical chỉ cần dữ liệu đã commit đến consistency point. Tail chưa commit không được áp dụng khi restore. Có thể giữ raw tail để forensic/debug nếu policy yêu cầu, nhưng phải phân loại rõ là uncommitted/incomplete và không replay như dữ liệu hợp lệ.

Nếu storage protocol cần một phần metadata của transaction đang mở để recovery, hãy mô tả dependency đó riêng. Không biến toàn bộ active file thành dữ liệu đã commit chỉ vì nó nằm trong thư mục journal.

## 4. Storage manifest và backup manifest

Hai loại manifest có vai trò khác nhau.

**Storage manifest** mô tả read view hiện hành của ứng dụng: generation, snapshot, journal segments, index và committed watermark.

**Backup manifest** mô tả một artifact backup cụ thể: consistency point, danh sách file đã sao lưu, checksum, size, key reference, format version và dependency chain.

Backup manifest nên là một tài liệu độc lập, bất biến sau khi backup được publish. Không dùng current storage manifest đang thay đổi làm catalog duy nhất cho backup lịch sử.

### 4.1. Ví dụ storage manifest

~~~json
{
  "manifestVersion": 3,
  "generation": "gen-0042",
  "containerFormatVersion": 2,
  "snapshot": {
    "path": "generations/gen-0042/snapshot-0042.dat",
    "schemaVersion": 5,
    "sequence": 500,
    "sha256": "..."
  },
  "journalSegments": [
    {
      "path": "generations/gen-0042/journal/segment-0098.log",
      "firstSequence": 501,
      "lastCommittedSequence": 650,
      "sealed": true,
      "sha256": "..."
    },
    {
      "path": "generations/gen-0042/journal/segment-0099.log",
      "firstSequence": 651,
      "lastCommittedSequence": 800,
      "sealed": true,
      "sha256": "..."
    }
  ],
  "committedSequence": 800,
  "index": {
    "path": "generations/gen-0042/index-0042.idx",
    "formatVersion": 4,
    "sourceSequence": 800,
    "rebuildable": true
  }
}
~~~

Đây là ví dụ cấu trúc minh họa. Storage manifest thực tế cần bao gồm active journal hoặc segment tail nếu có committed update sau sequence 800. Không được suy ra committedSequence từ file size.

### 4.2. Ví dụ backup manifest

~~~json
{
  "backupFormatVersion": 1,
  "backupId": "backup-2026-12-09T040000Z",
  "createdAt": "2026-12-09T04:00:00Z",
  "consistencyPoint": {
    "storageGeneration": "gen-0042",
    "snapshotSequence": 500,
    "committedSequence": 827
  },
  "sourceManifest": {
    "path": "source-manifest-at-827.json",
    "sha256": "..."
  },
  "files": [
    {
      "path": "source-manifest-at-827.json",
      "role": "storage-manifest",
      "size": 4096,
      "sha256": "...",
      "manifestVersion": 3
    },
    {
      "path": "snapshot-0042.dat",
      "role": "snapshot",
      "size": 123456789,
      "sha256": "...",
      "schemaVersion": 5
    },
    {
      "path": "segment-0098.log",
      "role": "journal",
      "firstSequence": 501,
      "lastCommittedSequence": 650,
      "size": 345678,
      "sha256": "..."
    },
    {
      "path": "segment-0099-sealed.log",
      "role": "journal",
      "firstSequence": 651,
      "lastCommittedSequence": 800,
      "size": 456789,
      "sha256": "..."
    },
    {
      "path": "segment-0100-sealed.log",
      "role": "journal",
      "firstSequence": 801,
      "lastCommittedSequence": 827,
      "size": 12345,
      "sha256": "..."
    }
  ],
  "crypto": {
    "algorithm": "AES-256-GCM",
    "keyProvider": "company-kms",
    "keyId": "storage-prod-key",
    "keyVersion": "17"
  }
}
~~~

Ví dụ backup manifest giả định writer đã commit và seal thêm segment 0100 sau storage manifest minh họa ở mục trước. Vì vậy, backup source manifest được đóng băng tại sequence 827 và được lưu thành source-manifest-at-827.json. Backup manifest phải khớp file thực tế trong artifact. Nếu manifest nói journal kết thúc ở 827 nhưng inventory chỉ chứa dữ liệu đến 800, backup không hợp lệ. Nếu checksum hoặc size sai, không publish backup như một restore point hoàn chỉnh.

Trong ví dụ này, commit marker và transaction status được nhúng trong journal segment nên không có commit-state.bin riêng trong inventory. Nếu implementation lưu commit metadata ở file riêng, file đó phải được thêm vào danh sách required cùng checksum và generation tương ứng.

### 4.3. Publish backup manifest sau cùng

Quy trình thường là:

1. Tạo thư mục backup tạm với backup ID duy nhất.
2. Copy tất cả file đã pin từ source generation.
3. Verify size và checksum từng file.
4. Ghi backup manifest vào file tạm.
5. Force file và metadata cần thiết theo platform.
6. Đổi tên manifest tạm thành tên cuối.
7. Publish backup catalog/pointer sau khi toàn bộ artifact hợp lệ.

Nếu crash trước bước cuối, thư mục tạm là backup chưa hoàn tất và không được liệt kê như restore point hợp lệ. Nếu crash sau publish, recovery có thể xác minh manifest và tiếp tục cập nhật catalog idempotently.

Checksum trong manifest giúp phát hiện byte bị thay đổi khi copy hoặc lưu trữ, nhưng không tự xác thực nguồn gốc nếu kẻ tấn công có thể sửa cả file lẫn manifest. Nếu threat model bao gồm sửa/xóa backup có chủ đích, hãy ký backup manifest trên canonical representation hoặc dùng catalog/HMAC được bảo vệ bằng key riêng. Signing key cần recovery path riêng và không nên dùng chung với data encryption key.

## 5. Xác định consistency point khi ứng dụng đang chạy

Backup online cần một điểm cắt nhất quán giữa snapshot, journal, manifest và index. Copy từng file trong khi writer tiếp tục thay đổi có thể tạo ra tổ hợp file chưa từng tồn tại cùng nhau.

### 5.1. Cách 1: quiesce writer trong thời gian ngắn

1. Ngăn nhận transaction mới hoặc chờ transaction đang chạy hoàn tất.
2. Force journal theo durability contract.
3. Chốt committed sequence C.
4. Seal/rotate active journal.
5. Ghi storage manifest trỏ đến snapshot và segment đến C.
6. Force và publish manifest.
7. Resume writer vào segment mới sau C.
8. Backup các file immutable đã được pin.

Đây là cách dễ hiểu nhưng pause writer có thể ảnh hưởng latency. Thời gian quiesce chỉ nên bao gồm thao tác chốt boundary và rotate cần thiết; copy file lớn nên thực hiện sau khi đã có nguồn bất biến.

### 5.2. Cách 2: immutable generation và journal rotation

Với generation-based storage, writer có thể tiếp tục hoạt động:

1. Pin storage manifest hiện tại.
2. Chốt committed watermark C bằng commit protocol.
3. Rotate active journal để writer append vào segment mới.
4. Seal segment cũ đến C.
5. Giữ snapshot và các segment đã seal bất biến.
6. Copy các file đã pin sang backup.
7. Ghi backup manifest với C.
8. Sau khi backup hoàn tất, release pin.

Nếu có update C+1 trở đi, chúng thuộc segment mới và không nằm trong backup consistency point này. Backup kế tiếp sẽ bao gồm chúng.

### 5.3. Cách 3: filesystem/volume snapshot

Filesystem hoặc volume snapshot có thể tạo một view nhất quán ở cấp storage, nhưng cần hiểu semantics của nền tảng:

- Snapshot có crash consistency hay application consistency?
- Có đảm bảo nhiều volume được snapshot cùng thời điểm không?
- Cache/page cache và write ordering được xử lý thế nào?
- Snapshot có chứa mọi file thuộc cùng transaction?
- Có thể export snapshot sang nơi lưu backup độc lập không?

Crash-consistent snapshot chỉ tương đương trạng thái sau một crash bất ngờ. Recovery journal phải có khả năng xử lý transaction tail chưa hoàn tất. Nếu cần application-consistent backup, phối hợp với storage commit protocol trước khi yêu cầu snapshot.

### 5.4. Không tạo consistency bằng cách copy theo thứ tự tên file

Copy snapshot trước rồi journal sau không tự đảm bảo nhất quán. Writer có thể rotate journal hoặc publish manifest giữa hai lần copy. Backup cần pin một manifest/generation và committed watermark trước khi copy, rồi xác minh mọi file vẫn thuộc source identity đã pin.

## 6. Những file nào phải có trong backup?

### 6.1. Snapshot

Backup snapshot được chọn làm base:

- Snapshot file và header/footer.
- Snapshot schema/container format version.
- Checksum hoặc block checksums.
- Snapshot sequence/checkpoint.
- Compression/encryption metadata.
- External dictionary hoặc codec parameter nếu cần decode.

Nếu snapshot được chia thành nhiều shard/partition, backup manifest phải ghi đủ shard và mapping partition-to-file. Thiếu một shard có thể khiến toàn bộ state không thể dựng lại.

### 6.2. Journal/WAL

Backup journal cần đủ segment liên tục từ snapshot sequence đến consistency point:

- Segment header và sequence range.
- Committed records và commit markers.
- Transaction IDs.
- Schema/event version.
- Checksums.
- Segment seal/footer.
- Encryption key reference.

Nếu journal segment được mã hóa bằng key khác nhau qua từng giai đoạn rotation, backup cần giữ reference tới mọi key version cần để giải mã các segment đó.

### 6.3. Commit metadata và checkpoint

Nếu commit sequence, transaction status hoặc checkpoint nằm trong file riêng, hãy backup chúng cùng manifest. Không lấy checkpoint mới hơn snapshot/journal đã copy. Một checkpoint metadata không khớp file data có thể khiến recovery bỏ qua transaction cần thiết.

Nếu commit marker được nhúng trong journal, ghi rõ điều đó trong backup format để restore không mong đợi một file commit log riêng.

### 6.4. Index

Index có hai lựa chọn:

| Lựa chọn | Khi phù hợp |
|---|---|
| Backup index | Index lớn, rebuild lâu, restore time quan trọng; index có checksum/source generation rõ. |
| Bỏ index và rebuild | Index là dữ liệu dẫn xuất, có thể tạo lại hoàn toàn từ snapshot+journal trong giới hạn RTO. |

Nếu backup index, phải lưu index format version, key schema, source generation và watermark. Index parse được nhưng được tạo từ generation khác vẫn có thể trả offset sai. Nếu không backup index, restore plan cần mô tả cách rebuild và xác minh index mới khớp source.

### 6.5. Manifest và catalog

Backup cần giữ:

- Storage manifest đóng băng tại consistency point.
- Backup manifest riêng.
- Backup catalog hoặc metadata để tìm artifact.
- Format version của từng manifest.
- Generation identity và committed watermark.
- Checksum của manifest.

Không chỉ backup current pointer. Một pointer có thể trỏ tới file path tương đối; nếu thiếu file được tham chiếu, restore không thể mở dữ liệu.

## 7. Khóa cần sao lưu: phân biệt khóa mã hóa và lock file

Trong file persistence, từ “khóa” có thể chỉ hai thứ hoàn toàn khác nhau:

1. **Khóa mật mã (encryption key):** cần để giải mã backup hoặc dữ liệu storage.
2. **Khóa đồng bộ (file/process lock):** dùng để ngăn nhiều process ghi/xóa cùng tài nguyên.

Hai loại có chính sách backup khác nhau.

### 7.1. Encryption key và key reference

Nếu snapshot/journal được mã hóa, backup phải có cách khôi phục key material:

- Key provider/KMS identity.
- Key ID và key version.
- Thuật toán và tham số cần để giải mã.
- Wrapped data encryption key nếu kiến trúc dùng envelope encryption.
- Quy trình cấp quyền cho môi trường disaster recovery.
- Key rotation history đủ để giải mã backup cũ.
- Quy trình escrow/recovery được kiểm soát.

Không lưu plaintext master key cạnh backup data. Nếu key nằm trong KMS, backup manifest lưu reference và version; KMS/escrow phải có backup, redundancy và quyền truy cập phục hồi độc lập.

### 7.2. Envelope encryption

Một mô hình phổ biến:

~~~text
Plaintext data
     |
     v
Data Encryption Key (DEK)
     |
     +---- encrypt data ----> Ciphertext in snapshot/journal
     |
     v
Key Encryption Key (KEK) in KMS
     |
     v
Wrapped DEK stored with data metadata
~~~

Backup chứa ciphertext và wrapped DEK. Khi restore, service cần quyền dùng KEK tương ứng để unwrap DEK. Nếu KEK đã bị xóa hoặc key version bị disable, backup có thể tồn tại nhưng không giải mã được.

### 7.3. Key rotation

Nếu key được rotate, dữ liệu cũ có thể vẫn mã hóa bằng key version trước. Backup cần giữ tất cả key version còn cần cho retention/restore horizon. Chỉ xóa key cũ sau khi:

- Không còn online file cần key đó.
- Không còn backup restore point hợp lệ cần key đó.
- Không còn replica/archive/legal hold cần giải mã.
- Đã xác minh migration/re-encryption hoàn tất.

Không rotate key chỉ bằng cách cập nhật key ID trong manifest. Nếu payload chưa được re-encrypt, metadata phải tiếp tục chỉ đúng key version đã mã hóa payload.

### 7.4. File lock có cần backup không?

File lock của FileChannel.lock() là trạng thái đồng bộ runtime do hệ điều hành/provider quản lý; nó không phải dữ liệu nghiệp vụ cần restore. File path dùng làm lock sentinel có thể tồn tại trên đĩa, nhưng backup không nên khôi phục trạng thái “đang bị khóa” hoặc coi file sentinel là bằng chứng process cũ còn sống.

Khi restore:

- Dừng các process đang truy cập storage đích.
- Kiểm tra và xử lý stale PID/lease metadata theo protocol.
- Tạo/giữ lock file ổn định nếu ứng dụng yêu cầu tên lock file cố định.
- Lấy lock mới trước khi cho writer hoạt động.
- Tạo fencing epoch mới nếu storage dùng lease/fencing.

Nếu file lock metadata chứa generation/epoch có ý nghĩa correctness, backup phần metadata logic đó theo format riêng; không backup kernel lock ownership.

## 8. Cấu hình và metadata cần để đọc lại backup

Dữ liệu byte chưa đủ. Restore có thể cần:

- Java/runtime compatibility hoặc danh sách JDK tối thiểu.
- Container format và record schema version.
- Parser/upcaster version hoặc artifact release hỗ trợ các schema đó.
- Compression codec và dictionary version.
- Encryption algorithm, nonce/tag layout và key references.
- Byte order, record framing và maximum record size.
- Character encoding/charset.
- Partition/shard layout.
- Path layout và naming rules.
- Permission/owner/ACL cần thiết.
- Feature flags ảnh hưởng cách diễn giải dữ liệu.
- Time zone/locale chỉ khi format lịch sử thực sự phụ thuộc chúng.

Không backup secret trong file cấu hình dạng plaintext chỉ để tiện restore. Hãy backup secret reference, quyền truy cập và quy trình cấp secret trong môi trường khôi phục.

### 8.1. Schema và parser compatibility

Backup cũ có thể chứa record schema mà binary mới không còn hỗ trợ. Lưu:

- Format version của container.
- Schema/event version trong record hoặc manifest.
- Minimum reader version/capabilities.
- Release artifact hoặc migration tool có thể đọc version cũ.
- Hash/version của parser và codec cần dùng.

Không chỉ lưu phiên bản ứng dụng hiện tại. Một backup được tạo từ nhiều năm trước có thể cần parser cũ hoặc migration trung gian.

### 8.2. Filesystem metadata

Tùy yêu cầu triển khai, backup có thể cần:

- POSIX permissions/owner/group.
- Windows ACL.
- File attributes cần thiết.
- Directory hierarchy.
- Symlink target nếu layout cho phép symlink.
- Sparse file hoặc extended attributes nếu format phụ thuộc.

Không phục hồi symlink tùy tiện từ một backup không tin cậy. Kiểm tra path để không cho file trong backup ghi ra ngoài restore root.

## 9. Full, incremental và differential backup

### 9.1. Full backup

Full backup chứa toàn bộ file cần để dựng một consistency point độc lập:

- Snapshot base.
- Journal segment đến watermark.
- Manifest và metadata.
- Key references và recovery configuration.
- Index nếu chọn backup index.

Ưu điểm là restore đơn giản và ít phụ thuộc chuỗi backup trước. Nhược điểm là dung lượng và thời gian copy lớn.

### 9.2. Incremental backup

Incremental backup chứa thay đổi kể từ backup gần nhất:

- Journal segment mới.
- Snapshot/delta mới nếu có.
- Manifest mới.
- Metadata/key reference mới.

Restore cần full backup nền cộng tất cả incremental theo thứ tự. Backup manifest phải ghi parent backup ID và sequence range để phát hiện thiếu mắt xích.

### 9.3. Differential backup

Differential backup chứa thay đổi kể từ full backup gần nhất. Restore cần full backup và differential mới nhất. Dung lượng differential thường tăng theo thời gian cho đến full backup tiếp theo.

### 9.4. Journal archiving/continuous backup

Có thể archive sealed journal segment liên tục và định kỳ tạo full snapshot. Điều này giảm RPO, nhưng backup catalog cần:

- Sequence liên tục.
- Segment ID duy nhất.
- Checksum.
- Encryption key reference.
- Retention/expiry.
- Dependency tới base snapshot.

Không xóa segment nguồn ngay khi upload thành công nếu remote artifact chưa được verify và catalog commit. Giữ local retention đủ để retry khi remote upload lỗi.

## 10. RPO, RTO và backup retention quyết định scope

Backup scope phải đáp ứng mục tiêu vận hành:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất theo thời gian/sequence.
- **RTO (Recovery Time Objective):** thời gian tối đa để dịch vụ phục hồi.

Ví dụ:

| Mục tiêu | Hệ quả với backup design |
|---|---|
| RPO 24 giờ | Có thể chấp nhận full backup mỗi ngày nếu mọi dependency nhất quán. |
| RPO 5 phút | Cần journal archive thường xuyên hoặc replication/continuous backup. |
| RTO 4 giờ | Có thể rebuild index nếu thời gian đo được nằm trong giới hạn. |
| RTO 15 phút | Có thể cần backup index, snapshot gần đây và restore song song. |
| Giữ backup 90 ngày | Phải giữ key version, parser và schema tương thích trong cùng horizon. |

Đừng chọn lịch backup chỉ theo lịch dễ vận hành. Hãy đo tốc độ tăng dữ liệu, thời gian copy, tốc độ restore, thời gian rebuild index và thời gian replay journal.

### 10.1. Retention và dependency chain

Nếu incremental backup phụ thuộc full backup cũ, không xóa full backup khi còn incremental hợp lệ cần nó. Backup catalog cần dependency graph hoặc parent ID rõ ràng. Khi hết hạn một node, xác định các artifact con có thể bị ảnh hưởng.

### 10.2. Backup immutable/offline

Để chống xóa nhầm hoặc ransomware:

- Giữ ít nhất một bản backup ngoài failure domain của storage chính.
- Dùng immutable/object lock hoặc quyền ghi hạn chế nếu nền tảng hỗ trợ.
- Tách credentials backup khỏi credentials ứng dụng.
- Mã hóa backup khi lưu và khi truyền.
- Giám sát backup job và verify job bằng danh tính riêng.
- Kiểm thử restore từ bản backup độc lập, không chỉ từ local copy.

## 11. Java: copy một file bất biến và xác minh checksum

Ví dụ sau copy một file đã được pin và không thay đổi trong suốt thao tác. Nó ghi vào tên tạm, force nội dung file đích, so sánh SHA-256, rồi đổi tên thành artifact cuối. Chỉ publish backup manifest sau khi mọi file đã được copy và verify.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

static String sha256(Path path)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}

static String copyVerified(Path source, Path destination)
        throws IOException, NoSuchAlgorithmException {
    Path parent = destination.toAbsolutePath().getParent();
    Files.createDirectories(parent);

    Path temporary = parent.resolve(
            destination.getFileName() + ".tmp-" + UUID.randomUUID());

    try {
        Files.copy(source, temporary);
        try (FileChannel output = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            output.force(true);
        }

        long sourceSize = Files.size(source);
        long copiedSize = Files.size(temporary);
        if (sourceSize != copiedSize) {
            throw new IOException("Backup copy size mismatch");
        }

        String sourceHash = sha256(source);
        String copiedHash = sha256(temporary);
        if (!MessageDigest.isEqual(
                sourceHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                copiedHash.getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
            throw new IOException("Backup copy checksum mismatch");
        }

        Files.move(temporary, destination, StandardCopyOption.ATOMIC_MOVE);
        return copiedHash;
    } catch (IOException | NoSuchAlgorithmException failure) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ dùng HexFormat, có từ Java 17. destination nên là tên duy nhất trong thư mục backup tạm. Nếu filesystem không hỗ trợ ATOMIC_MOVE, không tự động giả định fallback move có cùng semantics; hãy dùng protocol publish phù hợp với provider và chỉ công bố backup sau khi xác minh artifact cuối. Force file không nhất thiết force directory entry sau rename trên mọi provider; nếu yêu cầu durability qua mất điện, cần kiểm tra và xử lý directory metadata theo nền tảng triển khai.

Quan trọng: source phải bất biến hoặc được pin trong suốt lúc tính hash và copy. Nếu source thay đổi giữa hai lần đọc, checksum source và checksum bản copy có thể không đại diện cho cùng một version. Trong thực tế, có thể tính hash ngay trên luồng copy rồi so với checksum đã ghi trong storage manifest của file immutable.

### 11.1. Kiểm tra checksum khi restore

Khi restore, kiểm tra:

- File có tồn tại và đúng size.
- SHA-256 khớp backup manifest.
- Path nằm dưới restore root.
- File role và format version được hỗ trợ.
- Encryption key reference có thể truy cập.
- Sequence range liên tục và khớp consistency point.

Không parse hoặc publish read view trước khi các file bắt buộc vượt qua integrity verification.

## 12. Quy trình tạo backup có consistency point

Một workflow tổng quát:

1. Lấy storage manifest hiện tại và xác minh checksum.
2. Pin generation và chọn committed sequence C.
3. Rotate/seal active journal để cố định tail đến C.
4. Xác định snapshot base và toàn bộ segment cần replay đến C.
5. Xác định key references, schema/codec versions và config dependencies.
6. Copy file immutable vào backup staging.
7. Verify size/checksum/sequence của từng file.
8. Tạo backup manifest với backup ID, C, file inventory và key references.
9. Force và publish backup manifest/catalog.
10. Release source generation pin.
11. Chạy verify độc lập và ghi kết quả.

Nếu bất kỳ file required nào không copy hoặc verify được, backup không được đánh dấu hoàn tất. Có thể giữ staging để retry hoặc dọn theo policy, nhưng không tạo catalog entry trỏ tới backup thiếu file.

### 12.1. Backup nhiều file phải có một điểm cắt chung

Snapshot, journal, index và manifest không thể được chọn độc lập. Ví dụ index được tạo ở sequence 900 nhưng backup chỉ lấy journal đến 850; index có thể chứa offset đến record chưa nằm trong backup. Hoặc snapshot sequence 1000 nhưng journal lại bắt đầu ở 950; replay có thể áp dụng event hai lần.

Backup manifest phải mô tả quan hệ:

- Snapshot sequence C0.
- Journal bắt đầu ở C0+1 (hoặc theo quy tắc overlap/replay đã định nghĩa).
- Journal kết thúc tại C1.
- Index source watermark không vượt C1 và generation khớp.
- Backup consistency point là C1.

Nếu index là rebuildable, có thể bỏ qua để tránh phụ thuộc này và rebuild sau restore.

## 13. Restore: dùng manifest để dựng lại read view

Restore nên thực hiện trong một thư mục đích mới hoặc staging directory. Không ghi đè storage hiện hành trước khi dữ liệu đã được xác minh.

Trình tự:

1. Đọc backup manifest và kiểm tra format version.
2. Xác minh backup ID, parent chain nếu là incremental.
3. Kiểm tra file inventory, path, size và checksum.
4. Xác minh key provider/key version có thể giải mã.
5. Khôi phục snapshot và journal segment theo đúng sequence.
6. Đọc snapshot bằng parser tương thích và validate.
7. Replay journal đến backup consistency point.
8. Rebuild hoặc restore index có source watermark phù hợp.
9. Chạy structural/content/business validation.
10. Ghi storage manifest mới cho restored generation.
11. Force và publish current pointer theo commit protocol.
12. Chỉ mở writer sau khi restore generation đã được xác minh.

Nếu restore vào cùng storage root, giữ backup source bất biến và tạo generation mới. Nếu restore sang máy khác, cần map path, permission, key access và filesystem capability phù hợp.

### 13.1. Không restore runtime lock state

Trước khi mở writer:

- Dừng hoặc fence mọi process cũ có thể còn ghi storage.
- Lấy lock mới theo protocol.
- Tạo lease/epoch mới.
- Kiểm tra không có writer khác đang dùng cùng storage root.
- Xác minh manifest hiện hành sau khi đã nắm quyền writer.

Không khôi phục PID file hoặc kernel lock ownership từ backup. PID có thể đã được dùng bởi process khác sau reboot; lock state cũ không đại diện cho process đang sống.

### 13.2. Restore incremental chain

Với incremental backup, restore theo thứ tự parent:

~~~text
Full backup F
      |
      v
Incremental I1
      |
      v
Incremental I2
      |
      v
Incremental I3
      |
      v
Target committed sequence
~~~

Mỗi incremental phải có parent ID, source generation và sequence range. Nếu thiếu I2, không được nối I1 trực tiếp với I3 trừ khi format xác nhận I3 là cumulative hoặc có cơ chế phát hiện gap.

## 14. Kiểm thử backup và restore

Backup job thành công không chứng minh restore thành công. Chỉ một lần restore định kỳ mới phát hiện thiếu key, parser cũ, manifest sai, journal gap hoặc permission không đúng.

| Kiểm thử | Kết quả cần xác minh |
|---|---|
| Verify file inventory | Mọi file required tồn tại, đúng size và checksum. |
| Verify manifest | Generation, snapshot và sequence ranges khớp. |
| Journal gap test | Restore từ chối khi thiếu segment/sequence. |
| Missing key test | Restore báo rõ key ID/version không khả dụng. |
| Old schema test | Reader/migration tool hiểu backup cũ. |
| Index omitted test | Index rebuild thành công trong RTO. |
| Crash during backup | Staging không bị nhận nhầm là backup hoàn tất. |
| Crash after manifest publish | Backup catalog có thể recovery idempotently. |
| Restore to empty root | Dựng được read view từ backup độc lập. |
| Restore to another host | Path, permission, codec và key access hoạt động. |
| Point-in-time restore | Dừng đúng committed sequence yêu cầu. |
| Application validation | Count, invariants và business checks đạt. |

### 14.1. Đo RTO thực tế

Ghi thời gian từng bước:

- Download/copy backup.
- Verify checksum.
- Khôi phục key access.
- Parse snapshot.
- Replay journal.
- Rebuild index.
- Validate và publish.

Nếu index rebuild chiếm 80% RTO, backup index có thể đáng giá. Nếu copy index làm backup lớn hơn nhiều mà rebuild chỉ mất vài phút, bỏ index có thể hợp lý hơn.

### 14.2. Diễn tập restore

Chạy restore drill trên môi trường cách ly theo lịch. Dùng bản backup độc lập, key provider có quyền phục hồi thực tế và phiên bản ứng dụng/parser tương thích. Không chỉ test restore trên cùng máy còn giữ cache hoặc file nguồn.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ backup snapshot | Mất transaction sau checkpoint. | Backup journal đến committed watermark. |
| Copy journal đến EOF | Có thể đưa transaction dở dang vào restore. | Dùng commit marker và committed sequence. |
| Copy từng file khi writer đang thay đổi | Backup chứa tổ hợp generation không nhất quán. | Pin immutable generation hoặc quiesce/rotate. |
| Backup current pointer mà thiếu manifest/file references | Không dựng được read view. | Backup storage manifest và inventory đầy đủ. |
| Bỏ key version cũ sau rotation | Backup cũ không giải mã được. | Giữ key recovery trong retention horizon. |
| Lưu plaintext master key cạnh backup | Tăng nguy cơ lộ dữ liệu. | KMS/escrow và wrapped DEK. |
| Backup lock file như trạng thái đang khóa | Restore có thể bị kẹt hoặc hiểu sai process state. | Tạo lock/lease mới khi restore. |
| Bỏ index mà không đo rebuild | RTO vượt mục tiêu. | Benchmark restore và quyết định backup/rebuild. |
| Xóa full backup khi incremental còn phụ thuộc | Chuỗi backup không thể restore. | Quản lý parent/dependency chain. |
| Đánh dấu backup complete trước manifest cuối | Restore thấy artifact thiếu file. | Publish manifest/catalog sau cùng. |
| Chỉ verify checksum, không restore thử | Không phát hiện thiếu parser/key/config. | Restore drill định kỳ. |

## 16. Checklist xác định backup scope

- [ ] Đã lập inventory file theo role và source-of-truth/derived.
- [ ] Đã xác định storage manifest và generation được pin.
- [ ] Có snapshot sequence/checkpoint rõ ràng.
- [ ] Có committed watermark; không suy ra từ file size.
- [ ] Journal segment liên tục từ snapshot đến consistency point.
- [ ] Commit marker/transaction metadata được backup hoặc nằm trong journal.
- [ ] Backup manifest liệt kê path, role, size, checksum và sequence range.
- [ ] Index được backup hoặc có rebuild plan đáp ứng RTO.
- [ ] Schema/container/codec version và parser compatibility được giữ.
- [ ] Encryption key ID/version và KMS recovery path đã xác minh.
- [ ] Key rotation history còn đủ cho backup retention.
- [ ] Không backup plaintext master key cạnh data.
- [ ] Phân biệt lock file runtime với encryption key.
- [ ] Không restore kernel lock/PID state; tạo lock/epoch mới.
- [ ] Config, permission/ACL và directory layout cần thiết đã được xác định.
- [ ] Temp/orphan/cache được phân loại rõ, không copy mù quáng.
- [ ] Backup online dùng immutable generation, journal rotation hoặc snapshot protocol.
- [ ] Backup manifest được publish sau khi mọi file required đã verify.
- [ ] Incremental chain có parent ID và sequence range.
- [ ] Có bản backup ngoài failure domain và retention phù hợp.
- [ ] Restore drill kiểm tra checksum, key, schema, journal replay và business invariants.
- [ ] RPO/RTO được đo bằng dữ liệu thực tế.

## Kết luận

Phạm vi backup của file persistence phải được xác định từ read view đã commit, không phải từ danh sách file tình cờ có trong thư mục. Snapshot cung cấp base state; journal/commit metadata đưa state đến committed watermark; storage manifest mô tả generation và file references; backup manifest đóng băng inventory, checksum, format version và consistency point. Index có thể backup để giảm RTO hoặc rebuild nếu đã chứng minh được chi phí.

Nếu dữ liệu được mã hóa, backup cần key ID/version và một quy trình KMS/escrow có thể phục hồi, kể cả key cũ sau rotation. File lock runtime không phải encryption key và không nên restore như trạng thái khóa đang được giữ. Hãy pin generation, rotate/seal journal, copy file bất biến, verify rồi publish backup manifest sau cùng. Cuối cùng, đo RPO/RTO và diễn tập restore từ bản backup độc lập; chỉ khi phục hồi thành công với đủ data, manifest, journal, schema, config và key thì backup mới có giá trị vận hành.
