# Thiết kế quy tắc đối soát và lưu bằng chứng chênh lệch

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế **quy tắc đối soát (reconciliation)** kiểm tra sự nhất quán giữa các nguồn, bản sao, tầng dữ liệu, phiên bản và kỳ nghiệp vụ; không nhầm sự khớp giữa hai bảng với **tính chính xác tuyệt đối**.
2. Xác định **grain, khóa ghép, tập đối tượng kỳ vọng, đơn vị, trạng thái, cửa sổ thời gian và cutoff** trước khi so sánh.
3. Phân biệt đối soát **số lượng**, **số dư/tổng**, **tập khóa** và **giá trị cấp bản ghi**; hiểu vì sao tổng bằng nhau chưa chứng minh mọi dòng đều khớp.
4. Định nghĩa kết quả **MATCH, VALUE_MISMATCH, MISSING_AT_TARGET, UNEXPECTED_AT_TARGET, AMBIGUOUS_KEY, NOT_COMPARABLE, NOT_READY và ERROR** cùng bằng chứng phù hợp.
5. Lưu **bằng chứng chênh lệch có cấu trúc** với rule ID/version, khóa và phạm vi, giá trị quan sát/đối chiếu, chênh lệch, phiên bản dữ liệu, thời điểm và nguồn tham chiếu; bảo vệ dữ liệu nhạy cảm.
6. Dùng **SQL/PostgreSQL** và **Java 17** để thực hiện đối soát, đo độ bao phủ, phát hiện khóa trùng, chống nhân bản kết quả do retry và hỗ trợ giám sát pipeline.

**Bối cảnh:** Đây là bài thuộc chương **Tính nhất quán** của module **DATA_QUALITY**. Module đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thay vì chỉ kiểm tra định dạng; người học thực hành data profiling, quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Đối soát là một cách kiểm chứng **hai hay nhiều biểu diễn của cùng một sự kiện/thực thể có tương thích theo một hợp đồng hay không**.

## 1. Đối soát khác với so hai bảng rồi đếm dòng khác

Một hệ thống nhận sự kiện thanh toán từ dịch vụ nghiệp vụ vào kho phân tích:

```text
Payment Service (nguồn)
    -> CDC / message broker
    -> staging
    -> warehouse (đích)
    -> dashboard
```

Giả sử trong cửa sổ đã chốt, nguồn phát **1.000 giao dịch**. Kho đích lưu **996 dòng**. Chỉ số số lượng cho thấy chênh **4 dòng**, nhưng không trả lời được:

- Đích bị thiếu **giao dịch nào**?
- Có giao dịch nào không thuộc nguồn nhưng lại xuất hiện ở đích?
- Có dòng ở đích với **đúng khóa nhưng sai số tiền hoặc trạng thái**?
- Có phải nguồn và đích đang ở **hai mốc cập nhật khác nhau**?
- Có dòng **trùng khóa**, khiến số dòng vật lý che số thực thể logic?
- Có thể trích xuất và xác minh lại chênh lệch sau ba tháng không?

Tình huống cụ thể hơn: nguồn có 1.000 giao dịch duy nhất; đích chứa 990 khóa trùng với nguồn và 6 khóa không thuộc nguồn. Khi đó **10 giao dịch nguồn bị thiếu ở đích** và **6 giao dịch xuất hiện ngoài dự kiến ở đích**. Chênh số dòng ròng chỉ là **4**, còn số khóa không được đối soát trọn vẹn là **16**. Trong 990 khóa chung còn có thể có sai lệch số tiền.

**Đối soát đầy đủ phải nêu rõ: so cái gì, ở mức nào, theo thời điểm nào, kết luận nào có đủ chứng cứ và chênh lệch nào cần xử lý.** Chạy `COUNT(*)` riêng ở hai bảng chỉ là lớp kiểm tra sơ bộ, không thay thế đối soát chi tiết.

### 1.1. Những khía cạnh chất lượng liên quan

| Khía cạnh | Câu hỏi cụ thể |
| --- | --- |
| **Consistency — nhất quán** | Cùng giao dịch ở nguồn và đích có cùng trạng thái/số tiền theo hợp đồng không? |
| **Completeness — đầy đủ** | Mọi giao dịch kỳ vọng từ nguồn đã có ở đích chưa? |
| **Validity — hợp lệ** | Khóa, loại tiền, trạng thái và ngày có thuộc miền cho phép không? |
| **Uniqueness — duy nhất** | Có đúng một dòng ở grain đã định cho mỗi khóa không? |
| **Timeliness — kịp thời** | Dữ liệu có đến trước cutoff/SLA không, hay vẫn đang trong thời gian trễ hợp lệ? |
| **Accuracy — chính xác** | Giá trị có được chứng minh đúng thực tế qua nguồn có thẩm quyền hoặc chứng từ độc lập không? |

Hai hệ thống cùng ghi **250.000 VND** không tự chứng minh số tiền đúng: có thể cả hai cùng sao chép lỗi. Trong bài này, đối soát giữa hai lớp dữ liệu chủ yếu xác minh **nhất quán**. Khi nguồn đối chiếu là ledger/chứng từ có thẩm quyền, quy tắc có thể hỗ trợ đánh giá **accuracy** theo một phạm vi xác định, nhưng không nên đổi nhãn mà không xem xét độ độc lập và quyền xác nhận của nguồn.

## 2. Chọn cấp đối soát phù hợp mục tiêu

| Cấp | Đối tượng so | Ví dụ | Phát hiện được | Không chứng minh được |
| --- | --- | --- | --- | --- |
| **Count** | Số dòng vật lý hoặc số khóa logic | Nguồn 1.000, đích 996 | Chênh số lượng | Dòng nào thiếu/sai; mất 10 thêm 10 có thể bằng count |
| **Aggregate** | Tổng tiền, số dư, min/max, nhóm trạng thái | Tổng VND theo ngày/kênh | Lệch lượng đo tổng hợp | Hai giao dịch lệch +100 và -100 triệt tiêu nhau |
| **Key-set** | Tập khóa nghiệp vụ | `tenant_id + transaction_id` | Thiếu/thừa khóa | Giá trị từng khóa có khớp không |
| **Row/field** | Các trường của cùng khóa/grain | Tiền, trạng thái, loại tiền | Mismatch cụ thể | Có đúng sự thật ngoài hệ thống không |
| **Sequence/event** | Tập sự kiện theo sequence/offset | CDC LSN, event ID, manifest | Bỏ sót, phát lại, lệch watermark | Giá trị nghiệp vụ không sai nếu không kiểm tra payload |
| **Relationship** | Liên kết nguồn–đích | Payment→order, dòng hàng→đơn | Mồ côi, sai mapping, cardinality | Không tự chứng minh mọi quan hệ đã đúng nghiệp vụ |

Một chiến lược hiệu quả thường chạy **nhiều lớp**:

1. Xác nhận hai bên đã sẵn sàng cho đúng phạm vi.
2. Đo `COUNT`/`SUM` để phát hiện nhanh bất thường diện rộng.
3. So tập khóa để định vị thiếu/thừa.
4. So trường trên các khóa ghép được **duy nhất**.
5. Lưu bằng chứng và tổng hợp chỉ số đủ để xử lý; không suy diễn lỗi cấp dòng từ một FAIL tổng hợp.

### Vì sao checksum/hash không đủ để kết luận?

Checksum theo partition giúp phát hiện khác biệt hiệu quả nhưng cần **canonicalization** được công bố: thứ tự dòng, thứ tự field, kiểu số, null, Unicode, encoding, delimiter, timestamp, timezone và quy tắc làm tròn. Nếu dùng hash tổng hợp có khả năng va chạm, **hash bằng nhau không phải chứng cứ toán học tuyệt đối**; ngay cả với hash mạnh, kết quả chỉ có ý nghĩa nếu đã chuẩn hóa cùng biểu diễn và cùng phạm vi.

Ví dụ không nên nối hai giá trị bằng một dấu phân cách thiếu escaping: cặp `("ab","c")` và `("a","bc")` có thể thành chuỗi giống nhau khi nối không phân cách. Nên dùng encoding có kiểu/độ dài, tên field ổn định và version của schema. Với dữ liệu nhạy cảm, hash của ID/địa chỉ cũng có thể bị suy đoán; tham khảo chính sách bảo mật trước khi đưa vào log.

## 3. Hợp đồng đối soát (reconciliation contract)

Một quy tắc triển khai được phải trả lời các câu hỏi sau:

