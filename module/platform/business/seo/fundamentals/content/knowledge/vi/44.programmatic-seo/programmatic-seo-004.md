# Đặt điều kiện xuất bản và lập chỉ mục cho tổ hợp thiếu dữ liệu hoặc gần trùng

Programmatic SEO tạo nhiều trang từ dữ liệu có cấu trúc và template. Một website có thể tạo trang theo tổ hợp thành phố × dịch vụ, sản phẩm × thuộc tính, địa điểm × tiện ích hoặc câu hỏi × chủ đề. Cách tiếp cận này giúp mở rộng độ bao phủ tìm kiếm khi mỗi tổ hợp phản ánh nhu cầu có thật và cung cấp thông tin hữu ích.

Rủi ro xuất hiện khi hệ thống tạo trang chỉ vì tổ hợp tồn tại trong dữ liệu. Một thành phố có thể chưa có nhà cung cấp dịch vụ; một sản phẩm có thể thiếu thông số quan trọng; nhiều tổ hợp có nội dung gần như giống hệt nhau; một trang có thể chỉ thay tên địa điểm nhưng không có thông tin riêng. Nếu tất cả đều được xuất bản và cho phép index, website dễ tạo ra nhiều URL mỏng, lặp lại, sai dữ liệu hoặc không đáp ứng nhu cầu tìm kiếm.

Vì vậy, cần đặt điều kiện rõ ràng trước khi tạo trang và trước khi cho phép trang được lập chỉ mục. Hai quyết định này có liên quan nhưng không giống nhau. Một trang có thể cần tồn tại để hỗ trợ bộ lọc hoặc trải nghiệm trên website, nhưng chưa đủ giá trị để trở thành landing page tìm kiếm độc lập. Ngược lại, một tổ hợp có tiềm năng tìm kiếm nhưng dữ liệu chưa đủ hoặc chưa được xác minh thì chưa nên xuất bản.

Bài học này hướng dẫn thiết kế cổng xuất bản và cổng index, xác định trường dữ liệu bắt buộc và tùy chọn, đo mức độ đầy đủ và mới của dữ liệu, đánh giá giá trị độc lập của từng tổ hợp, phát hiện near-duplicates, chọn cách xử lý trang thiếu dữ liệu hoặc gần trùng, kiểm soát canonical/noindex/sitemap/internal links và vận hành quy trình QA liên tục.

Sau bài học, bạn có thể:

- Phân biệt điều kiện tạo/xuất bản trang với điều kiện cho phép index.
- Xác định dữ liệu bắt buộc, tùy chọn và điều kiện loại trừ.
- Đánh giá độ đầy đủ, chính xác, mới và nguồn gốc dữ liệu.
- Xác định tổ hợp có nhu cầu tìm kiếm và giá trị riêng.
- Phát hiện trang trùng lặp và gần trùng ở cấp URL, nội dung và search intent.
- Chọn giữa publish, hold, enrich, merge, canonicalize, noindex hoặc retire.
- Thiết kế trạng thái vòng đời cho từng tổ hợp dữ liệu.
- Kiểm soát URL, canonical, robots, sitemap và internal links.
- Xây dựng QA tự động và kiểm tra thủ công theo mẫu.
- Theo dõi chất lượng index, crawl và hiệu suất sau khi xuất bản.
- Thiết lập ngưỡng vận hành có thể giải thích và điều chỉnh theo dữ liệu thực tế.

## 1. Vì sao cần điều kiện xuất bản và index?

Một chương trình tạo trang có thể sinh ra hàng nghìn hoặc hàng triệu tổ hợp. Số lượng URL lớn không đồng nghĩa website có thêm lượng nội dung hữu ích tương ứng.

### Rủi ro khi xuất bản mọi tổ hợp

- Tổ hợp không có dữ liệu thực tế.
- Trang chỉ chứa tên entity và một vài câu mẫu.
- Nhiều trang cùng trả lời một search intent.
- Thông tin quan trọng bị thiếu hoặc lỗi thời.
- Trang hiển thị giá, địa điểm hoặc dịch vụ không còn tồn tại.
- URL được tạo nhưng không có internal links hợp lý.
- Sitemap chứa nhiều URL ít giá trị.
- Crawler phải truy cập nhiều trang không cần thiết.
- Người dùng gặp trang trống, thông tin chung chung hoặc kết quả không khả dụng.

### Hai quyết định riêng biệt

**Publish gate** trả lời: trang có đủ điều kiện được tạo và cung cấp cho người dùng trên website không?

**Index gate** trả lời: trang có đủ giá trị độc lập, ổn định và phù hợp để được đề xuất lập chỉ mục không?

Vượt qua index gate chỉ có nghĩa URL đủ điều kiện được đề xuất cho công cụ tìm kiếm; không bảo đảm công cụ sẽ crawl hoặc lập chỉ mục trang.

Ví dụ, trang kết quả bộ lọc có thể cần hiển thị cho người dùng sau khi chọn nhiều thuộc tính. Nhưng nếu tổ hợp đó không có nhu cầu tìm kiếm, không có nội dung riêng và chỉ khác một tham số, không nhất thiết phải tạo landing page indexable.

### Không dùng index để sửa lỗi dữ liệu

Noindex không làm dữ liệu sai trở thành đúng, không sửa trang trống và không thay thế việc ngăn tạo URL rác. Cần xử lý nguyên nhân ở tầng dữ liệu và logic tạo trang.

### Nguyên tắc cốt lõi

- Chỉ tạo trang khi có mục đích người dùng rõ ràng.
- Chỉ cho phép index khi trang có giá trị tìm kiếm độc lập.
- Không tạo nội dung hoặc dữ liệu không có bằng chứng.
- Không dùng số lượng URL làm KPI chất lượng.
- Mỗi quyết định phải có lý do và có thể kiểm tra lại.

## 2. Mô hình tổ hợp dữ liệu trong Programmatic SEO

Một trang programmatic thường được tạo từ một hoặc nhiều thực thể, thuộc tính và template.

### Ví dụ mô hình

| Loại trang | Tổ hợp | Ví dụ dữ liệu |
|---|---|---|
| Local service | Thành phố × dịch vụ | Thành phố A × sửa máy lạnh |
| Ecommerce | Sản phẩm × thuộc tính | Laptop X × RAM 16 GB |
| Travel | Điểm đến × tiện ích | Khách sạn Y × có hồ bơi |
| Directory | Nhà cung cấp × khu vực | Nhà cung cấp Z × quận B |
| Comparison | Sản phẩm A × sản phẩm B | Điện thoại A so với B |
| Knowledge | Chủ đề × câu hỏi | Chủ đề C × cách sử dụng |

### Đơn vị đánh giá

Đơn vị không nhất thiết là một dòng trong database. Một trang có thể đại diện cho:
- Một entity.
- Một tổ hợp nhiều entity.
- Một nhóm entity.
- Một tập kết quả có bộ lọc.
- Một chủ đề hoặc intent.

Trước khi tạo trang, xác định rõ tổ hợp nào được coi là một landing page độc lập và tổ hợp nào chỉ là trạng thái lọc trong giao diện.

### Tránh sinh URL từ mọi phép kết hợp

Nếu có 500 thành phố, 40 dịch vụ và 12 loại thuộc tính, phép nhân tạo ra rất nhiều tổ hợp. Phần lớn có thể không có dữ liệu, nhu cầu hoặc giá trị độc lập.

Tạo một tổ hợp trong database không đồng nghĩa phải tạo URL công khai. Cần có eligibility rules để lọc tổ hợp trước khi xuất bản.

## 3. Tách cổng dữ liệu, cổng xuất bản và cổng index

