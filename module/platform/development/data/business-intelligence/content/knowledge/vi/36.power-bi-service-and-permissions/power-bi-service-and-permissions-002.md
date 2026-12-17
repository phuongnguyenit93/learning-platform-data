# Phân biệt quyền xem báo cáo với quyền tạo báo cáo từ mô hình dùng chung

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt quyền đọc báo cáo với quyền Build trên semantic model trong Power BI Service.
2. Giải thích vì sao người xem được báo cáo chưa chắc đã tạo được báo cáo mới từ mô hình dùng chung.
3. Phân biệt quyền ở workspace, quyền trên report, quyền trên semantic model và quyền truy cập Power BI app.
4. Chọn quyền Read, Build, Reshare và Write phù hợp với nhiệm vụ của từng nhóm người dùng.
5. Thiết kế cách cấp quyền cho người xem, analyst, report author và model owner theo nguyên tắc quyền tối thiểu.
6. Kiểm tra RLS, giấy phép và quyền hiệu lực bằng tài khoản thử nghiệm trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Hai nhu cầu khác nhau: xem báo cáo và tạo báo cáo mới

Một doanh nghiệp có mô hình dữ liệu bán hàng dùng chung tên `Sales Semantic Model`. Nhóm BI đã xây dựng các báo cáo Tổng quan, Sản phẩm và Khu vực dựa trên mô hình này.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bài học thuộc chương Power BI Service và phân quyền, tập trung phân biệt quyền tiêu thụ báo cáo với quyền tạo nội dung mới từ semantic model dùng chung.

Có hai nhóm người dùng:

- **Người tiêu thụ báo cáo (report consumer):** mở báo cáo, lọc slicer, xem KPI, drill down và tương tác với visual.
- **Người tạo báo cáo (report author):** kết nối tới mô hình dùng chung, chọn trường, tạo measure hoặc visual và lưu một báo cáo mới phục vụ câu hỏi phân tích khác.

Hai nhóm có nhu cầu khác nhau. Quyền xem báo cáo thường cần quyền đọc report và đọc dữ liệu từ semantic model. Quyền tạo báo cáo mới từ semantic model cần thêm **Build permission** trên mô hình đó.

Ví dụ:

- Nhân viên kinh doanh chỉ cần xem doanh thu theo khu vực: cấp quyền tiêu thụ báo cáo.
- Chuyên viên phân tích cần tạo báo cáo riêng từ `Sales Semantic Model`: cấp quyền Build trên semantic model và quyền ghi ở nơi họ lưu báo cáo mới.
- Người bảo trì mô hình cần thay đổi quan hệ, measure hoặc cấu trúc dữ liệu: cần quyền chỉnh sửa mô hình phù hợp, không chỉ Build.

**Build không đồng nghĩa với quyền chỉnh sửa báo cáo gốc hoặc quyền sửa semantic model.** Đây là điểm cần làm rõ khi thiết kế phân quyền.

## 2. Các lớp quyền trong Power BI Service

Power BI có nhiều lớp quyền. Một người dùng có thể được cấp quyền ở nhiều nơi, và quyền hiệu lực là kết quả của các quyền trực tiếp, quyền kế thừa từ workspace/app và các chính sách liên quan.

| Lớp quyền | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| Workspace role | Người dùng có thể xem, tạo, sửa hoặc quản trị nội dung trong workspace đến mức nào | Viewer, Contributor, Member, Admin |
| Report access | Người dùng có thể mở và tương tác với report nào | Được chia sẻ report Tổng quan |
| Semantic model permission | Người dùng có thể đọc, tạo nội dung từ, chia sẻ hoặc sửa mô hình nào | Read, Build, Reshare, Write |
| App audience/access | Người dùng được nhìn thấy nội dung nào trong Power BI app | Audience Kinh doanh chỉ thấy báo cáo bán hàng |
| RLS/OLS | Người dùng được xem những hàng/cột nào trong semantic model | Miền Bắc chỉ thấy dữ liệu khu vực Miền Bắc |
| License/capacity | Người dùng có đủ điều kiện giấy phép để mở nội dung hay không | Pro, PPU hoặc quyền xem trên capacity đủ điều kiện |

