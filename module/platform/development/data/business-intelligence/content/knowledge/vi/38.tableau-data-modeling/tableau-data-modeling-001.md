# Phân biệt vai trò của Tableau Desktop, Server và Cloud

## 1. Vì sao cần phân biệt ba sản phẩm?

Khi triển khai Tableau cho một nhóm hoặc toàn doanh nghiệp, ba tên gọi Tableau Desktop, Tableau Server và Tableau Cloud thường xuất hiện cùng nhau. Tuy nhiên, chúng giải quyết các nhiệm vụ khác nhau trong chu trình phân tích.

- **Tableau Desktop** là công cụ cài trên máy tính để kết nối dữ liệu, xây dựng worksheet, dashboard, story và chuẩn bị nội dung phân tích.
- **Tableau Server** là nền tảng phân tích do tổ chức tự triển khai và vận hành trên hạ tầng của mình, có thể đặt tại trung tâm dữ liệu nội bộ hoặc trên hạ tầng đám mây IaaS.
- **Tableau Cloud** là nền tảng phân tích SaaS được Tableau lưu trữ và vận hành hạ tầng. Tổ chức quản lý site, người dùng, nội dung, quyền và kết nối dữ liệu theo chính sách của mình.

Có thể hiểu ngắn gọn:

- Desktop giúp tác giả **xây dựng** nội dung.
- Server giúp tổ chức **tự lưu trữ, quản trị và phân phối** nội dung.
- Cloud giúp tổ chức **sử dụng nền tảng phân tích được lưu trữ và vận hành theo mô hình dịch vụ**.

Ba thành phần có thể kết hợp trong một quy trình. Người phân tích tạo workbook bằng Desktop, xuất bản lên Server hoặc Cloud, sau đó người dùng truy cập qua trình duyệt hoặc ứng dụng di động.

Bài thuộc chương **Tableau và mô hình dữ liệu** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Mô tả đúng vai trò của Tableau Desktop, Tableau Server và Tableau Cloud.
2. Phân biệt công cụ authoring với nền tảng hosting, sharing và governance.
3. Giải thích quy trình tạo workbook và published data source.
4. Phân biệt triển khai self-hosted với SaaS.
5. Xác định trách nhiệm của nhóm BI, quản trị viên Server và quản trị viên Cloud.
6. Hiểu cách kết nối dữ liệu live, extract và dữ liệu nằm sau firewall.
7. Giải thích vai trò của Tableau Bridge khi dùng Tableau Cloud.
8. Phân biệt Desktop authoring với web authoring.
9. Chọn mô hình triển khai theo yêu cầu dữ liệu, hạ tầng, bảo mật và vận hành.
10. Tránh các nhầm lẫn về quyền truy cập, xuất bản và chia sẻ nội dung.

## 2. Nhìn toàn bộ chu trình Tableau

Một quy trình phân tích thường có các bước:

1. Kết nối và tìm hiểu dữ liệu.
2. Chuẩn bị dữ liệu hoặc sử dụng data source đã được chuẩn hóa.
3. Tạo worksheet, dashboard và story.
4. Kiểm tra phép tính, filter, hiệu năng và tính đúng đắn.
5. Xuất bản workbook hoặc data source lên nền tảng dùng chung.
6. Cấp quyền cho nhóm người dùng.
7. Thiết lập kết nối và lịch cập nhật dữ liệu.
8. Theo dõi sử dụng, vận hành và quản trị nội dung.

Ba sản phẩm tham gia ở các phần khác nhau của chu trình:

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu<br/>Database / Files / Cloud"] --> B["Tableau Desktop<br/>Kết nối và authoring"]
    B --> C["Workbook / Published Data Source"]
    C --> D{"Nền tảng phân phối"}
    D --> E["Tableau Server<br/>Tổ chức tự vận hành"]
    D --> F["Tableau Cloud<br/>SaaS do Tableau host"]
    E --> G["Trình duyệt / Tableau Mobile"]
    F --> G
    G --> H["Người xem và người phân tích"]
    I["Tableau Bridge"] -. "Kết nối nguồn riêng" .-> F
    I --> A
~~~

Desktop không phải điều kiện bắt buộc cho mọi thao tác chỉnh sửa vì Server và Cloud có web authoring. Tuy nhiên, Desktop vẫn là công cụ authoring đầy đủ và phổ biến để xây dựng, kiểm tra và quản lý workbook phức tạp.

Server và Cloud không chỉ là nơi lưu file. Chúng còn cung cấp các chức năng chia sẻ, phân quyền, quản trị site, quản lý nội dung, kết nối người dùng và hỗ trợ vận hành theo phạm vi sản phẩm.

## 3. Tableau Desktop: công cụ tạo và phát triển nội dung phân tích

**Tableau Desktop** là ứng dụng authoring chạy trên máy tính của người dùng. Người phân tích sử dụng nó để kết nối dữ liệu và xây dựng các nội dung phân tích trực quan.

Những công việc thường thực hiện trong Desktop:

- Kết nối file Excel, text, database và các nguồn dữ liệu được hỗ trợ.
- Kết nối published data source từ Server hoặc Cloud.
- Kết hợp dữ liệu bằng relationship, join hoặc union khi phù hợp.
- Tạo calculated field, parameter, set và group.
- Xây dựng worksheet và các loại visualization.
- Kết hợp worksheet thành dashboard.
- Tạo story để trình bày một chuỗi góc nhìn phân tích.
- Chọn live connection hoặc extract nếu nguồn và yêu cầu hỗ trợ.
- Kiểm tra filter, tương tác, tooltip và hiệu năng.
- Xuất bản workbook hoặc data source lên Server/Cloud khi có quyền.

### 3.1. Worksheet, Dashboard và Story

Ba loại nội dung thường gặp:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Worksheet | Một góc nhìn phân tích được xây dựng từ dimension, measure và mark. | Doanh thu theo tháng. |
| Dashboard | Kết hợp nhiều worksheet và đối tượng tương tác trên một trang. | Sales Overview gồm KPI, xu hướng và doanh thu theo cửa hàng. |
| Story | Tổ chức các điểm trình bày để dẫn dắt người xem qua một chuỗi phát hiện. | Phân tích nguyên nhân doanh thu giảm theo khu vực. |

