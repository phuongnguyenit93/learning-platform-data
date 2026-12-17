# Thu hồi nội dung hết hiệu lực và xử lý báo cáo trùng lặp

Một tổ chức có thể có nhiều báo cáo cùng tên, nhiều phiên bản của một dashboard và các bản sao được gửi qua email hoặc lưu trong thư mục cá nhân. Theo thời gian, một số nội dung không còn được sử dụng, một số đã được thay thế, còn một số vẫn đang được người dùng hoặc hệ thống khác phụ thuộc dù chủ sở hữu nghĩ rằng chúng đã hết hiệu lực.

Thu hồi nội dung BI là hoạt động quản trị vòng đời. Mục tiêu là giữ một phiên bản chuẩn dễ tìm, giảm nhầm lẫn giữa các báo cáo, ngăn người dùng tiếp tục dựa vào số liệu cũ và giải phóng tài nguyên có kiểm soát. Một report ít lượt xem chưa chắc có thể xóa: nó có thể là báo cáo chốt kỳ, hồ sơ kiểm toán, dashboard nhúng trong ứng dụng hoặc nguồn của lịch gửi tự động.

Bài này hướng dẫn cách kiểm kê, nhận diện nội dung trùng lặp, chọn báo cáo chuẩn, chuyển người dùng sang phiên bản thay thế, đánh dấu deprecated, lưu trữ, thu hồi quyền và xóa vĩnh viễn sau khi đủ điều kiện. Quy trình áp dụng cho Power BI, Tableau, Looker, Looker Studio và các workbook Excel được phân phối trong tổ chức.

Trong module **BUSINESS_INTELLIGENCE**, việc thu hồi đúng cách giúp người dùng tìm đúng báo cáo để ra quyết định, bảo vệ định nghĩa KPI, giảm chi phí vận hành và duy trì khả năng truy vết khi cần điều tra hoặc kiểm toán.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt report trùng lặp, report tương tự và các phiên bản theo môi trường.
2. Lập inventory report, owner, người dùng, lịch gửi và dependency.
3. Dùng usage metrics, audit log và lineage để xác định nội dung ít hoặc không còn được dùng.
4. Chọn một canonical report làm phiên bản chuẩn.
5. Đánh giá sự khác nhau về KPI, filter, grain, freshness, quyền và audience.
6. Lập kế hoạch hợp nhất nội dung mà không làm mất consumer.
7. Phân biệt trạng thái active, review, deprecated, archived và deleted.
8. Thu hồi schedule, subscription, embed, app link và quyền chia sẻ.
9. Lưu snapshot, tài liệu và bằng chứng trước khi xóa.
10. Hiểu hành vi Trash, Recycle Bin và revision history của từng nền tảng.
11. Phân biệt xóa report với xóa semantic model, data source hoặc workbook nguồn.
12. Thiết kế quy trình approval, retention, restore và post-retirement review.

## 1. Vì sao cần quản trị vòng đời báo cáo?

### 1.1. Báo cáo dư thừa tạo rủi ro

Khi một tổ chức có nhiều dashboard gần giống nhau:
- Người dùng không biết phiên bản nào là chính thức.
- Các báo cáo có thể dùng định nghĩa KPI khác nhau.
- Bộ lọc ngày, timezone hoặc phạm vi dữ liệu có thể không giống nhau.
- Lịch refresh và data freshness có thể khác nhau.
- Một báo cáo có thể bị bỏ quên nhưng vẫn gửi email định kỳ.
- Người tạo report đã rời công ty nhưng không ai nhận trách nhiệm.
- Dashboard cũ có thể tiếp tục được nhúng vào ứng dụng hoặc liên kết trong tài liệu.

Vấn đề không chỉ là số lượng report. Rủi ro lớn nhất là người dùng đưa ra quyết định dựa trên nội dung không còn được quản trị.

### 1.2. Chi phí của nội dung không còn sử dụng

Nội dung dư thừa có thể làm tăng:
- Query và refresh workload.
- Dung lượng extract hoặc semantic model.
- Số lịch gửi và subscription.
- Số lần hỗ trợ người dùng.
- Công việc sửa quyền và credential.
- Khó khăn khi thay đổi semantic layer.
- Nguy cơ lộ dữ liệu do quyền chia sẻ cũ còn tồn tại.

Không nên xóa chỉ để giảm số lượng asset. Cần xác định chi phí, rủi ro và consumer thực tế trước khi quyết định.

### 1.3. Vòng đời nội dung

Một vòng đời điển hình:

~~~text
Draft / Development
        |
        v
Published / Active
        |
        v
Review usage and ownership
        |
        +--------------------+
        |                    |
        v                    v
Keep active             Candidate for retirement
                             |
                             v
                       Notify consumers
                             |
                             v
                       Deprecated
                             |
                             v
                       Archived / Restricted
                             |
                             v
                       Approval to delete
                             |
                             v
                       Permanently deleted
~~~

Không phải report nào cũng đi qua mọi trạng thái. Một báo cáo thử nghiệm chưa từng phát hành có thể được xóa theo quy trình ngắn hơn; một báo cáo tài chính có thể phải lưu trữ theo thời hạn pháp lý.

### 1.4. Phân biệt các hành động

| Hành động | Ý nghĩa | Người dùng có còn sử dụng? |
|---|---|---|
| Hide / Remove from navigation | Ẩn khỏi danh sách hoặc app | Có thể vẫn truy cập bằng link trực tiếp |
| Restrict access | Thu hẹp quyền xem/sửa | Chỉ nhóm được cấp quyền |
| Deprecate | Công bố nội dung sắp ngừng hỗ trợ | Có thể xem trong giai đoạn chuyển đổi |
| Archive | Lưu bản cũ để tham chiếu, thường hạn chế chỉnh sửa | Không dùng cho vận hành thường ngày |
| Move to Trash / Recycle Bin | Xóa mềm theo cơ chế nền tảng | Có thể khôi phục trong điều kiện nhất định |
| Permanently delete | Xóa vĩnh viễn theo nền tảng | Không nên giả định có thể phục hồi |

Archive và delete không đồng nghĩa. Một bản archive vẫn có thể cần thiết cho kiểm toán, tái lập kết quả hoặc giải thích quyết định đã đưa ra trong quá khứ.

## 2. Xác định report nào thực sự hết hiệu lực

### 2.1. Không dùng lượt xem làm tiêu chí duy nhất

Report không được xem gần đây có thể là:
- Báo cáo chốt tháng/quý/năm.
- Báo cáo kiểm toán chỉ mở khi có yêu cầu.
- Báo cáo phục vụ tình huống sự cố.
- Báo cáo được hệ thống nhúng truy vấn.
- Báo cáo được lịch gửi tự động xuất ra email.
- Báo cáo mùa vụ chỉ dùng trong một khoảng thời gian.

Ngược lại, report có nhiều lượt xem có thể chỉ là bản sao của một report chuẩn và đang gây nhầm lẫn.

