# Công bố báo cáo chính thức và phân biệt với bản thử nghiệm

## 1. Vì sao cần quy trình công bố báo cáo?

Trong một tổ chức, cùng một chủ đề có thể có nhiều dashboard:

- Bản thử nghiệm của analyst đang kiểm tra công thức.
- Bản demo dùng dữ liệu giả lập để xin ý kiến.
- Bản UAT để phòng ban xác nhận số liệu.
- Bản đã được KPI owner và BI review.
- Bản chính thức được phân phối cho người dùng.
- Bản cũ vẫn còn trong bookmark hoặc email đã gửi.

Nếu không phân biệt các trạng thái này, người dùng có thể ra quyết định từ một bản chưa được kiểm tra, không biết dashboard nào là nguồn tham chiếu chính thức, hoặc tiếp tục dùng bản cũ sau khi chỉ số đã thay đổi.

Công bố báo cáo là một quy trình quản trị nội dung và dữ liệu. Nó gồm xác nhận định nghĩa KPI, kiểm thử số liệu, phê duyệt, phân quyền, phát hành, thông báo, theo dõi sử dụng và quản lý vòng đời.

Bài thuộc chương **Phân phối báo cáo** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt Prototype, Draft, UAT, Approved, Published và Certified.
2. Thiết kế vòng đời từ phát triển đến công bố báo cáo.
3. Xác định vai trò của report owner, KPI owner, reviewer, publisher và consumer.
4. Đặt tiêu chí nghiệm thu trước khi phát hành.
5. Tách môi trường Development, Test và Production.
6. Quản lý version, release note, change log và ngày hiệu lực.
7. Phân quyền người xem, người chỉnh sửa và người quản trị.
8. Kiểm tra Row-Level Security trước khi phân phối.
9. Công bố báo cáo qua Power BI app, Tableau project, Looker Production Mode, Looker Studio và Excel/SharePoint.
10. Phân biệt publish với endorsement hoặc certification.
11. Quản lý link, subscription, export và bản sao ngoại tuyến.
12. Thu hồi, thay thế hoặc rollback phiên bản cũ.
13. Thiết lập danh mục báo cáo chính thức để người dùng tìm đúng nội dung.

## 2. Phân biệt bản thử nghiệm và báo cáo chính thức

Một tên file có chữ FINAL không chứng minh báo cáo đã được phê duyệt. Trạng thái cần được xác định bằng quy trình và bằng chứng.

| Trạng thái | Ý nghĩa | Đối tượng sử dụng |
|---|---|---|
| Prototype | Bản khám phá ý tưởng, bố cục hoặc dữ liệu mẫu. | Analyst và nhóm thiết kế. |
| Draft | Bản đang phát triển, có thể thay đổi thường xuyên. | Nhóm BI và người được mời review. |
| UAT | Bản đưa cho người dùng nghiệp vụ kiểm thử và xác nhận. | KPI owner, key users, đại diện phòng ban. |
| Approved | Nội dung đã được người có thẩm quyền phê duyệt. | Người phát hành và nhóm vận hành. |
| Published | Phiên bản đã được đưa tới nhóm người dùng mục tiêu. | Người tiêu thụ báo cáo. |
| Certified | Nội dung hoặc tài sản dữ liệu đã qua quy trình chứng nhận theo cơ chế nền tảng hoặc quy định tổ chức. | Người dùng cần tìm nội dung đáng tin cậy. |
| Deprecated | Nội dung đã ngừng khuyến nghị sử dụng, có hướng dẫn thay thế. | Người đang dùng liên kết hoặc báo cáo cũ. |
| Retired | Nội dung đã ngừng phục vụ và được lưu trữ hoặc xóa theo chính sách. | Owner và quản trị viên. |

Không phải mọi nền tảng đều có đầy đủ các trạng thái này. Chúng là ngôn ngữ quản trị chung của tổ chức; mỗi sản phẩm có thể cung cấp một phần chức năng tương ứng.

### 2.1. Publish không đồng nghĩa với approve

Một người có quyền bấm Publish có thể phát hành một dashboard. Hành động kỹ thuật này không tự chứng minh:

- KPI đã được Finance hoặc chủ nghiệp vụ phê duyệt.
- Dữ liệu đã được đối soát.
- Quyền người xem đã được kiểm tra.
- Nội dung đáp ứng yêu cầu bảo mật.
- Dashboard có owner và ngày review tiếp theo.

Do đó, quy trình tổ chức cần tách quyền phát triển, quyền phê duyệt và quyền phát hành khi mức độ quan trọng của báo cáo yêu cầu.

### 2.2. Certified không đồng nghĩa với Published

Published trả lời câu hỏi: nội dung đã được đưa tới người dùng chưa?

Certified trả lời câu hỏi: nội dung hoặc dữ liệu đã được một người có thẩm quyền kiểm tra và xác nhận đáng tin cậy chưa?

Một report có thể được published nhưng chưa certified. Một data source có thể được certified nhưng chưa được dùng trong một report chính thức cụ thể.

Không tự gắn nhãn Certified chỉ vì dashboard đã chạy thành công.

## 3. Vòng đời chuẩn của báo cáo

Có thể quản lý vòng đời bằng chuỗi trạng thái:

~~~mermaid
flowchart TD
    A["Prototype / Draft"] --> B["Technical Review"]
    B --> C["Business UAT"]
    C --> D{"Approved?"}
    D -- "No" --> A
    D -- "Yes" --> E["Release Preparation"]
    E --> F["Publish to Production"]
    F --> G["Monitor and Maintain"]
    G --> H{"Major Change or Retirement?"}
    H -- "Minor change" --> E
    H -- "Major change" --> B
    H -- "Retire" --> I["Deprecated / Archived"]
~~~

### 3.1. Prototype và Draft

Ở giai đoạn này:

- Có thể dùng dữ liệu mẫu hoặc dữ liệu chưa đầy đủ.
- Công thức và bố cục còn thay đổi.
- Chưa cam kết số liệu phục vụ quyết định chính thức.
- Chỉ chia sẻ trong phạm vi nhóm phát triển hoặc reviewer.
- Cần hiển thị nhãn Draft/Prototype nếu có nguy cơ người khác hiểu nhầm.

### 3.2. Technical Review

Nhóm BI kiểm tra:

- Nguồn và lineage.
- Grain và logic join.
- Công thức KPI.
- Null, duplicate và late-arriving data.
- Filter, date range và timezone.
- Hiệu năng và refresh.
- Quyền truy cập và RLS.
- Tương thích giữa môi trường test và production.

### 3.3. Business UAT

Người dùng nghiệp vụ xác nhận:

- Tên KPI và định nghĩa.
- Số liệu đối chiếu với hệ thống chuẩn.
- Cách phân nhóm và bộ lọc.
- Kỳ báo cáo và đơn vị.
- Trường hợp ngoại lệ.
- Dashboard có trả lời đúng câu hỏi quản trị hay không.

UAT cần có người xác nhận, thời điểm và bằng chứng. Một tin nhắn “trông ổn” không đủ cho báo cáo quan trọng.

### 3.4. Approved và Release Preparation

Sau khi UAT đạt:

- KPI owner xác nhận định nghĩa.
- BI owner xác nhận logic kỹ thuật.
- Data owner xác nhận nguồn và chất lượng.
- Security hoặc data steward review nếu có dữ liệu nhạy cảm.
- Release owner xác định phiên bản, lịch phát hành và đối tượng nhận.

### 3.5. Published và Monitoring

Sau khi công bố:

- Kiểm tra report bằng tài khoản người xem đại diện.
- Xác nhận refresh và data freshness.
- Theo dõi lỗi, hiệu năng và phản hồi.
- Quản lý yêu cầu thay đổi.
- Review định kỳ và thu hồi khi không còn phù hợp.

## 4. Xác định loại báo cáo và mức kiểm soát cần thiết

Không phải báo cáo nào cũng cần cùng mức phê duyệt.

| Loại báo cáo | Ví dụ | Mức kiểm soát gợi ý |
|---|---|---|
| Cá nhân | Phân tích ad hoc của analyst. | Draft, không phân phối rộng. |
| Nhóm | Theo dõi công việc nội bộ. | Owner và nhóm truy cập rõ ràng. |
| Phòng ban | Sales daily, Marketing performance. | UAT, KPI owner, quyền nhóm. |
| Điều hành | Executive KPI, doanh thu và lợi nhuận. | Phê duyệt nghiệp vụ, đối soát, release record. |
| Tài chính/tuân thủ | Báo cáo đóng sổ, kiểm toán. | Quy trình thay đổi có kiểm soát, lineage và audit. |
| Khách hàng/đối tác | Portal hoặc report chia sẻ ngoài tổ chức. | Phê duyệt bảo mật, phân tách khách hàng, kiểm tra export và link. |

Mức độ kiểm soát cần dựa trên tác động khi số liệu sai hoặc bị lộ, không chỉ dựa trên số lượng người xem.

## 5. Vai trò và trách nhiệm

Một quy trình công bố cần xác định ai làm gì.

| Vai trò | Trách nhiệm |
|---|---|
| Report Owner | Chịu trách nhiệm vòng đời, mục đích và nội dung của report. |
| KPI Owner | Phê duyệt định nghĩa và cách diễn giải chỉ số. |
| Data Owner | Xác nhận nguồn, quyền sử dụng và chất lượng dữ liệu. |
| BI Developer | Xây dựng model, report, test và chuẩn bị release. |
| Technical Reviewer | Kiểm tra logic, hiệu năng, refresh và quyền. |
| Business Reviewer / UAT Lead | Kiểm tra report theo nghiệp vụ và ký xác nhận UAT. |
| Security/Data Steward | Review phân loại dữ liệu, RLS và quyền chia sẻ khi cần. |
| Publisher / Release Manager | Đưa phiên bản đã duyệt lên môi trường chính thức. |
| Consumer | Sử dụng, phản hồi và báo lỗi theo hướng dẫn. |
| Platform Administrator | Quản lý workspace, project, permission và nền tảng. |

Một người có thể đảm nhận nhiều vai trò ở nhóm nhỏ, nhưng với báo cáo trọng yếu nên có người review độc lập trước khi phát hành.

### 5.1. RACI mẫu

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = được tham vấn, I = được thông báo.

| Công việc | Report Owner | KPI Owner | BI Dev | Reviewer | Publisher |
|---|---|---|---|---|---|
| Xác định mục tiêu | A | C | R | I | I |
| Phê duyệt định nghĩa KPI | C | A/R | C | I | I |
| Xây dựng report | A | C | R | C | I |
| Kiểm tra kỹ thuật | I | C | R | A/R | I |
| UAT nghiệp vụ | A/R | R | C | C | I |
| Phê duyệt phát hành | A | C | C | C | I |
| Publish production | I | I | C | C | A/R |
| Theo dõi sau phát hành | A | C | R | C | I |

Đây là mẫu tham khảo. Tổ chức cần chỉ định một vai trò A duy nhất cho từng quyết định để tránh không ai chịu trách nhiệm cuối cùng.

## 6. Tiêu chí nghiệm thu trước khi công bố

Một checklist release nên được chuẩn hóa cho các báo cáo trong cùng nhóm.

### 6.1. Định nghĩa và số liệu

- KPI có tên và định nghĩa được phê duyệt.
- Công thức, grain, đơn vị và kỳ thời gian rõ ràng.
- Có nguồn tham chiếu hoặc data lineage.
- Số liệu được đối soát với nguồn chuẩn.
- Có quy tắc xử lý NULL, duplicate, hủy và hoàn.
- Các tổng theo ngày, tháng, kênh hoặc vùng nhất quán.
- Có ghi chú về độ trễ và thời điểm cập nhật.

### 6.2. Nội dung và trải nghiệm

- Tiêu đề phản ánh đúng mục đích.
- Đơn vị, currency và timezone rõ ràng.
- Filter mặc định phù hợp.
- Không còn chart thử nghiệm hoặc dữ liệu giả.
- Tooltip và mô tả không gây hiểu nhầm.
- Link drill-through hoạt động.
- Có thông tin owner và kênh hỗ trợ.
- Có nhãn trạng thái và ngày phát hành.

### 6.3. Kỹ thuật và vận hành

- Refresh chạy thành công.
- Data freshness đạt SLA.
- P95 latency phù hợp.
- Không có query lỗi hoặc visual hỏng.
- Gateway, connection và credentials hoạt động.
- Có monitoring và alert.
- Có runbook xử lý sự cố.
- Có phương án rollback.

### 6.4. Bảo mật

- Đúng nhóm người xem.
- RLS/OLS đã được test bằng tài khoản đại diện.
- Không dùng public link ngoài ý định.
- Export, download và Build permission được kiểm soát.
- Dữ liệu nhạy cảm không xuất hiện trong tooltip, drill hoặc file export ngoài phạm vi.
- Embedded credentials và data source permissions đã được review.

## 7. Quản lý môi trường Development, Test và Production

Nội dung thử nghiệm cần được tách khỏi nội dung người dùng đang sử dụng.

