# Diễn tập rollback dự án di chuyển website và đánh giá crawl, traffic, chuyển đổi sau ra mắt

Một dự án migration không kết thúc khi website mới được đưa lên production. Sau cutover, đội ngũ phải xác nhận crawler truy cập đúng URL, nội dung và tín hiệu SEO còn nguyên, người dùng hoàn thành được tác vụ và hệ thống đo lường ghi nhận chính xác. Nếu xuất hiện lỗi nghiêm trọng, nhóm cần biết khi nào tiếp tục sửa nóng, khi nào dừng phát hành và cách quay lại môi trường cũ mà không làm mất dữ liệu phát sinh sau cutover.

Rollback là một quyết định vận hành có rủi ro. Chuyển traffic về môi trường cũ có thể khôi phục khả năng truy cập, nhưng không tự động đảo ngược các thay đổi dữ liệu, đơn hàng, tài khoản, URL, DNS, cache hoặc cấu hình đã phát sinh. Vì vậy, kế hoạch rollback phải được thiết kế, kiểm thử và phê duyệt trước launch.

Bài thực hành này hướng dẫn cách tổ chức diễn tập rollback, xác định ngưỡng go/no-go, thực hiện chuyển traffic về môi trường cũ, bảo toàn dữ liệu ghi mới, kiểm tra crawl sau cutover và đánh giá traffic cùng chuyển đổi. Tình huống và số liệu ở phần thực hành là giả định để học phương pháp, không phải kết quả của một dự án thật.

## 1. Mục tiêu học tập và sản phẩm bàn giao

Sau bài thực hành, người học có thể:

- Xác định điều kiện cần có trước khi diễn tập rollback.
- Phân biệt rollback ứng dụng, routing, database và DNS.
- Thiết lập trigger, ngưỡng cảnh báo và quyền quyết định.
- Thực hiện runbook rollback theo trình tự có kiểm soát.
- Bảo toàn đơn hàng, tài khoản và dữ liệu phát sinh sau cutover.
- Xác minh HTTP, robots, canonical, redirect, sitemap và khả năng crawl.
- Đánh giá traffic, conversion rate và lỗi trong hành trình chuyển đổi.
- Phân biệt lỗi kỹ thuật với biến động nhu cầu, SERP hoặc tracking.
- Quyết định khi nào đủ điều kiện relaunch.
- Viết postmortem và kế hoạch phòng ngừa tái diễn.

### Sản phẩm cần bàn giao

1. Rollback plan có phạm vi, owner, trigger và điều kiện dừng.
2. Runbook từng bước cho cutover, rollback và xác minh.
3. Bảng rủi ro dữ liệu và phương án đồng bộ khi quay lại.
4. Baseline SEO, traffic, conversion và crawl trước migration.
5. Bộ kiểm thử smoke test sau rollback.
6. Dashboard hoặc bảng theo dõi sau launch.
7. Quyết định go/no-go dựa trên dữ liệu.
8. Báo cáo diễn tập và postmortem có hành động khắc phục.

Một nghiên cứu tốt không chỉ chứng minh nhóm biết nút chuyển traffic ở đâu. Nó phải chứng minh nhóm có thể phục hồi website, bảo toàn dữ liệu, xác minh SEO và biết khi nào đủ an toàn để phát hành lại.

## 2. Xác định loại migration và cơ chế rollback

Không có một phương án rollback dùng chung cho mọi migration. Cách quay lại phụ thuộc phần nào đã thay đổi.

| Loại thay đổi | Cơ chế rollback có thể dùng | Rủi ro cần kiểm soát |
|---|---|---|
| Application release | Redeploy phiên bản ứng dụng cũ | Database schema hoặc API có thể không tương thích |
| Hosting/origin | Chuyển routing về origin cũ | Cache, session và cấu hình hạ tầng |
| Load balancer/edge routing | Chuyển traffic về pool cũ | Health check, connection draining và session |
| DNS/hostname | Khôi phục record DNS cũ | Cache DNS và propagation không đồng thời |
| CMS/database | Restore hoặc chuyển lại database | Mất dữ liệu ghi mới, schema và transaction |
| URL structure | Khôi phục routing/redirect cũ hoặc sửa mapping | Redirect loop, canonical và URL đã được crawl |
| Domain migration | Quay routing/domain theo kế hoạch | Liên kết ngoài, Search Console và tín hiệu domain |

### Rollback không chỉ là đổi DNS

Đổi DNS có thể không chuyển toàn bộ người dùng ngay lập tức do cache resolver, TTL và cache ở các lớp trung gian. Nếu dự án dùng load balancer hoặc edge routing, việc chuyển traffic có thể nhanh hơn, nhưng vẫn phải xác minh health check và session.

Rollback ứng dụng cũng không tự động khôi phục database. Nếu phiên bản mới đã ghi dữ liệu theo schema mới, phiên bản cũ có thể không đọc được. Cần kiểm tra tính tương thích ngược và kế hoạch đồng bộ trước khi quyết định.

### Chọn cơ chế cho bài thực hành

Tình huống xuyên suốt sử dụng cùng hostname và giao thức HTTPS. Cutover được thực hiện qua load balancer từ origin cũ sang origin mới. Origin cũ vẫn được giữ lại để có thể nhận traffic trở lại. URL structure chỉ thay đổi ở một nhóm trang đã có mapping.

Đây là giả định giúp tập trung vào quy trình rollback. Với dự án đổi domain hoặc DNS, cần bổ sung kế hoạch propagation, domain properties và xử lý URL theo phạm vi thực tế.

## 3. Thiết kế rollback plan trước launch

Rollback plan phải được viết và duyệt trước khi chuyển traffic. Một câu "có thể quay lại bản cũ" không đủ để đội ngũ thực hiện trong sự cố.

### Những thông tin bắt buộc

- Phiên bản hiện tại và phiên bản mới.
- Origin hoặc routing đích trước và sau cutover.
- Người có quyền tuyên bố rollback.
- Người thực hiện chuyển traffic.
- Người phụ trách database và dữ liệu ghi mới.
- Người xác minh SEO, analytics và chức năng.
- Trigger và ngưỡng thời gian.
- Thời gian rollback dự kiến.
- Điều kiện để tiếp tục sửa nóng thay vì rollback.
- Điều kiện để dừng rollback và escalation.
- Kênh liên lạc và cách ghi lại timeline.

