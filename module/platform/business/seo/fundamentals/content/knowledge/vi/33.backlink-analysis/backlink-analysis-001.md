# Thu thập dữ liệu backlink từ nhiều nguồn và nhận diện giới hạn bao phủ

Phân tích backlink bắt đầu bằng việc hiểu dữ liệu đang có và dữ liệu nào còn thiếu. Không một công cụ đơn lẻ nào cung cấp danh sách hoàn chỉnh mọi liên kết trỏ tới một website. Google Search Console phản ánh một phần dữ liệu Google chọn hiển thị cho chủ sở hữu website; Bing Webmaster Tools phản ánh góc nhìn từ hệ thống của Bing; các nền tảng SEO bên thứ ba dùng crawler, chỉ mục và quy tắc xử lý riêng; analytics và server log chỉ ghi nhận những tương tác mà hệ thống đo được. Mỗi nguồn có phạm vi, độ trễ, cách chuẩn hóa và giới hạn khác nhau.

Vì vậy, số backlink hoặc referring domains giữa hai công cụ có thể chênh lệch đáng kể mà không có nghĩa một công cụ chắc chắn sai. Một bộ dữ liệu tốt cần ghi rõ nguồn, thời điểm thu thập, phạm vi URL, cách chuẩn hóa, mức trùng lặp và những loại liên kết có thể chưa được phát hiện. Mục tiêu là xây dựng một bức tranh đủ tin cậy để ra quyết định, đồng thời biết phần nào vẫn chưa quan sát được.

Bài học này hướng dẫn xác định đơn vị dữ liệu backlink, thu thập từ nhiều nguồn, hiểu cách các nguồn phát hiện liên kết, chuẩn hóa và hợp nhất dữ liệu, đo mức giao nhau và phần dữ liệu bổ sung, đánh giá giới hạn bao phủ, kiểm tra chất lượng liên kết, lưu lịch sử và xây dựng quy trình thu thập có thể lặp lại.

## 1. Backlink data là gì và cần thu thập những gì?

Backlink là liên kết từ một trang web bên ngoài trỏ tới một URL trên website đang phân tích. Trong phân tích liên kết, cần phân biệt trang nguồn, trang đích, website nguồn và mối quan hệ giữa chúng.

### Các đơn vị dữ liệu cơ bản

| Đơn vị | Ý nghĩa | Ví dụ |
|---|---|---|
| Backlink | Một liên kết từ trang nguồn tới trang đích | example.org/article trỏ tới /guide/ |
| Source URL | URL trang chứa liên kết | example.org/article |
| Target URL | URL trên website nhận liên kết | mysite.vn/guide/ |
| Referring page | Trang nguồn có ít nhất một liên kết tới website | Một bài viết trên báo |
| Referring domain | Tên miền nguồn có liên kết tới website | example.org |
| Anchor text | Nội dung hiển thị của liên kết | hướng dẫn SEO |
| Link attribute | Thuộc tính như nofollow, sponsored, ugc | rel=nofollow |
| Link placement | Vị trí liên kết trong trang | Nội dung chính, footer, bình luận |
| First seen | Thời điểm công cụ lần đầu phát hiện | Ngày crawler ghi nhận |
| Last seen | Thời điểm gần nhất công cụ xác nhận | Ngày kiểm tra gần nhất |

Một referring domain có thể chứa hàng trăm hoặc hàng nghìn backlink. Vì vậy, số backlink và số referring domains trả lời hai câu hỏi khác nhau. Một website có nhiều liên kết từ một domain chưa chắc có độ đa dạng nguồn tốt.

### Phân biệt link graph và referral traffic

Backlink là quan hệ liên kết có thể tồn tại dù không ai nhấp vào. Referral traffic là lượt truy cập được analytics ghi nhận khi người dùng đi từ một nguồn khác tới website.

- Một backlink có thể không tạo referral session nào.
- Một referral session có thể đến từ ứng dụng, email hoặc nguồn không phải backlink HTML thông thường.
- Một liên kết có thể bị trình duyệt hoặc chính sách referrer làm mất thông tin nguồn.
- Một trang có backlink nhưng không có click vẫn có thể là một phần của link graph mà crawler phát hiện.

Không dùng analytics để thay thế dữ liệu backlink, cũng không dùng backlink count để suy ra lượng người truy cập.

## 2. Xác định phạm vi trước khi thu thập

Dữ liệu giữa các nguồn chỉ có thể so sánh khi phạm vi được xác định rõ.

### Chọn đối tượng phân tích

Có thể thu thập theo:
- Toàn bộ domain.
- Hostname hoặc subdomain.
- Một thư mục.
- Một URL cụ thể.
- Một nhóm URL như trang sản phẩm hoặc bài viết.
- Một domain đối thủ.
- Một thị trường hoặc locale.

Ví dụ, example.com, shop.example.com và blog.example.com có thể được công cụ báo cáo theo các phạm vi khác nhau. Một báo cáo domain-wide có thể bao gồm subdomain; báo cáo URL-prefix có thể chỉ gồm đúng giao thức, hostname và đường dẫn đã khai báo.

### Ghi lại loại phạm vi

Mỗi lần xuất dữ liệu cần lưu:
- Domain hoặc URL mục tiêu.
- Phạm vi: domain, subdomain, prefix hay exact URL.
- Có bao gồm subdomain hay không.
- Có bao gồm HTTP và HTTPS hay không.
- Có bao gồm các phiên bản www/non-www hay không.
- Thị trường và thời gian thu thập.
- Bộ lọc áp dụng trong công cụ.
- Ngày xuất dữ liệu.

Không so sánh hai con số tổng nếu một nguồn đang báo cáo toàn domain còn nguồn kia chỉ báo cáo một thư mục.

### Chọn nhóm URL đích

Nếu website có nhiều loại trang, nên gắn nhãn target:
- Homepage.
- Category.
- Product.
- Article/resource.
- Location page.
- Campaign hoặc landing page.
- Redirect hoặc URL đã ngừng hoạt động.

Phân loại giúp biết backlink đang hỗ trợ khu vực nào của website, thay vì chỉ nhìn tổng số liên kết.

## 3. Nguồn thứ nhất: Google Search Console Links report

Google Search Console (GSC) cung cấp báo cáo Links để chủ sở hữu website xem một số thông tin về liên kết mà Google ghi nhận cho property.

### Các nhóm dữ liệu thường có

Báo cáo Links có thể thể hiện:
- Top linking sites.
- Top linked pages.
- Top linking text.
- Một số chi tiết về trang hoặc website liên kết.

Dữ liệu này hữu ích để xem những domain và trang đích mà Google chọn đưa vào báo cáo. Có thể xuất dữ liệu từ giao diện để phân tích sâu hơn.

### Giá trị của GSC

