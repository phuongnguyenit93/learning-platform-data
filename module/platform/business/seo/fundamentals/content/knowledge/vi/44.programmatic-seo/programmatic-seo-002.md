# Kiểm tra nguồn dữ liệu, độ mới và độ đầy đủ của thuộc tính bắt buộc

Programmatic SEO tạo nhiều trang từ dữ liệu có cấu trúc và các mẫu nội dung dùng chung. Mỗi trang có thể đại diện cho một sản phẩm, địa điểm, dịch vụ, danh mục, hồ sơ doanh nghiệp hoặc một tổ hợp thuộc tính có nhu cầu tìm kiếm. Cách làm này chỉ có giá trị khi dữ liệu đầu vào đáng tin cậy. Nếu tên sản phẩm sai, giá đã cũ, địa chỉ thiếu, giờ hoạt động không còn đúng hoặc thuộc tính bắt buộc bị rỗng, website có thể xuất bản hàng loạt trang gây nhầm lẫn cho người dùng và làm giảm chất lượng toàn bộ cụm nội dung.

Kiểm tra dữ liệu cho Programmatic SEO cần trả lời ba câu hỏi độc lập. Nguồn dữ liệu có đáng tin và có thể truy xuất nguồn gốc không? Dữ liệu có đủ mới so với tốc độ thay đổi của từng thuộc tính không? Các thuộc tính bắt buộc có hiện diện, hợp lệ và nhất quán trên từng bản ghi không? Một nguồn uy tín vẫn có thể cung cấp dữ liệu cũ; một bản ghi mới cập nhật vẫn có thể thiếu trường quan trọng; một bảng dữ liệu có tỷ lệ điền trường cao vẫn có thể bao phủ sai tập thực thể mà website muốn phục vụ.

Bài học này trình bày cách xây dựng data contract, kiểm tra nguồn và lineage, đo completeness và freshness, đặt SLA theo thuộc tính, xác thực dữ liệu trước khi tạo trang, kiểm soát publish gate, giám sát drift và xử lý dữ liệu thiếu hoặc lỗi. Mục tiêu là chỉ tạo và duy trì những trang có dữ liệu đủ tin cậy để đáp ứng một nhu cầu tìm kiếm cụ thể.

## 1. Vì sao chất lượng dữ liệu quyết định chất lượng Programmatic SEO?

Programmatic SEO dùng template để mở rộng nội dung theo tập dữ liệu. Template tốt không thể bù cho dữ liệu sai hoặc thiếu. Khi một thuộc tính đầu vào được dùng ở hàng nghìn trang, một lỗi nhỏ có thể lan rộng theo cấp số nhân.

Ví dụ:
- Giá sản phẩm bị cập nhật chậm khiến nhiều trang hiển thị mức giá không còn áp dụng.
- Một cột địa chỉ bị đảo thứ tự làm hàng loạt trang địa điểm gắn sai quận hoặc tỉnh.
- Nguồn dữ liệu ngừng cập nhật nhưng pipeline vẫn publish bản ghi cũ như dữ liệu hiện tại.
- Mã định danh bị trùng khiến hai doanh nghiệp bị gộp thành một hồ sơ.
- Trường giờ mở cửa bị bỏ trống nhưng template tự điền "Mở cửa 24/7".
- Một danh mục thiếu thuộc tính phân biệt khiến hàng trăm trang chỉ thay tên địa điểm mà không cung cấp thông tin hữu ích riêng.

Những lỗi này ảnh hưởng nhiều lớp:
- **Người dùng:** quyết định dựa trên thông tin sai, không tìm được sản phẩm hoặc dịch vụ phù hợp.
- **Nội dung:** trang thiếu giá trị riêng, lặp lại hoặc mâu thuẫn.
- **Crawl và index:** website tạo nhiều URL chất lượng thấp, trùng lặp hoặc không còn hữu ích.
- **Chuyển đổi:** giá, tình trạng hàng, địa chỉ hoặc thông tin liên hệ sai làm mất khách hàng.
- **Đo lường:** báo cáo hiệu quả bị sai vì định danh, thời gian hoặc quan hệ giữa bản ghi không nhất quán.

Chất lượng dữ liệu là điều kiện đầu vào của hệ thống xuất bản. Không nên đánh giá thành công chỉ bằng số URL được tạo hoặc tỷ lệ trang đã được index.

## 2. Phân biệt nguồn dữ liệu, freshness, completeness và coverage

Bốn khái niệm này liên quan nhưng không thể thay thế nhau.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Data provenance | Dữ liệu đến từ đâu và đã qua xử lý nào? | API nhà sản xuất, hệ thống nội bộ, đối tác |
| Freshness | Dữ liệu có mới theo SLA của thuộc tính không? | Tồn kho được đồng bộ trong 2 giờ |
| Completeness | Các trường áp dụng có đủ và hợp lệ không? | Sản phẩm có tên, mã, giá và trạng thái |
| Coverage | Tập thực thể mục tiêu có được đại diện đầy đủ không? | Bao phủ các chi nhánh đang hoạt động trong một thành phố |

### 2.1. Completeness không đồng nghĩa với số ô không rỗng

Một ô có giá trị không có nghĩa dữ liệu hợp lệ. Ví dụ, trường giá có chuỗi "0" hoặc "liên hệ" có thể được tính là không rỗng nhưng không đáp ứng quy tắc của thuộc tính price. Một trường địa chỉ có nội dung "Việt Nam" cũng không đủ cho trang địa điểm cần địa chỉ cụ thể.

Vì vậy, completeness nên tính trên giá trị hợp lệ, không chỉ trên giá trị khác NULL.

### 2.2. Freshness không đồng nghĩa với ngày crawl gần nhất

Một crawler vừa lấy dữ liệu từ nguồn đã ngừng cập nhật nhiều tháng vẫn có thể ghi nhận thời điểm crawl mới. Cần phân biệt thời điểm dữ liệu thực sự thay đổi tại nguồn với thời điểm pipeline thu thập hoặc xuất bản dữ liệu.

### 2.3. Coverage không đồng nghĩa với completeness

Một tập dữ liệu có 100% trường đầy đủ trên 100 bản ghi vẫn có thể chỉ bao phủ 10% thị trường mục tiêu. Ngược lại, coverage cao nhưng từng bản ghi thiếu thuộc tính quan trọng cũng không tạo ra các trang đáng tin cậy.

## 3. Xây dựng danh mục nguồn dữ liệu

Trước khi tạo trang, lập danh mục mọi nguồn cung cấp dữ liệu và vai trò của chúng.

### 3.1. Các loại nguồn thường gặp

- **First-party:** dữ liệu do doanh nghiệp trực tiếp sở hữu, như catalog, CRM, hệ thống chi nhánh hoặc kho hàng.
- **Partner data:** dữ liệu do nhà sản xuất, nhà phân phối, đại lý hoặc đối tác cung cấp.
- **Public data:** dữ liệu từ cơ quan nhà nước, dữ liệu mở hoặc nguồn công khai có điều kiện sử dụng rõ ràng.
- **Licensed data:** dữ liệu mua hoặc cấp quyền từ nhà cung cấp chuyên ngành.
- **User-generated:** đánh giá, câu hỏi, đóng góp hoặc chỉnh sửa từ người dùng.
- **Editorial/manual:** dữ liệu do biên tập viên hoặc chuyên gia xác minh.

Không phải nguồn công khai nào cũng được phép sao chép và tái xuất bản. Cần kiểm tra giấy phép, điều khoản sử dụng, quyền sở hữu trí tuệ, điều kiện attribution và giới hạn lưu trữ trước khi đưa vào pipeline.

### 3.2. Tạo source registry

Mỗi nguồn nên có các trường:

| Trường | Ý nghĩa |
|---|---|
| source_id | Mã nguồn ổn định |
| source_name | Tên tổ chức hoặc hệ thống |
| owner | Người/bộ phận chịu trách nhiệm |
| source_type | First-party, partner, public, licensed... |
| access_method | API, database, file, feed hoặc nhập thủ công |
| license_terms | Điều kiện sử dụng và tái xuất bản |
| authoritative_fields | Những thuộc tính nguồn được xem là có thẩm quyền |
| update_frequency | Tần suất nguồn dự kiến cập nhật |
| source_timestamp | Trường thời gian nguồn cung cấp |
| fallback_source | Nguồn dự phòng nếu có |
| last_successful_sync | Lần đồng bộ thành công gần nhất |
| contact/escalation | Đầu mối xử lý sự cố |

### 3.3. Không mặc định một nguồn tốt cho mọi thuộc tính

