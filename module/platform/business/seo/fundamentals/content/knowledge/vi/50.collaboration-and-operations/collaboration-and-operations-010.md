# Duy trì nhật ký thay đổi và tri thức vận hành SEO

SEO là hoạt động liên tục, có nhiều nhóm cùng tham gia và nhiều thay đổi có thể ảnh hưởng đồng thời tới khả năng thu thập dữ liệu, lập chỉ mục, nội dung, trải nghiệm, chuyển đổi và doanh thu. Một chỉnh sửa robots.txt, canonical, redirect, template title, internal links hoặc dữ liệu sản phẩm có thể tác động tới hàng trăm hay hàng nghìn URL. Nếu không ghi lại ai thay đổi, thay đổi ở đâu, vì sao thực hiện và đã xác minh kết quả thế nào, đội ngũ sẽ khó phân biệt tác động của thay đổi với mùa vụ, cập nhật thuật toán, sự cố hạ tầng hoặc hoạt động marketing khác.

Nhật ký thay đổi (change log) lưu lại những thay đổi đã được thực hiện đối với website, nội dung, cấu hình và quy trình SEO. Tri thức vận hành (operational knowledge) lưu các quy tắc, quyết định, hướng dẫn, kinh nghiệm và cách xử lý để người khác có thể tiếp tục công việc một cách nhất quán. Hai phần này bổ trợ nhau: change log ghi lại sự kiện cụ thể; kho tri thức giải thích hệ thống hoạt động ra sao và cách vận hành nó.

Một hệ thống vận hành tốt cần phân biệt change log, decision log, incident log, runbook và knowledge base; dùng mã định danh để liên kết các bản ghi; lưu baseline và bằng chứng trước/sau; xác định owner, người phê duyệt, mức rủi ro, phạm vi ảnh hưởng và phương án rollback; đồng thời rà soát tài liệu theo lịch để tránh hướng dẫn lỗi thời.

Bài học này hướng dẫn thiết kế nhật ký thay đổi SEO, xây dựng kho tri thức vận hành, chuẩn hóa biểu mẫu và quy trình ghi nhận, phối hợp giữa SEO, content, engineering, analytics và business, lưu bằng chứng, xử lý sự cố, bảo vệ dữ liệu, bàn giao và đo hiệu quả vận hành.

Sau bài học, bạn có thể:

- Giải thích vai trò của change log và operational knowledge trong SEO.
- Phân biệt change log, decision log, incident log, runbook và knowledge base.
- Xác định những loại thay đổi SEO cần được ghi nhận.
- Thiết kế schema cho bản ghi thay đổi với ID, owner, phạm vi, thời gian, bằng chứng và trạng thái.
- Ghi baseline, giả thuyết, kết quả mong đợi và guardrails.
- Tổ chức quy trình đề xuất, đánh giá rủi ro, phê duyệt, triển khai, xác minh và đóng thay đổi.
- Liên kết thay đổi với incident, quyết định và runbook liên quan.
- Lưu trữ bằng chứng trước/sau và bảo đảm có thể truy nguyên.
- Xây dựng runbook cho các sự cố SEO phổ biến.
- Quản trị vòng đời tài liệu, owner, phiên bản và lịch review.
- Phối hợp và bàn giao công việc giữa các nhóm.
- Đo chất lượng nhật ký và mức độ sẵn sàng vận hành.

## 1. Vì sao SEO cần change log và operational knowledge?

Kết quả SEO thường chịu ảnh hưởng của nhiều yếu tố và có độ trễ. Một thay đổi hôm nay có thể được crawler phát hiện sau đó, được xử lý trong index ở thời điểm khác và chỉ thể hiện rõ trên báo cáo sau một khoảng thời gian. Nếu thiếu lịch sử thay đổi, nhóm phân tích dễ gán sai nguyên nhân cho biến động traffic hoặc ranking.

### Các vấn đề khi không có nhật ký

- Không biết ai đã thay đổi robots.txt hoặc canonical.
- Không xác định được thời điểm template mới được triển khai.
- Không nhớ nhóm URL nào đã được chuyển hướng.
- Không biết nội dung nào đã được cập nhật và vì sao.
- Không thể so sánh kết quả với baseline trước thay đổi.
- Nhiều nhóm cùng sửa một thành phần mà không biết thay đổi của nhau.
- Sự cố lặp lại vì cách xử lý trước đây không được ghi lại.
- Nhân sự nghỉ hoặc chuyển nhóm khiến tri thức quan trọng biến mất.
- Tài liệu hướng dẫn cũ vẫn được sử dụng.
- Khó giải thích tác động SEO với product, engineering và business.

### Giá trị vận hành

Một change log tốt giúp:
- Truy nguyên thay đổi theo thời gian.
- Liên kết biến động với những thay đổi có thể liên quan.
- Giảm thời gian điều tra sự cố.
- Hỗ trợ kiểm toán và trách nhiệm giải trình.
- Hạn chế triển khai trùng hoặc xung đột.
- Hỗ trợ rollback có kiểm soát.
- Tạo dữ liệu cho retrospective và cải tiến quy trình.

Một knowledge base tốt giúp:
- Nhân sự mới hiểu hệ thống nhanh hơn.
- Công việc lặp lại được thực hiện nhất quán.
- Các quyết định kỹ thuật có bối cảnh.
- Nhóm khác có thể tự tra cứu.
- Giảm phụ thuộc vào một cá nhân.
- Duy trì hoạt động khi thay đổi nhân sự hoặc nhà cung cấp.

### Nhật ký không tự chứng minh quan hệ nhân quả

Nếu organic clicks giảm sau một đợt cập nhật, change log giúp xác định những thay đổi xảy ra trong khoảng thời gian đó. Nó không tự chứng minh cập nhật là nguyên nhân. Cần kiểm tra phạm vi ảnh hưởng, thời điểm crawler xử lý, dữ liệu trước/sau và các yếu tố khác.

## 2. Phân biệt các loại bản ghi vận hành

Không nên dồn mọi thứ vào một file ghi chú chung. Mỗi loại bản ghi trả lời một câu hỏi khác nhau.

