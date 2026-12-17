# Cấu hình gateway và thông tin xác thực cho nguồn tại chỗ

## Mục tiêu bài học

Power BI Service chạy trên nền tảng đám mây, trong khi dữ liệu doanh nghiệp có thể nằm trong SQL Server nội bộ, máy chủ tệp, hệ thống ERP hoặc cơ sở dữ liệu chỉ truy cập được trong mạng công ty. On-premises data gateway tạo cầu nối an toàn để Power BI Service truy vấn hoặc làm mới dữ liệu từ những nguồn đó.

Cài gateway mới chỉ là một phần công việc. Để semantic model hoạt động ổn định, người triển khai còn phải đăng ký gateway đúng tenant, chọn chế độ phù hợp, khai báo nguồn dữ liệu, cấu hình thông tin xác thực, cấp quyền truy cập, ánh xạ semantic model vào connection và kiểm thử refresh hoặc truy vấn trực tiếp.

Bài học này hướng dẫn **cấu hình gateway và thông tin xác thực cho nguồn tại chỗ** trong Power BI Service. Trọng tâm là quy trình triển khai có thể bàn giao cho đội BI và IT: chuẩn bị máy chủ, cài Standard mode, đăng ký gateway, tạo connection, nhập credentials, liên kết semantic model, kiểm tra vận hành và xử lý lỗi.

Sau bài học, bạn có thể:

- Giải thích luồng kết nối giữa Power BI Service, gateway và nguồn dữ liệu tại chỗ.
- Phân biệt Standard mode và Personal mode.
- Phân biệt tài khoản đăng ký gateway, tài khoản chạy Windows service và credentials truy cập nguồn.
- Chuẩn bị máy chủ gateway, mạng, driver và quyền truy cập.
- Cài đặt, đăng ký gateway và quản lý recovery key.
- Tạo gateway connection cho SQL Server và tệp trên mạng nội bộ.
- Cấu hình kiểu xác thực, privacy level và quyền sử dụng connection.
- Ánh xạ semantic model vào đúng gateway connection.
- Phân biệt yêu cầu của Import refresh, DirectQuery và SSO.
- Kiểm tra gateway, refresh history và các lỗi thường gặp.
- Thiết kế gateway cluster và quy trình vận hành có kiểm soát.

Bài thuộc chương **Power BI Service và phân quyền** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Công ty có SQL Server nội bộ tên máy chủ SQLBI01, instance REPORTING, cơ sở dữ liệu SalesDW; một tệp mục tiêu bán hàng nằm trên file server FS01. Gateway được cài trên máy chủ Windows luôn hoạt động tên PBI-GW01. Các tên máy chủ, tài khoản và đường dẫn trong bài là ví dụ, cần thay bằng thông tin đã được IT phê duyệt.

## 1. Gateway nằm ở đâu trong kiến trúc Power BI?

### 1.1. Luồng kết nối cơ bản

Power BI Service không tự truy cập được mạng LAN riêng của doanh nghiệp. Gateway được cài trên một máy Windows có thể kết nối đến cả Power BI cloud và nguồn dữ liệu nội bộ.

Luồng đơn giản:

~~~text
Power BI Desktop / Semantic model
              |
              v
        Power BI Service
              |
       Gateway connection
              |
              v
    On-premises data gateway
       (Windows service)
              |
       Mạng nội bộ doanh nghiệp
          /           \
         v             v
     SQL Server     File share
      SalesDW       Targets.xlsx
~~~

Gateway nhận yêu cầu từ dịch vụ đám mây qua kết nối outbound đã thiết lập, sau đó truy cập nguồn dữ liệu theo connector và credentials đã cấu hình. Gateway chuyển kết quả về Power BI Service để làm mới semantic model hoặc phục vụ truy vấn DirectQuery.

### 1.2. Gateway có lưu toàn bộ dữ liệu báo cáo không?

Gateway là thành phần trung gian kết nối. Nó không phải kho dữ liệu thay thế SQL Server và không phải nơi lưu trữ lâu dài semantic model.

- Với Import, gateway truy vấn nguồn và chuyển dữ liệu để Power BI Service nạp vào semantic model.
- Với DirectQuery, gateway chuyển tiếp truy vấn đến nguồn khi người dùng tương tác với báo cáo.
- Với live connection tới một số nguồn phân tích tại chỗ, gateway hỗ trợ dịch vụ đám mây kết nối đến máy chủ đó.

Dữ liệu Import được lưu trong semantic model trên dịch vụ theo kiến trúc Power BI. Dữ liệu DirectQuery vẫn được truy vấn từ nguồn theo yêu cầu. Hai chế độ có đặc điểm tải và yêu cầu vận hành khác nhau.

### 1.3. Khi nào cần gateway?

Gateway thường cần khi nguồn dữ liệu chỉ có thể truy cập từ mạng nội bộ hoặc máy chủ riêng, ví dụ:

- SQL Server trong trung tâm dữ liệu doanh nghiệp.
- Oracle, SAP hoặc cơ sở dữ liệu tại chỗ được connector hỗ trợ.
- Tệp Excel hoặc CSV trên file server nội bộ.
- Analysis Services chạy tại chỗ.
- Các nguồn dữ liệu nội bộ khác có connector tương thích.

Không phải mọi nguồn đều cần gateway. Nguồn cloud như một số dịch vụ SaaS hoặc SharePoint Online có thể kết nối trực tiếp qua cloud connection. Kiểm tra loại connector và cấu hình nguồn trước khi cài gateway.

## 2. Chọn đúng chế độ gateway

Power BI cung cấp hai chế độ cài đặt chính của on-premises data gateway.

### 2.1. Standard mode

Standard mode, còn gọi là chế độ enterprise, phù hợp với tổ chức và môi trường dùng chung.

Đặc điểm:

- Có thể được quản trị và chia sẻ cho nhiều người dùng được cấp quyền.
- Hỗ trợ các kịch bản Power BI phổ biến như Import refresh và DirectQuery khi connector hỗ trợ.
- Có thể tham gia gateway cluster để tăng khả năng sẵn sàng.
- Có thể được dùng bởi các dịch vụ Microsoft khác được hỗ trợ.
- Cho phép quản trị connection và quyền sử dụng theo nhóm.

Đây là lựa chọn thường phù hợp khi triển khai báo cáo sản xuất cho phòng ban hoặc toàn doanh nghiệp.

### 2.2. Personal mode

Personal mode được thiết kế cho một người dùng Power BI với nhu cầu cá nhân, thường tập trung vào Import refresh.

Đặc điểm:

- Gắn với người dùng cài đặt.
- Không phải mô hình gateway dùng chung cho tổ chức.
- Không hỗ trợ gateway cluster.
- Không phù hợp với yêu cầu chia sẻ quản trị và high availability.
- Không hỗ trợ các kịch bản DirectQuery như Standard mode.

