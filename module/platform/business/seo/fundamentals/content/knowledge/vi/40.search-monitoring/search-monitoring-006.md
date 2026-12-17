# Giám sát số trang quan trọng bị mất chỉ mục hoặc thay đổi canonical

Một trang quan trọng có thể mất khả năng xuất hiện trên Google dù website vẫn hoạt động bình thường. Trang có thể bị gắn noindex ngoài ý muốn, bị chặn crawl, trả lỗi máy chủ, bị chuyển hướng, có canonical trỏ sang URL khác hoặc được Google chọn một canonical khác với khai báo của website. Những thay đổi này có thể làm giảm lượt nhấp, doanh thu và lead mà báo cáo traffic tổng thể chưa phản ánh kịp.

Giám sát cần tập trung vào các URL thực sự quan trọng, biết trạng thái mong đợi của từng URL và phát hiện sai lệch đủ sớm để điều tra. Chỉ nhìn tổng số trang được lập chỉ mục trong Search Console là chưa đủ: một website có thể tăng số URL index nhưng đồng thời mất một số trang danh mục, sản phẩm hoặc landing page có giá trị cao.

Bài học này hướng dẫn cách lập danh sách trang ưu tiên, xác định trạng thái index và canonical mong đợi, xây dựng cơ chế theo dõi, phát hiện biến động, chẩn đoán nguyên nhân, xử lý sự cố và xác minh phục hồi. Mục tiêu là bảo vệ khả năng xuất hiện của các trang quan trọng và giúp đội SEO phân biệt lỗi kỹ thuật với việc công cụ tìm kiếm lựa chọn URL khác một cách hợp lý.

## 1. Phân biệt crawl, index và canonical

Ba khái niệm này liên quan nhưng mô tả các bước khác nhau.

- **Crawl:** bot truy cập URL để lấy nội dung và tài nguyên.
- **Index:** công cụ tìm kiếm xử lý nội dung và quyết định có lưu URL trong chỉ mục để có thể hiển thị hay không.
- **Canonicalization:** công cụ tìm kiếm đánh giá nhiều URL giống hoặc gần giống nhau và chọn một URL đại diện cho cụm nội dung.

Một URL có thể được crawl nhưng không được index. Một URL có thể được index nhưng Google chọn URL canonical khác với URL mà website khai báo. Một URL có thể không được crawl gần đây nên trạng thái trong báo cáo chưa phản ánh phiên bản mới nhất.

| Trạng thái | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| Được crawl và được index | Công cụ đã truy cập và đưa URL vào chỉ mục | URL chuẩn, nội dung, khả năng duy trì index |
| Được crawl nhưng chưa index | Công cụ đã truy cập nhưng chưa chọn URL vào chỉ mục | Chất lượng, trùng lặp, canonical, tín hiệu nội bộ |
| Được phát hiện nhưng chưa crawl | Công cụ biết URL nhưng chưa truy cập | Crawl demand, cấu trúc liên kết, tải máy chủ |
| Bị chặn crawl | Bot không thể lấy nội dung do robots hoặc lỗi truy cập | Robots.txt, xác thực, firewall, phản hồi máy chủ |
| URL thay thế có canonical phù hợp | Một URL khác được chọn làm đại diện | Xác nhận đây là chủ đích hay cấu hình sai |
| URL có canonical do người dùng khai báo | Website chỉ định URL đại diện | So sánh với canonical Google chọn |
| URL bị loại do noindex | Trang yêu cầu không đưa vào chỉ mục | Xác minh noindex có chủ đích không |

Không đồng nhất “chưa index” với “lỗi”. Website thường có URL tham số, trang tìm kiếm nội bộ, bản in hoặc biến thể nội dung được chủ động loại trừ. Chỉ coi đó là vấn đề khi URL cần được lập chỉ mục theo chiến lược nhưng trạng thái thực tế đi lệch mong đợi.

## 2. Xác định trang nào cần giám sát ưu tiên

Không phải mọi URL đều có mức độ quan trọng như nhau. Giám sát hiệu quả bắt đầu bằng danh sách URL có giá trị tìm kiếm hoặc kinh doanh cao, thay vì cố theo dõi mọi URL với cùng tần suất.

### Nhóm trang cần ưu tiên

- Trang chủ, trang thương hiệu và trang giới thiệu chính.
- Trang danh mục hoặc trang dịch vụ tạo ra nhiều lượt truy cập và chuyển đổi.
- Trang sản phẩm đang bán hoặc có doanh thu đáng kể.
- Landing page nhắm đến nhóm truy vấn có ý định mua hoặc liên hệ cao.
- Trang địa điểm, chi nhánh hoặc thị trường quan trọng.
- Trang nội dung trụ cột hỗ trợ nhiều cụm chủ đề.
- Trang mới xuất bản cần xác nhận khả năng được crawl và index.
- Trang vừa được migration, đổi URL, đổi template hoặc cập nhật canonical.
- Trang từng bị mất index hoặc có lịch sử lỗi kỹ thuật.

### Xếp hạng mức độ quan trọng

Có thể chấm mức ưu tiên nội bộ dựa trên bốn nhóm tiêu chí:

| Tiêu chí | Câu hỏi |
|---|---|
| Giá trị kinh doanh | Trang đóng góp doanh thu, lead hoặc mục tiêu nào? |
| Giá trị tìm kiếm | Trang có clicks, impressions hoặc vị trí quan trọng không? |
| Vai trò cấu trúc | Trang có là hub, danh mục cha hoặc trang đích của nhiều liên kết không? |
| Rủi ro thay đổi | Trang vừa triển khai, đổi URL, đổi template hoặc có lỗi trước đây không? |

