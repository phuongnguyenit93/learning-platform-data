# Phân tích website tuyển dụng, sự kiện và nội dung hết hạn

Website tuyển dụng, cổng thông tin sự kiện và các nền tảng đăng tin thường có hàng nghìn hoặc hàng triệu URL được tạo từ dữ liệu có cấu trúc. Một tin tuyển dụng mới có thể xuất hiện trong danh sách theo ngành nghề, địa điểm và hình thức làm việc; một sự kiện có thể nằm trong danh mục theo thành phố, chủ đề và thời gian; một tin đăng có thể hết hạn, bị hủy, được gia hạn hoặc thay thế. Nếu CMS chỉ xuất bản trang mà không quản lý vòng đời dữ liệu, website dễ tích lũy tin cũ, trang lọc trùng lặp, URL không còn giá trị và structured data sai trạng thái.

SEO cho listing website cần quản lý đồng thời trang danh sách, trang chi tiết, taxonomy, bộ lọc, phân trang và vòng đời tin đăng. Mỗi loại URL phải có mục tiêu tìm kiếm và quy tắc indexability rõ ràng. Trang danh sách cần giúp người dùng khám phá nhiều tin phù hợp; trang chi tiết cần cung cấp thông tin đầy đủ và cập nhật; nội dung hết hạn cần được đóng, lưu trữ, chuyển hướng hoặc gỡ bỏ theo giá trị còn lại và yêu cầu của loại dữ liệu.

Bài học này tập trung vào website tuyển dụng, sự kiện và nội dung có thời hạn: thiết kế kiến trúc listing, quản lý dữ liệu tin đăng, kiểm soát URL filter/facet, tối ưu trang chi tiết, triển khai JobPosting và Event structured data đúng nơi, xử lý tin tuyển dụng hết hạn, sự kiện hủy hoặc đổi lịch, quản lý redirect và sitemap, đo lường hiệu suất và xây dựng quy trình vận hành. Các ví dụ dùng dữ liệu giả định. Quy định hiển thị tìm kiếm có thể thay đổi; hãy kiểm tra tài liệu chính thức được liên kết trước khi triển khai.

## 1. Vì sao listing website cần chiến lược SEO riêng?

Listing website có cấu trúc nội dung khác blog hoặc website doanh nghiệp thông thường. Nội dung được tạo từ bản ghi, trạng thái, bộ lọc và quan hệ giữa nhiều thực thể.

### Những đặc điểm thường gặp

- Số lượng trang chi tiết lớn và thay đổi liên tục.
- Một bản ghi xuất hiện trong nhiều danh sách.
- Người dùng tìm theo ngành nghề, vị trí, ngày, giá, loại hình hoặc chủ đề.
- Tin đăng có thời hạn, có thể hết hạn hoặc thay đổi trạng thái.
- Trang danh sách và trang chi tiết có mục đích tìm kiếm khác nhau.
- Bộ lọc có thể tạo ra rất nhiều URL.
- Dữ liệu đến từ nhiều nhà tuyển dụng, đơn vị tổ chức hoặc nguồn cung cấp.
- Tính chính xác và độ mới của thông tin ảnh hưởng trực tiếp tới trải nghiệm.

### Các rủi ro SEO phổ biến

- Tin tuyển dụng đã đóng vẫn hiển thị như đang nhận hồ sơ.
- Sự kiện đã hủy vẫn có nút mua vé hoặc thông tin lịch cũ.
- Trang danh sách rỗng vẫn được index.
- Hàng nghìn URL filter gần giống nhau được crawl.
- Listing page và detail page cạnh tranh cùng truy vấn.
- Structured data được gắn sai loại trang hoặc chứa dữ liệu không còn đúng.
- Trang hết hạn bị xóa hàng loạt dù vẫn có backlink hoặc giá trị tham khảo.
- Sitemap tiếp tục chứa URL đã redirect, noindex hoặc trả lỗi.

Chiến lược tốt bắt đầu từ mô hình dữ liệu và trạng thái thực tế, sau đó mới quyết định URL nào nên được index và nội dung nào cần hiển thị.

## 2. Xác định các thực thể và vòng đời dữ liệu

Trước khi thiết kế URL, hãy xác định các thực thể kinh doanh mà website quản lý.

### Website tuyển dụng

Các thực thể có thể gồm:
- Employer: doanh nghiệp tuyển dụng.
- Job: vị trí tuyển dụng cụ thể.
- Job category: ngành nghề hoặc nhóm công việc.
- Location: địa điểm làm việc.
- Employment type: toàn thời gian, bán thời gian, hợp đồng.
- Work arrangement: tại văn phòng, kết hợp hoặc từ xa.
- Application: hồ sơ ứng tuyển.
- Recruiter: đơn vị hoặc người đăng tin.

### Website sự kiện

Các thực thể có thể gồm:
- Event: sự kiện cụ thể.
- Organizer: đơn vị tổ chức.
- Venue: địa điểm.
- Event series: chuỗi sự kiện.
- Category/topic: chủ đề.
- Session: phiên hoặc buổi diễn ra.
- Ticket/offer: loại vé hoặc quyền tham dự.
- Registration: lượt đăng ký.

### Trạng thái và thời gian

Một bản ghi nên có trạng thái được quản lý rõ ràng, ví dụ:
- Draft.
- Pending review.
- Published.
- Active/open.
- Paused.
- Filled/closed.
- Postponed.
- Rescheduled.
- Cancelled.
- Completed.
- Expired.
- Archived.
- Removed.

Không nên dùng một trường status chung mà không có định nghĩa. Expired của tin tuyển dụng có ý nghĩa khác Completed của sự kiện; Paused có thể chỉ là tạm dừng nhận hồ sơ chứ không phải đã tuyển đủ.

### Các mốc thời gian nên lưu

- created_at: thời điểm tạo bản ghi.
- published_at: thời điểm xuất bản.
- updated_at: lần cập nhật gần nhất.
- valid_from: thời điểm bắt đầu hiệu lực.
- valid_through: thời điểm hết hạn nếu có.
- closed_at: thời điểm đóng tin hoặc kết thúc nhận hồ sơ.
- event_start: thời điểm sự kiện bắt đầu.
- event_end: thời điểm sự kiện kết thúc.
- archived_at: thời điểm chuyển sang lưu trữ.

Dùng timezone nhất quán và lưu timezone gốc khi thời gian địa phương có ý nghĩa.

## 3. Phân biệt listing page, detail page và trang tìm kiếm nội bộ

Mỗi loại trang cần một vai trò riêng trong kiến trúc tìm kiếm.

### Listing page

Listing page hiển thị một tập hợp tin theo tiêu chí có ý nghĩa, ví dụ:
- Việc làm marketing tại TP.HCM.
- Việc làm từ xa trong ngành dữ liệu.
- Sự kiện công nghệ tại Hà Nội trong tháng tới.
- Hội thảo dành cho nhà quản lý sản phẩm.
- Tin tuyển dụng mới nhất theo ngành.

Trang này giúp người dùng khám phá nhiều lựa chọn và thường nhắm tới nhóm truy vấn có ý định tìm kiếm rộng hoặc theo thuộc tính.

### Detail page

