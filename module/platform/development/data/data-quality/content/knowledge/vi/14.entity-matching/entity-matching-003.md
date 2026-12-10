# Đối sánh chính xác theo khóa và tổ hợp thuộc tính

## 1. Hai dòng giống nhau có thật sự nói về cùng một thực thể?

Một hệ thống **DATA_QUALITY** nhận dữ liệu chứng từ từ hai nguồn: **ERP** và **Kế toán đối tác**. Cả hai bên đều có dòng:

| Nguồn | Mã chứng từ nguồn | Mã chứng từ chung | Mã nhà phát hành | Ký hiệu | Số | Ngày phát hành |
|---|---|---|---|---|---|---|
| ERP | `erp-row-17` | `G-001` | `TAX01` | `AA26` | `000001` | 10/12/2026 |
| Đối tác | `partner-row-88` | `G-001` | `TAX01` | `AA26` | `000001` | 10/12/2026 |

Nếu `G-001` là **định danh dùng chung đã được xác minh**, đây có thể là một cặp đối sánh chính xác theo khóa. Nhưng nếu hai nguồn cùng có một số chứng từ `000001` thì **chỉ số chứng từ giống nhau chưa đủ**: các đơn vị phát hành khác nhau có thể sử dụng cùng một số, cùng một ngày.

Một tình huống khác: cả hai dòng đều có ký hiệu, số, ngày và nhà phát hành giống hệt, nhưng không có `G-001`. Khi đó hệ thống có thể so khớp theo **tổ hợp thuộc tính**, nếu chủ dữ liệu xác nhận tổ hợp ấy định danh duy nhất một chứng từ và đã kiểm tra không có nhiều ứng viên ở hai phía.

**Đối sánh chính xác (exact entity matching)** là kiểm tra các giá trị khóa hoặc một tổ hợp thuộc tính **bằng nhau theo một hợp đồng so sánh xác định** để đưa ra bằng chứng rằng hai bản ghi có thể thuộc cùng một thực thể. Nó khác đối sánh gần đúng (*fuzzy matching*): không sử dụng mức giống nhau của tên, khoảng cách chỉnh sửa hay điểm mô hình để tự quyết định.

Tuy nhiên, **“exact” mô tả phép so sánh, không bảo đảm danh tính thực tế**. Hai người có thể trùng họ tên và ngày sinh; hai doanh nghiệp có thể trùng tên thương mại; một số điện thoại có thể chuyển chủ. Nếu khóa không đủ mạnh, exact match vẫn có thể là **false positive**.

Trong module DATA_QUALITY, entity matching kết nối nhiều chiều chất lượng:

- **Đầy đủ:** khóa so khớp có đủ thành phần không?
- **Hợp lệ:** mã nhà phát hành, ngày, số và ID có đáp ứng contract không?
- **Nhất quán:** các thuộc tính của hai dòng đã ghép có mâu thuẫn không?
- **Duy nhất:** mỗi khóa tạo tối đa một ứng viên ở mỗi phía trong snapshot không?
- **Chính xác:** cặp đối sánh có được nguồn có thẩm quyền xác nhận không?
- **Kịp thời:** hai bên đã có snapshot hoàn chỉnh và cùng mốc thời gian chưa?

**Mục tiêu của bài:** xây dựng một phép đối sánh chính xác an toàn, không làm rơi bản ghi không khớp, không tự ghép nhiều–nhiều và không nhầm việc hai dòng trùng thuộc tính với việc hai thực thể chắc chắn đồng nhất.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **khóa tiếp nhận**, **khóa nguồn**, **định danh dùng chung đã xác minh** và **khóa nghiệp vụ tổ hợp**.
2. Chốt grain, phạm vi nguồn/tenant, snapshot, phiên bản chuẩn hóa và chính sách đối sánh.
3. Thiết kế rule **khớp theo khóa mạnh trước**, rồi **khớp theo tổ hợp thuộc tính khi đủ điều kiện**.
4. Xử lý `NULL`, chuỗi rỗng, số có số 0 đầu, duplicate, retry, fanout và kết quả nhập nhằng.
5. Viết **PostgreSQL** và **Java 17** để sinh cặp match một–một hoặc trả lý do không đối sánh.
6. Đo tỷ lệ match, ambiguous, coverage và chất lượng trên tập có nhãn; giám sát quality gate, quarantine và replay.

## 2. Grain và bốn loại khóa không được đánh đồng

Hợp đồng minh họa: mỗi bảng nguồn chứa **một biểu diễn của một chứng từ phát hành** ở snapshot đã chốt. Mỗi bên có thể lưu hàng nghìn chứng từ, nhưng một chứng từ logic không được có hai bản current cùng khóa ở một phía.

| Loại khóa | Ví dụ | Ý nghĩa | Có thể dùng match trực tiếp giữa hai nguồn? |
|---|---|---|---|
| **Khóa tiếp nhận** | `ingest_row_id = L01` | Nhận diện một receipt khi dữ liệu được nạp. | **Không**; nó chỉ thuộc pipeline và có thể đổi khi retry. |
| **Khóa bản ghi nguồn** | `erp_document_id = E123` | Chỉ định danh nội bộ một hệ thống. | Không, trừ khi có mapping giữa hai nguồn đã xác minh. |
| **Định danh dùng chung** | `shared_document_id = G-001` | Định danh toàn cục do một cơ chế đáng tin cấp. | **Có**, nếu hợp đồng chứng minh cùng namespace và tính duy nhất. |
| **Khóa tổ hợp** | `(tenant_id, issuer_tax_id, series, doc_number, issued_on)` | Tổ hợp các thuộc tính cùng xác định một đối tượng trong phạm vi đã duyệt. | **Có điều kiện**, khi đủ trường, đúng chuẩn và duy nhất. |

### 2.1. Khóa có hiệu lực trong phạm vi nào?

`invoice_number = '000001'` có thể lặp giữa các nhà phát hành, giữa các ký hiệu hoặc đơn vị nghiệp vụ. Cần làm rõ *phạm vi định danh*:

\[
\mathrm{CompositeKey}
= (\mathrm{tenant},\mathrm{issuer},\mathrm{series},
   \mathrm{documentNumber},\mathrm{issuedDate})
\]

Đây là **tổ hợp giả định phục vụ đào tạo**. Trong một hệ thống chứng từ thực, cấu trúc số chứng từ, tính duy nhất theo năm/ký hiệu/đơn vị phát hành và yêu cầu thời gian hiệu lực phải lấy từ contract của nguồn có thẩm quyền. Nếu hợp đồng khẳng định số/ký hiệu là duy nhất bất kể ngày, ngày phát hành có thể là **thuộc tính kiểm tra**, không phải thành phần khóa; việc thêm ngày vào khóa có thể làm một chứng từ bị đổi ngày không còn ghép được với bản gốc.

**Nguyên tắc:** mỗi trường thêm vào tổ hợp phải có **lý do định danh rõ**. Thêm nhiều thuộc tính không mặc nhiên tăng chất lượng: nó có thể giảm false match nhưng tăng missed match nếu một thuộc tính hợp lệ được sửa, đến muộn hoặc sai mapping.

### 2.2. Khóa nguồn không có nghĩa là khóa toàn cục

Nếu ERP có `document_id = 1001` và đối tác cũng có `document_id = 1001`, hai số này không đồng nghĩa cùng chứng từ. Chỉ sử dụng nếu:

- Hai bên dùng **cùng namespace** ID theo hợp đồng; hoặc
- Có một **crosswalk/mapping** đã được xác minh, ví dụ `(source_system, source_document_id) → shared_document_id`.

Khóa mapping phải duy nhất trong **thời gian hiệu lực** và phạm vi tenant. Một mapping cũ hoặc mâu thuẫn cần được kiểm tra riêng, không chọn ngẫu nhiên bằng `MAX`.

### 2.3. Khóa mạnh khác tổ hợp hỗ trợ đối sánh

Một định danh dùng chung đã được cấp và xác minh thường có **bằng chứng identity** mạnh hơn tên, địa chỉ hay số điện thoại. Nhưng nguồn có thể cấp sai hoặc nhân bản ID; cần kiểm tra uniqueness và provenance.

Tổ hợp như `(họ_tên, ngày_sinh, số_điện_thoại)` tuy trông chi tiết vẫn **không chắc định danh một người duy nhất**: số điện thoại có thể dùng chung/đổi chủ, tên trùng, ngày sinh nhập sai. Với dữ liệu cá nhân hoặc quyết định có hậu quả lớn, nên chỉ tạo **candidate để review**, không tự động hợp nhất hồ sơ.

Trong bài, chúng ta dùng **chứng từ có contract định danh tổ hợp đã được owner phê duyệt**, không suy rộng rằng mọi tổ hợp trùng nhau đều đủ cơ sở để tự động gộp thực thể.

## 3. Định nghĩa phép so sánh trước khi JOIN

Phép đối sánh chính xác đòi hỏi **equality semantics** nhất quán giữa SQL, Java và nguồn:

| Vấn đề | Ví dụ | Quy tắc cần xác định |
|---|---|---|
| **Kiểu dữ liệu** | Số chứng từ `000012` so với `12` | Là mã **text có số 0 đầu**, không tự ép integer. |
| **Hoa/thường** | `AA26` so với `aa26` | Chỉ đổi case khi namespace quy định không phân biệt. |
| **Unicode** | `Cà phê` dựng sẵn/phân rã | NFC có thể phù hợp cho tên; **mã ID** dùng quy tắc riêng. |
| **Khoảng trắng** | `"AA26 "` so với `"AA26"` | Không tự trim nếu mã có quy định chặt; ghi violation trước khi sửa. |
| **`NULL`** | Không biết issuer hay ngày | **Không** gộp hai giá trị thiếu làm “bằng nhau”. |
| **Placeholder** | `UNKNOWN`, `N/A` | Phải xử lý như thiếu/không hợp lệ theo policy; không match hai placeholder. |
| **Ngày/giờ** | `2026-12-10`, `2026-12-09T17:00Z` | Xác nhận business timezone và đơn vị ngày trước khi so. |
| **Định dạng số** | `1,000`, `1000.00` | Parse typed decimal theo locale/contract; tiền tệ và đơn vị phải khớp. |
| **Phiên bản** | ID được tái sử dụng sau hủy/đổi năm | Cần scope/version/effective time để tránh ghép nhầm. |