| Thành phần | Câu hỏi | Ví dụ minh họa |
| --- | --- | --- |
| `rule_id`, `rule_version` | Logic và phiên bản nào đang dùng? | `DQ.PAYMENT.SRC_DWH_RECON` / `2.1.0` |
| `source_dataset` / `target_dataset` | Đối chiếu hai biểu diễn nào? | `source_payments` / `warehouse_payments` |
| **Grain** | Một kết quả tương ứng đối tượng gì? | Một payment transaction hiện hành |
| **Business key** | Khóa ghép nào đủ duy nhất? | `(tenant_id, transaction_id)` |
| **Applicability** | Bản ghi nào được phép đưa vào tập kỳ vọng? | Giao dịch đã `SETTLED` thuộc ngày kỳ |
| **Window** | Theo thời gian sự kiện, nhận, hoặc kỳ sổ sách? | `business_date=2026-12-09` tại vùng đã quy định |
| **Cutoff / snapshot** | Đánh giá trạng thái hai bên tại thời điểm nào? | `as_of=2026-12-10T05:00:00Z` |
| **Readiness** | Đã chốt mọi dữ liệu kỳ đó chưa? | Hai manifest có `FINALIZED` |
| **Field mapping** | So những thuộc tính nào; mapping trạng thái? | `amount_vnd` và `payment_state` theo cùng định nghĩa |
| **Normalization** | Loại tiền, kiểu, null, làm tròn xử lý ra sao? | VND nguyên, không tự nới tolerance |
| **Outcome policy** | Khi thiếu khóa/nguồn/chồng lấn thì sao? | `MISSING_AT_TARGET`, `AMBIGUOUS_KEY`, `NOT_READY` |
| **Action** | Kết quả nào phải chặn/quarantine hoặc retry? | Chặn báo cáo quyết toán nếu mismatch trọng yếu |
| **Owner / SLA** | Ai chịu trách nhiệm và khi nào phải xử lý? | Nhóm thanh toán, nhóm ingest, quản lý kho dữ liệu |

### 3.1. Khóa, grain và cardinality quyết định sự đúng sai

Một `transaction_id` có thể chỉ duy nhất trong một tenant hoặc nguồn; khi đó phải ghép `(tenant_id, transaction_id)`. Nếu dòng nguồn là **payment event** nhưng dòng đích là **số dư giao dịch hiện tại**, không thể nối trực tiếp một-một: nhiều event như `AUTHORIZED`, `CAPTURED`, `REFUNDED` có thể cùng thuộc một giao dịch.

Trước khi đối soát phải có bước chuyển grain có căn cứ:

```text
Nguồn: nhiều event / transaction
  -> áp dụng thứ tự, event type, phiên bản và chính sách tính net
  -> 1 bản trạng thái hiện hành / transaction
  -> so với đích cũng 1 bản / transaction
```

Nếu thực tế có **nhiều lần quyết toán cho cùng giao dịch**, cần đưa `settlement_id` hoặc `settlement_cycle` vào khóa hoặc tổng hợp theo đúng kỳ. Không dùng `DISTINCT` tùy tiện để “loại trùng” vì nó có thể xóa những sự kiện hợp lệ cần giữ.

### 3.2. Trạng thái phải được so theo ngữ nghĩa

Nguồn có `CAPTURED`, đích ghi `PAID`; chúng có thể tương đương **chỉ khi** mapping nghiệp vụ được duyệt quy định như vậy. Nếu một bên ghi `SETTLED` nhưng bên kia còn `AUTHORIZED`, đây có thể là **chênh lệch phiên bản cập nhật tạm thời** hoặc sai thực tế, tùy mốc chốt.

Lưu `status_mapping_version`, loại sự kiện, ý nghĩa cột và thời gian hiệu lực. Không mặc định `UPPER(TRIM(status))` là đủ để so các hệ thống có từ vựng khác nhau.

## 4. Đối soát theo thời gian: cửa sổ, watermark và snapshot

Đối soát sai thời điểm thường tạo ra **hàng nghìn sai lệch giả**. Phân biệt:

- **Event time:** thời điểm giao dịch/sự kiện thực sự xảy ra.
- **Business date:** ngày/kỳ gắn với nghiệp vụ, thường phụ thuộc zone và quy định chốt sổ.
- **Ingest/available time:** khi nguồn hoặc đích nhận, xử lý và sẵn sàng cho người dùng.
- **Valid time:** khi một phiên bản giá trị có hiệu lực trong nghiệp vụ.
- **Recorded time:** khi một phiên bản được ghi nhận trong hệ thống.
- **Measurement as-of:** cutoff tại đó phép đối soát lấy dữ liệu và tham chiếu.

Ví dụ giao dịch phát sinh **23:58 ngày 09/12 theo giờ Việt Nam** nhưng ghi vào kho lúc 00:05 ngày 10/12. Nếu nguồn lọc theo `event_at` và đích lọc theo `ingested_at` thì hai bên đang đo **hai tập khác nhau**.

### 4.1. Cửa sổ nửa mở

Biểu diễn mỗi kỳ là `[start, end)`:

```text
2026-12-09 tại Asia/Ho_Chi_Minh:
[2026-12-09T00:00:00+07:00, 2026-12-10T00:00:00+07:00)
```

Trong SQL, dùng `event_at >= start_at AND event_at < end_at`. Tránh dùng `BETWEEN` cho các cửa sổ tiếp nối vì nó bao gồm cả hai đầu và có thể đếm trùng sự kiện đúng ranh giới.

### 4.2. Watermark không tự chứng minh nguồn đã đầy đủ

Một watermark cho biết hệ thống **ước lượng/khẳng định đã xử lý sự kiện đến một mốc nào đó** theo chính sách. Nó không tự chứng minh mọi event ID kỳ vọng đều tới đích. Nên kết hợp:

- **Manifest nguồn**: tập partition/ID, count hoặc sequence cuối kỳ, trạng thái chốt.
- **Manifest đích**: partition đã xử lý, commit ID, số bản ghi tiếp nhận, trạng thái sẵn sàng.
- **Snapshot version / CDC offset**: hai bên đang so tập dữ liệu ứng với mức tiến triển nào.
- **Grace period**: khoảng chờ sự kiện đến muộn hợp lệ.
- **Reconciliation run ID**: một lần đánh giá độc lập, phục vụ retry và audit.

Không ghi `MISSING_AT_TARGET` ngay khi nguồn phát trước nhưng pipeline đích vẫn trong SLA. Khi đích chưa chốt, kết quả là **`NOT_READY`/`WAITING_FOR_TARGET`** cho phạm vi đó. Sau cutoff được duyệt và có manifest xác nhận hoàn tất, mới kết luận thiếu một khóa ở đích.

### 4.3. Snapshot lịch sử và chạy lại

Nếu bảng nguồn/đích bị **UPDATE trực tiếp**, chỉ ghi `as_of` không đủ để khôi phục dữ liệu quá khứ. Cần snapshot bất biến, version history, CDC log có thể replay hoặc bảng hai trục thời gian phù hợp.

Khi bản ghi được sửa hồi tố:

- Giữ `run_id`, `rule_version`, `source_snapshot_id`, `target_snapshot_id` và `as_of` của kết quả cũ.
- Ghi **kết quả lần chạy mới** với phiên bản/cutoff mới, không tự xóa bằng chứng `MISMATCH` trước đó.
- Nếu báo cáo đã chốt thay đổi, công bố trạng thái `REVISED`/version mới và tác động downstream.

Một phát hiện chênh lệch trong run 1 có thể chuyển thành `MATCH` ở run 2 sau backfill, nhưng việc này **không khiến kết luận của run 1 trở thành sai**: run 1 mô tả trạng thái ở thời điểm trước khi khắc phục.

## 5. Phân loại outcome để không nhầm lỗi và thiếu bằng chứng

Một quy tắc nên dùng tập outcome có ngữ nghĩa rõ:

| `outcome` | Điều kiện | Kết luận/điều tra |
| --- | --- | --- |
| `MATCH` | Ghép đúng một cặp, cùng ngữ nghĩa và các trường so đạt | Không phát hiện sai lệch theo rule |
| `VALUE_MISMATCH` | Ghép đúng một cặp, có đủ dữ kiện, ít nhất một trường lệch | Ghi field-level diff và mức chênh |
| `MISSING_AT_TARGET` | Phạm vi hai bên đã chốt, khóa nguồn không có ở đích | Điều tra ingest/filter/lost event |
| `UNEXPECTED_AT_TARGET` | Phạm vi hai bên đã chốt, khóa đích không có ở nguồn | Điều tra stale/duplicate ngoài nguồn, sai partition/filter |
| `AMBIGUOUS_SOURCE` | Nguồn có nhiều bản ghi cho khóa cần duy nhất | Điều tra grain/uniqueness nguồn; chưa so giá trị |
| `AMBIGUOUS_TARGET` | Đích có nhiều bản ghi cho khóa cần duy nhất | Điều tra replay/uniqueness đích |
| `AMBIGUOUS_BOTH` | Cả hai bên có nhiều ứng viên cho một khóa | Xử lý cardinality trước khi so |
| `INCOMPLETE_KEY` | Thiếu thành phần khóa, không thể ghép tin cậy | Chuyển quy tắc completeness/ID |
| `NOT_COMPARABLE` | Thiếu thuộc tính so, khác đơn vị, chưa có mapping hoặc không đủ ngữ nghĩa | Không tự gọi là mismatch |
| `NOT_READY` | Snapshot/manifest một trong hai phía chưa chốt | Chờ hoặc retry theo SLA |
| `ERROR` | Không chạy phép đánh giá do lỗi kỹ thuật | Cảnh báo hệ thống kiểm tra |

