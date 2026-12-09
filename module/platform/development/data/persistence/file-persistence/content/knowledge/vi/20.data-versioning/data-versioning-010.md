# Lập kế hoạch quay lại phiên bản trước cùng giới hạn tương thích

Nâng cấp ứng dụng có thể thay đổi cách đọc, ghi và tổ chức dữ liệu trên đĩa. Một phiên bản mới có thể thêm trường vào record, đổi cách mã hóa, tạo index mới, thay manifest hoặc chuyển dữ liệu sang layout khác. Nếu bản phát hành gặp lỗi, việc triển khai lại binary cũ chưa chắc đủ để khôi phục dịch vụ: binary cũ có thể không đọc được dữ liệu mới, không hiểu journal mới hoặc ghi đè mất thông tin mà phiên bản mới đã tạo.

Vì vậy, rollback phải được lập kế hoạch cùng với migration. Cần biết phiên bản ứng dụng nào có thể đọc và ghi định dạng dữ liệu nào, thay đổi nào có thể đảo ngược, dữ liệu nào phải giữ lại, và điều kiện nào cho phép chuyển lại generation trước. Một kế hoạch an toàn phân biệt **rollback ứng dụng** với **rollback dữ liệu**, giữ lại bằng chứng và backup, đồng thời kiểm tra tương thích trước khi thay đổi con trỏ dữ liệu.

Bài học này áp dụng cho lưu trữ bền vững bằng tệp trong Java. Nội dung tập trung vào ma trận tương thích reader/writer, version metadata, migration theo giai đoạn, immutable generation, downgrade gate, backup/restore, giới hạn mất dữ liệu và kiểm thử rollback trước khi phát hành.

## 1. Phân biệt các loại phiên bản

Một hệ thống lưu trữ tệp có nhiều loại version độc lập:

| Version | Mô tả | Ví dụ |
|---|---|---|
| Application version | Phiên bản binary hoặc service | 2.4.0 |
| Manifest version | Cấu trúc của manifest/CURRENT | 3 |
| Record schema version | Cấu trúc payload của từng record | 5 |
| Storage layout version | Cách tổ chức thư mục, segment hoặc blob | 2 |
| Journal version | Framing và record type của journal | 4 |
| Index version | Cấu trúc index dẫn xuất | 7 |
| Encryption/key version | Thuật toán hoặc key ID dùng để bảo vệ dữ liệu | key-2026-02 |

Không gộp tất cả thành một số version duy nhất. Có thể nâng application version mà không đổi record schema; cũng có thể đổi manifest format trong khi payload record giữ nguyên.

Mỗi loại version cần quy tắc tương thích và migration riêng. Ví dụ, phiên bản ứng dụng mới có thể đọc record schema 4 và 5 nhưng chỉ ghi schema 5. Khi rollback binary cũ chỉ đọc được schema 4, dữ liệu schema 5 có thể làm binary cũ không khởi động được.

## 2. Rollback ứng dụng khác rollback dữ liệu

Hai hành động này giải quyết hai vấn đề khác nhau:

| Hành động | Điều thay đổi | Rủi ro chính |
|---|---|---|
| Rollback ứng dụng | Binary/service trở về bản phát hành trước | Binary cũ không tương thích với dữ liệu hiện hành |
| Rollback dữ liệu | CURRENT/manifest chuyển về snapshot cũ hoặc restore backup | Mất các ghi đã commit sau snapshot cũ |
| Rollback cấu hình | Feature flag hoặc config trở về giá trị cũ | Cấu hình cũ không phù hợp schema mới |
| Rollback index | Rebuild hoặc chọn index version cũ | Index không khớp generation dữ liệu |
| Rollback encryption | Chuyển lại key/format cũ | Key cũ có thể đã bị thu hồi hoặc không còn truy cập |

Nếu binary cũ vẫn đọc và ghi an toàn với schema mới, có thể chỉ cần rollback ứng dụng. Nếu không, cần migration ngược, compatibility adapter hoặc restore dữ liệu.

Không tự động đổi CURRENT về generation cũ chỉ vì deployment binary mới bị rollback. Generation cũ có thể không chứa các giao dịch đã được xác nhận sau khi nâng cấp. Chuyển pointer ngược sẽ làm những giao dịch đó biến mất khỏi namespace hiện hành dù các file vẫn còn trên đĩa.

## 3. Xác định compatibility theo reader và writer

Tương thích phải xét cả khả năng đọc và ghi:

- Reader compatibility: ứng dụng có thể parse và hiểu dữ liệu đã tồn tại không?
- Writer compatibility: ứng dụng có thể ghi dữ liệu mà các phiên bản cần chạy tiếp theo vẫn đọc được không?
- Round-trip compatibility: đọc rồi ghi lại có bảo toàn field chưa hiểu không?
- Operational compatibility: ứng dụng có hiểu manifest, journal, lock và recovery metadata không?

Một phiên bản có thể đọc schema mới nhưng khi ghi lại làm mất field lạ. Vì vậy, “đọc được” chưa đủ để kết luận tương thích.

## 4. Ma trận tương thích giữa phiên bản

Ví dụ một lần nâng cấp từ ứng dụng V1 sang V2:

| Reader/Writer | Schema 1 | Schema 2 |
|---|---|---|
| V1 reader | Đọc được | Không đọc được |
| V1 writer | Ghi schema 1 | Không được phép ghi schema 2 |
| V2 reader | Đọc được nếu có adapter | Đọc được |
| V2 writer | Có thể ghi schema 1 trong giai đoạn expand | Ghi schema 2 |

Ma trận này chỉ là ví dụ. Dự án phải xác nhận bằng test thực tế, bao gồm manifest, journal, index, record payload và recovery. Không suy ra khả năng tương thích chỉ từ việc code mới có nhánh parser cho schema cũ.

Với triển khai rolling, có thể đồng thời tồn tại V1 và V2. Trong khoảng đó, writer phải tạo định dạng mà mọi reader đang hoạt động đều hiểu. Nếu V2 bắt đầu ghi schema 2 ngay khi một instance V1 vẫn chạy, instance V1 có thể lỗi khi đọc dữ liệu mới.

## 5. Phân loại thay đổi schema

| Loại thay đổi | Khả năng tương thích thường gặp | Cách lập kế hoạch |
|---|---|---|
| Thêm field optional có default | Thường backward-compatible nếu parser bỏ qua field lạ | Giữ default ổn định và test round-trip |
| Thêm field bắt buộc | Có thể phá reader cũ | Dùng expand/contract hoặc version mới |
| Đổi tên field | Thường breaking nếu không có alias | Đọc cả tên cũ/mới trong giai đoạn chuyển tiếp |
| Xóa field | Có thể làm mất dữ liệu khi rollback | Giữ field trong thời gian rollback window |
| Đổi kiểu dữ liệu | Thường breaking | Tạo field mới, migrate và xác minh |
| Đổi enum value | Reader cũ có thể từ chối | Quy định unknown-value policy |
| Đổi encoding | Có thể làm parser cũ đọc sai bytes | Ghi rõ encoding và version |
| Đổi layout thư mục | Có thể phá đường dẫn hard-code | Dùng manifest và adapter |
| Đổi encryption key | Cần key cũ để đọc backup | Giữ key lifecycle tương thích |

Một thay đổi chỉ được xem là tương thích nếu mọi phiên bản cần hỗ trợ có thể xử lý nó theo đúng semantics, không chỉ parse được cú pháp.

## 6. Metadata tương thích trong manifest

Manifest nên ghi version định dạng và giới hạn reader:

~~~json
{
  "manifestVersion": 3,
  "generation": "gen-000120",
  "recordSchemaVersion": 5,
  "storageLayoutVersion": 2,
  "journalVersion": 4,
  "indexVersion": 7,
  "minReaderVersion": 2,
  "requiredFeatures": [
    "record-checksum-v2",
    "sequence-epoch"
  ],
  "optionalFeatures": [
    "compressed-segment"
  ],
  "parentGeneration": "gen-000119"
}
~~~

Ý nghĩa:

- manifestVersion: parser của manifest cần hỗ trợ version này.
- recordSchemaVersion: schema của payload record.
- storageLayoutVersion: layout vật lý.
- journalVersion và indexVersion: version của các thành phần dẫn xuất hoặc recovery.
- minReaderVersion: phiên bản reader tối thiểu theo contract của storage.
- requiredFeatures: tính năng reader bắt buộc phải hiểu.
- optionalFeatures: tính năng có thể bỏ qua an toàn nếu format cho phép.

Không đánh dấu một field là optional chỉ vì nó không bắt buộc về cú pháp. Nếu bỏ qua field đó làm thay đổi kết quả nghiệp vụ, nó là required feature.

## 7. Kiểm tra tương thích trước khi mở kho

Ứng dụng nên từ chối mở dữ liệu nếu manifest yêu cầu reader version cao hơn khả năng hiện tại hoặc chứa required feature chưa được hỗ trợ:

~~~java
import java.io.IOException;
import java.util.Set;