Không nên coi một lớp quyền là thay thế cho tất cả lớp còn lại. Ví dụ, được thêm vào app audience không tự động có quyền sửa báo cáo gốc; có Build trên semantic model không tự động cho phép sửa nội dung trong workspace của nhóm BI.

## 3. Read và Build trên semantic model

### 3.1. Read: đọc và sử dụng nội dung đã được tạo

Quyền **Read** cho phép người dùng truy cập và truy vấn semantic model trong phạm vi được cấp. Đây là quyền nền tảng để report đã chia sẻ có thể đọc dữ liệu từ mô hình.

Người có Read thường có thể:

- Mở report đã được chia sẻ hoặc được phân phối qua app.
- Tương tác với slicer, filter, drill down và visual trong giới hạn report.
- Xem kết quả measure đã được tác giả tạo.
- Truy vấn dữ liệu theo quyền RLS/OLS áp dụng cho tài khoản.

Read không tự cấp khả năng tạo report mới từ semantic model. Nếu người dùng cần dùng trường và measure của mô hình để tự xây dựng báo cáo, cần kiểm tra Build.

### 3.2. Build: tạo nội dung mới dựa trên semantic model

Quyền **Build** cho phép người dùng tạo nội dung mới dựa trên semantic model được chia sẻ. Tùy trải nghiệm và cấu hình tenant, các tình huống thường gặp gồm:

- Tạo report mới từ semantic model trong Power BI Service.
- Kết nối tới semantic model từ Power BI Desktop để tạo report.
- Dùng Analyze in Excel.
- Tạo nội dung phân tích khác dựa trên các bảng, cột và measure được mô hình công khai.

Build thường bao gồm khả năng Read đối với semantic model. Tuy nhiên, quyền Build không cấp quyền chỉnh sửa mô hình nguồn hoặc sửa report gốc.

Người dùng có Build vẫn cần nơi lưu nội dung mới. Nếu muốn lưu report vào workspace dùng chung, họ cần quyền tạo nội dung trong workspace đó, chẳng hạn Contributor hoặc vai trò cao hơn. Nếu không có quyền ghi ở workspace nhóm, họ có thể tạo nội dung ở vị trí khác mà họ có quyền, ví dụ My workspace, tùy chính sách tổ chức.

### 3.3. Ví dụ phân biệt Read và Build

Giả sử analyst được cấp Read trên `Sales Semantic Model` và có thể mở report Tổng quan.

- Analyst xem report Tổng quan: được phép.
- Analyst lọc năm, khu vực và xem KPI: được phép.
- Analyst chọn New report từ semantic model để tạo report riêng: cần Build.
- Analyst mở Power BI Desktop và kết nối tới semantic model dùng chung để tạo nội dung: cần Build.
- Analyst sửa measure gốc trong `Sales Semantic Model`: Build không đủ.
- Analyst sửa report Tổng quan do nhóm BI sở hữu: Build không đủ; cần quyền chỉnh sửa report/workspace phù hợp.

## 4. Read, Build, Reshare và Write khác nhau thế nào?

Các quyền trên semantic model thường được quản lý trong phần Manage permissions của semantic model.

| Quyền | Mục đích | Dùng khi nào? |
|---|---|---|
| **Read** | Đọc/truy vấn semantic model | Người dùng cần xem report sử dụng mô hình |
| **Build** | Tạo nội dung mới dựa trên semantic model | Analyst cần tạo report, Analyze in Excel hoặc dùng mô hình trong nội dung mới |
| **Reshare** | Chia sẻ quyền truy cập semantic model cho người khác | Người dùng được ủy quyền phân phối quyền tiếp cho nhóm khác |
| **Write** | Chỉnh sửa semantic model | Model owner hoặc người quản trị mô hình cần thay đổi định nghĩa và nội dung mô hình |