### 2.2. Các tín hiệu cần kết hợp

| Tín hiệu | Điều cần kiểm tra |
|---|---|
| Last viewed | Lần cuối người dùng mở report |
| View count | Số lượt xem trong một khoảng thời gian |
| Unique viewers | Số người dùng thực tế |
| Scheduled deliveries | Có lịch gửi hoặc subscription không |
| Embedded/API usage | Có ứng dụng hoặc portal sử dụng không |
| Favorites/bookmarks | Có được người dùng đánh dấu không |
| Owner activity | Owner còn hoạt động và chịu trách nhiệm không |
| Last updated | Nội dung đã lâu không được sửa |
| Data freshness | Nguồn có còn cập nhật không |
| Dependencies | Có report, model, tile hoặc app khác phụ thuộc không |
| Business calendar | Có dùng vào kỳ đặc biệt không |
| Legal/retention | Có nghĩa vụ lưu trữ không |

### 2.3. Chọn khoảng thời gian đánh giá

Không áp một khoảng 30 hoặc 90 ngày cho mọi báo cáo.

Ví dụ:
- Dashboard vận hành hàng ngày: xem xét 30–60 ngày không có người dùng.
- Báo cáo tháng: kiểm tra tối thiểu 3–6 chu kỳ báo cáo.
- Báo cáo quý: kiểm tra ít nhất 4 quý.
- Báo cáo năm: phải xem lịch sử nhiều năm hoặc hỏi business owner.
- Báo cáo kiểm toán: theo retention policy, không dùng view count để quyết định xóa.

Khoảng thời gian này là gợi ý vận hành. Tổ chức phải xác định theo chu kỳ nghiệp vụ và yêu cầu lưu trữ.

### 2.4. Dùng usage metrics đúng cách

Usage metrics giúp xác định nội dung được truy cập, nhưng cần hiểu giới hạn:
- Dữ liệu có thể có độ trễ.
- Một số lượt xem từ embed hoặc API không được tính trong cùng báo cáo usage.
- Các nền tảng có cửa sổ lưu trữ khác nhau.
- Quyền truy cập usage report có thể bị giới hạn.
- Một report không xuất hiện trong usage report chưa chắc là không tồn tại hoặc không có consumer.

Kết hợp usage metrics với audit log, subscription list, app inventory, web analytics, query history và xác nhận của business owner.

## 3. Lập inventory nội dung

### 3.1. Danh mục asset

Inventory nên gồm các loại:
- Dashboard.
- Report.
- Workbook.
- Look hoặc saved query.
- Semantic model/dataset.
- Data source.
- Extract.
- Dataflow hoặc transformation.
- Scheduled delivery/subscription.
- Embedded report.
- App, portal hoặc link phân phối.
- Excel workbook được lưu ở SharePoint/Drive hoặc thư mục dùng chung.

Không chỉ kiểm kê dashboard. Một report có thể còn được dùng gián tiếp thông qua model, embed, schedule hoặc workbook khác.

### 3.2. Trường thông tin inventory

| Trường | Nội dung |
|---|---|
| Asset ID | ID ổn định của nội dung |
| Asset name | Tên report/dashboard/workbook |
| Platform | Power BI, Tableau, Looker, Looker Studio, Excel |
| Workspace/project/folder | Vị trí |
| Canonical status | Chuẩn, bản sao, thử nghiệm, deprecated |
| Business purpose | Mục đích sử dụng |
| KPI/metric owner | Người duyệt định nghĩa |
| Asset owner | Người chịu trách nhiệm nội dung |
| Data owner | Người chịu trách nhiệm nguồn |
| Audience | Nhóm người dùng |
| Last viewed | Thời điểm truy cập cuối |
| Usage window | Khoảng dữ liệu usage |
| Last refresh | Lần cập nhật gần nhất |
| Schedule/subscription | Lịch gửi và owner |
| Dependencies | Model, data source, tile, embed, API |
| Sensitivity | Phân loại dữ liệu |
| Retention class | Nhóm thời hạn lưu trữ |
| Decision | Keep, merge, deprecate, archive, delete |
| Approver | Người phê duyệt |
| Retirement date | Ngày dự kiến thu hồi |

### 3.3. Inventory một ví dụ

| Asset | Lượt xem 90 ngày | Lịch gửi | Consumer | Nhận định ban đầu |
|---|---:|---|---|---|
| Sales Overview – v1 | 120 | Có | Ban điều hành | Đang hoạt động |
| Sales Overview – Copy | 8 | Không | Nhóm thử nghiệm | Ứng viên hợp nhất |
| Regional Sales – 2024 | 0 | Không | Không rõ | Cần xác nhận kỳ lưu trữ |
| Sales KPI – Monthly | 24 | Có | Tài chính | Có thể là report chuyên biệt |
| Sales Overview – Embedded | Không đủ dữ liệu | Không | Portal nội bộ | Không được kết luận là không dùng |

Bảng là dữ liệu giả định để thực hành. “Lượt xem 0” chỉ là tín hiệu để điều tra, không phải lệnh xóa.

### 3.4. Đối chiếu asset ID, không chỉ tên

Tên report có thể giống nhau nhưng asset ID khác. Tên có thể được đổi, copy hoặc tái sử dụng.

Khi so sánh, lưu:
- Asset ID/URL.
- Workspace/project.
- Owner.
- Model/data source ID.
- Ngày tạo và ngày cập nhật.
- Phiên bản hoặc commit nếu có.

Điều này tránh nhầm hai asset có tên giống nhau hoặc xóa nhầm bản production.

## 4. Phân biệt báo cáo trùng lặp và báo cáo tương tự

### 4.1. Exact duplicate

Hai report có cùng:
- Nội dung và cấu trúc.
- KPI và công thức.
- Filter mặc định.
- Phạm vi dữ liệu.
- Audience.
- Lịch cập nhật.

Có thể khác tên, folder hoặc owner do copy.

Exact duplicate thường là ứng viên hợp nhất rõ nhất, nhưng vẫn phải kiểm tra schedule, embed và quyền.

### 4.2. Functional duplicate

Hai report có layout khác nhau nhưng trả lời cùng một câu hỏi kinh doanh và cung cấp cùng KPI.

Ví dụ:
- Sales Overview v1 có scorecard doanh thu, doanh thu theo tháng và khu vực.
- Executive Sales Snapshot có cùng KPI nhưng layout gọn hơn.

Có thể hợp nhất nếu người dùng thống nhất phiên bản chuẩn và report thay thế giữ đủ chức năng cần thiết.

### 4.3. Similar but not duplicate

Hai report cùng chủ đề nhưng phục vụ quyết định khác nhau.

Ví dụ:
- Sales Overview đo doanh thu ghi nhận.
- Sales Operations đo số đơn, trạng thái giao hàng và backlog.
- Finance Revenue Reconciliation đối soát doanh thu với sổ cái.