### Rollback readiness checklist

- Origin cũ còn hoạt động và đã được kiểm tra.
- Cấu hình cũ, artifact và secrets cần thiết có thể truy cập.
- Database backup và snapshot đã được xác minh.
- Có event log hoặc phương án đồng bộ dữ liệu ghi sau cutover.
- Redirect map và robots/canonical/sitemap của phiên bản cũ còn lưu.
- DNS, load balancer hoặc edge route có thể khôi phục.
- Cache purge/invalidation có kế hoạch.
- Smoke test và người xác minh đã được chỉ định.
- Có dashboard theo dõi lỗi và chuyển đổi.

Không coi backup là hợp lệ chỉ vì file tồn tại. Cần xác minh khả năng restore hoặc phục hồi trong môi trường thử nghiệm phù hợp.

## 4. Xác định trigger và ngưỡng go/no-go

Trigger là điều kiện khiến nhóm phải điều tra hoặc hành động. Ngưỡng rollback cần được thống nhất trước launch để giảm tranh luận khi sự cố xảy ra.

### Nhóm trigger

| Nhóm | Ví dụ |
|---|---|
| Availability | Website không truy cập được hoặc health check thất bại diện rộng |
| HTTP errors | 5xx tăng trên URL quan trọng hoặc lỗi gateway kéo dài |
| Crawl/index | Robots/noindex chặn nhầm nhiều trang cần index |
| URL integrity | Redirect loop, sai đích hoặc 404 trên landing page quan trọng |
| Content | Nội dung, giá hoặc dữ liệu sản phẩm bị sai diện rộng |
| Conversion | Checkout, form, đăng nhập hoặc thanh toán lỗi |
| Data integrity | Đơn hàng, tài khoản hoặc transaction bị mất/ghi sai |
| Security | Rò rỉ dữ liệu hoặc cấu hình truy cập sai |
| Performance | Latency hoặc timeout vượt ngưỡng chịu đựng |

### Ví dụ ngưỡng cho một dự án

Ngưỡng sau chỉ là ví dụ cần được điều chỉnh theo baseline và mức rủi ro:

- 5xx vượt 2% request trên nhóm URL trọng yếu trong 10 phút liên tục.
- Hơn 10% URL quan trọng bị robots/noindex chặn ngoài dự kiến.
- Redirect loop hoặc sai đích ảnh hưởng đến landing page cốt lõi.
- Tỷ lệ lỗi checkout/form vượt 5% trong 10 phút hoặc giao dịch bị ghi sai.
- Website không phục vụ được trong 5 phút và không có biện pháp phục hồi nhanh.
- Phát hiện lỗi toàn vẹn dữ liệu hoặc vấn đề bảo mật nghiêm trọng.

Một lỗi nhỏ ở trang ít giá trị không nhất thiết yêu cầu rollback toàn hệ thống. Ngược lại, lỗi dữ liệu hoặc bảo mật có thể yêu cầu dừng ngay cả khi traffic chưa giảm.

### Ba mức quyết định

- **GO:** các tiêu chí bắt buộc đạt, monitoring hoạt động và có owner trực.
- **HOLD:** có lỗi nhưng phạm vi được kiểm soát; tạm dừng mở rộng traffic để điều tra hoặc sửa.
- **ROLLBACK/NO-GO:** trigger nghiêm trọng đã vượt ngưỡng hoặc không thể khắc phục an toàn trong cửa sổ cho phép.

Ghi rõ người có quyền quyết định cuối cùng. Không để nhiều nhóm tự ý chuyển routing theo các hướng khác nhau.

## 5. Lập baseline trước khi cutover

Baseline là mốc so sánh để đánh giá website sau launch. Cần lưu dữ liệu đủ chi tiết để phân biệt thay đổi kỹ thuật với biến động bình thường.

### Baseline kỹ thuật

- Số URL chuẩn và indexable theo từng loại trang.
- HTTP status của URL mẫu và URL quan trọng.
- Tỷ lệ 2xx, 3xx, 4xx, 5xx.
- Canonical, robots, hreflang và sitemap.
- Redirect map và số bước redirect.
- Crawl depth, inlinks và các trang orphan đã biết.
- Thời gian phản hồi và uptime.
- Verified crawler requests trong server logs.

### Baseline tìm kiếm

- Search Console clicks, impressions, CTR và average position.
- Truy vấn và landing page quan trọng.
- Phân đoạn theo thiết bị, quốc gia và nhóm trang.
- Trạng thái indexing và Google-selected canonical nếu có.

### Baseline kinh doanh

- Organic sessions.
- Leads, orders hoặc các conversion chính.
- Conversion rate.
- Revenue hoặc qualified lead value nếu đo được.
- Tỷ lệ lỗi form/checkout.
- Tỷ lệ hủy hoặc giao dịch thất bại.

### Chọn khoảng thời gian

Nên lưu ít nhất vài tuần trước launch để thấy xu hướng, ngày trong tuần và mùa vụ. Có thể dùng median hoặc trung bình đã loại các ngày sự cố, nhưng phải ghi rõ phương pháp.

Không chỉ lưu tổng website. Phân nhóm theo trang chủ, danh mục, sản phẩm, bài viết, địa phương, ngôn ngữ và landing page có chuyển đổi.

## 6. Chuẩn bị dữ liệu và môi trường để có thể quay lại

Rollback có thể gây mất dữ liệu nếu hệ thống mới đã nhận đơn hàng hoặc thay đổi tài khoản sau cutover.

### Phân loại dữ liệu

- **Read-only content:** bài viết, hình ảnh và cấu hình nội dung.
- **Transactional writes:** đơn hàng, thanh toán, booking và form.
- **User state:** tài khoản, địa chỉ, giỏ hàng, preference.
- **Catalog changes:** giá, tồn kho, trạng thái sản phẩm.
- **Operational data:** log, event, queue và trạng thái job.

Mỗi loại cần xác định hệ thống nào là source of truth và cách đồng bộ.

### Các chiến lược đồng bộ

- **Write freeze:** tạm dừng ghi trong cửa sổ rollback nếu nghiệp vụ cho phép.
- **Dual-write:** ghi vào cả hai hệ thống, nhưng cần xử lý consistency và lỗi một phía.
- **Event log/queue:** lưu sự kiện phát sinh để replay vào môi trường cũ.
- **Replication:** đồng bộ dữ liệu liên tục, có giám sát độ trễ.
- **Export/import:** dùng cho tập dữ liệu nhỏ hoặc loại dữ liệu có thể đối soát.