Có thể chia ba mức:

- **P1 – Tối quan trọng:** trang chủ, trang doanh thu lớn, landing page chiến lược hoặc trang có ảnh hưởng rộng.
- **P2 – Quan trọng:** danh mục, dịch vụ, bài trụ cột và trang có traffic ổn định.
- **P3 – Theo dõi thường kỳ:** trang có giá trị thấp hơn hoặc mới xuất bản, chưa có lịch sử hiệu suất.

Mức ưu tiên quyết định tần suất kiểm tra và thời gian phản hồi. Đây là quy tắc vận hành nội bộ, không phải phân loại chính thức của Google.

### Lập danh sách URL chuẩn

Mỗi URL nên có một bản ghi:

| Trường | Mục đích |
|---|---|
| URL ID | Mã ổn định để theo dõi |
| URL mong đợi | Địa chỉ cần được kiểm tra |
| Canonical mong đợi | URL đại diện theo chiến lược |
| Mức ưu tiên | P1, P2 hoặc P3 |
| Loại trang | Home, category, product, service, article... |
| Indexability mong đợi | Indexable hoặc intentionally excluded |
| Thị trường / ngôn ngữ | Phiên bản địa phương |
| Chủ sở hữu | Nhóm chịu trách nhiệm |
| Nguồn dữ liệu | Sitemap, CMS, danh sách sản phẩm hoặc inventory |
| Ngày xác minh gần nhất | Mốc kiểm tra gần nhất |
| Ghi chú | Migration, chiến dịch hoặc ngoại lệ |

Không dùng một danh sách URL tĩnh mãi mãi. Cần cập nhật khi xuất bản trang mới, ngừng kinh doanh sản phẩm, hợp nhất nội dung hoặc thay đổi cấu trúc website. Mọi thay đổi trong danh sách cần có lý do và ngày hiệu lực.

## 3. Định nghĩa trạng thái mong đợi cho từng URL

Trước khi cảnh báo, hệ thống phải biết điều gì là đúng. Một URL chỉ có thể bị gắn cờ bất thường khi trạng thái thực tế khác trạng thái mong đợi.

Với mỗi trang, cần xác định:

1. URL có cần được index không?
2. URL có trả mã HTTP 200 không?
3. Robots directive mong đợi là gì?
4. Canonical mong đợi là URL nào?
5. URL có nằm trong sitemap phù hợp không?
6. Có trang tương đương hoặc URL thay thế nào không?
7. Trang có được phép crawl và có nội dung chính đủ để phục vụ người dùng không?

Ví dụ:

| URL | Index mong đợi | Canonical mong đợi | Sitemap |
|---|---|---|---|
| / | Có | / | Có |
| /category/laptop/ | Có | Tự tham chiếu | Có |
| /product/model-a/ | Có khi sản phẩm còn kinh doanh | Tự tham chiếu | Có |
| /search?q=laptop | Không theo chiến lược hiện tại | Không khai báo hoặc theo quy tắc đã định | Không |
| /product/model-a/?sort=price | Thường không index độc lập | URL sản phẩm chuẩn | Không |

Các ví dụ trên chỉ minh họa. Một website có thể có chiến lược khác cho trang lọc hoặc biến thể sản phẩm. Không áp dụng noindex hoặc canonical theo mẫu chung nếu chưa hiểu mục tiêu URL.

### Phân biệt canonical và indexability

Canonical không phải chỉ thị tuyệt đối buộc Google phải chọn URL được khai báo. Đây là tín hiệu giúp xác định URL đại diện. Google có thể chọn URL khác nếu các tín hiệu khác cho thấy URL đó phù hợp hơn.

Robots.txt và noindex cũng có vai trò khác nhau:

- Robots.txt kiểm soát việc crawl.
- Meta robots hoặc X-Robots-Tag có thể yêu cầu không index.
- Canonical chỉ ra URL đại diện cho nội dung trùng hoặc gần trùng.
- Redirect chuyển người dùng và bot sang URL khác.

Không dùng robots.txt để thay thế noindex trong trường hợp cần công cụ tìm kiếm đọc được chỉ thị noindex. Nếu bot bị chặn crawl, nó có thể không đọc được meta robots hoặc canonical trên trang.

## 4. Thiết lập nguồn dữ liệu giám sát

Không một công cụ nào cung cấp toàn bộ trạng thái cần thiết. Nên kết hợp dữ liệu từ Search Console, crawl website, sitemap, log máy chủ và hệ thống quản lý nội dung.

### Google Search Console

Các khu vực hữu ích gồm:

- Page indexing report để quan sát nhóm trạng thái index ở cấp website.
- URL Inspection để kiểm tra thông tin của URL cụ thể.
- Sitemaps để xác nhận sitemap được xử lý và phát hiện vấn đề liên quan.
- Performance report để xem clicks, impressions, CTR và vị trí theo URL.
- Manual actions và Security issues để phát hiện vấn đề thuộc nhóm tương ứng.

Page indexing report có thể có độ trễ và không phải lúc nào cũng cung cấp danh sách tức thời cho mọi URL. URL Inspection hữu ích để điều tra trang quan trọng, nhưng không nên giả định có thể truy vấn thủ công mọi URL liên tục. Nếu dùng API hoặc công cụ tích hợp, cần tuân thủ quota và giới hạn hiện hành.

