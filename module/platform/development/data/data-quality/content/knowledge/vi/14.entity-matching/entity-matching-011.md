# Chọn giá trị đại diện khi hợp nhất bản ghi

**Chương:** Đối sánh thực thể  
**Module:** `DATA_QUALITY`

Một người có ba hồ sơ: CRM ghi họ tên **“Nguyễn Thị Mai”**, ứng dụng bán hàng ghi **“Nguyen Thi Mai”**, còn bộ phận hỗ trợ ghi **“Mai Nguyễn”**. Tất cả có thể cùng trỏ tới một thực thể khách hàng. Nhưng sau khi xác nhận các hồ sơ thuộc **cùng một người**, hệ thống phải hiển thị **tên nào**, chọn **số điện thoại nào**, giữ **địa chỉ nào** và xử lý thế nào nếu hai nguồn đưa ra **ngày sinh mâu thuẫn**?

Một cách làm phổ biến nhưng nguy hiểm là lấy **dòng mới cập nhật nhất** rồi chép toàn bộ thuộc tính của nó vào “hồ sơ vàng”. Cách này có thể thay tên pháp lý đã được xác minh bằng nickname người dùng, ghi đè địa chỉ giao hàng bằng địa chỉ thanh toán, phục hồi số điện thoại đã bị thu hồi hoặc làm biến mất bằng chứng nguồn.

Trong quản trị dữ liệu, việc chọn giá trị sẽ đại diện cho một thuộc tính khi nhiều bản ghi đã được liên kết gọi là **survivorship** hoặc **attribute-level mastering**. “Golden record” là **cách trình bày có quản trị** của một thực thể, không phải một bản ghi nguồn tình cờ được chọn làm người thắng cuộc.

Bài học này giải thích cách chọn giá trị đại diện theo **mục đích sử dụng, độ tin cậy của nguồn, trạng thái xác minh, hiệu lực theo thời gian, xung đột, quyền riêng tư và khả năng kiểm toán**. Nội dung gắn với `DATA_QUALITY`: đánh giá **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, profiling, quy tắc và chỉ số, xử lý bản ghi lỗi, giám sát pipeline bằng SQL/Java.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **xác định cùng thực thể (matching/linkage)**, **hợp nhất thông tin (merging/mastering)** và **chọn giá trị đại diện (survivorship)**.
2. Xây dựng chính sách chọn giá trị **theo từng thuộc tính và mục đích sử dụng**, không mặc định chọn một dòng nguồn cho tất cả.
3. Phân loại giá trị **hợp lệ, thiếu, placeholder, chưa xác minh, đã thu hồi, xung đột, hết hiệu lực và bị xóa có chủ ý** trước khi chọn.
4. Sử dụng thứ tự ưu tiên nguồn, bằng chứng xác minh, tính mới và khoảng hiệu lực theo một quy tắc **xác định được và có version**.
5. Tách **mâu thuẫn chưa thể giải** khỏi trường hợp chọn được một giá trị duy nhất; tránh chọn tùy ý bằng `MAX(updated_at)`.
6. Viết PostgreSQL để profiling ứng viên, xác định nguồn ưu tiên, phát hiện xung đột và phát hành kết quả có **provenance**.
7. Viết Java 17+ để mô hình hóa các trạng thái `SELECTED`, `CONFLICT_REVIEW`, `NO_ELIGIBLE_VALUE`, không làm mất bằng chứng.
8. Thiết kế kiểm thử, chỉ số, human review, rollback và phục hồi idempotent đối với golden record.

## 1. Đối sánh xong chưa có nghĩa đã có golden record đúng

### 1.1. Ba quyết định khác nhau

| Giai đoạn | Câu hỏi cần trả lời | Đầu ra | Rủi ro nếu gộp các bước |
| --- | --- | --- | --- |
| **Entity matching** | Hai bản ghi có thuộc cùng một thực thể không? | Cặp liên kết và bằng chứng; `CONFIRMED_LINK` hoặc review. | Hai người khác nhau bị gộp chỉ vì trùng email/phone/tên. |
| **Entity resolution** | Những bản ghi nào thuộc cùng một nhóm thực thể và nhóm có nhất quán không? | `entity_id` và danh sách member được xác nhận. | Nối bắc cầu các cặp dự đoán tạo nhóm sai. |
| **Survivorship/mastering** | Với **thuộc tính cụ thể**, giá trị nào nên được dùng ở điểm sử dụng? | Giá trị đại diện, nguồn, bằng chứng, chính sách và trạng thái. | Lấy toàn bộ dòng mới nhất thay mọi trường, che mâu thuẫn. |

**Điều kiện tiên quyết:** chỉ xử lý survivorship trên **nhóm liên kết đã được xác nhận theo chính sách**. Một cặp mới chỉ là `CANDIDATE` hoặc `MATCH_REVIEW` **chưa có quyền** để đưa dữ liệu cá nhân của hai người vào cùng golden record.

Ví dụ:

~~~text
Entity E-100 (đã xác nhận cùng một PERSON trong tenant A)
  ├─ CRM / C-017
  ├─ APP / U-552
  └─ SUPPORT / S-443

Quyết định độc lập theo field:
  legal_name   <- CRM / C-017
  mobile_phone <- APP / U-552
  ship_address <- APP / U-552 (theo mốc hiệu lực)
  birth_date   <- CONFLICT_REVIEW
~~~

Không được suy từ sơ đồ rằng tất cả thông tin của ba nguồn đều chính xác. Một nguồn có thể **mạnh ở tên pháp lý** nhưng **yếu ở địa chỉ giao hàng**; nguồn khác có thể lưu điện thoại mới nhất nhưng không có quyền sửa thông tin thuế.

### 1.2. Xác định grain và phạm vi của golden record

| Đối tượng | Grain điển hình | Phép hợp nhất phù hợp |
| --- | --- | --- |
| `raw_ingest` | Một lần nhận vật lý; retry có thể trùng. | Giữ raw/audit, **không chọn người thắng** từ retry. |
| `source_customer` | Một bản ghi theo tenant, hệ thống nguồn, source ID. | Lưu bản gốc và version, không xóa vì đã link. |
| `master_person` | Một thực thể PERSON theo identity contract. | Chọn đại diện **theo field**, kèm lineage. |
| `customer_contact_history` | Một cách liên lạc tại một khoảng hiệu lực. | Chọn **liên hệ đang có hiệu lực**, vẫn giữ lịch sử. |
| `order_facts` | Một giao dịch logic theo khóa nghiệp vụ. | **Không** “gộp” đơn chỉ vì khách đã được liên kết. |
| `customer_preference` | Một lựa chọn/đồng ý với mục đích cụ thể. | Áp chính sách consent, quyền thu hồi và thời điểm; không lấy bản cũ tùy ý. |

Nếu nguồn dùng cùng `customer_id=17` trong hai tenant, khóa phải bao gồm **tenant/namespace**. Kết quả chỉ được hợp nhất trong đúng **identity scope** và phạm vi quyền xử lý dữ liệu đã được duyệt.

### 1.3. Golden record là một view có thể sửa, không phải “sự thật tuyệt đối”

Một giá trị đại diện có thể là lựa chọn tốt nhất **theo thông tin đã biết ở `as_of`**, chứ không chứng minh đó là sự thật tuyệt đối. Khi nguồn xác minh mới đến, một thông tin bị thu hồi hoặc một cặp bị phát hiện liên kết sai, hệ thống cần:

- Biết **giá trị cũ lấy từ đâu và vì sao được chọn**.
- Ghi **phiên bản rule, snapshot, thời điểm và người phê duyệt**.
- Tính lại các field bị ảnh hưởng, không xóa bằng chứng gốc.
- Có khả năng **replay, restate, split/unmerge** nhóm thực thể theo kiểm soát.

## 2. Không có một quy tắc “bản ghi mới nhất thắng” cho mọi field

### 2.1. Các nhóm quy tắc survivorship thường dùng

| Chiến lược | Điều kiện áp dụng hợp lý | Nguy cơ chính |
| --- | --- | --- |
| **Nguồn có thẩm quyền theo field** (*source authority*) | Nguồn được phê duyệt cho tên pháp lý, mã thuế, giá, định danh. | Nguồn mạnh ở một field chưa chắc mạnh ở field khác. |
| **Giá trị đã xác minh** | Phone/email có xác nhận quyền sử dụng đúng mục đích và còn hiệu lực. | Xác minh cũ hoặc chung tài khoản không chứng minh đúng hiện tại. |
| **Giá trị đang có hiệu lực** | Địa chỉ, hạng khách, trạng thái hợp đồng có valid time. | Lấy `updated_at` thay cho valid time có thể ghép nhầm lịch sử. |
| **Giá trị mới hơn trong các nguồn cùng thẩm quyền** | Chỉ khi có hợp đồng xác định **mới hơn thay thế cũ hơn** và revision/order đáng tin. | Hai nguồn đồng hạng nhưng mâu thuẫn không tự giải bằng giờ nhận. |
| **Giá trị đầy đủ hơn** | Địa chỉ có cấu phần xác nhận bổ sung, mô tả sản phẩm. | Chuỗi dài hơn không tự chính xác hơn; có thể thêm thông tin sai. |
| **Đồng thuận có điều kiện** | Nhiều nguồn **độc lập** cho cùng một giá trị và không có xung đột mạnh. | Dữ liệu có thể được đồng bộ/sao chép từ một gốc, tạo đồng thuận giả. |
| **Tính toán lại từ nguồn nghiệp vụ** | Số dư, điểm thưởng, tổng doanh thu từ sổ giao dịch/ledger. | Chọn một con số có sẵn bằng “mới nhất” có thể phá invariant. |
| **Human review / approved override** | Xung đột có hậu quả cao, nguồn không rõ hoặc cần phê duyệt. | Override không có expiry/owner có thể tồn tại vô hạn. |
| **Không chọn** | Thiếu bằng chứng, không có giá trị hợp lệ hoặc đã có lệnh xóa. | Gán giá trị giả sẽ che lỗi completeness và quyền dữ liệu. |

**Quy tắc tổng quát:** chọn theo **hợp đồng của thuộc tính**, không chọn theo “điểm cao nhất của cả dòng”. Nếu phải dùng scoring, score cũng cần bằng chứng, weight version, xử lý tie và ngưỡng review.

### 2.2. Ví dụ chính sách theo field cho PERSON

| Field canonical | Mục đích sử dụng | Chính sách minh họa |
| --- | --- | --- |
| `legal_name` | Chứng từ/hợp đồng | Ưu tiên nguồn identity/KYC được xác minh, sau đó nguồn CRM có bằng chứng. Tên hiển thị tự khai không được tự ghi đè. |
| `display_name` | Giao diện chào hỏi | Có thể ưu tiên tên người dùng tự chọn **nếu không vi phạm chính sách**, độc lập legal name. |
| `birth_date` | Kiểm tra theo ngày sinh | Ưu tiên bằng chứng được xác minh đúng thẩm quyền; hai DOB đã xác minh khác nhau → review. |
| `mobile_phone` | Liên hệ/SMS | Ưu tiên phone được xác minh quyền sử dụng, **còn hiệu lực**, theo loại liên hệ và consent. |
| `primary_email` | Liên hệ/email | Tách parsing, xác minh sở hữu, trạng thái unsubscribe/consent; không chọn email bị thu hồi. |
| `shipping_address` | Giao hàng | Chọn địa chỉ có hiệu lực cho **đơn hàng/điểm giao cụ thể**, không áp địa chỉ hiện tại cho đơn lịch sử. |
| `tax_identifier` | Thuế/pháp nhân | Nguồn registry có thẩm quyền; phải phân biệt PERSON/ORGANIZATION và quyền xử lý. |
| `loyalty_balance` | Điểm hiện hành | Tính từ transaction ledger đủ/duy nhất/đã đối soát; không chọn số “mới cập nhật”. |
| `marketing_consent` | Quyền sử dụng dữ liệu | Áp luật/chính sách consent và **thu hồi**; không phục hồi `TRUE` từ hồ sơ cũ. |