record StoreManifest(
        int manifestVersion,
        int recordSchemaVersion,
        int minReaderVersion,
        Set<String> requiredFeatures) {
    StoreManifest {
        requiredFeatures = Set.copyOf(requiredFeatures);
    }
}

static void verifyReadable(
        StoreManifest manifest,
        int supportedManifestVersion,
        int readerVersion,
        int supportedRecordSchema,
        Set<String> supportedFeatures) throws IOException {

    if (manifest.manifestVersion() > supportedManifestVersion) {
        throw new IOException("Manifest version chưa được hỗ trợ");
    }
    if (manifest.recordSchemaVersion() > supportedRecordSchema) {
        throw new IOException("Record schema mới hơn reader");
    }
    if (readerVersion < manifest.minReaderVersion()) {
        throw new IOException("Reader version thấp hơn minReaderVersion");
    }

    Set<String> unknownRequired =
            new java.util.HashSet<>(manifest.requiredFeatures());
    unknownRequired.removeAll(supportedFeatures);
    if (!unknownRequired.isEmpty()) {
        throw new IOException(
                "Thiếu required features: " + unknownRequired);
    }
}
~~~

Ví dụ dùng record, yêu cầu Java 16 trở lên. Trong ứng dụng thật, supportedManifestVersion, supportedRecordSchema và supportedFeatures phải được khai báo bởi binary đang chạy; không lấy chúng từ chính manifest cần kiểm tra.

Không tự động bỏ qua manifest version mới. Parser có thể hiểu một phần file nhưng không hiểu semantics của field mới, dẫn tới recovery hoặc commit sai.

## 8. Đặt compatibility contract cho từng release

Mỗi release nên có một contract dễ kiểm tra:

| Thuộc tính | Giá trị cần xác định |
|---|---|
| Formats readable | Các manifest, record, journal và index version có thể đọc |
| Formats writable | Các version mà release có thể tạo |
| Minimum reader | Reader version thấp nhất được phép mở generation |
| Downgrade target | Phiên bản ứng dụng có thể rollback trực tiếp |
| Migration direction | Reversible, forward-only hoặc cần restore |
| Required features | Tính năng bắt buộc để hiểu dữ liệu |
| Rollback window | Thời gian giữ tương thích và artifact cũ |
| Data loss limit | RPO hoặc số giao dịch tối đa có thể mất nếu restore |

Contract phải được review trước khi triển khai. Nếu release thay đổi journal hoặc manifest, cần test recovery bằng cả binary mới và binary cũ theo ma trận đã định.

## 9. Ưu tiên migration theo mô hình expand-contract

Expand-contract giảm nguy cơ binary cũ không đọc được dữ liệu mới:

~~~text
Phase 1: EXPAND
  - thêm field hoặc file mới theo cách cũ có thể bỏ qua
  - reader mới hiểu cả format cũ và mới
  - writer vẫn ghi format tương thích cũ

Phase 2: MIGRATE
  - chuyển dữ liệu theo batch
  - kiểm tra checksum và record count
  - giữ field/file cũ

Phase 3: SWITCH
  - bật tính năng mới sau compatibility gate
  - quan sát dữ liệu và lỗi

Phase 4: CONTRACT
  - ngừng ghi format cũ
  - chỉ xóa field/file cũ sau khi rollback window kết thúc
~~~

Nếu cần rollback trong phase 1 hoặc 2, binary cũ vẫn có thể đọc dữ liệu. Sau phase 4, rollback có thể cần migration ngược hoặc restore backup.

Không chạy contract ngay sau khi migration kỹ thuật hoàn tất. Chỉ xóa field cũ khi đã qua thời gian rollback, đã xác minh backup và đã chấp thuận rằng downgrade trực tiếp không còn được hỗ trợ.

## 10. Thêm field theo cách có thể rollback

Giả sử schema cũ có:

~~~json
{
  "id": "A-100",
  "name": "Account A"
}
~~~

Schema mới muốn thêm trạng thái:

~~~json
{
  "id": "A-100",
  "name": "Account A",
  "status": "ACTIVE"
}
~~~

Một kế hoạch tương thích:

1. V1 tiếp tục đọc id và name, bỏ qua field không biết nếu parser hỗ trợ.
2. V2 đọc status nếu có; nếu thiếu thì dùng default có ý nghĩa.
3. Trong giai đoạn rolling, V2 vẫn ghi schema cũ hoặc dual-write theo contract đã test.
4. Chỉ khi mọi instance cũ đã dừng mới bật ghi status bắt buộc.
5. Giữ đường fallback cho bản ghi cũ trong rollback window.