**Một số outcome là lỗi dữ liệu (`VALUE_MISMATCH`, khóa trùng), một số biểu diễn thiếu chứng cứ (`NOT_READY`, `NOT_COMPARABLE`).** Không gộp chúng vào `PASS` để làm đẹp tỷ lệ hoặc gộp vào `FAIL` rồi quy toàn bộ trách nhiệm cho nguồn đích.

Một quy tắc có thể dùng cấu trúc hai lớp:

```text
evaluation_status: PASS | FAIL | SKIPPED | INDETERMINATE | ERROR
reconciliation_outcome: MATCH | VALUE_MISMATCH | MISSING_AT_TARGET | ...
```

Ví dụ `VALUE_MISMATCH` thường ánh xạ `FAIL`; `NOT_READY` ánh xạ `INDETERMINATE`. Việc `MISSING_AT_TARGET` là lỗi chất lượng hay còn trong grace period phụ thuộc **trạng thái chốt nguồn/đích**. Nếu đánh giá cấp partition cho ra `FAIL` vì tổng count khác nhau, không được coi **mọi bản ghi trong partition** đều sai.

### 5.1. Thứ tự ra quyết định

```mermaid
flowchart TD
    A["Nhận source snapshot, target snapshot, rule version"] --> B{"Hai bên đã FINALIZED?"}
    B -->|Không| C["NOT_READY: chờ, theo dõi SLA"]
    B -->|Có| D["Xác định target set, grain, khóa"]
    D --> E{"Khóa đầy đủ?"}
    E -->|Không| F["INCOMPLETE_KEY"]
    E -->|Có| G{"Số dòng mỗi bên cho khóa"}
    G -->|"Nguồn >1 / đích >1"| H["AMBIGUOUS_SOURCE / TARGET / BOTH"]
    G -->|"Nguồn=1, đích=0"| I["MISSING_AT_TARGET"]
    G -->|"Nguồn=0, đích=1"| J["UNEXPECTED_AT_TARGET"]
    G -->|"Nguồn=1, đích=1"| K{"Cùng ngữ nghĩa/đơn vị, đủ dữ kiện?"}
    K -->|Không| L["NOT_COMPARABLE"]
    K -->|Có| M{"Các trường khớp?"}
    M -->|Có| N["MATCH"]
    M -->|Không| O["VALUE_MISMATCH + field evidence"]
```

## 6. Bằng chứng chênh lệch: phải đủ để tái hiện và xử lý

**Evidence** là phần giải thích *kết quả phát sinh do dữ liệu/quy tắc nào*, không phải một chuỗi `"different data"`. Một hợp đồng kết quả nên lưu:

| Nhóm | Trường gợi ý | Lý do |
| --- | --- | --- |
| **Định danh** | `result_id`, `run_id`, `rule_id`, `rule_version` | Xác định phép đo và version logic |
| **Ngữ cảnh** | `source_dataset`, `target_dataset`, `grain` | Biết đang so cái gì |
| **Khóa đối chiếu** | `scope_type`, `scope_key` gồm `tenant_id`, `transaction_id` | Định vị đúng cặp/sự kiện |
| **Snapshot** | `source_snapshot_id`, `target_snapshot_id`, `source_commit_id`, `target_commit_id` | Truy vết dữ liệu ở hai phía |
| **Thời gian** | `window_start`, `window_end`, `as_of`, `evaluated_at` | Tái hiện cutoff và kỳ |
| **Kết quả** | `outcome`, `reason_code`, `severity` | Giải thích và phân luồng xử lý |
| **Field diff** | `field_path`, `source_value`, `target_value`, `difference` | Thấy chính xác chênh lệch |
| **Quy tắc so** | `unit`, `normalizer_version`, `tolerance`, `status_mapping_version` | Biết dựa theo định nghĩa nào |
| **Bằng chứng gốc** | `source_evidence_ref`, `target_evidence_ref`, `checksum_algorithm` | Truy vết tài liệu/ID/manifest khi cần |
| **Mức ảnh hưởng** | `source_count`, `target_count`, `affected_keys_ref` | Phân biệt lỗi cấp nhóm và dòng |
| **Xử lý** | `owner`, `remediation_state`, `incident_id` | Theo dõi công việc khắc phục |

Các trường phụ thuộc **scope**: một kết quả `PARTITION` có thể ghi count và sum, còn một kết quả `ROW` ghi field diffs. Không cần điền giả `source_value=0` khi phía nguồn **không có bản ghi**; số 0 có thể là giá trị tiền hợp lệ. Dùng `null`, cờ hiện diện và `reason_code` rõ ràng.

### 6.1. Ví dụ kết quả VALUE_MISMATCH

Ví dụ một giao dịch xuất hiện ở cả hai phía đã chốt nhưng số tiền VND khác nhau:

```json
{
  "result_id": "rec-20261210-a|payment-recon-v2|tenant-A|TX-18",
  "run_id": "rec-20261210-a",
  "rule_id": "DQ.PAYMENT.SRC_DWH_RECON",
  "rule_version": "2.1.0",
  "dimension": "CONSISTENCY",
  "source_dataset": "source_payments",
  "target_dataset": "warehouse_payments",
  "source_snapshot_id": "src-20261209-final-v1",
  "target_snapshot_id": "dwh-20261209-final-v1",
  "scope_type": "ROW",
  "scope_key": {
    "tenant_id": "tenant-A",
    "transaction_id": "TX-18"
  },
  "window_start": "2026-12-08T17:00:00Z",
  "window_end": "2026-12-09T17:00:00Z",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "VALUE_MISMATCH",
  "reason_code": "AMOUNT_DIFFERENCE",
  "field_differences": [
    {
      "field": "amount_vnd",
      "source_value": "250000",
      "target_value": "240000",
      "unit": "VND",
      "difference_target_minus_source": "-10000",
      "tolerance": "0"
    }
  ],
  "source_evidence_ref": "src-event-TX-18-final",
  "target_evidence_ref": "dwh-row-TX-18-v1",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "severity": "HIGH"
}
```

Trong ví dụ, `difference_target_minus_source = 240000 - 250000 = -10000` VND; quy ước **hướng tính chênh lệch** phải nhất quán toàn hệ thống. Không thể khẳng định bên nào sai chỉ từ việc hai giá trị khác nhau. Nếu nguồn là bản ghi nghiệp vụ đã được xác minh/duyệt, có thể ưu tiên điều tra bên đích; nhưng vẫn cần bằng chứng để sửa.

### 6.2. Bằng chứng của MISSING và UNEXPECTED

Khi một khóa thiếu ở đích, cần lưu:

- Khóa nguồn, source snapshot và **bằng chứng bản ghi nguồn tồn tại**.
- Target snapshot, manifest đã chốt, cutoff và điều kiện lọc đích.
- `source_row_ref` và một **query hoặc evidence_ref** tái hiện việc không tìm thấy khóa đích trong snapshot.
- Không bịa `target_value=0` hoặc giả lập bản ghi đích.

Đối với `UNEXPECTED_AT_TARGET`, phải xác minh **tập nguồn kỳ vọng đã hoàn tất**, không tự kết luận “dòng đích thừa” khi nguồn đang thiếu partition.

### 6.3. Lưu bằng chứng an toàn và hiệu quả

Không nhúng toàn bộ payload có thông tin cá nhân/nhạy cảm vào dashboard hoặc log:

- Lưu **khóa kỹ thuật**, field path, cờ khác nhau, số liệu tổng và các thuộc tính tối thiểu.
- Với địa chỉ, số điện thoại, định danh khách hàng hoặc chứng từ, lưu `evidence_ref` vào kho có phân quyền, mã hóa, kiểm soát truy cập và retention.
- Nếu dùng hash/hmac, xác định cách tạo, version khóa và nguy cơ suy đoán từ miền dữ liệu nhỏ; **hash không tự động ẩn danh**.
- Đối với hàng triệu sai lệch, lưu **tổng số, phạm vi và tham chiếu tới tập khóa đầy đủ**, chỉ đưa sample ra báo cáo với phương pháp lấy mẫu rõ ràng.
- Cân nhắc checksum của **artifact đã cố định** hoặc ID phiên bản để phát hiện evidence bị thay đổi; lưu nguồn gốc và vòng đời lưu giữ.