| Môi trường | Mục đích | Người truy cập |
|---|---|---|
| Development | Tạo và thay đổi nội dung. | BI Developer, analyst. |
| Test / UAT | Kiểm tra kỹ thuật và nghiệp vụ. | Developer, reviewer, key users. |
| Production | Phục vụ hoạt động chính thức. | Consumer và nhóm vận hành được cấp quyền. |

Có thể dùng ba môi trường riêng hoặc hai môi trường với quy trình phù hợp quy mô. Báo cáo quan trọng nên có ranh giới rõ giữa nội dung đang phát triển và nội dung đang được sử dụng.

### 7.1. Không phát triển trực tiếp trên bản chính thức

Nếu developer chỉnh report đang được người dùng sử dụng:

- Người xem có thể thấy thay đổi chưa hoàn thiện.
- Công thức sai có thể xuất hiện giữa ngày.
- Người dùng không biết số liệu thay đổi từ lúc nào.
- Khó xác định phiên bản nào gây lỗi.

Hãy phát triển ở khu vực riêng, kiểm tra và promote nội dung đã duyệt.

### 7.2. Cấu hình theo môi trường

Mỗi môi trường có thể cần:

- Database connection khác nhau.
- Gateway hoặc capacity khác nhau.
- Dataset hoặc schema khác nhau.
- Credential và service principal khác nhau.
- Audience và quyền khác nhau.
- Refresh schedule khác nhau.

Khi promote, kiểm tra connection rules, parameters, gateway mapping và credentials. Không giả định copy report sẽ tự chuyển toàn bộ cấu hình vận hành chính xác.

## 8. Quản lý phiên bản và release note

Mỗi lần phát hành nên có mã phiên bản hoặc release ID.

Ví dụ:

- **sales-performance-1.0.0**: phát hành lần đầu.
- **sales-performance-1.1.0**: thêm phân tích theo kênh.
- **sales-performance-1.1.1**: sửa lỗi hiển thị và định dạng.
- **sales-performance-2.0.0**: thay đổi định nghĩa doanh thu.

Có thể dùng Semantic Versioning làm quy ước nội bộ:

- MAJOR: thay đổi định nghĩa KPI, grain hoặc cấu trúc có thể làm người dùng diễn giải khác.
- MINOR: thêm chức năng hoặc chiều phân tích tương thích.
- PATCH: sửa lỗi không đổi ý nghĩa nghiệp vụ.

Không nhất thiết mọi nền tảng BI đều tự hỗ trợ SemVer cho report. Tổ chức có thể lưu version trong release register, description, Git tag hoặc metadata.

### 8.1. Release note cần ghi gì?

| Trường | Ví dụ |
|---|---|
| Release ID | BI-SALES-2025-04 |
| Report | Sales Performance |
| Version | 1.2.0 |
| Environment | Production |
| Published at | 2025-04-05 08:00 Asia/Ho_Chi_Minh |
| Owner | Sales Analytics |
| Approver | Head of Sales Operations |
| KPI changes | Đổi định nghĩa doanh thu thuần đã hoàn trả. |
| Visual changes | Thêm bộ lọc kênh bán. |
| Data changes | Chuyển nguồn sang Sales Mart v2. |
| Known limitations | Dữ liệu cửa hàng mới trễ tối đa 30 phút. |
| Support | BI Service Desk hoặc kênh nội bộ. |

Release note nên nêu tác động tới người dùng. Không chỉ ghi “đã update dashboard”.

### 8.2. Ghi nhận thay đổi định nghĩa KPI

Nếu một KPI thay đổi định nghĩa, cần ghi:

- Định nghĩa cũ.
- Định nghĩa mới.
- Ngày có hiệu lực.
- Có tính lại lịch sử hay không.
- Các report bị ảnh hưởng.
- Owner phê duyệt.
- Cách giải thích chênh lệch khi so sánh kỳ trước.

Không thay công thức âm thầm rồi để người dùng so sánh hai chuỗi số liệu như thể cùng một định nghĩa.

## 9. Thiết kế danh mục báo cáo chính thức

Danh mục report giúp người dùng tìm đúng phiên bản và biết ai chịu trách nhiệm.

Một record danh mục có thể gồm:

| Metadata | Ý nghĩa |
|---|---|
| Report ID | Mã ổn định của report. |
| Report Name | Tên dễ tìm. |
| Business Domain | Sales, Finance, Marketing, Operations. |
| Purpose | Quyết định hoặc câu hỏi report hỗ trợ. |
| Status | Draft, UAT, Approved, Published, Deprecated. |
| Official URL | Link tới bản production. |
| Owner | Người chịu trách nhiệm. |
| KPI Owner | Người phê duyệt định nghĩa chỉ số. |
| Data Source | Nguồn hoặc semantic model. |
| Refresh Frequency | Chu kỳ cập nhật. |
| Freshness SLA | Độ trễ tối đa chấp nhận. |
| Audience | Nhóm người dùng. |
| Version | Phiên bản đang phát hành. |
| Last Published | Ngày phát hành gần nhất. |
| Last Reviewed | Ngày review gần nhất. |
| Next Review | Mốc review tiếp theo. |
| Replacement | Report thay thế nếu đã deprecated. |

### 9.1. Tên report nên nói rõ mục đích

Tên tốt:

- Sales Performance – Daily.
- Finance Close – Monthly.
- Marketing Campaign ROI.
- Inventory Risk Monitor.

Tên kém rõ:

- Dashboard 1.
- Final Report.
- New Version.
- Test Dashboard Copy.

Nếu report có cả bản test và production, tên môi trường nên hiển thị rõ ở test, còn link chính thức nên được đưa vào catalog.

## 10. Phân quyền trước khi phân phối

Không chia sẻ report rộng hơn quyền cần thiết.

Có thể phân nhóm:

- Report Viewer: chỉ xem và tương tác.
- Analyst: có thể tạo bản phân tích riêng nếu được cấp quyền.
- Report Editor: chỉnh nội dung.
- Publisher: phát hành hoặc cập nhật.
- Administrator: quản trị workspace/project và permission.

Quyền xem report và quyền truy cập dữ liệu nguồn có thể là hai lớp khác nhau. Một report chia sẻ được không có nghĩa data source cũng đã được chia sẻ.

### 10.1. Dùng nhóm thay vì chia sẻ từng người

Ưu tiên nhóm theo phòng ban hoặc vai trò:

- BI-Sales-Viewers.
- BI-Sales-Editors.
- BI-Finance-Viewers.
- BI-Report-Publishers.

Khi nhân sự chuyển bộ phận, cập nhật thành viên nhóm sẽ dễ quản lý hơn so với tìm từng report để sửa quyền.

### 10.2. Kiểm tra quyền kế thừa

Một user có thể nhận quyền qua:

- Workspace role.
- Project permission.
- Group membership.
- Direct share.
- Link share.
- App audience.
- Data source credentials.

Phải kiểm tra effective access, không chỉ nhìn một danh sách chia sẻ riêng lẻ.

## 11. RLS, OLS và dữ liệu nhạy cảm

Nếu cùng một dashboard phục vụ nhiều vùng hoặc khách hàng, cần kiểm soát dữ liệu theo người xem.

**Row-Level Security (RLS)** giới hạn các dòng dữ liệu mà user được xem.

**Object-Level Security (OLS)** có thể giới hạn quyền truy cập object như bảng hoặc cột tùy nền tảng.

Ví dụ:

- Regional Manager miền Bắc chỉ thấy doanh số miền Bắc.
- Regional Manager miền Nam chỉ thấy doanh số miền Nam.
- Finance có thể xem toàn quốc.
- Agency chỉ thấy campaign thuộc tài khoản của họ.

### 11.1. Kiểm thử RLS

1. Xác định user/group và phạm vi dữ liệu được phép.
2. Tạo test account hoặc test role.
3. Dùng tính năng test as role hoặc cơ chế impersonation được nền tảng hỗ trợ.
4. Kiểm tra tổng số dòng và KPI.
5. Kiểm tra drill, export, Analyze in Excel và API nếu có.
6. Kiểm tra user có nhiều role hoặc nhiều group.
7. Lưu bằng chứng test.

Không dùng tài khoản Admin để kiểm tra trải nghiệm của người xem vì quyền quản trị có thể bỏ qua một số giới hạn RLS.

### 11.2. Phân quyền report không thay RLS

Ẩn một trang, một chart hoặc một item khỏi menu không phải lúc nào cũng ngăn truy cập dữ liệu qua link khác hoặc semantic model.

Dùng cơ chế bảo mật dữ liệu đúng lớp. Audience và navigation chủ yếu giúp tổ chức nội dung; RLS/OLS và source authorization mới kiểm soát dữ liệu theo phạm vi.

## 12. Công bố bằng Power BI

Power BI có các lớp phân phối khác nhau:

- Workspace để cộng tác và quản lý nội dung.
- App để phân phối nội dung đã chọn tới audience.
- Share report hoặc dashboard cho tình huống cụ thể.
- Deployment pipeline để promote nội dung giữa các stage.
- Endorsement để thể hiện mức độ tin cậy của nội dung.

### 12.1. Tách workspace theo môi trường

Một cấu trúc ví dụ:

- Sales BI - Dev
- Sales BI - Test
- Sales BI - Prod

Developer làm việc ở Dev. UAT được thực hiện ở Test. Publisher triển khai bản đã duyệt vào Prod.

Với Fabric deployment pipeline, các stage thường đại diện cho Development, Test và Production. Pipeline so sánh và triển khai nội dung giữa các stage; cần kiểm tra deployment rules, connections và dependent items.

### 12.2. Publish workspace app

Quy trình tổng quát:

1. Hoàn thiện report và semantic model trong workspace production.
2. Kiểm tra refresh và permission.
3. Mở chức năng Create/Update app trong workspace.
4. Thiết lập tên, mô tả và thông tin hỗ trợ.
5. Chọn nội dung sẽ đưa vào app.
6. Tạo audience, ví dụ Executive, Sales và Finance.
7. Chỉ định người dùng hoặc nhóm cho từng audience.
8. Kiểm tra content visibility và semantic model permissions.
9. Publish app.
10. Kiểm thử bằng tài khoản của từng audience.
11. Gửi link app chính thức qua kênh đã thống nhất.

App cho phép người dùng tiêu thụ nội dung trong trải nghiệm có cấu trúc. Người dùng app có thể tương tác với report nhưng không sửa nội dung app như một editor trong workspace.

### 12.3. App audience không thay thế bảo mật dữ liệu

Ẩn một report khỏi navigation của audience không tự động bảo đảm mọi đường truy cập trực tiếp đều bị chặn trong mọi cấu hình. Cần kiểm tra tùy chọn truy cập nội dung ẩn, permission trên semantic model và RLS.

Nếu người dùng được cấp quyền Build trên semantic model, họ có thể tạo nội dung riêng theo quyền được cấp. Hãy quyết định rõ audience nào được phép chỉ xem và audience nào được phép phân tích tiếp.

### 12.4. Promotion và certification

Power BI hỗ trợ endorsement như Promoted và Certified cho các loại nội dung được hỗ trợ, gồm semantic model, report, app và dataflow legacy.

- Promoted: nội dung được owner đề xuất để người khác dùng.
- Certified: nội dung đã được người có thẩm quyền kiểm tra theo tiêu chí của tổ chức.

Certified cần quy trình và quyền phù hợp. Không tự động xem mọi report đã publish là certified.

### 12.5. Update app

Khi nội dung production thay đổi:

1. Cập nhật nội dung trong workspace.
2. Kiểm tra report và semantic model.
3. Review audience và content visibility.
4. Chọn Update app.
5. Kiểm tra người dùng nhìn thấy phiên bản mới.
6. Ghi release note.

Lưu ý: một số thao tác như xóa report khỏi app và cập nhật có thể làm người dùng mất bookmark hoặc customization liên quan. Cần xem xét tác động trước khi thay thế nội dung.

## 13. Công bố bằng Tableau

Tableau Server và Tableau Cloud tổ chức nội dung theo site, project, workbook, view và published data source.

### 13.1. Phân khu project

Một cấu trúc ví dụ:

- Development
- UAT
- Certified Sources
- Production
- Deprecated

Project có thể được cấu hình permission kế thừa hoặc locked permissions. Với môi trường quản trị tập trung, dùng project-level permissions giúp giảm số ngoại lệ trên từng workbook.

### 13.2. Publish workbook

Quy trình tổng quát từ Tableau Desktop:

1. Mở workbook cần phát hành.
2. Chọn Server → Publish Workbook hoặc lệnh publish tương ứng.
3. Đăng nhập đúng site.
4. Chọn project production.
5. Đặt tên, mô tả và tags.
6. Kiểm tra permission kế thừa từ project.
7. Chọn cách xử lý data source: embedded hoặc published riêng.
8. Cấu hình credentials/refresh access theo nguồn.
9. Publish.
10. Mở workbook trên Tableau Cloud/Server bằng tài khoản Viewer để kiểm thử.
11. Thiết lập extract refresh schedule nếu cần.

Không publish trực tiếp lên project Production khi chưa qua UAT và approval.

### 13.3. Permissions và ownership

Tableau permission templates có thể gồm View, Explore, Publish và Administer. Quyền cụ thể phụ thuộc capability và cấu hình site/project.

