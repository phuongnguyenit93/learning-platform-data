# Báo cáo dữ liệu đã khôi phục và phần chưa thể xác nhận

Sau một sự cố, việc ứng dụng khởi động lại thành công chưa chứng minh rằng toàn bộ dữ liệu đã được khôi phục. Recovery có thể đã replay các giao dịch đã commit, bỏ qua phần đuôi journal chưa hoàn chỉnh, phục hồi một số tệp từ backup và phát hiện những record không còn đủ bằng chứng về tính toàn vẹn. Nếu chỉ báo “recovery thành công”, người vận hành sẽ không biết phần nào đã được xác minh, phần nào được tái dựng và phần nào vẫn chưa thể kết luận.

Một báo cáo recovery tốt phải mô tả **dữ liệu đã xác minh**, **dữ liệu đã replay hoặc tái dựng**, **giao dịch bị loại bỏ theo quy tắc**, và **phần chưa thể xác nhận**. Báo cáo cần chỉ rõ ranh giới an toàn cuối cùng, generation/LSN đã xử lý, nguồn bằng chứng, số lượng được kiểm tra, lỗi còn tồn tại và ảnh hưởng tới ứng dụng.

Trong lưu trữ bền vững bằng tệp, báo cáo này là một phần của quy trình phục hồi vận hành. Nó giúp đội ngũ quyết định có thể mở dịch vụ, cần chạy lại recovery, cần rebuild index, cần khôi phục từ backup hay phải giữ một phần dữ liệu ở trạng thái chỉ đọc để điều tra. Mục tiêu là mô tả đúng những gì hệ thống biết và không biết, không suy diễn rằng dữ liệu không xác nhận được chắc chắn đã mất.

## 1. Vì sao phải báo cáo cả phần chưa thể xác nhận?

Giả sử ứng dụng lưu dữ liệu trong segment và dùng journal để ghi nhận giao dịch:

~~~text
store/
  generations/
    generation-000120/
  journal/
    journal-000081.log
    journal-000082.log
  backups/
  recovery/
~~~

Sau khi máy mất điện, recovery có thể:

- Đọc checkpoint generation 120 và xác minh manifest.
- Replay các giao dịch có COMMIT hợp lệ sau checkpoint.
- Bỏ qua một record cuối journal bị cắt giữa chừng.
- Dừng scan khi phát hiện checksum sai ở giữa journal.
- Tìm thấy segment có record nhưng không có bằng chứng commit.
- Không mở được một file backup do lỗi thiết bị.

Nếu báo cáo chỉ ghi `SUCCESS`, các tình huống rất khác nhau này bị che khuất. Một trạng thái active có thể đã được dựng lại nhưng vẫn còn khoảng sequence chưa thể xác minh. Ngược lại, một record không xuất hiện trong index chưa chắc đã mất; nó có thể chưa được replay hoặc index có thể cần rebuild.

Recovery cần trả lời ít nhất bốn câu hỏi:

1. Hệ thống đã xác minh được dữ liệu nào và dựa trên bằng chứng gì?
2. Những giao dịch nào đã được replay, bỏ qua hoặc hoàn tác?
3. Ranh giới cuối cùng mà hệ thống có thể chứng minh là nhất quán nằm ở đâu?
4. Những phần nào chưa thể xác nhận, tại sao và cần hành động gì tiếp theo?

## 2. Phân biệt trạng thái giao dịch và trạng thái dữ liệu

Không nên gộp các khái niệm sau thành một bộ đếm “recovered records”:

| Khái niệm | Ý nghĩa |
|---|---|
| Committed | Journal có quyết định COMMIT hợp lệ cho giao dịch |
| Replayed | Recovery đã áp dụng thao tác redo từ journal/checkpoint |
| Undone | Recovery đã hoàn tác thao tác của giao dịch chưa commit theo protocol |
| Published | Generation chứa trạng thái mới đã được công bố qua active pointer |
| Verified | Dữ liệu vượt qua các kiểm tra integrity và consistency đã định nghĩa |
| Reconstructed | Dữ liệu được dựng lại từ backup, replica hoặc nguồn có thẩm quyền |
| Unconfirmed | Chưa đủ bằng chứng để khẳng định nội dung hoặc trạng thái cuối |

Một giao dịch có thể đã COMMIT nhưng chưa được publish khi process chết. Recovery có thể replay/publish nó sau đó. Ngược lại, một tệp mới có thể tồn tại nhưng giao dịch chưa có COMMIT; không được tính là dữ liệu đã commit chỉ vì thấy file trên đĩa.

Nên báo cáo riêng:

- Số giao dịch commit được nhận diện.
- Số giao dịch redo đã áp dụng.
- Số giao dịch undo đã hoàn tất.
- Số giao dịch duplicate được bỏ qua nhờ idempotency.
- Generation đã publish.
- Số record/tệp đã kiểm tra và xác minh.

Các số liệu này đo những việc khác nhau và không nhất thiết bằng nhau.

## 3. Phân loại kết quả dữ liệu

Một phân loại rõ ràng giúp caller và operator hiểu độ tin cậy:

| Nhãn | Ý nghĩa | Có thể dùng như dữ liệu đã xác nhận? |
|---|---|---|
| `VERIFIED` | Đọc được, đúng format, checksum đúng, tham chiếu hợp lệ và vượt invariant cần thiết | Có, trong phạm vi các kiểm tra đã nêu |
| `REPLAYED_VERIFIED` | Được replay từ giao dịch có commit evidence hợp lệ và trạng thái sau replay đã được kiểm tra | Có |
| `RECONSTRUCTED_VERIFIED` | Được tái dựng từ backup/nguồn có thẩm quyền và vượt validation | Có, nhưng phải ghi nguồn và mức khác biệt so với dữ liệu gốc |
| `UNCONFIRMED` | Có artifact hoặc dấu vết nhưng thiếu bằng chứng về commit, completeness hoặc tính nhất quán | Không được khẳng định là trạng thái chuẩn |
| `UNAVAILABLE` | Dữ liệu cần thiết bị thiếu/hỏng và chưa có nguồn phục hồi đáng tin cậy | Không |
| `EXCLUDED` | Được loại khỏi trạng thái cuối theo protocol, ví dụ transaction chưa commit hoặc duplicate | Không tính là dữ liệu hiện hành |

`UNCONFIRMED` không đồng nghĩa với `UNAVAILABLE`. Một phần dữ liệu có thể vẫn tồn tại trên đĩa nhưng chưa xác định được nó thuộc giao dịch nào hoặc đã commit hay chưa. Không gắn nhãn “mất dữ liệu” nếu bằng chứng chỉ cho thấy “chưa thể xác nhận”.

## 4. Mức độ bằng chứng

Báo cáo nên nói rõ vì sao một phần dữ liệu được coi là đáng tin cậy. Có thể dùng các mức bằng chứng sau:

| Mức | Bằng chứng | Kết luận được phép |
|---|---|---|
| A — Đầy đủ | Commit record hợp lệ, artifact tồn tại, checksum khớp, record/index và invariant đều đạt | Có thể xác nhận trong phạm vi kiểm tra |
| B — Tái dựng có kiểm chứng | Nguồn backup/replica được xác minh, restore hoàn tất và dữ liệu vượt validation | Có thể xác nhận là bản tái dựng từ nguồn đã nêu |
| C — Cấu trúc hợp lệ, provenance thiếu | Record parse được và checksum đúng nhưng thiếu commit marker hoặc nguồn gốc giao dịch | Chỉ báo là chưa xác nhận |
| D — Chỉ có dấu vết | Tên file, log vận hành, PID hoặc timestamp nhưng thiếu dữ liệu kiểm chứng | Không dùng làm bằng chứng tính đúng |
| X — Mâu thuẫn | Journal, manifest, checksum hoặc generation không khớp nhau | Dừng xác nhận và điều tra |

Checksum đúng chỉ chứng minh byte khớp với digest được dùng để so sánh. Nó không tự chứng minh giao dịch đã commit, dữ liệu đúng nghiệp vụ hoặc digest đến từ nguồn đáng tin cậy.

Tương tự, log ứng dụng nói “write complete” không thay thế commit record đã force. Nếu hệ thống không ghi lại bằng chứng cần thiết, báo cáo phải nêu giới hạn đó thay vì suy luận từ thời gian hoặc tên file.

## 5. Xác định ranh giới an toàn cuối cùng

Recovery report phải nêu được điểm cuối cùng mà hệ thống có thể xác minh. Tùy kiến trúc, điểm đó có thể gồm:

- Checkpoint ID và generation.
- Journal sequence hoặc LSN cuối cùng đã scan đầy đủ.
- LSN cuối cùng có record framing và checksum hợp lệ.
- LSN cuối cùng của một giao dịch đã commit và được áp dụng.
- Transaction ID cuối cùng được replay thành công.
- Generation cuối cùng đã publish và đọc lại được.
- Segment ID, offset hoặc file range cuối cùng đã xác minh.

Ví dụ:

~~~text
checkpointGeneration: 120
checkpointManifestSha256: 8b2...
scanStartLsn: 880000
lastCompleteRecordLsn: 884120
lastCommittedLsn: 884096
lastAppliedLsn: 884096
firstUncertainLsn: 884121
publishedGeneration: 121
~~~

