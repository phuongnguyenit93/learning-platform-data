# Bảo vệ thông tin xác thực và kết nối đến nguồn dữ liệu

## Mục tiêu bài học

Báo cáo BI thường kết nối tới warehouse, database, spreadsheet, API hoặc dịch vụ đám mây. Mỗi kết nối cần một danh tính và thông tin xác thực để chứng minh ai hoặc ứng dụng nào được phép đọc dữ liệu. Nếu mật khẩu, token hoặc khóa truy cập bị đặt trong workbook, mã nguồn, truy vấn hay file chia sẻ, người không có quyền có thể dùng chúng để truy cập trực tiếp vào dữ liệu.

Bảo vệ kết nối không chỉ là đặt mật khẩu mạnh. Cần xác định danh tính nào chạy truy vấn, cấp đúng quyền cho danh tính đó, lưu bí mật ở nơi phù hợp, mã hóa đường truyền, giới hạn mạng, quản lý vòng đời token và theo dõi việc sử dụng. Đồng thời phải phân biệt quyền xem báo cáo, quyền kết nối nguồn và quyền xem từng dòng dữ liệu.

Bài học này hướng dẫn **bảo vệ thông tin xác thực và kết nối đến nguồn dữ liệu**. Bạn sẽ nhận diện các loại credential, thiết kế nguyên tắc quyền tối thiểu, quản lý OAuth và service account, bảo vệ connection string, cấu hình gateway và kết nối mạng an toàn, kiểm soát credentials trong Power BI, Tableau, Looker, Looker Studio và Excel, sau đó xây dựng quy trình rotation, thu hồi và xử lý sự cố.

Sau bài học, bạn có thể:

- Phân biệt password, API key, access token, refresh token, certificate, private key và service account.
- Xác định danh tính thực thi truy vấn trong từng kiểu kết nối.
- Áp dụng least privilege, separation of duties và danh tính riêng theo môi trường.
- Lưu bí mật trong secret manager hoặc kho credentials được nền tảng quản lý.
- Tránh đưa bí mật vào mã nguồn, workbook, query text, log và tài liệu.
- Thiết lập OAuth scope, thời hạn token và quy trình thu hồi.
- Cấu hình kết nối TLS và giới hạn truy cập mạng.
- Hiểu vai trò của on-premises data gateway và tài khoản dịch vụ.
- Phân biệt quyền report, quyền data source, quyền database và Row-Level Security.
- Quản lý credentials theo từng nền tảng BI.
- Rotation bí mật mà không gây gián đoạn báo cáo.
- Kiểm tra, giám sát và ứng phó khi credentials bị lộ.

Bài thuộc chương **Bảo mật** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Dashboard Sales kết nối tới BigQuery và một SQL Server nội bộ thông qua gateway. Một analyst cần chỉnh sửa báo cáo; nhóm vận hành cần quản lý credentials; người xem chỉ được xem dữ liệu thuộc khu vực của mình. Mục tiêu là để mỗi thành phần dùng đúng danh tính và quyền cần thiết, không chia sẻ mật khẩu database cho người xem.

## 1. Xác định tài sản cần bảo vệ

### 1.1. Thông tin xác thực là gì?

Credential là thông tin hoặc cơ chế chứng minh danh tính khi truy cập một hệ thống. Các loại thường gặp:

| Loại | Ví dụ sử dụng | Rủi ro nếu bị lộ |
|---|---|---|
| Username/password | Tài khoản database hoặc connector | Người khác đăng nhập bằng quyền của tài khoản |
| API key | Gọi API dữ liệu hoặc dịch vụ | Có thể gọi API ngoài phạm vi dự kiến |
| Access token | Truy cập API trong thời gian ngắn | Có thể bị dùng cho đến khi hết hạn/thu hồi |
| Refresh token | Cấp access token mới | Có thể duy trì quyền truy cập lâu dài |
| OAuth client secret | Xác thực ứng dụng OAuth | Có thể giả mạo ứng dụng trong luồng OAuth |
| Service account key | Danh tính máy hoặc workload | Có thể truy cập tài nguyên bằng quyền được cấp |
| Certificate/private key | Xác thực hai chiều hoặc ký | Có thể giả mạo máy chủ/ứng dụng tùy cách dùng |
| Connection string | Chứa server, database và đôi khi cả credential | Có thể để lộ endpoint và bí mật trong file/log |

Không phải mọi credential đều là một chuỗi password. Token, certificate và danh tính workload cũng cần được bảo vệ như bí mật.

### 1.2. Những tài sản khác cũng cần bảo vệ

- Endpoint và tên máy chủ database.
- Tên project, dataset, schema và bảng.
- OAuth scopes và quyền ứng dụng.
- Gateway, private endpoint và network route.
- Cấu hình data source, extract và scheduled refresh.
- Metadata về người dùng, nhóm và quyền.
- Query log có thể chứa giá trị nhạy cảm.
- File export, cache và bản sao dữ liệu.