### 3.1. Không biến missing value thành khóa giả

Một anti-pattern nguy hiểm:

```sql
-- SAI: hai dòng thiếu mã bị biến thành cùng khóa 'UNKNOWN'.
ON COALESCE(l.issuer_tax_id, 'UNKNOWN')
 = COALESCE(r.issuer_tax_id, 'UNKNOWN')
```

Trong SQL, `NULL = NULL` không trả `TRUE` mà là `UNKNOWN` theo logic ba giá trị. Điều này không có nghĩa nên thay null bằng placeholder để ép hai bản không biết khóa thành một cặp match.

Với composite matching, mọi thành phần **bắt buộc** phải có giá trị đạt validity: thiếu một trường → `INELIGIBLE_KEY`, không tạo cặp exact match. Nếu nghiệp vụ có thành phần tùy chọn, phải công bố **một rule tổ hợp khác** và chứng minh uniqueness của rule đó; không tự động bỏ qua cột null.

### 3.2. Normalization phải theo trường và có version

Trước khi tạo key, xác nhận:

1. `tenant_id` và `issuer_tax_id` dùng mã được ban hành, kiểm tra allowlist và namespace.
2. `doc_series`, `doc_number` là text; bảo toàn số 0 đầu, dấu phân cách có ý nghĩa.
3. `issued_on` là kiểu `date` theo business timezone đã duyệt.
4. `shared_document_id` được kiểm tra provenance và uniqueness, không chỉ có regex đúng.
5. Nếu một nguồn biểu diễn khác cách viết nhưng contract cho phép chuẩn hóa, tạo **derived key** kèm `normalization_version`; luôn giữ raw.

**Đừng dùng NFC, NFKC, bỏ dấu, lowercase, trim hoặc bỏ ký tự vô hình như một chuỗi “làm sạch” chung cho mọi ID.** Hai mã khác nhau có thể bị biến thành một mã, gây false positive khó đảo ngược.

## 4. Hai cấp đối sánh: khóa dùng chung và tổ hợp nghiệp vụ

Trong bài, policy giả định được phê duyệt như sau:

**Cấp 1 — STRONG_ID**

- Dùng `(tenant_id, shared_document_id)` khi `shared_document_id` đã được xác minh, không trống và thuộc namespace dùng chung.
- ID không được trùng trong cùng phía của snapshot.
- Một cặp chỉ được chấp nhận khi có **đúng một dòng ERP** và **đúng một dòng đối tác** cho cùng key.
- Nếu ID có mặt nhưng không khớp, **không tự fallback sang tổ hợp khác** vì có nguy cơ gộp hai thực thể mang ID mâu thuẫn.

**Cấp 2 — APPROVED_COMPOSITE**

- Chỉ xét khi **hai phía đều không có `shared_document_id`**.
- Dùng `(tenant_id, issuer_tax_id, series, doc_number, issued_on)`.
- Tất cả thành phần phải hợp lệ và có mặt, dùng cùng policy chuẩn hóa/phiên bản.
- Phải có **đúng một ứng viên mỗi phía**.
- Chỉ tự động match nếu owner đã **chứng minh tổ hợp này có tính định danh** trong phạm vi đang xét; nếu chưa, kết quả là **`CANDIDATE_REVIEW`**, dù các thành phần bằng nhau hoàn toàn.

**Cấp hậu kiểm — ATTRIBUTE_CONSISTENCY**

Sau khi xác định *hai dòng thuộc cùng chứng từ*, so tiếp `currency_code`, `amount`, trạng thái và các thuộc tính cần thống nhất. Chúng có thể **mâu thuẫn dù identity đã match**.

Điều này tạo hai kết quả độc lập:

- `identity_status = MATCHED` hoặc `AMBIGUOUS`, `UNMATCHED`, `INELIGIBLE`.
- `attribute_consistency = PASS`, `FAIL` hoặc `NOT_EVALUATED`.

Nếu số tiền khác, đừng xóa kết quả identity và đừng gọi đó là hai chứng từ khác nhau chỉ vì một thuộc tính không khớp. Cần điều tra hệ thống nào ghi nhận hoặc làm tròn sai.

### 4.1. Một–một, một–nhiều, nhiều–nhiều

| Số bản ghi phía trái | Số bản ghi phía phải | Phân loại | Có được sinh cặp tự động? |
|---:|---:|---|---|
| 1 | 1 | `ONE_TO_ONE` | Có, nếu rule identity đạt. |
| 1 | 0 | `UNMATCHED_LEFT` | Không. |
| 0 | 1 | `UNMATCHED_RIGHT` | Không. |
| 2 | 1 | `AMBIGUOUS_LEFT` | Không; có thể do retry, duplicate hoặc nhiều thực thể. |
| 1 | 2 | `AMBIGUOUS_RIGHT` | Không. |
| 2 | 2 | `MANY_TO_MANY` | Không; JOIN thô sinh **4 cặp** và phóng đại số liệu. |
| 0 | 0 | Không có nhóm quan sát | Phải đối chiếu manifest/expected keys. |

Một trường hợp “2 lần nhận cùng event ID, payload giống nhau” có thể được **dedupe idempotent** trước khi match nếu đã chứng minh là retry. Một trường hợp “2 bản khác ID nhưng trông giống nhau” chưa đủ cơ sở để lấy `MIN(row_id)` và loại bớt. Phải ghi nguyên nhân **duplicate/ambiguous**.

### 4.2. Không dùng `INNER JOIN` làm báo cáo toàn bộ

`INNER JOIN` loại mọi dòng không có đối tác, khiến match rate và completeness trông tốt giả tạo. Đối soát cần biết:

- Cặp đã match một–một.
- Bản ghi chỉ có ở trái/phải.
- Khóa không hợp lệ/chưa đủ dữ liệu.
- Khóa trùng một/mỗi phía.
- Nhóm không xuất hiện ở **cả hai** nhưng manifest cho biết phải có.

Trong thực hành có thể dùng `FULL OUTER JOIN` sau khi đã gom và kiểm tra cardinality, hoặc dùng `UNION ALL` hai phía rồi `GROUP BY` cùng match key. **Không** JOIN hai bảng raw trực tiếp rồi đếm các cặp sinh ra là số thực thể.

## 5. Bộ ví dụ: 8 bản ghi ERP và 8 bản ghi đối tác

Giả sử một snapshot `S-001`, tất cả thuộc `tenant_id = T1`, cùng ngày `2026-12-10` và tiền tệ VND. Định danh dùng chung `G001`, `G002`, `G008`, `G009` đã được cấp/phê duyệt trong bài; mọi composite được dùng theo contract giả định ở mục 4.

| Hàng | Phía | Shared ID | Issuer | Series | Số | Số tiền | Ý nghĩa |
|---|---|---|---|---|---|---:|---|
| `L01` | ERP | `G001` | TAX01 | AA26 | 000001 | 100 | Match strong với R01. |
| `L02` | ERP | `G002` | TAX01 | AA26 | 000002 | 200 | Match strong với R02; tiền khác. |
| `L03` | ERP | — | TAX01 | AA26 | 000003 | 300 | Match composite với R03. |
| `L04` | ERP | — | TAX01 | AA26 | 000004 | 400 | Cùng key với L05, gây ambiguous. |
| `L05` | ERP | — | TAX01 | AA26 | 000004 | 400 | Trùng key phía trái; chưa xác định retry. |
| `L06` | ERP | — | TAX01 | AA26 | 000006 | 600 | Một trái, hai phải. |
| `L07` | ERP | — | TAX01 | AA26 | **NULL** | 700 | Thiếu một thành phần composite. |
| `L08` | ERP | `G008` | TAX01 | AA26 | 000008 | 800 | Không có shared ID ở phía phải. |
| `R01` | Đối tác | `G001` | TAX01 | AA26 | 000001 | 100 | Match L01. |
| `R02` | Đối tác | `G002` | TAX01 | AA26 | 000002 | **220** | Identity match, tiền lệch L02. |
| `R03` | Đối tác | — | TAX01 | AA26 | 000003 | 300 | Match composite L03. |
| `R04` | Đối tác | — | TAX01 | AA26 | 000004 | 400 | Một phải, hai trái. |
| `R05` | Đối tác | — | TAX01 | AA26 | 000006 | 600 | Cùng key R06. |
| `R06` | Đối tác | — | TAX01 | AA26 | 000006 | 600 | Trùng key phía phải; chưa biết retry. |
| `R07` | Đối tác | — | TAX02 | BB26 | 000007 | 700 | Không có counterpart ERP. |
| `R08` | Đối tác | `G009` | TAX01 | AA26 | 000009 | 900 | Không có counterpart ERP. |

Tất cả các dòng có `issued_on = 2026-12-10`. Ví dụ sử dụng các mã giản lược như `TAX01`, không phải dữ liệu đăng ký thuế hoặc chứng từ thật.

### 5.1. Kết quả đúng ở cấp nhóm khóa

| Nhóm | Trái | Phải | Identity result | Attribute result |
|---|---|---|---|---|
| Strong `G001` | L01 | R01 | **MATCHED_STRONG** | `PASS` (100 = 100). |
| Strong `G002` | L02 | R02 | **MATCHED_STRONG** | **FAIL** (200 ≠ 220). |
| Composite `TAX01/AA26/000003/10-12` | L03 | R03 | **MATCHED_COMPOSITE** | `PASS`. |
| Composite `…/000004/…` | L04, L05 | R04 | **AMBIGUOUS_LEFT** | `NOT_EVALUATED`. |
| Composite `…/000006/…` | L06 | R05, R06 | **AMBIGUOUS_RIGHT** | `NOT_EVALUATED`. |
| Strong `G008` | L08 | — | **UNMATCHED_LEFT** | `NOT_EVALUATED`. |
| Composite `TAX02/BB26/000007/…` | — | R07 | **UNMATCHED_RIGHT** | `NOT_EVALUATED`. |
| Strong `G009` | — | R08 | **UNMATCHED_RIGHT** | `NOT_EVALUATED`. |
| **Khóa không hợp lệ** | L07 | — | **INELIGIBLE_KEY** | `NOT_EVALUATED`. |

