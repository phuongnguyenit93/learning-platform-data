# Giải quyết xung đột dựa trên nguồn ưu tiên và lịch sử thay đổi

## 1. Khi nhiều hệ thống cùng nói về một đối tượng

Một khách hàng có email `lan@crm.example` trong hệ thống quản lý khách hàng (CRM), nhưng `lan@web.example` trên ứng dụng WEB. Bản ghi WEB được cập nhật lúc 10:00, còn bản ghi CRM được cập nhật lúc 09:00. Hệ thống báo cáo phải sử dụng email nào?

Câu trả lời **không thể chỉ là “chọn bản mới nhất”**. Nếu CRM là nguồn được bộ phận chăm sóc khách hàng xác minh và được ưu tiên đối với email, một giá trị WEB mới hơn chưa chắc có thẩm quyền cao hơn. Ngược lại, địa chỉ giao hàng mới nhất do khách chọn trên WEB có thể đáng tin hơn địa chỉ liên hệ trong CRM.

Vấn đề phức tạp hơn khi:

- Một sự kiện cũ đến **sau** sự kiện mới do mạng truyền lại dữ liệu.
- Hai sự kiện của cùng một nguồn có **cùng thời điểm nghiệp vụ nhưng giá trị khác nhau**.
- Nguồn ưu tiên gửi lệnh **xóa trường**; nguồn phụ vẫn có giá trị cũ.
- Một bản ghi có đúng định dạng nhưng chưa được xác minh, đã hết hiệu lực hoặc chứa mã khách không hợp lệ.
- Một đợt replay có thể nhìn thấy nhiều sự kiện hơn đợt chạy trước.

Trong module **DATA_QUALITY**, đây là bài toán **tính nhất quán** giữa nhiều bản biểu diễn của cùng một thực thể. **Giải quyết xung đột (conflict resolution)** là quá trình phát hiện các giá trị không đồng thuận, áp dụng chính sách nguồn ưu tiên và lịch sử thay đổi đã được duyệt, rồi tạo giá trị hợp nhất **có thể giải thích, tái hiện và kiểm toán**.

**Phân biệt hai kết luận:** hệ thống có thể **chọn được** một giá trị canonical dù các nguồn đang mâu thuẫn. Điều đó không làm xung đột biến mất khỏi metric chất lượng. Một nhóm có thể có `resolution_status = RESOLVED` nhưng vẫn `cross_source_consistency = FAIL`.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ưu tiên nguồn**, **độ mới của sự kiện**, **thời điểm nhận**, **thời gian hiệu lực** và **lịch sử phiên bản**.
2. Định nghĩa chính sách ưu tiên **theo từng trường dữ liệu**, có phạm vi, thời gian hiệu lực, chủ sở hữu và phiên bản.
3. Xử lý có kiểm soát các trường hợp **không có giá trị**, **xóa có chủ đích**, **retry**, **sự kiện đến muộn** và **hòa thứ tự không phân giải được**.
4. Thiết kế thuật toán chọn giá trị ổn định, ghi lại các ứng viên bị loại và lý do lựa chọn.
5. Triển khai bằng **PostgreSQL** và **Java 17**, không dùng `MAX` hoặc thứ tự nạp tùy tiện để che xung đột.
6. Đo tỷ lệ bất đồng, khả năng giải quyết, độ bao phủ và đưa kết quả vào quality gate của pipeline.

## 2. Chọn đúng grain: đối tượng, trường và thời điểm

Một bản ghi hồ sơ khách hàng thường chứa nhiều trường có chủ sở hữu khác nhau. Vì vậy, đơn vị đối soát có thể là:

\[
\text{Resolution Key}
= (\text{entity\_id},\ \text{field\_name},\ \text{as\_of},\ \text{policy\_version})
\]

Trong đó:

- `entity_id`: định danh canonical đã được xác lập bằng quy tắc entity resolution riêng. Nếu chưa biết hai ID ở CRM và WEB có cùng khách hàng không, **không được hợp nhất chỉ vì email giống nhau**.
- `field_name`: trường được giải quyết, ví dụ `contact_email`, `delivery_address`, `credit_limit`.
- `as_of`: mốc thời gian nghiệp vụ cần tái tạo trạng thái (valid-time snapshot).
- `policy_version`: phiên bản bộ quy tắc chọn nguồn được phê duyệt.

Hệ thống còn cần một mốc **knowledge cutoff**: đến thời điểm nào các sự kiện đã được nạp và có thể nhìn thấy trong lần chạy này. Hai lần đối soát cùng `as_of` nhưng khác `knowledge_cutoff` có thể cho kết quả khác nhau vì phát sinh **sự kiện đến muộn**.

### 2.1. Mô hình sự kiện đầu vào

Giả sử bảng sự kiện `customer_field_updates` có các cột:

| Cột | Ý nghĩa | Ràng buộc tối thiểu |
|---|---|---|
| `entity_id` | Khách hàng canonical sau bước mapping định danh. | Có mặt, định danh không nhập nhằng. |
| `field_name` | Tên trường đang cập nhật. | Có trong danh mục trường được quản trị. |
| `source_system` | Nguồn phát sinh: `CRM`, `WEB`, `ERP`… | Có trong danh mục nguồn. |
| `event_id` | ID logic ổn định do nguồn cung cấp. | Dùng dedupe retry theo `(source_system, event_id)`. |
| `event_at` | Lúc thay đổi có hiệu lực theo nghiệp vụ. | Timestamp có múi giờ/offset rõ ràng. |
| `ingested_at` | Lúc hệ thống nhận sự kiện. | Dùng giới hạn thông tin đã biết. |
| `operation` | `SET` hoặc `CLEAR`. | Không suy diễn từ chuỗi rỗng. |
| `value_text` | Giá trị được gán nếu `SET`. | Với `CLEAR` phải null theo hợp đồng ví dụ. |

Đây là mô hình **cập nhật từng trường**; một thông điệp PATCH **không chứa** `field_name = contact_email` nghĩa là **không thay đổi email**, khác với một cập nhật `CLEAR` được phát ra có chủ đích.

**Không được gộp ba tình huống sau:**

| Tình huống | Ngữ nghĩa | Phản ứng |
|---|---|---|
| Không hề có sự kiện cho trường ở nguồn này. | `NO_EVIDENCE`: nguồn không cung cấp giá trị hiện hành. | Có thể xét nguồn ưu tiên thấp hơn nếu policy cho phép. |
| `SET` với `value_text = NULL` hoặc rỗng trái contract. | Payload bị thiếu/sai, không rõ ý định. | `NOT_EVALUATED` hoặc quarantine sự kiện; **không tự coi là CLEAR**. |
| `CLEAR` với `value_text = NULL`. | Lệnh xóa giá trị đã được xác nhận. | Nếu nguồn có thẩm quyền và policy quy định, kết quả là `CLEARED`; không phục hồi giá trị cũ từ nguồn phụ. |

Trong một số ứng dụng, `CLEAR` có thể có thêm lý do: khách yêu cầu xóa, hết quyền sử dụng, thay đổi trạng thái đồng ý. Khi liên quan bảo vệ dữ liệu cá nhân, việc fallback sang nguồn cũ phải được xem xét rất thận trọng; **ưu tiên chính sách lưu giữ/quyền riêng tư trước tiện ích “lấp chỗ trống”**.

## 3. Vì sao thứ tự theo thời điểm nhận không đáng tin?

Xét hai sự kiện CRM của cùng khách hàng và cùng trường email:

| Event | `event_at` | `ingested_at` | Giá trị |
|---|---|---|---|
| `crm-201` | 09/12, 10:00 UTC | 09/12, 10:03 UTC | `lan.new@example.vn` |
| `crm-200` | 08/12, 16:00 UTC | 10/12, 13:00 UTC | `lan.old@example.vn` |

Nếu chạy lúc 10/12, 15:00 UTC và chọn bản có `MAX(ingested_at)`, hệ thống sẽ **quay ngược** email về `lan.old@example.vn`, mặc dù đó là sự kiện xảy ra trước.

Với contract “giá trị tại thời điểm `as_of` dựa trên thời điểm sự kiện”, cần:

1. Chỉ xét sự kiện `event_at <= as_of`.
2. Chỉ xét sự kiện đã được biết trước `knowledge_cutoff`: `ingested_at <= knowledge_cutoff`.
3. Trong **mỗi nguồn, mỗi entity, mỗi field**, chọn sự kiện có `event_at` lớn nhất trong tập nhìn thấy.
4. **Không tự dùng `ingested_at` để phá hòa** nếu hai sự kiện cùng `event_at` nhưng khác giá trị. Cần `source_sequence`/`source_version` có ngữ nghĩa được bảo đảm, hoặc đưa vào hàng chờ kiểm tra.
5. Sau khi xác định **trạng thái hiện hành của từng nguồn**, mới áp thứ tự ưu tiên **giữa các nguồn**.

Một số hệ thống sử dụng thứ tự phiên bản do nguồn cung cấp (`revision`, `LSN`, `offset`) đáng tin hơn đồng hồ sự kiện. Nếu đó là contract thực tế, khóa sắp xếp phải dựa trên **thứ tự logic của nguồn** thay vì chỉ `event_at`. Không tự giả định rằng timestamp của hai hệ thống có đồng hồ hoàn toàn đồng bộ.

### 3.1. Hai dòng thời gian

```mermaid
flowchart TD
    A["Nguồn phát sinh thay đổi: event_at"] --> B["CDC/API chuyển sự kiện"]
    B --> C["Pipeline nhận: ingested_at"]
    C --> D["Snapshot được biết tới knowledge_cutoff"]
    D --> E["Lọc event_at <= as_of"]
    E --> F["Chọn trạng thái mới nhất trong từng nguồn"]
    F --> G["Áp nguồn ưu tiên theo field/policy version"]
    G --> H["Canonical value + reason + provenance"]
    H --> I["Cross-source consistency metric / quality gate"]
```

Khi một sự kiện đến muộn, hệ thống có thể cần **re-evaluate** lịch sử. Điều đó không làm bản ghi cũ tự động “sai”: cần phân biệt sự kiện **chưa được biết** lúc kiểm tra trước với sự kiện **đã được biết nhưng bị chọn sai**.

## 4. Nguồn ưu tiên nên định nghĩa theo trường

Không phải nguồn nào cũng đáng tin nhất cho **mọi** thuộc tính. Một ma trận giả định:

| Field | Ưu tiên 1 | Ưu tiên 2 | Lý do nghiệp vụ minh họa |
|---|---|---|---|
| `contact_email` | `CRM` | `WEB` | CRM có quy trình xác nhận email liên hệ. |
| `delivery_address` | `WEB` | `CRM` | Địa chỉ giao do khách chọn trực tiếp tại bước checkout. |
| `credit_limit` | `ERP` | Không fallback | Hạn mức tín dụng thuộc thẩm quyền tài chính. |
| `marketing_consent` | Nguồn lưu bằng chứng đồng ý hợp lệ | Theo policy pháp lý | Không ưu tiên theo độ mới đơn thuần hoặc tự phục hồi sự đồng ý đã bị rút. |

**Đây là giả định đào tạo**, không phải kiến trúc bắt buộc. Trong thực tế, chủ dữ liệu phải xác nhận “source of truth” cho từng trường và thời kỳ. Cần quản lý policy, ví dụ:

```yaml
policy_id: customer-survivorship
policy_version: "2026-12-v1"
field_name: contact_email
entity_type: customer
scope: "business_unit = retail"
effective_from: "2026-12-01T00:00:00Z"
effective_to: null
source_priority:
  - {source: CRM, rank: 1}
  - {source: WEB, rank: 2}
tie_strategy: quarantine
clear_strategy: authoritative_clear_wins
missing_source_strategy: fallback_to_next_source
minimum_source_quality: approved
owner: "Customer Data Steward"
approval_status: APPROVED
```

Chính sách này nêu ba điều độc lập:

- **Ưu tiên nguồn**: CRM hơn WEB khi cả hai có trạng thái đủ điều kiện.
- **Ưu tiên thời gian**: bên trong CRM, chọn trạng thái cập nhật mới nhất theo thứ tự nguồn được tin cậy.
- **Xử lý sự kiện đặc biệt**: `CLEAR` của nguồn được chọn **không đồng nghĩa không có dữ liệu** để tự fallback; hòa không thể xác minh thì quarantine.

### 4.1. Các tiền đề trước khi xếp hạng

Xếp hạng không được dùng để “hợp pháp hóa” dữ liệu sai:

1. Xác minh **identity mapping**: đúng một canonical entity cho khóa nguồn trong thời gian hiệu lực.
2. Xác minh **schema và kiểu**: `source_system`/`field_name` hợp lệ; timestamp có thể parse; operation là `SET/CLEAR`.
3. Kiểm tra **completeness/validity** của payload: `SET` có giá trị đúng hợp đồng; `CLEAR` đúng biểu diễn.
4. Kiểm tra **retry và uniqueness**: cùng `(source_system,event_id)` không được có hai nội dung logic khác nhau.
5. Kiểm tra **phiên bản policy**: một thứ tự ưu tiên hiệu lực, không có cấu hình trùng/cạnh tranh không được giải quyết.
6. Kiểm tra **độ tin cậy của nguồn**: release, provenance, xác minh giá trị và freshness trong SLA nếu contract yêu cầu.

Nếu dữ liệu ưu tiên số 1 **không hợp lệ hoặc hỏng nguồn**, không được âm thầm lấy giá trị từ nguồn số 2 và gọi là “đã nhất quán”. Cần chính sách fallback được phê duyệt, ghi `SOURCE_UNAVAILABLE`/`INVALID_PRIORITY_SOURCE` và theo dõi coverage.

## 5. Thuật toán giải quyết xung đột có thể tái hiện

Quy trình chuẩn cho một tập `(entity_id, field_name)`:

| Bước | Hoạt động | Nếu không đạt |
|---|---|---|
| **1. Khóa phiên bản** | Chốt `run_id`, `as_of`, `knowledge_cutoff`, `policy_version`, phiên bản chuẩn hóa và mapping thực thể. | `NOT_EVALUATED / CONFIG_MISSING`. |
| **2. Tập kỳ vọng** | Lấy từ manifest/canonical entity list, không chỉ các khóa có cập nhật. | Nếu thiếu population, không thể đo coverage toàn phần. |
| **3. Xác minh sự kiện** | Kiểu, mã sự kiện, khóa, `SET/CLEAR`, tính toàn vẹn và retry. | Quarantine hoặc `NOT_EVALUATED`, không lọc âm thầm. |
| **4. Lọc hai thời gian** | `event_at <= as_of` và `ingested_at <= knowledge_cutoff`. | Sự kiện ngoài cutoff không được dùng để tái hiện run. |
| **5. Mỗi nguồn một trạng thái** | Chọn sự kiện mới nhất theo thứ tự nguồn; xử lý hòa có kiểm soát. | `UNRESOLVED_SAME_SOURCE_TIE` nếu hai giá trị khác nhau cùng thứ tự. |
| **6. Áp mức ưu tiên** | Xếp các trạng thái hiện hành theo policy của **field**. | `UNRESOLVED_PRIORITY_TIE` hoặc `POLICY_MISSING`. |
| **7. Xử lý lệnh xóa** | `CLEAR` có thẩm quyền được đánh `CLEARED` theo policy. | Không tự hồi sinh giá trị từ nguồn thấp. |
| **8. Ghi bằng chứng** | Giá trị canonical hoặc null, nguồn thắng, event ID, thời điểm, ứng viên thua, reason, policy version. | Không được chỉ lưu giá trị cuối mà mất lineage. |
| **9. Kiểm tra hậu hợp nhất** | Cross-field validity, uniqueness, giới hạn miền, phụ thuộc nghiệp vụ. | Quarantine record hợp nhất nếu trạng thái không hợp lệ. |

