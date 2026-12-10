# Xử lý thuộc tính thiếu, xung đột và thay đổi theo thời gian

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đối sánh thực thể (entity matching)**, **phân giải danh tính (identity resolution)** và **hợp nhất thuộc tính (attribute survivorship)**; không xem việc hai bản ghi được match là bằng chứng mọi thuộc tính của chúng đều đúng.
2. Phân loại thuộc tính **thiếu, chưa biết, không áp dụng, bị che, không hợp lệ, mâu thuẫn** và **đã thay đổi hợp lệ theo thời gian**.
3. Thiết kế chính sách chọn giá trị chuẩn **theo từng thuộc tính** dựa trên nguồn có thẩm quyền, trạng thái xác minh, hiệu lực thời gian và bằng chứng; không tự động dùng “mới nhất thắng”.
4. Hiểu hai trục thời gian **valid time** (giá trị đúng trong thực tế khi nào) và **record/knowledge time** (hệ thống biết khi nào), cũng như khác biệt giữa **truy vấn as-of** và **lịch sử đã được hiệu chỉnh**.
5. Viết truy vấn **PostgreSQL** đánh giá bản ghi thuộc tính theo thời gian, phát hiện xung đột nhiều giá trị đã xác minh, tạo kết quả `RESOLVED` / `HOLD_CONFLICT` / `UNKNOWN_NO_VERIFIED_VALUE` và ghi vết nguồn.
6. Hiện thực bộ phân giải tương đương bằng **Java 17**, bảo toàn giá trị thô, dùng `Instant`, `record` và lựa chọn có tính quyết định.
7. Thiết kế metric, SLO, quy trình xử lý merge/split, sửa lịch sử, late arrival, kiểm tra tác động tới các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** trong module **DATA_QUALITY**.

## 1. Vấn đề: đã nhận ra “cùng khách hàng” nhưng dữ liệu vẫn không thống nhất

Trong chapter **Đối sánh thực thể**, bài toán không dừng ở việc tìm hai bản ghi có khả năng chỉ cùng một người, khách hàng hoặc tổ chức. Sau khi xác minh danh tính, ta thường phải dựng **golden record** — biểu diễn tổng hợp đáng tin cho một thực thể. Đây là bước nguy hiểm nếu thiếu chính sách ở cấp thuộc tính.

Giả sử ba hệ thống có cùng tổ chức khách hàng:

| Nguồn | ID tại nguồn | Tên | Số điện thoại | Địa chỉ lập hóa đơn |
|---|---|---|---|---|
| CRM | `C-007` | Công ty Hoa Sen | `0901002004` | 15 Lê Lợi, Q.1 |
| Billing | `B-041` | Công ty Hoa Sen | Chưa cung cấp | 12 Lê Lợi, Q.1 |
| Support | `S-099` | Chưa cung cấp | `0901002003` | Chưa cung cấp |

Sau quy trình đối sánh có xác minh độc lập, ba ID nguồn cùng ánh xạ tới `GLOBAL-100`. Nhưng:

- Số điện thoại CRM đã được **xác minh** và đổi vào ngày 08/12.
- Số của Support **chưa được xác minh**, có thể vẫn là số cũ.
- Hai địa chỉ lập hóa đơn từ CRM và Billing **đều được đánh dấu đã xác minh** nhưng khác nhau.
- Một trường trống từ Support **không có nghĩa** giá trị đã biết từ CRM phải bị xóa.
- Một giá trị cũ và một giá trị mới có thể đều **đúng tại những thời điểm khác nhau**.

Nếu chọn `MAX(updated_at)`, `FIRST_VALUE` hoặc `COALESCE` tùy tiện, golden record có thể chứa **giá trị sai, không có nguồn chịu trách nhiệm, hoặc ghi đè cả lịch sử**.

> Quy tắc cốt lõi: **Match thực thể** quyết định những bản ghi nào được xem là cùng đối tượng; **survivorship thuộc tính** quyết định giá trị nào đáng tin **cho một thuộc tính, tại một thời điểm, theo bằng chứng nào**. Hai quyết định cần lưu vết và có thể được xem xét lại độc lập.

## 2. Từ điển khái niệm và ranh giới trách nhiệm

| Thuật ngữ | Nghĩa | Lưu ý triển khai |
|---|---|---|
| **Source record** | Hàng/bản ghi do hệ thống nguồn cung cấp | Không sửa dữ liệu thô khi làm golden record |
| **Source entity ID** | ID thực thể trong namespace của một nguồn | `(CRM,C-007)` khác `(BILLING,C-007)` nếu không có xác minh |
| **Canonical ID** | Định danh chuẩn được quản trị sau identity resolution | Một canonical có thể có nhiều source aliases |
| **Candidate pair** | Cặp bản ghi có khả năng cùng thực thể | Candidate **chưa phải** match đã được phê duyệt |
| **Verified link** | Ánh xạ nguồn→canonical có đủ chứng cứ theo chính sách | Có thể phải thay đổi khi phát hiện false merge |
| **Attribute assertion** | Phát biểu của một nguồn về một thuộc tính, giá trị, hiệu lực và chứng cứ | `CRM nói phone=X từ 08/12` |
| **Golden value** | Giá trị được chọn/đánh giá ở cấp thuộc tính | Không nhất thiết mọi trường đều RESOLVED |
| **Provenance/lineage** | Nguồn, assertion ID, quy tắc và thời gian tạo giá trị | Bắt buộc cho điều tra/sửa lịch sử |
| **Survivorship** | Quy tắc giữ/chọn giá trị khi nhiều nguồn có dữ liệu | Cần chính sách theo **field**, không dùng một thứ tự chung |
| **Conflict** | Nhiều ứng viên đáng tin nhưng không thể cùng đúng theo contract | Có thể cần HOLD và kiểm tra lại identity |
| **Valid time** | Thời gian thuộc tính có hiệu lực trong thế giới nghiệp vụ | Khác với thời gian ingestion |
| **Knowledge time** | Thời điểm hệ thống nhận/xác minh assertion | Dùng để tái lập “đã biết gì tại cutoff” |

### 2.1. Identity confidence khác attribute confidence

Một cặp `(CRM,C-007)` và `(BILLING,B-041)` có thể được xác nhận cùng đối tượng nhờ số thuế và chứng từ có thẩm quyền. **Độ tin cậy match** có thể cao, nhưng điều đó **không làm địa chỉ Billing hoặc CRM mặc nhiên đúng**.

Ngược lại, hai bản ghi có tên và địa chỉ giống nhau chưa đủ để tự động merge. **Tương đồng thuộc tính** là bằng chứng phục vụ so khớp, không tự tạo quyền ghi đè danh tính. Với ngành tài chính hoặc dữ liệu cá nhân, rủi ro false positive match có thể đặc biệt lớn.

### 2.2. Match trước, hợp nhất sau; nhưng không bỏ qua phản hồi ngược

Quy trình điển hình:

~~~mermaid
flowchart LR
    A["Raw source records"] --> B["Chuẩn hóa ứng viên có kiểm chứng"]
    B --> C["Blocking + candidate matching"]
    C --> D{"Verified same entity?"}
    D -->|Chưa| E["Review / giữ ID tách biệt"]
    D -->|Có| F["Ánh xạ aliases → canonical ID"]
    F --> G["Thu thập attribute assertions"]
    G --> H["Xét hiệu lực + độ tin cậy từng field"]
    H --> I{"Có xung đột đáng tin?"}
    I -->|Có| J["HOLD, điều tra, có thể mở lại match"]
    I -->|Không| K["Golden attribute + provenance"]
    K --> L["Lưu lịch sử, quality metrics, publish"]
~~~

Khi gặp xung đột **không thể giải thích** (ví dụ hai số giấy tờ xác minh thuộc hai cá nhân khác nhau), phải **mở lại quyết định identity resolution**. Không cố hợp nhất bằng cách chọn một giá trị cho đẹp golden record.

## 3. Thuộc tính thiếu: không đồng nghĩa giá trị âm tính

### 3.1. Các trạng thái cần phân biệt

| Trạng thái | Ví dụ | Cách hiểu |
|---|---|---|
| `NOT_PROVIDED` | Bản Support không gửi `industry_code` | Chưa có phát biểu về trường này |
| `SOURCE_NULL` | `country_code = NULL` | Có field nhưng chưa có giá trị; nguyên nhân có thể chưa rõ |
| `UNKNOWN` | Nguồn biết cần có website nhưng chưa xác minh | Chưa có chứng cứ đạt chuẩn |
| `NOT_APPLICABLE` | Tên người giám hộ không áp dụng | Không là vi phạm completeness nếu chính sách loại khỏi phạm vi |
| `REDACTED` | Số giấy tờ bị che theo quyền truy cập | Không được suy ra từ chỗ khác để vượt giới hạn |
| `INVALID` | Email sai ngữ pháp hoặc số điện thoại không thuộc miền | Có giá trị nhưng không thể dùng như giá trị đã xác minh |
| `EXPLICIT_CLEAR` | Người dùng yêu cầu xóa số điện thoại | Là **sự kiện xóa có chủ đích**, khác với không gửi field |
| `STALE` | Số điện thoại cũ còn trong Support | Có thể từng đúng nhưng không còn hiệu lực |
| `CONFLICT` | Hai địa chỉ lập hóa đơn có chứng cứ trái nhau | Không có giá trị chuẩn đủ tin để chọn |

**Không tự đồng nhất** `NULL`, `""`, `"N/A"`, `"UNKNOWN"` và `0`. Một nguồn có thể dùng `"N/A"` để nói không áp dụng; nguồn khác dùng nó như placeholder chưa thu thập. Cần hợp đồng theo field/source/schema version.

### 3.2. “Thiếu” trong update và “đề nghị xóa” là hai sự kiện khác nhau

Ví dụ API cập nhật một hồ sơ:

~~~json
{"customer_id": "C-007", "phone": "0901002004"}
{"customer_id": "C-007"}
{"customer_id": "C-007", "phone": null}
~~~

Nếu hợp đồng PATCH quy định:

- Payload đầu: **đặt phone mới**.
- Payload thứ hai: **không thay đổi phone**.
- Payload thứ ba: **xóa phone có chủ đích**.

thì không thể `COALESCE(new.phone, old.phone)` cho cả trường hợp thứ ba. Nếu một API khác lại quy định `null` là “unknown”, logic cũng phải khác. Hãy lưu `field_present` và `operation` (`SET`, `CLEAR`, `NO_OP`) khi cần.

### 3.3. Không đủ dữ liệu không có nghĩa nên đoán

Với `website=NULL`, không thể tự suy website từ tên công ty rồi gọi là giá trị đã xác minh. Với `tax_id=NULL`, gán mã `UNKNOWN` cho nhiều tổ chức có thể tạo false merge. Với địa chỉ xung đột, “giữ cái mới nhất” là **quyết định nghiệp vụ cần bằng chứng**, không phải chiến lược làm sạch phổ quát.

Trong nhiều trường hợp, golden record đúng nhất là:

~~~text
website.value = NULL
website.status = UNKNOWN_NO_VERIFIED_VALUE
website.reason = NO_VERIFIED_ASSERTION
~~~

Thay vì một chuỗi trông có vẻ đầy đủ nhưng không đáng tin.

## 4. Xung đột thuộc tính: phân loại trước khi giải quyết

### 4.1. Không phải hai chuỗi khác nhau đều mâu thuẫn

| Tình huống | Ví dụ | Cần xác minh |
|---|---|---|
| Khác cách viết | `"CTY HOA SEN"` và `"Công ty Hoa Sen"` | Có mapping tên đã duyệt không? |
| Khác định dạng phone | `"+84901002003"` và `"0901002003"` | Có cùng số theo quy tắc viễn thông/định dạng không? |
| Khác thời gian hiệu lực | Phone cũ đến 08/12; phone mới từ 08/12 | Hai giá trị có overlap tại thời điểm truy vấn không? |
| Khác mục đích sử dụng | `billing_address` và `shipping_address` | Thật sự cùng một thuộc tính không? |
| Khác độ tin cậy | CRM verified; Support unverified | Nguồn nào đã được xác minh cho field này? |
| Khác phạm vi | Tên giao dịch và tên pháp lý | Cần tách thành hai thuộc tính |
| Mâu thuẫn thật | Hai `billing_address` VERIFIED khác nhau cùng hiệu lực | Cần điều tra, không tự lựa chọn |
| Nghi vấn false merge | Tax ID VERIFIED khác nhau và loại trừ nhau | Xem lại canonical identity |

Một hệ thống matching nên chuẩn hóa có **hợp đồng**, không chỉ dùng `LOWER(TRIM(...))` cho mọi field. Đặc biệt, mã ID và mã thuế phải giữ số 0 đầu, dấu có nghĩa và namespace nguồn.

### 4.2. Xung đột ở ba mức

1. **Representation conflict:** khác biểu diễn, có thể quy về cùng giá trị sau chuẩn hóa được phê duyệt.
2. **Value conflict:** giá trị thật khác nhau dù là cùng loại thuộc tính, cùng scope và thời điểm.
3. **Identity conflict:** chứng cứ cho thấy các bản ghi đã merge có thể không cùng thực thể.

Không thể xử lý ba mức bằng một câu `ORDER BY updated_at DESC LIMIT 1`.

### 4.3. Chính sách ưu tiên nguồn phải theo từng trường

Một nguồn đáng tin về **số thuế** chưa chắc đáng tin nhất về **số điện thoại liên hệ**. Ví dụ chính sách minh họa:

| Thuộc tính | Chứng cứ/nguồn ưu tiên | Khi có hai giá trị VERIFIED trái nhau |
|---|---|---|
| `tax_id` | Hồ sơ pháp lý đã xác minh, có thời gian hiệu lực | HOLD và xem lại match nếu xung đột căn bản |
| `legal_name` | Đăng ký pháp lý hoặc hồ sơ phê duyệt | Kiểm tra thay đổi tên và ngày hiệu lực |
| `phone` | Số đã xác minh bằng quy trình liên hệ | Chỉ chọn khi bằng chứng xác minh và hiệu lực rõ |
| `billing_address` | Hồ sơ Billing/CRM theo quy chế dữ liệu được duyệt | HOLD nếu không có quy tắc phân xử đủ chứng cứ |
| `email` | Email đã xác minh theo mục đích liên hệ | Phân biệt email giao dịch, hóa đơn và hỗ trợ |
| `industry_code` | Mã danh mục/đăng ký đã được xác minh | Không dùng giá trị tự gán của Support để ghi đè |

Bảng này **chỉ là phương án ví dụ**; tổ chức cần data owner xác nhận authoritative source, chứng cứ và scope. Không biến “CRM luôn thắng” thành luật chung cho mọi trường.

## 5. Quy tắc survivorship an toàn

Một thứ tự quyết định có thể kiểm toán:

1. **Xác nhận identity:** chỉ đưa assertion vào canonical khi alias mapping đã được xác minh cho thời điểm xét.
2. **Xác định attribute contract:** kiểu, namespace, ngữ nghĩa, required/optional, khả năng có nhiều giá trị hợp lệ.
3. **Chọn as-of time:** assertion có hiệu lực tại thời điểm nghiệp vụ được hỏi không?
4. **Chọn knowledge cutoff:** assertion đã được hệ thống biết và xác minh trước thời điểm quan sát không?
5. **Lọc điều kiện không đủ tin:** status `UNVERIFIED`, `INVALID`, `REDACTED`, giá trị trống hoặc nguồn không được phép có thể bị giữ làm bằng chứng nhưng không là ứng viên chuẩn.
6. **Chuẩn hóa có version:** chỉ chuẩn hóa các giá trị đã được hợp đồng cho phép.
7. **Đối chiếu mọi ứng viên VERIFIED cùng hiệu lực:** nếu cùng một giá trị → `RESOLVED`; nếu có nhiều giá trị mâu thuẫn → `HOLD_CONFLICT` khi chưa có quy tắc phân xử.
8. **Nếu không có ứng viên:** `UNKNOWN_NO_VERIFIED_VALUE` hoặc `NOT_APPLICABLE` theo hợp đồng.
9. **Ghi provenance:** assertion IDs, source, proof/version, valid time, knowledge time, rule version.
10. **Kiểm tra lại và công bố:** không bỏ qua accuracy, referential integrity, uniqueness, nguồn dữ liệu thiếu và timeliness.

Trong một field có **nhiều giá trị hợp lệ** (ví dụ nhiều email liên hệ), không nhất thiết cần ép về một giá trị duy nhất. Cần định nghĩa *grain* là một email chính hay một tập contact methods, hoặc gắn `purpose`/`is_primary` và thời gian hiệu lực.

### 5.1. Quy tắc ưu tiên không được che xung đột

Một chính sách có thể lựa chọn rõ ràng rằng **đăng ký pháp lý** vượt dữ liệu tự khai cho `legal_name`. Khi đó ưu tiên có chứng cứ là hợp lệ, nhưng vẫn cần ghi nhận **giá trị bị thay thế và nguyên nhân**.

Trong bài thực hành, chúng ta dùng chính sách **conservative**:

- Tất cả assertion `VERIFIED` cùng hiệu lực được xem là có trọng lượng ngang nhau **cho mục tiêu phát hiện mâu thuẫn**.
- Một nguồn `UNVERIFIED` không thể ghi đè nguồn `VERIFIED`.
- Hai `VERIFIED` cùng giá trị là bằng chứng nhất quán.
- Hai `VERIFIED` khác giá trị cho cùng thuộc tính thì **HOLD**, không “đến sau thắng”.
- Nếu không có giá trị `VERIFIED`, kết quả **UNKNOWN**.

Đây là chính sách minh họa nhằm dạy cách xử lý thận trọng; không phải một thuật toán matching phổ quát.

### 5.2. Khi nào recency được phép sử dụng?

Recency có thể dùng để chọn **assertion đại diện cho provenance** khi nhiều assertion VERIFIED **đã cùng giá trị**, hoặc để chọn phiên bản hợp lệ theo **effective-date/sequence authoritative** đã được xác minh.

Không được dùng `MAX(observed_at)` để chọn giữa hai giá trị trái nhau chỉ vì một nguồn báo muộn hơn: sự kiện sửa thực tế có thể xảy ra trước và được ingest muộn; observed time không thay thế valid time.

## 6. Hai trục thời gian: valid time và knowledge time

### 6.1. Hai câu hỏi lịch sử khác nhau

- **“Giá trị đúng vào ngày 06/12/2026 là gì, theo những gì hệ thống biết vào chính ngày đó?”**  
  Dùng `valid_as_of=06/12` và `known_as_of=06/12`.
- **“Giá trị đúng vào ngày 06/12/2026 là gì, theo bằng chứng đã có tới ngày 10/12/2026?”**  
  Dùng `valid_as_of=06/12` và `known_as_of=10/12`.

Hai truy vấn có thể trả kết quả **khác nhau** mà không mâu thuẫn logic. Đó là khác biệt giữa **as-was-known** và **restated historical view**.

### 6.2. Ví dụ nguồn đến muộn

Billing xác nhận `billing_address="12 Lê Lợi, Q.1"` có hiệu lực từ 01/12 và được quan sát ngày 02/12. CRM xác nhận `billing_address="15 Lê Lợi, Q.1"` có hiệu lực từ **05/12**, nhưng đến **07/12** hệ thống mới nhận được.

| Giá trị | Valid từ | Known từ | Kết quả nếu hỏi valid 06/12, known 06/12 |
|---|---|---|---|
| 12 Lê Lợi, Q.1 | 01/12 | 02/12 | Có trong tập bằng chứng |
| 15 Lê Lợi, Q.1 | 05/12 | 07/12 | **Chưa được biết** |

Do đó:

- Hỏi ngày 06/12 bằng bằng chứng chỉ có ngày 06/12 → **RESOLVED 12 Lê Lợi** theo tập quan sát tại thời điểm đó.
- Hỏi ngày 06/12 với bằng chứng đã nhận đến ngày 10/12 → **HOLD_CONFLICT**, vì hai địa chỉ VERIFIED cùng hiệu lực từ 05/12.
- Hỏi ngày 10/12 với bằng chứng đến ngày 10/12 → **HOLD_CONFLICT**.

**Không xóa kết quả đã công bố ngày 06/12** nếu hệ thống cần audit. Có thể phát hành một bản **CORRECTED/RESTATED**, giữ nguyên lần đánh giá trước và giải thích phát hiện bằng chứng đến muộn.

### 6.3. Valid interval nửa mở

Trong thực hành, mỗi assertion có:

~~~text
valid_from <= valid_as_of
AND (valid_to IS NULL OR valid_as_of < valid_to)
~~~

Tức là khoảng **[valid_from, valid_to)**: đầu bao gồm, cuối không bao gồm. Hai phiên bản số điện thoại có thể nối tiếp đúng 08/12 mà không overlap:

~~~text
0901002003: [2026-12-01, 2026-12-08)
0901002004: [2026-12-08, infinity)
~~~

Tại 07/12 dùng số cũ; tại 08/12 trở đi dùng số mới. Nếu vừa có số cũ và mới **VERIFIED cùng hiệu lực**, không được tự loại một số bằng thời gian ingestion.

### 6.4. Bitemporal không chỉ là thêm hai cột

Để tái lập đầy đủ lịch sử, nhiều hệ thống cần cả:

- **Business/valid time:** sự thật được tuyên bố có hiệu lực khi nào.
- **System/transaction time:** phiên bản thông tin được lưu/xác nhận trong hệ thống khi nào, với `recorded_from` / `recorded_to`.

Trong ví dụ SQL, `observed_at` biểu diễn **thời điểm assertion được biết lần đầu**, và chúng ta **không cập nhật/xóa assertion cũ**. Đó là mô hình học tập đủ để trình bày hai cutoff, nhưng **chưa phải thiết kế bitemporal đầy đủ** với khả năng rút lại một assertion hoặc đổi trạng thái xác minh. Với production, giữ lịch sử event sửa/rút lại và record-time interval hoặc append-only event log có semantics rõ ràng.

