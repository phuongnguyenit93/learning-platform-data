# Phát hiện chỉ mục cũ hoặc không khớp thế hệ dữ liệu

Chỉ mục (index) giúp ứng dụng tìm record nhanh mà không phải quét toàn bộ tệp dữ liệu hoặc journal. Tuy nhiên, index thường là dữ liệu dẫn xuất: nó lưu ánh xạ khóa sang record ID, offset, segment hoặc vị trí tra cứu được tạo từ một phiên bản dữ liệu nguồn. Khi dữ liệu nguồn thay đổi, được compact, restore hoặc migrate, index cũ có thể vẫn đọc được về mặt byte nhưng trỏ đến vị trí sai hoặc bỏ sót record mới.

Vì vậy, trước khi dùng index, ứng dụng phải xác minh index được xây dựng từ đúng generation/checkpoint của dữ liệu nguồn và đúng phiên bản schema. Kiểm tra checksum chỉ xác nhận byte index không bị thay đổi ngoài dự kiến; nó không chứng minh index còn khớp với dữ liệu hiện hành. Khi phát hiện mismatch, cần phân loại nguyên nhân rồi rebuild hoặc chọn một generation đã được manifest công bố.

## 1. Vì sao index có thể trở nên cũ?

Một index thường chứa thông tin dẫn xuất từ một hoặc nhiều tệp nguồn. Ví dụ, `transaction-index.idx` ánh xạ transaction ID sang segment và offset trong journal. Index được xây dựng lúc journal có sequence đến 120. Sau đó ứng dụng append record 121 đến 135. Index cũ vẫn có thể parse thành công, checksum vẫn đúng, nhưng các transaction mới chưa có trong index.

Các tình huống phổ biến:

- Journal được append thêm record sau khi index được tạo.
- Snapshot mới được publish nhưng index vẫn tham chiếu snapshot generation cũ.
- Compaction tạo segment mới và thay đổi offset của record.
- Restore backup đưa dữ liệu nguồn về generation cũ nhưng index vẫn thuộc generation mới.
- Migration thay schema hoặc cách mã hóa khóa nhưng index chưa được dựng lại.
- Index build bị crash giữa chừng hoặc publish nhầm file tạm.
- Một process cập nhật manifest trong khi process khác đang mở index theo manifest cũ.
- File index bị hỏng, bị cắt, bị ghi đè hoặc bị copy nhầm từ kho dữ liệu khác.

Một index cũ không nhất thiết là file hỏng. Nó có thể hoàn toàn hợp lệ đối với generation trước đó. Lỗi nằm ở việc dùng index ấy cho generation dữ liệu khác.

## 2. Index phải ghi rõ nó được xây dựng từ nguồn nào

Không nên chỉ lưu tên index, timestamp hoặc số lượng entry. Header/metadata của index cần mô tả nguồn dữ liệu mà nó đại diện.

Một metadata record có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `indexFormatVersion` | Phiên bản cấu trúc byte của chính index. |
| `sourceGeneration` | Generation layout vật lý của snapshot/segment mà index được tạo từ đó. |
| `sourceSequence` / `checkpoint` | Sequence cuối cùng đã được đưa vào index. |
| `sourceFingerprint` | Dấu nhận diện manifest hoặc tập segment nguồn đã dùng. |
| `keySchemaVersion` | Quy tắc chuẩn hóa/mã hóa khóa được lập chỉ mục. |
| `entryCount` | Số entry kỳ vọng, dùng để kiểm tra cấu trúc. |
| `payloadLength` | Kích thước payload index. |
| `payloadChecksum` | Phát hiện byte payload bị hỏng. |

Ví dụ header khái niệm:

```text
magic
indexFormatVersion
sourceGeneration
sourceSequence
sourceFingerprint
keySchemaVersion
entryCount
payloadLength
payloadChecksum
indexPayload
```

Thông tin nguồn phải được lấy từ manifest hoặc commit metadata đáng tin cậy. Không để index tự khai báo generation rồi coi đó là sự thật mà không đối chiếu với nguồn hiện hành.

### 2.1. Generation và sequence có vai trò khác nhau

Generation nhận diện một phiên bản bất biến của snapshot hoặc tập segment. Sequence cho biết index đã bao gồm các thay đổi đến đâu trong generation/journal đó.