Không gộp chỉ vì cùng tên “Sales”. Các report có grain, audience, định nghĩa hoặc mục tiêu khác nhau cần được giữ riêng hoặc liên kết với nhau.

### 4.4. Development, test và production

Các bản theo môi trường không nhất thiết là duplicate:
- Development dùng để thử logic.
- Test/UAT dùng để xác nhận với người dùng.
- Production phục vụ hoạt động chính thức.

Không xóa bản test khi còn UAT hoặc sign-off chưa hoàn tất. Không đưa bản development vào danh mục report chính thức.

### 4.5. Các tiêu chí so sánh

| Tiêu chí | Câu hỏi |
|---|---|
| Business question | Hai report có hỗ trợ cùng quyết định không? |
| Metric definition | Công thức và định nghĩa KPI có giống nhau không? |
| Grain | Mức chi tiết có giống nhau không? |
| Date logic | Timezone, date basis, fiscal calendar có giống không? |
| Filters | Filter mặc định và điều kiện loại trừ có giống không? |
| Data source | Nguồn và refresh cadence có giống không? |
| Security | Row-level security và quyền xem có giống không? |
| Audience | Nhóm người dùng có giống không? |
| Delivery | Schedule, subscription, embed có khác không? |
| Ownership | Có owner chịu trách nhiệm cho cả hai không? |

### 4.6. Ma trận quyết định

| Kết quả so sánh | Hướng xử lý |
|---|---|
| Giống hoàn toàn, một bản ít dùng | Chọn canonical, chuyển consumer rồi retire bản sao |
| Cùng KPI nhưng khác layout | Chọn layout chuẩn hoặc duy trì view theo audience |
| Khác định nghĩa KPI | Giữ riêng, làm rõ tên và glossary |
| Khác grain | Giữ riêng hoặc xây report drill-down/summary rõ ràng |
| Khác quyền dữ liệu | Không gộp trước khi review security |
| Bản test đã hết hạn | Xác nhận sign-off rồi xóa theo policy |
| Không rõ owner/consumer | Đưa vào review queue, không xóa ngay |

## 5. Chọn canonical report

### 5.1. Canonical report là gì?

Canonical report là phiên bản chuẩn được tổ chức công nhận cho một mục đích nghiệp vụ cụ thể.

Một canonical report cần:
- Có business purpose rõ.
- Có metric owner.
- Có report owner.
- Dùng định nghĩa KPI được phê duyệt.
- Có data source và freshness được kiểm soát.
- Có quyền truy cập phù hợp.
- Có lịch cập nhật và delivery nếu cần.
- Có tài liệu mô tả và đường dẫn chính thức.

Không phải report nhiều lượt xem nhất tự động là canonical.

### 5.2. Tiêu chí chọn bản chuẩn

Ưu tiên report:
1. Định nghĩa KPI đúng và được owner phê duyệt.
2. Dữ liệu mới và có SLA phù hợp.
3. Có lineage rõ.
4. Có owner đang hoạt động.
5. Có security đúng.
6. Có khả năng đáp ứng audience.
7. Có lịch refresh và delivery được giám sát.
8. Có nội dung và UX đủ đáp ứng nghiệp vụ.
9. Dễ bảo trì và không phụ thuộc tài khoản cá nhân.
10. Có lịch sử thay đổi hoặc phiên bản.

### 5.3. Không hợp nhất bằng cách copy dashboard rồi đổi tên

Copy có thể:
- Tạo thêm semantic model hoặc data source.
- Tách lịch refresh.
- Tạo credentials khác.
- Làm mất liên kết với Look hoặc data source dùng chung.
- Sinh thêm subscription hoặc quyền riêng.
- Tạo thêm bản sao không có owner.

Nên chọn một asset làm canonical, sau đó chuyển nội dung và consumer có kiểm soát.

### 5.4. Đánh dấu canonical

Thông tin nên xuất hiện ở:
- Title hoặc description.
- Folder/project/workspace chính thức.
- Catalog hoặc report registry.
- Portal nội bộ.
- Link phân phối trong email và tài liệu hướng dẫn.

Ví dụ mô tả:

**Official report – Sales Overview**

Owner: Sales Analytics  
Metric owner: Finance BI  
Data cutoff: 06:00 ICT mỗi ngày làm việc  
Refresh: Sau khi sales mart hoàn tất  
Audience: Sales leadership  
Replaces: Sales Overview – Copy, Executive Sales Snapshot v1

## 6. Lập kế hoạch hợp nhất báo cáo trùng lặp

### 6.1. Trước khi hợp nhất

Lập bảng so sánh:
- KPI và công thức.
- Dimensions và filters.
- Grain.
- Date range.
- Security.
- Data source.
- Refresh schedule.
- Report pages/tabs.
- Subscription và recipients.
- Embed/API references.
- Owner và người dùng.
- Links trong tài liệu hoặc portal.

### 6.2. Xác định phần cần giữ

Có thể:
- Giữ toàn bộ trang từ canonical.
- Chuyển một visual hữu ích từ bản sao.
- Tạo tab riêng cho audience khác.
- Chuyển filter thành control chung.
- Tách dashboard điều hành và dashboard chi tiết nếu mục đích khác nhau.
- Giữ report đối soát riêng nếu định nghĩa KPI khác.

Không gom tất cả biểu đồ vào một dashboard lớn chỉ để giảm số lượng report. Một dashboard quá tải có thể khó dùng và tăng thời gian tải.

### 6.3. Xác nhận KPI trước khi chuyển

Ví dụ hai report có measure Revenue:
- Report A loại đơn hủy.
- Report B tính tất cả đơn đã tạo.
- Cùng tên Revenue nhưng kết quả khác.

Trước khi hợp nhất:
1. Xác định metric owner.
2. Chọn định nghĩa chuẩn.
3. Đặt tên rõ cho metric khác biệt nếu cần.
4. Đối soát dữ liệu.
5. Cập nhật glossary.
6. Thông báo người dùng về thay đổi.

Không âm thầm thay định nghĩa KPI trong quá trình dedup.

### 6.4. Chuyển consumer

Khi canonical report đã sẵn sàng:
- Cập nhật link trên portal.
- Cập nhật tài liệu hướng dẫn.
- Chuyển subscription và lịch gửi.
- Cập nhật embedded URL hoặc app configuration.
- Cập nhật bookmarks/favorites nếu có thể.
- Thông báo owner của downstream report.
- Chạy thử bằng tài khoản người dùng đại diện.

### 6.5. Giai đoạn chạy song song

Với report quan trọng, có thể duy trì hai phiên bản trong thời gian ngắn:
- Canonical mới là phiên bản khuyến nghị.
- Bản cũ được đánh dấu Deprecated.
- Hai bản được đối soát trong một số chu kỳ.
- Người dùng được thông báo ngày dừng bản cũ.

Không kéo dài chạy song song vô thời hạn vì sẽ duy trì chi phí và gây nhầm lẫn.