Một hệ thống tốt nên có nhiều lớp kiểm tra liên tiếp.

### Cổng 1: Data eligibility

Kiểm tra:
- Entity tồn tại và được xác minh.
- Trường bắt buộc đầy đủ.
- Dữ liệu có nguồn.
- Dữ liệu không mâu thuẫn.
- Dữ liệu còn mới.
- Quan hệ giữa các entity hợp lệ.

### Cổng 2: Publish eligibility

Kiểm tra:
- Có mục đích người dùng cụ thể.
- Template có thể tạo nội dung hữu ích.
- Trang không bị lỗi hoặc trống.
- Thông tin đủ để hoàn thành tác vụ chính.
- URL ổn định.
- Trang có trạng thái vận hành phù hợp.

### Cổng 3: Index eligibility

Kiểm tra:
- Search intent có nhu cầu đủ rõ.
- Trang có giá trị độc lập.
- Nội dung khác biệt có ý nghĩa với các trang cùng cluster.
- Không phải bản sao hoặc near-duplicate không cần thiết.
- Canonical và robots đúng.
- Có đường dẫn nội bộ hợp lý.
- Có khả năng duy trì dữ liệu và cập nhật.

### Vì sao cần tách?

Một trang có thể vượt qua data gate nhưng không vượt publish gate nếu không có ích cho người dùng. Một trang có thể vượt publish gate nhưng chưa vượt index gate nếu chỉ phục vụ một bộ lọc hoặc thao tác trong website.

### Không dùng một điểm tổng duy nhất thay cho điều kiện bắt buộc

Một trang có thể đạt điểm tổng cao nhờ nhiều trường tùy chọn nhưng vẫn thiếu trường bắt buộc như địa chỉ, giá, tình trạng hoạt động hoặc thông số chính. Những điều kiện bắt buộc phải là hard gates; điểm chất lượng chỉ hỗ trợ đánh giá phần còn lại.

## 4. Phân loại trường dữ liệu bắt buộc và tùy chọn

Không phải trường nào cũng quan trọng như nhau. Cần xác định trường nào thiết yếu cho tính đúng đắn, trường nào giúp tăng giá trị và trường nào chỉ mang tính bổ sung.

### Trường bắt buộc

Trường bắt buộc là dữ liệu thiếu sẽ khiến trang sai, không thể thực hiện mục đích hoặc gây hiểu nhầm.

Ví dụ với trang dịch vụ địa phương:
- Entity địa điểm hợp lệ.
- Dịch vụ thực sự được cung cấp tại địa điểm đó.
- Tên và định danh entity.
- Trạng thái hoạt động hoặc khả năng cung cấp.
- Khu vực phục vụ chính xác.
- Trang đích hoặc thông tin liên hệ phù hợp nếu mục tiêu yêu cầu.

Ví dụ với trang sản phẩm:
- Product ID.
- Tên sản phẩm.
- Tình trạng sản phẩm.
- Thuộc tính chính dùng để phân biệt.
- Thông tin giá nếu trang đưa ra tuyên bố giá.
- URL sản phẩm hợp lệ.

### Trường tùy chọn

Trường tùy chọn có thể làm trang hữu ích hơn nhưng không phải lúc nào cũng cần:
- Ảnh bổ sung.
- Mô tả phụ.
- Thông số nâng cao.
- Review.
- FAQ.
- Bản đồ.
- Giờ hoạt động chi tiết.
- Tài liệu tải xuống.

Trường tùy chọn chỉ nên xuất hiện khi có dữ liệu xác thực. Không thay thế dữ liệu thiếu bằng nội dung bịa hoặc placeholder trông như thông tin thật.

### Trường điều kiện

Một số trường chỉ bắt buộc khi điều kiện nhất định đúng.

Ví dụ:
- Nếu trang hiển thị giá, phải có giá và currency hợp lệ.
- Nếu trang mô tả tình trạng còn hàng, phải có inventory status cập nhật.
- Nếu trang đại diện một địa điểm, phải có địa chỉ hoặc vùng phục vụ đã xác minh.
- Nếu trang so sánh hai sản phẩm, cả hai sản phẩm phải còn hợp lệ và có thuộc tính so sánh tương thích.

### Data contract

Ghi rõ cho từng trường:
- Tên trường.
- Kiểu dữ liệu.
- Required/optional/conditional.
- Nguồn dữ liệu.
- Quy tắc xác thực.
- Độ mới tối đa.
- Giá trị hợp lệ.
- Cách xử lý khi thiếu.
- Owner chịu trách nhiệm.

## 5. Đánh giá độ đầy đủ dữ liệu

Data completeness đo mức độ các trường cần thiết đã có giá trị hợp lệ.

### Completeness ở cấp trang

Có thể tính tỷ lệ trường bắt buộc hợp lệ:

\[
Completeness = \frac{\text{Số trường bắt buộc hợp lệ}}{\text{Tổng số trường bắt buộc}} \times 100\%
\]

Tuy nhiên, không nên chỉ dùng tỷ lệ này. Nếu một trong các trường critical bị thiếu, trang có thể không đủ điều kiện dù các trường khác đều có dữ liệu.

### Hard gate và soft score

- Hard gate: thiếu một trường thiết yếu thì chặn xuất bản hoặc index.
- Soft score: đo mức phong phú của các trường bổ sung.

Ví dụ:
- Product ID hợp lệ: hard gate.
- Tên sản phẩm: hard gate.
- Thuộc tính chính: hard gate.
- Ảnh chất lượng cao: soft score hoặc điều kiện tùy loại trang.
- Review: tùy chọn, không được tự tạo.

### Kiểm tra null và dữ liệu giả

Phân biệt:
- Null: không có dữ liệu.
- Empty string: chuỗi rỗng.
- Unknown: chưa biết.
- Not applicable: không áp dụng.
- Zero: giá trị số bằng 0.
- False: giá trị Boolean false.

Không coi 0, false hoặc "unknown" là dữ liệu hợp lệ cho mọi trường. Ví dụ, giá bằng 0 có thể là giá trị thật trong một số trường hợp nhưng cũng có thể là lỗi ETL; cần xác định ngữ nghĩa của trường.

### Ví dụ

Một trang so sánh hai sản phẩm cần:
- Hai Product ID hợp lệ.
- Tên của cả hai sản phẩm.
- Thuộc tính có thể so sánh.
- Nguồn và thời điểm cập nhật dữ liệu.

Nếu sản phẩm thứ hai bị xóa khỏi catalog, không tạo trang so sánh với tên rỗng hoặc nội dung mẫu. Chặn tổ hợp và ghi lý do.

## 6. Kiểm tra độ chính xác, nguồn gốc và tính nhất quán

Có dữ liệu không có nghĩa dữ liệu đúng.

### Data accuracy

Kiểm tra:
- Giá có đúng currency?
- Địa chỉ có thuộc entity?
- Dịch vụ có thực sự được cung cấp?
- Tồn kho có còn cập nhật?
- Thuộc tính sản phẩm có đúng phiên bản?
- Số liệu thống kê có nguồn và kỳ đo?
- Quan hệ giữa các entity có hợp lệ?

### Data provenance

Mỗi dữ liệu quan trọng cần biết:
- Nguồn nào cung cấp?
- Thời điểm thu thập?
- Cách xác minh?
- Có được phép sử dụng?
- Ai chịu trách nhiệm?
- Khi nguồn thay đổi thì hệ thống cập nhật thế nào?

### Consistency

Kiểm tra dữ liệu giữa:
- Database chính.
- Search index nội bộ.
- CMS fields.
- API.
- Rendered page.
- Structured data.
- Sitemap.
- Analytics metadata.

