# Kiểm thử SEO trong CI và quy trình nghiệm thu phát hành

Một thay đổi trong CMS có thể ảnh hưởng đồng thời hàng nghìn URL: chỉnh template có thể làm mất title hoặc canonical, cập nhật component điều hướng có thể làm hỏng internal links, thay đổi cấu hình publish có thể đưa trang nháp vào sitemap, còn một release frontend có thể khiến nội dung chỉ hiển thị sau JavaScript nhưng không có trong HTML ban đầu. Nếu chỉ kiểm tra thủ công vài trang sau khi phát hành, nhiều lỗi SEO có thể tồn tại đủ lâu để ảnh hưởng crawl, index, traffic và chuyển đổi.

Kiểm thử SEO trong Continuous Integration (CI) đưa các quy tắc quan trọng vào quy trình phát triển. Mỗi pull request, lần build hoặc release có thể tự kiểm tra HTML, metadata, canonical, robots directives, redirect, sitemap, hreflang, structured data, liên kết nội bộ, khả năng render và hiệu năng. Quy trình nghiệm thu phát hành bổ sung việc xác minh trên staging và production, đối chiếu kết quả với baseline, lưu bằng chứng và có phương án xử lý khi xuất hiện regression.

Không có một bộ test duy nhất bảo đảm thứ hạng hoặc traffic. CI có thể xác nhận website phát ra tín hiệu kỹ thuật đúng theo hợp đồng đã định, nhưng không thể chứng minh Google sẽ index mọi URL, hiển thị rich result hoặc xếp hạng ở một vị trí cụ thể. Vì vậy, cần kết hợp test tự động với kiểm tra nội dung, Search Console, dữ liệu người dùng và giám sát sau deploy.

## 1. Vì sao CMS cần kiểm thử SEO tự động?

CMS thường tạo ra nhiều trang từ một số ít template và content type. Một lỗi trong template có thể lan rộng hơn lỗi ở một bài viết riêng lẻ.

Ví dụ:
- Một thay đổi ở component Head làm canonical của toàn bộ trang sản phẩm trỏ về homepage.
- Một bản cập nhật plugin SEO thêm noindex vào mọi trang category.
- Một thay đổi route làm URL cũ trả 404 thay vì redirect.
- Một content migration ghi đè title bằng tên website trên hàng nghìn trang.
- Một component JavaScript thay liên kết HTML bằng thao tác click, làm giảm khả năng khám phá URL.
- Một cấu hình staging bị đưa lên production và chặn index bằng robots hoặc noindex.
- Một lần publish sitemap đưa cả URL preview, filter và trang nháp vào danh sách URL cần crawl.

Những lỗi này thường có thể được phát hiện trước khi release bằng kiểm thử phù hợp.

### 1.1. Lợi ích của CI cho SEO

- Phát hiện regression ngay trong pull request.
- Kiểm tra nhất quán giữa nhiều content type và template.
- Giảm phụ thuộc vào việc kiểm tra thủ công từng URL.
- Lưu lại bằng chứng pass/fail theo build và commit.
- Phát hiện thay đổi ngoài dự kiến trong sitemap, robots, canonical hoặc redirect.
- Giúp SEO, content, developer và QA cùng dùng một bộ tiêu chí.
- Giảm thời gian khắc phục vì lỗi được phát hiện gần thời điểm tạo ra.

### 1.2. CI không thay thế đánh giá chuyên môn

Một trang có title, H1 và canonical hợp lệ về mặt cú pháp vẫn có thể không đáp ứng search intent. Một trang có structured data đúng schema vẫn có thể không đủ điều kiện hiển thị rich result. Một điểm Lighthouse cao không đảm bảo trải nghiệm thực tế tốt trên mọi thiết bị.

Tự động hóa những gì có thể kiểm tra khách quan; giữ lại bước đánh giá biên tập, ý định tìm kiếm, chất lượng nội dung và kết quả kinh doanh.

## 2. Phạm vi kiểm thử SEO trong CMS

Nên chia kiểm thử thành các lớp có mục tiêu rõ ràng.

| Lớp kiểm thử | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Content/schema validation | Dữ liệu CMS có hợp lệ và đủ trường bắt buộc không? | Slug, title, locale, publish status |
| Static HTML/metadata | HTML phát ra có các tín hiệu SEO đúng không? | Title, description, H1, canonical |
| HTTP/technical | URL và response header có đúng không? | Status code, redirect, X-Robots-Tag |
| Rendered page | Nội dung sau JavaScript có đầy đủ và truy cập được không? | Rendered text, links, images |
| Integration | CMS, router, sitemap, localization và schema có phối hợp đúng không? | Publish/unpublish, hreflang |
| Crawl/site audit | Các URL liên kết với nhau có tạo lỗi diện rộng không? | Broken links, orphan pages, duplicate |
| Performance/accessibility | Template có đáp ứng ngân sách hiệu năng và cấu trúc sử dụng không? | Core Web Vitals, image sizing |
| Release acceptance | Bản production đã hoạt động đúng sau deploy chưa? | Smoke tests, GSC, logs, analytics |

### 2.1. Kiểm tra theo template và content type

Không nên chỉ test homepage. Tối thiểu cần có mẫu cho từng loại trang:
- Homepage.
- Category hoặc listing page.
- Product/service detail.
- Article/blog post.
- Landing page.
- Author/profile nếu được index.
- Search result nội bộ.
- Paginated listing.
- Local page.
- Multilingual page.
- PDF hoặc media landing page nếu có vai trò tìm kiếm.

Một template có thể được dùng bởi hàng nghìn URL. Test đại diện template giúp phát hiện lỗi lan rộng, nhưng vẫn cần kiểm tra dữ liệu thật và các ngoại lệ theo URL.

### 2.2. Phân biệt kiểm thử đơn vị và kiểm thử toàn site

Unit test kiểm tra hàm hoặc component riêng lẻ, chẳng hạn hàm tạo canonical từ route. Integration test xác nhận CMS, router và template tạo ra kết quả đúng khi kết hợp. Crawl test kiểm tra nhiều URL cùng lúc để tìm lỗi liên kết, duplicate và indexability.

Một test unit pass không chứng minh site crawl được. Một crawl sample pass cũng không chứng minh mọi URL đều đúng. Cần nhiều lớp với phạm vi tương ứng.

## 3. Xây dựng SEO contract cho CMS

SEO contract là tập quy tắc đầu ra mà CMS phải tuân thủ. Nó giúp đội ngũ thống nhất một trang hợp lệ cần có những thành phần nào và điều kiện nào được phép thay đổi.

### 3.1. Hợp đồng dữ liệu nội dung

Ví dụ các trường thường cần:
- Slug ổn định và hợp lệ.
- Content type.
- Locale hoặc language.
- Publish status.
- SEO title hoặc quy tắc fallback.
- Meta description hoặc quy tắc fallback.
- Canonical override nếu được cho phép.
- Robots directive nếu có nhu cầu đặc biệt.
- Hình ảnh đại diện và alt text phù hợp.
- Nội dung chính.
- Ngày xuất bản và ngày cập nhật.
- Quan hệ bản dịch nếu là trang đa ngôn ngữ.
- Structured data fields khi loại nội dung hỗ trợ.

Không phải mọi trường đều bắt buộc với mọi content type. Ví dụ, một trang tìm kiếm nội bộ có thể cần noindex; một trang tài liệu có thể không có meta description riêng; một trang category có thể sinh title từ tên category và brand.

### 3.2. Quy tắc fallback cần minh bạch

Nếu SEO title trống, CMS có thể:
- Sinh từ tên nội dung và brand.
- Dùng template theo content type.
- Báo lỗi nếu trường bắt buộc chưa được điền.