## 7. Quy trình deprecate và archive

### 7.1. Trạng thái quản trị

Có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Active | Đang được sử dụng chính thức | Có owner, SLA và hỗ trợ |
| Review | Đang xem xét usage/dependency | Chưa thay đổi quyền |
| Deprecated | Đã có bản thay thế, không khuyến nghị dùng mới | Hiển thị thông báo và ngày dừng |
| Archived | Lưu để tham chiếu/kiểm toán | Hạn chế sửa và phân phối |
| Pending deletion | Đã duyệt xóa, đang trong retention window | Chỉ owner/admin quản lý |
| Deleted | Đã xóa theo policy | Ghi audit record |

### 7.2. Thông báo deprecation

Thông báo cần nêu:
- Tên và link report cũ.
- Lý do ngừng.
- Link canonical report thay thế.
- Khác biệt KPI hoặc filter nếu có.
- Ngày bắt đầu deprecation.
- Ngày ngừng refresh/delivery.
- Ngày chuyển archive hoặc xóa.
- Owner liên hệ.

Ví dụ:

~~~text
DEPRECATED – Sales Overview v1

Report này được thay thế bởi Official Sales Overview.
Từ ngày 15/01, không tạo bookmark hoặc subscription mới cho phiên bản cũ.
Lịch gửi cũ sẽ dừng sau ngày 31/01.
Sử dụng report chuẩn tại đường dẫn được cung cấp trong portal.
Nếu cần dữ liệu lịch sử hoặc phát hiện chênh lệch, liên hệ Sales Analytics.
~~~

Ngày trong ví dụ chỉ mang tính minh họa.

### 7.3. Thời gian chuyển đổi

Đặt thời gian phù hợp:
- Report hàng ngày: có thể cần một hoặc hai chu kỳ xác nhận.
- Báo cáo tuần: ít nhất một vài kỳ.
- Báo cáo tháng: chờ hoàn tất một hoặc hai kỳ đóng sổ.
- Báo cáo quý/năm: có thể cần chờ hết chu kỳ nghiệp vụ.
- Report nhúng: cần lịch phát hành ứng dụng và phối hợp đội sản phẩm.

### 7.4. Archive package

Trước khi archive, lưu:
- File export hoặc bản snapshot theo khả năng nền tảng.
- Asset ID và URL.
- Title/description.
- Owner và ngày archive.
- Metric definitions.
- Data source và model references.
- Filter mặc định.
- Lịch refresh/delivery đã dừng.
- Permissions và audience.
- Usage summary.
- Approval/ticket.
- Link report thay thế.

Nếu cần tái lập kết quả lịch sử, lưu thêm dữ liệu snapshot hoặc tham chiếu nguồn theo chính sách lưu trữ. Chỉ lưu file dashboard có thể không đủ để tái tạo số liệu nếu nguồn đã thay đổi.

### 7.5. Archive không thay thế retention policy

Một report đã archive vẫn có thể chứa dữ liệu nhạy cảm. Cần:
- Hạn chế quyền xem.
- Không chia sẻ công khai.
- Xác định thời hạn lưu.
- Xác định người có quyền phục hồi.
- Xử lý dữ liệu cá nhân theo chính sách.
- Xóa khi hết retention và không còn legal hold.

## 8. Kiểm tra dependency trước khi thu hồi

### 8.1. Các dependency thường bị bỏ sót

Một report có thể được dùng bởi:
- Scheduled email hoặc file delivery.
- Subscription.
- Alert.
- Dashboard tile.
- Look-linked tile.
- Embedded dashboard trong portal.
- API client.
- Mobile app.
- Power BI app.
- Tableau collection hoặc view.
- Excel workbook kết nối semantic model.
- Tài liệu nội bộ chứa link.
- Workflow tự động tải PDF/CSV.
- User bookmark hoặc favorite.

### 8.2. Kiểm tra lịch gửi

Trước khi retire:
1. Liệt kê mọi schedule/subscription.
2. Xác định owner và recipients.
3. Xác nhận người nhận đã có link thay thế.
4. Chuyển lịch sang canonical nếu có thể.
5. Chạy thử delivery.
6. Dừng schedule cũ.
7. Xác nhận trạng thái Disabled/Removed.

Không xóa report trước khi biết lịch gửi nào sẽ bị mất.

### 8.3. Kiểm tra semantic model và data source

Phân biệt:
- Report phụ thuộc semantic model.
- Nhiều report dùng chung một semantic model.
- Report có embedded data source.
- Report dùng reusable data source.
- Extract hoặc dataflow được dùng bởi nhiều workbook/report.

Không xóa model hoặc data source chỉ vì một report đã hết hiệu lực.

### 8.4. Kiểm tra quyền và chia sẻ

Lập danh sách:
- User/group được share trực tiếp.
- Workspace/project permissions.
- Public link hoặc publish-to-web.
- Embed credentials.
- Service principal hoặc API account.
- Guest/external user.
- Owner và credential owner.

Khi thu hồi, cần bỏ quyền cũ đúng phạm vi. Không xóa người dùng khỏi workspace nếu họ còn cần các asset khác.

### 8.5. Kiểm tra downstream trước khi xóa nguồn

Ví dụ semantic model Sales dùng bởi:
- Sales Overview.
- Regional Sales.
- Finance Reconciliation.
- Excel Forecast workbook.
- Embedded portal.

Xóa model để loại bỏ Sales Overview cũ có thể làm hỏng toàn bộ consumer còn lại. Chỉ retire report riêng nếu model vẫn còn được sử dụng.

## 9. Thu hồi theo nền tảng Power BI

### 9.1. Phân biệt report và semantic model

Power BI tách report khỏi semantic model:
- Xóa report không tự động xóa semantic model.
- Dashboard tiles được pin từ report có thể vẫn còn.
- Xóa semantic model có thể xóa các report và dashboard tiles dùng model đó.

Vì vậy, cần xác định chính xác asset type trước khi chọn Delete.

### 9.2. Dùng usage metrics

Usage metrics có thể giúp:
- Xem lượt xem và người dùng.
- Xác định report ít được truy cập.
- So sánh các report cùng workspace.
- Tìm nội dung cần owner xác nhận.

Lưu ý:
- Dữ liệu usage có độ trễ.
- Cửa sổ sử dụng thường tập trung vào 90 ngày gần nhất.
- Embedded content có thể không được phản ánh đầy đủ.
- Usage metrics không thay thế audit log hoặc xác nhận business owner.

### 9.3. Quy trình retire report

1. Mở workspace.
2. Kiểm tra report và semantic model riêng biệt.
3. Xem usage metrics.
4. Kiểm tra lineage view và downstream consumers.
5. Kiểm tra subscriptions, app, embed và quyền.
6. Chọn canonical report.
7. Chuyển consumers.
8. Thông báo deprecated.
9. Dừng subscription cũ.
10. Export hoặc lưu bản cần thiết.
11. Xin approval.
12. Xóa report khi đủ điều kiện.