### 5.1. Bốn trạng thái của **quyết định hợp nhất**

| Resolution status | Ý nghĩa | Có canonical value không? |
|---|---|---|
| `RESOLVED` | Chọn được một giá trị `SET` hợp lệ, dựa trên policy. | **Có**. |
| `CLEARED` | Nguồn có thẩm quyền xác nhận xóa giá trị. | **Không**, nhưng là quyết định hợp lệ theo policy. |
| `UNRESOLVED` | Có xung đột mà policy không thể phân giải đáng tin. | **Không**, cần manual review. |
| `NOT_EVALUATED` | Thiếu policy, dữ liệu, version hoặc điều kiện tin cậy. | **Không**, cần khắc phục điều kiện đánh giá. |

Nếu không có ứng viên nào cho một khóa kỳ vọng, có thể dùng lý do `NO_CANDIDATE` trong `NOT_EVALUATED` hoặc một trạng thái `NO_EVIDENCE` riêng trong hệ thống chi tiết. **Không suy diễn thành `CLEARED`** nếu không có lệnh CLEAR.

### 5.2. Phân biệt quyết định hợp nhất với kiểm tra chất lượng

Một hồ sơ có `CRM.email = a@crm.example` và `WEB.email = b@web.example` có thể:

- `resolution_status = RESOLVED` vì policy chọn CRM;
- `cross_source_consistency = FAIL` vì hai nguồn không đồng thuận;
- `completeness = PASS` vì canonical email hiện diện;
- `validity` có thể `PASS` nếu email đạt hợp đồng định dạng;
- `accuracy` **chưa được chứng minh** nếu không có bằng chứng xác minh độc lập.

Vì vậy **không** công bố “100% nhất quán” chỉ vì bộ resolver luôn chọn được một giá trị. Hệ thống cần giữ **conflict_flag**, **winning_source**, **losing_sources** và các tín hiệu chưa đủ bằng chứng.

## 6. Bộ ví dụ xuyên suốt

Giả sử chính sách `2026-12-v1` đã duyệt: với `contact_email`, `CRM` ưu tiên 1, `WEB` ưu tiên 2; với `delivery_address`, `WEB` ưu tiên 1, `CRM` ưu tiên 2. Thời điểm đánh giá:

- `as_of = 2026-12-10 12:00:00+00`.
- `knowledge_cutoff = 2026-12-10 15:00:00+00`.
- Các giá trị `SET` đã được kiểm tra kiểu và chuẩn hóa theo phiên bản contract; ví dụ email chỉ là chuỗi minh họa, không chứng minh xác minh email thực tế.

| Entity/field | Sự kiện có thể nhìn thấy | Quyết định |
|---|---|---|
| `C01/contact_email` | CRM `SET a@crm.example` lúc 08/12 08:00; WEB `SET b@web.example` lúc 09/12 10:00. | **RESOLVED → CRM**. WEB mới hơn nhưng có mức ưu tiên thấp hơn; ghi bất đồng nguồn. |
| `C02/contact_email` | Chỉ WEB `SET c@web.example` lúc 09/12. | **RESOLVED → WEB** theo fallback do chưa có ứng viên CRM. |
| `C03/contact_email` | CRM gửi hai `SET` khác nhau, cùng `event_at = 09/12 09:00`; WEB có một giá trị. | **UNRESOLVED**, không đoán một bản CRM hoặc lén fallback WEB. |
| `C04/contact_email` | CRM `SET old@crm.example` ngày 07/12, tiếp theo `CLEAR` ngày 09/12; WEB còn `SET web@web.example`. | **CLEARED**, không hồi sinh giá trị WEB. |
| `C05/delivery_address` | CRM `SET Địa chỉ CRM`; WEB `SET Địa chỉ WEB`. | **RESOLVED → WEB** vì policy riêng cho địa chỉ giao. |
| `C06/contact_email` | CRM `SET recent@crm.example` với `event_at` 09/12 10:00, nạp 09/12 10:03; CRM `SET old@crm.example` với `event_at` 08/12 16:00, nạp muộn 10/12 13:00. | **RESOLVED → recent@crm.example** vì chọn sự kiện mới nhất theo `event_at`, không theo thời điểm nạp. |

Trong sáu nhóm quan sát:

- **4** nhóm có giá trị canonical (`C01`, `C02`, `C05`, `C06`).
- **1** nhóm được xóa có chủ đích (`C04`).
- **1** nhóm chưa phân giải được (`C03`).

Nếu population kỳ vọng đúng sáu nhóm này và preflight đầy đủ, **decision coverage = 5/6 ≈ 83,33%**, còn **usable-value coverage = 4/6 ≈ 66,67%**. Hai tỷ lệ khác nhau: `CLEARED` là một quyết định hợp lệ nhưng **không tạo giá trị để sử dụng**. Một trường email bắt buộc có thể vẫn thất bại ở completeness sau khi bị CLEAR, tùy chính sách nghiệp vụ và quyền riêng tư.

## 7. PostgreSQL: xếp hạng có kiểm soát theo nguồn và lịch sử

Ví dụ sau sử dụng một tập nhỏ `VALUES` để có thể chạy độc lập trên PostgreSQL. Cột `operation` chỉ nhận `SET/CLEAR`; `event_at` và `ingested_at` là `timestamptz`. Tất cả mốc hiển thị theo UTC.

**Các tiền đề của ví dụ:** `event_id` duy nhất sau dedupe retry; mapping `entity_id` đã xác minh; bảng policy không có rank chồng nhau ngoài các trường hợp được phát hiện; metadata nguồn đáng tin; `SET` phải có `value_text` có nội dung và `CLEAR` phải có giá trị null.