Một nhà sản xuất có thể là nguồn tốt nhất cho model number và thông số kỹ thuật, nhưng hệ thống kho nội bộ mới là nguồn đáng tin cho tồn kho hiện tại. Một cơ quan dữ liệu mở có thể phù hợp với ranh giới hành chính, nhưng không phải nguồn cập nhật giờ hoạt động của từng cửa hàng.

Hãy chỉ định nguồn có thẩm quyền theo từng field, không chỉ theo toàn bộ record.

### 3.4. Xác định source of truth và thứ tự ưu tiên

Khi nhiều nguồn cung cấp cùng một thuộc tính, định nghĩa quy tắc chọn:
1. Nguồn có thẩm quyền cho thuộc tính.
2. Nguồn có timestamp đủ mới.
3. Giá trị vượt qua validation.
4. Nguồn có độ tin cậy và quyền sử dụng phù hợp.
5. Quy tắc xử lý xung đột đã được phê duyệt.

Không chọn đơn giản giá trị mới nhất nếu nguồn đó không đáng tin hoặc timestamp có thể bị sai.

## 4. Kiểm tra nguồn gốc và lineage của dữ liệu

Data lineage cho biết dữ liệu đã đi qua những bước nào từ nguồn đến trang được xuất bản. Khi một trang sai, lineage giúp truy ngược bản ghi, file import, lần đồng bộ và quy tắc biến đổi.

### 4.1. Các mốc cần lưu

- Source record ID.
- Source URL hoặc endpoint nếu được phép lưu.
- Source updated time.
- Collected/observed time.
- Ingested time.
- Transformed time.
- Validated time.
- Published time.
- Transformation version.
- Dataset version hoặc batch ID.
- Người hoặc job tạo thay đổi.

### 4.2. Phân biệt các timestamp

| Timestamp | Ý nghĩa |
|---|---|
| source_updated_at | Thời điểm nguồn xác nhận bản ghi thay đổi |
| observed_at | Thời điểm hệ thống quan sát giá trị tại nguồn |
| ingested_at | Thời điểm dữ liệu được đưa vào hệ thống |
| transformed_at | Thời điểm hoàn tất chuẩn hóa/enrichment |
| validated_at | Thời điểm dữ liệu vượt qua kiểm tra |
| published_at | Thời điểm dữ liệu được đưa ra trang công khai |

Không thay thế source_updated_at bằng ingested_at. Nếu pipeline chạy hôm nay nhưng nguồn trả lại bản ghi cũ, dữ liệu vẫn có thể stale.

### 4.3. Lưu raw snapshot có kiểm soát

Với các nguồn quan trọng, có thể giữ bản snapshot gốc hoặc checksum của batch để:
- So sánh thay đổi.
- Điều tra lỗi transform.
- Khôi phục bản ghi.
- Chứng minh dữ liệu được lấy từ đâu.
- Kiểm tra nguồn có sửa dữ liệu lịch sử hay không.

Việc lưu snapshot phải tuân thủ giấy phép, thời hạn lưu trữ và quy định bảo vệ dữ liệu. Không lưu dữ liệu cá nhân hoặc bí mật chỉ vì tiện cho debug.

## 5. Thiết kế data contract cho từng loại trang

Data contract mô tả cấu trúc, kiểu dữ liệu, trường bắt buộc, điều kiện hợp lệ, đơn vị, nguồn và hành vi khi thiếu dữ liệu.

### 5.1. Data contract nên có

- Tên field và ý nghĩa nghiệp vụ.
- Kiểu dữ liệu.
- Required/optional/conditional.
- Đơn vị và định dạng chuẩn.
- Miền giá trị hợp lệ.
- Quy tắc null và unknown.
- Nguồn có thẩm quyền.
- SLA freshness.
- Quy tắc fallback.
- Quy tắc hiển thị.
- Ảnh hưởng đến eligibility xuất bản.
- Chủ sở hữu field.

### 5.2. Ví dụ contract cho trang sản phẩm

~~~yaml
content_type: product
required:
  product_id:
    type: string
    unique: true
    source: catalog
  name:
    type: string
    min_length: 2
    source: manufacturer_or_catalog
  category_id:
    type: string
    must_exist_in: categories
  canonical_slug:
    type: slug
    unique: true
conditional:
  price:
    required_when: product.is_for_sale
    type: decimal
    minimum: 0
    currency: VND
    freshness_sla: 24h
  availability:
    required_when: product.is_for_sale
    enum: [in_stock, out_of_stock, preorder, discontinued]
    freshness_sla: 2h
optional:
  description:
    type: text
  image:
    type: url
publish_gate:
  require_all_required: true
  require_fresh_conditional_fields: true
~~~

Đây là ví dụ minh họa. Tên field, enum, SLA và quy tắc nghiệp vụ phải được xác định theo hệ thống thật.

### 5.3. Phân biệt required, optional và conditional

- **Required:** thiếu hoặc sai thì bản ghi không đủ điều kiện tạo trang.
- **Optional:** có thể thiếu mà trang vẫn hữu ích; không nên bịa giá trị thay thế.
- **Conditional:** chỉ bắt buộc khi điều kiện nghiệp vụ đúng.

Ví dụ, giá có thể bắt buộc với sản phẩm bán trực tuyến nhưng không áp dụng với bài hướng dẫn miễn phí. Giờ mở cửa có thể bắt buộc với địa điểm đang hoạt động, nhưng không áp dụng với doanh nghiệp hoàn toàn trực tuyến.

### 5.4. Required phải gắn với nhu cầu người dùng

Không biến mọi field có sẵn thành required. Một thuộc tính chỉ nên bắt buộc nếu thiếu nó làm người dùng không thể hiểu, phân biệt hoặc hành động trên trang. Ngược lại, không hạ một field quan trọng xuống optional chỉ để tăng số lượng trang được publish.

## 6. Phân loại lỗi dữ liệu

Nên phân loại rõ để báo cáo và xử lý đúng.

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Missing | Không có tên hoặc mã định danh | Bổ sung hoặc loại khỏi publish |
| Empty | Chuỗi rỗng hoặc chỉ có khoảng trắng | Chuẩn hóa thành missing rồi xử lý |
| Invalid format | Giá trị ngày sai định dạng | Parse/normalize hoặc quarantine |
| Out of range | Giá âm ngoài quy tắc | Chặn và điều tra nguồn |
| Stale | Giá/tồn kho quá SLA | Refresh hoặc không hiển thị như hiện tại |
| Duplicate | Hai bản ghi cùng entity ID | Deduplicate và xác định bản chuẩn |
| Conflict | Hai nguồn đưa ra địa chỉ khác nhau | Áp dụng source precedence hoặc review |
| Referential error | category_id không tồn tại | Sửa mapping hoặc quarantine |
| Semantic error | Lat/lon không khớp địa chỉ | Geocode/verify lại |
| Unsupported | Nguồn không có quyền tái xuất bản | Không publish field hoặc record |

### 6.1. Missing khác với unknown

- Missing: nguồn không cung cấp giá trị.
- Unknown: đã kiểm tra nhưng chưa xác định được giá trị.
- Not applicable: thuộc tính không áp dụng cho thực thể.
- Withheld: có dữ liệu nhưng không được phép hiển thị.
- Not verified: giá trị được cung cấp nhưng chưa xác minh.

Không gộp tất cả thành chuỗi "N/A". Giữ trạng thái riêng giúp template và quy trình xử lý thể hiện chính xác.

### 6.2. Sentinel values

Các giá trị như 0, -1, 9999, "TBD", "N/A" hoặc "Unknown" đôi khi được dùng để biểu diễn thiếu dữ liệu. Cần định nghĩa rõ theo từng field. Không coi 0 là missing nếu 0 là giá trị nghiệp vụ hợp lệ, ví dụ số lượng đánh giá bằng 0 hoặc phí bằng 0.

## 7. Đo completeness ở cấp field

Completeness của một thuộc tính được tính trên những bản ghi mà thuộc tính đó thực sự áp dụng.

\[
Completeness_f =
\frac{\text{Số bản ghi có giá trị hợp lệ cho field }f}
{\text{Số bản ghi đủ điều kiện và field }f\text{ áp dụng}}
\times 100\%
\]

Ví dụ:
- Có 2.000 sản phẩm đang được bán.
- 1.940 sản phẩm có giá hợp lệ.
- Giá là thuộc tính bắt buộc cho tất cả sản phẩm trong nhóm.

Completeness của price:

\[
\frac{1.940}{2.000}\times100\%=97\%
\]

Nếu chỉ có 1.500 sản phẩm thực sự được bán trực tuyến và 500 sản phẩm còn lại là mẫu trưng bày không áp dụng giá, mẫu số phải là 1.500 theo định nghĩa eligibility đã thống nhất.