Không mặc định dual-write luôn an toàn. Nếu một lần ghi thành công ở hệ thống này nhưng thất bại ở hệ thống kia, dữ liệu có thể lệch. Cần idempotency key, retry và reconciliation.

### Trước khi rollback

1. Ghi thời điểm bắt đầu và phạm vi sự cố.
2. Dừng hoặc kiểm soát các thao tác ghi theo kế hoạch.
3. Chụp snapshot và lưu event log.
4. Đếm bản ghi mới phát sinh kể từ cutover.
5. Đối soát transaction, đơn hàng và tài khoản.
6. Replay hoặc đồng bộ sang môi trường cũ.
7. Xác nhận không mất hoặc nhân đôi dữ liệu.
8. Chỉ sau đó mới chuyển traffic về hệ thống cũ.

Không restore một backup cũ lên production khi chưa xử lý các ghi mới. Việc đó có thể xóa đơn hàng và thay đổi hợp lệ phát sinh sau snapshot.

## 7. Runbook rollback theo trình tự

Runbook cần ngắn, rõ và đủ chi tiết để người trực thực hiện dưới áp lực.

### Bước 1: Declare incident

- Xác nhận trigger bằng dashboard, log hoặc kiểm thử.
- Ghi thời điểm bắt đầu, phạm vi và người phát hiện.
- Chỉ định incident lead.
- Thông báo các nhóm liên quan theo kênh đã thống nhất.

### Bước 2: Freeze changes

- Dừng deploy và các thay đổi không liên quan.
- Tạm dừng batch migration hoặc job đồng bộ có thể làm tăng sai lệch.
- Kiểm soát write traffic theo kế hoạch dữ liệu.
- Giữ nguyên bằng chứng và log.

### Bước 3: Chọn rollback scope

Xác định cần quay lại:

- Một service hoặc feature flag.
- Phiên bản ứng dụng.
- Origin/routing.
- Database hoặc schema.
- Toàn bộ môi trường.

Chọn phạm vi nhỏ nhất có thể xử lý nguyên nhân, nhưng không giữ một phần hệ thống lỗi nếu nó tiếp tục gây rủi ro.

### Bước 4: Reconcile data

- Chụp snapshot trạng thái mới.
- Đồng bộ các ghi hợp lệ về hệ thống cũ.
- Kiểm tra transaction ID và idempotency.
- Đối chiếu số lượng và trạng thái bản ghi.
- Ghi lại những dữ liệu chưa thể replay.

### Bước 5: Switch traffic

- Chuyển load balancer/edge route về origin cũ hoặc thực hiện cơ chế đã duyệt.
- Xác nhận health check của origin cũ.
- Purge hoặc cập nhật cache theo kế hoạch.
- Kiểm tra session và kết nối đang mở.
- Không tắt môi trường mới trước khi đã lưu bằng chứng và xác nhận dữ liệu.

### Bước 6: Smoke test

- Trang chủ và các URL trọng yếu trả mã đúng.
- Trang danh mục và sản phẩm hiển thị nội dung đúng.
- Form, đăng nhập, giỏ hàng và checkout hoạt động.
- Robots.txt, canonical, sitemap và redirect đúng.
- Analytics và server logs ghi nhận request.
- Không còn lỗi 5xx hoặc redirect loop diện rộng.

### Bước 7: Monitor và đóng incident

- Theo dõi availability, latency, 4xx/5xx và conversion.
- Kiểm tra crawl bằng công cụ và log.
- Ghi quyết định giữ rollback hoặc thử lại.
- Lưu timeline, bằng chứng và owner.
- Chỉ đóng incident khi các tiêu chí phục hồi đạt.

## 8. Xử lý DNS, load balancer, cache và session

Các lớp định tuyến và cache có thể khiến người dùng nhìn thấy phiên bản khác nhau sau rollback.

### DNS

Nếu dùng DNS để chuyển traffic:

- Kiểm tra TTL trước khi migration.
- Ghi lại record cũ và mới.
- Xác định resolver và CDN có cache riêng không.
- Không giả định mọi người dùng nhận record mới ngay.
- Theo dõi request đến cả origin cũ và mới trong giai đoạn chuyển tiếp.

### Load balancer hoặc edge routing

Nếu dùng routing:

- Xác nhận health check của pool cũ.
- Chuyển traffic theo cấu hình đã kiểm thử.
- Kiểm tra connection draining và sticky session.
- Theo dõi lỗi upstream và tỷ lệ request theo origin.
- Có cách khôi phục route nếu thay đổi mới gây lỗi.

### Cache

- Purge cache chứa HTML hoặc redirect sai.
- Không xóa cache toàn hệ thống nếu có thể làm quá tải origin.
- Xác nhận cache key không phân phối nhầm phiên bản.
- Kiểm tra CDN cache và browser cache.

### Session và cookie

Kiểm tra domain, path, secure, sameSite và thời hạn cookie. Nếu phiên bản mới thay đổi cấu trúc session, người dùng có thể bị đăng xuất hoặc giỏ hàng bị mất khi quay lại.

## 9. Bảo vệ tín hiệu SEO trong rollback

Rollback không được tạo ra một trạng thái SEO khác với môi trường mà nhóm dự định phục vụ.

### Robots và index directives

- robots.txt trên hostname công khai phải phù hợp môi trường đang phục vụ.
- Không mang Disallow của staging sang production.
- Kiểm tra meta robots và X-Robots-Tag.
- Không chặn crawler để che lỗi website.
- Kiểm tra các thư mục quan trọng có thể crawl.

### Canonical và URL

- Canonical phải trỏ đến URL chuẩn đang được phục vụ.
- Không để canonical trỏ về hostname staging hoặc origin nội bộ.
- URL redirect phải có đích đúng và không loop.
- Internal links nên trỏ trực tiếp đến URL chuẩn.
- Nếu rollback về cấu trúc URL cũ, xác nhận mapping và routing cũ vẫn hợp lệ.

### Sitemap và hreflang