Endpoint không phải lúc nào cũng là bí mật, nhưng có thể giúp kẻ tấn công xác định bề mặt truy cập. Chia sẻ endpoint cùng credential làm tăng rủi ro.

### 1.3. Lập bản đồ luồng truy cập

Với mỗi báo cáo, ghi lại:

1. Người dùng mở báo cáo bằng danh tính nào?
2. Nền tảng BI chạy truy vấn bằng danh tính nào?
3. Connector sử dụng OAuth, service account hay database account?
4. Truy vấn đi qua mạng công cộng, private endpoint hay gateway?
5. Database cho phép đọc bảng/view nào?
6. Bộ lọc bảo mật theo người dùng được thực thi ở đâu?
7. Credential được lưu và rotation bởi ai?

Không giả định người xem report cũng là người dùng database. Nhiều nền tảng chạy truy vấn bằng credentials của owner hoặc một identity dùng chung.

## 2. Mô hình đe dọa và ranh giới tin cậy

### 2.1. Các tình huống có thể xảy ra

- Analyst gửi file workbook có chứa connection string và password.
- Token OAuth bị commit vào Git hoặc dán vào ticket.
- Service account có quyền Owner trên cả project dù chỉ cần đọc một view.
- Gateway dùng tài khoản domain cá nhân; khi nhân viên nghỉ việc, refresh bị lỗi.
- Report dùng owner credentials và được chia sẻ rộng hơn phạm vi dữ liệu cho phép.
- API key không có hạn dùng hoặc không được rotation.
- Kết nối database bỏ qua kiểm tra certificate.
- Log lưu nguyên Authorization header hoặc query parameter chứa token.

### 2.2. Ranh giới tin cậy

~~~mermaid
flowchart LR
    U["Người xem / Analyst"] --> BI["Nền tảng BI"]
    BI --> C["Connector / Credential store"]
    C --> N["TLS / Private network"]
    N --> G["Gateway nếu cần"]
    G --> D["Database / Warehouse / API"]
    BI --> P["Report permission và RLS"]
    D --> A["Database grants / row policies"]
~~~

Mỗi ranh giới cần một biện pháp kiểm soát riêng. Report permission không thay thế database grant; TLS không thay thế xác thực; RLS không thay thế quyền truy cập vào nguồn.

### 2.3. Nguyên tắc bảo vệ

- **Least privilege:** cấp đúng quyền đọc và đúng phạm vi dữ liệu cần thiết.
- **Identity separation:** tách danh tính người dùng, ứng dụng, gateway và pipeline.
- **Secret isolation:** lưu bí mật trong kho được kiểm soát, không gắn với nội dung báo cáo.
- **Encryption in transit:** mã hóa và xác minh máy chủ trên đường truyền.
- **Rotation and revocation:** có thể đổi và thu hồi credential.
- **Auditability:** biết ai hoặc workload nào đã truy cập, khi nào và bằng quyền gì.
- **Defense in depth:** kết hợp quyền nền tảng, quyền nguồn, mạng và chính sách dữ liệu.

## 3. Chọn danh tính kết nối

### 3.1. User-delegated identity

Người dùng xác thực bằng tài khoản của chính họ, thường qua OAuth hoặc SSO. Hệ thống truy vấn nguồn theo quyền được cấp cho người đó.

Phù hợp khi:

- Mỗi người phải có quyền dữ liệu riêng.
- Nguồn hỗ trợ delegated access.
- Tổ chức cần audit theo người dùng.
- Người dùng có thể được cấp hoặc thu hồi quyền độc lập.

Cần quản lý vòng đời tài khoản, consent, scope và token. Khi nhân viên rời tổ chức, thu hồi quyền hoặc session theo quy trình IAM.

### 3.2. Owner credentials

Một owner cấu hình credentials để báo cáo hoặc data source truy cập nguồn. Người xem có thể nhận kết quả truy vấn bằng quyền của owner tùy nền tảng và connector.

Phù hợp khi có một tài khoản vận hành được phê duyệt, dữ liệu đã được giới hạn đúng phạm vi và người xem report được phép xem toàn bộ kết quả mà credential đó cung cấp.

Rủi ro: người xem có thể thấy dữ liệu mà tài khoản của họ không được phép truy cập trực tiếp. Không dùng owner credentials để né chính sách phân quyền nguồn.

### 3.3. Service account hoặc workload identity

Đây là danh tính dành cho ứng dụng, pipeline hoặc dịch vụ chạy tự động, không gắn với một nhân viên cụ thể.

Ưu tiên cơ chế managed identity hoặc workload identity khi nền tảng hỗ trợ, vì có thể tránh lưu key dài hạn. Nếu buộc phải dùng key, giới hạn quyền, lưu trong secret manager, kiểm soát người tải key và có lịch rotation.