| Loại bản ghi | Câu hỏi chính | Nội dung |
|---|---|---|
| Change log | Điều gì đã thay đổi? | Thành phần, phạm vi, thời điểm, owner, trạng thái |
| Decision log | Vì sao chọn phương án này? | Bối cảnh, lựa chọn, lý do, trade-offs |
| Incident log | Sự cố đã xảy ra thế nào? | Triệu chứng, tác động, timeline, nguyên nhân, khắc phục |
| Runbook | Khi gặp tình huống này phải làm gì? | Điều kiện kích hoạt, bước kiểm tra, hành động, xác minh |
| Knowledge base | Hệ thống và quy trình hoạt động ra sao? | Kiến trúc, quy tắc, định nghĩa, hướng dẫn |
| Experiment log | Thử nghiệm được thiết kế và đánh giá thế nào? | Giả thuyết, nhóm thử nghiệm, metric, kết quả |
| Release notes | Bản phát hành gồm những gì? | Tính năng, sửa lỗi, thay đổi hành vi, giới hạn |

### Change log

Ghi lại sự kiện thay đổi đã được triển khai hoặc thay đổi trạng thái. Có thể lưu cả thay đổi đã lên kế hoạch, đang thử nghiệm, bị hủy hoặc rollback, nhưng phải phân biệt trạng thái rõ ràng.

### Decision log

Ghi lại lý do chọn phương án. Ví dụ, đội SEO chọn giữ sitemap do CMS tạo và tắt sitemap trùng từ plugin. Decision log giải thích bối cảnh, lựa chọn khác đã cân nhắc và lý do quyết định.

### Incident log

Ghi sự cố thực tế như noindex ngoài ý muốn, redirect loop, sitemap trả 500 hoặc mất tracking. Incident log cần timeline, phạm vi ảnh hưởng, tác động, cách khắc phục và hành động phòng ngừa.

### Runbook

Là hướng dẫn có thể thực hiện khi một tình huống xuất hiện. Runbook nên nêu điều kiện kích hoạt, quyền cần có, bước kiểm tra, hành động an toàn, cách xác minh và khi nào cần escalation.

### Knowledge base

Lưu thông tin nền có thời gian sử dụng dài hơn một sự kiện cụ thể: sơ đồ website, nguồn dữ liệu, URL conventions, cách cấu hình môi trường, định nghĩa metric, owner và quy trình.

### Liên kết giữa các loại bản ghi

Một thay đổi có thể liên kết tới:
- Decision ID: quyết định phê duyệt thay đổi.
- Incident ID: sự cố dẫn tới thay đổi.
- Experiment ID: thử nghiệm tạo ra thay đổi.
- Runbook ID: quy trình triển khai hoặc khắc phục.
- Knowledge article ID: tài liệu giải thích thành phần liên quan.
- Release ID: phiên bản phát hành chứa thay đổi.

Không cần sao chép toàn bộ nội dung giữa các bản ghi. Dùng ID và link ổn định để giữ một nguồn thông tin chính cho mỗi loại.

## 3. Những thay đổi SEO cần ghi nhận

Ghi lại những thay đổi có thể ảnh hưởng tới khả năng crawl/index, nội dung, cấu trúc, trải nghiệm, đo lường hoặc hiệu quả kinh doanh.

### Technical SEO

- Robots.txt.
- Meta robots và X-Robots-Tag.
- Canonical.
- Redirect và URL rewrite.
- Sitemap.
- Hreflang.
- Structured data.
- HTTP status và server configuration.
- Rendering và JavaScript.
- Pagination và faceted navigation.
- Internal links và breadcrumb.
- CDN/cache.
- Template hoặc routing.

### Content và on-page

- Thay đổi title và meta description theo template.
- Cập nhật H1, heading và nội dung chính.
- Gộp, tách hoặc xóa trang.
- Thay đổi internal link modules.
- Cập nhật nội dung theo thị trường/ngôn ngữ.
- Thay đổi author, reviewer hoặc nguồn dữ liệu.
- Thay đổi content template hoặc publishing workflow.

### Product, ecommerce và programmatic SEO

- Thay đổi product data feed.
- Thay đổi availability hoặc price rendering.
- Thay đổi taxonomy/category.
- Thay đổi quy tắc sinh URL.
- Thay đổi điều kiện publish/index.
- Thay đổi template programmatic.
- Thay đổi schema theo loại trang.
- Thay đổi quy tắc xử lý sản phẩm hết hàng hoặc ngừng kinh doanh.

### Analytics và reporting

- Thay đổi GA4 events.
- Thay đổi conversion definitions.
- Thay đổi attribution settings.
- Thay đổi CRM mapping.
- Thay đổi Search Console property hoặc quyền truy cập.
- Thay đổi dashboard, filters hoặc reporting logic.
- Thay đổi data pipeline hoặc ETL.

### Operations và governance

- Thay đổi owner.
- Thay đổi quyền truy cập.
- Thay đổi approval workflow.
- Thay đổi lịch crawl/audit.
- Thay đổi SLA.
- Thay đổi quy trình release hoặc rollback.
- Thay đổi vendor hoặc công cụ.

### Mức độ ghi nhận

Không nhất thiết ghi từng sửa lỗi chính tả nhỏ trong một log cấp hệ thống. Có thể dùng content revision history cho chỉnh sửa vi mô. Tuy nhiên, thay đổi ảnh hưởng tới template, nhóm URL, indexability, tracking, quy trình xuất bản hoặc KPI cần có bản ghi đủ chi tiết.

## 4. Thiết kế schema cho SEO change log

Một bản ghi cần đủ thông tin để người khác hiểu thay đổi mà không phải hỏi lại người thực hiện.

### Các trường cốt lõi

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Change ID | Mã duy nhất | SEO-CHG-2026-014 |
| Title | Tên ngắn | Cập nhật canonical cho category pages |
| Status | Trạng thái | Proposed, Approved, Deployed, Verified |
| Change type | Nhóm thay đổi | Technical, Content, Analytics |
| Created at | Thời điểm tạo | ISO 8601 với timezone |
| Planned window | Thời gian dự kiến | Khung triển khai |
| Deployed at | Thời điểm thực tế | ISO 8601 với timezone |
| Owner | Người chịu trách nhiệm | Nhóm hoặc vai trò |
| Approver | Người phê duyệt | Vai trò có quyền |
| Systems | Hệ thống liên quan | CMS, CDN, analytics |
| Scope | Phạm vi | 240 category URLs |
| Locale | Thị trường/ngôn ngữ | vi-VN |
| Related IDs | Bản ghi liên quan | DEC-..., INC-... |
| Evidence | Bằng chứng | Crawl, diff, screenshot |
| Rollback | Cách khôi phục | Release/version/rule |
| Verification | Kết quả xác minh | PASS/FAIL và thời điểm |

### Thông tin mô tả thay đổi