### 9.4. Xóa dashboard/report/model

Trong Power BI Service, thao tác Delete có thể khác nhau về tác động theo asset:
- Xóa dashboard không xóa semantic model hoặc các report liên quan.
- Xóa report không xóa semantic model.
- Xóa semantic model có thể xóa các report và dashboard tiles phụ thuộc.
- Xóa workbook có thể ảnh hưởng report và dashboard tiles dùng workbook.

Đọc lại thông báo xác nhận và kiểm tra dependencies trước khi xóa semantic model.

Gỡ một app khỏi danh sách Apps của cá nhân chỉ loại app khỏi danh sách của người đó; không xóa app khỏi workspace và không gỡ app của các thành viên khác. Nếu mục tiêu là ngừng phân phối app cho toàn tổ chức, cần người có quyền quản trị workspace xử lý app tại workspace và thông báo người dùng.

### 9.5. Restore và retention

Không giả định mọi Power BI workspace đều có cùng một thùng rác cho mọi loại asset. Với Microsoft Fabric workspace recycle bin, khả năng phục hồi phụ thuộc item type, tenant setting và retention period được cấu hình. Một số loại item hoặc môi trường có giới hạn khác.

Nếu cần phục hồi:
- Kiểm tra workspace recycle bin có bật không.
- Kiểm tra loại item được hỗ trợ.
- Kiểm tra thời hạn lưu.
- Kiểm tra quyền restore.
- Xác nhận dependencies và permissions sau khi restore.

## 10. Thu hồi theo nền tảng Tableau

### 10.1. Inventory workbook và data source

Kiểm tra:
- Workbook.
- Published data source.
- Extract.
- Tableau Prep flow.
- Project.
- View và custom view.
- Subscription.
- Data-driven alert.
- Extract refresh schedule.
- Owner và permissions.

Không xóa project khi chưa kiểm kê nội dung bên trong.

### 10.2. Revision history

Tableau Cloud/Server có revision history cho workbook và data source nếu tính năng và quyền cho phép.

Trước khi retire:
- Xác định revision cuối cùng có ý nghĩa.
- Preview hoặc download revision cần giữ.
- Ghi chú thay đổi.
- Kiểm tra data connection và credentials nếu cần restore.
- Không nhầm revision history với backup toàn bộ site.

Revision của data source có thể không chứa extract tại thời điểm lịch sử đó; cần xử lý riêng nếu phải khôi phục extract.

### 10.3. Recycle Bin

Khi Recycle Bin được bật, Tableau Cloud/Server có thể giữ tạm workbook, data source, project và một số flow để restore.

Lưu ý quan trọng:
- Admin phải bật và cấu hình thời hạn lưu.
- Thời hạn lưu có thể chọn 1, 7 hoặc 30 ngày; hết thời hạn, nội dung được xóa vĩnh viễn.
- Restore có thể không khôi phục custom views, subscriptions, alerts, permissions, tags, favorites, comments và extract refresh schedules.
- Nội dung trong Recycle Bin vẫn có thể chiếm dung lượng.
- Tắt Recycle Bin có thể xóa vĩnh viễn nội dung đang nằm trong đó.

Sau khi restore, nội dung nhận permissions mặc định của project đích, không tự khôi phục permission cũ. Kiểm tra lại permissions, subscriptions và refresh schedules trước khi xác nhận report hoạt động.

### 10.4. Quy trình retire workbook

1. Kiểm tra workbook và published data source.
2. Kiểm tra project hierarchy.
3. Kiểm tra view, custom view, subscription và alert.
4. Kiểm tra extract schedule.
5. Xác định workbook thay thế.
6. Chuyển người dùng và subscription.
7. Archive revision hoặc bản tải xuống nếu được phép.
8. Move/Delete theo policy.
9. Xác nhận nội dung vào Recycle Bin nếu tính năng bật.
10. Kiểm tra restore window và approval trước permanent delete.

## 11. Thu hồi theo nền tảng Looker

### 11.1. Unused content

Looker có khu vực Unused content cho dashboards và Looks chưa được xem trong một khoảng thời gian, mặc định có thể là 90 ngày và có thể cấu hình khoảng khác.

Đây là danh sách để review, không phải danh sách tự động được phép xóa. Report có thể được dùng theo chu kỳ quý/năm hoặc thông qua một đường truy cập không phản ánh đầy đủ trong usage data.

### 11.2. System Activity

System Activity có thể cung cấp:
- Content Usage.
- Lượt xem, favorite, schedule và embed.
- Lịch sử query.
- Người tạo và người truy cập trong phạm vi dữ liệu được hỗ trợ.
- Nội dung saved Looks và dashboards.

Dữ liệu System Activity có giới hạn retention và granularity. Dùng nó như một nguồn bằng chứng bổ sung, không thay thế audit/compliance records của tổ chức.

### 11.3. Trash

Looker có Trash folder cho nội dung bị soft-delete:
- Admin có thể xem Trash.
- Admin có thể restore hoặc permanently delete.
- Nội dung trong Trash không tự hết hạn theo cơ chế mặc định được tài liệu mô tả.
- Permanent delete không thể undo.
- Schedules và alerts liên quan có thể bị xóa hoặc chuyển Disabled sau khi query tiếp theo chạy.

### 11.4. Look-linked tile

Nếu xóa Look đang làm nguồn cho Look-linked dashboard tile, tile có thể trả về lỗi Element not found.

Trước khi xóa Look:
- Kiểm tra Look có được dùng trong dashboard khác không.
- Kiểm tra có schedule delivery không.
- Kiểm tra favorite/public status.
- Cân nhắc chuyển Look-linked tile thành query tile.
- Chỉ xóa Look khi đã xác nhận không còn consumer.

Looker có thể chỉ đề xuất xóa các Look đáp ứng điều kiện an toàn như không được schedule, không dùng ở dashboard khác, không favorite và không public. Reviewer vẫn cần kiểm tra danh sách trước khi xác nhận.

### 11.5. Quy trình retire Look/dashboard

1. Kiểm tra Content Activity và usage.
2. Xác định owner và folder.
3. Kiểm tra Looks, dashboards và LookML dashboards.
4. Kiểm tra schedules, alerts và public content.
5. Kiểm tra Look-linked tiles.
6. Chuyển dashboard sang canonical.
7. Chuyển hoặc dừng schedules.
8. Move to Trash.
9. Theo dõi trong giai đoạn retention nội bộ.
10. Admin quyết định restore hoặc permanently delete.

Không xóa cả folder Shared hoặc folder cha khi chưa đánh giá nội dung con. Xóa folder có thể ảnh hưởng nhiều dashboards và Looks cùng lúc.

## 12. Thu hồi theo nền tảng Looker Studio

### 12.1. Kiểm kê report và data source

Looker Studio có các asset:
- Reports.
- Data Sources.
- Explorer.
- Data credentials.
- Extracted data sources.
- Shared reports và links.