- Gắn với property mà doanh nghiệp quản lý.
- Cho biết một phần góc nhìn của Google về liên kết tới website.
- Hữu ích để kiểm tra trang đích được liên kết.
- Hỗ trợ phát hiện một số domain hoặc anchor text cần rà soát.
- Có thể so sánh với dữ liệu crawler bên thứ ba để tìm phần khác biệt.

### Giới hạn cần hiểu

GSC Links report không phải danh sách đầy đủ mọi backlink mà Google biết hoặc dùng trong hệ thống. Báo cáo có thể dùng mẫu dữ liệu và giới hạn lượng dòng xuất; các nhóm dữ liệu trong giao diện không nhất thiết cộng lại thành một tập liên kết duy nhất.

Một số giới hạn:
- Không phải mọi liên kết đã biết đều xuất hiện.
- Không phải dữ liệu realtime.
- Không cung cấp đầy đủ lịch sử first seen/last seen cho từng liên kết.
- Không phải lúc nào cũng cho biết vị trí liên kết trong HTML.
- Không thể dùng số dòng xuất ra làm tổng số backlink chính xác.
- Dữ liệu có thể thay đổi khi Google cập nhật cách xử lý hoặc báo cáo.

### Cách dùng phù hợp

Dùng GSC để:
1. Xem những linking site và linked page Google đang hiển thị.
2. Xuất các bảng có liên quan.
3. Lưu ngày và phạm vi property.
4. Đối chiếu với các nguồn khác.
5. Điều tra các domain hoặc trang đích quan trọng.

Không kết luận một domain không xuất hiện trong GSC là Google hoàn toàn không biết tới liên kết đó. Cũng không kết luận mọi liên kết trong báo cáo đều đang truyền tín hiệu xếp hạng.

## 4. Nguồn thứ hai: Bing Webmaster Tools

Bing Webmaster Tools có báo cáo Backlinks giúp chủ sở hữu website xem dữ liệu liên kết theo hệ sinh thái tìm kiếm của Bing.

### Dữ liệu có thể hữu ích

Tùy phiên bản công cụ, báo cáo có thể cung cấp:
- Referring domains.
- Backlinks hoặc trang nguồn.
- Anchor text.
- Trang đích.
- Thông tin so sánh domain hoặc đối thủ trong một số tính năng.

Cần kiểm tra trường dữ liệu thực tế trong giao diện trước khi xây pipeline xuất dữ liệu, vì sản phẩm và cách trình bày có thể thay đổi.

### Vì sao dữ liệu Bing khác Google?

- Bing và Google có crawler, hệ thống phát hiện và chỉ mục riêng.
- Tần suất crawl và khả năng truy cập nguồn khác nhau.
- Cách chọn, chuẩn hóa và hiển thị dữ liệu khác nhau.
- Mỗi nền tảng có thể biết tới các URL hoặc liên kết khác nhau.
- Phạm vi property và điều kiện xác minh khác nhau.

Do đó, không nên lấy chênh lệch giữa GSC và Bing làm bằng chứng rằng một hệ thống đang bỏ sót hoặc đánh giá sai toàn bộ link graph.

### Cách sử dụng

Bing là nguồn bổ sung hữu ích:
- Thu thập thêm domain và trang nguồn.
- Tìm các liên kết không xuất hiện trong GSC.
- Đối chiếu trang đích và anchor.
- Ghi rõ đây là dữ liệu do Bing Webmaster Tools cung cấp.
- Không gộp số liệu thô với GSC khi chưa chuẩn hóa phạm vi.

## 5. Nguồn thứ ba: nền tảng SEO bên thứ ba

Các nền tảng như Ahrefs, Semrush, Majestic và Moz xây dựng cơ sở dữ liệu backlink bằng crawler và hệ thống xử lý riêng. Chúng giúp nghiên cứu website của chính mình và đối thủ, nhưng mỗi nền tảng chỉ phản ánh chỉ mục mà họ thu thập và duy trì được.

### Cách các nền tảng tạo dữ liệu

Một nền tảng có thể:
1. Khám phá URL từ seed list, liên kết đã biết, sitemap hoặc nguồn dữ liệu khác.
2. Crawl trang nguồn.
3. Phân tích liên kết trỏ ra ngoài.
4. Chuẩn hóa URL và domain.
5. Lưu trạng thái và thuộc tính liên kết.
6. Cập nhật chỉ mục theo lịch hoặc mức ưu tiên.
7. Tính các chỉ số riêng như domain rating, authority hoặc trust metrics.

Mỗi công cụ có crawler, ngân sách crawl, ưu tiên URL, quy tắc canonicalization và chu kỳ refresh khác nhau.

### Giá trị

- Có thể nghiên cứu đối thủ không thuộc quyền quản lý.
- Thường cung cấp dữ liệu chi tiết về source URL, target URL, anchor và thuộc tính liên kết.
- Hỗ trợ xem lịch sử phát hiện hoặc mất liên kết tùy sản phẩm.
- Có bộ lọc theo loại link, domain, trang đích hoặc chỉ số.
- Hữu ích cho nghiên cứu cơ hội liên kết và so sánh tương đối.

### Giới hạn

- Không crawler nào có thể truy cập mọi trang web.
- Trang bị chặn, yêu cầu đăng nhập, lỗi máy chủ hoặc render phức tạp có thể không được thu thập.
- URL có thể đã thay đổi hoặc xóa sau lần crawler phát hiện.
- Một công cụ có thể phát hiện liên kết nhưng chưa cập nhật trạng thái mất.
- Một công cụ có thể chuẩn hóa nhiều URL về một URL, công cụ khác giữ chúng riêng.
- Các chỉ số authority/trust là chỉ số nội bộ của nhà cung cấp, không phải chỉ số Google công bố.
- Dữ liệu đối thủ thường không thể được xác minh bằng property owner như GSC.

### Không chọn công cụ theo tổng số backlink lớn nhất

Một công cụ báo cáo nhiều liên kết hơn không tự động chính xác hơn. Con số có thể cao do:
- Bao gồm nhiều bản URL trùng.
- Đếm sitewide links theo từng trang.
- Crawl nhiều URL tham số.
- Giữ liên kết cũ lâu hơn.
- Chuẩn hóa subdomain khác nhau.
- Có phạm vi target rộng hơn.

Nên đánh giá công cụ qua khả năng hỗ trợ câu hỏi cụ thể, độ mới, chi tiết dữ liệu, khả năng xuất và tính nhất quán theo thời gian.

## 6. Nguồn thứ tư: analytics và referral reports

Analytics giúp phát hiện các nguồn thực sự đưa người dùng tới website. Đây là lớp dữ liệu hành vi bổ sung cho link graph.

### Dữ liệu có thể lấy

- Source/medium.
- Referral hostname.
- Landing page.
- Sessions hoặc users.
- Engagement.
- Conversion.
- Doanh thu hoặc lead.
- Campaign parameters nếu có.

