# Lựa chọn thuộc tính và chuẩn bị dữ liệu đối sánh

**Chương:** Đối sánh thực thể  
**Module:** `DATA_QUALITY`

Một khách hàng có thể xuất hiện trong hệ thống CRM dưới tên **“Nguyễn Văn An”**, trong ứng dụng bán hàng là **“Nguyen Van An”**, và trong hệ thống chăm sóc khách hàng là **“NGUYỄN  VĂN AN”**. Ba dòng trông giống nhau, nhưng liệu chúng là **một người**, hay những người khác nhau có cùng tên? Nếu hai dòng còn có cùng ngày sinh, khả năng trùng tăng lên; tuy vậy, **hai người thực sự có thể cùng tên và cùng ngày sinh**. Nếu cả hai dùng chung số điện thoại gia đình, việc tự động gộp có thể làm lộ dữ liệu, sai lịch sử giao dịch hoặc tính sai điểm thưởng.

Ngược lại, cùng một khách hàng có thể đổi số điện thoại, kết hôn và đổi tên, chuyển địa chỉ hoặc nhập ngày sinh sai trong một hệ thống. Yêu cầu mọi thuộc tính phải giống hệt sẽ bỏ sót nhiều trường hợp cùng thực thể.

**Đối sánh thực thể (entity matching / record linkage)** tìm những bản ghi có thể nói về **cùng một thực thể ngoài đời thực**. Trước khi dùng thuật toán tương đồng, bước quan trọng nhất là **lựa chọn thuộc tính có ý nghĩa** và **chuẩn bị dữ liệu sao cho phép so không làm sai lệch danh tính**.

Bài học này thuộc `DATA_QUALITY`: không chỉ kiểm tra định dạng, mà phối hợp **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java. Phạm vi bài là **thiết kế thuộc tính, chuẩn hóa, tạo đặc trưng và chuẩn bị ứng viên**; quyết định gộp hai thực thể phải có chính sách riêng theo tác động nghiệp vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **loại thực thể, grain của bản ghi, khóa nguồn và phạm vi danh tính** cần đối sánh.
2. Lựa chọn thuộc tính theo **độ phân biệt, khả năng bao phủ, độ tin cậy, ổn định theo thời gian, chi phí và rủi ro gộp nhầm**.
3. Phân biệt **giá trị thiếu**, placeholder, giá trị được che/mã hóa, giá trị chưa xác minh và **xung đột giữa hai giá trị có thẩm quyền**.
4. Chuẩn hóa có kiểm soát **họ tên tiếng Việt, ngày sinh, email, số điện thoại, địa chỉ và mã định danh**, bảo toàn raw và version biến đổi.
5. Thiết kế **blocking/candidate generation đa đường**, tránh so mọi cặp nhưng vẫn giám sát **độ bao phủ ứng viên**.
6. Viết PostgreSQL để profiling chất lượng thuộc tính, tìm khóa nguồn trùng, tạo cặp ứng viên và trích xuất bằng chứng so khớp.
7. Viết Java 17+ để tạo các dạng giá trị canonical/khóa đối sánh yếu và so thuộc tính bằng **ba trạng thái MATCH / DIFFERENT / UNKNOWN**.
8. Đọc đúng **precision, recall, candidate recall, false merge, false split và review backlog** trước khi xuất bản kết quả.

## 1. Bắt đầu từ “thực thể nào”, không bắt đầu từ thuật toán

### 1.1. Bản ghi vật lý không đồng nghĩa thực thể logic

| Đối tượng | Ví dụ | Grain | Quy tắc cần hiểu |
| --- | --- | --- | --- |
| **Lần tiếp nhận** | Một message được broker gửi lại hai lần. | Một dòng cho mỗi lần nhận. | Retry không tự tạo một khách hàng mới. |
| **Bản ghi hệ thống nguồn** | CRM/customer `C-007` và APP/user `U-109`. | Một record theo namespace nguồn. | Hai khóa nguồn khác nhau có thể trỏ cùng một người. |
| **Thực thể logic** | Người khách hàng thực tế. | Một con người hoặc tổ chức theo mục tiêu đối sánh. | Một thực thể có thể có nhiều record nguồn. |
| **Phiên bản lịch sử** | Khách đổi địa chỉ từ phiên bản V1 sang V2. | Một phiên bản của record/entity. | Không gộp mất lịch sử và thời điểm hiệu lực. |
| **Liên hệ / tài khoản** | Một gia đình dùng chung số điện thoại. | Một địa chỉ liên hệ hoặc một tài khoản. | **Cùng liên hệ không nhất thiết cùng người**. |
| **Đơn hàng/giao dịch** | Hai đơn cùng số tiền trong một phút. | Một giao dịch nghiệp vụ. | Cùng đặc điểm không chứng minh là cùng giao dịch. |

Trước khi đối sánh, viết rõ một câu **identity contract**:

> “Trong phạm vi tenant A, mục tiêu là xác định những bản ghi `PERSON` của CRM và APP biểu diễn **cùng một con người**, không phải cùng hộ gia đình, số điện thoại, địa chỉ hay tài khoản dùng chung; mỗi liên kết phải có bằng chứng và trạng thái xác minh.”

Nếu mục tiêu là **cùng hộ gia đình** hoặc **cùng pháp nhân**, tập thuộc tính và ngưỡng sẽ **khác**. Không dùng một mô hình “trùng khách hàng” chung cho nhiều khái niệm thực thể không tương đương.

### 1.2. Phạm vi và namespace là một phần của định danh

Một `source_record_id = "123"` có thể được cấp độc lập bởi CRM và POS. Khóa bản ghi nguồn đúng có thể là:

~~~text
(tenant_id, source_system, source_record_id, source_snapshot_or_version)
~~~

Trong đó phần snapshot/version chỉ cần ở **dataset có lịch sử**; nếu bảng là bản ghi hiện hành, grain cần được xác định riêng.

Đối sánh **không nhất thiết** được phép xuyên tenant. Với nhiều doanh nghiệp, chỉ thực hiện trong **cùng tenant** do ranh giới quản trị và quyền riêng tư. Nếu nghiệp vụ cho phép đối sánh xuyên tenant, phải có cơ sở pháp lý, kiểm soát truy cập và hợp đồng ID rõ ràng; **không tự bỏ điều kiện tenant** để tăng số ứng viên.

### 1.3. Khóa xác định danh tính và thuộc tính suy luận

| Loại tín hiệu | Ví dụ | Cách sử dụng an toàn |
| --- | --- | --- |
| **Khóa định danh có thẩm quyền** | Mã khách hàng toàn cục do dịch vụ định danh cấp, có namespace và bảo đảm. | Có thể là khóa nối mạnh **khi** đã xác minh phạm vi phát hành, tính toàn vẹn và chính sách tái sử dụng. |
| **Mã bản ghi nguồn** | `CRM:C-007`, `APP:U-109`. | Định danh bản ghi **trong hệ thống nguồn**, chưa chắc là ID thực thể xuyên nguồn. |
| **Thuộc tính cá nhân** | Họ tên, ngày sinh, địa chỉ. | Là bằng chứng hỗ trợ; giá trị giống nhau **không chứng minh** là cùng người. |
| **Thuộc tính liên hệ** | Email, điện thoại. | Có thể thay đổi/chia sẻ; phân biệt “đúng cú pháp” với “đã xác minh quyền sử dụng”. |
| **Bằng chứng quan hệ** | Cùng tài khoản gia đình, cùng địa chỉ nhận hàng. | Có thể chứng minh **mối liên hệ**, không mặc định là cùng danh tính. |
| **Bằng chứng đối nghịch** | Hai mã định danh đáng tin khác nhau theo hợp đồng mỗi người một mã. | Có thể là xung đột mạnh, nhưng vẫn cần xét lỗi cấp mã, tái sử dụng và cơ sở dữ liệu nguồn. |

**Điểm cốt lõi:** một thuộc tính có khả năng nhận diện cao trong một hệ thống **không tự có** khả năng định danh toàn cục. Ví dụ email được người dùng xác minh mới chứng minh quyền kiểm soát email tại một thời điểm, **không chứng minh email vĩnh viễn chỉ thuộc một người**.

## 2. Lựa chọn thuộc tính: sáu câu hỏi cần trả lời

Trước khi chọn trường để đối sánh, đánh giá từng thuộc tính theo các tiêu chí sau:

| Tiêu chí | Câu hỏi thực hành | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Độ phân biệt (discriminative power)** | Một giá trị xuất hiện ở bao nhiêu thực thể khác nhau? | Giá trị rất phổ biến như “Nguyễn Văn An” tạo nhiều false positive. |
| **Độ bao phủ/completeness** | Bao nhiêu record có giá trị không NULL, không placeholder và có thể so? | Rule dựa vào một cột thiếu trên 60% nguồn sẽ bỏ nhiều cặp đúng. |
| **Độ tin cậy/nguồn gốc** | Trường được xác minh hay do người dùng tự nhập? | Số điện thoại đúng cú pháp nhưng chưa xác minh có thể bị khai sai. |
| **Tính ổn định theo thời gian** | Thuộc tính có thể đổi, có gắn thời điểm hiệu lực không? | Email, địa chỉ, tên có thể đổi; so hai thời điểm không đồng nhất gây false negative. |
| **Khả năng chuẩn hóa/so sánh** | Có quy tắc đổi format rõ, không làm mất ý nghĩa không? | Bỏ dấu tên, làm tròn địa chỉ, lower toàn email có thể gộp nhầm. |
| **Rủi ro, quyền riêng tư và chi phí** | Dùng dữ liệu này có cần quyền, mục đích và chi phí tính toán đặc biệt không? | Dùng định danh nhạy cảm trái quy định hoặc làm lộ PII qua log/embedding. |

### 2.1. Độ phân biệt không giống độ dài trường

Một số định danh dài nhưng được gán mặc định như `UNKNOWN-0000` có thể xuất hiện hàng nghìn lần, **không có khả năng phân biệt**. Ngược lại một mã định danh ngắn nhưng được một registry có thẩm quyền cấp duy nhất trong namespace rõ ràng có thể rất hữu ích.

Một phép profiling sơ bộ:

\[
\text{Coverage}(a)=
\frac{\#\text{record có }a\text{ hợp lệ và dùng được}}
{\#\text{record thuộc phạm vi}}.
\]

Với giá trị \(v\) của thuộc tính \(a\):

\[
\operatorname{Frequency}(v)=
\#\{r:r.a=v\}.
\]

Giá trị có `Frequency` cao thường **ít phân biệt hơn**; tuy nhiên không kết luận ID trùng chỉ từ tần suất nếu thuộc tính được phép chia sẻ (địa chỉ, phone gia đình).

Ví dụ trong 10.000 khách:

- Họ `NGUYEN` có ở 3.000 người → ít phân biệt nếu dùng một mình.
- Ngày sinh `1995-01-01` ở 25 người → có ích nhưng không đủ.
- Tên đầy đủ + ngày sinh cùng xuất hiện ở 3 người → vẫn có thể là ba người, không tự gộp.
- Một global ID được registry xác minh và cam kết duy nhất → bằng chứng mạnh nếu chính sách quyền và namespace được kiểm soát.

### 2.2. Khả năng bao phủ theo từng nguồn quan trọng hơn một tỷ lệ tổng

| Thuộc tính | CRM có giá trị dùng được | APP có giá trị dùng được | Nhận định |
| --- | ---: | ---: | --- |
| Tên | 98% | 91% | Tốt cho gợi ý, cần xử lý dấu/khoảng trắng. |
| Ngày sinh hợp lệ | 90% | 56% | Không nên bắt buộc DOB ở **mọi** blocking pass. |
| Điện thoại E.164 **đã xác minh** | 42% | 76% | Tín hiệu hữu ích nhưng không bao phủ đủ mọi cặp. |
| Email parse được | 70% | 85% | Parse được **khác** xác minh người sở hữu. |
| Địa chỉ chuẩn hóa | 45% | 25% | Thường thiếu và thay đổi, nên dùng hỗ trợ. |

Đây là **số minh họa**, không phải benchmark. Cần profiling thực tế theo source, tenant, thời gian, schema version, event type và phân khúc dữ liệu. Nếu một nguồn không bao giờ thu thập ngày sinh, `DOB_MISSING` là trạng thái ngữ cảnh chứ không thể xử lý như **DOB khác nhau**.

### 2.3. Tín hiệu mạnh có thể vẫn không đủ để tự gộp

- **Điện thoại xác minh** có thể được dùng lại khi nhà mạng cấp lại số, hoặc thuộc người giám hộ/tài khoản gia đình.
- **Email xác minh** có thể là hộp thư dùng chung hoặc quyền truy cập thay đổi.
- **Địa chỉ** là quan hệ nơi ở, không phải danh tính.
- **Tên + ngày sinh** có thể trùng giữa hai người, đặc biệt ở quần thể lớn.
- **Mã giấy tờ định danh** có thể có lỗi nhập, định dạng khác, quyền sử dụng bị hạn chế; nếu dùng phải tuân thủ căn cứ pháp lý, chính sách bảo mật và độ tin cậy của cơ quan cấp.

Trong dữ liệu cá nhân, **false merge** (gộp nhầm hai người) thường có hậu quả nặng hơn **false split** (chưa gộp hai bản ghi cùng người). Quy tắc phải được thiết kế theo rủi ro thực tế chứ không tối đa hóa số cặp được gộp.

## 3. Hồ sơ thuộc tính trước khi quyết định dùng

Một bảng đánh giá nên có tối thiểu:

| Trường metadata | Nội dung cần ghi |
| --- | --- |
| `entity_type / scope` | PERSON, ORGANIZATION, PRODUCT...; tenant và mục tiêu đối sánh. |
| `attribute_id` | Tên canonical của thuộc tính và nguồn dữ liệu. |
| `raw_field / source_owner` | Trường nguồn, service cung cấp, người chịu trách nhiệm. |
| `semantic_definition` | “Ngày sinh” là ngày theo giấy tờ hay năm sinh ước lượng? “Địa chỉ” là nơi ở hay nơi giao hàng? |
| `input_type / format` | TEXT, DATE, E.164, mã vùng, enum..., đơn vị và timezone. |
| `trust_evidence` | Tự khai, xác minh email, xác minh điện thoại, kiểm tra với registry. |
| `completeness / validity` | Tỷ lệ có dữ liệu và tỷ lệ đạt kiểm tra hợp đồng. |
| `cardinality / concentration` | Số giá trị phân biệt, phổ biến nhất, phân bố nhóm. |
| `temporal_behavior` | Giá trị có thể đổi, hiệu lực từ khi nào, snapshot/as-of. |
| `normalization_rule_version` | Phiên bản xử lý dấu, email, phone, date, address... |
| `match_usage` | Blocking / so sánh chính / dấu hiệu hỗ trợ / chỉ dùng điều tra. |
| `privacy / retention` | Phân quyền, thời hạn lưu, log an toàn, căn cứ xử lý. |

Không cần mọi trường đều trở thành “điểm số” trong mô hình. Một thuộc tính có thể hữu ích **chỉ để loại cặp ra khỏi scope**, một thuộc tính khác chỉ tạo **ứng viên**, còn một thuộc tính do owner có thẩm quyền cấp có thể là **ràng buộc mạnh**.

### 3.1. Ví dụ bảng lựa chọn cho PERSON

| Thuộc tính | Độ phân biệt | Độ ổn định | Vai trò gợi ý | Rủi ro chính |
| --- | --- | --- | --- | --- |
| Global person ID được xác minh | Rất cao **trong namespace đúng** | Tùy quy tắc cấp/tái sử dụng | Liên kết mạnh, kiểm tra nguồn | Quyền sử dụng, ID cấp sai, đổi/tái cấp. |
| Họ tên đầy đủ | Trung bình, phụ thuộc quần thể | Có thể đổi | Blocking yếu + similarity | Tên phổ biến, dấu tiếng Việt, nickname, đảo thứ tự. |
| Ngày sinh đầy đủ | Trung bình | Thường ổn định nhưng có thể sai nhập | Bổ sung name, phân biệt một số cặp | Trùng ngày sinh, nguồn chỉ biết năm sinh. |
| Email liên hệ | Có thể cao khi hiếm | Thay đổi/chia sẻ | Candidate pass, bằng chứng hỗ trợ | Alias, chuyển chủ, hộp thư chung. |
| Số điện thoại đã xác minh | Có thể cao trong một kỳ | Thay đổi, tái cấp | Candidate pass, kiểm tra bổ sung | SIM chung, sai country code. |
| Địa chỉ | Trung bình đến thấp | Thường thay đổi | Gợi ý theo khu vực, hỗ trợ review | Nhiều người cùng nơi ở, định dạng phức tạp. |
| Thành phố/khu vực | Thấp | Thay đổi | Blocking rộng khi có thêm tín hiệu | Khối rất lớn, bỏ sót khách chuyển nơi ở. |
| Giới tính/danh xưng | Thường thấp/nhạy cảm | Có thể thay đổi hoặc không phù hợp mô hình | Chỉ khi cần, có căn cứ rõ | Suy luận nhầm, thiếu dữ liệu, thiên lệch. |

Không gắn một trọng số cố định cho cả hệ thống chỉ từ bảng nhận xét. Trọng số/ngưỡng cần được **đánh giá bằng tập dữ liệu đã gán nhãn, theo mục đích sử dụng**, có giám sát khác biệt theo nguồn và nhóm.

## 4. Chuẩn bị dữ liệu: raw, canonical và khóa ứng viên yếu

**Không ghi đè raw** khi chuẩn hóa. Nên giữ ít nhất ba lớp:

1. **Raw:** giá trị đúng như nguồn cung cấp, với record ID, source, thời gian và bằng chứng.
2. **Canonical:** biểu diễn đã chuẩn hóa **ít mất thông tin nhất có thể** theo hợp đồng.
3. **Matching/blocking key:** biểu diễn **cố ý nới lỏng** để tìm cặp ứng viên; không dùng làm định danh hoặc giá trị chuẩn để sửa nguồn.

Ví dụ:

~~~text
raw_full_name       = "  NGUYỄN   VĂN  ÂN "
display_name        = "NGUYỄN VĂN ÂN"
normalized_name     = "nguyễn văn ân"
weak_name_block_key = "nguyen van an"
normalization_ver   = "ER-NAME-v1"
~~~

Tên **“Nguyễn Văn An”** và **“Nguyễn Văn Ân”** có thể cho **cùng weak_name_block_key**. Đây là **đặc điểm mong muốn của blocking** để tăng cơ hội đưa hai dòng vào tập xem xét, **không phải kết luận hai người cùng danh tính**.

### 4.1. Nhóm trạng thái cần phân biệt

| Trạng thái | Ví dụ | Cách dùng |
| --- | --- | --- |
| `PRESENT_VALID` | Ngày sinh `1994-03-05` parse đúng, đúng hợp đồng. | Có thể dùng làm tín hiệu; vẫn có thể sai sự thật. |
| `MISSING` | `NULL` hoặc không gửi trường. | Không so; cần đo completeness. |
| `PLACEHOLDER` | `"N/A"`, `"unknown"`, `"0000000000"` theo danh mục nguồn. | Không coi các placeholder giống nhau là match. |
| `MASKED` | `"***1234"` hoặc email bị che. | Không dùng làm bằng chứng full-match; có thể xử lý bằng chính sách riêng. |
| `INVALID_FORMAT` | DOB `2026-02-30` hoặc phone sai cấu trúc. | Không ép thành chuỗi “giống nhau”; chuyển kiểm tra validity. |
| `UNVERIFIED` | Email đúng cú pháp nhưng chưa xác nhận chủ sở hữu. | Tín hiệu yếu hơn verified; không gọi là định danh chắc chắn. |
| `CONFLICTING_SOURCES` | Hai nguồn có thẩm quyền ghi ngày sinh khác nhau. | Không tự chọn ngày mới nhất, cần review. |
| `NOT_APPLICABLE` | Đơn vị tổ chức không có ngày sinh cá nhân. | Bỏ khỏi **quy tắc DOB dành cho PERSON**, không coi thiếu. |

**MISSING không bằng DIFFERENT.** Hai bản ghi đều thiếu ngày sinh **không phải** hai bằng chứng ngày sinh giống nhau. Tương tự, hai dòng ghi `"unknown"` không được xem là bằng chứng match.

### 4.2. Placeholder là chính sách theo nguồn

Nguồn A có thể dùng `"N/A"` cho thiếu, còn nguồn B có thể dùng chuỗi `"NONE"` là **tên mã hợp lệ** trong một loại entity khác. Registry placeholder nên có **source/field/version**, thay vì một danh sách toàn cục quét mọi thuộc tính.

Đặc biệt: không tự xóa số `0` trong mọi trường. Có trường `quantity=0` hoàn toàn hợp lệ; nhưng `birth_date='0000-00-00'` có thể là marker nguồn cũ. Cùng một giá trị raw có ý nghĩa khác tùy **data contract**.

### 4.3. Canonical hóa phải có tính chất kiểm thử được

Một transform nên có:

- **Determinism:** cùng raw + cùng policy/version → cùng output.
- **Idempotency:** chuẩn hóa lại canonical bằng cùng quy tắc không tiếp tục biến đổi ngoài ý muốn.
- **Provenance:** truy về raw và rule version.
- **Explicit loss:** nếu bỏ dấu, giảm precision hoặc gộp các biến thể, đánh dấu đó là **weak/derived key**, không tự coi lossless.
- **Error state:** thiếu nguồn/registry/parser → `CHECK_ERROR`, không tự pass.
- **Scoping:** kết quả hợp lệ trong đúng ngôn ngữ, namespace và loại thực thể.

## 5. Chuẩn hóa họ tên tiếng Việt mà không xóa mất danh tính

### 5.1. Những phép biến đổi tương đối an toàn

Với trường **tên hiển thị** dùng cho đối sánh, có thể:

1. Giữ nguyên `raw_name`.
2. Chuẩn hóa Unicode về **NFC** khi hợp đồng cho phép.
3. Loại khoảng trắng đầu/cuối, chuẩn hóa chuỗi nhiều khoảng trắng thành một.
4. Tạo `name_comparison_norm` bằng **lowercase có chính sách locale** để so không phân biệt hoa/thường.
5. Lưu `normalization_version`; nếu engine đổi quy tắc Unicode, có thể tái lập.

Ví dụ:

~~~text
Input A: " NGUYỄN   VĂN  AN "
Input B: "Nguyễn Văn An"
Display/canonical: "Nguyễn Văn An" hoặc dạng giữ case theo chính sách
Comparison norm:  "nguyễn văn an"
~~~

**Với display name, không nhất thiết phải đổi về Title Case**: tên tổ chức, tên nước ngoài, chữ viết tắt và ngữ nghĩa viết hoa có thể bị thay đổi. Có thể giữ `display_name` từ nguồn với khoảng trắng/NFC; dùng một trường comparison riêng.

### 5.2. Bỏ dấu chỉ nên là tín hiệu ứng viên

Một key yếu có thể được tạo bằng cách bỏ dấu trong Unicode NFD, chuyển `đ` thành `d` và viết thường:

~~~text
"Nguyễn Văn An" -> "nguyen van an"
"Nguyễn Văn Ân" -> "nguyen van an"
"Đỗ"           -> "do"
"Do"           -> "do"
~~~

Những cặp trên **không nhất thiết là cùng người**. Bỏ dấu làm tăng **recall ở bước tìm ứng viên** nhưng có thể làm giảm **precision nếu dùng làm bằng chứng match cuối cùng**.

Không dùng khóa bỏ dấu để thay tên gốc trong CRM hoặc ghi vào hồ sơ khách. Nếu cần so accent-sensitive, phải giữ `name_comparison_norm` chưa bỏ dấu.

### 5.3. Thứ tự tên, nickname và cách xưng hô

- Tên tiếng Việt thường có cấu trúc **họ – tên đệm – tên**, nhưng không phải mọi record theo cấu trúc này.
- Nguồn nước ngoài có thể đảo tên hoặc chỉ gửi tên riêng.
- Prefix/hậu tố như `Mr.`, `Bà`, `Jr.` có thể là thành phần diễn giải, không phải ký tự vô nghĩa trong mọi ngữ cảnh.
- Một người có thể đổi tên hợp pháp hoặc dùng nickname; tên khác chưa chứng minh khác người.
- Hai người có họ tên giống hệt là khả năng thực tế; tên đúng cũng không chứng minh cùng người.

Nếu tách `family_name/given_name`, phải có parser phù hợp **ngôn ngữ/vùng và dữ liệu nguồn**. Một rule tách theo dấu cách đầu/cuối áp cho mọi tên toàn cầu sẽ sai với nhiều người.

## 6. Chuẩn hóa các thuộc tính khác

### 6.1. Ngày sinh: kiểu DATE và mức độ chính xác

Ngày sinh đầy đủ nên dùng `LocalDate` (Java) hoặc `DATE` (PostgreSQL), **không cần** `TIMESTAMPTZ`. Không chuyển `1994-03-05` thành `1994-03-04T17:00Z` rồi so thành ngày khác chỉ vì timezone.

| Đầu vào | Cách xử lý |
| --- | --- |
| `1994-03-05` theo ISO ngày/tháng/năm | Parse strict sang DATE; vẫn cần xác nhận độ tin cậy của nguồn. |
| `05/03/1994` | Chỉ parse nếu nguồn cam kết `dd/MM/yyyy`. |
| `03/05/1994` không có format | `AMBIGUOUS_FORMAT` nếu có thể là 03/05 hoặc 05/03. |
| `1994` | Biết **năm sinh**, không được tự thêm `01-01` rồi gọi là full DOB. |
| `2026-02-30` | `INVALID_DATE`; không làm tròn sang tháng khác. |
| DOB bị che chỉ còn năm | Giữ precision `YEAR_ONLY`, không dùng như exact full-date match. |

Ngày sinh sai thường gặp do **nhập đảo ngày/tháng**, mặc định 01/01, ước lượng năm hoặc lỗi nguồn. Một chính sách có thể tạo **gợi ý sửa** để review nhưng không tự chỉnh raw DOB thành “ngày hợp lý” rồi coi accuracy đã đạt.

### 6.2. Email: không tự áp quy tắc riêng của từng nhà cung cấp

Nên tách các bước:

1. Bảo toàn `email_raw`.
2. Parse/kiểm tra định dạng theo chuẩn và khả năng hệ thống hỗ trợ (đừng coi regex đơn giản là validator RFC đầy đủ).
3. Chuẩn hóa **domain** theo IDNA/ASCII và lowercase khi phù hợp.
4. Giữ **local part** theo hợp đồng; nhiều hệ thống dùng email không phân biệt hoa/thường, nhưng không phải mọi mail server đều cam kết như nhau.
5. Không mặc định xóa dấu chấm hoặc phần `+tag` trong local part: đây là **quy tắc riêng từng nhà cung cấp**, không phải chuẩn chung.
6. Phân biệt `SYNTAX_VALID` với `CONFIRMED_OWNER` và thời điểm xác minh.

Ví dụ:

~~~text
Raw:       An.Nguyen+shop@Example.COM
Domain:    example.com
Local:     An.Nguyen+shop
Safe comparison key (minh họa): An.Nguyen+shop@example.com
~~~

Một email được xác nhận có thể thuộc **hộp thư chung** hoặc đổi người quản lý. Match theo email đơn lẻ chỉ nên là **tín hiệu ứng viên** hoặc bằng chứng theo chính sách, không mặc định đủ cho gộp hồ sơ.

### 6.3. Điện thoại: dùng quốc gia và thư viện phù hợp

Đầu vào:

~~~text
090 123 4567
+84 90 123 4567
0084-90-123-4567
~~~

có thể được giải về cùng số chuẩn **E.164** trong ngữ cảnh Việt Nam, **nếu** loại số và quy tắc nguồn xác nhận. Tuy nhiên:

- Không chỉ xóa mọi ký tự không phải số rồi gắn `+84`; một số có thể thuộc quốc gia khác hoặc có extension.
- Không tự thêm mã quốc gia từ **vị trí máy chủ**.
- Dùng thư viện được duy trì, như thư viện phân tích số điện thoại phù hợp và metadata vùng, để parse/validate theo country hint có căn cứ.
- Ghi `phone_e164`, `country_hint_source`, `phone_parse_state`, `phone_verified_at`.
- **Hợp lệ về cấu trúc** không đồng nghĩa số đang hoạt động hoặc người cần đối sánh đang sở hữu số.

Số điện thoại có thể **tái cấp** hoặc dùng chung; nếu `phone_verified_at` quá cũ, giảm mức tin cậy theo chính sách.

### 6.4. Địa chỉ: chuẩn hóa cấu trúc, không gộp cư dân

Địa chỉ thường có nhiều thành phần: quốc gia, tỉnh/thành, quận/huyện, đường, số nhà, căn hộ, mã bưu chính và thông tin không chính thức.

| Trường | Biến đổi gợi ý | Cảnh báo |
| --- | --- | --- |
| `country_code` | ISO country code theo hợp đồng. | Không suy từ ngôn ngữ tên. |
| `province/city` | Mã vùng có version và ngày hiệu lực khi cần. | Địa giới hành chính có thể đổi. |
| `street_name` | Chuẩn hóa Unicode/khoảng trắng và từ viết tắt **theo vùng**. | “St” có thể nhiều nghĩa, không thay toàn cục. |
| `house_no / unit` | Tách cấu phần, giữ cả gốc. | Sai căn hộ có thể biến hai hộ thành một địa chỉ. |
| `postal_code` | Chuẩn hóa theo quốc gia, giữ số 0 đầu. | Không ép thành kiểu số nguyên. |
| `geo_coordinates` | Vị trí địa lý, độ tin cậy và nguồn. | Cùng tọa độ có thể là một chung cư nhiều hộ. |

Hai người ở cùng nhà **không đồng nghĩa cùng thực thể**. Một người đổi nơi ở cũng không phải **thực thể mới**. Địa chỉ nên là tín hiệu hỗ trợ và có hiệu lực thời gian khi cần.

### 6.5. Mã định danh nhạy cảm và dữ liệu bảo mật

Nếu được phép sử dụng số giấy tờ, mã thuế hoặc định danh khác:

- Chỉ dùng khi có **mục đích hợp lệ, quyền truy cập và điều kiện bảo vệ dữ liệu** được phê duyệt.
- Không log trực tiếp các giá trị này trong bảng theo dõi DQ công khai.
- Không coi `SHA-256(value)` không có khóa là đủ để bảo vệ mã ít không gian giá trị khỏi dò ngược.
- Nếu cần tạo khóa so sánh bảo mật, cân nhắc **HMAC có khóa được quản trị** hoặc dịch vụ tokenization đã phê duyệt, với quy tắc namespace và rotation rõ.
- Cần quản trị **key version** và cách so qua key rotation, không tự gộp mọi hash không bằng nhau thành “khác người”.

Giữ dữ liệu gốc và bằng chứng ở kho có phân quyền, tuân thủ thời hạn lưu và quy trình xóa theo chính sách. Đừng thu thập thêm PII chỉ vì có thể làm tăng điểm số thuật toán.

## 7. Ví dụ xuyên suốt: các bản ghi nhìn giống nhưng không chắc cùng người

Dataset giả lập:

| Record | Tenant / nguồn | Tên | Ngày sinh | Liên hệ | Đánh giá ban đầu |
| --- | --- | --- | --- | --- | --- |
| R01 | A / CRM | Nguyễn Văn An | 1994-03-05 | Phone đã xác minh `+84901234567` | Hồ sơ cần liên kết. |
| R02 | A / APP | Nguyen Van An | 1994-03-05 | Cùng phone đã xác minh | **Ứng viên mạnh**, vẫn cần chính sách xác minh danh tính. |
| R03 | A / POS | Nguyễn Văn An | 1994-03-05 | Phone khác, không xác minh | Tên + DOB giống nhưng **chưa đủ** để gộp. |
| R04 | A / APP | Nguyễn Văn Ân | 1994-03-05 | Không có phone; email chưa xác minh | Sau bỏ dấu có thể chung blocking key với R01, **không phải cùng người theo bằng chứng hiện có**. |
| R05 | A / CRM | Trần Minh Châu | Không có | Email hộ gia đình dùng chung | Email chung là ứng viên yếu; không tự gộp. |
| R06 | B / CRM | Nguyễn Văn An | 1994-03-05 | Cùng tên/định dạng | **Ngoài phạm vi tenant A**, không đối sánh nếu policy không cho phép. |

**Nhận định đúng:**

- R01/R02 nên xuất hiện trong tập **candidate pairs**.
- R01/R03 cũng có thể xuất hiện nhờ tên + DOB, nhưng không được tự coi match.
- R01/R04 có thể xuất hiện nếu dùng **weak name key**; cần giữ dạng có dấu để so và đánh giá.
- R05 có thể liên kết đến **một mối quan hệ hộ gia đình**, không nhất thiết cùng người.
- R06 phải bị chặn theo **scope/tenant**.

Ví dụ này cố ý **không khẳng định cặp nào chắc chắn cùng người**: muốn có ground truth phải có người/nguồn có thẩm quyền xác nhận. Đó là điểm cốt lõi để tránh biến mô hình tìm ứng viên thành công cụ gộp sai hồ sơ.

## 8. Mô hình dữ liệu để profiling và chuẩn bị đối sánh

Giả sử có bảng nguồn ở một snapshot đã chốt:

~~~text
raw_people(
    record_id TEXT PRIMARY KEY,          -- ID kỹ thuật toàn cục trong snapshot
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    full_name_raw TEXT,
    birth_date_raw TEXT,
    email_raw TEXT,
    phone_raw TEXT,
    address_raw TEXT,
    country_code TEXT,
    source_updated_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
)
~~~

Sau chuẩn hóa, bảng kết quả có thể là:

~~~text
prepared_people(
    record_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    prep_version TEXT NOT NULL,
    full_name_display TEXT,
    full_name_norm TEXT,                 -- giữ dấu, phục vụ so sánh
    name_block_key TEXT,                -- bỏ dấu: CHỈ tìm ứng viên
    birth_date DATE,
    birth_date_state TEXT,              -- PARSED / MISSING / INVALID / ...
    email_contact_key TEXT,
    email_state TEXT,                   -- PARSED / MISSING / INVALID
    email_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    phone_e164 TEXT,
    phone_state TEXT,                   -- E164_VALID / MISSING / INVALID
    phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
    city_norm TEXT,
    postal_code_norm TEXT,
    prep_at TIMESTAMPTZ NOT NULL
)
~~~

**Giả định bắt buộc cho SQL của bài:** `source_snapshot_id = 'ER-SNAP-001'` là **tập đầu vào đã chốt** của đợt đối sánh. `prep_version = 'ER-PREP-v1'` là một phiên bản quy tắc chuẩn bị. Mỗi `record_id` biểu diễn **một bản ghi logic cần đối sánh**, không phải mỗi retry vật lý; nếu nguồn có nhiều bản lịch sử, chọn phiên bản theo `as_of`/valid-time trước hoặc thiết kế so theo lịch sử riêng.

### 8.1. Bảo đảm không mất lineage khi chuẩn hóa

Các cột `record_id`, `tenant_id`, `source_system`, `source_record_id`, `source_snapshot_id` phải được truyền nguyên/đúng hợp đồng. Bất kỳ phép ghép nào đổi namespace hoặc thiếu record ID phải trả **CHECK_ERROR/INVALID_CONTEXT**; không tự ghép qua tên chỉ vì mã nguồn rỗng.

Khi chuẩn hóa thay đổi, không ghi đè `prepared_people` phiên bản cũ và xóa hết dấu vết: cần lưu snapshot/version hoặc cơ chế tái tạo được. Một `name_block_key` mới có thể tạo **những cặp ứng viên khác hẳn**.

## 9. SQL PostgreSQL: profiling thuộc tính trước khi đối sánh

### 9.1. Đo completeness và trường placeholder theo nguồn

Truy vấn này giúp đánh giá **cột nào có thể dùng làm tín hiệu** trong snapshot đang chuẩn bị:

~~~sql
SELECT
    tenant_id, source_system,
    COUNT(*) AS source_records,
    COUNT(*) FILTER (
        WHERE full_name_raw IS NULL
           OR BTRIM(full_name_raw) = ''
    ) AS missing_name,
    COUNT(*) FILTER (
        WHERE full_name_raw IS NOT NULL
          AND UPPER(BTRIM(full_name_raw)) IN (
              'N/A', 'UNKNOWN', 'KHONG RO'
          )
    ) AS name_placeholders,
    COUNT(*) FILTER (
        WHERE birth_date_raw IS NULL
           OR BTRIM(birth_date_raw) = ''
    ) AS missing_dob,
    COUNT(*) FILTER (
        WHERE email_raw IS NULL OR BTRIM(email_raw) = ''
    ) AS missing_email,
    COUNT(*) FILTER (
        WHERE phone_raw IS NULL OR BTRIM(phone_raw) = ''
    ) AS missing_phone,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE full_name_raw IS NOT NULL
              AND BTRIM(full_name_raw) <> ''
              AND UPPER(BTRIM(full_name_raw)) NOT IN (
                  'N/A', 'UNKNOWN', 'KHONG RO'
              )
        ) / NULLIF(COUNT(*), 0), 2
    ) AS usable_name_pct