Một report có thể dùng embedded data source hoặc reusable data source. Xóa report không nhất thiết có nghĩa data source dùng chung cũng cần xóa.

### 12.2. Remove và Trash

Khi remove report hoặc data source:
- Asset có thể được chuyển vào Trash.
- Có thể khôi phục trong giai đoạn còn ở Trash theo cơ chế nền tảng.
- Delete forever là thao tác riêng và có tính vĩnh viễn.

Trước khi remove reusable data source:
- Kiểm tra report khác đang dùng.
- Kiểm tra credential owner.
- Kiểm tra extract schedule hoặc nguồn upload.
- Chuyển consumer sang data source chuẩn.

### 12.3. Ownership và chia sẻ

Nếu report do một cá nhân sở hữu:
- Chuyển ownership cho owner phù hợp nếu còn cần.
- Kiểm tra data credentials và credential owner.
- Kiểm tra Viewer/Editor permissions.
- Cập nhật link phân phối.
- Không để report production phụ thuộc tài khoản nhân sự sắp rời tổ chức.

### 12.4. Xóa vĩnh viễn

Chỉ Delete forever khi:
- Đã có approval.
- Đã kiểm tra dependency.
- Đã hết thời hạn chờ.
- Không còn retention/legal hold.
- Đã lưu metadata cần thiết.
- Người dùng đã được thông báo.

## 13. Excel và file báo cáo được phân phối

### 13.1. Workbook có thể tồn tại ngoài BI platform

Báo cáo Excel có thể được:
- Gửi qua email.
- Lưu trong SharePoint/OneDrive.
- Lưu trong Google Drive.
- Đồng bộ về máy cá nhân.
- Nhúng trong quy trình Power Query.
- Dùng làm nguồn cho workbook khác.

Xóa file ở một nơi không tự động thu hồi mọi bản sao đã tải xuống hoặc đính kèm email.

### 13.2. Kiểm tra dependency

Trước khi retire workbook:
- Tìm workbook khác đang kết nối file.
- Kiểm tra Power Query connections.
- Kiểm tra PivotTable/Data Model.
- Kiểm tra macro hoặc script tham chiếu đường dẫn.
- Kiểm tra link trong email, SharePoint page và tài liệu.
- Kiểm tra quyền folder và sharing links.

### 13.3. Archive file

Có thể lưu:
- Bản workbook chỉ đọc.
- PDF snapshot nếu phù hợp.
- Data extract được phép lưu.
- Tài liệu định nghĩa KPI.
- Phiên bản file và ngày archive.
- Owner và lý do ngừng.

Nếu workbook chứa dữ liệu nhạy cảm, archive folder phải có quyền hạn chế và retention rõ ràng.

### 13.4. Thu hồi bản sao phân phối

Thông báo người dùng:
- Ngừng sử dụng file đính kèm cũ.
- Dùng link tới bản chuẩn.
- Xóa bản sao trong thư mục dùng chung nếu policy cho phép.
- Không gửi lại file snapshot cũ như dữ liệu hiện hành.
- Xác nhận các automation không còn đọc file cũ.

Không thể bảo đảm thu hồi được mọi bản sao người dùng đã tải về. Cần đánh dấu tài liệu cũ và thông báo rõ trạng thái hết hiệu lực.

## 14. Quy trình thu hồi an toàn end-to-end

### 14.1. Bước 1 – Đề xuất retirement

Ghi:
- Asset ID và link.
- Lý do retire.
- Report thay thế.
- Owner.
- Criticality.
- Ngày đề xuất.
- Người yêu cầu.

### 14.2. Bước 2 – Kiểm tra usage và dependencies

- Usage metrics.
- Audit logs.
- Schedules/subscriptions.
- Embeds/API.
- Downstream reports.
- Semantic model/data source.
- Favorites/bookmarks.
- Legal retention.
- Business calendar.

### 14.3. Bước 3 – Phê duyệt

Cần approval phù hợp:
- Report owner.
- Business/metric owner.
- Data owner nếu data source hoặc model bị tác động.
- Platform admin nếu cần xóa asset cấp nền tảng.
- Records/compliance owner nếu có yêu cầu lưu trữ.

Không để người tạo report tự xóa một asset trọng yếu mà không có xác nhận consumer.

### 14.4. Bước 4 – Chuyển sang canonical

- Xác nhận canonical report.
- Đối soát KPI.
- Cập nhật link và portal.
- Chuyển subscription.
- Chuyển embed/API.
- Thông báo người dùng.
- Chạy song song nếu cần.

### 14.5. Bước 5 – Deprecate

- Đổi title/description hoặc thêm banner.
- Ghi link thay thế.
- Ngừng nhận yêu cầu phát triển mới.
- Dừng tạo subscription mới.
- Đặt ngày dừng cụ thể.
- Ghi owner hỗ trợ.

### 14.6. Bước 6 – Archive và hạn chế quyền

- Export hoặc snapshot theo policy.
- Lưu metadata và approval.
- Dừng refresh/schedule.
- Thu hồi quyền chia sẻ không còn cần.
- Di chuyển vào archive folder/project.
- Giữ quyền cho nhóm quản trị/kiểm toán phù hợp.
- Kiểm tra người dùng không còn truy cập nhầm qua link cũ.

### 14.7. Bước 7 – Xóa theo retention policy

Trước khi xóa:
- Kiểm tra thời hạn lưu.
- Kiểm tra legal hold.
- Kiểm tra asset có được khôi phục không.
- Kiểm tra dữ liệu nguồn còn consumer.
- Kiểm tra backup/export.
- Xin approval cuối cùng.
- Ghi người thực hiện và timestamp.

### 14.8. Bước 8 – Xác minh sau retirement

- Link cũ hiển thị thông báo hoặc không còn được phân phối.
- Canonical report mở được.
- Subscription mới hoạt động.
- Dashboard tiles và embeds không lỗi.
- Semantic model/data source còn dùng không bị xóa.
- Permissions đúng.
- Archive có thể tìm thấy.
- Inventory đã cập nhật trạng thái.

## 15. Quản lý duplicate bằng naming convention và catalog

### 15.1. Naming convention

Tên report nên phản ánh:
- Business domain.
- Purpose.
- Audience hoặc granularity.
- Status nếu là bản thử nghiệm hoặc deprecated.

Ví dụ:
- Sales – Executive Overview.
- Sales – Regional Operations.
- Finance – Revenue Reconciliation.
- Sales – UAT – Margin Dashboard.
- Sales – Deprecated – Executive Overview v1.

Không dùng tên như Final, Final2, NewFinal hoặc Copy of Copy.

### 15.2. Folder/project structure

Có thể tổ chức:
- Production/Official.
- Department/Consumer.
- Development/Sandbox.
- UAT/Review.
- Archive/Read-only.
- Deprecated/Transition.

Quyền folder/project cần phản ánh vai trò. Không để mọi người đều có quyền publish vào folder Official.