Ví dụ:

```text
Snapshot generation: snap-0042
Snapshot checkpoint: 1000
Journal tail:         1001..1120
Index source:         snap-0042, sequence 1120
```

Nếu journal tăng đến sequence 1135, index có source sequence 1120 đã cũ dù snapshot generation vẫn là `snap-0042`.

Ngược lại, nếu compaction tạo snapshot `snap-0043` nhưng giữ sequence logic 1135, index vẫn có thể không dùng được vì offset/segment layout đã thay đổi. Do đó, chỉ so sánh sequence là chưa đủ; phải so cả generation hoặc fingerprint của tập nguồn.

### 2.2. Fingerprint cần đại diện cho đúng tập nguồn

Fingerprint nên nhận diện layout vật lý bất biến mà index phụ thuộc vào: generation snapshot, ID của các segment và quy tắc ánh xạ offset. Với journal đang append, không đưa length/checksum thay đổi theo từng append vào fingerprint này; watermark `sourceSequence` theo dõi tiến độ record riêng. Khi compaction hoặc thay segment làm offset đổi, tăng layout generation hoặc fingerprint. Một lựa chọn khác là source ID bất biến do storage tạo ra khi publish layout generation.

Không dùng riêng `lastModifiedTime`, file size hoặc tên file làm fingerprint. Timestamp có thể không đủ độ phân giải; kích thước có thể giống nhau dù nội dung khác; tên file có thể được tái sử dụng. Các thuộc tính này hữu ích cho chẩn đoán nhưng không phải định danh mạnh của phiên bản dữ liệu.

### 2.3. Dữ liệu nhiều partition cần watermark theo partition

Nếu index tổng hợp từ nhiều journal partition, một sequence toàn cục có thể không mô tả đủ tiến độ của tất cả nguồn. Metadata nên ghi vector watermark, ví dụ:

```text
partition-00 -> sequence 810
partition-01 -> sequence 792
partition-02 -> sequence 845
```

Index chỉ hợp lệ khi watermark và generation của từng partition khớp với manifest/source view mà reader đang sử dụng. Không so sánh một giá trị sequence duy nhất nếu hệ thống không có thứ tự toàn cục.

## 3. Phân biệt index cũ, index hỏng và index không tương thích

Các lỗi khác nhau cần cách xử lý khác nhau. Nếu gom tất cả thành “index invalid”, ứng dụng có thể rebuild sai nguồn hoặc che giấu corruption của dữ liệu chính.

| Trạng thái | Dấu hiệu | Cách xử lý thường dùng |
|---|---|---|
| Thiếu index | File không tồn tại hoặc manifest không tham chiếu index. | Rebuild từ nguồn sự thật nếu index là bắt buộc. |
| Index cũ (stale) | Source generation/fingerprint khớp lịch sử nhưng sequence thấp hơn nguồn hiện hành. | Replay phần delta nếu có giao thức; nếu không, rebuild. |
| Sai generation | Index thuộc snapshot/segment generation khác. | Không dùng; chọn index khớp hoặc rebuild. |
| Index tương lai/orphan | Index ghi generation/sequence mới hơn manifest đã commit. | Không tự chọn; kiểm tra publish/recovery và dùng manifest làm thẩm quyền. |
| Index hỏng (corrupt) | Header, length, checksum hoặc cấu trúc entry không hợp lệ. | Cách ly file, ghi nhận chẩn đoán và rebuild từ nguồn đã xác minh. |
| Không tương thích | `indexFormatVersion` hoặc `keySchemaVersion` không được hỗ trợ. | Migration/upgrader hoặc rebuild bằng phiên bản hiện hành. |
| Nguồn không nhất quán | Snapshot/journal/manifest tự mâu thuẫn hoặc checksum nguồn sai. | Dừng recovery; xử lý nguồn trước khi rebuild index. |

Một index có checksum đúng nhưng generation sai là stale/mismatched, không phải corruption. Ngược lại, generation đúng nhưng checksum sai là corruption của index. Nếu checksum của dữ liệu nguồn sai, rebuild index không thể sửa nguồn; phải xử lý source recovery trước.

## 4. Manifest là thẩm quyền chọn generation