Các trường trên là ví dụ, không phải mọi hệ thống đều có đủ LSN. `lastCompleteRecordLsn` có thể lớn hơn `lastCommittedLsn` vì journal chứa PREPARE hoặc record khác chưa tạo quyết định commit. `publishedGeneration` chỉ được báo sau khi active pointer được xác minh.

Nếu journal có sequence gap hoặc corruption giữa file, không thể giả định phần sau gap đã được xử lý. Ghi chính xác đoạn đã scan, vị trí dừng, lý do dừng và các segment journal chưa thể đọc.

## 6. Phân biệt tail chưa hoàn chỉnh và corruption ở giữa journal

Hai tình huống cần được báo cáo khác nhau:

**Tail không hoàn chỉnh:** record cuối bị cắt do process/power failure. Nếu protocol cho phép, recovery có thể dừng tại record cuối hợp lệ và bỏ phần byte tail chưa hoàn chỉnh. Báo cáo phải ghi offset bắt đầu tail, số byte tail và LSN cuối hợp lệ.

**Corruption ở giữa journal:** một record trước EOF có checksum sai, length không hợp lệ hoặc sequence mâu thuẫn. Các record sau vị trí đó không được tự động coi là đã scan. Dừng hoặc chuyển sang quy trình phục hồi từ backup/replica; không tự bỏ qua record hỏng rồi áp dụng các record phía sau nếu không có protocol chứng minh được tính độc lập.

Ví dụ bảng kết quả:

| Vấn đề | Báo cáo | Hành động |
|---|---|---|
| Tail cuối thiếu vài byte | `TRUNCATED_TAIL` tại offset/LSN cụ thể | Bỏ tail theo protocol, ghi lại boundary |
| CRC sai ở giữa journal | `MID_LOG_CORRUPTION` | Dừng scan và khoanh vùng phần sau chưa xác nhận |
| Thiếu một journal segment | `MISSING_LOG_SEGMENT` | Tìm backup/replica; không suy đoán sequence bị thiếu |
| Sequence lặp với payload khác | `SEQUENCE_CONFLICT` | Dừng recovery và điều tra |
| Sequence gap không được protocol cho phép | `SEQUENCE_GAP` | Đánh dấu khoảng chưa xác nhận |

## 7. Xác minh các lớp dữ liệu sau recovery

Một report nên tách kết quả theo lớp thay vì chỉ ghi một cờ chung:

1. **File integrity:** file tồn tại, kích thước hợp lý và checksum khớp.
2. **Record integrity:** framing, magic, version, length và checksum record hợp lệ.
3. **Journal integrity:** sequence, transaction ID, PREPARE/COMMIT và CRC hợp lệ.
4. **Index integrity:** entry trỏ tới segment/offset hợp lệ; key trong record khớp key trong index.
5. **Referential integrity:** quan hệ giữa record, index, manifest và segment không bị dangling.
6. **Semantic integrity:** uniqueness, sequence, balance, state transition và các invariant nghiệp vụ đạt.
7. **Publication integrity:** active pointer trỏ tới generation đã xác minh.

Một file có SHA-256 khớp vẫn có thể chứa index sai. Một record có CRC đúng vẫn có thể thuộc transaction chưa commit. Một generation có manifest hợp lệ vẫn có thể vi phạm quy tắc nghiệp vụ. Report phải chỉ ra lớp nào đã chạy và lớp nào chưa chạy.

## 8. Báo cáo số lượng mà không tạo cảm giác chắc chắn giả

Mỗi counter cần có phạm vi và mẫu số:

| Counter | Cách hiểu |
|---|---|
| `recordsScanned` | Số record thực sự được đọc trong phạm vi scan |
| `recordsVerified` | Số record vượt qua các kiểm tra đã định nghĩa |
| `recordsReplayed` | Số record/operation được áp dụng từ redo |
| `recordsReconstructed` | Số record được dựng từ nguồn phục hồi |
| `recordsUnconfirmed` | Số record đã phát hiện nhưng chưa đủ bằng chứng |
| `recordsUnavailable` | Số record được xác định cần thiết nhưng không đọc/khôi phục được |
| `transactionsCommitted` | Số transaction có COMMIT hợp lệ |
| `transactionsUndone` | Số transaction chưa commit đã được undo |
| `transactionsSkipped` | Số transaction không áp dụng, ví dụ duplicate hoặc aborted |

Không dùng `recordsVerified / recordsExpected` nếu `recordsExpected` chỉ là ước lượng hoặc không biết đầy đủ. Khi mẫu số không chắc chắn, ghi `expectedCount: null` hoặc `countBasis: "unknown"` thay vì tạo tỷ lệ phần trăm giả.

