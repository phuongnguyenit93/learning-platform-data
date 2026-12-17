# Xác định nguồn phiên tìm kiếm tự nhiên và trang đích trong GA4

Trong SEO Fundamentals, đo lường hiệu quả tìm kiếm tự nhiên cần trả lời được hai câu hỏi: phiên truy cập đến từ nguồn nào và người dùng bắt đầu phiên trên trang nào? Google Analytics 4 (GA4) cung cấp các dimension theo nguồn phiên và trang đích để kết nối hai thông tin này. Khi kết hợp đúng phạm vi dữ liệu, người làm SEO có thể biết nguồn tìm kiếm nào mang lại phiên truy cập, trang đích nào thu hút người dùng và nhóm landing page nào đóng góp vào mục tiêu kinh doanh.

Điểm quan trọng là phải dùng dimension ở cấp phiên (session-scoped). `Session source / medium` và `Session default channel group` mô tả nguồn của phiên hiện tại; `Landing page` hoặc `Landing page + query string` mô tả trang đầu tiên được xem trong phiên. Không nên thay các dimension này bằng `First user source / medium` khi câu hỏi đang cần đo từng phiên truy cập, vì dimension First user phản ánh nguồn đưa người dùng đến website lần đầu.

## 1. Hiểu các khái niệm nguồn phiên và trang đích

### Source, medium và channel group

Trong GA4, nguồn truy cập thường được phân tích qua ba loại dimension:

| Dimension | Ý nghĩa | Ví dụ |
|---|---|---|
| Session source | Nguồn giới thiệu phiên | `google`, `bing`, `duckduckgo`, `newsletter` |
| Session medium | Phương thức hoặc loại nguồn của phiên | `organic`, `cpc`, `referral`, `email`, `(none)` |
| Session source / medium | Kết hợp nguồn và phương thức của phiên | `google / organic`, `bing / organic`, `google / cpc` |
| Session default channel group | Nhóm kênh được GA4 phân loại theo quy tắc mặc định | `Organic Search`, `Paid Search`, `Direct`, `Referral`, `Email` |

`google / organic` thường biểu thị phiên được ghi nhận từ tìm kiếm tự nhiên của Google. `bing / organic` biểu thị nguồn tìm kiếm tự nhiên từ Bing. `google / cpc` thường là phiên từ quảng cáo trả phí của Google. Không nên coi mọi phiên có source là `google` đều là organic; cần xem cả medium hoặc channel group.

Channel group gom nhiều source/medium vào một nhóm dễ đọc. Ví dụ, `Organic Search` thường gom các nguồn tìm kiếm không trả phí được GA4 nhận diện. Danh sách nguồn và quy tắc phân loại có thể thay đổi theo cấu hình channel group của property. Nếu doanh nghiệp tạo custom channel group, hãy kiểm tra quy tắc của nhóm đó trước khi so sánh báo cáo.

### Landing page là gì?

Landing page là trang đầu tiên được xem trong một phiên website. Trong GA4, dimension `Landing page` hoặc `Landing page + query string` phản ánh page path của page view đầu tiên trong phiên, có thể kèm query string.

Ví dụ người dùng bắt đầu phiên tại:

```text
https://example.com/vi/dich-vu/seo/?utm_source=partner&utm_medium=referral
```

Landing page có thể được hiển thị dưới dạng:

```text
/vi/dich-vu/seo/?utm_source=partner&utm_medium=referral
```

Nếu dùng dimension chỉ có đường dẫn, query string có thể không được tách thành một phần hiển thị riêng. Nếu dùng `Landing page + query string`, các URL có tham số khác nhau có thể xuất hiện thành các dòng riêng. Điều này hữu ích khi phân tích campaign hoặc biến thể trang, nhưng cũng có thể làm bảng báo cáo phân mảnh nếu website sinh nhiều tham số không cần thiết.

### Phạm vi phiên và phạm vi người dùng

GA4 có nhiều dimension nguồn truy cập với phạm vi khác nhau. Cần chọn đúng dimension theo câu hỏi:

| Dimension | Phạm vi | Dùng để trả lời |
|---|---|---|
| First user source / medium | Người dùng | Người dùng lần đầu biết đến website qua nguồn nào? |
| Session source / medium | Phiên | Phiên truy cập này được ghi nhận đến từ nguồn nào? |
| Source / medium (event-scoped) | Sự kiện | Nguồn được gắn với sự kiện theo ngữ cảnh attribution của báo cáo là gì? |
| Landing page + query string | Phiên | Phiên bắt đầu trên URL nào? |