Khi snapshot, journal segment và index được publish theo generation, manifest cần chỉ rõ tập file tạo thành một view nhất quán. Ví dụ:

```json
{
  "sourceGeneration": "layout-0043",
  "layoutFingerprint": "...",
  "snapshot": {
    "file": "snapshot-0043.snap",
    "checkpoint": 1200,
    "sha256": "..."
  },
  "journal": {
    "file": "journal-0043.log",
    "firstSequence": 1201,
    "lastSequence": 1250,
    "sha256": "..."
  },
  "indexes": [
    {
      "file": "transaction-index-v3-0043.idx",
      "sourceSequence": 1250,
      "sha256": "..."
    }
  ]
}
```

Trong ví dụ, `sourceGeneration` nhận diện layout snapshot/segment; `lastSequence` là watermark có thể tăng khi journal append mà layout không đổi. Reader phải chọn file theo manifest đã commit và xác minh nội dung. Không chọn index có tên generation lớn nhất hoặc timestamp mới nhất. Một file mới hơn có thể là output build chưa publish hoặc orphan còn lại sau crash.

Nếu index là tùy chọn, manifest có thể không tham chiếu index khi index chưa sẵn sàng; reader sẽ rebuild hoặc dùng đường tra cứu thay thế. Nếu index bắt buộc cho readiness, manifest phải tham chiếu đúng index generation và checksum trước khi store được đánh dấu `READY`.

## 5. Các bước kiểm tra index trước khi sử dụng

Quy trình kiểm tra nên diễn ra trước khi mở index cho lookup:

1. Đọc manifest hiện hành bằng cơ chế snapshot/lock nhất quán.
2. Xác định source generation, checkpoint/sequence, fingerprint và index file được công bố.
3. Mở index theo đúng tên trong manifest; không tự ghép tên từ dữ liệu không tin cậy.
4. Đọc header và kiểm tra magic, `indexFormatVersion`, `keySchemaVersion`.
5. Kiểm tra `payloadLength` nằm trong giới hạn và phù hợp với kích thước file.
6. Xác minh checksum của payload.
7. So sánh source generation, source sequence và fingerprint với manifest.
8. Kiểm tra cấu trúc entry: count, key ordering nếu cần, offset/record ID nằm trong phạm vi nguồn.
9. Chỉ đánh dấu index `VALID` sau khi mọi kiểm tra bắt buộc thành công.
10. Giữ generation/manifest snapshot đó trong suốt lượt lookup hoặc dùng immutable generation để tránh race.

Không nạp toàn bộ index vào RAM trước khi kiểm tra kích thước. Một file hỏng có thể khai báo length rất lớn và gây cấp phát quá mức. Kiểm tra length, giới hạn entry count và phép tính offset trước khi tạo buffer hoặc collection.

### 5.1. Kiểm tra metadata không thay thế kiểm tra cấu trúc

Ngay cả khi source generation và checksum đúng, index vẫn có thể bị tạo sai do bug. Có thể kiểm tra thêm:

- Entry count khớp số entry trong payload.
- Key không trùng nếu schema yêu cầu unique.
- Các offset nằm trong segment và không vượt `channel.size()`.
- Record ID được tham chiếu thực sự tồn tại.
- Offset trỏ đến record có key tương ứng khi thực hiện validation sâu.
- Các bucket/page trong index có liên kết hợp lệ.

Với index lớn, có thể chia validation thành kiểm tra đầy đủ lúc build và kiểm tra nhanh lúc startup, kèm sampling hoặc checksum từng page khi lookup. Mức kiểm tra phải phù hợp với hậu quả nếu index sai.

## 6. Phát hiện stale index bằng sequence/checkpoint

Giả sử index lưu `sourceSequence = 1200`, còn manifest hiện hành xác nhận journal đã commit đến 1240.

```text
Index watermark: 1200
Source watermark: 1240
Delta chưa được phản ánh: 1201..1240
```

Index này không đại diện cho toàn bộ trạng thái mới nhất. Nếu truy vấn chỉ tìm record đã tồn tại trước 1200, kết quả có thể vẫn đúng; nhưng lookup record mới có thể trả về “không tìm thấy”. Đối với uniqueness check, authorization hoặc quyết định nghiệp vụ, kết quả thiếu có thể gây lỗi nghiêm trọng.