- Phục hồi sitemap tương ứng với phiên bản đang chạy.
- Không gửi sitemap chứa URL chỉ tồn tại trên môi trường chưa hoạt động.
- Hreflang phải trỏ đến các phiên bản công khai và tương ứng.
- Kiểm tra URL trong sitemap trả mã phù hợp và không bị noindex ngoài ý muốn.

### Search Console

Với cùng domain và property, tiếp tục theo dõi trạng thái crawl/indexing trong property hiện có. Không dùng công cụ removals để xử lý sự cố kỹ thuật thông thường. Sau khi hệ thống ổn định, kiểm tra URL Inspection và Page indexing report theo thời gian.

Nếu dự án đổi domain, cần có kế hoạch riêng cho property cũ/mới, redirect và công cụ thay đổi địa chỉ phù hợp. Không áp dụng hướng dẫn đổi domain cho migration chỉ đổi origin nhưng giữ nguyên hostname.

## 10. Smoke test sau rollback

Smoke test xác minh nhanh những luồng quan trọng nhất sau khi chuyển traffic về môi trường cũ.

### Nhóm URL SEO

- Trang chủ.
- Trang danh mục.
- Trang sản phẩm/dịch vụ quan trọng.
- Bài viết có traffic hoặc backlink.
- Landing page tạo chuyển đổi.
- URL cũ và URL mới trong mapping.

### Kiểm tra HTTP và nội dung

- Status code đúng với kỳ vọng.
- Không có 5xx hoặc timeout.
- Redirect đi đúng đích và không có loop.
- Nội dung, title, H1 và canonical đúng.
- Không có noindex hoặc robots block ngoài ý muốn.
- Trang render đủ nội dung trên mobile và desktop.

### Kiểm tra chức năng

- Tìm kiếm nội bộ và bộ lọc.
- Đăng nhập và tài khoản.
- Thêm giỏ hàng.
- Gửi form hoặc tạo booking.
- Checkout và xác nhận giao dịch.
- Event analytics và conversion.

Smoke test không thay thế regression test đầy đủ. Nó xác nhận những đường đi quan trọng nhất để quyết định hệ thống có thể tiếp tục phục vụ hay cần escalation.

## 11. Đánh giá crawl sau launch

Crawl audit giúp phát hiện lỗi URL và template ngay sau cutover. Cần so sánh với baseline thay vì chỉ nhìn số lỗi hiện tại.

### Các chỉ số cần theo dõi

- Tỷ lệ URL trả 2xx, 3xx, 4xx và 5xx.
- Số URL quan trọng trả lỗi.
- Redirect chain và loop.
- Canonical mismatch.
- URL bị noindex hoặc robots block ngoài ý muốn.
- Sitemap coverage và URL không chuẩn.
- Internal links đến URL lỗi hoặc redirect.
- Crawl depth và orphan candidates.
- Render failures và tài nguyên bị chặn.

### Phân biệt mã HTTP

| Kết quả | Diễn giải |
|---|---|
| 200 | Request thành công; vẫn phải kiểm tra nội dung và chỉ thị index |
| 301/308 | Redirect vĩnh viễn; kiểm tra đích và tính tương đương |
| 302/307 | Redirect tạm thời; kiểm tra có đúng mục đích |
| 404/410 | Không tìm thấy/đã gỡ; kiểm tra có ngoài kế hoạch không |
| 429 | Rate limit; xem WAF và giới hạn crawler |
| 5xx | Lỗi máy chủ hoặc upstream; ưu tiên điều tra |

### Kiểm tra theo nhóm trang

Không chỉ crawl ngẫu nhiên. Phân nhóm:

- Trang chủ và trang điều hướng.
- Danh mục.
- Sản phẩm.
- Bài viết.
- Trang địa phương/ngôn ngữ.
- URL đã đổi và redirect.
- Trang tạo chuyển đổi.

Một lỗi template có thể ảnh hưởng hàng trăm URL cùng lúc. Kiểm tra theo page type giúp tìm nguyên nhân chung.

## 12. Kết hợp crawl, server logs và Search Console

Ba nguồn cung cấp góc nhìn khác nhau:

| Nguồn | Trả lời câu hỏi | Thời gian phản hồi |
|---|---|---|
| Crawler kiểm thử | URL hiện tại trả gì, link/canonical/robots ra sao? | Nhanh, theo lần chạy |
| Server/CDN logs | Bot và người dùng thực sự request URL nào, nhận mã gì? | Gần thời gian thực nếu log sẵn |
| Search Console | Google ghi nhận crawl, indexing và hiệu suất tìm kiếm thế nào? | Có độ trễ xử lý và báo cáo |

### Xác minh Googlebot

User-agent có chữ Googlebot chưa đủ chứng minh request đến từ Google. Khi cần phân tích crawl, xác minh crawler theo hướng dẫn chính thức, chẳng hạn kiểm tra reverse DNS và forward DNS phù hợp.

### Những gì cần đối chiếu

- URL crawler kiểm thử báo lỗi có xuất hiện trong log không?
- Googlebot đã request URL mới chưa?
- Bot nhận 200, redirect, 403, 429 hay 5xx?
- Có request đến URL cũ sau khi cutover không?
- CDN/WAF có chặn trước khi request đến origin không?
- Search Console đã ghi nhận URL và canonical mới chưa?

Không kết luận Google chưa crawl chỉ vì Search Console chưa cập nhật ngay sau launch. Dùng log để kiểm tra request thực tế và chờ báo cáo cập nhật theo độ trễ bình thường.

## 13. Đánh giá traffic sau launch

Traffic cần được phân tích theo mốc thời gian, nhóm trang và nguồn dữ liệu.

### Chỉ số chính

- Organic clicks từ Search Console.
- Organic sessions từ analytics.
- Landing page sessions.
- Branded và non-branded query groups.
- Impressions, CTR và average position.
- Referral traffic nếu URL hoặc domain thay đổi.

### So sánh phù hợp

- So sánh cùng ngày trong tuần khi có mùa vụ.
- Dùng median nhiều tuần làm baseline nếu traffic biến động.
- Tách thiết bị, quốc gia, loại trang và nhóm truy vấn.
- Ghi rõ thời gian cutover và rollback.
- Phân biệt thời gian website chạy phiên bản mới và phiên bản cũ.

### Tránh kết luận quá sớm