Khi phân tích landing page SEO, dùng dimension session-scoped để biết từng phiên bắt đầu từ trang nào và nguồn nào mang phiên đó đến. Nếu dùng `First user source / medium`, một người có thể được ghi nhận là đến lần đầu từ Google, nhưng các phiên sau của họ có thể đến từ email, referral hoặc direct. Hai câu hỏi này không giống nhau.

## 2. Chuẩn bị dữ liệu GA4 trước khi phân tích

Trước khi đọc báo cáo, cần xác nhận GA4 đang thu thập dữ liệu đúng và có thể gán nguồn phiên hợp lý.

### Kiểm tra property và luồng dữ liệu

- Xác nhận đúng GA4 property và web data stream của website.
- Kiểm tra Measurement ID được cài trên các trang cần đo.
- Xác nhận sự kiện `page_view` được ghi nhận khi người dùng xem trang.
- Kiểm tra `session_start` và các sự kiện tương tác cần thiết được thu thập bình thường.
- Đảm bảo các trang trong cùng website dùng cấu hình đo lường thống nhất.
- Kiểm tra cross-domain measurement nếu hành trình người dùng đi qua nhiều domain do doanh nghiệp quản lý.
- Kiểm tra referral exclusions hoặc unwanted referrals nếu có cổng thanh toán và domain trung gian.
- Xác nhận consent mode, cookie banner và chính sách quyền riêng tư không làm mất dữ liệu ngoài dự kiến.

Nếu `page_view` không được gửi trên trang đích, GA4 có thể không xác định landing page như mong muốn. Nếu domain chuyển tiếp làm mất thông tin referrer hoặc session, nguồn phiên có thể bị phân loại sai hoặc bị chia thành nhiều phiên.

### Không gắn UTM lên liên kết kết quả tìm kiếm tự nhiên

UTM dùng để gắn nhãn chiến dịch do doanh nghiệp kiểm soát, chẳng hạn email, quảng cáo hoặc bài đăng đối tác. Không nên thêm `utm_source=google&utm_medium=organic` vào URL website để tự đánh dấu lượt tìm kiếm tự nhiên. Việc gắn UTM vào liên kết kết quả tìm kiếm không thuộc quyền kiểm soát của website và có thể làm sai lệch attribution.

Đối với chiến dịch email hoặc đối tác, dùng quy ước UTM nhất quán, ví dụ `utm_source`, `utm_medium`, `utm_campaign`. Không dùng medium `organic` cho một email hoặc bài đăng trả phí. Nếu các kênh khác bị gắn nhãn sai, báo cáo Organic Search có thể bị phóng đại hoặc giảm giả tạo.

### Kiểm tra dữ liệu thời gian thực và DebugView

Khi vừa triển khai GA4 hoặc thay đổi tag, dùng Realtime và DebugView để kiểm tra:

1. Mở website từ một phiên thử nghiệm có nguồn xác định.
2. Kiểm tra sự kiện `page_view` và `session_start` được gửi.
3. Kiểm tra URL trang, page location và page referrer có hợp lý.
4. Nếu thử UTM, xác nhận campaign source/medium được thu nhận đúng.
5. Kiểm tra hành trình qua các domain có giữ được session và nguồn ban đầu không.

Realtime và DebugView hỗ trợ kiểm tra triển khai; dữ liệu trong báo cáo chuẩn có thể cần thời gian xử lý và không nhất thiết giống hoàn toàn với lần thử nghiệm tức thời.

## 3. Xem nguồn và trang đích trong Landing page report

Đây là cách trực tiếp khi muốn bắt đầu từ trang đích rồi xem nguồn nào đưa người dùng đến từng trang.

### Mở báo cáo Landing page

Trong GA4, mở **Reports → Engagement → Landing page**. Tên mục hoặc vị trí có thể khác nếu người quản trị đã tùy chỉnh collection báo cáo. Nếu không thấy báo cáo, kiểm tra thư viện báo cáo (Library) hoặc quyền truy cập của tài khoản.

Báo cáo thường có dimension `Landing page` và các metric liên quan đến phiên, người dùng hoặc doanh thu. Để phân tích nguồn phiên:

1. Chọn khoảng thời gian cần đánh giá.
2. Thêm secondary dimension bằng nút dấu cộng cạnh dimension chính.
3. Chọn `Session source / medium`.
4. Tìm các dòng `google / organic`, `bing / organic` hoặc các nguồn tìm kiếm tự nhiên khác.
5. So sánh Sessions, Engaged sessions, Engagement rate và các metric chuyển đổi phù hợp.
6. Dùng bộ lọc hoặc ô tìm kiếm để thu hẹp vào một nhóm landing page, thư mục hoặc nguồn.