Ba cách xử lý phổ biến:

1. **Rebuild hoàn toàn:** tạo index mới từ snapshot/journal đến watermark hiện hành.
2. **Apply delta:** áp dụng record 1201..1240 vào index cũ nếu index format và delta replay được thiết kế để cập nhật idempotent.
3. **Index cũ cộng overlay:** dùng index đến 1200 và tra cứu bổ sung journal delta 1201..1240. Chỉ áp dụng nếu thuật toán overlay bảo đảm đầy đủ cả insert, update, delete và tombstone.

Không tự động chọn cách 2 hoặc 3 chỉ vì chúng nhanh hơn. Nếu index lưu offset trong file nguồn và compaction đã đổi layout, delta có thể không sửa được những offset cũ. Khi source generation thay đổi, thường phải rebuild hoặc có mapping generation được thiết kế rõ ràng.

### 6.1. Xử lý delete và tombstone trong overlay

Overlay chỉ append các record mới là chưa đủ nếu journal có thao tác xóa hoặc thay đổi khóa. Ví dụ index cũ vẫn chứa `customer-7`, còn journal delta có `CustomerDeleted(customer-7)`. Nếu overlay chỉ bổ sung key mới mà không áp dụng tombstone, lookup sẽ trả về record đã xóa.

Overlay cần reducer áp dụng đầy đủ semantics của journal, bao gồm insert, update, delete, rename key và transaction boundary. Nếu không chứng minh được, hãy rebuild index.

## 7. Phát hiện mismatch sau compaction hoặc restore

Sequence có thể giữ nguyên trong khi vật lý nguồn thay đổi. Ví dụ compaction viết lại segment và thay mọi offset:

```text
Trước compaction:
  segment-A.log, record X tại offset 4096
  index -> segment-A.log:4096

Sau compaction:
  segment-B.log, record X tại offset 2048
  index cũ -> segment-A.log:4096  (không còn hợp lệ)
```

Ngay cả khi logical sequence vẫn là 9000, index cũ không dùng được vì source generation/segment fingerprint đã thay đổi.

Restore backup cũng có thể làm generation lùi. Nếu index hiện có được tạo từ generation mới hơn backup, không được giữ index đó rồi gắn vào dữ liệu cũ. Hãy chọn cặp snapshot/index cùng backup generation hoặc rebuild index từ dữ liệu sau restore.

Một fingerprint nguồn nên bao gồm ID/generation của segment hoặc manifest, không chỉ checkpoint logic. Đây là cách phát hiện trường hợp “sequence giống nhau nhưng layout vật lý khác nhau”.

## 8. Java model để đánh giá index metadata

Ví dụ dưới đây mô hình hóa source version và index metadata. Các trường checksum đã được parser xác minh trước khi gọi hàm đánh giá; hàm này chỉ quyết định mức tương thích generation/schema.

```java
import java.util.Objects;

final class SourceVersion {
    final String generation;
    final long committedSequence;
    final String fingerprint;

    SourceVersion(String generation, long committedSequence,
                  String fingerprint) {
        this.generation = generation;
        this.committedSequence = committedSequence;
        this.fingerprint = fingerprint;
    }
}

final class IndexMetadata {
    final int indexFormatVersion;
    final int keySchemaVersion;
    final String sourceGeneration;
    final long sourceSequence;
    final String sourceFingerprint;

    IndexMetadata(int indexFormatVersion, int keySchemaVersion,
                  String sourceGeneration, long sourceSequence,
                  String sourceFingerprint) {
        this.indexFormatVersion = indexFormatVersion;
        this.keySchemaVersion = keySchemaVersion;
        this.sourceGeneration = sourceGeneration;
        this.sourceSequence = sourceSequence;
        this.sourceFingerprint = sourceFingerprint;
    }
}

enum IndexStatus {
    VALID,
    STALE,
    FUTURE_OR_UNCOMMITTED,
    WRONG_SOURCE,
    INCOMPATIBLE
}

static IndexStatus assessIndex(IndexMetadata index,
                               SourceVersion source,
                               int supportedIndexFormat,
                               int supportedKeySchema) {
    if (index.indexFormatVersion != supportedIndexFormat
            || index.keySchemaVersion != supportedKeySchema) {
        return IndexStatus.INCOMPATIBLE;
    }

    if (!Objects.equals(index.sourceGeneration, source.generation)
            || !Objects.equals(index.sourceFingerprint, source.fingerprint)) {
        return IndexStatus.WRONG_SOURCE;
    }

    if (index.sourceSequence < source.committedSequence) {
        return IndexStatus.STALE;
    }
    if (index.sourceSequence > source.committedSequence) {
        return IndexStatus.FUTURE_OR_UNCOMMITTED;
    }
    return IndexStatus.VALID;
}
```

