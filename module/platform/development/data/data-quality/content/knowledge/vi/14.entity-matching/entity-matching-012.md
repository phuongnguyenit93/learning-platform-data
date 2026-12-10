# Lưu lịch sử hợp nhất và hỗ trợ tách lại khi phát hiện sai

> **Chương:** Đối sánh thực thể  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế một hệ thống đối sánh có thể **hợp nhất (*merge*) và tách lại (*split/unmerge*) an toàn**, không làm mất bản ghi gốc, giữ bằng chứng và quyết định theo phiên bản, hỗ trợ truy vấn lịch sử, kiểm soát cập nhật đồng thời, phục hồi ảnh hưởng xuống hệ thống phụ thuộc và đo chất lượng bằng PostgreSQL/Java.

## 1. Tình huống: hợp nhất nhầm hai nhà cung cấp

Một hệ thống quản lý dữ liệu chủ (*Master Data Management, MDM*) tiếp nhận bản ghi từ các nguồn:

| Hệ nguồn | Mã bản ghi nguồn | Tên | Mã đăng ký đã xác minh | Kết luận ban đầu |
| --- | --- | --- | --- | --- |
| Mua hàng | `P101` | Công ty Minh An | `REG-001` | Hồ sơ pháp nhân A. |
| Kế toán | `F909` | Cong ty Minh An | `REG-001` | Có thể là A, khác cách viết. |
| Kho | `W550` | Minh An Logistics | Chưa có | Ứng viên cần xác minh. |
| Kế toán | `F910` | Công ty Minh An Logistics | `REG-888` | Pháp nhân B, tên tương tự A. |

Ban đầu, sau khi xác minh, `P101` và `F909` được liên kết với **entity chuẩn `E-A`**. `F910` thuộc **`E-B`**. Do bộ đối sánh quá tin vào điểm tên, một lần chạy sau đó **gộp `E-B` vào `E-A`**, khiến tất cả bản ghi của B trông như thuộc A.

Sự cố không chỉ là tên hiển thị sai:

- Báo cáo chi tiêu theo nhà cung cấp có thể cộng nhầm số tiền A và B.
- Giao diện tìm kiếm có thể hiển thị tài khoản/địa chỉ của B dưới A.
- Một bảng quan hệ `supplier_id -> canonical_entity_id` có thể đã được cập nhật.
- Hệ thống phụ thuộc có thể cache alias `E-B -> E-A` và tiếp tục trả kết quả cũ sau khi sửa.
- Có thể đã phát sinh quyết định duyệt, đối soát hoặc xuất bản dựa trên dữ liệu gộp sai.

Người phụ trách sau đó tìm thấy chứng cứ `REG-001` và `REG-888` là **hai pháp nhân khác nhau** trong cùng phạm vi đăng ký. Cần **tách B khỏi A**, nhưng không được xóa sự kiện gộp cũ khỏi lịch sử như thể nó chưa từng xảy ra.

**Bài toán trung tâm:** hệ thống phải trả lời được **ai đã gộp, vì sao, phiên bản nào, bản ghi nào bị ảnh hưởng, tại thời điểm nào, ai phát hiện sai và đã tách/sửa tác động ra sao**.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Bản ghi nguồn (*source record*)** | Dữ liệu ban đầu từ từng hệ thống, có khóa ổn định và provenance. | `(tenant=T1,source=FINANCE,id=F910)`. |
| **Thực thể chuẩn (*canonical/golden entity*)** | Danh tính nội bộ được xây từ các nguồn, theo grain nghiệp vụ. | `E-A` là pháp nhân A. |
| **Liên kết danh tính (*identity link*)** | Ánh xạ một bản ghi nguồn đến thực thể chuẩn. | `F910 -> E-B`. |
| **Ứng viên match (*candidate*)** | Hai bản ghi có tín hiệu gần giống, chưa xác nhận cùng thực thể. | Tên “Minh An” gần giống. |
| **Quyết định xác minh (*verified decision*)** | Kết luận có bằng chứng, owner, thời gian và phiên bản. | Cùng `REG-001` sau kiểm scope. |
| **Merge** | Thay đổi nhóm/liên kết để hai entity/nhóm thành một theo hợp đồng. | `E-B` được đưa vào `E-A`. |
| **Split/unmerge** | Tạo một hoặc nhiều nhóm thực thể đúng hơn từ nhóm đã gộp. | Khôi phục các record của B về `E-B`. |
| **Undo/correction** | Ghi quyết định **bù trừ** cho một quyết định sai trước đó. | `SPLIT` tham chiếu decision `MERGE` cũ. |
| **Golden attributes** | Thuộc tính đại diện được chọn từ các nguồn có provenance. | Tên pháp lý từ registry, địa chỉ từ nguồn được duyệt. |
| **Lineage** | Quan hệ từ raw record, quyết định, phiên bản đến output/downstream. | Báo cáo phiên bản X đã dùng mapping v12. |

Không đồng nhất **gộp danh tính** với **hợp nhất/ghi đè bản ghi nguồn**. Hai pháp nhân có cùng tên, hai chi nhánh cùng pháp nhân, hoặc hai tài khoản của cùng nhà cung cấp có thể đòi hai cách biểu diễn khác nhau.

### 2.1. Phải xác định đúng grain

Một entity chuẩn có thể biểu diễn:

- **Pháp nhân:** cùng mã đăng ký trong cùng hệ đăng ký và khoảng hiệu lực.
- **Chi nhánh/cơ sở:** một pháp nhân có thể có nhiều cơ sở, không được gộp chỉ bằng mã pháp nhân.
- **Tài khoản nhà cung cấp:** một pháp nhân có thể có nhiều tài khoản thanh toán/hợp đồng hợp lệ.
- **Người/khách hàng:** định nghĩa định danh và quyền riêng tư cần được quản trị nghiêm ngặt.
- **Sản phẩm/SKU:** hai biến thể khác dung lượng hoặc đơn vị không phải một SKU dù tên gần giống.

Một lệnh `MERGE` chỉ hợp lệ sau khi khẳng định **hai nhóm mô tả cùng loại thực thể theo cùng định nghĩa**. Nếu hợp đồng đòi mỗi pháp nhân có một record active, gộp có thể sửa duplicate; nếu bảng lưu tài khoản, nhiều account của cùng pháp nhân có thể là hợp lệ và không cần gộp.

### 2.2. Split không phải luôn là đảo đúng thao tác trước

Có hai tình huống:

1. **Undo một merge cụ thể:** khôi phục nhóm thành các phần trước khi gộp, nếu không có thay đổi trung gian hoặc thay đổi đã được phân tích đầy đủ.
2. **Split theo chứng cứ mới:** một nhóm ban đầu đã sai từ nhiều quyết định trước; cần chuyển **một tập con** thành entity mới hoặc entity đã tồn tại, không chỉ quay về trạng thái ngay trước merge gần nhất.

Nếu sau merge B vào A, hệ thống còn thêm bản ghi `W551` từ nguồn kho vào nhóm, thao tác “đảo MERGE” đơn giản có thể **không biết W551 thuộc A hay B**. Khi đó phải có bước xem xét thành viên và bằng chứng hiện tại.

## 3. Nguyên tắc thiết kế: không làm mất gốc, lưu quyết định bất biến

Một kiến trúc hỗ trợ sửa sai cần giữ ba lớp rõ ràng:

1. **Raw/source records:** giữ dữ liệu nguồn, source key, thời điểm và provenance. Nếu nguồn sửa dữ liệu, lưu phiên bản hoặc lịch sử thay đổi.
2. **Decision ledger:** nhật ký **append-only** các quyết định `LINK`, `MERGE`, `SPLIT`, `REASSIGN`, `CANCEL/COMPENSATE`; lưu evidence, người/hệ thống duyệt và thứ tự.
3. **Current/historical projection:** ánh xạ entity hiện tại và lịch sử các khoảng hiệu lực, được tái tạo bằng cách áp dụng ledger theo thứ tự xác định.

Sơ đồ ý tưởng:

```mermaid
flowchart TD
    A["Bản ghi nguồn bất biến / versioned"] --> B["Blocking + matching candidates"]
    B --> C["Reviewer / registry evidence"]
    C --> D["Decision ledger append-only"]
    D --> E["Project current identity links"]
    D --> F["Project historical membership"]
    E --> G["Golden entity & attributes có provenance"]
    F --> H["As-of query / audit / replay"]
    G --> I["Downstream: report, search, API, cache"]
    I --> J["Reconciliation & impact evidence"]
    J --> C
```

**Không xóa bản ghi merge sai khỏi ledger.** Hãy ghi quyết định `SPLIT` hoặc `REASSIGN` mới với `supersedes_decision_id`/ `compensates_decision_id`. Lịch sử phải chứng minh rằng hệ thống **đã từng** gộp sai, tác động nào đã được xuất bản và vì sao được sửa.

### 3.1. Các bất biến (*invariants*) cần kiểm

| Bất biến | Ý nghĩa |
| --- | --- |
| Không làm mất source record | Mọi source key được giữ hoặc có thông tin lý do xóa/retention theo policy. |
| Không có hai liên kết **active** cho một source record trong cùng phạm vi cho phép một-một | Một record nguồn không đồng thời thuộc hai legal entities nếu contract cấm. |
| Mọi link active trỏ entity tồn tại và đúng tenant/entity type | Tránh orphan, rò rỉ liên tenant và gộp khác grain. |
| Không gộp cặp đã có **cannot-link verified** | Chặn merge chống lại bằng chứng hai thực thể khác nhau. |
| Không có quyết định thiếu owner/evidence/version | Mọi thay đổi danh tính cần truy xuất được. |
| Không tạo history intervals chồng nhau trái chính sách | As-of lookup phải xác định đúng entity tại mốc cần tra. |
| Quyết định được áp theo đúng graph version | Tránh hai worker đồng thời ghi đè membership. |
| Downstream biết mapping version đã dùng | Có thể khoanh vùng và sửa báo cáo chịu ảnh hưởng. |