Search Console không phải dashboard realtime. Dữ liệu clicks và indexing có thể trễ. Analytics có thể phản hồi nhanh hơn nhưng phụ thuộc tag, consent và cấu hình attribution.

Trong những giờ đầu, ưu tiên uptime, logs, HTTP, crawl test và conversion tracking. Dùng Search Console để đánh giá quá trình Google xử lý URL trong những ngày tiếp theo.

## 14. Đánh giá chuyển đổi và hành trình người dùng

Traffic ổn định không có nghĩa migration thành công nếu người dùng không thể hoàn thành tác vụ.

### Các chỉ số

    Conversion rate =
    Số conversions / Số sessions × 100%

    Conversion change (%) =
    (Conversion rate sau launch - Conversion rate baseline)
    / Conversion rate baseline × 100%

Theo dõi riêng:

- Form start và form submit.
- Add to cart và begin checkout.
- Purchase/order success.
- Booking hoặc lead qualified.
- Lỗi API, payment và xác nhận giao dịch.
- Tỷ lệ bỏ dở từng bước.

### Phân tích theo landing page

Một landing page có thể giữ clicks nhưng conversion giảm vì form, CTA hoặc checkout lỗi. Ngược lại, conversion giảm có thể do thay đổi traffic mix chứ không phải chức năng.

Phân đoạn:

- Organic landing pages.
- Thiết bị.
- Quốc gia/khu vực.
- Trang đích và loại trang.
- New vs returning users nếu phù hợp.
- Các bước trong funnel.

Kiểm tra cả tracking: event có bị mất, gửi trùng hoặc thay đổi định nghĩa sau migration không?

## 15. Phân biệt lỗi kỹ thuật với biến động nhu cầu và SERP

Traffic giảm sau launch là một tín hiệu, không tự nó chứng minh migration là nguyên nhân.

### Dấu hiệu nghiêng về lỗi kỹ thuật

- URL quan trọng trả 404/5xx hoặc redirect sai.
- Robots/noindex chặn nhầm.
- Canonical trỏ sai hostname hoặc trang khác.
- Nội dung không render hoặc thiếu.
- Googlebot giảm request hoặc nhận lỗi.
- Internal links và sitemap vẫn trỏ URL cũ.
- Conversion funnel lỗi sau khi thay nền tảng.

### Dấu hiệu có thể liên quan thị trường/SERP

- Impressions giảm trên nhiều website hoặc nhóm truy vấn cùng ngành.
- Nhu cầu tìm kiếm theo mùa giảm.
- SERP thay đổi và có thêm tính năng chiếm click.
- Đối thủ tăng hiện diện.
- Branded demand thay đổi do hoạt động marketing.

### Dấu hiệu lỗi tracking

- Server logs và đơn hàng thực tế ổn định nhưng analytics conversions giảm.
- Tag hoặc event không được gửi.
- Consent configuration thay đổi.
- Cross-domain/session attribution bị đứt.
- Conversion bị đếm trùng hoặc định nghĩa thay đổi.

Kết luận cần dựa trên nhiều nguồn và timeline. Nếu URL trả lỗi, sửa lỗi đó trước khi quy biến động cho thuật toán hoặc nhu cầu.

## 16. Dashboard theo dõi launch và rollback

Dashboard cần giúp incident lead ra quyết định nhanh, đồng thời cung cấp đủ bối cảnh để SEO và kỹ thuật điều tra.

### Bảng điều khiển vận hành

| Nhóm | Chỉ số | Cảnh báo ví dụ |
|---|---|---|
| Availability | Uptime, health check | Origin không healthy |
| HTTP | 4xx/5xx rate | 5xx vượt ngưỡng dự án |
| Crawl | Verified bot requests, bot status codes | Bot nhận lỗi hoặc bị chặn |
| Index signals | Robots/noindex/canonical mismatch | Trang quan trọng bị chặn |
| URL mapping | Redirect success, 404, loops | URL ưu tiên sai đích |
| Performance | TTFB, latency, timeout | Vượt SLO đã duyệt |
| Conversion | Form/checkout success rate | Tỷ lệ lỗi vượt ngưỡng |
| Business | Orders, leads, revenue | Giảm bất thường so baseline |

### Thiết kế cảnh báo

- Có ngưỡng và thời gian duy trì, tránh alert theo một spike ngắn.
- Phân biệt critical URL với URL ít quan trọng.
- Gửi cảnh báo đến đúng owner.
- Có link đến log, trace hoặc dashboard chi tiết.
- Ghi nhận thời điểm bắt đầu và kết thúc sự cố.

Không đặt ngưỡng chung cho mọi website. Dùng baseline, SLO và mức chịu rủi ro của dự án.

## 17. Tổ chức diễn tập rollback (game day)

Diễn tập cần kiểm tra cả con người, quy trình và hệ thống. Không nhất thiết phải gây sự cố trên production để kiểm tra khả năng phản ứng.

### Các hình thức

- **Tabletop exercise:** nhóm đi qua kịch bản và quyết định dựa trên dữ kiện giả lập.
- **Technical dry run:** kiểm tra thao tác routing, restore và smoke test trong môi trường thử.
- **Controlled failover:** chuyển một phần traffic theo kế hoạch có giám sát.
- **Production rollback drill:** chỉ thực hiện khi được phê duyệt, có cửa sổ và phạm vi an toàn.

### Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Incident lead | Điều phối, ghi timeline và ra quyết định theo quyền được giao |
| Release/DevOps lead | Routing, deployment, origin và cache |
| Database/data lead | Snapshot, replay, reconciliation |
| SEO lead | Crawl, robots, canonical, redirect và sitemap |
| Analytics lead | Sessions, events, conversions và tracking |
| Business owner | Đánh giá tác động khách hàng và chấp thuận go/no-go |

### Kịch bản diễn tập

1. Bắt đầu từ trạng thái pre-launch đã được kiểm tra.
2. Giả lập cutover sang origin mới.
3. Phát tín hiệu 5xx và lỗi conversion.
4. Cung cấp kết quả crawl cho thấy URL quan trọng bị chặn.
5. Yêu cầu nhóm xác minh ngưỡng và quyết định HOLD hay ROLLBACK.
6. Kiểm tra data reconciliation.
7. Thực hiện switch traffic theo runbook.
8. Chạy smoke test và kiểm tra SEO.
9. Đánh giá dữ liệu sau rollback.
10. Ghi nhận thời gian, sai sót và hành động cải thiện.