Nếu một record được replay và sau đó verified, đừng cộng nó hai lần vào tổng record duy nhất. Có thể báo cáo các counter theo hành động riêng, đồng thời có một phân loại cuối cùng loại trừ lẫn nhau cho từng record.

## 9. Outcome tổng thể của recovery

Một status tổng thể hữu ích:

| Outcome | Điều kiện |
|---|---|
| `COMPLETE` | Mọi phạm vi bắt buộc đã được xử lý và xác minh; không còn vùng dữ liệu bắt buộc chưa xác nhận |
| `PARTIAL` | Có một generation nhất quán dùng được, nhưng còn một hoặc nhiều vùng chưa xác nhận/không khả dụng |
| `BLOCKED` | Recovery dừng vì thiếu nguồn, corruption hoặc conflict cần quyết định vận hành |
| `FAILED` | Không tạo được trạng thái phục hồi hợp lệ theo protocol |

`PARTIAL` không nhất thiết có nghĩa ứng dụng phải ngừng hoàn toàn. Có thể cho phép read-only trên generation đã xác minh nếu nghiệp vụ và policy cho phép, nhưng phải giới hạn rõ các API không thể bảo đảm. `BLOCKED` không được chuyển thành `COMPLETE` chỉ vì service process khởi động được.

Nên có thêm `serviceReadiness` riêng:

- `READY`: có thể phục vụ theo phạm vi đã xác nhận.
- `READ_ONLY`: chỉ cho phép truy vấn trên dữ liệu đã xác minh.
- `RESTRICTED`: một số tenant/shard/feature bị khóa.
- `NOT_READY`: không mở traffic cho tới khi xử lý xong.

Outcome recovery mô tả chất lượng kết quả; readiness mô tả hành vi dịch vụ được phép.

## 10. Mẫu recovery report

Ví dụ một report sau khi checkpoint 120 được xác minh, một số transaction được replay và journal có tail chưa hoàn chỉnh:

~~~json
{
  "reportVersion": 1,
  "recoveryRunId": "recovery-2026-12-09-001",
  "startedAt": "2026-12-09T02:10:00Z",
  "completedAt": "2026-12-09T02:12:18Z",
  "outcome": "PARTIAL",
  "serviceReadiness": "READ_ONLY",
  "source": {
    "checkpointGeneration": 120,
    "checkpointManifestSha256": "8b2...",
    "journalSegments": [
      "journal-000081.log",
      "journal-000082.log"
    ]
  },
  "boundary": {
    "scanStartLsn": 880000,
    "lastCompleteRecordLsn": 884120,
    "lastCommittedLsn": 884096,
    "lastAppliedLsn": 884096,
    "firstUncertainLsn": 884121,
    "publishedGeneration": 121
  },
  "counts": {
    "transactionsCommitted": 96,
    "transactionsReplayed": 94,
    "transactionsAlreadyApplied": 2,
    "transactionsUndone": 3,
    "recordsScanned": 25000,
    "recordsVerified": 24980,
    "recordsReconstructed": 0,
    "recordsUnconfirmed": 20,
    "recordsUnavailable": 0,
    "expectedCount": null
  },
  "uncertainties": [
    {
      "code": "TRUNCATED_TAIL",
      "fromLsn": 884121,
      "file": "journal-000082.log",
      "byteOffset": 99102,
      "evidence": "Header đọc được một phần; payload và CRC không đầy đủ",
      "description": "Record cuối không đủ byte để xác minh",
      "impact": "Không thể xác nhận các thao tác nằm trong tail chưa hoàn chỉnh",
      "nextAction": "Giữ bản journal gốc và đối chiếu backup/replica"
    }
  ],
  "checks": {
    "manifest": "PASS",
    "fileChecksums": "PASS",
    "recordFraming": "PASS_WITH_TAIL",
    "journal": "PASS_WITH_TAIL",
    "indexReferences": "PASS",
    "businessInvariants": "NOT_RUN",
    "activePointerReadback": "PASS"
  }
}
~~~

Các con số chỉ minh họa. Trong hệ thống thực tế, `transactionsCommitted` không nhất thiết bằng `transactionsReplayed` vì một số transaction có thể đã được áp dụng trong checkpoint hoặc được nhận diện là đã áp dụng. `recordsUnconfirmed` phải gắn với phạm vi cụ thể; không được suy ra rằng chúng là toàn bộ record bị mất.

## 11. Ghi rõ phần chưa thể xác nhận

Mỗi uncertainty item nên có:

- Mã lỗi ổn định.
- Phạm vi: transaction ID, LSN range, segment, file path hoặc record key đã che.
- Bằng chứng đã quan sát.
- Kiểm tra nào không thể hoàn tất.
- Lý do: thiếu file, checksum sai, không có COMMIT, schema không hỗ trợ, source không truy cập được hoặc conflict.
- Ảnh hưởng tới dữ liệu và API.
- Hành động tiếp theo.
- Trạng thái xử lý: open, investigating, mitigated, resolved.