Đây là **chính sách đào tạo**, không phải quy tắc áp dụng mặc định cho mọi công ty. Owner nghiệp vụ cần xác nhận nguồn có thẩm quyền, ngưỡng, thời gian hiệu lực và quyền truy cập theo từng field.

### 2.3. Giá trị lâu đời không nhất thiết sai; giá trị mới nhất không nhất thiết đúng

Một DOB được xác minh năm 2022 có thể vẫn đúng vào năm 2026. Một điện thoại được xác minh năm 2022 có thể đã chuyển chủ. Vì thế **tuổi thông tin** chỉ có ý nghĩa khi field có yêu cầu freshness:

- `legal_name`: có thể ổn định, nhưng vẫn cần theo dõi bằng chứng thay đổi tên.
- `phone`: cần kiểm tra `verified_at` hoặc `ownership_valid_to` và deadline chính sách.
- `address`: cần loại `billing`, `shipping`, địa chỉ thường trú, thời điểm hiệu lực.
- `account_status`: cần sự kiện trạng thái và sequence/commit mới nhất đáng tin, không chỉ giờ hệ thống nhận.

Không tạo một `max_age_days` cố định cho mọi field, cũng không đánh đồng `source_updated_at` (lúc một bản ghi bất kỳ được sửa) với `field_verified_at`.

## 3. Chuẩn bị dữ liệu trước khi chọn giá trị

### 3.1. Ba lớp giá trị phải được lưu riêng

~~~text
raw_value         = "  NGUYỄN   THỊ  MAI "
canonical_value   = "Nguyễn Thị Mai"
comparison_key    = "nguyen thi mai"    # yếu, phục vụ tìm ứng viên
normalization_ver = "PERSON-NAME-v3"
~~~

- **Raw** là bằng chứng nguồn.
- **Canonical** là biểu diễn chuẩn theo data contract và field semantics.
- **Comparison/weak blocking key** có thể bỏ dấu/làm mất thông tin, **không được dùng làm giá trị đại diện** của tên pháp lý.

Nếu canonicalization thay đổi, phải version hóa và tái đánh giá; hai bản ghi “khớp weak key” không chứng minh các giá trị canonical giống nhau.

### 3.2. Phân loại trạng thái giá trị

| Trạng thái | Ví dụ | Có thể chọn tự động? |
| --- | --- | --- |
| `VALID` | DOB đủ ngày-tháng-năm và parse đúng, được nguồn cho phép dùng. | **Có thể**, còn tùy độ tin cậy, hiệu lực và policy. |
| `MISSING` | NULL hoặc không gửi thuộc tính. | **Không**; không dùng làm bằng chứng “hai người giống nhau”. |
| `PLACEHOLDER` | `"UNKNOWN"`, `"N/A"` theo registry của field/nguồn. | Không; không để placeholder thắng vì “cập nhật gần đây”. |
| `INVALID_FORMAT` | DOB `2026-02-30`, phone sai cấu trúc. | Không; chuyển rule validity. |
| `UNVERIFIED` | Email có cú pháp hợp lệ nhưng chưa xác nhận chủ sở hữu. | Chỉ khi policy cho phép, có mức tin cậy tương ứng. |
| `VERIFIED` | Phone/email có evidence xác minh còn hiệu lực. | Có thể chọn, **không bảo đảm đúng vô hạn**. |
| `REVOKED` | Số điện thoại bị báo không còn thuộc người dùng. | Không, trừ khi có xác minh mới độc lập. |
| `EXPLICITLY_CLEARED` | Chủ thể đã xóa số điện thoại theo thao tác hợp lệ. | **Không chọn lại giá trị cũ** chỉ vì thiếu dữ liệu mới. |
| `ERASURE_REQUIRED` | Có yêu cầu xóa/giới hạn xử lý đã được phê duyệt. | Phải tuân thủ luồng suppression/erasure riêng. |
| `CHECK_ERROR` | Không lấy được metadata nguồn, registry, snapshot. | Không PASS; cần retry/cách ly. |

**Thiếu dữ liệu khác bị xóa có chủ ý.** Trong nhiều ứng dụng, NULL có ít nhất ba ý nghĩa: *không biết*, *không áp dụng*, *người dùng đã yêu cầu xóa*. Gộp chúng thành một NULL rồi “điền ngược từ nguồn cũ” có thể vi phạm ý nghĩa nghiệp vụ và quyền riêng tư.

### 3.3. Field-specific validation

| Field | Kiểm tra cần có trước khi chấm điểm/chọn |
| --- | --- |
| Tên | Unicode NFC, khoảng trắng, chiều dài hợp đồng, không dùng weak key bỏ dấu làm canonical. |
| Ngày sinh | Parse `DATE` theo format nguồn, phân biệt `YEAR_ONLY` với full date; không tự thêm 01/01. |
| Email | Domain/cú pháp theo validator, trạng thái xác minh và quyền liên hệ; không mặc định bỏ `+tag` của mọi nhà cung cấp. |
| Phone | Parse theo E.164 và quốc gia có căn cứ, verification/time window, trạng thái tái cấp/thu hồi. |
| Địa chỉ | Kiểu `billing/shipping/legal`, quốc gia, từng thành phần, valid time và đơn vị nghiệp vụ. |
| Mã số định danh | Namespace, độ dài, checksum nếu áp dụng, nguồn cấp, quyền truy cập/khả năng tái sử dụng. |
| Số dư/tổng điểm | Định nghĩa tính toán, ledger kỳ vọng, trạng thái giao dịch và version. |

**Hợp lệ về định dạng không đồng nghĩa chính xác**: email có `@` và phone đúng E.164 có thể không còn thuộc người đó. Mỗi nguồn phải cung cấp thông tin xác minh/hiệu lực để lựa chọn có căn cứ.

## 4. Quy tắc thứ tự ưu tiên có thể giải thích

### 4.1. Chốt một hàm quyết định cho từng field

Với một thực thể \(e\), trường \(f\) và mốc đánh giá \(t\), đặt \(C(e,f,t)\) là các giá trị ứng viên đã qua điều kiện:

\[
\begin{aligned}
C(e,f,t)=\{c: {}&
\operatorname{memberConfirmed}(c,e)\\
&\land \operatorname{validForField}(c,f)\\
&\land \operatorname{permittedSource}(c,f)\\
&\land \operatorname{validAt}(c,t)\\
&\land \operatorname{recordedAsOf}(c,t)\\
&\land \operatorname{verificationRequirementsMet}(c,f,t)\}.
\end{aligned}
\]

Mỗi ứng viên có **authority rank** \(r(c,f)\) do owner phê duyệt: số **nhỏ hơn** có ưu tiên **cao hơn**.

\[
r_\min=\min_{c\in C(e,f,t)}r(c,f),
\quad
T=\{c\in C(e,f,t):r(c,f)=r_\min\}.
\]

Khi đó:

1. **Không có ứng viên:** `NO_ELIGIBLE_VALUE`, không tự bịa giá trị.
2. **Các ứng viên đồng hạng cao nhất có một canonical value:** `SELECTED`. Chọn một bằng chứng đại diện theo thứ tự **xác định và có version**, giữ toàn bộ nguồn đồng thuận.
3. **Có từ hai canonical value khác nhau ở hạng cao nhất:** `CONFLICT_REVIEW`. Không dùng ngày cập nhật gần nhất để âm thầm giải quyết.
4. **Có lệnh suppression/erasure hợp lệ:** áp **`SUPPRESSED` trước** mọi lựa chọn; không điền lại từ bản cũ.
5. **Có lỗi snapshot/registry:** `CHECK_ERROR`, không thay bằng danh sách ứng viên rỗng.

Đây là **một chính sách thận trọng** để giảng dạy, không phải luật rằng mọi sự khác nhau đều phải review. Hệ thống có thể cho phép nguồn ưu tiên tuyệt đối hoặc tie-break theo **source revision** khi có hợp đồng rõ; phải ghi nguyên nhân và kiểm thử.

### 4.2. “Giá trị mới nhất” cần định nghĩa được “mới”

| Mốc thời gian | Điều nó đo | Có tự phù hợp chọn survivorship? |
| --- | --- | --- |
| `source_updated_at` | Khi record nguồn được sửa (có thể do một field khác). | **Không**, nếu không biết field nào thay đổi. |
| `attribute_effective_from` | Khi giá trị thuộc tính bắt đầu có hiệu lực nghiệp vụ. | Thường quan trọng với address/status. |
| `verified_at` | Khi xác minh giá trị/quyền sử dụng. | Quan trọng với phone/email, có thể cần giới hạn tuổi xác minh. |
| `recorded_at` | Khi kho/mastering nhận được thông tin. | Dùng để tái hiện `as_of`, **không phải** chứng minh giá trị đúng hơn. |
| `event_at` | Khi sự kiện nghiệp vụ xảy ra. | Cần đồng hồ/zone có căn cứ, không thay bằng ingest time. |
| `as_of` | Mốc dữ liệu được phép dùng để ra quyết định. | Phải nhất quán trên cùng lượt đánh giá. |

**Không dùng `MAX(source_updated_at)` làm chuẩn cho toàn bộ field**, nhất là khi hai nguồn không đồng bộ đồng hồ hoặc có backfill. Một bản ghi được nạp hôm nay có thể mô tả địa chỉ đã hết hiệu lực năm ngoái.

### 4.3. Thứ tự deterministic nhưng không làm biến mất conflict

Khi **hai nguồn đồng hạng cùng canonical value**, có thể chọn **observation ID nhỏ nhất** hoặc **bản ghi recorded mới nhất** làm tham chiếu *representative evidence*. Điều này **chỉ** quyết định một khóa provenance, vì **giá trị đã thống nhất**.

Khi **hai nguồn đồng hạng khác canonical value**, việc chọn bản mới hơn làm selected value là **quy tắc giải quyết xung đột mới**, không phải một tie-break vô hại. Chỉ áp dụng khi có hợp đồng như “nguồn X phát revision tăng đơn điệu và revision mới thay thế cũ”, kèm điều kiện version/valid time.

### 4.4. Khi nào có thể dùng quy tắc “ưu tiên giá trị không rỗng”?

Nếu nguồn mạnh nhất **không có** thông tin được phép dùng, một nguồn thấp hơn có thể cung cấp giá trị thay thế. Nhưng phải phân biệt:

- Nguồn mạnh nhất **MISSING**: có thể fallback theo policy.
- Nguồn mạnh nhất **UNVERIFIED**: có thể fallback nếu yêu cầu phải verified.
- Nguồn mạnh nhất **EXPLICITLY_CLEARED/ERASURE_REQUIRED**: **không** fallback để phục hồi giá trị đã bị xóa.
- Nguồn mạnh nhất **CHECK_ERROR**: không được giả định MISSING rồi fallback nếu hợp đồng yêu cầu nguồn đó phải sẵn sàng.

## 5. Ví dụ xuyên suốt: một thực thể, nhiều field, nhiều nguồn