FROM raw_people
WHERE source_snapshot_id = 'ER-SNAP-001'
GROUP BY tenant_id, source_system
ORDER BY source_records DESC;
~~~

**Chú ý:**

- Danh sách placeholder trên **chỉ là ví dụ** và phải được xác nhận theo source/field. Không tự coi mọi chuỗi `"UNKNOWN"` trong tất cả loại thực thể là thiếu.
- `missing_email` chỉ đo có raw; không chứng minh email đúng định dạng hoặc được xác minh.
- Một tên có mặt nhưng là `"A"` hoặc chứa ký tự không hợp lệ vẫn có thể không đủ để tạo feature hữu ích.
- `COUNT(*)` là **số record trong snapshot**, không phải số người duy nhất; nếu raw có retry, kiểm tra uniqueness trước.

### 9.2. Kiểm tra bản ghi nguồn có khóa trùng trong snapshot

Trước entity matching, xác định liệu mỗi `(tenant_id, source_system, source_record_id)` có đúng **một record hiện hành** trong snapshot đã chọn không:

~~~sql
SELECT
    tenant_id, source_system, source_record_id,
    COUNT(*) AS rows_in_snapshot
FROM raw_people
WHERE source_snapshot_id = 'ER-SNAP-001'
GROUP BY tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1
ORDER BY rows_in_snapshot DESC, tenant_id, source_system;
~~~