### Chỉ số đánh giá diễn tập

- Thời gian phát hiện (MTTD).
- Thời gian quyết định.
- Thời gian phục hồi (MTTR).
- Tỷ lệ bước runbook thực hiện đúng.
- Số lỗi dữ liệu hoặc sai lệch sau replay.
- Số URL trọng yếu vượt qua smoke test.
- Mức đầy đủ của log và timeline.

Mục tiêu không phải đạt thời gian nhanh bằng mọi giá. Không được bỏ qua bước đối soát dữ liệu để rút ngắn MTTR.

## 18. Bài thực hành: dự án migration của Gia Dụng An Phát

Đây là một tình huống giả định. Website thương mại điện tử Gia Dụng An Phát chuyển từ CMS cũ sang nền tảng mới, giữ nguyên hostname và HTTPS. Hệ thống dùng load balancer để chuyển traffic giữa hai origin. URL của phần lớn trang được giữ; một nhóm URL danh mục và bài hướng dẫn có thay đổi theo mapping.

### Phạm vi dự án

- 3.000 URL chuẩn cần kiểm tra.
- 400 URL được đánh dấu ưu tiên cao vì có traffic hoặc chuyển đổi.
- 30 URL có thay đổi slug và đã có mapping.
- Origin cũ được giữ lại trong giai đoạn launch.
- 37 đơn hàng và 11 cập nhật hồ sơ khách hàng phát sinh trong hệ thống mới trước khi rollback.
- Event log có lưu các thay đổi sau cutover để đối soát và replay.

### Baseline 28 ngày trước launch

| Chỉ số | Median mỗi ngày |
|---|---:|
| Organic clicks | 4.000 |
| Organic sessions | 5.000 |
| Orders từ organic sessions | 150 |
| Conversion rate | 3,0% |
| Verified crawler requests | 1.200 |
| URL chuẩn trong inventory | 3.000 |

Conversion rate được tính bằng 150 orders / 5.000 organic sessions = 3,0%. Đây là baseline giả định, không phải số liệu thực tế.

### Dữ liệu kỹ thuật trong lần launch đầu

Crawl 3.000 URL sau cutover cho kết quả:

| Trạng thái | Số URL | Ghi chú |
|---|---:|---|
| 200 | 2.760 | Một số trang vẫn có tín hiệu SEO sai |
| 404 | 120 | 75 URL thuộc nhóm ưu tiên |
| 5xx | 60 | 24/400 URL ưu tiên bị lỗi trong cửa sổ đo |
| 3xx ngoài dự kiến | 60 | 40 redirect chain, 20 sai đích |
| **Tổng** | **3.000** | |

Các phát hiện khác:

- robots.txt vô tình chặn thư mục /guides/, ảnh hưởng 420 URL, trong đó có 310 URL ưu tiên.
- 210 URL trả 200 nhưng canonical trỏ về hostname staging/cũ không đúng cấu hình production.
- Tỷ lệ lỗi checkout tăng từ baseline 1,5% lên 12% số lần thử checkout.
- Trong 15 phút liên tục, 5xx trên nhóm URL ưu tiên ở mức 6%.

Các phát hiện robots và canonical là lớp kiểm tra bổ sung, có thể chồng lấn với nhóm HTTP trong bảng; không cộng chúng vào tổng 3.000 URL lần nữa.

### Sự kiện dữ liệu

Tại thời điểm quyết định rollback:

- Có 37 đơn hàng mới đã được ghi trong nền tảng mới.
- Có 11 cập nhật hồ sơ khách hàng.
- Event log lưu transaction ID và timestamp.
- Quy trình replay sang nền tảng cũ đã được chuẩn bị nhưng cần đối soát số lượng và trạng thái.

### Ngưỡng đã được dự án phê duyệt

- 5xx trên URL ưu tiên vượt 2% trong 10 phút.
- Hơn 10% URL ưu tiên bị chặn crawl/index ngoài dự kiến.
- Lỗi checkout vượt 5% trong 10 phút.
- Lỗi dữ liệu hoặc giao dịch nghiêm trọng yêu cầu dừng ngay.

Trong tình huống, cả ba ngưỡng đầu đều bị vượt. Nhóm kỹ thuật ước tính cần ít nhất 45 phút để sửa triệt để robots, routing và checkout; cửa sổ sửa nóng tối đa đã thống nhất là 15 phút.

## 19. Yêu cầu người học thực hiện

Dựa trên dữ kiện của Gia Dụng An Phát, hãy hoàn thành các nhiệm vụ:

1. Xác định quyết định GO, HOLD hay ROLLBACK và nêu bằng chứng.
2. Chọn thứ tự các bước trong runbook từ lúc declare incident đến khi traffic quay lại origin cũ.
3. Mô tả cách bảo toàn 37 đơn hàng và 11 cập nhật hồ sơ khách hàng.
4. Phân loại các lỗi crawl theo mức độ ưu tiên và nhóm nguyên nhân.
5. Nêu những kiểm tra bắt buộc sau rollback đối với robots, canonical, redirect, sitemap và chức năng.
6. Tính mức thay đổi của traffic và conversion trong bộ số liệu sau relaunch bên dưới.
7. Đề xuất tiêu chí để cho phép relaunch phiên bản mới.
8. Viết danh sách dữ liệu cần đưa vào postmortem.

### Số liệu sau khi rollback và sau khi sửa lỗi

Sau khi rollback, nhóm giữ origin cũ phục vụ trong thời gian khắc phục. Sau đó, môi trường mới được sửa và relaunch có kiểm soát. Bảng dưới đây ghi median theo ngày trong các cửa sổ so sánh:

| Giai đoạn | Organic clicks/ngày | Organic sessions/ngày | Orders/ngày |
|---|---:|---:|---:|
| Baseline 28 ngày | 4.000 | 5.000 | 150 |
| Ngày đầy đủ đầu tiên sau rollback | 3.880 | 4.850 | 143 |
| Ngày 1 sau relaunch | 3.720 | 4.650 | 135 |
| Ngày 2 sau relaunch | 3.920 | 4.900 | 147 |

### Kết quả crawl kiểm tra lại trước relaunch