Không nên để title rỗng hoặc dùng cùng một fallback chung cho mọi URL mà không có chủ đích. Test phải kiểm tra kết quả cuối cùng được render, không chỉ kiểm tra field trong database.

### 3.3. Quy tắc override phải có giới hạn

Cho phép biên tập viên override canonical hoặc robots có thể cần thiết, nhưng đây là trường nhạy cảm. Nên:
- Giới hạn quyền chỉnh sửa.
- Validate URL và directive.
- Ghi audit trail.
- Hiển thị cảnh báo khi bật noindex trên trang quan trọng.
- Có test cho các trường hợp override.
- Yêu cầu review bổ sung với thay đổi ảnh hưởng nhiều URL.

### 3.4. Định nghĩa trạng thái nội dung

CMS cần phân biệt rõ:
- Draft.
- Scheduled.
- Published.
- Archived.
- Unpublished.
- Deleted.

Mỗi trạng thái cần có hành vi rõ ràng đối với public route, sitemap, canonical, internal links và cache. Ví dụ, nội dung draft không được đưa vào sitemap public; nội dung đã unpublish không nên tiếp tục trả 200 với nội dung cũ từ cache ngoài ý muốn.

## 4. Kiểm thử title và meta description

Title link và snippet có thể ảnh hưởng cách người dùng hiểu kết quả tìm kiếm. CMS cần bảo đảm metadata có nội dung hữu ích và phù hợp với trang.

### 4.1. Kiểm tra title

Các assertion có thể gồm:
- Có một phần tử title trong head.
- Title không rỗng sau khi trim.
- Không dùng cùng một title cho các trang khác nhau nếu nội dung khác nhau.
- Có tên sản phẩm, chủ đề hoặc mục đích trang phù hợp.
- Không còn placeholder như "Untitled", "Home page" hoặc tên template mặc định.
- Không chứa nội dung debug hoặc dữ liệu nội bộ.
- Fallback hoạt động đúng khi SEO title không được nhập.

Không nên đặt một giới hạn ký tự cứng làm điều kiện duy nhất để pass/fail. Google có thể hiển thị title link khác với title element và độ dài hiển thị phụ thuộc thiết bị, truy vấn và bố cục. Có thể dùng ngưỡng nội bộ để cảnh báo biên tập, nhưng cần xem pixel width và chất lượng thông điệp thay vì chỉ đếm ký tự.

### 4.2. Kiểm tra meta description

- Có description khi content type yêu cầu.
- Không rỗng hoặc chỉ chứa placeholder.
- Không bị copy nguyên một mô tả mặc định trên toàn bộ site.
- Mô tả khớp nội dung trang.
- Không chứa HTML thô hoặc dữ liệu cá nhân.
- Không bị truncate do lỗi template hoặc encoding.

Google có thể tạo snippet từ nội dung trang thay vì dùng meta description. Vì vậy test xác nhận metadata được phát ra đúng, không cam kết Google sẽ luôn hiển thị nguyên văn.

### 4.3. Kiểm tra tính duy nhất

Có thể chạy test trên sitemap hoặc crawl sample để tìm title/description trùng lặp. Không phải mọi trường hợp trùng đều là lỗi: trang phân trang, biến thể ngôn ngữ hoặc trang lọc có thể có quy tắc riêng. Báo cáo cần đưa URL và template để người phụ trách quyết định.

### 4.4. Ví dụ kiểm tra metadata

~~~javascript
import { test, expect } from '@playwright/test';

test('article template emits useful metadata', async ({ page }) => {
  const response = await page.goto('/vi/kien-thuc/huong-dan-seo');
  expect(response?.status()).toBe(200);

  const title = await page.title();
  expect(title.trim().length).toBeGreaterThan(0);
  expect(title).not.toMatch(/untitled|placeholder|lorem ipsum/i);

  const description = await page.locator(
    'meta[name="description"]'
  ).getAttribute('content');

  expect(description?.trim().length).toBeGreaterThan(0);
});
~~~

Đây là ví dụ minh họa. Route, framework và tiêu chí placeholder phải được điều chỉnh theo CMS thực tế.

## 5. Kiểm thử heading và cấu trúc nội dung

Heading giúp người đọc hiểu cấu trúc trang và hỗ trợ hệ thống phân tích nội dung.

### 5.1. Kiểm tra H1

Có thể đặt các quy tắc:
- Trang có một heading chính nhìn thấy được.
- H1 không rỗng.
- H1 mô tả đúng chủ đề chính.
- H1 không phải tên logo hoặc chuỗi điều hướng.
- Không có H1 ẩn được tạo chỉ để nhồi từ khóa.
- Các template đặc biệt có ngoại lệ được ghi rõ.

Không nên xem số lượng H1 là tín hiệu xếp hạng độc lập hoặc áp dụng quy tắc một H1 như luật cứng cho mọi cấu trúc HTML. Mục tiêu là có heading chính rõ ràng và cấu trúc ngữ nghĩa dễ hiểu.

### 5.2. Heading hierarchy

Kiểm tra:
- Heading cấp dưới có cấu trúc hợp lý.
- Không dùng heading chỉ để định dạng cỡ chữ.
- Không bỏ nội dung chính ra ngoài cấu trúc bài.
- Không tạo heading trống.
- Không lặp hàng loạt heading template không có giá trị.

Các test tự động có thể phát hiện heading trống hoặc cấu trúc bất thường; đánh giá logic nội dung vẫn cần con người.

### 5.3. Nội dung chính phải có trong HTML được render

Với CMS dùng JavaScript, cần xác nhận nội dung quan trọng xuất hiện sau render:
- Title và H1.
- Nội dung chính.
- Internal links.
- Hình ảnh và alt.
- Breadcrumb.
- Structured data nếu được tạo phía client.

Không để nội dung quan trọng chỉ xuất hiện sau thao tác mà crawler không thực hiện hoặc sau một tương tác không cần thiết.

## 6. Kiểm thử canonical

Canonical giúp chỉ ra URL đại diện trong nhóm trang trùng lặp hoặc rất tương tự. Đây là tín hiệu chuẩn hóa, không phải lệnh tuyệt đối buộc Google chọn URL đó.

### 6.1. Các assertion phổ biến

- URL canonical có cú pháp hợp lệ.
- Dùng URL tuyệt đối và hostname/protocol đúng.
- URL canonical không trỏ đến staging.
- Canonical không vô tình trỏ về homepage.
- Trang canonical được chọn có thể crawl và index.
- Không phát ra nhiều canonical mâu thuẫn trong cùng một response.
- Canonical trong HTML và HTTP header không xung đột.
- Canonical phù hợp với locale và phiên bản trang.

### 6.2. Self-referencing canonical

Với trang độc lập được phép index, self-referencing canonical thường là cấu hình dễ quản lý. Tuy nhiên không ép mọi URL phải tự canonical. Trang lọc, tracking parameter hoặc bản in có thể được canonical về URL chuẩn theo chính sách của website.

Test cần biết route nào được phép canonical về trang khác và xác nhận ngoại lệ đã được định nghĩa.

### 6.3. Canonical và redirect không thay thế nhau

Nếu URL đã chuyển vĩnh viễn, dùng redirect phù hợp. Canonical dành cho các URL vẫn có thể truy cập nhưng cần chỉ ra phiên bản ưu tiên. CI nên cảnh báo khi URL cũ vừa redirect vừa phát canonical không cần thiết hoặc trang mới canonical về URL cũ.

### 6.4. Kiểm tra canonical trên nhiều lớp

Kiểm tra:
- HTML link rel=canonical.
- HTTP Link header nếu website dùng.
- Canonical sau JavaScript rendering.
- Sitemap URL.
- Internal links.
- Hreflang references.

Tín hiệu cần nhất quán. Không dùng canonical để che lỗi redirect hoặc để ép index một URL bị chặn.