Nếu bảng cố ý có **nhiều phiên bản lịch sử**, cùng source ID xuất hiện nhiều lần có thể đúng; khi đó phải đổi grain thành `(source ID, version)` hoặc chọn đúng version tại `as_of`. Không dùng `ROW_NUMBER() = 1` tùy ý để che hai phiên bản mâu thuẫn.

Khi cùng khóa nguồn có hai dòng hiện hành và payload khác nhau, hãy phân loại là **conflict/uniqueness của nguồn** trước khi coi chúng là hai thực thể để match.

### 9.3. Phân bố tên chuẩn hóa và độ phân biệt

Giả sử `prepared_people` đã được tạo có version:

~~~sql
SELECT
    tenant_id,
    name_block_key,
    COUNT(*) AS records_in_block,
    COUNT(DISTINCT source_system) AS source_count,
    COUNT(DISTINCT full_name_norm) AS distinct_accent_sensitive_names
FROM prepared_people
WHERE source_snapshot_id = 'ER-SNAP-001'
  AND prep_version = 'ER-PREP-v1'
  AND name_block_key IS NOT NULL
  AND BTRIM(name_block_key) <> ''
GROUP BY tenant_id, name_block_key
HAVING COUNT(*) > 1
ORDER BY records_in_block DESC
LIMIT 50;
~~~

Một `name_block_key` xuất hiện 5.000 lần là **block quá rộng** nếu áp dụng JOIN mọi cặp trong block. Dùng tên yếu trong khâu blocking có thể hữu ích, nhưng **không được coi 5.000 record là cùng một người**. Số cặp có thể tăng theo \(\frac{n(n-1)}{2}\).

### 9.4. Data profiling sau chuẩn hóa phải bao gồm lỗi chuyển đổi

~~~sql
SELECT
    tenant_id, source_system,
    COUNT(*) AS prepared_records,
    COUNT(*) FILTER (
        WHERE birth_date_state = 'PARSED'
    ) AS dob_parsed,
    COUNT(*) FILTER (
        WHERE birth_date_state = 'INVALID'
    ) AS dob_invalid,
    COUNT(*) FILTER (
        WHERE email_state = 'PARSED'
    ) AS email_parsed,
    COUNT(*) FILTER (
        WHERE email_confirmed = TRUE
    ) AS email_confirmed_records,
    COUNT(*) FILTER (
        WHERE phone_state = 'E164_VALID'
    ) AS phones_format_valid,
    COUNT(*) FILTER (
        WHERE phone_state = 'E164_VALID'
          AND phone_verified = TRUE
    ) AS phones_verified
FROM prepared_people
WHERE source_snapshot_id = 'ER-SNAP-001'
  AND prep_version = 'ER-PREP-v1'
GROUP BY tenant_id, source_system
ORDER BY prepared_records DESC;
~~~

**Không đánh đồng số điện thoại E.164 hợp lệ với đã xác minh**, hay DOB `PARSED` với DOB đã được cơ quan có thẩm quyền xác nhận. Nếu các giá trị được parse nhưng là placeholder **01/01** của nguồn, cần rule profiling/nguồn riêng.

## 10. Blocking: giảm số cặp nhưng vẫn tìm được người giống nhau

Với \(n\) bản ghi, so mọi cặp không thứ tự cần:

\[
\frac{n(n-1)}{2}.
\]

Với 1.000.000 bản ghi, đó là **499.999.500.000 cặp** (xấp xỉ 500 tỷ), thường quá tốn kém. **Blocking/candidate generation** chọn một tập cặp đáng kiểm tra dựa trên các khóa, không khẳng định chúng là match.

### 10.1. Blocking một đường dễ bỏ sót cặp đúng

Nếu chỉ lấy ứng viên khi **ngày sinh trùng**, mọi khách cùng người nhưng thiếu DOB ở một nguồn sẽ **không được xét**. Nếu chỉ lấy khi **tên bỏ dấu trùng**, những người đổi tên hoặc bị lỗi chính tả nặng cũng bị bỏ sót.

Vì vậy nên có **nhiều blocking pass độc lập**:

| Pass | Điều kiện tạo ứng viên | Cần chú ý |
| --- | --- | --- |
| **A — điện thoại đã xác minh** | Cùng `phone_e164`, hợp đồng cho phép đối sánh trong tenant. | Số có thể dùng chung/tái cấp; chỉ là ứng viên. |
| **B — email đã xác minh** | Cùng `email_contact_key`, cả hai đã confirm. | Hộp thư chung và alias cần xử lý; không tự gộp. |
| **C — tên yếu + DOB hợp lệ** | Cùng `name_block_key` và `birth_date`. | Tên phổ biến tạo block lớn; DOB có thể sai. |
| **D — tên/địa lý hoặc nguồn khác** | Ví dụ postal code + tên gần đúng, theo hợp đồng. | Chỉ thêm nếu có căn cứ, đánh giá false positives và chi phí. |

Một cặp có thể xuất hiện trong **nhiều pass**; cần **khử trùng cặp ứng viên** theo `(scope, left_id, right_id, version)` nhưng giữ danh sách lý do tạo ứng viên.

### 10.2. SQL PostgreSQL: ba pass tạo ứng viên có kiểm soát

Mã giả định bảng `prepared_people` đã được kiểm tra khóa, chỉ có một dòng mỗi `record_id`, cùng snapshot/normalization version, và việc đối sánh chỉ được phép **trong cùng tenant**.

~~~sql
WITH scoped AS (
    SELECT *
    FROM prepared_people
    WHERE source_snapshot_id = 'ER-SNAP-001'
      AND prep_version = 'ER-PREP-v1'
      AND tenant_id IS NOT NULL
      AND BTRIM(tenant_id) <> ''
),
phone_pass AS (
    SELECT
        a.tenant_id, a.record_id AS left_id,
        b.record_id AS right_id,
        'VERIFIED_PHONE' AS blocking_reason
    FROM scoped AS a
    JOIN scoped AS b
      ON b.tenant_id = a.tenant_id
     AND b.record_id > a.record_id
     AND b.phone_e164 = a.phone_e164
    WHERE a.phone_e164 IS NOT NULL
      AND BTRIM(a.phone_e164) <> ''
      AND a.phone_state = 'E164_VALID'
      AND b.phone_state = 'E164_VALID'
      AND a.phone_verified = TRUE
      AND b.phone_verified = TRUE
),
email_pass AS (
    SELECT
        a.tenant_id, a.record_id AS left_id,
        b.record_id AS right_id,
        'CONFIRMED_EMAIL' AS blocking_reason
    FROM scoped AS a
    JOIN scoped AS b
      ON b.tenant_id = a.tenant_id
     AND b.record_id > a.record_id
     AND b.email_contact_key = a.email_contact_key
    WHERE a.email_contact_key IS NOT NULL
      AND BTRIM(a.email_contact_key) <> ''
      AND a.email_state = 'PARSED'
      AND b.email_state = 'PARSED'
      AND a.email_confirmed = TRUE
      AND b.email_confirmed = TRUE
),
name_dob_blocks AS (
    SELECT
        tenant_id, name_block_key, birth_date,
        COUNT(*) AS block_size
    FROM scoped
    WHERE name_block_key IS NOT NULL
      AND BTRIM(name_block_key) <> ''
      AND birth_date IS NOT NULL
      AND birth_date_state = 'PARSED'
    GROUP BY tenant_id, name_block_key, birth_date
    HAVING COUNT(*) BETWEEN 2 AND 100
),
name_dob_pass AS (
    SELECT
        a.tenant_id, a.record_id AS left_id,
        b.record_id AS right_id,
        'WEAK_NAME_AND_DOB' AS blocking_reason
    FROM name_dob_blocks AS blk
    JOIN scoped AS a
      ON a.tenant_id = blk.tenant_id
     AND a.name_block_key = blk.name_block_key
     AND a.birth_date = blk.birth_date
     AND a.birth_date_state = 'PARSED'
    JOIN scoped AS b
      ON b.tenant_id = a.tenant_id
     AND b.name_block_key = a.name_block_key
     AND b.birth_date = a.birth_date
     AND b.birth_date_state = 'PARSED'
     AND b.record_id > a.record_id
),
all_passes AS (
    SELECT * FROM phone_pass
    UNION ALL
    SELECT * FROM email_pass
    UNION ALL
    SELECT * FROM name_dob_pass
)
SELECT
    tenant_id, left_id, right_id,
    STRING_AGG(
        DISTINCT blocking_reason, ', '
        ORDER BY blocking_reason
    ) AS blocking_evidence
FROM all_passes
GROUP BY tenant_id, left_id, right_id
ORDER BY tenant_id, left_id, right_id;
~~~

**Vì sao thiết kế như vậy?**

1. Điều kiện `b.record_id > a.record_id` chỉ tạo **một chiều** của cặp và bỏ tự so một record. `record_id` được giả định có thứ tự xác định, duy nhất trên tập. Nếu ID không toàn cục, cần canonical pair key gồm namespace.
2. Điều kiện `tenant_id` chặn **đối sánh vượt quyền** trong ví dụ.
3. **Không coi NULL = NULL là cùng email/phone/ngày sinh.** Mỗi pass chỉ dùng giá trị đã chuẩn bị hợp lệ.
4. `UNION ALL` giữ **các lý do độc lập** tạo cặp; `GROUP BY` gom một cặp ứng viên duy nhất, `STRING_AGG(DISTINCT ...)` vẫn giữ provenance.
5. Block `name+dob` quá 100 record **bị loại khỏi pass này để giới hạn chi phí**, **không** được coi những người trong block đó là “không thể match”. Cần thống kê số block/cặp bị bỏ và có **pass khác** hoặc review/routing bổ sung.
6. Điện thoại/email đã confirm chỉ giúp tìm ứng viên. Một số/email có thể được nhiều người chia sẻ; **không phải câu lệnh merge**.
7. Kết quả là tập ứng viên **theo một snapshot và prep version**. Phải ghi hai giá trị đó khi lưu `entity_match_candidates` để tái lập.

**Giới hạn vận hành:** trường phone/email quá phổ biến cũng có thể tạo block cực lớn; cần kiểm tra kích thước mọi pass, khóa placeholder, tài khoản chung, mức skew và giới hạn chi phí. Trong production, dùng index/phân vùng, join trên key đã materialize và có cảnh báo cho block bị cắt; không áp một limit thầm lặng khiến recall rơi mà dashboard không biết.

### 10.3. SQL: tìm block tên/ngày sinh bị giới hạn

~~~sql
SELECT
    tenant_id, name_block_key, birth_date,
    COUNT(*) AS block_size,
    (COUNT(*)::numeric * (COUNT(*) - 1) / 2)
        AS possible_pair_count
FROM prepared_people
WHERE source_snapshot_id = 'ER-SNAP-001'
  AND prep_version = 'ER-PREP-v1'
  AND name_block_key IS NOT NULL
  AND BTRIM(name_block_key) <> ''
  AND birth_date IS NOT NULL
  AND birth_date_state = 'PARSED'
GROUP BY tenant_id, name_block_key, birth_date
HAVING COUNT(*) > 100
ORDER BY possible_pair_count DESC;
~~~

Phải báo `excluded_block_count`, tổng `possible_pair_count` bị giới hạn và **candidate recall theo tập nhãn**. Một block đông có thể là tên phổ biến hợp lệ, nguồn bị lặp dữ liệu, placeholder chưa loại hoặc dữ liệu sinh test; nguyên nhân khác nhau cần biện pháp khác nhau.