| Trạng thái | Số URL |
|---|---:|
| 200 | 2.970 |
| 301/308 theo mapping đã duyệt | 30 |
| 404/410 ngoài kế hoạch | 0 |
| 5xx | 0 |
| Redirect loop hoặc sai đích | 0 |
| **Tổng** | **3.000** |

Kiểm tra bổ sung cho thấy:

- robots.txt không còn chặn /guides/.
- Canonical của các URL ưu tiên trỏ về hostname production chuẩn.
- Sitemap chỉ chứa URL chuẩn và URL hoạt động.
- Các URL trong nhóm 30 thay đổi slug chuyển hướng đúng theo mapping.
- Checkout error rate trở về 1,6% sau khi sửa.
- Verified crawler requests là 1.050/ngày vào ngày 1 và 1.180/ngày vào ngày 2 sau relaunch.

Các số liệu đều là dữ liệu giả định được cung cấp cho bài tập.

## 20. Phần tự đối chiếu và kiểm tra phép tính

### Quyết định rollback

Quyết định phù hợp là ROLLBACK. Bằng chứng gồm:

- 5xx trên URL ưu tiên là 6%, vượt ngưỡng 2% trong 15 phút.
- 310 URL ưu tiên bị robots block, vượt ngưỡng 10%.
- Checkout error rate là 12%, vượt ngưỡng 5%.
- Thời gian sửa ước tính 45 phút, dài hơn cửa sổ sửa nóng 15 phút.

Đây là nhiều trigger độc lập cùng chỉ về rủi ro nghiêm trọng. Tiếp tục phục vụ phiên bản mới trong khi sửa sẽ kéo dài tác động lên crawl và giao dịch.

### Thứ tự rollback

Một trình tự hợp lý:

1. Declare incident và chỉ định incident lead.
2. Freeze deploy và các job thay đổi dữ liệu.
3. Snapshot hệ thống mới và lưu log.
4. Đối soát 37 đơn hàng và 11 cập nhật hồ sơ.
5. Replay các event hợp lệ sang hệ thống cũ bằng transaction ID/idempotency.
6. Xác minh không mất hoặc nhân đôi dữ liệu.
7. Kiểm tra health của origin cũ.
8. Chuyển routing về origin cũ.
9. Purge cache cần thiết.
10. Smoke test HTTP, SEO và conversion.
11. Theo dõi lỗi, traffic và dữ liệu sau rollback.

### Kiểm tra conversion rate

Baseline:

    150 / 5.000 × 100% = 3,00%

Ngày đầy đủ đầu tiên sau rollback:

    143 / 4.850 × 100% ≈ 2,95%

Ngày 1 sau relaunch:

    135 / 4.650 × 100% ≈ 2,90%

Ngày 2 sau relaunch:

    147 / 4.900 × 100% = 3,00%

Conversion rate ngày 2 đã trở lại mức baseline theo bộ dữ liệu giả định. Tuy nhiên, cần tiếp tục theo dõi đủ lâu và kiểm tra chất lượng đơn hàng, không chỉ tỷ lệ.

### Tính mức thay đổi traffic

Organic sessions ngày 1 sau relaunch:

    (4.650 - 5.000) / 5.000 × 100% = -7,0%

Organic sessions ngày 2 sau relaunch:

    (4.900 - 5.000) / 5.000 × 100% = -2,0%

Organic clicks ngày 2:

    (3.920 - 4.000) / 4.000 × 100% = -2,0%

Các chỉ số đang tiến gần baseline nhưng không chứng minh mọi vấn đề đã hết. Cần tiếp tục phân đoạn theo nhóm URL, truy vấn, thiết bị và quốc gia.

### Diễn giải crawl

Kết quả kiểm tra lại có 2.970 URL trả 200 và 30 redirect đã được duyệt. Không còn 404/410 ngoài kế hoạch, 5xx, loop hoặc redirect sai đích trong tập kiểm tra. Điều này cho thấy các lỗi kỹ thuật được phát hiện đã được xử lý trong phạm vi mẫu.

Không kết luận Google đã lập chỉ mục toàn bộ 3.000 URL chỉ từ kết quả crawl. Cần theo dõi verified bot logs, URL Inspection và Page indexing report sau khi Google xử lý lại.

## 21. Điều kiện cho phép relaunch

Relaunch chỉ nên diễn ra khi nguyên nhân gốc đã được xử lý và các tiêu chí bắt buộc được kiểm tra lại.

### Tiêu chí kỹ thuật

- Không còn lỗi 5xx trên URL trọng yếu.
- Robots và index directives đúng.
- Canonical, hreflang và sitemap nhất quán.
- URL mapping và redirect đã được crawl kiểm tra.
- Nội dung và structured data chính xác.
- Render và tài nguyên quan trọng hoạt động.
- Origin, CDN, WAF và cache ổn định.

### Tiêu chí dữ liệu và chức năng

- Đơn hàng và cập nhật sau rollback đã được đối soát.
- Không có transaction bị mất hoặc nhân đôi.
- Checkout, form, đăng nhập và các luồng chính đạt kiểm thử.
- Analytics events và conversion tracking hoạt động.
- Backup và rollback readiness đã được xác nhận lại.

### Tiêu chí vận hành

- Runbook được cập nhật từ bài học của lần rollback.
- Trigger và owner được xác nhận.
- Monitoring và alert hoạt động.
- Có cửa sổ relaunch, người trực và kế hoạch dừng.
- Có nhóm URL pilot và tiêu chí mở rộng traffic.

### Relaunch theo giai đoạn

Nếu kiến trúc cho phép, có thể mở traffic theo nhóm hoặc tỷ lệ tăng dần. Sau mỗi bước:

1. Kiểm tra health và lỗi.
2. Kiểm tra URL trọng yếu.
3. Kiểm tra checkout/conversion.
4. Kiểm tra logs và crawl.
5. Chỉ tăng traffic khi ngưỡng ổn định.

Không dùng pilot nhỏ để bỏ qua kiểm tra các trang có giá trị cao. Một số lỗi chỉ xuất hiện ở template hoặc luồng giao dịch ít được dùng.

## 22. Postmortem và kế hoạch phòng ngừa

Postmortem mô tả điều gì đã xảy ra, tác động ra sao, vì sao hệ thống không phát hiện hoặc ngăn được lỗi sớm hơn và hành động nào sẽ giảm khả năng tái diễn.

### Cấu trúc postmortem