Một số giao diện cấp quyền cho phép chọn nhiều quyền cùng lúc. Cần đọc kỹ quyền đang được cấp, người nhận, phạm vi và quyền kế thừa; không suy luận chỉ từ tên nút Share.

### 4.1. Build không phải Write

Build dành cho việc **sử dụng mô hình để tạo nội dung mới**. Write dành cho việc **thay đổi chính semantic model**.

Ví dụ:

- Analyst tạo report mới có biểu đồ doanh thu theo nhóm khách hàng: Build.
- Model owner thay đổi quan hệ giữa Sales và Customer, chỉnh measure dùng chung hoặc sửa cấu trúc mô hình: quyền Write và quyền làm việc phù hợp trong workspace/công cụ quản trị.

Không cấp Write cho toàn bộ người dùng cần tự tạo report. Việc đó làm tăng rủi ro thay đổi mô hình dùng chung và ảnh hưởng các báo cáo phụ thuộc.

### 4.2. Reshare cần được kiểm soát

Reshare cho phép người được cấp quyền tiếp tục chia sẻ quyền truy cập theo phạm vi nền tảng hỗ trợ. Đây không phải quyền cần thiết cho mọi analyst.

Chỉ cấp Reshare khi người dùng có trách nhiệm phân phối nội dung hoặc quản lý nhóm. Với người chỉ xem hoặc tạo report cá nhân, thường không cần Reshare.

## 5. Workspace role và quyền chỉnh sửa nội dung

Workspace role kiểm soát quyền làm việc trong một workspace. Các vai trò phổ biến:

| Vai trò | Khả năng chính | Nhóm người dùng phù hợp |
|---|---|---|
| **Admin** | Quản trị workspace, thành viên, cấu hình và nội dung | Workspace owner hoặc quản trị BI |
| **Member** | Cộng tác quản lý và phát hành nội dung, với quyền quản lý ở mức thấp hơn Admin | BI lead hoặc người chịu trách nhiệm phát hành |
| **Contributor** | Tạo, chỉnh sửa và xóa nội dung trong workspace theo quyền vai trò | Report author hoặc developer |
| **Viewer** | Xem và tương tác với nội dung trong workspace | Người tiêu thụ báo cáo |

Workspace role là quyền ở cấp workspace; nó không giống một quyền Build được cấp riêng trên một semantic model ở workspace khác.

### 5.1. Viewer không phải là Build mặc định

Viewer được thiết kế để xem và tương tác với nội dung trong workspace. Nếu cần tạo nội dung từ semantic model, người dùng Viewer cần được cấp Build theo cách phù hợp hoặc được cấp quyền qua app/semantic model permission.

Ngược lại, người có Build trên semantic model nhưng không phải Contributor trong workspace của nhóm BI không vì thế mà được sửa report gốc trong workspace đó.

### 5.2. Contributor và quyền tạo report trong workspace

Contributor có thể tạo và chỉnh sửa nội dung trong workspace theo phạm vi vai trò. Nếu semantic model nằm trong workspace khác, Contributor vẫn cần quyền phù hợp trên mô hình dùng chung để sử dụng nó.

Không cấp Contributor chỉ để giải quyết yêu cầu xem báo cáo. Người dùng chỉ xem nên được phân phối qua app hoặc quyền xem phù hợp.

### 5.3. Admin/Member/Contributor và RLS

Trong Power BI, RLS áp dụng cho người tiêu thụ có quyền xem như Viewer hoặc người truy cập qua app/report theo quyền đọc. Các vai trò workspace có quyền chỉnh sửa nội dung như Admin, Member và Contributor không bị RLS giới hạn theo cách người xem thông thường bị giới hạn.