### 3.4. Database user riêng cho BI

Tạo một database principal riêng cho mỗi workload hoặc nhóm kết nối có ranh giới vận hành rõ. Ví dụ:

- bi_sales_readonly: đọc các view phục vụ Sales.
- bi_finance_readonly: đọc view Finance đã được duyệt.
- bi_gateway_sales: identity dùng bởi gateway cho kết nối cụ thể.

Không dùng tài khoản DBA, tài khoản ETL owner hoặc tài khoản cá nhân làm credential mặc định cho dashboard.

### 3.5. Ma trận lựa chọn

| Nhu cầu | Identity phù hợp | Điểm cần kiểm soát |
|---|---|---|
| Người dùng truy vấn theo quyền cá nhân | User-delegated | OAuth scope, consent, thu hồi |
| Dashboard dùng chung với dữ liệu đã giới hạn | Service/workload identity | Least privilege, secret store, audit |
| Truy cập nguồn nội bộ qua gateway | Gateway identity và source credential | Tách quyền máy gateway và quyền database |
| Pipeline refresh tự động | Managed identity/service account | Không dùng tài khoản nhân viên |
| Phân quyền theo từng dòng dữ liệu | Viewer identity hoặc RLS/CLS tại nguồn/semantic layer | Không chỉ dựa vào bộ lọc giao diện |

## 4. Cấp quyền tối thiểu tại nguồn

### 4.1. Chỉ cấp quyền cần thiết

Một tài khoản chỉ dùng để đọc dashboard thường cần quyền SELECT trên các view đã duyệt. Không cấp quyền CREATE, ALTER, DROP, ADMIN hoặc quyền quản trị project nếu không có lý do vận hành cụ thể.

Ví dụ minh họa SQL Server:

~~~sql
CREATE USER bi_sales_reader FOR LOGIN bi_sales_reader;
GRANT SELECT ON OBJECT::reporting.vw_sales_summary TO bi_sales_reader;
GRANT SELECT ON OBJECT::reporting.vw_region_targets TO bi_sales_reader;
~~~

Cú pháp tạo LOGIN/USER phụ thuộc cách quản trị SQL Server và môi trường xác thực. Ví dụ chỉ minh họa quyền đọc trên hai view. Không cấp quyền đọc toàn bộ schema nếu report chỉ cần hai view.

### 4.2. Ưu tiên view đã chuẩn hóa

View phục vụ BI có thể:

- Chỉ đưa ra các cột được phép.
- Ẩn thông tin cá nhân không cần thiết.
- Chuẩn hóa metric và filter.
- Giới hạn dữ liệu theo domain.
- Cung cấp grain rõ ràng.
- Tách dữ liệu nhạy cảm khỏi dữ liệu báo cáo phổ thông.

Không xem view là biện pháp bảo mật duy nhất nếu người dùng vẫn có quyền đọc bảng gốc.

### 4.3. Tách môi trường

Dùng identity và credential khác nhau cho development, test và production.

Không sao chép credential production vào môi trường development chỉ để chạy thử. Dữ liệu test nên được giả lập, masking hoặc giới hạn theo chính sách.

### 4.4. Quyền theo schema và object

Rà soát quyền ở cả cấp database, schema, table, view, stored procedure và API scope. Một GRANT SELECT ở cấp schema có thể mở rộng hơn một quyền trên một view cụ thể.

Định kỳ kiểm tra quyền thừa, role kế thừa và principal không còn owner.

## 5. Lưu trữ và sử dụng bí mật an toàn

### 5.1. Nơi lưu phù hợp

Ưu tiên theo thứ tự:

1. Managed identity/workload identity không cần key dài hạn.
2. Secret manager hoặc vault do tổ chức quản lý.
3. Credential store được nền tảng BI mã hóa và quản lý.
4. Cơ chế lưu credential do hệ điều hành hoặc connector cung cấp, có quyền truy cập giới hạn.

Không lưu secret trong:

- Git repository hoặc file cấu hình commit cùng mã nguồn.
- PBIX, workbook, spreadsheet, template hoặc export.
- DAX, M, SQL text, calculated field hoặc LookML.
- URL query parameter.
- Ticket, chat, email, wiki hoặc tài liệu hướng dẫn.
- Log, screenshot và error message.
- Biến môi trường được ghi ra file hoặc in trong console.

### 5.2. Dùng tham chiếu secret thay cho giá trị secret

Ví dụ cấu hình chỉ lưu tên tham chiếu:

~~~yaml
connection:
  host: analytics-db.internal
  database: reporting
  authentication: managed_identity
  secret_reference: vault/bi/sales-reader
  encrypt_transport: true
  verify_server_certificate: true
~~~