Đây là **các bất biến theo hợp đồng**, không phải tất cả đều có thể enforce bằng một `FOREIGN KEY` hoặc một `UNIQUE` đơn giản.

### 3.2. Provenance của golden attributes

Sau merge, bảng golden có thể chọn:

```text
entity_id = E-A
legal_name = "Công ty Minh An"     <- PROC/P101 / registry
address    = "Hà Nội"              <- FIN/F909
email      = "billing@..."         <- FIN/F910  <-- có thể bị lấy nhầm từ B
```

Split chỉ sửa ánh xạ ID **chưa đủ**: các trường đã được đưa từ B sang golden A cần được **tính lại theo provenance**, không giữ email của B dưới A. Mỗi thuộc tính nên lưu `source_system`, `source_record_id`, `attribute_version`, `selection_rule` và thời điểm áp dụng. Trường nhạy cảm phải có quyền truy cập/giới hạn lưu phù hợp.

## 4. Mô hình dữ liệu: entity, link history, decision ledger

Một mô hình học tập trong PostgreSQL:

| Bảng | Grain | Trường/khóa quan trọng |
| --- | --- | --- |
| `source_records` | Một snapshot/version của một record nguồn | `tenant_id,source_system,source_record_id,source_version`. |
| `canonical_entities` | Một identity entity | `tenant_id,entity_id,entity_kind,lifecycle_state`. |
| `identity_link_history` | Một **khoảng hiệu lực** của record → entity | `tenant_id,source_system,source_record_id,entity_id,valid_from,valid_to,decision_id`. |
| `identity_decision_ledger` | Một quyết định đã ghi, append-only | `decision_id,event_type,graph_version,decided_at,evidence_ref,actor`. |
| `identity_cannot_links` | Một cặp record/entity đã xác minh **không cùng** | `left/right key,scope,evidence,valid_from/to`. |
| `golden_attribute_lineage` | Một lựa chọn thuộc tính cho entity/version | `entity_id,attribute_name,value,source_ref,decision_version`. |
| `downstream_reconciliation` | Một kết quả kiểm tra theo mapping version | `consumer,affected_entity,checkpoint,applied_version,status`. |

**Khóa source phải gắn namespace nguồn.** `P101` của hệ mua hàng và `P101` của kế toán không được coi cùng record chỉ vì trùng chuỗi. Nếu một source key tái sử dụng theo năm/tenant, khóa cần bổ sung scope hợp đồng.

### 4.1. Không nên chỉ lưu `survivor_id` một chiều

Một thiết kế quá đơn giản:

```text
entity_redirects: E-B -> E-A
```

Sau split, có thể cần trả lại một phần B hoặc cả B. Nếu mọi dịch vụ đã **thay vĩnh viễn** E-B bằng E-A và không lưu origin, chúng không còn biết dòng dữ liệu nào ban đầu thuộc B. Redirect cần **phiên bản, hiệu lực và quy tắc resolver**, không phải thay ID vĩnh viễn rồi quên.

Không tự redirect một ID lịch sử sang một entity mới **mơ hồ** khi nhóm cũ tách thành hai. Đối với truy vấn chỉ biết ID cũ mà không có source/context, có thể phải trả `AMBIGUOUS_AFTER_SPLIT` hoặc yêu cầu caller cung cấp mốc/mã nguồn để tra đúng.

### 4.2. Hai trục thời gian: valid time và transaction time

Một link có thể mang:

- **Valid time:** bản ghi được xem là thuộc entity trong **thực tế/nghiệp vụ** từ lúc nào đến lúc nào.
- **Recorded/transaction time:** hệ thống **biết và lưu kết luận** từ lúc nào.

Ví dụ:

```text
Ngày 01/12: hệ thống biết F910 thuộc E-B.
Ngày 03/12: hệ thống merge F910 vào E-A (thao tác sai).
Ngày 10/12: có chứng cứ REG-888; ra quyết định split, nhận ra rằng
            F910 chưa từng thuộc E-A về mặt danh tính pháp nhân.
```

Hai câu hỏi khác nhau:

1. **“Ngày 05/12 hệ thống *đã tin* điều gì?”** → mapping `F910 -> E-A` theo recorded time.
2. **“Theo hiểu biết đúng sau ngày 10/12, F910 là ai tại ngày 05/12?”** → `F910 -> E-B` theo corrected valid time.

Nếu nghiệp vụ cần trả lời **cả hai câu hỏi**, chỉ có `valid_from/valid_to` đơn giản sẽ không đủ. Cần mô hình **bitemporal** hoặc nhật ký quyết định đủ thông tin để **replay trạng thái “known-as-of”** và tạo restatement theo valid time.

### 4.3. Không trộn recorded time với business effective time

Một quyết định nhập vào lúc 10:30 không nhất thiết có hiệu lực từ 10:30 theo nghiệp vụ. Có trường hợp chỉnh lại lịch sử để phản ánh danh tính đúng từ đầu. Phải:

- Ghi riêng `decided_at/recorded_at` và `effective_at`.
- Xác định chủ sở hữu/phê duyệt của **backdated correction**.
- Giữ phiên bản mapping đã từng được dùng khi xuất bản.
- Không tự viết đè lịch sử “đã biết” bằng lịch sử “được sửa lại”.
- Có chiến lược điều chỉnh báo cáo và giải thích restatement.

Trong ví dụ SQL thực hành bên dưới, để dễ thấy transaction, **giả định `effective_at=decided_at` và các quyết định đi theo thứ tự thời gian**. Việc chỉnh valid time ngược quá khứ cần mô hình bitemporal riêng và không dùng nguyên xi SQL chuyển nhóm đơn giản đó.

## 5. Sự kiện quyết định: lưu đủ để replay và kiểm toán

Một bản ghi `MERGE` hoặc `SPLIT` cần nhiều hơn một cặp ID:

```yaml
decision_id: "DEC-20261210-00042"
tenant_id: "T1"
event_type: "SPLIT"
entity_grain: "LEGAL_ENTITY"
source_entity_id: "E-A"
target_entity_id: "E-B"
moved_source_records:
  - source_system: "FINANCE"
    source_record_id: "F910"
compensates_decision_id: "DEC-20261203-00009"
expected_graph_version: 12
result_graph_version: 13
decided_at: "2026-12-10T10:30:00+07:00"
effective_at: "2026-12-10T10:30:00+07:00"
actor_type: "HUMAN_REVIEWER"
actor_ref: "supplier-data-steward"
reason_code: "VERIFIED_LEGAL_REGISTRY_CONFLICT"
evidence_refs:
  - "registry-verification-20261210-18"
normalization_version: "supplier-names-v2"
match_rule_version: "entity-resolution-v7"
approval_status: "APPROVED"
idempotency_key: "split-T1-DEC-20261210-00042"
downstream_reprocess_scope:
  - "supplier-spend-mart"
  - "supplier-search-index"
```

Đây là **schema minh họa**, không phải định dạng bắt buộc. Trường `actor_ref` và `evidence_refs` cần được lưu ở vị trí được phân quyền, không nhúng thông tin cá nhân/chứng từ nhạy cảm vào log công khai.

### 5.1. Những trường cần để kiểm soát cạnh tranh

- `decision_id`: định danh bất biến, không được tái dùng cho quyết định khác.
- `idempotency_key`: giúp retry cùng quyết định không gộp/tách nhiều lần.
- `expected_graph_version`: phiên bản quan hệ mà reviewer đã nhìn thấy khi phê duyệt.
- `result_graph_version`: phiên bản mới sau commit.
- `moved_source_records`: **tập record cụ thể** cần chuyển, tránh suy mơ hồ chỉ từ tên thực thể.
- `compensates_decision_id`: liên kết tới quyết định bị sửa, nhưng không tự bảo đảm toàn bộ tác động đã được hoàn tác.
- `evidence_refs`: nguồn đối chứng, thời điểm và hiệu lực; không chỉ `score=0.95`.

### 5.2. Lưu snapshot trước/sau hay chỉ lưu event?

| Chiến lược | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Chỉ lưu snapshot trước/sau** | Dễ truy vấn trực tiếp trạng thái từng phiên bản. | Tốn dung lượng; không biết vì sao thay đổi nếu thiếu ledger. |
| **Chỉ lưu event/decision ledger** | Audit rõ, có thể replay từ đầu. | Replay dài, phụ thuộc version rule và đầy đủ payload; event thiếu có thể phá dựng lại. |
| **Ledger + snapshot/projection theo checkpoint** | Kết hợp audit, truy vấn nhanh và replay có mốc. | Phải kiểm đồng bộ checkpoint, hash/version, idempotency. |

Thiết kế thường có cả **immutable decisions** và **materialized projection**; projection có thể được cập nhật/đóng khoảng nhưng ledger không được sửa xóa. Nếu muốn tái lập golden attributes lịch sử, phải lưu **phiên bản quy tắc chọn thuộc tính** và source versions tương ứng, không chỉ mapping record–entity.

## 6. Quy trình MERGE an toàn

```mermaid
flowchart TD
    A["Cặp/nhóm ứng viên match"] --> B["Xác định cùng entity grain + scope"]
    B --> C["Kiểm evidence: registry / owner / source"]
    C --> D{"Có cannot-link / xung đột xác minh?"}
    D -->|Có| E["BLOCKED: không tự merge"]
    D -->|Thiếu bằng chứng| F["INSUFFICIENT_DATA: review queue"]
    D -->|Không| G["Review impact + approval"]
    G --> H["Kiểm graph_version và current links"]
    H --> I{"Phiên bản còn như lúc duyệt?"}
    I -->|Không| J["REVIEW_STALE: đánh giá lại"]
    I -->|Có| K["Transaction: ghi decision + đổi projection"]
    K --> L["Outbox: thông báo mapping version mới"]
    L --> M["Recompute golden + kiểm downstream"]
```