Ví dụ:

| Phát hiện | Có thể nói | Không nên nói |
|---|---|---|
| PREPARE không có COMMIT | Giao dịch chưa có bằng chứng commit; không áp dụng vào trạng thái cuối | Giao dịch chắc chắn đã mất |
| Segment tồn tại nhưng checksum sai | Nội dung segment không xác minh được | Tất cả record trong kho đều hỏng |
| Index trỏ tới offset ngoài EOF | Entry đó không hợp lệ; cần rebuild/điều tra | Record chắc chắn không còn ở nguồn nào |
| Backup không truy cập được | Chưa thể xác minh bản backup đó | Không còn backup nào khác |
| Journal tail bị cắt | Phần tail không đủ bằng chứng parse/commit | Mọi giao dịch sau checkpoint đều mất |
| Semantic checks chưa chạy | Tính hợp lệ nghiệp vụ chưa được xác nhận | Dữ liệu đã đạt toàn bộ validation |

Ngôn ngữ của report nên mô tả bằng chứng và giới hạn. Tránh từ tuyệt đối như “toàn vẹn hoàn toàn”, “không mất dữ liệu” hoặc “đã khôi phục tất cả” nếu không có cơ sở kiểm chứng tương ứng.

## 12. Tách lỗi đã xử lý và lỗi còn mở

Một recovery report có thể chứa cả cảnh báo đã được xử lý và uncertainty còn tồn tại. Cần phân biệt:

- `RESOLVED`: đã có bằng chứng mới và kiểm tra lại thành công.
- `MITIGATED`: đã giới hạn tác động, ví dụ tắt một shard hoặc chuyển read-only, nhưng nguyên nhân chưa được giải quyết.
- `OPEN`: chưa có cách xác minh hoặc xử lý xong.
- `ACCEPTED_RISK`: người có thẩm quyền đã chấp nhận rủi ro có ghi nhận; không có nghĩa dữ liệu đã được xác minh.

Không xóa uncertainty đã resolved khỏi lịch sử. Ghi liên kết tới report/run mới, evidence mới và thời điểm resolution để có thể audit.

## 13. Ví dụ mô hình dữ liệu report trong Java

Dùng kiểu riêng cho outcome, boundary và uncertainty giúp tránh nhầm lẫn giữa số 0 và giá trị chưa biết:

~~~java
import java.time.Instant;
import java.util.List;

enum RecoveryOutcome {
    COMPLETE,
    PARTIAL,
    BLOCKED,
    FAILED
}

enum Readiness {
    READY,
    READ_ONLY,
    RESTRICTED,
    NOT_READY
}

enum DataDisposition {
    VERIFIED,
    REPLAYED_VERIFIED,
    RECONSTRUCTED_VERIFIED,
    UNCONFIRMED,
    UNAVAILABLE,
    EXCLUDED
}

record RecoveryBoundary(
        Long scanStartLsn,
        Long lastCompleteRecordLsn,
        Long lastCommittedLsn,
        Long lastAppliedLsn,
        Long firstUncertainLsn,
        Long publishedGeneration) {}

record RecoveryCounts(
        long transactionsCommitted,
        long transactionsReplayed,
        long transactionsAlreadyApplied,
        long transactionsUndone,
        long transactionsSkipped,
        long recordsScanned,
        long recordsVerified,
        long recordsReconstructed,
        long recordsUnconfirmed,
        long recordsUnavailable,
        Long expectedRecords) {}

record Uncertainty(
        String code,
        String scope,
        String evidence,
        String impact,
        String nextAction) {}

record RecoveryReport(
        int reportVersion,
        String runId,
        Instant startedAt,
        Instant completedAt,
        RecoveryOutcome outcome,
        Readiness readiness,
        RecoveryBoundary boundary,
        RecoveryCounts counts,
        List<Uncertainty> uncertainties) {}
~~~

Các trường LSN/generation có thể là `null` khi hệ thống không có thông tin hoặc không thể xác định. Không gán 0 cho giá trị không biết vì 0 có thể là một LSN/generation hợp lệ.

Trong triển khai thật, nên dùng `List.copyOf()` khi tạo report bất biến, validate các counter không âm, bảo đảm `completedAt` không trước `startedAt`, và kiểm tra consistency giữa outcome, readiness và uncertainty list.

## 14. Kiểm tra tính nhất quán của report

Trước khi ghi report, chạy các kiểm tra logic:

- `recordsVerified` không vượt `recordsScanned`.
- `recordsReconstructed` được tách riêng, không cộng trùng vào `recordsVerified` nếu chưa định nghĩa rõ.
- Counter không âm và không overflow.
- `lastAppliedLsn` không vượt LSN đã scan/commit theo protocol.
- `publishedGeneration` chỉ có giá trị khi active pointer đã được đọc lại và xác minh.
- `COMPLETE` không được có uncertainty bắt buộc còn mở.
- `BLOCKED`/`FAILED` không được báo `READY` nếu chưa có policy cho phép.
- `expectedRecords` chỉ có giá trị khi nguồn kỳ vọng đáng tin cậy.
- Mọi uncertainty phải có scope và next action hoặc lý do không thể xử lý.

Không đặt `outcome = COMPLETE` chỉ vì `uncertainties` rỗng. Có thể validator chưa chạy hoặc nguồn dữ liệu chưa được kiểm kê. Report cần nêu các check đã chạy, bỏ qua và không áp dụng.

## 15. Ví dụ tổng hợp outcome

Một hàm phân loại đơn giản:

~~~java
static RecoveryOutcome classify(
        boolean requiredChecksCompleted,
        boolean hasOpenRequiredUncertainty,
        boolean usableGenerationPublished,
        boolean recoveryStoppedByFatalError) {
    if (recoveryStoppedByFatalError) {
        return usableGenerationPublished
            ? RecoveryOutcome.PARTIAL
            : RecoveryOutcome.FAILED;
    }
    if (!usableGenerationPublished) {
        return RecoveryOutcome.BLOCKED;
    }
    if (!requiredChecksCompleted || hasOpenRequiredUncertainty) {
        return RecoveryOutcome.PARTIAL;
    }
    return RecoveryOutcome.COMPLETE;
}
~~~

Đây chỉ là ví dụ policy. Ứng dụng phải định nghĩa `requiredChecksCompleted` và `usableGenerationPublished` theo loại dữ liệu, RPO/RTO và yêu cầu nghiệp vụ. Một generation có thể dùng được cho read-only nhưng không đủ điều kiện nhận write traffic.

## 16. Phân biệt dữ liệu không xác nhận và giao dịch chưa commit

Một giao dịch có PREPARE nhưng không có COMMIT thường được xem là chưa commit theo protocol. Recovery không áp dụng nó vào trạng thái cuối. Điều này không có nghĩa mọi byte mà writer đã ghi đều biến mất; artifact staging hoặc record append có thể còn trên đĩa.

Báo cáo cần tách:

- `UNCOMMITTED_EXCLUDED`: giao dịch bị loại khỏi trạng thái chuẩn vì chưa có commit decision.
- `UNCONFIRMED`: không xác định được transaction boundary hoặc bằng chứng commit do journal hỏng/thiếu.
- `UNAVAILABLE`: dữ liệu cần thiết cho trạng thái chuẩn không còn đọc/khôi phục được.

Nếu transaction chưa commit nhưng caller đã nhận phản hồi thành công do bug hoặc thứ tự force sai, đây là một vi phạm protocol nghiêm trọng. Báo cáo nên ghi nhận như một uncertainty về semantics của hệ thống, không chỉ là một tail record bình thường.

## 17. Phân biệt đã replay và đã publish

Recovery có thể đã áp dụng redo vào một generation staging nhưng chưa thay active pointer. Khi đó:

- Transaction có thể được đánh dấu `REPLAYED`.
- Generation candidate có thể đã vượt validation.
- Reader vẫn nhìn thấy generation cũ.
- Dịch vụ chưa được báo rằng dữ liệu mới đã active.

Chỉ khi active pointer được publish và readback thành công mới ghi `publishedGeneration`. Nếu atomic move đã xảy ra nhưng directory sync thất bại, report cần phân biệt `VISIBLE_BUT_DURABILITY_UNCONFIRMED` hoặc trạng thái tương đương.

Không báo “recovery complete” cho caller nếu commit đã force nhưng active pointer chưa được xác minh, trừ khi API của hệ thống định nghĩa rõ commit acknowledgement chỉ có nghĩa quyết định commit đã bền vững và reader sẽ thấy sau recovery. Hai semantics này cần được tài liệu hóa.

## 18. Báo cáo khi dùng backup hoặc nguồn thay thế

Nếu recovery lấy dữ liệu từ backup, replica hoặc export, phải ghi:

- Backup ID và thời điểm tạo theo nguồn.
- Snapshot generation hoặc checkpoint LSN của backup.
- Checksum/manifest đã xác minh.
- Khoảng journal cần replay sau backup.
- Transaction nào được áp dụng từ backup và journal.
- Có phần nào bị bỏ do không có log tiếp nối hay không.
- Dữ liệu nào được tái dựng thay vì byte-for-byte restore.
- Các kiểm tra đã chạy sau restore.

