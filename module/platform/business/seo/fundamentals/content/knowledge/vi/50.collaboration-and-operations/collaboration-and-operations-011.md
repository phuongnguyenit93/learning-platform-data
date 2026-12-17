# Soạn runbook sự cố với người trực, bước khoanh vùng, khôi phục và hậu kiểm

Sự cố SEO có thể bắt đầu từ một thay đổi kỹ thuật nhỏ nhưng ảnh hưởng đến hàng nghìn URL: robots.txt chặn nhầm crawler, template phát hành thẻ noindex, canonical trỏ sang domain cũ, redirect tạo vòng lặp, CDN trả lỗi 5xx hoặc dữ liệu Analytics ngừng ghi nhận. Cũng có những đợt sụt giảm traffic không xuất phát từ lỗi website mà do nhu cầu tìm kiếm, mùa vụ, thay đổi kết quả tìm kiếm hoặc sai lệch đo lường. Nếu đội ngũ không có quy trình phản ứng thống nhất, mọi người dễ sửa theo phỏng đoán, làm mất bằng chứng và khiến sự cố lan rộng.

Runbook sự cố là tài liệu vận hành hướng dẫn người trực nhận biết, xác minh, phân cấp, khoanh vùng, khôi phục và hậu kiểm một sự cố theo trình tự có thể lặp lại. Runbook tốt giúp người trực biết ai có quyền quyết định, cần kiểm tra dữ liệu nào, thao tác nào an toàn, khi nào phải gọi chuyên gia và điều kiện nào cho phép đóng sự cố.

Bài học này hướng dẫn cách soạn runbook cho hoạt động SEO, với trọng tâm là người trực, bước khoanh vùng, khôi phục và hậu kiểm. Phạm vi bao gồm sự cố crawl/index, lỗi kỹ thuật, biến động traffic/ranking, đo lường, nội dung và liên kết. Runbook cần gắn với hệ thống giám sát thực tế của tổ chức, có người sở hữu, có lịch cập nhật và được diễn tập định kỳ.

## 1. Runbook giải quyết vấn đề gì?

Khi có cảnh báo, người trực thường cần trả lời nhanh bốn câu hỏi:

1. Điều gì đang xảy ra và người dùng hoặc công cụ tìm kiếm bị ảnh hưởng ra sao?
2. Phạm vi ảnh hưởng là bao nhiêu URL, thị trường, template và chức năng?
3. Hành động nào có thể giảm tác động mà không làm tình hình xấu hơn?
4. Bằng chứng nào xác nhận dịch vụ đã phục hồi và vấn đề không tái diễn?

Một tài liệu chỉ liệt kê danh sách lỗi SEO không đủ để vận hành. Runbook cần chỉ rõ trình tự thực hiện, người phụ trách, công cụ hoặc nguồn dữ liệu, kết quả mong đợi, điều kiện dừng và cách chuyển cấp.

### Phân biệt runbook, playbook và quy trình dự án

- **Runbook:** hướng dẫn thao tác cụ thể cho một loại sự cố hoặc một hệ thống, thường có bước kiểm tra và khôi phục.
- **Incident playbook:** khung phối hợp tổng thể khi có sự cố, gồm phân vai, giao tiếp, severity và quyết định.
- **Quy trình thay đổi:** kiểm soát phát hành, phê duyệt, kiểm thử và rollback cho thay đổi đã lên kế hoạch.
- **Postmortem:** tài liệu nhìn lại sự cố sau khi ổn định, giải thích nguyên nhân và hành động phòng ngừa.

Một tổ chức có thể kết hợp các phần trong cùng tài liệu, nhưng cần giúp người trực tìm đúng hướng dẫn trong thời gian ngắn.

### Khi nào cần kích hoạt runbook SEO?

Ví dụ về tín hiệu cần đánh giá:

- Một lượng lớn URL quan trọng đột ngột trả 5xx, 4xx hoặc redirect sai.
- robots.txt, meta robots hoặc X-Robots-Tag chặn nhầm trang cần index.
- Canonical hàng loạt chuyển sang URL không mong muốn.
- Sitemap biến mất, rỗng hoặc chứa URL sai trên diện rộng.
- Organic clicks, impressions hoặc sessions giảm mạnh so với baseline.
- Một thị trường hoặc loại trang mất index bất thường.
- Tracking ngừng ghi nhận organic sessions hoặc conversions.
- Website bị hack, chèn nội dung spam hoặc có cảnh báo bảo mật.
- Một bản phát hành làm hỏng template, navigation, hreflang hoặc structured data.
- Liên kết nội bộ hoặc backlink quan trọng bị ảnh hưởng bởi migration.

Không phải mọi biến động đều là incident. Runbook cũng phải có bước xác minh để tránh kích hoạt phản ứng khẩn cấp chỉ vì dữ liệu có độ trễ hoặc biến động tự nhiên.

## 2. Thiết kế cấu trúc runbook

Runbook cần đủ ngắn để dùng khi đang có áp lực, nhưng đủ cụ thể để người trực không phải tự đoán. Phần đầu nên chứa thông tin truy cập và hành động khẩn cấp; phần sau chứa chi tiết theo từng nhóm sự cố.

### Các thành phần bắt buộc

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục đích và phạm vi | Hệ thống, website, thị trường và loại sự cố áp dụng |
| Trigger | Alert, ngưỡng hoặc tín hiệu khiến người trực bắt đầu kiểm tra |
| Severity | Tiêu chí phân cấp mức độ ảnh hưởng |
| Người trực | Primary, backup và cách liên hệ |
| Incident roles | Người chỉ huy, kỹ thuật, SEO, dữ liệu, truyền thông |
| Quyền truy cập | Dashboard, Search Console, Analytics, logs, CMS và hosting |
| Triage | Các bước xác minh và khoanh vùng |
| Containment | Hành động hạn chế tác động tức thời |
| Recovery | Cách khôi phục và điều kiện hoàn tất |
| Validation | Kiểm tra độc lập sau sửa |
| Escalation | Khi nào gọi đội khác hoặc quản lý |
| Communication | Kênh, nhịp cập nhật và người phê duyệt thông tin |
| Rollback | Điều kiện và cách quay lại phiên bản an toàn |
| Post-incident | Timeline, nguyên nhân, tác động và action items |
| Metadata | Owner, phiên bản, ngày rà soát và lịch diễn tập |

### Đặt thông tin quan trọng ở đầu tài liệu

Người trực nên nhìn thấy ngay:
- Tên runbook và loại sự cố.
- Phạm vi website/domain/property.
- Link dashboard và hệ thống liên quan.
- Người trực hiện tại và backup.
- Kênh incident đang sử dụng.
- Những thao tác cần tránh khi chưa xác định nguyên nhân.
- Điểm liên hệ để escalation.