## 7. Kiểm thử robots directives và khả năng index

Robots directives quyết định cách crawler có thể crawl hoặc xử lý URL. CMS cần tránh phát noindex ngoài ý muốn và không chặn tài nguyên cần thiết.

### 7.1. Meta robots

Kiểm tra:
- Trang public cần index không có noindex ngoài ý muốn.
- Trang preview, search results nội bộ hoặc trang tiện ích có directive phù hợp.
- Robots directive không bị kế thừa sai từ template cha.
- Giá trị override được validate.
- Không có nhiều meta robots mâu thuẫn.

### 7.2. X-Robots-Tag

Một URL có thể nhận chỉ thị robots qua HTTP response header. Test HTTP cần kiểm tra cả:
- Meta robots trong HTML.
- X-Robots-Tag trong response.
- Header theo loại file như PDF nếu cần.

Chỉ kiểm tra HTML có thể bỏ sót noindex được gửi ở tầng server hoặc CDN.

### 7.3. robots.txt và noindex có vai trò khác nhau

robots.txt điều khiển việc crawl. Nó không phải cách đáng tin cậy để yêu cầu loại URL khỏi index. Nếu crawler bị chặn không thể tải URL, Google có thể không đọc được noindex trên trang đó.

Nếu cần Google đọc noindex, URL phải có thể được crawl. Không vừa disallow URL trong robots.txt vừa kỳ vọng crawler đọc meta noindex trên cùng URL.

### 7.4. Staging và preview

Ưu tiên bảo vệ staging bằng xác thực hoặc kiểm soát truy cập. Nếu dùng noindex làm lớp bảo vệ bổ sung:
- Kiểm tra header và meta trên toàn staging.
- Không đưa staging URL vào sitemap public.
- Không để link staging lọt vào nội dung production.
- Có test xác nhận production không kế thừa noindex.
- Có kiểm soát để staging không thể trở thành nguồn canonical.

Không dùng robots.txt làm biện pháp bảo mật cho nội dung riêng tư.

## 8. Kiểm thử redirect và HTTP status

Redirect là một phần cốt lõi của CMS khi đổi slug, gộp nội dung, xóa trang hoặc di chuyển website.

### 8.1. Kiểm tra response code

Các nhóm thường cần:
- 200: trang hoạt động bình thường.
- 301/308: chuyển hướng vĩnh viễn.
- 302/307: chuyển hướng tạm thời.
- 404/410: tài nguyên không tồn tại hoặc đã bị gỡ.
- 5xx: lỗi máy chủ.

Không ép mọi URL trả 200. Trang đã xóa không có thay thế phù hợp có thể trả 404/410; URL cũ đã chuyển nên redirect đến nội dung tương đương.

### 8.2. Kiểm tra redirect map

Mỗi redirect record cần:
- Source URL.
- Destination URL.
- Status code mong đợi.
- Lý do.
- Người tạo.
- Ngày tạo.
- Ngày hết hạn nếu có.
- Trạng thái kiểm tra.

Test xác nhận destination hoạt động, không tạo vòng lặp và không dẫn đến trang không liên quan.

### 8.3. Phát hiện redirect chain và loop

- URL cũ nên đi thẳng đến URL cuối.
- Không để URL A chuyển sang B rồi B chuyển sang C nếu có thể cập nhật A sang C.
- Không tạo vòng lặp giữa hostname, protocol hoặc trailing slash.
- Kiểm tra cả query parameters quan trọng.
- Giới hạn số hop theo chính sách nội bộ.

### 8.4. Không redirect mọi URL bị xóa về homepage

Redirect không liên quan có thể gây trải nghiệm xấu và bị xem như soft 404. Khi nội dung không còn và không có trang thay thế phù hợp, trả 404 hoặc 410 là lựa chọn rõ ràng hơn.

### 8.5. Kiểm tra theo HTTP request

Một smoke test có thể gọi trực tiếp URL và kiểm tra status, Location header, response time và X-Robots-Tag. Không chỉ dùng browser automation vì browser có thể tự theo redirect và che mất status của URL nguồn.

## 9. Kiểm thử XML sitemap

Sitemap giúp cung cấp danh sách URL mà website muốn công cụ tìm kiếm khám phá. Nó không bảo đảm mọi URL sẽ được crawl hoặc index.

### 9.1. Quy tắc URL trong sitemap

Với sitemap trang HTML, thường nên chứa URL:
- Canonical.
- Có thể crawl.
- Trả 200.
- Được phép index.
- Là URL chuẩn của website.
- Được publish công khai.

Không đưa vào sitemap:
- URL redirect.
- URL 404/410.
- Trang noindex.
- URL preview hoặc staging.
- URL có canonical trỏ sang trang khác.
- URL chứa tracking parameter không cần thiết.

### 9.2. lastmod phải phản ánh thay đổi thực tế

Chỉ cập nhật lastmod khi nội dung chính hoặc dữ liệu quan trọng của trang thay đổi đáng kể. Không đổi lastmod cho toàn bộ sitemap mỗi lần build nếu nội dung không thay đổi. Dữ liệu sai làm giảm độ tin cậy của tín hiệu này.

### 9.3. Kiểm tra sitemap index

Nếu website có nhiều sitemap:
- Sitemap index trả 200.
- Các sitemap con truy cập được.
- URL trong sitemap hợp lệ.
- Không có vòng lặp hoặc tham chiếu sai.
- Giới hạn số URL và kích thước được tuân thủ.
- Sitemap phản ánh đúng locale hoặc content type.

### 9.4. Sitemap và publish lifecycle

Khi publish:
- URL public xuất hiện trong sitemap đúng.
- Canonical đúng.
- Trang trả 200.

Khi unpublish:
- URL không còn trong sitemap.
- Internal links được cập nhật.
- Redirect hoặc 404/410 được xác định theo quyết định nội dung.

Khi schedule:
- URL chưa public không xuất hiện sớm trong sitemap.
- Thời điểm publish được xử lý đúng timezone.

## 10. Kiểm thử hreflang và nội dung đa ngôn ngữ

Với CMS đa ngôn ngữ, một lỗi trong mapping locale có thể làm Google hiểu sai quan hệ giữa các phiên bản.

### 10.1. Các quy tắc cần kiểm tra

- Hreflang dùng mã ngôn ngữ/quốc gia hợp lệ.
- URL tham chiếu là absolute URL.
- URL đích trả 200 và có thể index.
- Các phiên bản liên kết hai chiều khi yêu cầu.
- Mỗi phiên bản có tham chiếu đến chính nó theo cấu hình.
- Canonical không mâu thuẫn với phiên bản ngôn ngữ.
- x-default được dùng khi có trang mặc định phù hợp.
- Không trỏ hreflang đến redirect hoặc URL lỗi.

### 10.2. Thiếu bản dịch

Nếu một bài chưa có bản dịch:
- Không tạo URL locale rỗng.
- Không trỏ hreflang đến trang khác chủ đề.
- Không dùng bản dịch máy lỗi làm trang public chỉ để lấp đủ locale.
- Ghi rõ locale nào hiện có và locale nào chưa publish.

### 10.3. Kiểm thử theo content relationship

CMS nên lưu quan hệ giữa các bản dịch bằng một content group ID hoặc translation ID. Test xác nhận các URL trong cùng nhóm thực sự là bản tương đương về nội dung và intent, không chỉ cùng slug.

## 11. Kiểm thử structured data

Structured data giúp mô tả thực thể và nội dung theo định dạng máy có thể hiểu. CMS thường sinh JSON-LD từ content fields và template.

### 11.1. Kiểm tra cú pháp và schema

- JSON-LD parse được.
- Không có dấu phẩy hoặc ký tự làm JSON lỗi.
- @context và @type hợp lệ.
- Các property có kiểu dữ liệu phù hợp.
- URL và image URL hợp lệ.
- Không tạo ID hoặc entity trùng lặp ngoài ý muốn.
- Không phát ra placeholder hoặc dữ liệu null không phù hợp.