### 7.1. Dùng mẫu số đúng

Không lấy toàn bộ bảng dữ liệu làm mẫu số cho field chỉ áp dụng ở một nhóm record. Ví dụ, shipping_weight chỉ áp dụng với hàng hóa cần vận chuyển; không áp dụng cho dịch vụ tư vấn.

### 7.2. Báo cáo completeness theo cohort

Tách theo:
- Nguồn dữ liệu.
- Content type.
- Category.
- Quốc gia/khu vực.
- Ngôn ngữ.
- Thời gian nhập.
- Batch hoặc pipeline version.

Một mức trung bình 98% toàn hệ thống có thể che giấu một nguồn mới chỉ đạt 60%.

### 7.3. Field completeness phải tính giá trị hợp lệ

Ví dụ, chuỗi "0 đồng" có thể không parse được thành decimal; địa chỉ "Hồ Chí Minh" có thể thiếu cấp đường/phường theo yêu cầu; URL ảnh có thể tồn tại nhưng trả 404. Test cần xác minh định dạng và quy tắc nghiệp vụ, không chỉ kiểm tra NOT NULL.

## 8. Đo completeness ở cấp record

Record completeness cho biết một thực thể có đủ tất cả trường bắt buộc và vượt qua validation của các trường đó hay không. Trong bài này, freshness được đo riêng; publish eligibility mới là quyết định kết hợp completeness, freshness và các điều kiện khác.

\[
Record\ Completeness =
\frac{\text{Số record vượt qua tất cả required-field checks}}
{\text{Tổng record đủ điều kiện}}
\times100\%
\]

Ví dụ:
- Có 5.000 bản ghi sản phẩm đang hoạt động.
- 4.650 bản ghi có đầy đủ ID, tên, category và giá hợp lệ.
- 350 bản ghi còn lại thiếu ít nhất một field bắt buộc.

Record completeness:

\[
\frac{4.650}{5.000}\times100\%=93\%
\]

### 8.1. Một field thiếu có thể làm record không đạt

Nếu trang sản phẩm cần ID, tên, category và giá, một record thiếu giá có thể không đạt completeness gate dù ba field còn lại đều hợp lệ. Tuy nhiên, nếu giá không áp dụng theo loại sản phẩm, contract cần phản ánh điều kiện đó. Một record đạt completeness vẫn có thể không đủ điều kiện publish nếu giá hoặc tồn kho đã stale.

### 8.2. Không dùng trung bình field để thay thế record completeness

Giả sử bốn field đều có completeness 95%, nhưng mỗi field thiếu ở các record khác nhau. Tỷ lệ record có đủ cả bốn field có thể thấp hơn đáng kể 95%. Vì vậy cần đo cả field-level và record-level.

### 8.3. Tách record hợp lệ khỏi record đủ điều kiện publish

Một record có thể hợp lệ về schema nhưng không đủ thông tin để tạo trang hữu ích. Eligibility publish cần kết hợp:
- Record validity.
- Required-field completeness.
- Freshness.
- Uniqueness.
- Content value.
- Quyền sử dụng dữ liệu.

## 9. Đo coverage của tập thực thể

Coverage trả lời website đã thu thập và xác minh được bao nhiêu phần của tập thực thể mục tiêu.

\[
Coverage =
\frac{\text{Số thực thể mục tiêu có bản ghi hợp lệ}}
{\text{Tổng số thực thể trong universe mục tiêu}}
\times100\%
\]

Ví dụ, một website muốn tạo trang cho 500 chi nhánh đang hoạt động trong một chuỗi. Hệ thống có 460 bản ghi được xác minh và còn hoạt động:

\[
\frac{460}{500}\times100\%=92\%
\]

Coverage 92% không có nghĩa mọi trang trong 460 bản ghi đều đủ chất lượng. Cần kết hợp với completeness và freshness.

### 9.1. Xác định universe mục tiêu

Mẫu số phải có định nghĩa rõ:
- Tất cả sản phẩm đang bán?
- Tất cả địa điểm đang hoạt động?
- Tất cả dịch vụ được cung cấp ở thị trường đó?
- Tất cả model còn được hỗ trợ?

Nếu universe thay đổi, ghi lại phiên bản và thời điểm. Không so sánh coverage giữa hai kỳ khi mẫu số khác nhau mà không giải thích.

### 9.2. Không mở rộng coverage bằng thực thể không xác minh

Không thêm địa điểm, sản phẩm hoặc doanh nghiệp chỉ để tăng số URL. Một record không có bằng chứng thực thể tồn tại không nên được xem là coverage hợp lệ.

## 10. Kiểm tra freshness và tuổi dữ liệu

Freshness là mức độ dữ liệu phản ánh đúng trạng thái hiện tại của thực thể tại thời điểm người dùng truy cập.

Một cách đo cơ bản:

\[
Data\ Age = Current\ Time - Source\ Updated\ Time
\]

Ví dụ, nguồn xác nhận tồn kho cập nhật lúc 09:00 và pipeline kiểm tra lúc 10:30. Data age là 90 phút. Nếu SLA tồn kho là 2 giờ, record vẫn nằm trong cửa sổ freshness.

### 10.1. Dùng timestamp đúng ngữ nghĩa

Cần biết timestamp thể hiện:
- Khi dữ liệu thay đổi tại nguồn.
- Khi nguồn đồng bộ.
- Khi hệ thống lấy dữ liệu.
- Khi record được xử lý.
- Khi trang được publish.

Nếu nguồn không cung cấp source_updated_at, có thể dùng observed_at nhưng phải ghi rõ đây là thời điểm quan sát, không phải bằng chứng dữ liệu vừa thay đổi.

### 10.2. Freshness compliance

\[
Freshness\ Compliance_f =
\frac{\text{Số record có data age không vượt SLA của field }f}
{\text{Số record đủ điều kiện và field }f\text{ áp dụng}}
\times100\%
\]

Ví dụ:
- Có 8.000 sản phẩm cần đồng bộ tồn kho.
- 7.600 record được xác nhận trong vòng SLA 2 giờ.

Freshness compliance là:

\[
\frac{7.600}{8.000}\times100\%=95\%
\]

Cần báo cáo thêm số record stale và unknown timestamp; không gộp unknown vào fresh.

### 10.3. Độ mới phải được đánh giá theo thuộc tính

Giá, tồn kho và trạng thái còn bán có thể thay đổi nhiều lần trong ngày. Tên thương hiệu hoặc kích thước sản phẩm có thể ổn định trong thời gian dài. Không dùng một SLA 24 giờ cho mọi field.

## 11. Đặt freshness SLA theo tốc độ thay đổi

SLA là khoảng thời gian tối đa dữ liệu được chấp nhận trước khi cần refresh hoặc đánh dấu stale. SLA phải phản ánh rủi ro khi hiển thị dữ liệu cũ.

| Thuộc tính | Tính chất thay đổi | SLA minh họa | Hành động khi quá SLA |
|---|---|---|---|
| Tồn kho | Thay đổi nhanh | 15 phút–2 giờ | Refresh; không khẳng định còn hàng |
| Giá bán | Có thể thay đổi thường xuyên | 2–24 giờ | Kiểm tra lại hoặc ẩn giá cũ |
| Trạng thái dịch vụ | Thay đổi theo vận hành | 1–24 giờ | Xác minh trước khi hiển thị |
| Giờ hoạt động | Có thay đổi theo ngày/mùa | 1–7 ngày hoặc theo lịch hiệu lực | Hiển thị ngày xác minh; cảnh báo khi stale |
| Địa chỉ chi nhánh | Thường ổn định nhưng tác động cao | Theo sự kiện và kiểm tra định kỳ | Tạm ngưng trang nếu có xung đột nghiêm trọng |
| Thông số sản phẩm | Thường ổn định theo model | Khi có version mới hoặc theo feed | Đối chiếu nguồn chính thức |
| Mô tả nền | Ít thay đổi | Theo chu kỳ biên tập | Review nội dung |
| Đánh giá | Cập nhật liên tục | Theo lần đồng bộ | Ghi rõ thời điểm và số lượng |

Các khoảng trên chỉ là ví dụ để thiết kế SLA. Mỗi doanh nghiệp cần chọn SLA dựa trên tần suất thay đổi, nguồn, tác động đến người dùng và khả năng cập nhật.

### 11.1. Phân loại freshness status

Có thể dùng:
- **Fresh:** data age nằm trong SLA.
- **Aging:** gần chạm SLA, cần ưu tiên refresh.
- **Stale:** vượt SLA.
- **Unknown:** không có timestamp đáng tin.
- **Source unavailable:** không thể xác nhận trạng thái do nguồn lỗi.