### Điều analytics không thể cho biết

Analytics thường không biết toàn bộ backlink:
- Không có click thì không có session.
- Người dùng có thể nhấp nhưng chặn tracking.
- Referrer có thể bị loại bỏ do trình duyệt, ứng dụng hoặc chính sách bảo mật.
- Redirect có thể làm thay đổi referrer.
- Nhiều lượt truy cập từ một domain không có nghĩa domain đó có nhiều backlink.
- Một session referral không chứng minh liên kết vẫn còn trên trang nguồn tại thời điểm báo cáo.

### Dùng referral để ưu tiên kiểm tra

Nếu một domain tạo nhiều referral sessions hoặc conversion:
- Xác định URL giới thiệu nếu có.
- Mở trang nguồn và kiểm tra liên kết thực tế.
- Kiểm tra anchor, vị trí và ngữ cảnh.
- Xác định link còn hoạt động hay không.
- Đánh giá chất lượng người dùng được giới thiệu.

Referral traffic giúp đánh giá giá trị giới thiệu thực tế của một liên kết, nhưng không thay thế đánh giá link graph.

## 7. Nguồn thứ năm: server logs, CRM và dữ liệu nội bộ

Các nguồn nội bộ có thể bổ sung bằng chứng về cách liên kết được phát hiện, tạo ra hoặc mang lại khách hàng.

### Server logs

Log máy chủ có thể cho biết:
- Request tới URL đích.
- User agent và thời điểm.
- Referrer header nếu có.
- Response status.
- Redirect chain.
- Trang đích được truy cập.

Log chỉ ghi request tới máy chủ của mình. Nó không tự phát hiện mọi liên kết đang tồn tại trên web. Referrer có thể trống, bị lược bỏ hoặc không phản ánh trang nguồn chính xác.

### CRM và dữ liệu đối tác

Nguồn nội bộ có thể chứa:
- Danh sách đối tác đã đặt liên kết.
- Báo cáo digital PR.
- URL bài báo hoặc thông cáo.
- Hợp đồng tài trợ hoặc affiliate.
- URL chiến dịch.
- Trao đổi với nhà xuất bản.
- Lead hoặc khách hàng được giới thiệu.

Dữ liệu này hữu ích để xác minh quan hệ và mục đích liên kết. Tuy nhiên, hợp đồng hoặc email đề nghị đăng bài không chứng minh liên kết đã được xuất bản và còn tồn tại. Cần kiểm tra URL nguồn thực tế.

### Link reclamation và brand mentions

Có thể tìm các trang nhắc đến thương hiệu nhưng không có liên kết, hoặc trang có URL cũ cần cập nhật. Đây là nguồn cơ hội bổ sung, không phải backlink hiện hữu. Hãy phân biệt:
- Brand mention không link.
- Link đã xuất bản.
- Link bị gỡ.
- Link trỏ sai URL.
- Link redirect qua URL cũ.

Không cộng brand mention chưa có hyperlink vào số backlink.

## 8. Kết hợp nguồn theo câu hỏi phân tích

Không cần thu thập mọi nguồn cho mọi dự án. Chọn nguồn dựa trên câu hỏi cần trả lời.

| Câu hỏi | Nguồn ưu tiên | Nguồn bổ sung |
|---|---|---|
| Google đang hiển thị những linking site nào? | GSC Links | Crawler bên thứ ba |
| Bing ghi nhận những backlink nào? | Bing Webmaster Tools | Crawler bên thứ ba |
| Đối thủ có nguồn liên kết nào? | Crawler bên thứ ba | Nghiên cứu thủ công |
| Link nào mang referral traffic? | Analytics | Server logs |
| Link đối tác đã được xuất bản chưa? | Kiểm tra URL nguồn | CRM, email, hợp đồng |
| Link cũ còn tồn tại không? | Crawl trực tiếp URL nguồn | Lịch sử crawler |
| Trang đích nào nhận nhiều liên kết? | GSC và crawler | Dữ liệu nội bộ |
| Có cơ hội reclamation nào? | Brand mention monitoring | PR, CRM và tìm kiếm thủ công |

Một quy trình hợp lý có thể dùng GSC làm góc nhìn của Google cho website mình quản lý, crawler bên thứ ba để mở rộng khám phá và nghiên cứu đối thủ, analytics để đo referral, còn dữ liệu nội bộ để xác minh quan hệ đối tác.

## 9. Xây dựng schema dữ liệu backlink thống nhất

Trước khi hợp nhất, cần xác định trường nào được lưu. Không nên chỉ lưu một cặp domain và tổng số liên kết vì sẽ mất khả năng kiểm tra.

### Các trường nên có

| Trường | Mô tả |
|---|---|
| source_system | GSC, Bing, Ahrefs, Semrush, Majestic, Moz, analytics... |
| collected_at | Thời điểm xuất hoặc crawl |
| target_scope | Domain, hostname, prefix hoặc exact URL |
| source_url | URL trang chứa liên kết |
| target_url | URL nhận liên kết |
| source_domain | Hostname của trang nguồn |
| registrable_domain | Domain đăng ký được, khi xác định được |
| anchor_text | Văn bản anchor |
| rel_attributes | Nofollow, sponsored, ugc hoặc giá trị khác |
| link_type | Text, image, redirect, frame hoặc loại quan sát được |
| placement | Nội dung, navigation, footer, comment... |
| first_seen | Ngày nguồn dữ liệu ghi nhận lần đầu |
| last_seen | Ngày gần nhất xác nhận |
| source_status | Live, redirect, removed, inaccessible, unknown |
| http_status | Mã phản hồi khi kiểm tra trực tiếp |
| canonical_target | Canonical của trang đích nếu đã xác minh |
| evidence_url | URL hoặc bản ghi giúp kiểm tra lại |
| notes | Ghi chú và giới hạn dữ liệu |

Không phải nguồn nào cũng cung cấp đủ các trường. Giữ giá trị null hoặc not provided thay vì tự điền theo suy đoán.

### Tách bản ghi nguồn và bản ghi chuẩn hóa

Nên lưu hai lớp:
1. **Raw records:** dữ liệu xuất nguyên gốc từ từng nguồn, giữ tên cột và giá trị gốc.
2. **Normalized records:** dữ liệu đã chuẩn hóa, có thể hợp nhất và so sánh.

Cách này giúp truy ngược lỗi khi một công cụ đổi định dạng hoặc quy tắc xử lý. Không ghi đè raw data bằng dữ liệu đã làm sạch.

### Ghi lineage

Mỗi bản ghi chuẩn hóa nên giữ danh sách nguồn đã xác nhận cùng phát hiện đó. Ví dụ một backlink có thể được phát hiện bởi GSC và Ahrefs ở hai ngày khác nhau. Không chỉ giữ nguồn cuối cùng vì sẽ mất thông tin về mức độ giao nhau.