### 6.5. SCD Type 2 và trạng thái xung đột

Một golden attribute lịch sử có thể mô hình:

~~~text
canonical_id   attribute     value         status     valid_from   valid_to
GLOBAL-100     phone         0901002003    RESOLVED   2026-12-01   2026-12-08
GLOBAL-100     phone         0901002004    RESOLVED   2026-12-08   NULL
GLOBAL-100     billing_addr  NULL          CONFLICT   2026-12-05   NULL
~~~

Đây là một ví dụ **trạng thái đầu ra được tổng hợp**, không phải dữ liệu assertion thô. Không xuất một địa chỉ bất kỳ là RESOLVED chỉ để thỏa `NOT NULL`.

Nếu cần xem “bằng chứng được biết tại ngày 06/12”, bảng golden SCD2 đơn thuần theo valid time **chưa đủ**; phải có knowledge/system-time version và tham chiếu run/cutoff.

## 7. Bộ dữ liệu ví dụ: một canonical ID, ba nguồn, 16 assertion

Giả sử ba source IDs đã được identity-resolution xác minh cho cùng khách hàng doanh nghiệp:

~~~text
(CRM, C-007)       -> GLOBAL-100
(BILLING, B-041)   -> GLOBAL-100
(SUPPORT, S-099)   -> GLOBAL-100
~~~

Chính sách ví dụ chỉ cho vào golden candidate những assertion có `evidence_status=VERIFIED`, không rỗng, đúng valid time và đã xuất hiện trước `known_as_of`.

### 7.1. Dữ liệu assertion

| ID | Nguồn | Thuộc tính | Giá trị | Trạng thái | Hiệu lực | Known từ |
|---|---|---|---|---|---|---|
| A01 | CRM | legal_name | Công ty Hoa Sen | VERIFIED | 01/12 → ∞ | 01/12 |
| A02 | Billing | legal_name | Công ty Hoa Sen | VERIFIED | 01/12 → ∞ | 02/12 |
| A03 | CRM | phone | 0901002003 | VERIFIED | 01/12 → 08/12 | 01/12 |
| A04 | CRM | phone | 0901002004 | VERIFIED | 08/12 → ∞ | 09/12 |
| A05 | Support | phone | 0901002003 | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A06 | Billing | billing_address | 12 Lê Lợi, Q.1 | VERIFIED | 01/12 → ∞ | 02/12 |
| A07 | CRM | billing_address | 15 Lê Lợi, Q.1 | VERIFIED | 05/12 → ∞ | 07/12 |
| A08 | CRM | country_code | VN | VERIFIED | 01/12 → ∞ | 01/12 |
| A09 | Support | country_code | NULL | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A10 | CRM | email | contact@hoasen.vn | VERIFIED | 01/12 → ∞ | 02/12 |
| A11 | Support | email | support@hoasen.vn | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A12 | CRM | tax_id | 0312345678 | VERIFIED | 01/12 → ∞ | 01/12 |
| A13 | Billing | tax_id | 0312345678 | VERIFIED | 01/12 → ∞ | 02/12 |
| A14 | Support | industry_code | NULL | UNVERIFIED | 09/12 → ∞ | 09/12 |
| A15 | CRM | industry_code | RETAIL | VERIFIED | 01/12 → ∞ | 01/12 |
| A16 | Support | website | NULL | UNVERIFIED | 09/12 → ∞ | 09/12 |

Mọi ngày trong bảng là **tháng 12/2026**, các mốc trong SQL dùng **UTC 00:00:00Z** để tránh nhập nhằng. Bộ dữ liệu giả chỉ nhằm học thuật; các ID/số điện thoại/địa chỉ là ví dụ, không chỉ một cá nhân thực.

### 7.2. Danh sách 8 thuộc tính cần đánh giá

~~~text
legal_name, phone, billing_address, country_code,
email, tax_id, industry_code, website
~~~

Tại `valid_as_of=2026-12-10T12:00:00Z`, `known_as_of=2026-12-10T12:00:00Z`:

| Thuộc tính | Kết quả | Giá trị/căn cứ |
|---|---|---|
| legal_name | RESOLVED | Công ty Hoa Sen (A01, A02 cùng xác minh) |
| phone | RESOLVED | 0901002004 (A04 VERIFIED; A03 hết hiệu lực; A05 UNVERIFIED) |
| billing_address | **HOLD_CONFLICT** | A06 và A07 đều VERIFIED, cùng hiệu lực, khác giá trị |
| country_code | RESOLVED | VN (A08; A09 không có giá trị xác minh) |
| email | RESOLVED | contact@hoasen.vn (A10 VERIFIED; A11 UNVERIFIED) |
| tax_id | RESOLVED | 0312345678 (A12, A13 đồng nhất) |
| industry_code | RESOLVED | RETAIL (A15; A14 chưa có giá trị) |
| website | **UNKNOWN_NO_VERIFIED_VALUE** | A16 NULL, chưa xác minh |

Tổng cộng **6/8 thuộc tính RESOLVED**, **1/8 HOLD_CONFLICT**, **1/8 UNKNOWN**. Các tỷ lệ minh họa lần lượt **75%**, **12,5%**, **12,5%**.

**Không được xem 75% là entity matching precision.** Đây là tỷ lệ thuộc tính được phân giải trên tám field của **một canonical entity** tại một cutoff — không đo số cặp match đúng/sai và không đại diện cho mọi khách hàng.

### 7.3. Ví dụ thay đổi theo thời gian

- Tại `valid_as_of=2026-12-03`, CRM phone cũ A03 còn hiệu lực; A04 chưa bắt đầu. Address chỉ có A06 đã được biết. Kết quả **phone=0901002003** và **billing_address=12 Lê Lợi**.
- Tại `valid_as_of=2026-12-10`, CRM phone A04 có hiệu lực nên phone=**0901002004**, dù Support vừa báo một số cũ chưa xác minh.
- Tại `valid_as_of=2026-12-06` với `known_as_of=2026-12-06`, A07 chưa được nhận → địa chỉ là **12 Lê Lợi** theo thông tin lúc đó.
- Tại `valid_as_of=2026-12-06` với `known_as_of=2026-12-10`, A07 đã xuất hiện và cùng hiệu lực → **HOLD_CONFLICT** cho địa chỉ lịch sử đã được xem xét lại.

Không thể có một cột `updated_at` duy nhất trả lời chính xác cả bốn câu hỏi.

## 8. PostgreSQL: tạo bảng alias và assertion để thực hành

Ví dụ dùng **PostgreSQL** và `TEMP TABLE`. Source aliases đã được xác minh trong phạm vi ví dụ; hệ thống thực cần bảng crosswalk có `match_status`, version, chứng cứ, thời gian hiệu lực và khả năng unmerge.

### 8.1. Danh sách alias đã match

~~~sql
CREATE TEMP TABLE dq_entity_aliases (
    source_system TEXT NOT NULL,
    source_entity_id TEXT NOT NULL,
    canonical_id TEXT NOT NULL,
    PRIMARY KEY (source_system, source_entity_id)
);

INSERT INTO dq_entity_aliases VALUES
    ('CRM', 'C-007', 'GLOBAL-100'),
    ('BILLING', 'B-041', 'GLOBAL-100'),
    ('SUPPORT', 'S-099', 'GLOBAL-100');
~~~

`PRIMARY KEY (source_system,source_entity_id)` trong snapshot ngăn một alias hiện hành trỏ hai canonical ID. Nhưng nếu alias được tái gán qua thời gian, bảng lịch sử cần ngăn **các mapping xung đột có khoảng hiệu lực chồng nhau**, không chỉ đặt PK trên mã nguồn.

### 8.2. Dữ liệu assertion

~~~sql
CREATE TEMP TABLE dq_entity_assertions (
    assertion_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    source_entity_id TEXT NOT NULL,
    attribute_name TEXT NOT NULL,
    raw_value TEXT,
    evidence_status TEXT NOT NULL CHECK (
        evidence_status IN (
            'VERIFIED', 'UNVERIFIED', 'REDACTED'
        )
    ),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    observed_at TIMESTAMPTZ NOT NULL,
    CHECK (
        valid_to IS NULL OR valid_to > valid_from
    )
);

INSERT INTO dq_entity_assertions
    (assertion_id, source_system, source_entity_id,
     attribute_name, raw_value, evidence_status,
     valid_from, valid_to, observed_at)
VALUES
 ('A01','CRM','C-007','legal_name',
  'Công ty Hoa Sen','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A02','BILLING','B-041','legal_name',
  'Công ty Hoa Sen','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A03','CRM','C-007','phone',
  '0901002003','VERIFIED',
  '2026-12-01 00:00+00',
  '2026-12-08 00:00+00',
  '2026-12-01 00:00+00'),
 ('A04','CRM','C-007','phone',
  '0901002004','VERIFIED',
  '2026-12-08 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A05','SUPPORT','S-099','phone',
  '0901002003','UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A06','BILLING','B-041','billing_address',
  '12 Lê Lợi, Q.1','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A07','CRM','C-007','billing_address',
  '15 Lê Lợi, Q.1','VERIFIED',
  '2026-12-05 00:00+00',NULL,'2026-12-07 00:00+00'),
 ('A08','CRM','C-007','country_code',
  'VN','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A09','SUPPORT','S-099','country_code',
  NULL,'UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A10','CRM','C-007','email',
  'contact@hoasen.vn','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A11','SUPPORT','S-099','email',
  'support@hoasen.vn','UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A12','CRM','C-007','tax_id',
  '0312345678','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A13','BILLING','B-041','tax_id',
  '0312345678','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-02 00:00+00'),
 ('A14','SUPPORT','S-099','industry_code',
  NULL,'UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00'),
 ('A15','CRM','C-007','industry_code',
  'RETAIL','VERIFIED',
  '2026-12-01 00:00+00',NULL,'2026-12-01 00:00+00'),
 ('A16','SUPPORT','S-099','website',
  NULL,'UNVERIFIED',
  '2026-12-09 00:00+00',NULL,'2026-12-09 00:00+00');
~~~

Bảng chứa **16 assertion**: 15 còn trong khoảng hiệu lực tại 10/12; A03 là phiên bản phone đã hết hiệu lực. Trong 15 hiện hành, có **10 VERIFIED** và **5 UNVERIFIED**. Việc một assertion VERIFIED vẫn còn hiệu lực **không có nghĩa** nó sẽ được chọn: A06/A07 cùng VERIFIED đang xung đột.

### 8.3. Preflight khóa, thời gian và trạng thái

~~~sql
-- Khóa alias phải đủ thành phần và không bị nhân bản.
SELECT source_system, source_entity_id, COUNT(*) AS copies
FROM dq_entity_aliases
GROUP BY source_system, source_entity_id
HAVING COUNT(*) > 1;

-- Một assertion phải có source ID, field, valid time và
-- observed time hợp lệ. Constraint ở trên chặn thời gian
-- valid_to <= valid_from.
SELECT assertion_id, source_system, source_entity_id,
       attribute_name, evidence_status,
       valid_from, valid_to, observed_at