Đây là logic minh họa cho hệ thống có một source generation và sequence tăng đơn điệu. Với nhiều partition, thay `committedSequence` bằng watermark map. `FUTURE_OR_UNCOMMITTED` không tự chứng minh index hỏng; nó cho biết index không thể được chấp nhận dựa trên manifest hiện hành và cần kiểm tra publish/recovery.

## 9. Rebuild index từ nguồn sự thật

Khi index thiếu, stale, corrupt hoặc không tương thích, cách an toàn nhất thường là dựng lại từ nguồn dữ liệu đã được xác minh:

1. Lấy một source view nhất quán: manifest generation, snapshot và journal watermark.
2. Giữ shared/exclusive lock hoặc pin immutable source generation để dữ liệu không thay đổi giữa lúc build.
3. Tạo index mới trong file tạm hoặc generation file mới bằng `CREATE_NEW`.
4. Quét snapshot/journal hoặc state đã replay; áp dụng đầy đủ update và tombstone.
5. Ghi metadata nguồn, schema version, entry count, length và checksum.
6. Force file index theo durability policy.
7. Đọc lại/validate index và xác minh offset, key, count.
8. Publish index generation mới bằng atomic move hoặc commit protocol đã định.
9. Cập nhật manifest để tham chiếu index mới, chỉ khi source generation vẫn là source đã dùng để build.
10. Giữ index cũ đến khi reader không còn dùng và retention cho phép cleanup.

Nếu source thay đổi trong lúc build, index mới có thể đã stale ngay khi hoàn tất. Có hai cách:

- Giữ khóa ngăn writer thay đổi source trong toàn bộ quá trình build; đơn giản nhưng có thể làm writer chờ lâu.
- Build từ immutable snapshot/generation đã pin, sau đó kiểm tra manifest hiện hành trước publish. Nếu source đã tiến lên, apply delta hoặc bỏ kết quả và build lại.

Không publish index được xây dựng từ source view cũ dưới manifest của source view mới.

### 9.1. Dùng generation bất biến cho index

Thay vì ghi đè `transaction-index.idx`, có thể tạo:

```text
transaction-index-gen-0042.idx
transaction-index-gen-0043.idx
```

Index đã publish không bị sửa tại chỗ. Manifest hiện hành trỏ đến generation phù hợp. Reader đang dùng manifest generation 42 có thể tiếp tục mở index 42; reader mới sau khi manifest chuyển sang 43 dùng index 43.

Cách này giúp tránh reader thấy index bị ghi dở và đơn giản hóa rollback. Tuy nhiên, cần giữ file generation cũ cho đến khi không còn reader nào tham chiếu; không xóa chỉ vì manifest đã chuyển sang generation mới.

### 9.2. Cập nhật manifest là một phần của commit

Nếu manifest tham chiếu snapshot và index như một cặp, không cập nhật từng pointer rời rạc khiến reader có thể thấy snapshot mới nhưng index cũ. Hãy publish manifest mới chứa cả source generation và index generation trong cùng một commit protocol. Nếu atomic move không hỗ trợ, dùng cơ chế manifest generation/commit log đã được thiết kế; không fallback sang ghi đè manifest thường mà không có recovery.

## 10. Tránh race giữa kiểm tra và lookup

Một lỗi tinh vi xảy ra khi ứng dụng kiểm tra index hợp lệ rồi mới lookup, nhưng source/manifest thay đổi ở giữa hai bước:

```text
Reader A: đọc manifest generation 42
Reader A: xác minh index generation 42
Writer B: publish generation 43 và thay manifest
Reader A: mở data file generation 43 bằng offset của index 42
```