Không gán Fresh cho record chỉ vì pipeline vừa chạy thành công.

### 11.2. Dùng freshness budget

Với thuộc tính thay đổi nhanh, chia SLA thành các mốc:
- Refresh due.
- Warning threshold.
- Hard expiry.

Ví dụ SLA 2 giờ có thể cảnh báo ở 90 phút và chặn hiển thị trạng thái "còn hàng" khi vượt 2 giờ. Các mốc này là quy tắc vận hành nội bộ.

### 11.3. Xem xét ngày hiệu lực

Một số dữ liệu có ngày bắt đầu/kết thúc hiệu lực. Giờ hoạt động ngày lễ, chương trình khuyến mãi hoặc lịch sự kiện cần được kiểm tra theo valid_from và valid_to, không chỉ updated_at.

## 12. Phân biệt data freshness với pipeline freshness

Pipeline có thể chạy đúng lịch nhưng dữ liệu vẫn cũ vì nguồn không cập nhật. Ngược lại, nguồn đã cập nhật nhưng pipeline lỗi khiến website chưa nhận được giá trị mới.

Theo dõi riêng:
- **Source freshness:** nguồn đã cập nhật dữ liệu khi nào?
- **Ingestion freshness:** hệ thống thu thập dữ liệu gần nhất khi nào?
- **Transformation freshness:** dữ liệu được chuẩn hóa gần nhất khi nào?
- **Publication freshness:** trang công khai được cập nhật gần nhất khi nào?

### 12.1. Chẩn đoán theo timestamp

| Tình huống | Khả năng xảy ra | Hướng kiểm tra |
|---|---|---|
| Source mới, ingestion cũ | Connector hoặc job ingest lỗi | Queue, API, credential, scheduler |
| Source cũ, ingestion mới | Nguồn chưa cập nhật hoặc trả cache | Source feed, cache header, provider SLA |
| Ingestion mới, transform cũ | Job transform bị kẹt | Orchestrator, dependency, retry |
| Transform mới, publication cũ | Cache hoặc publish job lỗi | CMS queue, CDN purge, publish event |
| Tất cả timestamp mới nhưng giá trị không đổi bất thường | Nguồn gửi snapshot cũ với timestamp mới | So sánh payload, checksum và source audit |

### 12.2. Không cập nhật timestamp giả

Không thay source_updated_at bằng thời điểm pipeline chạy để làm record có vẻ mới. Cách làm này che giấu lỗi nguồn và khiến dashboard freshness mất ý nghĩa.

### 12.3. Theo dõi ingestion lag

\[
Ingestion\ Lag = Ingested\ At - Source\ Updated\ At
\]

Lag lớn có thể cho biết hệ thống thu thập chậm. Nhưng nếu nguồn chỉ cung cấp timestamp theo ngày hoặc timezone không rõ, cần chuẩn hóa trước khi tính.

## 13. Kiểm tra kiểu dữ liệu và định dạng

Validation nên bắt đầu bằng schema và tiếp tục bằng quy tắc ngữ nghĩa.

### 13.1. Kiểu dữ liệu

- ID là string ổn định, không bị mất số 0 đầu.
- Giá là decimal, không phải chuỗi định dạng theo locale.
- Ngày giờ có timezone hoặc quy ước timezone.
- Latitude/longitude là số trong miền hợp lệ.
- URL được parse và kiểm tra scheme.
- Boolean không dùng nhiều cách biểu diễn mơ hồ.
- Enum chỉ nhận các giá trị được định nghĩa.

### 13.2. Chuẩn hóa đơn vị

Ví dụ:
- Giá lưu bằng số và currency code.
- Khối lượng lưu theo đơn vị chuẩn.
- Kích thước lưu cùng đơn vị.
- Khoảng cách dùng một đơn vị thống nhất.
- Nhiệt độ ghi rõ Celsius/Fahrenheit.
- Thời gian dùng ISO 8601 hoặc chuẩn đã thống nhất.

Không chuẩn hóa bằng cách xóa ký tự một cách mù quáng. Ví dụ "1.250" có thể là một nghìn hai trăm năm mươi hoặc 1,25 tùy locale. Cần biết quy tắc của nguồn.

### 13.3. Unicode và ngôn ngữ

Với dữ liệu tiếng Việt:
- Chuẩn hóa Unicode nhất quán.
- Xử lý khoảng trắng thừa.
- Giữ dấu tiếng Việt.
- Không tự bỏ dấu trong tên hiển thị.
- Tách display name khỏi normalized key nếu cần tìm kiếm không dấu.
- Kiểm tra encoding khi import/export.

### 13.4. URL và slug

- Slug ổn định và duy nhất.
- Không chứa ký tự điều khiển hoặc khoảng trắng lỗi.
- URL dùng hostname production chuẩn.
- Không tạo slug chỉ từ trường có thể thay đổi thường xuyên.
- Có redirect khi slug thay đổi.
- Không tạo URL rỗng hoặc placeholder.

## 14. Kiểm tra tính hợp lệ theo miền giá trị và quy tắc nghiệp vụ

Một giá trị đúng kiểu vẫn có thể sai về nghiệp vụ.

Ví dụ:
- Giá là số nhưng âm ngoài quy tắc.
- Tọa độ nằm ngoài phạm vi địa lý mục tiêu.
- Ngày kết thúc sớm hơn ngày bắt đầu.
- Tồn kho âm nhưng trạng thái lại là in_stock.
- Chi nhánh ghi closed nhưng giờ mở cửa vẫn được hiển thị như đang hoạt động.
- Sản phẩm discontinued vẫn nằm trong danh mục đang bán.
- Rating cao nhưng review_count bằng 0.
- Currency code không khớp thị trường.

### 14.1. Range checks

Đặt miền giá trị theo loại thực thể. Không áp một range chung cho mọi loại sản phẩm. Ví dụ, cân nặng của thiết bị điện tử và vật liệu xây dựng có phân phối rất khác nhau.

### 14.2. Cross-field checks

Kiểm tra quan hệ giữa nhiều field:
- valid_to phải sau valid_from.
- price_currency phải có khi price có giá trị.
- availability phải phù hợp với inventory state.
- latitude và longitude phải cùng có hoặc cùng thiếu.
- rating_value phải nằm trong thang rating đã định nghĩa.
- review_count không âm.
- country và postal_code phải tương thích nếu quy tắc địa phương yêu cầu.

### 14.3. Semantic checks

Một số lỗi chỉ phát hiện được khi đối chiếu ngữ nghĩa:
- Địa chỉ ghi Quận 1 nhưng tọa độ nằm ở tỉnh khác.
- Tên sản phẩm và category không tương thích.
- Trang dịch vụ tại địa điểm không có dịch vụ đó.
- Ảnh đại diện thuộc sản phẩm khác.
- Bản dịch locale không khớp thực thể gốc.

Semantic checks có thể cần rule, reference data hoặc human review.

## 15. Kiểm tra uniqueness và duplicate entities

Programmatic SEO thường tạo một URL cho mỗi entity. Nếu entity bị trùng, website có thể sinh nhiều trang gần như giống nhau hoặc chia tín hiệu giữa các URL.

### 15.1. Chọn định danh ổn định

Ưu tiên:
- ID từ hệ thống nguồn có thẩm quyền.
- Mã sản phẩm chính thức.
- Mã chi nhánh.
- ID pháp nhân hoặc mã định danh được phép sử dụng.
- Composite key đã định nghĩa khi không có ID đơn.

Không dùng tên hiển thị làm khóa duy nhất nếu tên có thể đổi hoặc nhiều thực thể có tên giống nhau.

### 15.2. Phát hiện duplicate

Kiểm tra:
- Trùng primary key.
- Trùng mã sản phẩm trong cùng nhà sản xuất.
- Trùng địa chỉ và tọa độ trong cùng thương hiệu.
- Trùng số điện thoại hoặc website theo quy tắc cho phép.
- Tên gần giống nhưng thực thể khác.
- Một entity xuất hiện trong nhiều nguồn với ID khác nhau.

### 15.3. Entity resolution

Khi hai nguồn có thể nói về cùng một thực thể:
1. Chuẩn hóa tên, địa chỉ, ID và contact.
2. So khớp deterministic theo ID đáng tin.
3. Dùng fuzzy matching để tạo candidate, không tự động gộp mọi trường hợp.
4. Đánh giá bằng nhiều thuộc tính.
5. Review thủ công khi confidence thấp.
6. Lưu quyết định merge/split và lineage.

### 15.4. Không gộp chỉ vì tên giống nhau