FROM dq_entity_assertions
WHERE source_system = ''
   OR source_entity_id = ''
   OR attribute_name = '';

-- Assertion không có alias được xác minh tại snapshot.
SELECT a.assertion_id, a.source_system, a.source_entity_id
FROM dq_entity_assertions AS a
LEFT JOIN dq_entity_aliases AS m
  ON m.source_system = a.source_system
 AND m.source_entity_id = a.source_entity_id
WHERE m.canonical_id IS NULL;
~~~

Với bộ dữ liệu mẫu, các truy vấn phát hiện lỗi trên **không trả hàng**. Trong production phải kiểm tra **trạng thái xác minh của alias** và valid/system time của mapping, không chỉ tồn tại vật lý. Các assertion không map được không được tự gán về một canonical `UNKNOWN`.

## 9. PostgreSQL: quyết định theo từng thuộc tính tại as-of và cutoff

### 9.1. Tạo view kết quả golden bảo thủ

Đây là phần trung tâm. View có tám field yêu cầu đo, kể cả `website` **không có assertion được xác minh**, nên phép đo không vô tình bỏ qua field thiếu.

~~~sql
CREATE TEMP VIEW dq_entity_golden_evaluated AS
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 12:00:00+00'
            AS valid_as_of,
        TIMESTAMPTZ '2026-12-10 12:00:00+00'
            AS known_as_of
),
expected_fields(attribute_name) AS (
    VALUES
      ('legal_name'),
      ('phone'),
      ('billing_address'),
      ('country_code'),
      ('email'),
      ('tax_id'),
      ('industry_code'),
      ('website')
),
entity_fields AS (
    SELECT DISTINCT
        m.canonical_id, f.attribute_name
    FROM dq_entity_aliases AS m
    CROSS JOIN expected_fields AS f
),
verified_candidates AS (
    SELECT
        m.canonical_id,
        a.attribute_name,
        BTRIM(a.raw_value) AS normalized_value,
        a.assertion_id,
        a.source_system,
        a.observed_at,
        a.valid_from,
        a.valid_to
    FROM dq_entity_assertions AS a
    JOIN dq_entity_aliases AS m
      ON m.source_system = a.source_system
     AND m.source_entity_id = a.source_entity_id
    CROSS JOIN params AS p
    WHERE a.evidence_status = 'VERIFIED'
      AND a.raw_value IS NOT NULL
      AND BTRIM(a.raw_value) <> ''
      AND a.valid_from <= p.valid_as_of
      AND (
          a.valid_to IS NULL
          OR p.valid_as_of < a.valid_to
      )
      AND a.observed_at <= p.known_as_of
),
candidate_stats AS (
    SELECT
        canonical_id,
        attribute_name,
        COUNT(*) AS verified_assertions,
        COUNT(DISTINCT normalized_value)
            AS distinct_verified_values,
        MIN(normalized_value) AS one_value_if_unique
    FROM verified_candidates
    GROUP BY canonical_id, attribute_name
)
SELECT
    e.canonical_id,
    e.attribute_name,
    COALESCE(s.verified_assertions, 0)
        AS verified_assertions,
    COALESCE(s.distinct_verified_values, 0)
        AS distinct_verified_values,
    CASE
      WHEN s.distinct_verified_values IS NULL
        THEN 'UNKNOWN_NO_VERIFIED_VALUE'
      WHEN s.distinct_verified_values > 1
        THEN 'HOLD_CONFLICT'
      ELSE 'RESOLVED'
    END AS resolution_status,
    CASE
      WHEN s.distinct_verified_values = 1
        THEN s.one_value_if_unique
    END AS golden_value
FROM entity_fields AS e
LEFT JOIN candidate_stats AS s
  ON s.canonical_id = e.canonical_id
 AND s.attribute_name = e.attribute_name;
~~~

**Giả định rõ ràng:** `BTRIM` ở đây chỉ loại **khoảng trắng ở hai đầu** khi contract thuộc tính cho phép. View **không** thực hiện chuẩn hóa số điện thoại, địa chỉ hoặc tên theo luật ngành; dữ liệu mẫu đã được xây theo chuẩn biểu diễn của nguồn. Production cần normalization function **theo field/source/version** và lưu raw + normalized, không ép giá trị gần giống thành cùng nhau.

### 9.2. Xem kết quả

~~~sql
SELECT
    canonical_id,
    attribute_name,
    verified_assertions,
    distinct_verified_values,
    resolution_status,
    golden_value
FROM dq_entity_golden_evaluated
ORDER BY attribute_name;
~~~

Dự kiến:

~~~text
billing_address: HOLD_CONFLICT, NULL, 2 verified candidates
country_code:    RESOLVED, VN
email:           RESOLVED, contact@hoasen.vn
industry_code:   RESOLVED, RETAIL
legal_name:      RESOLVED, Công ty Hoa Sen
phone:           RESOLVED, 0901002004
tax_id:          RESOLVED, 0312345678
website:         UNKNOWN_NO_VERIFIED_VALUE, NULL
~~~

Không dùng `MIN(normalized_value)` để **chọn một giá trị từ nhóm xung đột**: view chỉ trả `one_value_if_unique` khi `COUNT(DISTINCT)=1`. Trong trường hợp có hai địa chỉ đã xác minh khác nhau, `golden_value` **phải NULL** và `resolution_status=HOLD_CONFLICT`.

### 9.3. Metric số thuộc tính phân giải

~~~sql
SELECT
    canonical_id,
    COUNT(*) AS tracked_attributes,
    COUNT(*) FILTER (
        WHERE resolution_status = 'RESOLVED'
    ) AS resolved_attributes,
    COUNT(*) FILTER (
        WHERE resolution_status = 'HOLD_CONFLICT'
    ) AS conflicted_attributes,
    COUNT(*) FILTER (
        WHERE resolution_status = 'UNKNOWN_NO_VERIFIED_VALUE'
    ) AS unknown_attributes,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE resolution_status = 'RESOLVED'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS attribute_resolved_pct
FROM dq_entity_golden_evaluated
GROUP BY canonical_id;
~~~

Kết quả: `tracked=8`, `resolved=6`, `conflicted=1`, `unknown=1`, `attribute_resolved_pct=75.00`.

**Bẫy mẫu số:** nếu tự tạo field list chỉ bằng các attribute đã thấy trong nguồn, website sẽ biến mất và tỷ lệ RESOLVED bị thổi phồng. Nên dùng **danh sách tracked/required fields theo hợp đồng**, với điều kiện `NOT_APPLICABLE` rõ, thay vì đếm chỉ những field có giá trị.

### 9.4. Truy vết các assertion tạo xung đột

~~~sql
WITH params AS (
    SELECT
      TIMESTAMPTZ '2026-12-10 12:00:00+00'
        AS valid_as_of,
      TIMESTAMPTZ '2026-12-10 12:00:00+00'
        AS known_as_of
)
SELECT
    a.assertion_id, a.source_system,
    a.source_entity_id, m.canonical_id,
    a.attribute_name, a.raw_value,
    a.evidence_status, a.valid_from, a.valid_to,
    a.observed_at
FROM dq_entity_assertions AS a
JOIN dq_entity_aliases AS m
  ON m.source_system = a.source_system
 AND m.source_entity_id = a.source_entity_id
CROSS JOIN params AS p
WHERE m.canonical_id = 'GLOBAL-100'
  AND a.attribute_name = 'billing_address'
  AND a.evidence_status = 'VERIFIED'
  AND a.valid_from <= p.valid_as_of
  AND (a.valid_to IS NULL
       OR p.valid_as_of < a.valid_to)
  AND a.observed_at <= p.known_as_of
ORDER BY a.assertion_id;
~~~

Kết quả **A06, A07**, cùng đang VERIFIED. Khi xử lý, phải liên hệ owner và kiểm tra: hai hệ thống có thực sự nói về cùng loại `billing_address` không, một trong hai đã hết hiệu lực nhưng chưa đóng khoảng hay canonical merge ban đầu sai?

### 9.5. Nguồn chưa xác minh không tự ghi đè nguồn VERIFIED

~~~sql
SELECT
    assertion_id,
    source_system,
    raw_value,
    evidence_status,
    valid_from,
    valid_to
FROM dq_entity_assertions
WHERE attribute_name = 'phone'
ORDER BY assertion_id;
~~~

- A03 là số cũ VERIFIED nhưng **hết hiệu lực** tại ngày 10/12.
- A04 là số mới VERIFIED, **đang hiệu lực**.
- A05 là số cũ UNVERIFIED, dù **đến gần đây**, không được ghi đè A04.

Nếu nguồn Support sau đó cung cấp **bằng chứng VERIFIED** cho số cũ có hiệu lực cùng thời điểm, chính sách bảo thủ sẽ đánh dấu **CONFLICT**, không âm thầm đổi A04.

## 10. PostgreSQL: hai truy vấn lịch sử cho cùng một ngày

### 10.1. Xem bằng chứng địa chỉ tại valid time 06/12

Truy vấn dưới đổi hai cutoff để so **as-was-known** và **restated history**. Tạo hai dòng tham số bằng `VALUES`:

~~~sql
WITH cutoffs(label, valid_as_of, known_as_of) AS (
    VALUES
      ('AS_WAS_KNOWN',
       TIMESTAMPTZ '2026-12-06 12:00:00+00',
       TIMESTAMPTZ '2026-12-06 12:00:00+00'),
      ('RESTATED_ON_DEC10',
       TIMESTAMPTZ '2026-12-06 12:00:00+00',
       TIMESTAMPTZ '2026-12-10 12:00:00+00')
),
eligible AS (
    SELECT
        p.label,
        BTRIM(a.raw_value) AS value_text
    FROM cutoffs AS p
    JOIN dq_entity_assertions AS a
      ON a.attribute_name = 'billing_address'
     AND a.evidence_status = 'VERIFIED'
     AND a.raw_value IS NOT NULL
     AND a.valid_from <= p.valid_as_of
     AND (a.valid_to IS NULL
          OR p.valid_as_of < a.valid_to)
     AND a.observed_at <= p.known_as_of
    JOIN dq_entity_aliases AS m
      ON m.source_system = a.source_system
     AND m.source_entity_id = a.source_entity_id
    WHERE m.canonical_id = 'GLOBAL-100'
)
SELECT
    label,
    COUNT(DISTINCT value_text) AS distinct_values,
    CASE
      WHEN COUNT(DISTINCT value_text) > 1
        THEN 'HOLD_CONFLICT'
      WHEN COUNT(DISTINCT value_text) = 1
        THEN 'RESOLVED'
      ELSE 'UNKNOWN_NO_VERIFIED_VALUE'
    END AS result,
    CASE
      WHEN COUNT(DISTINCT value_text) = 1
        THEN MIN(value_text)
    END AS golden_value
FROM eligible
GROUP BY label
ORDER BY label;
~~~

Kết quả:

~~~text
AS_WAS_KNOWN:    distinct_values=1, RESOLVED,
                 golden_value="12 Lê Lợi, Q.1"