```sql
WITH updates(
    entity_id, field_name, source_system, event_id,
    event_at, ingested_at, operation, value_text
) AS (
    VALUES
        ('C01','contact_email','CRM','crm-101',
         '2026-12-08 08:00+00'::timestamptz,
         '2026-12-08 08:05+00'::timestamptz,'SET','a@crm.example'),
        ('C01','contact_email','WEB','web-101',
         '2026-12-09 10:00+00'::timestamptz,
         '2026-12-09 10:02+00'::timestamptz,'SET','b@web.example'),
        ('C02','contact_email','WEB','web-201',
         '2026-12-09 11:00+00'::timestamptz,
         '2026-12-09 11:01+00'::timestamptz,'SET','c@web.example'),
        ('C03','contact_email','CRM','crm-301',
         '2026-12-09 09:00+00'::timestamptz,
         '2026-12-09 09:03+00'::timestamptz,'SET','first@crm.example'),
        ('C03','contact_email','CRM','crm-302',
         '2026-12-09 09:00+00'::timestamptz,
         '2026-12-09 09:04+00'::timestamptz,'SET','second@crm.example'),
        ('C03','contact_email','WEB','web-301',
         '2026-12-09 11:00+00'::timestamptz,
         '2026-12-09 11:03+00'::timestamptz,'SET','fallback@web.example'),
        ('C04','contact_email','CRM','crm-401',
         '2026-12-07 10:00+00'::timestamptz,
         '2026-12-07 10:02+00'::timestamptz,'SET','old@crm.example'),
        ('C04','contact_email','CRM','crm-402',
         '2026-12-09 08:00+00'::timestamptz,
         '2026-12-09 08:01+00'::timestamptz,'CLEAR',NULL),
        ('C04','contact_email','WEB','web-401',
         '2026-12-09 12:00+00'::timestamptz,
         '2026-12-09 12:03+00'::timestamptz,'SET','web@web.example'),
        ('C05','delivery_address','CRM','crm-501',
         '2026-12-08 11:00+00'::timestamptz,
         '2026-12-08 11:01+00'::timestamptz,'SET','Dia chi CRM'),
        ('C05','delivery_address','WEB','web-501',
         '2026-12-09 14:00+00'::timestamptz,
         '2026-12-09 14:03+00'::timestamptz,'SET','Dia chi WEB'),
        ('C06','contact_email','CRM','crm-601',
         '2026-12-09 10:00+00'::timestamptz,
         '2026-12-09 10:03+00'::timestamptz,'SET','recent@crm.example'),
        ('C06','contact_email','CRM','crm-600',
         '2026-12-08 16:00+00'::timestamptz,
         '2026-12-10 13:00+00'::timestamptz,'SET','old@crm.example')
),
policy(field_name, source_system, priority) AS (
    VALUES
        ('contact_email','CRM',1),
        ('contact_email','WEB',2),
        ('delivery_address','WEB',1),
        ('delivery_address','CRM',2)
),
visible AS (
    SELECT u.*,
        CASE
            WHEN operation = 'SET'
             AND NULLIF(BTRIM(value_text), '') IS NOT NULL THEN TRUE
            WHEN operation = 'CLEAR'
             AND value_text IS NULL THEN TRUE
            ELSE FALSE
        END AS payload_valid
    FROM updates AS u
    WHERE u.event_at <= '2026-12-10 12:00+00'::timestamptz
      AND u.ingested_at <= '2026-12-10 15:00+00'::timestamptz
),
source_ordered AS (
    SELECT v.*,
        DENSE_RANK() OVER (
            PARTITION BY entity_id, field_name, source_system
            ORDER BY event_at DESC
        ) AS recency_rank
    FROM visible AS v
),
source_state AS (
    SELECT
        entity_id, field_name, source_system,
        MIN(event_at) AS chosen_event_at,
        MIN(event_id) AS evidence_event_id,
        COUNT(*) AS events_at_latest_time,
        COUNT(DISTINCT (operation, value_text)) AS distinct_states,
        BOOL_AND(payload_valid) AS payloads_valid,
        MIN(operation) AS operation,
        MIN(value_text) AS value_text
    FROM source_ordered
    WHERE recency_rank = 1
    GROUP BY entity_id, field_name, source_system
),
priority_ordered AS (
    SELECT s.*, p.priority,
        DENSE_RANK() OVER (
            PARTITION BY s.entity_id, s.field_name
            ORDER BY p.priority
        ) AS priority_rank
    FROM source_state AS s
    JOIN policy AS p
      ON p.field_name = s.field_name
     AND p.source_system = s.source_system
),
top_source AS (
    SELECT *
    FROM priority_ordered
    WHERE priority_rank = 1
),
resolved AS (
    SELECT
        entity_id, field_name,
        COUNT(*) AS sources_at_top_priority,
        MAX(distinct_states) AS max_distinct_states,
        BOOL_AND(payloads_valid) AS all_payloads_valid,
        MIN(source_system) AS selected_source,
        MIN(evidence_event_id) AS evidence_event_id,
        MIN(operation) AS selected_operation,
        MIN(value_text) AS selected_value
    FROM top_source
    GROUP BY entity_id, field_name
)
SELECT
    entity_id, field_name,
    CASE
        WHEN sources_at_top_priority > 1
            THEN 'UNRESOLVED_PRIORITY_TIE'
        WHEN max_distinct_states > 1
            THEN 'UNRESOLVED_SAME_SOURCE_TIE'
        WHEN all_payloads_valid IS DISTINCT FROM TRUE
            THEN 'NOT_EVALUATED_INVALID_EVENT'
        WHEN selected_operation = 'CLEAR'
            THEN 'CLEARED'
        ELSE 'RESOLVED'
    END AS resolution_status,
    CASE
        WHEN sources_at_top_priority = 1
         AND max_distinct_states = 1
         AND all_payloads_valid
         AND selected_operation = 'SET'
        THEN selected_value
        ELSE NULL
    END AS canonical_value,
    selected_source, evidence_event_id
FROM resolved
ORDER BY entity_id, field_name;
```

**Kết quả kỳ vọng**: `C01` chọn CRM, `C02` chọn WEB, `C03` hòa cùng nguồn và không phân giải, `C04` được CLEAR, `C05` chọn WEB, `C06` chọn sự kiện CRM có `event_at` mới hơn dù nạp sớm hơn.

### 7.1. Những chi tiết bảo vệ tính đúng đắn

1. `DENSE_RANK` **giữ tất cả sự kiện cùng `event_at` cao nhất** của một nguồn; `ROW_NUMBER` kèm `ORDER BY event_id` có thể chọn ngẫu nhiên một ý nghĩa nghiệp vụ khi nguồn không có phiên bản đủ tin cậy.
2. `COUNT(DISTINCT (operation, value_text))` kiểm tra các **trạng thái khác nhau** tại mốc mới nhất. Nếu hai sự kiện đúng cùng trạng thái, có thể chọn `MIN(event_id)` làm **đại diện lineage**, không dùng `MIN(value_text)` để hóa giải hai giá trị khác nhau: khi `distinct_states > 1`, không công bố giá trị.
3. Sau khi có một trạng thái cho từng nguồn, mới áp `priority` **theo field**; `DENSE_RANK` lần hai phát hiện hai nguồn có **cùng mức ưu tiên**. Trong hệ thống thật, policy nên có constraint ngăn cấu hình nhập nhằng ngay từ lúc phát hành.
4. `CLEAR` từ nguồn được chọn được giữ lại dưới trạng thái `CLEARED`. Một phép `WHERE value_text IS NOT NULL` trước khi xếp hạng sẽ xóa mất lệnh CLEAR và có thể hồi sinh giá trị cũ.
5. Cột `canonical_value` cố tình null với `UNRESOLVED` hoặc `NOT_EVALUATED`. **Giá trị null không đồng nghĩa dữ liệu “đã được xóa”**; phải đọc cùng `resolution_status` và `reason_code`.
6. Truy vấn học tập chỉ tạo các cặp entity–field có **ít nhất một sự kiện nhìn thấy** và có policy. Muốn báo cáo đủ, phải `LEFT JOIN` thêm **expected entity–field population** từ manifest để phát hiện `NO_CANDIDATE`.
7. Truy vấn giả định metadata sự kiện đã vượt preflight. Một sự kiện có `event_at` null hoặc nguồn chưa có policy sẽ bị bỏ khỏi một số bước; trong sản xuất cần **đếm và chặn/quarantine riêng** các trường hợp đó, không xem đầu ra còn lại là toàn bộ dữ liệu.

### 7.2. Phát hiện nguồn chưa được cấu hình ưu tiên

Với bảng thật `dq_field_updates` và bảng policy `dq_source_priority`, chạy kiểm tra phạm vi trước khi resolver:

```sql
SELECT
    u.field_name,
    u.source_system,
    COUNT(*) AS updates_without_policy
FROM dq_field_updates AS u
LEFT JOIN dq_source_priority AS p
  ON p.policy_version = :policy_version
 AND p.field_name = u.field_name
 AND p.source_system = u.source_system
 AND p.valid_from <= CAST(:as_of AS timestamptz)
 AND (
      p.valid_to IS NULL
      OR CAST(:as_of AS timestamptz) < p.valid_to
 )
WHERE u.run_input_id = :run_input_id
  AND u.event_at <= CAST(:as_of AS timestamptz)
  AND u.ingested_at <= CAST(:knowledge_cutoff AS timestamptz)
  AND p.policy_version IS NULL
GROUP BY u.field_name, u.source_system;
```

Nếu có hàng trả về, phải xử lý `POLICY_MISSING`. Ngoài ra cần constraint ngăn hai bản policy cùng `(policy_version, field_name, source_system)` **cùng hiệu lực**, và phải có đúng một thứ tự ưu tiên chấp nhận được cho mỗi field. Cần xác minh `valid_to > valid_from` và trạng thái `APPROVED` trước khi kích hoạt policy.

### 7.3. Phát hiện retry mâu thuẫn

Cùng `(source_system, event_id)` phải đại diện **một sự kiện logic**, dù nạp lại nhiều lần. Đây là một kiểm tra ví dụ về xung đột payload:

```sql
SELECT
    source_system,
    event_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
        entity_id, field_name, event_at, operation, value_text
    )) AS distinct_logical_payloads
FROM dq_field_updates
WHERE run_input_id = :run_input_id
GROUP BY source_system, event_id
HAVING COUNT(DISTINCT (
    entity_id, field_name, event_at, operation, value_text
)) > 1;
```

Nếu `distinct_logical_payloads > 1`, đó là **xung đột cùng event ID** cần kiểm tra nguồn hoặc mapping. Nếu chỉ có nhiều bản sao giống hệt, có thể dedupe idempotent theo event ID, nhưng phải giữ log retry để giám sát. `ingested_at` khác nhau do retry không nhất thiết khiến payload logic khác nhau; cần lưu **thời điểm thấy lần đầu** để tái hiện knowledge cutoff chính xác.

## 8. Java 17: mô hình hóa resolution không phụ thuộc thứ tự danh sách