Vì vậy, không đưa người dùng cần RLS vào workspace với vai trò Contributor, Member hoặc Admin chỉ để họ mở report. Hãy dùng Viewer hoặc phân phối qua app với quyền phù hợp, rồi kiểm tra RLS bằng đúng tài khoản người dùng.

## 6. Chia sẻ report không đồng nghĩa cấp Build

Khi dùng nút Share trên report, người chia sẻ có thể cấp quyền truy cập report cho người nhận. Giao diện chia sẻ có thể có tùy chọn cho phép người nhận **Build content with the data associated with this report**.

Hai lựa chọn có ý nghĩa khác nhau:

- Chỉ chia sẻ để xem: người nhận được quyền đọc report và quyền cần thiết để truy vấn semantic model phía sau.
- Bật tùy chọn Build: người nhận được cấp thêm khả năng tạo nội dung từ semantic model liên kết, theo quyền và chính sách của tenant.

Nếu analyst báo rằng họ mở được report nhưng không thấy hoặc không dùng được semantic model khi tạo report mới, hãy kiểm tra quyền Build trên đúng semantic model. Đừng mặc định rằng nút Share report đã cấp Build.

### 6.1. Chia sẻ report cho người xem

1. Mở report trong Power BI Service.
2. Chọn Share.
3. Chọn đúng người dùng hoặc nhóm bảo mật.
4. Chỉ cấp quyền xem cần thiết.
5. Không bật tùy chọn Build nếu người nhận chỉ tiêu thụ báo cáo.
6. Không cấp quyền Reshare nếu không có nhu cầu phân phối tiếp.
7. Kiểm tra người nhận có giấy phép và quyền truy cập semantic model phù hợp.

### 6.2. Chia sẻ semantic model cho analyst

1. Mở workspace chứa semantic model.
2. Tìm semantic model cần chia sẻ.
3. Mở Manage permissions.
4. Cấp Build cho analyst hoặc nhóm analyst được phê duyệt.
5. Chỉ cấp Reshare nếu analyst cần phân phối quyền tiếp.
6. Không cấp Write nếu analyst chỉ tạo report từ mô hình.
7. Kiểm tra analyst có quyền ghi tại workspace đích nơi họ lưu report mới.

Tên nút và vị trí menu có thể thay đổi theo phiên bản Power BI Service; cần kiểm tra lại giao diện tenant đang sử dụng.

## 7. Phân phối qua Power BI app và Audience

Power BI app cho phép nhóm BI đóng gói nội dung đã phát hành và phân phối theo audience.

Ví dụ:

- Audience Ban điều hành: Tổng quan và Khu vực.
- Audience Kinh doanh: Tổng quan, Sản phẩm và Khu vực.
- Audience Phân tích: toàn bộ báo cáo được phép sử dụng.

Audience quyết định người dùng nhìn thấy nội dung nào trong app. Việc có quyền xem app không đồng nghĩa người dùng có quyền sửa nội dung trong workspace nguồn.

Khi cấu hình app, cần xem xét riêng tùy chọn cho phép người dùng tạo nội dung từ semantic model của app. Nếu bật quyền Build cho semantic model trong app, phạm vi người nhận có thể rộng hơn nhóm analyst dự kiến. Hãy kiểm tra từng audience, semantic model được đưa vào app và chính sách Build trước khi publish/update app.

### 7.1. Mô hình phân phối khuyến nghị

~~~mermaid
flowchart TD
    M["Sales Semantic Model"] --> R["Reports đã được BI tạo"]
    R --> A["Power BI App"]
    A --> C["Audience: Người xem<br/>Read / consume"]
    M --> B["Analyst được cấp Build"]
    B --> N["Report mới do analyst tạo"]
    M --> O["Model owner<br/>Write / maintain"]
~~~

Người xem dùng nội dung đã được phê duyệt trong app. Analyst được cấp Build có thể tạo report mới từ mô hình. Model owner chịu trách nhiệm thay đổi semantic model. Ba nhiệm vụ này nên được phân vai rõ.