### Crawler SEO

Một crawler có thể kiểm tra hàng loạt URL để thu thập:

- Mã HTTP và redirect.
- Meta robots và X-Robots-Tag nếu công cụ hỗ trợ.
- Canonical khai báo.
- Title, H1 và nội dung chính.
- Liên kết nội bộ và độ sâu click.
- URL có trong sitemap.
- Robots.txt và khả năng truy cập tài nguyên.
- Trang lỗi, soft 404 hoặc nội dung mỏng.

Crawl cho biết trạng thái website tại thời điểm công cụ kiểm tra. Nó không chứng minh Google đã crawl hoặc index URL theo cùng cách. Cần phân biệt dữ liệu crawl nội bộ với dữ liệu trong Search Console.

### Sitemap và CMS

Sitemap giúp xác định URL website muốn công cụ tìm kiếm khám phá. CMS hoặc cơ sở dữ liệu nội dung giúp biết trang nào đang xuất bản, trang nào đã gỡ và trang nào cần index.

Đối chiếu sitemap với inventory để phát hiện:

- URL chuẩn quan trọng bị thiếu khỏi sitemap.
- URL redirect hoặc noindex vẫn còn trong sitemap.
- URL đã xóa nhưng vẫn được khai báo.
- Canonical trong sitemap không thống nhất với canonical trên trang.
- Trang mới xuất bản chưa được đưa vào nguồn khám phá phù hợp.

Sitemap là tín hiệu khám phá URL, không bảo đảm URL sẽ được index.

### Log máy chủ

Log có thể cho biết bot tìm kiếm đã yêu cầu URL nào, thời điểm nào, mã phản hồi ra sao và tần suất crawl thay đổi thế nào. Khi phân tích, cần xác minh request thực sự đến từ crawler hợp lệ thay vì chỉ dựa trên chuỗi user-agent dễ giả mạo.

Log hữu ích để phân biệt:

- Googlebot chưa truy cập lại URL sau triển khai.
- Bot liên tục gặp 5xx hoặc timeout.
- Bot tập trung crawl URL tham số không cần thiết.
- Trang quan trọng bị crawl ít bất thường.
- Một nhóm URL mới được phát hiện nhưng chưa được crawl.

## 5. Xây dựng lịch giám sát theo mức ưu tiên

Tần suất kiểm tra nên phù hợp với mức độ quan trọng, tốc độ thay đổi và rủi ro của website.

Một lịch tham khảo:

| Mức | Kiểm tra | Ví dụ tần suất |
|---|---|---|
| P1 | HTTP, robots, canonical, crawl và biến động hiệu suất | Hàng ngày hoặc sau mỗi lần triển khai lớn |
| P2 | Crawl, canonical, sitemap và trạng thái index theo mẫu | Hàng tuần |
| P3 | Crawl và kiểm tra trạng thái theo đợt | Hàng tháng hoặc theo chu kỳ nội dung |
| Trang mới | HTTP, canonical, robots, liên kết và trạng thái phát hiện | Sau xuất bản, rồi kiểm tra theo mốc phù hợp |
| Sau migration | Redirect, canonical, index và clicks | Theo dõi dày hơn trong giai đoạn chuyển đổi |

Đây là lịch gợi ý. Website thương mại điện tử có hàng nghìn sản phẩm thay đổi hàng ngày có thể cần kiểm tra thường xuyên hơn. Website nội dung ít thay đổi có thể dùng lịch thưa hơn.

### Tách kiểm tra tự động và kiểm tra thủ công

Tự động hóa phù hợp cho các tín hiệu có thể kiểm tra nhanh và thường xuyên:

- HTTP status.
- Robots directive.
- Canonical khai báo.
- Sitemap membership.
- Thay đổi URL hoặc template.
- Lỗi crawl.
- Biến động clicks và impressions theo ngưỡng.

Kiểm tra thủ công hoặc qua URL Inspection nên dành cho các trường hợp cần hiểu ngữ cảnh:

- Google chọn canonical khác.
- URL được crawl nhưng chưa index.
- Nội dung bị đánh giá là trùng lặp hoặc chất lượng thấp.
- URL quan trọng mất index mà không có lỗi crawl rõ ràng.
- Báo cáo tổng hợp có dấu hiệu không khớp với trạng thái thực tế.

## 6. Thiết kế tín hiệu cảnh báo

Cảnh báo cần chỉ ra vấn đề có thể hành động, tránh tạo quá nhiều cảnh báo nhiễu.

### Các tín hiệu nên theo dõi

**Mất index:** URL P1 trước đây được index nhưng trạng thái mới cho biết không còn trong chỉ mục hoặc bị thay thế bởi URL khác.

**Canonical thay đổi:** canonical khai báo thay đổi, biến mất hoặc Google chọn canonical khác so với URL mong đợi.

**Robots thay đổi:** meta robots chuyển sang noindex, X-Robots-Tag thay đổi hoặc robots.txt chặn URL/tài nguyên quan trọng.

**HTTP bất thường:** URL P1 chuyển từ 200 sang 3xx, 4xx, 5xx hoặc timeout ngoài kế hoạch.

**Sitemap lệch:** URL indexable bị thiếu, hoặc URL redirect/noindex được thêm vào sitemap.