Không đặt số điện thoại cá nhân, mật khẩu, API key hoặc secret trực tiếp trong runbook. Chỉ tham chiếu đến hệ thống quản lý quyền truy cập an toàn.

### Runbook phải có phiên bản và người sở hữu

Ghi rõ:
- Runbook ID.
- Owner.
- Technical owner.
- SEO owner.
- Phiên bản.
- Ngày cập nhật gần nhất.
- Ngày rà soát tiếp theo.
- Các hệ thống hoặc dashboard phụ thuộc.
- Lịch sử thay đổi.

Một runbook không có owner thường nhanh chóng lỗi thời khi dashboard, quy trình trực hoặc kiến trúc website thay đổi.

## 3. Xác định vai trò người trực và quyền quyết định

Sự cố cần một người điều phối rõ ràng. Nếu nhiều người cùng ra chỉ thị mà không có người chốt, đội ngũ có thể triển khai các thay đổi xung đột.

### Các vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Primary on-call | Nhận alert, xác minh ban đầu, mở incident và điều phối bước đầu |
| Backup on-call | Tiếp quản khi primary không phản hồi hoặc cần hỗ trợ |
| Incident commander (IC) | Xác định ưu tiên, phân công, quản lý timeline và quyết định escalation |
| SEO lead | Đánh giá tác động crawl/index/ranking, ưu tiên URL và xác nhận tín hiệu SEO |
| Technical lead | Điều tra server, CDN, DNS, CMS, deploy, redirect và khôi phục |
| Data/Analytics owner | Xác minh tracking, pipeline, định nghĩa metric và baseline |
| Content/Product owner | Kiểm tra dữ liệu, template, nội dung và tác động nghiệp vụ |
| Communications owner | Chuẩn bị cập nhật cho các nhóm liên quan theo phê duyệt |
| Scribe | Ghi timeline, bằng chứng, quyết định và action items |

Trong sự cố nhỏ, một người có thể đảm nhận nhiều vai trò. Với incident nghiêm trọng, nên tách IC khỏi người trực tiếp sửa hệ thống để có người giữ bức tranh tổng thể.

### Primary và backup on-call

Runbook cần nêu:
- Lịch trực và múi giờ.
- Kênh nhận cảnh báo.
- Thời gian phản hồi mục tiêu theo severity.
- Quy tắc xác nhận đã nhận alert.
- Thứ tự gọi backup và escalation.
- Cách bàn giao khi ca trực kết thúc.
- Cách xử lý khi người trực không có quyền truy cập.

Không ghi một tên người cố định trong tài liệu lâu dài nếu lịch trực thay đổi. Dùng liên kết đến lịch trực hiện hành và ghi ngày kiểm tra liên kết.

### Ma trận trách nhiệm

Có thể dùng mô hình RACI để xác định ai thực hiện, ai chịu trách nhiệm cuối, ai cần tham vấn và ai cần được thông báo.

| Công việc | On-call | IC | SEO | Kỹ thuật | Data |
|---|---|---|---|---|---|
| Xác minh alert | R | A | C | C | C |
| Phân cấp severity | C | A/R | C | C | C |
| Khoanh vùng SEO | C | A | R | C | C |
| Khoanh vùng hạ tầng | C | A | C | R | C |
| Sửa tracking | C | A | C | C | R |
| Phê duyệt rollback | C | A | C | R | C |
| Xác nhận phục hồi SEO | C | A | R | C | C |
| Postmortem | R | A | C | C | C |

R = Responsible, A = Accountable, C = Consulted. Ma trận thực tế cần được điều chỉnh theo cơ cấu tổ chức; không để nhiều người cùng A cho một quyết định.

## 4. Xây dựng phân cấp severity

Severity thể hiện mức độ ảnh hưởng và tốc độ cần phản ứng. Không nên chỉ dựa trên phần trăm traffic giảm; một lỗi noindex trên toàn bộ trang quan trọng có thể cần xử lý ngay cả khi dữ liệu traffic chưa kịp phản ánh.

### Ví dụ bốn cấp

| Cấp | Mô tả | Ví dụ | Phản ứng |
|---|---|---|---|
| SEV-1 Critical | Website hoặc chức năng cốt lõi không thể phục vụ; tác động lớn, đang lan rộng | Domain không truy cập, 5xx diện rộng, robots chặn toàn site, sự cố bảo mật nghiêm trọng | Kích hoạt incident ngay, IC và kỹ thuật/SEO cùng tham gia |
| SEV-2 High | Nhóm URL hoặc thị trường quan trọng bị ảnh hưởng đáng kể | Template sản phẩm P1 noindex, redirect diện rộng sai, một thị trường lớn mất khả năng crawl | Điều phối khẩn, ưu tiên containment và khôi phục |
| SEV-3 Medium | Phạm vi giới hạn hoặc có workaround | Một sitemap con lỗi, một nhóm trang phụ bị canonical sai | Giao owner, xử lý theo SLA nội bộ và giám sát |
| SEV-4 Low | Tác động nhỏ, chưa có ảnh hưởng đáng kể | Metadata sai ở vài URL, cảnh báo đơn lẻ chưa tái hiện | Tạo ticket và xử lý trong backlog |

Đây là khung tham khảo. Tổ chức cần định nghĩa ngưỡng dựa trên quy mô, doanh thu, tính chất website và khả năng trực.

### Tiêu chí phân cấp

Xem xét đồng thời:
- Số lượng URL bị ảnh hưởng.
- Tỷ trọng traffic/conversion liên quan.
- Mức độ quan trọng của URL hoặc template.
- Thị trường và ngôn ngữ bị ảnh hưởng.
- Tác động đến người dùng và chức năng kinh doanh.
- Mức độ kéo dài và tốc độ lan rộng.
- Khả năng khôi phục hoặc workaround.
- Rủi ro bảo mật, quyền riêng tư hoặc dữ liệu.

Một URL homepage hoặc trang checkout bị lỗi có thể nghiêm trọng hơn hàng trăm URL ít giá trị. Ngược lại, lỗi lặp trên một template có thể nhanh chóng mở rộng phạm vi.

### Quy tắc nâng/hạ severity

- Nâng cấp ngay khi phát hiện phạm vi lớn hơn, ảnh hưởng đến chức năng cốt lõi hoặc có rủi ro đang lan rộng.
- Hạ cấp chỉ khi đã có bằng chứng phạm vi được giới hạn và IC đồng ý.
- Không hạ cấp chỉ vì một chỉ số tạm thời hồi phục.
- Ghi lại lý do và thời điểm thay đổi severity.

## 5. Xác định trigger và nguồn giám sát