**Kết quả tổng hợp:**

- **16** raw records: 8 trái + 8 phải.
- **15** records đủ điều kiện lập match key; **1** record thiếu trường (`L07`).
- **8 nhóm khóa hợp lệ**: 3 nhóm match một–một, 2 nhóm ambiguous, 3 nhóm unmatched.
- **3 cặp matched** (6 records): 2 cặp không lệch amount, 1 cặp **identity match nhưng attribute FAIL**.
- Hai nhóm ambiguous chứa tổng cộng **6 records**. Không được sinh cặp tự động cho chúng.
- Ba nhóm unmatched chứa **3 records**. Không có bằng chứng counterpart tương ứng.

Do đó **tỷ lệ nhóm có cặp match** trong 8 nhóm hợp lệ là `3/8 = 37,5%`; **tỷ lệ nhóm ambiguous** là `2/8 = 25%`. **Tỷ lệ bản ghi có key đủ điều kiện** = `15/16 = 93,75%`. Những tỷ lệ này đo các khía cạnh **khác nhau**, không được gán chung nhãn “độ chính xác đối sánh”.

### 5.2. Không lấy số cặp JOIN thô làm số match

Với key `000004`: hai trái và một phải tạo **2 dòng kết quả khi INNER JOIN raw**, nhưng chưa có cặp nào được chứng nhận một–một.

Với key `000006`: một trái và hai phải cũng tạo **2 dòng JOIN**. Nếu cả hai phía có hai dòng, `2 × 2 = 4` dòng JOIN. Từ bốn dòng kỹ thuật không thể kết luận có bốn chứng từ được ghép đúng.

Mọi quyết định chính thức phải dựa trên **số ứng viên phía trái và phía phải**, không dựa trên số hàng JOIN được tạo ra.

## 6. Thuật toán đối sánh xác định theo hai cấp

```mermaid
flowchart TD
    A["ERP + Partner + expected manifest"] --> B["Chốt snapshot/cutoff, schema, key policy"]
    B --> C["Validation + source event dedupe đã xác minh"]
    C --> D{"Có shared ID hợp lệ?"}
    D -->|Có| E["STRONG_ID: tenant + shared_document_id"]
    D -->|Không| F{"Composite đủ và được phê duyệt?"}
    F -->|Có| G["COMPOSITE: tenant + issuer + series + no + date"]
    F -->|Không| H["INELIGIBLE_KEY / candidate review"]
    E --> I["Gom key, đếm ứng viên từng phía"]
    G --> I
    I --> J{"Cardinality 1:1?"}
    J -->|Có| K["MATCHED identity"]
    J -->|Không| L["AMBIGUOUS hoặc UNMATCHED"]
    K --> M["Hậu kiểm amount, currency, status"]
    M --> N["Identity result + DQ results + lineage"]
    H --> N
    L --> N
    N --> O["Quality gate, metrics, quarantine/replay"]
```

### 6.1. Trình tự bắt buộc trước khi match

1. **Chọn một snapshot của từng phía**: không dùng lẫn raw CDC nhiều phiên bản với bảng current; khóa các mốc `as_of`, `knowledge_cutoff` và `source_release`.
2. **Kiểm tra khóa kỹ thuật**: `ingest_row_id` có mặt và duy nhất trong phạm vi phía/batch; không coi ID receipt là business ID.
3. **Phân giải retry thực sự**: cùng `(source,event_id)` và payload logic giống nhau có thể idempotent dedupe; cùng ID nhưng payload khác nhau phải báo lỗi.
4. **Validation và normalize** theo từng loại khóa, dùng chung policy version hai nguồn; không dùng NULL/sentinel làm giá trị match.
5. **Chọn match method** đúng policy: STRONG trước; COMPOSITE chỉ khi **không có STRONG ID** và các trường đều hợp lệ.
6. **Gom nhóm, đếm cardinality** cả hai phía trước khi chọn một cặp.
7. **Match một–một hoặc giữ trạng thái ambiguous/unmatched**, không chọn tùy tiện dựa trên row ID nhỏ nhất hay amount gần nhất.
8. **Đối soát thuộc tính sau identity match**, tạo kết quả quality rule riêng.
9. **So expected population** để biết bản ghi thiếu cả hai phía và độ bao phủ; lưu lineage và reason code.

### 6.2. Khi hai nguồn dùng ID mạnh mâu thuẫn với composite

Giả sử ERP khai `shared_document_id = G001`, đối tác khai `G888` nhưng cả hai có issuer/series/number/date giống nhau. **Không** ép hai dòng thành match composite vì ID mạnh đã bất đồng.

Các hướng xử lý:

- `IDENTIFIER_CONFLICT` và quarantine/review.
- Kiểm tra hệ thống đăng ký ID chung, mapping version hoặc dữ liệu bị tái sử dụng.
- Chỉ chuyển sang rule fallback được phê duyệt **khi policy nêu rõ ngoại lệ** và có bằng chứng.

Việc nhiều thuộc tính giống nhau có thể là tín hiệu hỗ trợ điều tra, **không thay thế** ID chung đã xác minh mà không có quy trình phê duyệt.

## 7. PostgreSQL: đối sánh 8 + 8 bản ghi bằng SQL chạy độc lập

Truy vấn sau dùng `VALUES` làm dữ liệu giả lập, chia hai phía thành các nhóm theo **phương pháp khớp** và **khóa tương ứng**, rồi mới phân loại một–một, ambiguous, unmatched và key thiếu. Không có bước JOIN raw nhiều–nhiều.

### 7.1. Mẫu dữ liệu và cách lập key

Trong mẫu, ký hiệu `L` đại diện ERP, `R` đại diện đối tác. `shared_id` đã qua xác minh nguồn và namespace; mã issuer, series và number đã được canonical hóa theo **một contract có version**. `amount` là số thập phân chính xác, không dùng floating point.

```sql
WITH
input_rows(
    side, row_id, tenant_id, shared_id,
    issuer, series, document_number, issued_on,
    amount, currency
) AS (
    VALUES
      ('L','L01','T1','G001','TAX01','AA26','000001',
       DATE '2026-12-10',100::numeric,'VND'),
      ('L','L02','T1','G002','TAX01','AA26','000002',
       DATE '2026-12-10',200::numeric,'VND'),
      ('L','L03','T1',NULL::text,'TAX01','AA26','000003',
       DATE '2026-12-10',300::numeric,'VND'),
      ('L','L04','T1',NULL::text,'TAX01','AA26','000004',
       DATE '2026-12-10',400::numeric,'VND'),
      ('L','L05','T1',NULL::text,'TAX01','AA26','000004',
       DATE '2026-12-10',400::numeric,'VND'),
      ('L','L06','T1',NULL::text,'TAX01','AA26','000006',
       DATE '2026-12-10',600::numeric,'VND'),
      ('L','L07','T1',NULL::text,'TAX01','AA26',NULL::text,
       DATE '2026-12-10',700::numeric,'VND'),
      ('L','L08','T1','G008','TAX01','AA26','000008',
       DATE '2026-12-10',800::numeric,'VND'),
      ('R','R01','T1','G001','TAX01','AA26','000001',
       DATE '2026-12-10',100::numeric,'VND'),
      ('R','R02','T1','G002','TAX01','AA26','000002',
       DATE '2026-12-10',220::numeric,'VND'),
      ('R','R03','T1',NULL::text,'TAX01','AA26','000003',
       DATE '2026-12-10',300::numeric,'VND'),
      ('R','R04','T1',NULL::text,'TAX01','AA26','000004',
       DATE '2026-12-10',400::numeric,'VND'),
      ('R','R05','T1',NULL::text,'TAX01','AA26','000006',
       DATE '2026-12-10',600::numeric,'VND'),
      ('R','R06','T1',NULL::text,'TAX01','AA26','000006',
       DATE '2026-12-10',600::numeric,'VND'),
      ('R','R07','T1',NULL::text,'TAX02','BB26','000007',
       DATE '2026-12-10',700::numeric,'VND'),
      ('R','R08','T1','G009','TAX01','AA26','000009',
       DATE '2026-12-10',900::numeric,'VND')
),
classified AS (
    SELECT r.*,
        CASE
            WHEN tenant_id IS NULL OR BTRIM(tenant_id) = ''
                THEN 'INELIGIBLE'
            WHEN shared_id IS NOT NULL
             AND BTRIM(shared_id) <> ''
                THEN 'STRONG'
            WHEN shared_id IS NOT NULL
                THEN 'INELIGIBLE'
            WHEN issuer IS NULL OR BTRIM(issuer) = ''
              OR series IS NULL OR BTRIM(series) = ''
              OR document_number IS NULL
              OR BTRIM(document_number) = ''
              OR issued_on IS NULL
                THEN 'INELIGIBLE'
            ELSE 'COMPOSITE'
        END AS method
    FROM input_rows AS r
),
keyed AS (
    SELECT
        c.*,
        CASE WHEN method = 'STRONG'
            THEN shared_id END AS strong_key,
        CASE WHEN method = 'COMPOSITE'
            THEN issuer END AS issuer_key,
        CASE WHEN method = 'COMPOSITE'
            THEN series END AS series_key,
        CASE WHEN method = 'COMPOSITE'
            THEN document_number END AS number_key,
        CASE WHEN method = 'COMPOSITE'
            THEN issued_on END AS date_key
    FROM classified AS c
    WHERE method <> 'INELIGIBLE'
),
key_groups AS (
    SELECT
        method, tenant_id, strong_key,
        issuer_key, series_key, number_key, date_key,
        COUNT(*) FILTER (WHERE side = 'L') AS left_count,
        COUNT(*) FILTER (WHERE side = 'R') AS right_count,
        ARRAY_AGG(row_id ORDER BY row_id)
            FILTER (WHERE side = 'L') AS left_rows,
        ARRAY_AGG(row_id ORDER BY row_id)
            FILTER (WHERE side = 'R') AS right_rows,
        MAX(amount) FILTER (WHERE side = 'L') AS left_amount,
        MAX(amount) FILTER (WHERE side = 'R') AS right_amount,
        MAX(currency) FILTER (WHERE side = 'L') AS left_currency,
        MAX(currency) FILTER (WHERE side = 'R') AS right_currency
    FROM keyed
    GROUP BY
        method, tenant_id, strong_key,
        issuer_key, series_key, number_key, date_key
),
group_results AS (
    SELECT
        method, tenant_id,
        CASE WHEN method = 'STRONG'
            THEN strong_key
            ELSE CONCAT_WS('/',
                issuer_key, series_key, number_key, date_key::text)
        END AS match_key_label,
        left_count, right_count, left_rows, right_rows,
        CASE
            WHEN left_count > 1 AND right_count > 1
                THEN 'AMBIGUOUS_BOTH'
            WHEN left_count > 1 THEN 'AMBIGUOUS_LEFT'
            WHEN right_count > 1 THEN 'AMBIGUOUS_RIGHT'
            WHEN left_count = 0 THEN 'UNMATCHED_RIGHT'
            WHEN right_count = 0 THEN 'UNMATCHED_LEFT'
            WHEN method = 'STRONG' THEN 'MATCHED_STRONG'
            ELSE 'MATCHED_COMPOSITE'
        END AS identity_status,
        CASE
            WHEN left_count <> 1 OR right_count <> 1
                THEN 'NOT_EVALUATED'
            WHEN left_amount IS NULL OR right_amount IS NULL
              OR left_currency IS NULL OR right_currency IS NULL
                THEN 'NOT_EVALUATED'
            WHEN left_currency = right_currency
             AND left_amount = right_amount THEN 'PASS'
            ELSE 'FAIL'
        END AS attribute_outcome
    FROM key_groups
)
SELECT
    method, tenant_id, match_key_label,
    left_count, right_count, left_rows, right_rows,
    identity_status, attribute_outcome
FROM group_results

UNION ALL

SELECT
    'INELIGIBLE' AS method,
    tenant_id,
    row_id AS match_key_label,
    CASE WHEN side = 'L' THEN 1::bigint ELSE 0::bigint END,
    CASE WHEN side = 'R' THEN 1::bigint ELSE 0::bigint END,
    CASE WHEN side = 'L' THEN ARRAY[row_id]::text[] END,
    CASE WHEN side = 'R' THEN ARRAY[row_id]::text[] END,
    'INELIGIBLE_KEY' AS identity_status,
    'NOT_EVALUATED' AS attribute_outcome
FROM classified
WHERE method = 'INELIGIBLE'
ORDER BY method, match_key_label;
```