Hai cửa hàng có cùng tên ở hai tỉnh có thể là hai địa điểm khác nhau. Hai model có tên thương mại giống nhau nhưng khác SKU hoặc phiên bản cũng không nên gộp.

## 16. Kiểm tra quan hệ tham chiếu và tính nhất quán giữa bảng

Dữ liệu thường được phân tách thành nhiều bảng: entity, category, location, brand, attribute, price và availability.

### 16.1. Referential integrity

Mỗi foreign key phải trỏ đến record tồn tại:
- product.category_id → category.id.
- branch.brand_id → brand.id.
- page.entity_id → entity.id.
- translation_group_id → translation group.
- location_id → location table.

Record có foreign key mồ côi cần được sửa hoặc quarantine trước khi publish.

### 16.2. Consistency giữa bảng

Kiểm tra:
- Category path khớp category ID.
- Brand trong trang khớp entity record.
- URL slug khớp canonical slug.
- Giá và currency đồng bộ.
- Trang địa điểm dùng đúng tọa độ và địa chỉ.
- Bản dịch trỏ đúng entity gốc.
- Số lượng đánh giá khớp aggregate hoặc ghi rõ nguồn và thời điểm.

### 16.3. Consistency giữa nguồn

Khi hai nguồn mâu thuẫn:
- Không tự động lấy giá trị có lợi hơn cho nội dung.
- Xem nguồn nào có thẩm quyền với field.
- So sánh timestamp và độ tin cậy.
- Ghi conflict.
- Chọn giá trị theo quy tắc hoặc chuyển review.
- Lưu quyết định và người phê duyệt.

## 17. Chuẩn hóa địa lý và dữ liệu theo thị trường

Với Programmatic SEO cho địa điểm hoặc dịch vụ địa phương, dữ liệu địa lý cần được xác minh cẩn thận.

### 17.1. Thuộc tính địa điểm

Có thể gồm:
- Tên địa điểm.
- Địa chỉ đầy đủ.
- Tỉnh/thành, quận/huyện, phường/xã.
- Postal code nếu có.
- Latitude/longitude.
- Khu vực phục vụ.
- Giờ hoạt động.
- Số điện thoại.
- Website.
- Trạng thái hoạt động.

### 17.2. Chuẩn hóa địa giới

Tên đơn vị hành chính có thể thay đổi. Cần:
- Lưu mã định danh địa lý ổn định nếu nguồn cung cấp.
- Lưu tên hiện hành và tên lịch sử khi cần.
- Ghi ngày hiệu lực của thay đổi.
- Mapping dữ liệu cũ sang đơn vị mới.
- Không chỉ replace chuỗi tên mà bỏ qua ranh giới thực tế.

### 17.3. Kiểm tra tọa độ

- Latitude nằm trong [-90, 90].
- Longitude nằm trong [-180, 180].
- Hai giá trị cùng có.
- Tọa độ không rơi vào vị trí mặc định như tâm thành phố nếu chưa xác minh.
- Tọa độ phù hợp với địa chỉ và vùng phục vụ.
- Không dùng tọa độ giả để tạo trang local landing page.

### 17.4. Thị trường và locale

Với website đa thị trường:
- Currency và định dạng giá theo thị trường.
- Ngôn ngữ phù hợp nội dung.
- Đơn vị đo nhất quán.
- Quy định địa phương được phản ánh đúng.
- Availability và shipping không áp dụng ngoài vùng phục vụ.
- Timezone được xác định cho giờ hoạt động và lịch sự kiện.

Không dịch tên thực thể hoặc địa chỉ theo cách làm mất khả năng nhận diện.

## 18. Kiểm tra nội dung có giá trị riêng từ dữ liệu

Data contract chỉ bảo đảm cấu trúc và độ tin cậy, chưa bảo đảm trang đáng được xuất bản.

### 18.1. Kiểm tra value threshold

Trước khi tạo trang, hỏi:
- Trang có đáp ứng một nhu cầu tìm kiếm cụ thể không?
- Có đủ thuộc tính để phân biệt entity này với entity khác không?
- Có thông tin hữu ích ngoài việc thay tên trong template không?
- Người dùng có thể đưa ra quyết định tốt hơn sau khi đọc không?
- Dữ liệu có nguồn và thời điểm rõ ràng không?
- Có trang nào khác đang phục vụ cùng intent tốt hơn không?

### 18.2. Phát hiện trang gần như giống nhau

Có thể so sánh:
- Số lượng thuộc tính khác biệt.
- Tỷ lệ nội dung chung.
- Giá trị dữ liệu riêng.
- Search intent.
- Internal links và quan hệ entity.
- Khả năng hoàn thành tác vụ của người dùng.

Không dùng một tỷ lệ văn bản duy nhất để kết luận chất lượng. Một trang địa điểm có thể dùng chung nhiều cấu trúc nhưng vẫn có giá trị nếu địa chỉ, dịch vụ, khu vực, giờ hoạt động và thông tin xác minh thực sự khác nhau.

### 18.3. Không xuất bản trang chỉ vì record tồn tại

Nếu record chỉ có tên và một category chung, template dài không tạo ra thông tin hữu ích. Hãy giữ record ở trạng thái chưa publish cho đến khi đủ dữ liệu hoặc xác định một cách trình bày khác phù hợp.

### 18.4. Tránh scaled content abuse

Tạo số lượng lớn trang chủ yếu để thao túng thứ hạng, trong khi nội dung ít giá trị hoặc không mang lại thông tin hữu ích cho người dùng, có thể vi phạm chính sách spam về scaled content abuse. Việc nội dung được tạo bằng dữ liệu, template hay AI không tự làm nó có giá trị. Cần đánh giá mục đích và lợi ích thực tế của từng nhóm trang.

## 19. Thiết kế publish gate theo chất lượng dữ liệu

Publish gate là điều kiện quyết định một record có được phép tạo hoặc cập nhật trang công khai hay không.

### 19.1. Các điều kiện hard gate

Có thể chặn publish khi:
- Thiếu primary key hoặc entity ID.
- Thiếu field bắt buộc theo content type.
- Giá trị sai kiểu hoặc ngoài miền hợp lệ.
- Entity duplicate chưa được xử lý.
- Quan hệ tham chiếu bị lỗi.
- Nguồn không có quyền sử dụng.
- Field quan trọng stale hoặc timestamp không đáng tin.
- Dữ liệu mâu thuẫn nghiêm trọng.
- Không có nội dung đủ để đáp ứng nhu cầu trang.

### 19.2. Warning gate

Có thể cho publish nhưng tạo cảnh báo khi:
- Một field optional thiếu.
- Ảnh phụ chưa có.
- Mô tả chưa tối ưu.
- Thuộc tính ít quan trọng gần chạm SLA.
- Nguồn dự phòng đang được dùng.
- Có một số field chưa được xác minh nhưng không ảnh hưởng tuyên bố chính.

### 19.3. Publish status

Một mô hình trạng thái:
- draft_data: dữ liệu mới nhập, chưa validate.
- quarantined: có lỗi cần điều tra.
- ready: vượt qua contract và freshness gate.
- published: đã xuất bản.
- stale_review: dữ liệu đã vượt SLA, cần xem xét.
- suppressed: tạm ngừng tạo hoặc hiển thị trang.
- retired: entity không còn hoạt động hoặc không còn phục vụ.

Tên trạng thái có thể khác theo CMS. Điều quan trọng là mỗi trạng thái có hành vi rõ đối với public URL, sitemap, canonical, robots và internal links.

### 19.4. Không dùng noindex như cách sửa mọi lỗi dữ liệu

Noindex có thể phù hợp khi cần giữ trang cho người dùng nhưng không muốn trang xuất hiện trong tìm kiếm. Tuy nhiên, noindex không làm dữ liệu sai trở nên đúng và không thay thế việc sửa hoặc loại bỏ record. Nếu URL không còn nội dung hoặc entity không tồn tại, cần chọn hành vi HTTP và lifecycle phù hợp.

## 20. Xử lý missing, stale và conflicting data

Không nên tự động điền giá trị giả để đạt completeness.

### 20.1. Khi field bắt buộc bị thiếu

- Kiểm tra nguồn có cung cấp field không.
- Kiểm tra lỗi mapping hoặc transform.
- Thử nguồn dự phòng có thẩm quyền.
- Nếu vẫn thiếu, quarantine hoặc không publish record.
- Ghi rõ field nào thiếu và batch nào bị ảnh hưởng.

### 20.2. Khi field optional bị thiếu

- Ẩn module nội dung tương ứng.
- Không render placeholder lặp lại.
- Không tự suy diễn giá trị.
- Có thể hiển thị trạng thái "Chưa có thông tin" nếu điều đó hữu ích và trung thực.
- Ghi completeness metric để theo dõi nguồn.