Đây là cấu hình minh họa. Ứng dụng hoặc nền tảng phải lấy secret từ vault bằng identity được cấp quyền. Không đặt password thật vào trường secret_reference.

### 5.3. Connection string không phải nơi quản lý bí mật

Connection string có thể chứa server, database, encryption option và đôi khi username/password. Nếu phải lưu trong cấu hình, tách credential ra khỏi chuỗi và dùng cơ chế xác thực được hỗ trợ.

Ví dụ chuỗi kết nối không chứa password:

~~~text
Server=analytics-db.internal;
Database=reporting;
Encrypt=True;
TrustServerCertificate=False;
Authentication=Active Directory Managed Identity;
~~~

Tên tham số và cơ chế xác thực phụ thuộc driver. Với database khác, dùng tùy chọn tương đương và kiểm tra tài liệu driver.

### 5.4. Không in bí mật ra log

Khi ghi log:

- Che hoặc loại Authorization header.
- Không log access token, refresh token hoặc client secret.
- Không log connection string đầy đủ nếu có credential.
- Dùng secret reference hoặc credential ID để truy vết.
- Giữ query parameter nhạy cảm khỏi telemetry.
- Kiểm tra cả log của gateway, connector và pipeline.

Nếu cần debug, ghi loại credential, identity, scope và mã lỗi, không ghi giá trị secret.

## 6. Bảo vệ OAuth, token và API key

### 6.1. OAuth scope

Chỉ yêu cầu scope cần thiết cho chức năng. Connector chỉ đọc dữ liệu thì không nên xin quyền ghi hoặc quản trị nếu không cần.

Kiểm tra:

- Ai cấp consent?
- Ứng dụng nào đang được ủy quyền?
- Scope nào được cấp?
- Token có audience đúng không?
- Access token có thời hạn bao lâu?
- Refresh token có thể bị thu hồi ở đâu?
- Có chính sách Conditional Access hoặc MFA phù hợp không?

### 6.2. Access token và refresh token

Access token thường có thời hạn ngắn hơn và được gửi khi gọi API. Refresh token có thể cấp access token mới nên cần bảo vệ nghiêm ngặt.

Không gửi token qua URL hoặc query string. Truyền trong header theo cơ chế connector được hỗ trợ và chỉ qua TLS.

Khi nghi token bị lộ:

1. Thu hồi token/session hoặc consent tương ứng.
2. Xác định ứng dụng, user và scope bị ảnh hưởng.
3. Xem audit log để tìm hoạt động bất thường.
4. Cấp token mới sau khi nguyên nhân được xử lý.
5. Kiểm tra refresh job và báo cáo phụ thuộc.
6. Ghi lại thời điểm thu hồi và khôi phục.

### 6.3. API key

Nếu connector yêu cầu API key:

- Tạo key riêng theo ứng dụng hoặc môi trường.
- Giới hạn API, resource, IP hoặc quota nếu nhà cung cấp hỗ trợ.
- Đặt ngày hết hạn hoặc lịch rotation.
- Không dùng key cá nhân cho báo cáo production.
- Theo dõi lần sử dụng cuối và thu hồi key không còn dùng.

### 6.4. Certificate và private key

Lưu private key trong kho được kiểm soát; giới hạn quyền đọc; theo dõi hạn certificate; có quy trình thay certificate và kiểm tra chain. Không tắt xác minh certificate để xử lý lỗi kết nối.

## 7. Bảo vệ đường truyền và mạng

### 7.1. Mã hóa TLS

Kết nối từ BI tới database/API nên dùng TLS với kiểm tra certificate của máy chủ. Encryption chỉ bảo vệ đường truyền khi cấu hình xác minh danh tính máy chủ đúng.

Tránh tùy chọn tương đương TrustServerCertificate=True hoặc bỏ qua certificate validation trong production. Nếu certificate lỗi, sửa certificate chain, hostname hoặc trust store.

### 7.2. Private network và firewall

Khi kiến trúc hỗ trợ:

- Dùng private endpoint, VPN hoặc private connectivity.
- Chỉ cho phép subnet hoặc workload được phê duyệt.
- Giới hạn outbound/inbound theo luồng cần thiết.
- Không mở database port ra Internet công cộng nếu không có kiến trúc bảo vệ được duyệt.
- Giám sát thay đổi firewall và allowlist.

Không xem IP allowlist là thay thế cho authentication. Một request từ IP được phép vẫn phải xác thực và được cấp quyền đúng.

### 7.3. Gateway cho nguồn nội bộ

Gateway tạo đường kết nối giữa dịch vụ BI và nguồn dữ liệu nằm trong mạng nội bộ. Máy gateway cần:

- Được cài đặt trên máy chủ được quản trị.
- Có bản vá và antivirus/endpoint protection.
- Chỉ có outbound route cần thiết theo yêu cầu nền tảng.
- Không chạy bằng tài khoản administrator nếu không cần.
- Dùng service identity được quản lý.
- Giới hạn người có quyền quản trị gateway.
- Theo dõi version, cluster health và refresh logs.