### 11.2. Kiểm tra nội dung hiển thị

Structured data phải mô tả nội dung người dùng có thể thấy trên trang. Không thêm:
- Rating không có thật.
- Review giả.
- Giá hoặc availability không chính xác.
- Event đã hết hạn nhưng vẫn active.
- Thông tin doanh nghiệp không hiển thị hoặc không được xác minh.
- FAQ không tồn tại trong nội dung.

### 11.3. Kiểm tra theo content type

Ví dụ:
- Product: name, image, offer, price, availability nếu có.
- Article: headline, author, datePublished, dateModified, image.
- Organization: name, URL, logo và các thuộc tính có cơ sở.
- BreadcrumbList: thứ tự và URL breadcrumb.
- LocalBusiness: loại hình, địa chỉ và thông tin thật.
- Event: thời gian, địa điểm, trạng thái và organizer.

Không ép mọi trang phải có cùng một loại schema. Chỉ dùng type phù hợp với nội dung và hướng dẫn hiện hành.

### 11.4. Test hợp lệ không bảo đảm rich result

Một JSON-LD hợp lệ về cú pháp chưa chắc đủ điều kiện rich result. Google có thể không hiển thị rich result vì nhiều yếu tố khác, kể cả khi structured data đúng. Test CI nên kiểm tra cú pháp, tính nhất quán và các yêu cầu đã chọn; kiểm tra Rich Results Test và Search Console sau deploy khi phù hợp.

## 12. Kiểm thử JavaScript rendering

Một số CMS render HTML ở server; một số dùng client-side rendering hoặc kết hợp server-side rendering và hydration. SEO QA cần kiểm tra cả HTML ban đầu và DOM sau khi JavaScript chạy.

### 12.1. Kiểm tra HTML response ban đầu

Dùng HTTP fetch hoặc view-source để xác nhận:
- Title.
- Meta description.
- Canonical.
- Robots directives.
- Nội dung chính quan trọng.
- Internal links.
- Hreflang.
- Structured data nếu server tạo.

Nếu nội dung chỉ xuất hiện sau JavaScript, cần kiểm tra khả năng render và độ tin cậy của quá trình.

### 12.2. Kiểm tra rendered DOM

Dùng browser automation để xác nhận:
- Nội dung chính xuất hiện.
- Link có href thật.
- Hình ảnh có src/srcset phù hợp.
- Không có lỗi JavaScript làm mất nội dung.
- Hydration không ghi đè metadata sai.
- Nội dung không bị thay đổi thành trạng thái loading vĩnh viễn.
- Cookie banner hoặc modal không che toàn bộ nội dung.

### 12.3. Internal links cần có href

Liên kết điều hướng nên dùng phần tử anchor với href có thể truy cập, thay vì chỉ dùng div hoặc button có event handler. Điều này giúp người dùng mở tab mới, sao chép URL và hỗ trợ crawler khám phá đường dẫn.

### 12.4. Lazy loading

Ảnh và nội dung tải trễ cần được triển khai theo cách không làm mất khả năng khám phá. Ảnh quan trọng đầu trang không nên bị lazy-load theo cách làm chậm hiển thị. Nội dung chính không nên chỉ tải sau một thao tác không cần thiết.

### 12.5. Kiểm tra console và network

CI có thể phát hiện:
- JavaScript exception.
- Request 4xx/5xx.
- Asset quan trọng bị chặn.
- API content trả lỗi.
- Font hoặc CSS lỗi.
- Hydration mismatch.
- Request staging hoặc localhost lọt vào production.

## 13. Kiểm thử internal links và cấu trúc website

CMS thường tự sinh internal links từ menu, breadcrumb, related content, category và component nội dung.

### 13.1. Kiểm tra liên kết hỏng

- Internal link không dẫn đến 404/410 ngoài dự kiến.
- Không dẫn đến staging hostname.
- Không dùng HTTP khi URL chuẩn là HTTPS.
- Không tạo redirect chain nội bộ.
- Không trỏ đến URL noindex nếu đó không phải chủ đích.
- Anchor text mô tả được nội dung đích.

### 13.2. Kiểm tra orphan pages

Một URL có thể xuất hiện trong sitemap nhưng không có internal links nào dẫn đến. Crawl toàn site hoặc phân tích graph giúp tìm các trang orphan.

Không phải mọi URL không có internal link đều sai, nhưng trang quan trọng cần có đường khám phá phù hợp. Kết quả cần được đối chiếu với content strategy.

### 13.3. Breadcrumb

Kiểm tra:
- Breadcrumb hiển thị đúng phân cấp.
- URL từng cấp hợp lệ.
- Link không dẫn về staging.
- Structured data phản ánh cùng thứ tự.
- Trang gốc và trang hiện tại được thể hiện rõ.

### 13.4. Faceted navigation và query parameters

Các filter, sort và search parameter có thể tạo nhiều URL gần trùng lặp. CMS cần có chính sách:
- Tham số nào được crawl.
- Tham số nào cần canonical.
- Tham số nào noindex hoặc không liên kết rộng.
- URL nào được đưa vào sitemap.
- Có cần giữ trạng thái filter trong internal links hay không.

Không dùng một quy tắc canonical chung cho mọi filter. Một landing page filter có giá trị tìm kiếm có thể cần index riêng; các tổ hợp vô hạn hoặc không có giá trị thường cần kiểm soát crawl.

## 14. Kiểm thử hình ảnh, video và tài nguyên

### 14.1. Hình ảnh

- URL ảnh trả 200.
- Alt text mô tả chức năng hoặc nội dung ảnh khi cần.
- Ảnh trang trí có alt rỗng phù hợp.
- Không dùng tên file tự động làm alt cho mọi ảnh.
- Width/height hoặc aspect ratio được khai báo để giảm layout shift.
- Ảnh responsive có srcset/sizes hợp lý.
- Không chặn tài nguyên cần thiết.
- Ảnh quan trọng có thể được tải và render.

### 14.2. Video và multimedia

- Nội dung video có thể được truy cập.
- Thumbnail hợp lệ.
- Metadata nhất quán.
- Video sitemap nếu website có nhu cầu và triển khai.
- Trang video có nội dung hỗ trợ phù hợp.
- Không phát schema video sai hoặc thiếu thông tin quan trọng.

### 14.3. File tải xuống

Nếu PDF hoặc tài liệu là tài sản tìm kiếm:
- Kiểm tra status code.
- Content-Type đúng.
- URL ổn định.
- X-Robots-Tag phù hợp.
- Internal links và sitemap nếu có.
- Redirect khi đổi file.
- Canonical hoặc header phù hợp nếu cần.

## 15. Kiểm thử hiệu năng và trải nghiệm trang

Hiệu năng có thể ảnh hưởng trải nghiệm người dùng và là một phần của đánh giá Page Experience. CI nên kiểm tra regression trong môi trường lab; dữ liệu thực tế cần được theo dõi riêng.

### 15.1. Core Web Vitals

Các ngưỡng “good” hiện được Google khuyến nghị đánh giá ở phân vị thứ 75 của trải nghiệm người dùng:
- LCP không quá 2,5 giây.
- INP không quá 200 mili giây.
- CLS không quá 0,1.

Đây là ngưỡng đánh giá field data, không phải kết quả bắt buộc mà mọi lần chạy Lighthouse lab phải đạt. Môi trường CI có phần cứng, mạng và dữ liệu khác người dùng thật.

### 15.2. Lab tests và field data

Lab tools như Lighthouse có thể giúp phát hiện:
- JavaScript quá nặng.
- Render-blocking resources.
- Ảnh lớn.
- Font tải chậm.
- Layout shift.
- Main-thread work.