Nếu giá trên trang khác giá trong schema hoặc product feed, cần xác định nguồn nào là chuẩn và sửa pipeline.

### Không tự điền dữ liệu để vượt gate

Không dùng:
- Giá trung bình như giá bán thực.
- Địa chỉ thành phố như địa chỉ cửa hàng.
- Review tổng hợp không có nguồn.
- Giờ mở cửa mặc định cho mọi địa điểm.
- Thông số phổ biến thay cho thông số sản phẩm cụ thể.
- Tên nhà cung cấp giả để lấp chỗ trống.

Nếu dữ liệu không có, biểu thị thiếu một cách trung thực hoặc không xuất bản trường/trang phụ thuộc dữ liệu đó.

## 7. Đánh giá độ mới và thời hạn dữ liệu

Dữ liệu cũ có thể khiến trang sai dù từng đúng tại thời điểm tạo.

### Freshness

Đánh giá:
- updated_at.
- Thời điểm nguồn xác nhận.
- Chu kỳ cập nhật.
- Thời hạn hiệu lực.
- Trạng thái hiện tại.
- Ngày hết hạn hoặc ngừng cung cấp.

### Ví dụ theo loại dữ liệu

| Dữ liệu | Rủi ro khi cũ | Cách xử lý |
|---|---|---|
| Giá sản phẩm | Hiển thị giá sai | Cập nhật theo nguồn và chu kỳ phù hợp |
| Tồn kho | Gây thất vọng hoặc mất đơn | Kiểm tra trạng thái gần thời gian thực nếu cần |
| Giờ hoạt động | Người dùng đến sai giờ | Xác minh lịch và ngày đặc biệt |
| Dịch vụ địa phương | Trang quảng bá dịch vụ không còn | Xác minh provider/service coverage |
| Thống kê thị trường | Dẫn tới kết luận sai | Ghi kỳ dữ liệu và nguồn |
| Thông tin pháp lý | Có thể gây rủi ro | Dùng nguồn có thẩm quyền và ngày hiệu lực |

### Freshness gate

Đặt thời hạn khác nhau theo tính chất dữ liệu. Không dùng cùng một TTL cho giá tồn kho và mô tả địa lý evergreen.

Nếu dữ liệu vượt TTL:
- Tạm ngừng index nếu thông tin cũ có thể gây hại.
- Cập nhật lại từ nguồn.
- Ẩn trường hết hạn nếu không còn cần thiết.
- Chuyển trang sang review.
- Ngừng xuất bản nếu không thể xác minh.

Không tự động đổi ngày cập nhật để làm trang trông mới hơn.

## 8. Đánh giá giá trị độc lập của tổ hợp

Một tổ hợp dữ liệu nên trở thành landing page riêng khi nó đáp ứng nhu cầu khác biệt và cung cấp thông tin hữu ích riêng.

### Câu hỏi cần trả lời

- Có nhóm người dùng tìm kiếm tổ hợp này không?
- Intent có khác trang cha hoặc tổ hợp gần nhất?
- Trang có câu trả lời hoặc chức năng riêng?
- Có dữ liệu riêng để hỗ trợ nội dung?
- Người dùng có thể hoàn thành tác vụ ngay trên trang?
- Có lý do để lưu hoặc chia sẻ URL này?
- Trang có đủ thông tin để đứng độc lập?
- Nội dung có thể duy trì cập nhật?

### Tín hiệu về nhu cầu

- Query demand.
- Search Console impressions.
- Search trends.
- Internal site search.
- Search logs.
- Customer support questions.
- Conversion paths.
- Market research.
- Dữ liệu nhu cầu từ sản phẩm/dịch vụ.

Không bắt buộc mọi trang phải có volume tìm kiếm lớn. Một trang có thể phục vụ truy vấn dài và nhu cầu chuyển đổi cao. Tuy nhiên, cần có bằng chứng hợp lý về nhu cầu hoặc giá trị người dùng, không tạo trang chỉ vì có thể ghép dữ liệu.

### Tín hiệu về giá trị

- Có thông tin cụ thể cho tổ hợp.
- Có dữ liệu so sánh hoặc availability.
- Có hướng dẫn hoặc bước tiếp theo.
- Có công cụ lọc/tính toán hữu ích.
- Có nội dung chuyên biệt.
- Có khả năng giúp người dùng ra quyết định.

### Trang cha có thể tốt hơn trang con

Nếu nhiều tổ hợp chỉ khác một thuộc tính nhỏ và không có giá trị độc lập, trang category hoặc landing page tổng hợp có thể phục vụ tốt hơn. Không cần tạo một URL cho mọi tổ hợp.

## 9. Phát hiện trang trùng lặp và gần trùng

Duplicate page có nội dung giống hệt hoặc gần như giống hệt. Near-duplicate có khác biệt nhỏ nhưng không đủ tạo giá trị riêng hoặc đáp ứng intent khác.

### Các cấp độ trùng lặp

**Exact duplicate**
- Nội dung và dữ liệu chính giống nhau.
- URL khác nhau do tracking parameters, casing hoặc biến thể không cần thiết.

**Template duplicate**
- Các trang dùng cùng template và chỉ thay tên entity.
- Phần nội dung độc nhất quá ít.

**Semantic near-duplicate**
- Câu chữ khác nhau nhưng câu trả lời và ý nghĩa gần như giống.
- Các trang nhắm cùng intent và cùng tập query.

**Data duplicate**
- Nhiều bản ghi đại diện cho cùng entity.
- Alias hoặc spelling khác nhưng cùng đối tượng.
- Quan hệ entity bị lặp.

**Intent overlap**
- Hai trang riêng biệt nhưng cùng trả lời một nhu cầu tìm kiếm.
- Nội dung và mục tiêu không đủ phân biệt.

### Không đánh đồng template giống nhau với duplicate

Nhiều trang có chung cấu trúc là bình thường. Vấn đề nằm ở dữ liệu, thông tin và tác vụ riêng có đủ khác biệt hay không.

Ví dụ, hai trang thành phố có cùng bố cục nhưng có provider, phạm vi dịch vụ, giá, availability và thông tin địa phương khác nhau có thể có giá trị độc lập. Ngược lại, 100 trang chỉ thay tên thành phố nhưng không có dữ liệu địa phương có thể gần như trùng nhau.

## 10. Phương pháp phát hiện near-duplicates

Nên kết hợp kiểm tra quy tắc, dữ liệu có cấu trúc và nội dung hiển thị. Không phụ thuộc một điểm similarity duy nhất.

### So sánh trường dữ liệu

So sánh:
- Entity ID.
- Attribute values.
- Provider/product IDs.
- Location/service relationships.
- Main content fields.
- Unique facts.
- Availability.
- Query intent.
- Destination/action.

Nếu hai trang khác URL nhưng cùng entity và cùng tập thuộc tính, có thể là duplicate do URL generation.

### Exact hash

Có thể chuẩn hóa nội dung rồi tạo hash để phát hiện bản sao chính xác:
- Loại bỏ phần navigation/footer dùng chung.
- Chuẩn hóa whitespace.
- Chuẩn hóa chữ hoa/thường nếu phù hợp.
- Giữ lại các trường có ý nghĩa.
- Hash phần nội dung chính.

Hash khác nhau không chứng minh hai trang hữu ích khác nhau; chỉ cho biết chuỗi đã chuẩn hóa không hoàn toàn giống nhau.

### Similarity detection

Có thể dùng:
- N-gram overlap.
- Jaccard similarity.
- MinHash/SimHash.
- Embedding similarity.
- So sánh tập query.
- So sánh cấu trúc dữ liệu.