Bản ghi nên có:
- Bối cảnh.
- Vấn đề hoặc cơ hội.
- Trạng thái hiện tại.
- Trạng thái mong muốn.
- Phạm vi URL/template.
- Thành phần được sửa.
- Giá trị cũ và mới nếu phù hợp.
- Giả thuyết.
- Kết quả mong đợi.
- Rủi ro và guardrails.
- Kế hoạch kiểm tra.
- Kết quả thực tế.
- Hành động tiếp theo.

### Thời gian và timezone

Dùng timestamp có timezone, ví dụ ISO 8601:
- 2026-12-15T09:30:00+07:00
- Hoặc UTC kèm ký hiệu Z.

Không chỉ ghi “sáng thứ Hai” hoặc “sau giờ làm”. Khi điều tra, thời gian chính xác giúp đối chiếu deployment, logs, crawl và analytics.

### Một ID không đổi

Mỗi thay đổi có ID ổn định. Không tái sử dụng ID cho lần triển khai khác. Nếu một thay đổi được rollback rồi triển khai lại, tạo bản ghi hoặc revision liên kết để giữ timeline rõ ràng.

## 5. Mô tả baseline, giả thuyết và kết quả mong đợi

Change log có giá trị hơn khi ghi được trạng thái trước thay đổi và điều cần kiểm chứng sau thay đổi.

### Baseline

Tùy loại thay đổi, baseline có thể gồm:
- Crawl snapshot.
- HTTP status distribution.
- Canonical/robots sample.
- Sitemap URL count.
- Indexability by template.
- Search Console clicks/impressions/CTR.
- Organic sessions.
- Conversions và qualified leads.
- Core Web Vitals.
- Error logs.
- Crawl budget indicators.
- Template output.
- Screenshot hoặc HTML snapshot.

Ghi thời gian và phạm vi baseline. Ví dụ, crawl 500 URL mẫu trên 5 template không đại diện cho toàn bộ 100.000 URL.

### Giả thuyết

Một giả thuyết tốt mô tả mối liên hệ cần kiểm chứng.

Ví dụ:
“Chuẩn hóa canonical cho các URL category có tham số lọc sẽ giảm số biến thể URL được crawler phát hiện và tăng tính nhất quán của URL chuẩn.”

Giả thuyết không nên viết như kết quả đã chắc chắn xảy ra.

### Kết quả mong đợi

Xác định:
- Metric chính.
- Metric phụ.
- Guardrails.
- Phạm vi đánh giá.
- Cửa sổ quan sát.
- Ngưỡng chấp nhận.
- Điều kiện rollback.

Ví dụ:
- Metric chính: tỷ lệ URL mẫu có canonical đúng.
- Guardrail: không làm canonical của category chính thay đổi sai.
- Technical check: không xuất canonical trùng.
- Search observation: theo dõi index/canonical signals sau khi crawler xử lý.

### Phân biệt output và outcome

- Output: 2.000 URL được cập nhật canonical.
- Outcome: tỷ lệ canonical mismatch trong nhóm mục tiêu giảm.
- Business impact: có thể cải thiện khả năng tập trung tín hiệu và hiệu quả organic về sau.

Không xem số lượng URL đã sửa là bằng chứng thành công cuối cùng.

## 6. Phân loại rủi ro và mức độ thay đổi

Không phải thay đổi nào cũng cần cùng quy trình phê duyệt.

### Mức rủi ro gợi ý

| Mức | Ví dụ | Kiểm soát |
|---|---|---|
| Low | Sửa nội dung một trang, không đổi URL | Peer review và kiểm tra sau publish |
| Medium | Cập nhật title template cho một loại trang | Staging, crawl mẫu, owner approval |
| High | Thay đổi canonical/robots trên diện rộng | Technical review, backup, staged rollout, rollback |
| Critical | Migration domain, routing hoặc indexability toàn site | Change plan, cross-team approval, incident readiness, monitoring trực tiếp |

Mức độ rủi ro phụ thuộc quy mô, khả năng đảo ngược và mức độ quan trọng của trang. Một thay đổi nhỏ trong template toàn site có thể có rủi ro cao hơn một thay đổi lớn trên một URL thử nghiệm.

### Yếu tố đánh giá rủi ro

- Số lượng URL bị ảnh hưởng.
- Tầm quan trọng của template.
- Traffic/conversion hiện tại.
- Khả năng phát hiện lỗi.
- Khả năng rollback.
- Phụ thuộc hệ thống.
- Mức độ thay đổi dữ liệu.
- Mức độ ảnh hưởng thị trường/ngôn ngữ.
- Thời gian crawler có thể phát hiện thay đổi.
- Rủi ro pháp lý hoặc privacy.

### Phân loại thay đổi khẩn cấp

Sự cố cần khắc phục ngay có thể đi theo emergency change process. Vẫn cần ghi:
- Ai kích hoạt.
- Vì sao không thể chờ quy trình thường.
- Phạm vi.
- Hành động.
- Kết quả.
- Review sau sự cố.

Emergency không có nghĩa bỏ qua nhật ký.

## 7. Vòng đời của một thay đổi SEO

Một thay đổi nên đi qua các bước có trạng thái rõ ràng.

### Trạng thái gợi ý

- Draft: đang chuẩn bị.
- Proposed: đã gửi đề xuất.
- In review: đang đánh giá.
- Approved: đã được phê duyệt.
- Scheduled: đã lên lịch.
- In progress: đang triển khai.
- Deployed: đã triển khai.
- Verifying: đang xác minh.
- Verified: kiểm tra đạt.
- Monitoring: đang theo dõi tác động.
- Closed: hoàn tất.
- Rejected: không được duyệt.
- Cancelled: bị hủy.
- Rolled back: đã khôi phục.
- Failed: triển khai thất bại.

### Quy trình chuẩn

1. Tạo Change ID.
2. Mô tả vấn đề và mục tiêu.
3. Xác định phạm vi.
4. Ghi baseline và giả thuyết.
5. Phân loại rủi ro.
6. Xác định phụ thuộc và owner.
7. Lập kế hoạch kiểm thử.
8. Ghi phương án rollback.
9. Xin phê duyệt theo mức rủi ro.
10. Thực hiện trên staging hoặc môi trường phù hợp.
11. Triển khai production.
12. Xác minh output ngay sau release.
13. Theo dõi metric theo cửa sổ đã chọn.
14. Ghi kết quả và đóng thay đổi.

### Không đánh dấu Verified chỉ vì deploy thành công

Deployment success chỉ cho biết thao tác phát hành hoàn tất. Cần xác minh kết quả thực tế:
- HTML/headers đúng.
- URL trả status đúng.
- Canonical/robots đúng.
- Sitemap cập nhật.
- Internal links hoạt động.
- Tracking vẫn ghi nhận.
- Template quan trọng không lỗi.