## 8. RLS, OLS và quyền Build

Row-level security (RLS) giới hạn những hàng dữ liệu người dùng được phép truy cập. Object-level security (OLS) có thể giới hạn bảng hoặc cột được nhìn thấy trong semantic model.

Ví dụ:

- Người dùng nhóm North chỉ xem giao dịch Region = North.
- Người dùng nhóm South chỉ xem giao dịch Region = South.
- Analyst có Build nhưng thuộc nhóm North vẫn phải tuân theo RLS khi truy vấn mô hình nếu họ đang truy cập với quyền tiêu thụ không có vai trò workspace chỉnh sửa.

Build không tự động bỏ qua RLS. Tuy nhiên, người có vai trò workspace Admin, Member hoặc Contributor có quyền chỉnh sửa mô hình sẽ không bị giới hạn bởi RLS theo cách Viewer bị giới hạn. Đây là lý do phải phân biệt rõ vai trò workspace với quyền semantic model.

### 8.1. RLS không thay thế quyền truy cập

RLS chỉ lọc dữ liệu sau khi người dùng đã có quyền truy cập thích hợp. RLS không tự cấp quyền mở report, app hoặc semantic model.

Một người dùng có thể thuộc nhóm RLS North nhưng chưa có quyền Read trên semantic model. Họ vẫn không thể mở nội dung cho tới khi được cấp quyền truy cập.

### 8.2. Kiểm tra bằng tài khoản đại diện

1. Tạo hoặc chọn tài khoản thử nghiệm thuộc nhóm North.
2. Cấp quyền Read/Build theo đúng vai trò cần kiểm tra.
3. Mở app hoặc report bằng tài khoản đó.
4. Kiểm tra dữ liệu chỉ thuộc North.
5. Nếu có Build, tạo report mới và xác nhận RLS vẫn giới hạn hàng dữ liệu theo vai trò.
6. Thử tài khoản Viewer và tài khoản Contributor riêng biệt để xác nhận khác biệt RLS.

Không dùng tài khoản Admin để kiểm tra RLS cho người xem vì kết quả không đại diện cho trải nghiệm Viewer.

## 9. Giấy phép và capacity là điều kiện riêng

Quyền truy cập và giấy phép là hai điều kiện khác nhau:

- Có Read/Build nhưng thiếu giấy phép phù hợp thì người dùng vẫn có thể không mở hoặc tạo nội dung được.
- Có Pro/PPU nhưng không được cấp quyền nội dung thì người dùng vẫn không truy cập được report hoặc semantic model.

Thông thường, người tạo và chia sẻ nội dung cần Power BI Pro hoặc Premium Per User (PPU), tùy loại workspace và cách phát hành. Người xem dùng Free có thể xem nội dung khi nội dung được lưu trên capacity đủ điều kiện hỗ trợ người dùng miễn phí; workspace PPU có yêu cầu giấy phép PPU cho người truy cập. Điều kiện cụ thể phụ thuộc SKU, tenant và chính sách Microsoft hiện hành.

Trước khi phát hành, kiểm tra:

- Loại license của người tạo nội dung.
- Loại license của người xem.
- Workspace dùng shared capacity, Premium capacity, Fabric capacity hay PPU.
- Capacity có đủ điều kiện cho người xem Free theo chính sách hiện tại không.
- Các giới hạn tenant đối với export, Analyze in Excel, XMLA hoặc tính năng liên quan.

Không cấp Build để khắc phục lỗi license; cũng không mua license thay cho việc cấp quyền đúng.

## 10. Ma trận cấp quyền theo vai trò công việc