Một backup có checksum đúng vẫn có thể cũ. Checksum chứng minh nội dung backup khớp digest, không chứng minh backup chứa tất cả giao dịch mới nhất. Cần xác định recovery point và khoảng thay đổi sau backup.

Nếu dùng nhiều nguồn, ghi provenance theo từng phạm vi. Ví dụ một shard có thể được phục hồi từ backup A, shard khác từ backup B; không gán một timestamp duy nhất cho toàn bộ dữ liệu nếu chúng không cùng snapshot.

## 19. Báo cáo khi rebuild index

Index có thể được dựng lại từ segment hợp lệ. Khi đó report nên ghi:

- Index generation cũ có bị bỏ hay không.
- Danh sách segment đã scan.
- Segment nào không đọc được hoặc bị quarantine.
- Số record hợp lệ được dùng để tạo entry.
- Số duplicate key, tombstone và record version cũ.
- Quy tắc chọn phiên bản hiện hành.
- Checksum của index mới.
- Kết quả lookup sampling hoặc full verification.

Nếu một segment không thể scan, index rebuild chỉ bao phủ các segment còn lại. Không ghi “index rebuilt successfully” mà bỏ qua phạm vi thiếu. Ghi rõ index mới là complete trong phạm vi nào và keyspace nào chưa xác nhận.

## 20. Lưu report an toàn

Recovery report là artifact vận hành có giá trị điều tra. Không ghi đè report của lần chạy trước. Dùng một run ID duy nhất và lưu report trong thư mục audit/recovery riêng, tách khỏi segment/index nguồn:

~~~text
store/
  recovery/
    recovery-2026-12-09-001/
      progress.log
      report.json
      report.sha256
~~~

Gợi ý:

- Ghi progress event append-only để biết recovery đã đi tới đâu nếu process crash lần nữa.
- Ghi final report vào file tạm, force, đọc lại và parse xác minh.
- Atomic move file tạm thành `report.json`.
- Đồng bộ directory metadata theo yêu cầu durability.
- Tính checksum report và lưu digest riêng hoặc trong audit catalog tin cậy.
- Giới hạn quyền ghi/xóa và retention của thư mục report.
- Không ghi payload nhạy cảm, credential hoặc dữ liệu cá nhân không cần thiết.

Nếu final report không ghi được, không sửa ngược trạng thái dữ liệu đã recovery chỉ để làm report thành công. Ghi nhận `RECOVERY_RESULT_REPORT_PENDING` qua kênh giám sát khác và retry việc lưu report. Kết quả phục hồi dữ liệu và khả năng lưu báo cáo là hai trạng thái riêng.

## 21. Ví dụ ghi report bằng safe replace

Ví dụ sau giả định `reportBytes` đã được serialize, validate và có run ID duy nhất. Temp file phải nằm cùng thư mục với report đích:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeReportAtomically(
        Path reportTemp,
        Path reportFinal,
        byte[] reportBytes) throws IOException {
    Path temp = reportTemp.toAbsolutePath().normalize();
    Path target = reportFinal.toAbsolutePath().normalize();
    if (!temp.getParent().equals(target.getParent())) {
        throw new IOException("Report temp must share the target directory");
    }

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(reportBytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Report write made no progress");
            }
        }
        channel.force(true);
    }

    // Verify temp bytes before publishing the report.
    byte[] persisted = Files.readAllBytes(temp);
    if (!java.util.Arrays.equals(reportBytes, persisted)) {
        throw new IOException("Recovery report readback mismatch");
    }

    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

Ví dụ dùng `CREATE_NEW` để không ghi đè một temp file còn sót từ lần chạy trước. Production code còn cần directory sync adapter và phải xử lý trường hợp target đã tồn tại theo policy. Nếu atomic move hoặc readback thất bại, giữ evidence và báo report chưa được publish; không tuyên bố report đã bền vững.

Tạo riêng thư mục theo `runId` bằng thao tác tạo thư mục độc quyền trước khi ghi report, để chỉ một recovery worker sở hữu đích đó. Giới hạn kích thước report trước `readAllBytes`; với report lớn, xác minh theo luồng bằng digest thay vì cấp phát toàn bộ nội dung.

## 22. Thời gian và thứ tự sự kiện

Timestamp giúp điều tra nhưng không nên là cơ sở duy nhất để xác định thứ tự transaction:

- Đồng hồ hệ thống có thể sai hoặc bị chỉnh.
- Nhiều host có thể lệch clock.
- File modification time có độ phân giải khác nhau.
- Copy/restore có thể giữ hoặc thay timestamp.