Desktop cho phép tác giả thiết kế, thử nghiệm và tinh chỉnh các thành phần này trước khi chia sẻ.

### 3.2. Kết nối dữ liệu và mô hình dữ liệu

Trong Desktop, người phân tích có thể:

- Kết nối trực tiếp tới database hoặc file.
- Tạo data model gồm nhiều bảng.
- Dùng relationship để kết hợp các bảng ở mức logic.
- Dùng join khi cần tạo bảng kết hợp theo khóa.
- Dùng union để nối các bảng có cấu trúc tương tự.
- Tạo extract để lưu dữ liệu đã trích xuất phục vụ phân tích.

Ví dụ mô hình bán hàng:

- Orders: thông tin đơn hàng.
- Order Lines: từng dòng sản phẩm trong đơn.
- Products: thông tin sản phẩm.
- Stores: thông tin cửa hàng.
- Calendar: ngày và kỳ báo cáo.

Người thiết kế cần hiểu grain của từng bảng và khóa liên kết trước khi kết hợp dữ liệu. Một workbook đẹp vẫn có thể tính sai doanh thu nếu join làm nhân bản dòng giao dịch.

### 3.3. Live connection và Extract

Hai kiểu kết nối thường gặp:

| Kiểu | Cách hoạt động | Khi cân nhắc |
|---|---|---|
| Live | Tableau gửi truy vấn tới nguồn dữ liệu khi người dùng tương tác hoặc mở view. | Cần dữ liệu gần thời gian thực, nguồn đủ khả năng đáp ứng và kết nối ổn định. |
| Extract | Tableau sử dụng bản trích xuất dữ liệu được tạo và cập nhật theo lịch hoặc thao tác phù hợp. | Cần hiệu năng ổn định, giảm phụ thuộc truy vấn trực tiếp hoặc làm việc với dữ liệu được trích xuất. |

Live không đồng nghĩa luôn mới tức thời trong mọi trường hợp; độ mới phụ thuộc hệ thống nguồn, cache, truy vấn và cách triển khai. Extract cũng không tự cập nhật nếu chưa có lịch refresh hoặc quy trình cập nhật.

Khi xuất bản, cần xác định:

- Workbook nhúng data source hay dùng published data source.
- Kết nối live hay extract.
- Credentials được quản lý ở đâu.
- Ai chịu trách nhiệm refresh.
- Người dùng có quyền truy cập nguồn hay chỉ truy cập nội dung đã xuất bản.

### 3.4. Lưu cục bộ và xuất bản

Desktop có thể lưu workbook trên máy tính. Tùy định dạng và cấu hình, workbook có thể tham chiếu dữ liệu ngoài hoặc đóng gói extract và tài nguyên liên quan.

Lưu file cục bộ phù hợp cho phát triển, kiểm tra hoặc chia sẻ có kiểm soát. Nhưng file nằm trên máy cá nhân không tự cung cấp:

- Quản lý quyền tập trung.
- Phân phối theo nhóm người dùng.
- Lịch refresh tập trung.
- Theo dõi mức sử dụng ở cấp site.
- Quản trị phiên bản và nội dung chung.

Khi tổ chức cần nhiều người truy cập cùng một nội dung, thường xuất bản lên Server hoặc Cloud thay vì gửi nhiều bản file rời.

### 3.5. Desktop không phải nền tảng hosting

Desktop không thay thế Server hoặc Cloud trong vai trò cung cấp site tập trung cho nhiều người dùng. Desktop tạo và kiểm tra nội dung; Server/Cloud cung cấp môi trường chia sẻ, quản trị và tiêu thụ nội dung theo quyền.

Một tác giả có thể dùng Desktop để tạo workbook rồi xuất bản lên nền tảng đích. Người xem thường truy cập bản đã xuất bản qua trình duyệt hoặc Tableau Mobile, không cần mở file trên máy tác giả.

## 4. Tableau Server: nền tảng tự triển khai và tự vận hành

**Tableau Server** là nền tảng phân tích mà tổ chức cài đặt và vận hành trên hạ tầng do mình quản lý.

Server có thể được triển khai:

- On-premises tại trung tâm dữ liệu của tổ chức.
- Trên máy ảo hoặc hạ tầng IaaS của nhà cung cấp cloud.
- Theo kiến trúc có nhiều node để đáp ứng tải và tính sẵn sàng, tùy phiên bản và thiết kế.

Dù đặt ở trung tâm dữ liệu nội bộ hay trên cloud IaaS, Tableau Server vẫn là mô hình self-hosted: tổ chức chịu trách nhiệm quản lý phần mềm Server và hạ tầng liên quan.

### 4.1. Server cung cấp những gì?

Tableau Server là nơi tổ chức có thể:

- Xuất bản và lưu trữ workbook, view và data source.
- Tạo site và project để tổ chức nội dung.
- Quản lý user, group, site role và permission.
- Cấp quyền xem, chỉnh sửa, tải xuống hoặc xuất bản theo chính sách.
- Quản lý extract refresh và các lịch công việc.
- Cung cấp web authoring theo license, site role và cấu hình.
- Cho người dùng truy cập qua trình duyệt hoặc Tableau Mobile.
- Theo dõi hoạt động, trạng thái và vận hành hệ thống.

Server có thể đóng vai trò nền tảng phân phối và quản trị tập trung cho một tổ chức hoặc nhiều nhóm nghiệp vụ.

### 4.2. Ai chịu trách nhiệm vận hành Server?

Vì Server tự triển khai, tổ chức cần có năng lực quản trị hạ tầng và phần mềm.

Những trách nhiệm thường gồm:

- Cung cấp máy chủ, CPU, RAM, storage và network.
- Cài đặt và cấu hình Tableau Server.
- Quản lý hệ điều hành, bản vá và nâng cấp.
- Theo dõi dịch vụ, tiến trình, log và cảnh báo.
- Thiết kế backup, restore và disaster recovery.
- Quản lý chứng thư, TLS, firewall và truy cập mạng.
- Cấu hình xác thực và tích hợp danh tính.
- Theo dõi hiệu năng, dung lượng và tải đồng thời.
- Lập kế hoạch mở rộng hoặc thay đổi kiến trúc.
- Kiểm tra khả năng khôi phục sau sự cố.