**Không merge chỉ vì một điểm fuzzy similarity vượt threshold.** Điểm tên dùng tìm ứng viên; quyết định có thể cần xác minh mã pháp lý, trạng thái hợp đồng, địa chỉ và lịch sử nguồn, tùy grain.

### 6.1. Những câu hỏi reviewer cần trả lời

1. Hai entity có cùng **loại** không (pháp nhân so pháp nhân, chi nhánh so chi nhánh)?
2. Hai nguồn cung cấp **định danh authoritative** gì và chúng có cùng phạm vi không?
3. Có **cannot-link** đã xác nhận ở bất kỳ thành viên nào của hai nhóm không?
4. Có bản ghi mới vừa thêm vào nhóm trong lúc chờ duyệt không?
5. Entity đích sẽ chọn thuộc tính golden nào và **source nào làm chứng cứ**?
6. Có các hóa đơn, hợp đồng, giới hạn công nợ hay quyền truy cập nào chịu tác động?
7. Có cần phê duyệt cấp hai đối với hợp nhất rủi ro cao không?
8. Nếu sau này tách lại, có đủ nguồn và lineage để phân biệt từng phần không?

### 6.2. Quyết định lưu và cập nhật nên là một transaction

Trong một database có thể đưa vào cùng transaction:

- Kiểm graph version và khóa các record/entity liên quan.
- Ghi decision ledger.
- Đóng liên kết active cũ, mở liên kết mới.
- Cập nhật `graph_version` và outbox event.

Nếu consumer downstream ở hệ khác, **không thể đảm bảo API ngoài database cùng atomic commit** chỉ bằng transaction SQL. Dùng transactional outbox/inbox, idempotency key và theo dõi **đã áp version nào** ở từng consumer.

## 7. Quy trình SPLIT/UNMERGE: quyết định mới, không xóa lịch sử

Một workflow split có thể gồm:

```mermaid
flowchart TD
    A["Phát hiện merge sai / evidence xung đột"] --> B["Đóng băng auto-merge nhóm liên quan"]
    B --> C["Chụp current graph + golden lineage + downstream impact"]
    C --> D["Xác minh record nào thuộc mỗi thực thể"]
    D --> E{"Đủ bằng chứng tách?"}
    E -->|Chưa| F["INSUFFICIENT_DATA + owner + recheck"]
    E -->|Có| G["Phê duyệt split plan và destination IDs"]
    G --> H["Kiểm expected graph version, cannot-link và invariants"]
    H --> I["Ghi SPLIT event + chuyển links atomically"]
    I --> J["Recompute golden attrs / alias resolver"]
    J --> K["Publish correction qua outbox"]
    K --> L["Reconcile downstream, kiểm báo cáo bị ảnh hưởng"]
    L --> M["Đóng incident khi evidence & SLA đầy đủ"]
```

### 7.1. Các bước tối thiểu

**Bước 1 — Khoanh vùng.** Xác định `merge_decision_id` sai, entity trước/sau, các source records, thời điểm mapping được xuất bản và danh sách consumer đã nhận.

**Bước 2 — Xác nhận danh tính.** Dùng bằng chứng độc lập (registry, hồ sơ hợp đồng, lịch sử pháp nhân) để phân `P101,F909` về A và `F910` về B. Nếu `W550` chưa đủ chứng cứ, **không đoán** nó thuộc A/B.

**Bước 3 — Chọn entity ID.** Có thể khôi phục `E-B` nếu ID được phép tái kích hoạt theo hợp đồng và chưa bị dùng lại; hoặc cấp ID mới có alias/versioned lineage. Không tái sử dụng ID gây mơ hồ.

**Bước 4 — Lập impact plan.** Danh sách golden attributes đã chọn nhầm, khóa mapping đã export, báo cáo hoặc mô hình ML đã dùng, cache cần invalidate, quyền/hợp đồng bị ảnh hưởng.

**Bước 5 — Chốt phiên bản và giao dịch.** Reviewer phê duyệt `expected_graph_version`; executor kiểm lại trước commit để không tách dựa vào graph cũ. Dùng cùng transaction ghi ledger và projection, sau đó phát event outbox.

**Bước 6 — Đối soát sau tách.** Mọi source record cần có đúng số liên kết active; các liên kết không được trỏ tới entity sai tenant, các golden attributes phải lấy lại từ đúng source, và các consumer quan trọng phải áp đúng mapping version.

**Bước 7 — Bảo toàn audit.** Lưu cả quyết định merge sai, split bù trừ, số phiên bản dữ liệu ảnh hưởng, kết quả reconciliation và thời điểm đóng incident.

### 7.2. Không tự động rollback nghiệp vụ đã phát sinh

Nếu sau merge đã **ghi sổ kế toán, chuyển tiền, điều chỉnh hạn mức, gửi thông báo hoặc phát hành hóa đơn**, split mapping **không tự hoàn tác** các hiệu ứng đó. Hãy ghi chúng trong impact plan và xử lý bằng **quy trình bù trừ nghiệp vụ có phê duyệt**, theo luật/chính sách nội bộ, thay vì xóa giao dịch.

Một báo cáo đã xuất bản có thể cần **restatement** theo số liệu đúng và versioned audit. Giữ phiên bản báo cáo trước đó và giải thích chênh lệch. Tách entity ID là **một bước** của remediation, không đồng nghĩa incident đã được giải quyết hoàn toàn.

## 8. SQL PostgreSQL: thiết kế bảng minh họa

Các câu SQL sau minh họa **hệ thống riêng**, chưa giả định bảng tồn tại trong dự án. Chỉ tạo bảng trong môi trường học tập, không tự chạy lên production.

### 8.1. Bảng entity, record nguồn và link history

```sql
CREATE SCHEMA IF NOT EXISTS dq_identity;

CREATE TABLE dq_identity.source_records (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL,
    entity_kind text NOT NULL,
    display_name text,
    raw_payload_hash text NOT NULL,
    captured_at timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, source_record_id, source_version
    )
);

CREATE TABLE dq_identity.canonical_entities (
    tenant_id text NOT NULL,
    entity_id text NOT NULL,
    entity_kind text NOT NULL,
    lifecycle_state text NOT NULL CHECK (
        lifecycle_state IN ('ACTIVE','MERGED','RETIRED')
    ),
    created_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, entity_id)
);

CREATE TABLE dq_identity.graph_state (
    tenant_id text PRIMARY KEY,
    graph_version bigint NOT NULL CHECK (graph_version >= 0),
    updated_at timestamptz NOT NULL
);

CREATE TABLE dq_identity.identity_decision_ledger (
    decision_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    event_type text NOT NULL CHECK (
        event_type IN ('LINK','MERGE','SPLIT','REASSIGN')
    ),
    expected_graph_version bigint NOT NULL,
    result_graph_version bigint NOT NULL,
    decided_at timestamptz NOT NULL,
    effective_at timestamptz NOT NULL,
    actor_ref text NOT NULL,
    evidence_ref text NOT NULL,
    rule_version text NOT NULL,
    idempotency_key text NOT NULL,
    compensates_decision_id uuid NULL,
    payload jsonb NOT NULL,
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, result_graph_version)
);

CREATE TABLE dq_identity.identity_link_history (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    entity_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    decision_id uuid NOT NULL
        REFERENCES dq_identity.identity_decision_ledger(decision_id),
    PRIMARY KEY (
        tenant_id, source_system, source_record_id, valid_from
    ),
    FOREIGN KEY (tenant_id, entity_id)
        REFERENCES dq_identity.canonical_entities(tenant_id, entity_id),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

-- Một source record có tối đa một link đang active
-- trong mô hình "mỗi source record thuộc một legal entity".
CREATE UNIQUE INDEX uq_one_active_entity_per_source
ON dq_identity.identity_link_history (
    tenant_id, source_system, source_record_id
)
WHERE valid_to IS NULL;
```

**Các giới hạn phải hiểu rõ:**

- Source có nhiều `source_version`, còn bảng link minh họa ánh xạ **logical source record** chứ không ánh xạ từng version. Hợp đồng thực tế phải nói rõ có cần link theo version/as-of hay không.
- FK tới `source_records` không được đặt trực tiếp vì bảng nguồn có nhiều version. Production có thể bổ sung bảng `source_record_keys(tenant,source,id)` duy nhất, hoặc cấu trúc reference key khác để FK chứng minh source key tồn tại.
- Partial unique index chỉ chặn **hai link hiện đang mở** cho cùng record, **không tự chặn khoảng lịch sử đã đóng nhưng chồng nhau**. Cần exclusion constraint/logic ứng dụng theo `[valid_from,valid_to)` hoặc mô hình bitemporal phù hợp.
- `decision_ledger` phải được bảo vệ bằng quyền ghi chỉ append và chính sách vận hành/trigger phù hợp, vì DDL trên chưa tự cấm mọi `UPDATE`/`DELETE`.
- `graph_state` đặt version **theo tenant** để ví dụ đơn giản; ở quy mô lớn có thể dùng version theo identity cluster/partition nhưng phải đồng bộ khóa liên quan để tránh race condition.
- Một `MERGE` toàn nhóm có thể ảnh hưởng nhiều source record; cần đưa **tập bị ảnh hưởng và before/after membership** vào `payload` hoặc lưu bảng event detail bất biến, để replay không phụ thuộc state đã bị thay đổi.

### 8.2. Bảng cannot-link và outbox