Java có thể thực thi cùng thuật toán trong ingestion/service. Ví dụ sau giả định các event **đã được dedupe theo ID**, kiểm tra nguồn và mapping; một `SET` rỗng hoặc `CLEAR` có giá trị là payload sai. Không dùng thứ tự xuất hiện trong `List` làm tie-break.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class CustomerFieldResolver {
    enum Operation { SET, CLEAR }
    enum Decision { RESOLVED, CLEARED, UNRESOLVED, NOT_EVALUATED }

    record Key(String entityId, String fieldName) {}
    record PolicyKey(String fieldName, String source) {}
    record State(Operation operation, String value) {}

    record Update(
        String entityId,
        String fieldName,
        String source,
        String eventId,
        Instant eventAt,
        Instant ingestedAt,
        Operation operation,
        String value
    ) {}

    record SourceState(
        String source,
        int priority,
        boolean ambiguous,
        boolean payloadValid,
        Operation operation,
        String value,
        String evidenceEventId
    ) {}

    record Result(
        Key key,
        Decision decision,
        String canonicalValue,
        String selectedSource,
        String evidenceEventId,
        String reasonCode
    ) {}

    private static boolean validPayload(Update u) {
        return switch (u.operation()) {
            case SET -> u.value() != null && !u.value().isBlank();
            case CLEAR -> u.value() == null;
        };
    }

    public static List<Result> resolve(
        List<Update> updates,
        Map<PolicyKey, Integer> priorities,
        Instant asOf,
        Instant knowledgeCutoff
    ) {
        Objects.requireNonNull(updates);
        Objects.requireNonNull(priorities);
        Objects.requireNonNull(asOf);
        Objects.requireNonNull(knowledgeCutoff);

        Map<Key, Map<String, List<Update>>> groups = new HashMap<>();
        Set<String> observedEventIds = new HashSet<>();

        for (Update u : updates) {
            Objects.requireNonNull(u);
            if (u.entityId() == null || u.fieldName() == null
                    || u.source() == null || u.eventId() == null
                    || u.eventAt() == null || u.ingestedAt() == null
                    || u.operation() == null) {
                throw new IllegalArgumentException(
                    "Missing event metadata: validate before resolution");
            }
            // Production: dedupe/verify event ID at ingest, including
            // equality of the logical payload across retries.
            String eventKey = u.source() + "\u0000" + u.eventId();
            if (!observedEventIds.add(eventKey)) {
                throw new IllegalArgumentException(
                    "Duplicate event ID: require upstream idempotent dedupe");
            }
            if (u.eventAt().isAfter(asOf)
                    || u.ingestedAt().isAfter(knowledgeCutoff)) {
                continue;
            }
            Key key = new Key(u.entityId(), u.fieldName());
            groups.computeIfAbsent(key, k -> new HashMap<>())
                .computeIfAbsent(u.source(), k -> new ArrayList<>()).add(u);
        }

        List<Result> results = new ArrayList<>();
        for (var entry : groups.entrySet()) {
            Key key = entry.getKey();
            List<SourceState> sourceStates = new ArrayList<>();
            boolean missingPolicy = false;

            for (var sourceEntry : entry.getValue().entrySet()) {
                String source = sourceEntry.getKey();
                Integer priority = priorities.get(
                    new PolicyKey(key.fieldName(), source));
                if (priority == null || priority < 1) {
                    missingPolicy = true;
                    continue;
                }

                List<Update> fromSource = sourceEntry.getValue();
                Instant newest = fromSource.stream()
                    .map(Update::eventAt)
                    .max(Comparator.naturalOrder()).orElseThrow();
                List<Update> latest = fromSource.stream()
                    .filter(u -> u.eventAt().equals(newest))
                    .toList();

                // SET cùng giá trị hoặc CLEAR cùng payload không mâu thuẫn.
                Set<State> variants = new HashSet<>();
                for (Update u : latest) {
                    variants.add(new State(u.operation(), u.value()));
                }

                Update evidence = latest.stream()
                    .min(Comparator.comparing(Update::eventId))
                    .orElseThrow();
                boolean valid = latest.stream().allMatch(
                    CustomerFieldResolver::validPayload);
                sourceStates.add(new SourceState(
                    source, priority, variants.size() > 1, valid,
                    evidence.operation(), evidence.value(),
                    evidence.eventId()));
            }

            if (missingPolicy) {
                results.add(new Result(
                    key, Decision.NOT_EVALUATED, null, null, null,
                    "POLICY_MISSING"));
                continue;
            }
            int bestPriority = sourceStates.stream()
                .mapToInt(SourceState::priority).min().orElseThrow();
            List<SourceState> best = sourceStates.stream()
                .filter(s -> s.priority() == bestPriority).toList();

            if (best.size() != 1) {
                results.add(new Result(
                    key, Decision.UNRESOLVED, null, null, null,
                    "EQUAL_PRIORITY"));
                continue;
            }
            SourceState selected = best.get(0);
            if (selected.ambiguous()) {
                results.add(new Result(
                    key, Decision.UNRESOLVED, null, selected.source(),
                    null, "SAME_SOURCE_TIE"));
            } else if (!selected.payloadValid()) {
                results.add(new Result(
                    key, Decision.NOT_EVALUATED, null, selected.source(),
                    selected.evidenceEventId(), "INVALID_SOURCE_EVENT"));
            } else if (selected.operation() == Operation.CLEAR) {
                results.add(new Result(
                    key, Decision.CLEARED, null, selected.source(),
                    selected.evidenceEventId(), "AUTHORITATIVE_CLEAR"));
            } else {
                results.add(new Result(
                    key, Decision.RESOLVED, selected.value(),
                    selected.source(), selected.evidenceEventId(), "SELECTED"));
            }
        }

        results.sort(
            Comparator.comparing((Result r) -> r.key().entityId())
                .thenComparing(r -> r.key().fieldName()));
        return List.copyOf(results);
    }
}
```

**Lưu ý vận hành của mã Java:**

- `List` đầu vào đã được **dedupe và kiểm tra event ID** trước khi gọi. Ví dụ ném lỗi khi còn cùng `(source,event_id)` để không tự lặng lẽ chọn một bản; trong production, bước ingest có thể chấp nhận retry **cùng payload logic**, ghi lại thời điểm đầu tiên nhận được và loại bản sao theo cơ chế idempotent. Nếu có cùng event ID nhưng nội dung khác nhau, mở sự cố nguồn.
- `Map<PolicyKey, Integer>` là **policy đã giải quyết phạm vi/hiệu lực và được duyệt cho run**, không lấy lại cấu hình mới giữa chừng. Tạo snapshot bất biến và lưu `policy_version` cùng kết quả.
- Java `String.isBlank()` nhận diện một tập ký tự trắng Unicode khác với `BTRIM` mặc định ở PostgreSQL. Cần một **contract chuẩn hóa chung** và golden cases trước khi khẳng định hai implementation tương đương với mọi Unicode.
- Mã chỉ trả các nhóm có sự kiện đã nhìn thấy. Để tạo `NO_CANDIDATE` và đo coverage trên mọi khách/trường kỳ vọng, join thêm **expected entity–field list** ở tầng orchestration.
- Nếu nghiệp vụ cho phép nhiều bản ở cùng `event_at` nhưng có `source_sequence` được bảo đảm, có thể mở rộng thứ tự chọn theo sequence. Không sử dụng `eventId` lexicographic làm phép đo độ mới; trong ví dụ nó chỉ là ID bằng chứng khi các giá trị **đã bằng nhau**.

## 9. Xử lý cập nhật đến muộn, sửa lịch sử và xóa giá trị

### 9.1. Replay phải nêu rõ chế độ

**Reproduce:** dùng cùng `raw/event snapshot`, `as_of`, `knowledge_cutoff`, identity mapping, policy/normalization version để tái tạo **kết quả đã biết ở lần chạy gốc**.

**Re-evaluate:** dùng sự kiện đến muộn, sửa dữ liệu nguồn hoặc policy mới để đánh giá lại cùng mốc nghiệp vụ, và lưu **một kết quả mới**. Ví dụ tại cutoff cũ hệ thống chưa thấy sự kiện `crm-200`; tại cutoff mới thấy nhưng trạng thái email vẫn là `crm-201` vì `crm-200.event_at` cũ hơn. Việc quan sát sự kiện mới không có nghĩa kết quả canonical phải thay đổi.

Một **correction** có chủ đích cho sự kiện cũ là trường hợp khác với event đến muộn thông thường. Nguồn cần cung cấp `correction_of_event_id`, `revision` hoặc version có thứ tự tin cậy. Nếu chỉ dùng `event_at` thì một bản sửa thuộc thời điểm lịch sử có thể không thay thế đúng sự kiện cần sửa; nên thiết kế thêm logic supersession có version.

### 9.2. Bi-temporal: “đúng tại thời điểm nào, biết tại thời điểm nào?”

Hai câu hỏi phải được tách:

1. **Giá trị có hiệu lực lúc 09/12 10:00 là gì?** → dùng valid/business time.
2. **Vào 10/12 08:00, hệ thống đã biết gì về giá trị đó?** → dùng knowledge/transaction time.

Nếu dữ liệu có yêu cầu kiểm toán, lưu lịch sử **có thể truy xuất cả hai chiều thời gian**. Việc ghi đè bảng current mà không giữ event/release sẽ làm mất khả năng giải thích khi dashboard hôm nay khác dashboard hôm qua.

### 9.3. Khi nào được fallback?

Một chính sách dễ gây lỗi là “CRM không có giá trị thì chọn WEB”. Nhưng phải phân biệt:

- **CRM chưa bao giờ gửi trường email:** có thể fallback WEB nếu policy cho phép.
- **CRM gửi `CLEAR`:** đó là một **quyết định xóa**; ví dụ policy không fallback.
- **CRM gửi `SET` không hợp lệ:** cần cách ly/đánh `NOT_EVALUATED` hoặc chỉ fallback nếu policy ghi rõ **được phép, có cảnh báo và có bằng chứng**.
- **CRM đã quá hạn freshness:** cần quyết định **stale source quarantine** hay **fallback có giám sát**, chứ không luôn ưu tiên nó.
- **CRM và WEB gửi hai giá trị khác nhau:** có thể chọn CRM làm canonical, nhưng vẫn phải ghi bất đồng nguồn để data steward xử lý.

Nếu hồ sơ có dữ liệu nhạy cảm, quyền rút lại sự đồng ý/xóa dữ liệu có thể **khống chế mọi quy tắc ưu tiên nguồn**. Không dùng “khôi phục giá trị từ nguồn phụ” như một hành động tự động vô điều kiện.

## 10. Metric: đo bất đồng chứ không chỉ đo khả năng chọn được giá trị

Cần theo dõi ít nhất hai nhóm chỉ số:

### 10.1. Kết quả resolver

\[
\text{Decision Coverage}(\%) =
100\times
\frac{\#(\mathrm{RESOLVED})+\#(\mathrm{CLEARED})}
{\#(\mathrm{ExpectedEntityFields})}
\]

\[
\text{Usable Value Coverage}(\%) =
100\times
\frac{\#(\mathrm{RESOLVED\ with\ nonnull\ canonical\ value})}
{\#(\mathrm{ExpectedEntityFields\ requiring\ a\ value})}
\]

Nếu policy cho phép trường tùy chọn được `CLEARED`, một quyết định xóa có thể là hợp lệ về resolution nhưng không tính vào **usable value**. Với trường bắt buộc có giá trị, cần rule completeness riêng. Nếu mẫu số bằng 0, báo `N/A`, không tự báo 100%.

### 10.2. Chất lượng giữa các nguồn

| Metric | Định nghĩa rõ mẫu số | Câu hỏi |
|---|---|---|
| **Cross-source disagreement rate** | Số entity–field có ít nhất hai **nguồn đủ điều kiện so sánh** cung cấp trạng thái khác nhau / số entity–field có từ hai nguồn đủ điều kiện. | Có bao nhiêu nhóm bất đồng? |
| **Same-source ambiguous rate** | Số nhóm có hai giá trị khác nhau cùng mức thứ tự nguồn / số nhóm có các sự kiện cùng mức thứ tự. | Nguồn có vi phạm thứ tự sự kiện không? |
| **Unresolved rate** | Số entity–field `UNRESOLVED` / số entity–field kỳ vọng. | Bao nhiêu cần người xử lý? |
| **Missing-policy rate** | Số nhóm thuộc nguồn/field chưa có policy hiệu lực / số nhóm cần cấu hình. | Rule coverage có bị hụt? |
| **Authoritative-clear count** | Số nhóm được `CLEARED` theo policy trong kỳ. | Có thay đổi bất thường trong hành động xóa? |
| **Late-event rate** | Số sự kiện có `ingested_at − event_at` vượt SLA / số sự kiện đủ điều kiện đo. | Nguồn/pipeline có đến trễ? |
| **Override/source-selection mix** | Số nhóm chọn CRM/WEB/ERP theo từng field / số nhóm có giá trị được chọn. | Tỷ trọng lựa chọn nguồn có đổi đột ngột không? |
| **Post-merge validity** | Số thực thể hợp nhất vượt qua các ràng buộc liên trường / số thực thể đã đánh giá. | Giá trị hợp nhất có tạo trạng thái nghiệp vụ vô lý không? |

**Không có “tỷ lệ xung đột” duy nhất nếu chưa xác định thế nào là xung đột.** Nhóm `C03` có bất đồng **trong cùng nguồn**; `C01` và `C05` bất đồng **giữa hai nguồn SET**; `C04` có một `CLEAR` và một `SET` nên là **khác trạng thái** nhưng không được tính như hai chuỗi giá trị SET chỉ khác nhau. Công bố định nghĩa và mẫu số trước khi so sánh hai dashboard.

### 10.3. Kết hợp outcome của rule với resolution

Ví dụ hai rule độc lập:

- `DQ-CONS-SOURCE-001`: “các nguồn đã đủ điều kiện và có cùng ngữ nghĩa phải đồng thuận về giá trị”. Có bất đồng đáng tin cậy → **`FAIL`** của consistency, **dù resolver chọn được một giá trị**.
- `DQ-RESOLUTION-001`: “mỗi entity–field kỳ vọng phải được giải quyết hoặc CLEAR hợp lệ trong thời hạn SLA”. Nếu `UNRESOLVED` → **`FAIL`** sau khi đủ điều kiện và hết thời hạn; nếu policy hoặc nguồn không sẵn sàng → **`NOT_EVALUATED`** và cần xử lý quality gate.

Lưu `rule_id`, `rule_version`, `run_id`, `reason_code`, `source_event_id` cùng `resolution_status`. **Không đếm một nhóm có ba ứng viên mâu thuẫn là ba bản ghi lỗi** trong metric nhóm; muốn đếm số ứng viên cần metric riêng.

## 11. Quality gate, quarantine và trách nhiệm xử lý

| Tình huống | Rủi ro | Hành động đề xuất |
|---|---|---|
| CRM/WEB bất đồng email, policy CRM đã được duyệt. | Báo cáo có thể chọn giá trị nhưng bất đồng vẫn tồn tại. | Chọn CRM, ghi conflict và cảnh báo theo ngưỡng; đối soát nguồn sai. |
| CRM có hai giá trị email khác nhau cùng `event_at` mà không có sequence. | Không có thứ tự đáng tin. | `UNRESOLVED`; cách ly nhóm, yêu cầu nguồn cung cấp revision hoặc sửa. |
| Nguồn ưu tiên phát `CLEAR`. | Giá trị cũ ở nguồn thấp có thể bị hồi sinh trái ý định. | Giữ `CLEARED`; kiểm tra chính sách bảo vệ dữ liệu và không fallback mặc định. |
| Sự kiện có cùng `event_id` nhưng khác payload. | Dấu hiệu retry/mapping sai hoặc lỗi nguồn. | Chặn chứng nhận các nhóm ảnh hưởng, điều tra ID và provenance. |
| Nguồn ưu tiên bị mất/timeout. | Không thể xác minh trạng thái nguồn. | `NOT_EVALUATED`, alert freshness và fallback chỉ khi policy cho phép. |
| Sau merge, `country_code` và `postal_code` không tương thích. | Giá trị từ từng nguồn đều có mặt nhưng tổ hợp sai. | Chạy cross-field validity, không công bố record hợp nhất sai. |
| Hai nguồn cùng vắng mặt hoàn toàn. | Resolver có thể trả 0 lỗi vì không có nhóm nào. | So với expected entity/field manifest và kiểm tra batch/source presence. |

Quarantine cần lưu **khóa nhóm**, các candidate và provenance, policy đã dùng, lý do không giải quyết, owner phụ trách, độ ưu tiên sự cố và thời điểm retry. Nếu dữ liệu nhạy cảm, chỉ lưu fingerprint/tham chiếu được phân quyền trong bảng cảnh báo, không công khai giá trị cá nhân.

### 11.1. Pipeline tổng thể

```mermaid
flowchart TD
    A["Raw source events"] --> B["Profiling / normalize / validate"]
    B --> C["Entity mapping + dedupe event ID"]
    C --> D["As-of + knowledge cutoff"]
    D --> E["Latest source state (SET/CLEAR)"]
    E --> F["Field-level priority policy"]
    F --> G{"Decision?"}
    G -->|RESOLVED / CLEARED| H["Canonical view + provenance"]
    G -->|UNRESOLVED| I["Review/quarantine"]
    G -->|NOT_EVALUATED| J["Config/reference/coverage incident"]
    H --> K["Cross-source & post-merge checks"]
    K --> L{"Quality gate đạt?"}
    L -->|Có| M["Publish + metrics"]
    L -->|Không| I
    I --> N["Fix upstream / approve policy / replay"]
    J --> N
    N --> D