## 8. Lưu bằng chứng trước và sau thay đổi

Bằng chứng cần đủ để người khác tái kiểm tra.

### Các loại bằng chứng

- Git commit hoặc pull request reference.
- Release/deployment ID.
- Configuration diff.
- HTML source snapshot.
- Rendered DOM snapshot.
- HTTP headers.
- Crawl report.
- Sitemap snapshot.
- Robots.txt snapshot.
- Redirect trace.
- Search Console export.
- Analytics report.
- CRM funnel report.
- Screenshot.
- Test result.
- Error log excerpt đã loại thông tin nhạy cảm.

### Lưu bằng chứng có ngữ cảnh

Mỗi evidence cần:
- ID hoặc đường dẫn ổn định.
- Thời điểm thu thập.
- Môi trường.
- URL hoặc nhóm URL.
- Tool/version nếu liên quan.
- Người thu thập hoặc nhóm.
- Kết luận.
- Giới hạn của dữ liệu.

### Tránh chỉ lưu screenshot

Screenshot hữu ích cho giao diện nhưng thường không đủ để xác minh canonical, HTTP headers hoặc redirect. Lưu thêm dữ liệu có thể đọc và so sánh như response headers, HTML hoặc crawl exports khi phù hợp.

### Bảo toàn dữ liệu nhạy cảm

Không lưu:
- Password.
- API keys.
- Access tokens.
- Session cookies.
- Private customer data không cần thiết.
- Thông tin thanh toán.
- Dữ liệu cá nhân vượt quá mục đích vận hành.

Nếu evidence chứa dữ liệu nhạy cảm, dùng kho được kiểm soát quyền truy cập và lưu link/ID trong change log thay vì chép nội dung vào log chung.

## 9. Thiết kế kho tri thức vận hành SEO

Kho tri thức nên giúp người đọc tìm câu trả lời theo công việc, hệ thống hoặc sự cố.

### Nhóm nội dung gợi ý

| Nhóm | Nội dung |
|---|---|
| Architecture | Sơ đồ website, CMS, domains, templates |
| Technical standards | Canonical, robots, redirects, sitemap, schema |
| Content operations | Brief, review, publish, refresh |
| Keyword and intent | Quy tắc mapping và phân loại intent |
| Analytics | Metric definitions, event map, dashboards |
| SEO workflows | Audit, crawl, migration, incident response |
| Integrations | CMS, CRM, analytics, feeds, APIs |
| Governance | Owner, approvals, access, risk |
| Decisions | ADR và lý do chọn giải pháp |
| Lessons learned | Retrospective và lỗi đã tránh được |

### Tổ chức theo tác vụ

Người dùng thường tìm theo câu hỏi:
- Làm sao yêu cầu redirect?
- Ai phê duyệt thay đổi canonical?
- Khi Search Console báo spike 404 cần làm gì?
- Sitemap được tạo ở đâu?
- Conversion nào được tính là qualified lead?
- Khi cập nhật template cần kiểm tra URL nào?

Mỗi bài nên có tiêu đề mô tả tác vụ hoặc câu hỏi, không chỉ dùng tên nhóm nội bộ khó hiểu.

### Một nguồn chính cho mỗi nội dung

Nếu cùng một hướng dẫn xuất hiện trong nhiều tài liệu, chọn nguồn chính và liên kết tới nó. Bản sao không được cập nhật sẽ tạo ra mâu thuẫn và rủi ro vận hành.

### Tài liệu nền và tài liệu sự kiện

- Tài liệu nền: kiến trúc, conventions, definitions.
- Tài liệu sự kiện: change, incident, experiment.
- Tài liệu thao tác: runbook và checklist.

Giữ các loại này liên kết với nhau nhưng không trộn vai trò.

## 10. Viết runbook có thể thực hiện

Runbook phải giúp người trực xử lý tình huống ngay cả khi họ chưa từng gặp sự cố đó.

### Cấu trúc runbook

1. Tên và ID.
2. Mục đích.
3. Điều kiện kích hoạt.
4. Mức độ nghiêm trọng.
5. Phạm vi và hệ thống liên quan.
6. Quyền cần thiết.
7. Bước chẩn đoán.
8. Hành động an toàn.
9. Điều kiện dừng/escalation.
10. Cách xác minh.
11. Rollback hoặc recovery.
12. Liên hệ theo vai trò/owner.
13. Evidence cần lưu.
14. Lịch sử cập nhật.

### Nguyên tắc viết

- Dùng các bước có thể thực hiện.
- Nêu lệnh hoặc đường dẫn cấu hình chỉ khi đã xác minh.
- Phân biệt read-only check với thay đổi có tác động.
- Cảnh báo rõ bước destructive.
- Nêu kết quả mong đợi.
- Có nhánh nếu kết quả không như dự kiến.
- Không đưa credential hoặc bí mật vào tài liệu.
- Ghi phiên bản CMS/tool nếu quy trình phụ thuộc phiên bản.

### Runbook không thay thế quyền phê duyệt

Một hướng dẫn có thể mô tả cách chỉnh robots.txt nhưng người trực vẫn cần tuân theo quyền và quy trình phê duyệt. Runbook nên nêu rõ hành động nào được thực hiện khẩn cấp và hành động nào cần approval.

## 11. Runbook mẫu: Trang quan trọng bất ngờ bị noindex

### Tình huống

Một nhóm URL landing page quan trọng trả meta robots noindex hoặc X-Robots-Tag noindex ngoài chủ đích.

### Chẩn đoán

1. Xác định URL mẫu và template.
2. Kiểm tra HTML source.
3. Kiểm tra rendered DOM nếu cần.
4. Kiểm tra HTTP response headers.
5. Kiểm tra robots.txt có cho crawler truy cập hay không.
6. Kiểm tra cài đặt CMS/plugin.
7. Kiểm tra template, middleware, server và CDN.
8. Xác định phạm vi URL cùng bị ảnh hưởng.
9. Tìm change ID hoặc deployment gần thời điểm bắt đầu.

### Khắc phục

- Xác định nguồn tạo noindex.
- Khôi phục directive đúng tại nguồn đó.
- Kiểm thử trên staging hoặc một URL đại diện nếu quy trình cho phép.
- Rollout theo phạm vi được phê duyệt.
- Purge cache phù hợp.
- Crawl lại URL mẫu và toàn bộ nhóm bị ảnh hưởng.

### Xác minh và theo dõi