Truy vấn trả **9 dòng kết quả**: tám nhóm khóa hợp lệ và một dòng không đủ điều kiện `L07`. Ba nhóm match một–một là `G001`, `G002`, `TAX01/AA26/000003/2026-12-10`; nhóm `G002` có `attribute_outcome = FAIL` vì 200 khác 220.

**Đọc đúng các phép gom:**

1. `GROUP BY` theo **method + tenant + các thành phần key**. STRONG không được gộp với COMPOSITE dù cùng một số trường khác; cách này đảm bảo không fallback tự động khi có shared ID.
2. `COUNT(*) FILTER (WHERE side = 'L'/'R')` là số ứng viên logic **sau khi đã chuẩn hóa snapshot và dedupe retry**, không nhất thiết là số receipt raw.
3. `ARRAY_AGG(row_id ...)` giữ toàn bộ ID ứng viên để điều tra; không tự chọn `MIN(row_id)` khi có hai ứng viên.
4. `MAX(amount)` chỉ là phép lấy giá trị để kiểm tra hậu match **khi count của mỗi phía bằng 1**. Với nhóm ambiguous, `attribute_outcome = NOT_EVALUATED`, không chứng nhận amount bằng nhau từ `MAX`.
5. `CONCAT_WS` chỉ dùng tạo **nhãn hiển thị** cho nhóm composite. Khóa thật của `GROUP BY` vẫn gồm các **cột đã định kiểu**, không ghép chuỗi không escape để làm khóa duy nhất.
6. `issued_on` ở dạng `date`; `document_number` vẫn là `text` giữ số 0 đầu. Không dùng `CAST(document_number AS integer)` để match.
7. Trong bài, nhóm `COMPOSITE` được công nhận vì **giả định đã có contract định danh được phê duyệt**. Nếu chưa xác minh điều này, đầu ra đúng phải là **`CANDIDATE_REVIEW`**, không `MATCHED_COMPOSITE`.

### 7.2. Tại sao không dùng `FULL JOIN` raw ngay từ đầu?

Thử đối chiếu `L04/L05` với `R04` bằng:

```sql
-- KHÔNG dùng để chứng nhận matching khi key chưa duy nhất!
SELECT l.row_id, r.row_id
FROM raw_left AS l
JOIN raw_right AS r
  ON l.tenant_id = r.tenant_id
 AND l.issuer = r.issuer
 AND l.series = r.series
 AND l.document_number = r.document_number
 AND l.issued_on = r.issued_on
WHERE l.document_number = '000004';
```

Nó tạo hai cặp `(L04,R04)` và `(L05,R04)`. **Không cặp nào được chấp nhận** trước khi giải quyết việc có hai bản cùng khóa phía trái. `FULL OUTER JOIN` cũng có thể gây fanout nếu JOIN trên khóa không duy nhất; vì vậy phải **pre-aggregate và kiểm tra cardinality** trước.

## 8. PostgreSQL: preflight trên bảng thực tế

Giả sử dữ liệu đã nạp vào:

```text
document_snapshot(
    run_id              text,
    side                text,       -- L=ERP, R=PARTNER
    ingest_row_id       text,
    source_system       text,
    source_event_id     text,
    tenant_id           text,
    shared_document_id  text,
    issuer_tax_id       text,
    document_series     text,
    document_number     text,
    issued_on           date,
    amount              numeric(18,2),
    currency_code       text,
    source_version      text
)
```

Một `run_id` phải tham chiếu **hai snapshot đã chốt có thời gian/phiên bản rõ**. Không chạy match trên hai luồng còn đang cập nhật liên tục rồi suy kết quả unmatched là lỗi thực thể. Nếu dùng dữ liệu CDC nhiều phiên bản, phải tạo tập **current logical records** và giải quyết retry/tombstone trước khi match.

### 8.1. Kiểm tra khóa tiếp nhận và dữ liệu bắt buộc

```sql
SELECT
    side, source_system,
    COUNT(*) AS receipts,
    COUNT(*) FILTER (
        WHERE ingest_row_id IS NULL
           OR BTRIM(ingest_row_id) = ''
           OR tenant_id IS NULL
           OR BTRIM(tenant_id) = ''
    ) AS missing_record_scope,
    COUNT(*) FILTER (
        WHERE shared_document_id IS NULL
          AND (
               issuer_tax_id IS NULL
            OR BTRIM(issuer_tax_id) = ''
            OR document_series IS NULL
            OR BTRIM(document_series) = ''
            OR document_number IS NULL
            OR BTRIM(document_number) = ''
            OR issued_on IS NULL
          )
    ) AS missing_match_key,
    COUNT(*) FILTER (
        WHERE shared_document_id IS NOT NULL
          AND BTRIM(shared_document_id) = ''
    ) AS blank_strong_id
FROM document_snapshot
WHERE run_id = :run_id
GROUP BY side, source_system;
```

**Lưu ý:** kết quả `missing_match_key` chỉ là profiling nhanh; chưa đủ điều kiện để công bố match. Còn phải kiểm tra allowlist của mã, tính đáng tin của shared ID, phiên bản mapping, tính hợp lệ của ngày và trạng thái snapshot. Một `shared_document_id` có nội dung nhưng **không thuộc namespace được phê duyệt** vẫn phải báo lỗi, không được coi mạnh chỉ vì khác null.

### 8.2. Phát hiện nhận nhiều lần và event ID mâu thuẫn

```sql
-- ingest_row_id phải duy nhất trong mỗi phía của run.
SELECT side, ingest_row_id, COUNT(*) AS receipts
FROM document_snapshot
WHERE run_id = :run_id
GROUP BY side, ingest_row_id
HAVING COUNT(*) > 1;

-- Cùng event ID nhưng hai payload logic không giống nhau.
SELECT
    side, source_system, source_event_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT (
        tenant_id, shared_document_id, issuer_tax_id,
        document_series, document_number, issued_on,
        amount, currency_code, source_version
    )) AS distinct_payloads
FROM document_snapshot
WHERE run_id = :run_id
  AND source_event_id IS NOT NULL
GROUP BY side, source_system, source_event_id
HAVING COUNT(DISTINCT (
    tenant_id, shared_document_id, issuer_tax_id,
    document_series, document_number, issued_on,
    amount, currency_code, source_version
)) > 1;
```

Nếu cùng event ID và cùng payload logic được nhận nhiều lần, có thể dedupe idempotent và giữ `receipt_count`. Nếu payload khác nhau, báo **`CONFLICTING_SOURCE_EVENT_ID`**, không chọn `MAX(ingested_at)` để che xung đột.

### 8.3. Phát hiện khóa mạnh trùng ngay trong một phía

```sql
SELECT
    side, tenant_id, shared_document_id,
    COUNT(*) AS candidate_count
FROM document_snapshot
WHERE run_id = :run_id
  AND shared_document_id IS NOT NULL
  AND BTRIM(shared_document_id) <> ''
GROUP BY side, tenant_id, shared_document_id
HAVING COUNT(*) > 1;
```

Điều kiện này nên chạy trên **tập logical current đã dedupe**, không phải raw receipts, nếu không retry có thể tạo báo động “duplicate entity” giả. Khi có hai candidate trong cùng một phía, phải điều tra trước khi match một–một.