Các bản ghi sau đã được đối sánh thành `entity_id=E-100` trong **tenant A**, với bằng chứng `CONFIRMED_LINK` ở snapshot `ER-SNAP-20261205`. Đây là dữ liệu học tập, không phải thông tin cá nhân thật.

### 5.1. Dữ liệu từ ba nguồn

| Nguồn / record | legal_name | phone | email | shipping_address |
| --- | --- | --- | --- | --- |
| CRM / C-017 | Nguyễn Thị Mai — **KYC verified** | `+84901111222` — verified **2024** | `mai.old@example.test` — verified | `12 Đường A` — hiệu lực đến 30/11 |
| APP / U-552 | Nguyen Thi Mai — tự khai | `+84903334444` — verified **25/11/2026** | `mai.new@example.test` — verified | `58 Đường B` — hiệu lực từ 01/12 |
| SUPPORT / S-443 | Mai Nguyễn — từ yêu cầu hỗ trợ | Số cũ không xác minh | Email từ ticket chưa xác minh | Không có |

Đánh giá tại `as_of=05/12/2026 12:00+07`, với chính sách minh họa:

| Field | Chính sách | Kết quả hợp lý |
| --- | --- | --- |
| `legal_name` | CRM/KYC ưu tiên cao nhất; phải có chứng cứ. | **Nguyễn Thị Mai** từ CRM. |
| `mobile_phone` | Chỉ xét phone verified trong **180 ngày**, còn hiệu lực. | **`+84903334444`** từ APP nếu consent/verification hợp lệ. |
| `shipping_address` | Đúng kiểu địa chỉ, hiệu lực tại `as_of`. | **`58 Đường B`** từ APP; không áp ngược lên đơn cũ. |
| `primary_email` | Nếu hai nguồn verified **cùng authority rank** và khác giá trị, cần kiểm tra supersession. | **CONFLICT_REVIEW** nếu chưa biết email nào thay thế email nào. |
| `birth_date` | Hai nguồn cùng thẩm quyền nhưng ngày sinh khác. | **CONFLICT_REVIEW**; không chọn ngày cập nhật sau. |
| `loyalty_balance` | Phải tính lại từ sổ giao dịch đã đối soát. | **DERIVED_PENDING/COMPUTED**, không lấy nguyên số từ một record. |

**Một golden record có thể chỉ chọn được ba field và còn hai field review.** Không nhất thiết “chọn được tất cả” mới có thể lưu thực thể, nhưng điểm dùng cần biết field nào đã đủ điều kiện.

### 5.2. Vì sao không sao chép toàn bộ dòng APP?

APP có thể vừa xác minh phone mới nhất và cập nhật địa chỉ, nhưng tên hiển thị APP là dữ liệu tự khai. Chọn APP làm “record thắng” sẽ đánh mất **legal_name đã xác minh ở CRM**. Chọn CRM làm record thắng lại có thể gửi SMS đến **phone từ 2024** và giao hàng sai địa chỉ.

Giải pháp là chọn **theo từng field** và lưu metadata:

~~~text
entity_id                  = E-100
field_name                 = mobile_phone
selected_value             = +84903334444
source_system              = APP
source_record_id           = U-552
source_observation_id      = 8103
verification_evidence_ref  = secured:verify/...
valid_from                 = 2026-11-25T00:00:00+07:00
as_of                      = 2026-12-05T12:00:00+07:00
source_snapshot_id         = ER-SNAP-20261205
survivorship_policy_ver    = SV-v1
normalization_version      = PHONE-E164-v2
selection_state            = SELECTED
~~~

Trong thực tế, **không đưa điện thoại/email và mã xác minh đầy đủ vào log vận hành công khai**; ví dụ trên chỉ cho thấy cấu trúc. Kết quả production cần phân quyền, token hóa/che giá trị khi phù hợp.

## 6. Xung đột không chỉ là “hai chuỗi không giống nhau”

### 6.1. So canonical values theo đúng nghĩa

| Hai giá trị | Đánh giá |
| --- | --- |
| `" NGUYỄN  THỊ  MAI "` và `"Nguyễn Thị Mai"` | Có thể cùng canonical name sau NFC/khoảng trắng, **nếu** transform đã duyệt. |
| `"Nguyen Thi Mai"` và `"Nguyễn Thị Mai"` | Weak key có thể giống, nhưng tên pháp lý **không nên coi tự động đồng nhất chỉ do bỏ dấu**. |
| `0903334444` và `+84903334444` | Có thể cùng số E.164 khi có country hint và parse đã xác minh. |
| `mai+shop@example.test` và `mai@example.test` | Không mặc định cùng email; quy tắc alias là **provider-specific**. |
| `1993-05-12` và `1993-12-05` | Ngày sinh khác theo ISO; có thể do đảo ngày/tháng, phải điều tra. |
| `58 Đường B` shipping và `12 Đường A` billing | Khác **loại địa chỉ**, chưa chắc là xung đột. |
| Số điện thoại NULL ở một nguồn, có số ở nguồn khác | **Thiếu** không phải “khác” hay “được đồng ý phục hồi”. |

### 6.2. Xung đột thuộc tính và xung đột danh tính

**Attribute conflict:** hai record đã xác nhận là cùng người nhưng một field có giá trị khác. Có thể do thay đổi thời gian, nhập sai, alias hoặc nguồn thiếu cập nhật.

**Identity conflict:** hai record tưởng cùng người nhưng bằng chứng mới chứng minh có thể **khác người**. Khi đó không nên tiếp tục chọn field thắng để tạo golden record, mà phải **tạm dừng/hủy liên kết** và xem xét split.

Ví dụ hai mã định danh độc lập, được cấp bởi nguồn thẩm quyền, mâu thuẫn với một `entity_id` có thể yêu cầu `IDENTITY_REVIEW`, chứ không chỉ chọn một mã “giống quy tắc” rồi bỏ qua mã còn lại.

### 6.3. Đồng thuận không chứng minh độc lập

Ba hệ thống có cùng DOB chưa chắc là ba bằng chứng độc lập: APP và SUPPORT có thể đều sao chép từ CRM. Nếu dùng majority vote mà không theo **data lineage**, một lỗi nhập trong CRM sẽ thành “3/3 nguồn đồng ý”.

Muốn dùng đồng thuận, cần biết nguồn nào **cấp thông tin**, nguồn nào **đồng bộ**, bằng chứng đã xác minh khi nào, có mâu thuẫn mạnh hay không, và trọng số/độc lập được đánh giá thế nào.

## 7. Mô hình dữ liệu và chính sách minh họa

Các truy vấn PostgreSQL ở phần sau giả định mô hình:

~~~text
entity_memberships (
    tenant_id TEXT,
    entity_id TEXT,
    source_system TEXT,
    source_record_id TEXT,
    source_snapshot_id TEXT,
    membership_state TEXT          -- CONFIRMED / REVIEW / REJECTED
)

source_attribute_values (
    observation_id BIGINT,         -- duy nhất, bất biến
    tenant_id TEXT,
    source_system TEXT,
    source_record_id TEXT,
    source_snapshot_id TEXT,
    field_name TEXT,
    raw_value TEXT,                -- kho có phân quyền
    canonical_value TEXT,
    value_state TEXT,              -- VALID / MISSING / INVALID / ...
    verification_state TEXT,       -- VERIFIED / UNVERIFIED / REVOKED
    verified_at TIMESTAMPTZ,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,          -- NULL: cận trên mở theo hợp đồng
    recorded_at TIMESTAMPTZ,
    normalization_version TEXT
)

field_source_policy (
    tenant_id TEXT,
    field_name TEXT,
    source_system TEXT,
    policy_version TEXT,
    authority_rank INTEGER,       -- số nhỏ hơn được ưu tiên
    require_verified BOOLEAN,
    max_verified_age_days INTEGER, -- NULL: không áp giới hạn
    normalization_version TEXT
)

field_suppressions (
    tenant_id TEXT,
    entity_id TEXT,
    field_name TEXT,
    source_snapshot_id TEXT,
    action_state TEXT,            -- SUPPRESS_APPROVED / ...
    effective_from TIMESTAMPTZ,
    effective_to TIMESTAMPTZ,
    recorded_at TIMESTAMPTZ
)
~~~

**Giả định về dữ liệu:**

1. `entity_memberships` chỉ chứa quan hệ ở **snapshot đã chốt**; cùng `(tenant, source, source_record, snapshot)` không được trỏ hai `entity_id` khác nhau. Phải kiểm tra uniqueness và link quality riêng.
2. `source_attribute_values` lưu bản quan sát/phiên bản thuộc tính; `observation_id` là duy nhất. Giá trị `canonical_value` tuân thủ **normalization_version** của đúng field.
3. `valid_from/valid_to` là **valid time nghiệp vụ**, khoảng **[start,end)**; `recorded_at` là lúc hệ thống ghi nhận. Ở ví dụ này không có `recorded_to`; để tái lập snapshot quá khứ chính xác phải dùng **snapshot bất biến** với ID được cố định, không lấy bảng current tùy lúc.
4. `field_source_policy` do Data Owner duyệt và có **một dòng policy** cho mỗi `(tenant, field, source, policy_version)`.
5. Với field cần verification, `verified_at` phải có căn cứ, **không nằm trong tương lai so với `as_of`** và có thể bị giới hạn tuổi theo policy.
6. `field_suppressions` chỉ chứa **hành động đã được duyệt và có hiệu lực**, không phải mọi NULL của nguồn. Hệ thống production cần lưu cả **thời gian ghi nhận kết thúc, thu hồi quyết định và lịch sử phê duyệt** khi yêu cầu tái lập bitemporal đầy đủ.
7. Những field nhạy cảm như consent, legal ID hay ledger balance có thể cần **bộ xử lý chuyên biệt ngoài rule chọn TEXT chung**. Không dùng SQL tổng quát để thay nghĩa pháp lý của chúng.

### 7.1. Ba phiên bản phải tách biệt

| Version | Quyết định |
| --- | --- |
| `source_snapshot_id` | Những bản ghi/quan hệ **đã biết tại đợt đánh giá** nào. |
| `normalization_version` | Hai giá trị raw được đưa về canonical **theo phép biến đổi nào**. |
| `policy_version` | Nguồn nào ưu tiên, verification/freshness và tie được xử lý **theo quy tắc nào**. |

Nếu chỉ lưu `entity_id + golden_value`, không thể giải thích tại sao hôm qua là số điện thoại A, hôm nay là B.

### 7.2. Cần xử lý trường không nằm trong policy

Một field không có dòng trong `field_source_policy` là **POLICY_MISSING/CHECK_ERROR**, không đơn giản là `NO_ELIGIBLE_VALUE`. Field đang bị suppression phải được xử lý trước selection. Khi một nguồn có lỗi kết nối, **không tạo kết quả mới** từ một tập nguồn khuyết mà vẫn gọi là đầy đủ.

## 8. PostgreSQL: profiling ứng viên và kiểm tra contract

### 8.1. Đo số lượng theo trạng thái và nguồn

~~~sql
SELECT
    tenant_id, source_system, field_name,
    COUNT(*) AS attribute_observations,
    COUNT(*) FILTER (
        WHERE value_state = 'VALID'
          AND canonical_value IS NOT NULL
          AND BTRIM(canonical_value) <> ''
    ) AS valid_nonempty_values,
    COUNT(*) FILTER (
        WHERE value_state = 'MISSING'
    ) AS missing_values,
    COUNT(*) FILTER (
        WHERE value_state IN ('PLACEHOLDER','INVALID_FORMAT')
    ) AS invalid_or_placeholder,
    COUNT(*) FILTER (
        WHERE verification_state = 'VERIFIED'
    ) AS verified_observations,
    COUNT(*) FILTER (
        WHERE verification_state = 'REVOKED'
    ) AS revoked_observations,
    COUNT(DISTINCT canonical_value) AS distinct_canonical_values