Detail page trình bày một tin hoặc sự kiện cụ thể:
- Mô tả công việc và yêu cầu ứng tuyển.
- Nhà tuyển dụng, địa điểm, mức lương nếu được xác minh.
- Ngày, giờ, địa điểm, người tổ chức và cách đăng ký sự kiện.
- Trạng thái hiện tại và thời hạn.

Trang chi tiết phục vụ truy vấn cụ thể hơn và cần có dữ liệu đầy đủ, chính xác.

### Internal search results

Trang kết quả tìm kiếm do người dùng tự nhập từ khóa thường có giá trị index thấp vì không ổn định, dễ tạo vô số tổ hợp và có thể chứa nội dung trùng lặp. Mặc định nên đánh giá chúng như chức năng điều hướng nội bộ; chỉ tạo landing page indexable khi có nhu cầu tìm kiếm rõ, tập kết quả đủ ổn định và nội dung riêng hữu ích.

### Nguyên tắc tránh cạnh tranh

- Listing page nhắm tới chủ đề hoặc nhóm nhu cầu.
- Detail page nhắm tới một tin hoặc sự kiện cụ thể.
- Không để listing page lặp lại toàn bộ nội dung detail.
- Không tạo nhiều landing page chỉ khác một từ khóa nhưng có cùng danh sách.
- Dùng internal links để kết nối category, location, topic và detail.

## 4. Nghiên cứu nhu cầu tìm kiếm cho listing

Nhu cầu tìm kiếm thường kết hợp thực thể và thuộc tính. Người tìm việc có thể dùng chức danh, kỹ năng, ngành, địa điểm, mức lương hoặc hình thức làm việc; người tìm sự kiện có thể dùng chủ đề, thành phố, thời gian, người diễn giả hoặc loại hình tham dự.

### Các nhóm intent

**Discovery:** tìm danh sách lựa chọn, ví dụ “việc làm kế toán tại Hà Nội”.

**Specific listing:** tìm một nhóm hẹp, ví dụ “việc làm data analyst remote”.

**Navigational:** tìm tên doanh nghiệp, nhà tuyển dụng, hội nghị hoặc sự kiện cụ thể.

**Transactional:** tìm cách ứng tuyển, đăng ký hoặc mua vé.

**Informational:** tìm hướng dẫn nghề nghiệp, lịch sự kiện, thông tin diễn giả hoặc chủ đề.

### Quy trình nghiên cứu

1. Thu thập query từ Search Console và công cụ nghiên cứu từ khóa.
2. Nhóm theo thực thể và thuộc tính.
3. Phân biệt truy vấn có nhu cầu ổn định với truy vấn theo mùa hoặc thời điểm.
4. Kiểm tra SERP để xác định loại trang đang được hiển thị.
5. Đánh giá khả năng cung cấp nguồn tin đủ phong phú và cập nhật.
6. Chọn những tổ hợp có giá trị để xây landing page.
7. Định nghĩa điều kiện duy trì hoặc ngừng index khi nguồn cung không còn đủ.

### Không tạo landing page cho mọi tổ hợp từ khóa

Một tổ hợp “việc làm + quận + kỹ năng + mức lương + loại hợp đồng” có thể không có đủ tin phù hợp. Chỉ số lượng tổ hợp có thể tạo ra không phải bằng chứng về nhu cầu tìm kiếm hoặc giá trị người dùng.

## 5. Thiết kế kiến trúc URL cho listing

URL nên thể hiện cấu trúc nội dung ổn định, dễ hiểu và có thể quản lý theo taxonomy.

### Ví dụ minh họa

- /viec-lam/
- /viec-lam/marketing/
- /viec-lam/marketing/ho-chi-minh/
- /viec-lam/remote/data-analyst/
- /su-kien/
- /su-kien/cong-nghe/
- /su-kien/cong-nghe/ha-noi/
- /su-kien/ten-su-kien/

Đây chỉ là ví dụ. Cấu trúc thực tế phụ thuộc thị trường, ngôn ngữ, taxonomy và khả năng quản trị.

### Quy tắc thiết kế

- Dùng slug dễ đọc và ổn định.
- Tránh nhúng thuộc tính có thể thay đổi thường xuyên vào URL chính.
- Không tạo URL mới chỉ vì thay đổi thứ tự sắp xếp.
- Phân biệt URL landing page được quản lý với URL filter tạm thời.
- Có quy tắc chuẩn hóa chữ hoa/thường, dấu gạch, trailing slash và query parameters.
- Giữ URL chi tiết ổn định khi tin được gia hạn hoặc cập nhật.
- Có mapping khi di chuyển hoặc đổi slug.

### Tránh URL phụ thuộc vào trạng thái ngắn hạn

Không nên thay slug mỗi khi tin tuyển dụng đổi trạng thái từ active sang closed. URL ổn định giúp giữ liên kết, lịch sử và khả năng truy cập; trạng thái được thể hiện trong nội dung và dữ liệu có cấu trúc.

## 6. Chọn listing page nào đủ điều kiện index

Không phải mọi trang danh sách đều nên xuất hiện trong kết quả tìm kiếm.

### Tiêu chí đánh giá

- Có nhu cầu tìm kiếm thực tế.
- Có tập tin phù hợp đủ lớn hoặc có tính chuyên biệt rõ.
- Kết quả ổn định đủ để phục vụ người dùng.
- Có nội dung giới thiệu và ngữ cảnh riêng.
- Không chỉ là bản sao của listing khác.
- Có internal links từ cấu trúc website.
- Trả lời được intent của truy vấn.
- Có quy tắc cập nhật khi số lượng tin giảm.

### Ví dụ

Một landing page “việc làm kỹ sư phần mềm tại TP.HCM” có thể có giá trị nếu có nguồn tin cập nhật, mô tả rõ phạm vi và cung cấp bộ lọc hữu ích.

Một URL lọc “mức lương từ 18 đến 19 triệu, sắp xếp theo ngày, trang 7” thường không cần trở thành landing page indexable riêng nếu không có nhu cầu và giá trị độc lập.

### Ngưỡng số lượng tin

Có thể đặt ngưỡng nội bộ để xác định trang đủ nguồn cung, nhưng không có một con số chung cho mọi ngành hoặc thị trường. Ngưỡng nên xét:
- Quy mô thị trường.
- Tần suất tin mới.
- Chất lượng và độ đa dạng.
- Mức độ chuyên biệt của truy vấn.
- Khả năng thay thế khi một tin hết hạn.

Không để một ngưỡng số lượng thay thế đánh giá chất lượng thực tế.

## 7. Quản lý faceted navigation và URL bộ lọc

Faceted navigation giúp người dùng lọc danh sách theo nhiều thuộc tính, nhưng có thể tạo không gian URL gần như vô hạn.

### Ví dụ thuộc tính

- Ngành nghề.
- Địa điểm.
- Mức lương.
- Kinh nghiệm.
- Hình thức làm việc.
- Loại hợp đồng.
- Ngày đăng.
- Chủ đề sự kiện.
- Ngày diễn ra.
- Hình thức trực tiếp hoặc trực tuyến.
- Giá vé.

### Rủi ro

- Nhiều URL có cùng tập kết quả.
- Thứ tự filter tạo URL khác nhau nhưng nội dung giống nhau.
- Tổ hợp filter không có kết quả.
- Crawl bị tiêu tốn vào URL ít giá trị.
- Trang mỏng và trùng lặp được tạo hàng loạt.
- Canonical, robots và pagination phát tín hiệu không nhất quán.