### 15.3. Catalog hoặc report registry

Catalog nên lưu:
- Report ID.
- Canonical link.
- Purpose.
- KPI owner.
- Data owner.
- Refresh cadence.
- Data cutoff.
- Audience.
- Sensitivity.
- Status.
- Last reviewed.
- Replaced by.
- Retention class.

Catalog giúp người dùng tìm báo cáo chuẩn mà không phải tự so sánh nhiều dashboard.

### 15.4. Review định kỳ

Ví dụ:
- Hằng tháng: review report P1/P2, owner và refresh status.
- Hằng quý: review usage, duplicates, schedules và access.
- Hằng năm: review retention, archive và legal hold.

Lịch thực tế phụ thuộc số lượng asset và yêu cầu tổ chức.

## 16. Tình huống thực hành: hợp nhất ba báo cáo Sales

Một công ty có ba báo cáo:

| Report | Nội dung | Usage 90 ngày | Lịch gửi | Vấn đề |
|---|---|---:|---|---|
| Sales Overview v1 | Doanh thu, khu vực, category | 120 | Hằng ngày | Định nghĩa doanh thu cũ |
| Executive Sales Snapshot | Cùng KPI, layout gọn | 85 | Hằng ngày | Khác filter ngày mặc định |
| Sales Overview Copy | Gần giống v1 | 8 | Không | Không có owner rõ |

Công ty đã phê duyệt định nghĩa mới: Completed Sales chỉ tính đơn hoàn tất. Dashboard chính thức phải dùng định nghĩa mới từ tháng tới.

### 16.1. Phân tích

Không thể xóa ngay Sales Overview Copy chỉ vì usage thấp. Cần xác định:
- Có ai dùng link cũ trong tài liệu không?
- Có subscription hoặc embed không?
- Có downstream report dùng data source của nó không?
- Có report đối soát nào cần giữ định nghĩa cũ không?

### 16.2. Chọn canonical

Chọn một report làm canonical dựa trên:
- KPI mới đã được owner duyệt.
- Filter ngày thống nhất.
- Data source và refresh đã được kiểm thử.
- Có owner.
- Đáp ứng nhu cầu executive.
- Có link chính thức.

Có thể dùng Executive Sales Snapshot làm canonical nếu đáp ứng đủ tiêu chí, nhưng phải cập nhật KPI và filter trước.

### 16.3. Chuyển đổi

1. Tạo bản chuẩn với Completed Sales.
2. Đối soát với nguồn.
3. Cập nhật portal và link phân phối.
4. Chuyển subscription.
5. Thông báo ba report sẽ hợp nhất.
6. Đánh dấu v1 và Copy là Deprecated.
7. Chạy song song trong hai chu kỳ phù hợp.
8. Xác nhận không còn consumer.
9. Archive bản v1 để tra cứu định nghĩa lịch sử nếu cần.
10. Xóa Copy sau approval và retention window.

### 16.4. Kiểm tra sau hợp nhất

- Tổng Completed Sales khớp nguồn.
- Filter ngày thống nhất.
- Người dùng mở đúng canonical.
- Email gửi đúng report.
- Embed/API không còn gọi bản cũ.
- Bản cũ có thông báo thay thế.
- Semantic model vẫn phục vụ các report còn hoạt động.
- Catalog ghi trạng thái và owner mới.

## 17. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Xóa report chỉ vì 90 ngày không có view | Xóa nhầm báo cáo theo quý/năm | Xem business calendar và hỏi owner |
| Chỉ so sánh tên | Bỏ sót report trùng tên khác ID hoặc khác KPI | So sánh asset ID, metric và dependency |
| Gộp report cùng chủ đề nhưng khác định nghĩa | Người dùng hiểu sai KPI | Xác nhận metric owner và giữ report riêng nếu cần |
| Chọn bản nhiều view làm canonical tự động | Bản sai định nghĩa trở thành chuẩn | Chấm theo KPI, freshness, owner và security |
| Không kiểm tra subscription | Người dùng tiếp tục nhận report cũ | Inventory và chuyển/dừng lịch gửi |
| Không kiểm tra embed/API | Ứng dụng bị lỗi sau khi xóa | Tìm downstream references trước khi retire |
| Xóa semantic model để bỏ một report | Các report khác bị xóa hoặc lỗi | Xóa report riêng, giữ model nếu còn consumer |
| Xóa Look làm Look-linked tile lỗi | Dashboard có Element not found | Chuyển tile sang query tile hoặc giữ Look |
| Nghĩ Tableau restore khôi phục mọi metadata | Mất subscription, permission hoặc schedule | Kiểm tra và cấu hình lại sau restore |
| Nhầm revision history với backup đầy đủ | Không khôi phục được extract hoặc credentials | Lưu bản export và kiểm tra kết nối riêng |
| Nghĩ Trash tự hết hạn trên mọi nền tảng | Nội dung tồn tại lâu hoặc xóa quá sớm | Kiểm tra retention từng platform |
| Xóa folder cha | Xóa nhiều nội dung không dự kiến | Kiểm kê folder tree và approval |
| Archive nhưng để quyền public | Dữ liệu nhạy cảm vẫn bị truy cập | Review permissions và public links |
| Chuyển canonical nhưng không cập nhật portal | Người dùng tiếp tục mở bản cũ | Cập nhật mọi link phân phối |
| Không lưu approval và asset ID | Không truy vết được việc xóa | Ghi retirement record |
| Không có thời gian chuyển đổi | Người dùng bị gián đoạn | Deprecate và chạy song song phù hợp |
| Xóa CSV/Excel nguồn mà quên workbook phụ thuộc | Query hoặc workbook khác lỗi | Kiểm tra file references và Power Query |
| Không kiểm tra legal hold | Vi phạm retention | Xin xác nhận Records/Compliance trước xóa |
| Dùng usage metrics làm nguồn duy nhất | Bỏ sót embed hoặc delivery | Kết hợp audit, schedule, lineage và xác nhận owner |

## 18. Bài tập thực hành

Dùng tình huống hợp nhất ba báo cáo Sales ở mục 16.

**Câu 1.** Phân biệt exact duplicate, functional duplicate và similar but not duplicate.

**Câu 2.** Vì sao report không có view trong 90 ngày chưa chắc được phép xóa?

**Câu 3.** Nêu ít nhất tám trường cần có trong report inventory.

**Câu 4.** Vì sao cần so sánh asset ID thay vì chỉ so sánh tên?

**Câu 5.** Nêu các tiêu chí chọn canonical report.

**Câu 6.** Vì sao không nên âm thầm hợp nhất hai report có định nghĩa Revenue khác nhau?

**Câu 7.** Phân biệt deprecate, archive, Move to Trash và permanently delete.

**Câu 8.** Nêu các dependency cần kiểm tra trước khi retire report.

**Câu 9.** Trong Power BI, xóa report và xóa semantic model khác nhau thế nào?