Runbook cần gắn với những tín hiệu có thể kiểm tra. Mỗi alert nên có nguồn, ngưỡng, owner và hành động tiếp theo.

### Nhóm nguồn dữ liệu

| Nguồn | Dùng để phát hiện |
|---|---|
| Uptime / synthetic monitoring | Website không truy cập, lỗi HTTP, DNS hoặc TLS |
| Server/CDN logs | 4xx/5xx, latency, bot requests và redirect |
| Crawl monitoring | URL lỗi, canonical, robots, sitemap và internal links |
| Google Search Console | Clicks, impressions, indexing, crawl stats và manual actions |
| Analytics | Organic sessions, landing pages, events và conversions |
| Rank tracking | Biến động vị trí theo query, thị trường và thiết bị |
| CMS / deployment logs | Thay đổi nội dung, template, cấu hình và release |
| Security monitoring | Malware, spam injection, unauthorized changes |
| Business systems | Đơn hàng, lead, form và checkout |

Không nguồn nào bao phủ mọi loại sự cố. Ví dụ, Search Console có độ trễ và không phải hệ thống cảnh báo thời gian thực cho mọi URL. Server logs giúp thấy request nhưng không trực tiếp cho biết một trang có được index.

### Baseline và cửa sổ so sánh

Cần xác định:
- Baseline theo ngày/tuần và cùng kỳ nếu có mùa vụ.
- Múi giờ và ngày chốt dữ liệu.
- Bộ lọc quốc gia, thiết bị, loại tìm kiếm và hostname.
- Nhóm URL theo template và mức ưu tiên.
- Ngưỡng alert theo từng nhóm.
- Độ trễ và giới hạn của nguồn.

Không dùng một ngưỡng traffic chung cho mọi website. Với một site có lưu lượng lớn, biến động vài phần trăm có thể đáng chú ý; với site nhỏ, một vài click có thể làm tỷ lệ thay đổi mạnh nhưng chưa đủ bằng chứng.

### Tránh cảnh báo giả

Trước khi mở incident:
- Xác minh alert từ ít nhất một nguồn độc lập nếu có thể.
- Kiểm tra xem dữ liệu đã đủ thời gian cập nhật chưa.
- So sánh nhiều ngày hoặc nhiều phân đoạn.
- Xác nhận tracking và filter không vừa thay đổi.
- Kiểm tra trạng thái dịch vụ của nhà cung cấp liên quan nếu có thông tin đáng tin cậy.

Nếu alert không tái hiện và không có bằng chứng ảnh hưởng, ghi nhận là false positive hoặc monitoring issue thay vì mở một incident lớn.

## 6. Quy trình phản ứng chung từ phát hiện đến đóng incident

Một luồng phản ứng thống nhất giúp mọi người biết trạng thái hiện tại và bước kế tiếp.

~~~text
Alert / report received
        |
        v
Acknowledge and verify
        |
        v
Open incident and assign IC
        |
        v
Classify severity and scope
        |
        v
Preserve evidence / freeze risky changes
        |
        v
Contain impact
        |
        v
Diagnose root cause
        |
        v
Recover or rollback
        |
        v
Validate technical + SEO + business signals
        |
        v
Monitor for recurrence
        |
        v
Close incident and run postmortem
~~~

### Bước 1: Acknowledge

Người trực xác nhận đã nhận cảnh báo, ghi thời gian và mở incident record. Nếu không thể xác minh ngay, vẫn cần ghi nhận và chuyển backup theo quy tắc trực.

### Bước 2: Xác minh

- Tái hiện lỗi bằng URL hoặc truy vấn mẫu.
- Kiểm tra nguồn alert.
- Xác định lỗi mới bắt đầu khi nào.
- Tìm thay đổi gần thời điểm đó.
- Xác nhận người dùng hoặc bot có bị ảnh hưởng.
- Phân biệt lỗi website với lỗi tracking/reporting.

### Bước 3: Mở incident và phân công

Ghi incident ID, IC, severity, phạm vi sơ bộ và kênh trao đổi. Phân công người phụ trách kỹ thuật, SEO và dữ liệu theo loại sự cố.

### Bước 4: Khoanh vùng và giữ bằng chứng

Trước khi sửa:
- Lưu URL mẫu và response headers.
- Chụp trạng thái robots, canonical, sitemap và HTML.
- Ghi version deploy, config và thời gian.
- Lưu log hoặc query cần thiết theo chính sách.
- Ghi dashboard, filter và thời điểm lấy dữ liệu.

Không chỉnh sửa ngay nhiều cấu hình cùng lúc vì sẽ khó xác định thay đổi nào đã giải quyết vấn đề.

### Bước 5: Containment

Chọn hành động nhỏ nhất có thể giới hạn tác động:
- Tạm dừng rollout đang gây lỗi.
- Tắt một feature flag hoặc rule mới nếu đã xác định liên quan.
- Khôi phục cấu hình an toàn đã biết.
- Chặn nội dung spam hoặc lỗ hổng theo quy trình bảo mật.
- Giảm tải hoặc chuyển traffic theo hướng dẫn của kỹ thuật.

Containment không nhất thiết khôi phục toàn bộ hệ thống. Mục tiêu là ngăn tác động tiếp tục lan rộng trong lúc điều tra.

### Bước 6: Khôi phục và xác minh

Triển khai bản sửa có kiểm soát, kiểm tra URL đại diện và toàn bộ phạm vi liên quan bằng automation nếu có. Chỉ tuyên bố phục hồi khi điều kiện kỹ thuật, SEO và nghiệp vụ đều đạt.

### Bước 7: Theo dõi và đóng

Theo dõi đủ lâu để xác nhận lỗi không tái diễn. Ghi các việc còn lại, owner và deadline. IC đóng incident khi có bằng chứng và thông báo trạng thái cho các nhóm liên quan.

## 7. Khoanh vùng sự cố crawl và HTTP

Khi bot hoặc người dùng không truy cập được URL, cần xác định lỗi nằm ở DNS, TLS, CDN, server, ứng dụng, routing hay chính sách crawl.

### Kiểm tra theo lớp

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| DNS | Domain có phân giải đúng không? | DNS lookup, resolver, change history |
| TLS | Chứng chỉ có hợp lệ và đúng host không? | Certificate chain, expiry, SNI |
| CDN/WAF | Request có bị chặn hoặc cache lỗi không? | CDN logs, WAF events, cache status |
| Load balancer | Request có đến backend không? | Routing và health checks |
| Web server | HTTP status và response time ra sao? | Access/error logs |
| Application/CMS | Template hoặc API có lỗi không? | Application logs, release |
| Robots | Bot có được phép crawl không? | robots.txt và response |
| Rendering | Nội dung chính có xuất hiện không? | HTML, rendered DOM, browser/crawler |