Kết quả có thể là đọc nhầm record dù index đã được xác minh đúng tại thời điểm kiểm tra.

Giải pháp là giữ một view nhất quán trong toàn bộ lookup:

- Giữ shared lock trong suốt lúc đọc manifest, index và source file; writer cần exclusive lock trên cùng stable lock file.
- Hoặc pin immutable generation: reader đọc manifest một lần rồi chỉ mở các file generation bất biến được manifest đó tham chiếu.
- Không thay thế hoặc xóa file generation khi reader còn tham chiếu; dùng reference count, lease hoặc retention window có kiểm chứng.
- Nếu dùng file handle đã mở, vẫn cần bảo đảm index và data handle thuộc cùng generation.

Chỉ kiểm tra generation một lần lúc startup không đủ nếu ứng dụng cho phép nhiều process thay đổi storage trong khi đang phục vụ request.

## 11. Chính sách khi phát hiện mismatch

Phản ứng phụ thuộc loại index và mức độ quan trọng của lookup:

| Tình huống | Chính sách đề xuất |
|---|---|
| Index tùy chọn, thiếu hoặc corrupt | Dùng scan/rebuild; đánh dấu metric để theo dõi. |
| Index bắt buộc để bảo đảm lookup chính xác | Không vào `READY` cho đến khi rebuild hoặc chọn index hợp lệ. |
| Index stale nhưng delta replay được chứng minh | Áp dụng delta đến watermark hiện hành rồi validate. |
| Index sai generation do compaction/restore | Không dùng; rebuild từ source generation hiện hành. |
| Index version cũ nhưng có migration đã kiểm thử | Migrate sang generation index mới. |
| Index ghi sequence tương lai so với manifest | Coi là uncommitted/orphan cho đến khi recovery xác minh. |
| Source manifest hoặc journal cũng không nhất quán | Dừng và phục hồi source; không cố sửa bằng rebuild index. |

Không tự động trả “not found” khi index stale. Một kết quả thiếu có thể bị hiểu thành đối tượng không tồn tại, dẫn đến tạo trùng ID, bỏ qua giao dịch hoặc cấp quyền sai. Nếu fallback scan có thể bảo đảm đúng, dùng nó; nếu không, trả lỗi rõ ràng và chặn thao tác phụ thuộc index.

### 11.1. Stale-while-rebuild chỉ phù hợp khi có hợp đồng rõ

Một số hệ thống chấp nhận index trễ vài giây. Khi đó cần công bố rõ mức staleness tối đa, loại truy vấn được phép dùng dữ liệu cũ và cách overlay delta. Không dùng stale index cho các quyết định cần consistency mạnh như kiểm tra unique key, số dư, quyền truy cập hoặc trạng thái giao dịch.

Nếu ứng dụng cho phép lookup stale, response hoặc metric nên thể hiện watermark của index để caller biết dữ liệu được đọc đến sequence nào. Không âm thầm giả vờ đó là trạng thái hiện hành.

## 12. Kiểm tra tính đúng của offset và entry

Index có thể khớp generation nhưng vẫn có bug logic khi build. Với index ánh xạ key sang offset, cần xác minh:

- Offset không âm và nằm trong kích thước segment được tham chiếu.
- Segment ID nằm trong manifest source hiện hành.
- Record tại offset có framing hợp lệ và checksum đúng.
- Key trong record trùng key mà index entry khai báo.
- Record chưa bị tombstone hoặc supersede bởi event mới hơn.
- Offset không trỏ vào header, padding hoặc vùng không phải record.

Với B-tree/hash index, cần thêm kiểm tra cấu trúc page, child pointer, bucket chain, sort order và count. Nếu một entry sai, có thể phải rebuild toàn bộ index thay vì chỉ bỏ entry đó, vì lỗi có thể ảnh hưởng cấu trúc lân cận.

Một cách kiểm tra nhanh là sampling một số key rồi đối chiếu với source scan. Sampling không chứng minh toàn bộ index đúng; nó chỉ bổ sung tín hiệu cho validation đầy đủ lúc build và checksum/header lúc mở.

## 13. Java: đọc metadata và quyết định dùng hay rebuild