## 10. Chuẩn hóa URL nguồn và URL đích

URL có thể được biểu diễn theo nhiều dạng nhưng dẫn tới cùng một tài nguyên. Nếu không chuẩn hóa, số liên kết và số trang có thể bị đếm trùng.

### Các bước chuẩn hóa

- Chuẩn hóa scheme và hostname theo quy tắc nhất quán.
- Chuẩn hóa hostname không phân biệt chữ hoa/chữ thường.
- Loại bỏ fragment vì phần sau dấu # không xác định tài nguyên HTTP riêng.
- Loại bỏ tracking parameters đã xác định như UTM khi chúng không làm đổi nội dung.
- Giữ query parameter có ảnh hưởng thực sự tới nội dung.
- Xử lý default port và encoding.
- Kiểm tra www/non-www.
- Kiểm tra HTTP/HTTPS và redirect.
- Giữ nguyên phân biệt chữ hoa/chữ thường trong path nếu máy chủ có thể coi chúng là khác nhau.
- Không tự động bỏ trailing slash nếu máy chủ phân biệt hai URL.
- Ghi lại URL gốc trước khi chuẩn hóa.

### Không chuẩn hóa quá tay

Ví dụ color=red và color=blue có thể là hai trang khác nhau. Xóa mọi query parameter sẽ làm hai URL bị gộp sai. Tương tự, /Product/ và /product/ có thể trả về nội dung khác nhau tùy máy chủ.

Chuẩn hóa phải dựa trên quy tắc của website và phản hồi thực tế, không dựa trên một công thức áp dụng cho mọi domain.

### Kiểm tra redirect và canonical

Một source URL có thể:
- Trả 200.
- Redirect 301/302.
- Trả 404/410.
- Bị chặn hoặc không truy cập được.
- Có canonical sang URL khác.

Một liên kết trỏ tới URL cũ không đồng nghĩa nó đã trực tiếp trỏ tới URL canonical mới. Cần ghi riêng source target, redirect destination và canonical được xác nhận. Không gộp chúng thành một link live mà không lưu dấu vết.

## 11. Chuẩn hóa domain và phân biệt hostname với registrable domain

Một doanh nghiệp có thể dùng nhiều subdomain. Cách đếm domain ảnh hưởng trực tiếp tới chỉ số referring domains.

### Ví dụ

- www.example.org
- blog.example.org
- shop.example.org
- news.example.org

Đây là bốn hostname nhưng có thể cùng một registrable domain example.org. Một số công cụ báo cáo theo domain gốc; một số chế độ có thể cho phép phân tích subdomain riêng.

### Nên lưu cả hai

- source_host: hostname cụ thể chứa liên kết.
- source_registrable_domain: domain đăng ký được, thường được xác định dựa trên Public Suffix List.
- source_subdomain: phần subdomain nếu có thể tách chính xác.

Không chỉ tách bằng cách lấy hai nhãn cuối của hostname. Các hậu tố công khai như co.uk hoặc com.au làm quy tắc đó sai. Dùng thư viện hoặc dữ liệu Public Suffix List được duy trì nếu cần phân loại chính xác.

### Domain không đồng nghĩa với tổ chức độc lập

Nhiều domain có thể thuộc cùng một tập đoàn hoặc một mạng lưới website. Ngược lại, một domain có thể chứa nội dung do nhiều đơn vị xuất bản. Referring domains đo độ đa dạng tên miền theo một quy tắc kỹ thuật, không chứng minh số tổ chức độc lập đã xác nhận doanh nghiệp.

## 12. Khử trùng lặp và hợp nhất dữ liệu

Khi nhiều nguồn phát hiện cùng một liên kết, cần xác định thế nào là một bản ghi trùng. Không có một khóa duy nhất phù hợp cho mọi cấp phân tích.

### Khử trùng lặp theo link edge

Một khóa cơ bản có thể là:

~~~text
normalized_source_url
+ normalized_target_url
~~~

Khóa này nhận diện quan hệ từ trang nguồn tới trang đích. Tuy nhiên, một trang có thể có nhiều liên kết tới cùng target với anchor hoặc vị trí khác nhau.

### Lưu occurrence khi cần

Nếu cần phân tích anchor và vị trí, có thể mở rộng khóa:

~~~text
normalized_source_url
+ normalized_target_url
+ anchor_text
+ rel_attributes
+ placement
~~~

Không phải công cụ nào cũng cung cấp placement hoặc toàn bộ occurrence. Nếu nguồn chỉ báo một quan hệ trang nguồn/trang đích, không tự tạo nhiều occurrence.

### Hai cấp tổng hợp

- **Page-level links:** đếm các link edge hoặc occurrence theo định nghĩa đã chọn.
- **Domain-level referring domains:** đếm domain nguồn duy nhất trỏ tới target scope.

Khi báo cáo, nêu rõ cách đếm. Nếu một trang có năm liên kết tới cùng target, số page-level links có thể là một edge hoặc năm occurrences tùy định nghĩa; referring domain vẫn chỉ là một domain.

### Giữ lại nguồn phát hiện

Ví dụ:

| Source URL | Target URL | Nguồn phát hiện |
|---|---|---|
| news.example/a | /guide/ | GSC, Ahrefs |
| blog.example/b | /product/ | Bing, Semrush |
| forum.example/c | /guide/ | Majestic |

Một liên kết được nhiều nguồn xác nhận có thêm bằng chứng quan sát, nhưng không tự động có chất lượng cao hơn. Nhiều crawler có thể cùng thu thập một trang nhưng vẫn không đánh giá được giá trị biên tập của liên kết.

## 13. Đo mức giao nhau giữa các nguồn

Overlap giúp hiểu các công cụ đang nhìn thấy phần dữ liệu nào giống nhau. Nó không phải phép đo trực tiếp độ chính xác tuyệt đối vì không có một tập backlink đầy đủ đã biết để làm ground truth trong hầu hết trường hợp.

### Ví dụ hai tập dữ liệu

Giả sử sau khi chuẩn hóa cùng phạm vi:
- Nguồn A có 800 referring domains.
- Nguồn B có 1.000 referring domains.
- Có 500 domain xuất hiện trong cả hai.

Khi đó:
- A-only = 800 - 500 = 300.
- B-only = 1.000 - 500 = 500.
- Union = 800 + 1.000 - 500 = 1.300.

### Jaccard overlap

Có thể tính chỉ số giao nhau:

\[
J(A,B)=\frac{|A \cap B|}{|A \cup B|}
\]

Trong ví dụ:

\[
J(A,B)=\frac{500}{1300}\approx 38.46\%
\]

Chỉ số này cho biết phần giao nhau so với hợp của hai tập. Nó không nói nguồn nào chính xác hơn và không phải tỷ lệ bao phủ toàn bộ web.

### Coverage bổ sung của nguồn mới