### Đọc mã HTTP đúng ngữ cảnh

- 200: request thành công, nhưng chưa chứng minh nội dung hoặc indexability đúng.
- 301/308: redirect vĩnh viễn; kiểm tra đích và chain.
- 302/307: redirect tạm thời; xác nhận có đúng mục đích không.
- 404/410: URL không tồn tại hoặc đã bị gỡ; kiểm tra có chủ đích hay do lỗi.
- 403: có thể do quyền truy cập, WAF hoặc bot protection.
- 429: giới hạn request; kiểm tra rate limit và tải.
- 5xx: lỗi server hoặc upstream; cần xem logs và phạm vi.

Không coi mọi 4xx là lỗi SEO. Một số URL riêng tư hoặc đã xóa cần trả mã phù hợp. Cần so sánh với trạng thái mong đợi của URL.

### Quy trình khoanh vùng nhanh

1. Chọn URL P1 và một số URL cùng template.
2. Kiểm tra từ nhiều mạng hoặc công cụ phù hợp.
3. Lấy status, response headers và final URL.
4. Kiểm tra DNS/TLS/CDN nếu lỗi không nhất quán.
5. So sánh server logs giữa bot và người dùng.
6. Kiểm tra release/config gần nhất.
7. Xác định lỗi theo host, path, template, locale hoặc toàn site.
8. Lưu bằng chứng trước khi thay đổi.

Nếu homepage hoạt động nhưng toàn bộ URL sản phẩm lỗi, hãy khoanh vùng theo route/template sản phẩm trước khi thay cấu hình toàn domain.

## 8. Khoanh vùng sự cố robots, noindex và canonical

Đây là nhóm lỗi có thể làm URL quan trọng mất khả năng crawl hoặc gửi tín hiệu index sai.

### Robots.txt chặn nhầm

Kiểm tra:
- File robots.txt đúng host và protocol.
- Rule mới được thêm gần thời điểm incident.
- User-agent áp dụng cho crawler nào.
- Path bị chặn có phải nội dung cần crawl không.
- CDN hoặc cache có đang phục vụ file cũ không.

Nếu xác nhận rule chặn nhầm, sửa rule ở nguồn cấu hình, publish và kiểm tra lại file được phục vụ. Không chỉ kiểm tra bản trong repository hoặc CMS.

### Noindex ngoài ý muốn

Kiểm tra:
- Meta robots trong HTML.
- X-Robots-Tag trong response header.
- Template và điều kiện theo page type.
- Môi trường staging có bị đưa nhầm cấu hình sang production không.
- Cache có giữ HTML cũ không.

Noindex có thể được thêm có chủ đích cho trang nội bộ hoặc URL lọc. Chỉ gỡ khi xác nhận trang cần index.

### Canonical sai

Kiểm tra:
- Canonical trong HTML nguồn và DOM render.
- Canonical có trỏ đến URL 200, có thể crawl và phù hợp nội dung không.
- Host, protocol, trailing slash và locale.
- Canonical có bị template override hoặc dữ liệu CMS sai không.
- Sitemap và internal links có cùng chỉ về URL chuẩn không.

Không sửa canonical hàng loạt bằng cách thay domain theo chuỗi nếu chưa xác minh cấu trúc URL mới. URL đích phải tương ứng về nội dung và intent.

### Kiểm tra xác nhận sau sửa

- Crawl lại URL mẫu và toàn bộ cohort bị ảnh hưởng.
- Xác nhận robots/noindex/canonical đúng với policy.
- Kiểm tra sitemap và internal links.
- Dùng URL Inspection cho URL quan trọng khi cần.
- Theo dõi trạng thái crawl/index sau đó; việc sửa tín hiệu không có nghĩa Google cập nhật ngay.

## 9. Khoanh vùng sự cố sitemap và internal links

Sitemap sai có thể làm giảm khả năng khám phá URL mới; internal links lỗi có thể khiến trang khó được tìm thấy hoặc người dùng đi vào URL không còn phù hợp.

### Sự cố sitemap thường gặp

- Sitemap trả 404/5xx hoặc XML không parse được.
- Sitemap index trỏ đến file con không tồn tại.
- URL sai host/protocol.
- URL redirect, noindex hoặc canonical sang trang khác vẫn được liệt kê.
- Sitemap rỗng sau deploy hoặc job thất bại.
- lastmod thay đổi liên tục dù nội dung không đổi.
- Một locale hoặc loại trang bị bỏ khỏi sitemap.

### Bước khoanh vùng

1. Tải sitemap trực tiếp từ production.
2. Kiểm tra HTTP status, content type và XML parsing.
3. Đếm URL theo sitemap và so sánh baseline.
4. Kiểm tra URL mẫu có trả 200 và canonical phù hợp.
5. Kiểm tra job generation, queue và log publish.
6. Xác định thời điểm thay đổi và batch URL liên quan.
7. Khôi phục bản sitemap trước nếu generator đang lỗi, đồng thời sửa nguyên nhân.

### Internal links

Crawl các trang quan trọng để kiểm tra:
- Link trỏ đến URL 404 hoặc redirect.
- Link đến URL canonical khác.
- Breadcrumb sai.
- Navigation thiếu mục quan trọng.
- Link chứa host cũ sau migration.
- Anchor hoặc module liên quan bị mất.
- Trang mồ côi không còn internal inlinks.

Cập nhật link ở nguồn CMS/template để trỏ thẳng đến URL chuẩn. Redirect vẫn cần được duy trì cho người dùng và bot truy cập URL cũ.

## 10. Khoanh vùng sụt giảm clicks, impressions, ranking và sessions

Traffic giảm không tự động có nghĩa là SEO bị lỗi kỹ thuật. Cần tách chỉ số tìm kiếm, hành vi sau click và dữ liệu đo lường.

### Phân biệt các tín hiệu

| Quan sát | Hướng điều tra đầu tiên |
|---|---|
| Impressions và clicks cùng giảm | Nhu cầu, SERP, indexability, ranking hoặc thị trường |
| Impressions ổn định nhưng clicks giảm | CTR, title/snippet, SERP features hoặc vị trí |
| Clicks ổn định nhưng organic sessions giảm | Analytics, consent, redirect, landing page hoặc attribution |
| Sessions ổn định nhưng conversions giảm | Form, checkout, UX, tracking event hoặc chất lượng traffic |
| Một nhóm URL giảm mạnh | Template, canonical, nội dung, internal links hoặc thay đổi page type |
| Một quốc gia giảm | Hreflang, locale routing, nhu cầu và SERP địa phương |
| Rank tracker giảm nhưng GSC ổn định | Bộ từ khóa, thiết bị, vị trí địa lý hoặc phương pháp đo |