Ví dụ skeleton điều phối:

```java
import java.io.IOException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

IndexHandle openOrRebuildIndex(Path indexPath,
                               SourceVersion source,
                               IndexBuilder builder) throws IOException {
    final IndexFile index;
    try {
        index = IndexFile.openAndValidate(indexPath);
    } catch (NoSuchFileException missing) {
        return builder.rebuild(source);
    } catch (IndexCorruptException corrupt) {
        quarantine(indexPath, corrupt);
        return builder.rebuild(source);
    }

    IndexStatus status = assessIndex(
            index.metadata(), source,
            CURRENT_INDEX_FORMAT,
            CURRENT_KEY_SCHEMA);

    if (status == IndexStatus.VALID) {
        return index;
    }

    index.close();
    if (status == IndexStatus.FUTURE_OR_UNCOMMITTED) {
        throw new IOException(
                "Index is ahead of the committed source generation");
    }
    return builder.rebuild(source);
}
```

`IndexFile.openAndValidate`, `IndexBuilder`, `IndexHandle`, `IndexCorruptException` và `quarantine` là abstraction cần triển khai theo format thực tế. Ví dụ này cần được gọi trong một source view đã được pin/khóa; nếu không, `source` có thể thay đổi giữa lúc đánh giá và lúc lookup. Trạng thái `FUTURE_OR_UNCOMMITTED` được xử lý riêng vì có thể là output chưa publish hoặc dấu hiệu manifest rollback; không nên âm thầm ghi đè trước khi kiểm tra recovery.

Code trên mở file trực tiếp và chỉ rebuild khi nhận `NoSuchFileException`; lỗi quyền hoặc lỗi I/O khác được truyền lên để tránh che giấu sự cố storage. `IndexFile.openAndValidate` cần đóng channel nếu validation thất bại trước khi ném `IndexCorruptException`.

## 14. Kiểm thử stale index và generation mismatch

Kiểm thử nên tạo ra các cặp source/index với trạng thái đã biết:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Index và source cùng generation, sequence, fingerprint | Index được chấp nhận sau validation. |
| Source sequence tăng sau khi build index | Index được đánh dấu stale. |
| Snapshot generation thay đổi nhưng sequence giữ nguyên | Index cũ bị từ chối do generation/fingerprint mismatch. |
| Restore source về backup cũ | Index generation mới không được dùng với source cũ. |
| Index sequence lớn hơn manifest | Không tự chọn; xử lý như orphan/uncommitted hoặc recovery issue. |
| Index checksum sai | Phân loại corrupt và rebuild từ source hợp lệ. |
| Index schema version không hỗ trợ | Migration/rebuild hoặc từ chối rõ ràng. |
| Offset vượt file size | Validation thất bại; không lookup qua offset đó. |
| Entry trỏ sai key nhưng checksum hợp lệ | Structural/deep validation phát hiện lỗi logic. |
| Source thay đổi trong lúc build | Không publish index dưới manifest mới nếu watermark không khớp. |
| Manifest đổi sau validation trước lookup | Reader vẫn dùng cùng immutable generation hoặc lock view. |
| Diagnostic logger lỗi trong rebuild | Không làm thay đổi kết quả validation/commit. |

Nên có test property-based: tạo tập record nguồn, build index, thực hiện insert/update/delete/compaction, rồi xác minh mọi lookup so với full scan. Test cả trường hợp cùng logical sequence nhưng physical segment generation khác nhau.

Fault injection hữu ích tại các điểm: đang quét nguồn, đang ghi index temp, sau force, trước publish, sau publish index nhưng trước manifest commit và trong cleanup generation cũ. Sau restart, reader chỉ được chọn index mà manifest đã commit tham chiếu.

## 15. Theo dõi và chẩn đoán index

Metric/log nên ghi các thông tin không nhạy cảm sau:

- Source generation và checkpoint hiện hành.
- Index generation, source sequence và key schema version.
- Trạng thái `VALID`, `STALE`, `WRONG_SOURCE`, `CORRUPT` hoặc `INCOMPATIBLE`.
- Lý do mismatch và fingerprint rút gọn để đối chiếu.
- Thời gian validation, rebuild và publish.
- Số entry, số record quét, dung lượng index.
- Số lần fallback scan và số lần lookup bị từ chối.
- Số generation orphan đang chờ cleanup.