## 7. Chỉ số đối soát: xác định đúng tử số và mẫu số

Đặt:

- `S`: tập khóa logic duy nhất ở nguồn đã chốt.
- `T`: tập khóa logic duy nhất ở đích đã chốt.
- `M = S ∩ T`: tập khóa có mặt cả hai phía.
- `C ⊆ M`: tập khóa ghép **duy nhất ở hai phía**, có đủ thuộc tính/đơn vị và so được.
- `E ⊆ C`: tập khóa so được và mọi trường đạt.
- `D = C \ E`: tập khóa so được nhưng có mismatch.

Các chỉ số cần công bố rõ:

\[
\text{Key presence coverage}=\frac{|S\cap T|}{|S|},
\quad |S|>0.
\]

\[
\text{Comparison coverage}=\frac{|C|}{|S|},
\quad |S|>0.
\]

\[
\text{Match rate on comparable}=\frac{|E|}{|C|},
\quad |C|>0.
\]

\[
\text{Mismatch rate on comparable}=\frac{|D|}{|C|},
\quad |C|>0.
\]

Ngoài ra nên báo `missing_at_target_count=|S\setminus T|` và `unexpected_at_target_count=|T\setminus S|`, cùng số khóa trùng và tập chưa đánh giá được. Với `|S|=0` hoặc `|C|=0`, tỷ lệ tương ứng là **không xác định** chứ không tự đặt thành 100% hoàn hảo.

### 7.1. Ví dụ chỉ số không bị mẫu số đánh lừa

Nguồn có **1.000 khóa giao dịch duy nhất**. Đích có **996 khóa duy nhất**:

- **990** khóa xuất hiện ở cả hai phía.
- **10** khóa nguồn không có ở đích.
- **6** khóa chỉ có ở đích.
- Trong 990 khóa chung, **965** so tất cả trường đạt, **15** có giá trị lệch, **10** chưa thể so do thiếu thông tin hoặc không cùng đơn vị.

Khi đó:

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| Key presence coverage | `990 / 1000` | 99% |
| Comparison coverage | `(965+15)/1000` | 98% |
| Match rate trên tập so được | `965 / 980` | Khoảng 98,47% |
| Mismatch rate trên tập so được | `15 / 980` | Khoảng 1,53% |
| Thiếu ở đích | `1000 - 990` | 10 khóa |
| Không kỳ vọng ở đích | `996 - 990` | 6 khóa |

**Không** gọi `965 / 1000 = 96,5%` là “tỷ lệ accuracy của mọi giao dịch” nếu 20 khóa chưa có phép so đầy đủ và nguồn/đích chỉ là hai bản sao. **Không** nói đích chỉ thiếu 4 giao dịch từ chênh count `1000 - 996`, vì 6 khóa đích không thuộc tập nguồn có thể che những khóa nguồn thực sự bị mất.

### 7.2. Aggregate bằng nhau chưa chắc row-level khớp

Ví dụ:

```text
            TX-A     TX-B     Tổng
Nguồn:      100       200      300
Đích:       120       180      300
```

`SUM` bằng nhau nhưng **cả hai dòng** đều sai lệch so nguồn. Tương tự, `COUNT(*)` bằng nhau nhưng mất một khóa và thêm một khóa khác. Do đó, `COUNT/SUM` chủ yếu là tín hiệu nhanh hoặc rule tổng hợp riêng; nếu yêu cầu đảm bảo bản ghi thì phải so tập khóa và giá trị.

## 8. PostgreSQL: mô hình bảng và điều kiện tiền đề

Giả sử mỗi phía lưu **snapshot trạng thái hiện hành theo một transaction**, không phải event log:

```text
source_payments(
    source_row_id       BIGINT,
    snapshot_id         TEXT,
    business_date       DATE,
    tenant_id           TEXT,
    transaction_id      TEXT,
    amount_vnd          NUMERIC(18,0),
    currency            TEXT,
    payment_state       TEXT,
    available_at        TIMESTAMPTZ
)

warehouse_payments(
    target_row_id       BIGINT,
    snapshot_id         TEXT,
    business_date       DATE,
    tenant_id           TEXT,
    transaction_id      TEXT,
    amount_vnd          NUMERIC(18,0),
    currency            TEXT,
    payment_state       TEXT,
    available_at        TIMESTAMPTZ
)

reconciliation_manifest(
    side                TEXT,   -- SOURCE hoặc TARGET
    snapshot_id         TEXT,
    business_date       DATE,
    status              TEXT,   -- FINALIZED, OPEN ...
    published_at        TIMESTAMPTZ,
    expected_key_count  BIGINT
)
```

Giả định bài thực hành:

1. `business_date` đã được tính thống nhất từ lịch và timezone của nghiệp vụ.
2. Cả hai bảng đều dùng **VND nguyên**, `payment_state` đã được chuẩn hóa theo cùng `status_mapping_version`.
3. `snapshot_id` cố định và có thể đọc lại về sau; `available_at` cho biết dòng đã sẵn sàng trước cutoff.
4. `reconciliation_manifest` do một thành phần quản trị kỳ dữ liệu có trách nhiệm xuất bản; `FINALIZED` **không chỉ là việc bảng có một vài dòng**.
5. Muốn đánh giá **tập kỳ vọng**, manifest cần bảo đảm nguồn đã phát đủ các đối tượng thuộc kỳ; nếu nguồn không hoàn chỉnh, kết quả thiếu/thừa không thể xem là cuối cùng.

### 8.1. Kiểm tra readiness trước khi đối soát

```sql
WITH params AS (
    SELECT DATE '2026-12-09' AS business_date,
           TIMESTAMPTZ '2026-12-10 12:00:00+07' AS as_of
)
SELECT
    p.business_date,
    EXISTS (
        SELECT 1
        FROM reconciliation_manifest AS m
        WHERE m.side = 'SOURCE'
          AND m.snapshot_id = 'src-20261209-final-v1'
          AND m.business_date = p.business_date
          AND m.status = 'FINALIZED'
          AND m.published_at <= p.as_of
    ) AS source_ready,
    EXISTS (
        SELECT 1
        FROM reconciliation_manifest AS m
        WHERE m.side = 'TARGET'
          AND m.snapshot_id = 'dwh-20261209-final-v1'
          AND m.business_date = p.business_date
          AND m.status = 'FINALIZED'
          AND m.published_at <= p.as_of
    ) AS target_ready
FROM params AS p;
```

Nếu một cờ là `false`, đánh dấu lần đánh giá **`NOT_READY`**, lưu lý do và deadline/retry, **không** xuất bản 0 dòng `MISMATCH` thành “mọi thứ đạt”. Nếu manifest có nhiều bản `FINALIZED` chồng lấn hoặc bị sửa hồi tố, cần thêm ID/version manifest và quy tắc chọn theo as-of; `EXISTS` chỉ minh họa điều kiện sẵn sàng tối thiểu.

## 9. PostgreSQL: đối soát FULL OUTER JOIN mà không nhân chéo khóa trùng

**Bẫy quan trọng:** Nối trực tiếp hai bảng theo khóa khi nguồn có 2 dòng trùng và đích có 3 dòng trùng sẽ sinh **6 cặp**. Nếu đếm đó là sáu sai lệch, bạn đang đo tích Descartes do cardinality sai, không phải sáu giao dịch thật.

Nên **gom theo khóa và đếm ứng viên trước**, chỉ so giá trị khi mỗi bên có đúng một dòng.