Các phương pháp này tạo tín hiệu để review, không tự động quyết định canonical hoặc noindex. Hai trang có similarity cao nhưng phục vụ nhu cầu khác nhau vẫn có thể cần tồn tại.

### Ví dụ similarity score

Giả sử hệ thống dùng điểm tương đồng từ 0 đến 1:
- 0,95–1,00: rất giống, cần kiểm tra duplicate.
- 0,80–0,95: có khả năng near-duplicate.
- Dưới 0,80: có khác biệt hơn nhưng vẫn cần xem intent và dữ liệu.

Các khoảng trên chỉ là ví dụ minh họa. Ngưỡng thực tế cần được hiệu chỉnh trên tập trang đã gán nhãn thủ công. Không áp dụng một ngưỡng chung cho mọi ngành, ngôn ngữ hoặc template.

### Review theo cluster

Nhóm các trang gần nhau thành cluster:
- Cùng entity.
- Cùng intent.
- Cùng query set.
- Cùng dữ liệu chính.
- Cùng destination/action.

Review cluster giúp thấy nhiều URL cùng cạnh tranh một nhu cầu thay vì xem từng trang độc lập.

## 11. Thiết kế eligibility matrix

Eligibility matrix biến tiêu chí thành quy tắc có thể thực thi và kiểm toán.

### Ví dụ matrix

| Điều kiện | Publish gate | Index gate | Cách kiểm tra |
|---|---|---|---|
| Entity ID hợp lệ | Bắt buộc | Bắt buộc | Referential integrity |
| Trường dữ liệu critical | Bắt buộc | Bắt buộc | Schema validation |
| Nguồn dữ liệu đáng tin | Bắt buộc | Bắt buộc | Provenance |
| Dữ liệu còn mới | Theo loại trang | Bắt buộc với dữ liệu nhạy thời gian | TTL/freshness |
| Có nhu cầu hoặc tác vụ | Bắt buộc | Bằng chứng nhu cầu/giá trị riêng | Demand research |
| Nội dung hữu ích | Bắt buộc | Bắt buộc | QA nội dung |
| Khác biệt có ý nghĩa | Có thể cần | Bắt buộc | Duplicate/intent review |
| URL ổn định | Bắt buộc | Bắt buộc | URL rules |
| Canonical đúng | Bắt buộc | Bắt buộc | Crawl/HTML |
| Internal links | Theo chức năng | Cần đường khám phá phù hợp | Crawl graph |
| Conversion/UX hoạt động | Theo chức năng | Guardrail | Functional test |

### Hard gates và soft signals

Hard gates:
- Dữ liệu critical hợp lệ.
- Không có lỗi nghiêm trọng.
- Entity và quan hệ đúng.
- Trang có nội dung chính.
- Không bị trùng chính xác ngoài chủ đích.

Soft signals:
- Mức demand.
- Số lượng dữ liệu bổ sung.
- Mức độ khác biệt.
- Mức độ hữu ích.
- Search performance lịch sử.
- Business value.

Soft signals giúp ưu tiên review; không nên dùng điểm tổng để cho phép trang vượt qua hard gate bị lỗi.

### Quy tắc minh bạch

Mỗi điều kiện cần có:
- Mô tả.
- Owner.
- Logic.
- Ngưỡng.
- Nguồn dữ liệu.
- Hành động khi fail.
- Ngày cập nhật quy tắc.

## 12. Quyết định khi thiếu dữ liệu

Không phải mọi trường thiếu đều khiến trang phải bị loại. Cần xem trường đó có thiết yếu với mục đích trang hay không.

### Trường hợp 1: Thiếu trường critical

Ví dụ:
- Không xác định được sản phẩm.
- Không có provider thực sự cung cấp dịch vụ.
- Không có địa điểm hợp lệ.
- Thiếu thuộc tính chính của trang so sánh.

Hành động:
- Chặn publish.
- Ghi data issue.
- Đưa vào hàng đợi bổ sung/xác minh.
- Không tạo nội dung giả để lấp trường.

### Trường hợp 2: Thiếu trường tùy chọn

Ví dụ:
- Không có ảnh phụ.
- Không có review.
- Không có FAQ riêng.

Hành động:
- Ẩn module tương ứng.
- Giữ trang nếu phần cốt lõi vẫn hữu ích.
- Không hiển thị placeholder gây hiểu nhầm.
- Không tạo schema cho dữ liệu không tồn tại.

### Trường hợp 3: Thiếu dữ liệu làm trang mất giá trị riêng

Ví dụ:
- Trang thành phố không có provider hoặc thông tin dịch vụ địa phương.
- Trang so sánh thiếu phần lớn thuộc tính cần so.
- Trang lọc chỉ khác trang cha ở một lựa chọn không tạo nội dung mới.

Hành động:
- Không index.
- Có thể không publish landing page riêng.
- Hướng người dùng tới trang tổng hợp phù hợp.
- Chờ dữ liệu đầy đủ hoặc demand rõ hơn.

### Trường hợp 4: Dữ liệu tạm thời chưa sẵn sàng

Hành động:
- Đặt trạng thái pending.
- Retry đồng bộ theo lịch.
- Ghi thời điểm và lỗi nguồn.
- Chỉ publish khi đạt điều kiện.
- Tránh tạo URL công khai cho mỗi lần retry.

## 13. Quyết định khi dữ liệu gần trùng

Near-duplicate cần được đánh giá theo intent và giá trị người dùng, không chỉ theo phần trăm nội dung giống nhau.

### Trường hợp 1: Thực chất là cùng một trang

Ví dụ:
- Hai record cùng Product ID.
- Hai URL chỉ khác casing hoặc tracking parameter.
- Hai alias cùng đại diện một entity.

Hành động:
- Chọn URL chuẩn.
- Hợp nhất dữ liệu.
- Redirect biến thể nếu URL công khai cần chuyển.
- Dùng canonical cho biến thể phù hợp khi không thể redirect.
- Cập nhật internal links và sitemap.

### Trường hợp 2: Trang có khác biệt nhưng chưa đủ giá trị độc lập

Ví dụ:
- Hai landing pages cùng intent, cùng dữ liệu chính, chỉ khác một thuộc tính nhỏ.
- Các trang khu vực liền kề không có thông tin riêng.
- Nhiều trang filter có kết quả gần như giống nhau.

Hành động:
- Hợp nhất vào trang tổng hợp.
- Tạo nội dung hoặc chức năng thực sự khác biệt nếu có cơ sở.
- Chỉ giữ URL riêng nếu có nhu cầu và dữ liệu đủ.
- Không tạo thêm nội dung chỉ để thay vài từ.

### Trường hợp 3: Cùng template nhưng giá trị riêng rõ ràng

Ví dụ:
- Hai trang địa điểm có provider khác nhau, vùng phục vụ khác nhau, availability và thông tin liên hệ riêng.
- Hai sản phẩm có thông số, giá và mục đích sử dụng khác nhau.
- Hai trang so sánh phục vụ nhóm lựa chọn khác nhau.

Hành động:
- Có thể giữ URL riêng.
- Làm rõ khác biệt trong nội dung chính.
- Duy trì nguồn dữ liệu đáng tin.
- Đánh giá query intent và khả năng đáp ứng độc lập.

### Trường hợp 4: Trang gần trùng nhưng cần cho trải nghiệm

Có thể giữ trang để phục vụ bộ lọc hoặc ứng dụng, nhưng không cho index nếu không có giá trị tìm kiếm độc lập. Đảm bảo URL không tạo crawl traps và có quy tắc điều hướng phù hợp.