### 20.3. Khi field stale

Tùy mức độ rủi ro:
- Refresh từ nguồn.
- Hiển thị thời điểm xác minh gần nhất.
- Ẩn giá trị có thể gây hiểu nhầm.
- Tạm ngừng trang hoặc phần nội dung.
- Giữ lại dữ liệu lịch sử nếu có ích, nhưng gắn nhãn lịch sử rõ ràng.

Ví dụ, giá cũ có thể được giữ trong lịch sử giá nếu ghi đúng ngày; không nên hiển thị như giá hiện hành.

### 20.4. Khi nguồn xung đột

- Đánh dấu conflict.
- Áp dụng source precedence nếu đã được phê duyệt.
- Nếu xung đột ảnh hưởng quyết định của người dùng, chuyển review.
- Không tự lấy trung bình hai giá hoặc hai tọa độ.
- Lưu cả giá trị nguồn và quyết định cuối cùng.

### 20.5. Không biến missing thành dữ liệu giả

Không tự tạo rating, review, giá, số liệu thống kê, giờ mở cửa, địa chỉ hoặc chứng nhận. Nếu chưa xác minh, hãy thể hiện đúng trạng thái hoặc không xuất bản nội dung đó.

## 21. Xây dựng pipeline kiểm tra dữ liệu

Một pipeline tốt tách bước thu thập, chuẩn hóa, validate, publish và monitor.

~~~mermaid
flowchart TD
    A[Source systems and feeds] --> B[Ingest raw data]
    B --> C[Store source snapshot and lineage]
    C --> D[Normalize and transform]
    D --> E[Schema and field validation]
    E --> F[Freshness and completeness checks]
    F --> G[Entity resolution and consistency]
    G --> H{Publish eligibility?}
    H -->|Fail| I[Quarantine and create issue]
    H -->|Pass| J[Generate or update page]
    J --> K[Technical SEO validation]
    K --> L[Publish and update sitemap]
    L --> M[Monitor data and search outcomes]
    M --> N[Refresh or review]
    N --> B
~~~

### 21.1. Ingest

- Ghi source ID và batch ID.
- Giữ raw payload theo chính sách.
- Kiểm tra schema nguồn.
- Xác nhận số lượng record.
- Ghi timestamp và lỗi kết nối.
- Không publish trực tiếp từ raw input.

### 21.2. Normalize và transform

- Chuẩn hóa kiểu dữ liệu.
- Chuẩn hóa đơn vị.
- Mapping enum.
- Chuẩn hóa Unicode.
- Xử lý timezone.
- Chuẩn hóa ID và URL.
- Áp dụng source precedence.
- Giữ lại lineage của field sau transform.

### 21.3. Validate

Chạy:
- Schema validation.
- Required-field checks.
- Range và format checks.
- Freshness checks.
- Duplicate detection.
- Referential integrity.
- Cross-field rules.
- Conflict checks.
- Eligibility và content-value checks.

### 21.4. Publish

Chỉ publish record đã vượt gate. Ghi dataset version, thời điểm publish và page ID. Nếu dữ liệu mới không hợp lệ, giữ phiên bản công khai cuối cùng chỉ khi nó vẫn an toàn và không gây hiểu nhầm; nếu dữ liệu cũ đã stale nghiêm trọng, áp dụng chính sách suppress hoặc review.

### 21.5. Monitor

Theo dõi lỗi theo nguồn, field, category và batch. Tạo cảnh báo khi completeness, freshness hoặc valid rate giảm bất thường. Đừng chỉ ghi log lỗi rồi để pipeline tiếp tục publish các bản ghi không đạt.

## 22. Kiểm thử dữ liệu trong CI và trước mỗi batch publish

CI nên kiểm tra cả code thay đổi và dữ liệu được đưa vào.

### 22.1. Pull request checks

Khi thay đổi schema hoặc transformation:
- Schema compatibility.
- Required field mapping.
- Enum mapping.
- Unit conversion.
- Null handling.
- Timestamp semantics.
- Duplicate key behavior.
- Golden test fixtures.
- Backward compatibility của URL và entity ID.

### 22.2. Batch validation

Trước khi publish một batch:
- Tổng record nhận được.
- Số record hợp lệ.
- Số record quarantine.
- Completeness theo field.
- Record completeness.
- Freshness compliance.
- Duplicate rate.
- Conflict count.
- Số trang được tạo/cập nhật/ẩn.
- So sánh với batch trước.

### 22.3. Regression test

Lưu một tập record đại diện đã được xác minh. Sau khi thay đổi transform, so sánh:
- Field values.
- Canonical slug.
- Page title.
- Structured data.
- Internal links.
- Publish status.
- Timestamp.
- URL output.

Nếu thay đổi hàng loạt ngoài dự kiến, yêu cầu review trước khi publish.

### 22.4. Full scan và sample

- Chạy full scan cho các quy tắc rẻ và quan trọng như null, type, duplicate ID.
- Dùng sample hoặc kiểm tra sâu cho các bước tốn chi phí như geocoding hoặc human review.
- Tăng sampling ở nguồn mới, batch bất thường hoặc field có rủi ro cao.
- Không dùng sample để thay thế hard checks cho toàn bộ record nếu lỗi có thể gây hại diện rộng.

## 23. Ví dụ SQL kiểm tra completeness và freshness

Các truy vấn dưới đây là mẫu SQL tổng quát. Cú pháp interval, boolean và tên bảng cần điều chỉnh theo hệ quản trị dữ liệu thực tế.

### 23.1. Tính completeness của field

~~~sql
SELECT
    COUNT(*) AS eligible_records,
    SUM(
        CASE
            WHEN price IS NOT NULL
             AND price >= 0
             AND currency = 'VND'
            THEN 1 ELSE 0
        END
    ) AS valid_price_records
FROM products
WHERE is_active = TRUE
  AND is_for_sale = TRUE;
~~~

Tỷ lệ completeness:

\[
\frac{valid\_price\_records}{eligible\_records}\times100\%
\]

### 23.2. Tính freshness compliance

~~~sql
SELECT
    COUNT(*) AS eligible_records,
    SUM(
        CASE
            WHEN source_updated_at IS NOT NULL
             AND source_updated_at >= CURRENT_TIMESTAMP - INTERVAL '2 hours'
             AND source_updated_at <= CURRENT_TIMESTAMP + INTERVAL '5 minutes'
            THEN 1 ELSE 0
        END
    ) AS fresh_records
FROM product_inventory
WHERE is_active = TRUE;
~~~

Nếu source timestamp có timezone không rõ hoặc không phản ánh thời điểm cập nhật thực, kết quả này không đáng tin. Chuẩn hóa timestamp trước khi tính; timestamp nằm xa trong tương lai phải bị đánh dấu invalid thay vì được tính là fresh. Khoảng dung sai 5 phút trong ví dụ chỉ để minh họa việc xử lý lệch đồng hồ và cần cấu hình theo hệ thống.

### 23.3. Tìm duplicate entity ID

~~~sql
SELECT
    product_id,
    COUNT(*) AS record_count
FROM products
GROUP BY product_id
HAVING COUNT(*) > 1;
~~~

### 23.4. Tìm foreign key bị thiếu

~~~sql
SELECT p.product_id, p.category_id
FROM products p
LEFT JOIN categories c
    ON c.category_id = p.category_id
WHERE c.category_id IS NULL;
~~~

### 23.5. Kiểm tra freshness unknown riêng

~~~sql
SELECT COUNT(*) AS unknown_timestamp_records
FROM product_inventory
WHERE is_active = TRUE
  AND source_updated_at IS NULL;
~~~

Không gộp unknown timestamp vào nhóm fresh hoặc stale. Cần báo cáo riêng để đội ngũ biết phần dữ liệu chưa thể đánh giá.

## 24. Phát hiện drift và bất thường trong dữ liệu

Data drift là thay đổi trong phân phối hoặc đặc tính dữ liệu theo thời gian. Nó có thể đến từ thay đổi thị trường thật, nguồn thay đổi schema hoặc lỗi pipeline.

### 24.1. Theo dõi phân phối

Ví dụ:
- Tỷ lệ sản phẩm có giá bằng 0 tăng đột biến.
- Số địa điểm có giờ hoạt động trống tăng.
- Tỷ lệ record thuộc category "Other" tăng mạnh.
- Phần lớn tọa độ mới tập trung tại một điểm mặc định.
- Một nguồn đột ngột trả cùng một giá cho hàng nghìn sản phẩm.
- Tỷ lệ bản ghi bị quarantine tăng sau release.