Ví dụ bảng có thể thể hiện:

| Landing page | Session source / medium | Sessions | Engaged sessions |
|---|---|---:|---:|
| `/vi/dich-vu/seo/` | `google / organic` | 1.240 | 910 |
| `/vi/dich-vu/seo/` | `bing / organic` | 86 | 61 |
| `/vi/blog/kiem-tra-website/` | `google / organic` | 730 | 520 |
| `/vi/blog/kiem-tra-website/` | `google / cpc` | 140 | 102 |

Các con số trên chỉ là dữ liệu minh họa. Bảng cho thấy cùng một landing page có thể nhận phiên từ nhiều nguồn và một source có thể đưa người dùng đến nhiều landing page.

### Khi nào nên dùng Landing page report?

Dùng báo cáo này khi câu hỏi bắt đầu từ trang:

- Trang dịch vụ nào nhận nhiều phiên Organic Search nhất?
- Một landing page nhận phiên từ Google hay từ các công cụ tìm kiếm khác?
- Trang đích nào có nhiều phiên nhưng engagement hoặc chuyển đổi thấp?
- Sau khi cập nhật nội dung, phiên organic đến trang đó thay đổi thế nào?

Nếu cần phân tích chi tiết nhiều dimension, tạo Exploration để tùy chỉnh hàng, cột, metric và bộ lọc.

## 4. Xem trang đích từ Traffic acquisition report

Đây là cách bắt đầu từ nguồn phiên rồi tìm những trang mà nguồn đó dẫn người dùng đến.

### Mở báo cáo Traffic acquisition

Trong GA4, mở **Reports → Acquisition → Traffic acquisition**. Báo cáo này tập trung vào nguồn của các phiên mới, bao gồm cả phiên của người dùng mới và người dùng quay lại.

Dimension chính mặc định thường là `Session default channel group`. Có thể đổi dimension chính sang `Session source / medium`, sau đó thêm secondary dimension `Landing page + query string`.

Các bước:

1. Chọn khoảng thời gian.
2. Đổi dimension chính thành `Session source / medium` nếu cần xem chi tiết nguồn và medium.
3. Thêm secondary dimension `Landing page + query string`.
4. Tìm `google / organic` hoặc lọc channel group `Organic Search`.
5. So sánh các landing page trong từng nguồn.
6. Thêm metric phù hợp như Sessions, Engaged sessions, Key events hoặc Total revenue nếu property có cấu hình.

Nếu muốn xem tổng thể tất cả công cụ tìm kiếm không trả phí, lọc theo `Session default channel group = Organic Search`. Nếu chỉ muốn xem Google Search tự nhiên, lọc theo `Session source / medium = google / organic`. Hai bộ lọc trả lời hai câu hỏi khác nhau.

### Phân biệt Traffic acquisition và User acquisition

| Báo cáo | Dimension điển hình | Phạm vi | Câu hỏi phù hợp |
|---|---|---|---|
| Traffic acquisition | Session source, Session medium, Session source / medium, Session default channel group | Phiên | Những phiên truy cập đến từ đâu? |
| User acquisition | First user source, First user medium, First user source / medium, First user default channel group | Người dùng | Người dùng lần đầu được thu hút từ đâu? |

Ví dụ, một người lần đầu đến từ Google Organic, sau đó quay lại qua email và lần khác nhập trực tiếp URL. User acquisition giúp phân tích nguồn đầu tiên đưa người đó đến website; Traffic acquisition phân tích nguồn gắn với từng phiên. Không dùng hai báo cáo thay thế cho nhau khi đo hiệu quả từng phiên SEO.

## 5. Tạo Exploration để kết hợp nguồn phiên và landing page

Khi báo cáo chuẩn không có dimension hoặc metric mong muốn, dùng Explore để tạo bảng phân tích riêng.

### Cấu hình Free form

1. Mở **Explore → Free form**.
2. Trong Variables, thêm các dimension:
   - `Landing page + query string`.
   - `Session source / medium`.
   - `Session default channel group`.
   - `Device category` và `Country` nếu cần phân đoạn.
3. Thêm các metric:
   - `Sessions`.
   - `Engaged sessions`.
   - `Engagement rate`.
   - `Key events`.
   - `Session key event rate`.
   - `Total revenue` nếu website có cấu hình doanh thu.