RESTATED_ON_DEC10: distinct_values=2, HOLD_CONFLICT,
                   golden_value=NULL
~~~

**Lưu ý quan trọng về truy vấn:** vì `eligible` có hàng trong **cả hai nhánh** của bộ dữ liệu minh họa, `GROUP BY label` trả đủ hai nhánh. Trong hệ thống thật, một nhánh có **0 candidate** sẽ không xuất hiện nếu bắt đầu từ `eligible`. Phải `LEFT JOIN` ngược từ `cutoffs` hoặc expected field list để trả `UNKNOWN` thay vì làm mất trường hợp thiếu.

### 10.2. Xem số điện thoại trước/sau ngày đổi

~~~sql
WITH days(label, as_of_at) AS (
    VALUES
      ('BEFORE_CHANGE',
       TIMESTAMPTZ '2026-12-07 12:00:00+00'),
      ('AFTER_CHANGE',
       TIMESTAMPTZ '2026-12-10 12:00:00+00')
)
SELECT
    d.label,
    a.assertion_id,
    a.raw_value AS phone_value
FROM days AS d
JOIN dq_entity_assertions AS a
  ON a.attribute_name = 'phone'
 AND a.source_system = 'CRM'
 AND a.evidence_status = 'VERIFIED'
 AND a.valid_from <= d.as_of_at
 AND (a.valid_to IS NULL OR d.as_of_at < a.valid_to)
 AND a.observed_at <=
     TIMESTAMPTZ '2026-12-10 12:00:00+00'
ORDER BY d.label, a.assertion_id;
~~~

Dự kiến: `BEFORE_CHANGE → A03/0901002003`; `AFTER_CHANGE → A04/0901002004`. Truy vấn cố tình cố định cutoff `known_as_of=10/12` cho **cả hai** để xét lịch sử theo tri thức hiện nay.

Nếu hỏi “đã biết gì ở 08/12 lúc 12 giờ?”, assertion A04 mới được quan sát ngày 09/12 nên hệ thống **chưa biết số mới**, dù valid_from của A04 là ngày 08/12. Phân biệt đúng hai trục thời gian là yếu tố quan trọng khi diễn giải báo cáo audit.

## 11. Lưu gold record có provenance và trạng thái thay vì chỉ giá trị

### 11.1. Mẫu schema khuyến nghị

Một sản phẩm dữ liệu có thể quản lý thông tin theo từng field:

~~~text
canonical_id
attribute_name
value_text
resolution_status
valid_from
valid_to
known_from
known_to
source_assertion_ids
source_systems
evidence_policy_version
normalization_version
matching_model_version
run_id
snapshot_id
resolved_at
resolved_by / owner
reason_code
~~~

Trong thiết kế **bitemporal**, `known_from/known_to` cần được quản lý nhất quán bởi transaction log hoặc cơ chế append-only. Không lấy `updated_at` rồi tự khẳng định đó là cả “valid from” và “recorded from”.

### 11.2. Không ghép tất cả thuộc tính thành một “bản ghi của nguồn thắng”

Nếu CRM có phone đáng tin còn Billing có số thuế đáng tin, golden record có thể chọn **mỗi field từ một nguồn khác nhau** theo contract. Nhưng mọi field phải có nguồn, chứng cứ và điều kiện hiệu lực riêng.

**Đừng chỉ lưu `golden_record.source_system='CRM'`** khi thực tế nhiều thuộc tính đến từ các nguồn khác. Dấu vết ở cấp field là yếu tố quan trọng để điều tra xung đột.

### 11.3. Cảnh báo khi đã publish một giá trị sau đó bị HOLD

Giả sử địa chỉ `12 Lê Lợi` đã được công bố ngày 06/12. Đến ngày 07/12 nhận thêm assertion từ CRM rằng địa chỉ khác cũng hợp lệ từ 05/12. Pipeline không nên thay trực tiếp giá trị cũ thành NULL mà không thông báo.

Một phương án an toàn:

1. Lưu snapshot công bố cũ.
2. Tạo đánh giá mới `HOLD_CONFLICT`, với `first_seen_at`, `effective_from` và danh sách assertion trái nhau.
3. Phân loại downstream: có hệ thống chấp nhận giá trị **last-known** được đánh dấu `STALE/PROVISIONAL`; có hệ thống **phải chặn** vì liên quan hóa đơn/pháp lý.
4. Quyết định công bố/cảnh báo theo policy và người sở hữu.
5. Khi giải quyết xong, ghi correction event, version mới và **đối soát báo cáo bị ảnh hưởng**.

Không che conflict bằng cách hiển thị giá trị cũ như thể **vẫn VERIFIED không có tranh chấp**.

## 12. Java 17: phân giải thuộc tính có thời gian và provenance

Ví dụ Java 17 sau dùng cùng 16 assertion, ba alias và tám field. Nó **không thực hiện fuzzy matching**; danh tính `GLOBAL-100` đã được xác nhận ở bước trước. Chương trình chỉ giải quyết **thuộc tính của cùng canonical** dưới chính sách bảo thủ.

### 12.1. Mã hoàn chỉnh

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class TemporalAttributeResolver {

    enum Evidence { VERIFIED, UNVERIFIED, REDACTED }
    enum State {
        RESOLVED, HOLD_CONFLICT, UNKNOWN_NO_VERIFIED_VALUE
    }

    record SourceKey(String system, String sourceId) {}

    record Assertion(
        String id,
        SourceKey source,
        String attribute,
        String rawValue,
        Evidence evidence,
        Instant validFrom,
        Instant validTo,
        Instant observedAt
    ) {}

    record Outcome(
        State state,
        String value,
        List<String> evidenceIds
    ) {}

    private static Instant instant(String text) {
        return Instant.parse(text);
    }

    private static Assertion a(
        String id, String system, String localId,
        String attribute, String value, Evidence evidence,
        String validFrom, String validTo, String observedAt
    ) {
        return new Assertion(
            id, new SourceKey(system, localId), attribute,
            value, evidence, instant(validFrom),
            validTo == null ? null : instant(validTo),
            instant(observedAt)
        );
    }

    // The example permits only removing outer ASCII spaces.
    private static String normalized(String raw) {
        if (raw == null) return null;
        int start = 0;
        int end = raw.length();
        while (start < end && raw.charAt(start) == ' ') {
            start++;
        }
        while (end > start && raw.charAt(end - 1) == ' ') {
            end--;
        }
        return start == end ? null : raw.substring(start, end);
    }

    private static boolean validAt(Assertion a, Instant at) {
        return !a.validFrom().isAfter(at)
            && (a.validTo() == null || at.isBefore(a.validTo()));
    }

    static Map<String, Outcome> resolve(
        String canonicalId,
        List<String> expectedFields,
        Map<SourceKey, String> verifiedAliases,
        List<Assertion> assertions,
        Instant validAsOf,
        Instant knownAsOf
    ) {
        Set<String> expected = new HashSet<>(expectedFields);
        if (expected.size() != expectedFields.size()) {
            throw new IllegalArgumentException(
                "Duplicated expected attribute name");
        }

        // Field -> normalized value -> assertions backing that value.
        Map<String, Map<String, List<Assertion>>> byField =
            new HashMap<>();
        Set<String> assertionIds = new HashSet<>();

        for (Assertion item : assertions) {
            if (item.id() == null || !assertionIds.add(item.id())) {
                throw new IllegalArgumentException(
                    "Duplicate or missing assertion id");
            }
            if (item.validTo() != null &&
                !item.validTo().isAfter(item.validFrom())) {
                throw new IllegalArgumentException(
                    "Invalid valid interval: " + item.id());
            }

            String mapped = verifiedAliases.get(item.source());
            if (mapped == null) {
                throw new IllegalArgumentException(
                    "Unmapped alias in input: " + item.source());
            }
            if (!mapped.equals(canonicalId)
                || !expected.contains(item.attribute())
                || item.observedAt().isAfter(knownAsOf)
                || !validAt(item, validAsOf)
                || item.evidence() != Evidence.VERIFIED) {
                continue;
            }
            String candidate = normalized(item.rawValue());
            if (candidate == null) continue;

            byField
                .computeIfAbsent(
                    item.attribute(), k -> new HashMap<>())
                .computeIfAbsent(
                    candidate, k -> new ArrayList<>())
                .add(item);
        }

        Map<String, Outcome> answer = new LinkedHashMap<>();
        for (String field : expectedFields) {
            Map<String, List<Assertion>> values =
                byField.getOrDefault(field, Map.of());

            if (values.isEmpty()) {
                answer.put(field, new Outcome(
                    State.UNKNOWN_NO_VERIFIED_VALUE,
                    null,
                    List.of()
                ));
                continue;
            }

            List<String> evidence = values.values().stream()
                .flatMap(List::stream)
                .map(Assertion::id)
                .sorted()
                .toList();

            if (values.size() > 1) {
                // No arbitrary winner among conflicting VERIFIED values.
                answer.put(field, new Outcome(
                    State.HOLD_CONFLICT, null, evidence
                ));
                continue;
            }

            // All verified candidates have the SAME value.
            // Choose value without preferring a source merely by recency.
            String oneValue = values.keySet().iterator().next();
            answer.put(field, new Outcome(
                State.RESOLVED, oneValue, evidence
            ));
        }
        return answer;
    }

    private static void print(
        String label, Map<String, Outcome> evaluated
    ) {
        long resolved = evaluated.values().stream()
            .filter(o -> o.state() == State.RESOLVED).count();
        long conflicted = evaluated.values().stream()
            .filter(o -> o.state() == State.HOLD_CONFLICT).count();
        long unknown = evaluated.values().stream()
            .filter(o ->
                o.state() == State.UNKNOWN_NO_VERIFIED_VALUE
            ).count();

        System.out.println(label);
        for (var entry : evaluated.entrySet()) {
            System.out.println(
                entry.getKey() + " => " +
                entry.getValue().state() + " / " +
                entry.getValue().value() + " / " +
                entry.getValue().evidenceIds());
        }
        System.out.printf(
            "tracked=%d resolved=%d conflict=%d unknown=%d%n",
            evaluated.size(), resolved, conflicted, unknown
        );
    }

    public static void main(String[] args) {
        String d01 = "2026-12-01T00:00:00Z";
        String d02 = "2026-12-02T00:00:00Z";
        String d05 = "2026-12-05T00:00:00Z";
        String d07 = "2026-12-07T00:00:00Z";
        String d08 = "2026-12-08T00:00:00Z";
        String d09 = "2026-12-09T00:00:00Z";

        Map<SourceKey, String> aliases = Map.of(
            new SourceKey("CRM","C-007"), "GLOBAL-100",
            new SourceKey("BILLING","B-041"), "GLOBAL-100",
            new SourceKey("SUPPORT","S-099"), "GLOBAL-100"
        );

        List<String> fields = List.of(
            "legal_name", "phone", "billing_address",
            "country_code", "email", "tax_id",
            "industry_code", "website"
        );

        List<Assertion> rows = List.of(
            a("A01","CRM","C-007","legal_name",
              "Công ty Hoa Sen", Evidence.VERIFIED,
              d01,null,d01),
            a("A02","BILLING","B-041","legal_name",
              "Công ty Hoa Sen", Evidence.VERIFIED,
              d01,null,d02),
            a("A03","CRM","C-007","phone",
              "0901002003", Evidence.VERIFIED,
              d01,d08,d01),
            a("A04","CRM","C-007","phone",
              "0901002004", Evidence.VERIFIED,
              d08,null,d09),
            a("A05","SUPPORT","S-099","phone",
              "0901002003", Evidence.UNVERIFIED,
              d09,null,d09),
            a("A06","BILLING","B-041","billing_address",
              "12 Lê Lợi, Q.1", Evidence.VERIFIED,
              d01,null,d02),
            a("A07","CRM","C-007","billing_address",
              "15 Lê Lợi, Q.1", Evidence.VERIFIED,
              d05,null,d07),
            a("A08","CRM","C-007","country_code",
              "VN", Evidence.VERIFIED,
              d01,null,d01),
            a("A09","SUPPORT","S-099","country_code",
              null, Evidence.UNVERIFIED,
              d09,null,d09),
            a("A10","CRM","C-007","email",
              "contact@hoasen.vn", Evidence.VERIFIED,
              d01,null,d02),
            a("A11","SUPPORT","S-099","email",
              "support@hoasen.vn", Evidence.UNVERIFIED,
              d09,null,d09),
            a("A12","CRM","C-007","tax_id",
              "0312345678", Evidence.VERIFIED,
              d01,null,d01),
            a("A13","BILLING","B-041","tax_id",
              "0312345678", Evidence.VERIFIED,
              d01,null,d02),
            a("A14","SUPPORT","S-099","industry_code",
              null, Evidence.UNVERIFIED,
              d09,null,d09),
            a("A15","CRM","C-007","industry_code",
              "RETAIL", Evidence.VERIFIED,
              d01,null,d01),
            a("A16","SUPPORT","S-099","website",
              null, Evidence.UNVERIFIED,
              d09,null,d09)
        );

        String entity = "GLOBAL-100";
        Instant current = instant("2026-12-10T12:00:00Z");
        print("CURRENT", resolve(
            entity, fields, aliases, rows, current, current
        ));

        Instant validPast = instant("2026-12-06T12:00:00Z");
        print("AS_WAS_KNOWN", resolve(
            entity, fields, aliases, rows,
            validPast, validPast
        ));
        print("RESTATED_ON_DEC10", resolve(
            entity, fields, aliases, rows,
            validPast, current
        ));
    }
}
~~~