1. Tóm tắt sự cố và mức độ ảnh hưởng.
2. Timeline từ cutover đến phát hiện, quyết định, rollback và phục hồi.
3. Trigger nào đã vượt ngưỡng.
4. URL, template, người dùng và giao dịch bị ảnh hưởng.
5. Nguyên nhân gốc và yếu tố góp phần.
6. Cách rollback được thực hiện.
7. Kết quả đối soát dữ liệu.
8. Tình trạng crawl, traffic và conversions.
9. Điều gì đã hoạt động tốt và điều gì chưa.
10. Action items, owner và deadline.

### Phân biệt nguyên nhân và triệu chứng

Ví dụ:

- Triệu chứng: nhiều trang 5xx.
- Nguyên nhân có thể: origin mới timeout khi truy vấn database.
- Yếu tố góp phần: load test không bao phủ nhóm truy vấn có dữ liệu lớn.
- Lỗ hổng quy trình: không có cảnh báo theo URL ưu tiên.

Tương tự, robots block có thể do cấu hình staging được đưa lên production; conversion giảm có thể do endpoint checkout đổi nhưng tag hoặc API contract chưa được kiểm thử end-to-end.

### Action items nên đo được

Mỗi hành động cần:

- Mô tả thay đổi cụ thể.
- Owner chịu trách nhiệm.
- Deadline.
- Mức ưu tiên.
- Tiêu chí nghiệm thu.
- Cách xác minh sau hoàn thành.

Không kết thúc postmortem bằng một mục chung như "cẩn thận hơn khi launch". Hãy biến nguyên nhân thành kiểm thử tự động, monitoring, quy tắc release hoặc cải thiện runbook.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Xem rollback là đổi DNS hoặc route | Bỏ qua database, session và cache | Lập kế hoạch cho toàn bộ lớp hệ thống |
| Restore backup cũ mà không đối soát write mới | Mất đơn hàng hoặc cập nhật hợp lệ | Snapshot, event replay và reconciliation |
| Chờ traffic giảm mới quyết định | Lỗi kỹ thuật có thể gây hại trước khi số liệu cập nhật | Dùng trigger kỹ thuật và conversion realtime |
| Tin Search Console là realtime | Đánh giá sai tình trạng crawl/index ngay sau launch | Kết hợp crawler, logs và GSC |
| Chỉ kiểm tra trang chủ | Bỏ sót lỗi theo template và landing page | Test URL ưu tiên theo nhóm |
| Không kiểm tra robots/canonical sau rollback | Môi trường cũ có thể vẫn mang cấu hình sai | Smoke test tín hiệu SEO |
| Chỉ đo clicks | Bỏ qua lỗi funnel và chất lượng chuyển đổi | Theo dõi sessions, conversion rate và giao dịch |
| Rollback nhiều lớp không có thứ tự | Tạo trạng thái hệ thống không nhất quán | Dùng runbook và incident lead |
| Tắt môi trường mới ngay sau khi quay lại | Mất bằng chứng và khó điều tra | Giữ cô lập, snapshot và log |
| Relaunch ngay sau khi lỗi biến mất tạm thời | Nguyên nhân gốc có thể còn tồn tại | Kiểm tra lại tiêu chí và chạy pilot |
| Đóng incident khi uptime phục hồi | URL hoặc conversion có thể vẫn lỗi | Xác minh kỹ thuật, SEO và nghiệp vụ |

## 24. Checklist tổng hợp diễn tập rollback và đánh giá sau launch

### Trước launch

- [ ] Đã xác định cơ chế cutover và rollback cho từng lớp.
- [ ] Origin cũ, backup và cấu hình cũ đã được kiểm tra.
- [ ] Đã xác định source of truth và cách bảo toàn dữ liệu ghi mới.
- [ ] Có trigger, ngưỡng, incident lead và người phê duyệt.
- [ ] Đã lưu baseline crawl, Search Console, analytics và conversions.
- [ ] Redirect map, robots, canonical và sitemap đã được kiểm tra.
- [ ] Runbook và smoke test đã được diễn tập.

### Trong sự cố

- [ ] Đã declare incident và ghi timeline.
- [ ] Đã freeze thay đổi và xác định rollback scope.
- [ ] Đã snapshot và lưu logs.
- [ ] Đã đối soát/replay dữ liệu phát sinh sau cutover.
- [ ] Đã xác minh origin cũ trước khi chuyển traffic.
- [ ] Đã switch route và xử lý cache/session theo kế hoạch.
- [ ] Đã smoke test URL, chức năng, SEO và analytics.

### Sau rollback

- [ ] Availability, latency và HTTP errors ổn định.
- [ ] Robots, canonical, redirect, sitemap và internal links đúng.
- [ ] Đã kiểm tra verified crawler logs và crawl mẫu.
- [ ] Đã xác nhận dữ liệu giao dịch không mất hoặc nhân đôi.
- [ ] Đã theo dõi traffic, sessions, orders và conversion rate.
- [ ] Đã phân biệt dữ liệu realtime với dữ liệu Search Console có độ trễ.

### Trước relaunch

- [ ] Nguyên nhân gốc đã được sửa và kiểm thử.
- [ ] Crawl kiểm tra lại đạt tiêu chí.
- [ ] Checkout/form và tracking đạt tiêu chí.
- [ ] Backup, rollback readiness và owner đã xác nhận.
- [ ] Có kế hoạch relaunch theo giai đoạn và điều kiện dừng.

### Sau relaunch

- [ ] Đã so sánh với baseline cùng nhóm URL và thời gian.
- [ ] Đã theo dõi crawl, indexing và Google-selected canonical.
- [ ] Đã theo dõi clicks, impressions, sessions và conversions.
- [ ] Đã lưu postmortem và action items có owner/deadline.

Diễn tập rollback và đánh giá crawl, traffic, chuyển đổi sau ra mắt giúp đội ngũ xử lý sự cố dựa trên dữ liệu và khôi phục dịch vụ có kiểm soát. Khi kế hoạch bao gồm trigger rõ ràng, bảo toàn dữ liệu ghi mới, runbook có thể thực hiện, kiểm tra SEO sau chuyển đổi và đo lường theo baseline, dự án có thể giảm thời gian gián đoạn, hạn chế mất tài sản tìm kiếm và chỉ relaunch khi các điều kiện an toàn đã được xác minh.