```sql
-- Chỉ chạy khi cả source/target manifest đã FINALIZED và cùng scope.
WITH source_scoped AS (
    SELECT *
    FROM source_payments
    WHERE snapshot_id = 'src-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
target_scoped AS (
    SELECT *
    FROM warehouse_payments
    WHERE snapshot_id = 'dwh-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
source_grouped AS (
    SELECT
        tenant_id, transaction_id,
        COUNT(*) AS source_row_count,
        MIN(source_row_id) AS source_row_id,
        MIN(amount_vnd) AS source_amount_vnd,
        MIN(currency) AS source_currency,
        MIN(payment_state) AS source_state
    FROM source_scoped
    GROUP BY tenant_id, transaction_id
),
target_grouped AS (
    SELECT
        tenant_id, transaction_id,
        COUNT(*) AS target_row_count,
        MIN(target_row_id) AS target_row_id,
        MIN(amount_vnd) AS target_amount_vnd,
        MIN(currency) AS target_currency,
        MIN(payment_state) AS target_state
    FROM target_scoped
    GROUP BY tenant_id, transaction_id
),
reconciled AS (
    SELECT
        COALESCE(s.tenant_id, t.tenant_id) AS tenant_id,
        COALESCE(s.transaction_id, t.transaction_id)
            AS transaction_id,
        s.source_row_count,
        t.target_row_count,
        s.source_row_id,
        t.target_row_id,
        s.source_amount_vnd,
        t.target_amount_vnd,
        s.source_currency,
        t.target_currency,
        s.source_state,
        t.target_state,
        CASE
            WHEN COALESCE(s.tenant_id, t.tenant_id) IS NULL
              OR BTRIM(COALESCE(s.tenant_id, t.tenant_id)) = ''
              OR COALESCE(s.transaction_id, t.transaction_id) IS NULL
              OR BTRIM(
                    COALESCE(s.transaction_id, t.transaction_id)
                 ) = ''
                THEN 'INCOMPLETE_KEY'
            WHEN s.source_row_count > 1
             AND t.target_row_count > 1
                THEN 'AMBIGUOUS_BOTH'
            WHEN s.source_row_count > 1
                THEN 'AMBIGUOUS_SOURCE'
            WHEN t.target_row_count > 1
                THEN 'AMBIGUOUS_TARGET'
            WHEN s.source_row_count IS NULL
                THEN 'UNEXPECTED_AT_TARGET'
            WHEN t.target_row_count IS NULL
                THEN 'MISSING_AT_TARGET'
            WHEN s.source_amount_vnd IS NULL
              OR t.target_amount_vnd IS NULL
              OR s.source_currency IS NULL
              OR t.target_currency IS NULL
              OR s.source_state IS NULL
              OR t.target_state IS NULL
                THEN 'NOT_COMPARABLE'
            WHEN s.source_currency <> t.target_currency
                THEN 'VALUE_MISMATCH'
            WHEN s.source_currency <> 'VND'
                THEN 'NOT_COMPARABLE'
            WHEN s.source_amount_vnd <> t.target_amount_vnd
              OR s.source_state <> t.target_state
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS outcome
    FROM source_grouped AS s
    FULL OUTER JOIN target_grouped AS t
      ON s.tenant_id = t.tenant_id
     AND s.transaction_id = t.transaction_id
)
SELECT
    tenant_id,
    transaction_id,
    source_row_count,
    target_row_count,
    source_row_id,
    target_row_id,
    source_amount_vnd,
    target_amount_vnd,
    source_currency,
    target_currency,
    source_state,
    target_state,
    outcome,
    CASE
        WHEN outcome = 'VALUE_MISMATCH'
         AND source_currency = 'VND'
         AND target_currency = 'VND'
         AND source_amount_vnd IS NOT NULL
         AND target_amount_vnd IS NOT NULL
        THEN target_amount_vnd - source_amount_vnd
    END AS delta_target_minus_source_vnd
FROM reconciled
ORDER BY tenant_id NULLS FIRST, transaction_id NULLS FIRST;
```

**Giải thích:**

1. `source_grouped` và `target_grouped` bảo đảm **một hàng trên một nhóm khóa**. Giá trị `MIN` của trường nghiệp vụ chỉ được dùng để so khi `COUNT(*)=1`; với nhóm có nhiều dòng, outcome là `AMBIGUOUS` và không lấy `MIN` làm sự thật.
2. `FULL OUTER JOIN` giúp nhìn thấy cả khóa chỉ có bên nguồn và chỉ có bên đích. Nếu chỉ dùng `INNER JOIN`, những lỗi thiếu/thừa sẽ biến mất.
3. `INCOMPLETE_KEY` được xử lý riêng. Khi thiếu một thành phần khóa, SQL không ghép `NULL = NULL`; không tự coi hai hàng thiếu ID là cùng giao dịch. Có thể cần thêm kết quả cấp dòng từ nguồn để xác định từng bản ghi thiếu khóa.
4. Với tiền tệ khác nhau, trước hết ghi mismatch về currency hoặc `NOT_COMPARABLE` theo chính sách nghiệp vụ. Trong ví dụ này, hai bên khác currency là `VALUE_MISMATCH`; nếu hai bên cùng currency nhưng không phải VND thì rule tiền VND bị `NOT_COMPARABLE`. Không tự quy đổi VND/USD bằng tỷ giá ngày hiện tại.
5. Chỉ tính `delta_target_minus_source_vnd` khi cả hai là VND và có số tiền, không gán 0 cho một dòng bị thiếu.
6. Nếu hai bên đều có cùng null ở `payment_state`, đó **không phải bằng chứng MATCH**: outcome `NOT_COMPARABLE` cho phép rule completeness riêng xác định nguyên nhân.

**Giới hạn quan trọng:** `source_row_id`/`target_row_id` được lưu để truy xuất bằng chứng, không nhất thiết là khóa nghiệp vụ. Query giả định `tenant_id` và `transaction_id` là kiểu chuỗi, không chứa khác biệt chuẩn hóa không được duyệt. Nếu một bên có `' TX-1 '` còn bên kia `'TX-1'`, cần chính sách chuẩn hóa khóa và version rõ ràng; không tùy tiện trim hoặc cast thành số làm mất số 0 đầu.

### 9.1. Lưu field-level differences ở lớp kết quả

Với mỗi dòng `VALUE_MISMATCH`, thay vì ghi một chuỗi `"row differs"`, có thể tạo JSONB các trường khác nhau:

```sql
-- Giả định CTE reconciled của truy vấn phía trên tồn tại.
SELECT
    tenant_id, transaction_id, outcome,
    (
        CASE WHEN source_amount_vnd IS DISTINCT FROM target_amount_vnd
             THEN jsonb_build_object(
                 'amount_vnd', jsonb_build_object(
                     'source', source_amount_vnd,
                     'target', target_amount_vnd,
                     'delta_target_minus_source',
                       CASE WHEN source_amount_vnd IS NOT NULL
                              AND target_amount_vnd IS NOT NULL
                         THEN target_amount_vnd - source_amount_vnd
                       END
                 )
             )
             ELSE '{}'::jsonb END
    ) ||
    (
        CASE WHEN source_currency IS DISTINCT FROM target_currency
             THEN jsonb_build_object(
                 'currency', jsonb_build_object(
                     'source', source_currency, 'target', target_currency
                 )
             )
             ELSE '{}'::jsonb END
    ) ||
    (
        CASE WHEN source_state IS DISTINCT FROM target_state
             THEN jsonb_build_object(
                 'payment_state', jsonb_build_object(
                     'source', source_state, 'target', target_state
                 )
             )
             ELSE '{}'::jsonb END
    ) AS field_differences
FROM reconciled
WHERE outcome = 'VALUE_MISMATCH';
```

`IS DISTINCT FROM` trong PostgreSQL coi `NULL` là giá trị cần phân biệt rõ (`NULL` so với non-null trả `true`), thích hợp để trình bày **khác biệt biểu diễn**. Tuy nhiên **outcome classification** vẫn phải tôn trọng tính đầy đủ và khả năng so: **không dùng sự khác biệt null để tự kết luận một giao dịch sai về sự thật**, nếu nguồn đang chưa chốt hoặc trường chưa bắt buộc.

Trong vận hành, có thể lưu `field_differences` ở bảng kết quả, chỉ trả về những thuộc tính được phép công bố. Với dữ liệu nhạy cảm, thay giá trị bằng `source_evidence_ref`, `target_evidence_ref` và dấu hiệu `values_differ=true`.

### 9.2. SQL kiểm tra count và tổng tiền theo partition

```sql
WITH source_totals AS (
    SELECT
        business_date,
        COUNT(*) AS source_rows,
        COUNT(DISTINCT (tenant_id, transaction_id))
            AS source_distinct_keys,
        SUM(amount_vnd) AS source_sum_vnd
    FROM source_payments
    WHERE snapshot_id = 'src-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND currency = 'VND'
    GROUP BY business_date
),
target_totals AS (
    SELECT
        business_date,
        COUNT(*) AS target_rows,
        COUNT(DISTINCT (tenant_id, transaction_id))
            AS target_distinct_keys,
        SUM(amount_vnd) AS target_sum_vnd
    FROM warehouse_payments
    WHERE snapshot_id = 'dwh-20261209-final-v1'
      AND business_date = DATE '2026-12-09'
      AND currency = 'VND'
    GROUP BY business_date
)
SELECT
    COALESCE(s.business_date, t.business_date) AS business_date,
    s.source_rows, t.target_rows,
    s.source_distinct_keys, t.target_distinct_keys,
    s.source_sum_vnd, t.target_sum_vnd,
    t.target_sum_vnd - s.source_sum_vnd AS delta_sum_vnd
FROM source_totals AS s
FULL OUTER JOIN target_totals AS t
  USING (business_date);
```

Đây là **rule tổng hợp riêng** cho dữ liệu `currency='VND'`. Các dòng có `currency=NULL` hoặc không phải VND cần rule/report riêng; `SUM` bỏ qua `NULL` của amount, vì vậy **tổng bằng nhau không chứng minh cả hai bên có đủ số tiền**. `COUNT(DISTINCT (tenant_id,transaction_id))` đo số bộ khóa phân biệt trong phạm vi query, nhưng các bản ghi có khóa thiếu cần được đếm bằng rule completeness riêng. Không kết luận cả partition đạt chỉ từ count/tổng bằng nhau.