- HTML không còn noindex ngoài ý muốn.
- Header không còn X-Robots-Tag sai.
- Robots.txt không chặn crawler đọc directive.
- Canonical đúng.
- Sitemap và internal links nhất quán.
- Kiểm tra URL Inspection hoặc báo cáo index khi dữ liệu cập nhật.

Khôi phục directive trên website không làm máy tìm kiếm lập tức index lại mọi URL. Cần chờ crawler truy cập và xử lý tín hiệu mới.

### Bản ghi cần tạo

- Incident ID.
- Change ID nếu có thay đổi khắc phục.
- Thời điểm phát hiện.
- URL/template bị ảnh hưởng.
- Số URL ước tính.
- Nguồn tạo noindex.
- Thời điểm khôi phục.
- Bằng chứng trước/sau.
- Hành động phòng ngừa.

## 12. Runbook mẫu: Organic traffic giảm sau một release

### Không kết luận nguyên nhân chỉ từ thời điểm

Traffic giảm sau release có thể do:
- Template hoặc content thay đổi.
- Canonical/noindex/robots.
- Redirect.
- Rendering.
- Internal links.
- Tracking bị lỗi.
- SERP hoặc nhu cầu thay đổi.
- Seasonality.
- Competitor activity.
- Search engine update.
- Hạ tầng hoặc outage.

### Quy trình kiểm tra

1. Xác định metric giảm: clicks, impressions, sessions hay conversions.
2. Xác định thời điểm và phạm vi.
3. So sánh trước/sau cùng độ dài và điều kiện phù hợp.
4. Phân nhóm theo page type, directory, locale, device và query.
5. Kiểm tra Search Console và analytics riêng biệt.
6. Kiểm tra tracking events và CRM mapping.
7. Đối chiếu change log theo ngày deploy và phạm vi.
8. Crawl URL mẫu để kiểm tra status, canonical, robots và content.
9. Kiểm tra server/CDN logs nếu cần.
10. Xem các yếu tố bên ngoài và mùa vụ.
11. Ghi các giả thuyết và bằng chứng ủng hộ/phản bác.
12. Chọn remediation hoặc tiếp tục quan sát.

### Đánh giá tác động

Tách:
- Search demand: impressions thay đổi.
- Search visibility: position/CTR thay đổi.
- Website measurement: sessions/events thay đổi.
- Conversion quality: lead/opportunity thay đổi.

Nếu clicks ổn nhưng sessions giảm mạnh, kiểm tra analytics. Nếu impressions giảm trên một template sau thay đổi indexability, kiểm tra kỹ thuật. Đây là hướng điều tra, không phải kết luận tự động.

## 13. Runbook mẫu: Redirect hoặc migration phát sinh lỗi

### Dấu hiệu

- Redirect loop.
- Redirect chain tăng.
- URL cũ trả 404 ngoài kế hoạch.
- URL mới canonical về URL cũ.
- Sitemap vẫn chứa URL cũ.
- Internal links dẫn tới redirect hoặc lỗi.
- Traffic giảm ở nhóm URL đã chuyển.

### Kiểm tra

- Lấy mẫu URL từ mapping.
- Theo dõi từng response và Location header.
- Kiểm tra đích cuối và status.
- Kiểm tra canonical.
- Kiểm tra robots và noindex.
- Kiểm tra sitemap.
- Kiểm tra internal links.
- So sánh origin và CDN.
- Đối chiếu release/change log.

### Khắc phục

- Ưu tiên khôi phục mapping đúng.
- Chuyển trực tiếp tới URL tương đương cuối cùng.
- Tránh redirect mọi URL về homepage.
- Sửa internal links và sitemap.
- Xóa rule trùng sau khi xác minh.
- Kiểm thử URL quan trọng và nhóm đại diện.

### Đóng incident

Ghi rõ:
- Mapping nào sai.
- Số URL bị ảnh hưởng.
- Thời gian tồn tại lỗi.
- Cách sửa.
- URL mẫu đã xác minh.
- Các tác động còn chờ crawler xử lý.
- Hành động phòng ngừa cho lần migration sau.

## 14. Phối hợp giữa SEO, content, engineering và business

SEO thay đổi thường đi qua nhiều hệ thống và nhóm. Cần phân công trách nhiệm để không có khoảng trống hoặc hai nhóm cùng giả định nhóm kia sẽ xử lý.

### Vai trò thường gặp

| Nhóm | Trách nhiệm điển hình |
|---|---|
| SEO | Yêu cầu, intent, scope URL, acceptance criteria, monitoring |
| Content | Nội dung, nguồn, review, publishing |
| Engineering | Template, routing, rendering, server-side implementation |
| Product | Ưu tiên, user workflow, product capability |
| Analytics | Event definitions, data quality, reporting |
| Sales/CS | Customer objections, lead quality, feedback |
| DevOps/SRE | Deployment, CDN, logs, availability |
| Legal/Privacy/Security | Quy định, data handling, security review |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ. Điều quan trọng là trách nhiệm phải được xác định cho từng thay đổi.

### Dùng RACI khi cần

- Responsible: người trực tiếp thực hiện.
- Accountable: người chịu trách nhiệm cuối cùng.
- Consulted: nhóm cần tham vấn.
- Informed: nhóm cần được thông báo.

Mỗi thay đổi nên có một accountable owner rõ ràng. Tránh nhiều người cùng được ghi là người chịu trách nhiệm cuối cùng mà không có quyết định phân định.

### Acceptance criteria

Trước khi triển khai, các nhóm cần thống nhất:
- URL hoặc template nào bị ảnh hưởng.
- Output cần đạt.
- Những gì không được thay đổi.
- Cách kiểm tra.
- Ai xác nhận.
- Mức độ rủi ro.
- Kế hoạch rollback.
- Thời điểm theo dõi.

### Handoff

Khi bàn giao:
- Tóm tắt trạng thái.
- Liệt kê việc đã hoàn tất.
- Liệt kê việc còn mở.
- Link change/incident/decision IDs.
- Nêu rủi ro và phụ thuộc.
- Chỉ định owner tiếp theo.
- Ghi thời hạn hoặc điều kiện tiếp tục.

Không coi việc gửi một tin nhắn “đã xong” là handoff đầy đủ nếu người nhận không biết kiểm tra ở đâu và bước tiếp theo là gì.

## 15. Governance: owner, approval và quyền truy cập

Kho tri thức và change log cần có cơ chế quản trị.

### Ownership

Mỗi tài liệu nên có:
- Owner.
- Nhóm phụ trách.
- Người review.
- Ngày tạo.
- Ngày xác minh gần nhất.
- Ngày review tiếp theo.
- Trạng thái: draft, active, deprecated, archived.