- View: xem và tương tác trong phạm vi được cho phép.
- Explore: có thêm khả năng phân tích hoặc web edit tùy template.
- Publish: có thể publish hoặc overwrite nội dung theo quyền.
- Administer: quản lý nội dung và quyền.

Nên dùng project permission mặc định và hạn chế quyền riêng ở từng asset nếu không có lý do rõ ràng. Các ngoại lệ ở workbook-level làm tăng công sức quản trị.

### 13.4. Certification trong Tableau

Tableau có thể chứng nhận published data source. Với Tableau Catalog và license phù hợp, có thể chứng nhận thêm database, table hoặc virtual connection assets.

Certification data source giúp người dùng nhận diện nguồn dữ liệu đáng tin cậy. Nó không tự động xác nhận mọi workbook sử dụng nguồn đó đều đã qua UAT nghiệp vụ.

Với workbook chính thức, tổ chức nên dùng project production, owner rõ ràng, release metadata và quy trình review riêng. Certification của data source là một tín hiệu bổ sung.

## 14. Công bố bằng Looker

Looker dùng Development Mode và Production Mode cho vòng đời LookML.

### 14.1. Development Mode

Developer làm việc trên nhánh Git riêng. Thay đổi chưa ảnh hưởng tới model đang phục vụ người dùng trong Production Mode.

Có thể:

- Tạo hoặc sửa view, Explore và dashboard LookML.
- Chạy query để kiểm tra.
- Kiểm tra LookML validation.
- Chạy data tests nếu project có cấu hình.
- Commit thay đổi vào branch.
- Tạo pull request hoặc phối hợp review.

### 14.2. Deploy sang Production Mode

Quy trình mặc định có thể gồm:

1. Commit thay đổi trong developer branch.
2. Pull các thay đổi remote cần thiết.
3. Review diff.
4. Merge vào production branch.
5. Deploy production branch theo quyền và cấu hình Git integration.
6. Kiểm tra Production Mode.
7. Kiểm tra dashboard, Explore và scheduled delivery.

Với advanced deploy mode, có thể deploy commit SHA hoặc tag cụ thể theo cấu hình. Cách này hữu ích khi cần xác định chính xác release được triển khai.

### 14.3. Content Certification

Looker có content certification cho các loại nội dung được hỗ trợ, gồm dashboards, Looks, Explores, LookML dashboards và self-service Explores.

Certification giúp người dùng nhận diện nội dung đã được review. Người thực hiện cần quyền certify_content hoặc quyền admin tương ứng.

Trước khi certify, review:

- Tính đúng của KPI.
- Model và Explore nguồn.
- Filter mặc định.
- Tài liệu mô tả.
- Quyền truy cập.
- Mục đích sử dụng.
- Các giới hạn đã biết.

Looker có thể hiển thị trạng thái ungoverned cho một số nội dung self-service chưa được chứng nhận. Không nhầm trạng thái này với lỗi kỹ thuật của query.

## 15. Công bố bằng Looker Studio (Data Studio)

Looker Studio có cơ chế Report Publishing để tách bản Draft và Published.

### 15.1. Bật Report Publishing

Trong chế độ chỉnh sửa:

1. Mở File → Publishing settings.
2. Bật Report publishing.
3. Phiên bản hiện tại trở thành Published version.
4. Editor tiếp tục chỉnh sửa Draft version.
5. Viewer chỉ nhìn thấy Published version.

Khi đã bật, chỉnh sửa draft không tự động thay đổi report mà viewer đang xem.

### 15.2. Publish thay đổi

1. Mở report ở chế độ Edit.
2. Hoàn thiện nội dung Draft.
3. Kiểm tra chart, data source, filter và quyền.
4. Chọn Publish.
5. Xác nhận Publish trong hộp thoại.
6. Mở View mode và kiểm tra Published version.
7. Ghi release note nếu report quan trọng.

Editor có thể chuyển giữa Draft và Published khi xem report. Viewer chỉ thấy bản Published.

### 15.3. Version history và restore

Report Publishing duy trì phiên bản Published và Draft hiện tại. Có thể dùng version history để publish lại một phiên bản cũ hoặc restore phiên bản cũ thành Draft mới.

- Publish previous version: viewer nhìn thấy phiên bản cũ được chọn.
- Restore previous version: phiên bản cũ trở thành Draft; Published hiện tại không tự thay đổi.

Cần phân biệt hai hành động để tránh vô tình thay đổi bản đang phục vụ người dùng.

### 15.4. Những thay đổi có thể ảnh hưởng Published version ngay lập tức

Report Publishing không đóng băng mọi thành phần nguồn dữ liệu.

Một số thay đổi đối với reusable data source có thể phản ánh ngay cả khi report đang có Draft/Published separation. Thu hồi credentials, xóa data source hoặc chuyển data source vào Trash có thể làm chart trong Published report lỗi.

Vì vậy, cần quản lý data source như dependency của report. Không chỉ publish report mà bỏ qua connection và credentials.

### 15.5. Chia sẻ report và data source là hai việc riêng

Chia sẻ report không tự động chia sẻ quyền truy cập data source. Viewer có thể xem dữ liệu qua report dựa trên credentials của data source, nhưng quyền xem report và quyền sử dụng data source độc lập nhau.

Trước khi chia sẻ, kiểm tra:

- Viewer hay Editor.
- Owner's, Viewer's hoặc Service Account Credentials.
- Ai có quyền sửa report.
- Ai có quyền chia sẻ tiếp.
- Có cho phép copy hoặc export không.
- Data source có lộ trường hoặc dữ liệu ngoài phạm vi không.

## 16. Phân phối workbook Excel chính thức

Excel vẫn là kênh phân phối phổ biến cho báo cáo chi tiết và đối soát.

### 16.1. Dùng OneDrive hoặc SharePoint làm nơi lưu chính thức

Đối với workbook được nhiều người sử dụng:

- Lưu file trong SharePoint document library hoặc OneDrive for Business theo chính sách tổ chức.
- Chia sẻ bằng quyền Can view hoặc Can edit phù hợp.
- Dùng link tới file trung tâm thay vì gửi nhiều bản đính kèm.
- Kiểm soát ai được tải xuống hoặc chia sẻ tiếp theo chính sách.
- Dùng version history để xem và khôi phục phiên bản trước.

Nếu gửi file đính kèm qua email, mỗi người có thể tạo một bản sao riêng và dữ liệu nhanh chóng lệch nhau. Hãy xác định một đường dẫn chính thức.

### 16.2. Phân biệt bản công bố và bản làm việc

Có thể tổ chức:

- Production/Monthly-Finance-Report.xlsx: workbook chính thức, người xem chỉ có quyền đọc.
- Working/Monthly-Finance-Report-Dev.xlsx: bản phân tích đang phát triển.
- Archive/Monthly-Finance-Report-2025-03.xlsx: bản snapshot được lưu theo chính sách.

Không để người xem chỉnh sửa workbook chính thức nếu họ chỉ cần lọc hoặc phân tích. Nếu cần cộng tác, dùng file làm việc riêng và có người chịu trách nhiệm promote bản đã kiểm tra.

### 16.3. Version History

Với file lưu trong OneDrive hoặc SharePoint, có thể mở Version History để xem hoặc restore phiên bản trước. Trước khi restore, kiểm tra các chỉnh sửa phát sinh sau phiên bản đó vì thao tác restore có thể thay nội dung hiện tại.

Version History hỗ trợ khôi phục file, nhưng không thay thế release note hoặc quy trình phê duyệt.

## 17. Chia sẻ link, embed, export và subscription

Có nhiều cách đưa báo cáo tới người dùng:

| Hình thức | Mục đích | Rủi ro cần kiểm soát |
|---|---|---|
| Link nội bộ | Truy cập report trên nền tảng. | Link có thể được chuyển tiếp; quyền vẫn phải đúng. |
| Workspace/App | Phân phối theo nhóm và nội dung. | Audience và semantic model permission. |
| Email subscription | Gửi ảnh hoặc link theo lịch. | Nội dung có thể tới mailbox ngoài nhóm dự kiến. |
| Export PDF/Excel/CSV | Dùng offline hoặc gửi kèm. | File tách khỏi RLS/permission trực tuyến và khó thu hồi. |
| Embed nội bộ | Hiển thị trong portal hoặc ứng dụng. | SSO, token, audience và quyền nguồn. |
| Public embed/link | Chia sẻ công khai. | Có thể khiến dữ liệu công khai với bất kỳ ai có link hoặc trên web. |

### 17.1. Link không phải quyền truy cập

Một URL hợp lệ không chứng minh người nhận được phép xem. Cần cấp quyền qua nền tảng hoặc nhóm tương ứng và thử bằng tài khoản người xem.

Không gửi link "anyone" cho report nội bộ trừ khi đã được phê duyệt công khai.

### 17.2. Export tạo ra bản sao dữ liệu

Khi người dùng export dữ liệu:

- Dữ liệu có thể nằm ngoài nền tảng BI.
- RLS có thể không còn được áp dụng sau khi file được tải xuống và chia sẻ tiếp.
- Link có thể thu hồi nhưng file đã tải về thì không.
- Cần kiểm soát quyền export và nội dung có thể xuất.

Với dữ liệu nhạy cảm, cân nhắc giới hạn export hoặc chỉ cho phép export summary.

### 17.3. Subscription không thay owner

Email subscription có thể được tạo bởi owner hoặc người dùng theo quyền nền tảng. Cần xác định:

- Ai quản lý subscription?
- Ai nhận khi owner nghỉ việc?
- Report có còn quyền truy cập nguồn không?
- Nếu refresh lỗi, email có thể chứa dữ liệu cũ không?
- Có hiển thị timestamp và freshness status không?

## 18. Phê duyệt và bằng chứng phát hành

Một release record nên có tối thiểu:

- Report ID và version.
- Link môi trường Test và Production.
- KPI definition version.
- UAT result.
- Reconciliation evidence.
- Security/RLS test.
- Performance and refresh result.
- Approver.
- Publisher.
- Publish timestamp.
- Release note.
- Rollback reference.

Với báo cáo tài chính hoặc báo cáo điều hành, nên lưu phê duyệt theo hệ thống quản lý thay đổi hoặc ticket có audit trail. Không chỉ lưu trong chat cá nhân.

### 18.1. Ví dụ mẫu release record

| Trường | Giá trị minh họa |
|---|---|
| Report ID | SALES-DAILY-001 |
| Version | 1.3.0 |
| Status | Approved |
| KPI Owner | Head of Sales Operations |
| Report Owner | BI Sales Team |
| UAT | Passed |
| Data Reconciliation | Passed, variance within approved tolerance |
| RLS Test | Passed for North/South roles |
| Publisher | BI Release Manager |
| Publish Date | 2025-04-05 |
| Official URL | Link production do nền tảng cấp |
| Rollback Version | 1.2.1 |

Các giá trị là ví dụ minh họa. Khi phát hành thực tế, dùng người, ngày và link được xác nhận.

## 19. Thông báo phát hành cho người dùng

Một thông báo phát hành nên nói rõ:

1. Report nào vừa được công bố?
2. Ai nên sử dụng?
3. Dùng để trả lời câu hỏi nào?
4. Link chính thức nằm ở đâu?
5. Dữ liệu cập nhật đến thời điểm nào?
6. KPI hoặc logic nào đã thay đổi?
7. Phiên bản cũ có còn được hỗ trợ không?
8. Liên hệ ai khi gặp lỗi?

Ví dụ nội dung:

~~~text
Tiêu đề: Công bố báo cáo Sales Performance – phiên bản 1.3.0

Báo cáo Sales Performance đã được phê duyệt và công bố tại môi trường Production.

Đối tượng sử dụng: Sales Operations và Regional Managers.

Thay đổi chính:
- Bổ sung phân tích theo kênh bán.
- Chuẩn hóa định nghĩa Doanh thu thuần theo Finance.
- Cập nhật bộ lọc kỳ báo cáo.

Dữ liệu cập nhật gần nhất: 05/04/2025 07:30 (UTC+7).

Vui lòng sử dụng link chính thức trong danh mục BI Reports.
Bản thử nghiệm và các file export cũ không còn là nguồn tham chiếu chính thức.

Hỗ trợ: BI Sales Team.
~~~

Thông báo cần gửi qua kênh nội bộ được phê duyệt và tới đúng audience. Không gửi dữ liệu nhạy cảm trong nội dung thông báo.

## 20. Quản lý thay đổi sau khi công bố

Không phải mọi chỉnh sửa đều cần quy trình UAT đầy đủ như lần phát hành đầu, nhưng phải đánh giá tác động.

### 20.1. Phân loại thay đổi

| Loại | Ví dụ | Quy trình gợi ý |
|---|---|---|
| Patch | Sửa lỗi chính tả hoặc màu sắc. | Review nhanh, kiểm tra hiển thị. |
| Minor | Thêm filter hoặc chart mới. | Technical test và business review. |
| Major | Đổi KPI, grain hoặc nguồn dữ liệu. | UAT, KPI approval, release note đầy đủ. |
| Emergency | Sửa lỗi số liệu nghiêm trọng hoặc lộ dữ liệu. | Hotfix có kiểm soát, thông báo và review sau sự cố. |