Field data từ CrUX hoặc RUM cho biết trải nghiệm người dùng thật theo thời gian. INP đặc biệt cần tương tác thực tế; lab metric như Total Blocking Time chỉ là chỉ báo chẩn đoán, không thay thế INP field data.

### 15.3. Performance budget

Có thể định nghĩa budget nội bộ:
- Giới hạn JavaScript bundle theo template.
- Giới hạn kích thước ảnh hero.
- Giới hạn request bên thứ ba.
- Ngân sách LCP cho nhóm trang quan trọng.
- Ngân sách CLS từ component và quảng cáo.
- Ngân sách thời gian phản hồi API.

Chọn ngưỡng theo baseline và thiết bị mục tiêu. Một ngưỡng duy nhất cho mọi trang có thể không phù hợp.

### 15.4. Kiểm thử theo template

Đo riêng:
- Homepage.
- Product detail.
- Category.
- Article.
- Landing page.
- Local page.
- Trang có widget hoặc form phức tạp.

Một template mới có thể làm tăng JavaScript hoặc ảnh lớn trong khi homepage không thay đổi.

## 16. Kiểm thử CMS workflow: draft, preview, publish và unpublish

SEO không chỉ nằm trong HTML; hành vi trạng thái nội dung cũng quan trọng.

### 16.1. Draft

- Không public nếu chưa được publish.
- Không có trong sitemap.
- Không xuất hiện trong internal navigation public.
- Preview yêu cầu xác thực hoặc có cơ chế bảo vệ.
- Không được canonical từ trang production.

### 16.2. Preview

- Không được index.
- Không lọt vào sitemap.
- Không được chia sẻ công khai ngoài ý muốn.
- Không được tạo canonical trỏ từ production sang preview.
- Không để cache public phục vụ nội dung preview.

### 16.3. Publish

- URL public trả 200.
- Title, description, canonical và robots đúng.
- Nội dung hiển thị đầy đủ.
- Structured data hợp lệ.
- Sitemap được cập nhật.
- Internal links và breadcrumb hoạt động.
- Analytics event không bị gửi trùng.

### 16.4. Update

Khi chỉnh nội dung:
- lastmod phản ánh thay đổi đáng kể.
- Canonical vẫn đúng.
- Slug không tự đổi nếu không có yêu cầu.
- Nếu slug đổi, redirect được tạo và kiểm tra.
- Structured data cập nhật theo nội dung mới.
- Cache được invalidated đúng.

### 16.5. Unpublish và delete

- URL có hành vi được định nghĩa.
- Sitemap được cập nhật.
- Internal links được gỡ hoặc thay thế.
- Redirect chỉ được tạo khi có nội dung tương đương.
- Không để trang unpublish tiếp tục trả 200 với nội dung cache cũ ngoài ý muốn.
- Có audit trail cho người thay đổi.

## 17. Kiểm thử SEO cho content migration và bulk edit

Một lần import hoặc bulk edit có thể thay đổi hàng nghìn record. Cần kiểm tra cả dữ liệu trước khi ghi và kết quả sau khi render.

### 17.1. Pre-import validation

- Slug không trùng ngoài ý muốn.
- Locale hợp lệ.
- Content type đúng.
- Required fields không rỗng.
- HTML được sanitize.
- URL trong nội dung không sai hostname.
- SEO title và description không bị ghi đè bằng placeholder.
- Publish status và scheduled time hợp lệ.
- Translation relationships không bị mất.

### 17.2. Post-import validation

- Số record import thành công khớp dự kiến.
- Không có duplicate URL.
- Các URL quan trọng trả 200.
- Canonical và hreflang đúng.
- Sitemap phản ánh đúng trạng thái.
- Redirect map có đủ URL đổi slug.
- Không có spike bất thường về 404/5xx.
- Sample nội dung hiển thị đúng dấu tiếng Việt và encoding.

### 17.3. Diff trước và sau

Tạo diff cho:
- URL.
- Title.
- Description.
- H1.
- Canonical.
- Robots.
- Hreflang.
- Structured data.
- Internal links.
- Publish status.
- lastmod.

Không phải mọi diff đều cần chặn release. Nhưng thay đổi lớn ngoài dự kiến cần có người review và lý do.

## 18. Thiết kế pipeline CI cho SEO

Pipeline nên chạy test nhanh ở pull request và test rộng hơn trước release.

### 18.1. Các giai đoạn đề xuất

1. Lint và validate content schema.
2. Unit tests cho SEO helpers.
3. Build CMS/frontend.
4. Static HTML assertions.
5. Integration tests cho routing, sitemap, canonical và robots.
6. Browser tests cho rendered DOM.
7. Crawl sample và broken link checks.
8. Performance lab checks.
9. Deploy staging.
10. Staging acceptance.
11. Production deployment.
12. Production smoke tests.
13. Post-release monitoring.

### 18.2. Sơ đồ pipeline

~~~mermaid
flowchart TD
    A[Pull request] --> B[Validate content schema]
    B --> C[Unit and template tests]
    C --> D[Build]
    D --> E[HTTP and HTML SEO checks]
    E --> F[Browser rendering tests]
    F --> G[Crawl and performance checks]
    G --> H{Release gates pass?}
    H -->|No| I[Block and report]
    H -->|Yes| J[Deploy staging]
    J --> K[Acceptance review]
    K --> L{Approved?}
    L -->|No| I
    L -->|Yes| M[Deploy production]
    M --> N[Smoke tests and monitoring]
    N --> O[Close release with evidence]
~~~

### 18.3. Chạy test nhanh và test sâu

Trong pull request:
- Schema validation.
- Unit tests.
- Một số URL mẫu.
- HTML/metadata.
- Redirect map validation.
- Structured data parse.
- Critical route smoke tests.

Trước release:
- Crawl rộng hơn.
- Test mọi template.
- Sitemap diff.
- Hreflang graph.
- Performance lab.
- Broken links.
- Staging acceptance.

Sau release:
- Production smoke.
- Log checks.
- Search Console monitoring.
- Analytics and CRM validation.
- Regression alerts.

## 19. Ví dụ Playwright kiểm tra SEO contract

Playwright có thể truy cập trang đã build và kiểm tra kết quả trình duyệt. Ví dụ dưới đây minh họa một test cho route bài viết.

~~~javascript
import { test, expect } from '@playwright/test';

test('published article has valid SEO basics', async ({ page }) => {
  const response = await page.goto(
    'https://staging.example.test/vi/kien-thuc/huong-dan-seo'
  );

  expect(response?.status()).toBe(200);

  const title = await page.title();
  expect(title.trim()).not.toBe('');

  const canonical = page.locator('link[rel="canonical"]');
  await expect(canonical).toHaveCount(1);

  const canonicalHref = await canonical.getAttribute('href');
  expect(canonicalHref).toBeTruthy();

  if (canonicalHref) {
    const canonicalUrl = new URL(canonicalHref, page.url());
    expect(canonicalUrl.hostname).toBe('staging.example.test');
  }

  await expect(page.locator('h1').first()).toBeVisible();

  const mainContent = page.locator('main');
  await expect(mainContent).toBeVisible();

  const robots = await page.locator(
    'meta[name="robots"]'
  ).getAttribute('content');

  expect(robots ?? '').not.toMatch(/noindex/i);
});
~~~

Đây là ví dụ cho staging có chủ đích dùng hostname staging trong canonical của môi trường test. Trong production, assertion cần so với hostname production. Nếu staging được bảo vệ bằng xác thực hoặc chủ đích noindex, test phải kiểm tra đúng chính sách staging thay vì dùng cùng assertion với production.

### 19.1. Kiểm tra response header