### 12.2. Kết quả chính

Tại snapshot hiện hành:

~~~text
CURRENT
legal_name => RESOLVED / Công ty Hoa Sen / [A01, A02]
phone => RESOLVED / 0901002004 / [A04]
billing_address => HOLD_CONFLICT / null / [A06, A07]
country_code => RESOLVED / VN / [A08]
email => RESOLVED / contact@hoasen.vn / [A10]
tax_id => RESOLVED / 0312345678 / [A12, A13]
industry_code => RESOLVED / RETAIL / [A15]
website => UNKNOWN_NO_VERIFIED_VALUE / null / []
tracked=8 resolved=6 conflict=1 unknown=1
~~~

Đối với `AS_WAS_KNOWN` tại valid/known ngày 06/12: `phone=0901002003` (A03) và `billing_address=12 Lê Lợi, Q.1` (A06). Với `RESTATED_ON_DEC10` tại valid ngày 06/12 nhưng known ngày 10/12, `billing_address=HOLD_CONFLICT` (A06, A07).

Trong mã, danh sách `evidenceIds` được sắp tăng theo ID để truy vết. Nếu nhiều assertion VERIFIED **đồng giá trị**, thuật toán không chọn một source làm “nguồn duy nhất” mà giữ toàn bộ chứng cứ.

### 12.3. Giới hạn của ví dụ

- Không fuzzy-match hay tự xác minh alias: map ba nguồn→canonical là **đầu vào đã được phê duyệt**. Đánh giá đúng/sai của mapping là quy trình riêng.
- Trạng thái `Evidence.VERIFIED` trong ví dụ là **trạng thái tĩnh**. Production có thể cần lịch sử trạng thái xác minh, thu hồi chứng cứ, quyền truy cập và record-time versioning.
- `normalized()` chỉ loại khoảng trắng ASCII đầu/cuối. Đối với email, phone, địa chỉ, tên, mã thuế cần quy tắc **theo attribute/source/version**; không nên tự loại dấu/đổi case/số 0 đầu.
- Chương trình load toàn bộ assertions trong RAM. Dữ liệu lớn có thể dùng SQL/stream processor theo canonical ID và attribute, snapshot/checkpoint, với khả năng xử lý late updates.
- `valid_from`/`valid_to` ở ví dụ đã đáng tin. Nếu nguồn chỉ báo `updated_at` không có effective time, cần trạng thái **UNKNOWN_VALID_TIME** hoặc chính sách suy diễn riêng, không mặc định updated_at chính là effective time.
- Kết quả `RESOLVED` chứng minh **không có xung đột trong tập assertion VERIFIED được quan sát**, chưa phải bằng chứng thuộc tính là sự thật ngoài đời; accuracy cần nguồn chuẩn độc lập và kiểm tra định kỳ.
- Với field đa giá trị, cần mô hình hóa tập phần tử/relationship thay vì ép một giá trị.
- Những thay đổi làm một nhóm chuyển từ RESOLVED sang CONFLICT phải có **alert, hold/publish policy và audit**, không chỉ thay giá trị trong RAM.

## 13. Tổ chức lịch sử thay đổi và xử lý merge/split

### 13.1. Append-only assertion log và projection

Thiết kế thường dùng:

~~~text
Source events / immutable raw
    -> Identity links (verified, versioned)
    -> Attribute assertions (value, validity, knowledge)
    -> Attribute resolver by canonical + field + as-of + cutoff
    -> Golden attribute projection / history
    -> Consumers and monitoring
~~~

**Raw không nên được sửa** mỗi khi golden attribute đổi. Nếu phát hiện sai, phát hành correction/retraction event và xây lại projection theo snapshot mới.

### 13.2. Late-arriving evidence

Nếu assertion A07 tới ngày 07/12 nhưng hiệu lực từ 05/12, hệ thống cần:

1. Lưu `observed_at=07/12`, `valid_from=05/12`.
2. Xác định những snapshot/partition từ 05/12 trở đi có thể bị tác động.
3. Đánh giá lại **các thuộc tính liên quan**, không chỉ cập nhật một hàng golden hiện hành.
4. Giữ version đã công bố và tạo phiên bản **CORRECTED/RESTATED** nếu chính sách yêu cầu.
5. Xác định downstream đã dùng địa chỉ cũ để xuất hóa đơn/giao hàng hay chưa, và xử lý theo trách nhiệm nghiệp vụ.
6. Đo `late_evidence_count`, `correction_lag` và số ảnh hưởng để giám sát timeliness.

### 13.3. False merge và unmerge

Giả sử hai khách khác nhau bị match nhầm thành `GLOBAL-100`. Việc chọn `tax_id` từ một nguồn có thể làm toàn bộ đơn/hóa đơn của khách kia bị gắn sai.

Quy trình an toàn khi phát hiện false merge:

- **Giữ toàn bộ source IDs**, original links và raw assertions.
- Khóa hoặc hạn chế sử dụng golden record có rủi ro cao.
- Điều tra match evidence và ranh giới canonical entity.
- Tạo **unmerge/split decision** có version, effective time, reviewer và điều kiện xử lý.
- Phân phối lại source aliases và assertions sang canonical thích hợp theo bằng chứng.
- Recompute downstream FK, customer segment, KPI, permissions và báo cáo liên quan.
- Lưu lịch sử thay đổi identity graph và chỉ số false-merge để kiểm toán.

Không xóa link cũ vô dấu vết; cũng không tự gán tất cả assertion vào một canonical mới nếu chưa phân giải danh tính.

### 13.4. True merge khi trùng danh tính

Khi hai canonical IDs thực sự cùng một đối tượng, cần hợp nhất **identity graph** và làm lại attribute survivorship từ assertions gốc. Đừng lấy một golden record đã được tổng hợp làm “nguồn thật” cho record mới mà quên mất các xung đột/provenance đã bị ẩn.

### 13.5. Tax ID và khóa nhạy cảm

Trong một số mô hình doanh nghiệp, số thuế có thể là bằng chứng mạnh cho pháp nhân, nhưng **phạm vi và tính ổn định tùy luật/quy định ngành**. Trước khi dùng tax ID để auto merge, cần chính sách xử lý chi nhánh, đổi pháp nhân, số thuế bị nhập sai, khu vực, thời gian và dữ liệu nhạy cảm. Không coi cùng ID thô ở hai namespace là xác minh tự động nếu thiếu điều kiện nguồn.

## 14. Kiểm soát false positive, false negative và chất lượng thuộc tính

### 14.1. Lỗi matching khác lỗi survivorship

| Vấn đề | Ví dụ | Metric/đối sách |
|---|---|---|
| **False merge** | Hai thực thể khác nhau bị gộp | Match precision, high-risk review, unmerge audit |
| **False split** | Một thực thể có hai canonical IDs | Recall/completeness identity, duplicate cluster review |
| **Wrong value winner** | Chọn địa chỉ cũ dù có chứng cứ mới hơn có hiệu lực | Attribute accuracy và override audit |
| **Unresolved conflict** | Hai địa chỉ VERIFIED cùng hiệu lực | Conflict rate, age, severity |
| **Missing verified attribute** | Không có website được xác minh | Coverage theo field và segment |
| **Incorrect temporal version** | Số phone cũ được chọn cho ngày 10/12 | Temporal as-of tests |
| **Late correction** | Chứng cứ ngày 05/12 đến ngày 07/12 | Correction lag, snapshot restatement |
| **Stale publication** | Downstream vẫn dùng phone cũ | Freshness, propagation latency |

Match model có thể tăng recall nhưng làm false merge nhiều hơn; chọn threshold phải theo rủi ro. Không sử dụng một `overall DQ score` để che một merge sai liên quan thông tin pháp lý hoặc quyền truy cập.

### 14.2. Ba lớp kiểm chứng

1. **Identity layer:** alias mapping, namespace, hiệu lực, false merge/split, confidence/reviewer.
2. **Attribute layer:** field semantics, giá trị hợp lệ, missing status, conflict, source evidence, valid/knowledge time.
3. **Publication layer:** gold value, trạng thái `RESOLVED/HOLD/UNKNOWN`, lịch sử correction, downstream impact.

Một golden record **có đủ các cột** chưa chắc đạt ba lớp. Một giá trị có provenance rõ cũng chưa chứng minh đúng: cần kiểm chứng với chứng từ authoritative.

## 15. Chỉ số, SLO và mẫu số đo

### 15.1. Các metric gợi ý