Tài khoản chạy dịch vụ gateway và credential kết nối database là hai danh tính khác nhau. Tách quyền của chúng.

### 7.4. Mạng không thay thế quyền dữ liệu

Private endpoint giúp giới hạn đường đi của traffic. Nó không giới hạn người dùng được xem dòng dữ liệu nào sau khi đã kết nối. Cần kết hợp database grants, RLS/CLS và quyền report.

## 8. Phân biệt credentials, quyền report và bảo mật dòng dữ liệu

### 8.1. Ba lớp kiểm soát

| Lớp | Kiểm soát câu hỏi | Ví dụ |
|---|---|---|
| Report permission | Ai được xem/chỉnh sửa report? | Viewer, Editor |
| Connection credential | Nền tảng truy vấn nguồn bằng danh tính nào? | OAuth user, service account, database reader |
| Data authorization | Danh tính đó được đọc dòng/cột nào? | Database grant, RLS, CLS, policy |

Một người có quyền xem report không mặc nhiên có quyền chỉnh sửa data source. Một connector dùng owner credentials cũng không tự tạo RLS theo người xem.

### 8.2. Row-Level Security

RLS giới hạn dòng dữ liệu theo user, group, role hoặc thuộc tính bảo mật. Có thể được thực thi ở database, semantic model hoặc nền tảng BI.

Nếu report truy vấn nguồn bằng một service account dùng chung, database có thể chỉ nhìn thấy service identity chứ không nhìn thấy người xem cuối. Khi đó cần xác định RLS được thực thi ở lớp nào và có đáng tin cậy không.

Không dùng filter thông thường trên dashboard làm biện pháp bảo mật nếu người xem có thể xóa hoặc thay đổi filter.

### 8.3. Column-Level Security và masking

Với dữ liệu nhạy cảm, có thể ẩn hoặc masking các cột như email, số điện thoại, mã định danh hoặc thông tin tài chính. Ưu tiên kiểm soát tại nguồn hoặc semantic layer có enforcement; không chỉ ẩn cột khỏi một chart.

### 8.4. Kiểm thử bằng tài khoản viewer

Dùng tài khoản thử nghiệm đại diện cho từng nhóm:

- Viewer khu vực North.
- Viewer khu vực South.
- Finance viewer.
- Report editor.
- Data source administrator.

Xác nhận mỗi nhóm thấy đúng report, đúng dataset và đúng dòng dữ liệu. Kiểm tra cả export, drill-through, download và truy vấn trực tiếp nếu có.

## 9. Cấu hình theo nền tảng BI

### 9.1. Power BI

- Quản lý data source credentials trong Power BI Desktop hoặc semantic model settings theo connector và môi trường.
- Với nguồn nội bộ, dùng on-premises data gateway được quản trị; tách tài khoản dịch vụ gateway với credential nguồn.
- Ưu tiên organizational account, service principal hoặc managed identity khi connector và kiến trúc hỗ trợ.
- Cấp quyền đọc tối thiểu cho identity refresh.
- Dùng RLS và kiểm tra role bằng chức năng xem dưới vai trò; xác nhận hành vi trong Power BI Service.
- Không nhúng password hoặc token vào Power Query M, DAX hay file cấu hình.
- Với deployment pipeline, quản lý connection theo môi trường và xác nhận credential sau khi deploy.

Một semantic model refresh thành công không chứng minh quyền viewer đã được cấu hình đúng. Kiểm tra cả refresh identity và người xem cuối.

### 9.2. Tableau

- Quản lý saved credentials hoặc OAuth connection theo chính sách của Tableau deployment.
- Giới hạn người được phép chỉnh sửa connection và publish data source.
- Với extract, kiểm soát nơi lưu file extract, quyền tải xuống và lịch refresh.
- Dùng database account riêng có quyền đọc cần thiết.
- Kiểm tra user filters, entitlement table và data policies nếu được dùng cho phân quyền.
- Khi publish workbook, xác nhận lựa chọn embedded credentials hay prompt người dùng đăng nhập theo chính sách.
- Không đưa token hoặc password vào workbook calculation hay custom SQL.

### 9.3. Looker

- Quản lý database connection trong phần cấu hình kết nối được bảo vệ của Looker.
- Dùng database user riêng cho Looker và cấp quyền tới schema/view cần thiết.
- Dùng OAuth hoặc cơ chế IAM/managed identity nếu connection và dialect hỗ trợ.
- Giới hạn quyền quản trị connection và quyền sửa LookML.
- Với PDT, cấp quyền scratch schema cần thiết nhưng không cấp quyền quản trị toàn database.
- Kiểm tra access filters, user attributes và model access grants nếu dùng để giới hạn dữ liệu.
- Không commit secret trong LookML, project file hoặc Git.