### Approval

Xác định loại tài liệu cần:
- Peer review.
- Technical review.
- SEO owner approval.
- Security/legal approval.
- Incident commander approval trong sự cố nghiêm trọng.

Không cần approval phức tạp cho mọi ghi chú. Mức kiểm soát nên tương ứng với rủi ro.

### Quyền truy cập

- Least privilege.
- Phân biệt quyền đọc, sửa và phê duyệt.
- Hạn chế sửa runbook production quan trọng.
- Lưu lịch sử phiên bản.
- Thu hồi quyền không còn cần.
- Có cơ chế khôi phục tài liệu.

### Không lưu bí mật trong kho tri thức

Không lưu mật khẩu, API key, token, cookie, private key hoặc dữ liệu khách hàng không cần thiết. Tài liệu chỉ nên chỉ tới hệ thống quản lý bí mật được phê duyệt, không chép bí mật vào nội dung.

## 16. Phiên bản hóa và quản lý tài liệu lỗi thời

Tài liệu vận hành có thể trở nên sai khi CMS, plugin, server, analytics hoặc quy trình thay đổi.

### Metadata cho tài liệu

- Document ID.
- Title.
- Owner.
- Version.
- Status.
- Created date.
- Last reviewed.
- Next review.
- Applicable system/version.
- Related change/incident IDs.
- Source of truth.
- Deprecation note.

### Quy trình cập nhật

1. Nhận trigger từ thay đổi hệ thống hoặc phản hồi.
2. Xác định phần bị ảnh hưởng.
3. Xác minh với owner.
4. Cập nhật tài liệu.
5. Peer review khi cần.
6. Tăng version hoặc ghi revision.
7. Cập nhật ngày review.
8. Liên kết tới change ID.
9. Đánh dấu tài liệu cũ deprecated.
10. Thông báo nhóm sử dụng nếu thay đổi ảnh hưởng thao tác.

### Không xóa lịch sử hữu ích

Nếu một runbook cũ không còn dùng, đánh dấu deprecated và link tới phiên bản thay thế. Giữ lịch sử khi cần điều tra sự cố cũ hoặc hiểu lý do một quyết định từng được đưa ra.

### Review cadence

Tần suất tùy mức độ thay đổi:
- Runbook incident critical: rà soát định kỳ ngắn hơn và sau mỗi incident.
- Architecture: rà soát sau migration hoặc thay đổi lớn.
- Metric definitions: rà soát khi analytics/CRM đổi.
- Content guidelines: rà soát theo chu kỳ biên tập.
- Vendor integration: rà soát khi API hoặc hợp đồng thay đổi.

Lịch review không thay thế trigger review sau một thay đổi lớn.

## 17. Retrospective và lessons learned

Sau thay đổi lớn hoặc incident, tổ chức retrospective để cải thiện hệ thống.

### Câu hỏi

- Mục tiêu ban đầu là gì?
- Điều gì đã xảy ra?
- Điều gì diễn ra đúng kế hoạch?
- Điều gì khác dự kiến?
- Tín hiệu cảnh báo nào xuất hiện?
- Điều gì khiến phát hiện hoặc khắc phục chậm?
- Phạm vi ảnh hưởng thực tế?
- Quyết định nào cần xem lại?
- Runbook hoặc tài liệu nào cần cập nhật?
- Ai chịu trách nhiệm cho hành động tiếp theo?

### Tập trung vào hệ thống

Retrospective nên tìm điều kiện và lỗ hổng trong quy trình, kiểm soát hoặc công cụ. Tránh biến nó thành hoạt động đổ lỗi cá nhân.

### Action items

Mỗi hành động cần:
- ID.
- Mô tả.
- Owner.
- Priority.
- Due date.
- Status.
- Cách xác minh hoàn tất.
- Incident/change liên quan.

Nếu không có owner và cách xác minh, action item dễ bị bỏ quên.

## 18. Đo chất lượng change log và knowledge base

Đừng đo thành công chỉ bằng số lượng bản ghi hoặc số trang tài liệu.

### Change log metrics

- Tỷ lệ thay đổi có owner.
- Tỷ lệ có baseline.
- Tỷ lệ có risk assessment.
- Tỷ lệ có approval đúng mức.
- Tỷ lệ có evidence trước/sau.
- Tỷ lệ có rollback plan.
- Tỷ lệ xác minh đúng hạn.
- Số thay đổi không được ghi nhận phát hiện qua audit.
- Thời gian từ deploy tới verification.
- Tỷ lệ rollback và lỗi lặp lại.

### Knowledge base metrics

- Tỷ lệ tài liệu có owner.
- Tỷ lệ tài liệu còn trong thời hạn review.
- Tỷ lệ runbook đã được kiểm tra.
- Thời gian tìm được hướng dẫn.
- Tỷ lệ incident có liên kết runbook.
- Số tài liệu trùng hoặc mâu thuẫn.
- Tỷ lệ tài liệu deprecated còn được tham chiếu.
- Feedback hữu ích từ người dùng nội bộ.

### Outcome metrics

- Mean time to detect (MTTD).
- Mean time to acknowledge (MTTA).
- Mean time to recover (MTTR).
- Số incident tái diễn.
- Thời gian onboarding.
- Tỷ lệ release có regression.
- Thời gian điều tra thay đổi.
- Mức độ hoàn thành action items.

Các metric này cần được định nghĩa nhất quán. Ví dụ, MTTR có thể được tính từ lúc phát hiện tới lúc khôi phục dịch vụ; cần ghi rõ mốc bắt đầu/kết thúc và loại incident.

## 19. Ví dụ thực hành: Cập nhật title template trên category pages

Một website ecommerce muốn chuẩn hóa title template cho 600 category URLs.

### Trước thay đổi

- Một số title bị trùng tên thương hiệu.
- Một số title quá dài.
- Một số template không phân biệt category cha/con.
- Organic clicks và impressions được lưu theo nhóm URL.

### Change record

- Change ID: SEO-CHG-2026-021.
- Type: On-page/template.
- Scope: 600 category URLs.
- Owner: SEO + Engineering.
- Risk: Medium/High tùy traffic và template coverage.
- Hypothesis: title template nhất quán giúp mô tả category rõ hơn.
- Baseline: crawl title hiện tại, duplicate report, GSC theo URL group.
- Rollback: khôi phục template version trước.
- Verification: crawl lại URL mẫu và toàn bộ scope sau deploy.

### Triển khai