| Nhóm người dùng | Report/App | Semantic model | Workspace | Mục tiêu |
|---|---|---|---|---|
| Nhân viên chỉ xem | Read/consume qua app | Read | Không cần workspace role nếu dùng app/share | Xem và tương tác với report |
| Quản lý xem theo khu vực | Read/consume qua app | Read + RLS phù hợp | Viewer nếu cần vào workspace | Xem dữ liệu trong phạm vi được phép |
| Analyst tạo report riêng | Có thể xem report mẫu | Read + Build | Không cần Contributor ở workspace nguồn; cần quyền ghi ở nơi lưu report | Tạo nội dung mới từ semantic model |
| Report author làm việc trong workspace BI | Đọc/sửa report trong workspace theo vai trò | Quyền sử dụng model tương ứng | Contributor | Tạo và chỉnh sửa report trong workspace |
| Model owner | Quản lý report và semantic model | Write và quyền cần thiết | Contributor/Member/Admin theo trách nhiệm | Duy trì định nghĩa mô hình |
| Workspace administrator | Quản lý nội dung và thành viên | Quyền quản trị theo vai trò | Admin | Quản trị workspace và quyền truy cập |

Đây là ma trận định hướng, không phải cấu hình tự động. Quyền thực tế còn phụ thuộc quyền trực tiếp, nhóm bảo mật, quyền kế thừa, app settings, RLS/OLS và license.

## 11. Quy trình cấp quyền theo nguyên tắc quyền tối thiểu

1. **Xác định nhiệm vụ:** người dùng chỉ xem, tạo report mới, chỉnh sửa report gốc hay bảo trì semantic model?
2. **Xác định nội dung:** report, app, semantic model và workspace nào cần truy cập?
3. **Chọn lớp quyền:** app audience/report Read cho người xem; Build cho analyst; Contributor cho người tạo nội dung trong workspace; Write cho người bảo trì model; Admin cho người quản trị.
4. **Dùng nhóm bảo mật:** ưu tiên cấp quyền cho nhóm Microsoft Entra ID thay vì thêm từng cá nhân khi nhóm có cùng nhiệm vụ.
5. **Kiểm tra RLS/OLS:** xác nhận vai trò dữ liệu phù hợp với người dùng.
6. **Kiểm tra license/capacity:** xác nhận người dùng có thể mở và dùng tính năng cần thiết.
7. **Thử bằng tài khoản đại diện:** kiểm tra cả quyền được phép và hành động phải bị từ chối.
8. **Ghi nhận chủ sở hữu:** xác định ai phê duyệt, ai cấp, ai rà soát và thời điểm thu hồi.
9. **Rà soát định kỳ:** loại bỏ quyền trực tiếp dư thừa, quyền Reshare/Write không còn cần thiết và thành viên workspace đã chuyển nhiệm vụ.

## 12. Bài thực hành: cấp quyền cho ba nhóm người dùng

Một workspace BI có:

- Semantic model `Sales Semantic Model`.
- Report `Sales Overview` và `Product Analysis`.
- App `Sales Insights` với các audience Ban điều hành và Kinh doanh.
- RLS theo Region: North và South.

Ba nhóm người dùng:

1. **Sales Managers:** chỉ xem report qua app, mỗi người chỉ xem khu vực được phân quyền.
2. **Business Analysts:** tạo report mới từ `Sales Semantic Model`, nhưng không được sửa mô hình nguồn hoặc report gốc.
3. **BI Developers:** tạo và chỉnh sửa report trong workspace; một số người được giao duy trì semantic model.

**Yêu cầu:**

1. Chọn lớp quyền phù hợp cho từng nhóm.
2. Xác định nhóm nào cần Read, Build, Write, Reshare.
3. Xác định ai cần Viewer, Contributor, Member hoặc Admin trong workspace.
4. Thiết kế app audience và xác định có bật Build trên semantic model của app hay không.
5. Nêu cách kiểm tra RLS cho Sales Managers và Business Analysts.
6. Giải thích vì sao không cấp Contributor cho Sales Managers chỉ để họ xem report.
7. Nêu điều kiện license/capacity cần xác minh.
8. Thiết kế ca thử để chứng minh analyst tạo được report mới nhưng không sửa được report gốc hoặc semantic model.