**Hiệu suất giảm:** clicks hoặc impressions của URL quan trọng giảm mạnh so với baseline, sau khi đã xem xét nhu cầu và mùa vụ.

**Crawl bất thường:** crawler hợp lệ gặp lỗi tăng, tần suất truy cập thay đổi hoặc URL quan trọng không được crawl trong khoảng thời gian dự kiến.

### Kết hợp nhiều tín hiệu

Một cảnh báo đáng tin cậy thường cần nhiều bằng chứng hơn một lần kiểm tra đơn lẻ. Ví dụ:

- Canonical trên trang thay đổi và crawler xác nhận URL mới.
- URL P1 trả 200 nhưng meta robots bất ngờ chuyển sang noindex.
- Search Console báo canonical khác, trong khi sitemap và internal links vẫn trỏ đến URL cũ.
- Clicks giảm mạnh đồng thời số URL trong nhóm bị loại khỏi index tăng.

Không nhất thiết đợi mọi tín hiệu cùng xuất hiện mới xử lý. Một URL P1 có noindex ngoài ý muốn là sự cố cần điều tra ngay, dù clicks chưa giảm.

### Tránh cảnh báo do dữ liệu tạm thời

Dữ liệu Search Console có thể có độ trễ, trạng thái index có thể thay đổi theo lần crawl và một số báo cáo dùng dữ liệu tổng hợp. Cần quy định:

- Nguồn nào tạo cảnh báo.
- Thời điểm lấy dữ liệu.
- Điều kiện xác nhận lại.
- Mức ưu tiên.
- Người nhận cảnh báo.
- Khi nào tự đóng và khi nào cần người xác nhận.

Đối với tín hiệu không khẩn cấp, có thể yêu cầu hai lần quan sát liên tiếp hoặc một nguồn xác nhận thứ hai. Với lỗi nghiêm trọng như noindex hoặc 5xx diện rộng trên trang P1, không nên chờ nhiều chu kỳ chỉ để đủ điều kiện cảnh báo.

## 7. Phát hiện trang quan trọng bị mất chỉ mục

Khi một trang P1 có dấu hiệu mất index, cần xác minh URL và trạng thái trước khi kết luận.

### Bước 1: Xác nhận URL và lịch sử

- URL có còn tồn tại trong CMS không?
- Trang có vừa đổi slug, redirect hoặc hợp nhất không?
- Canonical mong đợi có thay đổi theo kế hoạch không?
- Trang có bị xóa, hết hạn hoặc ngừng kinh doanh không?
- Có bản URL khác đang thay thế hợp lý không?

Nếu URL đã được thay thế theo kế hoạch bằng redirect và canonical đúng, việc URL cũ không còn index có thể là kết quả mong muốn.

### Bước 2: Kiểm tra khả năng truy cập

Truy cập URL như người dùng và kiểm tra:

- Mã HTTP.
- Chuỗi redirect.
- Nội dung chính có tải đầy đủ không?
- Có lỗi máy chủ hoặc yêu cầu đăng nhập không?
- Tài nguyên cần thiết có bị chặn không?
- Nội dung có khác đáng kể so với trước không?

### Bước 3: Kiểm tra robots và canonical

- robots.txt có chặn URL hoặc tài nguyên quan trọng không?
- Meta robots có noindex không?
- X-Robots-Tag có chỉ thị không index không?
- Canonical có trỏ đúng URL không?
- Có nhiều canonical hoặc canonical được render khác nhau giữa HTML và DOM không?
- Internal links có đang trỏ sang URL khác không?

### Bước 4: Kiểm tra Search Console

Dùng URL Inspection để xem thông tin được báo cáo cho URL:

- Trạng thái index hiện tại.
- Lần crawl gần nhất nếu có.
- URL có được phép crawl không?
- User-declared canonical.
- Google-selected canonical nếu công cụ cung cấp.
- Thông tin crawl và index liên quan.

Live Test giúp kiểm tra khả năng truy cập hiện tại, nhưng không chứng minh URL đã được index. Kết quả live test và trạng thái index trong chỉ mục là hai loại thông tin khác nhau.

### Bước 5: Xác định nguyên nhân

Không dừng ở kết luận “URL không được index”. Phải xác định vấn đề thuộc nhóm nào: truy cập, robots, canonical, trùng lặp, chất lượng nội dung, cấu trúc liên kết hay thay đổi có chủ đích.

## 8. Phân tích thay đổi canonical

Canonical là một trong những tín hiệu quan trọng nhất khi giám sát URL trùng hoặc gần trùng. Cần theo dõi cả canonical do website khai báo và canonical mà Google chọn.

### Các loại sai lệch thường gặp

**Canonical trỏ sang URL không tương đương:** trang sản phẩm A khai báo canonical sang sản phẩm B dù hai trang có nội dung và mục đích khác nhau.

**Canonical trỏ về trang chủ:** template lỗi khiến nhiều URL cùng khai báo canonical về homepage.

**Canonical không nhất quán:** HTML ban đầu và DOM render có giá trị khác nhau, hoặc plugin và template cùng chèn canonical.

**Canonical trỏ đến URL redirect:** URL chuẩn khai báo lại chuyển hướng sang địa chỉ khác, tạo tín hiệu không rõ ràng.

**Canonical trỏ đến URL noindex hoặc bị chặn:** URL đích không phải ứng viên index phù hợp.