4. Kéo `Landing page + query string` vào Rows.
5. Kéo `Session source / medium` vào Rows dưới landing page để xem chi tiết nguồn theo trang.
6. Kéo các metric cần thiết vào Values.
7. Thêm filter `Session default channel group` khớp chính xác `Organic Search`.
8. Chọn khoảng thời gian, kiểm tra tổng Sessions và lưu exploration với tên dễ hiểu.

Ví dụ bố cục:

```text
Exploration: Organic landing pages

Rows:
  1. Landing page + query string
  2. Session source / medium

Values:
  - Sessions
  - Engaged sessions
  - Engagement rate
  - Key events
  - Session key event rate

Filters:
  Session default channel group exactly matches Organic Search

Date range:
  Khoảng thời gian cần đánh giá
```

Nếu bảng quá nhiều dòng do query string hoặc tham số tracking, cân nhắc dùng dimension `Landing page` không kèm query string hoặc tạo bộ lọc loại trừ các tham số không cần phân tích. Không xóa tham số có ý nghĩa nghiệp vụ như mã chiến dịch hoặc biến thể nội dung trước khi hiểu tác động của chúng.

### Cách đọc bảng

- Landing page là nhóm trang bắt đầu phiên.
- Session source / medium cho biết nguồn và phương thức của phiên.
- Sessions cho biết số phiên, không phải số người dùng duy nhất.
- Engaged sessions và Engagement rate giúp xem chất lượng tương tác theo định nghĩa GA4.
- Key events và Session key event rate giúp đánh giá hành động quan trọng đã cấu hình.
- Total revenue có ý nghĩa khi sự kiện mua hàng/doanh thu được thu thập và cấu hình đúng.

Một trang có nhiều phiên organic nhưng ít key events có thể cần xem lại mức độ phù hợp giữa truy vấn, nội dung, CTA và hành trình sau khi vào trang. Tuy nhiên, không nên kết luận nội dung kém chỉ từ một metric; cần xem loại trang, mục tiêu của trang và hành động người dùng kỳ vọng.

## 6. Lọc đúng Organic Search

### Dùng Session default channel group

Đây là cách thuận tiện để xem tổng thể các phiên thuộc nhóm tìm kiếm tự nhiên theo quy tắc channel grouping của GA4.

Trong báo cáo hoặc Exploration, thêm filter:

```text
Dimension: Session default channel group
Condition: exactly matches
Value: Organic Search
```

Nếu property dùng custom channel group, cần kiểm tra xem đang lọc nhóm mặc định hay nhóm tùy chỉnh. Tên nhóm và quy tắc phân loại có thể khác nhau giữa các báo cáo.

### Dùng Session source / medium

Nếu cần tách từng công cụ tìm kiếm, dùng `Session source / medium`:

```text
google / organic
bing / organic
duckduckgo / organic
yahoo / organic
```

Danh sách trên chỉ là ví dụ; nguồn thực tế phụ thuộc người dùng và cách GA4 nhận diện referrer. Lọc `google / organic` chỉ cho biết các phiên được gán vào cặp nguồn/medium đó, không đại diện cho mọi phiên Organic Search.

### Khi source/medium và channel group không khớp kỳ vọng

Kiểm tra:

- Medium có được gắn đúng là `organic` không?
- UTM từ email, social hoặc đối tác có bị dùng sai quy ước không?
- Custom channel group có thay đổi điều kiện phân loại không?
- Domain tìm kiếm có được GA4 nhận diện là search engine không?
- Referrer có bị mất khi chuyển hướng hoặc qua cổng trung gian không?
- Có cấu hình cross-domain và unwanted referrals phù hợp không?

Không tự sửa dữ liệu lịch sử bằng cách thay nhãn báo cáo nếu chưa xác định nguyên nhân. Sửa quy ước tagging và cấu hình để dữ liệu tương lai nhất quán hơn.

## 7. Chọn metric để đánh giá landing page SEO

Không phải trang có nhiều Sessions nhất luôn là trang SEO hiệu quả nhất. Hãy chọn metric theo vai trò của landing page.

| Metric | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Sessions | Số phiên bắt đầu trên website trong phạm vi báo cáo | Đo lượng phiên được ghi nhận từ nguồn và landing page |
| Engaged sessions | Phiên đáp ứng tiêu chí engaged session của GA4 | Đánh giá mức tương tác có ý nghĩa |
| Engagement rate | Tỷ lệ engaged sessions trên tổng sessions | So sánh chất lượng tương tác giữa nhóm landing page tương đồng |
| Key events | Số lần sự kiện được đánh dấu là key event xảy ra | Theo dõi hành động kinh doanh như gửi form, đăng ký hoặc mua hàng |
| Session key event rate | Tỷ lệ phiên có ít nhất một key event | Đánh giá tỷ lệ phiên tạo ra hành động quan trọng |
| Total revenue | Tổng doanh thu được ghi nhận theo cấu hình GA4 | Đánh giá landing page thương mại khi tracking doanh thu chính xác |