## 14. Chọn publish, noindex, canonical, merge hay retire

Các lựa chọn không thể thay thế lẫn nhau.

| Quyết định | Khi phù hợp | Điều cần lưu ý |
|---|---|---|
| Publish + indexable | Dữ liệu đủ, trang hữu ích và khác biệt | Canonical, sitemap và internal links phải nhất quán |
| Publish + noindex | Cần trang cho người dùng nhưng không cần landing page tìm kiếm | Kiểm soát crawl/discovery; noindex cần crawler truy cập để đọc |
| Hold/draft | Dữ liệu chưa đủ hoặc chưa xác minh | Không tạo URL công khai nếu chưa cần |
| Enrich | Trang có tiềm năng nhưng cần dữ liệu/nội dung bổ sung | Chỉ enrich bằng dữ liệu có nguồn |
| Merge | Nhiều trang cùng intent và có thể tạo trang tổng hợp tốt hơn | Cập nhật internal links và mapping |
| Canonicalize | URL là biến thể/duplicate của một URL đại diện | Canonical là tín hiệu, không phải bảo đảm |
| Redirect | URL cũ được thay bằng URL mới tương đương | Chuyển trực tiếp tới đích phù hợp |
| Retire/404/410 | Trang không còn tồn tại và không có thay thế phù hợp | Xóa khỏi sitemap và internal links |

### Khi nào dùng noindex?

Noindex phù hợp khi trang cần tồn tại cho người dùng nhưng không nên xuất hiện trong kết quả tìm kiếm. Không dùng noindex như cách duy nhất để quản lý hàng triệu URL vô ích; nên kiểm soát logic tạo URL, crawl paths và internal links.

### Khi nào dùng canonical?

Canonical phù hợp với các URL duplicate hoặc biến thể có một URL đại diện hợp lý. Không canonical nhiều trang có nội dung và intent khác nhau về một trang chỉ để giảm số lượng URL.

### Khi nào redirect?

Redirect khi URL đã được thay thế bằng URL tương đương hoặc nội dung được hợp nhất có chủ đích. Không redirect mọi trang thiếu dữ liệu về homepage.

### Khi nào không tạo URL?

Nếu tổ hợp không có dữ liệu, nhu cầu hoặc tác vụ độc lập, cách tốt nhất thường là không sinh landing page công khai.

## 15. Thiết kế trạng thái vòng đời cho tổ hợp

Mỗi tổ hợp nên có trạng thái để hệ thống biết phải tạo, cập nhật, giữ, ẩn hoặc gỡ trang.

### Trạng thái gợi ý

| State | Ý nghĩa | Hành động |
|---|---|---|
| DISCOVERED | Tổ hợp được phát hiện | Đưa vào kiểm tra |
| DATA_BLOCKED | Thiếu dữ liệu bắt buộc | Chặn publish, mở data issue |
| DATA_REVIEW | Dữ liệu cần xác minh | Chờ owner |
| READY_TO_BUILD | Dữ liệu đạt gate | Có thể tạo trang |
| CONTENT_QA | Trang đã render, chờ QA | Chưa mở index |
| PUBLISHED_INDEXABLE | Đạt publish và index gates | Cho phép crawl/index |
| PUBLISHED_NOINDEX | Cần cho UX nhưng chưa đủ index value | Noindex và kiểm soát URL |
| MERGE_CANDIDATE | Gần trùng với trang khác | Review hợp nhất |
| CANONICAL_VARIANT | Biến thể của URL đại diện | Canonical theo rule |
| STALE_REVIEW | Dữ liệu quá hạn | Cập nhật hoặc hạn chế |
| RETIRED | Ngừng cung cấp | Redirect/404/410 theo mapping |

### State transition

Không chuyển thẳng từ DISCOVERED sang PUBLISHED_INDEXABLE. Cần qua data validation, content QA và index eligibility.

### Lưu lý do trạng thái

Ví dụ:
- missing_required_provider
- stale_price
- duplicate_entity_id
- near_duplicate_cluster_17
- insufficient_unique_value
- canonical_to_parent
- content_qa_failed
- source_unverified

Reason codes giúp phân tích tỷ lệ fail và ưu tiên cải thiện pipeline.

## 16. Thiết kế URL và kiểm soát biến thể

Programmatic pages có thể tạo URL từ nhiều tham số. Cần giới hạn không gian URL để tránh vô số biến thể không có giá trị.

### URL rules

- URL ổn định và dễ đọc.
- Slug được chuẩn hóa.
- Entity ID không bị tái sử dụng sai.
- Query parameters có quy tắc.
- Filter combinations có giới hạn.
- Không tạo URL cho mọi thứ tự tham số.
- Không sinh URL cho trạng thái rỗng.
- Không tạo nhiều URL cho cùng một entity combination.

### Faceted navigation

Bộ lọc có thể tạo nhiều tổ hợp:
- Giá.
- Màu.
- Kích thước.
- Thương hiệu.
- Khu vực.
- Sắp xếp.
- Tồn kho.

Không phải mọi tổ hợp cần index. Xác định tập landing pages được chọn trước dựa trên nhu cầu, dữ liệu và giá trị độc lập. Các tổ hợp còn lại có thể dùng trạng thái URL phù hợp cho UX nhưng cần kiểm soát crawl và index theo thiết kế.

### Parameter normalization

Các URL sau có thể đại diện cùng một trạng thái:
- '?color=red&size=m'
- '?size=m&color=red'

Nếu thứ tự tham số không làm thay đổi nội dung, cần chuẩn hóa để không tạo URL trùng. Tương tự, loại bỏ tracking parameters khỏi canonical khi phù hợp.

## 17. Tạo nội dung khác biệt có ý nghĩa

Thay tên entity trong template không đủ để tạo giá trị độc lập.

### Thành phần nội dung

Tùy loại trang, có thể gồm:
- Tóm tắt riêng cho tổ hợp.
- Dữ liệu và thông số được xác minh.
- Availability hoặc phạm vi phục vụ.
- So sánh có ý nghĩa.
- Hướng dẫn hoặc bước tiếp theo.
- Bản đồ, công cụ hoặc bộ lọc hữu ích.
- Nội dung do chuyên gia/biên tập viên kiểm tra.
- Liên kết tới tài nguyên liên quan.
- Câu hỏi thường gặp được lấy từ nhu cầu thực.

### Nội dung không nên tạo

- Câu văn chung chỉ thay tên thành phố.
- Thông tin địa phương không có nguồn.
- Review hoặc rating giả.
- Thống kê không có kỳ đo.
- Đoạn văn lặp lại trên mọi URL.
- FAQ tự sinh không phản ánh câu hỏi thực.
- Tuyên bố availability khi không có dữ liệu.

### Tỷ lệ nội dung độc nhất không phải mục tiêu duy nhất

Không có một tỷ lệ phần trăm nội dung độc nhất phù hợp cho mọi loại trang. Một trang bảng giá có thể hữu ích nhờ dữ liệu bảng dù phần giải thích dùng chung. Một bài hướng dẫn cần nội dung chuyên biệt sâu hơn. Đánh giá theo mục đích, intent và khả năng hoàn thành tác vụ.

## 18. Kiểm soát canonical, robots và sitemap cho trang đủ điều kiện

Khi trang vượt index gate, các tín hiệu kỹ thuật cần nhất quán.

### Canonical

- URL indexable có canonical về URL chuẩn mong muốn.
- Canonical không trỏ URL lỗi hoặc redirect nếu không có lý do.
- Không có canonical chéo giữa các tổ hợp khác intent.
- URL parameters được xử lý nhất quán.
- Canonical khớp với internal links và sitemap.

### Robots