Nếu V1 parser từ chối unknown field, việc thêm field không tương thích. Khi đó phải dùng file phụ, versioned path hoặc nâng cấp toàn bộ reader trước khi writer bắt đầu ghi schema mới.

## 11. Xóa hoặc đổi field là thay đổi có rủi ro cao

Không xóa field ngay khi phiên bản mới không còn dùng nó. Binary cũ có thể vẫn cần field đó nếu phải rollback.

Một lộ trình:

1. V2 bắt đầu đọc field cũ và field mới.
2. V2 ghi cả hai trong thời gian chuyển tiếp nếu có thể giữ semantics nhất quán.
3. Chạy backfill field mới và xác minh.
4. Theo dõi không còn reader hoặc consumer phụ thuộc field cũ.
5. Qua rollback window và có backup đã kiểm thử.
6. V3 mới ngừng ghi field cũ.
7. Chỉ release sau nữa mới xóa field cũ khỏi dữ liệu.

Nếu hai field không thể đồng bộ hai chiều, phải xác định field nào là nguồn chân lý trong từng phase. Tránh để mỗi phiên bản ghi một field khác nhau mà không có quy tắc hòa giải.

## 12. Dual-read và dual-write

Dual-read cho phép phiên bản mới hiểu dữ liệu cũ và mới:

~~~text
read new field if present
otherwise read old field
otherwise use documented default
~~~

Dual-write ghi cả biểu diễn cũ và mới trong giai đoạn tương thích. Tuy nhiên, dual-write chỉ an toàn khi có quy tắc xác định giá trị hai field tương đương và cùng được commit như một đơn vị.

Rủi ro:

- Một lần ghi thành công field mới nhưng thất bại field cũ.
- Hai writer khác version ghi hai giá trị không đồng nhất.
- Rollback binary cũ ghi field cũ nhưng không cập nhật field mới.
- Backfill chạy song song với request và ghi đè giá trị mới hơn.

Nếu dùng nhiều file, đặt cả hai biểu diễn trong cùng generation/manifest hoặc dùng transaction journal để công bố đồng thời. Không xem hai lệnh Files.write riêng lẻ là một dual-write nguyên tử.

## 13. Migration phải có version và checkpoint

Migration dài nên có trạng thái bền vững:

~~~json
{
  "migrationId": "schema-4-to-5",
  "fromVersion": 4,
  "toVersion": 5,
  "state": "RUNNING",
  "lastCompletedPartition": 17,
  "startedAt": "2026-12-09T04:00:00Z",
  "inputGeneration": "gen-000119",
  "candidateGeneration": "gen-000120"
}
~~~

Checkpoint cần:

- Migration ID và from/to version.
- Input generation bất biến.
- Candidate generation.
- Partition hoặc cursor cuối đã xử lý.
- Số record đã đọc/ghi.
- Checksum hoặc summary để xác minh batch.
- Trạng thái RUNNING, PREPARED, COMMITTED hoặc FAILED.

Checkpoint chỉ được cập nhật sau khi batch tương ứng đã được ghi và xác minh. Nếu checkpoint đi trước dữ liệu, restart có thể bỏ qua phần chưa ghi. Nếu dữ liệu đi trước checkpoint, migration có thể chạy lại batch; vì vậy thao tác phải idempotent.

## 14. Migration idempotent

Một migration idempotent có thể chạy lại mà không làm hỏng kết quả. Các cách:

- Ghi output vào đường dẫn xác định theo migration ID và source record ID.
- Dùng CREATE_NEW rồi xác minh file đã tồn tại có đúng digest.
- Ghi candidate generation bất biến.
- Lưu cursor sau khi output đã force.
- Không cộng dồn giá trị nếu retry có thể áp dụng phép cộng lần hai.
- Ghi migration marker cùng generation được commit.

Không dựa vào việc “migration chỉ chạy một lần”. Process có thể dừng sau khi dữ liệu đã ghi nhưng trước khi checkpoint được cập nhật.

## 15. Khi nào migration có thể đảo ngược?

Migration reversible khi có phép biến đổi ngược có thể khôi phục chính xác thông tin cũ. Ví dụ, thêm field mới với default mà vẫn giữ nguyên field cũ thường có thể rollback. Xóa field, làm tròn số, gộp hai giá trị hoặc chuyển đổi mất thông tin thường không reversible.

