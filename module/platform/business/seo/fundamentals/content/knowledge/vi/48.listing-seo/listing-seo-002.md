# Thiết kế danh mục, bộ lọc và tiêu chí chất lượng tin đăng cho danh bạ hoặc sàn giao dịch

Danh mục và bộ lọc quyết định cách người dùng khám phá tin đăng trên một danh bạ hoặc sàn giao dịch. Chúng cũng quyết định cách website tổ chức chủ đề, tạo URL, liên kết giữa các trang và giúp công cụ tìm kiếm hiểu trang nào đại diện cho một nhu cầu cụ thể.

Một hệ thống có thể có hàng triệu tổ hợp bộ lọc nhưng chỉ một phần rất nhỏ trong số đó có nhu cầu tìm kiếm độc lập và đủ nguồn cung để trở thành landing page hữu ích. Nếu mọi tổ hợp đều tạo URL có thể lập chỉ mục, website dễ sinh nhiều trang gần giống, trang rỗng, trang ít tin và đường dẫn crawl không cần thiết. Ngược lại, nếu chỉ có một vài danh mục chung, người dùng khó tìm đúng loại tin và website bỏ lỡ những nhóm nhu cầu có ý nghĩa.

Bài học này thuộc chương **SEO tin đăng** của dịch vụ **SEO_FUNDAMENTALS**. Nội dung tập trung vào ba lớp thiết kế có liên hệ nhưng có mục đích riêng:

- **Taxonomy/danh mục:** phân loại đối tượng và tổ chức cấu trúc chủ đề.
- **Facets/bộ lọc:** cho phép người dùng thu hẹp tập kết quả theo thuộc tính.
- **Quality gates/tiêu chí chất lượng:** xác định tin nào đủ chính xác, hữu ích và đáng tin cậy để xuất bản, phân phối hoặc xem xét lập chỉ mục.

Bài học hướng dẫn cách nghiên cứu nhu cầu tìm kiếm, xây cây danh mục, chọn thuộc tính lọc, quản lý URL và indexation, đặt tiêu chí chất lượng theo ngành, vận hành kiểm duyệt và đo hiệu quả.

## 1. Vai trò của danh mục, bộ lọc và chất lượng tin đăng

Một sàn giao dịch thường có nhiều loại đối tượng và nhiều cách người dùng tìm chúng. Người tìm nhà có thể bắt đầu từ loại bất động sản, khu vực, ngân sách và số phòng ngủ. Người tìm việc có thể chọn ngành nghề, cấp bậc, địa điểm, hình thức làm việc và mức lương. Người tìm doanh nghiệp có thể chọn ngành, dịch vụ, khu vực phục vụ và giờ hoạt động.

Ba lớp thiết kế trả lời ba câu hỏi:

| Lớp | Câu hỏi | Kết quả |
|---|---|---|
| Danh mục | Đây là loại đối tượng nào? | Cấu trúc chủ đề ổn định |
| Bộ lọc | Người dùng muốn thu hẹp theo điều kiện nào? | Tập kết quả phù hợp hơn |
| Chất lượng | Tin có đủ chính xác và hữu ích không? | Kết quả đáng tin cậy |

### Khi ba lớp bị trộn lẫn

- Mỗi bộ lọc trở thành một danh mục mới, làm cây danh mục quá sâu.
- Mỗi tổ hợp thuộc tính tạo URL mới dù không có nhu cầu tìm kiếm riêng.
- Tin thiếu giá, địa điểm hoặc trạng thái vẫn được đưa vào danh mục chính.
- Trang danh mục hiển thị nhiều tin hết hạn hoặc không liên quan.
- Đội SEO không thể giải thích vì sao một trang được index còn trang khác thì không.

### Mục tiêu thiết kế

- Người dùng hiểu mình đang ở danh mục nào.
- Tên danh mục phản ánh cách người dùng mô tả nhu cầu.
- Bộ lọc dùng thuộc tính có ý nghĩa và dữ liệu đáng tin cậy.
- Mỗi trang được index có một mục đích tìm kiếm và giá trị riêng.
- Tin đăng đáp ứng tiêu chí chất lượng tương ứng với loại tin.
- URL, canonical, sitemap và internal links nhất quán.
- Taxonomy có thể mở rộng mà không phải đổi URL hàng loạt.

## 2. Bắt đầu từ nhu cầu tìm kiếm và nhiệm vụ của người dùng

Không nên xây danh mục chỉ theo cấu trúc phòng ban, tên bảng dữ liệu hoặc cách đội kỹ thuật tổ chức hệ thống. Hãy bắt đầu từ việc người dùng muốn hoàn thành điều gì.

### Các loại nhu cầu phổ biến

| Nhu cầu | Ví dụ truy vấn | Cấu trúc thường phù hợp |
|---|---|---|
| Tìm một loại đối tượng | căn hộ cho thuê, việc làm kế toán | Danh mục |
| Tìm tại một khu vực | nhà bán quận 7, nha khoa ở Đà Nẵng | Danh mục + địa điểm |
| Tìm theo thuộc tính | xe số tự động, căn hộ 2 phòng ngủ | Facet hoặc landing page chọn lọc |
| Tìm theo điều kiện | việc làm remote, nhà dưới 3 tỷ | Facet hoặc landing page chọn lọc |
| So sánh lựa chọn | cửa hàng sửa laptop, công ty logistics | Danh bạ hoặc trang tổng hợp |
| Tìm một đối tượng cụ thể | tên doanh nghiệp, mã sản phẩm | Trang entity hoặc listing |

### Thu thập bằng chứng

Có thể kết hợp:

- Search Console: query, impressions, clicks, CTR và landing page hiện tại.
- Công cụ nghiên cứu từ khóa: biến thể từ ngữ, xu hướng và mức độ quan tâm.
- Search nội bộ: cụm từ người dùng nhập, bộ lọc thường dùng và truy vấn không có kết quả.
- Dữ liệu vận hành: số lượng tin theo danh mục, địa điểm và thuộc tính.
- Hỗ trợ khách hàng: cách người dùng mô tả nhu cầu và vấn đề thường gặp.
- Nghiên cứu SERP: loại trang, định dạng nội dung và cách đối thủ tổ chức kết quả.
- Phỏng vấn hoặc usability test: người dùng có hiểu nhãn danh mục và bộ lọc không.

Không xem volume từ khóa là bằng chứng duy nhất. Một truy vấn có volume lớn nhưng nguồn cung quá ít, dữ liệu không đủ chính xác hoặc không phù hợp mô hình kinh doanh có thể không nên trở thành landing page.

### Lập bản đồ query-to-page

Mỗi nhóm truy vấn nên có trang đích dự kiến:

| Query cluster | Search intent | Trang đích |
|---|---|---|
| căn hộ cho thuê | Tìm danh sách căn hộ | Danh mục căn hộ cho thuê |
| căn hộ cho thuê Hà Nội | Tìm theo địa điểm | Danh mục + khu vực |
| căn hộ 2 phòng ngủ Hà Nội | Tìm theo loại và thuộc tính | Landing page chọn lọc nếu đủ nhu cầu/nguồn cung |
| căn hộ giá dưới 10 triệu | Tìm theo ngân sách | Bộ lọc; chỉ tạo landing page nếu có lý do |
| căn hộ gần trường đại học X | Tìm theo địa danh/điểm đến | Landing page khu vực nếu có nguồn cung và nội dung phù hợp |

Một query cluster không nhất thiết phải có một URL riêng. Nhiều truy vấn có cùng ý định có thể được phục vụ bởi một trang đủ tốt.

## 3. Xây dựng taxonomy: danh mục phản ánh loại đối tượng

Taxonomy là hệ thống phân loại có quy tắc. Danh mục cấp cao thường trả lời “đây là loại gì?”, trong khi thuộc tính lọc trả lời “loại này có đặc điểm nào?”.

### Ví dụ cây danh mục bất động sản

~~~text
Bất động sản
├── Mua bán
│   ├── Căn hộ
│   ├── Nhà riêng
│   ├── Đất
│   └── Mặt bằng kinh doanh
└── Cho thuê
    ├── Căn hộ
    ├── Nhà riêng
    ├── Phòng trọ
    └── Văn phòng
~~~

### Ví dụ cây danh mục việc làm

~~~text
Việc làm
├── Công nghệ thông tin
│   ├── Phát triển phần mềm
│   ├── Kiểm thử
│   └── Hạ tầng và vận hành
├── Kinh doanh
│   ├── Bán hàng
│   └── Phát triển khách hàng
└── Tài chính
    ├── Kế toán
    └── Phân tích tài chính
~~~

### Ví dụ cây danh mục danh bạ doanh nghiệp