Không ghi toàn bộ khóa nghiệp vụ hoặc payload nhạy cảm vào diagnostic log. Dùng ID nội bộ hoặc hash rút gọn nếu cần tương quan. Metric phải phân biệt stale index với corrupt index để vận hành biết nên chờ rebuild hay điều tra lỗi dữ liệu.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra checksum | Index có thể nguyên vẹn nhưng thuộc generation cũ. | So sánh generation, watermark và fingerprint. |
| Dùng mtime làm version | Timestamp có thể trùng hoặc không phản ánh nội dung. | Dùng generation/manifest identity. |
| So sequence mà bỏ qua generation | Compaction có thể đổi offset dù sequence giữ nguyên. | Kiểm tra cả physical source generation. |
| Chọn index có tên mới nhất | Có thể chọn file chưa commit. | Chọn theo manifest. |
| Dùng index stale cho unique lookup | Có thể tạo duplicate vì bỏ sót key mới. | Rebuild/overlay có chứng minh hoặc từ chối. |
| Rebuild trong khi source đang thay đổi | Index vừa tạo đã stale. | Pin generation hoặc khóa source; kiểm tra lại trước publish. |
| Ghi đè index đang được reader dùng | Reader có thể thấy file không nhất quán. | Generation bất biến và manifest commit. |
| Xóa index cũ ngay sau publish | Reader cũ có thể vẫn tham chiếu. | Retention/reference coordination. |
| Rebuild index khi source cũng corrupt | Tạo index từ dữ liệu sai. | Phục hồi source trước. |
| Coi mọi IOException là index thiếu | Che giấu lỗi quyền hoặc thiết bị. | Phân loại exception và trạng thái riêng. |

## 17. Checklist phát hiện và xử lý index mismatch

- [ ] Index header có format version và key schema version.
- [ ] Metadata ghi source generation, checkpoint/sequence và fingerprint.
- [ ] Source identity lấy từ manifest/commit metadata đã xác minh.
- [ ] Checksum, length và entry count được kiểm tra trước khi dùng.
- [ ] Generation được so sánh cùng sequence; không chỉ so timestamp hoặc file size.
- [ ] Index sequence thấp hơn source được nhận diện là stale.
- [ ] Index sequence cao hơn manifest được xử lý như orphan/uncommitted hoặc recovery issue.
- [ ] Sai generation do compaction/restore làm index bị từ chối.
- [ ] Corrupt index được phân biệt với corrupt source.
- [ ] Rebuild lấy source view nhất quán và áp dụng cả update/delete/tombstone.
- [ ] Index mới được ghi vào generation/temp riêng, validate rồi mới publish.
- [ ] Manifest tham chiếu source và index generation như một view nhất quán.
- [ ] Reader tránh race giữa validation và lookup bằng lock hoặc immutable generation.
- [ ] Generation cũ chỉ bị cleanup khi không còn reader cần.
- [ ] Có fallback scan hoặc trạng thái lỗi rõ ràng khi index không hợp lệ.
- [ ] Có test stale, corrupt, restore, compaction, concurrent publish và crash.

## Kết luận

Index chỉ đúng khi nó mô tả đúng generation và watermark của dữ liệu nguồn mà reader đang sử dụng. Checksum xác minh byte index, còn generation, sequence/checkpoint, fingerprint và schema version xác minh mối liên hệ giữa index với source. Cần phân biệt index stale, sai generation, orphan chưa commit, corrupt và không tương thích để chọn đúng cách xử lý.

Khi mismatch, hãy lấy manifest làm thẩm quyền, rebuild từ snapshot/journal đã xác minh hoặc apply delta theo giao thức có thể chứng minh. Publish index mới bằng generation bất biến và cập nhật manifest như một commit; giữ source view nhất quán trong toàn bộ lookup để tránh race. Nếu index là điều kiện để trả kết quả chính xác, không được âm thầm trả “không tìm thấy” từ một index đã cũ. Những quy tắc này giúp ứng dụng Java giữ được tính đúng đắn của tra cứu ngay cả khi journal tăng, snapshot thay đổi, compaction hoặc restore diễn ra.