```sql
CREATE TABLE dq_identity.cannot_link_evidence (
    cannot_link_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    left_source text NOT NULL,
    left_record_id text NOT NULL,
    right_source text NOT NULL,
    right_record_id text NOT NULL,
    evidence_ref text NOT NULL,
    verified_at timestamptz NOT NULL,
    valid_to timestamptz
);

CREATE TABLE dq_identity.outbox (
    event_id uuid PRIMARY KEY,
    decision_id uuid NOT NULL UNIQUE
        REFERENCES dq_identity.identity_decision_ledger(decision_id),
    tenant_id text NOT NULL,
    graph_version bigint NOT NULL,
    event_type text NOT NULL,
    event_payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz
);
```

Trong mô hình production, chuẩn hóa thứ tự trái/phải của `cannot-link` để A–B và B–A không bị coi là hai cặp khác nhau; lưu scope/valid-time/version và kiểm xung đột trên **tất cả các thành viên hai nhóm**. Ví dụ trên chưa có mọi unique/index cần thiết; không dùng làm hệ thống đầy đủ chỉ bằng copy–paste.

## 9. SQL: truy vấn current mapping và lịch sử thay đổi

### 9.1. Bản đồ entity hiện tại

```sql
SELECT
    l.tenant_id,
    l.source_system,
    l.source_record_id,
    l.entity_id,
    l.valid_from,
    l.decision_id
FROM dq_identity.identity_link_history AS l
WHERE l.tenant_id = :tenant_id
  AND l.valid_to IS NULL
ORDER BY l.entity_id, l.source_system, l.source_record_id;
```

Với hợp đồng một source record → tối đa một entity active, unique index đảm bảo không có hai hàng active cùng khóa được lưu trong bảng này. **Tuy nhiên**, index không chứng minh các source records *đáng lẽ phải có* đều đã được link; cần manifest/coverage để phát hiện thiếu record.

### 9.2. Truy vấn as-of theo *valid time*

```sql
SELECT
    l.tenant_id,
    l.source_system,
    l.source_record_id,
    l.entity_id
FROM dq_identity.identity_link_history AS l
WHERE l.tenant_id = :tenant_id
  AND :business_as_of >= l.valid_from
  AND (
      l.valid_to IS NULL
      OR :business_as_of < l.valid_to
  );
```

Câu này chỉ thể hiện **một dòng thời gian hiệu lực**. Nếu split sau ngày 10/12 được cho hiệu lực ngược về ngày 03/12, bảng valid-time projection đã sửa có thể không còn mô tả **hệ thống đã biết điều gì ngày 05/12**. Muốn tái tạo lịch sử nhận thức, phải dùng **ledger theo recorded_at/result_graph_version** hoặc bảng hai trục thời gian.

### 9.3. Lịch sử quyết định theo phiên bản graph

```sql
SELECT
    tenant_id,
    result_graph_version,
    decision_id,
    event_type,
    decided_at,
    effective_at,
    actor_ref,
    evidence_ref,
    compensates_decision_id,
    payload
FROM dq_identity.identity_decision_ledger
WHERE tenant_id = :tenant_id
ORDER BY result_graph_version;
```

Danh sách này là **trục audit** để giải thích merge/split. Nếu thiếu chi tiết thay đổi từng thành viên trong `payload`, việc replay có thể không thực hiện lại được. Nên sử dụng schema versioned cho payload và kiểm toàn vẹn giữa event ledger, projection và graph version.

### 9.4. Kiểm khoảng hiệu lực chồng nhau

```sql
-- Báo những cặp khoảng cùng source record có phần thời gian giao nhau.
-- Dùng cận [valid_from, valid_to) và infinity nếu chưa kết thúc.
SELECT
    a.tenant_id,
    a.source_system,
    a.source_record_id,
    a.entity_id AS entity_a,
    b.entity_id AS entity_b,
    a.valid_from AS a_from,
    b.valid_from AS b_from
FROM dq_identity.identity_link_history AS a
JOIN dq_identity.identity_link_history AS b
  ON b.tenant_id = a.tenant_id
 AND b.source_system = a.source_system
 AND b.source_record_id = a.source_record_id
 AND b.valid_from > a.valid_from
 AND tstzrange(
         a.valid_from, a.valid_to, '[)'
     ) && tstzrange(
         b.valid_from, b.valid_to, '[)'
     )
WHERE a.tenant_id = :tenant_id;
```

Trong PostgreSQL, `tstzrange(start,NULL,'[)')` biểu diễn cận trên không bị chặn. Với cùng `valid_from`, primary key đã chặn hai hàng có cùng source key và mốc bắt đầu. Truy vấn có thể phát hiện các khoảng cũ giao nhau nhưng **không thay thế ràng buộc loại trừ khi cần enforce trực tiếp**.

## 10. SQL: transaction tách một thành viên khỏi nhóm

Ví dụ cụ thể: trong tenant `T1`, nguồn FINANCE record `F910` hiện bị link sai tới `E-A`. Reviewer có chứng cứ rằng `F910` phải về `E-B`; `E-B` đã tồn tại, đúng `entity_kind`, và được phép active trở lại. Thời điểm split `:effective_at` là **sau `valid_from` cũ** và không backdate.

### 10.1. Giao dịch minh họa theo thứ tự

```sql
BEGIN;

-- Bước 1. Khóa version tenant, so expected_version.
SELECT graph_version
FROM dq_identity.graph_state
WHERE tenant_id = :tenant_id
FOR UPDATE;

-- Ứng dụng phải xác nhận graph_version = :expected_graph_version.
-- Nếu khác: ROLLBACK, yêu cầu reviewer đánh giá lại.

-- Bước 2. Kiểm F910 đang link E-A, E-B thuộc đúng tenant/kind,
-- cannot-link và approval được xác minh tại tầng ứng dụng/SQL.
-- Không được bỏ qua bước này khi đưa vào production.

-- Bước 3. Ghi quyết định bất biến. Payload phải ghi before/after.
INSERT INTO dq_identity.identity_decision_ledger (
    decision_id, tenant_id, event_type,
    expected_graph_version, result_graph_version,
    decided_at, effective_at, actor_ref, evidence_ref,
    rule_version, idempotency_key, compensates_decision_id,
    payload
) VALUES (
    :decision_id, :tenant_id, 'SPLIT',
    :expected_graph_version, :expected_graph_version + 1,
    :decided_at, :effective_at, :actor_ref, :evidence_ref,
    :rule_version, :idempotency_key,
    :compensates_decision_id, :decision_payload::jsonb
);

-- Bước 4. Đóng link cũ, có điều kiện cụ thể để chống cập nhật nhầm.
UPDATE dq_identity.identity_link_history
SET valid_to = :effective_at
WHERE tenant_id = :tenant_id
  AND source_system = 'FINANCE'
  AND source_record_id = 'F910'
  AND entity_id = 'E-A'
  AND valid_to IS NULL
  AND valid_from < :effective_at;

-- Ứng dụng phải xác nhận UPDATE đúng 1 dòng; nếu 0/>1:
-- ROLLBACK, không tiếp tục INSERT link mới.

-- Bước 5. Ghi link mới. Source ID là khóa gốc, không đổi.
INSERT INTO dq_identity.identity_link_history (
    tenant_id, source_system, source_record_id,
    entity_id, valid_from, valid_to, decision_id
) VALUES (
    :tenant_id, 'FINANCE', 'F910',
    'E-B', :effective_at, NULL, :decision_id
);

-- Bước 6. Tăng version có điều kiện (defense in depth).
UPDATE dq_identity.graph_state
SET graph_version = graph_version + 1,
    updated_at = :decided_at
WHERE tenant_id = :tenant_id
  AND graph_version = :expected_graph_version;

-- Ứng dụng phải xác nhận UPDATE đúng 1 dòng.

-- Bước 7. Outbox nằm trong CÙNG transaction với mapping.
INSERT INTO dq_identity.outbox (
    event_id, decision_id, tenant_id,
    graph_version, event_type, event_payload
) VALUES (
    :outbox_event_id, :decision_id, :tenant_id,
    :expected_graph_version + 1, 'ENTITY_SPLIT_RECORDED',
    :outbox_payload::jsonb
);

COMMIT;
```

**Quan trọng:** đây là **khung giao dịch**, không phải một script tự chạy an toàn độc lập. Ứng dụng phải kiểm kết quả `SELECT`, `UPDATE`, evidence, permission, `cannot-link`, entity kind, `graph_version`, và rollback ngay khi precondition sai. Trong production, có thể dùng stored procedure/transaction coordinator có kiểm tra số hàng ngay trong database để tránh lỗi ứng dụng bỏ qua kết quả.

### 10.2. Các điểm cần sửa để dùng trong production

- **Idempotency:** nếu retry cùng `idempotency_key`, unique constraint ngăn ghi ledger lặp. Executor phải đọc lại quyết định đã áp, xác minh payload giống và trả “already applied”; không tiếp tục đóng/mở link lần hai. Unique error không tự đồng nghĩa đã áp đúng.
- **Graph concurrency:** `SELECT ... FOR UPDATE` khóa graph state theo tenant; nơi khác cập nhật link/ledger cũng phải tuân cùng protocol. Một worker bỏ qua lock vẫn có thể gây xung đột, cần constraint và retry có giới hạn.
- **Current membership:** kiểm `source_system,source_record_id` đúng `E-A` tại `expected_graph_version`. Nếu người khác đã chuyển F910, không tạo quyết định mới dựa vào thông tin cũ.
- **History time:** `:effective_at` phải sau mốc bắt đầu của link cũ; không cho tạo khoảng âm/zero. Cách làm trên **không xử lý backdated splits** hoặc hai trục thời gian.
- **Entity kind:** `E-A`, `E-B` cùng tenant và loại pháp nhân phù hợp; bảng FK chỉ bảo đảm tồn tại entity, chưa so entity kind.
- **Cannot-link:** nếu quyết định là tách do xung đột, kiểm nhóm sau tách **không còn chứa cannot-link pairs**; và đối với merge, kiểm không phát sinh cannot-link mới trong nhóm hợp nhất.
- **Replay:** payload phải lưu danh sách thay đổi (trước/sau) và version; nếu chỉ lưu `E-A -> E-B` thiếu `F910`, không đủ tái lập.
- **Golden projection:** cần cập nhật/invalidate golden attributes theo source lineage; có thể thực hiện sau commit qua outbox với trạng thái pending rõ ràng.