### 10.4. Blocking bằng fuzzy name: nên thận trọng

PostgreSQL có extension `pg_trgm` hỗ trợ độ giống ký tự cho text (ví dụ hàm `similarity` khi extension được bật). Dù vậy, JOIN tất cả record bằng một điều kiện fuzzy vẫn có thể quá tốn chi phí và phát sinh nhiều cặp sai.

Nếu cần tìm tên gần giống:

- Kết hợp một **block phụ có độ phân biệt** (địa lý, năm sinh, token, mã nguồn được xác minh) trước.
- So fuzzy **sau** khi đã thu nhỏ tập.
- Không dùng một ngưỡng similarity toàn cục chưa đánh giá với tiếng Việt/nguồn dữ liệu.
- Kiểm thử **tên có dấu/không dấu, nickname, tên gần giống nhưng khác người**, tránh dùng kết quả fuzzy như một số định danh.

## 11. Trích xuất đặc trưng so khớp (pair features)

**Tạo ứng viên** và **quyết định hai record có cùng thực thể** là hai bước khác nhau. Sau blocking, ta lấy những thuộc tính **có thể so và đủ tin cậy** để tạo **bằng chứng từng cặp**.

| Feature | Khi nào tính? | Giá trị nên giữ | Cách hiểu |
| --- | --- | --- | --- |
| `name_exact_accent_sensitive` | Hai tên canonical không rỗng. | MATCH / DIFFERENT / UNKNOWN. | MATCH không đủ để gộp. |
| `name_weak_block_equal` | Hai weak key có mặt. | MATCH / DIFFERENT / UNKNOWN. | Chỉ là tín hiệu yếu; đã bỏ dấu có mất thông tin. |
| `name_similarity` | Hai tên đủ điều kiện so. | Điểm 0–1 + thuật toán/version. | Tính chất phụ thuộc ngôn ngữ, length và thuật toán. |
| `birth_date_equal` | Hai DOB **đầy đủ** và hợp lệ. | MATCH / DIFFERENT / UNKNOWN. | Khác DOB có thể là sai nhập; cần nguồn tin cậy trước khi loại. |
| `email_equal` | Hai email parse được theo cùng quy tắc. | MATCH / DIFFERENT / UNKNOWN. | Có thể chia sẻ/alias, cần kiểm tra trạng thái xác minh. |
| `verified_phone_equal` | Hai phone E.164 được xác minh trong khoảng hiệu lực phù hợp. | MATCH / DIFFERENT / UNKNOWN. | Cùng phone không luôn cùng người; thời điểm sở hữu quan trọng. |
| `address_relation` | Hai địa chỉ chuẩn hóa và có thời điểm. | MATCH / DIFFERENT / UNKNOWN. | Cùng địa chỉ không phải cùng người. |
| `source_authority` | Nguồn/thuộc tính có chứng cứ xác minh. | Mức tin cậy + provenance. | Dùng để phân tầng bằng chứng, không tự biến thành score nhị phân. |
| `known_conflict` | Hai giá trị đã xác minh không tương thích theo hợp đồng. | Cờ + loại xung đột. | Có thể chặn auto-link hoặc chuyển review bắt buộc. |

### 11.1. UNKNOWN khác DIFFERENT

Ví dụ:

~~~text
Record A: DOB = NULL
Record B: DOB = NULL       -> UNKNOWN, không phải MATCH

Record C: DOB = 1994-03-05
Record D: DOB = NULL       -> UNKNOWN, không phải DIFFERENT

Record E: DOB = 1994-03-05
Record F: DOB = 1994-03-06 -> DIFFERENT, nếu cả hai DOB đầy đủ và so được
~~~

Chỉ đưa ra `DIFFERENT` khi cả hai phía đều có **giá trị hợp lệ để so**. Sau đó, việc `DIFFERENT` có đủ để loại cặp không lại là **quy tắc nghiệp vụ riêng**. Với ngày sinh tự khai, một ngày khác có thể là lỗi nhập, không phải bằng chứng không cùng người tuyệt đối.

### 11.2. SQL PostgreSQL: so feature của các ứng viên

Giả sử hệ thống đã lưu kết quả candidate generation vào bảng `entity_match_candidates` với `tenant_id`, `left_id`, `right_id`, `source_snapshot_id`, `prep_version` và `blocking_evidence`; mỗi cặp là duy nhất trong scope.

Nếu tổ chức đã **cho phép extension `pg_trgm`**, có thể tạo và dùng hàm `similarity`. Tạo extension có thể yêu cầu quyền DB; không tự chạy DDL trên production chỉ để làm thử:

~~~sql
-- Chỉ thực hiện khi DBA/chính sách cho phép:
-- CREATE EXTENSION IF NOT EXISTS pg_trgm;

SELECT
    c.tenant_id, c.left_id, c.right_id,
    c.blocking_evidence,
    CASE
        WHEN a.full_name_norm IS NULL OR b.full_name_norm IS NULL
            THEN NULL
        ELSE (a.full_name_norm = b.full_name_norm)
    END AS exact_name_equal,
    CASE
        WHEN a.full_name_norm IS NULL OR b.full_name_norm IS NULL
            THEN NULL
        ELSE ROUND(
            similarity(a.full_name_norm, b.full_name_norm)::numeric,
            3
        )
    END AS trigram_name_similarity,
    CASE
        WHEN a.birth_date_state = 'PARSED'
         AND b.birth_date_state = 'PARSED'
         AND a.birth_date IS NOT NULL
         AND b.birth_date IS NOT NULL
            THEN (a.birth_date = b.birth_date)
        ELSE NULL
    END AS full_dob_equal,
    CASE
        WHEN a.email_state = 'PARSED'
         AND b.email_state = 'PARSED'
         AND a.email_contact_key IS NOT NULL
         AND b.email_contact_key IS NOT NULL
            THEN (a.email_contact_key = b.email_contact_key)
        ELSE NULL
    END AS email_equal,
    CASE
        WHEN a.phone_state = 'E164_VALID'
         AND b.phone_state = 'E164_VALID'
         AND a.phone_verified AND b.phone_verified
         AND a.phone_e164 IS NOT NULL
         AND b.phone_e164 IS NOT NULL
            THEN (a.phone_e164 = b.phone_e164)
        ELSE NULL
    END AS verified_phone_equal
FROM entity_match_candidates AS c
JOIN prepared_people AS a
  ON a.record_id = c.left_id
 AND a.tenant_id = c.tenant_id
 AND a.source_snapshot_id = c.source_snapshot_id
 AND a.prep_version = c.prep_version
JOIN prepared_people AS b
  ON b.record_id = c.right_id
 AND b.tenant_id = c.tenant_id
 AND b.source_snapshot_id = c.source_snapshot_id
 AND b.prep_version = c.prep_version
WHERE c.source_snapshot_id = 'ER-SNAP-001'
  AND c.prep_version = 'ER-PREP-v1';
~~~

**Cách dùng đúng:**

- `NULL` trong feature kết quả nghĩa là **chưa đủ điều kiện so**, không được `COALESCE(feature, FALSE)` nếu mục tiêu là giữ UNKNOWN tách biệt.
- `similarity` là một **điểm giống chữ**, không phải xác suất hai record cùng người. Không gọi điểm `0.9` là “90% chắc chắn cùng người”.
- `email_equal` ở đây kiểm tra **giá trị đã chuẩn hóa**, không xác minh người sở hữu. `verified_phone_equal` cần cả format và verification.
- Phép JOIN giữ nguyên snapshot/version và tenant để không trộn đặc trưng từ hai lần chuẩn bị khác nhau.
- Một cặp ứng viên có thể có `name_similarity` cao nhưng DOB hay ID đã xác minh xung đột; cần rule review/rủi ro chứ không tự merge.

### 11.3. Không cộng trùng bằng chứng có tương quan

Họ tên gốc, tên viết thường, tên bỏ dấu và điểm trigram đều được suy từ **cùng một nguồn dữ liệu họ tên**. Nếu mô hình cộng cả bốn như bốn bằng chứng độc lập, điểm có thể tăng ảo.

Tương tự:

- Email và username có thể cùng được tạo từ một trường.
- Phone từ CRM và phone trong APP có thể cùng được đồng bộ từ một nguồn trước đó.
- Địa chỉ giao hàng và địa chỉ thanh toán có thể cùng được sao chép.

Khi đánh giá mô hình, phải ghi **lineage và mức tương quan của thuộc tính**. Không mặc nhiên coi “có 4 field match” là có 4 bằng chứng độc lập.

## 12. Java 17+: chuẩn bị tên, ngày sinh và email

Ví dụ Java này tập trung vào **chuẩn bị feature**, không tự quyết định gộp người. Nó dùng `Normalizer` để bảo toàn dạng canonical tên và tạo key yếu có mất thông tin, `LocalDate` để parse ngày sinh ISO chặt, đồng thời minh họa chuẩn hóa **domain** email mà không xóa dấu chấm/`+tag` hoặc tự lowercase local part.

~~~java
import java.net.IDN;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Locale;

enum ValueState {
    PRESENT,
    MISSING,
    INVALID,
    UNVERIFIED
}

record TextFeature(
        String canonical,
        String weakBlockKey,
        ValueState state) {}

record DateFeature(
        LocalDate value,
        ValueState state) {}

record EmailFeature(
        String comparisonKey,
        ValueState state) {}

record RawPerson(
        String recordId,
        String tenantId,
        String sourceSystem,
        String sourceRecordId,
        String fullNameRaw,
        String birthDateRaw,
        String emailRaw) {}

record PreparedPerson(
        String recordId,
        String tenantId,
        String sourceSystem,
        String sourceRecordId,
        TextFeature name,
        DateFeature birthDate,
        EmailFeature email,
        String prepVersion) {}

final class PersonFeaturePreparation {
    static final String PREP_VERSION = "ER-PREP-v1";

    private static boolean missing(String value) {
        return value == null || value.isBlank();
    }

    static TextFeature prepareName(String raw) {
        if (missing(raw)) {
            return new TextFeature(null, null, ValueState.MISSING);
        }

        // NFC giữ phân biệt dấu tiếng Việt trong giá trị canonical.
        String display = Normalizer
                .normalize(raw.strip(), Normalizer.Form.NFC)
                .replaceAll("(?U)\\s+", " ");
        if (display.isBlank()) {
            return new TextFeature(null, null, ValueState.MISSING);
        }

        // Locale.ROOT cho khóa so sánh minh họa. Quy tắc case
        // cho đa ngôn ngữ thật cần được kiểm thử/version hóa.
        String canonical = display.toLowerCase(Locale.ROOT);

        // CHỈ dành cho blocking: bỏ dấu làm mất khả năng
        // phân biệt "An" và "Ân", "Đỗ" và "Do".
        String weak = Normalizer.normalize(
                canonical, Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "")
                .replace('đ', 'd');

        return new TextFeature(
                canonical, weak, ValueState.PRESENT);
    }

    static DateFeature prepareBirthDate(String raw) {
        if (missing(raw)) {
            return new DateFeature(null, ValueState.MISSING);
        }
        try {
            // Hợp đồng yêu cầu yyyy-MM-dd, full date.
            LocalDate date = LocalDate.parse(
                    raw.strip(), DateTimeFormatter.ISO_LOCAL_DATE);
            return new DateFeature(date, ValueState.PRESENT);
        } catch (DateTimeParseException e) {
            return new DateFeature(null, ValueState.INVALID);
        }
    }

    static EmailFeature prepareEmail(String raw) {
        if (missing(raw)) {
            return new EmailFeature(null, ValueState.MISSING);
        }

        // Parser minh họa cho tập con đơn giản; production
        // cần thư viện/validator phù hợp hợp đồng email.
        String value = raw.strip();
        int at = value.indexOf('@');
        if (at <= 0 || at != value.lastIndexOf('@')
                || at >= value.length() - 1
                || value.matches(".*\\s+.*")) {
            return new EmailFeature(null, ValueState.INVALID);
        }
        String localPart = value.substring(0, at);
        String rawDomain = value.substring(at + 1);
        try {
            String domain = IDN.toASCII(
                    rawDomain, IDN.USE_STD3_ASCII_RULES)
                    .toLowerCase(Locale.ROOT);
            if (domain.isBlank()) {
                return new EmailFeature(null, ValueState.INVALID);
            }
            // Không sửa localPart, không bỏ +tag/dấu chấm.
            String key = localPart + "@" + domain;
            return new EmailFeature(key, ValueState.UNVERIFIED);
        } catch (IllegalArgumentException e) {
            return new EmailFeature(null, ValueState.INVALID);
        }
    }