Khi nguồn hoặc đích **không có dòng** cho kỳ, CTE tổng hợp bên đó không có hàng, kết quả `NULL` chứ không phải zero; cần tra **manifest kỳ vọng** để phân biệt partition rỗng hợp lệ và partition chưa đến.

## 10. Java 17: đối soát tập khóa và các trường có kiểu

Đoạn Java sau nhận **hai tập bản ghi của hai snapshot đã chốt**, gom theo `(tenantId,transactionId)`, xác định missing/unexpected, khóa trùng và mismatch. Không sử dụng giá trị của bản ghi trùng để làm bằng chứng so sánh.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class PaymentReconciliation {
    enum Outcome {
        MATCH, VALUE_MISMATCH, MISSING_AT_TARGET,
        UNEXPECTED_AT_TARGET, AMBIGUOUS_SOURCE,
        AMBIGUOUS_TARGET, AMBIGUOUS_BOTH,
        INCOMPLETE_KEY, NOT_COMPARABLE, NOT_READY
    }

    record Key(String tenantId, String transactionId) {}

    record Payment(
        String rowRef,
        String tenantId,
        String transactionId,
        String currency,
        BigDecimal amountVnd,
        String state
    ) {
        Key key() { return new Key(tenantId, transactionId); }
    }

    record Result(
        Key key, Outcome outcome, int sourceRows, int targetRows,
        BigDecimal differenceTargetMinusSource,
        List<String> differingFields
    ) {}

    static Map<Key, List<Payment>> group(List<Payment> rows) {
        Map<Key, List<Payment>> groups = new HashMap<>();
        for (Payment row : rows) {
            groups.computeIfAbsent(
                row.key(), unused -> new ArrayList<>()
            ).add(row);
        }
        return groups;
    }

    static boolean missing(String text) {
        return text == null || text.isBlank();
    }

    static List<Result> compare(
        List<Payment> source, List<Payment> target,
        boolean sourceFinalized, boolean targetFinalized
    ) {
        Objects.requireNonNull(source);
        Objects.requireNonNull(target);

        // Trong ứng dụng, lưu NOT_READY ở cấp run/partition.
        if (!sourceFinalized || !targetFinalized) {
            return List.of(new Result(
                null, Outcome.NOT_READY, 0, 0, null, List.of()
            ));
        }

        Map<Key, List<Payment>> src = group(source);
        Map<Key, List<Payment>> dst = group(target);
        Set<Key> keys = new HashSet<>(src.keySet());
        keys.addAll(dst.keySet());

        List<Result> results = new ArrayList<>();
        for (Key key : keys) {
            List<Payment> sRows = src.getOrDefault(key, List.of());
            List<Payment> tRows = dst.getOrDefault(key, List.of());
            int sc = sRows.size(), tc = tRows.size();
            Outcome outcome;
            BigDecimal difference = null;
            List<String> differing = new ArrayList<>();

            if (missing(key.tenantId())
                    || missing(key.transactionId())) {
                outcome = Outcome.INCOMPLETE_KEY;
            } else if (sc > 1 && tc > 1) {
                outcome = Outcome.AMBIGUOUS_BOTH;
            } else if (sc > 1) {
                outcome = Outcome.AMBIGUOUS_SOURCE;
            } else if (tc > 1) {
                outcome = Outcome.AMBIGUOUS_TARGET;
            } else if (sc == 0) {
                outcome = Outcome.UNEXPECTED_AT_TARGET;
            } else if (tc == 0) {
                outcome = Outcome.MISSING_AT_TARGET;
            } else {
                Payment a = sRows.get(0);
                Payment b = tRows.get(0);
                if (missing(a.currency()) || missing(b.currency())
                        || missing(a.state()) || missing(b.state())
                        || a.amountVnd() == null
                        || b.amountVnd() == null) {
                    outcome = Outcome.NOT_COMPARABLE;
                } else {
                    if (!a.currency().equals(b.currency())) {
                        differing.add("currency");
                    }
                    if (!a.state().equals(b.state())) {
                        differing.add("payment_state");
                    }
                    if ("VND".equals(a.currency())
                            && "VND".equals(b.currency())) {
                        difference =
                            b.amountVnd().subtract(a.amountVnd());
                        if (difference.compareTo(BigDecimal.ZERO) != 0) {
                            differing.add("amount_vnd");
                        }
                    } else if (a.currency().equals(b.currency())) {
                        // Ví dụ chỉ hỗ trợ contract VND.
                        outcome = Outcome.NOT_COMPARABLE;
                        results.add(new Result(
                            key, outcome, sc, tc, null, List.of()
                        ));
                        continue;
                    }
                    outcome = differing.isEmpty()
                        ? Outcome.MATCH : Outcome.VALUE_MISMATCH;
                }
            }
            results.add(new Result(
                key, outcome, sc, tc, difference,
                List.copyOf(differing)
            ));
        }
        return results;
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            new Payment("src-1", "tenant-A", "TX-1",
                "VND", new BigDecimal("250000"), "SETTLED"),
            new Payment("src-2", "tenant-A", "TX-2",
                "VND", new BigDecimal("100000"), "SETTLED")
        );
        List<Payment> target = List.of(
            new Payment("dwh-1", "tenant-A", "TX-1",
                "VND", new BigDecimal("240000"), "SETTLED"),
            new Payment("dwh-3", "tenant-A", "TX-3",
                "VND", new BigDecimal("50000"), "SETTLED")
        );
        for (Result result : compare(source, target, true, true)) {
            System.out.println(
                result.key() + " -> " + result.outcome()
                    + " fields=" + result.differingFields()
            );
        }
        // TX-1: VALUE_MISMATCH amount_vnd
        // TX-2: MISSING_AT_TARGET
        // TX-3: UNEXPECTED_AT_TARGET
    }
}
```

**Lưu ý triển khai:**

- `BigDecimal` và `compareTo` giúp so giá trị số thập phân chính xác theo phép đo; dùng `double` cho giao dịch có thể tạo sai số không mong muốn.
- `HashMap`/`HashSet` không bảo đảm thứ tự duyệt; kết quả ví dụ không phụ thuộc thứ tự. Khi cần kết quả deterministic, sắp theo khóa chuẩn hóa trước khi ghi evidence hoặc tính hash.
- Kết quả `NOT_READY` được trả ở **scope run/partition**, không phải tự tạo một kết quả lỗi cho mọi dòng nguồn.
- Code minh họa lưu `differingFields` chứ không log payload giao dịch nhạy cảm. Trong vận hành, thêm `rule_version`, snapshot, cutoff, tham chiếu chứng cứ và `result_id` ở tầng ghi kết quả.
- Không quét toàn bộ dữ liệu lớn vào bộ nhớ một process như ví dụ; ở quy mô lớn dùng SQL/Spark có partition, sort-merge join, kiểm soát spill và checkpoint. Nếu dùng streaming, phải có chính sách watermark và trạng thái chốt.

### 10.1. Sự đồng nhất SQL–Java phải được kiểm thử

Chênh lệch giữa hai engine có thể đến từ:

1. `SQL BTRIM` và `Java String.isBlank()` không hoàn toàn cùng miền whitespace Unicode.
2. Java so `BigDecimal` bằng `equals` khác `compareTo` về scale, trong khi PostgreSQL `NUMERIC` so giá trị số.
3. SQL collation/case sensitivity và Java `String.equals` có quy tắc khác.
4. Timestamp cùng instant nhưng được serialize bằng offset/format khác.
5. Rule mapping trạng thái và nguồn reference version không đồng bộ.

Các test biên cần bao gồm `NULL`, khóa trống, khóa có số 0 đầu, duplicate 2×3, currency khác, amount bằng 0, số âm hợp lệ theo loại giao dịch, out-of-order event và snapshot đến muộn. Không lấy việc hai engine cùng trả `MATCH` làm chứng cứ accuracy nếu cả hai đọc cùng dữ liệu đầu vào sai.

## 11. Lưu kết quả đối soát vào kho evidence có kiểm soát

Một thiết kế tách bảng **run summary**, **rule results** và **evidence detail**:

```text
dq_reconciliation_runs(
    run_id,
    rule_id,
    rule_version,
    source_snapshot_id,
    target_snapshot_id,
    window_start,
    window_end,
    as_of,
    source_manifest_id,
    target_manifest_id,
    run_status,
    started_at,
    finished_at
)

dq_reconciliation_results(
    result_id,
    run_id,
    scope_type,
    scope_key,
    outcome,
    reason_code,
    severity,
    source_row_count,
    target_row_count,
    evidence_ref,
    evaluated_at
)