~~~text
Doanh nghiệp
├── Sức khỏe
│   ├── Phòng khám
│   ├── Nha khoa
│   └── Nhà thuốc
├── Nhà cửa
│   ├── Điện nước
│   ├── Sửa chữa
│   └── Thiết kế nội thất
└── Vận tải
    ├── Chuyển nhà
    ├── Logistics
    └── Vận chuyển hành khách
~~~

Đây là ví dụ khái niệm. Cây thực tế cần dựa vào cách người dùng phân loại, nguồn cung và phạm vi dịch vụ.

## 4. Nguyên tắc thiết kế cây danh mục

### Một cấp cha phải có quan hệ ngữ nghĩa với cấp con

Cấp con phải là một loại hoặc phân nhóm hợp lý của cấp cha. Không đưa một thuộc tính như “giá dưới 5 triệu” thành nhánh ngang hàng với “căn hộ” nếu nó chỉ là điều kiện lọc.

### Không tạo cây quá sâu

Cây quá sâu khiến người dùng phải đi qua nhiều bước và làm cấu trúc liên kết phức tạp. Cây quá phẳng lại khiến danh mục khó phân biệt. Hãy chọn độ sâu vừa đủ để nhóm có ý nghĩa.

### Không tạo danh mục chỉ để chứa một vài tin nhất thời

Một nhánh có nguồn cung rất ít, không có nhu cầu riêng hoặc chỉ xuất hiện trong một chiến dịch ngắn có thể phù hợp làm filter hơn là danh mục cố định.

### Tránh danh mục chồng lấn

Ví dụ “thiết kế nội thất”, “dịch vụ nội thất” và “trang trí nhà” có thể gần nghĩa. Cần xác định ranh giới:

- Một danh mục có thể bao gồm danh mục kia không?
- Người dùng có hiểu sự khác nhau không?
- Có nội dung hoặc nguồn cung đủ khác biệt không?
- Có query cluster riêng không?

Nếu hai danh mục gần như cùng trả lời một nhu cầu, cân nhắc hợp nhất hoặc dùng nhãn phụ.

### Danh mục phải ổn định hơn tin đăng

Tin thay đổi hàng ngày, taxonomy nên thay đổi có kiểm soát. Đừng tạo hoặc xóa nhánh mỗi khi có một xu hướng ngắn hạn.

## 5. Xác định ranh giới giữa danh mục và thuộc tính

Một quy tắc hữu ích là:

- Nếu thuộc tính định nghĩa một loại đối tượng có ý nghĩa ổn định, nó có thể là danh mục.
- Nếu thuộc tính mô tả một đặc điểm có thể kết hợp với nhiều điều kiện khác, nó thường là facet.
- Nếu thuộc tính chỉ có giá trị cho một nhóm nhỏ hoặc một truy vấn hiếm, nó thường không cần một landing page riêng.

### Ví dụ

| Thuộc tính | Thường nên là | Lý do |
|---|---|---|
| Mua bán/cho thuê | Nhánh danh mục hoặc loại giao dịch | Thay đổi mục đích chính |
| Căn hộ/nhà riêng/đất | Danh mục con | Là loại bất động sản |
| Thành phố/quận | Facet địa điểm hoặc landing page chọn lọc | Kết hợp được với nhiều danh mục |
| Giá | Facet dạng khoảng | Giá thay đổi liên tục |
| Số phòng ngủ | Facet dạng số | Có thể kết hợp với nhiều địa điểm và mức giá |
| Nội thất | Facet dạng thuộc tính | Không nhất thiết là loại đối tượng |
| Sort theo giá | Chế độ sắp xếp | Không tạo ý định tìm kiếm mới |
| Còn hàng/hết hàng | Trạng thái | Phản ánh khả dụng |

### Kiểm tra bằng câu hỏi

1. Người dùng có gọi đây là một loại đối tượng không?
2. Có nội dung, nguồn cung và nhu cầu riêng không?
3. Nhánh có ổn định theo thời gian không?
4. Người dùng có cần tìm nó trực tiếp từ menu không?
5. Nó có thể kết hợp với nhiều thuộc tính khác không?

Không có một đáp án máy móc cho mọi ngành. Ví dụ “việc làm remote” có thể là filter trong một sản phẩm, nhưng cũng có thể là landing page có nhu cầu riêng nếu dữ liệu và trải nghiệm đủ tốt.

## 6. Mô hình dữ liệu taxonomy

Taxonomy nên có ID ổn định, tên hiển thị và quy tắc URL rõ ràng.

### Trường dữ liệu tham khảo

| Trường | Ý nghĩa |
|---|---|
| category_id | ID ổn định |
| parent_id | Danh mục cha |
| name | Tên hiển thị |
| slug | Thành phần URL |
| description | Mô tả phạm vi danh mục |
| synonyms | Từ đồng nghĩa và biến thể |
| status | Active, deprecated hoặc hidden |
| sort_order | Thứ tự hiển thị |
| canonical_category_id | Danh mục thay thế khi hợp nhất |
| index_policy | Quy tắc index của trang danh mục |
| required_attributes | Thuộc tính bắt buộc của loại tin |
| allowed_attributes | Thuộc tính có thể sử dụng |
| created_at/updated_at | Lịch sử thay đổi |

### ID ổn định, slug có thể thay đổi

Không dùng tên danh mục làm khóa dữ liệu. Slug có thể được chuẩn hóa hoặc thay đổi, nhưng category_id nên ổn định để listing không bị mất liên kết.

Khi slug thay đổi:

- Tạo redirect từ URL cũ sang URL mới.
- Cập nhật internal links.
- Cập nhật canonical.
- Cập nhật sitemap.
- Kiểm tra không tạo redirect chain.
- Lưu lịch sử slug để xử lý URL cũ.

### Synonyms và tên gọi địa phương

Người dùng có thể dùng nhiều từ cho cùng một loại dịch vụ hoặc sản phẩm. Lưu synonym giúp search nội bộ hiểu truy vấn, nhưng không cần tạo URL riêng cho từng cách gọi nếu nội dung và ý định giống nhau.

Ví dụ: “phòng trọ”, “phòng cho thuê” và “phòng thuê” có thể được ánh xạ đến một taxonomy node, tùy cách dùng thực tế và ý định tìm kiếm.

## 7. Quản trị taxonomy và thay đổi danh mục

Taxonomy cần một quy trình thay đổi có chủ sở hữu.

### Những thay đổi cần quản lý

- Tạo danh mục mới.
- Đổi tên hoặc slug.
- Di chuyển danh mục sang cha khác.
- Hợp nhất hai danh mục.
- Ngừng sử dụng một danh mục.
- Thêm synonym.
- Thay đổi thuộc tính bắt buộc.
- Thay đổi index policy.

### Quy trình thay đổi

1. Ghi nhận lý do và bằng chứng nhu cầu.
2. Kiểm tra nguồn cung và dữ liệu.
3. Kiểm tra query cluster và trang hiện có.
4. Đánh giá ảnh hưởng đến URL và internal links.
5. Xác định mapping từ danh mục cũ sang mới.
6. Kiểm thử trên môi trường staging.
7. Triển khai migration.
8. Kiểm tra redirect, canonical và sitemap.
9. Theo dõi Search Console và search nội bộ.
10. Lưu quyết định và người phê duyệt.

### Hợp nhất danh mục

Chỉ redirect danh mục cũ sang danh mục mới khi hai trang có mục đích đủ gần. Nếu danh mục cũ có phạm vi khác, có thể giữ trang cũ hoặc thiết kế trang tổng hợp thay vì redirect máy móc.

## 8. Thiết kế facets: bộ lọc theo thuộc tính

Facet là một thuộc tính cho phép người dùng thu hẹp danh sách. Một danh mục có thể có nhiều nhóm facet.

### Ví dụ bất động sản

- Khu vực.
- Mức giá.
- Diện tích.
- Số phòng ngủ.
- Số phòng tắm.
- Loại hình.
- Nội thất.
- Hướng nhà.
- Pháp lý.
- Tình trạng tin.

### Ví dụ việc làm

- Địa điểm.
- Ngành nghề.
- Cấp bậc.
- Mức lương.
- Hình thức làm việc.
- Loại hợp đồng.
- Kinh nghiệm.
- Kỹ năng.
- Ngôn ngữ.
- Ngày đăng.

### Ví dụ danh bạ doanh nghiệp

- Khu vực.
- Ngành nghề.
- Dịch vụ cung cấp.
- Giờ hoạt động.
- Có phục vụ tại nhà hay không.
- Ngôn ngữ hỗ trợ.
- Chứng nhận.
- Phương thức liên hệ.

Chỉ thêm facet nếu dữ liệu có thể thu thập và duy trì đủ chính xác. Bộ lọc “được xác minh” không có ý nghĩa nếu trạng thái xác minh không có quy trình và bằng chứng.