- Trang cần index không bị noindex.
- Robots.txt không chặn crawler khỏi nội dung cần đọc.
- X-Robots-Tag không mâu thuẫn meta robots.
- Trang noindex vẫn có thể được crawl để crawler đọc directive.
- Không dùng robots.txt như công cụ thay thế noindex.

### Sitemap

Chỉ đưa vào sitemap các URL:
- Được phép index.
- Trả response thành công.
- Có canonical phù hợp.
- Không redirect.
- Không noindex.
- Có nội dung hiện hành.

Sitemap không phải danh sách mọi URL có thể truy cập trong CMS. Nó nên phản ánh các URL chuẩn mà website muốn đề xuất cho máy tìm kiếm.

### Internal links

- Link tới trang indexable có giá trị.
- Anchor text mô tả đúng đích.
- Không tạo hàng loạt link tới tổ hợp rỗng.
- Không tạo crawl traps qua bộ lọc.
- Trang quan trọng có thể được khám phá qua cấu trúc hợp lý.

## 19. QA tự động trước khi publish

Automated QA nên chạy trước khi trang được đưa ra public.

### Data validation

- Required fields present.
- Field types valid.
- Entity references resolve.
- Foreign keys valid.
- Values within allowed range.
- Source and timestamp recorded.
- Freshness within policy.
- No impossible combinations.
- No duplicate entity records.

### Content validation

- Title/H1 không rỗng.
- Nội dung chính được render.
- Không còn placeholder.
- Không có token chưa thay thế.
- Không có đoạn lặp bất thường.
- Thông tin chính khớp dữ liệu.
- Không có nội dung bịa.
- CTA và links hoạt động.

### Technical validation

- URL chuẩn.
- HTTP status mong muốn.
- Canonical đúng.
- Robots đúng.
- Sitemap membership đúng.
- Structured data hợp lệ.
- Internal links hoạt động.
- Không có redirect loop.
- Mobile rendering ổn.

### Near-duplicate checks

- Exact hash.
- Similarity score.
- Shared query set.
- Same entity combination.
- Same destination/action.
- Duplicate canonical cluster.

Nếu phát hiện cluster gần trùng, đưa vào review thay vì tự động publish tất cả.

## 20. QA thủ công và kiểm tra theo mẫu

Automated rules không hiểu hết ngữ cảnh và intent. Cần review thủ công.

### Lấy mẫu

Chọn:
- Trang mới của từng template.
- Trang có data completeness thấp.
- Trang gần ngưỡng similarity.
- Trang có traffic/demand cao.
- Trang có conversion value cao.
- Trang từ nguồn dữ liệu mới.
- Trang ở locale mới.
- Trang có nhiều lỗi QA.

### Câu hỏi review

- Trang có trả lời đúng nhu cầu không?
- Thông tin có chính xác và cập nhật?
- Có khác biệt thực chất với trang gần nhất?
- Người dùng có thể hành động?
- Nội dung có giải thích các dữ liệu quan trọng?
- Có phần nào chỉ được thêm để tăng độ dài?
- Có thông tin gây hiểu nhầm?
- Có lý do để index URL này riêng?

### Review theo cluster

Review cả cluster giúp xác định:
- Trang nào là đại diện tốt nhất.
- Trang nào nên hợp nhất.
- Trang nào cần dữ liệu bổ sung.
- Trang nào có intent khác biệt.
- Trang nào không nên tồn tại.

## 21. Ví dụ thực hành: Tổ hợp thiếu dữ liệu địa phương

Một website tạo landing pages cho dịch vụ sửa điều hòa theo thành phố.

### Dữ liệu đầu vào

| Thành phố | Provider xác minh | Khu vực phục vụ | Thông tin dịch vụ | Trạng thái |
|---|---:|---|---|---|
| Thành phố A | 8 | Có | Đủ | Active |
| Thành phố B | 0 | Không | Thiếu | Pending |
| Thành phố C | 2 | Có | Một phần | Review |
| Thành phố D | 5 | Có | Đủ | Active |

### Điều kiện

Publish gate yêu cầu:
- Entity thành phố hợp lệ.
- Có ít nhất một provider đã xác minh.
- Provider thực sự phục vụ khu vực.
- Có thông tin dịch vụ cốt lõi.
- Có đường liên hệ hoặc bước tiếp theo hoạt động.

Index gate bổ sung:
- Có nhu cầu hoặc bằng chứng tác vụ.
- Nội dung địa phương có dữ liệu riêng.
- Trang khác biệt với trang tổng hợp và thành phố lân cận.
- Dữ liệu provider còn mới.

### Quyết định

- Thành phố A: có thể publish và xét index sau QA.
- Thành phố B: DATA_BLOCKED, không tạo landing page công khai.
- Thành phố C: DATA_REVIEW, bổ sung và xác minh dữ liệu trước khi quyết định.
- Thành phố D: có thể publish và xét index sau QA.

Không tự viết “có nhiều đơn vị sửa chữa uy tín” cho thành phố B khi chưa có provider được xác minh.

## 22. Ví dụ thực hành: Tổ hợp sản phẩm gần trùng

Một catalog có nhiều biến thể sản phẩm. Hai bản ghi có tên khác nhau nhưng cùng Product ID nguồn, cùng thông số và cùng mục đích sử dụng.

### Dấu hiệu

- Entity IDs trỏ về cùng sản phẩm.
- Nội dung chính giống nhau.
- Hình ảnh giống nhau.
- Chỉ khác query parameter hoặc cách viết slug.
- Query intent trùng.

### Điều tra

1. Chuẩn hóa entity IDs.
2. So sánh attributes.
3. So sánh content hash.
4. Kiểm tra URL variants.
5. Kiểm tra canonical và internal links.
6. Xác định URL đại diện.

### Quyết định

- Hợp nhất record trùng trong data layer.
- Chọn một URL chuẩn.
- Redirect biến thể công khai nếu phù hợp.
- Cập nhật internal links và sitemap.
- Theo dõi canonical selection.

Không tạo hai trang indexable chỉ vì database có hai dòng khác nhau.

## 23. Ví dụ thực hành: Trang có cùng template nhưng khác giá trị

Một website tạo trang theo tổ hợp sản phẩm × thị trường.

Hai trang đều dùng cùng template, nhưng:
- Một trang hiển thị giá và tình trạng hàng tại thị trường A.
- Trang kia có giá, bảo hành, điều kiện giao hàng và availability khác tại thị trường B.
- Người dùng ở hai thị trường có lựa chọn và chính sách khác nhau.

### Đánh giá

Dù template giống nhau, dữ liệu và tác vụ có thể khác biệt đáng kể. Cần xác minh:
- Thị trường và currency đúng.
- Giá và availability có nguồn.
- Chính sách giao hàng/bảo hành có hiệu lực.
- Nội dung giải thích khác biệt.
- Locale và hreflang phù hợp.
- Trang không chỉ là bản dịch hoặc biến thể URL không cần thiết.

Nếu hai trang thực sự phục vụ hai thị trường và nhu cầu riêng, có thể giữ URL riêng. Nếu chỉ đổi currency hiển thị mà mọi nội dung và trải nghiệm giống nhau, cần xem lại việc tạo trang độc lập.

## 24. Ví dụ thực hành: Trang lọc hữu ích nhưng không cần index

Một directory cho phép người dùng lọc nhà cung cấp theo:
- Thành phố.
- Dịch vụ.
- Khoảng giá.
- Xếp hạng.
- Thời gian hoạt động.

Một số tổ hợp lọc chỉ có một hoặc hai kết quả và gần giống trang category. Tuy vậy, bộ lọc vẫn hữu ích trong trải nghiệm tìm kiếm nội bộ.