| Thay đổi | Khả năng đảo ngược |
|---|---|
| Thêm field optional, giữ nguyên dữ liệu cũ | Thường có thể |
| Tạo index dẫn xuất mới | Có thể rebuild hoặc bỏ |
| Chuyển JSON sang binary nhưng giữ source | Có thể nếu giữ source và mapping |
| Đổi kiểu có mất độ chính xác | Có thể không |
| Xóa field nguồn | Không nếu không còn backup |
| Gộp nhiều record thành một mà không giữ provenance | Khó hoặc không thể |
| Rotate encryption key nhưng giữ key cũ | Có thể đọc lại trong thời gian giữ key |
| Thay đổi semantics nghiệp vụ | Có thể cần compensation thay vì reverse migration |

Đánh dấu migration là reversible chỉ khi có code reverse, dữ liệu cần thiết và test round-trip. Một bản backup không làm migration trở thành reversible tự động; restore backup là một chiến lược phục hồi riêng và có thể mất các ghi mới.

## 16. Giữ generation trước trong rollback window

Nếu storage dùng immutable generation:

~~~text
CURRENT -> gen-119

Upgrade:
  create gen-120
  migrate and verify
  publish CURRENT -> gen-120

Rollback window:
  retain gen-119
  retain gen-120
  keep old reader compatibility
~~~

Giữ generation cũ cho tới khi:

- Reader đang sử dụng nó đã kết thúc.
- Backup mới đã xác minh.
- Migration được chấp nhận và qua rollback window.
- Không còn pointer backup hoặc transaction journal tham chiếu.
- Chính sách retention cho phép cleanup.

Giữ thư mục cũ không đủ nếu blob dùng chung bị garbage collection xóa. Với content-addressed storage, GC phải đánh dấu blob từ tất cả generation, backup và reader pin còn sống.

## 17. Rollback ứng dụng mà giữ nguyên dữ liệu mới

Đây là phương án ưu tiên khi binary cũ tương thích:

1. Dừng hoặc drain writer theo quy trình triển khai.
2. Xác minh manifest hiện hành và format version.
3. Kiểm tra binary cũ có đọc được manifest, record, journal và index không.
4. Nếu index chỉ là cache, chuẩn bị rebuild bằng binary cũ.
5. Triển khai binary cũ.
6. Chạy startup compatibility check và recovery.
7. Mở readiness sau khi xác minh.
8. Theo dõi lỗi parse, unknown field, journal và checksum.

Không chuyển CURRENT về generation trước nếu dữ liệu mới vẫn hợp lệ và binary cũ có thể đọc nó. Cách này giữ lại các giao dịch đã commit trong lúc phiên bản mới chạy.

## 18. Rollback dữ liệu bằng cách chuyển CURRENT

Nếu cần quay về generation trước, pointer có thể trỏ lại manifest cũ:

~~~text
CURRENT -> gen-120

Rollback data pointer:
  verify gen-119 and all referenced blobs
  freeze writes
  record rollback intent
  publish CURRENT -> gen-119
  verify pointer and manifest
  record rollback completion
~~~

Thao tác này làm namespace hiện hành trở lại nội dung gen-119. Mọi ghi chỉ có trong gen-120 sẽ không còn xuất hiện trong snapshot hiện hành. Chúng vẫn có thể còn trên đĩa nhưng bị loại khỏi đường đọc.

Chỉ dùng pointer rollback khi:

- Đã xác định rõ các ghi sau gen-119 có thể bị loại bỏ hoặc đã được replay nơi khác.
- Đã đóng băng writer và xác minh không có commit mới chen vào.
- Manifest cũ và tất cả blob còn đầy đủ.
- Có audit record cho quyết định rollback.
- Đã xác định cách xử lý journal và index đi cùng generation.

Không chuyển pointer đơn thuần để sửa lỗi ứng dụng nếu chưa đánh giá mất dữ liệu.

## 19. Dữ liệu phát sinh sau snapshot cũ

Giả sử gen-119 được tạo lúc 10:00 và gen-120 được công bố lúc 10:15. Từ 10:15 đến 11:00, ứng dụng ghi thêm nhiều giao dịch vào gen-120 hoặc các generation hậu duệ. Nếu lúc 11:00 chuyển CURRENT về gen-119, các giao dịch sau 10:00 biến mất khỏi namespace đang hoạt động.

Trước rollback dữ liệu, cần chọn một trong các cách:

- Chấp nhận mất các ghi sau snapshot theo RPO đã được phê duyệt.
- Replay journal hoặc event log từ watermark của gen-119 tới watermark hiện tại.
- Chạy reverse migration để chuyển dữ liệu mới về schema cũ.
- Xuất các bản ghi mới sang vùng staging, kiểm tra rồi import vào generation rollback.
- Giữ dữ liệu mới trong nhánh riêng để đối soát sau.