    static PreparedPerson prepare(RawPerson raw) {
        if (raw == null || missing(raw.recordId())
                || missing(raw.tenantId())
                || missing(raw.sourceSystem())
                || missing(raw.sourceRecordId())) {
            throw new IllegalArgumentException(
                    "Missing source identity/namespace");
        }

        return new PreparedPerson(
                raw.recordId(), raw.tenantId(),
                raw.sourceSystem(), raw.sourceRecordId(),
                prepareName(raw.fullNameRaw()),
                prepareBirthDate(raw.birthDateRaw()),
                prepareEmail(raw.emailRaw()),
                PREP_VERSION);
    }
}
~~~

**Giải thích:**

1. `recordId` và namespace nguồn được kiểm tra **trước** khi chuẩn bị; không gán khóa tự tạo từ tên/email.
2. NFC cho tên canonical giữ dấu; **weakBlockKey bỏ dấu chỉ phục vụ blocking**, không dùng để kết luận cùng người.
3. `LocalDate.parse` xử lý kiểu DATE không phụ thuộc timezone. Nó chứng minh **ngày đúng định dạng**, không chứng minh ngày sinh đúng thực tế.
4. `UNVERIFIED` của email nghĩa là đã tạo được comparison key trong **tập con format minh họa**, nhưng **chưa xác nhận người sở hữu**. Production cần trạng thái parse hợp lệ riêng và trạng thái ownership verification riêng.
5. Email parser ở đây **không hỗ trợ toàn bộ cú pháp RFC**, ví dụ quoted local parts phức tạp, và không kiểm tra domain có thể nhận mail. Không dùng mã này để thay bộ validator email trong production.
6. Phần Java **không triển khai phone E.164 bằng xóa ký tự**, vì cần metadata/thuật toán theo quốc gia; một thư viện được kiểm định phải chuẩn bị phone và verification state.
7. Tập placeholder/giá trị được che chưa được xử lý ở mã để tránh giả định toàn cục; tầng nhập dữ liệu phải áp **source-specific policy** và trả đúng trạng thái trước khi dùng các hàm trên.
8. Ví dụ không log raw PII. Khi cần điều tra, lưu tham chiếu đến kho có phân quyền và version của phép chuẩn hóa.

### 12.1. Java: so ba trạng thái, không biến NULL thành match

~~~java
enum Evidence {
    MATCH,
    DIFFERENT,
    UNKNOWN
}

record PairEvidence(
        Evidence canonicalName,
        Evidence weakName,
        Evidence birthDate,
        Evidence email,
        boolean sameTenant) {}

final class PairFeatureComparison {
    static Evidence compareText(String a, String b) {
        if (a == null || b == null) {
            return Evidence.UNKNOWN;
        }
        return a.equals(b)
                ? Evidence.MATCH : Evidence.DIFFERENT;
    }

    static Evidence compareBirthDate(
            DateFeature a, DateFeature b) {
        if (a == null || b == null
                || a.state() != ValueState.PRESENT
                || b.state() != ValueState.PRESENT) {
            return Evidence.UNKNOWN;
        }
        return a.value().equals(b.value())
                ? Evidence.MATCH : Evidence.DIFFERENT;
    }

    static Evidence compareEmail(
            EmailFeature a, EmailFeature b) {
        if (a == null || b == null
                || a.comparisonKey() == null
                || b.comparisonKey() == null) {
            return Evidence.UNKNOWN;
        }
        return compareText(a.comparisonKey(), b.comparisonKey());
    }

    static PairEvidence compare(
            PreparedPerson a, PreparedPerson b) {
        if (a == null || b == null) {
            throw new IllegalArgumentException(
                    "Both prepared records are required");
        }
        boolean sameTenant = a.tenantId().equals(b.tenantId());
        if (!sameTenant) {
            // Policy ví dụ: không đối sánh vượt tenant.
            return new PairEvidence(
                    Evidence.UNKNOWN, Evidence.UNKNOWN,
                    Evidence.UNKNOWN, Evidence.UNKNOWN, false);
        }
        return new PairEvidence(
                compareText(
                        a.name().canonical(), b.name().canonical()),
                compareText(
                        a.name().weakBlockKey(),
                        b.name().weakBlockKey()),
                compareBirthDate(a.birthDate(), b.birthDate()),
                compareEmail(a.email(), b.email()),
                true);
    }
}
~~~

Đây là **bộ tạo bằng chứng**, không phải mô hình tự quyết định `AUTO_MERGE`. Một `PairEvidence` có bốn giá trị MATCH vẫn chưa đủ căn cứ nếu chúng tương quan cao, chưa xác minh danh tính, hoặc có bằng chứng phản đối từ một ID đáng tin.

### 12.2. Ca kiểm thử cho bước chuẩn bị và so

| Ca | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| J01 | `" NGUYỄN   VĂN  AN "` | Tên canonical lowercase, khoảng trắng chuẩn hóa. |
| J02 | `"Nguyễn Văn An"` và `"Nguyễn Văn Ân"` | Weak key có thể giống; canonical tên **khác**. |
| J03 | `"Đỗ"` và `"Do"` | Weak key giống nhưng không được auto-link. |
| J04 | DOB `1994-03-05` | `PRESENT`, `LocalDate(1994-03-05)`. |
| J05 | DOB `2026-02-30` | `INVALID`, không đổi ngày. |
| J06 | DOB `05/03/1994` trong hợp đồng ISO | `INVALID`, không đoán locale. |
| J07 | DOB NULL ở cả hai phía | Feature `UNKNOWN`, không MATCH. |
| J08 | Email `An+shop@Example.COM` | Domain thành `example.com`; giữ local `An+shop`. |
| J09 | Email `An+shop@...` chưa được xác minh | `UNVERIFIED`, không chứng minh cùng chủ sở hữu. |
| J10 | Email chứa hai ký tự `@` trong parser đơn giản | `INVALID`; không kết luận mọi cú pháp RFC sẽ bị vậy. |
| J11 | Hai record khác tenant | `sameTenant=false`, không so để gộp. |
| J12 | Cùng tên và DOB nhưng phone khác | Ứng viên/review; không tự coi match hay non-match tuyệt đối. |
| J13 | Cùng nguồn, hai version của một hồ sơ | Xác định grain/as-of trước; không đối sánh hai version như hai người mới. |
| J14 | Input tên `N/A` theo placeholder registry | Phải được xử lý trước Java minh họa thành MISSING/PLACEHOLDER. |
| J15 | Input chuẩn hóa version v1 rồi chạy v2 | Lưu hai kết quả/lineage để so ảnh hưởng, không âm thầm overwrite. |

## 13. Đo chất lượng ứng viên và chất lượng quyết định

Chuẩn hóa “đẹp” và tạo rất ít cặp ứng viên **không chứng minh** hệ thống đối sánh tốt. Cần đánh giá **false positives, false negatives** và các cặp bị bỏ sót **trước** khâu scoring.

### 13.1. Bốn kết quả cơ bản

Đối với các cặp đã được xác minh bằng ground truth đáng tin:

| | Thực sự cùng thực thể | Thực sự khác thực thể |
| --- | ---: | ---: |
| **Hệ thống dự đoán match** | **TP** — đúng match. | **FP** — gộp nhầm nếu auto-link. |
| **Hệ thống dự đoán non-match** | **FN** — bỏ sót liên kết. | **TN** — đúng không match. |

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

\[
F1=\frac{2\cdot Precision\cdot Recall}
{Precision+Recall}
=\frac{2TP}{2TP+FP+FN}.
\]

**Precision** trả lời: trong các cặp được hệ thống chọn match, bao nhiêu là đúng? **Recall** trả lời: trong các cặp đúng có trong **tập ground truth được đánh giá**, hệ thống tìm được bao nhiêu?

Không dùng tên “accuracy” một cách tùy tiện khi hàng tỷ cặp khả dĩ phần lớn là non-match; dự đoán tất cả non-match có thể có accuracy rất cao nhưng **không tìm được một liên kết đúng**.

### 13.2. Tách candidate recall khỏi khả năng phân loại

Giả sử có **200 cặp cùng thực thể đã được xác minh** trên một tập đánh giá đủ đại diện:

1. Bước blocking tạo ứng viên chứa **180** trong 200 cặp đúng → **candidate recall = 180/200 = 90%**.
2. Bước quyết định đánh dấu **180 cặp là match**, trong đó **162 TP** và **18 FP**. Nó bỏ sót **18 cặp đúng đã vào candidate**.
3. Vì blocking đã bỏ sót **20** cặp đúng, tổng FN đầu-cuối là **20 + 18 = 38**.

| Chỉ số | Phép tính | Kết quả |
| --- | --- | --- |
| **Candidate recall** | \(180/200\) | **90,00%** |
| **Recall trong tập candidate positives** | \(162/180\) | **90,00%** |
| **Precision đầu-cuối** | \(162/(162+18)\) | **90,00%** |
| **Recall đầu-cuối** | \(162/200\) | **81,00%** |
| **F1 đầu-cuối** | \(2\cdot162/(2\cdot162+18+38)\) | **85,26%** |

**Hai tỷ lệ recall 90% không tự tạo recall 90% đầu-cuối**. Với giả định pipeline theo hai bước độc lập về toán học trên nhóm được giữ, kết quả tổng là \(0{,}90\times0{,}90=0{,}81\).

Không thể sửa lỗi blocking bỏ sót chỉ bằng tăng độ chính xác classifier trên tập ứng viên còn lại. Phải kiểm tra **các cặp true match không được tạo candidate**.

### 13.3. SQL đo candidate recall trên cặp nhãn dương

Giả sử `adjudicated_true_links` chứa các **cặp thật sự cùng thực thể** đã được xác minh cho đúng tenant, snapshot và định nghĩa identity. `entity_match_candidates` có tối đa một dòng/cặp.

~~~sql
SELECT
    g.tenant_id,
    COUNT(*) AS confirmed_true_links,
    COUNT(*) FILTER (
        WHERE c.left_id IS NOT NULL
    ) AS true_links_in_candidates,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE c.left_id IS NOT NULL
        ) / NULLIF(COUNT(*), 0), 2
    ) AS candidate_recall_pct
FROM adjudicated_true_links AS g
LEFT JOIN entity_match_candidates AS c
  ON c.tenant_id = g.tenant_id
 AND c.left_id = g.left_id
 AND c.right_id = g.right_id
 AND c.source_snapshot_id = g.source_snapshot_id
 AND c.prep_version = g.prep_version
WHERE g.source_snapshot_id = 'ER-SNAP-001'
  AND g.prep_version = 'ER-PREP-v1'
GROUP BY g.tenant_id;
~~~

**Điều kiện bắt buộc:** mọi cặp được chuẩn hóa thứ tự `left_id < right_id` và ground truth có cả **các cặp đúng không đi vào blocking**. Nếu nhãn chỉ được gán trên các ứng viên đã tạo, truy vấn có thể báo **100% candidate recall giả** vì không nhìn thấy phần bỏ sót.

### 13.4. SQL đo precision/recall trên tập đánh giá

Giả sử `pair_ground_truth` có nhãn cặp được adjudicate và `pair_predictions` là kết quả đầu-cuối ở cùng snapshot/version. Với các cặp **không có prediction**, quy tắc đánh giá minh họa coi là **dự đoán không match**.

~~~sql
WITH assessed AS (
    SELECT
        g.tenant_id,
        g.same_entity AS actual_match,
        COALESCE(p.predicted_match, FALSE) AS predicted_match
    FROM pair_ground_truth AS g
    LEFT JOIN pair_predictions AS p
      ON p.tenant_id = g.tenant_id
     AND p.left_id = g.left_id
     AND p.right_id = g.right_id
     AND p.source_snapshot_id = g.source_snapshot_id
     AND p.prep_version = g.prep_version
    WHERE g.source_snapshot_id = 'ER-SNAP-001'
      AND g.prep_version = 'ER-PREP-v1'
),
confusion AS (
    SELECT
        tenant_id,
        COUNT(*) FILTER (
            WHERE actual_match AND predicted_match
        ) AS tp,
        COUNT(*) FILTER (
            WHERE NOT actual_match AND predicted_match
        ) AS fp,
        COUNT(*) FILTER (
            WHERE actual_match AND NOT predicted_match
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT actual_match AND NOT predicted_match
        ) AS tn
    FROM assessed
    GROUP BY tenant_id
)
SELECT
    tenant_id, tp, fp, fn, tn,
    ROUND(100.0 * tp / NULLIF(tp + fp, 0), 2)
        AS precision_pct,
    ROUND(100.0 * tp / NULLIF(tp + fn, 0), 2)
        AS recall_pct,
    ROUND(100.0 * (2 * tp)
          / NULLIF(2 * tp + fp + fn, 0), 2)
        AS f1_pct