## 9. Phân loại kiểu facet

| Kiểu | Ví dụ | Thành phần giao diện |
|---|---|---|
| Categorical | Loại nhà, ngành nghề | Checkbox hoặc select |
| Hierarchical | Tỉnh → quận → phường | Select phụ thuộc |
| Numeric range | Giá, diện tích, lương | Min/max hoặc slider |
| Boolean | Có nội thất, có bãi xe | Toggle/checkbox |
| Date/time | Ngày đăng, giờ hoạt động | Date picker hoặc khoảng thời gian |
| Availability | Còn phòng, đang tuyển | Checkbox/status |
| Geographic | Bán kính, khu vực phục vụ | Location selector/map |
| Multi-value | Ngôn ngữ, kỹ năng | Multi-select |
| Sort | Mới nhất, giá tăng dần | Sort control, không phải facet |

Sort thay đổi thứ tự kết quả. Nó không nên bị nhầm thành một thuộc tính phân loại hoặc một trang chủ đề mới.

## 10. Chọn facet nào nên hiển thị?

Không phải thuộc tính nào có trong database cũng cần đưa lên giao diện.

### Tiêu chí lựa chọn

- Người dùng có thường dùng thuộc tính này không?
- Thuộc tính có ảnh hưởng lớn đến quyết định không?
- Dữ liệu có đầy đủ và chính xác không?
- Giá trị có dễ hiểu không?
- Có đủ lựa chọn để bộ lọc hữu ích không?
- Có thể kết hợp với những facet khác một cách hợp lý không?
- Bộ lọc có làm giao diện quá tải không?

### Ưu tiên theo hành vi

Có thể xếp hạng facet bằng:

- Tỷ lệ người dùng sử dụng.
- Tỷ lệ phiên có áp dụng filter.
- Tỷ lệ click vào kết quả sau lọc.
- Tỷ lệ chuyển đổi của phiên có lọc.
- Tỷ lệ kết quả rỗng.
- Tần suất người dùng xóa hoặc đổi filter.
- Tỷ lệ dữ liệu thiếu.

Không chỉ tối ưu theo số lần nhấp. Một filter được dùng nhiều nhưng tạo kết quả rỗng hoặc không giúp hoàn thành tác vụ có thể đang gây trải nghiệm xấu.

## 11. Thiết kế bộ lọc dễ hiểu và dễ kết hợp

### Nhãn rõ ràng

Dùng ngôn ngữ người dùng hiểu. Ví dụ “Giá thuê mỗi tháng” rõ hơn “Price range” trong giao diện tiếng Việt.

### Giá trị không mơ hồ

Với giá, ghi đơn vị tiền và chu kỳ. Với diện tích, ghi m². Với lương, phân biệt gross/net nếu nền tảng có dữ liệu đó.

### Cho biết số kết quả

Có thể hiển thị số lượng dự kiến theo từng giá trị facet nếu dữ liệu đủ mới. Nếu số lượng chỉ là ước tính hoặc cập nhật chậm, phải tránh tạo kỳ vọng sai.

### Hỗ trợ nhiều lựa chọn

Nếu cho phép chọn nhiều ngành nghề hoặc nhiều tiện ích, cần định nghĩa logic:

- OR giữa các giá trị cùng facet.
- AND giữa các facet khác nhau.

Ví dụ người dùng chọn “căn hộ” và “nhà riêng” có thể muốn OR giữa hai loại; đồng thời chọn “Hà Nội” và “giá dưới 15 triệu” là AND giữa các nhóm điều kiện.

### Có thể xóa từng điều kiện

Hiển thị filter chips hoặc trạng thái đã chọn để người dùng biết vì sao tập kết quả thay đổi và có thể bỏ từng điều kiện.

### Không làm mất ngữ cảnh

Khi người dùng mở một listing rồi quay lại, giữ bộ lọc và vị trí trang nếu có thể. URL nên phản ánh trạng thái tìm kiếm có thể chia sẻ hoặc bookmark.

## 12. Mô hình URL cho danh mục và bộ lọc

URL phải ổn định, có thể đọc, dễ chuẩn hóa và phản ánh đúng trang.

### URL danh mục

Ví dụ:

~~~text
/bat-dong-san
/bat-dong-san/mua-ban
/bat-dong-san/mua-ban/can-ho
/viec-lam/cong-nghe-thong-tin
/danh-ba/nha-khoa
~~~

### URL filter

Có thể dùng query parameters:

~~~text
/bat-dong-san/mua-ban/can-ho?city=ha-noi
/bat-dong-san/mua-ban/can-ho?city=ha-noi&bedrooms=2
~~~

Hoặc dùng route tĩnh cho những landing page được chọn:

~~~text
/bat-dong-san/mua-ban/can-ho/ha-noi
~~~

Không có một định dạng URL duy nhất bắt buộc cho mọi website. Quan trọng là quy tắc nhất quán và khả năng kiểm soát index.

### Quy tắc URL

- Dùng một host và giao thức chuẩn.
- Chuẩn hóa trailing slash.
- Chuẩn hóa chữ thường và encoding.
- Chuẩn hóa tên tham số.
- Không tạo tham số trùng lặp.
- Có thứ tự tham số ổn định nếu hệ thống cần.
- Loại tracking parameters khỏi URL canonical.
- Không đưa session ID vào URL có thể crawl.
- Tránh URL vô hạn do tham số tự do.

### Không tạo slug từ mọi giá trị filter

Giá trị như giá tối thiểu, giá tối đa, ngày, khoảng cách hoặc từ khóa tự do có thể tạo ra vô số biến thể. Chỉ dùng route tĩnh khi có landing page được quản trị và có nhu cầu riêng.

## 13. Tổ hợp filter và nguy cơ bùng nổ URL

Nếu một danh mục có:

- 20 khu vực.
- 8 khoảng giá.
- 6 loại tài sản.
- 5 mức diện tích.
- 4 trạng thái nội thất.

Số tổ hợp tối đa nếu chọn một giá trị mỗi nhóm là:

~~~text
20 × 8 × 6 × 5 × 4 = 19,200 combinations
~~~

Nếu cho phép chọn nhiều giá trị hoặc thêm sort, query tự do và ngày đăng, số URL có thể tăng nhanh hơn nữa.

### Vì sao đây là vấn đề?

- Nhiều trang chỉ khác một giá trị nhỏ.
- Có nhiều URL không có kết quả.
- Crawler khám phá nhiều tổ hợp ít giá trị.
- Internal links có thể tạo đường dẫn gần như vô hạn.
- Search engine khó xác định trang nào là đại diện.
- Đội nội dung khó duy trì mô tả riêng cho từng trang.

Không phải tất cả URL đều được crawl hoặc index, nhưng hệ thống vẫn cần kiểm soát khả năng sinh URL và đường dẫn khám phá.

## 14. Xây dựng indexation policy cho facets

Mỗi loại URL cần một chính sách rõ. Không để hành vi index phụ thuộc ngẫu nhiên vào route hoặc template.

### Các nhóm URL

| Nhóm | Ví dụ | Chính sách thường dùng |
|---|---|---|
| Core category | Căn hộ cho thuê | Index nếu trang có giá trị |
| Category + location | Căn hộ cho thuê Hà Nội | Có thể index nếu có nhu cầu và nguồn cung |
| Category + một facet phổ biến | Việc làm remote | Đánh giá như landing page riêng |
| Nhiều facet kết hợp | Remote, lương cao, junior, Hà Nội | Thường không index tự động |
| Sort URL | Giá tăng dần | Không tạo trang SEO riêng |
| Tracking URL | utm_source | Canonical về URL sạch |
| Search nội bộ tự do | ?q=... | Thường không index mặc định |
| Empty result | Filter không có kết quả | Không tạo landing page SEO |

### Các trạng thái kỹ thuật có thể dùng

- Indexable + self-canonical: trang được chọn làm landing page.
- Canonical về URL đại diện: biến thể nội dung tương đương.
- Noindex: trang cần truy cập nhưng không cần xuất hiện trong Search.
- Robots disallow: hạn chế crawl cho pattern URL không cần Google truy cập, sau khi đánh giá hệ quả.
- Redirect: URL đã được thay thế vĩnh viễn.
- 404/410: tài nguyên không tồn tại hoặc đã bị gỡ.

Không dùng robots.txt như cách thay thế cho noindex. Khi URL bị chặn crawl, Google không thể đọc meta noindex hoặc canonical trên trang đó.

## 15. Chọn landing page từ facet combinations

Một tổ hợp facet chỉ nên trở thành landing page SEO khi có lý do rõ ràng.

### Điều kiện đánh giá