Ưu tiên journal sequence, LSN, generation và transaction ID để xác định thứ tự logic. Timestamp nên ghi ISO-8601 UTC, kèm nguồn clock/host nếu cần so sánh. Nếu không xác định được thời điểm chính xác, ghi khoảng hoặc `unknown`; không suy ra thứ tự commit từ file mtime.

## 23. Bảo vệ tính riêng tư và an toàn của report

Recovery report thường được gửi tới log tập trung hoặc ticket vận hành. Chỉ đưa thông tin cần thiết:

- Mask business key hoặc dùng hash có salt theo policy.
- Không đưa payload record vào uncertainty description.
- Không ghi secret, token, đường dẫn chứa thông tin cá nhân hoặc credential.
- Giới hạn quyền truy cập report theo vai trò.
- Ghi audit khi report được tải xuống hoặc chỉnh sửa metadata.
- Không để report chứa path tùy ý có thể bị công cụ cleanup dùng trực tiếp.

Nếu cần điều tra một record cụ thể, dùng segment ID, offset, LSN và correlation ID. Người có quyền mới tra ngược sang dữ liệu chi tiết.

## 24. Kiểm thử recovery report

Test phải kiểm tra nội dung report cùng với trạng thái dữ liệu sau recovery:

| Kịch bản | Kết quả report mong đợi |
|---|---|
| Journal sạch, mọi transaction commit và verified | `COMPLETE`, boundary và counts đầy đủ |
| Tail record bị truncate | `PARTIAL` hoặc outcome theo policy; có `TRUNCATED_TAIL` và first uncertain position |
| Corruption ở giữa journal | `BLOCKED` hoặc `PARTIAL`; phần sau corruption không được ghi là scanned |
| PREPARE không có COMMIT | Transaction được ghi là excluded/uncommitted |
| COMMIT đã force nhưng CURRENT chưa đổi | Ghi replay/redo và publish generation sau recovery |
| Index dangling pointer | Ghi số entry lỗi, rebuild scope và kết quả kiểm tra lại |
| Backup cũ nhưng checksum đúng | Ghi recovery point và khoảng log chưa có |
| Semantic check chưa chạy | Check status `NOT_RUN`, không báo complete |
| Một shard không truy cập được | Ghi shard scope `UNAVAILABLE` hoặc `UNCONFIRMED`, readiness bị giới hạn |
| Report file write thất bại | Recovery result tách khỏi `reportPersistence` chưa hoàn tất |
| Recovery crash khi đang chạy | Progress log cho phép xác định checkpoint của recovery run |
| Retry cùng recovery run ID | Không nhân đôi transaction application hoặc report identity |

Thêm test property cho counter không âm, LSN ordering, outcome/readiness consistency và uncertainty scope. Test report serialization phải round-trip để bảo đảm `null` không bị đổi thành 0 hoặc ngược lại.

## 25. Checklist trước khi công bố kết quả recovery

- Có xác định checkpoint/generation và journal scan range?
- Có ghi last complete record, last committed và last applied boundary riêng?
- Có phân biệt committed, replayed, undone, published và verified?
- Mỗi counter có định nghĩa và phạm vi rõ ràng?
- Có phân biệt `UNCONFIRMED`, `UNAVAILABLE` và `EXCLUDED`?
- Có ghi lý do và evidence cho từng vùng chưa xác nhận?
- Tail truncation được phân biệt với corruption ở giữa journal?
- Có kiểm tra file, record, journal, index, reference và semantic invariant?
- Có ghi nguồn backup/replica và recovery point nếu dùng?
- Có nêu generation active đã readback hay chưa?
- Có tách outcome recovery khỏi service readiness?
- Có tránh kết luận “mất dữ liệu” khi chỉ thiếu bằng chứng?
- Report được ghi an toàn, readback và giữ riêng theo recovery run?
- Có bảo vệ payload nhạy cảm và giới hạn quyền truy cập report?
- Có test các kịch bản partial recovery, corruption, retry và report write failure?

## Kết luận

Recovery report phải mô tả bằng chứng, ranh giới và phần chưa thể xác nhận. Hãy tách trạng thái commit, replay, undo, publish và verify; ghi rõ checkpoint/generation, LSN cuối hợp lệ, LSN cuối commit/applied và vị trí đầu tiên còn không chắc chắn. Phân loại dữ liệu thành verified, reconstructed, unconfirmed, unavailable hoặc excluded; mỗi uncertainty cần scope, nguyên nhân, tác động và bước tiếp theo. Không biến “chưa xác nhận” thành “đã mất”, cũng không báo “khôi phục hoàn tất” khi các kiểm tra bắt buộc chưa chạy. Lưu report như một artifact riêng có run ID, checksum và readback để kết quả recovery có thể được audit và so sánh qua các lần chạy.