Replay chỉ an toàn nếu log đầy đủ, sequence liên tục hoặc có skip marker hợp lệ, event ID ổn định và phép áp dụng idempotent. Không replay bằng cách sao chép file theo thời gian sửa đổi.

## 20. Freeze writes trước khi rollback dữ liệu

Một quy trình rollback pointer cần ngăn writer thay đổi base trong lúc chuyển:

1. Đưa service vào maintenance hoặc read-only.
2. Chờ request ghi đang chạy hoàn tất.
3. Lấy stable exclusive lock giữa các process.
4. Ghi rollback intent vào journal và force.
5. Đọc lại CURRENT và xác minh generation hiện hành.
6. Xác minh target generation cùng manifest/blob.
7. Kiểm tra RPO và các giao dịch sau target.
8. Publish pointer rollback.
9. Đọc lại CURRENT và xác minh.
10. Rebuild index/cache theo target generation.
11. Ghi rollback completion và nhả lock.
12. Chỉ mở ghi sau khi kiểm tra xong.

Nếu process dừng giữa bước publish và completion record, recovery đối chiếu CURRENT với rollback intent để xác định pointer đã chuyển hay chưa. Không chạy rollback lần hai với một transaction ID mới khi kết quả lần trước chưa rõ.

## 21. Backup và restore là một kế hoạch khác

Backup dùng để phục hồi khi generation hiện hành hoặc dữ liệu gốc bị hỏng. Backup cần bao gồm:

- Manifest và pointer cần thiết.
- Mọi blob/segment mà manifest tham chiếu.
- Journal hoặc checkpoint cần cho recovery.
- Schema và migration metadata.
- Encryption key hoặc hướng dẫn truy cập key.
- Version ứng dụng và công cụ restore đã được kiểm thử.

Một bản backup chỉ có manifest nhưng thiếu blob không thể khôi phục. Một bản backup có file nhưng thiếu key mã hóa cũng có thể không đọc được.

Restore nên thực hiện vào một root riêng, xác minh checksum và manifest, chạy recovery trong vùng đó, sau đó mới chuyển dịch vụ sang root đã xác minh. Không ghi đè trực tiếp kho đang hoạt động bằng bản backup chưa kiểm tra.

## 22. RPO, RTO và giới hạn mất dữ liệu

Kế hoạch rollback phải ghi rõ:

- RPO (Recovery Point Objective): lượng dữ liệu tối đa có thể mất, thường biểu diễn bằng thời gian hoặc sequence.
- RTO (Recovery Time Objective): thời gian tối đa để phục hồi dịch vụ.
- Rollback window: khoảng thời gian còn hỗ trợ quay lại binary hoặc schema cũ.
- Data retention: thời gian giữ generation, journal, backup và encryption key.

Ví dụ:

| Mục tiêu | Giá trị ví dụ |
|---|---|
| RPO | Tối đa 5 phút ghi nhận dữ liệu |
| RTO | 30 phút để phục hồi đọc/ghi |
| Rollback window | 48 giờ sau release |
| Generation retention | Giữ tối thiểu 3 generation đã xác minh |
| Backup retention | Theo chính sách lưu trữ đã phê duyệt |

Đây chỉ là số minh họa. Mục tiêu thật phải dựa trên nghiệp vụ, tần suất backup, khả năng replay và thời gian restore đo được. Không hứa RPO bằng 0 nếu chưa có replication hoặc commit protocol đáp ứng.

## 23. Migration journal và rollback journal

Migration journal cần ghi:

- migrationId;
- fromVersion và toVersion;
- inputGeneration và outputGeneration;
- checkpoint hoặc partition cuối;
- số record đã xử lý;
- checksum hoặc summary;
- trạng thái PREPARING, PREPARED, COMMITTED, FAILED.

Rollback journal cần ghi:

- rollbackId;
- application version nguồn và đích;
- data generation hiện tại và target;
- lý do rollback;
- RPO đã chấp thuận;
- watermark hoặc sequence được giữ/replay;
- trạng thái FREEZE, INTENT, PUBLISHED, VERIFIED, COMPLETED.

Journal phải có framing, version và checksum. Các terminal record phải idempotent theo operation ID. Không ghi password hoặc secret key vào journal; chỉ ghi key ID và tham chiếu tới secret store.

## 24. Index và cache khi rollback

Index thường là dữ liệu dẫn xuất. Khi rollback schema hoặc generation:

- Kiểm tra indexVersion có tương thích với binary đích không.
- Nếu không, bỏ index cache và rebuild từ generation đã xác minh.
- Gắn index với generation ID và schema version.
- Không dùng index của gen-120 để truy vấn dữ liệu gen-119.
- Chỉ publish index sau khi toàn bộ quá trình build và validate hoàn tất.

Nếu index có thể tái tạo, việc xóa cache thường an toàn hơn việc cố đọc một định dạng index không tương thích. Tuy nhiên, phải dự trù thời gian và heap cho rebuild để RTO đạt mục tiêu.

## 25. Journal và WAL phải tương thích với binary rollback

Binary cũ có thể đọc record nhưng không hiểu journal mới. Trước khi rollback ứng dụng, cần kiểm tra:

- Journal format version.
- Record type mới có thể xuất hiện.
- Checksum và framing.
- Transaction state mới.
- Recovery algorithm và semantics của commit record.
- Checkpoint hoặc snapshot journal.

Nếu V2 ghi record type mới vào journal mà V1 không hiểu, V1 có thể dừng startup hoặc bỏ qua sai record. Không xóa journal mới chỉ để V1 khởi động; việc đó có thể làm mất commit evidence.

Giải pháp có thể là:

- Dùng journal format cũ trong rollback window.
- Có reader adapter cho V1.
- Compact/translate journal bằng công cụ tương thích trước rollback.
- Restore snapshot và journal pair đã được xác minh.

Chỉ thực hiện chuyển đổi journal khi có protocol cụ thể, backup và test crash recovery.

## 26. Encryption key và khả năng đọc backup

Version dữ liệu còn phụ thuộc key. Nếu V2 mã hóa bằng key mới rồi xóa key cũ ngay, backup hoặc generation cũ có thể không đọc được.

Quy tắc:

- Ghi key ID và encryption algorithm trong manifest.
- Giữ key cũ trong toàn bộ backup retention và rollback window.
- Test decrypt dữ liệu từ generation cũ bằng key management hiện hành.
- Tách key rotation khỏi schema migration nếu cần giảm phạm vi rủi ro.
- Chỉ thu hồi key khi không còn dữ liệu, backup hoặc snapshot nào cần nó.

Không ghi material của key vào file metadata. Manifest chỉ chứa định danh và thuật toán, còn secret được quản lý ngoài kho dữ liệu.

## 27. Kiểm tra compatibility trước release

Một release gate nên chạy:

1. Binary mới đọc fixture từ phiên bản đang chạy.
2. Binary mới ghi dữ liệu và binary cũ thử đọc.
3. Binary cũ đọc manifest, record, journal và index sau migration.
4. Binary mới đọc dữ liệu đã được ghi bởi binary cũ.
5. Kiểm tra unknown fields và unknown enum values.
6. Kiểm tra round-trip không làm mất field chưa hiểu.
7. Chạy recovery bằng binary mới và binary rollback target.
8. Thử rollback ứng dụng trong khi giữ nguyên generation dữ liệu.
9. Thử rollback pointer trên bản sao dữ liệu và đo RPO.
10. Restore backup vào root sạch và xác minh toàn bộ.

Không chỉ test parser unit. Cần integration test trên layout thư mục và filesystem/provider tương tự môi trường triển khai.

## 28. Kiểm thử migration và rollback sau crash

Đặt crash point tại:

- Sau khi ghi migration checkpoint.
- Giữa một batch migration.
- Sau khi output batch force nhưng trước checkpoint.
- Sau khi candidate manifest được ghi.
- Sau khi migration PREPARED.
- Sau khi rollback intent được force.
- Trước khi thay CURRENT.
- Ngay sau khi thay CURRENT.
- Sau khi CURRENT đổi nhưng trước rollback completion record.
- Trong lúc rebuild index.
- Trong lúc restore backup.

Sau mỗi lần restart, xác minh:

- CURRENT trỏ tới generation hợp lệ.
- Schema version khớp manifest.
- Không có batch bị bỏ qua hoặc áp dụng hai lần.
- Binary đích đọc được dữ liệu hiện hành.
- Dữ liệu sau watermark được giữ hoặc mất đúng theo RPO đã chọn.
- Recovery chạy lại không đổi kết quả.

## 29. Runbook rollback ứng dụng

Một runbook có thể thực hiện:

1. Xác nhận release cần rollback và chọn binary target.
2. Đọc compatibility contract của binary target.
3. Xác minh manifest hiện hành nằm trong tập format target hỗ trợ.
4. Nếu tương thích, giữ nguyên CURRENT và generation dữ liệu.
5. Drain hoặc dừng writer theo chiến lược deployment.
6. Triển khai binary target.
7. Chạy recovery và rebuild index nếu cần.
8. Xác minh health, readiness, read/write smoke test và metric.
9. Mở traffic theo canary rồi tăng dần.
10. Giữ generation, journal và backup trong rollback window.