Đây là phần công việc đáng kể. Nếu tổ chức không có nhóm quản trị đủ năng lực hoặc không muốn chịu trách nhiệm hạ tầng, cần cân nhắc mô hình SaaS như Tableau Cloud.

### 4.3. Server và dữ liệu phía sau firewall

Một lý do tổ chức chọn Server là cần kiểm soát môi trường triển khai và đường kết nối tới hệ thống nội bộ.

Ví dụ:

- Database ERP chỉ cho phép truy cập từ mạng nội bộ.
- Quy định bảo mật yêu cầu kiểm soát hạ tầng và vị trí triển khai.
- Tổ chức có đội ngũ vận hành máy chủ và quy trình kiểm soát thay đổi.
- Cần tích hợp sâu với mạng, danh tính và hệ thống hiện hữu.

Tuy nhiên, việc đặt Server nội bộ không tự động làm dữ liệu an toàn. Tổ chức vẫn phải cấu hình xác thực, quyền, network segmentation, mã hóa, backup, audit và quản trị tài khoản.

### 4.4. Server trên public cloud vẫn là self-hosted

Có thể triển khai Tableau Server trên máy ảo ở một nhà cung cấp cloud. Hạ tầng vật lý do nhà cung cấp cloud vận hành, nhưng tổ chức vẫn quản lý hệ điều hành, Tableau Server, cấu hình, bản vá, backup và hoạt động của cụm Server theo phạm vi trách nhiệm.

Không nhầm mô hình này với Tableau Cloud:

- Server trên IaaS: tổ chức tự quản lý phần mềm Tableau Server.
- Tableau Cloud: Tableau vận hành nền tảng SaaS; khách hàng quản lý site, người dùng, nội dung và cấu hình thuộc trách nhiệm của mình.

## 5. Tableau Cloud: nền tảng phân tích SaaS

**Tableau Cloud** là nền tảng phân tích được Tableau lưu trữ và vận hành theo mô hình Software as a Service (SaaS).

Tổ chức không phải tự cài đặt và quản trị cụm Tableau Server. Tableau chịu trách nhiệm phần hạ tầng dịch vụ và các hoạt động nền tảng theo dịch vụ; khách hàng vẫn phải quản lý cách sử dụng site của mình.

### 5.1. Tableau Cloud cung cấp những gì?

Tổ chức có thể dùng Cloud để:

- Xuất bản workbook và published data source.
- Quản lý site, project, user, group và permission.
- Chia sẻ nội dung qua trình duyệt và Tableau Mobile.
- Dùng web authoring trong phạm vi license và cấu hình.
- Thiết lập refresh cho các nguồn dữ liệu được hỗ trợ.
- Quản lý nội dung, subscription và các tính năng cộng tác.
- Theo dõi hoạt động và mức sử dụng theo quyền quản trị.

Cloud giúp giảm phần việc tự vận hành hạ tầng Tableau Server. Tuy vậy, tổ chức vẫn phải quản trị người dùng, quyền, credentials, nguồn dữ liệu, chất lượng dữ liệu và quy trình phát hành.

### 5.2. Trách nhiệm của Tableau và trách nhiệm của khách hàng

| Hạng mục | Tableau Cloud/SaaS | Tổ chức sử dụng |
|---|---|---|
| Hạ tầng dịch vụ | Tableau vận hành theo dịch vụ. | Theo dõi thông tin dịch vụ và thiết kế quy trình phù hợp. |
| Cài đặt nền tảng | Không phải tự cài cụm Server. | Quản lý site và cấu hình thuộc quyền khách hàng. |
| Nâng cấp dịch vụ | Tableau quản lý cập nhật nền tảng. | Kiểm tra thay đổi ảnh hưởng workbook, connector và quy trình. |
| User và site role | Nền tảng cung cấp cơ chế quản lý. | Cấp, rà soát và thu hồi quyền. |
| Project và permission | Nền tảng lưu và thực thi cấu hình. | Thiết kế cấu trúc nội dung và quyền phù hợp. |
| Credentials và data access | Cung cấp các cơ chế kết nối và lưu thông tin xác thực theo tính năng. | Chọn phương thức xác thực, quản lý quyền nguồn và thay đổi credentials. |
| Refresh | Dịch vụ hỗ trợ các lịch và tác vụ được cấu hình. | Thiết kế lịch, theo dõi lỗi và xử lý nguồn dữ liệu. |
| Tableau Bridge | Dịch vụ phối hợp với Bridge khi cần kết nối private network. | Cài đặt, vận hành và giám sát Bridge client khi sử dụng. |
| Governance | Cung cấp tính năng site, permission và quản lý nội dung. | Xây chính sách, owner, quy trình phê duyệt và kiểm tra định kỳ. |

Cloud giảm trách nhiệm quản trị hạ tầng, nhưng không tự động quản trị dữ liệu và nội dung thay cho tổ chức.

### 5.3. Cloud không có nghĩa mọi dữ liệu phải chuyển lên Internet công khai

Tableau Cloud có thể kết nối trực tiếp tới nguồn cloud mà dịch vụ truy cập được. Với nguồn dữ liệu nằm trong mạng riêng hoặc sau firewall mà Cloud không thể truy cập trực tiếp, tổ chức có thể dùng Tableau Bridge.

Vì vậy, trước khi chọn Cloud, cần kiểm tra:

- Nguồn dữ liệu nằm ở đâu?
- Có thể truy cập từ Cloud theo chính sách mạng không?
- Dùng live connection hay extract?
- Có cần Bridge không?
- Ai cài đặt, giám sát và cập nhật Bridge?
- Có đáp ứng yêu cầu bảo mật, lưu trữ và tuân thủ không?

## 6. Tableau Bridge: cầu nối cho Tableau Cloud

**Tableau Bridge** là phần mềm client chạy trên máy tính hoặc máy chủ trong mạng của tổ chức. Bridge phối hợp với Tableau Cloud để kết nối tới nguồn dữ liệu riêng mà Cloud không thể truy cập trực tiếp.

Bridge thường được cân nhắc khi nguồn dữ liệu:

- Nằm trong mạng nội bộ.
- Nằm trong private cloud hoặc mạng ảo bị cô lập.
- Bị firewall chặn truy cập trực tiếp từ Cloud.
- Cần refresh extract hoặc phục vụ live query thông qua kết nối riêng được hỗ trợ.

### 6.1. Bridge hoạt động ở đâu trong kiến trúc?

~~~mermaid
flowchart LR
    A["Private database<br/>On-premises / Private cloud"] --> B["Tableau Bridge client<br/>Trong mạng tổ chức"]
    B <-->|"Kết nối outbound được mã hóa"| C["Tableau Cloud"]
    C --> D["Published workbook / data source"]
    D --> E["Người dùng xem qua browser/mobile"]
~~~

Bridge chạy trong mạng có thể truy cập nguồn dữ liệu. Client thiết lập kết nối outbound bảo mật tới Tableau Cloud để hỗ trợ luồng dữ liệu theo cấu hình.

Bridge không phải là Tableau Server thu nhỏ. Nó không thay thế nền tảng quản trị site, project, workbook và user. Nó chỉ đảm nhận vai trò kết nối giữa Cloud và nguồn riêng trong những kịch bản được hỗ trợ.

### 6.2. Bridge hỗ trợ extract và live connection

Tùy loại nguồn dữ liệu và connector:

- Với extract, Bridge có thể chạy tác vụ refresh để cập nhật bản trích xuất trên Cloud.
- Với live connection, Bridge có thể chuyển tiếp live query tới nguồn dữ liệu riêng trong các trường hợp được hỗ trợ.

Không phải mọi connector hoặc kiểu nguồn đều hỗ trợ cả hai phương thức. Một số nguồn dạng file chỉ hỗ trợ extract refresh qua Bridge, không hỗ trợ live connection. Cần kiểm tra danh sách connector và giới hạn hiện hành.

### 6.3. Trách nhiệm vận hành Bridge

Khi dùng Bridge, tổ chức cần:

- Chọn máy chạy Bridge có kết nối ổn định tới nguồn dữ liệu.
- Cài driver cần thiết cho connector.
- Đảm bảo tài khoản chạy Bridge có quyền đọc dữ liệu nguồn.
- Quản lý credentials an toàn.
- Cấu hình Bridge client, pool và site theo tài liệu hiện hành.
- Theo dõi trạng thái kết nối và lịch refresh.
- Bảo trì hệ điều hành, driver và client.
- Có client dự phòng hoặc kế hoạch khôi phục khi máy chạy Bridge gặp sự cố.

Nếu nguồn dữ liệu là cloud database có thể truy cập trực tiếp từ Tableau Cloud, kết nối trực tiếp thường đơn giản hơn và không cần Bridge. Chỉ triển khai Bridge khi kiến trúc mạng hoặc connector yêu cầu.

## 7. Web authoring trên Server và Cloud

Một nhầm lẫn phổ biến là nghĩ chỉ Tableau Desktop mới có thể tạo hoặc chỉnh sửa workbook.

Tableau Server và Tableau Cloud có môi trường **web authoring** cho phép người dùng tạo hoặc chỉnh sửa nội dung ngay trong trình duyệt theo license, site role và cấu hình quản trị.

Web authoring có thể hỗ trợ:

- Kết nối tới published data source hoặc nguồn được phép.
- Tạo workbook và view.
- Chỉnh sửa worksheet, dashboard và story trong phạm vi tính năng hỗ trợ.
- Tạo calculated field và thực hiện một số thao tác chuẩn bị dữ liệu.
- Lưu thay đổi lên site nếu có quyền.

### 7.1. Web authoring không phải bản sao hoàn toàn của Desktop

Khả năng authoring trên web có thể khác Desktop về:

- Loại nguồn dữ liệu có thể kết nối.
- Các thao tác chuẩn bị và kết hợp dữ liệu.
- Tính năng phân tích nâng cao.
- Khả năng tạo hoặc chỉnh sửa một số đối tượng.
- Phím tắt và cách tương tác.
- Quyền lưu và xuất bản.

Một số tính năng chỉ có trong Desktop hoặc phụ thuộc license/site role. Vì vậy, khi workbook dùng tính năng đặc thù, cần kiểm tra môi trường authoring thực tế trước khi chuyển quy trình hoàn toàn lên web.

### 7.2. Khi nào dùng Desktop, khi nào dùng web authoring?

| Công việc | Công cụ phù hợp để cân nhắc |
|---|---|
| Kết nối nguồn mới và xây dựng data model phức tạp | Tableau Desktop. |
| Tạo workbook mới từ dữ liệu đã được xuất bản | Desktop hoặc web authoring, tùy quyền và tính năng. |
| Chỉnh sửa nhanh một view đã publish | Web authoring nếu tính năng cần dùng được hỗ trợ. |
| Xây dựng workbook cần tính năng authoring đặc thù | Desktop. |
| Người xem lọc, drill và tương tác dashboard | Browser hoặc Tableau Mobile. |
| Quản lý site, user và permission | Server/Cloud site administration. |

Lựa chọn dựa trên thao tác cụ thể, không dựa vào giả định rằng mọi chức năng giống nhau trên Desktop và web.

## 8. Tableau Desktop xuất bản lên Server hoặc Cloud như thế nào?

Quy trình điển hình:

1. Tác giả đăng nhập vào Tableau Server hoặc Tableau Cloud đích từ Desktop.
2. Hoàn thiện workbook hoặc data source.
3. Chọn lệnh Publish Workbook hoặc Publish Data Source.
4. Chọn project đích.
5. Cấu hình tên, mô tả, quyền và tùy chọn dữ liệu.
6. Xác định dùng live hay extract.
7. Cấu hình authentication/credentials theo chính sách.
8. Xuất bản.
9. Kiểm tra workbook và data source sau khi xuất bản.
10. Cấp quyền cho người xem hoặc phân phối qua cấu trúc nội dung của site.

### 8.1. Publish workbook và publish data source khác nhau

**Publish workbook** chia sẻ nội dung phân tích như worksheet, dashboard và story.

**Publish data source** tạo nguồn dữ liệu dùng chung để nhiều workbook có thể tái sử dụng.

Ví dụ:

- Nhóm BI xây dựng published data source Sales Certified.
- Các nhóm kinh doanh tạo workbook từ nguồn Sales Certified.
- Khi logic dữ liệu hoặc kết nối được quản lý tập trung, nhóm có thể giảm số bản định nghĩa KPI rời rạc.

Published data source không tự bảo đảm mọi workbook sử dụng đúng KPI. Cần có tài liệu định nghĩa, owner, quyền chỉnh sửa và quy trình thay đổi.

### 8.2. Điều kiện để publish

Người dùng cần license/site role có quyền xuất bản phù hợp, đồng thời phải có các capability cần thiết trên project đích. Việc cài Desktop không tự động cấp quyền publish lên mọi Server hoặc Cloud site.

Trước khi publish, xác minh:

- Đăng nhập đúng site.
- Có quyền publish.
- Có quyền View/Save hoặc capability tương ứng trên project.
- Data source và credentials hợp lệ.
- Tên project và quy ước đặt tên đúng.
- Workbook không chứa dữ liệu hoặc tài nguyên không được phép chia sẻ.

## 9. Quản lý nội dung sau khi publish

Khi workbook đã nằm trên Server hoặc Cloud, tổ chức có thể quản lý nội dung theo cấu trúc site và project.

Những đối tượng thường cần quản trị:

- Site.
- Project.
- Workbook.
- View.
- Published data source.
- Flow nếu tổ chức sử dụng Tableau Prep.
- User và group.
- Permission và site role.
- Schedule và refresh task.

### 9.1. Site và Project

Site có thể được dùng để phân chia phạm vi người dùng, nội dung hoặc quản trị. Project giúp tổ chức workbook và data source theo phòng ban, sản phẩm, mức độ tin cậy hoặc môi trường.

Ví dụ cấu trúc:

~~~text
Tableau Site: Corporate Analytics
|
+-- Project: Certified Data
|   +-- Sales Certified
|   +-- Product Master
|
+-- Project: Sales Analytics
|   +-- Sales Overview
|   +-- Store Performance
|
+-- Project: Finance Analytics
    +-- Revenue Reconciliation
    +-- Margin Analysis
~~~

Cấu trúc thực tế phải phù hợp mô hình phân quyền và quy mô tổ chức. Không tạo quá nhiều project nhỏ nếu không có owner hoặc quy tắc quản trị rõ.

### 9.2. Permission và site role

Site role xác định mức năng lực tối đa của người dùng trên site; permission trên project/workbook/data source xác định người đó có thể làm gì với từng nội dung.

Các vai trò phổ biến gồm:

| Site role | Vai trò tổng quát |
|---|---|
| Creator | Kết nối dữ liệu, tạo nội dung và xuất bản trong phạm vi quyền. |
| Explorer | Khám phá và tương tác với nội dung đã xuất bản; một số biến thể có quyền publish hoặc chỉnh sửa theo phạm vi cho phép. |
| Viewer | Xem và tương tác với view đã xuất bản theo các quyền được cấp. |
| Site Administrator | Quản trị site, người dùng, nội dung và cấu hình trong phạm vi site. |

Tên role và quyền cụ thể có thể khác giữa Server và Cloud, cũng như theo license và cấu hình. Đặc biệt, Explorer và Explorer (Can Publish) không có cùng khả năng. Cần kiểm tra ma trận quyền hiện hành của sản phẩm.

### 9.3. Least privilege

Nguyên tắc cấp quyền tối thiểu:

- Người chỉ xem nên có quyền Viewer phù hợp.
- Người phân tích dựa trên published data source có thể cần Explorer hoặc quyền tương ứng.
- Người tạo workbook và data source cần Creator hoặc site role có năng lực authoring/publishing.
- Site administrator nên giới hạn ở nhóm quản trị được ủy quyền.

Không cấp quyền quản trị chỉ để người dùng mở được dashboard. Không dùng việc ẩn nội dung khỏi project thay cho thiết kế bảo mật dữ liệu.

## 10. Bảng so sánh Desktop, Server và Cloud

| Tiêu chí | Tableau Desktop | Tableau Server | Tableau Cloud |
|---|---|---|---|
| Vai trò chính | Authoring và phát triển nội dung trên máy tính. | Hosting, sharing, governance và web authoring trên nền tảng tự triển khai. | Hosting, sharing, governance và web authoring theo mô hình SaaS. |
| Nơi chạy | Máy tính của tác giả. | Hạ tầng tổ chức tự quản lý, on-premises hoặc IaaS. | Hạ tầng dịch vụ do Tableau vận hành. |
| Tạo workbook | Có, là chức năng cốt lõi. | Có web authoring theo quyền và tính năng. | Có web authoring theo quyền và tính năng. |
| Kết nối dữ liệu | Nhiều nguồn được hỗ trợ, tùy edition/license. | Quản lý published data source, workbook và kết nối từ nền tảng. | Quản lý published data source, workbook và kết nối từ nền tảng. |
| Xuất bản | Publish lên Server/Cloud khi có quyền. | Là đích publish và nơi phân phối nội dung. | Là đích publish và nơi phân phối nội dung. |
| Quản trị người dùng | Không phải chức năng quản trị site tập trung. | Quản trị site, user, group và permission. | Quản trị site, user, group và permission. |
| Hạ tầng | Người dùng quản lý máy cài Desktop. | Tổ chức chịu trách nhiệm hạ tầng và vận hành Server. | Tableau vận hành hạ tầng dịch vụ. |
| Nâng cấp | Tổ chức/người dùng cài phiên bản Desktop phù hợp. | Tổ chức lập kế hoạch và thực hiện nâng cấp Server. | Tableau quản lý cập nhật dịch vụ; khách hàng theo dõi thay đổi. |
| Nguồn sau firewall | Desktop cần kết nối mạng và quyền truy cập nguồn. | Server có thể được đặt trong mạng phù hợp để truy cập nguồn. | Có thể cần Tableau Bridge hoặc kết nối được hỗ trợ. |
| Người tiêu thụ | Không phải nền tảng phân phối tập trung. | Xem qua browser hoặc Tableau Mobile theo quyền. | Xem qua browser hoặc Tableau Mobile theo quyền. |
| Trách nhiệm vận hành | Máy trạm, phiên bản, kết nối và file của tác giả. | Hạ tầng, phần mềm, backup, bảo mật và site. | Site, quyền, nội dung, dữ liệu và cấu hình thuộc trách nhiệm khách hàng. |