FROM source_attribute_values
WHERE source_snapshot_id = 'ER-SNAP-20261205'
GROUP BY tenant_id, source_system, field_name
ORDER BY tenant_id, field_name, attribute_observations DESC;
~~~

**Lưu ý:** `COUNT(DISTINCT canonical_value)` bỏ qua NULL; không dùng nó thay cho đếm thiếu dữ liệu. Kết quả trên là số **observation**, chưa phải số entity hoặc số giá trị được chọn. Một record có nhiều revision có thể sinh nhiều observation nếu chưa lọc đúng snapshot/valid time.

### 8.2. Kiểm tra một record nguồn có bị ghép vào nhiều entity

~~~sql
SELECT
    tenant_id, source_system, source_record_id,
    COUNT(DISTINCT entity_id) AS confirmed_entities,
    COUNT(*) AS membership_rows
FROM entity_memberships
WHERE source_snapshot_id = 'ER-SNAP-20261205'
  AND membership_state = 'CONFIRMED'
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(DISTINCT entity_id) > 1
    OR COUNT(*) > 1
ORDER BY confirmed_entities DESC, membership_rows DESC;
~~~

Nếu cùng một record bị gắn với hai `entity_id` trong cùng snapshot, không được phát hành golden record từ các nhóm này trước khi xác minh **định danh**. Điều này có thể dẫn đến lộ liên hệ giữa hai người hoặc nhân đôi dữ liệu.

### 8.3. Kiểm tra policy bị trùng/hỏng

~~~sql
SELECT
    tenant_id, field_name, source_system, policy_version,
    COUNT(*) AS policy_rows,
    COUNT(*) FILTER (
        WHERE authority_rank IS NULL OR authority_rank < 1
           OR require_verified IS NULL
           OR normalization_version IS NULL
           OR BTRIM(normalization_version) = ''
           OR max_verified_age_days < 0
    ) AS invalid_policy_rows
FROM field_source_policy
WHERE policy_version = 'SV-v1'
GROUP BY tenant_id, field_name, source_system, policy_version
HAVING COUNT(*) > 1
    OR COUNT(*) FILTER (
        WHERE authority_rank IS NULL OR authority_rank < 1
           OR require_verified IS NULL
           OR normalization_version IS NULL
           OR BTRIM(normalization_version) = ''
           OR max_verified_age_days < 0
    ) > 0;
~~~

Một policy trùng có thể **nhân đôi các candidate row** khi JOIN, làm sai số bằng chứng. Trong sản xuất phải có **ràng buộc duy nhất** cho `(tenant_id,field_name,source_system,policy_version)` và ràng buộc NOT NULL/giá trị hợp lệ, không trông chờ truy vấn profiling mãi.

## 9. PostgreSQL: chọn giá trị theo policy và chặn conflict

### 9.1. Quy tắc của ví dụ

Đặt:

~~~text
source_snapshot_id = ER-SNAP-20261205
survivorship_rule   = SV-v1
as_of               = 2026-12-05 12:00:00+07
~~~

Các ứng viên hợp lệ phải:

- Thuộc **member CONFIRMED** ở đúng snapshot và tenant.
- Có canonical value **VALID và không rỗng** theo đúng normalization version của policy.
- Được ghi nhận **không sau as-of** và thuộc khoảng valid-time ở `as_of`.
- Không bị thu hồi verification; với field yêu cầu xác minh, trạng thái phải VERIFIED và `verified_at` còn trong giới hạn tuổi.
- Có source được phép qua field policy.

Nếu có suppression được duyệt cho entity/field tại as-of, kết quả phải là **SUPPRESSED** trước bất kỳ candidate nào. Nếu không có ứng viên, trả `NO_ELIGIBLE_VALUE`; nếu hai canonical value khác nhau đồng hạng cao nhất, trả `CONFLICT_REVIEW`.

### 9.2. SQL tính kết quả mà không dùng last-write-wins

~~~sql
WITH params AS (
    SELECT
        'ER-SNAP-20261205'::text AS snapshot_id,
        'SV-v1'::text AS policy_version,
        TIMESTAMPTZ '2026-12-05 12:00:00+07' AS as_of
),
entities AS (
    SELECT DISTINCT m.tenant_id, m.entity_id
    FROM entity_memberships AS m
    CROSS JOIN params AS x
    WHERE m.source_snapshot_id = x.snapshot_id
      AND m.membership_state = 'CONFIRMED'
),
fields AS (
    SELECT DISTINCT p.tenant_id, p.field_name
    FROM field_source_policy AS p
    CROSS JOIN params AS x
    WHERE p.policy_version = x.policy_version
),
suppressed AS (
    SELECT DISTINCT
        s.tenant_id, s.entity_id, s.field_name
    FROM field_suppressions AS s
    CROSS JOIN params AS x
    WHERE s.source_snapshot_id = x.snapshot_id
      AND s.action_state = 'SUPPRESS_APPROVED'
      AND s.recorded_at <= x.as_of
      AND s.effective_from <= x.as_of
      AND (s.effective_to IS NULL
           OR x.as_of < s.effective_to)
),
eligible AS (
    SELECT
        m.tenant_id, m.entity_id, a.field_name,
        a.canonical_value,
        a.observation_id, a.source_system,
        a.recorded_at, p.authority_rank
    FROM entity_memberships AS m
    JOIN source_attribute_values AS a
      ON a.tenant_id = m.tenant_id
     AND a.source_system = m.source_system
     AND a.source_record_id = m.source_record_id
     AND a.source_snapshot_id = m.source_snapshot_id
    JOIN field_source_policy AS p
      ON p.tenant_id = a.tenant_id
     AND p.field_name = a.field_name
     AND p.source_system = a.source_system
     AND p.normalization_version = a.normalization_version
    LEFT JOIN suppressed AS suppression
      ON suppression.tenant_id = m.tenant_id
     AND suppression.entity_id = m.entity_id
     AND suppression.field_name = a.field_name
    CROSS JOIN params AS x
    WHERE m.source_snapshot_id = x.snapshot_id
      AND m.membership_state = 'CONFIRMED'
      AND p.policy_version = x.policy_version
      AND suppression.entity_id IS NULL
      AND p.authority_rank >= 1
      AND p.require_verified IS NOT NULL
      AND a.value_state = 'VALID'
      AND a.canonical_value IS NOT NULL
      AND BTRIM(a.canonical_value) <> ''
      AND a.recorded_at IS NOT NULL
      AND a.recorded_at <= x.as_of
      AND a.valid_from IS NOT NULL
      AND a.valid_from <= x.as_of
      AND (a.valid_to IS NULL OR x.as_of < a.valid_to)
      AND a.verification_state IN ('VERIFIED', 'UNVERIFIED')
      AND (
          p.require_verified = FALSE
          OR (
              a.verification_state = 'VERIFIED'
              AND a.verified_at IS NOT NULL
              AND a.verified_at <= x.as_of
              AND (
                  p.max_verified_age_days IS NULL
                  OR a.verified_at >=
                     x.as_of -
                     MAKE_INTERVAL(days => p.max_verified_age_days)
              )
          )
      )
),
ranked AS (
    SELECT
        e.*,
        MIN(authority_rank) OVER (
            PARTITION BY tenant_id, entity_id, field_name
        ) AS best_authority_rank
    FROM eligible AS e
),
top_candidates AS (
    SELECT *
    FROM ranked
    WHERE authority_rank = best_authority_rank
),
top_summary AS (
    SELECT
        tenant_id, entity_id, field_name,
        COUNT(*) AS supporting_observations,
        COUNT(DISTINCT canonical_value) AS distinct_top_values,
        ARRAY_AGG(observation_id ORDER BY observation_id)
            AS evidence_ids
    FROM top_candidates
    GROUP BY tenant_id, entity_id, field_name
),
preferred_evidence AS (
    SELECT
        t.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, entity_id, field_name
            ORDER BY recorded_at DESC, observation_id DESC
        ) AS evidence_rank
    FROM top_candidates AS t
)
SELECT
    e.tenant_id, e.entity_id, f.field_name,
    CASE
        WHEN s.entity_id IS NOT NULL
            THEN 'SUPPRESSED'
        WHEN t.entity_id IS NULL
            THEN 'NO_ELIGIBLE_VALUE'
        WHEN t.distinct_top_values > 1
            THEN 'CONFLICT_REVIEW'
        ELSE 'SELECTED'
    END AS selection_state,
    CASE
        WHEN s.entity_id IS NULL AND t.distinct_top_values = 1
            THEN w.canonical_value
        ELSE NULL
    END AS selected_value,
    CASE
        WHEN s.entity_id IS NULL AND t.distinct_top_values = 1
            THEN w.observation_id
        ELSE NULL
    END AS chosen_observation_id,
    CASE
        WHEN s.entity_id IS NULL AND t.distinct_top_values = 1
            THEN w.source_system
        ELSE NULL
    END AS chosen_source_system,
    CASE WHEN s.entity_id IS NULL
         THEN t.supporting_observations
         ELSE NULL END AS supporting_observations,
    CASE WHEN s.entity_id IS NULL
         THEN t.distinct_top_values
         ELSE NULL END AS distinct_top_values,
    CASE WHEN s.entity_id IS NULL
         THEN t.evidence_ids
         ELSE NULL END AS evidence_ids
FROM entities AS e
JOIN fields AS f
  ON f.tenant_id = e.tenant_id
LEFT JOIN suppressed AS s
  ON s.tenant_id = e.tenant_id
 AND s.entity_id = e.entity_id
 AND s.field_name = f.field_name
LEFT JOIN top_summary AS t
  ON t.tenant_id = e.tenant_id
 AND t.entity_id = e.entity_id
 AND t.field_name = f.field_name
LEFT JOIN preferred_evidence AS w
  ON w.tenant_id = e.tenant_id
 AND w.entity_id = e.entity_id
 AND w.field_name = f.field_name
 AND w.evidence_rank = 1
ORDER BY e.tenant_id, e.entity_id, f.field_name;
~~~

**Đọc kết quả chính xác:**

1. `entities` chốt các nhóm đã được link. `fields` là những field có policy ở `SV-v1`. Một field bắt buộc nhưng **không có policy** phải được phát hiện bởi rule completeness của registry **ngoài truy vấn này**.
2. `eligible` lọc theo **source scope, normalization version, valid time, recorded time, verification/freshness**. Một bản ghi nhập hôm nay nhưng hết hiệu lực hôm qua không tự thắng.
3. `MIN(authority_rank)` chọn hạng nguồn cao nhất. Trong cùng hạng, `COUNT(DISTINCT canonical_value)` kiểm tra liệu thật sự có **một** giá trị hay nhiều giá trị khác nhau.
4. `ROW_NUMBER()` chọn **một bằng chứng đại diện** trong những ứng viên cùng hạng. **Nó không được dùng để giải quyết xung đột**, vì giá trị chỉ được xuất khi `distinct_top_values=1`.
5. `SUPPRESSED` được kiểm tra **trước** mọi chọn lựa; **selected_value=NULL**. CTE `eligible` loại sớm các field đã suppression khỏi tập chấm điểm; các evidence ID cũng không được đưa vào output thường. Với yêu cầu xóa/giới hạn xử lý, tầng bảo mật phải thực thi quyền truy cập và chính sách hủy dữ liệu ở điểm đọc/ghi, không chỉ dựa vào `SELECT` cuối.
6. `NO_ELIGIBLE_VALUE` không đồng nghĩa nguồn đã thực sự không có dữ liệu: còn có thể do thiếu verification, hết hạn, sai normalization version, thiếu snapshot hoặc dữ liệu không đúng valid-time. Cần báo lý do loại và coverage để điều tra.
7. `CONFLICT_REVIEW` không có `selected_value`. Không được ghép thêm `COALESCE(w.canonical_value,'')` làm giá trị “tạm đúng”.
8. `evidence_ids` chứa các ID để audit **trong kho được phân quyền**; với field nhạy cảm, đừng phát những giá trị hoặc evidence này qua API/log công khai.