### Trình tự kiểm tra

1. Xác nhận thời gian và mức giảm so với baseline phù hợp.
2. Kiểm tra dữ liệu có đủ cập nhật và filter có thay đổi không.
3. Phân đoạn theo page, query, country, device, search type và branded/non-branded.
4. So sánh các loại trang và nhóm URL P1/P2/P3.
5. Kiểm tra trạng thái HTTP, robots, canonical, sitemap và indexability.
6. Đối chiếu deployment, content change, migration và chiến dịch marketing.
7. Kiểm tra nhu cầu, mùa vụ, SERP và biến động bên ngoài.
8. Đưa ra giả thuyết có thể kiểm chứng và chọn phép kiểm tra phân biệt chúng.

Không kết luận “Google update” hoặc “mất backlink” chỉ dựa trên một biểu đồ traffic. Cần bằng chứng về thời điểm, cohort URL và tín hiệu tương ứng.

### Lưu ý độ trễ dữ liệu

Search Console có độ trễ báo cáo; Analytics có thể bị ảnh hưởng bởi consent, tag, attribution và cấu hình event. Khi số liệu mới chưa hoàn tất, ghi rõ dữ liệu tạm thời. Không so sánh một ngày chưa đủ dữ liệu với ngày hoàn chỉnh.

## 11. Khoanh vùng sự cố tracking và báo cáo

Một incident đo lường có thể khiến đội SEO tưởng rằng traffic biến mất trong khi website vẫn nhận truy cập bình thường.

### Kiểm tra Analytics

- Tag có được tải trên các template chính không.
- Consent mode hoặc banner có thay đổi không.
- Event/session có được gửi và nhận không.
- Hostname hoặc cross-domain settings có đổi không.
- Referral exclusion và channel grouping có bị sửa không.
- Landing page path có được chuẩn hóa đúng không.
- Filter hoặc timezone có thay đổi không.

### Đối chiếu nguồn độc lập

So sánh:
- Server logs hoặc CDN request.
- Search Console clicks.
- Analytics sessions.
- Backend conversions hoặc đơn hàng.
- Event debug hoặc network request nếu được phép.

Các nguồn có định nghĩa và thời điểm khác nhau nên không kỳ vọng số tuyệt đối bằng nhau. Mục tiêu là xác định liệu có sự đứt gãy đo lường hay thay đổi hành vi thực tế.

### Khôi phục tracking

Sửa tag hoặc cấu hình trong môi trường được kiểm soát, kiểm tra trên các template và thiết bị chính, xác nhận event đi vào đúng property và ghi lại thời điểm phục hồi. Dữ liệu bị mất trong quá khứ có thể không khôi phục được; cần ghi rõ khoảng trống và tránh tự bù số liệu không có căn cứ.

## 12. Khoanh vùng sự cố nội dung, structured data và liên kết

Một thay đổi nội dung hoặc template có thể ảnh hưởng đến mức độ phù hợp với truy vấn, tính chính xác và trải nghiệm.

### Nội dung và template

Kiểm tra:
- Title, H1 và nội dung chính có bị thay hoặc rỗng không.
- Nội dung quan trọng có render trên thiết bị và crawler không.
- Template có lặp placeholder hoặc dữ liệu của thực thể khác không.
- Internal links, breadcrumb và taxonomy có thay đổi không.
- Nội dung có bị xóa, hợp nhất hoặc chuyển locale ngoài kế hoạch không.
- Các trường sản phẩm/dịch vụ có khớp dữ liệu chuẩn không.

Nếu nội dung bị thay ngoài ý muốn, xác định bản sửa cuối cùng và nguồn dữ liệu trước khi khôi phục. Không rollback toàn bộ nội dung nếu chỉ một trường bị sai.

### Structured data

Kiểm tra:
- JSON-LD có parse được không.
- Schema type có phù hợp nội dung hiển thị không.
- Giá, availability, review, author và ngày có chính xác không.
- URL trong markup có dùng host chuẩn không.
- Có lỗi hàng loạt theo template không.

Structured data lỗi không nhất thiết là nguyên nhân trực tiếp làm organic traffic giảm. Phân biệt lỗi markup với sự cố index/ranking và ưu tiên xử lý theo tác động thực tế.

### Backlink và tín hiệu bên ngoài

Nếu nghi ngờ mất backlink:
- Xác định URL đích có trả lỗi hoặc redirect sai không.
- Kiểm tra backlink quan trọng trong dữ liệu công cụ hiện có.
- Phân biệt link mất thật với dữ liệu cập nhật chậm của công cụ.
- Xem xét thay đổi domain, nội dung, canonical hoặc trang nguồn.
- Không mua link hoặc triển khai chiến dịch phản ứng vội vàng khi chưa có chẩn đoán.

## 13. Quy trình containment, recovery và rollback

Containment, recovery và rollback là các quyết định khác nhau. Người trực cần biết khi nào nên dừng thay đổi, khi nào sửa tại chỗ và khi nào quay lại phiên bản an toàn.

### Containment

Mục tiêu là ngăn lỗi tiếp tục lan rộng:
- Tạm dừng deploy hoặc rollout.
- Dừng job tạo sitemap hoặc nội dung nếu đầu ra đang sai.
- Tắt feature flag gây lỗi.
- Khóa quyền chỉnh sửa bị xâm phạm theo quy trình bảo mật.
- Tạm dừng campaign trỏ đến landing page lỗi.
- Giới hạn phạm vi URL bị ảnh hưởng nếu có thể.

Ghi lại thao tác, người thực hiện và thời gian. Không xóa log hoặc dữ liệu dùng để điều tra.

### Recovery

Khôi phục dịch vụ bằng một bản sửa có kiểm soát:
1. Xác nhận root cause đủ rõ hoặc có giả thuyết đã được kiểm chứng.
2. Xác định thay đổi nhỏ nhất cần thực hiện.
3. Kiểm tra trên staging hoặc một nhóm URL giới hạn nếu phù hợp.
4. Có người phê duyệt theo quy trình thay đổi.
5. Phát hành và kiểm tra ngay.
6. Mở rộng kiểm tra trên toàn cohort.
7. Theo dõi tín hiệu kỹ thuật và nghiệp vụ.

### Khi nào rollback?

Cân nhắc rollback khi:
- Bản deploy mới trực tiếp gây lỗi diện rộng.
- Không thể sửa tại chỗ trong thời gian cho phép.
- Phiên bản trước đã được xác nhận ổn định.
- Có thể rollback mà không làm mất dữ liệu hoặc tạo lỗi mới.
- IC và technical owner đồng ý.