### Quyết định

- Giữ chức năng lọc cho người dùng.
- Chỉ chọn một tập landing pages có demand và nội dung riêng để index.
- Các tổ hợp lọc còn lại không được tạo hàng loạt URL indexable.
- Chuẩn hóa tham số và kiểm soát crawl paths.
- Không đưa các URL lọc không đủ điều kiện vào sitemap.
- Nếu URL cần tồn tại cho UX, áp dụng quy tắc index phù hợp và theo dõi crawler.

Không cần index mọi trạng thái giao diện để chức năng lọc hoạt động.

## 25. Theo dõi chất lượng sau xuất bản

Eligibility không phải quyết định một lần. Dữ liệu và nhu cầu có thể thay đổi.

### Data monitoring

- Completeness.
- Accuracy/error rate.
- Freshness.
- Missing required fields.
- Broken entity references.
- Duplicate records.
- Source availability.

### Technical monitoring

- URL count.
- 2xx/3xx/4xx/5xx.
- Indexability.
- Canonical mismatch.
- Noindex/robots errors.
- Sitemap membership.
- Crawl frequency.
- Rendering failures.
- Orphan pages.

### Search monitoring

- Indexed eligible URLs.
- Clicks/impressions.
- Query coverage.
- CTR/position.
- Search demand.
- Performance by template/cluster.
- Pages with no impressions after an appropriate observation window.

### Business monitoring

- Conversion.
- Leads/orders.
- Revenue.
- Engagement.
- Task completion.
- Search-to-conversion rate.

Không kết luận trang kém chất lượng chỉ vì chưa có impressions trong vài ngày. Cần xét crawl/index delay, demand, seasonality và thời gian quan sát phù hợp.

## 26. Xử lý dữ liệu thay đổi sau khi trang đã publish

Dữ liệu có thể trở nên thiếu, sai hoặc hết hạn sau khi trang được index.

### Khi dữ liệu bị thiếu tạm thời

- Retry nguồn dữ liệu.
- Giữ trạng thái review.
- Ẩn module phụ thuộc dữ liệu nếu an toàn.
- Không hiển thị thông tin cũ như thể còn hiệu lực.
- Cảnh báo owner.

### Khi dữ liệu bị thu hồi vĩnh viễn

- Đánh giá trang còn giá trị không.
- Cập nhật nội dung nếu có dữ liệu thay thế.
- Hợp nhất với trang phù hợp nếu cần.
- Redirect nếu có đích tương đương.
- Trả 404/410 nếu không còn trang thay thế.
- Xóa khỏi sitemap và internal links.

### Khi trang gần trùng do dữ liệu mới

Ví dụ, hai trang dịch vụ ban đầu khác nhau nhưng provider rút khỏi một khu vực khiến nội dung còn lại giống nhau. Chạy lại duplicate review, đánh giá lại index eligibility và hợp nhất nếu cần.

### Lưu lịch sử

Ghi:
- Trạng thái cũ.
- Trạng thái mới.
- Dữ liệu thay đổi.
- Thời điểm.
- Nguồn.
- Quyết định.
- Người phê duyệt.

Không xóa dấu vết của quyết định index/noindex vì cần điều tra thay đổi hiệu suất về sau.

## 27. Đo hiệu quả của publish/index gates

Mục tiêu là giảm trang kém chất lượng và tăng tỷ lệ trang hữu ích được tìm thấy, không phải đơn giản tăng index count.

### Chỉ số chất lượng pipeline

- Eligible combinations.
- Publish pass rate.
- Index gate pass rate.
- Data-blocked rate.
- Near-duplicate rate.
- Merge rate.
- QA failure rate.
- Stale data rate.
- Time to resolve data issues.

### Chỉ số tìm kiếm

- Index coverage trên nhóm eligible.
- Tỷ lệ URL indexable được index.
- Impressions/clicks trên mỗi URL đủ điều kiện.
- Query coverage.
- Organic conversions.
- Tỷ lệ trang index nhưng không có giá trị quan sát sau thời gian phù hợp.

### Chỉ số bảo vệ

- Crawl errors.
- Soft 404.
- Duplicate canonical.
- Noindex ngoài ý muốn.
- Sitemap errors.
- Orphan URL rate.
- Thin/empty page rate.
- User complaints hoặc task failure.

### Đọc metric đúng

Index rate cao không tự động là thành công nếu nhiều trang không có traffic hoặc giá trị. Index rate thấp cũng không tự động là lỗi nếu nhiều URL bị loại có chủ đích. Phải so sánh với tập URL thực sự đủ điều kiện index.

## 28. Thiết lập ngưỡng vận hành

Ngưỡng phải được hiệu chỉnh theo loại trang, dữ liệu và mục tiêu. Không có một tỷ lệ completeness hoặc similarity áp dụng cho mọi website.

### Ví dụ ngưỡng minh họa

| Điều kiện | Ví dụ rule | Hành động |
|---|---|---|
| Required field missing | Thiếu bất kỳ trường critical nào | Chặn publish |
| Stale critical data | Vượt TTL theo data contract | Review/hold index |
| Duplicate entity | Cùng primary entity ID và intent | Merge/review |
| Near-duplicate | Similarity vượt ngưỡng đã hiệu chỉnh | Human review |
| No unique value | Không có dữ liệu/tác vụ riêng | Không index hoặc merge |
| Technical failure | Canonical/robots/status sai | Chặn index và sửa |
| Demand unclear | Chưa có bằng chứng nhu cầu hoặc tác vụ | Hold index review |

Ví dụ, một hệ thống có thể dùng completeness 90% làm tín hiệu review, nhưng vẫn phải chặn nếu thiếu trường critical. Không dùng 90% như quy tắc phổ quát.

### Hiệu chỉnh ngưỡng

1. Lấy mẫu trang đã được đánh giá thủ công.
2. Gắn nhãn publish/index/merge/hold.
3. Chạy rule trên dữ liệu lịch sử.
4. Đo false positives và false negatives.
5. Điều chỉnh theo template và locale.
6. Kiểm tra lại trên tập holdout.
7. Theo dõi drift khi nguồn dữ liệu thay đổi.
8. Ghi phiên bản rule và ngày hiệu lực.

### Tách rule theo loại trang

Trang sản phẩm, địa điểm, bảng giá và bài hướng dẫn có yêu cầu dữ liệu khác nhau. Không dùng cùng một data contract cho mọi template.

## 29. Quy trình eligibility từ dữ liệu đến index

~~~mermaid
flowchart TD
    A[Phát hiện tổ hợp dữ liệu] --> B[Kiểm tra entity và data contract]
    B --> C{Dữ liệu critical hợp lệ và còn mới?}
    C -- Không --> D[DATA_BLOCKED hoặc DATA_REVIEW]
    C -- Có --> E[Đánh giá mục đích và giá trị người dùng]
    E --> F{Có lý do để tạo trang riêng?}
    F -- Không --> G[Không tạo URL hoặc giữ chức năng nội bộ]
    F -- Có --> H[Tạo bản nháp từ template]
    H --> I[Content QA và technical QA]
    I --> J{Publish gate đạt?}
    J -- Không --> K[Hold và sửa dữ liệu/template]
    K --> H
    J -- Có --> L[Publish theo trạng thái phù hợp]
    L --> M[Kiểm tra intent, uniqueness và near-duplicates]
    M --> N{Index gate đạt?}
    N -- Không --> O[Noindex/merge/hold/retire theo trường hợp]
    N -- Có --> P[Canonical, robots, sitemap và internal links]
    P --> Q[Cho phép crawl và theo dõi index]
    Q --> R[Monitoring dữ liệu, search và business]
    R --> S[Đánh giá lại khi dữ liệu hoặc intent thay đổi]