### 24.2. So sánh theo baseline

Lưu baseline theo:
- Source.
- Content type.
- Category.
- Market.
- Field.
- Batch.
- Transformation version.

So sánh cả số tuyệt đối và tỷ lệ. Một nguồn nhỏ có thể tăng lỗi từ 1 lên 10 record, tỷ lệ tăng mạnh nhưng ảnh hưởng tổng thể nhỏ; một nguồn lớn tăng lỗi 1% có thể ảnh hưởng hàng nghìn trang.

### 24.3. Kiểm tra schema drift

Nguồn có thể:
- Đổi tên field.
- Đổi kiểu dữ liệu.
- Đổi đơn vị.
- Thay enum.
- Bỏ field.
- Thay cấu trúc lồng nhau.
- Đổi timezone hoặc semantics của timestamp.

Schema drift cần được phát hiện trước transform. Không để pipeline âm thầm map một field không còn tồn tại thành NULL trên toàn batch.

### 24.4. Anomaly không tự động đồng nghĩa với lỗi

Một đợt tăng giá, đóng cửa hoặc thay đổi tồn kho có thể là biến động thực. Hệ thống nên đánh dấu và xác minh theo nguồn, không tự động sửa về trung bình lịch sử.

## 25. Dashboard chất lượng dữ liệu cho Programmatic SEO

Dashboard cần phục vụ hành động, không chỉ trình bày một data quality score.

### 25.1. Nhóm KPI cốt lõi

| KPI | Công thức/ý nghĩa |
|---|---|
| Field completeness | Tỷ lệ record có giá trị hợp lệ cho field áp dụng |
| Record completeness | Tỷ lệ record vượt tất cả required checks |
| Entity coverage | Tỷ lệ thực thể mục tiêu có record hợp lệ |
| Freshness compliance | Tỷ lệ record nằm trong SLA của field |
| Validity rate | Tỷ lệ record vượt format, range và semantic rules |
| Duplicate rate | Tỷ lệ record thuộc nhóm trùng |
| Referential integrity | Tỷ lệ quan hệ tham chiếu hợp lệ |
| Conflict rate | Tỷ lệ record có xung đột chưa giải quyết |
| Quarantine rate | Tỷ lệ record bị cách ly |
| Publish eligibility | Tỷ lệ record đủ điều kiện tạo/cập nhật trang |

### 25.2. Tách dữ liệu theo nguồn và field

Không chỉ hiển thị trung bình toàn hệ thống. Cần drill down theo:
- Source ID.
- Field name.
- Content type.
- Category.
- Country/region.
- Locale.
- Batch ID.
- Template version.

### 25.3. Hiển thị trend và trạng thái

Mỗi metric nên có:
- Current value.
- Baseline.
- Thay đổi so với kỳ trước.
- SLA hoặc threshold.
- Số record bị ảnh hưởng.
- Owner.
- Last successful run.
- Issue hoặc incident liên quan.

### 25.4. Không gộp thành một điểm duy nhất

Một data quality score tổng hợp có thể hữu ích để theo dõi xu hướng, nhưng không được che giấu hard failure. Ví dụ, completeness 99% không bù cho một lỗi địa chỉ nghiêm trọng trên trang có lượng truy cập lớn.

## 26. Quản lý quarantine và phục hồi dữ liệu

Quarantine là vùng giữ các record không vượt validation để ngăn chúng đi vào trang công khai.

### 26.1. Nội dung của quarantine record

Lưu:
- Entity ID.
- Source ID.
- Batch ID.
- Field lỗi.
- Giá trị gốc.
- Giá trị sau transform.
- Rule thất bại.
- Timestamp.
- Error severity.
- Người xử lý.
- Trạng thái khắc phục.

### 26.2. Các cách phục hồi

- Re-fetch từ nguồn.
- Sửa mapping.
- Sửa transformation.
- Yêu cầu provider cập nhật.
- Human verification.
- Merge/split entity.
- Loại record khỏi universe nếu không còn phù hợp.

### 26.3. Không sửa dữ liệu gốc mà không lưu dấu vết

Nếu biên tập viên chỉnh địa chỉ hoặc tên, cần lưu:
- Giá trị nguồn.
- Giá trị đã chỉnh.
- Lý do.
- Người chỉnh.
- Thời điểm.
- Nguồn xác minh.
- Ngày review lại nếu cần.

Điều này giúp tránh việc một chỉnh sửa thủ công bị ghi đè bởi lần đồng bộ tiếp theo.

### 26.4. Khi nguồn bị gián đoạn

- Dừng publish giá trị mới chưa xác minh.
- Xem xét giữ bản dữ liệu cuối cùng nếu vẫn trong SLA.
- Khi vượt SLA, chuyển sang stale policy.
- Không cập nhật timestamp giả.
- Cảnh báo owner và provider.
- Sau khi nguồn phục hồi, chạy reconciliation và kiểm tra batch.

## 27. Tình huống thực hành: catalog sản phẩm có giá và tồn kho stale

Một website bán thiết bị có 10.000 record sản phẩm. Trong số đó, 9.600 record đang hoạt động và đủ điều kiện được xem xét tạo trang. Contract quy định:
- Product ID, tên và category là required.
- Giá bắt buộc với sản phẩm đang bán.
- Tồn kho phải được đồng bộ trong vòng 2 giờ.
- Giá phải được xác nhận trong vòng 24 giờ.
- Sản phẩm discontinued không được hiển thị như đang bán.

### 27.1. Kết quả kiểm tra batch

- 9.600 record đủ điều kiện.
- 9.408 record có giá hợp lệ.
- 9.120 record có tồn kho trong SLA 2 giờ.
- 9.024 record có đủ trường bắt buộc và giá trị hợp lệ, chưa xét freshness.
- 8.832 record vừa có đủ trường bắt buộc vừa có cả giá và tồn kho nằm trong SLA tương ứng.

Completeness của giá:

\[
\frac{9.408}{9.600}\times100\%=98\%
\]

Freshness compliance của tồn kho:

\[
\frac{9.120}{9.600}\times100\%=95\%
\]

Record completeness:

\[
\frac{9.024}{9.600}\times100\%=94\%
\]

### 27.2. Phân tích

Mặc dù completeness giá đạt 98%, chỉ 94% record có đủ tất cả trường bắt buộc và giá trị hợp lệ. Record completeness ở đây chưa bao gồm freshness; freshness được đo riêng để không trộn hai loại chất lượng dữ liệu.

Có 480 record tồn kho quá SLA hoặc không có timestamp đáng tin. Trong 9.024 record đủ trường bắt buộc, 8.832 record cũng có cả giá và tồn kho nằm trong SLA; 192 record còn lại đủ trường nhưng ít nhất một thuộc tính động đã stale hoặc chưa xác minh được. 576 record khác chưa đạt completeness gate. Nhóm 480 record tồn kho stale/unknown có thể giao với cả hai nhóm còn lại, vì vậy không cộng số lượng lỗi field và freshness như những tập độc lập.

### 27.3. Hành động

1. Tách record thiếu giá, tồn kho stale và timestamp unknown.
2. Re-fetch nguồn inventory cho các record stale.
3. Quarantine các record không xác định được trạng thái.
4. Không hiển thị "Còn hàng" nếu dữ liệu vượt SLA.
5. Chỉ publish hoặc cập nhật những record vượt gate.
6. Kiểm tra lại số trang được tạo, sitemap và product structured data.
7. Theo dõi referral, organic landing pages và conversion sau batch.

### 27.4. Bài học

Một nguồn dữ liệu có tỷ lệ completeness cao vẫn có thể tạo ra trải nghiệm sai nếu freshness không được kiểm soát. Giá và tồn kho cần SLA riêng, và trạng thái "không biết" phải khác với "còn hàng".

## 28. Tình huống thực hành: trang địa điểm thiếu địa chỉ và tọa độ không nhất quán

Một website muốn tạo trang cho 1.200 địa điểm dịch vụ tại nhiều tỉnh thành. Dữ liệu được ghép từ hệ thống chi nhánh và một nhà cung cấp dữ liệu địa lý.

### 28.1. Phát hiện

- 1.140 record có tên địa điểm.
- 1.080 record có địa chỉ đầy đủ theo contract.
- 1.020 record có tọa độ hợp lệ về mặt range.
- 42 record có tọa độ không khớp địa chỉ.
- 35 record bị trùng tên và địa chỉ gần giống.
- 18 record không xác định được trạng thái hoạt động.

### 28.2. Phân loại