Nếu đã có nguồn A và thêm nguồn B, số domain mới mà B bổ sung là:

\[
Incremental\ Domains_B = |B - A|
\]

Trong ví dụ là 500 domain. Tỷ lệ bổ sung so với union là:

\[
Incremental\ Share_B = \frac{|B-A|}{|A\cup B|}
\]

Bằng khoảng 38,46%. Đây là phần đóng góp riêng của B trong union của hai nguồn, không phải tỷ lệ backlink thật mà B phát hiện được.

### So sánh phải cùng đơn vị

Có thể tính overlap theo:
- Source URL.
- Referring domain.
- Source-target pair.
- Target URL.
- Anchor-target pair.

Không so sánh overlap ở cấp domain với overlap ở cấp link. Kết quả sẽ không có ý nghĩa.

## 14. Nhận diện giới hạn bao phủ của từng nguồn

Coverage là khái niệm tương đối với các nguồn đã thu thập và phạm vi đã chọn. Trong hầu hết trường hợp, không biết tổng số backlink thực tế trên toàn web, nên không thể nói một công cụ bao phủ chính xác bao nhiêu phần trăm toàn bộ backlink.

### Các dạng giới hạn

**Discovery coverage:** crawler có khám phá được trang nguồn hay không.

**Crawl coverage:** crawler có truy cập và đọc được trang nguồn hay không.

**Link extraction coverage:** công cụ có nhận diện được liên kết trong HTML hoặc nội dung đã render hay không.

**Index coverage:** liên kết đã phát hiện có được lưu trong cơ sở dữ liệu của công cụ hay không.

**Refresh coverage:** công cụ có quay lại xác nhận liên kết còn tồn tại hay không.

**Export coverage:** giao diện hoặc API có xuất toàn bộ tập dữ liệu mà công cụ lưu hay chỉ một phần theo giới hạn, bộ lọc hoặc gói dịch vụ.

Một công cụ có thể khám phá URL nhưng không crawl được; crawl được nhưng không trích xuất được link; trích xuất được nhưng chưa cập nhật chỉ mục; hoặc lưu dữ liệu nhưng chỉ cho xuất một phần.

### Nguyên nhân làm giảm coverage

- Trang nguồn bị robots.txt chặn crawler.
- Máy chủ trả lỗi hoặc giới hạn tốc độ.
- Nội dung yêu cầu đăng nhập.
- Liên kết được tạo bằng JavaScript mà crawler không render được.
- Trang nguồn nằm sâu, ít liên kết nội bộ.
- Trang mới xuất bản chưa được crawler khám phá.
- Trang chỉ được truy cập qua ứng dụng hoặc luồng không có liên kết HTML.
- Crawler không ưu tiên ngôn ngữ, khu vực hoặc loại website đó.
- Link đã bị gỡ trước lần crawl tiếp theo.
- URL bị redirect, canonical hoặc thay đổi cấu trúc.
- Công cụ chỉ lưu hoặc xuất một phần dữ liệu.

### Không đồng nhất coverage với quality

Một nguồn có coverage lớn có thể chứa nhiều liên kết sitewide, spam hoặc trùng. Một nguồn có coverage nhỏ vẫn có thể phát hiện một liên kết biên tập quan trọng. Độ bao phủ và chất lượng là hai chiều đánh giá riêng.

## 15. Đánh giá độ mới và trạng thái liên kết

Một backlink có thể đã tồn tại, đã mất hoặc chỉ được crawler ghi nhận trong quá khứ. Cần phân biệt thời điểm phát hiện với trạng thái hiện tại.

### Các mốc thời gian

- **First seen:** lần đầu nguồn dữ liệu ghi nhận link.
- **Last seen:** lần gần nhất nguồn dữ liệu xác nhận link.
- **Collected at:** ngày nhóm phân tích xuất dữ liệu.
- **Verified at:** ngày nhóm phân tích tự kiểm tra URL nguồn.

First seen không nhất thiết là ngày link được xuất bản. Last seen của công cụ cũng không nhất thiết là thời điểm link thực sự bị gỡ.

### Trạng thái link khi kiểm tra

| Trạng thái | Ý nghĩa |
|---|---|
| Live | Link còn được phát hiện trên trang nguồn và target truy cập được |
| Redirecting | URL nguồn hoặc target có redirect liên quan |
| Removed | Đã kiểm tra trang nguồn và không còn link |
| Source inaccessible | Không thể truy cập trang nguồn để xác minh |
| Target error | Link còn đó nhưng target trả lỗi |
| Unknown | Chưa đủ dữ liệu để kết luận |

Không gán removed chỉ vì một công cụ không còn liệt kê link. Có thể crawler chưa refresh hoặc dữ liệu đã bị lọc. Cần xác minh trực tiếp khi quyết định quan trọng.

### Kiểm tra định kỳ

Ưu tiên kiểm tra:
- Liên kết từ domain có referral hoặc chuyển đổi.
- Liên kết từ nguồn biên tập quan trọng.
- Liên kết trỏ tới URL đã redirect hoặc thay đổi.
- Liên kết mới tăng đột biến.
- Liên kết có anchor bất thường.
- Liên kết đã từng được xác nhận nhưng nay biến mất khỏi nhiều nguồn.

## 16. Phân tích anchor text và thuộc tính rel

Anchor text và rel là những thuộc tính quan trọng của backlink, nhưng dữ liệu từ các nguồn có thể không đầy đủ hoặc đã được chuẩn hóa khác nhau.

### Nhóm anchor text

- Brand: tên thương hiệu.
- Naked URL: URL hiển thị.
- Generic: xem thêm, tại đây.
- Exact match: trùng cụm từ khóa mục tiêu.
- Partial match: chứa một phần chủ đề hoặc từ khóa.
- Image link: liên kết từ hình ảnh, có thể dùng alt text làm anchor tùy cách công cụ ghi nhận.
- Empty/unknown: không có anchor hoặc nguồn không cung cấp.

### Đọc anchor trong ngữ cảnh

Không đánh giá một anchor chỉ bằng số lần xuất hiện. Cần xem:
- Trang nguồn nói về chủ đề gì?
- Anchor có mô tả đúng trang đích không?
- Link nằm trong nội dung biên tập hay template?
- Anchor có được đặt tự nhiên không?
- Link có dấu hiệu mua bán hoặc thao túng không?
- Có nhiều anchor lặp lại bất thường từ cùng một nguồn không?

### Thuộc tính rel

Các thuộc tính thường gặp:
- nofollow: nhà xuất bản gắn tín hiệu không xác nhận theo cách thông thường.
- sponsored: đánh dấu liên kết quảng cáo, tài trợ hoặc có quan hệ thương mại.
- ugc: liên kết trong nội dung do người dùng tạo.

Các giá trị có thể xuất hiện kết hợp. Công cụ bên thứ ba có thể phân loại theo cách riêng hoặc không đọc được thuộc tính trong mọi trường hợp.