**Giới hạn thiết kế cần biết:**

- Query này giả định **membership snapshot, policy và registry suppression đã đầy đủ**. Nếu không thể đọc được một nguồn bắt buộc, hệ thống cần trả `CHECK_ERROR`; không dùng một kết quả `NO_ELIGIBLE_VALUE` trông bình thường.
- `recorded_at` ở ví dụ là thời điểm quan sát và điều kiện `<= as_of`; **không** tự tái lập correction đã bị ghi đè nếu không có snapshot bất biến hoặc lịch sử recorded time đầy đủ.
- Với field `require_verified=FALSE`, query không sử dụng verification freshness để xếp hạng; đó là **quyết định của policy**. Dòng có `verification_state='VERIFIED'` nhưng `verified_at` nằm trong tương lai cũng cần được rule validity riêng bắt lỗi.
- Giá trị `REVOKED` bị loại, nhưng **explicit clear/erasure** phải được điều khiển bởi `field_suppressions`/luồng quyền dữ liệu riêng. Không cho rằng một quan sát `NULL` có thể diễn giải đầy đủ mọi loại xóa.
- Những nguồn ở cùng hạng có thể đưa ra **nhiều revision của một field**. Nếu snapshot chưa được chốt đúng, conflict có thể do hai phiên bản valid time cùng chồng; cần kiểm tra lịch sử nguồn trước khi review thủ công.
- Ngày/giờ valid time được so như `TIMESTAMPTZ`. Trường ngày sinh nên là `DATE` và không bị đưa qua phép chuyển múi giờ tùy tiện.
- Query dùng canonical text nên chỉ thích hợp với **field có biểu diễn canonical so sánh bằng text**. Tài khoản số dư, danh sách liên hệ nhiều giá trị, consent và định danh nhạy cảm có policy/kiểu riêng.

### 9.3. Chỉ số chọn được giá trị cần có mẫu số

Giả sử kết quả ở 9.2 được ghi vào bảng kết quả có cột `tenant_id`, `field_name`, `selection_state`, `snapshot_id`, `policy_version`. Một phép tổng hợp:

~~~sql
SELECT
    tenant_id, field_name,
    COUNT(*) AS evaluated_entity_fields,
    COUNT(*) FILTER (
        WHERE selection_state = 'SELECTED'
    ) AS selected,
    COUNT(*) FILTER (
        WHERE selection_state = 'CONFLICT_REVIEW'
    ) AS conflicts,
    COUNT(*) FILTER (
        WHERE selection_state = 'NO_ELIGIBLE_VALUE'
    ) AS no_eligible,
    COUNT(*) FILTER (
        WHERE selection_state = 'SUPPRESSED'
    ) AS suppressed,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE selection_state = 'SELECTED'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE selection_state <> 'SUPPRESSED'
            ), 0
        ), 2
    ) AS selection_rate_on_permitted_fields
FROM golden_field_decisions
WHERE snapshot_id = 'ER-SNAP-20261205'
  AND policy_version = 'SV-v1'
GROUP BY tenant_id, field_name
ORDER BY evaluated_entity_fields DESC;
~~~

**Giải thích mẫu số:** `SUPPRESSED` được loại khỏi **tập field được phép công bố**, không phải “thiếu dữ liệu cần tự lấp”. Dù vậy, dashboard vẫn phải hiển thị số suppressed riêng, và các yêu cầu pháp lý về **hủy xử lý/xóa** có thể khiến không được lưu giá trị trong bảng golden hay audit phổ thông.

**Không** loại `CONFLICT_REVIEW` hoặc `NO_ELIGIBLE_VALUE` khỏi mẫu số rồi gọi số còn lại là 100% golden record hoàn chỉnh. Khi số quan sát bằng 0, tỷ lệ `NULL` là “không xác định”, không phải 100%.

## 10. Lưu kết quả golden field để có thể tái lập và hoàn tác

### 10.1. Mô hình lưu decision theo version

~~~sql
CREATE TABLE golden_field_decisions (
    tenant_id TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    as_of TIMESTAMPTZ NOT NULL,
    selection_state TEXT NOT NULL CHECK (
        selection_state IN (
            'SELECTED', 'NO_ELIGIBLE_VALUE',
            'CONFLICT_REVIEW', 'SUPPRESSED',
            'CHECK_ERROR', 'REVIEW_PENDING'
        )
    ),
    selected_value TEXT,
    chosen_observation_id BIGINT,
    decision_reason TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, entity_id, field_name,
        snapshot_id, policy_version
    ),
    CONSTRAINT chk_selected_payload CHECK (
        (
            selection_state = 'SELECTED'
            AND selected_value IS NOT NULL
            AND chosen_observation_id IS NOT NULL
        )
        OR (
            selection_state <> 'SELECTED'
            AND selected_value IS NULL
            AND chosen_observation_id IS NULL
        )
    )
);
~~~

**Đây là schema giảng dạy.** Trong hệ thống thật, không nên lưu tất cả PII nhạy cảm dưới dạng `TEXT` tự do ở một bảng rộng, không có chính sách mã hóa/phân quyền. Có thể lưu **tham chiếu giá trị vào kho bảo mật** hoặc bảng theo field/type có kiểm soát; `selected_value` chỉ là minh họa.

### 10.2. Dấu vết chọn giá trị cần có gì?

Một decision trace đủ để kiểm toán:

~~~text
entity_id / identity_cluster_version
field_name / usage_context
source_snapshot_id / as_of
policy_id / policy_version
normalization_version / source_data_contract
candidate_observation_refs / eliminated_reason_codes
source_authority_rank / verification_evidence_ref
selected_observation_ref (nếu SELECTED)
selection_state / decision_reason / conflict_reason
reviewer / approved_at / override_expiry (nếu có)
evaluated_at / downstream_publish_version
~~~

Khi đổi rule, nên tạo **snapshot/decision version mới**, đối soát trước/sau và công bố thay đổi theo quy trình. Không ghi đè lịch sử khiến không thể giải thích vì sao khách từng nhận email ở địa chỉ cũ.

### 10.3. Bảo vệ chống tranh chấp và race condition

Nếu đồng thời có hai job:

1. Job A chọn phone từ APP.
2. Job B nhận sự kiện thu hồi phone APP.
3. Job A ghi golden phone vào serving store **sau** khi lệnh thu hồi đã được chấp nhận.

Phải có **version/transaction/optimistic concurrency** và quyền kiểm tra suppression tại điểm publish. Một phép `SELECT` đúng lúc 10:00 không bảo đảm giá trị còn được phép publish lúc 10:05.

Cần phân biệt:

- **Source update** làm thay đổi field.
- **Revocation/consent/erasure** có ưu tiên riêng.
- **Matching correction** làm thay đổi thành viên `entity_id`.
- **Policy upgrade** làm thay đổi nguồn ưu tiên.

Một sự kiện trong bốn loại trên có thể kích hoạt **recompute và chặn publish** cho những field liên quan.

### 10.4. Không tự coi golden field là bản sao mới nhất của master

Một bản ghi master có thể là **materialized view** của các field đã chọn, nhưng phải giữ trạng thái từng field. Ví dụ:

~~~text
E-100:
  legal_name:
    value = Nguyễn Thị Mai
    state = SELECTED
  mobile_phone:
    value = +84903334444
    state = SELECTED
  birth_date:
    value = NULL
    state = CONFLICT_REVIEW
  marketing_consent:
    value = NULL
    state = SUPPRESSED
~~~

Trong serving API cần nêu field nào **không khả dụng** hoặc **không được phép sử dụng**, thay vì trả một cấu trúc thiếu metadata rồi khiến downstream ngầm `COALESCE` từ nguồn khác.

## 11. Java 17+: bộ chọn có ngưỡng xác minh và conflict

Ví dụ Java sau nhận **các quan sát đã được phép dùng ở một entity + field + snapshot**, cùng policy theo nguồn. Nó kiểm tra khoảng hiệu lực, thời điểm ghi nhận và verification freshness, sau đó chọn theo authority rank.

Mục đích chính là minh họa **điều kiện đủ và trạng thái quyết định**. Bộ nhớ Java không thay thế cơ sở dữ liệu/khóa bền vững, ràng buộc privacy và cơ chế concurrency của production.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

enum ValueState {
    VALID, MISSING, INVALID, PLACEHOLDER, EXPLICITLY_CLEARED
}

enum VerificationState {
    VERIFIED, UNVERIFIED, REVOKED
}

enum DecisionState {
    SELECTED,
    CONFLICT_REVIEW,
    NO_ELIGIBLE_VALUE,
    SUPPRESSED
}

record SourceRule(
        String sourceSystem,
        int authorityRank,
        boolean requireVerified,
        Duration maxVerifiedAge) {}

record AttributeCandidate(
        String observationId,
        String sourceSystem,
        String canonicalValue,
        ValueState valueState,
        VerificationState verificationState,
        Instant verifiedAt,
        Instant validFrom,
        Instant validTo,
        Instant recordedAt) {}

record RankedCandidate(
        AttributeCandidate candidate,
        SourceRule rule) {}

record FieldDecision(
        DecisionState state,
        String selectedValue,
        String selectedObservationId,
        List<String> evidenceObservationIds,
        String reasonCode) {}

final class FieldSurvivorship {
    private static boolean hasText(String s) {
        return s != null && !s.isBlank();
    }

    private static boolean validAt(
            AttributeCandidate c, Instant asOf) {
        return c.validFrom() != null
                && !asOf.isBefore(c.validFrom())
                && (c.validTo() == null
                    || asOf.isBefore(c.validTo()));
    }

    private static boolean eligible(
            AttributeCandidate c,
            SourceRule r,
            Instant asOf) {
        if (c == null || r == null
                || !hasText(c.observationId())
                || !hasText(c.canonicalValue())
                || c.valueState() != ValueState.VALID
                || c.verificationState() == VerificationState.REVOKED
                || c.recordedAt() == null
                || c.recordedAt().isAfter(asOf)
                || !validAt(c, asOf)) {
            return false;
        }
        if (!r.requireVerified()) {
            return true;
        }
        if (c.verificationState() != VerificationState.VERIFIED
                || c.verifiedAt() == null
                || c.verifiedAt().isAfter(asOf)) {
            return false;
        }
        if (r.maxVerifiedAge() != null
                && c.verifiedAt().isBefore(
                    asOf.minus(r.maxVerifiedAge()))) {
            return false;
        }
        return true;
    }