### Chiến lược allowlist

Chọn một số tổ hợp có nhu cầu và nguồn cung đủ để tạo landing page ổn định. Những tổ hợp khác có thể giữ chức năng lọc cho người dùng nhưng không cần index.

### Quy tắc URL

- Chuẩn hóa thứ tự tham số.
- Loại tham số tracking khỏi URL canonical.
- Không tạo nhiều URL cho cùng một tập kết quả.
- Có giới hạn số tổ hợp filter.
- Xử lý trang kết quả rỗng.
- Định nghĩa rõ canonical, robots và crawl policy.

Google có hướng dẫn riêng về [quản lý URL faceted navigation](https://developers.google.com/crawling/docs/faceted-navigation). Cần chọn chiến lược theo cách URL được tạo và giá trị của từng nhóm, không sao chép một rule robots áp dụng cho mọi website.

## 8. Phân trang và khả năng khám phá tin

Listing có nhiều kết quả cần phân trang hoặc cơ chế tải thêm. Công cụ tìm kiếm cần đường dẫn có thể crawl để khám phá các detail pages.

### Nguyên tắc

- Mỗi trang phân trang có URL riêng nếu dùng pagination URL.
- Có liên kết HTML crawlable tới trang tiếp theo và các trang quan trọng.
- Không chỉ dựa vào thao tác JavaScript mà crawler không thể kích hoạt.
- Giữ danh sách kết quả ổn định đủ để người dùng hiểu.
- Không canonical tất cả trang phân trang về trang đầu nếu mỗi trang có nội dung khác nhau.
- Không đưa mọi trang phân trang vào sitemap như thể chúng là landing page độc lập có giá trị.

### Tải thêm và infinite scroll

Có thể dùng “Load more” hoặc infinite scroll cho trải nghiệm, nhưng nên có URL phân trang tương ứng và liên kết crawlable để bot khám phá nội dung sâu hơn. Đảm bảo nội dung cần thiết có thể truy cập qua HTML hoặc rendering đáng tin cậy.

### Tránh phân trang vô hạn

Khi kết quả được sắp xếp theo thời gian hoặc thay đổi liên tục, cần xác định cách xử lý trang sâu, trang cũ và kết quả không còn tồn tại.

## 9. Tối ưu nội dung listing page

Một listing page không nên chỉ là tiêu đề và một dãy liên kết. Nó cần giúp người dùng hiểu phạm vi danh sách và chọn kết quả phù hợp.

### Các thành phần hữu ích

- Title phản ánh nhóm tin.
- H1 rõ ràng.
- Đoạn giới thiệu ngắn, có thông tin riêng.
- Số lượng tin hoặc trạng thái cập nhật nếu đáng tin.
- Bộ lọc dễ sử dụng.
- Tóm tắt thuộc tính quan trọng.
- Liên kết tới category/location/topic liên quan.
- Pagination và điều hướng rõ.
- Thông báo khi không có kết quả.
- Gợi ý danh sách thay thế phù hợp.

### Nội dung riêng có ý nghĩa

Ví dụ landing page việc làm tại một thành phố có thể giải thích phạm vi địa điểm, ngành nghề phổ biến, hình thức làm việc và cách lọc. Nội dung cần phản ánh dữ liệu thực, không tạo đoạn văn thay tên thành phố tự động mà không có thông tin hữu ích.

### Tránh doorway pages

Không tạo hàng loạt trang gần giống nhau chỉ thay địa danh hoặc từ khóa rồi đưa tất cả về cùng một tập kết quả. Mỗi landing page cần có giá trị thực tế và phục vụ nhu cầu cụ thể.

## 10. Thiết kế trang chi tiết tin tuyển dụng

Trang chi tiết là nơi ứng viên đánh giá cơ hội và quyết định có ứng tuyển hay không.

### Thông tin nên có

- Chức danh công việc.
- Nhà tuyển dụng xác thực.
- Địa điểm làm việc.
- Hình thức làm việc.
- Loại hợp đồng.
- Mức lương hoặc cách ghi rõ nếu không công bố.
- Mô tả trách nhiệm.
- Kỹ năng và yêu cầu.
- Kinh nghiệm, học vấn nếu cần.
- Thời gian làm việc.
- Ngày đăng.
- Hạn nhận hồ sơ.
- Trạng thái tuyển dụng.
- Cách ứng tuyển và liên kết hoạt động.

### Chất lượng và độ tin cậy

- Nội dung phải đại diện cho vị trí thực.
- Không sao chép một mô tả chung cho hàng loạt vị trí.
- Không tạo tin không có nhà tuyển dụng hoặc nguồn xác thực.
- Không đưa mức lương, địa điểm hoặc hình thức remote sai thực tế.
- Không yêu cầu ứng viên trả phí để ứng tuyển.
- Không để form ứng tuyển dẫn tới vị trí đã đóng.

### Trải nghiệm

- Thông tin quan trọng dễ thấy trên mobile.
- Nút ứng tuyển rõ ràng.
- Form ngắn và có phản hồi.
- Thông tin nhà tuyển dụng minh bạch.
- Có liên kết tới việc làm tương tự.
- Có trạng thái rõ nếu tin không còn nhận hồ sơ.

## 11. JobPosting structured data trên trang tuyển dụng

Structured data có thể giúp Google hiểu nội dung tin tuyển dụng và xem xét hiển thị trong trải nghiệm việc làm. Nó không bảo đảm trang sẽ xuất hiện dưới dạng rich result.

### Đặt đúng loại trang

JobPosting chỉ nên xuất hiện trên trang chi tiết dành riêng cho một vị trí tuyển dụng. Không đặt JobPosting cho từng công việc trên trang danh sách có nhiều tin. Trang listing có thể dùng cấu trúc danh sách phù hợp nếu có giá trị, nhưng không được đánh dấu nó như một trang chi tiết của một công việc.

### Các thuộc tính quan trọng

Tùy loại tin và yêu cầu hiện hành, cần xem xét:
- title.
- description.
- datePosted.
- validThrough khi có hạn tuyển dụng.
- hiringOrganization.
- jobLocation.
- employmentType.
- baseSalary nếu dữ liệu chính xác và đủ điều kiện.
- jobLocationType và applicantLocationRequirements cho công việc hoàn toàn từ xa theo yêu cầu của Google.

### Đồng nhất giữa markup và nội dung

- Chức danh trong markup phải khớp nội dung hiển thị.
- Địa điểm phải là địa điểm thực.
- Mức lương phải phản ánh tin tuyển dụng.
- Ngày đăng và ngày hết hạn phải đúng.
- Remote chỉ dùng khi công việc thực sự đáp ứng điều kiện remote.
- Không tạo dữ liệu có cấu trúc cho nội dung không hiển thị hoặc không có thật.

Tham khảo [hướng dẫn JobPosting của Google Search Central](https://developers.google.com/search/docs/appearance/structured-data/job-posting) trước khi triển khai.

## 12. Quản lý vòng đời tin tuyển dụng

Tin tuyển dụng thường trải qua các trạng thái: draft, review, active, paused, filled, expired, archived hoặc removed.

### Chuyển trạng thái cần có quy tắc

- Draft → Active: tin đã xác minh và bắt đầu nhận hồ sơ.
- Active → Paused: tạm dừng nhận hồ sơ nhưng có thể mở lại.
- Active → Filled: đã tuyển đủ hoặc không còn nhận hồ sơ.
- Active → Expired: đã tới hạn nhận hồ sơ.
- Filled/Expired → Archived: lưu trữ để quản lý hoặc tham khảo.
- Archived → Removed: không còn giá trị và được xử lý URL.

### Sự kiện kích hoạt

- Hạn ứng tuyển đến.
- Nhà tuyển dụng đóng vị trí.
- Vị trí đã tuyển đủ.
- Nhà tuyển dụng rút tin.
- Tin vi phạm hoặc bị báo cáo.
- Hệ thống không xác minh được tin sau thời gian quy định.
- Tin được gia hạn với xác nhận mới.

### Không tự động gia hạn chỉ để giữ SEO

Gia hạn phải dựa trên xác nhận vị trí vẫn đang tuyển và thông tin còn chính xác. Không cập nhật validThrough hoặc datePosted giả để làm tin có vẻ mới.

## 13. Xử lý tin tuyển dụng hết hạn

Tin đã đóng không được trình bày như một cơ hội đang tuyển. Google yêu cầu xử lý kịp thời các JobPosting không còn nhận hồ sơ; việc giữ tin hết hạn không đúng cách có thể dẫn tới hành động thủ công.

### Các cách xử lý được Google nêu

Với một job posting không còn khả dụng, có thể:
1. Đảm bảo validThrough được điền và nằm trong quá khứ.
2. Gỡ trang để URL trả 404 hoặc 410.
3. Gỡ JobPosting structured data khỏi trang.

Google khuyến nghị dùng Indexing API cho URL tin tuyển dụng để thông báo thay đổi nhanh hơn; sitemap vẫn hữu ích cho phạm vi website nói chung. API này có điều kiện sử dụng riêng và không phải API thông báo index cho mọi loại trang.

### Nếu giữ trang để tham khảo

Nếu tin vẫn có giá trị lịch sử hoặc giúp người dùng hiểu thị trường:
- Hiển thị rõ “Đã đóng” hoặc “Không còn nhận hồ sơ”.
- Gỡ hoặc vô hiệu hóa form/nút ứng tuyển không còn hoạt động.
- Cập nhật validThrough trong quá khứ khi phù hợp.
- Gỡ JobPosting markup nếu chọn phương án đó.
- Không đưa tin vào danh sách “đang tuyển”.
- Liên kết tới vị trí tương tự đang mở.
- Cập nhật sitemap theo trạng thái và policy.
- Kiểm tra nội dung không còn gây hiểu nhầm.

Không giữ một trang 200 chỉ có thông báo “hết hạn” và không có giá trị bổ sung nếu nó tạo ra trải nghiệm trang rỗng hoặc gây nhầm lẫn.

### Nếu xóa trang

- Dùng 404 hoặc 410 khi tin đã bị gỡ và không có trang thay thế tương đương.
- Dùng 301 khi có vị trí thay thế thực sự tương đương và hữu ích.
- Không redirect tất cả tin hết hạn về homepage hoặc trang danh mục chung chỉ để giữ traffic.
- Cập nhật internal links và sitemap.
- Dùng công cụ phù hợp để thông báo thay đổi khi cần.

Hướng dẫn chính thức: [Remove a job posting](https://developers.google.com/search/docs/appearance/structured-data/job-posting#remove-a-job-posting).

## 14. Quyết định giữ, redirect hay gỡ nội dung hết hạn

Không phải mọi trang hết hạn đều cần xử lý giống nhau. Quyết định dựa trên giá trị còn lại, nhu cầu người dùng và sự tồn tại của trang thay thế.

### Ma trận quyết định

| Trạng thái | Giá trị còn lại | Xử lý gợi ý |
|---|---|---|
| Tin tuyển dụng đã đóng | Có giá trị tham khảo | Giữ trang archive, thông báo đã đóng và xử lý JobPosting markup |
| Tin tuyển dụng đã đóng | Không có giá trị, không có thay thế | 404/410 và gỡ khỏi sitemap |
| Tin tuyển dụng được thay bằng vị trí tương đương | Có trang thay thế thật | 301 tới vị trí tương đương |
| Sự kiện đã diễn ra | Có giá trị lịch sử | Giữ archive với ngày và trạng thái thực tế |
| Sự kiện bị hủy | Có giá trị thông báo | Giữ trang, ghi rõ hủy và cập nhật Event status |
| Sự kiện không còn giá trị | Không có nhu cầu hoặc thông tin | Gỡ theo policy, dùng 404/410 nếu phù hợp |
| Nội dung evergreen chỉ cũ | Vẫn đáp ứng intent | Cập nhật, không xóa chỉ vì ngày cũ |
| Nội dung trùng được hợp nhất | Có trang chính thay thế | Hợp nhất và redirect URL cũ phù hợp |

### Câu hỏi trước khi quyết định

- Trang còn backlink hoặc traffic hữu ích không?
- Có truy vấn tìm kiếm lịch sử hoặc nhu cầu tham khảo không?
- Người dùng có cần thông tin sau khi sự kiện kết thúc không?
- Có trang thay thế tương đương không?
- Nội dung có nguy cơ gây hiểu nhầm hoặc thông tin sai không?
- Trang có thể được cập nhật để tạo giá trị thực không?
- Có nghĩa vụ pháp lý hoặc chính sách lưu trữ dữ liệu không?

### Không dùng canonical như công cụ xử lý mọi trang hết hạn

Canonical dành cho các URL trùng hoặc rất tương tự và cần chỉ định phiên bản ưu tiên. Không canonical một tin tuyển dụng cũ sang category chung nếu hai trang không tương đương. Không dùng canonical thay cho việc đóng form, cập nhật trạng thái hoặc trả HTTP status đúng.

## 15. Xử lý sự kiện đã diễn ra, bị hủy hoặc đổi lịch

Sự kiện có vòng đời khác tin tuyển dụng. Một sự kiện đã diễn ra có thể vẫn có giá trị lịch sử, ảnh, video, tài liệu, kết quả hoặc thông tin diễn giả.

### Các trạng thái phổ biến

- Scheduled: dự kiến diễn ra.
- Postponed: hoãn, chưa có ngày mới.
- Rescheduled: đã có lịch mới.
- Cancelled: bị hủy.
- Completed: đã diễn ra.
- Archived: lưu trữ.

### Nội dung cần cập nhật

- Trạng thái hiện tại.
- Ngày và giờ mới nếu thay đổi.
- Địa điểm hoặc hình thức tham dự.
- Chính sách hoàn vé/đăng ký nếu có.
- Liên kết livestream hoặc tài liệu sau sự kiện.
- Thông tin organizer.
- CTA phù hợp với trạng thái.

### Sự kiện đã diễn ra

Có thể giữ trang nếu nó còn hữu ích:
- Tóm tắt nội dung và kết quả.
- Ảnh, video hoặc tài liệu.
- Danh sách diễn giả.
- Thông tin các kỳ tiếp theo.
- Liên kết tới sự kiện tương tự.

Gỡ CTA đăng ký hoặc mua vé đã hết hiệu lực. Không đổi ngày cũ thành ngày tương lai chỉ để tiếp tục xuất hiện như sự kiện sắp diễn ra.

## 16. Event structured data và trạng thái sự kiện

Event structured data giúp mô tả một sự kiện cụ thể. Markup phải phản ánh đúng nội dung hiển thị.

### Thuộc tính thường dùng

- name.
- startDate.
- endDate.
- eventStatus.
- eventAttendanceMode.
- location.
- image.
- description.
- organizer.
- performer.
- offers khi có thông tin vé phù hợp.

Dùng ngày giờ theo ISO 8601 và timezone chính xác. Không lấy thời gian từ timezone máy chủ nếu sự kiện diễn ra ở múi giờ địa phương khác.

### Khi sự kiện bị hủy

Google hướng dẫn cập nhật eventStatus thành EventCancelled và giữ các thông tin nhận diện như startDate và location; không xóa chúng chỉ vì sự kiện bị hủy.

### Khi sự kiện bị hoãn chưa có ngày mới

Dùng EventPostponed; giữ ngày bắt đầu ban đầu cho tới khi có lịch mới và không xóa các thuộc tính nhận diện quan trọng.

### Khi sự kiện được đổi lịch

Dùng EventRescheduled, cập nhật startDate và endDate theo lịch mới; có thể dùng previousStartDate để ghi ngày cũ theo hướng dẫn.

### Khi sự kiện đã kết thúc

Giữ dữ liệu lịch sử đúng thực tế nếu trang còn giá trị. Đánh giá khả năng hiển thị rich result theo điều kiện hiện hành; không giả mạo ngày, trạng thái hoặc offer để làm sự kiện trông như sắp diễn ra.

Tham khảo [Event structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/event).

## 17. Trang danh sách sự kiện và trang chi tiết sự kiện

Listing page có thể hiển thị nhiều sự kiện theo chủ đề, địa điểm hoặc thời gian. Detail page mô tả một sự kiện cụ thể.

### Listing page

Nên có:
- Tên chủ đề hoặc khu vực rõ.
- Thời gian hoặc khoảng thời gian đang lọc.
- Bộ lọc phù hợp.
- Danh sách sự kiện với ngày và trạng thái.
- Liên kết crawlable tới trang chi tiết.
- Thông báo khi không có sự kiện phù hợp.
- Gợi ý sự kiện tương tự hoặc sắp diễn ra.

### Detail page

Nên có:
- Tên và mô tả sự kiện.
- Thời gian, timezone.
- Địa điểm hoặc hình thức trực tuyến.
- Organizer và diễn giả.
- Trạng thái.
- Thông tin đăng ký/vé còn hiệu lực.
- Chính sách thay đổi hoặc hủy.
- Nội dung sau sự kiện nếu có.

### Structured data

Đặt Event markup trên trang đại diện cho một sự kiện cụ thể và đảm bảo dữ liệu trùng khớp nội dung. Không đánh dấu một listing chứa nhiều sự kiện như thể toàn bộ danh sách là một sự kiện duy nhất.

## 18. Quản lý sự kiện định kỳ và chuỗi sự kiện

Một chuỗi sự kiện có thể có nhiều lần tổ chức. Cần phân biệt trang giới thiệu chuỗi và trang cho từng lần diễn ra.

### Mô hình gợi ý

- Series page: mô tả chương trình hoặc chuỗi sự kiện.
- Event instance: một lần diễn ra cụ thể với ngày, giờ và địa điểm.
- Session page: phiên riêng nếu có nhu cầu và nội dung độc lập.
- Archive: các kỳ đã kết thúc.

### Quy tắc URL

Có thể giữ URL series ổn định và tạo URL riêng cho từng kỳ. Không tái sử dụng một URL event instance cho nhiều ngày khác nhau nếu điều đó làm mất lịch sử hoặc khiến structured data mâu thuẫn.

### Tránh nội dung trùng

Mỗi kỳ nên có thông tin riêng: diễn giả, agenda, địa điểm, ngày, tài liệu hoặc kết quả. Nếu chỉ thay năm nhưng toàn bộ nội dung giống nhau, cân nhắc hợp nhất hoặc dùng series page làm trang chính.

## 19. Xử lý trang rỗng và danh sách không còn kết quả

Trang listing rỗng có thể xuất hiện khi tin hết hạn, filter quá hẹp hoặc nguồn dữ liệu bị lỗi.

### Phân biệt các trường hợp

- Không có kết quả tạm thời.
- Không có kết quả lâu dài.
- Filter không hợp lệ.
- API hoặc database lỗi.
- Thị trường không còn cung cấp dịch vụ.
- Trang category đã bị ngừng.

### Cách xử lý

- Hiển thị thông báo rõ ràng.
- Gợi ý filter rộng hơn hoặc nhóm liên quan.
- Giữ status 200 khi trang vẫn là một chức năng hợp lệ và có nội dung hữu ích.
- Tránh tạo trang 200 chỉ có tiêu đề và không có kết quả, dễ bị xem là soft 404.
- Nếu landing page không còn tồn tại và không có giá trị thay thế, cân nhắc 404/410.
- Nếu chuyển sang landing page tương đương, dùng redirect phù hợp.

Không tự động redirect mọi trang rỗng về trang chủ. Hãy giữ trải nghiệm và ý nghĩa URL nhất quán.

## 20. Internal linking cho listing và detail pages

Internal links giúp người dùng và crawler khám phá category, location, topic và tin chi tiết.

### Cấu trúc liên kết

- Homepage → category chính.
- Category → subcategory.
- Location → listing theo khu vực.
- Listing → detail pages.
- Detail → employer/organizer, category và listing liên quan.
- Archive → kỳ sự kiện mới hoặc nội dung liên quan.
- Related listings → các lựa chọn tương tự nhưng thực sự liên quan.

### Quy tắc

- Dùng anchor mô tả nội dung đích.
- Dùng liên kết HTML có URL thật.
- Không tạo hàng nghìn liên kết sitewide không có ngữ cảnh.
- Không để tin active bị orphan.
- Không giữ liên kết tới URL đã xóa hoặc redirect nhiều bước.
- Cập nhật internal links khi tin hết hạn hoặc được thay thế.

### Link equity và mức ưu tiên

Trang category quan trọng nên được liên kết từ cấu trúc điều hướng phù hợp. Không cần mọi detail page đều nhận số lượng link như nhau; ưu tiên khả năng khám phá, độ liên quan và giá trị người dùng.

## 21. Sitemap và thông báo thay đổi vòng đời

Sitemap nên phản ánh các URL canonical, đủ điều kiện index và có giá trị theo policy của website.

### Sitemap cho listing website

Có thể tách theo:
- Job detail pages đang hoạt động.
- Event detail pages phù hợp.
- Category/location landing pages.
- Content archive nếu có giá trị.
- Locale hoặc market.

### Quy tắc quản lý

- Không đưa URL noindex hoặc URL lỗi vào sitemap.
- Loại URL redirect và URL đã xóa.
- Cập nhật lastmod khi nội dung quan trọng thực sự thay đổi.
- Không cập nhật lastmod chỉ để tạo tín hiệu giả.
- Kiểm tra sitemap sau khi job/event chuyển trạng thái.
- Đảm bảo sitemap index và các sitemap con hoạt động.

### Indexing API

Với tin tuyển dụng đủ điều kiện, Google khuyến nghị Indexing API để thông báo URL mới, cập nhật hoặc gỡ bỏ. API này có quy trình xác thực, quota và điều kiện sử dụng; không dùng nó như API lập chỉ mục chung cho mọi listing hoặc event. Sitemap vẫn có vai trò bao phủ website.

## 22. Xử lý redirect, 404 và 410 cho nội dung hết hạn

HTTP status cần phản ánh trạng thái thật của URL.

### Khi dùng 301

- URL đã chuyển vĩnh viễn sang nội dung tương đương.
- Tin được thay bằng vị trí thực sự cùng mục tiêu.
- Sự kiện được hợp nhất vào trang series hoặc archive phù hợp.
- Một category cũ được thay bằng taxonomy mới có cùng intent.

### Khi dùng 404 hoặc 410

- Nội dung đã bị gỡ và không có thay thế phù hợp.
- Tin vi phạm hoặc bị gỡ vĩnh viễn.
- Trang không còn được cung cấp.
- URL không hợp lệ hoặc không tồn tại.

410 thể hiện nội dung đã bị gỡ có chủ đích; 404 thể hiện không tìm thấy. Cả hai đều có thể được công cụ tìm kiếm xử lý theo thời gian.

### Tránh soft 404

Không trả 200 cho trang chỉ có thông báo “tin không còn tồn tại” mà không có nội dung hữu ích. Không redirect mọi URL hết hạn về homepage. Không giữ trang lỗi dưới dạng một listing trống chỉ để tránh status 404.

## 23. Thiết kế CMS và automation cho vòng đời tin đăng

Quy trình thủ công dễ bỏ sót khi số lượng tin lớn. CMS nên có trạng thái, lịch chạy và hành động tự động có thể kiểm soát.

### Các trường dữ liệu nên có

- Record ID.
- Canonical URL.
- Content type.
- Publication status.
- Business status.
- Published date.
- Expiration date.
- Last verified date.
- Owner/source.
- Replacement URL nếu có.
- Archive policy.
- Structured data state.
- Sitemap eligibility.

### Automation có thể thực hiện

- Đổi trạng thái khi tới hạn.
- Gỡ CTA ứng tuyển/đăng ký.
- Cập nhật structured data.
- Loại URL khỏi active listing.
- Cập nhật sitemap.
- Tạo tác vụ kiểm tra hoặc thông báo owner.
- Gửi Indexing API request cho job URL đủ điều kiện.
- Tạo redirect nếu đã có mapping được phê duyệt.

### Không tự động xóa không kiểm tra

Automation nên phân biệt expired, filled, cancelled và temporarily unavailable. Trước khi xóa hoặc redirect, cần kiểm tra giá trị còn lại và chính sách lưu trữ. Lưu log về hành động tự động và cho phép người có quyền review các trường hợp ngoại lệ.

## 24. Quản lý chất lượng nguồn tin và nội dung do bên thứ ba cung cấp

Listing website có thể nhận dữ liệu từ nhà tuyển dụng, organizer, feed đối tác hoặc người dùng. Chất lượng đầu vào ảnh hưởng tới độ tin cậy và hiệu suất tìm kiếm.

### Kiểm soát dữ liệu

- Xác minh danh tính nhà tuyển dụng/organizer khi phù hợp.
- Kiểm tra trường bắt buộc.
- Chuẩn hóa địa điểm và taxonomy.
- Phát hiện tin trùng.
- Kiểm tra URL ứng tuyển/đăng ký.
- Xác minh ngày và timezone.
- Phát hiện nội dung spam hoặc quảng cáo giả dạng tin.
- Theo dõi nguồn dữ liệu và thời điểm cập nhật.

### Duplicate listings

Một vị trí có thể được đăng nhiều lần bởi nhiều nguồn. Cần xác định:
- Bản ghi gốc.
- Bản ghi phân phối lại.
- Nhà tuyển dụng thực tế.
- URL chính được chọn.
- Quan hệ canonical hoặc redirect khi phù hợp.
- Quy tắc gỡ bản sao.

Không gộp hai tin chỉ vì title giống nhau; địa điểm, cấp bậc, loại hợp đồng và nhà tuyển dụng có thể khác.

### Nội dung do đối tác đồng bộ

Đặt SLA cập nhật cho status, salary, availability và expiration. Nếu feed lỗi, tránh tự động kéo dài thời hạn hoặc giữ trạng thái active vô hạn.

## 25. Tránh thin content và programmatic doorway pages

Programmatic SEO có thể hữu ích khi taxonomy và nguồn tin đủ phong phú. Nó trở thành rủi ro khi tạo hàng loạt trang không có giá trị độc lập.

### Dấu hiệu trang mỏng

- Chỉ thay tên thành phố hoặc ngành nghề.
- Danh sách rỗng hoặc có rất ít kết quả kéo dài.
- Đoạn giới thiệu tự động nhưng không cung cấp thông tin.
- Nội dung trùng giữa nhiều trang.
- Không có dữ liệu cập nhật hoặc nguồn tin xác thực.
- Người dùng không thể thực hiện hành động hữu ích.

### Kiểm soát chất lượng

- Chỉ index landing pages đã qua điều kiện chất lượng.
- Có ngưỡng nguồn cung và freshness.
- Có nội dung riêng dựa trên dữ liệu thật.
- Có liên kết và điều hướng hợp lý.
- Đánh giá lại khi nguồn cung giảm.
- Gộp hoặc loại các trang không còn phục vụ nhu cầu.

Không đặt mục tiêu index tất cả URL mà CMS có thể tạo.

## 26. Tối ưu trải nghiệm người dùng và chuyển đổi

SEO đưa người dùng tới listing hoặc detail page; trải nghiệm cần giúp họ hoàn thành mục tiêu.

### Với website tuyển dụng

- Bộ lọc dễ hiểu.
- Mức lương và địa điểm rõ.
- Nút ứng tuyển hoạt động.
- Form tương thích mobile.
- Không yêu cầu đăng nhập trước khi đọc thông tin cần thiết nếu điều đó gây cản trở.
- Hiển thị trạng thái tin.
- Có cảnh báo khi tin đã đóng.

### Với website sự kiện

- Ngày giờ và timezone rõ.
- Địa điểm hoặc cách tham dự trực tuyến.
- Trạng thái hủy/hoãn/đổi lịch nổi bật.
- Thông tin vé và hoàn vé chính xác.
- Đăng ký hoặc mua vé dễ thực hiện.
- Nội dung sau sự kiện dễ tìm.

### Tránh dark patterns

Không ẩn trạng thái hết hạn, không giả khan hiếm, không dùng CTA gây hiểu nhầm và không để thông tin structured data khác với nội dung người dùng thấy.

## 27. Đo lường hiệu suất SEO cho listing website

Không chỉ theo dõi clicks tổng. Cần đo theo loại trang, trạng thái tin và thị trường.

### Search performance

- Impressions và clicks của listing pages.
- Impressions và clicks của detail pages.
- CTR theo query, page và device.
- Average position theo nhóm truy vấn.
- Branded/non-branded.
- Search appearance khi có.

### Funnel tuyển dụng

- Listing impressions/clicks.
- Listing visits.
- Detail page views.
- Apply clicks.
- Application starts.
- Completed applications.
- Qualified applications nếu có dữ liệu.

### Funnel sự kiện

- Listing visits.
- Event detail views.
- Registration/ticket clicks.
- Checkout starts.
- Completed registrations.
- Attendance hoặc post-event engagement.

### Chất lượng listing

- Tỷ lệ tin active có dữ liệu đầy đủ.
- Tỷ lệ expired listings còn xuất hiện trong active feed.
- Thời gian từ status change tới cập nhật trang.
- Tỷ lệ URL indexable theo trạng thái.
- Tỷ lệ URL có structured data đúng.
- Tỷ lệ listing rỗng.
- Tỷ lệ duplicate records.

Không coi mọi lượt click hoặc impression là chuyển đổi có giá trị. Nối với CRM hoặc hệ thống ứng tuyển/đăng ký để hiểu chất lượng kết quả.

## 28. Giám sát crawl, index và structured data

Listing website cần theo dõi các chỉ số kỹ thuật theo template và trạng thái.

### Crawl/index

- URL active được phát hiện.
- URL active được crawl.
- URL indexable và canonical đúng.
- URL expired còn trong active sitemap.
- URL filter không được phép crawl.
- Status code distribution.
- Crawl requests theo template.
- Internal link depth.
- Rendered content availability.

### Structured data

- JobPosting chỉ có trên detail pages.
- JobPosting fields phản ánh dữ liệu thật.
- validThrough được cập nhật khi có hạn.
- Job đã đóng được xử lý kịp thời.
- Event status khớp trạng thái thực tế.
- startDate, endDate, timezone và location chính xác.
- Không có markup cho dữ liệu không hiển thị.
- Không có lỗi template lặp trên toàn bộ URL.

### Theo dõi cohort

Tạo cohort URL theo:
- Tháng xuất bản.
- Template version.
- Market.
- Trạng thái.
- Nguồn dữ liệu.
- Loại tin.

Cohort giúp biết vấn đề chỉ xảy ra với tin mới, một phiên bản template hoặc một nguồn feed cụ thể.

## 29. Ví dụ thực hành: xử lý một tin tuyển dụng hết hạn

Giả sử website có tin tuyển dụng Data Analyst tại TP.HCM, đăng ngày 1/5, hạn nhận hồ sơ ngày 31/5. Ngày 2/6, nhà tuyển dụng xác nhận đã tuyển đủ.

### Dữ kiện cần cập nhật

- Job status: filled.
- Application status: closed.
- validThrough: ngày hết hạn đã qua nếu có hạn tuyển dụng.
- Apply URL/form: không còn nhận hồ sơ.
- Active listing: loại tin khỏi danh sách đang tuyển.
- Sitemap: xử lý theo policy URL archive.
- Structured data: xử lý JobPosting theo hướng dẫn dành cho job không còn mở.
- Related jobs: gợi ý vị trí tương tự đang active.

### Chọn cách xử lý URL

**Phương án A — Giữ archive:** nếu trang có mô tả hữu ích, backlink hoặc giá trị tham khảo. Hiển thị trạng thái đã tuyển đủ, không nhận hồ sơ, xử lý validThrough và JobPosting markup phù hợp.

**Phương án B — Gỡ trang:** nếu nội dung không còn giá trị và không có trang thay thế tương đương. Trả 404/410, loại khỏi sitemap và cập nhật internal links.

**Phương án C — Redirect:** chỉ khi có vị trí thay thế thực sự tương đương, không redirect sang một trang chung chỉ để giữ traffic.

### Kiểm tra sau xử lý

- Trang không còn xuất hiện trong active listing.
- CTA ứng tuyển không còn hoạt động.
- Structured data không mô tả tin như đang mở.
- Status code và sitemap đúng với phương án.
- Indexing API được dùng nếu URL đủ điều kiện và quy trình yêu cầu.
- Dashboard không còn ghi nhận tin đã đóng là active.

## 30. Ví dụ thực hành: sự kiện bị hoãn và sau đó đổi lịch

Giả sử hội thảo Data Platform Summit dự kiến diễn ra ngày 10/8 tại Hà Nội. Organizer thông báo hoãn nhưng chưa có ngày mới; sau đó xác nhận lịch mới là 15/9.

### Khi hoãn chưa có ngày mới

- Cập nhật nội dung nổi bật “Sự kiện đã hoãn”.
- Dừng bán vé hoặc cập nhật chính sách theo organizer.
- Cập nhật Event eventStatus thành EventPostponed.
- Giữ startDate ban đầu trong dữ liệu nhận diện cho tới khi có lịch mới.
- Giữ location và các thuộc tính nhận diện phù hợp.
- Không xóa trang nếu người dùng cần thông báo.

### Khi đã có lịch mới

- Cập nhật nội dung với ngày mới.
- Cập nhật startDate và endDate.
- Dùng EventRescheduled.
- Có thể ghi previousStartDate.
- Cập nhật vé, đăng ký, timezone và thông tin organizer.
- Kiểm tra Event structured data và nội dung hiển thị.

### Sau khi sự kiện kết thúc

- Gỡ CTA đăng ký đã hết hạn.
- Hiển thị trạng thái đã diễn ra.
- Giữ recap, video hoặc tài liệu nếu có giá trị.
- Đánh giá việc duy trì Event markup theo nội dung và điều kiện hiện hành.
- Liên kết tới sự kiện tiếp theo hoặc archive series.

## 31. Ví dụ SQL quản lý listing theo trạng thái và thời hạn

Ví dụ dưới đây giả định có bảng listing_records với một dòng cho mỗi bản ghi tin, cùng các trường trạng thái và thời gian. Tên bảng/cột cần thay theo schema thực tế.

~~~sql
-- BigQuery Standard SQL: identify stale active listings
WITH listing_health AS (
  SELECT
    listing_id,
    canonical_url,
    listing_type,
    market,
    business_status,
    published_at,
    updated_at,
    valid_through,
    last_verified_at,
    CASE
      WHEN business_status = 'active'
       AND valid_through IS NOT NULL
       AND valid_through < CURRENT_TIMESTAMP()
        THEN 'active_but_past_expiry'
      WHEN business_status = 'active'
       AND (last_verified_at IS NULL
         OR last_verified_at < TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY))
        THEN 'active_but_not_recently_verified'
      WHEN business_status IN ('filled', 'expired', 'cancelled')
        THEN 'closed_or_expired'
      ELSE 'review'
    END AS review_state
  FROM listing_records
)
SELECT
  listing_type,
  market,
  review_state,
  COUNT(*) AS listing_count
FROM listing_health
GROUP BY listing_type, market, review_state
ORDER BY listing_type, market, review_state;
~~~

### Lưu ý khi vận hành

- valid_through phải dùng kiểu thời gian phù hợp và timezone đã thống nhất.
- Job và event có quy tắc trạng thái khác nhau.
- last_verified_at cần phản ánh lần xác minh thực tế, không phải lần cron chạy.
- Không tự động xóa mọi bản ghi thuộc closed_or_expired.
- active_but_past_expiry là hàng đợi cần xử lý, không phải lệnh xóa.
- Trước khi chạy automation, kiểm tra các ngoại lệ và mapping thay thế.

## 32. Quy trình vận hành và runbook cho listing lifecycle

Một quy trình tốt cần nối CMS, dữ liệu nguồn, SEO, engineering và business.

### Khi tạo tin mới

1. Xác minh nguồn và quyền đăng.
2. Kiểm tra dữ liệu bắt buộc.
3. Chuẩn hóa taxonomy, market và địa điểm.
4. Tạo URL ổn định.
5. Kiểm tra nội dung và CTA.
6. Sinh structured data đúng loại trang.
7. Đưa URL vào active listing và sitemap theo policy.
8. Theo dõi crawl/index và hiệu suất.

### Khi tin thay đổi

1. Nhận trạng thái mới từ nguồn có thẩm quyền.
2. Ghi timestamp và actor.
3. Cập nhật nội dung và structured data.
4. Cập nhật CTA và active listing.
5. Cập nhật sitemap hoặc thông báo qua API phù hợp.
6. Kiểm tra URL live.
7. Ghi log và theo dõi kết quả.

### Khi tin hết hạn hoặc sự kiện kết thúc

1. Xác minh trạng thái với employer/organizer.
2. Chọn archive, redirect hoặc remove theo policy.
3. Gỡ CTA không còn hiệu lực.
4. Cập nhật structured data.
5. Xử lý sitemap và internal links.
6. Dùng HTTP status phù hợp.
7. Kiểm tra Search Console và monitoring.
8. Lưu lịch sử để audit.

### Owner

- Data/business owner: xác nhận trạng thái thật.
- Content owner: nội dung hiển thị.
- SEO owner: indexability, URL và structured data policy.
- Engineering/platform: automation, template và routing.
- Operations: theo dõi hàng đợi và incident.

## 33. Những sai lầm thường gặp khi SEO listing website

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Index mọi filter combination | Crawl waste và nội dung trùng | Allowlist landing pages có giá trị |
| Không phân biệt listing và detail | Structured data sai loại trang | JobPosting/Event đúng trang chi tiết |
| Giữ job đã đóng như đang tuyển | Gây hiểu nhầm và vi phạm hướng dẫn | Đóng tin, cập nhật markup và CTA |
| Tự động gia hạn mọi tin | Dữ liệu cũ và thiếu tin cậy | Xác minh với nguồn |
| Xóa mọi trang hết hạn | Mất archive, backlink và giá trị tham khảo | Đánh giá giá trị trước khi gỡ |
| Redirect mọi URL về homepage | Đích không tương đương | Chỉ redirect tới trang thay thế phù hợp |
| Giữ trang 200 rỗng | Soft 404 và trải nghiệm kém | Cải thiện, archive hoặc trả status phù hợp |
| Dùng canonical để thay thế việc đóng tin | Tín hiệu sai mục đích | Quản lý lifecycle và HTTP status |
| Không cập nhật eventStatus | Hiển thị thông tin sự kiện sai | Cập nhật trạng thái đúng |
| Đổi ngày sự kiện để làm mới rich result | Structured data sai sự thật | Giữ lịch sử và ngày thực |
| Không kiểm soát timezone | Sai lịch và thời hạn | Lưu timezone rõ |
| Chỉ dùng sitemap để thông báo job expiry | Cập nhật có thể chậm | Dùng Indexing API khi đủ điều kiện |
| Không kiểm tra nguồn feed | Tin sai hoặc trùng | Data validation và verification SLA |
| Tạo hàng loạt trang địa danh mỏng | Doorway/thin pages | Chỉ index landing page có giá trị |
| Không theo dõi URL sâu | Detail pages khó được khám phá | Pagination và internal links crawlable |

## 34. Checklist nghiệm thu SEO cho website tuyển dụng và sự kiện

### Kiến trúc và listing

- [ ] Phân biệt listing page, detail page và internal search.
- [ ] Taxonomy có định nghĩa và owner.
- [ ] URL chính ổn định.
- [ ] Listing indexable có nhu cầu và nguồn cung đủ.
- [ ] Filter/facet có allowlist và crawl policy.
- [ ] Pagination có liên kết crawlable.
- [ ] Listing rỗng có xử lý rõ.
- [ ] Internal links tới detail pages hoạt động.

### Job postings

- [ ] Job detail có dữ liệu đầy đủ và xác thực.
- [ ] JobPosting markup chỉ nằm trên trang chi tiết một tin.
- [ ] Markup khớp nội dung hiển thị.
- [ ] datePosted và validThrough đúng.
- [ ] Remote và applicant location được khai báo đúng khi áp dụng.
- [ ] Job đã đóng không còn nhận hồ sơ.
- [ ] Job hết hạn được xử lý theo hướng dẫn hiện hành.
- [ ] Indexing API chỉ dùng cho URL đủ điều kiện.
- [ ] Tin archive không xuất hiện như active listing.

### Events

- [ ] Event detail mô tả một sự kiện cụ thể.
- [ ] startDate, endDate và timezone chính xác.
- [ ] Organizer, location và offers đúng thực tế.
- [ ] Cancelled/Postponed/Rescheduled được cập nhật đúng.
- [ ] Không xóa thuộc tính nhận diện quan trọng khi đổi trạng thái.
- [ ] Event đã diễn ra không còn CTA hết hiệu lực.
- [ ] Archive còn giá trị cho người dùng.

### Expired content và vận hành

- [ ] Có trạng thái và thời hạn trong CMS.
- [ ] Có owner xác minh dữ liệu.
- [ ] Có quyết định archive/redirect/404/410.
- [ ] Không redirect hàng loạt về homepage.
- [ ] Sitemap loại URL không phù hợp.
- [ ] Automation có log và xử lý ngoại lệ.
- [ ] Có dashboard expired/stale listings.
- [ ] Có kiểm tra structured data sau thay đổi.
- [ ] Có runbook và lịch rà soát.

## Kết luận

SEO cho website tuyển dụng và sự kiện phụ thuộc vào việc quản lý tốt quan hệ giữa listing page, detail page, taxonomy, bộ lọc và vòng đời dữ liệu. Hãy chỉ index những landing page có nhu cầu và giá trị thực, giữ URL ổn định, bảo đảm pagination và internal links giúp crawler khám phá tin, đồng thời kiểm soát faceted navigation để tránh tạo không gian URL không giới hạn.

Mỗi tin tuyển dụng và sự kiện cần có trạng thái, mốc thời gian, nguồn xác minh và quy trình cập nhật. JobPosting phải đặt trên trang chi tiết một vị trí; tin đã đóng cần được xử lý kịp thời bằng cách cập nhật hạn, gỡ markup hoặc gỡ trang theo hướng dẫn hiện hành. Event markup phải phản ánh đúng việc sự kiện được lên lịch, hoãn, đổi lịch, hủy hoặc đã diễn ra. Với nội dung hết hạn, quyết định giữ archive, redirect hay trả 404/410 dựa trên giá trị còn lại và mức độ tương đương của trang thay thế. Kết hợp CMS automation, sitemap, API phù hợp, monitoring và owner rõ ràng để dữ liệu trên website luôn đúng với thực tế và phục vụ người tìm kiếm.