- Thiếu địa chỉ: lỗi completeness.
- Tọa độ ngoài range: lỗi validity.
- Tọa độ hợp lệ nhưng sai tỉnh: lỗi semantic consistency.
- Trùng thực thể: lỗi entity resolution.
- Trạng thái hoạt động không rõ: dữ liệu unknown, không được tự coi là open.

### 28.3. Hành động

1. Đối chiếu địa chỉ với hệ thống chi nhánh có thẩm quyền.
2. Re-geocode các record sai tọa độ.
3. Review nhóm duplicate thay vì tự động gộp.
4. Xác minh trạng thái hoạt động.
5. Quarantine record không đạt required fields.
6. Chỉ tạo trang cho địa điểm có đủ thông tin hữu ích và quyền sử dụng dữ liệu.
7. Kiểm tra địa chỉ, map link, canonical, structured data và sitemap.

### 28.4. Bài học

Một tọa độ hợp lệ về mặt toán học chưa chắc đúng về địa lý. Programmatic SEO cho local pages cần kiểm tra completeness, validity, entity identity và semantic consistency cùng lúc.

## 29. Quy trình vận hành định kỳ

### Hàng ngày hoặc theo SLA nguồn
- Kiểm tra job ingest.
- Kiểm tra source freshness.
- Kiểm tra pipeline lag.
- Quarantine record lỗi.
- Cảnh báo source outage.
- Xác nhận batch publish.

### Hàng tuần
- Báo cáo completeness theo field.
- Kiểm tra duplicate và conflict.
- Phân tích drift.
- Review nguồn có tỷ lệ lỗi tăng.
- Kiểm tra trang stale hoặc suppressed.
- Đối chiếu URL và sitemap sau batch lớn.

### Hàng tháng hoặc theo chu kỳ phù hợp
- Review source registry và license.
- Đánh giá SLA.
- Kiểm tra universe coverage.
- Đánh giá chất lượng trang theo search intent.
- Đối chiếu Search Console và analytics.
- Review quy tắc publish gate.
- Kiểm tra các chỉnh sửa thủ công và lineage.

Tần suất phải dựa trên tốc độ thay đổi dữ liệu và rủi ro. Không cần chạy cùng tần suất cho mọi nguồn và mọi thuộc tính.

## 30. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Chỉ đếm trường khác NULL | Giá trị có thể sai định dạng hoặc không hợp lệ | Tính completeness trên giá trị hợp lệ |
| Dùng một SLA cho mọi field | Tốc độ thay đổi khác nhau | SLA theo thuộc tính và rủi ro |
| Dùng ingestion time làm source update time | Che giấu dữ liệu cũ | Lưu timestamp riêng |
| Gộp missing, unknown và not applicable | Mất ngữ nghĩa dữ liệu | Dùng trạng thái riêng |
| Tự điền giá trị mặc định để đạt completeness | Tạo thông tin sai | Quarantine hoặc hiển thị trạng thái rõ |
| Chỉ xem completeness trung bình | Che giấu lỗi theo nguồn hoặc cohort | Drill down theo field/source/category |
| Chỉ đo field completeness | Record có thể thiếu nhiều field cùng lúc | Đo record completeness |
| Chỉ đo record completeness | Không biết field nào là điểm nghẽn | Đo cả field và record |
| Nhầm coverage với completeness | Bao phủ nhiều entity không đảm bảo từng record tốt | Theo dõi riêng |
| Gộp entity chỉ vì tên giống nhau | Có thể hợp nhất hai thực thể khác nhau | Entity resolution có bằng chứng |
| Publish mọi record có trong database | Tạo trang mỏng hoặc sai | Dùng publish eligibility gate |
| Lấy giá trị mới nhất bất kể nguồn | Timestamp mới không đảm bảo nguồn có thẩm quyền | Source precedence theo field |
| Cập nhật lastmod mỗi lần pipeline chạy | Timestamp không phản ánh thay đổi nội dung | Chỉ cập nhật khi thay đổi đáng kể |
| Không giữ lineage | Không truy ngược được lỗi | Ghi source, batch và transform version |
| Dùng một data quality score duy nhất | Một điểm cao che hard failure | Báo cáo metric riêng và hard gates |

## 31. Checklist kiểm tra dữ liệu cho Programmatic SEO

### Nguồn và lineage
- [ ] Mỗi nguồn có source ID và owner.
- [ ] Có quyền sử dụng và tái xuất bản dữ liệu.
- [ ] Biết field nào do nguồn nào quản lý.
- [ ] Có source of truth và quy tắc precedence.
- [ ] Lưu source timestamp và ingestion timestamp riêng.
- [ ] Có batch ID và transformation version.
- [ ] Có cách truy ngược từ trang về record nguồn.

### Data contract
- [ ] Mỗi content type có schema riêng.
- [ ] Required, optional và conditional được phân biệt.
- [ ] Kiểu dữ liệu, đơn vị và enum được định nghĩa.
- [ ] Có range và cross-field validation.
- [ ] Có quy tắc null, unknown và not applicable.
- [ ] Có freshness SLA theo thuộc tính.
- [ ] Có quy tắc publish eligibility.

### Completeness và coverage
- [ ] Completeness được tính trên giá trị hợp lệ.
- [ ] Mẫu số chỉ gồm record đủ điều kiện và field áp dụng.
- [ ] Có field-level completeness.
- [ ] Có record-level completeness.
- [ ] Coverage có universe mục tiêu rõ.
- [ ] Báo cáo tách theo source, category, locale và batch.
- [ ] Duplicate và orphan references được kiểm tra.

### Freshness
- [ ] Source freshness tách khỏi pipeline freshness.
- [ ] Timestamp có timezone/semantics rõ.
- [ ] Unknown timestamp được báo riêng.
- [ ] Có freshness compliance theo field.
- [ ] Có cảnh báo trước khi vượt SLA.
- [ ] Có stale policy và fallback source.
- [ ] Không cập nhật timestamp giả.

### Publish và SEO
- [ ] Record không đạt hard gate bị quarantine.
- [ ] Không tự bịa giá, rating, địa chỉ hoặc giờ hoạt động.
- [ ] Trang có đủ dữ liệu để tạo giá trị riêng.
- [ ] Nội dung không chỉ thay tên trong template.
- [ ] URL, canonical, sitemap và structured data đúng.
- [ ] Trang stale hoặc entity đã retired có lifecycle rõ.
- [ ] Không tạo hàng loạt trang ít giá trị để thao túng thứ hạng.

### Giám sát
- [ ] Dashboard có completeness, freshness, validity và coverage.
- [ ] Có baseline và anomaly detection.
- [ ] Có owner và escalation cho từng nguồn.
- [ ] Có quarantine queue.
- [ ] Có audit trail cho chỉnh sửa thủ công.
- [ ] Có đối chiếu Search Console, analytics và conversion.
- [ ] Có quy trình phục hồi và kiểm tra sau batch.

## 32. Tài liệu tham khảo

- [Google Search Central – Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies): chính sách spam, bao gồm scaled content abuse và nội dung được tạo chủ yếu để thao túng thứ hạng.
- [Google Search Central – Creating helpful, reliable, people-first content](https://developers.google.com/search/docs/fundamentals/creating-helpful-content): cách đánh giá nội dung có giá trị, hữu ích và phục vụ người dùng.
- [Google Search Central – Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): yêu cầu về URL và dữ liệu sitemap.
- [Google Search Central – General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): yêu cầu về tính chính xác và nhất quán giữa structured data với nội dung trang.
- [Google Search Central – Product structured data](https://developers.google.com/search/docs/appearance/structured-data/product): thuộc tính sản phẩm, giá, tình trạng hàng và điều kiện áp dụng.
- [Schema.org](https://schema.org/): từ vựng chuẩn hóa để mô tả loại thực thể và thuộc tính.
- [W3C – Data on the Web Best Practices](https://www.w3.org/TR/dwbp/): nguyên tắc về metadata, provenance, chất lượng, phiên bản và khả năng tái sử dụng dữ liệu.

Chất lượng Programmatic SEO bắt đầu từ dữ liệu có nguồn gốc rõ, đủ mới và đủ đầy đủ cho mục đích của từng trang. Hãy đo riêng completeness theo field, completeness theo record, coverage của tập thực thể và freshness theo SLA của từng thuộc tính. Kết hợp các phép đo đó với validation ngữ nghĩa, uniqueness, referential integrity và publish gate để ngăn dữ liệu sai lan ra hàng nghìn URL. Khi nguồn lỗi hoặc dữ liệu không đạt, cần quarantine, xác minh và lưu lineage thay vì tự điền giá trị giả. Chỉ xuất bản khi dữ liệu đủ tin cậy và trang thực sự giúp người dùng hoàn thành nhu cầu tìm kiếm.