Engaged session trong GA4 thường dựa trên một trong các điều kiện như thời lượng tương tác tối thiểu, có key event hoặc có ít nhất hai page/screen views theo định nghĩa hiện hành của GA4. Kiểm tra tài liệu và cấu hình property khi so sánh qua các giai đoạn nếu thiết lập session hoặc key event đã thay đổi.

### Đọc metric trong bối cảnh trang

- Trang bài viết thông tin có thể được đánh giá qua engaged sessions, engagement rate, lượt xem nội dung liên quan và hành động tiếp theo.
- Trang dịch vụ có thể ưu tiên form gửi thành công, cuộc gọi hoặc yêu cầu tư vấn được ghi nhận.
- Trang sản phẩm có thể ưu tiên add-to-cart, begin checkout, purchase và revenue.
- Trang địa phương có thể quan tâm đến click gọi điện, chỉ đường hoặc yêu cầu đặt lịch nếu các sự kiện đã được cấu hình.

Không so sánh trực tiếp engagement rate giữa trang bài viết dài và trang liên hệ ngắn mà không xét mục tiêu khác nhau. Một trang liên hệ có thể hoàn thành nhiệm vụ nhanh dù thời gian tương tác thấp.

## 8. Phân tích landing page theo nguồn, thiết bị và thị trường

Sau khi có bảng nguồn phiên và trang đích, phân đoạn để tìm khác biệt có ý nghĩa.

### Theo công cụ tìm kiếm

So sánh `google / organic`, `bing / organic` và các nguồn khác. Nếu một nguồn có Sessions thấp nhưng Engagement rate hoặc key event rate cao, xem xét mức độ phù hợp của người dùng và quy mô truy vấn. Không kết luận nguồn nào tốt hơn chỉ dựa vào một khoảng thời gian ngắn hoặc mẫu nhỏ.

### Theo thiết bị

Thêm `Device category` để so sánh mobile, desktop và tablet. Nếu landing page nhận nhiều phiên organic trên mobile nhưng tỷ lệ chuyển đổi thấp, kiểm tra tốc độ, bố cục, form, nút CTA và khả năng đọc trên thiết bị đó. Kết hợp Core Web Vitals và kiểm tra thực tế nếu cần.

### Theo quốc gia

Thêm `Country` để phân tích các thị trường. Nếu một trang tiếng Việt nhận phiên từ nhiều quốc gia, hãy kiểm tra nội dung, tiền tệ, thông tin giao hàng và phiên bản ngôn ngữ. Không suy ra người dùng thuộc thị trường mục tiêu chỉ từ ngôn ngữ của truy vấn hoặc nội dung trang.

### Theo loại landing page

Có thể nhóm URL theo thư mục hoặc quy tắc đặt tên:

- `/blog/` hoặc `/huong-dan/`: nội dung thông tin.
- `/dich-vu/`: trang dịch vụ.
- `/san-pham/`: trang sản phẩm.
- `/danh-muc/`: trang danh mục.
- `/dia-diem/`: trang địa phương.

Nếu website dùng cấu trúc URL khác, hãy tạo nhóm theo quy tắc thực tế. Không giả định mọi trang trong một thư mục có cùng mục tiêu; cần xem template và nội dung cụ thể.

## 9. Đối chiếu GA4 với Google Search Console

GA4 và Search Console đo hai phần khác nhau của hành trình tìm kiếm.

| Nguồn | Chỉ số chính | Câu hỏi trả lời |
|---|---|---|
| Google Search Console | Organic Google Search clicks, impressions, CTR, average position | Website xuất hiện và nhận lượt nhấp trên Google Search như thế nào? |
| GA4 | Sessions, Engaged sessions, Key events, revenue | Sau khi đến website, phiên truy cập và hành động của người dùng ra sao? |

Search Console đo lượt nhấp từ kết quả tìm kiếm Google theo định nghĩa của báo cáo. GA4 đo phiên được ghi nhận trên website theo cấu hình tracking và quy tắc attribution. Vì vậy, Search Console clicks không bằng GA4 Organic Search sessions. Một lượt nhấp có thể không tạo session được ghi nhận do người dùng rời trang trước khi tag chạy, consent, lỗi tải, chặn tracking hoặc khác biệt về thời gian và định nghĩa.