### 8.4. Dấu hiệu ID mạnh xung đột trên cùng tổ hợp thuộc tính

Nếu hai dòng có composite bằng nhau nhưng shared ID khác nhau, đó là **tín hiệu điều tra**:

```sql
SELECT
    tenant_id, issuer_tax_id, document_series,
    document_number, issued_on,
    COUNT(DISTINCT shared_document_id)
        AS distinct_strong_ids
FROM document_snapshot
WHERE run_id = :run_id
  AND shared_document_id IS NOT NULL
  AND BTRIM(shared_document_id) <> ''
  AND issuer_tax_id IS NOT NULL
  AND document_series IS NOT NULL
  AND document_number IS NOT NULL
  AND issued_on IS NOT NULL
GROUP BY
    tenant_id, issuer_tax_id, document_series,
    document_number, issued_on
HAVING COUNT(DISTINCT shared_document_id) > 1;
```

Không tự kết luận hai ID mạnh chắc chắn chỉ cùng chứng từ nếu composite key chưa đủ chứng cứ định danh. Tạo `POTENTIAL_ID_CONFLICT`, kiểm tra nguồn có thẩm quyền, bản sửa/reissue hoặc chính sách tái sử dụng số.

## 9. Kết quả khi dữ liệu chưa đủ điều kiện đánh giá

| Tình huống | Identity outcome | DQ outcome liên quan | Vì sao? |
|---|---|---|---|
| Có shared ID hợp lệ nhưng không tìm thấy counterpart. | `UNMATCHED` | Có thể `NOT_EVALUATED` về completeness khi nguồn chưa chốt. | Có thể là missing source, không phải identity sai. |
| Thiếu một thành phần composite và không có shared ID. | `INELIGIBLE_KEY` | `FAIL` ở completeness/validity đầu vào. | Không đủ bằng chứng để so exact. |
| Hai bản cùng shared ID ở một phía, chưa phân giải retry. | `AMBIGUOUS` | `FAIL` uniqueness logical nếu xác minh thực sự trùng. | JOIN một–nhiều không phải cặp xác nhận. |
| Composite có đúng một candidate mỗi phía, nhưng policy không chứng minh tính định danh. | `CANDIDATE_REVIEW` | `NOT_EVALUATED` của auto-identity rule. | Trùng thuộc tính chưa chắc cùng thực thể. |
| Hai bản strong ID bằng nhau nhưng amount khác. | `MATCHED` | **`FAIL` attribute consistency**. | Identity và tính nhất quán là hai quy tắc. |
| Hai strong ID khác nhau nhưng composite giống nhau. | `IDENTIFIER_CONFLICT_REVIEW` | Chưa tự chứng nhận identity. | Không fallback để ghi đè ID có thẩm quyền. |
| Một nguồn thiếu toàn bộ batch. | Không đủ bằng chứng cho mọi cặp. | `NOT_EVALUATED` và source-presence rule `FAIL` khi quá SLA. | Không thể chỉ đếm unmatched từ dữ liệu đã đến. |
| Hai nguồn đều thiếu một chứng từ được manifest dự kiến. | `NO_CANDIDATE` khi join expected keys. | Completeness/snapshot coverage cần xử lý. | Không có hàng nào trong hai input tự báo lỗi. |

### 9.1. Chờ dữ liệu đến muộn không đồng nghĩa bỏ qua lỗi

Trong luồng bất đồng bộ, phía ERP có thể công bố snapshot 10:00 còn phía đối tác chỉ hoàn tất lúc 10:30. Match lúc 10:05 sẽ tạo nhiều `UNMATCHED_LEFT`, nhưng điều đó **chưa chứng minh đối tác thiếu chứng từ**.

Cần chốt `snapshot_cutoff`, `source_watermark`, `allowed_lateness`, lịch batch/manifest và SLA của cả hai nguồn. Chỉ sau khi biết population đã đủ theo contract mới đánh lỗi thiếu counterpart ở mức chất lượng. Trước thời điểm đó, outcome có thể là `NOT_EVALUATED / SNAPSHOT_INCOMPLETE` với bộ đếm tạm.

### 9.2. Tách danh tính với bản ghi hiện hành

Một chứng từ có thể có:

- Nhiều sự kiện `CREATED`, `CORRECTED`, `VOIDED` hợp lệ theo thời gian.
- Một định danh dùng chung giữ nguyên qua các revision.
- Hai amount khác nhau vì một hệ thống chưa áp correction.

Hãy chọn đúng **grain và snapshot** trước khi match. Nếu contract yêu cầu đối sánh **từng revision**, khóa có thể cần thêm `revision`; nếu đối sánh **chứng từ logic**, revision là thuộc tính để giải thích sai khác, không nhất thiết là thành phần identity key.

## 10. Java 17: đối sánh chính xác không phụ thuộc thứ tự input

Một service có thể dùng cấu trúc tương tự SQL. Ví dụ Java 17 nhận một tập bản ghi đã được:

- Đọc và parse kiểu dữ liệu đúng.
- Chọn từ hai snapshot tương thích.
- Xác minh shared ID thuộc namespace đáng tin cậy.
- Xử lý retry CDC có bằng chứng, hoặc chủ động giữ duplicate thật để báo ambiguous.
- Chuẩn hóa các thành phần khóa theo cùng policy version.

Ví dụ Java sau sử dụng `String` cho mã nhằm **giữ số 0 đầu**, `LocalDate` cho ngày chứng từ, `BigDecimal` cho tiền. Không dùng fuzzy similarity hay tự sửa text đầu vào.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ExactDocumentMatcher {
    public record Doc(
        String side,              // "L" (ERP), "R" (PARTNER)
        String rowId,
        String tenantId,
        String sharedId,
        String issuer,
        String series,
        String documentNumber,
        LocalDate issuedOn,
        BigDecimal amount,
        String currency
    ) {}

    // Key là record có kiểu; không ghép chuỗi làm khóa định danh.
    public record MatchKey(
        String method,
        String tenantId,
        String sharedId,
        String issuer,
        String series,
        String documentNumber,
        LocalDate issuedOn
    ) {}

    public record MatchResult(
        String method,
        String tenantId,
        String matchKeyDisplay,
        List<String> leftRows,
        List<String> rightRows,
        String identityStatus,
        String attributeOutcome
    ) {}

    private static boolean present(String s) {
        return s != null && !s.isBlank();
    }

    private static MatchKey makeKey(Doc d) {
        if (!present(d.tenantId())) return null;

        if (d.sharedId() != null) {
            if (!present(d.sharedId())) return null;
            return new MatchKey(
                "STRONG", d.tenantId(), d.sharedId(),
                null, null, null, null);
        }

        if (!present(d.issuer()) || !present(d.series())
                || !present(d.documentNumber())
                || d.issuedOn() == null) {
            return null;
        }
        return new MatchKey(
            "COMPOSITE", d.tenantId(), null,
            d.issuer(), d.series(),
            d.documentNumber(), d.issuedOn());
    }

    private static String display(MatchKey key) {
        if ("STRONG".equals(key.method())) return key.sharedId();
        return key.issuer() + "/" + key.series()
            + "/" + key.documentNumber() + "/" + key.issuedOn();
    }

    private static List<String> ids(List<Doc> docs) {
        return docs.stream()
            .map(Doc::rowId)
            .sorted()
            .toList();
    }

    public static List<MatchResult> match(List<Doc> documents) {
        Objects.requireNonNull(documents);
        Map<MatchKey, List<Doc>> groups = new HashMap<>();
        Set<String> receiptKeys = new HashSet<>();
        List<MatchResult> results = new ArrayList<>();

        for (Doc d : documents) {
            Objects.requireNonNull(d);
            if (!("L".equals(d.side()) || "R".equals(d.side()))
                    || !present(d.rowId())) {
                throw new IllegalArgumentException(
                    "Bad source side / row ID: validate input");
            }
            String receiptKey = d.side() + "\u0000" + d.rowId();
            if (!receiptKeys.add(receiptKey)) {
                throw new IllegalArgumentException(
                    "Duplicate receipt ID: " + receiptKey);
            }

            MatchKey key = makeKey(d);
            if (key == null) {
                results.add(new MatchResult(
                    "INELIGIBLE", d.tenantId(), d.rowId(),
                    "L".equals(d.side()) ? List.of(d.rowId()) : List.of(),
                    "R".equals(d.side()) ? List.of(d.rowId()) : List.of(),
                    "INELIGIBLE_KEY", "NOT_EVALUATED"));
            } else {
                groups.computeIfAbsent(key, k -> new ArrayList<>()).add(d);
            }
        }

        for (var entry : groups.entrySet()) {
            MatchKey key = entry.getKey();
            List<Doc> left = entry.getValue().stream()
                .filter(d -> "L".equals(d.side())).toList();
            List<Doc> right = entry.getValue().stream()
                .filter(d -> "R".equals(d.side())).toList();

            String identity;
            String attribute = "NOT_EVALUATED";
            if (left.size() > 1 && right.size() > 1) {
                identity = "AMBIGUOUS_BOTH";
            } else if (left.size() > 1) {
                identity = "AMBIGUOUS_LEFT";
            } else if (right.size() > 1) {
                identity = "AMBIGUOUS_RIGHT";
            } else if (left.isEmpty()) {
                identity = "UNMATCHED_RIGHT";
            } else if (right.isEmpty()) {
                identity = "UNMATCHED_LEFT";
            } else {
                identity = "STRONG".equals(key.method())
                    ? "MATCHED_STRONG" : "MATCHED_COMPOSITE";

                Doc l = left.get(0);
                Doc r = right.get(0);
                if (l.amount() != null && r.amount() != null
                        && l.currency() != null && r.currency() != null) {
                    attribute = (l.amount().compareTo(r.amount()) == 0
                            && l.currency().equals(r.currency()))
                        ? "PASS" : "FAIL";
                }
            }

            results.add(new MatchResult(
                key.method(), key.tenantId(), display(key),
                ids(left), ids(right), identity, attribute));
        }

        // Output ổn định dù HashMap/List input có thứ tự khác nhau.
        results.sort(
            Comparator.comparing(
                MatchResult::method, Comparator.nullsFirst(
                    Comparator.naturalOrder()))
                .thenComparing(
                    MatchResult::tenantId, Comparator.nullsFirst(
                        Comparator.naturalOrder()))
                .thenComparing(MatchResult::matchKeyDisplay));
        return List.copyOf(results);
    }
}
```

### 10.1. Ví dụ gọi Java cho ba nhóm quan trọng

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

class DemoExactMatch {
    static ExactDocumentMatcher.Doc doc(
        String side, String rowId, String sharedId,
        String no, String amount
    ) {
        return new ExactDocumentMatcher.Doc(
            side, rowId, "T1", sharedId,
            "TAX01", "AA26", no,
            LocalDate.parse("2026-12-10"),
            new BigDecimal(amount), "VND");
    }

    public static void main(String[] args) {
        var records = List.of(
            doc("L", "L01", "G001", "000001", "100"),
            doc("R", "R01", "G001", "000001", "100"),
            doc("L", "L02", "G002", "000002", "200"),
            doc("R", "R02", "G002", "000002", "220"),
            doc("L", "L03", null, "000003", "300"),
            doc("R", "R03", null, "000003", "300"));

        ExactDocumentMatcher.match(records)
            .forEach(System.out::println);
        // G001: MATCHED_STRONG + PASS
        // G002: MATCHED_STRONG + FAIL (amount khác)
        // TAX01/AA26/000003/2026-12-10:
        // MATCHED_COMPOSITE + PASS
    }
}
```