Nếu báo cáo được chia sẻ cho nhóm, cần quản trị tập trung hoặc cần DirectQuery, hãy đánh giá Standard mode.

### 2.3. Bảng so sánh

| Tiêu chí | Standard mode | Personal mode |
|---|---|---|
| Mục đích | Tổ chức, dùng chung | Cá nhân |
| Quản trị tập trung | Có | Hạn chế |
| Chia sẻ gateway | Có, theo quyền | Không theo mô hình dùng chung |
| Gateway cluster | Có | Không |
| Import refresh | Có | Có |
| DirectQuery | Có, tùy connector/kịch bản | Không |
| Phù hợp cho production | Thường phù hợp | Thường không |

Không cài Personal mode chỉ vì thao tác nhanh hơn nếu yêu cầu thực tế là gateway doanh nghiệp.

## 3. Phân biệt ba danh tính thường bị nhầm lẫn

Đây là phần cần hiểu rõ trước khi cấu hình credentials.

### 3.1. Tài khoản đăng ký và quản trị gateway

Đây là tài khoản Microsoft Entra ID dùng để đăng nhập Power BI khi đăng ký gateway vào tenant. Tài khoản này xác định nơi gateway được đăng ký và ai có quyền quản trị ban đầu.

Tài khoản đăng ký không tự động là tài khoản được dùng để đăng nhập SQL Server hoặc đọc tệp nội bộ.

### 3.2. Tài khoản chạy Windows service

Gateway chạy dưới dạng Windows service trên máy gateway. Khi cài Standard mode, dịch vụ thường dùng tài khoản dịch vụ ảo mặc định của Windows cho gateway, trừ khi quản trị viên thay đổi theo chính sách tổ chức.

Tài khoản service chịu trách nhiệm chạy tiến trình gateway trên máy Windows. Nó khác với tài khoản đăng nhập Power BI Service và khác với credentials được cấu hình cho từng nguồn dữ liệu.

Chỉ thay đổi service account khi có yêu cầu vận hành rõ ràng, chẳng hạn chính sách quản lý service identity hoặc yêu cầu truy cập tài nguyên nội bộ đặc thù. Thay đổi phải được thực hiện bằng công cụ cấu hình gateway và theo hướng dẫn của IT.

### 3.3. Credentials truy cập nguồn dữ liệu

Đây là thông tin xác thực mà connection dùng để đăng nhập nguồn dữ liệu, ví dụ:

- Tài khoản Windows trong domain.
- Tài khoản SQL Server.
- Tài khoản cơ sở dữ liệu.
- OAuth2 hoặc organizational account nếu connector hỗ trợ.
- API key hoặc loại credentials khác theo connector.

Credentials cần có quyền tối thiểu cần thiết trên nguồn. Ví dụ, semantic model chỉ đọc dữ liệu bán hàng thì tài khoản nguồn thường chỉ cần quyền SELECT trên các bảng hoặc view được phép.

### 3.4. Bảng phân biệt

| Danh tính | Dùng ở đâu? | Mục đích |
|---|---|---|
| Tài khoản đăng ký gateway | Power BI Service / tenant | Đăng ký và quản trị gateway |
| Windows service account | Máy Windows cài gateway | Chạy dịch vụ gateway |
| Data source credentials | Connection của nguồn dữ liệu | Xác thực khi truy cập SQL, file share hoặc nguồn khác |
| Người xem báo cáo | Power BI Service | Xem báo cáo theo quyền và RLS |
| Danh tính SSO | Kết nối DirectQuery/live trong một số kịch bản | Chuyển danh tính người dùng đến nguồn khi được cấu hình |

Không nhập mật khẩu SQL vào trường service account. Không dùng tài khoản quản trị gateway thay cho tài khoản đọc dữ liệu nếu không có lý do và phê duyệt.

## 4. Chuẩn bị máy chủ gateway

### 4.1. Chọn máy luôn hoạt động

Gateway nên được cài trên máy Windows có tính sẵn sàng cao:

- Luôn bật trong thời gian cần refresh hoặc truy vấn.
- Kết nối mạng ổn định.
- Có thể truy cập Power BI cloud và nguồn dữ liệu nội bộ.
- Có đủ CPU, RAM, dung lượng và tài nguyên theo tải dự kiến.
- Được IT quản lý bản vá, antivirus, giám sát và sao lưu cấu hình cần thiết.

Không nên cài gateway production trên laptop của nhân viên, máy thường ngủ, máy hay đổi mạng hoặc máy có thể bị tắt khi người dùng nghỉ phép.

### 4.2. Kiểm tra hệ điều hành và kiến trúc

Dùng phiên bản Windows 64-bit được Microsoft hỗ trợ cho gateway. Cài gateway và các driver/connector cần thiết trên cùng máy. Kiểm tra yêu cầu hệ điều hành, phiên bản gateway và connector tại tài liệu Microsoft hiện hành trước khi triển khai.

Tránh cài trên domain controller nếu tổ chức có thể bố trí máy chủ riêng. Tách gateway khỏi workload không liên quan giúp việc bảo trì và xử lý hiệu năng rõ ràng hơn.

### 4.3. Kiểm tra quyền quản trị máy

Người cài đặt cần quyền phù hợp để cài phần mềm và đăng ký Windows service. Việc cài đặt thường cần quyền local administrator trên máy Windows.

Quyền local administrator để cài gateway không có nghĩa tài khoản đó cần quyền quản trị cơ sở dữ liệu. Hai miền quyền phải được tách riêng.

### 4.4. Kiểm tra mạng outbound

Gateway cần kết nối outbound đến các dịch vụ Azure/Power BI để duy trì kết nối và chuyển dữ liệu. Thông thường gateway sử dụng TCP 443 và có thể sử dụng các cổng outbound khác như 5671–5672 hoặc 9350–9354 tùy cấu hình mạng và phương thức kết nối.

- Không mở inbound port từ Internet vào máy gateway chỉ để Power BI kết nối.
- Phối hợp với IT/network team để cho phép các endpoint và cổng outbound được Microsoft công bố cho tenant/khu vực.
- Nếu firewall chặn các cổng relay, gateway có thể sử dụng chế độ HTTPS qua 443 khi cấu hình phù hợp.
- Dùng Network ports test trong ứng dụng cấu hình gateway để kiểm tra kết nối.

Danh sách endpoint và yêu cầu mạng có thể thay đổi. Không sao chép một danh sách IP tĩnh cũ vào firewall rule mà chưa kiểm tra tài liệu hiện hành.

### 4.5. Cài driver và kiểm tra đường tới nguồn

Trên máy gateway:

- Cài provider/driver 64-bit tương ứng với connector.
- Kiểm tra DNS phân giải được server.
- Kiểm tra port tới SQL Server hoặc file server.
- Kiểm tra chứng chỉ TLS nếu nguồn dùng kết nối mã hóa.
- Kiểm tra đồng hồ hệ thống và đồng bộ thời gian.
- Kiểm tra máy gateway có truy cập được cùng server/database hoặc đường dẫn như cấu hình Desktop.

Một kết nối thành công từ máy cá nhân không chứng minh gateway server cũng truy cập được nguồn.

## 5. Cài đặt và đăng ký Standard gateway

### 5.1. Tải bộ cài từ Microsoft

Tải on-premises data gateway từ trang tải chính thức của Microsoft hoặc trang quản trị Power BI được tổ chức hướng dẫn. Không tải bộ cài từ nguồn chia sẻ không rõ xuất xứ.

Kiểm tra phiên bản và yêu cầu hệ thống trước khi chạy installer.

### 5.2. Chọn chế độ cài đặt

1. Đăng nhập máy chủ gateway bằng tài khoản có quyền cài phần mềm.
2. Chạy installer.
3. Chọn Standard mode.
4. Chọn vị trí cài đặt theo quy định máy chủ.
5. Chấp nhận điều khoản và hoàn tất cài đặt.
6. Mở ứng dụng On-premises data gateway.

Không chọn Personal mode cho gateway dùng chung của phòng BI.

### 5.3. Đăng nhập tenant

Trong ứng dụng gateway:

1. Đăng nhập bằng tài khoản Microsoft Entra ID của tổ chức.
2. Chọn đăng ký gateway mới hoặc thao tác phù hợp nếu đang khôi phục/chuyển quyền quản trị một gateway hiện có.
3. Xác nhận tenant và khu vực dịch vụ.
4. Nhập tên gateway dễ nhận biết, ví dụ GW-BI-PROD.
5. Tạo và xác nhận recovery key.

Tên gateway nên thể hiện môi trường hoặc mục đích, ví dụ GW-BI-PROD, GW-BI-TEST. Không đặt tên theo tên cá nhân của nhân viên.

### 5.4. Chọn khu vực phù hợp

Gateway được đăng ký vào khu vực dịch vụ tương ứng với tenant Power BI. Chọn đúng khu vực mà tổ chức sử dụng. Nếu gateway và tenant nằm sai khu vực, việc quản trị và định tuyến có thể không đúng kỳ vọng.

Không tự chọn khu vực dựa trên vị trí địa lý của người cài; hãy theo tenant và cấu hình tổ chức.

### 5.5. Lưu recovery key

Recovery key được dùng cho các thao tác khôi phục gateway hoặc thêm node vào cluster. Nó không phải mật khẩu đăng nhập SQL Server và không phải mật khẩu tài khoản Windows service.

- Lưu key trong kho bí mật được tổ chức phê duyệt.
- Chỉ cấp quyền cho quản trị viên gateway có trách nhiệm.
- Không ghi key vào Markdown, ticket công khai, email nhóm hoặc repository.
- Không gửi key cho người không có nhiệm vụ quản trị.
- Kiểm tra quy trình khôi phục và người giữ key trước khi đưa gateway vào production.

Nếu mất recovery key, khả năng khôi phục cấu hình và credentials có thể bị ảnh hưởng. Hãy bảo quản như một bí mật vận hành quan trọng.

## 6. Cấu hình Windows service và kiểm tra trạng thái gateway

### 6.1. Kiểm tra dịch vụ Windows

Mở Services trên máy gateway và kiểm tra dịch vụ On-premises data gateway đang ở trạng thái Running. Có thể dùng ứng dụng cấu hình gateway để xem trạng thái và thông tin service.

Nếu service dừng:

- Xem Windows Event Viewer.
- Kiểm tra quyền service account.
- Kiểm tra cập nhật Windows hoặc gateway gần nhất.
- Kiểm tra antivirus hoặc chính sách endpoint.
- Kiểm tra lỗi mạng và proxy.

### 6.2. Có cần đổi service account không?

Không đổi tài khoản chạy gateway chỉ vì credentials SQL không đăng nhập được. Trước tiên xác định lỗi nằm ở data source credentials, quyền database, quyền file share hay service runtime.

Nếu chính sách yêu cầu dùng tài khoản domain hoặc managed service identity, thực hiện thay đổi bằng công cụ cấu hình gateway và kiểm tra lại mọi connection. Không sửa trực tiếp Log On As trong Services nếu chưa theo quy trình gateway, vì cấu hình service và quyền cần thiết có thể không được cập nhật đồng bộ.

### 6.3. Kiểm tra network ports

Trong ứng dụng gateway, chạy Network ports test nếu có. Kết quả giúp xác định gateway có thể kết nối đến các dịch vụ cần thiết hay không.

Nếu test thất bại:

1. Ghi lại endpoint/cổng bị lỗi.
2. Kiểm tra proxy và firewall outbound.
3. Kiểm tra DNS và TLS inspection.
4. Làm việc với network team để cho phép endpoint được Microsoft yêu cầu.
5. Chạy lại test sau khi thay đổi.

Không tự mở cổng inbound rộng để xử lý lỗi outbound.

## 7. Tạo gateway cluster cho môi trường production

### 7.1. Vì sao cần cluster?

Một gateway đơn lẻ có thể trở thành điểm lỗi duy nhất. Nếu máy chủ dừng, semantic model không thể refresh qua gateway đó và DirectQuery có thể không hoạt động.

Standard gateway hỗ trợ cluster gồm nhiều node để tăng khả năng sẵn sàng và phân phối tải theo cấu hình.

### 7.2. Mô hình hai node

Ví dụ:

~~~text
                 Power BI Service
                        |
                 Gateway cluster
                  GW-BI-PROD
                    /     \
                   v       v
              PBI-GW01  PBI-GW02
                   \       /
                    \     /
                     v   v
               SQLBI01 / FS01
~~~

Hai node nên đặt trên hai máy độc lập, cùng có đường mạng và driver cần thiết để truy cập nguồn. Cài hai node trên cùng một máy vật lý không tạo ra khả năng dự phòng thực chất.

### 7.3. Thêm node vào cluster

Quy trình tổng quát:

1. Chuẩn bị máy Windows thứ hai.
2. Cài cùng loại Standard gateway.
3. Đăng nhập tenant bằng tài khoản được phép quản trị.
4. Chọn thêm vào gateway cluster hiện có.
5. Chọn cluster đúng.
6. Nhập recovery key của cluster.
7. Hoàn tất đăng ký và kiểm tra trạng thái node.
8. Kiểm tra phiên bản gateway và driver trên các node.

Các node trong cluster cần được duy trì tương thích và cập nhật theo kế hoạch. Đừng để một node dùng driver hoặc phiên bản quá khác biệt làm lỗi chỉ xảy ra ngẫu nhiên theo node.

### 7.4. Phân phối yêu cầu và failover