1. Có query cluster hoặc nhu cầu người dùng riêng.
2. Search intent khác biệt đủ rõ so với trang cha.
3. Có nguồn cung phù hợp và đủ ổn định.
4. Trang có thể trình bày giá trị riêng.
5. Dữ liệu thuộc tính đủ chính xác.
6. Trang có thể duy trì nội dung và trải nghiệm tốt.
7. Có đường internal link hợp lý.
8. Không tạo cannibalization với landing page hiện có.

### Ví dụ

“Căn hộ cho thuê tại Hà Nội” có thể là landing page riêng nếu có nguồn cung và nhu cầu tìm kiếm ổn định.

“Căn hộ cho thuê tại Hà Nội, giá 8–9 triệu, 2 phòng ngủ, tầng cao, có bể bơi, đăng trong 3 ngày gần nhất” có thể chỉ là một tổ hợp filter tiện dụng. Không nên tự động tạo URL SEO chỉ vì hệ thống có thể lọc được.

### Tạo landing page có quản trị

Với những tổ hợp được chọn:

- Tạo slug ổn định.
- Viết title và heading phản ánh đúng nhu cầu.
- Có nội dung giới thiệu riêng, hữu ích.
- Hiển thị danh sách kết quả thực sự phù hợp.
- Dùng canonical tự tham chiếu.
- Đưa vào sitemap nếu đủ điều kiện.
- Liên kết từ category hoặc trang khu vực.
- Có owner và lịch đánh giá.

Không tạo đoạn văn thay tên thành phố hoặc danh mục rồi xem đó là nội dung riêng. Trang phải khác biệt bằng nguồn cung, thông tin và khả năng giúp người dùng hoàn thành tác vụ.

## 16. Xử lý trang lọc ít kết quả hoặc không có kết quả

Nguồn cung có thể biến động. Một trang có nhiều tin hôm nay có thể không còn kết quả vào tuần sau.

### Không có kết quả

- Giữ trạng thái bộ lọc để người dùng điều chỉnh.
- Giải thích rõ không có kết quả phù hợp.
- Gợi ý nới điều kiện hoặc xem danh mục cha.
- Không hiển thị thông báo lỗi giả.
- Không tạo trang SEO indexable cho tổ hợp rỗng.
- Chọn noindex hoặc chính sách URL phù hợp với cấu trúc.

### Có rất ít kết quả

- Kiểm tra nhu cầu có thực sự riêng không.
- Xem các tin có đủ chất lượng và khác biệt không.
- Có thể giữ trang cho trải nghiệm filter nhưng không index.
- Tránh viết nội dung SEO dài để che giấu nguồn cung quá ít.

### Nguồn cung trở lại

Nếu trang có nhu cầu và nguồn cung ổn định trở lại, có thể đánh giá lại indexability. Việc bật index cần có kiểm tra chất lượng, nội dung và internal links.

Không bật/tắt index theo mỗi biến động nhỏ hàng ngày. Dùng ngưỡng và cửa sổ đánh giá phù hợp với chu kỳ của ngành.

## 17. Quản lý trang phân trang và sắp xếp

### Pagination

Trang 2, trang 3 chứa các listing khác với trang 1. Không nên mặc định canonical mọi trang phân trang về trang đầu nếu nội dung không giống nhau.

Nguyên tắc:

- Mỗi trang phân trang có URL có thể truy cập.
- Có liên kết next/previous hoặc điều hướng tương đương cho người dùng.
- Listing có thể được khám phá qua liên kết HTML.
- Không dùng fragment chỉ để thay nội dung nếu crawler không thể khám phá các trang.
- Mỗi trang có nội dung phân trang riêng nên dùng URL canonical phù hợp với chính trang đó; không mặc định canonical trang 2, trang 3 về trang 1.
- Không tạo trang phân trang vượt giới hạn vô ích.

### Sort

Sort theo giá, ngày hoặc mức liên quan thường chỉ thay đổi thứ tự. Có thể dùng query parameter cho trải nghiệm, nhưng tránh để mỗi thứ tự trở thành landing page indexable.

### Sort và filter cùng lúc

Nếu người dùng chọn khu vực và sort theo giá, trang vẫn là một tập kết quả đã lọc nhưng thứ tự đã đổi. Canonical và index policy nên dựa trên nội dung tập kết quả, không dựa vào tên tham số đơn thuần.

## 18. Crawl control cho faceted navigation

Faceted navigation có thể tạo nhiều URL mà phần lớn không có giá trị tìm kiếm độc lập.

### Nguyên tắc kiểm soát

- Chỉ tạo liên kết crawlable đến các facet combination có ích.
- Không tạo liên kết HTML cho mọi tổ hợp có thể có.
- Chuẩn hóa URL để tránh nhiều cách biểu diễn cùng một tập kết quả.
- Tránh cho crawler đi qua tham số vô hạn hoặc giá trị tùy ý.
- Hạn chế URL sort và tracking trong đường dẫn khám phá.
- Dùng sitemap cho landing page được chọn, không dùng sitemap để liệt kê mọi filter URL.
- Theo dõi crawl stats và server logs để phát hiện pattern crawl bất thường.

### Khi nào robots.txt có thể hữu ích?

Có thể cân nhắc disallow các pattern facet không cần Google crawl nếu:

- Website không muốn những URL đó được crawl.
- Không cần crawler đọc nội dung hoặc chỉ thị trên URL.
- Không dựa vào robots.txt để loại URL khỏi chỉ mục.
- Đã đánh giá các liên kết ngoài có thể khiến URL bị hiển thị dưới dạng URL-only.

Nếu mục tiêu là yêu cầu Google đọc noindex, canonical hoặc status HTTP, URL phải crawl được. Không chặn trước khi crawler đọc tín hiệu.

### Không dựa vào robots.txt để chuẩn hóa URL

Robots.txt quản lý quyền crawl, không phải công cụ chọn canonical. Hãy dùng redirect, canonical và internal links nhất quán cho các URL tương đương.

## 19. Thiết kế category landing page có giá trị riêng

Một trang danh mục không nên chỉ là tiêu đề cộng danh sách tin. Nó cần giúp người dùng hiểu phạm vi, lựa chọn và đánh giá kết quả.

### Thành phần có thể cần

- Title rõ ràng.
- H1 phản ánh danh mục và địa điểm nếu phù hợp.
- Mô tả ngắn về phạm vi danh mục.
- Bộ lọc phù hợp.
- Số lượng kết quả có cách tính nhất quán.
- Danh sách tin đang hoạt động và liên quan.
- Thông tin hữu ích để so sánh.
- Hướng dẫn hoặc tiêu chí chọn nếu thực sự có giá trị.
- Liên kết đến danh mục cha, con và landing page liên quan.
- Pagination.
- Breadcrumb.
- Trạng thái empty result rõ ràng.

### Nội dung riêng

Có thể bổ sung:

- Khác biệt giữa các loại đối tượng.
- Yếu tố người dùng nên kiểm tra.
- Giải thích đơn vị và thuật ngữ.
- Thông tin khu vực.
- Cách đánh giá nhà cung cấp.
- Hướng dẫn đăng tin hoặc liên hệ an toàn.

Không sao chép cùng một đoạn văn sang hàng trăm trang khu vực rồi chỉ thay tên địa phương.

### Tránh làm trang quá dài

Đặt phần mô tả và hướng dẫn ở vị trí giúp người dùng. Không bắt người dùng cuộn qua nhiều đoạn văn chung chung mới thấy danh sách tin.

## 20. Thiết kế tiêu chí chất lượng tin đăng

Chất lượng tin đăng là mức độ tin cậy, đầy đủ, liên quan và hữu ích của một listing đối với người xem.

Một tin có đủ trường bắt buộc vẫn có thể kém chất lượng nếu thông tin sai, sao chép, không còn khả dụng hoặc gây hiểu nhầm.

### Các chiều chất lượng

| Chiều | Câu hỏi |
|---|---|
| Completeness | Các thông tin cần thiết đã đầy đủ chưa? |
| Accuracy | Giá, địa điểm, trạng thái và thuộc tính có đúng không? |
| Relevance | Tin có thuộc danh mục và đáp ứng bộ lọc không? |
| Uniqueness | Nội dung có mô tả đúng đối tượng riêng không? |
| Freshness | Tin còn khả dụng và được cập nhật khi cần không? |
| Trust | Người đăng và thông tin có thể xác minh không? |
| Media quality | Ảnh và video có rõ, đúng đối tượng và được phép sử dụng không? |
| Usability | Người dùng có thể hiểu và thực hiện bước tiếp theo không? |
| Policy compliance | Tin có tuân thủ chính sách và pháp luật áp dụng không? |

### Chất lượng phải phù hợp theo loại tin