**Canonical thiếu hoặc sai phiên bản:** trang HTTPS trỏ về HTTP, www/non-www không thống nhất hoặc ngôn ngữ bị gắn nhầm.

**Google chọn canonical khác:** Google thấy URL khác có tín hiệu mạnh hơn như nội dung tương tự, internal links, sitemap hoặc redirect.

### Các tín hiệu canonical cần đồng bộ

| Tín hiệu | Cách kiểm tra |
|---|---|
| Canonical trong HTML | Đọc thẻ link rel=canonical |
| Canonical sau render | Kiểm tra DOM nếu JavaScript thay đổi markup |
| Redirect | Xác nhận URL đích và trạng thái chuyển hướng |
| Internal links | Kiểm tra liên kết nội bộ trỏ đến URL nào |
| Sitemap | Chỉ khai báo URL chuẩn cần index theo chiến lược |
| Hreflang | Đảm bảo các phiên bản ngôn ngữ tham chiếu đúng URL tương ứng |
| Nội dung | Xác định URL có thực sự tương đương hay không |
| Google-selected canonical | Xem URL Google chọn trong URL Inspection khi có dữ liệu |

Không dùng canonical để hợp nhất hai trang có mục đích tìm kiếm khác nhau chỉ vì chúng có một số đoạn nội dung giống nhau. Nếu hai trang thực sự tương đương, cần nhất quán giữa canonical, redirect khi phù hợp, internal links và sitemap.

### Google chọn canonical khác có luôn là lỗi?

Không. Google có thể chọn URL khác khi các tín hiệu cho thấy URL đó là phiên bản đại diện phù hợp hơn. Ví dụ, hai URL có nội dung giống nhau và website đã có redirect hoặc liên kết nội bộ nhất quán về một URL.

Cần điều tra khi lựa chọn đó trái với chiến lược hoặc làm mất trang có giá trị độc lập. Đừng coi mọi khác biệt giữa user-declared canonical và Google-selected canonical là sự cố nghiêm trọng. Đánh giá nội dung, redirect, internal links, sitemap và nhu cầu index của từng URL.

## 9. Chẩn đoán theo dấu hiệu và nguyên nhân gốc

Bảng dưới đây giúp định hướng điều tra ban đầu:

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra ưu tiên |
|---|---|---|
| Nhiều URL P1 cùng bị noindex | Lỗi template hoặc cấu hình CMS | So sánh phiên bản template, meta robots và response header |
| Canonical của nhiều trang trỏ về homepage | Biến dữ liệu sai hoặc fallback template | Kiểm tra logic sinh canonical và dữ liệu URL |
| Google chọn canonical khác | Tín hiệu URL không nhất quán hoặc nội dung trùng | Internal links, sitemap, redirect và nội dung |
| URL trả 5xx | Máy chủ, CDN, ứng dụng hoặc giới hạn tài nguyên | Log, uptime, CDN và thời điểm lỗi |
| Crawled – currently not indexed | Nội dung ít giá trị, trùng lặp hoặc tín hiệu chưa đủ | Nội dung, liên kết nội bộ, canonical và crawl history |
| Discovered – currently not indexed | URL ít được ưu tiên crawl hoặc cấu trúc khám phá yếu | Internal links, sitemap, crawl demand và log |
| URL bị chặn robots | Quy tắc robots không phù hợp | Robots.txt theo path và user-agent |
| Trang bị soft 404 | Nội dung rỗng, lỗi ứng dụng hoặc trang không còn ý nghĩa | HTTP thực tế, nội dung và template |
| Trang mới chưa được phát hiện | Thiếu liên kết hoặc sitemap | Internal links, sitemap và quy trình xuất bản |
| Chỉ một thị trường mất index | Bản địa hóa, hreflang hoặc URL mapping sai | Phiên bản ngôn ngữ, canonical và hreflang |

Các trạng thái báo cáo có thể thay đổi theo thời gian. Dùng tên trạng thái hiện tại trong Search Console và xác minh nguyên nhân bằng dữ liệu trực tiếp. Không kết luận nguyên nhân chỉ từ tên một trạng thái.

## 10. Phân loại mức độ sự cố và thời gian phản hồi

Mức độ sự cố cần phản ánh cả giá trị trang, phạm vi ảnh hưởng và độ chắc chắn của bằng chứng.

| Mức | Ví dụ | Hướng phản hồi |
|---|---|---|
| Critical | Trang chủ hoặc nhiều URL doanh thu lớn bị noindex, canonical sai hàng loạt hoặc lỗi 5xx diện rộng | Báo ngay nhóm kỹ thuật và SEO, khoanh vùng, xem xét hotfix/rollback |
| High | Một nhóm danh mục hoặc landing page quan trọng mất index hoặc Google chọn canonical sai hàng loạt | Điều tra trong ngày làm việc, xác định template và phạm vi |
| Medium | Một số URL P2 có canonical hoặc trạng thái index bất thường | Xác minh, tạo ticket và theo dõi đến khi sửa |
| Low | URL P3 mới xuất bản chưa được index hoặc một biến thể có trạng thái chưa rõ | Theo dõi theo lịch, kiểm tra liên kết và nội dung |

Có thể đặt SLA nội bộ cho từng mức, nhưng cần điều chỉnh theo quy mô và khả năng vận hành. Ví dụ, Critical cần người chịu trách nhiệm nhận cảnh báo ngay; High cần được phân công trong ngày; Medium và Low theo backlog và lịch kiểm tra.