Nếu bước 3 thất bại, không khởi động binary cũ trên kho dữ liệu mới. Chuyển sang kế hoạch migration ngược hoặc restore đã được diễn tập.

## 30. Runbook rollback dữ liệu

Rollback dữ liệu có rủi ro mất ghi, nên runbook phải có checkpoint rõ:

1. Xác nhận target generation và lý do rollback.
2. Ghi rõ RPO và phạm vi sequence có thể mất.
3. Xác định cách replay hoặc giữ các giao dịch sau target.
4. Kiểm tra manifest, blob, journal, backup và key.
5. Đưa service vào read-only/maintenance.
6. Chờ writer dừng và lấy exclusive lock.
7. Ghi rollback intent bền vững.
8. Chuyển CURRENT hoặc restore vào root riêng theo protocol.
9. Xác minh target generation và mọi tham chiếu.
10. Rebuild index/cache và chạy integrity validation.
11. Ghi rollback completion.
12. Mở readiness; chỉ mở write sau khi xác nhận dữ liệu mới không bị bỏ sót ngoài RPO.
13. Giữ snapshot trước rollback để điều tra và đối soát.

Nếu không thể xác định rõ dữ liệu sau target sẽ được xử lý thế nào, dừng ở trạng thái maintenance và yêu cầu quyết định nghiệp vụ. Không tự chọn generation cũ nhất hoặc mới nhất.

## 31. Những sai lầm thường gặp

- **Rollback binary và pointer dữ liệu cùng lúc theo thói quen:** có thể làm mất giao dịch mới. Đánh giá riêng hai hành động.
- **Chỉ kiểm tra record schema:** manifest, journal, index và encryption key cũng cần tương thích.
- **Xem parse thành công là tương thích:** semantics hoặc unknown fields vẫn có thể bị mất.
- **Xóa field cũ ngay sau migration:** binary cũ có thể cần field đó trong rollback window.
- **Dual-write không có transaction:** hai biểu diễn có thể lệch nhau sau crash.
- **Đổi CURRENT về snapshot cũ mà không tính RPO:** các ghi mới biến mất khỏi namespace.
- **Xóa key cũ quá sớm:** backup không còn giải mã được.
- **Dùng index cũ cho generation mới:** kết quả tra cứu có thể thiếu hoặc sai.
- **Coi backup là đã tốt chỉ vì file tồn tại:** phải restore và xác minh toàn bộ tham chiếu.
- **Không test binary cũ với journal mới:** recovery có thể thất bại dù record parser vẫn đọc được.
- **Chạy contract trước khi hết rollback window:** làm mất đường quay lại trực tiếp.

## 32. Quy trình lập kế hoạch versioning và rollback

Trước mỗi release, thực hiện:

1. Liệt kê version của application, manifest, record, layout, journal, index và encryption.
2. Ghi compatibility contract cho reader và writer.
3. Xác định các phiên bản cần cùng tồn tại trong rolling deployment.
4. Phân loại thay đổi là additive, breaking, reversible hay lossy.
5. Thiết kế expand-contract và giữ dữ liệu cũ trong rollback window.
6. Xác định migration ID, checkpoint, idempotency và recovery behavior.
7. Xác định binary rollback có thể giữ nguyên dữ liệu hay phải chuyển đổi.
8. Nếu cần data rollback, xác định target generation, RPO, replay và write freeze.
9. Xác minh backup, journal, key và index có thể phục hồi.
10. Chạy compatibility matrix, migration tests và crash-point tests.
11. Diễn tập runbook và đo RTO.
12. Chỉ phát hành khi rollback path có bằng chứng kiểm thử.

## Kết luận

Rollback an toàn bắt đầu từ compatibility contract, không phải từ lệnh triển khai lại binary. Hãy version hóa riêng manifest, record, layout, journal, index và encryption; xác định reader/writer nào có thể xử lý từng format; dùng expand-contract để giữ tương thích trong rollback window; và thiết kế migration có checkpoint, idempotency cùng recovery. Ưu tiên rollback ứng dụng trong khi giữ dữ liệu hiện hành nếu binary cũ vẫn tương thích. Chỉ rollback dữ liệu khi đã freeze writer, xác minh target generation, tính rõ các ghi sau snapshot và chấp thuận RPO. Backup, journal, key và index phải được kiểm thử cùng nhau để binary cũ có thể khởi động và phục hồi đúng trạng thái.