### 10.2. Những điểm cần hiểu kỹ

1. `MatchKey` là một **record có kiểu** và chứa `method`, `tenantId`, cùng chỉ những thành phần thuộc phương pháp hiện hành. Không dùng các chuỗi ghép bằng dấu `/` làm khóa trong `HashMap`: nếu giá trị thật chứa dấu `/` thì có thể va chạm hoặc đọc sai.
2. Phương pháp STRONG được ưu tiên khi `sharedId` khác null và hợp lệ; `sharedId` rỗng là input **không đủ điều kiện**, không được diễn giải như “không có ID” để fallback.
3. Phương pháp COMPOSITE yêu cầu **đủ các thành phần**. Một mã `documentNumber = "000001"` không biến thành `"1"` vì code không ép kiểu số.
4. Java `BigDecimal.compareTo` so sánh giá trị số, vì `200.0` và `200.00` bằng nhau về tiền theo contract ví dụ. Nếu cần so scale của số, tạo rule riêng.
5. Khi cardinality không phải 1:1, code **không chọn một cặp**, dù amount giống nhau. `identityStatus` và `attributeOutcome` là hai câu hỏi riêng.
6. Code **không quyết định tính đáng tin của shared ID** hoặc tổ hợp; các bước đó thuộc validation, mapping và phê duyệt policy trước `match`. Đây là giả định học thuật quan trọng để không biến phép so ký tự thành bảo chứng định danh.
7. Trong production, gắn `run_id`, `source_release`, `snapshot_cutoff`, `match_rule_version` và `normalization_version` với từng kết quả. Ví dụ Java trả dữ liệu domain, phần lưu evidence và retry thuộc orchestration.
8. Dữ liệu cá nhân hoặc chứng từ thật có thể nhạy cảm; không đưa toàn bộ giá trị hay giấy tờ vào log công khai. Sử dụng ID truy vết/đường dẫn có phân quyền.

### 10.3. Kiểm thử tính xác định

Một bộ test cơ bản nên:

- Trộn ngẫu nhiên thứ tự input, kết quả theo `method + tenant + key` **không thay đổi**.
- Thêm bản duplicate phía L, từ `MATCHED_STRONG` chuyển thành `AMBIGUOUS_LEFT` nếu chưa xác minh là retry.
- Thay `document_number = "000003"` thành `"0003"` ở R03: **không match**, vì số 0 đầu là phần của khóa.
- Thay `tenant_id = T1` thành `T2` ở R03: **không match**, dù tất cả trường khác bằng nhau.
- Thử `sharedId = ""`: **INELIGIBLE_KEY**, không fallback.
- Thử hai dòng cùng `G002` nhưng khác amount: identity vẫn MATCHED, hậu kiểm tiền **FAIL**.
- Thử hai dòng đều `amount = NULL`: identity có thể MATCHED nếu key mạnh, nhưng hậu kiểm amount **NOT_EVALUATED**, không coi hai null là bằng nhau.

## 11. Metrics: khớp bao nhiêu và có đúng hay không?

Đối sánh thường bị báo cáo thành một tỷ lệ duy nhất “match accuracy”, nhưng có nhiều mục tiêu:

| Chỉ số | Tử số | Mẫu số | Đọc như thế nào? |
|---|---|---|---|
| **Key eligibility rate** | Records có key đủ và hợp lệ | Records thuộc phạm vi phải match | Mức đủ dữ kiện. |
| **One-to-one matched group rate** | Nhóm khóa có 1 trái + 1 phải và policy được phê duyệt | Nhóm khóa hợp lệ đã quan sát | Mức khớp theo grouping, **không phải precision**. |
| **Ambiguous group rate** | Nhóm hợp lệ có nhiều ứng viên ở một phía | Nhóm khóa hợp lệ | Nguy cơ fanout hoặc duplicate. |
| **Unmatched group rate** | Nhóm hợp lệ chỉ có một phía | Nhóm khóa hợp lệ | Thiếu counterpart hoặc chưa đồng bộ. |
| **Attribute consistency on matched pairs** | Cặp matched có thuộc tính hậu kiểm PASS | Cặp matched có đủ dữ liệu hậu kiểm | Matching và chất lượng dữ liệu sau match khác nhau. |
| **Evaluation coverage** | Expected units có kết quả đánh giá cuối hợp lệ | Expected units từ manifest | Dữ liệu thiếu cả hai phía có được phát hiện? |
| **Source snapshot completeness** | Batches/partitions/khóa nguồn đã nhận đủ | Kỳ vọng theo lịch/manifest | Có đủ dữ liệu để diễn giải unmatched? |
| **False-match rate** | Cặp predicted match nhưng ground truth khác thực thể | Các cặp predicted match **được gán nhãn đúng** | Chỉ đo được khi có dữ liệu xác minh độc lập. |
| **Missed-match rate** | Cặp cùng thực thể theo ground truth nhưng hệ thống bỏ lỡ | Các cặp true match đã được gán nhãn | Phát hiện false negatives, không suy từ unmatched count. |

### 11.1. Precision và recall chỉ có nghĩa với ground truth

Trong bộ đối sánh được kiểm chứng bởi người/nguồn có thẩm quyền:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Ở đây:

- `TP`: hệ thống dự đoán matched và thực thể đúng là cùng một đối tượng.
- `FP`: hệ thống dự đoán matched nhưng thực tế là hai đối tượng khác.
- `FN`: hai đối tượng thực tế cùng nhau nhưng hệ thống không match.

**Không thể** lấy `3/8 = 37,5%` trong bộ ví dụ rồi gọi là precision hay recall. Chưa có ground truth cho tất cả cặp/khóa, và các nhóm ambiguous/unmatched có thể chứa các tình huống rất khác nhau.

Với exact matching, precision có thể cao khi key có thẩm quyền và đã xác minh, nhưng **không mặc nhiên bằng 100%**. Recall có thể thấp nếu nguồn thiếu shared ID hoặc một trường composite bị sai/đến muộn. Cần có tập nhãn đại diện cho các tình huống thực tế để đo.

### 11.2. Metrics của bộ 16 records

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| Số dòng raw | 8 L + 8 R | **16** |
| Records đủ điều kiện key | 16 − 1 thiếu key | **15** |
| Key eligibility trên raw | `15/16` | **93,75%** |
| Nhóm khóa hợp lệ | 3 match + 2 ambiguous + 3 unmatched | **8** |
| One-to-one matched group rate | `3/8` | **37,5%** |
| Ambiguous group rate | `2/8` | **25%** |
| Unmatched group rate | `3/8` | **37,5%** |
| Attribute pass rate trên cặp được kiểm tra | `2/3` | **66,67%** |
| Attribute failure rate trên cặp được kiểm tra | `1/3` | **33,33%** |

Đây là các **số đo trên snapshot quan sát**. Không có manifest độc lập nên chưa thể tuyên bố **evaluation coverage trên toàn bộ chứng từ kỳ vọng**. Nếu manifest liệt kê 10 nhóm đáng lẽ xuất hiện mà chỉ tám nhóm có dữ liệu, phải thêm hai nhóm `NO_CANDIDATE`/`NOT_EVALUATED` vào báo cáo coverage.

### 11.3. SQL đo kết quả từ expected groups

Giả sử các bảng sau đã có **mỗi nhóm đúng một dòng**:

- `dq_expected_match_groups(run_id, group_id)`: nhóm được owner/manifest kỳ vọng.
- `dq_match_group_results(run_id, rule_version, group_id, identity_status, attribute_outcome)`: một kết quả cuối cho từng nhóm trong run.

`group_id` ở đây phải là ID ổn định do **khóa có kiểu + method + namespace + policy_version** tạo ra hoặc được mapping có thẩm quyền, không phải chuỗi `CONCAT` tùy tiện dễ va chạm.