Không rollback chỉ vì ranking biến động trong thời gian ngắn nếu chưa có bằng chứng deploy là nguyên nhân. Một rollback không phù hợp có thể làm URL, dữ liệu hoặc cấu hình trở nên thiếu nhất quán.

### Điều kiện không nên rollback tự động

- Database migration đã thay đổi schema và không tương thích ngược.
- Nội dung đã được cập nhật hợp lệ sau deploy.
- Redirect đã được công cụ tìm kiếm xử lý và việc đảo chiều có thể tạo chuỗi mới.
- DNS propagation khiến rollback không thể có hiệu lực ngay.
- Có sự cố bảo mật cần giữ bằng chứng hoặc thực hiện quy trình ứng cứu riêng.

Trong các trường hợp này, cần phương án khôi phục có kiểm soát với owner phù hợp.

## 14. Xác minh phục hồi trước khi đóng incident

Một thay đổi đã deploy thành công không đồng nghĩa sự cố đã được giải quyết. Cần xác nhận ở các lớp kỹ thuật, SEO, người dùng và kinh doanh.

### Ma trận xác minh

| Lớp | Điều kiện xác nhận |
|---|---|
| Availability | Website và endpoint quan trọng truy cập được |
| HTTP | URL mẫu trả status mong đợi |
| Routing | Redirect không loop/chain ngoài dự kiến |
| Crawl | Bot có thể truy cập trang cần crawl |
| Index signals | Robots, noindex và canonical đúng policy |
| Sitemap | XML hợp lệ và chứa URL chuẩn |
| Content | Nội dung chính và dữ liệu thực thể đúng |
| Rendering | Nội dung hiển thị trên các thiết bị/template chính |
| Analytics | Sessions và events được ghi nhận |
| Business | Form, lead, checkout hoặc conversion hoạt động |
| Security | Không còn dấu hiệu truy cập trái phép hoặc nội dung spam |
| Monitoring | Alert trở lại trạng thái bình thường và không tái diễn |

### Xác minh theo phạm vi ảnh hưởng

Nếu lỗi xảy ra trên một template, kiểm tra:
- URL P1 trong template.
- URL ngẫu nhiên trong cùng cohort.
- Trường hợp biên có dữ liệu thiếu hoặc biến thể.
- Các locale dùng chung template.
- URL mới tạo sau khi sửa.

Nếu sự cố toàn domain, kiểm tra nhiều host, path, loại trang và thị trường. Dùng crawler hoặc script kiểm tra toàn bộ khi có thể.

### Đóng incident

IC chỉ đóng khi:
- Containment/recovery đã hoàn tất.
- Các tiêu chí phục hồi đạt.
- Có bằng chứng lưu trong incident record.
- Owner của phần việc còn lại đã nhận.
- Các nhóm liên quan được cập nhật.
- Postmortem được lên lịch nếu cần.

Nếu traffic hoặc index chưa phục hồi do độ trễ xử lý của công cụ tìm kiếm, có thể đóng incident kỹ thuật sau khi lỗi nguồn đã được sửa và theo dõi SEO được chuyển thành action có owner. Phải ghi rõ trạng thái đó, không tuyên bố traffic đã hồi phục khi chưa có bằng chứng.

## 15. Thiết lập kênh giao tiếp và nhịp cập nhật

Trong incident, thông tin phải ngắn, chính xác và phân biệt điều đã xác nhận với giả thuyết. Tránh đưa ra kết luận sớm hoặc nhiều nhóm cùng phát thông báo mâu thuẫn.

### Kênh theo mục đích

- Kênh incident chính: điều phối và quyết định.
- Kênh kỹ thuật: log, deploy, cấu hình và thao tác khôi phục.
- Kênh SEO/data: phạm vi URL, query, index và baseline.
- Kênh quản lý: tác động, rủi ro, ETA và quyết định cần phê duyệt.
- Kênh hỗ trợ/khách hàng: thông tin đã được communications owner phê duyệt.

Không chia sẻ dữ liệu nhạy cảm, token, thông tin khách hàng hoặc log chứa dữ liệu cá nhân ở kênh không được phép.

### Mẫu cập nhật incident

~~~text
Incident ID:
Severity:
Thời điểm phát hiện:
Trạng thái: Investigating / Identified / Mitigating / Recovering / Monitoring
Phạm vi đã xác nhận:
Tác động đến người dùng/SEO/kinh doanh:
Điều đã biết:
Giả thuyết đang kiểm tra:
Hành động đang thực hiện:
Owner:
Rủi ro hoặc blocker:
Thời điểm cập nhật tiếp theo:
~~~

### Nhịp cập nhật

Có thể đặt nhịp cập nhật theo severity, ví dụ incident Critical cập nhật dày hơn incident Medium. Nhịp cụ thể phải phù hợp chính sách trực và khả năng có thông tin mới.

Nếu chưa có tiến triển, vẫn nên cập nhật rằng nhóm đang xác minh và nêu bước kế tiếp. Không tạo ETA chính xác khi chưa có cơ sở.

### Bàn giao ca trực

Bàn giao phải có:
- Incident ID và severity hiện tại.
- Tóm tắt triệu chứng và phạm vi.
- Timeline và các thay đổi đã thực hiện.
- Giả thuyết đã loại trừ và giả thuyết còn mở.
- Link log/dashboard và bằng chứng.
- Hành động tiếp theo, owner và deadline.
- Rủi ro, quyết định đang chờ và thời điểm cập nhật.

Người nhận cần xác nhận đã tiếp quản. Không bàn giao chỉ bằng một câu “đang xử lý”.

## 16. Ghi timeline và bằng chứng trong incident record

Timeline là cơ sở để điều tra nguyên nhân, đánh giá phản ứng và thực hiện postmortem. Ghi sự kiện theo thời gian thực, không đợi đến cuối rồi nhớ lại.

### Các mốc cần ghi

- Alert được phát.
- Người trực acknowledge.
- Incident được mở.
- Severity và IC được xác định.
- Phạm vi được mở rộng hoặc thu hẹp.
- Giả thuyết được đưa ra và kiểm tra.
- Thao tác containment.
- Thay đổi được phát hành.
- Kết quả validation.
- Sự cố được đánh dấu monitoring/closed.
- Các quyết định quan trọng và người phê duyệt.

### Mẫu incident log

| Thời gian | Sự kiện | Bằng chứng | Người thực hiện | Kết quả |
|---|---|---|---|---|
| 09:10 | Alert 5xx tăng | Dashboard/API logs | On-call | Acknowledge |
| 09:18 | Mở incident SEV-2 | Incident record | IC | Phân công kỹ thuật |
| 09:30 | Xác định template sản phẩm bị lỗi | URL sample/crawl | SEO + Dev | Khoanh vùng |
| 09:45 | Dừng rollout | Deployment log | Technical lead | Ngăn lan rộng |
| 10:20 | Phát hành hotfix | Release ID | Dev | Bắt đầu validation |