~~~

### Giai đoạn 1: Data eligibility

- Validate entity.
- Kiểm tra required fields.
- Kiểm tra provenance.
- Kiểm tra freshness.
- Kiểm tra quan hệ và duplicate records.

### Giai đoạn 2: Publish eligibility

- Xác định tác vụ.
- Kiểm tra dữ liệu có đủ để hoàn thành tác vụ.
- Render draft.
- Kiểm tra nội dung và chức năng.
- Chặn placeholder và lỗi template.

### Giai đoạn 3: Index eligibility

- Đánh giá demand/intent.
- Kiểm tra unique value.
- Cluster near-duplicates.
- Chọn URL đại diện.
- Xác định index/noindex/merge/retire.

### Giai đoạn 4: Technical release

- Canonical.
- Robots.
- Sitemap.
- Internal links.
- Structured data.
- Crawl validation.

### Giai đoạn 5: Monitoring

- Theo dõi index và search.
- Kiểm tra data freshness.
- Phát hiện duplicate mới.
- Đánh giá lại khi dữ liệu thay đổi.

## 30. Mẫu Data Eligibility Contract

~~~yaml
page_type: local_service
entity:
  id:
    required: true
    validation: unique_and_active
  name:
    required: true
    validation: non_empty
  location:
    required: true
    validation: verified_location
service:
  id:
    required: true
    validation: active_service
provider:
  verified_provider_count:
    required: true
    minimum: 1
  coverage:
    required: true
    validation: provider_serves_location
content:
  unique_facts:
    required_for_index: true
  user_task:
    required: true
  template_version:
    required: true
freshness:
  critical_data_ttl:
    required: true
  stale_action: review
publication:
  publish_gate: pass_all_critical_fields
indexing:
  index_gate:
    - demand_or_clear_user_task
    - unique_value
    - no_unresolved_near_duplicate
    - technical_validation
  sitemap_only_if_indexable: true
~~~

Đây là cấu trúc minh họa. Cú pháp và cách thực thi cần được điều chỉnh theo CMS, database và pipeline thực tế.

## 31. Mẫu quyết định cho một tổ hợp

~~~text
COMBINATION ID:
PAGE TYPE:
ENTITY IDS:
PROPOSED URL:
TEMPLATE VERSION:
LOCALE:

DATA VALIDATION
- Required fields:
- Missing fields:
- Invalid fields:
- Data source:
- Last verified:
- Freshness status:
- Entity relationship status:

USER VALUE
- Search intent:
- Evidence of demand:
- User task:
- Unique facts:
- Conversion/action:
- Parent page alternative:

DUPLICATE REVIEW
- Exact duplicate:
- Near-duplicate cluster:
- Similarity method/version:
- Closest existing URLs:
- Intent overlap:
- Review decision:

PUBLISH GATE
- Pass/Fail:
- Reason:
- Reviewer:

INDEX GATE
- Pass/Fail:
- Canonical target:
- Robots:
- Sitemap eligibility:
- Internal link plan:
- Reason:

FINAL DECISION
- Publish indexable / Publish noindex / Hold / Merge / Canonicalize / Retire / Do not generate
- Owner:
- Decision date:
- Next review:
~~~

## 32. Những sai lầm thường gặp

- **Tạo mọi tổ hợp có thể:** mở rộng URL mà không có nhu cầu.
- **Dùng completeness score đơn lẻ:** bỏ qua trường critical.
- **Điền placeholder như dữ liệu thật:** gây hiểu nhầm.
- **Tự tạo review hoặc số liệu:** làm sai lệch thông tin.
- **Chỉ thay tên entity:** tạo trang gần trùng.
- **Dùng similarity score làm quyết định tuyệt đối:** bỏ qua intent và giá trị.
- **Coi template giống nhau là duplicate:** loại nhầm trang có dữ liệu riêng.
- **Coi URL khác nhau là nội dung khác nhau:** không phát hiện entity duplicate.
- **Index mọi trang được publish:** nhầm nhu cầu UX với nhu cầu tìm kiếm.
- **Noindex hàng loạt để xử lý URL rác:** không sửa logic tạo URL và crawl paths.
- **Canonical các trang khác intent về một trang:** gửi tín hiệu không phù hợp.
- **Đưa URL noindex/redirect vào sitemap:** làm sitemap thiếu nhất quán.
- **Không cập nhật internal links:** tạo đường dẫn tới trang bị hợp nhất hoặc retire.
- **Không có TTL dữ liệu:** thông tin cũ tiếp tục được xuất bản.
- **Không lưu lý do fail:** không thể cải thiện rule.
- **Không review cluster:** bỏ qua cannibalization và overlap.
- **Đánh giá index rate trên toàn bộ URL:** không tách tập đủ điều kiện.
- **Dừng monitoring sau publish:** bỏ lỡ dữ liệu stale hoặc duplicate mới.

## Checklist đặt điều kiện xuất bản và lập chỉ mục

- [ ] Đã xác định page type và tổ hợp entity.
- [ ] Có data contract theo từng template.
- [ ] Required, optional và conditional fields được phân biệt.
- [ ] Trường critical có validation và nguồn dữ liệu.
- [ ] Entity IDs và quan hệ dữ liệu hợp lệ.
- [ ] Dữ liệu chính xác, có provenance và còn mới.
- [ ] Không dùng placeholder hoặc dữ liệu bịa để lấp trường.
- [ ] Tổ hợp có user task hoặc nhu cầu cụ thể.
- [ ] Có lý do để tạo URL độc lập.
- [ ] Nội dung chính có giá trị riêng và khác biệt có ý nghĩa.
- [ ] Exact duplicates và near-duplicates được phát hiện.
- [ ] Similarity thresholds đã được hiệu chỉnh theo loại trang.
- [ ] Publish gate và index gate được tách riêng.
- [ ] Quyết định hold/merge/canonical/noindex/retire có lý do.
- [ ] URL và parameter rules được chuẩn hóa.
- [ ] Canonical, robots và X-Robots-Tag nhất quán.
- [ ] Sitemap chỉ chứa URL đủ điều kiện.
- [ ] Internal links không tạo crawl traps.
- [ ] Automated QA và human sampling đã chạy.
- [ ] Template, rendering và chức năng được kiểm tra.
- [ ] Có trạng thái vòng đời và reason codes.
- [ ] Có monitoring data freshness, crawl, index, search và business.
- [ ] Có owner và lịch review khi dữ liệu thay đổi.

## Ghi nhớ

Programmatic SEO không nên xuất bản hoặc index một URL chỉ vì hệ thống có thể tạo ra tổ hợp dữ liệu đó. Xây dựng data contract với trường bắt buộc, nguồn xác minh và TTL; chặn tổ hợp thiếu dữ liệu critical hoặc sai quan hệ. Sau đó đánh giá trang có phục vụ một tác vụ cụ thể và có giá trị độc lập hay không. Phát hiện exact/near-duplicates bằng dữ liệu, nội dung, query intent và cluster review; dùng similarity score làm tín hiệu, không làm quyết định tuyệt đối. Tách publish gate khỏi index gate: trang cần cho UX có thể tồn tại mà không cần index, còn trang đủ dữ liệu nhưng không có khác biệt hoặc nhu cầu riêng nên được hợp nhất hoặc không tạo. Chỉ đưa URL đủ điều kiện vào canonical, sitemap và internal links phù hợp; theo dõi freshness, crawl, index, search và conversion để đánh giá lại theo thời gian.