    // approvedSuppression phải được xác minh theo field,
    // thời điểm, tenant, snapshot và quyền trước khi gọi.
    static FieldDecision choose(
            List<AttributeCandidate> candidates,
            Map<String, SourceRule> rulesBySource,
            Instant asOf,
            boolean approvedSuppression) {
        if (candidates == null || rulesBySource == null
                || asOf == null) {
            throw new IllegalArgumentException(
                    "Missing snapshot/policy context");
        }
        if (approvedSuppression) {
            return new FieldDecision(
                    DecisionState.SUPPRESSED,
                    null, null, List.of(), "APPROVED_SUPPRESSION");
        }

        List<RankedCandidate> accepted = new ArrayList<>();
        for (AttributeCandidate c : candidates) {
            if (c == null || c.sourceSystem() == null) {
                continue;
            }
            SourceRule rule = rulesBySource.get(c.sourceSystem());
            if (rule == null) {
                // Source không nằm trong danh sách cho phép.
                continue;
            }
            if (rule.authorityRank() < 1) {
                throw new IllegalArgumentException(
                        "Invalid policy authority rank");
            }
            if (rule.maxVerifiedAge() != null
                    && rule.maxVerifiedAge().isNegative()) {
                throw new IllegalArgumentException(
                        "Negative verification-age policy");
            }
            if (eligible(c, rule, asOf)) {
                accepted.add(new RankedCandidate(c, rule));
            }
        }

        if (accepted.isEmpty()) {
            return new FieldDecision(
                    DecisionState.NO_ELIGIBLE_VALUE,
                    null, null, List.of(), "NO_ELIGIBLE_SOURCE_VALUE");
        }

        int bestRank = accepted.stream()
                .mapToInt(r -> r.rule().authorityRank())
                .min()
                .orElseThrow();

        List<RankedCandidate> top = accepted.stream()
                .filter(r -> r.rule().authorityRank() == bestRank)
                .toList();

        List<String> evidenceIds = top.stream()
                .map(r -> r.candidate().observationId())
                .sorted()
                .toList();

        long distinctValues = top.stream()
                .map(r -> r.candidate().canonicalValue())
                .distinct()
                .count();

        if (distinctValues > 1) {
            return new FieldDecision(
                    DecisionState.CONFLICT_REVIEW,
                    null, null, evidenceIds,
                    "TOP_AUTHORITY_VALUES_DISAGREE");
        }

        // Giá trị đã thống nhất: chỉ chọn evidence ID đại diện.
        // recordedAt ở đây không được giải quyết các giá trị khác nhau.
        RankedCandidate representative = top.stream()
                .max(Comparator
                        .comparing(
                            (RankedCandidate r) ->
                                r.candidate().recordedAt())
                        .thenComparing(
                            r -> r.candidate().observationId()))
                .orElseThrow();

        return new FieldDecision(
                DecisionState.SELECTED,
                representative.candidate().canonicalValue(),
                representative.candidate().observationId(),
                evidenceIds,
                "ONE_VALUE_AT_TOP_AUTHORITY");
    }
}
~~~

### 11.1. Trạng thái và các giới hạn cần hiểu

1. Hàm không chọn `MISSING/INVALID/PLACEHOLDER/EXPLICITLY_CLEARED` làm value; nhưng **EXPLICITLY_CLEARED** phải được đưa vào **luồng suppression có thẩm quyền**, không chỉ lọc rồi fallback. `approvedSuppression` minh họa cổng chính sách đó.
2. Nếu không có ứng viên hợp lệ, trả `NO_ELIGIBLE_VALUE`. Nếu có hai giá trị đồng hạng khác nhau, trả `CONFLICT_REVIEW` — **không tự dùng bản mới nhất**.
3. `recordedAt` chỉ dùng để chọn **observation ID** khi các giá trị canonical đã thống nhất. Nó không làm một giá trị đúng hơn giá trị khác.
4. `maxVerifiedAge` là khoảng thời gian từ bằng chứng xác minh đến `asOf`. Nó có nghĩa với phone/email theo chính sách, không nhất thiết phù hợp DOB hoặc tên.
5. Danh sách ứng viên và policy cần được lấy từ **cùng snapshot, đúng entity, tenant, field, normalization version** và có quyền sử dụng. Hàm **không kiểm tra** các điều kiện đó; tầng tích hợp phải bảo đảm hoặc trả `CHECK_ERROR`.
6. Kết quả `evidenceObservationIds` chỉ nên chứa ID tham chiếu; lưu chi tiết PII trong kho có phân quyền.
7. Java này không cập nhật DB, không bảo vệ chống hai job ghi song song, không giải quyết consent/erasure pháp lý, không tính balance hay xử lý cluster unmerge. Hệ thống thật cần transaction/version/snapshot và domain-specific policy.
8. Nếu một source bắt buộc đang lỗi hoặc registry không tải được, **không truyền danh sách rỗng** cho hàm rồi báo `NO_ELIGIBLE_VALUE`; phải phân loại `CHECK_ERROR` bên ngoài.

### 11.2. Ví dụ mô phỏng

~~~java
Instant asOf = Instant.parse("2026-12-05T05:00:00Z");

Map<String, SourceRule> phonePolicy = Map.of(
        "CRM", new SourceRule(
                "CRM", 1, true, Duration.ofDays(180)),
        "APP", new SourceRule(
                "APP", 1, true, Duration.ofDays(180)));

List<AttributeCandidate> phoneCandidates = List.of(
        new AttributeCandidate(
                "obs-crm-01", "CRM", "+84901111222",
                ValueState.VALID, VerificationState.VERIFIED,
                Instant.parse("2024-02-01T00:00:00Z"),
                Instant.parse("2024-01-01T00:00:00Z"),
                null,
                Instant.parse("2026-12-01T00:00:00Z")),
        new AttributeCandidate(
                "obs-app-02", "APP", "+84903334444",
                ValueState.VALID, VerificationState.VERIFIED,
                Instant.parse("2026-11-25T00:00:00Z"),
                Instant.parse("2026-11-25T00:00:00Z"),
                null,
                Instant.parse("2026-12-02T00:00:00Z"))
);

FieldDecision result = FieldSurvivorship.choose(
        phoneCandidates, phonePolicy, asOf, false);

// result.state() == SELECTED
// result.selectedValue() == "+84903334444"
// obs-crm-01 không đủ freshness xác minh 180 ngày.
~~~

Đây là một **ví dụ minh họa phone** với thời điểm đã chuẩn hóa UTC. Quy tắc production còn phải xem xét **số bị thu hồi, xác minh quyền sở hữu, consent cho mục đích liên hệ, loại phone và thời điểm hiệu lực**. Có phone đúng định dạng không tự cho phép gửi SMS.

## 12. Human review và override có vòng đời

### 12.1. Khi nào cần review?

| Tình huống | Đề xuất |
| --- | --- |
| Hai nguồn đồng hạng đã xác minh ghi hai DOB khác nhau | `CONFLICT_REVIEW`, xác minh theo nguồn có thẩm quyền. |
| Tên pháp lý từ KYC mâu thuẫn với registry được phê duyệt | Review và xác minh nguồn, không lấy tên dài hơn. |
| Một record nguồn được link vào hai entity | `IDENTITY_REVIEW` trước mọi chọn field. |
| Email/phone đã hết hiệu lực nhưng field bắt buộc | `NO_ELIGIBLE_VALUE` hoặc yêu cầu cập nhật liên hệ. |
| Có yêu cầu xóa/giới hạn xử lý | `SUPPRESSED`; luồng compliance ưu tiên trước selection. |
| Giá trị có vẻ hợp lệ nhưng source bị thiếu một ngày ingest | `CHECK_ERROR/PENDING_SOURCE` theo SLA nguồn, không phát hành decision mới thiếu căn cứ. |
| Nguồn hỗ trợ cho biết địa chỉ đã đổi sau ngày đơn hàng | Giữ lịch sử theo valid time; không đổi địa chỉ của đơn đã giao nếu không có correction hợp lệ. |

### 12.2. Quy trình review có kiểm soát

1. Hiển thị **các candidate value được phép xem**, trạng thái, nguồn, thời điểm hiệu lực và bằng chứng.
2. Nêu chính sách field, authority rank, lý do loại từng candidate và các giá trị đồng hạng xung đột.
3. Người có quyền kiểm tra **nguồn đáng tin**, không lựa chọn theo thói quen cá nhân.
4. Ghi quyết định **SELECTED / SUPPRESSED / NO_ELIGIBLE / UNLINK** và reason code.
5. Ghi `reviewer_id`, `approved_at`, `evidence_ref`, `override_expiry` (nếu áp dụng), phạm vi tenant/entity/field/snapshot.
6. Khi override hết hạn, nguồn thay đổi hoặc identity link bị đảo ngược, kích hoạt **re-evaluate**.
7. Có cơ chế **kháng nghị, sửa sai và rollback** theo tác động nghiệp vụ.

Một override tồn tại vô hạn có thể làm dữ liệu **stale** dù nguồn đã sửa. Nếu phép override thay vì điều chỉnh một field lại khiến **hai người bị gộp**, cần kích hoạt review về danh tính trước.

### 12.3. Không để reviewer trở thành nguồn dữ liệu không kiểm chứng

Một thao tác review có thể là **bằng chứng ưu tiên mới**, nhưng phải có quy trình đào tạo, phân quyền, kiểm tra chéo khi rủi ro cao và cơ chế đánh giá chất lượng reviewer. Không được biến “đã được một người bấm chọn” thành dữ liệu chắc chắn đúng ngoài phạm vi nguồn/bằng chứng đã xét.

## 13. Chọn golden value theo valid time và bitemporal history

### 13.1. Hiện tại và lịch sử có thể chọn hai giá trị khác nhau

Giả sử:

~~~text
Địa chỉ A: [2026-01-01, 2026-12-01)
Địa chỉ B: [2026-12-01, ∞)

Đơn O-1 tạo: 2026-11-14
Đơn O-2 tạo: 2026-12-03
~~~

- Khi dùng địa chỉ **ở thời điểm tạo O-1**, phải xét A nếu đó là địa chỉ giao có hiệu lực và có bằng chứng.
- Khi dùng địa chỉ **ở thời điểm tạo O-2**, có thể xét B.
- Khi hiển thị **địa chỉ hiện tại** tại 05/12, B có thể là giá trị đại diện.

Đổi O-1 sang B chỉ vì hôm nay master dùng B sẽ làm sai lịch sử. Cần phân biệt `valid_time`, `recorded/system_time` và `as_of` của việc đánh giá.

### 13.2. Chọn giá trị không đồng nghĩa “nối tất cả khoảng vào một dòng”

Một field có thể thay đổi theo thời gian:

\[
v(e,f,t_1)\neq v(e,f,t_2).
\]

Đó không nhất thiết là **mâu thuẫn** nếu hai khoảng hiệu lực **không giao nhau**. Ngược lại, hai giá trị khác nhau cùng có hiệu lực trong **cùng scope, thời điểm và authority rank** có thể là conflict.

Với địa chỉ/thuế/hạng khách, có thể cần master field history dạng:

~~~text
entity_id / field_name
selected_value_ref
valid_from / valid_to
recorded_from / recorded_to
source_lineage / policy_version / decision_state
~~~

Nếu nguồn cho phép correction hồi tố, phải giữ các bản **recorded-time** hoặc snapshot bất biến để tái lập lựa chọn “hệ thống đã biết gì vào ngày đó”.

### 13.3. Mốc giờ phải đủ tin cậy

Không dùng `LocalDateTime` thiếu zone để so các khoảng hiệu lực giữa nhiều quốc gia. Với Java dùng `Instant`, với PostgreSQL dùng `TIMESTAMPTZ` và khoảng `[start,end)` khi policy dựa trên thời điểm.

Đối với field ngày sinh dùng kiểu **`DATE`**, không ép ngày sinh thành timestamp 00:00 UTC để so. Đối với consent, ngày hiệu lực pháp lý có thể có quy định riêng phải được owner xác nhận.