Tùy cấu hình cluster, quản trị viên có thể bật phân phối yêu cầu qua các node đang hoạt động. Nếu một node không khả dụng, các node còn lại có thể tiếp tục phục vụ theo cơ chế cluster.

Cluster không tự sửa lỗi nguồn dữ liệu. Nếu SQL Server dừng hoặc credentials hết hạn, mọi node đều có thể thất bại. High availability của gateway không thay thế high availability của SQL Server, file server hoặc mạng.

### 7.5. Khi nào chưa cần cluster?

Một môi trường thử nghiệm nhỏ có thể bắt đầu bằng một Standard gateway. Trước khi production, đánh giá:

- Tần suất refresh.
- Mức quan trọng của báo cáo.
- Tải DirectQuery đồng thời.
- Thời gian gián đoạn chấp nhận được.
- Khả năng bảo trì máy chủ.
- Chi phí vận hành node thứ hai.

## 8. Tạo connection cho SQL Server tại chỗ

### 8.1. Chuẩn bị thông tin nguồn

Ví dụ kết nối:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Connector | SQL Server |
| Server | SQLBI01\REPORTING |
| Database | SalesDW |
| Authentication | Windows hoặc Database theo chính sách |
| Privacy level | Organizational |
| Connection name | SQL-SalesDW-Prod |

Tên server và database phải nhất quán với thông tin kết nối được semantic model sử dụng trong Power BI Desktop. Nếu Desktop dùng tên FQDN, gateway connection cũng cần dùng cùng tên đó; không tùy tiện đổi sang IP hoặc alias khác.

### 8.2. Mở Manage connections and gateways

Trong Power BI Service/Fabric portal, mở phần Manage connections and gateways. Tên và vị trí menu có thể thay đổi theo phiên bản giao diện.

Chọn tạo connection mới, loại On-premises, sau đó chọn gateway cluster hoặc gateway đã đăng ký.

### 8.3. Khai báo connection

1. Chọn Data source type = SQL Server.
2. Nhập Server.
3. Nhập Database.
4. Chọn Authentication method.
5. Nhập credentials theo phương thức đã chọn.
6. Chọn Privacy level phù hợp.
7. Đặt tên connection có ý nghĩa.
8. Lưu và kiểm tra trạng thái kết nối.

Không đưa mật khẩu vào tên connection hoặc phần mô tả. Không lưu password trong file PBIX, tài liệu hướng dẫn hoặc script không được bảo vệ.

### 8.4. Chọn authentication method

Các phương thức có thể xuất hiện tùy connector:

- **Windows:** xác thực bằng danh tính Windows/domain được cấu hình.
- **Basic/Database:** dùng username và password của hệ thống nguồn nếu connector hỗ trợ.
- **OAuth2/Organizational account:** dùng tài khoản tổ chức với connector hỗ trợ.
- **Key:** dùng API key hoặc secret theo connector.
- **Anonymous:** chỉ dùng khi nguồn thực sự cho phép truy cập ẩn danh.

Chọn phương thức khớp với cách nguồn được bảo vệ. Không chọn Anonymous để vượt qua lỗi đăng nhập.

### 8.5. Cấp quyền tối thiểu trên SQL Server

Ví dụ tài khoản đọc dữ liệu DOMAIN\svc_pbi_refresh chỉ cần quyền SELECT trên schema báo cáo:

- Có quyền kết nối database SalesDW.
- Có quyền SELECT trên view hoặc bảng cần dùng.
- Không cần sysadmin.
- Không cần quyền ghi nếu semantic model chỉ đọc.
- Không dùng tài khoản cá nhân của nhân viên cho refresh production nếu có tài khoản kỹ thuật được quản lý.

Tên tài khoản là minh họa. Tài khoản thực tế phải được IT/DBA tạo và cấp quyền theo chính sách.

## 9. Cấu hình credentials và privacy level

### 9.1. Credentials được gắn với connection

Trong Standard gateway, thông tin xác thực được cấu hình cho data source connection. Semantic model được ánh xạ tới connection tương ứng. Khi credentials hết hạn hoặc mật khẩu đổi, quản trị viên cập nhật connection theo quy trình được phép.

Một connection có thể được nhiều semantic model sử dụng nếu nguồn và quyền truy cập phù hợp. Không chia sẻ connection rộng hơn phạm vi cần thiết.

### 9.2. Privacy level

Các mức privacy phổ biến gồm:

- **Private:** dữ liệu nhạy cảm, không nên kết hợp tự do với nguồn khác.
- **Organizational:** dữ liệu nội bộ của tổ chức.
- **Public:** dữ liệu công khai, có thể chia sẻ rộng hơn.

Chọn mức theo phân loại dữ liệu và chính sách bảo mật. Không chọn Public chỉ để bỏ qua lỗi Formula.Firewall hoặc lỗi kết hợp nguồn. Khi Power Query kết hợp nhiều nguồn, privacy level ảnh hưởng cách dữ liệu được chia sẻ giữa các nguồn trong quá trình đánh giá truy vấn.

### 9.3. Cập nhật credentials khi đổi mật khẩu

Khi mật khẩu tài khoản nguồn thay đổi:

1. Xác nhận tài khoản mới vẫn được cấp quyền trên nguồn.
2. Mở Manage connections and gateways.
3. Chọn connection tương ứng.
4. Sửa credentials theo phương thức xác thực.
5. Lưu thay đổi.
6. Kiểm tra connection.
7. Chạy refresh thử hoặc truy vấn kiểm tra.
8. Xác nhận refresh history thành công.

Không chỉ cập nhật password trong máy gateway hoặc Windows Credential Manager nếu connection trên Power BI Service vẫn giữ credentials cũ.

### 9.4. Credentials và recovery key là hai thứ khác nhau

- Credentials xác thực khi truy cập SQL Server, file share hoặc nguồn khác.
- Recovery key bảo vệ khả năng khôi phục gateway và thêm node cluster.
- Tài khoản đăng nhập Power BI quản trị gateway xác định quyền quản trị trong tenant.

Không dùng một giá trị thay cho giá trị khác và không chia sẻ recovery key như thể đó là password nguồn dữ liệu.

## 10. Cấu hình nguồn tệp trên file server

### 10.1. Dùng UNC path thay cho mapped drive

Giả sử file Excel nằm tại:

~~~text
\\FS01\BIShare\Targets\Targets.xlsx
~~~

Nên dùng đường dẫn UNC như trên trong Power Query. Tránh dùng ổ đĩa mạng được ánh xạ trong phiên đăng nhập của người dùng, ví dụ Z:\Targets.xlsx, vì mapped drive có thể không tồn tại trong phiên Windows service của gateway.

### 10.2. Kiểm tra quyền truy cập thư mục

Xác nhận:

- File server FS01 có thể được phân giải qua DNS từ máy gateway.
- Máy gateway truy cập được share.
- Tài khoản được cấu hình cho nguồn có quyền đọc file và thư mục cha.
- Tệp không bị khóa bởi ứng dụng hoặc quy trình ghi dữ liệu.
- Đường dẫn trong PBIX và connection trên Service nhất quán.
- Định dạng và connector của tệp được gateway hỗ trợ.

Không dựa vào việc người cài gateway mở được file trong File Explorer để kết luận service cũng có quyền.

### 10.3. Quyền Share và NTFS

Với Windows file share, quyền truy cập thực tế chịu ảnh hưởng của cả quyền share và quyền NTFS. Tài khoản cần được cấp quyền đọc ở cả hai lớp theo chính sách file server.

Chỉ cấp quyền đọc cho thư mục và tệp cần thiết. Không cấp quyền Full Control toàn bộ share cho tài khoản refresh nếu không có lý do.

### 10.4. Tệp trên SharePoint Online khác file share nội bộ

Tệp SharePoint Online là nguồn cloud. Tùy connector và cách xác thực, có thể dùng cloud connection trực tiếp mà không cần on-premises gateway. Tệp trên đường dẫn UNC của file server nội bộ thường cần gateway để dịch vụ cloud truy cập.

Không đổi đường dẫn từ SharePoint URL sang ổ đĩa đồng bộ OneDrive trên máy gateway nếu không có thiết kế được hỗ trợ. Hãy chọn connector tương ứng với nơi dữ liệu thực sự được lưu.

## 11. Ánh xạ semantic model vào gateway connection

### 11.1. Vì sao phải ánh xạ?

Cài gateway và tạo connection chưa có nghĩa semantic model tự biết phải dùng connection nào. Trong Power BI Service, cần ánh xạ nguồn của semantic model vào connection phù hợp.

### 11.2. Mở cài đặt semantic model

Trong workspace:

1. Tìm semantic model cần cấu hình.
2. Mở Settings.
3. Tìm phần Gateway and cloud connections hoặc phần quản lý kết nối tương ứng.
4. Chọn gateway/connection đã tạo.
5. Kiểm tra nguồn trong semantic model được ánh xạ tới connection.
6. Lưu cấu hình.

Tên nhóm và giao diện có thể thay đổi theo bản phát hành. Nguyên tắc là semantic model phải dùng đúng connection có loại nguồn, server/database và credentials tương ứng.

### 11.3. Server và database phải khớp

Ví dụ, nếu Power BI Desktop kết nối:

- Server: SQLBI01\REPORTING
- Database: SalesDW

thì connection trên gateway phải dùng đúng thông tin tương ứng. Nếu Desktop dùng SQLBI01.corp.example nhưng gateway khai báo SQLBI01, việc ánh xạ có thể không nhận diện là cùng nguồn.

Kiểm tra các chi tiết:

- Tên máy chủ, FQDN, alias hoặc instance.
- Database.
- Connector.
- Đường dẫn file.
- Loại xác thực.
- Nguồn được tham chiếu trong Power Query.

Nếu có nhiều nguồn, phải ánh xạ từng nguồn cần gateway; không cho rằng một connection SQL sẽ bao phủ cả file share.

### 11.4. Kiểm tra trạng thái mapping

Sau khi ánh xạ:

- Gateway/connection phải ở trạng thái khả dụng.
- Semantic model phải nhận diện được nguồn.
- Không còn cảnh báo chưa cấu hình connection.
- Credentials phải hợp lệ.
- Chạy refresh hoặc truy vấn thử để xác nhận.

Nếu semantic model không thấy gateway phù hợp, kiểm tra quyền sử dụng connection, loại nguồn, server/database và tenant đăng ký.

## 12. Phân biệt Import refresh, DirectQuery và SSO

### 12.1. Import mode

Với Import:

- Gateway truy vấn nguồn khi semantic model refresh.
- Dữ liệu được nạp vào semantic model trên Power BI Service.
- Sau khi refresh hoàn tất, người xem truy vấn dữ liệu đã import trong semantic model.
- Gateway cần hoạt động tại thời điểm refresh.

Nếu refresh theo lịch, máy gateway và nguồn dữ liệu phải sẵn sàng trong khung giờ đó.

### 12.2. DirectQuery

Với DirectQuery:

- Truy vấn được gửi về nguồn khi báo cáo cần dữ liệu.
- Gateway là thành phần trên đường truy vấn đối với nguồn tại chỗ.
- Độ trễ và tải trên nguồn ảnh hưởng trực tiếp trải nghiệm báo cáo.
- Gateway và nguồn phải sẵn sàng trong lúc người dùng tương tác.

DirectQuery cần kiểm thử tải, concurrency, timeout và hiệu năng truy vấn. Không mặc định rằng một gateway đủ năng lực chỉ vì refresh Import chạy thành công.

### 12.3. Single sign-on (SSO)

Một số kịch bản DirectQuery hoặc live connection có thể cần chuyển danh tính người dùng cuối đến nguồn dữ liệu. Với nguồn Windows/Analysis Services, việc này có thể yêu cầu Kerberos và constrained delegation hoặc cấu hình SSO riêng theo connector.

SSO không chỉ là nhập username/password vào gateway connection. Cần cấu hình đúng SPN, delegation, danh tính dịch vụ và quyền nguồn theo hướng dẫn của IT/Microsoft.

### 12.4. Credentials cố định và SSO khác nhau

| Kịch bản | Danh tính nguồn được sử dụng |
|---|---|
| Import refresh với credentials của connection | Tài khoản đã cấu hình trên connection |
| DirectQuery không dùng SSO | Credentials/identity được cấu hình theo connector và connection |
| DirectQuery có SSO | Danh tính người dùng được chuyển tiếp theo cơ chế SSO được hỗ trợ |
| Người xem báo cáo | Quyền Power BI và RLS vẫn áp dụng trong dịch vụ |

Không bật SSO nếu chưa có cấu hình Kerberos/connector tương ứng. Không kết luận rằng mọi người xem báo cáo sẽ truy cập nguồn bằng tài khoản cá nhân chỉ vì họ có quyền xem report.

## 13. Lên lịch refresh và kiểm tra lần chạy đầu

### 13.1. Chạy refresh thủ công trước

Sau khi mapping hoàn tất:

1. Mở semantic model.
2. Chạy Refresh now.
3. Theo dõi trạng thái.
4. Mở Refresh history.
5. Kiểm tra thời gian bắt đầu, thời gian kết thúc và chi tiết lỗi nếu có.
6. Đối chiếu số dòng, kỳ dữ liệu và tổng KPI với nguồn.

Không bật lịch refresh production trước khi lần chạy thủ công thành công và kết quả được kiểm tra.

### 13.2. Cấu hình lịch refresh

Trong Settings của semantic model, mở phần Scheduled refresh:

- Chọn tần suất phù hợp.
- Chọn múi giờ.
- Chọn các khung giờ ít tải nguồn.
- Xác định người nhận thông báo lỗi.
- Phối hợp lịch refresh với thời gian hoàn tất ETL nguồn.
- Không lên lịch trước khi dữ liệu nguồn hoàn tất.

Số lần refresh tối đa và khả năng của lịch phụ thuộc loại license/capacity và chính sách dịch vụ. Kiểm tra giới hạn hiện hành của tenant trước khi thiết kế SLA.

### 13.3. Incremental refresh

Nếu semantic model dùng incremental refresh, gateway vẫn cần truy cập nguồn cho các partition được refresh. Kiểm tra query folding, tham số RangeStart/RangeEnd và hiệu năng nguồn. Không mặc định incremental refresh sẽ giảm tải nếu truy vấn không fold hoặc nguồn phải quét toàn bảng.

### 13.4. Kiểm tra freshness

Ngoài trạng thái Success, cần kiểm tra dữ liệu có thực sự mới:

- Ngày giao dịch lớn nhất.
- Batch nguồn mới nhất.
- Tổng số dòng.
- Tổng doanh thu hoặc chỉ tiêu kiểm soát.
- Số dòng lỗi hoặc chưa ánh xạ.
- Thời gian dữ liệu được hoàn tất.

Refresh thành công nhưng nguồn chưa nạp dữ liệu mới vẫn có thể tạo báo cáo cũ.

## 14. Phân quyền gateway và connection

### 14.1. Gateway administrator

Gateway administrator có quyền quản trị gateway hoặc cluster theo phạm vi được cấp. Họ có thể quản lý người dùng, cấu hình và connection tùy vai trò.

Không cấp quyền admin gateway cho mọi người chỉ vì họ cần refresh một semantic model.

### 14.2. Connection user

Người dùng hoặc nhóm cần được cấp quyền sử dụng connection theo cơ chế quản trị của Power BI. Họ không nhất thiết phải là gateway administrator.

Cấp quyền theo nhóm BI được quản lý, tránh cấp cho tài khoản cá nhân không còn phụ trách.

### 14.3. Workspace permission không tự động đồng nghĩa gateway permission

Người có quyền Contributor/Member trong workspace không mặc nhiên có quyền quản trị gateway hoặc sử dụng mọi connection. Kiểm tra quyền gateway/connection riêng.

Ngược lại, quyền sử dụng connection cũng không tự động cấp quyền xem mọi báo cáo trong workspace. Quyền workspace, quyền semantic model và RLS là các lớp khác nhau.

### 14.4. Nguyên tắc least privilege

- Chỉ quản trị viên hạ tầng/BI được quản lý gateway.
- Chỉ nhóm được phê duyệt được dùng connection.
- Tài khoản nguồn chỉ có quyền đọc cần thiết.
- Không dùng tài khoản domain admin hoặc SQL sysadmin cho refresh thường xuyên.
- Thu hồi quyền khi nhân sự chuyển vai trò hoặc rời tổ chức.
- Có người thay thế để quản trị gateway khi người cài ban đầu nghỉ việc.

## 15. Bảo mật và vận hành credentials

### 15.1. Không lưu mật khẩu trong PBIX hoặc repository

Không viết password, token, API key hoặc recovery key vào:

- File PBIX.
- M query hoặc DAX.
- Tài liệu hướng dẫn.
- Git repository.
- Ticket công khai.
- Ảnh chụp màn hình chia sẻ rộng.

Cấu hình credentials trong giao diện quản trị được hỗ trợ và tuân theo quy trình secret management của tổ chức.

### 15.2. Dùng tài khoản kỹ thuật có vòng đời quản lý

Nếu chính sách cho phép, dùng tài khoản kỹ thuật riêng cho refresh production:

- Có owner nghiệp vụ và owner kỹ thuật.
- Có mô tả mục đích.
- Có quyền tối thiểu.
- Có quy trình thay đổi/rotation mật khẩu.
- Có cảnh báo khi tài khoản sắp hết hạn hoặc bị khóa.
- Không phụ thuộc vào tài khoản cá nhân của nhân viên.

Nếu dùng managed identity hoặc cơ chế xác thực hiện đại, xác nhận connector và nguồn hỗ trợ trước khi triển khai.

### 15.3. Xoay vòng credentials

Khi thay mật khẩu hoặc secret:

1. Phối hợp DBA/IT cập nhật quyền và secret mới.
2. Cập nhật connection trên Power BI Service.
3. Kiểm tra connection.
4. Chạy refresh thử.
5. Xác nhận không còn sử dụng secret cũ.
6. Cập nhật kho bí mật và nhật ký thay đổi.

Không xoay vòng đồng loạt khi chưa biết semantic model nào đang dùng connection đó.

### 15.4. Recovery key và backup vận hành

Recovery key phải được lưu trong kho bí mật. Tài liệu vận hành nên ghi:

- Tên gateway và cluster.
- Máy chủ chứa từng node.
- Tenant/khu vực.
- Người quản trị chính và dự phòng.
- Nguồn dữ liệu đang phục vụ.
- Phiên bản gateway và driver.
- Nơi lưu recovery key (không ghi chính key).
- Ngày kiểm tra khôi phục gần nhất.

## 16. Xử lý lỗi thường gặp

### 16.1. Gateway offline

Nguyên nhân có thể:

- Windows service dừng.
- Máy chủ tắt hoặc mất mạng.
- Firewall/proxy chặn outbound.
- DNS hoặc TLS có vấn đề.
- Phiên bản gateway quá cũ hoặc service lỗi.

Cách kiểm tra:

1. Kiểm tra máy PBI-GW01 còn hoạt động.
2. Kiểm tra Windows service.
3. Chạy Network ports test.
4. Xem Event Viewer và gateway logs.
5. Kiểm tra thay đổi firewall/proxy.
6. Khởi động lại service theo quy trình vận hành nếu cần.

### 16.2. Invalid credentials

Nguyên nhân:

- Password đã đổi.
- Tài khoản bị khóa hoặc hết hạn.
- Authentication method không đúng.
- Tài khoản chưa được cấp quyền database.
- SQL Server không chấp nhận loại xác thực đã chọn.

Cách xử lý:

- Xác minh tài khoản với IT/DBA.
- Kiểm tra quyền nguồn bằng đúng danh tính.
- Cập nhật credentials trong connection.
- Test connection rồi refresh lại.

Không thay credentials bằng tài khoản quản trị cao hơn để che lỗi phân quyền.

### 16.3. Không tìm thấy gateway phù hợp

Kiểm tra:

- Gateway đăng ký đúng tenant chưa.
- Gateway có online không.
- Semantic model và gateway có cùng loại connector không.
- Server/database hoặc file path có khớp không.
- Người sở hữu semantic model có quyền sử dụng connection không.
- Connection có đang được chia sẻ cho nhóm cần thiết không.