Khi thay credential connection, kiểm tra Explore, PDT rebuild và scheduled delivery sau khi xác nhận kết nối mới.

### 9.4. Looker Studio (Data Studio)

- Phân biệt Owner's credentials và Viewer's credentials theo connector.
- Với Owner's credentials, kiểm tra người xem report có được phép nhận dữ liệu mà owner truy vấn được hay không.
- Với Viewer's credentials, xác nhận mỗi viewer đã xác thực và được cấp quyền nguồn.
- Quản lý quyền reusable data source và quyền report riêng.
- Không chia sẻ embedded source có owner credentials rộng hơn phạm vi dự kiến.
- Kiểm tra quyền connector, freshness/cache và hành vi khi copy report.
- Không lưu API key trong calculated field hoặc URL của report.

### 9.5. Excel, Power Query và Power Pivot

- Dùng Data Source Settings và cơ chế credential của connector/hệ điều hành.
- Không viết username/password trực tiếp trong M query.
- Không lưu token trong cell, named range hoặc hidden worksheet.
- Kiểm soát quyền workbook, OneDrive/SharePoint location và quyền refresh.
- Kiểm tra credential theo từng data source khi chuyển workbook cho người khác.
- Dùng gateway hoặc cơ chế kết nối được quản trị khi cần truy cập nguồn nội bộ.
- Với file extract, bảo vệ cả workbook và dữ liệu đã lưu trong model.

Mật khẩu mở workbook không thay thế quản lý quyền truy cập database hoặc bảo vệ credential kết nối.

## 10. Rotation và thu hồi credentials

### 10.1. Lập lịch rotation

Chính sách rotation phụ thuộc loại credential, khả năng nền tảng và mức độ rủi ro. Cần ghi:

- Credential ID hoặc secret reference.
- Owner.
- Hệ thống và data source phụ thuộc.
- Ngày tạo và ngày hết hạn.
- Ngày rotation gần nhất.
- Quy trình thay thế và rollback.
- Người có quyền phê duyệt.

Managed identity hoặc short-lived token có thể giảm nhu cầu rotation thủ công, nhưng vẫn cần rà soát quyền và vòng đời identity.

### 10.2. Quy trình rotation an toàn

1. Liệt kê tất cả report, gateway, pipeline và connection dùng credential.
2. Tạo credential mới hoặc cập nhật secret trong vault.
3. Nếu nền tảng hỗ trợ, dùng giai đoạn overlap để cả credential cũ và mới cùng hợp lệ.
4. Cập nhật connection hoặc secret reference.
5. Kiểm tra test connection.
6. Chạy refresh và truy vấn thử.
7. Kiểm tra dashboard bằng viewer.
8. Thu hồi credential cũ.
9. Theo dõi lỗi xác thực và truy cập bất thường.
10. Cập nhật inventory và ngày rotation.

Không thu hồi credential cũ trước khi xác nhận mọi workload đã chuyển sang credential mới, trừ khi đang xử lý sự cố lộ lọt cần cắt quyền ngay.

### 10.3. Khi nhân viên rời tổ chức

- Thu hồi session, OAuth grants và token cá nhân theo chính sách IAM.
- Chuyển owner của report, data source và schedule.
- Thay credential nếu tài khoản cá nhân được dùng cho refresh.
- Kiểm tra gateway, service connection và automation.
- Rà soát quyền chia sẻ và quyền quản trị còn sót.

Không để dashboard production phụ thuộc vào tài khoản cá nhân của một nhân viên.

### 10.4. Thu hồi khẩn cấp

Khi credential bị lộ:

1. Xác định credential và phạm vi tài nguyên có thể truy cập.
2. Disable/revoke credential hoặc identity bị ảnh hưởng.
3. Chặn truy cập bất thường theo network policy nếu cần.
4. Xem audit log, query history và dấu hiệu export dữ liệu.
5. Thay secret và kiểm tra các bản sao có thể chứa secret.
6. Khôi phục connection bằng credential mới.
7. Kiểm tra refresh, report và RLS.
8. Ghi nhận sự cố và hành động phòng ngừa.

Không chỉ xóa secret khỏi file hiện tại rồi coi sự cố đã kết thúc. Secret có thể còn trong Git history, log, cache, bản backup hoặc bản sao đã chia sẻ.

## 11. Giám sát và audit

### 11.1. Sự kiện cần theo dõi

- Đăng nhập thành công/thất bại.
- Token cấp mới, refresh, consent và revoke.
- Thay đổi database grants và role membership.
- Thay đổi data source credentials.
- Thay đổi gateway admin hoặc connection.
- Truy vấn bất thường, lượng export lớn hoặc truy cập ngoài giờ.
- Refresh thất bại liên tiếp.
- Credential sắp hết hạn.
- Secret được đọc từ vault.