Một test HTTP riêng nên kiểm tra:
- X-Robots-Tag.
- Content-Type.
- Cache-Control.
- Location.
- Status code.
- Security headers nếu nằm trong tiêu chí release.

Không dựa vào DOM để kiểm tra header HTTP.

### 19.2. Kiểm tra nhiều URL

Dùng danh sách route đại diện theo content type. Không cần chạy browser test trên toàn bộ URL hàng triệu trang ở mỗi pull request; dùng schema validation và crawl định kỳ cho phạm vi rộng hơn.

### 19.3. Test uniqueness và cross-page rules

Có thể lấy title, canonical và H1 của một nhóm URL rồi kiểm tra:
- Duplicate canonical ngoài dự kiến.
- Title trùng giữa hai nội dung khác nhau.
- URL production canonical trỏ sang staging.
- Nhiều trang cùng noindex do lỗi template.

Các kiểm tra cross-page nên chạy ở crawl job hoặc pre-release suite.

## 20. Ví dụ kiểm tra sitemap và redirect map

Sitemap và redirect map là hai tài sản cần được validate trước khi phát hành.

### 20.1. Quy tắc kiểm tra sitemap

Pseudo-code:

~~~text
for each URL in public sitemap:
    assert URL is absolute
    assert URL uses production hostname
    assert URL returns HTTP 200
    assert URL is not blocked by robots policy
    assert URL is not noindex
    assert canonical(URL) == URL
    assert URL is not a redirect
    assert URL is not a staging or preview route
~~~

Với sitemap index, lặp qua sitemap con và áp dụng các quy tắc tương ứng. Nếu một loại URL có canonical khác theo chủ đích, cần có exception được review.

### 20.2. Quy tắc kiểm tra redirect map

~~~text
for each redirect rule:
    assert source URL is unique
    assert destination URL is valid
    assert destination does not point back to source
    assert destination returns HTTP 200
    assert redirect chain is within the allowed hop count
    assert destination is relevant to the source content
~~~

Kiểm tra theo URL đã chuẩn hóa để tránh tạo rule trùng do protocol, hostname, trailing slash hoặc encoding.

### 20.3. Kiểm tra redirect sau deploy

Test ở staging xác nhận cấu hình dự kiến. Sau production deploy, chạy smoke tests với URL P1 và các route đại diện vì CDN, web server hoặc environment variables có thể khác staging.

## 21. Phân loại lỗi và thiết lập release gates

Không phải mọi cảnh báo SEO đều cần chặn phát hành. Cần thống nhất severity và người có quyền chấp nhận ngoại lệ.

| Mức | Ý nghĩa | Ví dụ | Hành động |
|---|---|---|---|
| P0 – Critical | Có nguy cơ diện rộng hoặc gây hại ngay | Production noindex toàn site, redirect loop diện rộng, staging data public | Block release hoặc rollback khẩn cấp |
| P1 – High | Ảnh hưởng trang/template quan trọng | Canonical sai ở product template, sitemap toàn URL lỗi | Block release cho đến khi sửa hoặc có phê duyệt ngoại lệ |
| P2 – Medium | Ảnh hưởng giới hạn hoặc cần review | Một số title trùng, ảnh thiếu alt, internal links redirect | Tạo ticket và xác định deadline |
| P3 – Low | Cải tiến không chặn release | Mô tả chưa tối ưu, warning hiệu năng nhỏ | Đưa vào backlog |

### 21.1. Lỗi nên chặn phát hành

Tùy loại website, các điều kiện thường gồm:
- Trang production quan trọng bị noindex ngoài ý muốn.
- Canonical của template chính trỏ sai host hoặc sai trang.
- URL P1 trả 404/5xx.
- Redirect loop hoặc mapping migration sai diện rộng.
- Sitemap public chứa URL staging, draft hoặc redirect hàng loạt.
- Nội dung chính không render.
- Form hoặc checkout quan trọng bị hỏng.
- Structured data tạo thông tin sai nghiêm trọng.
- Robots.txt chặn diện rộng ngoài kế hoạch.

### 21.2. Lỗi thường là warning

- Một vài title dài hơn ngưỡng biên tập.
- Một số meta description trùng trong nhóm có chủ đích.
- Thiếu alt ở ảnh trang trí.
- Một số internal links đi qua redirect nhưng không ảnh hưởng route quan trọng.
- Lab performance dao động nhỏ trong môi trường CI.

### 21.3. Ngoại lệ phải có chủ sở hữu

Mỗi exception cần:
- URL hoặc template phạm vi.
- Lý do.
- Rủi ro chấp nhận.
- Người phê duyệt.
- Ngày hết hạn hoặc thời điểm xem lại.
- Ticket khắc phục nếu có.

Không dùng wildcard exception vô thời hạn cho toàn site nếu lỗi chỉ xuất hiện ở một nhóm URL.

## 22. Nghiệm thu SEO trên staging

Staging là môi trường kiểm tra trước production. Cần xác nhận nó phản ánh đúng cấu hình release nhưng được bảo vệ khỏi index ngoài ý muốn.

### 22.1. Kiểm tra môi trường

- Staging có xác thực hoặc kiểm soát truy cập.
- Không có dữ liệu cá nhân thật ngoài phạm vi được phép.
- Không gửi email hoặc giao dịch thật ngoài ý muốn.
- Canonical và hostname staging không lọt vào production.
- Sitemap staging không được gửi như sitemap production.
- Robots/noindex staging được cấu hình có chủ đích.
- Analytics staging được tách hoặc lọc phù hợp.

### 22.2. Acceptance test theo template

Với mỗi template:
- Mở route mẫu.
- Kiểm tra status code.
- Kiểm tra title, description, H1.
- Kiểm tra canonical và robots.
- Kiểm tra structured data.
- Kiểm tra internal links.
- Kiểm tra ảnh và alt.
- Kiểm tra mobile layout.
- Kiểm tra form/CTA.
- Kiểm tra console và network errors.

### 22.3. Acceptance test theo content workflow

Thử:
- Tạo draft.
- Preview.
- Publish.
- Update title/description.
- Đổi slug.
- Schedule.
- Unpublish.
- Restore hoặc republish.
- Tạo bản dịch.
- Xóa bản dịch.

Sau mỗi hành động, kiểm tra URL, sitemap, canonical, robots và internal links tương ứng.

### 22.4. Người nghiệm thu

Có thể phân công:
- SEO owner: quy tắc indexability, metadata, URL và structured data.
- Content owner: nội dung, title, description và intent.
- Developer: routing, response, rendering và performance.
- QA: workflow, cross-browser và test evidence.
- Analytics: event, source/medium và conversion.
- Release owner: quyết định go/no-go.

## 23. Nghiệm thu production sau phát hành

Staging pass chưa đủ. Production có thể khác do DNS, CDN, cache, secrets, WAF, environment variables hoặc dữ liệu thật.

### 23.1. Smoke test ngay sau deploy

Chọn URL đại diện:
- Homepage.
- Một URL mỗi content type.
- Trang P1.
- Trang có redirect.
- Trang đa ngôn ngữ.
- Trang có structured data.
- Sitemap và robots.txt.

Kiểm tra status, title, canonical, robots, nội dung chính và response time.

### 23.2. Kiểm tra sitemap và URL Inspection

- Sitemap production trả 200.
- URL mới dùng hostname chuẩn.
- URL P1 có thể crawl.
- URL Inspection không phát hiện lỗi nghiêm trọng.
- Không có noindex ngoài ý muốn.
- Canonical được Google chọn cần theo dõi sau khi có dữ liệu.

URL Inspection có thể cung cấp thông tin về URL cụ thể, nhưng không thay thế crawl toàn site hoặc bảo đảm index ngay lập tức.

### 23.3. Kiểm tra dữ liệu analytics