FROM confusion
ORDER BY tenant_id;
~~~

**Không dùng truy vấn này để suy hiệu năng toàn hệ thống nếu nhãn được lấy theo mẫu thiên lệch** (ví dụ chỉ gán nhãn những cặp có score cao). Muốn ước lượng chính xác, phải thiết kế **mẫu đại diện/stratified sampling có trọng số**, có cặp ngoài candidate set và đánh giá theo nhóm nguồn, tenant, thời gian.

Đối với những cặp **đang chờ human review**, không được tự gán non-match chỉ vì prediction NULL trong báo cáo vận hành. Query chỉ là **quy ước đánh giá nhị phân trên tập nhãn đã chốt**; workflow thật phải giữ trạng thái **REVIEW_PENDING** riêng.

### 13.5. Chia train/test phải tránh rò rỉ thực thể

Nếu các cặp của cùng một người nằm cả trong train và test, mô hình có thể ghi nhớ tên/ID và cho kết quả **đẹp hơn khả năng tổng quát hóa**. Khi chia tập đánh giá:

- Chia theo **nhóm thực thể/connected component có nhãn**, không chia ngẫu nhiên từng cặp.
- Với bài toán biến đổi theo thời gian, thử thêm **holdout theo mốc thời gian** để đo thay đổi địa chỉ/điện thoại/tên.
- Báo kết quả theo từng nguồn và nhóm khó như tên phổ biến, thiếu DOB, chuyển địa chỉ.
- Dùng hai người đánh nhãn hoặc nguồn có thẩm quyền cho trường hợp nhạy cảm; lưu quyết định và bằng chứng.
- Không để dữ liệu cá nhân không được phép xuất hiện trong bộ nhãn hay log.

## 14. Quy trình xử lý ba trạng thái: match, non-match, review

Một pipeline phù hợp không cần gộp ngay mọi cặp có điểm cao:

~~~mermaid
flowchart TD
    A[Nhận record, kiểm tra identity scope và provenance] --> B[Profile completeness, validity, source key]
    B --> C[Chuẩn hóa có version, giữ raw]
    C --> D[Kiểm tra name/email/phone/DOB và trạng thái thiếu]
    D --> E[Blocking đa đường, giữ lý do tạo cặp]
    E --> F[Kiểm tra candidate recall và block quá lớn]
    F --> G[So các feature: MATCH / DIFFERENT / UNKNOWN]
    G --> H{Bằng chứng và chính sách đủ tin?}
    H -->|Có ràng buộc mạnh được xác nhận| I[Liên kết có kiểm soát theo policy]
    H -->|Xung đột hoặc chưa đủ| J[HUMAN_REVIEW / HOLD]
    H -->|Đủ bằng chứng khác thực thể| K[NON_MATCH theo scope]
    J --> L[Ghi nhãn, điều tra nguồn, không gộp raw]
    L --> M[Hiệu chỉnh rule, test hồi quy và đánh giá lại]
    I --> N[Giữ lineage và khả năng undo/split]
    K --> N
    M --> N
    N --> O[Giám sát false merge, false split, drift và backlog]
~~~

### 14.1. Trạng thái nên có trong pipeline

| Trạng thái | Khi nào | Không được làm gì? |
| --- | --- | --- |
| `OUT_OF_SCOPE` | Khác tenant/entity type hoặc ngoài phạm vi cho phép. | Không so/gộp vượt giới hạn quyền. |
| `INVALID_SOURCE_ID` | Thiếu khóa record nguồn hoặc namespace. | Không tạo định danh từ tên và gán như record đã xác thực. |
| `PREPARED` | Chuẩn hóa xong, đủ ít nhất một signal. | Không gọi là “đã match”. |
| `INSUFFICIENT_FEATURES` | Quá nhiều trường thiếu/không xác minh. | Không kết luận khác người chỉ vì không có bằng chứng. |
| `CANDIDATE` | Được một hoặc nhiều pass tạo ra. | Không coi ứng viên là liên kết đã xác nhận. |
| `MATCH_REVIEW` | Có tín hiệu cùng người nhưng chưa đủ bằng chứng cho auto-link. | Không tự nhập chung thông tin nhạy cảm. |
| `CONFLICT_REVIEW` | Có bằng chứng mâu thuẫn từ nguồn đáng tin. | Không dùng score cao ghi đè xung đột. |
| `CONFIRMED_LINK` | Được kiểm tra/duyệt theo policy và bằng chứng. | Không xóa bản ghi gốc hoặc mất lineage. |
| `CONFIRMED_NON_MATCH` | Đủ căn cứ xác nhận khác thực thể. | Không áp kết luận ngoài scope/phiên bản đã kiểm tra. |
| `CHECK_ERROR` | Registry, snapshot, parser hoặc review service lỗi. | Không gán PASS hoặc tự merge. |

### 14.2. Nối cặp không tự bảo đảm nhóm thực thể đúng

Giả sử:

~~~text
A ~ B  (có thể cùng người)
B ~ C  (có thể cùng người)
A !~ C (có bằng chứng đã xác minh khác người)
~~~

Nếu chỉ lấy **connected components** của đồ thị cặp match, hệ thống sẽ gộp **A, B, C** vào một thực thể dù có xung đột A/C. Cần quản trị **cluster/entity resolution**, kiểm tra ràng buộc, xử lý xung đột và khả năng **tách nhầm (unmerge)**. Không tự suy quan hệ bắc cầu từ các dự đoán xác suất hay weak signals.

### 14.3. Giám sát sai lầm có hậu quả khác nhau

| Sai lầm | Ví dụ | Hậu quả |
| --- | --- | --- |
| **False merge** | Hai khách khác nhau bị gộp. | Rò thông tin, sai lịch sử/đơn hàng, sai điểm thưởng. |
| **False split** | Một khách có hai record chưa được liên kết. | Báo số khách tăng giả, chăm sóc trùng, không nhìn đủ hành trình. |
| **Candidate miss** | Blocking bỏ cặp cùng người do đổi tên. | Classifier không bao giờ có cơ hội xem cặp. |
| **Wrong source mapping** | Số điện thoại nguồn được gắn sang sai tenant. | Các cặp ứng viên sai trên diện rộng. |
| **Stale attribute** | So điện thoại của 2022 với phone hiện tại. | Sai khác do thời gian, không nhất thiết khác người. |
| **Over-normalization** | “Ân” và “An” bị coi một tên. | Tăng false positive khi lấy weak key làm kết luận. |

## 15. Giám sát, bảo mật và vận hành lâu dài

### 15.1. Các chỉ số quan trọng

| Chỉ số | Đơn vị và mẫu số | Mục đích |
| --- | --- | --- |
| `attribute_coverage_pct` | Record có attribute hợp lệ / record thuộc scope. | Biết feature nào còn dùng được. |
| `placeholder_rate` | Giá trị placeholder / record hoặc giá trị hiện diện. | Phát hiện dữ liệu nhìn có mặt nhưng không hữu ích. |
| `normalization_error_count` | Số record chuẩn hóa lỗi theo source/rule version. | Phát hiện thay đổi schema hoặc parser. |
| `contact_verified_coverage` | Record có contact đã xác minh / record thuộc scope. | Không đánh đồng format validity và verification. |
| `candidate_pairs_count` | Số cặp phân biệt theo scope, snapshot và prep version. | Theo dõi chi phí và block mở rộng bất thường. |
| `candidate_recall` | True links vào candidates / mọi true links có nhãn đại diện. | Phát hiện blocking bỏ sót người. |
| `pairs_per_record_p95` | Phân vị số ứng viên mỗi record. | Phát hiện những record bị ghép quá nhiều. |
| `oversized_block_count` | Số block vượt giới hạn, kèm số record/cặp có nguy cơ bỏ. | Không để giới hạn chi phí che recall thấp. |
| `precision / recall / F1` | Trên tập nhãn hợp lệ, kèm sampling design. | Đo chất lượng quyết định. |
| `false_merge_count` | Số liên kết sai được xác nhận. | Kiểm soát rủi ro dữ liệu cá nhân/nghiệp vụ. |
| `review_pending_count / age` | Số cặp chờ và thời gian tồn đọng. | Theo dõi chi phí vận hành và quá hạn. |
| `link_reversal_count` | Số lần phải unmerge/sửa link. | Phát hiện rule gây lỗi lặp. |
| `NO_DATA / CHECK_ERROR` | Thiếu nguồn hoặc không thể kiểm tra. | Không báo precision đẹp từ dữ liệu không được đo. |

Theo dõi các metric theo **tenant, source pair, record type, dữ liệu có/không DOB, phiên bản nguồn, vùng, cửa sổ thời gian và loại blocking pass**. Một tỷ lệ toàn hệ thống có thể che connector mới tạo hàng loạt cặp sai.

### 15.2. Gắn kết với sáu chiều DATA_QUALITY

| Chiều | Kiểm tra liên quan trước/sau đối sánh |
| --- | --- |
| **Đầy đủ** | Có đầy đủ record kỳ vọng? Có đủ tên/DOB/contact/namespace? Có field placeholder? |
| **Hợp lệ** | DOB parse đúng, email/phone đúng cấu trúc, country/zone đúng miền? |
| **Chính xác** | Giá trị có phản ánh người/địa chỉ thật không, nguồn xác minh nào? |
| **Nhất quán** | Record đã xác nhận cùng người có thuộc tính mâu thuẫn không, theo as-of nào? |
| **Duy nhất** | Một thực thể logic có bị chia thành nhiều record canonical hoặc gộp sai không? |
| **Kịp thời** | Contact/địa chỉ còn mới tại thời điểm cần sử dụng? Nguồn đến và review hoàn tất đúng hạn? |

**Một kết quả `CONFIRMED_LINK` không làm toàn bộ thuộc tính hai nguồn tự động chính xác.** Sau link, việc chọn “giá trị vàng” (*survivorship/mastering*) cần quy tắc theo field, nguồn có thẩm quyền, thời điểm hiệu lực, bảo mật và khả năng undo.

### 15.3. Giữ bằng chứng và quyền riêng tư

Mỗi cặp nên có metadata:

~~~text
matching_run_id
tenant_id / entity_type / source_snapshot_id
left_record_ref / right_record_ref
prep_version / feature_version / blocking_passes
per_feature_state / verification_evidence_ref
model_or_rule_version / threshold_policy_version
decision_state / reviewer / reviewed_at
evidence_storage_ref / remediation_status
~~~

Không đưa tên, số điện thoại, email, giấy tờ và địa chỉ raw vào log thông thường hay dashboard không được phân quyền. Cần token hóa/ẩn giá trị phù hợp, hạn chế truy cập và retention. Các cặp dùng để huấn luyện/đánh giá cũng phải được quản trị như dữ liệu cá nhân.

### 15.4. Khi pipeline đổi quy tắc chuẩn bị

Ví dụ một bản nâng cấp thay `weak_name_block_key` từ bỏ dấu đơn giản sang transliteration khác. Kết quả có thể:

- Tăng cặp ứng viên đúng mà trước đó bỏ sót.
- Tăng block phổ biến và chi phí cặp \(O(n^2)\).
- Tăng false merge nếu downstream nhầm weak key là match.
- Đổi phân bố score và khiến ngưỡng cũ không còn phù hợp.

Quy trình thay đổi phải có **snapshot so sánh, test tập nhãn, đo candidate recall/precision theo nhóm, đo chi phí, kiểm tra quyền dữ liệu và kế hoạch rollback**. Không âm thầm chạy lại rồi ghi đè toàn bộ entity links đang phục vụ người dùng.

## 16. Những sai lầm thường gặp