Một tin tuyển dụng cần thông tin công ty, vị trí, địa điểm, trách nhiệm, yêu cầu và cách ứng tuyển. Một tin nhà đất cần địa điểm, diện tích, giá, loại hình và tình trạng pháp lý phù hợp. Một trang danh bạ cần tên doanh nghiệp, địa chỉ hoặc khu vực phục vụ, thông tin liên hệ và dịch vụ.

Không áp cùng một checklist cho mọi danh mục.

## 21. Phân biệt required, recommended và optional attributes

Mỗi category cần một schema thuộc tính riêng.

### Required

Thiếu trường bắt buộc thì không thể hiểu hoặc sử dụng tin một cách an toàn.

Ví dụ:

- Loại đối tượng.
- Trạng thái khả dụng.
- Địa điểm hoặc phạm vi phục vụ khi đây là điều kiện cốt lõi.
- Giá hoặc cách báo giá nếu sản phẩm yêu cầu.
- Thông tin liên hệ hoặc hành động tiếp theo hợp lệ.

### Recommended

Giúp người dùng so sánh và ra quyết định tốt hơn.

Ví dụ:

- Diện tích, số phòng, tiện ích.
- Kinh nghiệm, cấp bậc, phúc lợi.
- Giờ hoạt động, phương thức thanh toán.
- Ảnh thực tế, chứng nhận, chính sách bảo hành.

### Optional

Có thể hữu ích trong một số trường hợp nhưng không cần cho mọi tin.

Ví dụ:

- Hướng ban công.
- Thuộc tính trang trí.
- Ngôn ngữ phụ.
- Thông tin bổ sung ít ảnh hưởng đến quyết định.

### Bảng thuộc tính theo danh mục

| Category | Required | Recommended | Optional |
|---|---|---|---|
| Căn hộ cho thuê | Giá thuê, khu vực, loại hình, trạng thái | Diện tích, phòng ngủ, nội thất, ảnh | Hướng, tầng, tiện ích phụ |
| Việc làm | Chức danh, công ty, địa điểm/hình thức, cách ứng tuyển | Lương, kinh nghiệm, trách nhiệm, phúc lợi | Kỹ năng bổ sung, chứng chỉ |
| Nha khoa | Tên cơ sở, địa điểm/phạm vi, dịch vụ, thông tin liên hệ | Giờ hoạt động, đội ngũ, chứng nhận | Phương thức thanh toán, tiện ích |
| Sản phẩm | Tên, model/định danh, giá/offer, tình trạng | Ảnh, mô tả, thông số, bảo hành | Video, phụ kiện |

Đây là ví dụ tham khảo. Product owner và chuyên gia ngành phải xác định trường bắt buộc theo rủi ro và quy định của từng loại listing.

## 22. Tạo quality score có thể giải thích

Một điểm tổng hợp có thể giúp xếp hàng kiểm duyệt hoặc phát hiện tin cần bổ sung. Điểm phải minh bạch và không thay thế các điều kiện bắt buộc.

### Ví dụ rubric nội bộ

| Thành phần | Trọng số minh họa |
|---|---:|
| Completeness | 25 |
| Accuracy/verification | 25 |
| Relevance to category | 15 |
| Original and specific description | 15 |
| Media quality | 10 |
| Freshness/availability | 10 |
| Tổng | 100 |

### Công thức

~~~text
Quality score
= Completeness points
+ Accuracy points
+ Relevance points
+ Description points
+ Media points
+ Freshness points
~~~

Ví dụ một tin đạt:

- Completeness: 20/25.
- Accuracy: 22/25.
- Relevance: 15/15.
- Description: 10/15.
- Media: 8/10.
- Freshness: 9/10.

~~~text
Quality score = 20 + 22 + 15 + 10 + 8 + 9 = 84/100
~~~

Điểm 84 chỉ là ví dụ theo rubric nội bộ. Không phải thang điểm Google, không phải xác suất index và không bảo đảm thứ hạng.

### Hard gates

Một tin không được vượt qua kiểm duyệt chỉ nhờ điểm cao nếu vi phạm điều kiện bắt buộc:

- Giá hoặc tình trạng bị xác định là sai.
- Không có quyền đăng hoặc nội dung vi phạm.
- Tin đã hết hạn nhưng vẫn giả là đang hoạt động.
- Danh mục không phù hợp.
- Thông tin liên hệ giả hoặc có dấu hiệu lừa đảo.
- Nội dung chứa dữ liệu không được phép công khai.

Hard gate có thể đặt trạng thái rejected, pending verification hoặc blocked cho đến khi xử lý.

## 23. Chất lượng nội dung mô tả

Mô tả cần giúp người dùng hiểu chính xác đối tượng hoặc đề nghị.

### Một mô tả tốt

- Nêu đặc điểm quan trọng.
- Có dữ kiện cụ thể.
- Không mâu thuẫn với thuộc tính có cấu trúc.
- Không sao chép hàng loạt từ listing khác.
- Không nhồi từ khóa.
- Không dùng tuyên bố tuyệt đối không có bằng chứng.
- Không che giấu điều kiện quan trọng.
- Cập nhật khi thông tin thay đổi.

### Mô tả yếu

- Chỉ có tiêu đề lặp lại.
- Dùng câu chung như “giá tốt, liên hệ ngay” mà không có dữ liệu.
- Chứa nhiều từ khóa địa điểm không liên quan.
- Copy cùng một đoạn trên nhiều tin.
- Dùng thông tin đã lỗi thời.
- Không mô tả khác biệt của đối tượng.

### Hỗ trợ người đăng

Có thể cung cấp form theo category, gợi ý trường còn thiếu, ví dụ mô tả tốt và validation theo ngữ cảnh. Tránh bắt người đăng điền những trường không liên quan chỉ để tăng số lượng ký tự.

## 24. Chất lượng hình ảnh và media

Ảnh có thể là bằng chứng quan trọng cho listing, đặc biệt với bất động sản, xe, sản phẩm và dịch vụ.

### Tiêu chí

- Ảnh liên quan đúng đối tượng.
- Có quyền sử dụng.
- Không gây hiểu nhầm về tình trạng.
- Đủ rõ để người dùng đánh giá.
- Không bị watermark của bên khác che khuất thông tin quan trọng.
- Không dùng ảnh stock như thể là ảnh thật của tài sản cụ thể.
- Có alt text mô tả nội dung khi phù hợp.
- Có kích thước và định dạng tối ưu.

### Phát hiện ảnh trùng

Có thể dùng:

- Hash file để tìm bản sao chính xác.
- Perceptual hash để tìm ảnh gần giống.
- Metadata và nguồn upload.
- So sánh ảnh trong cùng listing cluster.

Ảnh giống nhau không đủ chứng minh tin trùng. Một người bán có thể sử dụng ảnh sản phẩm chính hãng cho nhiều offer khác nhau; cần kết hợp ID, giá, người bán và điều kiện.

## 25. Giá, tình trạng và tính khả dụng

Giá và availability là các trường có ảnh hưởng lớn đến quyết định người dùng.

### Giá

- Ghi rõ đơn vị tiền.
- Phân biệt giá cố định, giá từ, giá thỏa thuận và giá theo đơn vị.
- Không dùng giá mồi không phản ánh offer.
- Ghi rõ chu kỳ thuê hoặc trả góp nếu cần.
- Đồng bộ giá trong nội dung hiển thị và structured data.

### Availability

Các trạng thái có thể gồm:

- Available.
- Temporarily unavailable.
- Reserved.
- Sold.
- Out of stock.
- Expired.
- Paused.

Không để tin không còn khả dụng tiếp tục xuất hiện trong tập kết quả đang hoạt động nếu người dùng kỳ vọng có thể giao dịch ngay.

### Validation

- Kiểm tra giá trị hợp lệ theo loại tiền và đơn vị.
- Cảnh báo giá bất thường.
- Xác minh thay đổi lớn.
- Lưu lịch sử thay đổi.
- Không tự động sửa giá mà không có bằng chứng.

## 26. Chất lượng địa điểm và dữ liệu địa lý

Địa điểm vừa là thuộc tính lọc, vừa là thành phần quan trọng của nhu cầu tìm kiếm.

### Các cấp địa lý

- Quốc gia.
- Tỉnh/thành phố.
- Quận/huyện.
- Phường/xã.
- Địa chỉ hoặc điểm tọa độ.
- Bán kính hoặc khu vực phục vụ.

### Quy tắc

- Lưu ID địa lý chuẩn, không chỉ lưu chuỗi tự do.
- Giữ địa chỉ gốc và giá trị chuẩn hóa.
- Phân biệt địa điểm của listing với khu vực phục vụ.
- Xử lý địa giới hành chính thay đổi bằng mapping.
- Không tạo landing page địa phương nếu không có nguồn cung và giá trị riêng.
- Tránh hiển thị địa chỉ chính xác nếu có yêu cầu bảo mật hoặc chính sách.