**Câu 10.** Tableau Recycle Bin có thể không khôi phục những thành phần nào?

**Câu 11.** Looker Look-linked tile bị ảnh hưởng thế nào khi xóa Look nguồn?

**Câu 12.** Vì sao usage metrics và System Activity không nên là nguồn duy nhất để quyết định xóa?

**Câu 13.** Vì sao xóa report trong Looker Studio cần kiểm tra reusable data source riêng?

**Câu 14.** Một workbook Excel đã được gửi qua email cho nhiều người. Vì sao xóa file gốc chưa thu hồi được mọi bản sao?

**Câu 15.** Nêu các bước deprecation trước khi xóa vĩnh viễn.

**Câu 16.** Khi nào cần giữ archive thay vì xóa?

**Câu 17.** Xây dựng checklist xác minh sau khi hợp nhất ba báo cáo Sales.

### Gợi ý tự đối chiếu

1. Exact duplicate giống nội dung; functional duplicate hỗ trợ cùng quyết định; similar report cùng chủ đề nhưng khác purpose/KPI/grain/audience.
2. Report có thể theo chu kỳ quý/năm, audit hoặc embed không được usage metric ghi nhận đầy đủ.
3. Asset ID, name, owner, purpose, audience, usage, last refresh, schedule, dependencies, retention, sensitivity, approver.
4. Tên có thể trùng hoặc thay đổi; asset ID giúp phân biệt nội dung thực tế.
5. Định nghĩa KPI, freshness, lineage, owner, security, audience, schedule và khả năng bảo trì.
6. Vì người dùng có thể nhận số liệu khác nhau dưới cùng một tên KPI.
7. Deprecate là thông báo ngừng hỗ trợ; archive là lưu bản tham chiếu; Trash/Recycle Bin là xóa mềm; permanently delete là xóa vĩnh viễn.
8. Schedule, subscription, alert, embed, API, dashboard tile, semantic model, data source, workbook và quyền.
9. Xóa report không xóa model; xóa model có thể xóa report/dashboard tiles phụ thuộc.
10. Custom views, subscriptions, alerts, permissions, tags, favorites, comments, refresh schedules và một số metadata.
11. Look-linked tile có thể báo Element not found.
12. Có độ trễ, giới hạn retention và không bao phủ mọi embed/API/delivery.
13. Reusable source có thể được nhiều report dùng; xóa nguồn sẽ ảnh hưởng consumer còn lại.
14. Bản sao đã tải xuống hoặc đính kèm email nằm ngoài quyền kiểm soát file gốc.
15. Inventory, impact analysis, approval, chọn canonical, chuyển consumer, deprecate, archive, retention, final approval, delete và verify.
16. Khi có nghĩa vụ kiểm toán, pháp lý, báo cáo chốt kỳ, khả năng tái lập hoặc yêu cầu điều tra.
17. Đối soát KPI, link, subscriptions, embed/API, permissions, semantic model, canonical catalog và thông báo bản cũ.

### Checklist nghiệm thu thu hồi nội dung và xử lý duplicate

- [ ] Asset ID và link chính xác đã được ghi.
- [ ] Business purpose và owner đã xác nhận.
- [ ] Usage metrics và audit evidence đã được kiểm tra.
- [ ] Đã xem xét chu kỳ tháng/quý/năm.
- [ ] Đã kiểm tra embedded/API consumers.
- [ ] Đã kiểm tra schedules, subscriptions và alerts.
- [ ] Đã so sánh KPI, grain, filter, timezone và data freshness.
- [ ] Canonical report đã được phê duyệt.
- [ ] Metric owner đã xác nhận định nghĩa.
- [ ] Link portal và tài liệu đã được cập nhật.
- [ ] Người dùng đã được thông báo.
- [ ] Có giai đoạn deprecation/chạy song song nếu cần.
- [ ] Data source/semantic model dependencies đã được kiểm tra.
- [ ] Quyền chia sẻ và public links đã được review.
- [ ] Archive snapshot và metadata đã được lưu theo policy.
- [ ] Legal hold và retention class đã được xác nhận.
- [ ] Approval xóa vĩnh viễn đã được ghi nhận.
- [ ] Đã chọn đúng asset type khi xóa.
- [ ] Đã kiểm tra Trash/Recycle Bin và khả năng restore.
- [ ] Sau restore thử nghiệm, permissions/schedules đã được xác minh.
- [ ] Canonical report và delivery vẫn hoạt động.
- [ ] Inventory/catalog đã cập nhật trạng thái cuối.
- [ ] Có retirement record, người thực hiện và timestamp.

## 19. Tài liệu tham khảo chính thức

- [Microsoft Learn — Delete a dashboard, report, workbook, or semantic model in Power BI](https://learn.microsoft.com/en-us/power-bi/create-reports/service-delete): phân biệt tác động khi xóa report, dashboard, workbook và semantic model.
- [Microsoft Learn — Monitor report usage metrics](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-usage-metrics): lượt xem, cửa sổ usage, giới hạn và độ trễ.
- [Microsoft Learn — Workspace recycle bin](https://learn.microsoft.com/en-us/fabric/fundamentals/workspaces): điều kiện phục hồi item trong Microsoft Fabric workspace recycle bin.
- [Tableau Help — Recycle Bin](https://help.tableau.com/current/online/en-us/recycle_bin.htm): restore, retention và các metadata không được khôi phục.
- [Tableau Help — Work with Content Revisions](https://help.tableau.com/current/pro/desktop/en-us/qs_revision_history.htm): revision history và restore workbook/data source.
- [Tableau Help — Manage Web Content](https://help.tableau.com/current/pro/desktop/en-us/qs_content_page.htm): quản lý và xóa nội dung trên site.
- [Google Cloud — Deleted and unused content for admins](https://docs.cloud.google.com/looker/docs/admin-spaces): Unused content và Trash trong Looker.
- [Google Cloud — Organizing and managing access to content](https://docs.cloud.google.com/looker/docs/organizing-spaces): move, trash, Look-linked tiles và chuyển Looks thành query tiles.
- [Google Cloud — Monitoring Looker usage with System Activity](https://docs.cloud.google.com/looker/docs/system-activity-pages): content usage và giới hạn dữ liệu System Activity.
- [Google Cloud — Delete your Looker Studio service](https://support.google.com/looker-studio/answer/7665862?hl=en): remove assets, Trash và Delete forever trong Looker Studio.

**Ghi nhớ:** Không xóa report chỉ vì ít lượt xem hoặc tên giống một report khác. Hãy so sánh KPI, grain, filter, audience và dependencies; chọn canonical report; chuyển link, schedule và consumer; thông báo deprecation; lưu archive theo retention; chỉ xóa vĩnh viễn sau approval. Luôn phân biệt report với semantic model, data source, extract và workbook nguồn. Một lần thu hồi chỉ hoàn tất khi người dùng đã chuyển sang nội dung chuẩn và các hệ thống phụ thuộc vẫn hoạt động.