dq_reconciliation_evidence(
    evidence_ref,
    field_differences,
    source_row_refs,
    target_row_refs,
    normalization_version,
    comparison_policy,
    storage_version
)
```

**Ràng buộc duy nhất:** Một outcome có hiệu lực cho mỗi `(run_id, rule_id, scope_type, canonical_scope_key)`, hoặc `result_id` được tạo từ các thành phần đó theo encoding ổn định. Nếu cùng một khóa được lưu nhiều lần do job retry, dashboard sẽ phóng đại số lỗi. Dùng khóa idempotent với `UPSERT/MERGE` hoặc log bất biến có cơ chế chọn revision có hiệu lực.

**Không viết đè bằng chứng cũ khi dữ liệu được sửa.** Sau backfill, ghi `run_id` hoặc revision mới, liên kết hồ sơ sự cố cũ và mới. Nếu phải làm lại cùng run do lỗi thực thi, version hóa attempt và xác định một attempt hoàn chỉnh có hiệu lực; không cộng mọi attempt vào chỉ số.

**Kiểm soát tính bất biến:** Run `FINALIZED` nên trỏ tới snapshot/manifest/evidence không bị sửa âm thầm. Nếu evidence store có retention, cần đủ metadata để tái hiện hoặc giải thích khi bằng chứng chi tiết hết hạn; cân bằng yêu cầu audit và chính sách xóa dữ liệu.

## 12. Xử lý chênh lệch và giám sát pipeline

```mermaid
flowchart TD
    A["Nguồn / đích + manifest kỳ"] --> B["Readiness + cutoff + rule version"]
    B -->|Chưa chốt| C["NOT_READY: chờ, retry và theo dõi SLA"]
    B -->|Đã chốt| D["Profiling grain, khóa, COUNT/SUM"]
    D --> E["Key-set reconciliation"]
    E --> F["Field comparison trên các khóa duy nhất"]
    F --> G["Ghi evidence, outcome, metrics"]
    G --> H{"Mức rủi ro và outcome"}
    H -->|MISMATCH nghiêm trọng| I["Quarantine tác vụ phụ thuộc / điều tra"]
    H -->|MISSING / UNEXPECTED| J["Kiểm tra ingest, mapping, source readiness"]
    H -->|AMBIGUOUS| K["Sửa uniqueness / grain / version"]
    H -->|MATCH| L["Cho downstream tiếp tục theo chính sách"]
    I --> M["Xác minh, sửa tại nguồn phù hợp, backfill"]
    J --> M
    K --> M
    M --> N["Re-evaluate snapshot/run mới"]
    G --> O["Monitoring + SLO + audit report"]