1. Xác định quy tắc title theo cấp category.
2. Kiểm tra dữ liệu category name và brand.
3. Tạo preview trên staging.
4. Lấy mẫu category cha, con và locale.
5. Kiểm tra title output.
6. Phê duyệt.
7. Deploy.
8. Crawl lại.
9. Lưu evidence.
10. Theo dõi GSC theo nhóm URL.

### Đánh giá

Không kết luận thay đổi thành công chỉ vì 600 title đã được cập nhật. Cần kiểm tra lỗi trùng, title rỗng, rendering và xu hướng search theo cửa sổ quan sát phù hợp.

## 20. Ví dụ thực hành: Incident noindex diện rộng

Một release template khiến trang dịch vụ quan trọng nhận noindex ngoài ý muốn.

### Bản ghi sự cố

- Incident ID: SEO-INC-2026-008.
- Severity: High.
- Detected at: thời điểm phát hiện có timezone.
- Affected scope: service template và các URL dùng template.
- Symptom: meta robots noindex.
- Suspected change: deployment template gần nhất.
- Owner: Incident lead/Engineering.
- SEO verifier: Technical SEO.

### Timeline

- Phát hiện.
- Xác nhận URL mẫu.
- Xác định template.
- Xác định commit/deployment.
- Khôi phục directive.
- Purge cache.
- Crawl xác minh.
- Theo dõi index reports.
- Review và đóng incident.

### Liên kết bản ghi

- Incident log lưu timeline và impact.
- Change log lưu thay đổi khắc phục.
- Decision log lưu lý do chọn phương án.
- Runbook lưu cách xử lý noindex.
- Knowledge base cập nhật vị trí cấu hình robots.

### Lessons learned

- Bổ sung automated test cho robots meta.
- Thêm template coverage vào release checklist.
- Thêm cảnh báo khi noindex xuất hiện trên nhóm URL quan trọng.
- Kiểm tra lại runbook và owner.

## 21. Mẫu SEO Change Log

~~~yaml
change_id: SEO-CHG-YYYY-NNN
title: ""
status: draft
change_type: technical
created_at: "YYYY-MM-DDThh:mm:ss+07:00"
planned_window:
deployed_at:
closed_at:
owner:
approver:
related_ids:
  decision:
  incident:
  experiment:
  release:
scope:
  module:
  domains: []
  locales: []
  templates: []
  url_groups: []
systems: []
context:
  problem:
  current_state:
  desired_state:
  hypothesis:
  expected_outcome:
risk:
  level:
  affected_urls_estimate:
  dependencies: []
  guardrails: []
baseline:
  collected_at:
  crawl_snapshot:
  search_metrics:
  analytics_metrics:
implementation:
  summary:
  old_values:
  new_values:
  release_reference:
verification:
  status: pending
  checked_at:
  checks: []
  evidence: []
monitoring:
  window:
  metrics: []
rollback:
  method:
  owner:
  trigger_conditions: []
result:
  outcome:
  limitations:
  follow_up_ids: []
~~~

Đây là mẫu khởi đầu. Tùy hệ thống, có thể thêm trường nhưng cần giữ các trường quan trọng về phạm vi, thời gian, owner, evidence và rollback.

## 22. Mẫu Decision Log

~~~text
DECISION ID:
TITLE:
DATE:
STATUS:
OWNER:
APPROVER:
RELATED CHANGE/INCIDENT:

CONTEXT
- Problem:
- Constraints:
- Current architecture:
- Relevant evidence:

OPTIONS
- Option A:
- Option B:
- Option C:

DECISION
- Selected option:
- Why:
- Trade-offs:
- Risks:
- Assumptions:

IMPLEMENTATION
- Related change IDs:
- Owner:
- Validation:
- Rollback:

REVIEW
- Review trigger:
- Review date:
- Outcome:
~~~

## 23. Mẫu Incident Log và Runbook

~~~text
INCIDENT LOG
- Incident ID:
- Severity:
- Detected at:
- Resolved at:
- Affected systems:
- Affected URL groups:
- User/search/business impact:
- Detection source:
- Incident owner:

TIMELINE
- Timestamp:
- Event:
- Evidence:
- Action:
- Result:

CAUSE AND RESOLUTION
- Confirmed cause:
- Contributing factors:
- Immediate mitigation:
- Permanent fix:
- Related change IDs:
- Rollback performed:
- Remaining impact:

FOLLOW-UP
- Action ID:
- Owner:
- Due date:
- Verification:
~~~

~~~text
RUNBOOK
- Runbook ID:
- Title:
- Owner:
- Applicable system/version:
- Last verified:
- Severity/trigger:
- Required access:
- Preconditions:

DIAGNOSIS
1. Check:
   Expected result:
   If not:
2. Check:
   Expected result:
   If not:

ACTION
1. Safe action:
2. Approval required:
3. Escalation condition:

VERIFICATION
- Expected output:
- Evidence to save:
- Monitoring window:

RECOVERY
- Rollback/recovery steps:
- Stop conditions:
- Escalation owner:

RELATED
- Change IDs:
- Incident IDs:
- Knowledge articles:
~~~

## 24. Mẫu Knowledge Article

~~~text
DOCUMENT ID:
TITLE:
CATEGORY:
OWNER:
STATUS:
VERSION:
CREATED:
LAST REVIEWED:
NEXT REVIEW:
APPLICABLE SYSTEM/VERSION:
RELATED CHANGE/INCIDENT/DECISION IDS:

PURPOSE
- Who should use this:
- What task it supports:
- When it applies:

CONTEXT
- System or process:
- Source of truth:
- Dependencies:
- Definitions:

PROCEDURE
1.
2.
3.

VALIDATION
- Expected result:
- Evidence:
- Common errors:

ESCALATION
- Trigger:
- Responsible role:
- Related runbook:

CHANGE HISTORY
- Version:
- Date:
- Summary:
- Reviewer:
~~~

## 25. Tổ chức review và nhịp vận hành

Nhật ký chỉ hữu ích khi được cập nhật trong quy trình làm việc, không phải vài tháng sau mới bổ sung từ trí nhớ.

### Theo từng thay đổi

- Tạo record trước khi triển khai.
- Cập nhật status trong quá trình.
- Lưu evidence sau khi deploy.
- Xác minh và đóng record.
- Liên kết incident nếu có regression.
- Cập nhật runbook khi quy trình xử lý thay đổi.

### Theo tuần

- Rà soát thay đổi đang mở.
- Kiểm tra thay đổi chưa có verification.
- Xem incident mới và action items.
- Kiểm tra release sắp tới có rủi ro SEO.
- Xác nhận owner và phụ thuộc.