- Page view/session không bị gửi trùng.
- Key events hoạt động.
- Referral và organic source không bị thay đổi ngoài ý muốn.
- Form submissions đến CRM.
- Cross-domain tracking đúng nếu có.
- Consent behavior đúng.

### 23.4. Theo dõi log và lỗi

- 404/5xx.
- Redirect chain.
- Googlebot requests.
- WAF blocks.
- Response time.
- JavaScript errors.
- Sitemap fetch errors.
- API failures.
- CDN cache errors.

## 24. Giám sát sau release và phát hiện SEO regression

Một release có thể pass test ban đầu nhưng phát sinh vấn đề sau khi cache hết hạn, nội dung được publish hàng loạt hoặc crawler bắt đầu truy cập.

### 24.1. Theo dõi theo cửa sổ thời gian

- Ngay sau deploy: smoke test và HTTP status.
- Trong 24 giờ: logs, errors, crawl access và form.
- Trong các ngày tiếp theo: Search Console, indexation và sitemap.
- Theo tuần: clicks, impressions, query, landing page và conversion.
- Theo chu kỳ dài hơn: Core Web Vitals field data và business outcomes.

Đây là khung tham khảo; tần suất cần phù hợp quy mô website và rủi ro release.

### 24.2. Phân tích theo template và logical page

Không chỉ nhìn tổng traffic. Phân nhóm:
- Content type.
- Template version.
- Folder.
- Country/language.
- Device.
- Branded/non-branded.
- P1 URLs.
- Trang mới hoặc vừa cập nhật.

Nếu chỉ product template giảm impressions, kiểm tra component và metadata của template đó trước khi quy cho thay đổi toàn site.

### 24.3. So sánh với baseline

Dùng cùng định nghĩa và cửa sổ thời gian. Với ngành có mùa vụ, so sánh cùng kỳ hoặc điều chỉnh theo xu hướng. Ghi rõ ngày deploy và các sự kiện khác như Google updates, campaign hoặc thay đổi giá.

### 24.4. Cảnh báo dựa trên nhiều tín hiệu

Ví dụ:
- Sitemap fetch error tăng.
- 5xx trên URL P1.
- Canonical chuyển sang hostname sai.
- Noindex tăng đột ngột.
- URL mới không được crawl.
- Clicks và impressions giảm trên cùng template.
- Qualified leads giảm sau khi form release.

Một tín hiệu riêng lẻ có thể là nhiễu. Alert nên liên kết đến URL, template, release và log để hỗ trợ điều tra.

## 25. Xử lý regression và quyết định rollback

Khi test hoặc production monitoring phát hiện lỗi, cần xác định phạm vi và root cause trước khi thay đổi thêm.

### 25.1. Quy trình điều tra

1. Xác nhận lỗi có thể tái hiện.
2. Xác định URL và template bị ảnh hưởng.
3. So sánh HTML, headers và config trước/sau.
4. Xác định release hoặc commit liên quan.
5. Kiểm tra log và dữ liệu analytics.
6. Ước lượng phạm vi tác động.
7. Chọn forward-fix hoặc rollback.
8. Test lại trên staging.
9. Deploy và smoke test.
10. Ghi nguyên nhân, quyết định và bằng chứng.

### 25.2. Khi nên forward-fix

- Lỗi nằm trong một rule hoặc component nhỏ.
- Root cause đã xác định.
- Có test tái hiện.
- Fix có thể kiểm chứng nhanh.
- Rollback sẽ đảo ngược nhiều thay đổi đúng khác.

### 25.3. Khi nên rollback

- Release gây lỗi diện rộng.
- Chưa xác định được cách sửa an toàn.
- Có bản release trước đã biết hoạt động tốt.
- Rollback không làm mất dữ liệu hoặc tạo rủi ro lớn hơn.
- Có kế hoạch giữ URL, redirect và dữ liệu người dùng ổn định.

Không rollback máy móc một migration URL nếu việc quay lại tạo thêm một lần chuyển đổi. Có thể cần rollback component template hoặc config riêng, giữ redirect và mapping đúng.

### 25.4. Sau khi khắc phục

- Chạy lại bộ test đã fail.
- Chạy regression suite cho template liên quan.
- Kiểm tra production smoke.
- Theo dõi Search Console và logs.
- Ghi postmortem nếu lỗi ảnh hưởng đáng kể.
- Thêm test mới để ngăn lỗi lặp lại.

## 26. Quản lý test data, fixtures và môi trường

Test SEO dễ tạo false positive nếu dữ liệu test không đại diện hoặc bị dùng chung với production.

### 26.1. Fixture cho từng content type

Tạo fixture có:
- Nội dung publish hợp lệ.
- Draft.
- Trang noindex có chủ đích.
- Trang canonical về URL khác.
- Trang đa ngôn ngữ.
- Trang có redirect.
- Trang có structured data.
- Trang thiếu metadata để kiểm tra validation.
- Trang có filter hoặc query parameters.

### 26.2. Không dùng dữ liệu production nhạy cảm

Dùng dữ liệu giả hoặc đã được ẩn danh. Không đưa PII, token, API key hoặc nội dung riêng tư vào log CI.

### 26.3. Test isolation

Mỗi test nên có dữ liệu và route ổn định. Tránh hai test cùng sửa một content record hoặc cùng publish một slug. Dọn fixture sau test nhưng không xóa dữ liệu ngoài phạm vi test.

### 26.4. Kiểm soát flakiness

- Chờ điều kiện render cụ thể thay vì sleep cố định.
- Dùng route test ổn định.
- Mock API khi kiểm tra component.
- Chạy integration test với dịch vụ thật ở môi trường phù hợp.
- Retry chỉ cho lỗi hạ tầng tạm thời, không che assertion sai.
- Ghi screenshot, trace và response khi test fail.

## 27. Báo cáo nghiệm thu và bằng chứng phát hành

Một release chỉ nên được đánh dấu SEO accepted khi có kết quả kiểm tra và người chịu trách nhiệm rõ ràng.

### 27.1. Thông tin release

- Release ID.
- Commit/build.
- CMS version.
- Template/component version.
- Environment.
- Thời gian deploy.
- Người triển khai.
- SEO owner.
- QA owner.
- Scope URL/template.
- Migration hoặc content batch liên quan.

### 27.2. Kết quả test

| Nhóm kiểm thử | Tổng test | Pass | Fail | Waived | Ghi chú |
|---|---:|---:|---:|---:|---|
| Content/schema | Số liệu | Số liệu | Số liệu | Số liệu | Required fields |
| Metadata/HTML | Số liệu | Số liệu | Số liệu | Số liệu | Title, H1, canonical |
| Robots/indexability | Số liệu | Số liệu | Số liệu | Số liệu | Meta/header/robots |
| Redirect | Số liệu | Số liệu | Số liệu | Số liệu | Chain/loop/status |
| Sitemap/hreflang | Số liệu | Số liệu | Số liệu | Số liệu | URL consistency |
| Structured data | Số liệu | Số liệu | Số liệu | Số liệu | JSON-LD |
| Rendering/performance | Số liệu | Số liệu | Số liệu | Số liệu | Browser/lab |
| Production smoke | Số liệu | Số liệu | Số liệu | Số liệu | Critical URLs |

### 27.3. Danh sách ngoại lệ

Với mỗi waived issue, ghi:
- ID.
- Severity.
- URL/template.
- Lý do.
- Risk owner.
- Approver.
- Deadline.
- Ticket khắc phục.

### 27.4. Quyết định phát hành

Chọn một trong:
- GO: tất cả release gates bắt buộc đạt.
- GO WITH EXCEPTIONS: có ngoại lệ được phê duyệt và kế hoạch khắc phục.
- NO-GO: còn lỗi chặn phát hành.
- ROLLBACK: production regression cần khôi phục.

Không ghi GO chỉ vì pipeline màu xanh nếu các bước staging acceptance hoặc production smoke chưa hoàn thành.