### 11.2. Dấu hiệu bất thường

- Một identity đọc bảng ngoài phạm vi dashboard.
- Nhiều lần authentication failure từ IP lạ.
- API key được dùng từ môi trường không dự kiến.
- Refresh token được dùng sau khi nhân viên đã rời tổ chức.
- Database account có quyền ghi nhưng chỉ dùng cho báo cáo.
- Gateway service account đăng nhập tương tác như người dùng.
- Credentials xuất hiện trong Git hoặc log.

### 11.3. Inventory kết nối

Duy trì danh mục:

| Trường | Ví dụ |
|---|---|
| Connection ID | conn-sales-prod |
| Source | BigQuery / SQL Server |
| BI workspace/model | Sales Operations |
| Runtime identity | bi-sales-reader |
| Credential storage | Secret manager reference |
| Network path | Private endpoint / gateway |
| Data scope | reporting.vw_sales_summary |
| Owner | BI Platform |
| Rotation date | 2026-12-01 |
| Review date | 2027-03-01 |

Không ghi giá trị secret vào inventory. Chỉ ghi tham chiếu và owner.

## 12. Checklist bảo vệ kết nối trước khi phát hành

### Identity và quyền

- [ ] Mỗi workload có identity rõ ràng.
- [ ] Không dùng tài khoản cá nhân hoặc DBA làm credential production mặc định.
- [ ] Database grant chỉ cho phép đọc view/bảng cần thiết.
- [ ] OAuth scope và API permission ở mức tối thiểu.
- [ ] Quyền quản trị connection được giới hạn.

### Secret management

- [ ] Không có password/token/key trong Git, workbook, query hoặc log.
- [ ] Secret nằm trong vault hoặc credential store được phê duyệt.
- [ ] Có owner và lịch rotation.
- [ ] Token có thời hạn và có quy trình revoke.
- [ ] Secret reference không làm lộ giá trị thực.

### Network và transport

- [ ] TLS được bật và certificate được xác minh.
- [ ] Không bỏ qua certificate validation trong production.
- [ ] Firewall/private endpoint giới hạn đúng luồng.
- [ ] Gateway được vá và quản trị.
- [ ] Gateway identity tách khỏi database identity.

### Report và data security

- [ ] Report permission và data source permission được rà soát riêng.
- [ ] Owner's/Viewer's credentials được chọn có chủ đích.
- [ ] RLS/CLS được kiểm thử bằng viewer account.
- [ ] Export, download và drill-through không làm lộ dữ liệu ngoài quyền.
- [ ] Refresh identity và viewer identity được kiểm tra riêng.

### Operations

- [ ] Có inventory connection và secret reference.
- [ ] Rotation được thử trên môi trường an toàn.
- [ ] Có quy trình thu hồi khẩn cấp.
- [ ] Audit log được lưu và có người theo dõi.
- [ ] Có owner xử lý cảnh báo và sự cố.

## 13. Bài tập thực hành

Dùng tình huống Dashboard Sales kết nối BigQuery và SQL Server nội bộ qua gateway. Analyst chỉnh sửa report; người xem chỉ được xem dữ liệu thuộc khu vực của mình.

### Bài 1 — Phân loại credential

Liệt kê credential cần có cho BigQuery, SQL Server, OAuth connector và gateway. Phân biệt user identity với service identity.

### Bài 2 — Chọn identity

Đề xuất identity cho:
1. Analyst đăng nhập và chỉnh sửa report.
2. Semantic model chạy refresh tự động.
3. Gateway kết nối tới SQL Server.
4. Viewer chỉ xem khu vực được phân quyền.

Giải thích vì sao không dùng một tài khoản DBA chung.

### Bài 3 — Least privilege

Viết các quyền tối thiểu mà bi_sales_reader cần trên hai view reporting. Nêu các quyền không nên cấp.

### Bài 4 — Secret storage

Một developer commit file cấu hình có password database vào Git. Lập các bước xử lý ngay và biện pháp ngăn tái diễn, kể cả khi commit đã bị revert.

### Bài 5 — Owner và Viewer credentials

Một Looker Studio report dùng Owner's credentials và được chia sẻ cho nhiều vùng. Nêu rủi ro và cách bảo đảm người xem chỉ thấy dữ liệu vùng được phép.

### Bài 6 — Rotation

Lập quy trình thay password database mà không làm gián đoạn scheduled refresh. Xác định thời điểm kiểm tra và thu hồi credential cũ.

### Bài 7 — Network security

Nêu các lớp bảo vệ khi BI kết nối database nội bộ qua gateway. Phân biệt TLS, firewall, gateway identity và database permission.

### Bài 8 — Incident response

Một API key được phát hiện trong log. Lập trình tự thu hồi, điều tra, thay key, kiểm tra report phụ thuộc và cập nhật inventory.