Không giả định mọi link không có nofollow đều là editorial endorsement. Cũng không kết luận mọi link nofollow hoàn toàn không có giá trị referral hoặc khám phá.

## 17. Đánh giá vị trí, ngữ cảnh và loại liên kết

Một link trong nội dung chính có thể mang ngữ cảnh khác với link trong footer, sidebar, bình luận hoặc danh sách đối tác.

### Các vị trí thường gặp

- Nội dung biên tập.
- Navigation.
- Footer.
- Sidebar.
- Author bio.
- Comment hoặc forum post.
- Directory listing.
- Sponsor/advertisement block.
- Widget hoặc template.

### Câu hỏi đánh giá

- Link có liên quan tới nội dung trang nguồn không?
- Người đọc có lý do tự nhiên để nhấp không?
- Trang nguồn có nội dung độc lập và hữu ích không?
- Link có xuất hiện trên nhiều trang theo template không?
- Có nhãn quảng cáo hoặc tài trợ không?
- Anchor có mô tả đúng đích đến không?
- Trang nguồn có được duy trì và truy cập được không?

Một vị trí không tự động quyết định chất lượng. Link trong footer có thể là thông tin nhà cung cấp hợp lý; link trong nội dung chính vẫn có thể là quảng cáo hoặc spam. Cần đánh giá cả bối cảnh và mục đích.

## 18. Phân biệt backlink được phát hiện với backlink có giá trị

Dữ liệu thu thập chỉ cho biết công cụ phát hiện một quan hệ liên kết. Nó không chứng minh liên kết có chất lượng, được Google chọn dùng hoặc tạo tác động thứ hạng.

### Các lớp đánh giá

**Existence:** liên kết có tồn tại trong trang nguồn tại thời điểm kiểm tra không?

**Accessibility:** crawler và người dùng có thể truy cập trang nguồn và target không?

**Context:** liên kết có liên quan và nằm trong ngữ cảnh có ý nghĩa không?

**Editorial nature:** liên kết có được đặt tự nhiên vì giá trị nội dung hay là kết quả của thao túng?

**Referral value:** liên kết có mang người dùng phù hợp tới website không?

**Search impact:** có bằng chứng đáng tin về tác động tới hiệu suất tìm kiếm không? Đây thường là câu hỏi khó cô lập vì thứ hạng chịu nhiều yếu tố cùng lúc.

### Không dùng một chỉ số bên thứ ba làm kết luận

Domain Rating, Domain Authority, Trust Flow hoặc các chỉ số tương tự là thước đo do nhà cung cấp định nghĩa. Chúng có ích để so sánh tương đối trong cùng công cụ và cùng thời điểm, nhưng:
- Không phải chỉ số Google chính thức.
- Không thể thay thế đánh giá nội dung và liên kết.
- Không thể so trực tiếp giữa hai nhà cung cấp.
- Có thể thay đổi khi chỉ mục của nhà cung cấp cập nhật.
- Không chứng minh một link cụ thể truyền tín hiệu xếp hạng.

### Tránh disavow dựa trên danh sách toxic tự động

Một công cụ gắn nhãn toxic hoặc spam không có nghĩa Google đã coi link đó là vi phạm. Không disavow hàng loạt chỉ vì điểm rủi ro tự động. Cần kiểm tra chính sách link spam, bằng chứng thao túng, bối cảnh tạo link và mức độ kiểm soát của doanh nghiệp trước khi quyết định hành động.

## 19. Xây dựng quy trình hợp nhất dữ liệu nhiều nguồn

Quy trình hợp nhất cần có thể lặp lại và truy ngược về dữ liệu gốc.

### Quy trình đề xuất

**Bước 1: Chốt phạm vi**

Ghi domain/property, hostname, protocol, locale và thời gian.

**Bước 2: Xuất raw data**

Thu thập dữ liệu từ GSC, Bing Webmaster Tools, nền tảng SEO, analytics và nguồn nội bộ theo câu hỏi phân tích.

**Bước 3: Gắn metadata**

Ghi source system, ngày thu thập, bộ lọc, phạm vi và phiên bản export.

**Bước 4: Chuẩn hóa URL**

Giữ URL gốc, tạo URL normalized và ghi lại redirect/canonical khi đã xác minh.

**Bước 5: Chuẩn hóa domain**

Lưu hostname và registrable domain riêng. Không gộp subdomain nếu mục tiêu cần phân biệt.

**Bước 6: Chuẩn hóa thuộc tính link**

Anchor, rel, loại link, placement và trạng thái chỉ điền khi nguồn có dữ liệu hoặc đã kiểm tra trực tiếp.

**Bước 7: Khử trùng lặp**

Tạo khóa link edge và khóa domain-level. Giữ danh sách nguồn phát hiện và các occurrence cần thiết.

**Bước 8: Tính overlap và incremental coverage**

Tính giao nhau giữa nguồn ở cùng cấp dữ liệu. Ghi rõ mẫu số và phạm vi.

**Bước 9: Kiểm tra chất lượng**

Lấy mẫu link quan trọng, xác minh source URL, target URL, rel và trạng thái.

**Bước 10: Phân tích và báo cáo**

Trình bày số liệu theo nguồn, phạm vi, thời điểm, unique domains, unique links và giới hạn bao phủ.

### Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TD
    A["GSC Links"] --> E["Raw data store"]
    B["Bing Webmaster Tools"] --> E
    C["SEO backlink crawlers"] --> E
    D["Analytics, logs, CRM"] --> E
    E --> F["Gắn nguồn, ngày và phạm vi"]
    F --> G["Chuẩn hóa URL và domain"]
    G --> H["Khử trùng lặp, giữ lineage"]
    H --> I["Tính overlap và phần bổ sung"]
    I --> J["Kiểm tra mẫu và trạng thái link"]
    J --> K["Báo cáo kèm giới hạn bao phủ"]
~~~

## 20. Ví dụ thực hành: hợp nhất ba nguồn backlink

Giả sử một website cần lập danh sách referring domains cho cùng một phạm vi domain tại cùng ngày báo cáo. Sau chuẩn hóa, nhóm thu được:

- GSC: 420 referring domains.
- Bing Webmaster Tools: 510 referring domains.
- Công cụ crawler A: 900 referring domains.

Các tập dữ liệu có giao nhau:
- GSC và Bing: 260 domain.
- GSC và crawler A: 300 domain.
- Bing và crawler A: 360 domain.
- Cả ba nguồn: 190 domain.

### Tính số domain chỉ xuất hiện ở từng nguồn

GSC-only:

\[
420 - 260 - 300 + 190 = 50
\]

Bing-only:

\[
510 - 260 - 360 + 190 = 80
\]

Crawler A-only:

\[
900 - 300 - 360 + 190 = 430
\]

### Tính union của ba nguồn