### 20.2. Breaking change

Breaking change là thay đổi có thể làm nội dung đã lưu, API, report phụ thuộc hoặc cách diễn giải cũ không còn đúng.

Ví dụ:

- Đổi tên hoặc loại field.
- Thay đổi grain.
- Thay đổi định nghĩa Revenue.
- Xóa dimension đang dùng trong filter.
- Thay đổi RLS mapping.
- Thay đổi connection hoặc data source.

Cần xác định consumer bị ảnh hưởng, thời điểm có hiệu lực và phương án tương thích.

## 21. Rollback và thay thế báo cáo cũ

Rollback là đưa hệ thống trở lại phiên bản ổn định trước đó khi release mới gây lỗi.

Quy trình:

1. Xác định lỗi và mức độ ảnh hưởng.
2. Quyết định rollback hay hotfix.
3. Chọn release ổn định trước đó.
4. Khôi phục report/model/content theo cơ chế nền tảng.
5. Kiểm tra credentials, data source và permissions.
6. Kiểm tra KPI và refresh.
7. Thông báo trạng thái cho người dùng.
8. Ghi incident và nguyên nhân.
9. Lập kế hoạch sửa và phát hành lại.

Rollback report không tự động rollback dữ liệu nguồn hoặc semantic model nếu các thành phần đó đã thay đổi độc lập. Phải xác định dependency trước khi khôi phục.

### 21.1. Deprecated report

Khi thay dashboard cũ:

- Đặt trạng thái Deprecated.
- Ghi ngày ngừng khuyến nghị.
- Ghi link report thay thế.
- Cập nhật catalog và landing page.
- Gắn thông báo trong report cũ nếu có thể.
- Thu hồi quyền chỉnh sửa.
- Giữ bản archive theo retention policy.
- Sau thời gian chuyển tiếp, dừng subscription và xóa theo chính sách.

Không xóa report cũ ngay khi publish report mới nếu người dùng vẫn có bookmark, link hoặc quy trình phụ thuộc.

## 22. Đo hiệu quả phân phối

Sau phát hành, cần biết report có được sử dụng và có còn phù hợp hay không.

Chỉ số có thể gồm:

- Số người xem duy nhất.
- Số lượt mở report.
- Số người dùng quay lại.
- Số lần export.
- Số lỗi permission.
- Số refresh thất bại.
- Tỷ lệ report có owner hiện hành.
- Tỷ lệ report được review đúng hạn.
- Số report trùng lặp.
- Số report không có lượt sử dụng trong kỳ.
- Thời gian từ Approved tới Published.
- Số incident sau mỗi release.

Không dùng lượt xem đơn lẻ làm thước đo giá trị. Cần xem người dùng có sử dụng báo cáo trong quy trình ra quyết định hay không.

### 22.1. Review và chứng nhận định kỳ

Đặt lịch review:

- Owner còn chịu trách nhiệm?
- KPI còn đúng định nghĩa?
- Nguồn còn được hỗ trợ?
- Quyền người dùng còn phù hợp?
- Refresh SLA có đạt?
- Report còn người sử dụng?
- Có phiên bản thay thế?
- Certification còn hiệu lực theo chính sách?

Khi owner nghỉ việc hoặc chuyển bộ phận, phải chỉ định owner mới hoặc đưa report vào diện review.

## 23. Lỗi thường gặp khi công bố báo cáo

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Người dùng mở nhầm bản test | Tên và link test gần giống production. | Tách project/workspace và gắn nhãn rõ. |
| Dashboard thay đổi khi analyst đang chỉnh | Chỉnh trực tiếp trên production. | Dùng Dev/Test và promote release. |
| Report published nhưng số liệu sai | Publish chưa qua đối soát. | Bổ sung approval gate và reconciliation evidence. |
| Người dùng không xem được report | Chưa cấp quyền hoặc license phù hợp. | Kiểm tra audience, group và permission. |
| Người dùng xem được dữ liệu vùng khác | RLS sai hoặc cấp role quá rộng. | Test bằng viewer identity và sửa mapping. |
| App không hiển thị một report phụ thuộc | Report hoặc semantic model chưa được đưa vào audience đúng. | Kiểm tra content và dependencies trong app. |
| Workbook Tableau bị lộ dữ liệu | Permission hoặc embedded credentials không phù hợp. | Review project permission và data source access. |
| Looker user thấy nội dung chưa duyệt | Nội dung ở Production Mode hoặc folder permission quá rộng. | Kiểm tra Git deploy, content permissions và certification. |
| Looker Studio viewer thấy draft | Report publishing chưa bật hoặc chia sẻ editor. | Bật Draft/Published và cấp Viewer role. |
| Report Studio published nhưng chart lỗi | Data source reusable thay đổi hoặc credentials bị thu hồi. | Kiểm tra data source dependency và quyền. |
| Excel có nhiều bản FINAL | Gửi file đính kèm thay vì link trung tâm. | Dùng SharePoint/OneDrive và version history. |
| Người dùng tiếp tục dùng report cũ | Chưa deprecated, chưa cập nhật catalog hoặc subscription. | Thông báo thay thế và đặt ngày ngừng. |
| Không thể rollback | Không lưu release/version và dependency. | Lưu release record và kiểm thử rollback. |
| Không ai chịu trách nhiệm report | Thiếu owner và review date. | Bổ sung owner bắt buộc trong catalog. |
| Chứng nhận bị hiểu sai | Nhầm publish với certification. | Mô tả rõ phạm vi và tiêu chí chứng nhận. |

## 24. Bài tập độc lập: phát hành Sales Performance chính thức

Một doanh nghiệp có dashboard Sales Performance với các yêu cầu:

- Người dùng gồm Sales Director, Regional Manager và Sales Analyst.
- KPI gồm Net Revenue, Order Count, Average Order Value và Return Rate.
- Regional Manager chỉ được xem dữ liệu vùng mình.
- Analyst cần tạo phân tích riêng từ semantic model.
- Dashboard đang có bản Draft ở môi trường Development.
- Business UAT đã xác nhận số liệu nhưng chưa có release note.
- Người dùng đang lưu một số link tới bản thử nghiệm.

### 24.1. Yêu cầu

1. Đề xuất các trạng thái từ Draft đến Published.
2. Xác định người phê duyệt KPI và người publish.
3. Thiết kế workspace/project/folder cho Dev, Test và Production.
4. Đề xuất nhóm quyền cho ba loại người dùng.
5. Nêu cách kiểm tra RLS theo vùng.
6. Xác định quyền Build nào cần cấp cho Analyst.
7. Viết các mục cần có trong release note.
8. Chọn phương thức phân phối phù hợp trong Power BI hoặc Tableau.
9. Nêu cách công bố và kiểm soát bản Draft/Published nếu dùng Looker Studio.
10. Phân biệt report đã publish với data source hoặc content được certified.
11. Đề xuất cách thông báo link chính thức và thay thế link test.
12. Thiết kế rollback nếu Net Revenue sai sau release.