### 10.3. Không dựa vào thao tác chọn “record thắng” để split

Một cách sửa sai không an toàn:

```sql
-- KHÔNG dùng làm phương án sửa lịch sử:
-- DELETE FROM source_records WHERE entity_id = 'E-B';
-- UPDATE all_facts SET entity_id = 'E-A' WHERE entity_id = 'E-B';
```

Nó phá provenance, làm mất danh tính và không thể xác định các dữ liệu đã xuất bản sai. Chỉ thay đổi **versioned identity link** và chiếu lại những bảng phụ thuộc theo phạm vi được phê duyệt; không xóa source fact chỉ vì hai record từng được cho là trùng.

## 11. Kiểm soát dữ liệu sau split: invariants và reconciliation

### 11.1. Một source record không có hai link hiện hành

```sql
SELECT
    tenant_id,
    source_system,
    source_record_id,
    COUNT(*) AS active_link_count
FROM dq_identity.identity_link_history
WHERE valid_to IS NULL
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1;
```

Nếu unique index còn enforce đúng, truy vấn phải trả 0 dòng. Nhưng **0 lỗi ở đây không chứng minh mọi source record đều có link**. Để phát hiện source record không được ánh xạ, lấy tập source keys kỳ vọng từ bảng/manifest và anti-join vào active links. Nếu nguồn chưa đầy đủ, cần báo rõ coverage thay vì mặc định `PASS`.

### 11.2. Bản ghi nguồn không có active link

```sql
WITH source_keys AS (
    SELECT DISTINCT
        tenant_id, source_system, source_record_id
    FROM dq_identity.source_records
    WHERE tenant_id = :tenant_id
)
SELECT
    s.tenant_id, s.source_system, s.source_record_id
FROM source_keys AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_identity.identity_link_history AS l
    WHERE l.tenant_id = s.tenant_id
      AND l.source_system = s.source_system
      AND l.source_record_id = s.source_record_id
      AND l.valid_to IS NULL
);
```

**Không phải mọi source record đều bắt buộc được link**: record mới có thể đang `UNRESOLVED` hoặc loại record ngoài phạm vi. Để kết luận `FAIL`, cần rule `LINK_REQUIRED` theo trạng thái và deadline. Với record chưa đủ chứng cứ, kết quả `INSUFFICIENT_DATA` có owner và `recheck_at`.

### 11.3. Link trỏ entity không tồn tại/khác tenant

FK trong mục 8 chặn nhiều trường hợp ở cùng database. Trong warehouse hoặc khi engine không enforce FK, cần anti-join theo tenant và version:

```sql
SELECT
    l.tenant_id, l.source_system, l.source_record_id, l.entity_id
FROM dq_identity.identity_link_history AS l
WHERE l.valid_to IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dq_identity.canonical_entities AS e
      WHERE e.tenant_id = l.tenant_id
        AND e.entity_id = l.entity_id
  );
```

Một mapping không có cha ở warehouse **có thể do dữ liệu entity đến muộn**. Phải xác định reference readiness/snapshot phù hợp trước khi gọi `FAIL` chắc chắn.

### 11.4. Check cannot-link trong mỗi entity

Ví dụ `cannot_link_evidence` ở mục 8 có hai record đã xác minh **không cùng legal entity**. Nếu cả hai hiện gắn một entity, đây là ứng viên xung đột nghiêm trọng:

```sql
SELECT
    c.tenant_id,
    c.cannot_link_id,
    l1.entity_id AS conflicting_entity
FROM dq_identity.cannot_link_evidence AS c
JOIN dq_identity.identity_link_history AS l1
  ON l1.tenant_id = c.tenant_id
 AND l1.source_system = c.left_source
 AND l1.source_record_id = c.left_record_id
 AND l1.valid_to IS NULL
JOIN dq_identity.identity_link_history AS l2
  ON l2.tenant_id = c.tenant_id
 AND l2.source_system = c.right_source
 AND l2.source_record_id = c.right_record_id
 AND l2.entity_id = l1.entity_id
 AND l2.valid_to IS NULL
WHERE c.valid_to IS NULL;
```

Chỉ dùng kết luận `FAIL` sau khi cannot-link được **xác minh đúng grain/scope và còn hiệu lực**. Một xung đột giữa hai **chi nhánh** khác nhau không chứng minh hai record không thể thuộc cùng **pháp nhân cha**.

### 11.5. Kiểm golden attributes theo provenance

Sau split F910 về E-B, các thuộc tính từng chọn từ F910 cho golden E-A cần được tính lại. Một rule minh họa:

```text
FOR EACH golden attribute of E-A:
    evidence_source_record must have an active link to E-A
    OR be explicitly permitted by historical/as-of policy.
```

Không đơn thuần so text: tên, địa chỉ, số tài khoản có thể trùng giữa các record dù provenance đã sai. Cần kiểm **source key và version**. Golden attribute có nguồn ngoài nhóm chỉ được giữ nếu có chính sách riêng giải thích được (ví dụ nguồn registry chung).

## 12. Java 17: lập kế hoạch merge/split mà không tự ghi đè