| Metric | Đơn vị và mẫu số | Ý nghĩa |
|---|---|---|
| `verified_alias_coverage` | Source IDs thuộc tập kỳ vọng | Tỷ lệ có ánh xạ đã xác minh |
| `unmatched_source_records` | Source records | Bản chưa thể ghép canonical |
| `attribute_resolved_rate` | `canonical_id × tracked_attribute × snapshot` | Tỷ lệ field có một giá trị đủ tin |
| `attribute_conflict_rate` | Tập field cần đo | Field có nhiều ứng viên VERIFIED trái nhau |
| `attribute_unknown_rate` | Tập field cần đo | Không có giá trị VERIFIED |
| `verified_assertion_coverage` | Assertions đủ điều kiện | Mức có chứng cứ xác minh |
| `conflict_age_p95` | Conflict đang mở | Tuổi tồn đọng cần điều tra |
| `late_assertion_count` | Assertions theo cửa sổ | Dữ liệu đến sau valid time/cutoff |
| `temporal_overlap_count` | Nhóm field/source/entity | Phiên bản cùng nguồn chồng hiệu lực bất thường |
| `golden_restatement_count` | Golden attribute versions | Số lần điều chỉnh lịch sử |
| `unmerge_count` | Canonical decisions | Chỉ báo rủi ro false merge |
| `downstream_stale_count` | Consumer targets | Bản công bố chưa nhận correction |
| `field_provenance_coverage` | Giá trị RESOLVED | Tỷ lệ có assertion IDs/rule version |
| `source_manifest_gap` | Expected IDs | Thiếu bản ghi nguồn, không chỉ thiếu field |

Phân nhóm theo `attribute_name`, `source_system`, tenant, ngày nghiệp vụ, rule version, mức rủi ro và canonical group (aggregate). **Không gắn ID khách hàng hay dữ liệu cá nhân làm metric label** trên dashboard đại trà; dùng truy vết có phân quyền.

### 15.2. Công thức minh họa

Đặt \(F\) là tập cặp `(canonical_id, attribute_name)` **nằm trong hợp đồng của snapshot**; \(R\), \(C\), \(U\) lần lượt là tập trạng thái RESOLVED, CONFLICT và UNKNOWN, không chồng nhau:

\[
|F|=|R|+|C|+|U|
\]

\[
\operatorname{ResolvedRate}=\frac{|R|}{|F|},
\quad
\operatorname{ConflictRate}=\frac{|C|}{|F|},
\quad
\operatorname{UnknownRate}=\frac{|U|}{|F|}.
\]

Với bài thực hành:

\[
|F|=8,\quad |R|=6,\quad |C|=1,\quad |U|=1.
\]

Vì vậy `ResolvedRate=75%`, `ConflictRate=12,5%`, `UnknownRate=12,5%`.

**Chỉ đúng khi** tất cả field áp dụng đã được đưa vào F. Nếu một field là NOT_APPLICABLE theo chính sách, phải nêu riêng và loại khỏi mẫu số **có lý do**; không loại field chỉ vì nguồn không gửi.

Nếu \(F=0\), trạng thái `NO_EVALUABLE_FIELDS` hoặc `NO_DATA` là phù hợp hơn việc tự gán 100%.

### 15.3. SLO minh họa

Một tổ chức có thể đặt:

- **100% golden values RESOLVED** có assertion IDs, nguồn, rule version, valid time và cutoff.
- **0 conflict VERIFIED chưa phân xử** được âm thầm ghi thành một giá trị duy nhất đối với thuộc tính pháp lý/trọng yếu.
- **≥99,5% field bắt buộc** được RESOLVED trên snapshot final, theo phân nhóm critical data elements đã duyệt.
- Các conflict mức `HIGH` phải được phân công owner trong hạn; correction tác động billing/permissions cần cảnh báo ngay.
- **100% unmerge** có audit và danh sách consumer cần cập nhật.

Các ngưỡng chỉ là **ví dụ**. Phải xác nhận mục đích sử dụng, tác động sai, thời gian grace period và khả năng nguồn trước khi vận hành. Với quyền truy cập hoặc giao dịch tài chính, có thể cần hard gate **dù tỷ lệ conflict rất nhỏ**.

### 15.4. Timeliness khi attribute thay đổi

Cần phân biệt:

- `valid_from`: thời điểm giá trị có hiệu lực.
- `observed_at`: lúc hệ thống biết assertion.
- `resolved_at`: lúc resolver hoàn tất.
- `published_at`: lúc consumer có thể sử dụng phiên bản mới.
- `corrected_at`: khi bản đã công bố được hiệu chỉnh.

`observed_at - valid_from` phản ánh độ trễ nhận thông tin **nếu hai timestamp có ngữ nghĩa và đồng hồ đáng tin**. Nó không thay thế E2E latency đến người dùng; `published_at - valid_from` mới cho biết sự chậm trễ đến điểm phục vụ tương ứng. Không giảm latency giả bằng cách ghi `valid_from=now()`.

## 16. Những bẫy cần tránh

| Sai lầm | Vì sao nguy hiểm? | Thay thế đúng |
|---|---|---|
| `COALESCE(CRM.phone,BILLING.phone)` cho mọi field | Nguồn đầu có thể stale hoặc chưa xác minh | Survivorship theo field/evidence/valid time |
| Dùng `MAX(updated_at)` chọn gold value | Timestamp đến muộn không đồng nghĩa có hiệu lực mới | Chốt valid time và knowledge cutoff |
| NULL từ một nguồn ghi đè VERIFIED nguồn khác | Không gửi field không phải yêu cầu xóa | Phân biệt NO_OP/UNKNOWN/EXPLICIT_CLEAR |
| Điền mọi missing bằng `UNKNOWN` | Có thể gộp sai danh tính/khóa liên kết | Giữ trạng thái và không dùng giá trị giả làm ID |
| `DISTINCT` sau join nhiều alias | Che mapping trùng hoặc conflicting temporal links | Kiểm tra mapping grain và overlap |
| Chọn một địa chỉ bằng `MIN(value)` | Thứ tự từ điển không có nghĩa nghiệp vụ | HOLD hoặc policy authoritative có chứng cứ |
| Chọn source mới nhất cho số thuế | Có thể là bản nhập sai/replay | Xác minh bằng chứng pháp lý và hiệu lực |
| Tự LOWER tất cả email/ID | Có thể thay đổi ngữ nghĩa và tạo collision | Normalization theo field/source |
| Coi hai phone khác là hai khách | Phone đổi theo thời gian và có thể chia sẻ | Match bằng nhiều bằng chứng, không dựa một field |
| Coi cùng một phone là chắc cùng khách | Số điện thoại có thể tái sử dụng | Identity evidence đa nguồn và time |
| Bỏ ngày hiệu lực khi join SCD2 | Một fact khớp nhiều phiên bản | As-of join và kiểm tra overlap |
| Dùng valid time như ingestion time | Không tái lập được as-was-known | Giữ hai trục thời gian |
| Ghi đè lịch sử khi nhận correction | Mất báo cáo tại cutoff cũ | Versioned restatement + audit |
| Publish xung đột dưới nhãn VERIFIED | Giả độ chính xác | HOLD_CONFLICT và công bố mức tin cậy |
| Chỉ đo trên field đã có dữ liệu | Unknown field biến mất, tỷ lệ đẹp giả | Expected field universe từ contract |
| Chỉ xem global matching accuracy | False merge trọng yếu có thể bị che | Guardrail theo CDE và phân nhóm |
| Auto merge từ tên gần giống | Dễ gộp hai pháp nhân khác nhau | Candidate + verify/review |
| Không có quy trình unmerge | Sửa một match sai rất tốn và khó audit | Versioned identity graph, lineage |
| Không đo ảnh hưởng downstream | Correction không tới billing/report | Impact analysis + propagation SLO |

## 17. Quy trình xử lý sự cố thuộc tính thiếu hoặc xung đột

1. **Khóa phạm vi:** canonical ID, source aliases, attribute, snapshot, valid_as_of và known_as_of.
2. **Xác minh mapping:** source IDs có thực sự cùng đối tượng không? Có false merge/split hoặc alias chồng hiệu lực không?
3. **Tách loại vấn đề:** thiếu/unknown, invalid, unverified, expired, conflict thật hay thay đổi hợp lệ theo thời gian.
4. **Thu bằng chứng:** assertion IDs, raw reference, nguồn, `evidence_status`, valid interval, record/knowledge time, reference version.
5. **Kiểm tra ngữ nghĩa field:** billing vs shipping, legal vs display name, contact vs invoice email, primary vs secondary phone.
6. **Xem authoritative policy:** có quyền ưu tiên nguồn nào cho field này không, tại thời điểm nào, với chứng từ nào?
7. **Nếu chưa phân xử:** HOLD hoặc `UNKNOWN` có lý do, không chọn một giá trị chỉ vì API cần non-NULL.
8. **Nếu phát hiện identity sai:** mở lại matching, cân nhắc unmerge, không chỉ sửa một cột.
9. **Cập nhật có version:** correction/retraction event, rule version, valid/knowledge time và quyết định owner.
10. **Tính lại downstream:** FK, analytics, billing, permissions, segmentation, data products và các snapshot bị ảnh hưởng.
11. **Đo lại và đối soát:** conflict rate, unknown rate, attribute accuracy, coverage, thời gian giải quyết và mức chậm công bố.
12. **Lưu lịch sử:** trạng thái trước/sau, người phê duyệt, thời gian, tác động và cảnh báo tới consumer.

### 17.1. Mẫu exception record

~~~text
rule_id: DQ-ENTITY-ATTRIBUTE-CONFLICT-01
rule_version: v1
canonical_id: GLOBAL-100
attribute_name: billing_address
valid_as_of: 2026-12-10T12:00:00Z
known_as_of: 2026-12-10T12:00:00Z
candidate_assertions: [A06, A07]
verified_candidate_count: 2
distinct_verified_values: 2
resolution_status: HOLD_CONFLICT
reason_code: VERIFIED_VALUES_DISAGREE
owner: Customer Master Data Owner
disposition: HOLD_AND_REVIEW
downstream_impact: BILLING_ADDRESS
~~~

Với dữ liệu thật, tránh đưa địa chỉ/giấy tờ/phone vào log vận hành không được phân quyền. Truy cập raw evidence cần audit phù hợp.

## 18. Bài tập thực hành có lời giải

### Bài tập A — Thuộc tính thiếu có phải ghi đè không?

CRM đã xác minh `country_code=VN`; Support gửi `country_code=NULL` sau đó, không có thao tác xóa tường minh.

**Câu hỏi:** có nên đưa golden country thành NULL theo “bản mới nhất” không? Nếu Support dùng PATCH với `field_present=false`, logic có khác không?

**Đáp án:** **Không.** Support NULL chưa xác minh không ghi đè CRM VERIFIED. Với PATCH `field_present=false`, còn rõ hơn: thường là **không cập nhật thuộc tính**, không phải xóa. Chỉ một sự kiện `EXPLICIT_CLEAR` hợp lệ theo contract và quyền nguồn mới có thể khiến giá trị hiện hành bị xóa; cần version, timestamp và chứng cứ.

### Bài tập B — Số điện thoại đổi theo thời gian