### 24.2. Đáp án tự đối chiếu

Một phương án:

- BI Developer hoàn thiện nội dung trong Development.
- Technical Reviewer kiểm tra model, KPI và refresh.
- KPI Owner xác nhận định nghĩa Net Revenue, Order Count, Average Order Value và Return Rate.
- Business UAT Lead ký xác nhận UAT.
- Security/Data Steward kiểm tra RLS vùng.
- Publisher promote nội dung qua Test sang Production.
- Report Owner ghi release note và cập nhật catalog.
- Người dùng nhận link production qua app hoặc project được phân quyền.
- Bản thử nghiệm được giữ trong Dev/Test, không tiếp tục phát tán như bản chính thức.
- Analyst nhận Build permission trên semantic model nếu thực sự cần tạo report riêng.
- Regional Manager được cấp quyền Viewer hoặc app audience phù hợp, kèm RLS đã kiểm tra.
- Nếu Net Revenue sai, rollback về version ổn định, kiểm tra data model và phát hành hotfix sau khi đối soát lại.

Đây là một phương án minh họa; quyền cụ thể còn phụ thuộc license, tenant, workspace/project và chính sách bảo mật của tổ chức.

## 25. Checklist nghiệm thu công bố báo cáo

### Nội dung và dữ liệu

- [ ] Mục đích và audience đã rõ.
- [ ] KPI owner đã xác nhận định nghĩa.
- [ ] Số liệu đã được đối soát.
- [ ] UAT đã có bằng chứng.
- [ ] Data freshness và refresh status được ghi rõ.
- [ ] Các giới hạn đã biết được công bố.

### Phê duyệt và phiên bản

- [ ] Có Report Owner.
- [ ] Có approver.
- [ ] Có release ID/version.
- [ ] Có release note.
- [ ] Có publish timestamp.
- [ ] Có rollback reference.
- [ ] Có ngày review tiếp theo.

### Phân quyền và bảo mật

- [ ] Viewer và Editor được phân biệt.
- [ ] Quyền workspace/project/folder đã được kiểm tra.
- [ ] RLS/OLS đã được test.
- [ ] Export, download và Build permission đúng nhu cầu.
- [ ] Không có public link ngoài ý muốn.
- [ ] Credentials và data source permission được kiểm tra.
- [ ] Có owner cho link và subscription.

### Phát hành và vận hành

- [ ] Bản Production được kiểm tra bằng viewer account.
- [ ] Link chính thức đã có trong catalog.
- [ ] Bản test có nhãn rõ.
- [ ] Report cũ có hướng dẫn thay thế nếu cần.
- [ ] Monitoring và support contact đã sẵn sàng.
- [ ] Có quy trình xử lý incident và rollback.
- [ ] Có lịch review và deprecation.

## 26. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu chính thức của nhà cung cấp khi triển khai quy trình:

1. [Power BI workspace apps](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-create-distribute-apps) — tạo app, nội dung, audiences, publish và update.
2. [Power BI endorsement](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-endorsement-overview) — phân biệt Promoted và Certified content.
3. [Fabric deployment pipelines process](https://learn.microsoft.com/en-us/power-bi/create-reports/deployment-pipelines-process) — promote nội dung giữa Dev, Test và Production.
4. [Power BI content lifecycle management](https://learn.microsoft.com/en-us/power-bi/guidance/powerbi-implementation-planning-content-lifecycle-management-develop-manage) — thiết kế workspace theo môi trường.
5. [Power BI workspace roles](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-roles-new-workspaces) — Admin, Member, Contributor và Viewer.
6. [Power BI RLS](https://learn.microsoft.com/en-us/power-bi/service-admin-rls) — kiểm soát truy cập dữ liệu theo dòng.
7. [Publish a Tableau workbook](https://help.tableau.com/current/pro/desktop/en-us/publish_workbooks_howto.htm) — project, permissions, data source credentials và publish.
8. [Tableau permissions](https://help.tableau.com/current/online/en-us/permissions.htm) — project-level và content-level permissions.
9. [Tableau certified data sources](https://help.tableau.com/current/online/en-us/datasource_certified.htm) — tiêu chí và dấu hiệu nhận biết nguồn dữ liệu được chứng nhận.
10. [Looker version control and deployment](https://docs.cloud.google.com/looker/docs/version-control-and-deploying-changes) — Git branch, merge và deploy Production Mode.
11. [Looker advanced deploy mode](https://docs.cloud.google.com/looker/docs/advanced-deploy-mode) — deploy commit SHA/tag cụ thể.
12. [Looker content certification](https://docs.cloud.google.com/looker/docs/content-certification) — certification dashboard, Look, Explore và nội dung được hỗ trợ.
13. [Looker Studio report publishing](https://docs.cloud.google.com/data-studio/report-publishing) — Draft, Published, version history và restore.
14. [Looker Studio data credentials](https://docs.cloud.google.com/data-studio/data-credentials) — Owner's, Viewer's và Service Account Credentials.
15. [Looker Studio sharing](https://docs.cloud.google.com/data-studio/ways-to-share-your-reports) — chia sẻ report với cá nhân và Google Groups.
16. [SharePoint and OneDrive permissions](https://support.microsoft.com/en-us/onedrive/sharepoint/manage-sharing-and-permissions-in-onedrive-and-sharepoint) — Can view, Can edit và quản lý quyền.
17. [Excel co-authoring](https://support.microsoft.com/en-us/excel/get-started/collaborate-on-excel-workbooks-at-the-same-time-with-co-authoring) — lưu và cộng tác workbook trên OneDrive/SharePoint.
18. [Office version history](https://support.microsoft.com/en-us/office/collab-files/restore-a-previous-version-of-a-file-without-unwanted-changes) — xem và khôi phục phiên bản trước.

**Ghi nhớ:** Một báo cáo chỉ trở thành nguồn tham chiếu chính thức khi nội dung đã được kiểm tra, người có thẩm quyền phê duyệt, phiên bản được phát hành đúng môi trường, quyền truy cập được xác minh và người dùng có link chính thức. Publish là hành động phân phối; Approved là quyết định nghiệp vụ; Certified là tín hiệu tin cậy theo tiêu chí được quản trị. Hãy quản lý cả report, semantic model, data source và các bản export trong cùng vòng đời để người dùng luôn biết nội dung nào được phép sử dụng cho quyết định kinh doanh.