Các mốc trên chỉ là ví dụ. Ghi múi giờ và dùng cùng định dạng thời gian trong một incident.

### Lưu bằng chứng an toàn

- Gắn link đến dashboard hoặc log có phân quyền.
- Lưu URL mẫu và response cần thiết.
- Ghi query/filter dùng để tạo báo cáo.
- Ghi commit, release ID và config version.
- Không sao chép secret hoặc dữ liệu cá nhân vào incident record.
- Giữ bằng chứng theo chính sách lưu trữ của tổ chức.

## 17. Thực hiện postmortem không đổ lỗi

Postmortem nhằm hiểu vì sao hệ thống cho phép sự cố xảy ra và làm gì để giảm khả năng tái diễn. Không dùng tài liệu này để quy lỗi cá nhân cho người trực.

### Cấu trúc postmortem

1. Tóm tắt sự cố.
2. Thời gian bắt đầu và kết thúc.
3. Severity và phạm vi ảnh hưởng.
4. Tác động đến người dùng, SEO và kinh doanh.
5. Timeline.
6. Nguyên nhân trực tiếp và các yếu tố góp phần.
7. Cách phát hiện và phản ứng.
8. Điều đã làm tốt.
9. Điều làm chậm hoặc khiến tác động tăng.
10. Action items có owner và deadline.
11. Cách xác minh các hành động đã hoàn tất.

### Phân biệt root cause và yếu tố góp phần

Ví dụ:
- Root cause: một template production phát hành meta robots noindex do cấu hình mặc định bị áp dụng sai.
- Yếu tố góp phần: test không kiểm tra response HTML sau render; staging và production dùng cấu hình khác; alert chỉ theo dõi traffic nên phát hiện muộn.
- Hành động: sửa template, thêm kiểm tra indexability tự động, kiểm tra staging/prod parity và cảnh báo noindex theo cohort.

Không dừng ở câu “do con người thao tác sai”. Cần hỏi hệ thống, quy trình, quyền hạn hoặc kiểm thử nào đã cho phép lỗi lọt qua.

### Action items phải cụ thể

Một action tốt có:
- Mô tả thay đổi.
- Owner duy nhất.
- Deadline.
- Mức ưu tiên.
- Phụ thuộc.
- Cách kiểm tra hoàn thành.
- Link issue hoặc PR.

Ví dụ “cải thiện monitoring” quá chung. Có thể thay bằng “thêm alert khi tỷ lệ URL P1 trả 5xx vượt ngưỡng đã định trong hai cửa sổ liên tiếp, gửi đến primary on-call và backup”.

## 18. Ví dụ runbook: template production phát hành noindex ngoài ý muốn

### Tình huống

Sau một lần phát hành CMS, đội SEO nhận cảnh báo rằng số URL indexable của nhóm trang dịch vụ giảm mạnh. Một số URL P1 vẫn trả HTTP 200 nhưng HTML có meta robots noindex. Trang chủ và các nhóm trang khác chưa thấy ảnh hưởng.

### Xác minh và phân cấp

1. On-call xác nhận alert và mở incident.
2. Crawl một số URL dịch vụ P1.
3. Xác nhận HTTP 200 nhưng meta robots có noindex.
4. Kiểm tra template version và thời điểm deploy.
5. Đối chiếu URL cùng template trước và sau release.
6. IC phân cấp dựa trên số URL, traffic/conversion và mức độ lan rộng.
7. Technical lead và SEO lead cùng nhận nhiệm vụ.

### Containment

- Tạm dừng rollout template.
- Không xóa hoặc đổi nội dung các URL.
- Lưu HTML, response headers và release ID.
- Kiểm tra noindex xuất phát từ template, CMS field hay header ở CDN.
- Nếu đã xác định deploy là nguồn và phiên bản trước ổn định, chuẩn bị hotfix hoặc rollback theo phê duyệt.

### Recovery

- Sửa điều kiện render meta robots.
- Kiểm tra một URL mẫu trong staging.
- Phát hành hotfix theo quy trình.
- Crawl lại URL P1 và một mẫu ngẫu nhiên trong nhóm dịch vụ.
- Xác nhận meta robots không còn noindex ngoài ý muốn.
- Kiểm tra X-Robots-Tag và robots.txt.
- Xác nhận canonical và sitemap phù hợp.

### Monitoring và hậu kiểm

- Theo dõi crawl/index signals và URL Inspection cho các trang quan trọng.
- Ghi nhận ngày giờ sửa, release ID và phạm vi.
- Theo dõi traffic sau độ trễ báo cáo; không kỳ vọng index phục hồi ngay lập tức.
- Postmortem xác định vì sao cấu hình staging lọt sang production.
- Thêm automated test cho meta robots theo page type và cảnh báo nếu URL P1 chuyển sang noindex hàng loạt.

Ví dụ này minh họa quy trình. Severity và ngưỡng cụ thể phải theo chính sách tổ chức.

## 19. Mẫu runbook có thể sao chép cho một loại sự cố

Mỗi loại sự cố nên có một runbook chuyên biệt, nhưng dùng cùng khung để người trực dễ tìm thông tin.

~~~markdown
# Runbook: [Tên sự cố]

## Thông tin
- Runbook ID:
- Owner:
- Technical owner:
- SEO owner:
- Version:
- Last reviewed:
- Scope:
- Related dashboards:

## Trigger
- Alert / report:
- Threshold:
- Data source:
- Known delay / limitations:

## On-call
- Primary:
- Backup:
- Incident commander:
- Escalation path:
- Incident channel:

## Severity
- SEV-1:
- SEV-2:
- SEV-3:
- SEV-4:

## Triage
1. Xác minh alert:
2. URL / cohort mẫu:
3. Kiểm tra kỹ thuật:
4. Kiểm tra SEO:
5. Kiểm tra dữ liệu:
6. Xác định thay đổi gần nhất:

## Containment
- Hành động an toàn:
- Hành động cần phê duyệt:
- Điều kiện dừng:

## Recovery
1. Root cause / giả thuyết:
2. Fix:
3. Owner:
4. Release / change ID:

## Validation
- HTTP / availability:
- Crawl / robots / canonical:
- Sitemap / internal links:
- Content / rendering:
- Analytics / conversion:
- Monitoring window:

## Rollback
- Điều kiện:
- Phiên bản an toàn:
- Người phê duyệt:
- Rủi ro và phụ thuộc:

## Communication
- Audience:
- Update cadence:
- Message owner:

## Post-incident
- Incident record:
- Timeline:
- Root cause:
- Action items:
- Review date:
~~~

Không để các trường quan trọng ở trạng thái trống khi runbook được đưa vào vận hành. Nếu chưa biết giá trị, ghi owner và ngày cần hoàn thiện trước khi phê duyệt.

## 20. Kiểm thử và diễn tập runbook

Runbook chỉ đáng tin khi người trực có thể dùng nó. Đọc tài liệu một lần không đủ để biết link còn hoạt động, quyền truy cập còn hiệu lực hoặc bước khôi phục có thể thực hiện.

### Các hình thức diễn tập

- Tabletop exercise: mô phỏng tình huống và thảo luận quyết định.
- Alert drill: kiểm tra alert đến đúng primary và backup.
- Access drill: xác nhận người trực truy cập được dashboard, logs và hệ thống cần thiết.
- Recovery rehearsal: thực hiện khôi phục trên staging hoặc môi trường an toàn.
- Handover drill: diễn tập bàn giao giữa hai ca trực.
- Postmortem review: dùng sự cố cũ để kiểm tra action items.

Không cố ý tạo lỗi production chỉ để thử runbook. Dùng staging, môi trường thử nghiệm hoặc bài diễn tập được phê duyệt.

### Tiêu chí đánh giá diễn tập

- Người trực có nhận alert không?
- Có xác định đúng severity và IC không?
- Có tìm được dashboard và dữ liệu không?
- Các bước khoanh vùng có chỉ ra nguyên nhân hợp lý không?
- Có thao tác nào gây rủi ro hoặc thiếu phê duyệt không?
- Recovery có tiêu chí kiểm tra rõ không?
- Bàn giao có đầy đủ thông tin không?
- Runbook có chỗ nào sai, thiếu hoặc lỗi thời không?

Sau diễn tập, cập nhật tài liệu và ghi lại vấn đề. Không chỉ đánh dấu “đã diễn tập” mà không có kết quả.

## 21. Quản trị và duy trì runbook

Runbook là tài liệu sống. Mỗi thay đổi lớn về website, kiến trúc, hệ thống giám sát hoặc lịch trực có thể làm hướng dẫn cũ không còn đúng.

### Khi nào phải rà soát?

- Thay đổi domain, CDN, hosting hoặc CMS.
- Thay đổi quy trình deploy và rollback.
- Thay đổi Search Console property hoặc Analytics.
- Thêm thị trường, locale hoặc loại template.
- Thay đổi người trực và escalation.
- Sau incident SEV-1/SEV-2.
- Sau khi diễn tập phát hiện bước không thực hiện được.
- Khi dashboard, alert hoặc quyền truy cập thay đổi.

### Checklist quản trị

- Mỗi runbook có owner.
- Link dashboard và công cụ được kiểm tra.
- Quyền truy cập được xác nhận.
- Primary/backup và escalation path còn hiệu lực.
- Ngưỡng alert có baseline hỗ trợ.
- Severity có ví dụ cụ thể.
- Các thao tác có rủi ro có bước phê duyệt.
- Rollback đã được thử hoặc có bằng chứng khả thi.
- Postmortem action items được theo dõi.
- Lịch rà soát và diễn tập được ghi nhận.

### Chỉ số vận hành

Có thể theo dõi:
- Thời gian acknowledge.
- Thời gian xác định phạm vi.
- Thời gian containment.
- Thời gian khôi phục kỹ thuật.
- Thời gian xác nhận phục hồi SEO.
- Tỷ lệ alert giả.
- Tỷ lệ incident tái diễn.
- Tỷ lệ action items hoàn thành đúng hạn.
- Tỷ lệ runbook được rà soát đúng lịch.

Không tối ưu chỉ để giảm MTTR bằng mọi giá. Khôi phục quá nhanh nhưng không kiểm chứng có thể tạo sự cố lần hai. Chất lượng phản ứng cần cân bằng giữa tốc độ, độ chính xác và rủi ro.

## 22. Checklist nghiệm thu runbook SEO

| Hạng mục | Điều kiện xác nhận |
|---|---|
| Phạm vi | Website, domain, locale và loại sự cố rõ |
| Trigger | Có tín hiệu, nguồn và giới hạn dữ liệu |
| Severity | Có tiêu chí và ví dụ phân cấp |
| On-call | Primary, backup và lịch trực có thể tra cứu |
| Incident roles | IC, SEO, kỹ thuật, data và scribe có trách nhiệm |
| Access | Dashboard và quyền truy cập được kiểm tra |
| Triage | Có bước xác minh, khoanh vùng và giữ bằng chứng |
| Containment | Có hành động an toàn và điều kiện dừng |
| Recovery | Có owner, quy trình và tiêu chí hoàn tất |
| Rollback | Có điều kiện, người phê duyệt và rủi ro |
| Validation | Có kiểm tra kỹ thuật, SEO, dữ liệu và nghiệp vụ |
| Communication | Có kênh, mẫu cập nhật và nhịp thông tin |
| Handover | Có mẫu bàn giao ca trực |
| Incident log | Có timeline và nơi lưu bằng chứng |
| Postmortem | Có cấu trúc và action items có owner |
| Drill | Đã diễn tập hoặc có lịch diễn tập |
| Governance | Có owner, version và ngày rà soát |

## 23. Nguyên tắc vận hành sự cố SEO có kiểm soát

Runbook cần giúp người trực chuyển từ cảnh báo sang hành động có bằng chứng. Bắt đầu bằng xác minh, xác định phạm vi và severity; phân công IC cùng các owner phù hợp; lưu trạng thái trước khi thay đổi; sau đó containment, điều tra, khôi phục và kiểm tra độc lập.

Với SEO, cần xem đồng thời khả năng truy cập, crawl, index signals, nội dung, liên kết, dữ liệu tìm kiếm, Analytics và chuyển đổi. Không quy mọi biến động traffic cho một nguyên nhân duy nhất. Phân biệt lỗi website với độ trễ báo cáo, thay đổi nhu cầu hoặc biến động SERP; ghi rõ điều đã xác nhận và giả thuyết còn mở.

Sau khi khôi phục, tiếp tục theo dõi, bàn giao rõ ràng và thực hiện postmortem không đổ lỗi. Mỗi hành động cải tiến cần owner, deadline và cách xác minh. Runbook phải được rà soát và diễn tập khi hệ thống thay đổi. Khi người trực có thể tìm đúng người, đúng dữ liệu và đúng bước trong thời gian ngắn, tổ chức sẽ giảm thời gian gián đoạn và hạn chế rủi ro từ những sự cố SEO có phạm vi lớn.