CRM có A03 `0901002003` VERIFIED hiệu lực [01/12,08/12), A04 `0901002004` VERIFIED [08/12,∞); Support có số cũ UNVERIFIED từ 09/12.

**Câu hỏi:**

1. Tại 07/12, với bằng chứng đã biết đến 10/12, phone nào đúng?
2. Tại 10/12, phone nào được RESOLVED?
3. Có nên dùng số Support làm bản mới nhất không?
4. Nếu cả A03 và A04 cùng VERIFIED và overlap do nhập `valid_to` sai, cần làm gì?

**Đáp án:** (1) **0901002003**. (2) **0901002004**. (3) Không; Support UNVERIFIED và báo số cũ. (4) Phát hiện overlap, đánh dấu `HOLD_CONFLICT` tại các mốc bị chồng, điều tra lịch sử thay đổi và sửa valid interval có audit; không tự chọn theo ingestion order.

### Bài tập C — Xung đột địa chỉ được biết muộn

Billing A06 `12 Lê Lợi, Q.1` VERIFIED từ 01/12, observed 02/12. CRM A07 `15 Lê Lợi, Q.1` VERIFIED từ 05/12, observed 07/12.

**Câu hỏi:** hãy đánh giá `billing_address` tại **valid_as_of 06/12** cho `known_as_of=06/12` và `known_as_of=10/12`.

**Đáp án:** (1) **RESOLVED 12 Lê Lợi** theo những gì hệ thống đã biết ngày 06/12. (2) **HOLD_CONFLICT** khi dùng bằng chứng đến 10/12, vì A07 có hiệu lực từ 05/12. Không overwrite kết quả lịch sử cũ không dấu vết; cần phiên bản corrected/restated.

### Bài tập D — Đếm chỉ số golden attributes

Một canonical có 8 tracked fields: 6 RESOLVED, 1 CONFLICT, 1 UNKNOWN.

**Câu hỏi:** tỷ lệ resolved, conflict, unknown là bao nhiêu? Có gọi `75%` là match precision của mô hình entity matching không? Nếu website bị bỏ khỏi field list vì không có dữ liệu, tỷ lệ bị sai như thế nào?

**Đáp án:** RESOLVED = **6/8 = 75%**, CONFLICT = **1/8 = 12,5%**, UNKNOWN = **1/8 = 12,5%**. Đây là tỷ lệ **thuộc tính** trong một golden record, không phải độ chính xác cặp match. Nếu bỏ website không có dữ liệu, sẽ thành **6/7 ≈ 85,71%**, gây tăng giả chỉ vì loại field không đạt khỏi mẫu số.

### Bài tập E — Hai nguồn cùng một mã số thuế

CRM và Billing cùng cung cấp `tax_id="0312345678"`, đều VERIFIED và cùng hiệu lực. Mỗi nguồn có assertion ID khác nhau.

**Câu hỏi:** có phải duplicate sai không? Golden field cần gì để truy vết?

**Đáp án:** Đây là **hai assertion nhất quán cùng giá trị**, không tự là duplicate lỗi ở grain assertion; golden `tax_id` có thể RESOLVED một giá trị. Cần giữ **cả A12 và A13** làm provenance, cùng trạng thái xác minh, valid interval và policy version.

### Bài tập F — Nghi vấn false merge

Hai nguồn gắn `GLOBAL-100` nhưng một nguồn có `tax_id` VERIFIED `0312345678`, nguồn kia VERIFIED `0700000999`, và chủ sở hữu xác nhận hai mã không thể thuộc cùng pháp nhân ở cùng thời điểm.

**Câu hỏi:** có nên chọn tax ID của nguồn được cập nhật sau và giữ canonical cũ không?

**Đáp án:** **Không.** Đây có thể là lỗi identity resolution, cần `HOLD` và **mở lại match**, kiểm tra bằng chứng pháp lý, source namespace, hiệu lực, xem xét split/unmerge. Tự chọn một mã thuế có nguy cơ gán nhầm đơn hàng/quyền truy cập cho pháp nhân khác.

### Bài tập G — SQL bỏ mất field UNKNOWN

Một truy vấn bắt đầu từ `SELECT attribute_name FROM assertions WHERE evidence_status='VERIFIED'` rồi tính tỷ lệ field RESOLVED. Trường website không có VERIFIED assertion nên không xuất hiện.

**Câu hỏi:** sai ở đâu, sửa ra sao?

**Đáp án:** **Mẫu số chỉ có những field đã có bằng chứng**, không có tập field kỳ vọng. Phải tạo **expected field universe** từ contract rồi `LEFT JOIN` sang candidate stats; không có candidate phải ra `UNKNOWN_NO_VERIFIED_VALUE` hoặc `NOT_APPLICABLE` có lý do. Đồng thời đo coverage bản ghi nguồn để không che lỗi ingest.

### Bài tập H — Lịch sử bị ghi đè

Lúc 06/12, golden address đã công bố `12 Lê Lợi`. Ngày 07/12, nhận assertion mới có hiệu lực từ ngày 05/12 và xung đột với giá trị đã công bố. Pipeline ghi đè lịch sử 06/12 thành NULL mà không có version hay audit.

**Câu hỏi:** lỗi gì và phải xử lý thế nào?

**Đáp án:** Pipeline phá khả năng **tái lập as-was-known**, không phân biệt biết khi nào với đúng khi nào. Cần giữ snapshot cũ, tạo đánh giá **RESTATED/HOLD_CONFLICT** có valid/known cutoffs, provenance, thông báo downstream nếu liên quan hóa đơn và lưu correction event.

### Bài tập I — Dùng confidence threshold thế nào?

Mô hình matching cho cặp CRM–Billing điểm 0,94 (thang 0–1), nhưng chính sách yêu cầu manual review khi dữ liệu có ảnh hưởng pháp lý. Một kỹ sư tự động merge vì 0,94 “rất cao”, sau đó áp nguồn Billing cho tất cả trường.

**Câu hỏi:** hai lỗi quy trình?

**Đáp án:** (1) Vượt **policy xác minh identity**: model score không thay thế review bắt buộc. (2) **Hợp nhất thuộc tính không theo field/evidence/time**: ngay cả merge đúng, Billing chưa chắc authoritative cho mọi trường. Nên giữ candidate/review, rồi áp survivorship riêng sau khi verified match.

## 19. Golden tests và checklist triển khai

### 19.1. Bộ kiểm thử hồi quy

| Kiểm thử | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| No verified candidate | Website NULL và UNVERIFIED | UNKNOWN, không tự điền |
| Same verified value | Hai assertion cùng legal_name | RESOLVED, giữ hai evidence IDs |
| Conflict verified | Hai địa chỉ Billing/CRM trái nhau | HOLD_CONFLICT, golden=NULL |
| Unverified is newer | Support phone cũ observed 09/12 | Không thắng CRM phone VERIFIED |
| Past valid time | Query phone tại 07/12 | Số cũ |
| Current valid time | Query phone tại 10/12 | Số mới |
| As-was-known | Địa chỉ tại valid 06/12, known 06/12 | RESOLVED địa chỉ Billing |
| Restated | Địa chỉ tại valid 06/12, known 10/12 | HOLD_CONFLICT |
| Half-open boundary | `valid_to=08/12`, new valid_from=08/12 | Không overlap ở 08/12 |
| Missing alias | Assertion source ID chưa match | UNKNOWN/MAPPING_ERROR, không auto merge |
| Alias conflict | Một alias chỉ tới hai canonical cùng hiệu lực | HOLD_IDENTITY_CONFLICT |
| Explicit clear | `SET` và `CLEAR` khác `NOT_PROVIDED` | Không nuốt sự kiện xóa có chủ đích |
| Provenance | Field RESOLVED từ hai nguồn | Giữ cả assertion IDs và rule version |
| Late correction | Evidence effective cũ đến muộn | Versioned restatement và impact |
| False merge | Tax IDs không thể cùng pháp nhân | Review/unmerge thay vì chọn một |
| Rerun | Cùng data, contract, cutoffs, versions | Cùng trạng thái/giá trị/evidence |

### 19.2. Checklist

- [ ] Đã phân biệt **candidate matching, verified identity link và attribute survivorship**.
- [ ] Source keys có **namespace, status, valid time và provenance** phù hợp.
- [ ] Không gộp thực thể chỉ bằng tên/số phone gần giống; ID quan trọng có chính sách xác minh.
- [ ] Định nghĩa **trường nào single-valued, multi-valued, required, optional và NOT_APPLICABLE**.
- [ ] Phân loại **missing/null/unknown/redacted/invalid/explicit clear** trước khi xử lý.
- [ ] Không gán `UNKNOWN` chung làm business ID hoặc tự điền thuộc tính không có bằng chứng.
- [ ] Có **field-specific normalization**; giữ raw, source và rule version.
- [ ] Survivorship theo **evidence, authoritative source, valid time, scope**, không dùng một `updated_at` cho mọi field.
- [ ] Có quyết định **RESOLVED/HOLD_CONFLICT/UNKNOWN**, không tự chọn giá trị từ nhóm verified conflict.
- [ ] Truy vấn as-of có **valid_as_of và known_as_of** theo mục đích.
- [ ] Cửa sổ hiệu lực `[from,to)` và xử lý overlap/gap rõ ràng.
- [ ] Có lịch sử **retraction/correction** khi nguồn sửa hoặc rút lại assertion.
- [ ] Golden field có assertion IDs, policy/model version, snapshot, owner và status.
- [ ] Hệ thống có **merge/split/unmerge**, phục hồi và impact analysis downstream.
- [ ] Metric dùng **expected fields** từ contract, không chỉ những field có giá trị.
- [ ] Đo riêng match precision/recall, attribute coverage/conflict và temporal correction.
- [ ] Có guardrail cho trường pháp lý, tài chính, quyền truy cập và dữ liệu cá nhân.
- [ ] Theo dõi độ trễ từ **thời gian hiệu lực đến khi consumer nhận correction**.
- [ ] Có golden tests về missing, conflict, overlap, cutoff, late evidence và rerun.
- [ ] Đối soát đồng thời **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Ghi nhớ

- **Match đúng thực thể không tự làm mọi thuộc tính đúng.** Identity resolution và survivorship là hai quyết định riêng, đều cần bằng chứng và phiên bản.
- **Thuộc tính thiếu, bị xóa, không áp dụng, chưa xác minh và xung đột là những trạng thái khác nhau.** Không dùng NULL/placeholder hoặc bản mới nhất để che các trường hợp này.
- **Mỗi field cần quy tắc riêng** về nguồn authoritative, normalization, bằng chứng, valid time và cách xử lý hai giá trị verified trái nhau.
- **Valid time khác knowledge time.** Một assertion đến muộn có thể làm thay đổi cách hiểu lịch sử; phải giữ được cả as-was-known và restated snapshot.
- PostgreSQL và Java 17 hỗ trợ phát hiện/đánh giá theo field và thời gian, nhưng golden record đáng tin còn cần **provenance, conflict review, unmerge, kiểm chứng downstream, SLO và giám sát đủ sáu chiều DATA_QUALITY**.