```

### 12.1. Không tự chọn bên nào là “đúng”

Một mismatch có thể do:

- Nguồn cập nhật nhưng CDC bị kẹt, đích chưa nhận phiên bản mới.
- Phép biến đổi ETL nhân hoặc loại bỏ bản ghi.
- Mô hình nguồn và đích khác định nghĩa gross/net hoặc status.
- Khóa ghép thiếu tenant/partition khiến nối nhầm giao dịch.
- Giá trị nguồn sai và đích đang giữ bằng chứng cũ đúng.
- Một bên đã chốt kỳ, bên kia vẫn có dữ liệu provisional.

Do đó **không tự chạy `UPDATE target SET amount = source.amount`** chỉ để xóa cảnh báo. Phải xác định bên có thẩm quyền cho **thuộc tính và thời điểm**, điều tra nguyên nhân, phê duyệt sửa rồi lưu evidence sửa đổi.

### 12.2. Chọn phạm vi cách ly phù hợp

Một giao dịch có `VALUE_MISMATCH` về tiền quyết toán có thể cần cách ly khỏi **báo cáo tài chính**, nhưng vẫn cần tồn tại trong bảng giao dịch để phục vụ điều tra. Một dòng `MISSING_AT_TARGET` có thể kích hoạt replay/backfill có kiểm soát. Nếu `AMBIGUOUS_TARGET`, cần sửa quy tắc idempotency hoặc khóa target trước khi nạp lại; replay mù quáng có thể làm tình trạng trùng nặng hơn.

Không xóa bản ghi lỗi khỏi tập đo để làm đẹp tỷ lệ. Sau quarantine, dashboard nên vẫn có **đối soát trên toàn bộ tập nguồn kỳ vọng** và báo riêng **tập đủ điều kiện phục vụ downstream**.

### 12.3. Tín hiệu và cảnh báo

| Chỉ số | Câu hỏi | Lưu ý |
| --- | --- | --- |
| `source_expected_keys` | Kỳ này nguồn dự kiến bao nhiêu khóa? | Cần manifest đáng tin |
| `target_observed_keys` | Đích có bao nhiêu khóa logic? | Không nhầm với số dòng vật lý |
| `missing_at_target_count` | Có bao nhiêu khóa nguồn chưa tới đích sau cutoff? | Chỉ kết luận khi hai bên đã chốt |
| `unexpected_at_target_count` | Đích có bao nhiêu khóa không thuộc nguồn đã chốt? | Cần điều tra nguồn đã đầy đủ chưa |
| `ambiguous_key_groups` | Bao nhiêu khóa trùng hoặc tham chiếu mơ hồ? | Tách số nhóm và số dòng dư |
| `comparison_coverage` | Tỷ lệ khóa nguồn thực sự so được giá trị? | Công bố cùng mẫu số |
| `mismatch_rate` | Tỷ lệ không khớp trong tập so được? | Không gộp `NOT_READY` |
| `sum_abs_amount_difference` | Tổng trị tuyệt đối khoản lệch cấp giao dịch? | Không triệt tiêu chênh âm/dương; chỉ cộng trên comparable |
| `ready_lag` | Nguồn/đích công bố trạng thái chốt trễ bao lâu? | Tín hiệu timeliness của pipeline |
| `quarantine_backlog` | Bao nhiêu trường hợp còn tồn, tuổi tồn bao lâu? | Không đếm lặp cùng incident qua nhiều run |
| `reconciliation_revision_count` | Bao nhiêu kỳ phải đánh giá lại? | Theo dõi late data, đổi rule và hồi tố |

Một alert có ích cần kèm `rule_id`, version, nguồn/đích, kỳ, cutoff, count, mẫu số, mức chênh, manifest, owner và liên kết evidence có phân quyền. Ngưỡng ví dụ `0,1%` hoặc `1%` **không phải chuẩn mặc định**; với giao dịch tiền có thể cần chặn chỉ một sai lệch trọng yếu. Với log telemetry chấp nhận mất gói, ngưỡng và phản ứng có thể khác.

### 12.4. Chống cảnh báo giả khi nguồn chưa chốt

Phân biệt `NO_DATA`, `NOT_READY` và `MATCH`:

- `NO_DATA`: manifest đã chốt xác nhận kỳ có 0 đối tượng kỳ vọng, không phải truy vấn không trả hàng do kết nối lỗi.
- `NOT_READY`: ít nhất một bên chưa có chứng cứ kỳ đã hoàn tất.
- `MATCH`: hai bên có đối tượng đủ điều kiện so và đạt theo rule; hoặc với một số rule tổng hợp có thể có kết luận **EMPTY_BOTH_EXPECTED** riêng nếu cả hai kỳ rỗng được phép.

Không coi **không có bản ghi lỗi** là **đã đối soát thành công** nếu run bị timeout, không ghi results hoặc có 0 đối tượng so được. Theo dõi cả `run_status` và `comparison_coverage`.

## 13. Các bẫy thiết kế thường gặp

| Bẫy | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ so `COUNT(*)` | Thiếu/thừa cùng số lượng che nhau | So cả key-set và field |
| So tổng tiền rồi kết luận mọi dòng khớp | Lệch +100 và -100 triệt tiêu | Đo field-level diff và tổng trị tuyệt đối |
| `INNER JOIN` rồi chỉ tính mismatch | Mất hết khóa thiếu/thừa | `FULL OUTER JOIN` hoặc anti-join hai chiều |
| Nối trực tiếp khóa trùng | 2×3 thành 6 cặp và đếm sai | Group/count ứng viên trước khi ghép |
| Khóa không có tenant/source | Ghép nhầm thực thể khác | Chốt grain và khóa hợp thành đúng nghiệp vụ |
| Mọi `NULL` đổi thành `0` | Tạo MATCH giả cho trường chưa có dữ liệu | Dùng outcome `NOT_COMPARABLE`/completeness |
| Đích chưa chốt nhưng báo thiếu | Tạo cảnh báo giả khi ingest chậm hợp lệ | Manifest/watermark/cutoff và grace |
| Nguồn chưa chốt mà báo đích thừa | Tưởng bản ghi hợp lệ là dư | Xác minh nguồn kỳ vọng hoàn tất |
| Dùng giờ ingest để lọc một bên, event time bên kia | So hai tập không cùng kỳ | Đồng nhất business window và as-of |
| Dùng `SUM` với amount NULL mà bỏ qua | Tổng có thể đẹp dù thiếu tiền | Theo dõi `null_amount_count` riêng |
| Ghép trạng thái khác định nghĩa | Tạo mismatch không có ý nghĩa | Mapping có owner/version và thời điểm hiệu lực |
| So tiền khác currency/đơn vị | Sai độ lớn, tạo chênh lệch giả | Đúng unit, currency, conversion policy |
| Hash không canonical | Hai payload giống nghĩa nhưng khác thứ tự → hash khác | Canonical encoding + schema version |
| Hash như dữ liệu đã ẩn danh | Rò rỉ từ miền giá trị dễ đoán | Chính sách bảo mật, HMAC và quyền truy cập |
| Retry lưu kết quả trùng | Dashboard đếm lỗi phình to | Idempotent result key / active revision |
| Sửa đích theo nguồn mà không điều tra | Có thể làm dữ liệu đúng thành sai | Phê duyệt nguồn có thẩm quyền và audit |
| Khi fix thì xóa kết quả cũ | Mất bằng chứng lịch sử và SLA | Run/revision bất biến |
| Quarantine rồi loại khỏi mẫu số | Tỷ lệ chất lượng giả tăng | Báo nguyên tập đầu vào và backlog |

## 14. Bài tập tình huống tổng hợp

Bạn được giao đối soát các giao dịch thanh toán giữa **Payment Service** và kho dữ liệu. Chính sách giả định:

- Grain là **một giao dịch đã chốt** trên cặp khóa `(tenant_id, transaction_id)`.
- Hai phía có manifest `FINALIZED` cho `business_date=2026-12-09`, cùng cutoff và mapping trạng thái đã được phê duyệt.
- Số tiền là `NUMERIC` VND nguyên và phải khớp tuyệt đối, không có tolerance.
- Bảng kết quả được lưu theo `run_id`, `rule_id`, `scope_key`, không ghi đè lịch sử.

Nguồn có **1.000 khóa duy nhất**, đích có **996 khóa duy nhất**. Có **990 khóa chung**, trong đó 965 `MATCH`, 15 `VALUE_MISMATCH`, 10 `NOT_COMPARABLE` do nguồn hoặc đích thiếu số tiền. Có 10 khóa `MISSING_AT_TARGET` và 6 khóa `UNEXPECTED_AT_TARGET`.

**Câu hỏi:**

1. Vì sao chênh lệch `COUNT` là 4 nhưng số khóa `MISSING_AT_TARGET + UNEXPECTED_AT_TARGET` bằng 16? Hãy vẽ một sơ đồ tập hợp.
2. Tính `key presence coverage`, `comparison coverage`, `match rate` và `mismatch rate`. Nêu rõ mẫu số mỗi chỉ số.
3. Nếu tổng tiền của hai partition bằng nhau, có thể kết luận 15 mismatch tiền đã được sửa không? Hãy tạo ví dụ hai khoản lệch trái dấu bù nhau.
4. Một khóa `TX-20` xuất hiện hai lần bên nguồn và ba lần bên đích. Nếu `INNER JOIN` trực tiếp sẽ tạo bao nhiêu hàng? Outcome phải là gì và cần lưu số liệu bằng chứng nào?
5. `TX-21` chỉ có ở nguồn; manifest đích đang `OPEN`, chưa quá SLA. Có được ghi `MISSING_AT_TARGET` không? Khi nào mới đủ căn cứ?
6. Một bản ghi nguồn có `amount_vnd=NULL`, đích bằng 0. Bạn có thể coi difference bằng 0 hoặc `VALUE_MISMATCH` ngay không? Cần phân loại theo điều kiện áp dụng và completeness ra sao?
7. Thiết kế một JSON evidence cho `TX-18`: nguồn 250.000 VND, đích 240.000 VND, hai snapshot đã chốt. Hãy ghi rõ `difference_target_minus_source`, rule, version, scope, as-of, owner và evidence refs.
8. Nếu một giao dịch đã được backfill sau báo cáo ngày 10/12, có nên xóa kết quả `MISSING_AT_TARGET` của run cũ? Đề xuất cơ chế re-evaluate và báo cáo revision.
9. Giả sử dữ liệu có số thẻ/địa chỉ khách, những field nào có thể lưu trực tiếp trong kết quả và những thông tin nào phải đặt sau `evidence_ref` có phân quyền?
10. Viết thêm một quy tắc đối soát **status mapping** khi nguồn dùng `CAPTURED`, đích dùng `PAID` và chỉ được xem tương đương nếu cùng định nghĩa theo phiên bản mapping được duyệt.

### Đáp án tự kiểm

- `|S∩T|=990`; `|S\setminus T|=10`; `|T\setminus S|=6`. Chênh ròng là `1000-996=4` vì hai loại thiếu/thừa bù một phần.
- `key presence coverage=990/1000=99%`.
- `comparison coverage=(965+15)/1000=980/1000=98%`.
- `match rate=965/980≈98,47%` và `mismatch rate=15/980≈1,53%`.
- Khóa trùng 2×3 tạo **6 cặp JOIN**, không phải sáu giao dịch. Outcome nhóm nên là `AMBIGUOUS_BOTH`; ghi `source_row_count=2`, `target_row_count=3` và ID dòng/evidence refs có giới hạn quyền.
- Khi đích chưa chốt, là `NOT_READY`; cần manifest/cutoff hợp lệ để kết luận thực sự thiếu. `NULL` khác 0 nhưng có thể chưa đủ điều kiện để tính sai lệch tiền; phân loại `NOT_COMPARABLE` và kiểm tra đầy đủ riêng.
- Sau backfill, tạo **run mới** có snapshot/version mới, giữ nguyên kết quả cũ và liên kết hai lần đánh giá.

## Checklist trước khi đưa quy tắc đối soát vào vận hành

- [ ] Xác định nguồn–đích, thuộc tính, mức thẩm quyền và giả định về sự thật bên ngoài.
- [ ] Chốt grain, khóa hợp thành, cardinality và điều kiện áp dụng theo nghiệp vụ.
- [ ] Có cửa sổ business/event time `[start,end)`, cutoff, timezone và snapshot phù hợp.
- [ ] Xác minh manifest/readiness và grace period; không so kỳ chưa chốt như kết quả cuối.
- [ ] Chuẩn hóa trường/đơn vị/state mapping theo version, không tự ép giá trị cho giống.
- [ ] Đo count, aggregate, key-set và field-level theo nhu cầu; không coi count/sum khớp là đủ.
- [ ] Phát hiện khóa trùng trước khi JOIN và ghi số nhóm/số dòng dư.
- [ ] Phân biệt `MATCH`, `VALUE_MISMATCH`, `MISSING_AT_TARGET`, `UNEXPECTED_AT_TARGET`, `AMBIGUOUS`, `NOT_COMPARABLE`, `NOT_READY` và `ERROR`.
- [ ] Lưu rule ID/version, scope key, snapshot/manifest, as-of, outcome, reason và bằng chứng khác biệt.
- [ ] Không biến bản ghi thiếu ở một phía thành giá trị 0, không tự xác định bên đúng khi chỉ thấy mismatch.
- [ ] Công bố target/source count, comparison coverage, match/mismatch rate và unverified count cùng mẫu số.
- [ ] Chống đếm trùng khi retry; phân biệt số rule results, số khóa lỗi và số incidents duy nhất.
- [ ] Kiểm soát dữ liệu nhạy cảm, quyền truy cập, retention và vòng đời evidence.
- [ ] Có owner, severity, SLA, quarantine/backfill và cơ chế re-evaluate lưu lịch sử.
- [ ] Kiểm thử SQL/Java bằng null, khóa trùng, sai đơn vị, cửa sổ biên, late data và thay version.

## Ghi nhớ

**Quy tắc đối soát tốt** không dừng ở việc chứng minh hai bảng có cùng số dòng hoặc cùng tổng tiền. Nó phải xác định **tập đối tượng kỳ vọng, khóa và grain, thời điểm chốt, nguồn đối chiếu, quy tắc so sánh và trạng thái thiếu bằng chứng**, sau đó phân biệt **khóa thiếu/thừa, khóa mơ hồ và giá trị khác nhau**. **Bằng chứng chênh lệch** cần có rule/version, khóa, snapshot, manifest, thời gian, field diffs và nguồn truy vết, đồng thời bảo vệ dữ liệu nhạy cảm. Trong **DATA_QUALITY**, SQL và Java giúp tự động hóa đối soát; việc báo cáo **độ bao phủ, mẫu số và lịch sử khắc phục** mới khiến kết quả nhất quán hữu ích cho vận hành, kiểm toán và quyết định nghiệp vụ.