### Gợi ý tự đối chiếu

- Sales Managers: app audience phù hợp, quyền đọc report/semantic model và RLS; không cần Build nếu chỉ xem.
- Business Analysts: Read + Build trên semantic model; có quyền ghi tại nơi lưu report mới; không cấp Write trên mô hình nguồn hoặc Contributor ở workspace nguồn nếu không cần chỉnh sửa nội dung tại đó.
- BI Developers: Contributor để tạo/sửa nội dung trong workspace; chỉ người chịu trách nhiệm model mới cần quyền Write phù hợp. Member/Admin chỉ cấp cho nhiệm vụ quản lý/phát hành/quản trị tương ứng.
- Không bật Build rộng cho toàn app nếu chỉ một nhóm analyst cần tạo nội dung; cấp trực tiếp hoặc qua nhóm bảo mật đúng phạm vi.
- RLS phải được kiểm tra bằng tài khoản Viewer/consumer và analyst có Build nhưng không có vai trò workspace chỉnh sửa.
- Contributor, Member và Admin không phải tài khoản phù hợp để chứng minh RLS vì các vai trò này có quyền chỉnh sửa và không bị RLS giới hạn như Viewer.
- License/capacity phải được kiểm tra riêng, không suy ra từ Read hoặc Build.

## 13. Checklist trước khi phát hành

### Nhu cầu và quyền

- [ ] Đã xác định người dùng chỉ xem hay cần tạo nội dung mới.
- [ ] Đã phân biệt Read trên semantic model với Build.
- [ ] Không dùng Build thay cho quyền Write hoặc quyền sửa report gốc.
- [ ] Không cấp Write/Reshare nếu nhiệm vụ không yêu cầu.
- [ ] Workspace role được chọn theo nhiệm vụ thực tế.
- [ ] Quyền app audience và quyền Build trên semantic model được kiểm tra riêng.

### Bảo mật và giấy phép

- [ ] RLS/OLS đã được cấu hình và kiểm thử bằng tài khoản đại diện.
- [ ] Không dùng Admin/Member/Contributor để kiểm tra trải nghiệm RLS của người xem.
- [ ] Nhóm bảo mật được dùng khi phù hợp.
- [ ] License và capacity đáp ứng nhu cầu truy cập/tạo nội dung.
- [ ] Export/Analyze in Excel và các tính năng bổ sung tuân theo tenant settings.

### Vận hành

- [ ] Analyst tạo được report mới khi có Build.
- [ ] Analyst không sửa được report gốc nếu không được cấp quyền chỉnh sửa.
- [ ] Người xem mở được report/app nhưng không tạo nội dung khi không có Build.
- [ ] Model owner có quyền bảo trì semantic model đúng phạm vi.
- [ ] Có chủ sở hữu phê duyệt và lịch rà soát/thu hồi quyền.

## Ghi nhớ

**Read cho phép tiêu thụ nội dung; Build cho phép tạo nội dung mới từ semantic model; Write cho phép thay đổi mô hình; workspace role quyết định quyền làm việc trong workspace.** Chia sẻ report hoặc app để phục vụ người xem không đồng nghĩa cấp Build. Hãy cấp quyền theo nhiệm vụ, kiểm tra RLS bằng tài khoản phù hợp, xác minh license/capacity và thử cả hành động được phép lẫn hành động bị từ chối trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Microsoft Learn — Semantic model permissions](https://learn.microsoft.com/power-bi/connect-data/service-datasets-permissions)
- [Microsoft Learn — Roles in workspaces](https://learn.microsoft.com/power-bi/collaborate-share/service-roles-new-workspaces)
- [Microsoft Learn — Row-level security (RLS) with Power BI](https://learn.microsoft.com/power-bi/enterprise/service-admin-rls)
- [Microsoft Learn — Distribute an app in Power BI](https://learn.microsoft.com/power-bi/collaborate-share/service-create-distribute-apps)