### 10.1. Nhớ ba câu hỏi

- Cần **xây dựng** workbook ở đâu? Desktop hoặc web authoring.
- Cần **tự vận hành nền tảng** hay dùng dịch vụ SaaS? Server hoặc Cloud.
- Cần **kết nối nguồn dữ liệu riêng** với Cloud? Đánh giá Bridge và phương thức kết nối được hỗ trợ.

## 11. Chọn Server hay Cloud theo yêu cầu tổ chức

Không có lựa chọn phù hợp cho mọi doanh nghiệp. Cần đánh giá cả dữ liệu, hạ tầng, bảo mật, năng lực vận hành và mô hình cấp phép.

### 11.1. Khi nào cân nhắc Tableau Server?

Server có thể phù hợp khi:

- Tổ chức cần kiểm soát phần mềm và hạ tầng triển khai.
- Có yêu cầu tích hợp mạng hoặc hệ thống nội bộ đặc thù.
- Có chính sách về vị trí lưu trữ hoặc môi trường vận hành.
- Có đội ngũ chịu trách nhiệm cài đặt, nâng cấp, backup và giám sát.
- Cần chủ động hơn về lịch nâng cấp và cấu hình hạ tầng.
- Đã có đầu tư Server và quy trình vận hành phù hợp.

Đổi lại, tổ chức phải duy trì năng lực quản trị và chịu trách nhiệm về độ sẵn sàng, bảo mật, hiệu năng và khôi phục.

### 11.2. Khi nào cân nhắc Tableau Cloud?

Cloud có thể phù hợp khi:

- Tổ chức muốn giảm công việc vận hành hạ tầng Tableau.
- Muốn triển khai nhanh nền tảng phân tích SaaS.
- Nguồn dữ liệu có thể truy cập trực tiếp hoặc có thể kết nối qua Bridge.
- Nhóm người dùng phân tán và cần truy cập qua browser/mobile.
- Tổ chức chấp nhận mô hình cập nhật dịch vụ do Tableau quản lý.
- Chính sách bảo mật và lưu trữ phù hợp với mô hình Cloud.

Cloud vẫn cần quản trị site, danh tính, quyền, dữ liệu, credentials, refresh và quy trình hỗ trợ.

### 11.3. Ma trận quyết định

| Câu hỏi | Nghiêng về Server | Nghiêng về Cloud |
|---|---|---|
| Ai quản lý phần mềm nền tảng? | Tổ chức muốn tự quản lý. | Tổ chức muốn Tableau vận hành dịch vụ. |
| Hạ tầng có yêu cầu triển khai riêng? | Có yêu cầu đặc thù cần tự kiểm soát. | Có thể dùng dịch vụ SaaS theo điều kiện được chấp thuận. |
| Nguồn dữ liệu nội bộ? | Server có thể được đặt trong mạng phù hợp. | Kiểm tra Bridge và connector trước. |
| Năng lực vận hành? | Có đội ngũ quản trị hạ tầng chuyên trách. | Muốn giảm phần việc quản trị hạ tầng. |
| Nâng cấp? | Tổ chức lập kế hoạch và thực hiện. | Tableau quản lý cập nhật nền tảng. |
| Chính sách bảo mật? | Cần đánh giá khả năng kiểm soát hạ tầng và mạng. | Cần đánh giá điều kiện SaaS, vị trí dịch vụ và chính sách dữ liệu. |

Không nên quyết định chỉ dựa trên một yếu tố như “dữ liệu nằm on-premises”. Cloud có thể truy cập một số nguồn riêng qua Bridge; Server cũng có thể chạy trên IaaS. Hãy đánh giá toàn bộ kiến trúc.

## 12. Tableau Public không phải Tableau Server hoặc Cloud

**Tableau Public** là nền tảng công khai để tạo và chia sẻ visualization trên Internet. Đây là sản phẩm khác với Server và Cloud dành cho nội dung tổ chức được quản trị theo site và quyền.

Không dùng Tableau Public để chia sẻ:

- Dữ liệu khách hàng.
- Dữ liệu tài chính nội bộ.
- Thông tin nhân sự.
- Dữ liệu kinh doanh bí mật.
- Workbook có chứa thông tin không được phép công khai.

Khi xuất bản lên Tableau Public, cần coi nội dung là công khai theo chính sách của nền tảng. Không nhầm Public với một site riêng tư miễn phí của Tableau Cloud.

## 13. Tableau Prep đứng ở đâu?

Tableau Prep là nhóm công cụ hỗ trợ chuẩn bị dữ liệu, có thể kết hợp với Desktop, Server hoặc Cloud.

- **Tableau Prep Builder:** xây dựng flow để kết hợp, làm sạch và định hình dữ liệu.
- **Prep Conductor:** hỗ trợ lập lịch và tự động chạy flow trên nền tảng Server/Cloud khi có license và cấu hình phù hợp.

Prep không thay thế vai trò của Desktop, Server hoặc Cloud:

- Prep tập trung vào chuẩn bị dữ liệu.
- Desktop tập trung vào authoring và phân tích trực quan.
- Server/Cloud cung cấp nền tảng quản trị, phân phối và tiêu thụ nội dung.

Một quy trình có thể dùng Prep để tạo output, Desktop để tạo workbook, rồi publish workbook và data source lên Server hoặc Cloud.

## 14. Ví dụ triển khai cho doanh nghiệp bán lẻ

Một doanh nghiệp có:

- Hệ thống ERP đặt trong mạng nội bộ.
- Database bán hàng SQL.
- 8 chuyên viên phân tích.
- 50 quản lý vùng/cửa hàng.
- Dashboard doanh thu cần cập nhật nhiều lần trong ngày.
- Một số dữ liệu chỉ được phép xem theo khu vực.

### 14.1. Quy trình dùng Desktop và Server