### Danh bạ doanh nghiệp

Một doanh nghiệp có thể có:

- Một địa chỉ chính.
- Nhiều chi nhánh.
- Khu vực phục vụ rộng.
- Địa chỉ không tiếp khách nhưng vẫn cung cấp dịch vụ tại nhà.

Không dùng một tọa độ duy nhất để đại diện sai cho tất cả phạm vi phục vụ. Mỗi chi nhánh hoặc địa điểm cần được mô tả đúng.

## 27. Tiêu chí riêng cho danh bạ doanh nghiệp

Trang danh bạ cần giúp người dùng xác định doanh nghiệp có thật, cung cấp dịch vụ phù hợp và có thể liên hệ.

### Trường dữ liệu quan trọng

- Tên doanh nghiệp.
- Danh mục/ngành nghề.
- Địa chỉ hoặc khu vực phục vụ.
- Số điện thoại hoặc kênh liên hệ công khai.
- Website chính thức nếu có.
- Giờ hoạt động.
- Dịch vụ và phạm vi cung cấp.
- Chi nhánh.
- Trạng thái hoạt động.
- Bằng chứng xác minh phù hợp.

### Chất lượng danh bạ

- Không tạo nhiều hồ sơ cho cùng một chi nhánh nếu không có lý do.
- Không ghép các doanh nghiệp khác nhau chỉ vì cùng tên.
- Xác minh quyền quản lý hồ sơ.
- Xử lý doanh nghiệp đóng cửa.
- Phân biệt địa chỉ văn phòng với khu vực phục vụ.
- Kiểm soát đánh giá giả và thông tin quảng cáo gây hiểu nhầm.
- Cho phép cập nhật hoặc báo cáo thông tin sai.

### NAP consistency

Tên, địa chỉ và số điện thoại nên nhất quán giữa hồ sơ trên nền tảng và nguồn chính thức mà doanh nghiệp kiểm soát. Nếu có nhiều chi nhánh, mỗi chi nhánh cần thông tin riêng.

## 28. Tiêu chí riêng cho marketplace

Marketplace thường có nhiều seller cung cấp cùng sản phẩm hoặc dịch vụ.

### Phân biệt product và offer

- Product/entity mô tả sản phẩm hoặc đối tượng.
- Offer/listing mô tả đề nghị cụ thể của seller.

Một product có thể có nhiều offer với giá, tình trạng, vận chuyển, bảo hành và tồn kho khác nhau. Không hợp nhất các offer thành một tin duy nhất nếu người dùng cần so sánh seller.

### Chất lượng offer

- Seller có quyền cung cấp.
- Giá và tồn kho chính xác.
- Điều kiện vận chuyển và đổi trả rõ.
- Tình trạng hàng hóa đúng.
- Ảnh và thông số phù hợp.
- Không dùng mô tả gây nhầm lẫn.
- Có chính sách và kênh hỗ trợ.

### Trang tổng hợp sản phẩm

Có thể có trang entity/product tổng hợp nhiều offer. Trang này cần cung cấp giá trị so sánh thật, không chỉ lặp lại cùng một mô tả và danh sách liên kết.

## 29. Trang danh mục ít nguồn cung và danh mục rỗng

Một danh mục có thể tồn tại trong taxonomy nhưng chưa đủ điều kiện để trở thành trang SEO.

### Phân biệt

- Taxonomy node: phân loại hợp lệ trong dữ liệu.
- Navigation item: mục cần hiển thị cho người dùng.
- Indexable landing page: trang đủ giá trị để xem xét lập chỉ mục.

Ba điều này không nhất thiết phải bật cùng lúc.

### Khi danh mục chưa có tin

- Giữ taxonomy node nếu cần cho sản phẩm.
- Ẩn khỏi menu nếu chưa có giá trị điều hướng.
- Hiển thị thông báo rõ nếu người dùng truy cập.
- Gợi ý danh mục cha hoặc lựa chọn gần nhất.
- Không tạo trang indexable mỏng chỉ để lấp cây danh mục.
- Theo dõi khi nào nguồn cung đủ.

### Khi nguồn cung giảm

- Xem đây là biến động tạm thời hay xu hướng dài hạn.
- Kiểm tra nhu cầu tìm kiếm và số tin hợp lệ.
- Cập nhật mô tả hoặc đề xuất thay thế.
- Cân nhắc noindex hoặc hợp nhất nếu trang không còn giá trị.
- Redirect chỉ khi có trang thay thế phù hợp.

## 30. Đặt ngưỡng chất lượng và nguồn cung

Không có một con số tối thiểu đúng cho mọi danh mục. Ngưỡng cần dựa trên ngành, hành vi người dùng và độ ổn định nguồn cung.

### Các điều kiện có thể dùng

- Số listing hợp lệ.
- Tỷ lệ listing đạt required attributes.
- Tỷ lệ listing còn hoạt động.
- Mức độ đa dạng của nguồn cung.
- Tỷ lệ duplicate.
- Tỷ lệ tin bị báo cáo hoặc gỡ.
- Query demand.
- Khả năng tạo nội dung riêng.
- Khả năng cập nhật liên tục.

### Ví dụ rubric index readiness

| Điều kiện | Câu hỏi |
|---|---|
| Demand | Có nhu cầu tìm kiếm riêng không? |
| Supply | Có đủ tin hợp lệ để phục vụ nhu cầu không? |
| Quality | Listing có đáp ứng tiêu chí chất lượng không? |
| Uniqueness | Trang có khác biệt thực sự so với trang cha không? |
| Stability | Nguồn cung có ổn định ở mức phù hợp không? |
| Discoverability | Có internal links và đường truy cập hợp lý không? |
| Technical | URL, canonical, status và rendering có đúng không? |

Có thể dùng score nội bộ để ưu tiên review, nhưng quyết định index nên có rule rõ và có thể giải thích. Không dùng một ngưỡng số lượng tin cố định cho mọi ngành.

## 31. Internal linking cho taxonomy và facets

Liên kết nội bộ giúp người dùng điều hướng và giúp crawler khám phá các trang quan trọng.

### Các liên kết nên có

- Từ trang chủ đến danh mục chính.
- Từ danh mục cha đến danh mục con.
- Từ trang khu vực đến danh mục liên quan.
- Từ landing page facet đến danh mục cha.
- Từ listing đến danh mục và trang khu vực phù hợp.
- Breadcrumb từ listing về taxonomy.
- Liên kết đến danh mục liên quan nếu giúp người dùng.

### Kiểm soát liên kết facet

Không cần tạo link HTML crawlable đến mọi tổ hợp filter. Có thể:

- Chỉ liên kết đến landing page đã chọn.
- Dùng form hoặc control tương tác cho các filter tùy ý.
- Hạn chế link sort và tổ hợp rỗng.
- Đảm bảo link có URL đích rõ khi cần chia sẻ.
- Không dùng JavaScript khiến điều hướng không thể truy cập bằng bàn phím hoặc thiết bị hỗ trợ.

### Breadcrumb

Breadcrumb nên phản ánh taxonomy thật. Nếu một listing thuộc nhiều danh mục, chọn đường dẫn chính nhất quán và không tạo breadcrumb ngẫu nhiên theo lần người dùng lọc gần nhất.

## 32. Structured data và thông tin danh mục

Structured data phải phản ánh nội dung có thật trên trang. Không dùng schema để biến một danh mục lọc thành một loại nội dung khác.

### Nguyên tắc

- Chọn loại schema đúng với entity hoặc nội dung.
- Không gắn dữ liệu không hiển thị hoặc không chính xác.
- Không thêm rating/review giả.
- Không khai báo availability sai.
- Không dùng structured data để tạo landing page mỏng.
- Kiểm tra markup sau khi thay đổi template.

### Danh bạ

Có thể sử dụng loại dữ liệu phù hợp cho tổ chức hoặc doanh nghiệp khi nội dung và chính sách đáp ứng. Mỗi chi nhánh phải phản ánh đúng địa điểm và thông tin của chi nhánh đó.

### Marketplace

Trang product/offer cần phản ánh chính xác sản phẩm, seller, giá và tình trạng. Một trang danh mục nhiều sản phẩm không nên gắn Product markup như thể toàn bộ trang là một sản phẩm đơn lẻ.

Structured data không bảo đảm hiển thị rich result. Điều kiện kỹ thuật chỉ là một phần; Google quyết định cách trình bày kết quả.

## 33. Đa ngôn ngữ và đa thị trường