| Sai lầm | Tại sao nguy hiểm? | Cách xử lý đúng |
| --- | --- | --- |
| Dùng email hoặc phone làm global person ID. | Liên hệ có thể dùng chung/chuyển chủ. | Dùng như tín hiệu có provenance, verification và thời điểm. |
| Bỏ dấu và coi tên đã giống nhau hoàn toàn. | “An” và “Ân” hoặc “Đỗ” và “Do” có thể thành một key. | Giữ canonical có dấu; weak key chỉ cho candidate. |
| Thay `NULL DOB` bằng `1900-01-01`. | Tạo hàng loạt DOB “giống nhau” giả. | MISSING riêng, không bịa ngày. |
| Tách ngày sinh `03/04` theo locale server. | Đảo ngày/tháng dẫn đến đối sánh sai. | Hợp đồng source format, parse strict. |
| Lowercase toàn local part email. | Có thể gộp sai địa chỉ không tương đương ở một số hệ. | Dùng policy theo provider/nguồn; mặc định thận trọng. |
| Bỏ dấu chấm/`+tag` của mọi email. | Đây không phải quy tắc chung. | Chỉ áp khi có hợp đồng và kiểm thử. |
| Xóa ký tự rồi gắn country code phone từ server. | Nhầm quốc gia và số. | Parser theo metadata vùng, chuẩn E.164. |
| Coi cùng địa chỉ là cùng người. | Hộ gia đình/chung cư có nhiều người. | Địa chỉ là quan hệ/tín hiệu phụ. |
| Gộp hai record thiếu cùng một field. | NULL/placeholder không là bằng chứng match. | Feature UNKNOWN khi thiếu. |
| So full record nhưng bỏ qua source version/as-of. | Trộn dữ liệu 2022 với 2026 và cho khác người. | Point-in-time prep và lưu nguồn/hiệu lực. |
| Chỉ blocking bằng DOB. | Thiếu/sai DOB khiến true match không vào candidates. | Blocking đa pass, đo candidate recall. |
| Giới hạn block lớn rồi không báo. | Tăng false split thầm lặng. | Báo rejected blocks và test ground truth. |
| Dùng `INNER JOIN` làm mất record thiếu khóa. | Chỉ số đẹp giả do giảm mẫu số. | Đếm invalid context/completeness riêng. |
| Dùng score fuzzy như xác suất đã hiệu chỉnh. | Điểm similarity không phải xác suất cùng người. | Model calibration và tập nhãn đại diện. |
| Cộng nhiều trường suy từ cùng tên như bằng chứng độc lập. | Thổi phồng độ tự tin. | Kiểm soát correlation và lineage. |
| Lấy sample nhãn chỉ từ candidate pairs. | Không thể đo các true match bị blocking bỏ. | Lấy nhãn từ cả ngoài candidate set. |
| Chia train/test ngẫu nhiên theo từng pair. | Các bản của cùng người rò giữa tập. | Chia theo entity/group và thời gian. |
| Gộp cụm bằng connected components của các pair chưa xác nhận. | Có thể nối bắc cầu qua một false positive. | Constraint-aware clustering, review và unmerge. |
| Xóa raw sau khi merge. | Không thể điều tra false merge hoặc phục hồi. | Bảo toàn source records và lineage. |
| Ghi PII đầy đủ vào dashboard. | Rủi ro bảo mật/quyền riêng tư. | Kiểm soát truy cập, evidence ref và retention. |

## 17. Bài tập thực hành

### Tình huống A: chọn tín hiệu và tạo ứng viên

Một hệ thống có sáu bản ghi như phần 7. Mục tiêu là đối sánh **PERSON trong cùng tenant**. Tên đã có canonical có dấu và weak key; DOB là ngày đầy đủ hoặc MISSING; điện thoại được parse E.164 và có cờ xác minh.

**Yêu cầu:**

1. Nêu khóa bản ghi nguồn cần giữ để không ghép nhầm `source_record_id` giữa CRM/APP/POS.
2. Vì sao R01/R02 nên vào candidates nhưng không được tự xác nhận là cùng người chỉ dựa vào phone?
3. R01/R04 có thể có cùng `weak_name_block_key` không? Dùng nó làm điều kiện `AUTO_MERGE` có rủi ro gì?
4. Nếu R03 có tên và ngày sinh trùng R01 nhưng điện thoại chưa xác minh và khác, feature DOB/tên nên ghi ra sao? Có đủ bằng chứng kết luận khác người không?
5. Nếu R05 không có DOB nhưng có email cùng một hộ gia đình, có thể coi thiếu DOB ở R05 là DOB khác hoặc DOB giống không?
6. Nếu R06 thuộc tenant B, có được vào cặp với R01 khi chính sách chỉ cho match tenant A không?
7. Một record có `email_raw = "An+shop@Example.COM"`, yêu cầu chuẩn hóa an toàn phần nào và không được tự sửa phần nào?
8. Vì sao nên giữ cả `normalization_version` và `source_snapshot_id`?

### Tình huống B: số liệu blocking và quyết định match

Một tập đánh giá được gán nhãn đủ đại diện có **200 cặp cùng thực thể thật**. Các pass blocking tìm thấy **180** cặp trong số đó. Sau so đặc trưng và quyết định, hệ thống dự đoán **180 cặp match**, gồm **162 cặp đúng** và **18 cặp sai**.

**Yêu cầu:**

1. Tính candidate recall.
2. Tính precision, recall **trên các cặp đúng đã vào candidate**, và recall **đầu-cuối**.
3. Tổng số false negatives đầu-cuối? Chia lỗi do blocking và lỗi quyết định.
4. Tính F1 đầu-cuối.
5. Nếu đổi ngưỡng score làm precision tăng trên candidates nhưng candidate recall không đổi, có bảo đảm recall đầu-cuối tăng không?
6. Nếu nhãn chỉ lấy trong 180 cặp dự đoán match, có thể ước lượng recall và false negatives của hệ thống không? Vì sao?
7. Giả sử 18 FP chủ yếu thuộc một tên rất phổ biến, hãy nêu hai điều chỉnh **chuẩn bị/blocking/đánh giá** trước khi tự tăng threshold toàn hệ thống.
8. False merge và false split ảnh hưởng khách hàng và vận hành ra sao? Hành động nào cần review bắt buộc?

### Tình huống C: data profiling và missingness

Một nguồn có **1.000 record**:

| Nhóm | Số record |
| --- | ---: |
| Họ tên dùng được | 870 |
| Họ tên NULL/rỗng | 80 |
| Họ tên placeholder `UNKNOWN` theo source contract | 50 |
| DOB full-date parse thành công | 650 |
| DOB thiếu hoặc chỉ có năm | 350 |
| Phone E.164 parse thành công | 700 |
| Trong số phone parse được, đã xác minh quyền sử dụng | 400 |

**Yêu cầu:**

1. Tính coverage tên **dùng được** và coverage DOB full-date.
2. Tính coverage phone đã xác minh trên **toàn bộ record**, và tỷ lệ đã xác minh **trên tập phone parse được**. Hai mẫu số khác nhau thế nào?
3. Nếu một rule `name+DOB` bắt buộc cả hai, có thể kết luận ngay ít nhất 650 cặp/record sẽ được xét không? Vì sao cần **phân bố giao nhau** giữa hai thuộc tính?
4. Những record có ngày sinh chỉ đến **năm** có được thêm `01-01` để khớp DOB full-date không?
5. Nêu ba trạng thái mà một feature so DOB cần phân biệt.
6. Đề xuất ba chỉ số để theo dõi khi nguồn nâng cấp parser/điện thoại.

### Gợi ý đáp án

**Tình huống A:**

1. Giữ `(tenant_id, source_system, source_record_id)` và snapshot/version theo grain, cộng `record_id` ổn định; không dựa vào tên/email làm khóa kỹ thuật.
2. Phone đã xác minh là tín hiệu mạnh để tạo ứng viên nhưng có thể chia sẻ, chuyển chủ hoặc bị nguồn gắn sai; muốn xác nhận link phải theo quy trình có bằng chứng và ngưỡng phù hợp.
3. **Có thể** giống nhau vì bỏ dấu làm “Ân” thành “An”; nếu auto merge theo weak key có nguy cơ gộp **hai người khác nhau**.
4. Name và DOB được so theo loại và trạng thái hợp lệ; nếu cùng tên và DOB, đó là hai bằng chứng **MATCH ở thuộc tính**, không phải xác nhận cùng người. Phone chưa xác minh/khác không mặc nhiên chứng minh hai người khác; giữ bằng chứng và review.
5. **Không.** DOB thiếu cho feature **UNKNOWN**; email chung là quan hệ liên hệ, không là bằng chứng người giống nhau.
6. **Không**, nếu scope không cho đối sánh xuyên tenant.
7. Có thể lowercase **domain** thành `example.com`; giữ local `An+shop` theo chính sách thận trọng, không tự bỏ `+shop` hay dấu chấm.
8. Để tái lập kết quả, biết dữ liệu/thuật toán nào tạo ra cặp ứng viên và có thể đối chiếu trước/sau thay đổi.

**Tình huống B:**

1. \(180/200=\mathbf{90\%}\).
2. Precision = \(162/180=\mathbf{90\%}\). Recall trên **positive candidates** = \(162/180=\mathbf{90\%}\). Recall đầu-cuối = \(162/200=\mathbf{81\%}\).
3. Tổng **38 FN**, gồm **20** đúng nhưng **không vào candidates** và **18** đúng đã vào nhưng bị classifier bỏ.
4. \(F1=2\cdot162/(2\cdot162+18+38)=324/380\approx\mathbf{85{,}26\%}\).
5. **Không.** Một threshold cao hơn có thể tăng precision nhưng **giảm recall** trong candidates, dẫn đến giảm recall đầu-cuối. Phải đo đồng thời theo tập nhãn.
6. **Không.** Nếu chỉ gán nhãn những cặp được dự đoán match, thiếu toàn bộ cặp không được tạo candidate hoặc không được dự đoán match; không đo đúng FN/recall.
7. Ví dụ: đo tần suất/độ lớn block tên phổ biến và bổ sung blocking pass cần bằng chứng độc lập; giữ tên có dấu khi tạo feature và đánh giá theo từng nhóm nguồn, label lại các cặp ngoài candidates. Không dùng weak name key làm tiêu chí merge.
8. False merge có thể lộ thông tin/gán nhầm giao dịch; false split tạo hồ sơ dư và báo sai số khách. Cặp có bằng chứng xung đột, thiếu dữ liệu hoặc tác động tài chính/quyền riêng tư nên vào **review** theo chính sách.

**Tình huống C:**

1. Coverage tên dùng được = \(870/1000=\mathbf{87\%}\); DOB full-date = \(650/1000=\mathbf{65\%}\).
2. Phone xác minh trên tổng record = \(400/1000=\mathbf{40\%}\); trên phone parse được = \(400/700\approx\mathbf{57{,}14\%}\). Cần công bố mẫu số khi so nguồn.
3. **Không.** Tên và DOB có thể phân bố không đồng nhất; số bản ghi có cả hai có thể từ \(\max(0,870+650-1000)=520\) đến \(\min(870,650)=650\), chưa tính block cùng giá trị hay số cặp.
4. **Không.** Như vậy bịa full DOB; giữ `YEAR_ONLY` và rule riêng.
5. **MATCH**, **DIFFERENT**, **UNKNOWN**; trước đó còn cần ghi parse-state INVALID/MISSING/UNVERIFIED theo nguồn.
6. Ví dụ: `phone_verified_coverage`, `phone_parse_invalid_count`, `candidate_recall` theo source và prep version; thêm block-size p95, feature missingness và false merges.

## Ghi nhớ

- **Đối sánh thực thể bắt đầu từ định nghĩa cùng thực thể là gì** và khóa/namespace của bản ghi nguồn; hai record giống nhau không tự là cùng một người.
- Lựa chọn thuộc tính dựa trên **độ phân biệt, độ bao phủ, độ tin cậy, tính ổn định theo thời gian, khả năng chuẩn hóa và rủi ro riêng tư**.
- Giữ riêng **raw, canonical và weak blocking key**. Bỏ dấu tên tiếng Việt giúp tìm ứng viên nhưng có thể gộp “An” với “Ân”, “Đỗ” với “Do”; **không dùng weak key làm danh tính**.
- **NULL/placeholder/không xác minh** không phải bằng chứng MATCH hoặc DIFFERENT. Email, phone, ngày sinh và địa chỉ đều có giới hạn, nhất là khi thuộc tính được chia sẻ hay thay đổi.
- **Blocking đa pass** giảm chi phí so \(O(n^2)\), nhưng phải đo **candidate recall** và các block bị loại. Một cặp không vào candidates sẽ không được classifier sửa sai.
- PostgreSQL dùng để profiling, tạo candidate pairs và trích feature; Java dùng để chuẩn hóa có version và so feature nhiều trạng thái. **Điểm tương đồng không phải xác suất cùng người được hiệu chỉnh**.
- Theo dõi **precision, recall, false merge, false split, review backlog, coverage và lỗi chuẩn hóa** trên tập nhãn có cả các cặp ngoài candidates; không báo tỷ lệ đẹp giả do chỉ đo cặp dễ.
- Trong `DATA_QUALITY`, đối sánh phải tôn trọng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, bảo toàn lineage/PII, review khi cần và có khả năng **unmerge/reprocess** sau khi phát hiện sai.
