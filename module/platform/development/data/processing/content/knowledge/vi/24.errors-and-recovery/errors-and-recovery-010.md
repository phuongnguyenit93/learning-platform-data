# Chạy lại dữ liệu lỗi sau khi đã sửa nguyên nhân

Trong **DATA_PROCESSING**, lỗi không phải lúc nào cũng xảy ra vì một bản ghi “xấu”. Một pipeline có thể dừng do parser chưa hỗ trợ schema mới, bảng tham chiếu chưa sẵn sàng, sink tạm mất kết nối, thuật toán xử lý sai dữ liệu `null` hoặc một bản sửa hồi tố làm thay đổi kết quả trước đó. Khi nguyên nhân đã được khắc phục, câu hỏi quan trọng không chỉ là **“chạy lại bằng cách nào?”** mà còn là **“chạy lại chính xác những dữ liệu nào, theo quy tắc nào, từ trạng thái nào, để không bỏ sót hoặc nhân đôi kết quả?”**.

Bài thuộc chương **Lỗi và khôi phục** hướng dẫn cách thiết kế quy trình **re-drive/replay dữ liệu lỗi sau khi đã sửa nguyên nhân**, từ nhận diện phạm vi ảnh hưởng, bảo quản bản ghi lỗi và chọn phương án tái xử lý tới idempotency, checkpoint, correction, đối soát và công bố an toàn. Các ví dụ dùng **Java 17, Java Collections, Stream API** và đặt trong bối cảnh **batch, micro-batch, streaming, join, grouping/aggregation và xử lý phân tán**.

**Nguyên tắc trung tâm:** *sửa nguyên nhân chỉ làm cho bản ghi có khả năng xử lý thành công; nó không tự khôi phục những bản ghi đã mất, không tự loại bỏ những hiệu ứng đã ghi trước đó và không làm kết quả cũ trở nên nhất quán*. Quy trình chạy lại phải có **đầu vào xác định, hợp đồng phiên bản, trạng thái xử lý, ranh giới commit và chứng cứ đối soát**.

## 1. Tình huống xuyên suốt: cập nhật parser, xử lý lại bản ghi bị lỗi

Một stream đơn hàng chứa giá trị bằng tiền:

| Record | Schema | Nội dung tiền | Ý nghĩa |
|---|---|---|---|
| E1 | v1 | `"200.00"` | 200.00 đơn vị tiền |
| E2 | v1 | `"50.00"` | 50.00 đơn vị tiền |
| E3 | v2 | `"12500"` | 12.500 *minor units* = 125.00 đơn vị tiền |
| E4 | v1 | `"not-a-number"` | Dữ liệu lỗi, không thể xác định số tiền |

Phiên bản parser cũ chỉ hiểu schema v1:

~~~text
Source E1(v1)  -> parse OK     -> sink APPLIED 200.00
Source E2(v1)  -> parse OK     -> sink APPLIED  50.00
Source E3(v2)  -> SCHEMA_UNSUPPORTED -> failed-record store
Source E4(v1)  -> MALFORMED_AMOUNT   -> failed-record store

Tổng đã ghi an toàn: 250.00
Bản ghi chờ xử lý lại: E3, E4
~~~

Nhóm phát triển bổ sung parser hỗ trợ schema v2 với quy tắc **minor units / 100**. Khi phát hành bản sửa:

- **E3** cần được chạy lại bằng parser mới và ghi thêm đóng góp **125.00**, đưa tổng thành **375.00**.
- **E4** vẫn có payload `not-a-number`: cập nhật parser v2 không sửa được dữ liệu sai này. E4 phải tiếp tục ở trạng thái unresolved hoặc có bản correction nguồn hợp lệ.
- Nếu E1 bị phát lại do consumer restart, sink phải **không cộng thêm 200.00**.
- Nếu kết quả của E3 thực tế **đã ghi sink** nhưng ACK về consumer bị mất, chạy lại vẫn phải tránh cộng đôi.
- Nếu báo cáo 250.00 trước đó đã được công bố là `FINAL`, phải dùng cơ chế **correction, upsert hoặc phiên bản báo cáo mới** thay vì lặng lẽ ghi thêm và không giải thích.

Một bản vá parser **chưa phải** bằng chứng recovery thành công. Recovery được chứng minh khi **đủ bản ghi chịu ảnh hưởng đã được giải quyết**, kết quả đúng, không lặp và trạng thái nguồn/sink/checkpoint an toàn.

## 2. Phân biệt retry, re-drive, replay và recompute

| Hoạt động | Ý nghĩa | Khi phù hợp | Giới hạn |
|---|---|---|---|
| **Retry** | Thử lại một operation thất bại, thường cùng logic và input | HTTP 503, DB tạm timeout | Không sửa lỗi parser/code không tương thích |
| **Re-drive từ failure store/DLQ** | Chạy lại các bản ghi đã phân loại thất bại | Đã cập nhật parser hoặc reference | Failure store phải giữ đủ raw payload và provenance |
| **Replay từ source log** | Đọc lại một khoảng vị trí nguồn đã xác định | Thiếu DLQ, lỗi phạm vi partition/range | Source còn retention, nguy cơ đọc lại record đã thành công |
| **Recompute batch/partition** | Tính lại toàn bộ snapshot/chunk và thay kết quả | Aggregate cũ không có inverse, kết quả phụ thuộc toàn lô | Cần staging/atomic publish và snapshot bất biến |
| **Correction/retraction** | Thu hồi đóng góp cũ rồi thêm đóng góp đúng | Fact đã ảnh hưởng tổng/group trước đó | Sink và downstream phải hiểu revision |
| **Backfill** | Bổ sung dữ liệu của khoảng lịch sử đã thiếu | Dữ liệu đến muộn hoặc khôi phục từ archive | Có thể chạm trạng thái/báo cáo đã chốt |
| **Compensation** | Tạo hành động nghiệp vụ đảo/điều chỉnh side effect đã có | Giao dịch hay tác động ngoài không thể rollback vật lý | Không đồng nghĩa xóa log cũ hoặc thực hiện lại tác động |

**Không nên gọi mọi hành động là retry.** Một bản ghi lỗi vì quy tắc `schemaVersion=2` không hỗ trợ có thể thất bại mãi nếu chỉ retry với parser cũ. Mặt khác, nếu lỗi do DB gián đoạn 10 giây thì sửa code/recompute toàn bộ tháng là không cần thiết.

### Hai kiểu câu hỏi khôi phục

1. **Lỗi trước khi có output hợp lệ:** cần áp dụng đóng góp của record **một lần**, có thể re-drive chỉ record lỗi.
2. **Output đã ghi nhưng sai:** cần biết đóng góp cũ, cách thay thế/thu hồi và phụ thuộc downstream; chỉ “chạy thêm record đúng” sẽ không loại bỏ giá trị sai.

## 3. Phân loại lỗi trước khi quyết định chạy lại

| Loại lỗi | Ví dụ | Cách khắc phục gốc | Chính sách re-drive |
|---|---|---|---|
| **Transient infrastructure** | HTTP 503, kết nối DB đứt | Khôi phục nguồn/sink, giới hạn tải | Retry có backoff/deadline và idempotency |
| **Schema compatibility** | Payload v2, parser chỉ hiểu v1 | Bổ sung decoder/migration đúng version | Re-drive đúng nhóm `SCHEMA_UNSUPPORTED` |
| **Malformed source data** | Giá là chuỗi vô nghĩa | Sửa nguồn, phát correction/version mới | Không cố parse bừa; cần bản sửa hợp lệ |
| **Reference unavailable** | Thiếu giá trong snapshot chưa bootstrap | Chờ ref READY hoặc sửa nguồn tham chiếu | Re-drive khi có snapshot/reference version được xác minh |
| **Business validation** | Số lượng âm trái hợp đồng | Sửa upstream hoặc điều chỉnh quy tắc có phê duyệt | Quarantine/reprocess theo rule version phù hợp |
| **Logic bug** | Nhân tiền với 100 sai | Sửa code, regression test, xác định phạm vi ảnh hưởng | Recompute/retraction cả record đã “thành công nhưng sai” |
| **State/order corruption** | Áp version 12 trước 11 | Khôi phục state, xử lý gap và thứ tự | Replay từ checkpoint/snapshot phù hợp |
| **Unknown sink outcome** | Ghi đã thành công nhưng timeout trả về | Kiểm tra commit/result ID và tính idempotent | Retry an toàn, không cộng trùng |
| **Poison message** | Một event luôn làm parser crash | Chặn/quarantine có reason, xử lý code hoặc data | Không retry vô hạn gây nghẽn partition |
| **Non-deterministic external input** | Lookup latest đổi giữa lần chạy | Pin snapshot/ghi provenance | Không cam kết tái hiện nếu không có lịch sử |

**Quan trọng:** chỉ nhìn exception type không đủ. `IllegalArgumentException` có thể do dữ liệu đầu vào, bug logic hoặc schema drift. Phải dựa vào **failure stage, input version, error code, sự lặp lại và hợp đồng nghiệp vụ**.

### Không đồng nhất “permanent” với “không bao giờ sửa được”

Một record có thể **permanent đối với parser hiện tại** nhưng trở thành có thể xử lý sau khi triển khai decoder mới. Trạng thái lỗi nên tách:

- `failureCategory`: nguyên nhân đã biết;
- `retryDisposition`: retry ngay, chờ dependency, chờ code fix, chờ data correction hoặc không được xử lý;
- `resolutionStatus`: chưa giải quyết, đang re-drive, đã commit, lỗi lại;
- `rootCauseTicket/ruleVersion`: bằng chứng thay đổi khiến lần xử lý lại có ý nghĩa.

## 4. Vòng đời bản ghi lỗi và trạng thái có thể kiểm toán