## 14. Gợi ý tự đối chiếu

### Bài 1

- BigQuery: user-delegated OAuth hoặc service/workload identity tùy kiến trúc.
- SQL Server: database principal riêng chỉ đọc view báo cáo.
- OAuth connector: client identity, access token và có thể có refresh token.
- Gateway: service identity chạy gateway; credential nguồn là danh tính riêng.
- Viewer: danh tính người dùng ở lớp report và RLS, không nhất thiết là database account.

### Bài 2

1. Analyst: tài khoản tổ chức có MFA/SSO, quyền Editor trên report và quyền chỉnh sửa model phù hợp.
2. Refresh: service principal/managed identity hoặc credential vận hành được phê duyệt, chỉ đọc dữ liệu cần thiết.
3. Gateway: service identity riêng, không dùng administrator cá nhân.
4. Viewer: user identity hoặc RLS/entitlement được thực thi đáng tin cậy tại semantic layer/nguồn.

Không dùng DBA chung vì quyền quá rộng, khó audit và tạo rủi ro khi credential bị lộ.

### Bài 3

Chỉ cần quyền SELECT trên reporting.vw_sales_summary và reporting.vw_region_targets. Không cấp INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, CONTROL hoặc quyền quản trị database nếu không có yêu cầu riêng được duyệt.

### Bài 4

- Thu hồi hoặc rotate password ngay.
- Xác định commit, repository, branch, fork, log và bản sao có thể đã chứa secret.
- Kiểm tra audit log để xác định việc sử dụng.
- Cập nhật secret manager và connection phụ thuộc.
- Kiểm tra refresh và dashboard.
- Xóa secret khỏi lịch sử theo quy trình tổ chức nếu cần, nhưng vẫn coi secret cũ là đã lộ.
- Bổ sung secret scanning, pre-commit check, review và quy tắc không log secret.

Revert commit không làm credential cũ an toàn trở lại.

### Bài 5

Owner's credentials có thể cho phép report truy vấn bằng quyền của owner. Không dựa vào filter giao diện để bảo vệ dữ liệu. Dùng viewer credentials nếu connector hỗ trợ và phù hợp, hoặc RLS/entitlement được enforcement ở nguồn/semantic layer. Kiểm thử từng vùng bằng tài khoản viewer và kiểm tra export.

### Bài 6

- Liệt kê connection, gateway và schedule dùng password.
- Tạo password mới hoặc credential mới theo cơ chế rotation.
- Cập nhật secret store/connection.
- Test connection và refresh thử.
- Kiểm tra dashboard bằng viewer.
- Theo dõi log xác thực.
- Thu hồi password cũ sau khi mọi workload chuyển đổi.
- Cập nhật inventory và rotation date.

### Bài 7

- TLS mã hóa và xác minh máy chủ.
- Firewall/private endpoint giới hạn đường truy cập.
- Gateway chuyển tiếp kết nối từ mạng nội bộ và được quản trị.
- Gateway identity cho phép máy gateway chạy dịch vụ.
- Database permission xác định identity truy vấn được đọc đối tượng nào.

Mỗi lớp giải quyết một rủi ro khác nhau, không thay thế lẫn nhau.

### Bài 8

- Thu hồi API key bị lộ.
- Xác định scope, ứng dụng, tài nguyên và thời gian key có thể bị sử dụng.
- Kiểm tra log và truy cập bất thường.
- Tạo key mới với scope tối thiểu.
- Cập nhật vault và connector.
- Chạy test connection, refresh và dashboard validation.
- Xóa key cũ khỏi log/bản sao theo quy trình, nhưng không coi việc xóa là thay thế revoke.
- Cập nhật inventory và quy tắc redaction.

## Ghi nhớ để áp dụng

Mỗi kết nối BI cần một danh tính có owner, phạm vi quyền và vòng đời rõ ràng. Ưu tiên managed identity hoặc workload identity; nếu dùng password, token hay key dài hạn, lưu trong vault hoặc credential store được phê duyệt. Không đưa bí mật vào workbook, query, mã nguồn, Git, URL hay log.

Bảo vệ đường truyền bằng TLS có xác minh certificate và giới hạn network path. Tách gateway identity khỏi database identity; cấp quyền đọc tối thiểu trên view đã duyệt. Phân biệt report permission, connection credential và RLS/CLS; kiểm thử bằng tài khoản viewer thực tế. Có inventory, rotation, revoke, audit và quy trình xử lý khi credential bị lộ.

Trước khi phát hành, hãy xác nhận: **identity nào chạy truy vấn? credential được lưu ở đâu? quyền nguồn có tối thiểu không? TLS và network đã được bảo vệ chưa? gateway có identity riêng không? người xem có chỉ thấy dữ liệu được phép không? rotation và thu hồi đã có owner chưa?**