Theo nguyên tắc bao hàm và loại trừ:

\[
|A\cup B\cup C| =
|A|+|B|+|C|
-|A\cap B|-|A\cap C|-|B\cap C|
+|A\cap B\cap C|
\]

Thay số:

\[
420+510+900-260-300-360+190=1100
\]

Tập hợp hợp nhất có 1.100 referring domains theo định nghĩa và phạm vi đã chọn.

### Diễn giải

- Có 190 domain được cả ba nguồn cùng ghi nhận.
- Crawler A bổ sung 430 domain chưa thấy ở hai nguồn còn lại.
- GSC-only có 50 domain trong tập hợp này.
- Bing-only có 80 domain.
- Các domain chỉ xuất hiện ở một nguồn cần được kiểm tra mẫu, đặc biệt nếu chúng quan trọng với quyết định.

Không kết luận crawler A chính xác hơn chỉ vì có số domain lớn nhất. Phần 430 domain riêng có thể gồm link mới, trang sâu, dữ liệu khác thời điểm, domain ít được crawl hoặc bản ghi cần xác minh. Tập union 1.100 cũng không phải tổng số backlink thực tế trên toàn web; nó chỉ là hợp của ba nguồn đã thu thập.

## 21. Thiết kế báo cáo coverage và chất lượng dữ liệu

Một báo cáo tốt nên cho biết nguồn nào đóng góp gì và người đọc có thể tin tới đâu.

### Bảng coverage theo nguồn

| Nguồn | Referring domains | Domain unique so với nguồn trước | Có source URL | Có anchor | Có rel | Ghi chú |
|---|---:|---:|---|---|---|---|
| GSC | 420 | 420 | Một phần | Có | Có thể không đầy đủ | Góc nhìn Google, dữ liệu báo cáo có giới hạn |
| Bing | 510 | 80 | Tùy báo cáo | Tùy báo cáo | Tùy báo cáo | Chỉ mục riêng của Bing |
| Crawler A | 900 | 430 | Có | Có | Tùy khả năng crawl | Chỉ mục crawler riêng |

Các số trong bảng minh họa không phải dữ liệu của website thực tế. Unique so với nguồn trước phụ thuộc thứ tự thêm nguồn; nếu đổi thứ tự, phần đóng góp riêng sẽ đổi. Vì vậy nên kèm cả overlap pairwise hoặc báo cáo theo union.

### Chỉ số nên theo dõi

- Raw records theo từng nguồn.
- Normalized unique source-target pairs.
- Unique referring domains.
- Pairwise overlap.
- Incremental domains của nguồn mới.
- Tỷ lệ bản ghi có source URL.
- Tỷ lệ bản ghi có target URL.
- Tỷ lệ có anchor text.
- Tỷ lệ có rel attributes.
- Tỷ lệ trạng thái đã xác minh trực tiếp.
- Tỷ lệ URL nguồn truy cập được.
- Tỷ lệ link còn live trong mẫu kiểm tra.
- Tuổi dữ liệu và ngày refresh gần nhất.

### Không gọi đây là tỷ lệ bao phủ toàn bộ web

Không có mẫu số đầy đủ để biết tổng số backlink tồn tại trên Internet cho một domain. Hãy đặt tên chỉ số đúng bản chất, chẳng hạn:
- Tỷ lệ overlap giữa GSC và crawler A.
- Số referring domains bổ sung từ Bing.
- Tỷ lệ link được xác minh trong mẫu kiểm tra.
- Tỷ lệ bản ghi có đủ source URL và target URL.

Không đặt nhãn coverage 80% nếu không có một tổng thể đã biết và phương pháp lấy mẫu đại diện.

## 22. Kiểm soát chất lượng dữ liệu và sai lệch lấy mẫu

Một báo cáo nhiều dòng vẫn có thể thiếu giá trị nếu dữ liệu sai, cũ hoặc thiên lệch.

### Kiểm tra tính đầy đủ

- Source URL có hợp lệ không?
- Target URL có thuộc phạm vi không?
- Có thiếu protocol hoặc hostname không?
- Anchor có bị cắt hoặc mất encoding không?
- rel có được giữ nguyên không?
- Ngày first seen/last seen có nguồn rõ không?
- Có bản ghi không thể truy vết nguồn không?

### Kiểm tra tính nhất quán

- Cùng URL có bị chuẩn hóa thành nhiều dạng không?
- Một domain có bị tách thành nhiều domain do www hoặc subdomain không?
- Có URL redirect bị đếm như link trực tiếp không?
- Có target URL đã chuyển hướng nhưng chưa cập nhật không?
- Có link nội bộ bị nhầm thành backlink không?
- Có bản ghi từ nhiều lần export bị đếm lặp không?

### Lấy mẫu kiểm tra thủ công

Chọn mẫu theo nhiều nhóm:
- Domain được nhiều nguồn cùng xác nhận.
- Domain chỉ có ở một nguồn.
- Domain có authority metric cao hoặc thấp.
- Link mới phát hiện.
- Link đã mất hoặc redirect.
- Anchor exact match lặp lại.
- Link sitewide hoặc footer.
- Link có referral traffic.

Không chỉ kiểm tra các link dễ truy cập. Lấy mẫu ngẫu nhiên trong từng nhóm để giảm thiên lệch xác minh.

### Ghi lại phương pháp lấy mẫu

Báo cáo cần nêu:
- Tổng số bản ghi trong nhóm.
- Số bản ghi lấy mẫu.
- Cách chọn mẫu.
- Ngày kiểm tra.
- Tiêu chí live/removed/inaccessible.
- Kết quả và giới hạn suy rộng.

Ví dụ, kiểm tra 50 trong 500 link và thấy 40 link còn live không có nghĩa chắc chắn 80% toàn bộ link còn live nếu mẫu không đại diện. Chỉ nên suy rộng khi cách lấy mẫu và điều kiện được mô tả phù hợp.

## 23. Bảo quản lịch sử và theo dõi thay đổi

Backlink profile thay đổi liên tục. Nếu chỉ ghi đè file export mới, nhóm sẽ mất khả năng phân tích link mới, link mất và thay đổi trạng thái.

### Lưu snapshot

Mỗi lần thu thập nên lưu:
- Ngày snapshot.
- Nguồn.
- Phạm vi.
- Bộ lọc.
- Raw export.
- Phiên bản schema chuẩn hóa.
- Log xử lý.
- Số lượng trước và sau dedup.

### Phân biệt phát hiện mới và link mới thực sự

Một link xuất hiện trong snapshot mới nhưng không có trong snapshot cũ có thể là:
- Link vừa được xuất bản.
- Link đã tồn tại nhưng crawler mới phát hiện.
- Link cũ được công cụ refresh.
- Phạm vi hoặc bộ lọc đã thay đổi.
- Dữ liệu cũ bị giới hạn export.
- URL được chuẩn hóa khác trước.