~~~mermaid
flowchart TD
    A[Source record] --> B[Validate / process]
    B -->|Thành công| S[Commit sink/result]
    S --> C[Advance safe source checkpoint]
    B -->|Lỗi| F[Classify failure]
    F --> D[Durable failure envelope + reason]
    D --> X{Đã sửa nguyên nhân và đủ điều kiện?}
    X -->|Chưa| W[WAITING_FOR_FIX]
    X -->|Đã| P[Re-drive planned with version + attempt]
    P --> R[Reprocess isolated/bounded]
    R -->|Sai tiếp| D2[Re-fail with new reason / attempt]
    R -->|Hợp lệ| U[Idempotent upsert / correction]
    U --> V[Reconcile + commit resolution]
    V --> Z[RESOLVED with audit trail]
~~~

Một số hệ thống ghi failure envelope vào DLQ rồi **commit offset nguồn** để không chặn partition. Cách này chỉ an toàn theo hợp đồng nếu **DLQ đã ghi bền vững** và record có thể được truy hồi. Hệ khác giữ source offset chưa commit để retry trực tiếp. Hai cách có trade-off khác nhau, phải chọn rõ một giao thức ACK.

### Trạng thái gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| `FAILED_RECORDED` | Raw input và lỗi đã lưu bền vững, có thể tra lại |
| `WAITING_FOR_FIX` | Chưa đáp ứng điều kiện re-drive |
| `READY_FOR_REDRIVE` | Có rule/code/reference version và phạm vi được duyệt |
| `CLAIMED/IN_PROGRESS` | Worker nắm quyền xử lý attempt với lease/epoch |
| `REFAILED` | Đã thử, vẫn lỗi; lưu nguyên nhân mới |
| `RESULT_COMMITTED` | Hiệu ứng đầu ra cần thiết đã ghi an toàn |
| `RESOLVED` | Đã ghi bền vững trạng thái giải quyết và provenance |
| `MANUAL_REVIEW` | Conflict, side effect nguy hiểm hoặc không thể tự quyết |
| `EXPIRED/UNAVAILABLE` | Payload không còn/hợp đồng retention ngăn chạy lại |

Không được chuyển `RESOLVED` chỉ vì worker **đã gửi** request. Nếu ACK/commit của sink chưa chắc chắn, phải xác minh bằng transaction/result identity trước khi kết luận.

## 5. Failure envelope phải giữ đủ dữ liệu để replay

Một bản ghi lỗi tối thiểu cần:

~~~json
{
  "failureId": "orders/P2/offset-315/parser-v1",
  "source": {
    "system": "orders-log",
    "topic": "orders",
    "partition": 2,
    "offset": 315,
    "sourceSchemaId": "order-v2"
  },
  "record": {
    "tenantId": "T1",
    "eventId": "E3",
    "payloadLocation": "immutable-archive/object-version-57",
    "payloadSha256": "<real-digest-to-be-filled>"
  },
  "failure": {
    "stage": "parse",
    "category": "SCHEMA_UNSUPPORTED",
    "codeVersion": "parser-v1",
    "attemptNumber": 1,
    "observedAt": "2026-11-29T02:00:00Z"
  },
  "state": "WAITING_FOR_FIX"
}
~~~

Các đường dẫn/digest/ID là **minh họa**, không phải số liệu đã xác minh. Một hệ thật cần giữ payload hoặc immutable pointer **được phép truy xuất**, codec/schema version, timestamp cần thiết, khóa nghiệp vụ, source position và trạng thái commit.

### Vì sao phải giữ raw payload?

Nếu code parser cũ đọc sai `"12500"` thành 12.500 đơn vị chính thay vì 125.00, một bản normalized DTO sai có thể đã mất thông tin schema/đơn vị gốc. Chỉ lưu “total=12500” không đủ phân biệt giá trị nguyên thủy và bug parser.

Với re-drive nhằm sửa parser, nên giữ **raw bytes/encoding** hoặc nguồn snapshot có thể đọc lại. Đồng thời có thể giữ normalized record để điều tra, nhưng phải biết đó là **output của parser version nào**.

### Trường provenance hữu ích

- `tenantId` và stable business/event ID; không trộn tenant.
- Source ID, partition/offset hoặc file + object version + row locator.
- Schema ID, raw content digest, codec/charset.
- Failure stage và structured error code; stack trace đã làm sạch dữ liệu nhạy cảm.
- Code/rule/config/reference version của lần lỗi.
- Số attempt, first/last failure time và retry budget.
- Chính sách ACK/DLQ commit, trạng thái hiện tại và remediation version.
- Parent/source event linkage cho bản correction/replacement.
- Output result key/revision và commit receipt khi đã giải quyết.

**Không đưa mật khẩu, token, payload nhạy cảm hoặc thông tin khách hàng đầy đủ vào exception log, metrics labels hay DLQ không có kiểm soát truy cập.** DLQ thường chứa những payload lạ chưa qua validation nên cần giới hạn quyền, dung lượng, schema, retention và mã hóa phù hợp.

## 6. Failure store và DLQ cũng phải có hợp đồng bền vững

Một cách xử lý là:

~~~text
Source partition -> Parse / transform
                      |
          +-----------+--------------+
          |                          |
      Thành công                    Lỗi
          |                          |
       Main sink                 Durable DLQ
          |                          |
          +------ source ACK/checkpoint (theo giao thức)
~~~

Có hai kiểu chiến lược phổ biến:

**Giữ record tại source:** khi lỗi chưa giải quyết, không commit tiến độ vượt record. Ưu điểm: source vốn giữ payload; nhược: một poison record có thể chặn partition, gây lag và vượt source retention.

**Đưa record sang DLQ:** ghi payload lỗi cùng provenance vào nơi bền vững, **sau khi DLQ commit an toàn** mới có thể tiến checkpoint nguồn theo giao thức. Ưu điểm: luồng chính không bị giữ mãi; nhược: cần quản trị một nhánh dữ liệu mới và reconciliation để bảo đảm mọi record đều có kết cục.

### Nếu DLQ ghi lỗi

Không được coi record đã xử lý rồi commit source offset khi ghi DLQ thất bại, trừ khi có **một nơi bền vững khác** đã nhận trách nhiệm. Chính sách cần nêu: block/retry có backoff, fail partition hoặc staging an toàn.

### DLQ không đồng nghĩa bỏ dữ liệu

Số record `main_processed` có thể thấp hơn `source_read` do record đi DLQ hợp lệ. Phải báo:

~~~text
sourceUniqueRecords
  = mainCommitted
  + durableUnresolvedFailures
  + otherResolvedRoutes (theo hợp đồng, không chồng lấn)
~~~

Khi một record từ DLQ được re-drive và ghi main sink, phải **chuyển phân loại của nó** từ unresolved sang resolved; không cộng hai trạng thái như hai record độc lập.

## 7. Chọn chính xác tập bản ghi cần chạy lại

Một đợt re-drive cần một **manifest đầu vào** với tập failures được chốt, ví dụ:

~~~yaml
redriveRunId: redrive-parser-v2-2026-11-29-01
sourceFailureStoreSnapshot: failed-orders-snapshot-007
selection:
  failureStage: parse
  failureCategory: SCHEMA_UNSUPPORTED
  priorCodeVersion: parser-v1
  schemaIds: [order-v2]
  originalSourceRange:
    topic: orders
    partition: 2
    startOffset: 300
    endNextOffset: 340
expectedFailureIds:
  - orders/P2/offset-315/parser-v1
  - orders/P2/offset-322/parser-v1
remediation:
  codeVersion: parser-v2
  ruleVersion: order-processing-v4
  schemaDecoder: order-v2-decoder-v2
destination:
  mode: idempotent-upsert
  resultNamespace: sales-current
  simulationFirst: true
~~~

Đây là một **mẫu minh họa**, không phải một manifest đã tồn tại. `expectedFailureIds` phải thật sự được chốt từ snapshot; nếu chọn theo query động “mọi lỗi mới nhất” trong lúc chạy, phạm vi có thể thay đổi giữa các worker và không đối soát được.

### Trường hợp phạm vi ảnh hưởng lớn hơn DLQ

Nếu bug làm hệ thống **ghi kết quả sai nhưng không phát exception**, các record đó **không nằm trong DLQ**. Chỉ re-drive DLQ sẽ bỏ sót lỗi.

Ví dụ code cũ áp `amount * 100` cho mọi payload v2 và vẫn ghi thành công. Phải tìm **toàn bộ fact bị ảnh hưởng trong source range/snapshot**, truy vết output keys và tính lại/thu hồi kết quả. Không thể dựa vào failure count bằng 0 để khẳng định không có số liệu sai.

## 8. Chọn chiến lược khôi phục phù hợp phạm vi lỗi

| Tình huống | Phương án có thể phù hợp | Điều kiện |
|---|---|---|
| Một số record parse lỗi; output khác đúng | Re-drive **chỉ failures** | Sink có idempotent key, không có dependency state thiếu |
| File batch lỗi trước khi ghi output | Retry chunk từ immutable source | Chunk/attempt ID ổn định, staging không trộn |
| Global aggregate đã publish sai | Recompute toàn partition/report | Versioned output/atomic swap hoặc retraction |
| Stateful stream version gap | Replay từ checkpoint/state hợp lệ | Không áp delta sai thứ tự |
| Missing reference đã sẵn sàng | Re-drive pending facts theo event-time policy | Pin history/ref version và correction horizon |
| CDC bootstrap mất một đoạn update | Rebuild reference snapshot + log handoff; replay impacted facts | Source còn snapshot/log hoặc archive |
| API timeout không rõ có side effect | Verify idempotency/result status trước retry | Không tự gửi lại giao dịch nguy hiểm |
| Event đã có output sai | Update/retract theo result revision | Downstream có thể tiêu thụ correction |
| Không còn raw input/hết retention | Báo `REPLAY_UNAVAILABLE`; backfill nguồn được duyệt nếu có | Không đoán lại payload từ số tổng |