### 16.4. Server hoặc database không khớp

Power BI Desktop có thể kết nối bằng tên server khác với connection trên Service. So sánh chính xác:

- Hostname.
- FQDN.
- Instance.
- Port nếu có.
- Database.
- Alias.
- Đường dẫn file.

Sửa nguồn trong Desktop hoặc tạo connection khớp theo kiến trúc đã thống nhất, sau đó publish lại nếu metadata nguồn thay đổi.

### 16.5. File không truy cập được

Kiểm tra:

- Dùng UNC path thay cho mapped drive.
- Share và NTFS permissions.
- Máy gateway truy cập được file server.
- Tệp có tồn tại đúng đường dẫn.
- Tệp không bị khóa hoặc di chuyển.
- Credentials và service identity có quyền cần thiết theo connector.

### 16.6. Missing driver hoặc provider

Cài driver 64-bit tương thích trên máy gateway. Kiểm tra phiên bản provider, DSN và connector. Nếu Desktop chạy được nhưng gateway lỗi, so sánh driver trên máy người dùng với máy gateway.

### 16.7. Kerberos/SSO failure

Kiểm tra SPN, delegation, service identity, domain trust và cấu hình SSO theo connector. Thu thập thông tin từ IT/AD admin; không bật delegation rộng cho toàn bộ dịch vụ chỉ để thử.

### 16.8. Privacy level hoặc Formula.Firewall

Khi Power Query kết hợp nhiều nguồn, privacy level có thể ngăn việc truyền dữ liệu giữa các nguồn. Kiểm tra:

- Nguồn nào được kết hợp.
- Privacy level từng nguồn.
- Kiến trúc staging và query folding.
- Quy tắc bảo vệ dữ liệu của tổ chức.

Không đặt tất cả nguồn thành Public để loại bỏ lỗi. Chỉ thay privacy level khi phân loại dữ liệu và chính sách cho phép.

### 16.9. Timeout hoặc refresh chậm

Kiểm tra:

- Thời gian truy vấn nguồn.
- Query folding.
- Số partition cần refresh.
- Tải CPU/RAM của gateway.
- Tải SQL Server.
- Số yêu cầu đồng thời.
- Mạng giữa gateway và nguồn.
- Lịch refresh có chồng nhiều semantic model hay không.

Tối ưu truy vấn và lịch chạy trước khi tăng tài nguyên máy chủ một cách thiếu căn cứ.

## 17. Kiểm tra vận hành và giám sát

### 17.1. Health check định kỳ

Một checklist vận hành có thể gồm:

- Gateway cluster online.
- Tất cả node mong đợi đang hoạt động.
- Windows service đang Running.
- Network ports test thành công.
- Driver còn được hỗ trợ.
- Credentials không hết hạn.
- Connection có thể test thành công.
- Refresh history không có lỗi bất thường.
- Thời gian refresh nằm trong SLA.
- Snapshot/batch nguồn đã hoàn tất trước khi refresh.

### 17.2. Theo dõi tải

Với workload lớn, theo dõi:

- CPU và RAM trên từng node.
- Số truy vấn đồng thời.
- Thời gian xử lý query.
- Queue và timeout.
- Dung lượng và tốc độ mạng.
- Log gateway.
- Thời điểm refresh trùng nhau.

Nếu DirectQuery có độ trễ cao, cần phân tích cả nguồn dữ liệu và gateway. Không mặc định gateway là nguyên nhân duy nhất.

### 17.3. Cập nhật gateway

Lên kế hoạch cập nhật theo chu kỳ:

1. Kiểm tra release và ghi chú phiên bản.
2. Kiểm tra driver/connector tương thích.
3. Thử cập nhật trên môi trường không production nếu có.
4. Cập nhật node theo quy trình cluster.
5. Kiểm tra connection và refresh sau cập nhật.
6. Theo dõi lỗi mới phát sinh.

Không để gateway production quá lâu không được cập nhật, nhưng cũng không cập nhật đột xuất mà không có cửa sổ thay đổi và kiểm thử.

### 17.4. Nhật ký thay đổi

Ghi lại:

- Ai thay đổi connection hoặc credentials.
- Nguồn nào bị ảnh hưởng.
- Lý do và thời điểm.
- Kết quả kiểm tra sau thay đổi.
- Người phê duyệt.
- Kế hoạch rollback nếu có.

Không ghi password hoặc recovery key vào nhật ký.

## 18. Quy trình triển khai hoàn chỉnh cho tình huống mẫu

Giả sử cần làm mới semantic model Sales Analytics từ SQL Server SalesDW và đọc Targets.xlsx trên file server.

### Bước 1 — Chuẩn bị

- Máy gateway: PBI-GW01.
- SQL Server: SQLBI01\REPORTING.
- Database: SalesDW.
- File: \\FS01\BIShare\Targets\Targets.xlsx.
- Tài khoản đọc SQL: DOMAIN\svc_pbi_refresh (ví dụ).
- Gateway mode: Standard.
- Tên gateway: GW-BI-PROD.

### Bước 2 — Cài và đăng ký gateway

Cài Standard mode trên PBI-GW01, đăng nhập tenant, đăng ký GW-BI-PROD, tạo recovery key và lưu trong kho bí mật được phê duyệt.

### Bước 3 — Kiểm tra mạng và driver

Đảm bảo PBI-GW01 truy cập được SQLBI01 và FS01, có driver cần thiết, outbound đến dịch vụ Power BI hoạt động và Windows service đang Running.

### Bước 4 — Tạo SQL connection

Tạo connection SQL Server với:

- Server: SQLBI01\REPORTING.
- Database: SalesDW.
- Authentication: phương thức được DBA phê duyệt.
- Credentials: tài khoản kỹ thuật chỉ đọc.
- Privacy: Organizational.

Test connection và xác nhận quyền SELECT.

### Bước 5 — Tạo file connection

Tạo connection cho file share hoặc cấu hình nguồn file theo connector hỗ trợ:

- Path: \\FS01\BIShare\Targets\Targets.xlsx.
- Credentials: tài khoản có quyền đọc share và NTFS.
- Privacy: Organizational.

Kiểm tra đường dẫn được Power BI Desktop và gateway sử dụng nhất quán.

### Bước 6 — Ánh xạ semantic model

Trong Settings của semantic model Sales Analytics, mở Gateway and cloud connections, ánh xạ nguồn SQL tới SQL connection và nguồn file tới file connection tương ứng. Lưu cấu hình.

### Bước 7 — Kiểm thử refresh

Chạy Refresh now, kiểm tra Refresh history, số dòng, ngày dữ liệu mới nhất, tổng doanh thu và tổng mục tiêu. Chỉ bật lịch refresh sau khi kết quả được xác nhận.

### Bước 8 — Bàn giao vận hành