### Theo tháng hoặc chu kỳ phù hợp

- Rà soát tài liệu sắp hết hạn.
- Kiểm tra bản ghi thiếu evidence.
- Tìm tài liệu trùng/mâu thuẫn.
- Xem incident tái diễn.
- Đánh giá thời gian xử lý và rollback.
- Cập nhật architecture và ownership.

### Sau thay đổi lớn

Tổ chức review sau migration, redesign, CMS upgrade hoặc thay đổi template diện rộng. Cập nhật tài liệu nền và runbook bị ảnh hưởng.

## 26. Các lỗi thường gặp khi duy trì nhật ký và tri thức

- **Ghi log sau khi đã quên bối cảnh:** thiếu thời gian, phạm vi và lý do.
- **Chỉ ghi “đã cập nhật SEO”:** không thể biết thay đổi gì.
- **Không có Change ID:** khó liên kết bằng chứng và incident.
- **Không ghi timezone:** khó đối chiếu timeline.
- **Không lưu baseline:** không thể so sánh trước/sau.
- **Không ghi URL scope:** không biết nhóm trang bị ảnh hưởng.
- **Không có owner:** việc xác minh và follow-up bị bỏ trống.
- **Không có rollback plan:** khó phục hồi khi regression.
- **Đánh dấu verified sau deploy:** nhầm phát hành thành xác minh.
- **Dùng screenshot làm bằng chứng duy nhất:** thiếu dữ liệu kỹ thuật có thể kiểm tra.
- **Gộp incident và change:** không phân biệt sự cố với hành động khắc phục.
- **Ghi quyết định mà không ghi lý do:** người sau không hiểu trade-off.
- **Tạo nhiều bản sao tài liệu:** hướng dẫn mâu thuẫn.
- **Không đánh dấu tài liệu deprecated:** người dùng áp dụng quy trình cũ.
- **Không review runbook:** bước thao tác không còn đúng phiên bản.
- **Lưu credential trong log:** tạo rủi ro bảo mật.
- **Đo số lượng tài liệu thay vì tính hữu ích:** kho tri thức phình to nhưng khó dùng.
- **Không có retrospective:** lỗi cũ lặp lại.
- **Không cập nhật sau thay đổi lớn:** knowledge base mất độ tin cậy.

## 27. Quy trình vận hành từ thay đổi đến tri thức

~~~mermaid
flowchart TD
    A[Phát sinh yêu cầu SEO] --> B[Tạo Change ID và mô tả scope]
    B --> C[Ghi baseline, giả thuyết và risk]
    C --> D[Review và phê duyệt]
    D --> E{Được duyệt?}
    E -- Không --> F[Reject hoặc Cancel và lưu lý do]
    E -- Có --> G[Kiểm thử và triển khai]
    G --> H[Thu thập evidence sau release]
    H --> I{Verification đạt?}
    I -- Không --> J[Khắc phục hoặc rollback]
    J --> K[Tạo/ liên kết Incident nếu cần]
    K --> H
    I -- Có --> L[Monitoring theo cửa sổ]
    L --> M[Đóng Change Log]
    M --> N[Retrospective và lessons learned]
    N --> O[Cập nhật Runbook/Knowledge Base]
    O --> P[Review owner và ngày xác minh]
~~~

### Nguyên tắc vận hành

- Change log bắt đầu trước deployment.
- Decision log ghi lý do trước hoặc tại thời điểm quyết định.
- Incident log được mở khi có sự cố.
- Runbook được dùng trong chẩn đoán và recovery.
- Evidence được lưu ở từng bước.
- Knowledge base được cập nhật sau khi quy trình hoặc hệ thống thay đổi.
- Mọi tài liệu có owner và ngày review.

## 28. Checklist nghiệm thu hệ thống nhật ký và tri thức SEO

### Change log

- [ ] Mỗi thay đổi có ID duy nhất.
- [ ] Có title, type và status.
- [ ] Có owner và approver phù hợp.
- [ ] Có thời điểm với timezone.
- [ ] Có scope URL/template/locale.
- [ ] Có bối cảnh và trạng thái mong muốn.
- [ ] Có baseline và giả thuyết.
- [ ] Có risk assessment và guardrails.
- [ ] Có rollback plan.
- [ ] Có evidence trước/sau.
- [ ] Có kết quả verification.
- [ ] Có monitoring window và follow-up.

### Decision và incident

- [ ] Quyết định quan trọng có bối cảnh, lựa chọn và trade-offs.
- [ ] Incident có severity, timeline và impact.
- [ ] Root cause được phân biệt với giả thuyết.
- [ ] Có liên kết giữa incident và change.
- [ ] Có action items với owner và due date.

### Knowledge base và runbook

- [ ] Tài liệu có ID và owner.
- [ ] Có version và last reviewed.
- [ ] Có nguồn chính và related links.
- [ ] Runbook có trigger, bước kiểm tra và expected result.
- [ ] Có escalation và recovery.
- [ ] Tài liệu cũ được đánh dấu deprecated.
- [ ] Không có credential hoặc dữ liệu nhạy cảm không cần thiết.

### Collaboration và measurement

- [ ] RACI hoặc trách nhiệm được xác định khi cần.
- [ ] Acceptance criteria được thống nhất.
- [ ] Handoff nêu trạng thái, việc còn mở và owner tiếp theo.
- [ ] Change log được rà soát theo nhịp.
- [ ] Có chỉ số về completeness, verification và incident recurrence.
- [ ] Retrospective tạo action items có thể xác minh.

## Ghi nhớ

Change log ghi điều gì đã thay đổi, decision log giải thích vì sao chọn phương án, incident log lưu diễn biến sự cố, runbook hướng dẫn cách xử lý và knowledge base giữ tri thức nền. Mỗi thay đổi SEO cần ID, owner, thời gian có timezone, phạm vi URL/template, baseline, giả thuyết, mức rủi ro, kế hoạch kiểm thử, rollback và evidence. Không đánh dấu verified chỉ vì deployment thành công; cần kiểm tra output thực tế và theo dõi theo cửa sổ phù hợp. Liên kết các bản ghi thay vì sao chép thông tin, phân công trách nhiệm giữa SEO/content/engineering/analytics/business, bảo vệ credential và dữ liệu nhạy cảm, đồng thời gán owner, phiên bản và ngày review cho tài liệu. Sau thay đổi lớn hoặc incident, cập nhật runbook và knowledge base để kinh nghiệm trở thành quy trình có thể dùng lại.