Không nên dùng cùng một mức ưu tiên cho tất cả URL. Một trang P3 chưa index sau vài ngày có thể bình thường; một trang P1 bị noindex ngoài ý muốn cần phản ứng nhanh.

## 11. Quy trình xử lý sự cố mất index hoặc canonical sai

Một quy trình nhất quán giúp giảm thời gian từ phát hiện đến khắc phục.

1. **Tiếp nhận cảnh báo:** ghi URL, thời điểm, nguồn cảnh báo và mức ưu tiên.
2. **Xác minh:** kiểm tra URL trực tiếp, crawl và Search Console; xác định đây có phải thay đổi có chủ đích không.
3. **Khoanh vùng:** tìm URL khác cùng template, thư mục, CMS rule hoặc nguồn dữ liệu.
4. **Xác định nguyên nhân gốc:** robots, noindex, canonical, HTTP, redirect, nội dung, internal links hoặc sitemap.
5. **Đánh giá tác động:** số URL duy nhất, clicks, impressions, conversions và doanh thu/lead liên quan.
6. **Chọn biện pháp:** sửa cấu hình, template, dữ liệu hoặc cấu trúc URL; rollback nếu thay đổi mới gây lỗi diện rộng.
7. **Kiểm tra trước phát hành:** xác nhận HTML, HTTP, robots, canonical và liên kết trên mẫu URL.
8. **Triển khai và xác minh:** crawl lại, kiểm tra live URL và trạng thái Search Console khi dữ liệu cập nhật.
9. **Theo dõi phục hồi:** xác nhận Google crawl lại, chọn canonical phù hợp và URL trở lại trạng thái mong đợi nếu đủ điều kiện.
10. **Đóng sự cố:** lưu bằng chứng trước/sau, nguyên nhân, phạm vi, hành động và bài học phòng ngừa.

Không đóng sự cố chỉ vì thẻ canonical đã được sửa trên một URL mẫu. Cần kiểm tra các URL cùng template và xác minh thay đổi đã được triển khai trên toàn phạm vi dự kiến.

### Sơ đồ xử lý

~~~text
Cảnh báo URL quan trọng
          |
          v
Xác minh URL và trạng thái mong đợi
          |
          v
Có phải thay đổi có chủ đích?
       /       \
     Có         Không
     |            |
 Ghi nhận       Khoanh vùng
 và đóng        template/URL
                  |
                  v
            Tìm nguyên nhân
                  |
                  v
           Sửa hoặc rollback
                  |
                  v
          Crawl và kiểm tra lại
                  |
                  v
       Theo dõi trạng thái index
                  |
                  v
           Đóng sự cố có chứng cứ
~~~

## 12. Khắc phục theo từng nhóm nguyên nhân

### Lỗi noindex hoặc robots

- Xác định nguồn sinh chỉ thị: template, CMS, plugin, header hoặc cấu hình triển khai.
- Sửa đúng phạm vi URL cần index.
- Kiểm tra robots.txt để bot có thể crawl và đọc chỉ thị mới.
- Crawl lại cả URL mẫu và các URL cùng template.
- Xác nhận không làm index nhầm trang cần loại trừ.

Không xóa noindex toàn site nếu chỉ một nhóm URL bị ảnh hưởng. Thay đổi phạm vi quá rộng có thể làm lộ trang nội bộ, trang tham số hoặc nội dung không dành cho tìm kiếm.

### Lỗi canonical

- Xác định URL chuẩn thực sự theo chiến lược nội dung.
- Sửa logic template hoặc dữ liệu canonical.
- Đồng bộ internal links, sitemap, redirect và hreflang.
- Kiểm tra URL đích trả mã HTTP phù hợp và có thể index.
- Xác minh các trang có nội dung độc lập không bị gộp nhầm.

Nếu cần hợp nhất hai URL, quyết định dùng redirect hay canonical dựa trên mục tiêu người dùng, mức tương đương nội dung và cấu trúc website. Không tạo chuỗi redirect dài hoặc vòng lặp.

### Lỗi HTTP và máy chủ

- Kiểm tra log, ứng dụng, CDN, cache và thời điểm phát sinh.
- Phân biệt lỗi tạm thời với lỗi lặp lại.
- Khôi phục phản hồi 200 cho URL cần hoạt động.
- Xác minh không có redirect hoặc trang lỗi giả dạng 200.
- Theo dõi bot truy cập lại sau khi hệ thống ổn định.

### Nội dung trùng lặp hoặc ít giá trị

- Xác định các URL có nội dung và mục đích thực sự tương đương.
- Hợp nhất trang khi phù hợp và chuyển hướng URL cũ nếu có phương án thay thế rõ ràng.
- Giữ URL độc lập nếu chúng phục vụ nhu cầu khác nhau và có nội dung riêng.
- Cải thiện nội dung, dữ liệu và liên kết nội bộ khi trang có giá trị nhưng chưa đủ tín hiệu.
- Tránh tạo nhiều biến thể URL không có nhu cầu tìm kiếm riêng.

Canonical không phải cách khắc phục tự động cho mọi vấn đề nội dung. Nếu trang không có giá trị riêng, cần xem xét lại cấu trúc nội dung và mục tiêu URL.

### Trang quan trọng mới xuất bản