Taxonomy có thể dùng chung ID nhưng tên hiển thị, slug và nguồn cung có thể khác theo ngôn ngữ hoặc thị trường.

### Quy tắc

- Dùng category_id ổn định xuyên ngôn ngữ khi cùng khái niệm.
- Dịch tên danh mục theo cách người dùng địa phương tìm kiếm.
- Không dịch máy móc từ khóa hoặc tên ngành.
- Slug theo ngôn ngữ và quy tắc URL của locale.
- Dùng hreflang khi có các phiên bản tương đương thực sự.
- Không tạo phiên bản ngôn ngữ chỉ bằng thay tên nhưng không có nội dung hoặc nguồn cung phù hợp.
- Địa điểm phải theo cấu trúc hành chính của từng thị trường.

### Khác biệt thị trường

Một thuộc tính quan trọng ở thị trường này có thể không phổ biến ở thị trường khác. Ví dụ loại hợp đồng, đơn vị diện tích, cách ghi lương, loại hình nhà ở hoặc giờ hoạt động.

Cho phép cấu hình taxonomy và facets theo market thay vì ép một bộ thuộc tính giống nhau cho mọi quốc gia.

## 34. Tìm và xử lý cannibalization giữa các trang

Hai landing page có thể cùng nhắm một query cluster nhưng phục vụ cùng ý định, dẫn đến nội dung và tín hiệu bị phân tán.

### Dấu hiệu

- Nhiều URL luân phiên hiển thị cho cùng nhóm query.
- Các trang có nội dung và danh sách tin gần giống.
- Trang cha và trang facet cạnh tranh cho cùng truy vấn.
- Internal links phân tán anchor và độ ưu tiên.
- Trang con không có nguồn cung hoặc nội dung khác biệt.

### Cách xử lý

1. So sánh query, intent và tập listing.
2. Xác định trang nào có vai trò rõ nhất.
3. Hợp nhất nếu hai trang thực sự cùng mục đích.
4. Giữ riêng nếu ý định hoặc nguồn cung khác nhau.
5. Cập nhật internal links và breadcrumbs.
6. Dùng redirect hoặc canonical nếu nội dung tương đương.
7. Theo dõi Search Console sau khi Google xử lý thay đổi.

Không gộp trang chỉ vì chúng có một vài query giống nhau. Một truy vấn rộng có thể phù hợp với trang cha, trong khi truy vấn cụ thể phù hợp với trang con.

## 35. Ví dụ thực hành: thiết kế taxonomy cho danh mục căn hộ

### Bài toán

Một website có các tin căn hộ mua bán và cho thuê. Người dùng thường tìm theo khu vực, ngân sách, diện tích và số phòng ngủ.

### Cấu trúc đề xuất

~~~text
Bất động sản
├── Mua bán
│   └── Căn hộ
└── Cho thuê
    └── Căn hộ
~~~

Facets:

- Khu vực.
- Giá.
- Diện tích.
- Số phòng ngủ.
- Nội thất.
- Tình trạng pháp lý.

### Trang có thể xem xét index

- Căn hộ mua bán.
- Căn hộ cho thuê.
- Căn hộ cho thuê tại Hà Nội.
- Căn hộ mua bán tại TP.HCM.

Các landing page cụ thể hơn chỉ được tạo khi có demand, supply, nội dung và khả năng duy trì.

### Trang không tự động index

- Căn hộ Hà Nội, giá 8–9 triệu, 2 phòng ngủ, có ban công, sort theo giá tăng dần.
- Tổ hợp có 0 kết quả.
- Tổ hợp tạo ra từ tham số tự do hoặc giá trị hiếm.

### Kiểm tra chất lượng tin

Mỗi tin căn hộ cần ít nhất loại giao dịch, địa điểm, giá và trạng thái; các trường như diện tích, số phòng, ảnh và nội thất giúp người dùng so sánh. Tin thiếu trường bắt buộc không nên xuất hiện như một lựa chọn đầy đủ trong kết quả chính.

## 36. Ví dụ thực hành: danh bạ dịch vụ nha khoa

### Bài toán

Người dùng tìm nha khoa theo thành phố, khu vực, dịch vụ và giờ hoạt động.

### Taxonomy

~~~text
Danh bạ doanh nghiệp
└── Sức khỏe
    └── Nha khoa
~~~

Facets:

- Thành phố/quận.
- Dịch vụ.
- Giờ hoạt động.
- Có cấp cứu ngoài giờ.
- Ngôn ngữ hỗ trợ.
- Chi nhánh.

### Landing page tiềm năng

- Nha khoa tại Hà Nội.
- Nha khoa tại Quận 1.
- Nha khoa mở cửa cuối tuần.

Mỗi trang cần có doanh nghiệp phù hợp, dữ liệu địa điểm đáng tin cậy và giá trị giúp người dùng chọn cơ sở. Không tạo trang cho mọi tổ hợp dịch vụ, giờ mở cửa và khu vực nếu chỉ có một vài kết quả hoặc dữ liệu không được xác minh.

### Quality gates

- Tên cơ sở chính xác.
- Địa chỉ hoặc khu vực phục vụ rõ.
- Dịch vụ thực sự cung cấp.
- Thông tin liên hệ hoạt động.
- Giờ mở cửa có nguồn cập nhật.
- Hồ sơ trùng chi nhánh được kiểm tra.
- Thông tin chứng nhận không bị phóng đại.

## 37. Ví dụ thực hành: danh mục việc làm

### Taxonomy

~~~text
Việc làm
├── Công nghệ thông tin
│   ├── Phát triển phần mềm
│   ├── Kiểm thử
│   └── Dữ liệu
└── Kinh doanh
    ├── Bán hàng
    └── Marketing
~~~

Facets:

- Địa điểm.
- Remote/hybrid/on-site.
- Mức lương.
- Cấp bậc.
- Kinh nghiệm.
- Loại hợp đồng.
- Kỹ năng.

### Quality gates

Tin phải có chức danh, nhà tuyển dụng, địa điểm hoặc hình thức làm việc, mô tả trách nhiệm, yêu cầu và cách ứng tuyển. Lương nên có đơn vị và chu kỳ rõ. Tin đã tuyển đủ phải được cập nhật theo quy trình vòng đời.

### Indexation

Trang ngành nghề có thể index nếu có nguồn cung và nội dung riêng. Trang kết hợp ngành, địa điểm và mức lương chỉ nên được chọn khi có nhu cầu và đủ listing chất lượng.

## 38. Quy trình vận hành từ nghiên cứu đến triển khai

### Giai đoạn 1: Nghiên cứu

- Thu thập query và search intent.
- Phân tích search nội bộ.
- Kiểm tra nguồn cung.
- Phỏng vấn người dùng.
- Nghiên cứu SERP và đối thủ.
- Xác định taxonomy candidate.

### Giai đoạn 2: Thiết kế

- Xây category tree.
- Xác định ranh giới category/facet.
- Định nghĩa thuộc tính và kiểu dữ liệu.
- Chọn facet hiển thị.
- Thiết kế URL.
- Định nghĩa indexation policy.
- Xây quality gates theo category.

### Giai đoạn 3: Triển khai

- Tạo ID và mapping taxonomy.
- Cấu hình facet.
- Triển khai URL routing.
- Tạo landing page được duyệt.
- Cập nhật internal links và breadcrumbs.
- Cấu hình sitemap, canonical và robots.
- Triển khai validation và moderation.

### Giai đoạn 4: Kiểm thử

- Test filter combinations.
- Test URL normalization.
- Test empty result.
- Test pagination và sort.
- Test mobile/accessibility.
- Test canonical và robots.
- Test required attributes.
- Test duplicate and spam cases.
- Test structured data.

### Giai đoạn 5: Giám sát

- Theo dõi search demand.
- Theo dõi số lượng listing hợp lệ.
- Theo dõi URL crawl và index.
- Theo dõi kết quả rỗng.
- Theo dõi conversion.
- Theo dõi duplicate và báo cáo tin sai.
- Điều chỉnh taxonomy theo dữ liệu.

## 39. KPI cho danh mục, bộ lọc và chất lượng tin

Không đo thành công chỉ bằng số danh mục hoặc số URL được index.