Đoạn Java 17 dưới đây minh họa **preflight của quyết định**. Nó nhận graph đã chụp ở một version, danh sách link hiện tại và các cặp `cannot-link`. Kết quả là **kế hoạch** để một transaction executor thực hiện, không phải cập nhật database trực tiếp.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class IdentityChangePlanner {
    public enum Outcome {
        READY, BLOCKED, INSUFFICIENT_DATA
    }

    public record SourceKey(
        String tenantId,
        String sourceSystem,
        String sourceRecordId
    ) {}

    public record CannotLink(
        SourceKey left,
        SourceKey right
    ) {
        boolean conflicts(Set<SourceKey> group) {
            return group.contains(left) && group.contains(right);
        }
    }

    public record Snapshot(
        String tenantId,
        long graphVersion,
        Map<SourceKey, String> activeMembership,
        Set<CannotLink> verifiedCannotLinks,
        boolean referencesReady
    ) {}

    public record ChangePlan(
        Outcome outcome,
        String reasonCode,
        long expectedGraphVersion,
        Map<SourceKey, String> assignments,
        List<SourceKey> affectedRecords
    ) {}

    // MERGE: chuyển toàn bộ thành viên của fromEntity sang toEntity.
    public static ChangePlan planMerge(
        Snapshot snapshot,
        long expectedVersion,
        String fromEntity,
        String toEntity,
        String evidenceRef,
        boolean approved
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        if (!commonPreflight(snapshot, expectedVersion,
                fromEntity, toEntity, evidenceRef, approved)) {
            return blocked(snapshot,
                "STALE_GRAPH_OR_UNAPPROVED_CONTEXT");
        }

        Set<SourceKey> sourceGroup = membersOf(
            snapshot, fromEntity);
        Set<SourceKey> targetGroup = membersOf(
            snapshot, toEntity);
        if (sourceGroup.isEmpty() || targetGroup.isEmpty()) {
            return unresolved(snapshot,
                "MERGE_ENTITY_MEMBERSHIP_NOT_VERIFIED");
        }

        Set<SourceKey> union = new HashSet<>(sourceGroup);
        union.addAll(targetGroup);
        for (CannotLink c : snapshot.verifiedCannotLinks()) {
            if (c.conflicts(union)) {
                return blocked(snapshot,
                    "VERIFIED_CANNOT_LINK_ACROSS_MERGE");
            }
        }

        Map<SourceKey, String> moves = new HashMap<>();
        for (SourceKey key : sourceGroup) {
            moves.put(key, toEntity);
        }
        return ready(snapshot, moves);
    }

    // SPLIT: chuyển một tập con đã xác minh ra một entity đích.
    public static ChangePlan planSplit(
        Snapshot snapshot,
        long expectedVersion,
        String fromEntity,
        String toEntity,
        Set<SourceKey> membersToMove,
        String evidenceRef,
        boolean approved
    ) {
        Objects.requireNonNull(snapshot, "snapshot");
        if (!commonPreflight(snapshot, expectedVersion,
                fromEntity, toEntity, evidenceRef, approved)) {
            return blocked(snapshot,
                "STALE_GRAPH_OR_UNAPPROVED_CONTEXT");
        }
        if (membersToMove == null || membersToMove.isEmpty()) {
            return unresolved(snapshot,
                "SPLIT_MEMBER_SET_NOT_VERIFIED");
        }
        Set<SourceKey> oldGroup = membersOf(
            snapshot, fromEntity);
        if (!oldGroup.containsAll(membersToMove)
                || membersToMove.size() == oldGroup.size()) {
            return blocked(snapshot,
                "INVALID_SPLIT_SUBSET");
        }

        // Target có thể đã có thành viên. Không gộp vào target
        // nếu việc chuyển tạo một cặp cannot-link trong nhóm mới.
        Set<SourceKey> newTargetGroup = membersOf(
            snapshot, toEntity);
        newTargetGroup.addAll(membersToMove);

        Set<SourceKey> remaining = new HashSet<>(oldGroup);
        remaining.removeAll(membersToMove);
        for (CannotLink c : snapshot.verifiedCannotLinks()) {
            if (c.conflicts(newTargetGroup)
                    || c.conflicts(remaining)) {
                return blocked(snapshot,
                    "CANNOT_LINK_REMAINS_INSIDE_RESULT_GROUP");
            }
        }

        Map<SourceKey, String> moves = new HashMap<>();
        for (SourceKey key : membersToMove) {
            moves.put(key, toEntity);
        }
        return ready(snapshot, moves);
    }

    private static boolean commonPreflight(
        Snapshot s, long version,
        String from, String to,
        String evidenceRef, boolean approved
    ) {
        return s.referencesReady()
            && s.graphVersion() == version
            && s.activeMembership() != null
            && s.verifiedCannotLinks() != null
            && from != null && !from.isBlank()
            && to != null && !to.isBlank()
            && !from.equals(to)
            && evidenceRef != null && !evidenceRef.isBlank()
            && approved;
    }

    private static Set<SourceKey> membersOf(
        Snapshot s, String entityId
    ) {
        Set<SourceKey> result = new HashSet<>();
        for (var entry : s.activeMembership().entrySet()) {
            if (entry.getKey() != null
                    && Objects.equals(
                        entry.getKey().tenantId(), s.tenantId())
                    && entityId.equals(entry.getValue())) {
                result.add(entry.getKey());
            }
        }
        return result;
    }

    private static ChangePlan ready(
        Snapshot s, Map<SourceKey, String> moves
    ) {
        return new ChangePlan(
            Outcome.READY, "PLAN_VERIFIED",
            s.graphVersion(), Map.copyOf(moves),
            List.copyOf(moves.keySet()));
    }

    private static ChangePlan blocked(
        Snapshot s, String reason
    ) {
        return new ChangePlan(
            Outcome.BLOCKED, reason, s.graphVersion(),
            Map.of(), List.of());
    }

    private static ChangePlan unresolved(
        Snapshot s, String reason
    ) {
        return new ChangePlan(
            Outcome.INSUFFICIENT_DATA, reason,
            s.graphVersion(), Map.of(), List.of());
    }
}
```

### 12.1. Đọc đúng giới hạn của planner

- Planner chỉ kiểm **cấu trúc nhóm và các cannot-link đã được cung cấp**. Nó không tự xác minh registry, tài liệu pháp lý, chính sách bên ngoài, loại entity hay lifecycle. Caller phải đảm bảo snapshot đã đúng tenant, type và nguồn tham chiếu.
- `READY` nghĩa là **đã sẵn sàng tạo transaction theo những điều kiện mô hình hóa**, **không có nghĩa merge/split đã thành công**. Sau khi tạo plan, executor phải kiểm lại graph version/permissions/evidence trong transaction.
- Với split vào entity đã tồn tại, cần xác minh `toEntity` thực sự tồn tại và đúng grain. Ví dụ dùng membership để kiểm xung đột nhưng chưa có bảng danh sách entity có thể rỗng; tầng DB/FK và chính sách phải xử lý.
- Nếu một nhóm đang có cannot-link sai từ trước, thao tác split phải loại hết xung đột trong từng nhóm kết quả; planner ngăn plan còn xung đột nhưng **không tự tìm phương án tối ưu**.
- `Set<CannotLink>` không có TTL/scope hiệu lực trong code. Production cần `valid_from`, `valid_to`, registry scope và version, không dùng bằng chứng đã hết hiệu lực.
- Mẫu `record SourceKey` không đụng tới source attributes; đó là chủ đích giữ nguyên raw và chỉ đổi mapping.
- `List.copyOf(moves.keySet())` **không đảm bảo thứ tự ổn định** khi `moves` là `HashMap`; production nên sắp xếp theo tenant/source/record trước khi tạo payload/hash để idempotency có kết quả deterministic.
- Với split trường hợp chỉ có **một thành viên** và cần chuyển toàn bộ sang entity khác do relabel, ví dụ cố ý **chặn** vì đó là `REASSIGN`/rename, không phải chia một nhóm thành hai. Cần event type và policy riêng.

### 12.2. Sửa một lỗi cú pháp trước khi dùng

Trong các đoạn code production, tên biến và comment nên dùng tiếng Anh hoặc tiếng Việt thống nhất với coding standard; code Java ở trên không cần thư viện ngoài JDK 17. Để chạy thử, tạo snapshot bất biến, thêm `CannotLink` đã xác minh, gọi `planMerge`/`planSplit`, kiểm `outcome` và `reasonCode`. Không chạy plan lên DB chỉ để test hàm tính.

### 12.3. Ma trận ca kiểm thử

| Trường hợp | Kết quả kế hoạch mong đợi |
| --- | --- |
| Merge A+B, không có cannot-link, evidence/approval đủ, version đúng | `READY`, danh sách source records từ nhóm B chuyển vào A. |
| Merge A+B nhưng có `cannot-link(P101,F910)` đã xác minh | `BLOCKED`. |
| Merge khi graph version đã tăng từ 12 lên 13 | `BLOCKED` với stale graph. |
| Merge khi thiếu registry/source readiness | `BLOCKED` hoặc `INSUFFICIENT_DATA` theo policy preflight, không commit. |
| Split nhóm A thành A/B, di chuyển F910, kiểm remaining vs target không xung đột | `READY`. |
| Split chọn source record không thuộc A hiện tại | `BLOCKED`. |
| Split chọn toàn bộ thành viên A mà không để lại ai | `BLOCKED` trong chính sách split của ví dụ; cân nhắc REASSIGN. |
| Split để hai record cannot-link vẫn nằm cùng target B | `BLOCKED`. |
| Retry cùng decision/idempotency key đã áp | Executor trả “already applied” sau kiểm payload, **không áp thêm**. |

## 13. Downstream và cache: split phải sửa những gì?

Không thể chỉ kiểm bảng `identity_link_history` rồi tuyên bố sự cố đã được giải quyết. Một hệ thống MDM có thể phát kết quả đến nhiều nơi:

| Consumer | Ảnh hưởng của merge sai | Hành động sau split |
| --- | --- | --- |
| **Search index** | Kết quả tìm A chứa tên/địa chỉ của B. | Reindex các entity và aliases bị ảnh hưởng; invalidate cache có version. |
| **Báo cáo mua hàng** | Chi tiêu A và B bị cộng chung. | Tái tính aggregate trong phạm vi kỳ/version liên quan; đối soát số trước/sau. |
| **Dashboard vận hành** | Một entity hiển thị nhiều tài khoản khác nhau. | Refresh projections; không tự xóa account thật. |
| **Hệ thống quyền truy cập** | Dữ liệu B có thể bị hiển thị dưới A. | Ưu tiên kiểm quyền, chặn truy cập sai, rà soát audit theo policy. |
| **Kho dữ liệu sự kiện** | Các facts đã lưu `entity_id=E-A` dù origin thuộc B. | Giữ `source_record_id`, tái materialize theo mapping version hoặc ghi adjustment. |
| **Hệ thống tài chính** | Công nợ/limit hoặc giao dịch có thể bị suy ra từ entity gộp. | Chuyển owner xử lý bù trừ/đối soát; không tự xóa giao dịch đã ghi sổ. |
| **Model/feature store** | Features trộn A/B, có thể ảnh hưởng scoring. | Xác định training snapshots/features chịu tác động, invalidate/recompute nếu cần. |

### 13.1. Outbox, inbox và idempotent consumers

Sau khi transaction merge/split commit, outbox phát sự kiện:

```json
{
  "event_id": "EV-00042",
  "tenant_id": "T1",
  "decision_id": "DEC-20261210-00042",
  "event_type": "ENTITY_SPLIT_RECORDED",
  "graph_version": 13,
  "affected_entities": ["E-A", "E-B"],
  "moved_source_records": [
    {"source_system": "FINANCE", "source_record_id": "F910"}
  ]
}
```

Một consumer nên:

1. Ghi `event_id` vào **inbox dedup** có khóa duy nhất.
2. Kiểm event version không lùi; nếu nhận v13 trước v12, xử lý chính sách chờ/rebuild thay vì áp “last arrival wins”.
3. Chỉ recompute những dữ liệu chịu ảnh hưởng, dựa vào source key và mapping version.
4. Ghi `applied_graph_version`, checkpoint và checksum/số record đối soát.
5. Khi retry, không tạo aggregate adjustment hai lần hoặc gửi cùng hành động nghiệp vụ hai lần.
6. Nếu thiếu event, có đường **rebuild projection từ ledger/snapshot**.

**Exactly-once** trong broker không tự bảo đảm hiệu ứng ngoài broker được thực hiện đúng một lần. Cần idempotency ở database/API đích, transaction phù hợp và reconciliation.

### 13.2. Bản đồ redirect/alias có hiệu lực

Một client có thể lưu `E-B` cũ. Sau split cần chính sách:

- `E-B` có được khôi phục làm identity active hay không?
- Client truy vấn ID cũ **as-of version v12** phải nhận kết quả nào?
- Với truy vấn hiện tại, ID cũ có **một đích xác định** hay nhiều đích cần thêm context?
- Cache alias có TTL/version nào và có cơ chế invalidation khi split không?
- API có trả `mapping_version` và `resolved_from_id` để người dùng biết đang dùng dữ liệu nào không?

Không âm thầm đổi mọi redirect cũ thành E-A khi việc tách đã xác minh E-B là entity riêng.

## 14. Data quality: đo lỗi merge và khả năng tách lại

### 14.1. Không lấy số lần split làm toàn bộ chất lượng

Tỷ lệ split có thể thấp do hệ thống ít sai **hoặc** vì người dùng chưa có cơ chế phát hiện/duyệt lỗi. Ngược lại, số split tăng sau khi triển khai audit tốt có thể phản ánh **phát hiện thêm lỗi lịch sử**, không nhất thiết thuật toán hiện tại tệ hơn.

Các chỉ số nên được đọc cùng **cohort, thời gian quan sát, phạm vi, rule version và review coverage**:

| Metric | Đơn vị | Ghi chú |
| --- | --- | --- |
| `merge_decisions` | Quyết định merge trong cohort. | Không phải số bản ghi bị ảnh hưởng. |
| `verified_false_merges` | Số merge được chứng minh sai theo gold truth. | Có thể phát hiện nhiều ngày sau. |
| `false_merge_share_of_reviewed` | Verified false merges / merges đã review. | Chỉ đúng với tập được review; có thể bias. |
| `split_decisions` | Số quyết định split đã commit. | Một split có thể sửa nhiều merge sai. |
| `source_records_reassigned` | Số source keys được chuyển. | Không dùng `COUNT(*)` trên history để thay số source. |
| `affected_fact_rows` | Số fact bị ảnh hưởng bởi mapping sai. | Có thể lớn hơn số source records rất nhiều. |
| `unresolved_identity_links` | Liên kết đang chờ xác minh. | Có owner, tuổi chờ và SLA. |
| `cannot_link_conflicts` | Số nhóm active chứa cặp không được link. | Bằng chứng must-link/cannot-link cần version. |
| `current_link_uniqueness_violations` | Source record có >1 current link. | Theo đúng entity grain và scope. |
| `lineage_coverage` | Output có đủ source evidence/version / output cần kiểm. | Để hỗ trợ split và audit. |
| `downstream_correction_coverage` | Consumer quan trọng áp bản sửa / consumer bị ảnh hưởng. | Không đồng nghĩa mọi transaction nghiệp vụ đã hoàn tác. |
| `time_to_detect` | Từ merge sai đến phát hiện có chứng cứ. | Không dùng detection time làm event time. |
| `time_to_recover` | Từ xác nhận incident đến các điều kiện khắc phục đã đạt. | Cần định nghĩa tiêu chí đóng. |

### 14.2. Ví dụ tính mẫu số và coverage

Giả sử trong tháng có **200 quyết định merge**, 120 được review độc lập:

- 105 quyết định được xác nhận đúng.
- 15 được xác nhận là merge sai.
- 80 quyết định **chưa được review đủ**.

```text
review_coverage = (105 + 15) / 200 = 60%
false_merge_share_among_reviewed = 15 / 120 = 12.5%
confirmed_false_merge_lower_bound = 15 / 200 = 7.5%
possible_false_merge_upper_bound = (15 + 80) / 200 = 47.5%
```

Các cận này là **kịch bản logic đối với cohort 200 merge**, không phải khoảng tin cậy thống kê. Nếu 80 merge chưa review được chọn theo rủi ro khác nhóm đã review, **12,5% không đại diện** cho toàn bộ 200 merge. Không được tự chuyển “chưa có report sai” thành “merge đúng”.

Trong 15 merge sai, có 12 quyết định split đã thực hiện:

```text
resolved_incidents = 12
confirmed_false_merges = 15
split_action_coverage = 12 / 15 = 80%
```

**Đây chưa phải recovery coverage**, vì có thể consumer chưa cập nhật; một split cũng có thể sửa nhiều merge hoặc một merge cần nhiều split. Muốn đo đầy đủ, dùng số **incident cần khắc phục** và tiêu chí đã đối soát downstream theo từng incident.

### 14.3. Precision/recall của bộ quyết định merge

Khi có tập cặp được gán nhãn độc lập:

```text
TP = dự đoán cùng thực thể và đúng là cùng thực thể
FP = dự đoán cùng thực thể nhưng thực tế khác thực thể
FN = bỏ sót cặp cùng thực thể thật
TN = dự đoán khác và thực tế khác