- Xác nhận trang trả mã 200 và không có noindex ngoài ý muốn.
- Đảm bảo canonical trỏ đến URL chuẩn.
- Đưa URL vào sitemap phù hợp.
- Tạo internal links từ trang liên quan và có thể truy cập.
- Kiểm tra nội dung chính và dữ liệu render.
- Theo dõi quá trình phát hiện, crawl và index theo thời gian.

Không gửi yêu cầu index lặp đi lặp lại nếu nguyên nhân là URL không thể crawl, canonical sai hoặc nội dung không đủ giá trị.

## 13. Theo dõi phục hồi sau khắc phục

Sửa website không đồng nghĩa URL sẽ được index lại ngay. Công cụ tìm kiếm cần phát hiện thay đổi, crawl và xử lý lại URL. Vì vậy, cần phân biệt trạng thái website đã sửa với trạng thái Google đã cập nhật.

Theo dõi theo các lớp:

| Lớp | Bằng chứng phục hồi |
|---|---|
| Website | HTTP, robots, canonical và nội dung đúng |
| Khám phá | URL có trong sitemap hoặc internal links hợp lệ |
| Crawl | Log hoặc Search Console cho thấy bot truy cập lại |
| Index | Trạng thái URL trong Search Console được cập nhật phù hợp |
| Canonical | Google-selected canonical khớp chiến lược khi có dữ liệu |
| Hiệu suất | Impressions, clicks và conversions phục hồi theo xu hướng |

Có thể chia trạng thái ticket:

- Detected: phát hiện bất thường.
- Investigating: đang xác minh và khoanh vùng.
- Fix deployed: bản sửa đã phát hành.
- Recrawled: công cụ tìm kiếm đã crawl lại.
- Reprocessed: trạng thái index/canonical đã được cập nhật.
- Monitoring: đang theo dõi độ ổn định.
- Closed: đủ bằng chứng và không tái diễn trong cửa sổ theo dõi đã định.

Không đánh dấu Closed chỉ vì Fix deployed. Cần ghi rõ phần nào đã được xác minh và phần nào đang chờ công cụ tìm kiếm cập nhật.

## 14. Đo tác động kinh doanh của sự cố

Khi trang quan trọng mất index, cần ước lượng tác động để ưu tiên nguồn lực. Có thể dùng dữ liệu lịch sử làm tham chiếu, nhưng phải ghi rõ đây là ước tính.

Các chỉ số nên theo dõi:

- Số URL P1/P2 mất index hoặc có canonical sai.
- Clicks và impressions trước/sau sự cố.
- Organic sessions của landing page.
- Conversions, đơn hàng hoặc lead liên quan.
- Doanh thu hoặc giá trị lead nếu có dữ liệu đáng tin cậy.
- Thời gian từ phát hiện đến khắc phục.
- Thời gian từ khắc phục đến crawl/index lại.
- Số lần tái diễn theo template hoặc nguồn dữ liệu.

Ví dụ, một landing page trước đây có trung bình 100 clicks mỗi ngày nhưng giảm về gần 0 sau khi bị noindex. Có thể ước tính phần clicks bị ảnh hưởng bằng baseline cùng kỳ, nhưng không nên coi 100 clicks mỗi ngày là tổn thất chắc chắn nếu nhu cầu thị trường hoặc thứ hạng cũng thay đổi.

Với nhiều URL, không cộng mức trung bình của từng trang nếu các URL có query hoặc traffic chồng lấn. Báo cáo theo URL duy nhất và phạm vi cohort. Đối với conversions, dùng hệ thống Analytics/CRM/đơn hàng theo định nghĩa đã thống nhất.

### Mẫu báo cáo tác động

| Trường | Nội dung |
|---|---|
| Incident ID | Mã sự cố |
| Thời điểm bắt đầu | Ngày phát hiện đầu tiên và mốc triển khai liên quan |
| URL bị ảnh hưởng | Danh sách URL duy nhất |
| Mức ưu tiên | Critical, High, Medium hoặc Low |
| Loại lỗi | Noindex, canonical, robots, HTTP, duplicate hoặc khác |
| Clicks baseline | Theo cùng kỳ và bộ lọc |
| Clicks trong sự cố | Giá trị thực tế |
| Conversions | Số lượng và nguồn |
| Tác động ước tính | Ghi rõ phương pháp và giả định |
| Thời gian xử lý | Từ phát hiện đến fix và đến phục hồi |
| Nguyên nhân gốc | Template, CMS, deploy, dữ liệu hoặc hạ tầng |
| Phòng ngừa | Kiểm thử, cảnh báo hoặc quy trình mới |

## 15. Ví dụ: nhóm trang sản phẩm bị Google chọn canonical khác

Một website thương mại điện tử có 80 trang sản phẩm quan trọng. Sau khi cập nhật template, Search Console cho thấy một số URL có Google-selected canonical trỏ sang trang danh mục hoặc một biến thể sản phẩm khác.

### Phát hiện

- 12 trong 80 URL có canonical Google chọn khác với canonical khai báo.
- Clicks của nhóm bị ảnh hưởng giảm trong cùng giai đoạn.
- Crawler nội bộ cho thấy canonical trên một số trang đã thay đổi.
- Sitemap vẫn chứa URL sản phẩm cũ.
- Internal links từ danh mục trỏ đến một số biến thể có tham số.

### Điều tra