## 14. Survivorship ảnh hưởng thế nào đến các chiều DATA_QUALITY?

| Chiều chất lượng | Quy tắc/kiểm tra liên quan |
| --- | --- |
| **Đầy đủ** | Bao nhiêu field bắt buộc có giá trị đủ điều kiện? Bao nhiêu `NO_ELIGIBLE_VALUE`? Có nguồn/manifest/snapshot bị thiếu? |
| **Hợp lệ** | Canonical name, DOB, email, phone, mã thuế có đúng schema/format không? Placeholder có bị loại trước khi chọn? |
| **Chính xác** | Giá trị có nguồn/bằng chứng đáng tin, xác minh và purpose phù hợp không? Có cơ chế sửa khi phát hiện sai? |
| **Nhất quán** | Hai nguồn đồng hạng có mâu thuẫn không? Golden value có tương thích với lịch sử, quan hệ và trạng thái consent? |
| **Duy nhất** | Một source record có bị gắn nhiều entity? Entity có bị false merge/false split? Field decision có bị nhân bản theo cùng snapshot/version? |
| **Kịp thời** | Giá trị còn hiệu lực/verification chưa quá tuổi? Golden record có được recompute sau event mới trước deadline? |

**Một golden record có 100% field được chọn không chứng minh chất lượng 100%.** Nếu tất cả field lấy từ một nguồn sai hoặc dùng giá trị đã thu hồi, đầy đủ có thể cao nhưng accuracy/consistency/timeliness tệ.

### 14.1. Những chỉ số phải tách

| Metric | Cách tính/đơn vị | Phản ánh |
| --- | --- | --- |
| `selection_coverage_pct` | `SELECTED` / các entity-field **được phép chọn** theo snapshot. | Khả năng xuất bản giá trị, không chứng minh đúng tuyệt đối. |
| `conflict_review_pct` | `CONFLICT_REVIEW` / các entity-field cần đánh giá. | Xung đột chưa giải quyết. |
| `no_eligible_pct` | `NO_ELIGIBLE_VALUE` / các entity-field được phép dùng. | Thiếu hoặc không đủ tin cậy. |
| `suppressed_count` | Số entity-field bị suppression đã duyệt. | Tuân thủ chính sách, không phải lỗi thiếu dữ liệu. |
| `verified_selection_pct` | Các giá trị SELECTED có bằng chứng VERIFIED còn hiệu lực / các giá trị SELECTED thuộc nhóm yêu cầu verification. | Chất lượng xác minh của dữ liệu được phát hành. |
| `decision_provenance_coverage` | Decision có rule/version/source/evidence đủ / decision phải audit. | Khả năng giải thích/replay. |
| `stale_golden_field_count` | Giá trị selected quá hạn freshness hoặc chưa được recompute. | Độ mới của master field. |
| `wrong_survivor_audit_rate` | Quyết định survivor bị xác nhận sai / tập audit được chọn mẫu đại diện. | Accuracy thực tế; không chỉ tỷ lệ có value. |
| `review_backlog_age` | Số conflict đang chờ và tuổi tồn đọng. | SLA xử lý lỗi. |
| `recompute_lag_p95` | p95 thời gian từ nguồn thay đổi tới golden decision cập nhật. | Timeliness của pipeline mastering. |
| `false_merge / unmerge_count` | Số link sai được xác nhận hoặc đảo ngược. | Rủi ro entity resolution ảnh hưởng survivor. |

**Mẫu số phải có định nghĩa và số tuyệt đối.** Nếu mọi field nhạy cảm đều `SUPPRESSED`, không được báo 100% selected bằng cách bỏ tất cả rồi chia cho 0; tỷ lệ phải **không xác định**, đồng thời hiển thị số suppressed.

### 14.2. Ngưỡng theo mục đích, không chỉ toàn hệ thống

Với 10.000 entity, 50 DOB conflict có thể nhỏ về tỷ lệ nhưng đặc biệt nghiêm trọng nếu chúng dùng cho nghiệp vụ định danh. Trong khi 500 nickname chưa chọn có thể ít rủi ro hơn.

Nên phân nhóm theo **tenant, source pair, field_name, source_snapshot_id, policy_version, normalization_version, loại entity, tuổi verification, phân khúc nghiệp vụ và thời điểm**. Không để tỷ lệ toàn công ty che sự cố ở một nguồn nhỏ.

## 15. Luồng xử lý và phục hồi có kiểm soát

### 15.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[Nhóm entity đã CONFIRMED_LINK] --> B[Kiểm tra scope/tenant và identity version]
    B --> C{Đọc được snapshot & policy?}
    C -->|Không| D[CHECK_ERROR: không phát hành quyết định mới]
    C -->|Có| E{Có suppression/erasure đã duyệt?}
    E -->|Có| F[SUPPRESSED: chặn phục hồi giá trị cũ]
    E -->|Không| G[Kiểm tra field state, format, valid time]
    G --> H[Kiểm tra source authority & verification freshness]
    H --> I{Có ứng viên đủ điều kiện?}
    I -->|Không| J[NO_ELIGIBLE_VALUE: giữ lý do]
    I -->|Có| K[Chọn authority rank cao nhất]
    K --> L{Các giá trị đồng hạng có thống nhất?}
    L -->|Không| M[CONFLICT_REVIEW: không last-write-wins]
    L -->|Có| N[SELECTED + source evidence & policy version]
    M --> O[Review / correction / approved override]
    O --> P[Tính lại với snapshot/version mới]
    N --> Q[Publish có kiểm soát và audit]
    F --> Q
    J --> Q
    P --> Q
    Q --> R[Giám sát accuracy, freshness, conflict, unmerge]
~~~

### 15.2. Xử lý theo nguyên nhân

| Phát hiện | Hành động nên làm | Điều không nên làm |
| --- | --- | --- |
| `NO_ELIGIBLE_VALUE` | Kiểm tra raw, placeholder, verification, policy, source completeness. | Dùng `COALESCE(value,'UNKNOWN')` rồi ghi `SELECTED`. |
| `CONFLICT_REVIEW` | Đối soát nguồn, thời điểm hiệu lực, semantics, source authority. | Chọn `MAX(updated_at)` hoặc bản dài nhất không có căn cứ. |
| `SUPPRESSED` | Tôn trọng suppression/erasure, chặn backfill khôi phục dữ liệu. | Fallback sang một source cũ. |
| `STALE_VERIFICATION` | Yêu cầu xác minh mới hoặc chuyển sang nguồn còn hiệu lực. | Kéo dài freshness tùy tiện để tăng coverage. |
| `WRONG_ENTITY_LINK` | Ngưng sử dụng liên kết, review unmerge và tính lại toàn bộ field. | Cố chọn một field thắng trong nhóm sai danh tính. |
| `POLICY_MISSING` | Hoàn thiện registry field/nguồn, có owner phê duyệt. | Dùng rank mặc định cho nguồn không được phép. |
| `CHECK_ERROR` | Retry có giới hạn, giữ kết quả snapshot trước nếu chính sách cho phép **và đánh dấu stale**, không báo mới là PASS. | Truyền danh sách ứng viên rỗng như thiếu dữ liệu thật. |
| `LATE_SOURCE_CORRECTION` | Đánh giá lại theo as-of, lưu restatement và tác động downstream. | Ghi đè lịch sử và xóa decision cũ. |

### 15.3. Bảy bước phát hành và sửa golden record

1. **Khóa scope:** entity type, tenant, identity cluster version, snapshot, as-of, mục đích sử dụng.
2. **Đảm bảo membership:** chỉ lấy member được xác nhận; khóa nguồn có provenance, không trộn retry hoặc bản lịch sử sai.
3. **Profile và chuẩn hóa:** giữ raw/canonical, trạng thái NULL/placeholder/invalid, normalization version, valid time và quyền truy cập.
4. **Áp field policy:** source authority, verification freshness, suppression/consent, ngưỡng và chi phí audit.
5. **Phân loại không mơ hồ:** SELECTED, NO_ELIGIBLE, CONFLICT_REVIEW, SUPPRESSED, CHECK_ERROR; lưu toàn bộ lý do và source refs.
6. **Publish theo version:** transaction hoặc optimistic lock, kiểm tra suppression tại điểm ghi, không nhân bản khi rerun/backfill.
7. **Đối soát và theo dõi:** coverage, wrong survivor, stale, conflict, downstream effects, thủ tục sửa link và rollback.

**Đặc biệt:** sau khi false merge được phát hiện, phải xem xét liệu các giá trị được chọn đã đi vào **đơn hàng, CRM outreach, điểm thưởng hoặc báo cáo** hay chưa. Unmerge master record không tự sửa toàn bộ dữ liệu downstream.

## 16. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn toàn bộ dòng có `updated_at` mới nhất. | Đổi tên pháp lý chính xác sang nickname, phone cũ/thông tin sai. | Chọn **theo field**, purpose và authority. |
| Coi cùng phone/email là cùng người chắc chắn. | False merge, rò dữ liệu. | Entity resolution được xác nhận trước survivorship. |
| Chọn giá trị dài nhất là “đầy đủ nhất”. | Chuỗi dài hơn có thể sai. | Field-specific completeness và chứng cứ nguồn. |
| Coi regex/format hợp lệ là accuracy. | Phone/email hợp lệ nhưng không thuộc người dùng. | Verification, valid time và clock/source trust. |
| Coi NULL = “xóa có chủ ý”. | Mất dữ liệu hợp lệ. | MISSING khác EXPLICITLY_CLEARED. |
| Coi NULL = “cứ lấy lại từ nguồn cũ”. | Vi phạm suppression và quyền riêng tư. | Tách explicit clear/erasure, cổng ưu tiên. |
| Không version hóa policy/rule. | Không giải thích kết quả thay đổi sau deploy. | Lưu policy version, normalization version, snapshot. |
| Không giới hạn verification age cho phone. | SMS tới số đã đổi chủ. | Freshness có owner, hiệu lực và thu hồi. |
| Gộp giá trị theo weak key bỏ dấu. | “An” và “Ân” bị thành một tên pháp lý. | Giữ canonical có dấu, weak key chỉ cho matching. |
| Hai nguồn đồng hạng khác nhau nhưng chọn bằng `LIMIT 1`. | Che xung đột, phụ thuộc thứ tự truy vấn. | `CONFLICT_REVIEW`, tie-break chỉ khi cùng value. |
| Coi ba nguồn cùng DOB là ba bằng chứng độc lập. | Đồng thuận giả do dữ liệu sao chép. | Nắm source lineage, quyền hạn và mức độc lập. |
| JOIN parent/attribute mà không kiểm soát lịch sử. | Nhân bản candidate hoặc chọn revision hết hiệu lực. | Point-in-time snapshot, valid-time, uniqueness. |
| Dùng `ingested_at` thay `valid_from`. | Backfill làm thông tin cũ trông mới. | Định nghĩa từng mốc thời gian. |
| Chỉ lưu selected value, không evidence. | Không thể giải thích/rollback. | Ghi source observation, rule, as-of, decision trace. |
| Coi `CHECK_ERROR` là NO_ELIGIBLE. | Hệ thống mất nguồn nhưng báo dữ liệu thiếu thật. | Trạng thái lỗi đo riêng, chống publish sai. |
| Nạp bù vô điều kiện từ snapshot cũ. | Phục hồi phone/consent đã bị thu hồi. | Version check, suppression precedence, idempotent replay. |
| Quy đổi mọi field thành TEXT rồi dùng một rule. | Số dư, ngày sinh, consent bị chọn sai kiểu và ngữ nghĩa. | Domain-specific policy/type; tính toán lại khi cần. |
| Báo 100% selection vì bỏ các conflict khỏi mẫu số. | Dashboard đẹp giả. | Mẫu số gồm các field thuộc diện phải chọn, trạng thái riêng. |
| Không có quy trình unmerge/restate. | False merge gây sai lâu dài ở downstream. | Giữ lineage và recovery plan. |
| Log raw PII và bằng chứng xác minh ra dashboard. | Lộ dữ liệu cá nhân. | Phân quyền, mã hóa, token/evidence references. |