### Kết nối Search Console với GA4

Nếu property đủ điều kiện và người dùng có quyền phù hợp, có thể liên kết Search Console với GA4 để xem các báo cáo Google organic search trong Analytics. Các báo cáo tích hợp có giới hạn dimension và metric tương thích; chúng dùng dữ liệu Search Console cho click/impression và một số dimension Analytics như landing page, country hoặc device.

Không trộn metric Search Console và GA4 như thể chúng có cùng định nghĩa. Khi so sánh, dùng landing page và khoảng thời gian tương thích, kiểm tra timezone và property, rồi phân tích chênh lệch như một phần của đo lường.

### Dùng hai nguồn để tìm cơ hội

- Search Console có impressions cao, CTR thấp: kiểm tra truy vấn, title, snippet và mức phù hợp của trang đích.
- Search Console clicks tốt, GA4 sessions thấp bất thường: kiểm tra tag, consent, redirect, tốc độ tải và session attribution.
- GA4 Organic Search sessions cao nhưng key events thấp: xem lại intent, nội dung, CTA, form và trang tiếp theo.
- Một landing page nhận nhiều truy vấn không liên quan: xem cấu trúc nội dung và khả năng đáp ứng intent; Search Console giúp tìm truy vấn cụ thể.
- GA4 cho thấy nguồn tìm kiếm khác ngoài Google có chất lượng tốt: đánh giá landing page và nguồn đó riêng, vì báo cáo Search Console tích hợp chủ yếu phản ánh Google Search.

## 10. Xử lý các giá trị Direct, Unassigned và (not set)

### Direct / (none)

`(direct) / (none)` thường xuất hiện khi GA4 không có thông tin referrer hoặc campaign đủ để xác định nguồn. Nó có thể gồm người dùng nhập URL, dùng bookmark, mở liên kết không truyền referrer hoặc một số trường hợp mất thông tin attribution.

Không nên mặc định mọi Direct đều là truy cập gõ URL. Nếu Direct tăng đột ngột sau migration hoặc thay đổi consent, hãy kiểm tra:

- Redirect có giữ query string và thông tin chiến dịch không?
- Cross-domain measurement có cấu hình đúng không?
- Cổng thanh toán hoặc domain trung gian có làm đứt session không?
- Có thay đổi cookie, consent hoặc tag manager không?
- Link từ email, ứng dụng hoặc tài liệu có thiếu UTM khi cần đo chiến dịch không?

### Unassigned

`Unassigned` thường cho biết GA4 không gán phiên hoặc sự kiện vào channel group hiện hành theo quy tắc phân loại. Kiểm tra source/medium gốc, giá trị UTM, custom channel group và thời điểm thay đổi quy tắc. Không tự coi Unassigned là Organic Search.

### (not set)

`(not set)` có thể xuất hiện khi dimension không có giá trị phù hợp trong dữ liệu được báo cáo. Với landing page, trường hợp này có thể xảy ra khi session không có page_view đủ để xác định trang đầu tiên hoặc dữ liệu được gửi theo cách không cung cấp thông tin trang. Với nguồn phiên, có thể có vấn đề tagging hoặc sự kiện không gắn với session như mong đợi.

Khi thấy tỷ lệ `(not set)` tăng:

1. Xem dimension nào có `(not set)` — source/medium hay landing page.
2. Kiểm tra sự kiện `session_start`, `page_view` và `page_location`.
3. Kiểm tra Measurement Protocol, server-side tagging hoặc sự kiện import nếu có.
4. Đối chiếu Realtime, DebugView và cấu hình tag trên URL mẫu.
5. Xác định thay đổi nào trùng thời điểm trước khi kết luận nguyên nhân.

## 11. Ví dụ thực hành: tìm nguồn Organic Search và landing page

Một website dịch vụ muốn biết trang nào nhận nhiều phiên tìm kiếm tự nhiên và trang nào tạo khách hàng tiềm năng. Nhóm phân tích chọn khoảng thời gian 30 ngày và lọc `Session default channel group = Organic Search`.

### Bảng Exploration minh họa

| Landing page | Source / medium | Sessions | Engaged sessions | Key events |
|---|---|---:|---:|---:|
| `/vi/dich-vu/seo/` | `google / organic` | 1.240 | 910 | 38 |
| `/vi/huong-dan/seo-ky-thuat/` | `google / organic` | 980 | 760 | 12 |
| `/vi/blog/kiem-tra-website/` | `bing / organic` | 160 | 118 | 5 |
| `/vi/dich-vu/seo/` | `bing / organic` | 86 | 61 | 4 |