1. Kiểm tra HTML và DOM để xác định canonical được render.
2. So sánh template cũ và mới.
3. Kiểm tra dữ liệu sản phẩm và logic chọn URL biến thể.
4. Kiểm tra internal links, sitemap và redirect.
5. Xác định trang sản phẩm nào có nội dung độc lập và cần index.
6. Xác minh URL canonical mục tiêu trả 200, có nội dung đúng và không bị noindex.

### Khắc phục

- Sửa template để mỗi trang sản phẩm khai báo canonical đúng theo quy tắc.
- Cập nhật internal links trỏ đến URL chuẩn.
- Loại URL tham số không cần index khỏi sitemap.
- Giữ các biến thể có nhu cầu và nội dung độc lập theo chính sách URL đã thống nhất.
- Crawl lại 80 URL và kiểm tra mẫu đại diện.

### Xác minh

- Crawler xác nhận canonical trên website đúng.
- Search Console được kiểm tra lại sau khi Google crawl và xử lý.
- Theo dõi clicks, impressions và conversion của 12 URL.
- Chỉ đóng incident khi có bằng chứng trạng thái đã ổn định hoặc ghi rõ URL nào còn chờ xử lý.

Không kết luận rằng canonical sai là nguyên nhân duy nhất của toàn bộ mức giảm clicks nếu còn biến động thị trường hoặc thay đổi khác. Báo cáo nên nêu mối liên hệ thời gian và bằng chứng kỹ thuật đã xác minh.

## 16. Ngăn sự cố tái diễn

Giám sát liên tục cần được gắn vào quy trình phát triển và xuất bản.

### Kiểm tra trước khi deploy

- Unit hoặc integration check cho canonical và robots theo loại trang.
- Kiểm tra mẫu HTML được render.
- So sánh sitemap và URL canonical.
- Crawl staging với tập URL đại diện.
- Kiểm tra redirect và mã HTTP.
- Kiểm tra template dùng chung có ảnh hưởng URL ngoài phạm vi không.

### Kiểm tra sau khi deploy

- Crawl ngay nhóm URL thay đổi.
- So sánh canonical, robots và HTTP với phiên bản trước.
- Theo dõi log máy chủ và lỗi bot.
- Kiểm tra Search Console theo lịch phù hợp.
- Theo dõi clicks và impressions của URL P1.
- Đặt người chịu trách nhiệm xác nhận cảnh báo.

### Quản lý thay đổi

Mỗi lần thay đổi template, migration, plugin SEO hoặc cấu hình CMS cần có:

- Change ID và người sở hữu.
- Danh sách URL và template bị ảnh hưởng.
- Canonical và indexability mong đợi.
- Kết quả kiểm tra trước/sau.
- Kế hoạch rollback.
- Mốc xác minh crawl/index sau phát hành.

Nên có kiểm thử tự động cho các lỗi có thể phát hiện ngay, ví dụ canonical trỏ về homepage, noindex xuất hiện ngoài ý muốn trên template P1 hoặc URL chuẩn trả redirect. Các kiểm thử này giúp phát hiện lỗi trước khi chờ Search Console cập nhật.

## 17. Checklist giám sát định kỳ

| Hạng mục | Điều kiện xác nhận |
|---|---|
| Danh sách ưu tiên | URL P1/P2/P3 và chủ sở hữu được cập nhật |
| Trạng thái mong đợi | Mỗi URL biết có cần index và canonical nào là chuẩn |
| HTTP | URL quan trọng trả mã phản hồi đúng |
| Robots | Không có chặn crawl hoặc noindex ngoài ý muốn |
| Canonical | Canonical khai báo khớp chiến lược |
| Google-selected canonical | Sai lệch quan trọng được xác minh và phân loại |
| Sitemap | URL chuẩn cần index được khai báo; URL loại trừ không bị thêm nhầm |
| Internal links | Liên kết trỏ đến URL chuẩn |
| Crawl | Bot có thể truy cập và không gặp lỗi diện rộng |
| Index | URL quan trọng giữ trạng thái phù hợp |
| Hiệu suất | Clicks, impressions và conversions được theo dõi |
| Cảnh báo | Có ngưỡng, mức ưu tiên và người nhận |
| Incident | Có nguyên nhân, hành động, bằng chứng và trạng thái phục hồi |
| Phòng ngừa | Template và quy trình deploy có kiểm tra indexability |

## 18. Nguyên tắc vận hành giám sát tìm kiếm

Giám sát số trang quan trọng bị mất index hoặc thay đổi canonical cần dựa trên trạng thái mong đợi của từng URL. Một cảnh báo chỉ hữu ích khi nó cho biết URL nào bị ảnh hưởng, sai lệch là gì, mức độ quan trọng ra sao và ai cần xử lý.

Kết hợp Search Console, crawler, sitemap, CMS và log máy chủ để có góc nhìn đầy đủ. Dùng kiểm tra tự động cho HTTP, robots, canonical và các thay đổi template; dùng URL Inspection và điều tra thủ công cho các trường hợp Google chọn canonical khác hoặc URL không được index dù website có vẻ hợp lệ.

Khi phát hiện sự cố, xác minh trước khi kết luận, khoanh vùng theo template và sửa nguyên nhân gốc. Sau khi triển khai bản sửa, tiếp tục theo dõi crawl, index, canonical và hiệu suất cho đến khi có bằng chứng phục hồi. Cách làm này giúp đội SEO bảo vệ những trang tạo giá trị, phát hiện lỗi sớm và giảm nguy cơ một thay đổi kỹ thuật nhỏ ảnh hưởng đến khả năng tìm thấy website.