## 17. Bài tập thực hành

### Tình huống A: chọn giá trị theo từng field

Một PERSON `E-100` trong tenant A đã có `CONFIRMED_LINK` của ba source. Tại `as_of=05/12/2026`:

| Field | CRM | APP | SUPPORT | Policy |
| --- | --- | --- | --- | --- |
| legal_name | “Nguyễn Thị Mai”, KYC verified | “Nguyen Thi Mai”, tự khai | “Mai”, nickname | CRM/KYC rank 1; APP rank 2, SUPPORT rank 3. |
| phone | `+84901111222` verified 02/2024 | `+84903334444` verified 25/11/2026 | Trống | Chỉ chọn verification còn trong 180 ngày, CRM/APP đồng rank. |
| shipping_address | A, valid đến 30/11 | B, valid từ 01/12 | Trống | Chỉ chọn address có hiệu lực và đúng kiểu shipping. |
| primary_email | `mai.old@example.test` verified, rank 1 | `mai.new@example.test` verified, rank 1 | Email ticket chưa verified | Nếu hai giá trị khác nhau đồng rank mà chưa có supersession → review. |
| birth_date | `1993-05-12` verified rank 1 | `1993-12-05` verified rank 1 | Trống | Hai DOB đồng rank khác nhau → review. |
| marketing_consent | TRUE tại 01/11 | FALSE do thu hồi được ghi 02/12 | Trống | Có quyết định thu hồi hợp lệ; không resurrect consent cũ. |

**Câu hỏi:**

1. Vì sao không chọn toàn bộ record CRM hoặc toàn bộ APP?
2. Hãy xác định kết quả `legal_name`, `phone` và `shipping_address` tại as-of.
3. Hai email verified cùng rank nhưng khác canonical value cần trạng thái gì? Vì sao không chọn email “new” theo chuỗi tên?
4. Hai DOB đã xác minh nhưng mâu thuẫn cần hành động gì?
5. `marketing_consent` phải được xử lý thế nào? Nếu có bản TRUE từ CRM được nạp bù hôm sau, có thể cho phép email marketing lại không?
6. Nếu bản ghi SUPPORT có tên đồng dạng nhưng thuộc **người khác**, vấn đề thuộc **entity matching** hay **survivorship**? Phải làm gì trước?
7. Nêu ít nhất năm cột lineage cần giữ cho quyết định phone.
8. Tại ngày 20/11, địa chỉ A hay B có hiệu lực? Có được cập nhật địa chỉ của đơn 20/11 thành B chỉ vì master ngày 05/12 chọn B không?

### Tình huống B: conflict và mẫu số

Một lần chạy đánh giá **1.000 entity-field** theo policy v1:

| `selection_state` | Số entity-field |
| --- | ---: |
| `SELECTED` | 760 |
| `CONFLICT_REVIEW` | 80 |
| `NO_ELIGIBLE_VALUE` | 100 |
| `SUPPRESSED` | 40 |
| `CHECK_ERROR` | 20 |
| **Tổng** | **1.000** |

**Câu hỏi:**

1. Có bao nhiêu entity-field **được phép công bố** theo giả định SUPPRESSED không nằm trong tập được phép?
2. Nếu `CHECK_ERROR` được xem là **chưa đánh giá được**, hãy tính **selection rate trên các entity-field có kết luận** và nêu rõ mẫu số.
3. Nếu báo tỷ lệ chọn trên tất cả entity-field chưa bị suppression, kết quả là bao nhiêu? Vì sao cần công bố số CHECK_ERROR?
4. Conflict rate trên các field được phép nhưng chưa loại CHECK_ERROR là bao nhiêu?
5. Vì sao không được báo 100% selected bằng cách chỉ đếm những field đã SELECTED?
6. Nếu 30 conflict thuộc một nguồn nhỏ 100 field, tỷ lệ theo nguồn đó là bao nhiêu và nên cảnh báo ra sao?

### Tình huống C: thiết kế policy/SQL/Java

Trong một entity-field `primary_email` có ba observation:

~~~text
Obs 101: CRM    rank=1, verified, email=a@example.test, recorded=01/12
Obs 102: APP    rank=1, verified, email=b@example.test, recorded=03/12
Obs 103: SUPPORT rank=2, unverified, email=a@example.test, recorded=04/12
~~~

Tất cả được ghi nhận trước `as_of=05/12`, chưa có supersession, và source policy chấp nhận verification tương ứng.

**Câu hỏi:**

1. Bộ chọn theo rank trả trạng thái gì và có `selected_value` không?
2. Nếu Obs 102 có canonical email **a@example.test** giống Obs 101, kết quả ra sao? Có thể chọn Obs 102 làm provenance vì recorded mới hơn không?
3. Nếu Obs 102 là `REVOKED`, còn Obs 101 hợp lệ, điều gì thay đổi?
4. Nếu có một lệnh `SUPPRESS_APPROVED` đúng field và as-of, kết quả phải ưu tiên gì?
5. Nếu `field_source_policy` không tải được do DB outage, có nên đưa `rulesBySource=Map.of()` để nhận `NO_ELIGIBLE_VALUE`?
6. Nêu ít nhất năm ca unit test biên cho SQL/Java và một cách chứng minh **replay idempotent**.

### Gợi ý đáp án

**Tình huống A:**

1. CRM tốt cho `legal_name` có KYC; APP tốt cho phone mới và địa chỉ hiện hành. Chọn toàn bộ một dòng sẽ ghi đè các field có thẩm quyền khác nhau.
2. `legal_name=“Nguyễn Thị Mai”` (`SELECTED` từ CRM); `phone=+84903334444` (`SELECTED` từ APP sau khi phone CRM quá 180 ngày); `shipping_address=B` vì valid-time bắt đầu 01/12.
3. **`CONFLICT_REVIEW`**, không có selected value; tên “new” hoặc thời gian ghi nhận không tự chứng minh email nào thay thế email nào.
4. **Review theo nguồn có thẩm quyền**, xác minh định dạng ngày sinh ISO, dữ liệu gốc và correction; không chọn ngày đến sau.
5. Có **thu hồi consent**, phải tôn trọng trạng thái được duyệt; bản TRUE nạp bù từ quá khứ **không hồi sinh** quyền gửi marketing. Tầng compliance/consent có quyền ưu tiên riêng.
6. Đó trước hết là lỗi **identity link**. Phải tạm dừng liên kết/đánh giá lại nhóm (unmerge nếu cần) trước khi chọn field.
7. Ví dụ `tenant/entity/field`, `source_system`, `source_record_id`, `observation_id`, `verified_at`, `policy_version`, `normalization_version`, `as_of`, `snapshot_id` và evidence ref.
8. Ngày 20/11, **A** có hiệu lực. Không áp địa chỉ hiện tại B lên đơn lịch sử trừ khi có correction nghiệp vụ hợp lệ và được audit.

**Tình huống B:**

1. **960 entity-field** không bị suppression; trong đó **20 CHECK_ERROR** chưa có kết luận.
2. Tập **có kết luận và được phép** là `760+80+100=940`; tỷ lệ `760/940≈80,85%`. Phải ghi tên tỷ lệ là “selection on decided and permitted”.
3. Nếu chọn mẫu số toàn bộ field được phép là `960`, tỷ lệ = `760/960≈79,17%`. Đây là **coverage bao gồm cả CHECK_ERROR chưa đánh giá được**, không cùng ý nghĩa với (2); phải báo `CHECK_ERROR=20` riêng.
4. Conflict trên các field **có kết luận được phép** là `80/940≈8,51%`. Nếu chọn mẫu số khác phải ghi rõ.
5. Loại conflict/không đủ value/lỗi đo khỏi mẫu số sẽ tạo tỷ lệ chọn 100% giả, che vấn đề DQ.
6. `30/100=30%`, cần cảnh báo theo source/field và impact thay vì chỉ nhìn tỷ lệ toàn hệ thống.

**Tình huống C:**

1. **`CONFLICT_REVIEW`** vì Obs 101 và 102 cùng rank 1 nhưng hai canonical email khác nhau; `selected_value=NULL`. Obs 103 rank 2 không được dùng để “bỏ phiếu thắng”.
2. Khi hai giá trị rank 1 cùng là `a@example.test`, trạng thái **SELECTED**. Có thể chọn Obs 102 làm **representative observation ID** do recorded mới hơn mà **không làm thay giá trị**; giữ cả Obs 101/102 trong evidence.
3. Nếu Obs 102 bị thu hồi và không còn eligible, Obs 101 là ứng viên top hợp lệ duy nhất → SELECTED theo các điều kiện còn lại.
4. **SUPPRESSED**; không chọn lại email từ nguồn cũ.
5. **Không.** Registry outage phải trả **CHECK_ERROR** ở tầng tích hợp, không gọi là không có giá trị.
6. Test ví dụ: as-of đúng bằng `valid_from` được tính; as-of đúng bằng `valid_to` bị loại; verified_at nằm tương lai; verification vừa hết ngưỡng tuổi; hai giá trị cùng rank khác nhau; hai giá trị giống nhau; explicit clear; lỗi registry; source không thuộc tenant; rule version thay đổi; source snapshot có revision trùng. Để thử idempotency, chạy lại cùng input/snapshot/policy, kiểm tra **cùng decision/evidence** và không tạo hai bản decision có cùng khóa version.

## Ghi nhớ

- **Matching xác định bản ghi có thuộc cùng thực thể; survivorship xác định giá trị đại diện cho từng thuộc tính.** Không được hợp nhất dữ liệu khi entity link mới chỉ là ứng viên.
- **Golden record không phải bản ghi nguồn mới nhất.** Tên pháp lý, phone, địa chỉ, DOB, consent và số dư cần chính sách theo field/purpose riêng.
- Chọn ứng viên dựa trên **hợp lệ, thẩm quyền nguồn, xác minh, valid time, recorded time, normalization version và as-of**; không biến giá trị thiếu/placeholder thành bằng chứng.
- **Tie giữa các giá trị khác nhau ở hạng cao nhất phải được xử lý như conflict**, trừ khi có quy tắc supersession được phê duyệt. Chỉ chọn representative evidence theo thời gian khi **giá trị đã thống nhất**.
- **EXPLICITLY_CLEARED/ERASURE/REVOKED không phải NULL thông thường**; suppression và quyền sử dụng dữ liệu phải có quyền ưu tiên trước quy tắc fallback.
- Lưu **raw, canonical, observation ID, source lineage, snapshot, as-of, policy version, lý do chọn và trạng thái review**; phải có khả năng recompute, restate và unmerge.
- SQL/Java giúp tạo quyết định xác định và đo coverage, nhưng cần **snapshot đáng tin, transaction/version, bảo mật PII, human review và kiểm soát downstream** để vận hành an toàn.
- Trong `DATA_QUALITY`, giá trị đại diện tốt phải được kiểm soát cùng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**; một record “đã điền đủ” không tự là record đáng tin.