1. BI analyst kết nối SQL bằng Desktop.
2. Xây dựng data model và measure doanh thu.
3. Kiểm tra tổng doanh thu với báo cáo ERP.
4. Publish data source và workbook lên Server.
5. Admin tổ chức project, group và permission.
6. Thiết lập refresh hoặc live connection theo kiến trúc nguồn.
7. Cấu hình bảo mật theo vùng.
8. Người quản lý truy cập qua browser hoặc Tableau Mobile.
9. Admin theo dõi hiệu năng, refresh và hoạt động.
10. Nhóm BI cập nhật workbook theo quy trình thay đổi.

Ưu điểm là Server có thể được đặt trong hạ tầng tổ chức để kết nối nguồn nội bộ. Đổi lại, doanh nghiệp phải quản trị Server và hạ tầng.

### 14.2. Quy trình dùng Desktop và Cloud

1. BI analyst kết nối SQL bằng Desktop.
2. Xây dựng và kiểm tra data model.
3. Publish workbook hoặc data source lên Tableau Cloud.
4. Site admin cấu hình site, project, group và permission.
5. Nếu Cloud không truy cập trực tiếp SQL nội bộ, triển khai Bridge trong mạng tổ chức.
6. Cấu hình live query hoặc extract refresh theo connector được hỗ trợ.
7. Kiểm tra refresh, dữ liệu và quyền.
8. Người quản lý truy cập qua browser hoặc Tableau Mobile.
9. Site admin theo dõi hoạt động Cloud và Bridge.
10. Nhóm BI quản lý thay đổi nội dung và kiểm thử sau cập nhật.

Cloud giảm phần quản trị hạ tầng Tableau Server. Doanh nghiệp vẫn cần vận hành Bridge nếu dùng nguồn riêng và duy trì quản trị dữ liệu, quyền và site.

### 14.3. Kiểm tra bảo mật theo vùng

Nếu quản lý vùng chỉ được xem cửa hàng thuộc vùng mình, cần thiết kế cơ chế bảo mật phù hợp trên nền tảng và data source.

Không chỉ tạo filter trên dashboard rồi coi đó là bảo mật. Cần kiểm tra:

- User/group và site role.
- Permission trên project/workbook/data source.
- Row-level security hoặc user filter phù hợp.
- Quyền tải xuống dữ liệu và workbook.
- Tài khoản dùng cho kết nối nguồn.
- Tình huống người dùng mở view qua nhiều đường dẫn.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Desktop là nơi lưu trữ tập trung cho toàn công ty. | Desktop là công cụ authoring trên máy tính; Server/Cloud mới là nền tảng phân phối tập trung. |
| Server luôn phải đặt on-premises. | Server có thể được tự triển khai on-premises hoặc trên IaaS. |
| Server trên AWS/Azure là Tableau Cloud. | Server trên IaaS vẫn do tổ chức quản lý phần mềm Server; Cloud là SaaS. |
| Cloud có nghĩa mọi dữ liệu phải chuyển lên Cloud. | Nguồn riêng có thể kết nối qua Bridge nếu được hỗ trợ. |
| Cloud tự quản lý toàn bộ quyền và dữ liệu. | Khách hàng vẫn quản lý site, user, permission, credentials, nội dung và chính sách. |
| Desktop là cách duy nhất để tạo workbook. | Server/Cloud có web authoring, nhưng tính năng và quyền có thể khác Desktop. |
| Cài Desktop là có quyền publish. | Cần license/site role và capability phù hợp trên project đích. |
| Publish workbook là mọi người đều xem được. | Người dùng cần quyền và license phù hợp. |
| Published data source luôn đúng và được quản lý tốt. | Cần owner, tài liệu, kiểm thử, quyền chỉnh sửa và quy trình thay đổi. |
| Bridge là một Tableau Server nhỏ. | Bridge là client kết nối Cloud tới nguồn dữ liệu riêng. |
| Tableau Public là môi trường chia sẻ riêng tư. | Public là nền tảng công khai; không dùng cho dữ liệu mật. |
| Refresh thành công đồng nghĩa số liệu chính xác. | Cần đối soát dữ liệu sau refresh. |

## 16. Bài tập độc lập: chọn Desktop, Server hay Cloud

Một công ty phân phối có dữ liệu bán hàng nằm trong SQL Server ở mạng nội bộ. Công ty có:

- 4 BI developers.
- 3 data stewards.
- 40 regional managers.
- 100 store managers.
- Một dashboard bán hàng được sử dụng hằng ngày.
- Yêu cầu giới hạn dữ liệu theo khu vực.
- Nhóm IT hiện có kinh nghiệm vận hành máy chủ, backup và network.
- Ban lãnh đạo đang cân nhắc giảm công việc quản trị hạ tầng trong hai năm tới.

### 16.1. Yêu cầu

1. Giải thích vai trò của Desktop trong quy trình.
2. Nêu lợi ích và trách nhiệm nếu chọn Server.
3. Nêu lợi ích và yêu cầu nếu chọn Cloud.
4. Nếu chọn Cloud nhưng SQL vẫn nằm sau firewall, cần đánh giá thành phần nào?
5. Phân biệt ai quản lý hạ tầng trong hai mô hình.
6. Nêu cách publish workbook và published data source.
7. Đề xuất nhóm quyền cho BI developers, data stewards và managers.
8. Nêu ít nhất năm kiểm tra trước khi đưa dashboard vào Production.
9. Giải thích vì sao Tableau Public không phù hợp.
10. Đề xuất cách ra quyết định nếu tổ chức chưa chắc nên chọn Server hay Cloud.

### 16.2. Đáp án tự đối chiếu

**Vai trò Desktop**

BI developers dùng Desktop để kết nối SQL, chuẩn bị data model, tạo worksheet/dashboard, kiểm tra KPI, chọn live hoặc extract và publish nội dung lên nền tảng đích.

**Nếu chọn Server**

- Có thể triển khai Server trong hạ tầng nội bộ để truy cập SQL.
- Tổ chức chủ động quản lý phần mềm và môi trường.
- IT chịu trách nhiệm cài đặt, nâng cấp, backup, network, bảo mật, giám sát và khôi phục.
- Cần capacity và kiến trúc phù hợp số người dùng cùng workload.

**Nếu chọn Cloud**

- Tableau vận hành hạ tầng SaaS và cập nhật nền tảng.
- Tổ chức vẫn quản lý site, user, project, permission, credentials và nội dung.
- Nếu Cloud không thể truy cập SQL nội bộ, đánh giá Tableau Bridge cho live query hoặc extract refresh theo connector được hỗ trợ.
- Cần kiểm tra chính sách dữ liệu, kết nối, bảo mật và chi phí license.