```sql
WITH expected AS (
    SELECT group_id
    FROM dq_expected_match_groups
    WHERE run_id = :run_id
),
actual AS (
    SELECT group_id, identity_status, attribute_outcome
    FROM dq_match_group_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT e.group_id, a.identity_status, a.attribute_outcome
    FROM expected AS e
    LEFT JOIN actual AS a ON a.group_id = e.group_id
)
SELECT
    COUNT(*) AS expected_groups,
    COUNT(*) FILTER (
        WHERE identity_status IN (
            'MATCHED_STRONG', 'MATCHED_COMPOSITE'
        )
    ) AS matched_groups,
    COUNT(*) FILTER (
        WHERE identity_status LIKE 'AMBIGUOUS%'
    ) AS ambiguous_groups,
    COUNT(*) FILTER (
        WHERE identity_status LIKE 'UNMATCHED%'
    ) AS unmatched_groups,
    COUNT(*) FILTER (
        WHERE identity_status IS NULL
           OR identity_status IN ('NOT_EVALUATED','NO_CANDIDATE')
    ) AS missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE attribute_outcome = 'FAIL'
    ) AS matched_attribute_conflicts,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE identity_status IS NOT NULL
              AND identity_status NOT IN (
                  'NOT_EVALUATED','NO_CANDIDATE'
              )
        ) / NULLIF(COUNT(*), 0), 2
    ) AS evaluation_coverage_pct
FROM joined;
```

Kết quả thật cần phân biệt `INELIGIBLE_KEY` ở **cấp dòng**, `UNMATCHED` ở **cấp nhóm** và `attributeOutcome` ở **cấp cặp đã match**. Không cộng chúng vào một tỷ lệ “bản ghi lỗi” khi chưa thống nhất grain. Truy vấn expected groups không thay thế metrics eligibility trên raw records.

Đồng thời phải **anti-join** `dq_match_group_results` về expected groups để phát hiện các nhóm ngoài manifest; bảng kết quả cần constraint uniqueness ở `(run_id,rule_version,group_id)`, nếu không JOIN sẽ nhân mẫu số. Nếu `expected_groups = 0`, trả `NULL/N/A` và kiểm tra batch presence thay vì tự báo 100%.

## 12. Giám sát quality gate, quarantine và replay

```mermaid
flowchart LR
    A["Raw two sources + expected manifest"] --> B["Validate schema/key/namespace"]
    B --> C["Choose same-cutoff logical snapshots"]
    C --> D["Verified retry dedupe, strong ID mapping"]
    D --> E["Exact match-key groups + counts per side"]
    E --> F{"Cardinality & policy?"}
    F -->|1:1 approved| G["Identity MATCHED"]
    F -->|Ambiguous| H["Quarantine group + provenance"]
    F -->|Unmatched| I["Await source SLA or investigate"]
    F -->|Ineligible| J["Key completeness/validity issue"]
    G --> K["Compare amount/currency/status"]
    K --> L["Identity + attribute outcomes"]
    H --> M["Metrics + quality gates"]
    I --> M
    J --> M
    L --> M
    M --> N["Owner fix / replay versioned result"]
```

### 12.1. Phân loại sự cố để xử lý đúng

| Reason code | Nguyên nhân có thể | Hành động đề xuất |
|---|---|---|
| `INVALID_SHARED_ID` | ID không đúng namespace, thiếu bằng chứng nguồn. | Dừng strong match, đối chiếu registry/mapping. |
| `INELIGIBLE_KEY` | Thiếu một phần composite hoặc sai kiểu/case. | Ghi completeness/validity FAIL, không so NULL như nhau. |
| `DUPLICATE_SOURCE_EVENT` | Retry giống payload hoặc ID sự kiện bị tái sử dụng. | Phân giải retry idempotent; nếu payload mâu thuẫn thì quarantine. |
| `AMBIGUOUS_LEFT/RIGHT` | Nhiều ứng viên cùng key trong một phía. | Kiểm tra revision/duplicate/identity, không chọn tùy tiện. |
| `MANY_TO_MANY` | Cả hai phía có nhiều ứng viên cùng key. | Chặn fanout, review từng nhóm. |
| `UNMATCHED_LEFT/RIGHT` | Một nguồn chưa gửi, mapping thiếu hoặc ID khác. | Kiểm tra manifest/watermark, đối soát sau SLA. |
| `IDENTIFIER_CONFLICT` | Strong ID khác nhau nhưng composite giống. | Ưu tiên xác minh nguồn cấp ID; không fallback tự động. |
| `MATCHED_ATTRIBUTE_CONFLICT` | Identity matched, nhưng tiền/tiền tệ/trạng thái khác. | Giữ link identity; mở rule consistency/accuracy điều tra. |
| `SNAPSHOT_INCOMPLETE` | Hai bên không cùng cutoff hoặc batch thiếu. | `NOT_EVALUATED`, theo dõi timeliness, không kết luận missing. |

### 12.2. Quality gate theo mức tác động

- **Chặn publish canonical identity mapping** nếu strong ID bị xung đột, một key có nhiều thực thể chưa phân giải hoặc composite không được owner công nhận là duy nhất.
- **Quarantine đúng nhóm** thay vì tự loại một record; lưu `left_candidate_ids`, `right_candidate_ids`, match method, raw reference, rule version và owner.
- **Cho phép bản matched nhưng hậu kiểm thuộc tính FAIL** chỉ khi consumer có thể nhận trạng thái `provisional/conflicted` và nghiệp vụ chấp nhận; nếu tài chính cần số tiền chính xác, chặn publish liên quan.
- **Kiểm tra đầy đủ các phía**: số batch/partition/expected documents, freshness/watermark và độ trễ được giám sát độc lập.
- **Không coi zero unmatched là thành công** nếu dataset trống hoặc query đã INNER JOIN làm rơi unmatched.

### 12.3. Lineage và xử lý sau chỉnh sửa

Một kết quả match phục vụ kiểm toán nên lưu:

```text
run_id / snapshot_id / as_of / knowledge_cutoff
left_source / right_source / tenant_id
match_rule_id / rule_version / normalization_version
match_method / typed_key_reference
left_candidate_ids / right_candidate_ids
left_count / right_count / identity_status
attribute_rule_id / attribute_outcome / reason_code
raw_reference / source_release / checked_at / owner
manual_review_decision / reviewed_at / reviewer_role
```

**Reproduce:** dùng cùng raw snapshots, key policy, mapping, Unicode/typing rules, cutoff và rule version để tái tạo quyết định cũ.

**Re-evaluate:** khi nguồn cấp thêm dữ liệu, sửa key, cập nhật mapping, làm rõ duplicate hoặc phê duyệt composite policy mới, tạo **run/version khác**, lưu diff trước–sau và không ghi đè bằng chứng cũ.

### 12.4. Giám sát bất thường

1. **Matched rate giảm sau thay chuẩn số chứng từ**: kiểm tra số 0 đầu, trimming/case và version parser.
2. **Ambiguous tăng dù số raw ổn định**: có thể dữ liệu bị nhân do JOIN staging hoặc quy tắc dedupe thay đổi.
3. **Strong match giảm, composite tăng**: nguồn mất shared ID hoặc mapping chất lượng suy giảm; không coi composite tăng là cải thiện tự động.
4. **Attribute conflict tăng trong các nhóm matched**: kiểm tra quy tắc làm tròn, currency, thời gian ghi nhận và bản điều chỉnh.
5. **Unmatched tăng theo một nguồn/partition**: kiểm tra SLA và watermark trước khi báo lỗi identity.
6. **Missing expected groups tăng nhưng MATCH/FAIL cùng giảm**: không phải dữ liệu sạch hơn, mà là coverage yếu đi.

Một dashboard nên phân tách các biểu đồ **key eligibility**, **match method mix**, **ambiguous groups**, **source presence**, **attribute failures** và **evaluation coverage** theo nguồn/tenant/run/policy version, không chỉ hiển thị một con số “match success”.

## 13. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| `JOIN ON document_number` mà bỏ issuer/series/tenant. | Ghép sai hai chứng từ của các đơn vị khác nhau. | Chốt grain và toàn bộ khóa có thẩm quyền. |
| Ép số chứng từ sang integer. | `000001` và `1` bị trộn, mất số 0 đầu. | Bảo toàn kiểu text khi contract định nghĩa ID là text. |
| Dùng `COALESCE(NULL, 'UNKNOWN')` trên key. | Các bản ghi thiếu cùng bị ghép thành một thực thể giả. | Không đủ key → `INELIGIBLE_KEY`. |
| `INNER JOIN` rồi công bố 100% matched. | Mọi unmatched bị loại khỏi mẫu số. | Dùng expected keys và nhóm cardinality đủ hai phía. |
| `ROW_NUMBER ORDER BY ingest_time DESC` chọn một dòng khi key trùng. | Che duplicate, nhầm retry với hai thực thể. | Xác minh source event/revision trước; ambiguous khi chưa rõ. |
| `DISTINCT` để ép còn một hàng mỗi phía. | Có thể xóa chứng cứ mâu thuẫn hoặc không loại được retry có metadata khác. | Dedupe theo sự kiện logic đã xác minh và giữ lineage. |
| Match theo tên người + ngày sinh rồi tuyên bố chắc chắn. | Dễ ghép sai người trùng tên/ngày; gây lỗi nghiêm trọng. | Composite phải được chứng minh định danh; trường hợp yếu đưa review. |
| NFKC, lowercase và bỏ dấu toàn bộ mã. | Làm va chạm ID, thay đổi nghĩa và namespace. | Validation/normalization theo field có version. |
| Coi amount khác nhau là **không match identity**. | Mất liên kết giúp điều tra sai số tài chính. | Identity match và attribute consistency là rule riêng. |
| Lấy `MAX(amount)` ở nhóm nhiều ứng viên. | Một số tiền có vẻ hợp lệ, nhưng chưa biết thuộc record nào. | Cardinality 1:1 trước khi hậu kiểm. |
| Dùng tỷ lệ matched làm precision/recall. | Báo cáo chất lượng sai vì không có ground truth. | Chỉ tính precision/recall trên dữ liệu xác minh độc lập. |
| Không kiểm tra manifest hoặc hai nguồn lệch cutoff. | Tạo false unmatched hoặc bỏ sót chứng từ vắng cả hai phía. | Pin snapshot/watermark; đo presence và coverage riêng. |

## 14. Bài thực hành

Sử dụng **8 dòng ERP + 8 dòng đối tác** và contract ở mục 5–7. Các mã, ngày và số tiền đều giả định. Trừ khi đề bài yêu cầu khác, mỗi dòng là một logical current record trong cùng snapshot; các duplicate ở ví dụ **chưa được xác nhận là retry**.