Ghi tên gateway, node, connection, owner, quyền sử dụng, nguồn, lịch refresh, recovery key location, quy trình rotation credentials và người liên hệ IT/DBA. Không ghi bí mật vào tài liệu bàn giao.

## 19. Bài tập thực hành

Dùng tình huống minh họa trong bài:

- Gateway host: PBI-GW01.
- Gateway name: GW-BI-PROD.
- SQL Server: SQLBI01\REPORTING.
- Database: SalesDW.
- File share: \\FS01\BIShare\Targets\Targets.xlsx.
- Mode: Standard.
- Tài khoản SQL kỹ thuật chỉ đọc do DBA quản lý.

### Bài 1 — Hiểu kiến trúc

1. Gateway đứng ở đâu giữa Power BI Service và SQL Server?
2. Với Import, gateway cần hoạt động vào thời điểm nào?
3. Với DirectQuery, gateway cần hoạt động vào thời điểm nào?
4. Gateway có phải nơi lưu semantic model không?

### Bài 2 — Chọn mode

Một phòng BI có 20 người cùng sử dụng báo cáo, cần DirectQuery và muốn có node dự phòng. Chọn Standard hay Personal mode? Giải thích.

### Bài 3 — Phân biệt danh tính

Phân biệt:

1. Tài khoản đăng ký gateway.
2. Windows service account.
3. Data source credentials.
4. Danh tính SSO.
5. Tài khoản người xem báo cáo.

Giải thích vì sao mật khẩu SQL không được nhập vào trường Windows service account.

### Bài 4 — Cấu hình SQL connection

Liệt kê các trường cần nhập khi tạo connection SQL Server. Vì sao server/database trong connection phải khớp với nguồn semantic model?

### Bài 5 — Cấu hình file share

1. Vì sao dùng UNC path thay cho ổ Z:?
2. Cần kiểm tra những lớp quyền nào trên file server?
3. Vì sao mở được file bằng tài khoản cá nhân không chứng minh gateway service truy cập được?

### Bài 6 — Credentials và bảo mật

Đề xuất cách quản lý tài khoản refresh, quyền SQL, rotation password và recovery key. Nêu những thông tin không được ghi vào tài liệu bàn giao.

### Bài 7 — Gateway cluster

Một node gateway bị dừng khi đang có refresh. Mô tả cách cluster hai node giúp tăng khả năng sẵn sàng và nêu những lỗi cluster không thể tự xử lý.

### Bài 8 — Chẩn đoán lỗi

Semantic model báo Invalid credentials dù connection trước đó hoạt động. Lập trình tự kiểm tra từ tài khoản, password, quyền nguồn, authentication method, connection test đến refresh history.

## 20. Gợi ý tự đối chiếu

### Bài 1

Gateway là cầu nối giữa Power BI Service và nguồn tại chỗ. Với Import, gateway cần hoạt động khi refresh truy vấn dữ liệu. Với DirectQuery, gateway cần hoạt động trong lúc người dùng gửi truy vấn từ báo cáo. Gateway không phải nơi lưu semantic model; nó chuyển yêu cầu và kết quả giữa dịch vụ với nguồn.

### Bài 2

Chọn Standard mode vì cần dùng chung cho nhiều người, hỗ trợ DirectQuery theo connector và có thể triển khai cluster. Personal mode dành cho nhu cầu cá nhân, không đáp ứng mô hình cluster và quản trị tập trung.

### Bài 3

- Tài khoản đăng ký: đăng nhập tenant và đăng ký/quản trị gateway.
- Windows service account: chạy dịch vụ gateway trên máy Windows.
- Data source credentials: xác thực vào SQL Server hoặc file share.
- SSO identity: danh tính người dùng được chuyển tiếp đến nguồn trong kịch bản hỗ trợ.
- Người xem: tài khoản truy cập report theo quyền Power BI và RLS.

Mật khẩu SQL thuộc credentials của nguồn, không phải tài khoản chạy Windows service.

### Bài 4

Cần connector type, server, database, authentication method, credentials, privacy level và tên connection. Server/database phải khớp với nguồn trong semantic model để dịch vụ ánh xạ đúng connection.

### Bài 5

Mapped drive có thể chỉ tồn tại trong phiên đăng nhập tương tác của người dùng và không có trong phiên service. Dùng UNC path. Kiểm tra quyền Share và NTFS, DNS, kết nối mạng và credentials/service identity theo connector. Quyền của tài khoản cá nhân không chứng minh service hoặc connection credential có cùng quyền.

### Bài 6

Dùng tài khoản kỹ thuật có owner, quyền tối thiểu, quy trình rotation và giám sát hết hạn. Chỉ cấp SELECT cần thiết. Lưu recovery key trong kho bí mật được phê duyệt. Không ghi password, token, API key hoặc recovery key vào PBIX, Markdown, ticket công khai, email nhóm hoặc repository.

### Bài 7

Cluster có node thứ hai trên máy độc lập. Khi một node dừng, node còn lại có thể tiếp tục phục vụ theo cấu hình failover/phân phối yêu cầu. Cluster không xử lý được lỗi SQL Server dừng, credentials sai, file share mất kết nối hoặc dữ liệu nguồn chưa hoàn tất.

### Bài 8

1. Xác nhận tài khoản chưa bị khóa/hết hạn.
2. Kiểm tra password/secret có vừa được đổi không.
3. Kiểm tra quyền database hoặc file share.
4. Xác nhận authentication method đúng connector.
5. Cập nhật credentials trong đúng connection.
6. Test connection.
7. Chạy Refresh now.
8. Đọc chi tiết Refresh history và gateway logs nếu lỗi vẫn còn.

Không thay bằng tài khoản quyền cao hơn để che lỗi phân quyền.

## Ghi nhớ để áp dụng

Gateway là cầu nối giữa Power BI Service và nguồn dữ liệu tại chỗ. Một triển khai ổn định cần đồng thời đúng **chế độ gateway, máy chủ, kết nối mạng, driver, connection, credentials, quyền nguồn và mapping semantic model**.

Ba danh tính cần tách biệt: tài khoản đăng ký/quản trị gateway, Windows service account và credentials truy cập nguồn dữ liệu. Recovery key là bí mật khôi phục gateway, không phải mật khẩu nguồn. Với file share, dùng UNC path và kiểm tra quyền thực tế của danh tính mà connector sử dụng.

Trước khi đưa vào production, hãy xác nhận: **gateway online không? connection test thành công không? server/database hoặc file path có khớp không? credentials có quyền tối thiểu không? semantic model đã ánh xạ đúng chưa? refresh hoặc DirectQuery đã được kiểm thử chưa? có người quản trị dự phòng và recovery key được lưu an toàn không?**

Chỉ công bố báo cáo khi dữ liệu đã refresh hoặc truy vấn thành công, kết quả được đối soát và quy trình vận hành gateway có người chịu trách nhiệm rõ ràng.