Đây là số liệu giả định để minh họa cách đọc báo cáo, không phải benchmark ngành.

### Diễn giải

- Trang dịch vụ nhận nhiều phiên từ Google Organic và có số key events cao nhất trong mẫu. Nhóm cần kiểm tra chất lượng lead và tỷ lệ phiên tạo key event để hiểu hiệu quả thực.
- Bài hướng dẫn có nhiều phiên và engaged sessions nhưng ít key events. Điều này có thể phù hợp với mục tiêu giáo dục; nếu muốn hỗ trợ chuyển đổi, hãy xem liên kết nội bộ và hành trình từ bài viết đến trang dịch vụ.
- Trang kiểm tra website nhận phiên từ Bing Organic. Dù quy mô nhỏ hơn, cần xem truy vấn và chuyển đổi trước khi quyết định có đầu tư nội dung riêng cho nguồn này không.
- Cùng một trang dịch vụ nhận phiên từ nhiều công cụ tìm kiếm. Không nên cộng trùng người dùng hoặc nhầm số phiên với số người.

### Hành động tiếp theo

1. Mở Search Console để xem truy vấn, impressions, clicks và CTR của từng landing page.
2. Xem GA4 Path exploration để hiểu người dùng đi đâu sau landing page.
3. Kiểm tra key event đã được cấu hình đúng và không đếm trùng.
4. Phân đoạn mobile/desktop và quốc gia để phát hiện khác biệt trải nghiệm.
5. Lập giả thuyết cải thiện nội dung hoặc CTA, sau đó theo dõi cùng metric trước và sau thay đổi.

## 12. Mẫu quy trình báo cáo định kỳ

Có thể dùng quy trình sau mỗi tuần hoặc mỗi tháng tùy lượng truy cập:

**Bước 1 — Chốt phạm vi:** chọn property, khoảng thời gian, thị trường và loại thiết bị; ghi nhận thay đổi tracking hoặc website trong kỳ.

**Bước 2 — Lọc phiên Organic Search:** dùng `Session default channel group = Organic Search` để xem tổng quan, sau đó dùng `Session source / medium` để tách công cụ tìm kiếm.

**Bước 3 — Xác định landing page:** thêm `Landing page` hoặc `Landing page + query string`; sắp xếp theo Sessions và xem nhóm trang quan trọng.

**Bước 4 — Đánh giá chất lượng:** thêm Engaged sessions, Engagement rate, Key events, Session key event rate hoặc revenue theo mục tiêu trang.

**Bước 5 — Phân đoạn:** kiểm tra theo device category, country và nhóm nội dung; tránh chia quá nhỏ khi dữ liệu ít.

**Bước 6 — Đối chiếu Search Console:** xem truy vấn, impressions, clicks và CTR cho landing page cần điều tra; ghi rõ khác biệt định nghĩa với GA4.

**Bước 7 — Đề xuất hành động:** nêu phát hiện, bằng chứng, giả thuyết nguyên nhân, hành động, người phụ trách và mốc đo lại.

### Mẫu ghi nhận

```text
PROPERTY:
KHOẢNG THỜI GIAN:
PROPERTY / TIME ZONE:
FILTER:
  Session default channel group = Organic Search

DIMENSIONS:
  Landing page + query string
  Session source / medium
  Country / Device category (nếu cần)

METRICS:
  Sessions
  Engaged sessions
  Engagement rate
  Key events
  Session key event rate
  Total revenue (nếu phù hợp)

TOP LANDING PAGES:
- URL:
- Source / medium:
- Sessions:
- Engagement rate:
- Key events / revenue:
- Ghi chú:

ĐỐI CHIẾU SEARCH CONSOLE:
- Clicks:
- Impressions:
- CTR:
- Average position:
- Truy vấn đáng chú ý:

PHÁT HIỆN / HÀNH ĐỘNG:
- Bằng chứng:
- Giả thuyết:
- Việc cần làm:
- Người phụ trách:
- Ngày đánh giá lại:
```

## 13. Sai lầm thường gặp khi đo nguồn phiên và trang đích

**Dùng First user source để trả lời câu hỏi về phiên.** Dimension người dùng đầu tiên không phản ánh nguồn của từng session. Dùng Session source/medium trong Traffic acquisition khi cần đo phiên.

**Coi mọi phiên từ Google là Organic Search.** Google có thể là nguồn quảng cáo, organic hoặc nguồn khác. Kiểm tra medium và channel group.