**Phân quyền gợi ý**

- BI developers: Creator hoặc site role có quyền authoring/publishing; chỉ cấp quyền project cần thiết.
- Data stewards: quyền quản lý published data source và nội dung dữ liệu theo nhiệm vụ.
- Regional/store managers: Viewer hoặc quyền tiêu thụ phù hợp; giới hạn dữ liệu theo khu vực.
- Site administrators: nhóm nhỏ chịu trách nhiệm cấu hình site và quyền.

**Kiểm tra trước Production**

- Đối chiếu doanh thu với SQL/ERP.
- Kiểm tra grain, relationship và phép tính.
- Kiểm tra live/extract và độ mới dữ liệu.
- Kiểm tra permission và row-level security.
- Kiểm tra tải, thời gian mở dashboard và refresh.
- Kiểm tra quyền download/export.
- Kiểm tra owner, backup owner và quy trình sự cố.

Tableau Public không phù hợp vì nội dung công khai, trong khi dữ liệu bán hàng và thông tin khu vực là dữ liệu doanh nghiệp cần kiểm soát.

Để lựa chọn Server hay Cloud, công ty nên làm pilot với một nhóm workspace/report đại diện, đo hiệu năng, kiểm tra Bridge nếu dùng Cloud, tính chi phí tổng thể và đánh giá năng lực vận hành. Không nên quyết định chỉ vì Cloud ít công việc hạ tầng hoặc Server cho phép kiểm soát nhiều hơn.

## 17. Checklist trước khi lựa chọn và triển khai

### Vai trò sản phẩm

- [ ] Đã xác định Desktop là công cụ authoring trên máy tính.
- [ ] Đã xác định Server là nền tảng self-hosted.
- [ ] Đã xác định Cloud là nền tảng SaaS.
- [ ] Đã phân biệt Server on-premises với Server trên IaaS.
- [ ] Đã xác định có cần web authoring không.
- [ ] Đã kiểm tra tính năng web authoring có đáp ứng workbook hiện tại không.

### Dữ liệu và kết nối

- [ ] Đã lập danh sách nguồn dữ liệu và vị trí mạng.
- [ ] Đã chọn live hoặc extract theo yêu cầu.
- [ ] Đã xác định data source embedded hay published.
- [ ] Đã kiểm tra credentials và quyền truy cập nguồn.
- [ ] Nếu dùng Cloud với nguồn private, đã đánh giá Bridge.
- [ ] Đã kiểm tra connector và phương thức kết nối được hỗ trợ.
- [ ] Đã xác định owner của refresh và dữ liệu.

### Vận hành và quản trị

- [ ] Nếu dùng Server, đã có owner hạ tầng và kế hoạch backup/restore.
- [ ] Nếu dùng Server, đã có kế hoạch nâng cấp, giám sát và mở rộng.
- [ ] Nếu dùng Cloud, đã xác định site administrator và chính sách site.
- [ ] Đã thiết kế site/project theo nhóm nội dung.
- [ ] Đã phân quyền theo least privilege.
- [ ] Đã xác định Creator, Explorer, Viewer theo nhu cầu và entitlement.
- [ ] Đã kiểm thử row-level security và quyền download.
- [ ] Đã xác định người chịu trách nhiệm hỗ trợ người dùng.

### Phát hành

- [ ] Workbook được kiểm thử trước publish.
- [ ] Published data source có định nghĩa và owner.
- [ ] Project đích có permission đúng.
- [ ] Credentials và refresh được xác nhận.
- [ ] Người dùng truy cập được qua browser/mobile.
- [ ] Đã kiểm tra hiệu năng dưới tải đại diện.
- [ ] Có quy trình thay đổi và rollback.
- [ ] Có hướng dẫn người dùng và kênh hỗ trợ.

## 18. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Tableau hiện hành khi thiết kế kiến trúc và phân quyền:

1. [Tableau Product Overview](https://help.tableau.com/current/tableau/en-gb/tableau_product_overview.htm) — tổng quan Desktop, Server, Cloud, Prep và các sản phẩm liên quan.
2. [Tableau Deployment](https://help.tableau.com/current/blueprint/en-us/bp_deployment.htm) — so sánh Server on-premises, Server trên public cloud IaaS và Tableau Cloud SaaS.
3. [Publish Data Sources and Workbooks](https://help.tableau.com/current/pro/desktop/en-us/publish_overview.htm) — xuất bản workbook và data source từ Desktop.
4. [Web Authoring and Tableau Desktop Feature Comparison](https://help.tableau.com/current/pro/desktop/en-us/server_desktop_web_edit_differences.htm) — khác biệt giữa web authoring và Desktop.
5. [Tableau Cloud Connectivity with Bridge](https://help.tableau.com/current/online/en-us/to_sync_local_data.htm) — kết nối nguồn dữ liệu private qua Bridge.
6. [Tableau Bridge FAQ](https://help.tableau.com/current/online/en-us/to_bridge_faq.htm) — vai trò, kết nối và vận hành Bridge.
7. [Set Users’ Site Roles – Tableau Cloud](https://help.tableau.com/current/online/en-us/users_site_roles.htm) — Creator, Explorer, Viewer và quyền publish.
8. [Set Users’ Site Roles – Tableau Server](https://help.tableau.com/current/server/en-gb/users_site_roles.htm) — site role và quyền trên Server.
9. [Tableau Desktop Edition Comparison](https://help.tableau.com/current/pro/desktop/en-us/desktop_comparison.htm) — khác biệt giữa các edition Desktop.

**Ghi nhớ:** Desktop giúp tạo và kiểm tra nội dung phân tích; Server là nền tảng tổ chức tự triển khai và chịu trách nhiệm vận hành; Cloud là nền tảng SaaS do Tableau host, trong đó tổ chức vẫn quản lý site, quyền và dữ liệu. Hãy chọn công cụ theo công việc, chọn nền tảng theo yêu cầu hạ tầng và bảo mật, rồi kiểm tra kỹ quyền publish, kết nối nguồn và cách cập nhật dữ liệu trước khi phát hành.