### Bài 1 — Nhận diện đúng loại khóa

1. Giải thích tại sao `ingest_row_id` không dùng để match hai hệ thống, và khi nào `shared_document_id` đủ thẩm quyền.
2. Nêu đầy đủ các thành phần composite của bài. Vì sao không được match `document_number` một mình?
3. Hai dòng `tenant=T1`, `issuer=TAX01`, `series=AA26`, `number=000001`, `issued_on=10/12` có thể xem là một chứng từ nếu không có shared ID không? Điều kiện nào bắt buộc?
4. Nếu `document_number='000001'` ở trái và `'1'` ở phải, exact match có được phép tự bỏ số 0 đầu không?
5. Nếu `shared_document_id=G001` ở trái nhưng `G888` ở phải, còn composite giống nhau, vì sao không fallback tự động?

### Bài 2 — Cardinality và kết quả identity

1. Liệt kê ba nhóm matched một–một, hai nhóm ambiguous và ba nhóm unmatched ở bộ dữ liệu.
2. Giải thích vì sao `L04/L05` không thể tự chọn một dòng để ghép với `R04`, dù số tiền cả ba bằng 400.
3. Nếu thêm một dòng `R09` trùng composite `000003`, kết quả của nhóm `L03/R03/R09` thay đổi như thế nào?
4. Nếu bổ sung bằng chứng xác nhận `L05` là **retry vật lý cùng source event ID/payload** với `L04`, có thể dedupe rồi match `R04` không? Cần giữ metadata nào?
5. Nếu dữ liệu chỉ còn một phía trong cả batch, `matched_count = 0` có nghĩa tất cả khách hàng/chứng từ đều không có counterpart thực tế không?

### Bài 3 — PostgreSQL và Java 17

1. Chạy `WITH input_rows(...)` ở mục 7; kiểm tra đúng **9 dòng group/ineligible** và lý do của `G002`.
2. Tạo thử một dòng có `shared_id = ''`; giải thích tại sao nó không được tự coi là `NULL` để fallback composite.
3. Thử một dòng composite thiếu `issued_on`: không được match với dòng khác cũng thiếu ngày.
4. Đảo thứ tự `List<Doc>` trước khi gọi `ExactDocumentMatcher.match`. Kết quả theo key có đổi không?
5. Thử số tiền `200.0` và `200.00` bằng Java `BigDecimal.compareTo`. Có sự khác nhau nào giữa equality theo số và equality theo định dạng?
6. Thêm đối chiếu `currency_code` khác (`VND` với `USD`) nhưng shared ID bằng nhau. Identity và hậu kiểm thuộc tính trả gì?

### Bài 4 — Metrics và vận hành

1. Tính key eligibility rate, matched-group rate, ambiguous-group rate và matched-attribute consistency rate trên snapshot.
2. Nếu manifest kỳ vọng **10 nhóm**, nhưng chỉ tám nhóm có key được quan sát, có được coi evaluation coverage là 100% không? Cần biểu diễn hai nhóm còn lại như thế nào?
3. Giả sử một hệ thống gửi bản correction muộn một giờ. Bạn cần lưu thêm mốc nào để tái hiện kết quả match được công bố trước correction?
4. Một đội đưa đề xuất: “Mọi cặp cùng tên công ty, số điện thoại và mã vùng đều là exact match đủ để merge nhà cung cấp”. Hãy chỉ ra rủi ro và điều kiện để rule được phép tự động thực thi.
5. Thiết kế một bảng `dq_match_group_results` và hai quality gate: một gate chặn ambiguous strong ID; một gate chỉ cho publish amount khi hậu kiểm tiền PASS.

### Bài 5 — Phân tích thất bại do đối sánh nhầm

Cho hai record nguồn:

```text
ERP:
  tenant=T1, issuer=TAX01, series=AA26,
  document_no=000012, shared_id=G012

PARTNER:
  tenant=T1, issuer=TAX01, series=AA26,
  document_no=12, shared_id=NULL
```

1. Vì sao quy tắc của bài **không** match hai dòng này?
2. Nếu ERP chưa nhận được `shared_id`, nó vẫn không match theo composite vì điều kiện nào?
3. Nếu đội vận hành muốn đồng nhất `000012` với `12`, cần những bằng chứng/thay đổi policy nào trước khi kích hoạt?
4. Nếu nhà phát hành `TAX02` cũng có chứng từ số `12`, quy tắc match thiếu issuer sẽ gây vấn đề gì?

### Đáp án đối chiếu và tiêu chí tự kiểm

**Bài 1:** `ingest_row_id` chỉ là ID receipt thuộc pipeline. `shared_document_id` được dùng trực tiếp **khi đã xác minh namespace, nguồn và uniqueness**. Composite gồm tenant, issuer, series, number và issued date theo hợp đồng giả định. Số 0 đầu là một phần của `text`, không được biến đổi tùy ý. Hai shared ID mâu thuẫn phải điều tra nguồn ID, không dùng composite làm đường vòng không kiểm soát.

**Bài 2:** `MATCHED` là `G001`, `G002` và composite `TAX01/AA26/000003/2026-12-10`. `AMBIGUOUS_LEFT` là nhóm `000004`; `AMBIGUOUS_RIGHT` là `000006`. `UNMATCHED` là `G008` (trái), `TAX02/BB26/000007/2026-12-10` và `G009` (phải). `L07` thuộc `INELIGIBLE_KEY`, không phải một unmatched có key đáng tin. Nếu `R09` cùng key với `R03`, nhóm `000003` trở thành `AMBIGUOUS_RIGHT`. Nếu `L05` là retry **đã xác minh** của `L04`, có thể dedupe idempotent và giữ receipt lineage rồi xem xét match 1:1.

**Bài 3:** một cặp mạnh `G002` identity là `MATCHED_STRONG` nhưng hậu kiểm amount `FAIL`. Shared ID rỗng hay composite thiếu ngày là `INELIGIBLE_KEY`. Đảo thứ tự input không đổi kết quả đã sắp theo key. `BigDecimal("200.0").compareTo(BigDecimal("200.00")) == 0`; nếu scale/biểu diễn có nghĩa nghiệp vụ thì kiểm tra riêng. Đổi currency mà giữ shared ID tạo `MATCHED_STRONG` + `FAIL` cho hậu kiểm currency.

**Bài 4:** `15/16 = 93,75%` eligible records, `3/8 = 37,5%` matched groups, `2/8 = 25%` ambiguous groups, `2/3 ≈ 66,67%` attribute PASS trong các cặp matched đủ điều kiện. Nếu expected groups là 10 mà chỉ tám nhóm có kết quả cuối, **evaluation coverage tối đa 8/10 = 80%**; hai nhóm vắng cần `NO_CANDIDATE`/`NOT_EVALUATED` và kiểm tra batch presence. Khi có correction đến muộn, lưu `as_of`, `knowledge_cutoff`, release/cutoff nguồn, normalization và match rule version. Composite từ tên/số điện thoại/mã vùng không tự bảo đảm identity vì giá trị có thể trùng, đổi chủ hoặc sai; cần chính sách phê duyệt và thường review thủ công.

**Bài 5:** khi ERP có shared ID mạnh, policy **không fallback** sang composite. Kể cả khi ID mạnh không có, `000012` khác `12` theo exact text equality, nên không match. Nếu muốn một mapping chuẩn mới, chủ dữ liệu phải chứng minh number namespace không phân biệt số 0 đầu, thử collision trên toàn tập, ghi `normalization_version` và kiểm thử rollback. Bỏ `issuer` có thể ghép hai chứng từ thuộc hai nhà phát hành khác nhau thành một.

## 15. Checklist triển khai đối sánh chính xác

1. **Xác định thực thể và grain:** bản ghi nguồn, logical document, phiên bản, tenant và snapshot.
2. **Phân loại khóa:** receipt ID, source ID, shared verified ID và composite key được duyệt; không đánh đồng chúng.
3. **Thỏa thuận equality semantics:** kiểu dữ liệu, Unicode/case, số 0 đầu, timezone, placeholder, NULL và normalization version.
4. **Kiểm tra preflight:** key completeness, validity, source event retry, uniqueness, namespace, source release và watermark.
5. **Chạy rule theo thứ tự:** STRONG trước; COMPOSITE chỉ khi đủ điều kiện và tính định danh đã được xác minh.
6. **Không fallback khi strong ID mâu thuẫn:** mở conflict/review thay vì ghép cho đủ số liệu.
7. **Gom nhóm, đếm hai phía:** cardinality 1:1 mới sinh matched pair; ambiguous không chọn `MIN/MAX` tùy tiện.
8. **Không làm mất unmatched:** bảo toàn các nhóm chỉ có trái/phải và đối chiếu manifest cho nhóm vắng cả hai.
9. **Tách identity và attribute rules:** matched pair vẫn có thể FAIL về amount, currency, trạng thái hoặc hiệu lực.
10. **Đo metric đúng grain:** eligibility trên records, match/ambiguous trên groups, hậu kiểm trên pairs, coverage trên expected population.
11. **Không suy precision từ match rate:** cần ground truth độc lập để đo false positives/false negatives.
12. **Vận hành có kiểm soát:** lineage, quality gate, quarantine, review, idempotent replay, owner và versioned reports.

**Ghi nhớ:** **Đối sánh chính xác theo khóa và tổ hợp thuộc tính** không đơn giản là ghép hai bảng nơi nhiều cột có dấu bằng. Trước khi kết luận hai dòng thuộc **cùng một thực thể**, phải biết **khóa có thẩm quyền trong phạm vi nào**, dữ liệu đã chuẩn hóa **có bảo toàn nghĩa hay không**, và mỗi phía có **đúng một ứng viên hợp lệ** hay không. Giữ kết quả ambiguous/unmatched, tách đối sánh danh tính khỏi kiểm tra thuộc tính, và đo đủ coverage giúp hệ thống **DATA_QUALITY** đối soát bằng SQL/Java mà không âm thầm gộp nhầm thực thể.