**Chỉ lọc `google / organic` rồi gọi đó là toàn bộ SEO.** Cách lọc này chỉ xem nguồn Google; dùng Organic Search channel group nếu cần tổng hợp các công cụ tìm kiếm tự nhiên được GA4 phân loại.

**Nhầm Sessions với Search Console clicks.** Hai nguồn có định nghĩa và cách thu thập khác nhau. Dùng chúng để đối chiếu, không yêu cầu số phải bằng nhau.

**Coi Landing page là mọi trang được xem.** Landing page chỉ là trang đầu tiên trong phiên. Muốn xem mọi trang người dùng truy cập, dùng Pages and screens hoặc Exploration phù hợp.

**Không kiểm tra query string.** Tham số có thể tạo nhiều dòng landing page. Chọn dimension có hoặc không có query string theo câu hỏi phân tích.

**Gắn UTM sai cho liên kết SEO.** Không tự gắn UTM vào kết quả tìm kiếm tự nhiên; điều này có thể làm sai nguồn phiên.

**Coi Direct là người dùng nhập URL.** Direct còn có thể phát sinh khi thông tin nguồn bị mất. Kiểm tra redirect, referrer, cross-domain và consent.

**Bỏ qua `(not set)` và Unassigned.** Đây có thể là dấu hiệu thiếu dữ liệu hoặc cấu hình phân loại chưa đúng. Xác định dimension và sự kiện liên quan trước khi kết luận.

**Đánh giá trang chỉ bằng Sessions.** Kết hợp engagement và key events theo mục tiêu thực tế của trang.

## 14. Checklist kiểm tra trước khi kết luận

**Cấu hình dữ liệu**

- [ ] Đã xác nhận đúng GA4 property và web data stream.
- [ ] `page_view` và `session_start` được thu thập trên các trang cần đo.
- [ ] Cross-domain, referral exclusions và consent được kiểm tra khi phù hợp.
- [ ] UTM được dùng nhất quán cho chiến dịch do doanh nghiệp kiểm soát; không gắn UTM vào kết quả SEO.

**Dimension và báo cáo**

- [ ] Đã dùng `Session source / medium` hoặc `Session default channel group` để phân tích phiên.
- [ ] Không nhầm `First user source / medium` với nguồn của từng phiên.
- [ ] Đã chọn `Landing page` hoặc `Landing page + query string` phù hợp câu hỏi.
- [ ] Đã lọc `Organic Search` hoặc source/medium cụ thể theo đúng mục tiêu.
- [ ] Đã kiểm tra Landing page report, Traffic acquisition hoặc Exploration với dimension cần thiết.

**Đánh giá hiệu quả**

- [ ] Đã xem Sessions cùng Engaged sessions và Engagement rate.
- [ ] Đã xem Key events, Session key event rate hoặc revenue nếu phù hợp.
- [ ] Đã phân đoạn theo nguồn, thiết bị, quốc gia hoặc nhóm landing page khi dữ liệu đủ lớn.
- [ ] Đã kiểm tra Direct, Unassigned và `(not set)` nếu tỷ lệ bất thường.
- [ ] Đã đối chiếu Search Console và ghi rõ khác biệt giữa clicks với sessions.
- [ ] Kết luận có bằng chứng, giới hạn và hành động theo dõi.

## Tài liệu tham khảo chính thức

- [GA4 — Landing page report](https://support.google.com/analytics/answer/12931766)
- [GA4 — Traffic acquisition report](https://support.google.com/analytics/answer/12923437)
- [User acquisition report và Traffic acquisition report](https://support.google.com/analytics/answer/14731736)
- [Campaigns and traffic sources](https://support.google.com/analytics/answer/11242841)
- [Google organic search traffic report](https://support.google.com/analytics/answer/13682863)

## Kết luận

Để xác định nguồn phiên tìm kiếm tự nhiên và trang đích trong GA4, hãy dùng dimension session-scoped: `Session source / medium` hoặc `Session default channel group` kết hợp `Landing page` hoặc `Landing page + query string`. Landing page report phù hợp khi bắt đầu từ trang; Traffic acquisition phù hợp khi bắt đầu từ nguồn; Explore hữu ích khi cần kết hợp nhiều dimension và metric. Phân biệt nguồn phiên với nguồn người dùng đầu tiên, kiểm tra tracking và UTM, rồi đánh giá Sessions cùng các chỉ số tương tác và chuyển đổi. Đối chiếu Search Console để hiểu truy vấn và lượt nhấp Google, đồng thời ghi nhận rõ rằng clicks và sessions không phải cùng một đơn vị đo.