| Nhóm | KPI | Ý nghĩa |
|---|---|---|
| Taxonomy | Category coverage | Tỷ lệ query/nhu cầu quan trọng có trang phù hợp |
| Taxonomy | Misclassification rate | Tỷ lệ tin được xếp sai danh mục |
| Facets | Filter usage rate | Tỷ lệ phiên sử dụng bộ lọc |
| Facets | Zero-result rate | Tỷ lệ truy vấn lọc không có kết quả |
| Facets | Filter-to-action rate | Tỷ lệ phiên lọc dẫn đến liên hệ, ứng tuyển hoặc giao dịch |
| URL | Crawlable URL growth | Tốc độ tăng URL crawler có thể khám phá |
| URL | Duplicate URL rate | Tỷ lệ URL trùng hoặc gần trùng |
| Indexing | Indexable landing page coverage | Tỷ lệ landing page đủ điều kiện được index |
| Quality | Required-field completeness | Tỷ lệ tin đủ trường bắt buộc |
| Quality | Verified data rate | Tỷ lệ thuộc tính được xác minh |
| Quality | Duplicate listing rate | Tỷ lệ tin trùng đã xác nhận |
| Quality | Report/removal rate | Tỷ lệ tin bị báo cáo hoặc gỡ |
| Business | Contact/apply/conversion rate | Kết quả kinh doanh từ listing |
| Trust | Complaint resolution time | Thời gian xử lý báo cáo sai |

### Cách tính một số KPI

~~~text
Zero-result rate
= Filter sessions with zero results
  / Total filter sessions
  × 100%

Required-field completeness
= Published listings passing all required fields
  / Total published listings
  × 100%

Misclassification rate
= Audited listings assigned to the wrong category
  / Total audited listings
  × 100%
~~~

Ví dụ có 1.000 phiên sử dụng bộ lọc, trong đó 120 phiên không có kết quả:

~~~text
Zero-result rate = 120 / 1,000 × 100% = 12%
~~~

12% là kết quả của ví dụ, không phải ngưỡng chuẩn cho mọi website.

## 40. Những sai lầm thường gặp

- **Dùng cấu trúc database làm taxonomy:** người dùng không hiểu cách phân loại.
- **Biến mọi thuộc tính thành danh mục:** cây quá sâu và chồng lấn.
- **Biến mọi tổ hợp filter thành landing page:** sinh hàng loạt URL gần giống.
- **Tạo landing page khi không có nguồn cung:** trang rỗng hoặc ít giá trị.
- **Index mọi trang có kết quả:** số lượng kết quả không bảo đảm chất lượng.
- **Dùng tên filter khó hiểu:** người dùng không biết điều kiện đang áp dụng.
- **Không chuẩn hóa URL:** một tổ hợp tạo nhiều URL khác nhau.
- **Canonical mọi filter về category cha:** có thể gộp những trang không tương đương.
- **Chặn robots trước khi cần đọc noindex:** Google không thấy chỉ thị.
- **Canonical mọi trang pagination về trang đầu:** bỏ qua nội dung khác nhau.
- **Không kiểm soát sort URL:** crawler khám phá nhiều thứ tự không cần thiết.
- **Chỉ dùng title similarity để phát hiện tin trùng:** dễ phân loại sai.
- **Áp một quality score cho mọi ngành:** bỏ qua yêu cầu đặc thù.
- **Cho điểm cao bù vi phạm hard gate:** tin sai vẫn được xuất bản.
- **Đếm số trường thay vì độ chính xác:** nhiều dữ liệu nhưng không đáng tin.
- **Dùng nội dung SEO mẫu lặp lại:** trang không có giá trị riêng.
- **Không cập nhật tin hết hạn:** người dùng gặp offer không còn khả dụng.
- **Không quản trị taxonomy:** danh mục cũ và synonym tích lũy không kiểm soát.
- **Chỉ đo traffic:** bỏ qua zero-result, misclassification và conversion.
- **Không có owner:** thay đổi taxonomy gây lỗi URL và dữ liệu.

## 41. Checklist nghiệm thu

### Taxonomy

- Danh mục phản ánh nhu cầu người dùng.
- Có quan hệ cha/con rõ ràng.
- Không chồng lấn không cần thiết.
- Có ID ổn định.
- Có synonym và quy tắc đặt tên.
- Có owner và quy trình thay đổi.
- Có mapping khi hợp nhất hoặc đổi slug.

### Facets

- Mỗi facet có định nghĩa và kiểu dữ liệu.
- Nhãn và đơn vị rõ ràng.
- Dữ liệu có thể duy trì chính xác.
- Logic AND/OR được xác định.
- Có cách xóa điều kiện.
- Có trạng thái empty result.
- Sort được tách khỏi filter.
- Không sinh liên kết đến mọi tổ hợp.

### URL và indexation

- URL chuẩn hóa.
- Tracking và session parameters được kiểm soát.
- Landing page indexable có demand và supply.
- Filter combination không có giá trị không tự index.
- Canonical phù hợp với nội dung.
- Noindex có thể được crawler đọc.
- Robots policy không mâu thuẫn.
- Sitemap chỉ chứa URL phù hợp.
- Pagination và sorting hoạt động đúng.
- Internal links phản ánh taxonomy.

### Chất lượng tin

- Required attributes theo category.
- Accuracy và availability được kiểm tra.
- Mô tả đủ cụ thể.
- Ảnh phù hợp và có quyền sử dụng.
- Giá và đơn vị rõ.
- Địa điểm được chuẩn hóa.
- Tin trùng và spam được xử lý.
- Hard gates có quy trình kiểm duyệt.
- Có lịch sử cập nhật và owner.

### Đo lường

- Có baseline.
- Có KPI cho taxonomy, facets, URL và quality.
- Theo dõi zero-result.
- Theo dõi misclassification.
- Theo dõi duplicate và complaint.
- Theo dõi organic performance và conversion.
- Có lịch review và người chịu trách nhiệm.

## 42. Quy trình quyết định tổng thể

~~~mermaid
flowchart TD
    A["Nghiên cứu nhu cầu và nguồn cung"] --> B["Xây taxonomy theo loại đối tượng"]
    B --> C["Định nghĩa thuộc tính và facets"]
    C --> D["Thiết kế URL và logic lọc"]
    D --> E{"Tổ hợp có demand và supply riêng?"}
    E -->|Không| F["Giữ là filter trải nghiệm, không tạo landing page SEO"]
    E -->|Có| G["Đánh giá chất lượng và tính ổn định"]
    G --> H{"Trang đủ giá trị và khác biệt?"}
    H -->|Không| F
    H -->|Có| I["Tạo landing page có quản trị"]
    F --> J["Áp dụng crawl/index policy"]
    I --> J
    J --> K["Kiểm tra canonical, robots, sitemap và internal links"]
    K --> L["Kiểm tra listing quality gates"]
    L --> M{"Tin đạt yêu cầu?"}
    M -->|Không| N["Bổ sung, xác minh hoặc từ chối"]
    M -->|Có| O["Xuất bản và phân phối"]
    N --> L
    O --> P["Đo demand, zero-result, index và conversion"]
    P --> Q["Review taxonomy, facets và quality rules"]
    Q --> B
~~~

## 43. Nguồn tham khảo chính thức

- Google Search Central – [Managing crawling of faceted navigation URLs](https://developers.google.com/search/docs/crawling-indexing/crawling-managing-faceted-navigation): kiểm soát URL do bộ lọc tạo ra, URL patterns và crawl vào tổ hợp không cần thiết.
- Google Search Central – [Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): canonical, redirect và tín hiệu chọn URL đại diện.
- Google Search Central – [Block Search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing): cách dùng noindex và điều kiện crawler cần truy cập.
- Google Search Central – [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): lựa chọn URL đưa vào sitemap.
- Google Search Central – [Creating helpful, reliable, people-first content](https://developers.google.com/search/docs/fundamentals/creating-helpful-content): xây dựng nội dung hữu ích, đáng tin cậy và hướng đến người dùng.
- Google Search Central – [Structured data policies](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): yêu cầu nội dung và dữ liệu có cấu trúc phù hợp.

## Kết luận

Danh mục cần phản ánh loại đối tượng và cách người dùng tổ chức nhu cầu. Facet cần giúp thu hẹp kết quả bằng dữ liệu chính xác, nhưng không phải mọi tổ hợp đều cần trở thành một trang SEO. Chỉ những landing page có nhu cầu riêng, nguồn cung phù hợp, nội dung khác biệt và khả năng duy trì mới nên được chọn để index.

Tiêu chí chất lượng phải được thiết kế theo từng loại tin, kết hợp trường bắt buộc, độ chính xác, mức độ liên quan, tính độc đáo, độ mới, độ tin cậy và tuân thủ chính sách. Điểm chất lượng hỗ trợ ưu tiên kiểm duyệt nhưng không được thay thế các điều kiện bắt buộc.

Cuối cùng, taxonomy, facets, URL, canonical, robots, sitemap, internal links và quy trình xuất bản phải được quản trị như một hệ thống thống nhất. Theo dõi nhu cầu, nguồn cung, tỷ lệ kết quả rỗng, chất lượng tin và chuyển đổi để điều chỉnh cấu trúc theo dữ liệu thực tế thay vì mở rộng danh mục hoặc URL theo cảm tính.