precision = TP / (TP + FP)
recall = TP / (TP + FN)
```

**False merge** thường là FP về danh tính, nhưng một **quyết định merge** có thể gộp nhiều record và nhiều cặp, nên không được đồng nhất số `false_merge_decisions` với `FP pair count` nếu chưa quy đổi cùng đơn vị đo. Ngoài ra, blocking có thể bỏ sót các match thật trước khi scoring; phải kiểm **candidate recall** trên tập truth phù hợp.

### 14.4. P/F/U/N/A cho các rule DATA_QUALITY

| Rule | `PASS` | `FAIL` | `INSUFFICIENT_DATA` | `NOT_APPLICABLE` |
| --- | --- | --- | --- | --- |
| `ACTIVE_LINK_UNIQUENESS` | Một current link/record theo policy. | Hai link current được xác nhận sai. | Chưa xác minh scope/key/version. | Record loại không cần entity link. |
| `MERGE_EVIDENCE_REQUIRED` | Có approval và chứng cứ theo contract. | Merge đã commit thiếu chứng cứ bắt buộc. | Evidence service chưa sẵn sàng. | Event không phải merge. |
| `NO_VERIFIED_CANNOT_LINK_IN_ENTITY` | Không có xung đột trong nhóm với nguồn reference đủ. | Có cannot-link verified còn hiệu lực trong cùng entity. | Reference chưa đầy đủ. | Nhóm không thuộc phạm vi rule. |
| `GOLDEN_LINEAGE_VALID` | Thuộc tính có provenance nguồn hợp lệ theo mapping version. | Dùng thuộc tính từ record ngoài nhóm sai policy. | Thiếu snapshot/lineage version. | Không có thuộc tính golden áp dụng. |
| `SPLIT_DOWNSTREAM_RECONCILED` | Các consumer bắt buộc đã áp phiên bản sửa và đối soát. | Sau hạn có bằng chứng consumer chưa sửa/ra sai. | Chưa tới hạn hoặc thiếu checkpoint. | Không có consumer bị ảnh hưởng. |

Rule chạy bị timeout là **`execution_status=FAILED`**, không được tự gán tất cả cặp `PASS` hoặc `FAIL` về chất lượng. Trạng thái chất lượng phải có **phạm vi và bằng chứng**; một reference catalog chưa ready có thể khiến rule `INSUFFICIENT_DATA`, nhưng rule **telemetry/heartbeat SLA** vẫn có thể `FAIL` riêng.

## 15. Giám sát, vận hành và xử lý sự cố

### 15.1. Chính sách severity

| Tình huống | Mức xử lý được cân nhắc | Hành động |
| --- | --- | --- |
| Candidate tên giống, chưa có verified ID | Review theo SLA phù hợp. | Không tự merge hoặc sửa khóa. |
| Merge làm lộ dữ liệu giữa hai tenant/pháp nhân | Sự cố ưu tiên cao. | Chặn truy cập/auto-merge nhóm, kiểm quyền và audit; escalations theo chính sách. |
| Merge sai làm lệch báo cáo chi tiêu | Sửa mapping có audit và restatement. | Khoanh vùng kỳ/source, báo owner báo cáo và đối soát. |
| Split đã commit nhưng consumer vẫn ở version cũ | Sự cố propagation. | Retry outbox/inbox, rebuild projection, kiểm checkpoint. |
| Chưa xác minh thành viên sau merge | Chưa đủ dữ liệu đánh giá. | Đánh dấu U, bổ sung evidence, giữ record gốc và recheck. |
| Graph version thay đổi trong lúc reviewer duyệt | Decision stale. | Hủy plan cũ và xem lại state, không áp kế hoạch mù. |

### 15.2. Một quy trình incident có khả năng đóng

1. **Detect:** xác nhận bằng chứng merge sai, không dựa một similarity score.
2. **Contain:** dừng auto-merge nhóm, giảm nguy cơ ảnh hưởng tiếp, kiểm quyền truy cập nếu cần.
3. **Assess:** xác định source keys, graph versions, golden attributes, consumers và fact cohorts chịu ảnh hưởng.
4. **Approve:** có người chịu trách nhiệm phê duyệt split/reassignment và compensation plan.
5. **Execute:** transaction ledger + projection; publish outbox event.
6. **Reconcile:** kiểm current links, cannot-link, lineage, consumer versions, số fact và báo cáo chỉnh sửa.
7. **Prevent:** điều chỉnh rule, threshold, blocking, evidence requirement và kiểm regression theo nhãn truth.
8. **Close:** lưu evidence kết luận, thời điểm, owner, report và metric phục hồi.

Một incident chưa nên đóng nếu chỉ thấy **split record thành công** nhưng hệ thống phụ thuộc còn sử dụng mapping cũ. Ngược lại, một consumer không bị ảnh hưởng nên được đánh **`NOT_APPLICABLE` có bằng chứng**, không làm giảm tỷ lệ coverage vô cớ.

### 15.3. Dashboard drill-down

Hiển thị từ **tenant → entity group → decision → source keys → downstream consumer → reconciliation**. Mỗi điểm nên cho biết `graph_version`, trạng thái chốt, thời gian, reason code, source reference, số fact chịu ảnh hưởng và owner. Theo dõi:

- Số merge/split theo rule version và tháng.
- Quyết định thiếu evidence, missing source keys, false merges đã xác minh.
- Current link uniqueness và cannot-link conflicts.
- Review backlog và tuổi các trường hợp chưa đủ chứng cứ.
- Tỷ lệ lineage đầy đủ, latency propagation, consumer lag theo graph version.
- Các tài khoản/báo cáo cần restatement và trạng thái phê duyệt.
- Tỷ lệ nguồn đến đúng hạn/đủ theo manifest để không kết luận match quá sớm.

## 16. Bài thực hành có lời giải

### Bài 1 — Theo dõi lịch sử merge và split

Ở tenant T1, ban đầu:

```text
graph_version = 10
E-A: P101, F909
E-B: F910
```

Lúc 03/12, quyết định `MERGE E-B -> E-A` đưa graph lên v11. Lúc 05/12, nguồn kho thêm `W551` vào E-A (v12). Lúc 10/12, phát hiện F910 là pháp nhân B.

**Yêu cầu:** có thể hoàn tác merge v11 bằng cách chuyển **mọi** bản ghi được thêm sau v10 sang E-B không?

**Đáp án:** Không. `W551` được thêm sau merge nhưng không nhất thiết thuộc B. Phải xác minh từng source record, lập kế hoạch phân nhóm dựa trên evidence hiện tại và expected graph version v12. Quyết định `SPLIT` mới phải ghi record nào được chuyển, trường nào cần tính lại, lý do và impact; giữ event merge v11 trong ledger.

### Bài 2 — Valid time và recorded time

Hệ thống ghi merge sai ngày 03/12 và biết lỗi ngày 10/12. Reviewer kết luận F910 thực chất **chưa từng** thuộc E-A.

**Hỏi:** kết quả hai câu “ngày 05/12 hệ thống tin gì?” và “giờ đây ta hiểu đúng danh tính ngày 05/12 là gì?” có khác không?

**Đáp án:**

- Historical known-as-of 05/12: `F910 -> E-A`, vì merge v11 đã được publish.
- Corrected business truth cho 05/12: `F910 -> E-B`, nếu bằng chứng authoritative xác nhận B trong toàn kỳ.

Muốn hỗ trợ cả hai cần bitemporal model hoặc decision ledger + lưu snapshot đủ chi tiết. Một cột `valid_from` duy nhất không nhất thiết bảo toàn cả hai quan điểm.

### Bài 3 — Ràng buộc không được vi phạm

Một nhóm có `P101`, `F909`, `F910`; danh mục verified xác nhận `P101` và `F910` là **cannot-link**, còn `P101` và `F909` cùng pháp nhân.

**Hỏi:** có được giữ cả ba trong E-A nếu tên gần giống không?

**Đáp án:** Không. Cần tách F910 khỏi E-A, kiểm B có đúng loại và tenant. Quy tắc `NO_VERIFIED_CANNOT_LINK_IN_ENTITY` là `FAIL` khi reference đã đầy đủ và xung đột còn hiệu lực. Reviewer phải kiểm các cặp mới sau split để không tạo xung đột trong nhóm B.

### Bài 4 — Kiểm current links bằng SQL

Viết SQL tìm source records có **nhiều hơn một** active link và những source records không có link. Giải thích:

```sql
-- Nhóm có >1 link active
SELECT tenant_id, source_system, source_record_id, COUNT(*) AS n
FROM dq_identity.identity_link_history
WHERE valid_to IS NULL
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1;
```

**Đáp án bổ sung:** dùng `NOT EXISTS` từ `source_record_keys` hoặc `SELECT DISTINCT` source keys để tìm không có link (mục 11.2). Nhóm không có link chưa chắc là lỗi: có thể đang `UNRESOLVED` hoặc không thuộc phạm vi. Cần contract, SLA và nguồn kỳ vọng trước khi `FAIL`.

### Bài 5 — Version conflict và idempotency

Reviewer duyệt split trên `graph_version=12`. Trước khi job chạy, một worker khác thêm record mới, graph tăng lên v13. Job split cũ nhận lại cùng `idempotency_key` hai lần do retry.

**Đáp án:** không áp plan v12 lên v13 mà không review; phải đọc và kiểm version dưới transaction lock. Nếu decision đã commit, retry cùng idempotency key kiểm payload rồi trả trạng thái đã áp, không chèn link/ledger thêm. Nếu chưa commit và graph đã đổi, yêu cầu lập lại plan/có phê duyệt mới.

### Bài 6 — Chi phí ảnh hưởng và reconciliation

Merge sai E-B→E-A đã làm:

- Search cache sai cho 3 record.
- Báo cáo mua hàng sai cho 12.000 fact rows.
- 5 golden attributes chọn nhầm provenance từ B.

Sau split, bảng identity link đã đúng nhưng search cache vẫn ở v12 trong khi graph là v13.

**Hỏi:** incident đã đóng chưa? Chỉ số nào theo dõi?

**Đáp án:** Chưa. Cần invalidate/reindex cache, tái tính aggregate 12.000 fact rows thuộc scope, kiểm lại 5 golden attributes, lưu checkpoint `applied_graph_version` và kết quả đối soát từng consumer. Metric: `affected_fact_rows`, `lineage_coverage`, `downstream_correction_coverage`, `consumer_version_lag`, `time_to_recover`.

### Bài 7 — Mẫu số false merge

Trong một cohort có 200 merge, 120 được review độc lập, trong đó 15 merge sai. 80 chưa review.

```text
review_coverage = 120/200 = 60%
false_merge_share_reviewed = 15/120 = 12.5%
confirmed_lower_bound = 15/200 = 7.5%
possible_upper_bound = (15+80)/200 = 47.5%
```

**Hỏi:** báo false merge rate toàn hệ thống là 12,5% có đúng không?

**Đáp án:** Không nếu tập review không đại diện hoặc chưa kiểm toàn cohort. Báo tỷ lệ trên **đã review**, coverage, số trường hợp chưa review và phương pháp chọn mẫu. Cần đánh giá bias theo nguồn, entity type, score/threshold và mức độ ảnh hưởng.

### Bài 8 — Thiết kế event bù trừ

Thiết kế `SPLIT` cho `F910 -> E-B` có:

- `decision_id` mới, `compensates_decision_id` của MERGE cũ.
- `expected_graph_version`, `result_graph_version`.
- `before/after membership` cụ thể của F910.
- `evidence_ref`, reviewer/approval, `effective_at`, `decided_at`.
- `idempotency_key`, downstream affected consumers và `recheck_at`.

**Giải thích:** không xóa MERGE cũ khỏi ledger vì mất lịch sử ra quyết định và khiến không thể giải thích những báo cáo đã được tạo trước split.

### Bài 9 — Ghép nhầm bằng tính bắc cầu

A giống B với similarity 0,95, B giống C với similarity 0,95, nhưng A và C có verified legal registry IDs khác nhau.

**Hỏi:** có được lấy connected components từ cạnh điểm >0,9 rồi gộp A, B, C?

**Đáp án:** Không. Similarity không có tính bắc cầu của “cùng thực thể”. Cần verified links/cannot-links, đánh giá cả nhóm trước merge, versioned evidence và khả năng split/undo.

### Bài 10 — Phân biệt DQ outcome và trạng thái thực thi

| Trường hợp | Kết quả phù hợp |
| --- | --- |
| Split có đủ evidence, các link sau commit đúng, consumer đã áp version và đối soát | `PASS` cho từng rule tương ứng. |
| Merge được xác minh gộp hai pháp nhân khác nhau | `FAIL` rule identity correctness. |
| Candidate giống tên nhưng chưa có registry/reference | `INSUFFICIENT_DATA` đối với rule xác minh danh tính; không auto-merge. |
| Quan hệ tùy chọn không phát sinh cho loại record ngoài scope | `NOT_APPLICABLE` khi có căn cứ. |
| Job kiểm kết quả bị timeout | `execution_status=FAILED`, không tự gán DQ `FAIL` cho mọi link. |
| Outbox gửi thành công nhưng consumer chưa báo checkpoint | Chưa đủ evidence về propagation; theo dõi consumer SLA. |

### Bài 11 — Xây bộ kiểm thử Java

Với `IdentityChangePlanner`, hãy:

1. Tạo nhóm E-A gồm P101/F909 và E-B gồm F910; thử `planMerge(E-B,E-A)` khi không có cannot-link.
2. Thêm cannot-link P101/F910 và xác minh merge bị `BLOCKED`.
3. Tạo snapshot sai với graphVersion 13 nhưng expectedVersion 12, xác minh plan bị chặn.
4. Mô phỏng nhóm A đã chứa P101/F909/F910; thử split tập `{F910}` về E-B, kiểm `READY` sau xác minh.
5. Thử split một source key không thuộc A và thử chọn toàn bộ A; cả hai phải bị chặn theo policy ví dụ.
6. Kiểm một source key thuộc tenant T2 không bị chuyển bởi plan tenant T1; bổ sung guard nếu tập yêu cầu chứa key khác tenant.
7. Tạo payload deterministic bằng cách **sắp xếp source keys**, rồi xác minh retry cho cùng request tạo cùng digest.

**Lưu ý:** bước (6) đặc biệt quan trọng: trong production phải kiểm **mọi key của `membersToMove` thuộc tenant chính xác**, không chỉ dựa vào `containsAll` nếu snapshot đầu vào chưa được chứng thực.

## 17. Ghi nhớ

- **Không hợp nhất bằng cách xóa/gộp mất bản ghi gốc.** Giữ source keys, source versions và nguồn chứng cứ. Golden entity là một **projection có quản trị**, không phải nơi xóa bỏ lịch sử nguồn.
- Mọi `MERGE`/`SPLIT` cần **decision ledger append-only**, bằng chứng, actor/approval, `expected_graph_version`, danh sách thành viên và `idempotency_key`; sửa sai bằng **sự kiện bù trừ**, không xóa event cũ.
- Phải phân biệt **lịch sử đã biết lúc đó** và **lịch sử đã được chỉnh theo sự thật nghiệp vụ**. Truy vấn có thể cần recorded time và valid time; split có hiệu lực ngược đòi mô hình bitemporal hoặc replay thích hợp.
- Một split đúng về link **chưa đủ**: kiểm lại cannot-link, current/history uniqueness, golden attribute lineage, alias resolution, consumer checkpoints, báo cáo và bù trừ nghiệp vụ nếu có.
- Đo **false merge, review coverage, unresolved, graph conflicts, downstream correction, time-to-recover và arrival coverage** theo đúng grain/mẫu số; giữ `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` tách khỏi trạng thái thực thi.
- Đối sánh thực thể là một phần của **DATA_QUALITY**: kết hợp PostgreSQL, Java 17, dữ liệu tham chiếu, audit và pipeline để bảo vệ **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, không chỉ độ giống tên.