### Khi nào không nên re-drive từng record?

Nếu output phụ thuộc vào **thứ tự của nhiều event** (state delta, sessionization), **toàn bộ cửa sổ/tập bản ghi** (median, exact distinct, global sort) hoặc một phiên bản tham chiếu đã bị lỗi cho **cả batch**, chạy riêng record lỗi có thể không đủ. Cần tái dựng trạng thái hoặc tính lại toàn bộ **đơn vị kết quả bị ảnh hưởng**.

## 9. Sửa nguyên nhân phải được kiểm chứng trước khi mở re-drive

Không nên bật job chạy lại ngay khi PR vừa được merge. Một remediation “đủ điều kiện” cần chứng cứ:

1. **Root cause rõ:** parser/schema, nguồn, reference, sink, race, rule hay policy?
2. **Phạm vi được lượng hóa:** bao nhiêu failures, bản ghi đã ghi sai, partition/time range và tenant nào?
3. **Bản sửa có version bất biến:** code artifact digest, rule/config version, decoder version và source correction version.
4. **Regression tests:** dữ liệu lỗi cũ thành công; dữ liệu hợp lệ cũ không bị đổi sai; input bất hợp lệ khác vẫn bị loại đúng.
5. **Idempotency:** re-drive hai lần cùng logical event không làm tăng kết quả.
6. **Chính sách thiếu dữ liệu:** record không còn nguyên nhân cũ nhưng gặp lỗi mới được đưa lại về failure store.
7. **Dry run/canary:** chạy một tập nhỏ trong staging, so kết quả và số lượng trước khi scale.
8. **Runbook và rollback:** nếu tỷ lệ re-failure hoặc sai khác tăng, có thể dừng admission và phục hồi trạng thái nào?

**Không chuyển schema-v2 parser sang chế độ “chấp nhận mọi chuỗi thành 0” chỉ để DLQ trống.** Tỷ lệ thành công cao không có giá trị nếu số tiền sai.

## 10. Phiên bản nào được dùng khi chạy lại?

Khi khôi phục, ít nhất có hai lựa chọn ngữ nghĩa:

| Mục tiêu | Nguồn/rule/reference nên dùng |
|---|---|
| **Lặp lại kết quả đã chốt** | Input snapshot + rule/ref/code **theo phiên bản đã chốt**, nếu còn và hợp lệ |
| **Sửa lỗi parser/code** | Raw input gốc + parser/code đã sửa; giữ những rule khác có thể so sánh |
| **Áp chính sách nghiệp vụ mới** | Input + rule version mới có chủ đích, output/restatement mới |
| **Bổ sung bản tham chiếu đến muộn** | Fact cũ + reference valid-time/history đúng policy |
| **Sửa dữ liệu nguồn** | Fact correction có identity/version, không tự sửa raw bytes gốc |
| **Khôi phục sau sự cố sink** | Cùng output/result identity và commit protocol; không cần tính lại logic khác nếu không đổi |

Tăng code version để sửa parser **không có nghĩa tự động áp mọi business rule hiện tại** lên record lịch sử. Nếu rule mới loại các đơn từng hợp lệ, có thể làm báo cáo lệch ngoài phạm vi remediation. Manifest re-drive cần **pin version của mọi dependency quan trọng**.

### Một ví dụ đổi rule không chủ đích

Ban đầu lọc `amount >= 100`. Parser v1 không hiểu schema v2. Sau khi sửa parser, quy tắc production hiện tại đã đổi thành `amount >= 150`. Nếu chạy E3=125 bằng “cấu hình mới nhất” thì E3 bị lọc, trong khi mục tiêu ban đầu là **khôi phục thiếu hụt do parser** với rule cũ. Cần xác định chạy lại dùng **rule cũ** hay chấp nhận một **restatement theo rule mới**; không được ngẫu nhiên phụ thuộc giờ triển khai.

## 11. Java 17: minh họa re-drive sau khi sửa parser mà không cộng trùng

Chương trình sau tạo một pipeline nhỏ dùng **Java Collections và Stream API**. Nó ghi record thất bại thành một envelope giữ nguyên dữ liệu mô phỏng, chạy lại sau khi bật decoder v2 và chỉ áp dụng **một đóng góp theo `(tenantId,eventId)`** vào sink logic. Nó còn phát lại E1 để minh họa idempotency.

Các giả định được tuyên bố:

- Schema v1 dùng chuỗi số thập phân **đơn vị tiền chính**, schema v2 dùng **minor units số nguyên**.
- Số tiền không âm, tối đa hai chữ số thập phân theo hợp đồng mẫu.
- Một logical event `(tenantId,eventId)` là **bất biến**; cùng ID với amount khác là conflict, không phải correction hợp lệ.
- Các sự kiện đều là đóng góp độc lập; không có thứ tự cập nhật state, refund/retraction.
- Tất cả Map/List chỉ nằm **trong RAM của một JVM**; demo **không** triển khai broker, durable DLQ, checkpoint, transaction hay concurrency an toàn đa worker.