## 28. Ví dụ thực hành: CMS publish làm noindex toàn bộ trang category

Một CMS cập nhật plugin SEO để bổ sung trường canonical override. Sau deploy, đội SEO phát hiện impressions của nhóm category giảm.

### 28.1. Dấu hiệu

- Homepage vẫn có impressions.
- Nhiều category không còn tăng impressions.
- URL Inspection cho thấy một số URL có noindex.
- Deployment log ghi plugin SEO vừa được nâng version.
- Test suite cũ chỉ kiểm tra homepage và không có category fixture.

### 28.2. Điều tra

1. Chọn URL category bị ảnh hưởng.
2. Kiểm tra meta robots và X-Robots-Tag.
3. So sánh HTML trước/sau release.
4. Kiểm tra default value của canonical/robots override.
5. Kiểm tra các content record có field null hoặc rỗng.
6. Xác định plugin áp dụng fallback noindex ngoài ý muốn.

### 28.3. Khắc phục

- Sửa default directive cho category.
- Thêm fixture có canonical override rỗng.
- Thêm test xác nhận category public không bị noindex.
- Chạy test toàn bộ template category.
- Deploy fix.
- Kiểm tra production HTML và URL Inspection.
- Theo dõi impressions và indexation theo nhóm category.

### 28.4. Bài học

Test homepage không đại diện cho mọi template. Mỗi content type quan trọng cần có fixture và assertion riêng. Một test mới phải tái hiện đúng lỗi để ngăn regression.

## 29. Ví dụ thực hành: đổi slug nhưng thiếu redirect

Một biên tập viên đổi slug bài viết từ /blog/seo-checklist sang /kien-thuc/checklist-seo. CMS cập nhật URL mới nhưng không tạo redirect.

### 29.1. Dấu hiệu

- URL mới trả 200.
- URL cũ trả 404.
- Internal links đã chuyển sang URL mới.
- Backlink từ một số website vẫn trỏ URL cũ.
- Referral traffic giảm.

### 29.2. Test cần có

- Khi slug thay đổi, CMS tạo redirect 301 từ slug cũ.
- URL đích trả 200.
- Không có redirect loop.
- Sitemap chỉ chứa URL mới.
- Canonical trỏ URL mới.
- URL cũ không xuất hiện trong internal links.
- Redirect map được thêm vào audit log.

### 29.3. Khắc phục

- Thêm redirect cho URL cũ.
- Test lại URL cũ và mới.
- Kiểm tra backlink nguồn quan trọng.
- Cập nhật publisher nếu có thể.
- Thêm integration test cho workflow đổi slug.

### 29.4. Bài học

CMS nên xem slug change là một hành động có hệ quả SEO, không phải chỉnh sửa văn bản đơn thuần. Redirect phải được tạo, lưu và kiểm thử như một phần của publish transaction.

## 30. Checklist kiểm thử SEO trong CI và nghiệm thu phát hành

### Content và CMS schema
- [ ] Required fields hợp lệ theo content type.
- [ ] Slug và locale đúng.
- [ ] Draft/preview không public ngoài ý muốn.
- [ ] Publish/unpublish workflow hoạt động.
- [ ] SEO title và description fallback đúng.
- [ ] Bulk edit/import có validation và diff.

### HTML và metadata
- [ ] Title không rỗng và không có placeholder.
- [ ] Meta description đúng theo content type.
- [ ] H1 và heading structure hợp lý.
- [ ] Canonical đúng host và URL.
- [ ] Robots meta và X-Robots-Tag đúng.
- [ ] Không có staging hostname trong production.
- [ ] Internal links dùng href hợp lệ.

### Crawl và indexability
- [ ] robots.txt đúng.
- [ ] Sitemap chỉ có URL canonical, public, indexable.
- [ ] Redirect map hợp lệ.
- [ ] Không có redirect loop hoặc chain ngoài ý muốn.
- [ ] URL lỗi có status phù hợp.
- [ ] Hreflang và translation relationship đúng.
- [ ] Faceted navigation có chính sách crawl.

### Structured data và rendering
- [ ] JSON-LD parse được.
- [ ] Structured data khớp nội dung hiển thị.
- [ ] Không có dữ liệu giả hoặc placeholder.
- [ ] Nội dung chính xuất hiện trong rendered DOM.
- [ ] Link và ảnh hoạt động.
- [ ] Không có lỗi JavaScript nghiêm trọng.
- [ ] Console và network errors được kiểm tra.

### Performance và accessibility
- [ ] Lab performance không có regression nghiêm trọng.
- [ ] Field Core Web Vitals được theo dõi riêng.
- [ ] Ảnh có kích thước và alt phù hợp.
- [ ] Layout không có shift ngoài ngưỡng nội bộ.
- [ ] Navigation và nội dung dùng semantic HTML.
- [ ] Mobile template được kiểm tra.

### Release acceptance
- [ ] CI required gates pass.
- [ ] Staging được bảo vệ khỏi index ngoài ý muốn.
- [ ] Đã test từng template/content type.
- [ ] Production smoke tests pass.
- [ ] Sitemap và robots production đúng.
- [ ] Analytics, form và CRM được xác minh.
- [ ] Deployment log có Change ID và timestamp.
- [ ] Ngoại lệ có owner và deadline.
- [ ] Có rollback/forward-fix plan.
- [ ] Có lịch giám sát sau phát hành.

## 31. Tài liệu tham khảo chính thức

- [Google Search Central – SEO Starter Guide](https://developers.google.com/search/docs/fundamentals/seo-starter-guide): nền tảng về cấu trúc website, nội dung, title và liên kết.
- [Google Search Central – Robots meta tag, data-nosnippet, and X-Robots-Tag](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag): cách kiểm soát index và snippet bằng meta/header.
- [Google Search Central – Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): vai trò và giới hạn của robots.txt.
- [Google Search Central – Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): yêu cầu và cách tổ chức XML sitemap.
- [Google Search Central – How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): canonical, tín hiệu hợp nhất URL và các lưu ý.
- [Google Search Central – JavaScript SEO basics](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics): cách Google xử lý JavaScript và nội dung rendered.
- [Google Search Central – Intro to structured data markup](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data): nguyên tắc structured data và tính nhất quán với nội dung.
- [Google Search Central – General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): chính sách chất lượng và điều kiện structured data.
- [Google Search Central – Core Web Vitals and Google Search results](https://developers.google.com/search/docs/appearance/core-web-vitals): vai trò và cách đánh giá Core Web Vitals.
- [web.dev – Web Vitals](https://web.dev/articles/vitals): định nghĩa các chỉ số trải nghiệm và ngưỡng đánh giá.
- [Playwright – Writing tests](https://playwright.dev/docs/writing-tests): cấu trúc browser tests, assertions và test isolation.
- [Lighthouse CI](https://github.com/GoogleChrome/lighthouse-ci): tự động hóa kiểm tra Lighthouse trong quy trình build và CI.

Kiểm thử SEO trong CI giúp biến các quy tắc kỹ thuật quan trọng của CMS thành điều kiện có thể lặp lại và kiểm chứng ở mỗi lần thay đổi. Quy trình tốt bao gồm kiểm tra dữ liệu nội dung, HTML, metadata, canonical, robots, redirect, sitemap, hreflang, structured data, JavaScript rendering và hiệu năng; sau đó nghiệm thu trên staging, xác minh production và theo dõi regression. Release gate phải dựa trên mức độ ảnh hưởng và có cơ chế ngoại lệ rõ ràng. CI xác nhận website phát ra tín hiệu kỹ thuật đúng theo thiết kế; việc Google crawl, index, hiển thị kết quả và người dùng chuyển đổi vẫn cần được theo dõi bằng dữ liệu thực tế sau phát hành.