Gọi là newly discovered khi chỉ biết nó mới xuất hiện trong dữ liệu. Chỉ gọi newly created khi có bằng chứng về thời điểm xuất bản hoặc xác nhận từ trang nguồn.

### Theo dõi link mất

Một link biến mất khỏi dữ liệu nguồn chưa chắc đã bị gỡ. Có thể crawler chưa truy cập lại, công cụ thay đổi chỉ mục hoặc bản ghi không còn trong mẫu export.

Trước khi báo lost link:
1. Kiểm tra lại source URL.
2. Tìm liên kết trong HTML hoặc bản render.
3. Kiểm tra redirect và canonical.
4. Ghi trạng thái truy cập.
5. So sánh các nguồn khác.
6. Ghi rõ mức độ xác minh.

## 24. Những sai lầm thường gặp khi thu thập backlink

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Coi GSC là danh sách đầy đủ | Bỏ sót liên kết ngoài phần báo cáo | Dùng nhiều nguồn và ghi rõ giới hạn |
| Coi crawler bên thứ ba là ground truth | Đánh giá quá mức độ đầy đủ | Xem mỗi công cụ là một chỉ mục riêng |
| So sánh domain-wide với URL-prefix | Chênh lệch không cùng phạm vi | Chuẩn hóa scope trước khi so |
| Cộng tổng số backlink của các nguồn | Đếm trùng cùng link nhiều lần | Hợp nhất theo link edge/domain |
| Chỉ lưu referring domain | Mất URL nguồn, target và anchor | Lưu bản ghi cấp URL khi có |
| Gộp subdomain tự động | Mất khác biệt giữa blog, shop và host khác | Lưu hostname và registrable domain riêng |
| Xóa mọi query parameter | Gộp nhầm trang khác nội dung | Chỉ loại parameter đã xác định là tracking |
| Gọi link mới vì công cụ mới phát hiện | Sai timeline | Phân biệt newly discovered và newly created |
| Gọi link lost khi biến mất khỏi export | Báo cáo mất link sai | Kiểm tra trực tiếp source URL |
| Dùng DR/DA làm chỉ số Google | Diễn giải sai chất lượng | Ghi rõ đây là metric bên thứ ba |
| Đánh giá link chỉ bằng anchor | Bỏ qua ngữ cảnh và mục đích | Xem placement, nội dung và nguồn |
| Disavow theo nhãn toxic tự động | Có thể loại nhầm link hợp lệ | Điều tra theo chính sách và bằng chứng |
| Dùng referral sessions làm số backlink | Nhầm hành vi với link graph | Tách analytics khỏi backlink data |
| Không lưu ngày thu thập | Không đánh giá được độ mới | Ghi collected_at và snapshot |
| Gộp raw data với normalized data | Không thể truy vết lỗi | Giữ hai lớp dữ liệu |
| Gọi union là tổng backlink toàn web | Tạo tuyên bố coverage sai | Ghi rõ union của các nguồn đã thu thập |
| Lấy mẫu chỉ từ link tốt | Thiên lệch kiểm tra | Lấy mẫu theo nhóm và ngẫu nhiên |
| Không ghi giới hạn export | Báo cáo khó tái lập | Lưu bộ lọc, gói và phương thức export |

## 25. Checklist nghiệm thu bộ dữ liệu backlink

### Phạm vi và nguồn

- [ ] Đã xác định domain, hostname, URL-prefix hoặc exact URL.
- [ ] Đã ghi rõ có bao gồm subdomain hay không.
- [ ] Đã ghi protocol, locale và thời gian.
- [ ] Đã thu thập nguồn phù hợp với câu hỏi.
- [ ] Đã ghi tên nguồn và ngày export.
- [ ] Đã lưu bộ lọc và giới hạn xuất dữ liệu.
- [ ] Không coi một nguồn là danh sách đầy đủ.

### Schema và chuẩn hóa

- [ ] Có source URL và target URL khi nguồn cung cấp.
- [ ] Có source system và collected_at.
- [ ] Lưu raw data riêng.
- [ ] Có normalized URL và domain.
- [ ] Giữ hostname và registrable domain riêng.
- [ ] Xử lý query, fragment và redirect có kiểm soát.
- [ ] Không gộp URL khác nội dung.
- [ ] Có quy tắc dedup rõ ràng.
- [ ] Giữ lineage của các nguồn phát hiện.

### Coverage và chất lượng

- [ ] Đã tính overlap ở cùng cấp dữ liệu.
- [ ] Đã tính unique contribution của từng nguồn.
- [ ] Đã nêu rõ union chỉ là hợp các nguồn đã thu thập.
- [ ] Đã đánh giá độ mới và trạng thái link.
- [ ] Đã lấy mẫu kiểm tra thủ công.
- [ ] Đã ghi phương pháp lấy mẫu.
- [ ] Đã phân biệt existence, quality và referral value.
- [ ] Không dùng metric bên thứ ba như chỉ số Google.
- [ ] Không kết luận link spam chỉ từ điểm toxic tự động.

### Lịch sử và báo cáo

- [ ] Có snapshot theo thời gian.
- [ ] Có raw export và log xử lý.
- [ ] Phân biệt newly discovered và newly created.
- [ ] Link lost đã được xác minh trực tiếp khi cần.
- [ ] Báo cáo nêu giới hạn dữ liệu.
- [ ] Có thể truy ngược một bản ghi về nguồn gốc.
- [ ] Có quy trình cập nhật và kiểm tra định kỳ.

## Kết luận

Thu thập backlink từ nhiều nguồn giúp giảm phụ thuộc vào giới hạn của một công cụ, nhưng không tạo ra một danh sách hoàn chỉnh tuyệt đối. GSC phản ánh dữ liệu Google chọn hiển thị trong báo cáo; Bing có hệ thống phát hiện riêng; các nền tảng SEO dùng crawler và chỉ mục riêng; analytics, log và CRM cung cấp góc nhìn về hành vi hoặc quan hệ nội bộ. Mỗi nguồn trả lời một câu hỏi khác nhau và cần được ghi nhận với phạm vi cùng thời điểm rõ ràng.

Hãy lưu raw data, chuẩn hóa URL và domain, khử trùng lặp theo định nghĩa nhất quán, giữ lineage và tính overlap ở cùng cấp dữ liệu. Đo phần dữ liệu bổ sung của nguồn mới nhưng không gọi union là tổng backlink toàn web hoặc tỷ lệ bao phủ tuyệt đối. Cuối cùng, kiểm tra mẫu trực tiếp, phân biệt link được phát hiện với link còn tồn tại và link có giá trị, đồng thời bảo quản snapshot để theo dõi thay đổi. Một báo cáo backlink đáng tin cậy không chỉ cho biết đã thu thập được gì mà còn giải thích rõ dữ liệu chưa thể quan sát và giới hạn của mọi kết luận.