Lưu nguyên file `RedriveAfterFixDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Stream;

public final class RedriveAfterFixDemo {

    record SourcePosition(String topic, int partition, long offset) {
        SourcePosition {
            Objects.requireNonNull(topic, "topic");
            if (topic.isBlank() || partition < 0 || offset < 0) {
                throw new IllegalArgumentException("Invalid position");
            }
        }
    }

    record RawEvent(
            SourcePosition source, String tenantId,
            String eventId, int schemaVersion, String encodedAmount) {
        RawEvent {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(encodedAmount, "encodedAmount");
            if (tenantId.isBlank() || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing event identity");
            }
        }
    }

    record EventKey(String tenantId, String eventId) {}

    record ParsedEvent(EventKey key, BigDecimal amount) {}

    record FailedEnvelope(
            String failureId, RawEvent original,
            String failureCode, String parserVersion) {}

    static final class ProcessingFailure extends RuntimeException {
        final String code;

        ProcessingFailure(String code) {
            super(code);
            this.code = code;
        }
    }

    static final class Parser {
        final boolean supportsV2;

        Parser(boolean supportsV2) {
            this.supportsV2 = supportsV2;
        }

        String version() {
            return supportsV2 ? "parser-v2" : "parser-v1";
        }

        ParsedEvent parse(RawEvent raw) {
            if (raw.schemaVersion() == 2 && !supportsV2) {
                throw new ProcessingFailure("SCHEMA_UNSUPPORTED");
            }

            try {
                BigDecimal amount = switch (raw.schemaVersion()) {
                    case 1 -> new BigDecimal(raw.encodedAmount());
                    case 2 -> BigDecimal.valueOf(
                            Long.parseLong(raw.encodedAmount()), 2);
                    default -> throw new ProcessingFailure(
                            "SCHEMA_UNSUPPORTED");
                };

                if (amount.signum() < 0) {
                    throw new ProcessingFailure("NEGATIVE_AMOUNT");
                }

                // Không làm tròn tùy tiện khi dữ liệu quá độ chính xác.
                amount = amount.setScale(
                        2, RoundingMode.UNNECESSARY);

                return new ParsedEvent(
                        new EventKey(raw.tenantId(), raw.eventId()),
                        amount);
            } catch (NumberFormatException | ArithmeticException e) {
                throw new ProcessingFailure("MALFORMED_AMOUNT");
            }
        }
    }

    static final class IdempotentSink {
        private final Map<EventKey, BigDecimal> applied =
                new HashMap<>();

        // Chỉ mô phỏng hiệu ứng đúng một lần trong RAM.
        String apply(ParsedEvent event) {
            BigDecimal previous = applied.putIfAbsent(
                    event.key(), event.amount());

            if (previous == null) {
                return "APPLIED";
            }
            if (previous.compareTo(event.amount()) == 0) {
                return "ALREADY_APPLIED";
            }
            throw new IllegalStateException(
                    "CONFLICT_SAME_EVENT_ID: " + event.key());
        }

        BigDecimal total() {
            return applied.values().stream()
                    .reduce(new BigDecimal("0.00"), BigDecimal::add);
        }

        int committedEvents() {
            return applied.size();
        }
    }

    static FailedEnvelope handle(
            RawEvent raw, Parser parser, IdempotentSink sink) {
        try {
            ParsedEvent parsed = parser.parse(raw);
            String result = sink.apply(parsed);
            System.out.println(
                    raw.eventId() + " " + result
                    + " amount=" + parsed.amount());
            return null;
        } catch (ProcessingFailure failure) {
            System.out.println(
                    raw.eventId() + " FAILED " + failure.code);
            SourcePosition p = raw.source();
            String failureId = p.topic() + "/" + p.partition()
                    + "/" + p.offset() + "/" + parser.version();
            return new FailedEnvelope(
                    failureId, raw, failure.code, parser.version());
        }
    }

    public static void main(String[] args) {
        SourcePosition p1 = new SourcePosition("orders", 0, 10);
        SourcePosition p2 = new SourcePosition("orders", 0, 11);
        SourcePosition p3 = new SourcePosition("orders", 0, 12);
        SourcePosition p4 = new SourcePosition("orders", 0, 13);

        List<RawEvent> source = List.of(
                new RawEvent(p1, "T1", "E1", 1, "200.00"),
                new RawEvent(p2, "T1", "E2", 1, "50.00"),
                new RawEvent(p3, "T1", "E3", 2, "12500"),
                new RawEvent(p4, "T1", "E4", 1, "not-a-number"));

        IdempotentSink sink = new IdempotentSink();
        Parser oldParser = new Parser(false);
        List<FailedEnvelope> durableInRealSystem =
                new ArrayList<>();

        for (RawEvent raw : source) {
            FailedEnvelope failure = handle(raw, oldParser, sink);
            if (failure != null) {
                durableInRealSystem.add(failure);
            }
        }

        System.out.println("BEFORE_FIX_TOTAL=" + sink.total());
        System.out.println(
                "FAILED_COUNT=" + durableInRealSystem.size());

        Parser fixedParser = new Parser(true);

        // Mô phỏng replay một event đã thành công.
        handle(source.get(0), fixedParser, sink);

        List<FailedEnvelope> unresolved = new ArrayList<>();
        for (FailedEnvelope failed : durableInRealSystem) {
            FailedEnvelope again = handle(
                    failed.original(), fixedParser, sink);
            if (again != null) {
                unresolved.add(again);
            }
        }

        System.out.println("AFTER_FIX_TOTAL=" + sink.total());
        System.out.println(
                "COMMITTED_EVENTS=" + sink.committedEvents());
        System.out.println("UNRESOLVED_COUNT=" + unresolved.size());
    }
}
~~~

Những dòng output dự kiến:

~~~text
E1 APPLIED amount=200.00
E2 APPLIED amount=50.00
E3 FAILED SCHEMA_UNSUPPORTED
E4 FAILED MALFORMED_AMOUNT
BEFORE_FIX_TOTAL=250.00
FAILED_COUNT=2
E1 ALREADY_APPLIED amount=200.00
E3 APPLIED amount=125.00
E4 FAILED MALFORMED_AMOUNT
AFTER_FIX_TOTAL=375.00
COMMITTED_EVENTS=3
UNRESOLVED_COUNT=1
~~~

**Điểm cần hiểu đúng:**

1. E3 thành công sau khi parser v2 hỗ trợ schema mới; E4 vẫn lỗi vì **dữ liệu gốc bất hợp lệ**.
2. E1 được phát lại nhưng `putIfAbsent` chặn duplicate logic trong Map hiện hành; không tăng tổng 200.00 lần nữa.
3. `Stream.reduce` tính tổng từ **giá trị hiện hành** của mỗi event key, không cộng mọi attempt.
4. Cùng ID nhưng amount khác ném conflict; trong production phải có correction event/version thay vì âm thầm chọn cái đến sau.
5. `HashMap` không an toàn cho ghi đồng thời đa thread; database có unique constraint/transaction/conditional upsert hoặc state owner là cơ chế production phù hợp.
6. `FailedEnvelope` minh họa lưu raw event + reason; `ArrayList` không bền vững. Tên biến `durableInRealSystem` nhắc rằng hệ thật phải dùng failure store, **không tuyên bố List bền vững**.
7. Không có giao thức atomic giữa sink, DLQ và broker offset. Không thể gọi đây là implementation exactly-once end-to-end.
8. Nếu lần re-drive bị crash sau `sink.apply` nhưng trước khi ghi `RESOLVED`, lần tiếp theo phải kiểm tra result key và coi `ALREADY_APPLIED` là một nhánh giải quyết hợp lệ **sau khi xác minh output đúng**.
9. Demo không có kiểm thử tự động chạy trên project; đây là mẫu để học và có thể biên dịch độc lập theo Java 17.

## 12. Một bản vá có thể sửa parser nhưng làm thay đổi quy tắc lọc

Trở lại E3=125.00:

~~~text
Rule ban đầu: chỉ nhận amount >= 100.00
Parser v1: không hỗ trợ schema v2 -> E3 FAILED

Parser v2: đọc E3 thành 125.00
Rule production hiện nay: chỉ nhận amount >= 150.00
~~~

Nếu chỉ dùng toàn bộ code/config “mới nhất”, E3 từ lỗi schema chuyển sang **FILTERED**, không đóng góp 125.00. Đây có thể là ý đồ nghiệp vụ của một bản restatement, nhưng **không tự tương đương** việc sửa parser để hoàn tất run theo rule cũ.

Một kế hoạch chạy lại phải ghim:

- **Raw input snapshot/source position** và schema/decoder version.
- **RuleSet** và effective params, kể cả filter, dedup, null handling, window, join semantics.
- **Reference snapshot/history** và thời gian chọn as-of.
- **Code artifact/config/feature flags** ảnh hưởng kết quả.
- **Output policy**: cập nhật kết quả hiện tại, tạo report revision hay giữ historical output.
- **Idempotency scope**: event key, result key, revision và tenant namespace.

Chỉ ghi `redriveWithVersion=latest` khiến cùng một failure được chạy ngày hôm nay và ngày mai có thể cho ra hai kết quả khác nhau.

## 13. Chuyển trạng thái FAILED → RESOLVED phải có bằng chứng commit

Sau khi sửa nguyên nhân, worker đọc một failure, xử lý thành công rồi ghi vào sink. Nhưng nếu worker crash **sau sink commit, trước khi đánh dấu RESOLVED**, hệ thống sẽ còn thấy failure chờ xử lý:

~~~text
Failure F-315 ở WAITING_FOR_FIX
    -> Worker A claim
    -> Sink ghi event E3 thành công
    -> CRASH trước khi ghi RESOLVED
    -> Worker B lấy lại F-315
    -> Sink trả ALREADY_APPLIED cho cùng result key/revision
    -> Xác minh output -> đánh dấu RESOLVED
~~~

Nếu lần hai cứ cộng thêm amount, tổng bị đếm đôi. Nếu đánh dấu RESOLVED **trước khi sink commit** rồi crash, failure biến mất khỏi danh sách chờ nhưng output chưa có.

### Quy trình trạng thái có thể phục hồi

1. Chọn failure từ **immutable redrive manifest**.
2. Claim có lease/epoch/attempt ID để quản lý nhiều worker.
3. Parse và xử lý theo schema, rule, reference version đã chốt.
4. Tính stable result key/revision và kiểm tra conflict.
5. Ghi hoặc xác minh output bằng idempotent upsert/transaction.
6. Ghi side outputs bắt buộc.
7. Đối soát failure với output key và commit receipt.
8. Đánh dấu RESOLVED kèm output commit ID/result revision.
9. Nếu crash giữa chừng, resume theo trạng thái sink **thực tế**, không dựa vào biến RAM.

Khi failure store và sink nằm ở **hai hệ thống khác nhau**, hai câu lệnh ghi nối tiếp không tự thành một transaction atomic. Cần dùng giao thức commit chung khi có, hoặc chấp nhận at-least-once attempts nhưng bảo đảm **idempotent effect trong phạm vi sink** rồi xử lý status một cách lặp lại an toàn.

| Thời điểm crash | Nguy cơ | Hướng khôi phục |
|---|---|---|
| Trước claim bền vững | Nhiều worker nhận cùng việc | Atomic claim/lease |
| Sau claim, trước xử lý | Failure kẹt IN_PROGRESS | Lease timeout, fencing, retry budget |
| Sau parse, trước sink | Tính lại từ raw input | Không đánh dấu resolved sớm |
| Sau sink commit, trước status | Ghi duplicate khi retry | Result key/revision, verify receipt |
| Sau status, trước sink | Thiếu output vĩnh viễn | Không cho phép trạng thái này hoặc transaction |
| Sink timeout không rõ commit | Có thể đã ghi hoặc chưa | Truy vấn theo idempotency key |
| Worker cũ commit sau mất lease | Ghi đè kết quả của owner mới | Fencing/conditional write |

## 14. Source ACK, DLQ và checkpoint là hai mức tiến độ

Giả sử P0 có ba record:

~~~text
P0 offset 10: main sink COMMITTED
P0 offset 11: parser FAILED -> durable DLQ COMMITTED
P0 offset 12: main sink COMMITTED
~~~

Theo một hợp đồng **source record đã được xử lý hoặc chuyển tuyến bền vững**, checkpoint `nextOffset=13` có thể an toàn: offset 11 chưa giải quyết nghiệp vụ, nhưng **đã được một failure store bền vững nhận trách nhiệm**. Hệ thống vẫn phải báo có một unresolved failure.

Ngược lại:

~~~text
P0 offset 10: main committed
P0 offset 11: DLQ write FAILED
P0 offset 12: main committed

nextOffset an toàn (giả sử trước 10 đều an toàn): 11
~~~

Không commit 13 vì offset 12 xong nếu offset 11 chưa có **durable main result hoặc durable failure record**. Tùy connector, frontier có thể dùng position/record ID thay vì giả định mọi offset liên tiếp (log compaction, control records, isolation).

### Hai frontier không được nhập nhằng

- **Source-processing frontier:** record đã được xử lý main sink hoặc chuyển sang DLQ bền vững theo policy; có thể tiến khi DLQ còn unresolved.
- **Business-resolution frontier:** mọi failure trong phạm vi mong muốn đã được giải quyết theo đúng hợp đồng; có thể tụt xa frontier nguồn.

Một consumer group có source lag=0 vẫn có thể có **50.000 failures chưa xử lý lại**. Vì vậy không báo “pipeline không còn dữ liệu lỗi” chỉ vì broker offset đã bắt kịp.

**Nếu không dùng DLQ:** consumer giữ offset chưa commit và retry/pause ở source. Đơn giản hơn về provenance nhưng có thể chặn partition, gây lag và vượt log retention. Không có một kiểu ACK chung cho mọi nguồn.

## 15. Idempotent sink và correction khi re-drive dữ liệu đã ghi

Một bản ghi re-drive có ba trạng thái ở sink:

| Trạng thái cũ | Kết quả mong muốn | Cách xử lý |
|---|---|---|
| Chưa có result key | Áp đóng góp lần đầu | Insert/commit |
| Đã có cùng logical event, cùng payload/rule revision | Không thay tổng | No-op và xác minh |
| Đã có cùng event ID nhưng nội dung khác | Không được tự cộng thêm | Conflict hoặc correction có version |

### Ví dụ sửa cả nhóm tổng hợp

~~~text
Old current-contribution:
  E7 -> group=VN, amount=100
  total(VN)=100

New corrected-contribution:
  E7 -> group=SG, amount=120

Correct:
  retract 100 khỏi VN
  add 120 vào SG

total(VN)=0; total(SG)=120
~~~

Một phép chuyển trạng thái logic:

~~~text
old = currentContribution(eventId)
new = evaluate(correctedRawInput, pinnedRules)

consistent/atomic transition:
  if old exists: aggregate[old.group] -= old.amount
  if new exists: aggregate[new.group] += new.amount
  currentContribution[eventId] = new
  resultRevision[eventId] += 1
~~~

Cần transaction/state checkpoint hoặc staged publish phù hợp để tránh crash giữa các bước. Với `min/max`, `distinct`, sessionization hoặc global rank, không phải phép nào cũng có inverse đơn giản; có thể phải rebuild nhóm/window hoặc snapshot bị ảnh hưởng.

Result key phải theo **grain**: event, line-item, entity, window hoặc report. `resultRevision` ngăn correction cũ đến muộn ghi đè correction mới. Dedupe trong consumer không thay thế idempotency sink khi consumer có thể crash sau khi sink đã commit nhưng trước checkpoint.

## 16. Batch: re-drive riêng chunk hay recompute toàn bộ?

Một batch snapshot có manifest:

~~~text
Expected chunks: C0, C1, C2, C3

C0: committed partial
C1: FAILED parser
C2: committed partial
C3: committed partial
~~~

**Retry riêng C1** phù hợp nếu các chunk độc lập, partial aggregates có thể merge đúng, nguồn C1 bất biến và các output đã commit của C0/C2/C3 không bị ảnh hưởng.

**Recompute toàn bộ report/partition** phù hợp khi bug đã tạo output sai ở nhiều chunk, global sort/session/median không thể vá một partial, rule/reference thay đổi trên diện rộng hoặc output không hỗ trợ correction.

### Các nguyên tắc publish batch

1. Chốt snapshot ID và **tập chunk ID** từ manifest.
2. Dùng stable chunk ID và attempt ID riêng; retry C1 không biến thành chunk mới.
3. Ghi kết quả vào staging phân tách theo `(runId,chunkId,attemptId)`.
4. Chọn **đúng một committed attempt logic** cho mỗi chunk.
5. Đối soát input count, accepted/filtered/quarantine, partial aggregates.
6. Global merge chỉ khi đủ mọi chunk bắt buộc; không dùng `DISTINCT` để che các partial trùng.
7. Publish output snapshot/report revision **atomically theo storage contract**, giữ lineage kết quả cũ.

Nếu run chỉ xử lý ba trong bốn chunk, có thể báo PARTIAL với danh sách thiếu theo hợp đồng; không gọi nó FULL/COMPLETED.

## 17. Streaming: re-drive record khi watermark đã đi qua

Một sự kiện:

~~~text
Event E3:
  eventTime=10:03
  failedAt=10:04
  redriveAt=11:00

Tumbling window: [10:00,10:05)
~~~

**Event time vẫn là 10:03.** Không đẩy E3 sang window 11:00 chỉ vì được chạy lại lúc 11:00.

| Tình trạng window | Hướng xử lý |
|---|---|
| Window còn mở, nhận late events | Thêm E3 vào đúng window và emit theo trigger |
| Window đã provisional, còn correction horizon | Phát upsert/retraction theo result revision |
| Window đã final, state hết TTL hoặc vượt correction horizon | Backfill/recompute version mới hoặc side output/audit |

**Watermark không chứng minh rằng DLQ sẽ không được re-drive trong tương lai.** Nếu nghiệp vụ cho phép sửa lỗi sau một tuần, giữ window state trong năm phút không đủ để cập nhật online; cần archive/raw snapshot để rebuild hoặc retention phù hợp.

Nếu một stream đã xuất:

~~~text
W1 provisional rev1 = 100
W1 provisional rev2 = 120
W1 final       rev3 = 120
~~~

Re-drive thêm 30 sau khi final theo chính sách điều chỉnh nên phát `W1 adjusted rev4=150` (hoặc rebuild versioned report), không phát lại rev1–rev3 như những doanh thu mới.

## 18. State phụ thuộc thứ tự: không chạy riêng từng delta tùy ý

Xét một tài khoản:

~~~text
E10: accountVersion=10, balance += 100 -> APPLIED
E11: accountVersion=11, balance -= 20  -> FAILED
E12: accountVersion=12, balance += 50  -> ARRIVED
~~~

Nếu hệ yêu cầu áp dụng **delta theo version liên tục**, E12 không được commit trên một state bỏ qua E11. Cần:

- Buffer E12 chờ E11; hoặc
- Restore state từ snapshot hợp lệ rồi replay E11 và E12 đúng thứ tự; hoặc
- Chỉ thay bằng cách gộp khác thứ tự nếu đã **chứng minh phép toán/state invariant cho phép**.

| Phép xử lý | Phạm vi re-drive có thể cần |
|---|---|
| Stateless map/filter từng fact | Riêng failed record |
| Per-event enrichment độc lập | Failed record + reference snapshot |
| Per-key delta state | Chuỗi từ version/checkpoint đã biết |
| Session window | Các event ảnh hưởng ranh giới session |
| Global sort/rank | Tập ứng viên ảnh hưởng thứ hạng |
| Exact distinct/min/max sau correction | Group/window với state đủ hoặc recompute |
| Join bị sửa historical reference | Fact cùng key/valid-time interval ảnh hưởng |
| Aggregate đã publish sai | Retraction hoặc rebuild đơn vị kết quả |

**Số record đã ném exception không phải luôn là phạm vi lỗi cần khôi phục.** Nếu một event lỗi làm state hụt và nhiều event sau áp sai, phải xem xét cả tác động dây chuyền.

Thứ tự `entityVersion`/source commit khác với `eventTime`. Dùng sequence đáng tin khi cần state delta; dùng event time khi gán cửa sổ; không coi timestamp là một giải pháp chung cho mọi ordering.

## 19. Join và enrichment sau khi reference đã được sửa

Một order có thể lỗi do không tìm thấy phiên bản giá hợp lệ:

~~~text
Order O5 eventTime=10:03
Price reference chưa có bản hiệu lực ở 10:03
O5 -> PENDING_REFERENCE
~~~

Đến 10:08, nguồn reference gửi một bản giá có `validFrom=10:02`. Khi re-drive O5, phải xác định:

- Dùng reference **latest tại processing time** hay **as-of event time**?
- Dùng lịch sử **hiện đã biết** hay **as-known-at snapshot report cũ**?
- O5 đã từng ghi fallback price/`null`/0 chưa và có phải retract không?
- Có những order đã được xử lý “thành công” nhưng dùng giá sai không?
- Có đủ lịch sử để tra giá tại event time của một fact đến trễ không?

Trước cập nhật:

~~~text
P1 [10:00,10:05) -> 100
P1 [10:05,+inf)  -> 120
~~~

Sau sửa hồi tố tại 10:08:

~~~text
P1 [10:00,10:02) -> 100
P1 [10:02,10:05) -> 110
P1 [10:05,+inf)  -> 120
~~~

Với valid-time as-of theo lịch sử đã điều chỉnh, O5 lúc 10:03 dùng giá 110. Nhưng báo cáo đã chốt ở cutoff trước 10:08 có thể giữ giá 100 theo lịch sử **as-known-at**. Hai kết quả có thể đều hợp lệ **nếu** các hợp đồng snapshot khác nhau đã được ghi rõ.

### Tác động với re-drive

- **Pending fact chưa có output:** insert một đóng góp hợp lệ khi reference đủ.
- **Fact đã ghi sai/stale:** retraction/upsert đóng góp cũ.
- **Reference sửa hồi tố:** cần tìm tất cả impacted facts, kể cả những fact không nằm trong DLQ.
- **Ref đổi group key:** chuyển contribution từ group cũ sang mới.
- **Ref bị DELETE:** áp dụng tombstone và lịch sử theo policy, không dùng latest missing để sửa mọi kết quả quá khứ.

Nếu cache chỉ giữ latest reference, chạy lại vào ngày hôm sau có thể tạo kết quả khác dù raw fact không đổi. Đây không phải kiểu recovery có thể tái hiện được nếu thiếu version và lịch sử.

## 20. Lỗi CDC/bootstrap không được chữa bằng re-drive facts đơn thuần

Một lỗi có thể xảy ra khi nạp snapshot bảng reference rồi theo dõi CDC:

~~~text
Reference DB snapshot ở source position S
     -> UPDATE xảy ra trong lúc bootstrap
     -> CDC reader bắt đầu từ vị trí quá muộn
     -> state bỏ lỡ UPDATE
     -> fact join sai hoặc missing reference
~~~

Trước khi cho chạy lại fact, cần bảo đảm:

1. Snapshot và CDC handoff có transaction/log position nhất quán.
2. Không mất update giữa snapshot và log, không áp nhầm duplicate delta.
3. Insert/update/delete/tombstone được hiểu đúng, kể cả correction hồi tố.
4. Reference state READY ở mốc position/version cần thiết.
5. Nếu có temporal join, còn giữ valid-time history và knowledge cutoff.
6. Đã tìm những fact **đã ghi kết quả sai**, không chỉ nhóm `REFERENCE_MISSING`.
7. Có source snapshot/log archive đủ cho replay và sink correction idempotent.

**Sửa parser của fact không thể khắc phục một bảng reference đã sai.** Để tránh recovery thất bại lặp lại, phải sửa tầng thực sự sinh nguyên nhân.

## 21. Re-drive phân tán: lease, fencing và chủ sở hữu của state

Với hàng nghìn failures, nhiều worker có thể tranh cùng một failure:

~~~text
Failure F-315 READY
Worker A claim F-315, epoch=7
   -> xử lý chậm
Lease hết hạn
Worker B claim F-315, epoch=8
   -> ghi sink
Worker A thức dậy
   -> cũng cố ghi sink
~~~

Một cờ `IN_PROGRESS` không đủ khi owner cũ vẫn có thể gửi write. Cần:

- Atomic claim với lease, attempt ID và monotonic epoch/generation.
- Fencing/conditional commit ở sink hoặc state store khi cơ sở hạ tầng hỗ trợ.
- Idempotent result key và revision, để hai attempts không làm tăng cùng contribution.
- Status update kiểm tra epoch, owner cũ không ghi đè RESOLVED của owner mới.
- Phân biệt stable business/event identity và worker attempt identity.
- Re-drive theo key ordering nếu nhiều failures cùng entity cần áp theo version.
- Khôi phục claim/position từ **durable store** sau crash hoặc rebalance, không phụ thuộc Map của worker cũ.

### Chia partition của failure store theo gì?

Có thể partition theo failure ID/source partition để chia tải, nhưng nếu state cần serial update của `(tenantId,accountId)`, nên route về keyed owner hoặc rebuild từ checkpoint. Băm event ID riêng lẻ có thể khiến version 12 và version 11 của cùng tài khoản chạy ở hai worker trái thứ tự.

### Tái chạy khi worker thay đổi số lượng

Việc scale 4→8 workers có thể tăng số claims đồng thời, nhưng không tự làm các thao tác trên một hot key độc lập. Bên cạnh throughput, theo dõi **ordering gaps, per-key queue, correction revision, failed lease renewals và sink conflicts**.

## 22. Backpressure: không để re-drive gây ra đợt sự cố thứ hai

Giả sử DLQ có 1.000.000 records sau một tuần lỗi parser. Nếu vừa deploy sửa lỗi đã mở 100 worker đọc toàn bộ vào heap rồi đồng loạt gọi DB, hệ có thể làm nghẽn cả traffic đang chạy.

~~~mermaid
flowchart TD
    F[Durable failure store] --> P[Redrive scheduler + fixed manifest]
    P --> Q[Bounded queue / byte budget]
    Q --> W[Workers with per-key / tenant quota]
    W --> S[Idempotent sink / correction]
    S --> R[Committed result + resolution status]
    L[Live workload health] --> C{Capacity control}
    C -->|Reduce / pause| P
    C -->|Healthy| Q
~~~

### Tính nhu cầu năng lực

Nếu có 10.000 failures và sink dành tối đa 250 successful commits/giây cho re-drive:

\[
T_{\mathrm{ideal}}\approx\frac{10\,000}{250}=40\ \text{giây}.
\]

Đây chỉ là **mức ước lượng lý tưởng theo throughput**, không phải SLA. Retry, re-fail, lookup, checkpoint, hot key, contention và giữ năng lực cho live stream có thể khiến thực tế chậm hơn. Với backlog 1 triệu ở cùng 250/s, riêng phép chia là khoảng 4.000 giây.

### Ranh giới cần bounded

- Số records và bytes đang chờ sau khi đọc DLQ.
- Số future/API lookup đang in-flight.
- DB connections, write batches, transactions.
- Per-key state và thứ tự những correction cùng key.
- Retry queue/DLQ thứ cấp.
- Correction fanout khi một ref update ảnh hưởng nhiều facts.
- Số worker/partition active và quyền ưu tiên traffic live.

Điều tiết bằng admission, rate limit và **feedback từ latency/error rate của sink**; pause re-drive khi SLA của traffic live bị đe dọa. Dùng retry có backoff và jitter, deadline và quota. Không tạo một retry queue không giới hạn sau một queue bounded.

### Không làm đứt retention nguồn

Nếu kế hoạch dựa vào việc giữ record tại broker nhưng re-drive bị pause nhiều ngày, phải theo dõi **retention deadline**. Khi source log hết hạn, không thể khẳng định dữ liệu đã được bảo toàn chỉ vì job còn chứa offset. Cần archive/staging phù hợp hoặc báo rõ blocker.

## 23. Side effects bên ngoài: không phát lại mọi thao tác một cách mù quáng

Một pipeline có thể vừa tính toán vừa gọi hệ thống ngoài:

~~~text
Order event
  -> validate / aggregate revenue
  -> update customer reward points
  -> send email / webhook / payment instruction
~~~

Một lần replay nhằm **sửa báo cáo doanh thu** không nhất thiết được phép gửi lại email, cộng điểm thưởng hoặc thực hiện thêm giao dịch thanh toán.

| Loại tác động | Ví dụ | Chính sách re-drive |
|---|---|---|
| **Pure computation** | Parse/normalize/tính tổng | Có thể tính lại từ input bất biến |
| **Idempotent state mutation** | Upsert `eventId → resultRevision` | Stable output key + conditional version |
| **External side effect** | Chuyển tiền, email, webhook | Receipt/idempotency key, disable hoặc compensation |
| **Không thể đảo trực tiếp** | Tác động đã xảy ra với khách | Ghi hành động điều chỉnh mới có audit, không xóa lịch sử |

Ngay cả khi API có idempotency key, phải biết **phạm vi và thời hạn giữ key**. Nếu provider chỉ giữ key trong một ngày còn re-drive sau một tháng, không thể mặc định gửi lại là vô hại.

### Replay modes nên tách bằng hợp đồng

~~~text
VERIFY_ONLY:
    tái tính trong staging, không ghi production hoặc gọi API ngoài

APPLY_MISSING_RESULTS:
    thêm các result keys chưa có, không gây side effect khác

APPLY_CORRECTIONS:
    upsert/retract theo result revision và chính sách phê duyệt

REISSUE_EXTERNAL_ACTION:
    chỉ khi có quyền và hợp đồng idempotency/compensation rõ
~~~

Các mode nên được ghi vào manifest, giới hạn quyền thực thi và kiểm tra ở sink/adapter. Không dùng một biến boolean thiếu kiểm soát để cho phép job replay phát lệnh thanh toán ngoài ý muốn.

## 24. Re-drive manifest bất biến và báo cáo xác minh

Một đợt khôi phục nên bắt đầu bằng **manifest có định danh tập failures** và kết thúc bằng báo cáo đối soát.

### Manifest minh họa

~~~yaml
manifestVersion: "1"
redriveRunId: "redrive-schema-v2-2026-11-29-r1"
status: PLANNED
failureStoreSnapshot: "orders-dlq-snapshot-007"
selection:
  failureCategory: SCHEMA_UNSUPPORTED
  originalCodeVersion: parser-v1
  sourceSchemaVersion: order-v2
  expectedFailureCount: 3200
  expectedFailureIdsDigest: "<computed-digest>"
remediation:
  fixTicket: "issue-4728"
  parserArtifactDigest: "<parser-v2-artifact-sha256>"
  businessRuleDigest: "<original-rule-digest>"
  referenceSnapshotId: "price-snapshot-42"
execution:
  mode: APPLY_MISSING_RESULTS
  maxInFlight: 50
  maxCommittedEventsPerSecond: 200
  dryRunRequired: true
output:
  resultNamespace: "sales-current"
  idempotencyPolicy: "tenant-eventId-v2"
validation:
  requireAllFailuresAccountedFor: true
  requireNoDuplicateLogicalContribution: true
  requireCommitReceipts: true
~~~

Các IDs/digests trong ví dụ là **placeholder**, không phải checksum đã tính. Manifest cần được bảo vệ khỏi sửa tại chỗ. Nếu đổi rule, selection, code hoặc mục đích run, nên tạo version/run mới có lineage.

### Báo cáo kết cục cho một tập đã chốt

~~~text
Selected unique failures:                   3.200
Resolved and main-output committed:         3.050
Resolved as valid FILTERED/no-output:         100
Still unresolved with new error:               40
Manual-review/conflict:                        10
Total accounted:                            3.200
~~~

Đây là **ví dụ phân loại loại trừ nhau tại cùng mốc**. Failure cuối ở trạng thái FILTERED có thể được giải quyết đúng nếu rule được chốt cho phép. Không đếm attempts thành nhiều failures.

Báo cáo nên phân biệt:

- `RUN_FINISHED`: mọi task của manifest đã trả về kết quả.
- `PARTIAL_WITH_UNRESOLVED`: còn lỗi hoặc conflict đã ghi lý do.
- `FULLY_RECONCILED`: đủ evidence, không còn blocker theo acceptance contract.
- `REPLAY_UNAVAILABLE`: thiếu raw source, artifact, quyền hoặc vượt retention.

Không dùng “run đã chạy hết” làm đồng nghĩa “mọi dữ liệu nghiệp vụ đã được sửa”.

## 25. Bảo mật, lưu trữ và quyền chạy lại

Failure store có thể chứa **raw payload chưa được validate**, thông tin nhạy cảm và các trường do đối tượng ngoài hệ thống tạo. Cần:

- **Quyền truy cập** riêng cho DLQ/raw data; không mở payload cho dashboard thông thường.
- **Encryption** khi lưu/truyền, key management và audit đọc dữ liệu.
- **Retention** cho nguồn, DLQ, rule/code/reference artifacts phù hợp nhu cầu và nghĩa vụ pháp lý.
- **Redaction log/trace**: không ghi token, email đầy đủ, chi tiết thanh toán vào exception/metrics.
- **Không thực thi nội dung payload** như chỉ thị shell/SQL/AI; coi nó là dữ liệu không đáng tin.
- **Quota và cảnh báo dung lượng DLQ**, bao gồm trường hợp ghi DLQ cũng thất bại.
- **Content digest và version** để phát hiện raw input bị sửa, với manifest được bảo vệ.
- **Quyền xóa hợp lệ:** khi đã phải xóa dữ liệu, báo giới hạn khả năng replay, không giữ bản sao trái phép.

Một SHA-256 digest không tạo lại được raw bytes đã mất. Một trường hash có miền giá trị nhỏ cũng có thể bị dò; không tự coi mọi digest là dữ liệu ẩn danh.

## 26. Đối soát tính đầy đủ và metric sau re-drive

### Phân biệt event logic và các lần thử xử lý

Với **tập logical events duy nhất** tại cùng snapshot/cutoff:

~~~text
sourceUniqueValidEvents
  = mainCurrentCommitted
  + durableUnresolvedFailures
  + otherFinalExcludedRoutes

selectedFailureIds
  = resolvedMain
  + resolvedOtherAllowedRoute
  + stillUnresolved
  + manualReview
~~~

Các đẳng thức chỉ đúng nếu các trạng thái **không chồng lấn**, cùng grain và mốc quan sát. Với source parse fail trước khi lấy được event ID, dùng identity theo source position/raw digest có kiểm soát.

Một failure có thể có nhiều physical attempts:

~~~text
attemptsPerformed >= selectedUniqueFailures
newLogicalContributions =
    count(distinct stableResultKeys newly committed)
~~~

Khi cùng source record có nhiều failed envelopes do retry, cần xác định **logical failure identity** trước khi lập manifest. Không cộng các envelopes đó như nhiều nghiệp vụ khác nhau.

### Metric vận hành

| Metric | Mục đích |
|---|---|
| `failure_store_unresolved_records` | Số failure logic chờ |
| `failure_store_oldest_age_seconds` | Lỗi tồn đọng lâu nhất |
| `failure_store_records_by_category` | Parser/ref/state/sink lỗi loại nào |
| `redrive_selected_records` | Quy mô manifest chốt |
| `redrive_attempts_total{status}` | Attempts success/failure/timeout |
| `redrive_resolved_logical_records_total` | Record đã giải quyết bền vững |
| `redrive_refailed_total{reason}` | Lỗi cũ/mới tiếp diễn |
| `redrive_manual_review_total` | Conflict cần xem xét |
| `redrive_idempotent_noops_total` | Replay của output đã có |
| `redrive_result_conflicts_total` | Result key/version conflict |
| `redrive_new_contributions_total` | Số đóng góp mới |
| `redrive_corrections_total` | Số correction/retraction |
| `redrive_correction_backlog` | Chưa commit hết sửa đổi |
| `redrive_queue_depth` / `redrive_in_flight` | Mức sử dụng giới hạn tải |
| `redrive_sink_commit_latency_seconds` | Ảnh hưởng tới sink |
| `dlq_write_failures_total` | Nguy cơ mất failure trước durable handoff |
| `source_checkpoint_gap_records` | Lỗ tiến độ source chưa an toàn |
| `reference_snapshot_readiness` | Reference đã đủ để replay |
| `replay_source_retention_remaining_seconds` | Sắp mất dữ liệu nguồn |
| `reconciliation_mismatches_total` | Sai lệch count/sum/group |

Tránh đưa `eventId`, `failureId`, mã khách hàng hoặc tenant ID có cardinality lớn làm **metric labels**. Dùng log/trace/audit có phân quyền để tra từng record.

### Cảnh báo nên ưu tiên

- Unresolved failures vẫn tăng mạnh sau triển khai bản sửa.
- Re-fail rate của một category gần 100%.
- Sink latency tăng, live source lag tăng khi mở re-drive.
- DLQ write thất bại nhưng source checkpoint vẫn tiến.
- Reference chưa READY mà đã commit kết quả FINAL.
- Nhiều output đã commit nhưng failure status kẹt IN_PROGRESS.
- Retention sắp hết trước khi re-drive/restore hoàn tất.
- Aggregate reconciliation sai dù worker đều báo success.

## 27. Ma trận kiểm thử trước khi chạy lại trên production

| Ca kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| Parser bug gốc | E3 schema v2 trên parser v1 | `SCHEMA_UNSUPPORTED` |
| Parser sau sửa | E3 schema v2 chạy parser v2 | Minor units thành 125.00 |
| Data vẫn hỏng | E4 `not-a-number` trên parser v2 | `MALFORMED_AMOUNT`, không tạo giá 0 |
| Event thành công bị replay | E1 chạy lại | `ALREADY_APPLIED`, tổng không đổi |
| Re-drive lặp hai lần | E3 đã commit, chạy lần nữa | Không nhân đóng góp 125.00 |
| Same ID khác amount | E1 amount 200 → 201 không có correction | Conflict, không overwrite im lặng |
| Rule cũ/mới khác | Ngưỡng lọc min100 → min150 | Dùng pinned policy, ghi khác biệt có chủ đích |
| Raw payload thiếu | Failure envelope chỉ có exception string | Không replay mù; blocker rõ |
| Source object đổi bytes | Cùng path khác object version | Phát hiện digest/version mismatch |
| Hết source retention | Offset cũ không còn trong log | REPLAY_UNAVAILABLE/archive/backfill theo policy |
| Selection thay đổi giữa run | DLQ có thêm record mới | Immutable manifest không tự tăng scope |
| Một failure nhiều attempts | Lỗi cùng source position ba lần | Một logical failure, attempts đếm riêng |
| Sink outcome unknown | Timeout sau commit | Query receipt/idempotency rồi quyết định retry |
| Crash sau sink commit | Chưa ghi RESOLVED | Retry no-op, đánh dấu resolved sau verify |
| Crash trước sink commit | Status chưa RESOLVED | Retry, không mất record |
| Status RESOLVED trước sink | Inject crash | Test phải bắt lỗi commit protocol |
| DLQ ghi thất bại | Offset 11 không thể durable handoff | Source checkpoint không vượt 11 |
| DLQ đã ghi thành công | Record chưa xử lý main | Source frontier có thể tiến, business unresolved vẫn đếm |
| Retry budget hết | HTTP 503 kéo dài | Pause/fail có reason, không retry vô hạn |
| Poison message | Payload luôn ném lỗi | Quarantine/manual review, không chặn toàn cluster |
| Coarse range replay | Reprocess cả P0 có record đã ghi | Idempotent sink không double count |
| Batch retry partial | C1 attempt 1/2 đều để lại staging | Merge chỉ một committed partial cho C1 |
| Silent logic bug | Output sai nhưng không exception | Detect qua reconciliation, không chỉ dựa vào DLQ |
| Event time cũ | E3 lúc 10:03, re-drive 11:00 | Đúng window 10:00 và policy lateness |
| Window state hết TTL | E3 được replay sau một tuần | Backfill/recompute hoặc báo ngoài horizon |
| Entity version gap | State v10, E11 fail, E12 nhận | Không áp E12 sai thứ tự |
| Multi-tenant same event ID | T1/E7 và T2/E7 | Không dedup chéo tenant |
| Temporal reference backdate | Giá O5 sửa validFrom=10:02 | As-of/correction đúng |
| As-known-at replay | Report đã chốt trước sửa reference | Dùng historical ref snapshot cũ |
| CDC bootstrap gap | Update ở biên snapshot/log | Detect, fix state trước khi re-drive facts |
| Corrected group | E7 VN → SG | Retract VN, add SG |
| No transaction | Crash giữa aggregate và contribution state | Recovery không để tổng sai |
| Hai worker claim | Cùng F-315 hai owners | Fencing/conditional write, không nhân output |
| Worker rebalance | Partition/claim đổi owner | Restore trạng thái/lease đúng |
| Live SLO xấu | Sink quá tải khi replay | Throttle/pause re-drive |
| Re-drive queue đầy | Admission vượt memory budget | Bounded; failures vẫn durable |
| DLQ đầy | Failure mới không thể ghi | Không ACK nguồn sai |
| Input selection rỗng | Manifest có 0 failures | Run rỗng hợp lệ, không tạo output giả |
| Missing schema decoder | Parser artifact đã hết retention | Blocker/version mismatch |
| Side effect ngoài | Replay payment event | Không gửi lại transaction thiếu idempotency |
| Null/missing field | Amount null hoặc thiếu | Quarantine đúng policy, không ép thành 0 |
| Chuyển sang FILTERED | Parser fix nhưng rule loại record | Kết cục hợp lệ có version, không coi main APPLIED |
| Đối soát 3.200 failures | 3.050 + 100 + 40 + 10 | Tổng bằng selection, trạng thái không chồng |
| Correction rev đến lệch | rev3 commit trước rev2 | Rev2 không ghi lùi state |
| Security | Failure chứa thông tin nhạy cảm | DLQ/log redaction và phân quyền |

### Kiểm thử bất biến

Với một snapshot input, pinned rule set và independent reference implementation:

~~~text
selectedUniqueFailures
    = resolvedMain
    + resolvedOtherAllowedRoute
    + unresolvedFailed
    + manualReview

correctedCurrentAggregate
    = referenceAggregate(effectiveInput, pinnedRules)

noDuplicateContributionByResultKey = true
noSourceCheckpointGapWithoutDurableHandoff = true
everyResolvedFailureHasValidReceiptOrAllowedDisposition = true
~~~

Phải điều chỉnh phép đối soát theo **grain**: `flatMap` một order thành nhiều items, join 1–N, hoặc window correction tạo nhiều output revision. Không đòi `inputRecordCount == outputRowCount` vô điều kiện. Với tiền, ưu tiên số học decimal/minor units và quy tắc làm tròn/overflow rõ ràng.

### Kiểm thử có chủ đích thay vì may mắn gặp race

Có thể dùng fake broker, fake DLQ, fake sink và barrier thử nghiệm để ép crash ở từng ranh giới, giả lập ACK thất lạc, tạo duplicate attempts, lease expiry và event đến lệch thứ tự. Dùng source snapshot cố định để so output; chỉ chạy vài record trong IDE không chứng minh recovery an toàn dưới tải hoặc nhiều worker.

## 28. Runbook triển khai sau khi sửa nguyên nhân

### Giai đoạn A — Khoanh vùng và ngăn tái phát

1. **Xác định root cause:** parser, payload, rule, CDC/reference, state/order hay sink; ghi issue và version.
2. **Chặn lỗi tiếp diễn:** rollback/feature flag/pause phù hợp, không để failure backlog tăng không kiểm soát.
3. **Bảo vệ nguồn:** kiểm tra raw bytes, source snapshot, DLQ, CDC log, schema/code/rule artifacts còn truy cập được.
4. **Khoanh vùng:** source partition/ranges, time windows, tenant, failure categories, và **đầu ra đã thành công nhưng sai**.
5. **Chứng minh remediation:** chạy regression test trên lỗi gốc, record hợp lệ, duplicate, malformed, conflict và edge cases.

### Giai đoạn B — Chuẩn bị re-drive

6. **Chốt immutable manifest:** failure IDs/source ranges, expected count, bản sửa và version artifacts.
7. **Chọn chiến lược:** selective re-drive, source replay, keyed-state rebuild, chunk retry, full recompute hay correction.
8. **Pin ngữ nghĩa:** schema decoder, effective rules/config, reference as-of, event-time/lateness policy, result revision.
9. **Chuẩn bị idempotency:** result key, unique constraint/conditional upsert, lease/fencing, side-output và checkpoint.
10. **Dry run trong staging:** so semantic output, reason counts, aggregate diff và bảo đảm không gọi side effect ngoài ý muốn.

### Giai đoạn C — Chạy có kiểm soát

11. **Canary subset:** một partition hoặc tenant ít rủi ro, xác minh output receipts và no-op duplicates.
12. **Mở tải theo năng lực:** bounded in-flight/bytes, per-key order, per-tenant quota, retry backoff.
13. **Theo dõi:** resolved/re-failed/conflicts, correction backlog, sink latency, live traffic và nguồn retention.
14. **Có điều kiện dừng:** nếu re-fail tăng, kết quả đối soát sai hoặc SLA live bị ảnh hưởng, pause admission và điều tra; không reset offset tùy tiện.

### Giai đoạn D — Xác minh, công bố và rút kinh nghiệm

15. **Đối soát selection:** mọi failure có kết cục hợp lệ; không thiếu/trùng logical event.
16. **Đối soát kết quả:** group/window totals so với bản tính tham chiếu, source frontier/side outputs đúng.
17. **Kiểm tra commit receipts:** những trạng thái RESOLVED có hiệu quả bền vững hoặc disposition được phép.
18. **Công bố report revision:** atomic publish/upsert/retraction theo policy, giữ lineage bản cũ.
19. **Lưu chứng cứ:** manifest, version/digest, count diff, sink receipts, exceptions/unresolved, approval.
20. **Đóng incident có điều kiện:** FULLY_RECONCILED nếu đạt acceptance criteria; còn blocker thì báo PARTIAL.
21. **Ngăn lặp lại:** thêm schema compatibility tests, failure alerts, DLQ retention, idempotency và runbook.

**Kết quả PARTIAL_WITH_UNRESOLVED vẫn có thể là một báo cáo hợp lệ và trung thực**, ví dụ E3 đã hồi phục còn E4 cần source correction. Không biến E4 thành “thành công” bằng cách gán amount=0 thiếu hợp đồng.

## 29. Những sai lầm thường gặp

1. **Deploy code fix rồi nghĩ DLQ tự hết:** chưa chạy lại các failure.
2. **Retry lỗi schema bằng parser cũ vô hạn:** không sửa nguyên nhân.
3. **Reprocess source không có sink idempotency:** cộng đôi record đã thành công.
4. **Chỉ chọn failures từ DLQ khi bug gây output sai không ném exception:** bỏ sót scope.
5. **Không lưu raw payload/schema/source version:** không còn dữ liệu chính xác để sửa.
6. **Dùng rules “latest” khi replay:** output có thể đổi ngoài ý đồ.
7. **ACK nguồn sau khi enqueue RAM:** crash có thể mất record.
8. **Commit qua record lỗi khi DLQ chưa durable:** mất nguồn để retry.
9. **Coi consumer lag=0 là business backlog=0:** hai frontier khác nhau.
10. **Đánh dấu RESOLVED trước sink commit:** thất bại bị ẩn.
11. **Retry write sau timeout mà không kiểm tra receipt:** tạo duplicate effect.
12. **Dedupe chỉ bằng ID không có tenant/namespace:** trộn nhiều thực thể.
13. **Coi same ID khác payload là retry giống nhau:** bỏ conflict/correction.
14. **Chỉ cộng amount sửa vào aggregate:** không retract contribution sai.
15. **Vá min/max/distinct/rank bằng phép trừ đơn giản:** có thể cần recompute.
16. **Gán event time bằng thời điểm re-drive:** sai window.
17. **Áp version 12 trước version 11 bị lỗi:** phá state.
18. **Partition failure theo source offset nhưng bỏ per-key ordering:** re-drive sai logic.
19. **Sửa fact parser nhưng ref CDC state vẫn thiếu update:** join sai tiếp.
20. **Tăng worker vô hạn khi sink nghẽn:** gây đợt outage thứ hai.
21. **Để retry/DLQ queue không bounded:** memory/disk có thể hết.
22. **Bỏ qua retention broker:** không còn dữ liệu để replay sau vài ngày.
23. **Phát lại external payment/email thiếu idempotency:** tác động ngoài trùng.
24. **Không fencing worker cũ:** hai attempts commit trái quyền.
25. **Chỉ so tổng cuối:** lỗi thiếu/trùng có thể bù trừ nhau.
26. **Đếm attempts như logical failures resolved:** số liệu tiến độ sai.
27. **Merge cả partial attempt lỗi và attempt retry:** double count batch.
28. **Publish report mới bằng overwrite giữa chừng:** người dùng thấy nửa kết quả.
29. **Lưu payload nhạy cảm vô thời hạn vì “cần debug”:** rủi ro bảo mật và pháp lý.
30. **Gọi COMPLETED khi còn conflict chưa xử lý:** không có bằng chứng tính đầy đủ.

## 30. Checklist thiết kế re-drive sau remediation

- [ ] Đã xác định nguyên nhân lỗi, version bản sửa và tập dữ liệu ảnh hưởng.
- [ ] Phân biệt **retry, re-drive, source replay, recompute và correction**.
- [ ] Có failure envelope bền vững: raw payload/pointer, source ID, schema, error code và provenance.
- [ ] Có retention/quyền truy cập hợp lệ đối với nguồn, reference, code/rule artifact và DLQ.
- [ ] Đã kiểm tra các output sai **không phát exception**, ngoài danh sách DLQ.
- [ ] Chốt immutable manifest: failure IDs/ranges, snapshot, expected counts và remediation digest.
- [ ] Pin schema decoder, business rules, config, code artifact và reference snapshot/history.
- [ ] Đã xác định event-time, lateness, window state TTL và correction horizon.
- [ ] Với stateful, dùng checkpoint/version sequence để không phá thứ tự.
- [ ] Với join, reference CDC state đã READY và temporal policy rõ.
- [ ] Result key có tenant namespace và stable identity; retry không đếm trùng.
- [ ] Nếu output đã sai, có revision/retraction/compensation/recompute phù hợp.
- [ ] DLQ và source ACK có **durable handoff**; không checkpoint qua record chưa an toàn.
- [ ] RESOLVED chỉ sau sink commit/receipt hoặc disposition được phép.
- [ ] Có xử lý unknown sink outcome và crash giữa sink/status commit.
- [ ] Phân tán có atomic claim/lease/fencing và per-key ordering.
- [ ] Batch có chunk manifest, staging, chỉ merge một committed attempt logic.
- [ ] Streaming re-drive giữ event time và policy watermark/late event.
- [ ] Không phát lại side effects như chuyển tiền/email khi chưa được cho phép.
- [ ] Có bounded in-flight/bytes, retry backoff, sink throttling và ưu tiên live workload.
- [ ] Đã dry-run/canary và thử duplicate replay, crash, invalid data, backdate reference.
- [ ] Đã đối soát **selected failures = mọi kết cục cuối không chồng lấn**.
- [ ] Đã kiểm chứng output theo result key/group/window và independent reference computation.
- [ ] Có metric unresolved, oldest age, re-failed, conflicts, correction backlog và retention.
- [ ] Publish kết quả mới bằng result revision/versioned snapshot, giữ lineage bản cũ.
- [ ] Không gọi FULLY_RECONCILED khi vẫn còn unresolved mà hợp đồng yêu cầu xử lý hết.

**Ghi nhớ:** Chạy lại dữ liệu lỗi sau khi sửa nguyên nhân là một **quy trình khôi phục có trạng thái và có thể kiểm chứng**, không phải nút “retry all”. Để đúng trong **DATA_PROCESSING**, cần bảo toàn **nguồn đầu vào và nguyên nhân lỗi**, chốt **phiên bản quy tắc/reference**, chọn **phạm vi replay đủ giữ invariant**, áp dụng **idempotent sink hoặc correction**, phối hợp **checkpoint/ACK**, rồi đối soát **từng logical event lẫn kết quả tổng hợp**. Dù triển khai bằng Java Collections, Stream API hay một engine batch/streaming phân tán, “job chạy xong” chỉ là bước kỹ thuật; **dữ liệu được khôi phục đúng, không làm sai kết quả đã có** mới là tiêu chí hoàn thành.