```

Một quy trình thực tế cần giám sát **độ mới của từng nguồn**, **lượng sự kiện**, **sự biến đổi phân bố nguồn được chọn**, **số giá trị CLEAR**, **sự kiện quá hạn**, **tỷ lệ conflict** và **thời gian giải quyết thủ công**. Bất thường chỉ là tín hiệu điều tra; không được sửa chính sách ưu tiên một cách âm thầm để giảm báo động.

## 12. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Nguyên tắc đúng |
|---|---|---|
| Chọn `MAX(ingested_at)` làm current value. | Sự kiện cũ đến muộn ghi đè sự kiện mới. | Dùng thứ tự nguồn `event_at/sequence` được xác minh; `ingested_at` cho knowledge cutoff. |
| Dùng một thứ tự ưu tiên cho toàn bộ customer profile. | Trường thuộc thẩm quyền khác bị ghi đè sai. | Policy **theo field và scope**. |
| Loại `NULL` trước khi xếp hạng. | Lệnh CLEAR biến mất, giá trị cũ sống lại. | Phân biệt field absent, SET lỗi và CLEAR được xác nhận. |
| Dùng `ROW_NUMBER ORDER BY event_id` phá hòa cho dữ liệu mâu thuẫn. | Lựa chọn ổn định kỹ thuật nhưng vô căn cứ nghiệp vụ. | Đòi nguồn cung cấp sequence/version hoặc đánh UNRESOLVED. |
| Không lưu bản thay đổi và policy version. | Không thể tái hiện dashboard/kiểm toán. | Pin run, as-of, cutoff, source release, mapping, policy/version. |
| Coi “đã chọn nguồn thắng” là dữ liệu nhất quán. | Tỷ lệ conflict bị che. | Phân biệt `resolution_status` và `consistency_outcome`. |
| Tự fallback khi nguồn ưu tiên có CLEAR hoặc bị lỗi. | Có thể hồi sinh giá trị đã xóa và che sự cố. | Chính sách fallback rõ và quản trị quyền xóa. |
| Dùng regex/chuẩn hóa tùy tiện để làm hai nguồn khớp. | Hủy dữ liệu gốc, có thể tạo khớp giả. | Chuẩn hóa có phiên bản, raw lineage, kiểm thử ngữ nghĩa. |
| Chỉ thống kê các nhóm có event. | Nhóm không có dữ liệu biến mất. | Join expected entity–field population và theo dõi coverage. |
| Không kiểm tra quan hệ sau khi merge. | Tổ hợp các trường từ nhiều nguồn có thể vô lý. | Chạy validity/consistency hậu hợp nhất. |

## 13. Bài thực hành: resolver có thể tái hiện

Áp policy và sáu nhóm ở mục 6, coi mọi update đã hợp lệ và dedupe. Trừ khi đề bài nói khác, `as_of = 10/12/2026 12:00 UTC` và `knowledge_cutoff = 10/12/2026 15:00 UTC`.

### Bài 1 — Chọn nguồn và giải thích

1. Xác định `selected_source`, `canonical_value` và `resolution_status` của `C01`–`C06`.
2. Vì sao `C01` không chọn WEB dù cập nhật WEB mới hơn? Vì sao `C05` lại chọn WEB?
3. Vì sao `C03` không thể chọn giá trị CRM có `event_id` nhỏ hơn hoặc `ingested_at` mới hơn?
4. Nếu `C04` có bản WEB còn giá trị cũ, có được phép dùng WEB sau khi CRM gửi CLEAR không?
5. Tính `decision coverage` và `usable-value coverage` khi population kỳ vọng đúng sáu nhóm.

### Bài 2 — Sự kiện đến muộn và replay

Với `C06`, giả sử một lần đánh giá sớm có `knowledge_cutoff = 10/12/2026 12:00 UTC`, sau đó đánh giá lại lúc 15:00 UTC.

1. Mỗi lần chạy quan sát được những sự kiện CRM nào?
2. Giá trị canonical có khác nhau không? Vì sao?
3. Nếu sự kiện đến muộn có `event_at = 10/12/2026 11:00 UTC` và giá trị khác, kết quả có thể đổi như thế nào?
4. Cần giữ những metadata nào để tái hiện cả hai lần đánh giá?

### Bài 3 — Policy thay đổi và dữ liệu được xóa

Chủ dữ liệu muốn đổi ưu tiên `contact_email` thành WEB trước CRM từ ngày 11/12.

1. Nếu `as_of` vẫn là 10/12 và dùng policy version cũ, `C01` có được đổi kết quả không?
2. Nếu re-evaluate với policy mới, có cần ghi run/version mới và so sánh trước–sau không?
3. Nếu một khách đã yêu cầu xóa email, tại sao chọn WEB từ dữ liệu cũ có thể gây rủi ro?
4. Đề xuất cơ chế phê duyệt, thử shadow-run và rollback của policy.

### Bài 4 — Viết SQL và Java

1. Bổ sung vào query PostgreSQL bước so với danh sách `expected_entity_fields` để tạo `NOT_EVALUATED / NO_CANDIDATE` cho nhóm không có event.
2. Bổ sung truy vấn phát hiện `event_id` lặp nhưng payload khác, sau đó nêu hành động quality gate.
3. Trong Java, thiết kế test đảo thứ tự `List<Update>` rồi so kết quả; không được để kết quả đổi theo thứ tự input.
4. Thêm rule kiểm tra `source_sequence` nếu nguồn bảo đảm tăng đơn điệu, và giải thích vì sao không thể tự dùng `event_id` như sequence.
5. Tạo ca `SET` giá trị rỗng trên nguồn ưu tiên; xác định tại sao nó không giống `CLEAR`.

### Đáp án đối chiếu

| Nhóm | Kết luận |
|---|---|
| `C01` | `RESOLVED` → `a@crm.example` từ CRM; có bất đồng với WEB. |
| `C02` | `RESOLVED` → `c@web.example` từ WEB do CRM chưa có ứng viên. |
| `C03` | `UNRESOLVED_SAME_SOURCE_TIE`; hai sự kiện CRM khác giá trị cùng `event_at`. |
| `C04` | `CLEARED` bởi CRM; **không** dùng giá trị WEB để lấp chỗ trống. |
| `C05` | `RESOLVED` → `Dia chi WEB` vì field `delivery_address` ưu tiên WEB. |
| `C06` | `RESOLVED` → `recent@crm.example`; sự kiện cũ dù nạp muộn không thắng. |

**Decision coverage** = `(4 RESOLVED + 1 CLEARED) / 6 = 5/6 ≈ 83,33%`; **usable-value coverage** = `4/6 ≈ 66,67%`. Đây là metric trên đúng population sáu nhóm của bài; không dùng chúng để suy ra tỷ lệ nhất quán mọi khách trong hệ thống.

Ở `C06`, cutoff 12:00 ngày 10/12 chỉ quan sát `crm-601`; cutoff 15:00 thấy thêm `crm-600` nhưng vẫn chọn `crm-601` vì có `event_at` mới hơn. Nếu một sự kiện mới đến muộn mà `event_at = 10/12 11:00` (không có tie/sequence mâu thuẫn), trạng thái as-of có thể thay đổi ở lần re-evaluate; cần lưu raw snapshot, cutoff, policy version và event lineage.

Đổi policy phải tạo **phiên bản mới có ngày hiệu lực**. Không viết đè kết quả gốc nếu đang chạy ở chế độ reproduce. Với dữ liệu đã được xóa theo quyền riêng tư, fallback tự động sang bản cũ có thể trái ý định xóa; cần chặn bằng quy tắc riêng. Khi event nguồn ưu tiên có `SET` rỗng, đó là **payload lỗi**, không phải lệnh CLEAR hợp lệ.

## 14. Checklist triển khai xung đột đa nguồn trong pipeline

1. **Đúng định danh và grain:** một canonical entity, một field, một trạng thái tại mốc nghiệp vụ; mapping nguồn được quản trị.
2. **Đủ hai chiều thời gian:** biết `event_at`/valid time và `ingested_at`/knowledge cutoff; có version/sequence nếu nguồn cam kết.
3. **Nguồn ưu tiên theo trường:** scope, thời gian hiệu lực, rank, policy version, chủ dữ liệu, phê duyệt và quy tắc fallback.
4. **Ngữ nghĩa thay đổi rõ ràng:** phân biệt không có event, PATCH thiếu field, `SET` lỗi và `CLEAR` có thẩm quyền.
5. **Không chọn hòa tùy tiện:** cùng source order nhưng hai payload khác nhau → `UNRESOLVED` trừ khi có thứ tự phiên bản tin cậy.
6. **Kiểm tra dữ liệu trước và sau merge:** completeness, validity, chuẩn hóa có version, identity, uniqueness, quan hệ liên trường.
7. **Có bằng chứng quyết định:** winning source/event ID, losing candidates, reason, as-of, cutoff, policy/normalization version.
8. **Chỉ số có mẫu số đúng:** disagreement, ambiguity, decision coverage, usable-value coverage, source freshness và số nhóm không có ứng viên.
9. **Quality gate hợp lý:** phân biệt xung đột đã giải quyết với chưa phân giải, thiếu policy, lỗi tham chiếu và sự kiện đến muộn.
10. **Khôi phục và kiểm toán:** quarantine, owner, replay idempotent, reproduce/re-evaluate và lịch sử kết quả trước–sau.

**Ghi nhớ:** Giải quyết xung đột không phải là chọn đại giá trị “mới nhất” hoặc chọn nguồn có điểm ưu tiên cao rồi xóa mọi bằng chứng khác biệt. Một cơ chế nhất quán đáng tin phải **cố định thời gian và phiên bản**, hiểu **nguồn nào có thẩm quyền cho từng trường**, xử lý **xóa, sửa lịch sử và sự kiện đến muộn** theo hợp đồng, và tách **quyết định canonical** khỏi **kết quả kiểm tra chất lượng**. Khi kết hợp SQL/Java, lineage, metric và quality gate, DATA_QUALITY có thể duy trì dữ liệu hợp nhất có thể giải thích, tái hiện và giám sát lâu dài.
