# Quản lý tài khoản dịch vụ, thông tin xác thực và gateway

## 1. Vì sao cần quản lý danh tính và kết nối khi cập nhật báo cáo?

Một báo cáo có thể truy vấn dữ liệu thành công khi developer mở trên máy cá nhân, nhưng thất bại khi chạy refresh theo lịch trên dịch vụ BI. Nguyên nhân thường nằm ở danh tính chạy tác vụ, thông tin xác thực, quyền truy cập hoặc đường mạng.

Ví dụ:

- Excel Power Query truy cập SQL Server bằng tài khoản Windows của nhân viên.
- Power BI Service cần refresh semantic model vào ban đêm khi nhân viên đó không đăng nhập.
- SQL Server chỉ nằm trong mạng nội bộ, nên Power BI Service phải đi qua On-premises Data Gateway.
- Tableau Cloud cần Tableau Bridge để truy cập database riêng trong mạng doanh nghiệp.
- Looker cần xác thực với BigQuery hoặc Snowflake bằng OAuth, service account hoặc database account.
- Looker Studio cần xác định report dùng credentials của chủ nguồn, người xem hay service account.

Để refresh ổn định, phải biết chính xác **ai đang thực hiện truy vấn**, **danh tính đó được cấp quyền ở đâu**, **secret được lưu ở đâu**, và **thành phần nào đưa yêu cầu qua mạng tới nguồn dữ liệu**.

Bài thuộc chương **Cập nhật báo cáo** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt tài khoản người dùng, service account, service principal và Windows service account.
2. Phân biệt danh tính chạy gateway với credentials truy cập database.
3. Chọn phương thức xác thực phù hợp: OAuth, database user, Windows Authentication, certificate hoặc service account.
4. Quản lý secret theo nguyên tắc quyền tối thiểu.
5. Lập inventory cho credentials, owner, expiry và dependency.
6. Cấu hình Power BI On-premises Data Gateway và data source credentials.
7. Giải thích Tableau Bridge, Application Mode và Service Mode.
8. Phân biệt Looker database connection credentials với Looker API service account.
9. Chọn Owner's, Viewer's hoặc Service Account Credentials trong Looker Studio.
10. Quản lý credentials cho Excel Power Query và refresh theo lịch.
11. Xoay vòng secret mà không làm gián đoạn toàn bộ báo cáo.
12. Kiểm tra kết nối end-to-end, theo dõi lỗi và xử lý sự cố refresh.

## 2. Phân biệt các loại danh tính

Một hệ thống BI có thể dùng nhiều danh tính trong cùng một lần refresh. Không nên gọi tất cả là “tài khoản dịch vụ”.

| Danh tính | Dùng để làm gì? | Ví dụ |
|---|---|---|
| Human user | Người đăng nhập và thao tác tương tác. | Nhân viên BI mở Power BI Desktop. |
| Service account | Danh tính không phải con người để chạy workload tự động. | Google Cloud service account đọc BigQuery. |
| Service principal | Danh tính ứng dụng trong Microsoft Entra ID dùng cho ứng dụng hoặc automation. | Ứng dụng gọi Power BI REST API. |
| Windows service account | Tài khoản Windows mà một Windows service chạy dưới quyền. | Tài khoản chạy Power BI Gateway hoặc Tableau Bridge. |
| Database account | Tài khoản do hệ quản trị database quản lý. | bi_readonly truy vấn SQL Server. |
| OAuth identity | Người dùng hoặc ứng dụng cấp quyền qua OAuth. | Người dùng xác thực BigQuery qua Google OAuth. |

### 2.1. Service account

Service account đại diện cho một workload, ứng dụng hoặc quy trình tự động. Nó không phải tài khoản nhân viên dùng hàng ngày.

Một service account tốt cần:

- Có tên thể hiện mục đích và môi trường.
- Có owner chịu trách nhiệm.
- Chỉ được cấp quyền cần thiết.
- Không dùng chung tùy tiện cho nhiều ứng dụng độc lập.
- Có quy trình rotation, revoke và audit.
- Có kế hoạch thay thế khi workload hoặc nền tảng thay đổi.

Ví dụ tên:

- svc-bi-powerbi-prod.
- svc-tableau-bridge-prod.
- svc-looker-bq-sales.
- svc-report-refresh-test.

Tên chỉ là quy ước nội bộ; cách tạo danh tính thực tế phụ thuộc nền tảng.

### 2.2. Service principal

Service principal thường là danh tính ứng dụng trong Microsoft Entra ID. Nó cho phép một ứng dụng hoặc automation xác thực mà không phụ thuộc vào tài khoản nhân viên.

Service principal có thể dùng để gọi Power BI REST API hoặc thực hiện automation theo quyền đã được tenant và workspace cấp.

**Service principal không tự động thay thế credentials của nguồn dữ liệu.** Một ứng dụng có thể dùng service principal để gọi API Power BI, trong khi semantic model vẫn cần credentials riêng để truy cập SQL Server, Azure SQL hoặc nguồn khác.

### 2.3. Windows service account

Windows service account là danh tính mà dịch vụ chạy trên máy Windows sử dụng. Nó quyết định dịch vụ có thể:

- Đọc thư mục hoặc file trên máy.
- Truy cập network share.
- Xác thực Windows Integrated với SQL Server.
- Mở kết nối tới nguồn nội bộ.
- Ghi log hoặc file tạm theo quyền được cấp.

Tài khoản chạy Gateway không nhất thiết là tài khoản mà Gateway dùng để truy vấn database. Hai danh tính có thể khác nhau và phải được quản lý riêng.

## 3. Bốn lớp quyền trong một luồng refresh

Có thể chia một lần refresh thành bốn lớp:

1. **BI platform identity:** danh tính mà Power BI Service, Tableau Cloud, Looker hoặc Data Studio sử dụng để thực hiện tác vụ.
2. **Gateway/connector runtime identity:** danh tính chạy phần mềm trung gian như On-premises Data Gateway hoặc Tableau Bridge.
3. **Data source credential:** thông tin xác thực dùng để đăng nhập database, API hoặc dịch vụ nguồn.
4. **Data authorization:** quyền đọc bảng, dataset, project, schema, view hoặc dòng dữ liệu cụ thể.

Ví dụ Power BI refresh SQL Server nội bộ:

- Power BI Service nhận lịch refresh của semantic model.
- Power BI Service định tuyến truy vấn qua On-premises Data Gateway.
- Windows service account chạy tiến trình Gateway.
- Gateway dùng data source credentials đã cấu hình cho SQL Server.
- SQL Server kiểm tra login và quyền SELECT của tài khoản truy vấn.

Nếu Gateway chạy nhưng database password hết hạn, refresh vẫn thất bại. Nếu database credentials đúng nhưng Gateway offline, refresh cũng thất bại.

### 3.1. Sơ đồ luồng truy cập

~~~mermaid
flowchart LR
    A["BI Service / Refresh Scheduler"] --> B["Gateway hoặc Bridge"]
    B --> C["Data Source Credentials"]
    C --> D["Database / API / File Source"]
    D --> E["Query Result"]
    E --> A
    F["Windows Service Identity"] --> B
    G["Secret Store / Credential Store"] --> C
~~~

Service identity giúp tiến trình trung gian hoạt động. Data source credentials giúp truy cập nguồn. Secret store giữ bí mật. Các lớp này cần được kiểm tra độc lập.

## 4. Chọn phương thức xác thực phù hợp

Không phải mọi nguồn đều hỗ trợ cùng một kiểu credentials.

| Phương thức | Cách hoạt động | Phù hợp |
|---|---|---|
| Username/password | Dùng tài khoản và mật khẩu ở database hoặc dịch vụ. | Database truyền thống, API có hỗ trợ. |
| Windows Authentication | Dùng danh tính Windows/Active Directory. | SQL Server hoặc nguồn trong domain. |
| OAuth 2.0 | Người dùng hoặc ứng dụng cấp quyền cho BI qua token. | BigQuery, Snowflake, Microsoft và dịch vụ cloud tùy connector. |
| Service account | Workload xác thực bằng danh tính máy. | BigQuery hoặc dịch vụ cloud hỗ trợ service account. |
| Service principal | Ứng dụng xác thực qua Microsoft Entra ID. | Power BI REST API, automation và dịch vụ hỗ trợ app identity. |
| Certificate/key pair | Dùng private key hoặc chứng thư để chứng minh danh tính. | Một số database và dịch vụ cloud. |
| Managed identity | Dịch vụ cloud nhận danh tính do nền tảng quản lý. | Workload chạy trên Azure hoặc cloud hỗ trợ. |

Chọn phương thức dựa trên khả năng của connector, chính sách bảo mật và yêu cầu audit. Không giả định một loại credentials có thể dùng cho tất cả nguồn.

### 4.1. Xác thực theo người dùng và xác thực dùng chung

**Per-user credentials**: mỗi người dùng xác thực bằng danh tính riêng. Quyền dữ liệu và audit có thể gắn với người đó.

**Shared workload credentials**: tác vụ tự động dùng một danh tính chung được quản trị. Phù hợp cho refresh không phụ thuộc người dùng đang đăng nhập, nhưng cần giới hạn quyền và ghi nhận owner.

Ví dụ:

- BigQuery OAuth trong Looker có thể yêu cầu từng người dùng xác thực bằng Google account của họ.
- BigQuery service account cho phép workload dùng danh tính service account.
- Looker Studio Viewer’s Credentials yêu cầu người xem có quyền truy cập dữ liệu.
- Looker Studio Owner’s Credentials cho phép report viewer truy cập dữ liệu bằng credentials của owner nguồn.

Mỗi cách tạo ra mô hình quyền và audit khác nhau.

## 5. Nguyên tắc quyền tối thiểu

Tài khoản refresh chỉ cần quyền đọc dữ liệu mà báo cáo sử dụng, trừ khi có yêu cầu cụ thể như tạo bảng tạm hoặc persistent derived table.

Một database identity dành cho BI thường cần:

- Quyền kết nối tới database.
- SELECT trên schema, bảng hoặc view được phê duyệt.
- Quyền đọc metadata cần thiết.
- Quyền thực thi stored procedure nếu truy vấn thực sự cần.
- Quyền ghi trong scratch schema riêng nếu nền tảng cần tạo bảng trung gian.

Không cấp quyền db_owner, sysadmin, project owner hoặc tenant admin cho tài khoản refresh chỉ để “chạy cho khỏi lỗi”.

### 5.1. Tách tài khoản theo workload

Nên cân nhắc tách:

- Production và Development.
- Sales và Finance nếu có ranh giới quyền dữ liệu.
- Refresh report và automation quản trị.
- API integration và database query.
- Dịch vụ vận hành và người dùng tương tác.

Khi một secret bị lộ hoặc một tích hợp cần dừng, phạm vi ảnh hưởng sẽ nhỏ hơn.

### 5.2. Không dùng tài khoản nhân viên làm danh tính vận hành dài hạn

Nếu refresh phụ thuộc vào tài khoản của một nhân viên:

- Nhân viên đổi mật khẩu.
- MFA hoặc conditional access thay đổi.
- Token OAuth bị thu hồi.
- Nhân viên nghỉ việc hoặc bị vô hiệu hóa.
- Quyền bị thay đổi theo chính sách nhân sự.

Tác vụ có thể ngừng hoạt động dù không ai sửa báo cáo.

Với workload chạy lâu dài, hãy dùng danh tính được tổ chức quản lý và có owner thay thế. Nếu nền tảng yêu cầu per-user OAuth, phải có quy trình quản lý token, owner và reauthorization.

## 6. Quản lý secret an toàn

Secret có thể là:

- Password.
- OAuth client secret.
- Refresh token hoặc access token.
- Service account JSON key.
- Private key.
- Certificate và passphrase.
- Gateway recovery key.
- API key.

Không đưa secret vào:

- LookML hoặc file model.
- PBIX/PBIP source control.
- Excel cell hoặc Power Query M query.
- Tableau workbook hoặc calculated field.
- Google Sheets hoặc tài liệu chia sẻ rộng.
- Git repository.
- URL, query string hoặc log.
- Screenshot và ticket hỗ trợ công khai.

### 6.1. Dùng nơi lưu trữ phù hợp

Ưu tiên cơ chế credential store hoặc secret manager do nền tảng hỗ trợ, ví dụ:

- Microsoft Entra ID, Azure Key Vault hoặc kho bí mật của doanh nghiệp.
- Google Cloud IAM và Secret Manager.
- Windows Credential Manager cho những credential mà ứng dụng Windows được thiết kế để lưu ở đó.
- Credential store được quản trị trong Power BI, Tableau Cloud hoặc Looker.
- Hệ thống quản lý mật khẩu doanh nghiệp.

Không tự ghi secret vào file cấu hình plaintext chỉ vì script cần đọc.

### 6.2. Phân loại secret và owner

Một inventory credentials có thể gồm:

| Trường | Nội dung |
|---|---|
| Credential ID | Mã tham chiếu nội bộ, không chứa secret. |
| Platform | Power BI, Tableau, Looker, Data Studio hoặc Excel. |
| Workload | Tên refresh hoặc integration. |
| Identity | Service account, service principal hoặc user identity. |
| Source | Database, API, file share hoặc cloud dataset. |
| Owner | Nhóm chịu trách nhiệm. |
| Permission scope | Quyền đã cấp. |
| Expiry | Ngày hết hạn nếu có. |
| Rotation window | Chu kỳ hoặc mốc cần thay. |
| Dependencies | Report, dataset, gateway hoặc schedule sử dụng. |
| Last tested | Thời điểm kiểm tra gần nhất. |

Inventory không lưu password, private key hoặc token. Nó chỉ ghi nơi tham chiếu và người quản lý.

## 7. Quy trình vòng đời credentials

Credentials cần được quản lý từ lúc tạo đến lúc thu hồi.

### 7.1. Tạo

1. Xác định workload và nguồn dữ liệu.
2. Chọn phương thức xác thực được hỗ trợ.
3. Tạo danh tính riêng cho workload nếu phù hợp.
4. Cấp quyền tối thiểu.
5. Lưu secret trong credential store hoặc secret manager.
6. Ghi owner, dependency và expiry vào inventory.
7. Kiểm tra kết nối bằng tác vụ thử.

### 7.2. Sử dụng

- Không gửi secret qua email hoặc chat.
- Không chia sẻ credentials cá nhân giữa các developer.
- Không log access token hoặc password.
- Không cấp quyền tạm rồi quên thu hồi.
- Theo dõi lần sử dụng cuối và quyền không còn cần thiết.

### 7.3. Xoay vòng (rotation)

Quy trình an toàn:

1. Tạo secret hoặc credential mới nếu nền tảng hỗ trợ song song.
2. Cập nhật secret store.
3. Cập nhật nơi nền tảng BI lấy credentials.
4. Chạy test connection.
5. Chạy một lần refresh thủ công.
6. Theo dõi các schedule và report phụ thuộc.
7. Chuyển hoàn toàn sang credential mới.
8. Thu hồi credential cũ.
9. Ghi nhận người thực hiện và thời điểm rotation.

Không thu hồi secret cũ trước khi xác nhận tất cả dependency đã dùng credential mới, trừ trường hợp phải phản ứng khẩn cấp khi secret bị lộ.

### 7.4. Thu hồi

Khi tích hợp không còn dùng:

- Xóa hoặc disable credential.
- Thu hồi OAuth grant/token.
- Gỡ quyền database và IAM.
- Gỡ thành viên gateway hoặc Bridge pool nếu cần.
- Xác nhận refresh schedule đã chuyển hoặc dừng.
- Cập nhật inventory và audit record.

## 8. Phân biệt gateway với credentials nguồn dữ liệu

Gateway là thành phần trung gian giúp dịch vụ BI trên cloud truy cập nguồn dữ liệu nằm trong mạng nội bộ hoặc mạng riêng.

Gateway thường:

- Chạy trên máy chủ hoặc máy ảo do tổ chức quản lý.
- Mở kết nối outbound tới dịch vụ cloud theo yêu cầu nền tảng.
- Nhận yêu cầu truy vấn hoặc refresh.
- Truy cập database, file share hoặc nguồn nội bộ.
- Trả kết quả về BI service.

Gateway **không phải** tài khoản database. Nó cũng không tự cấp quyền đọc dữ liệu.

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Gateway service identity | Windows service chạy dưới tài khoản nào? |
| Gateway recovery key | Dùng để khôi phục hoặc di chuyển gateway ra sao? |
| Data source credentials | Dùng danh tính nào để đăng nhập nguồn? |
| Database permissions | Danh tính đó đọc được bảng nào? |
| Gateway mapping | Dataset kết nối đúng data source entry nào? |

Đừng sửa Windows service account khi lỗi thực chất là database password hết hạn. Đừng cấp database admin cho gateway process nếu vấn đề là gateway không chạy.

## 9. Power BI On-premises Data Gateway

Power BI Service cần On-premises Data Gateway khi semantic model hoặc dataflow cần truy cập nguồn nằm trong mạng riêng mà dịch vụ cloud không thể truy cập trực tiếp.

Gateway chạy trên máy Windows trong mạng có thể kết nối tới nguồn dữ liệu.

### 9.1. Standard mode và personal mode

Power BI có gateway personal mode và standard mode (enterprise).

| Chế độ | Đặc điểm | Phù hợp |
|---|---|---|
| Personal mode | Gắn với một người dùng và phạm vi sử dụng cá nhân. | Tình huống cá nhân hoặc thử nghiệm được hỗ trợ. |
| Standard mode | Gateway dùng chung cho nhiều người dùng và nhiều kết nối dữ liệu được quản trị. | Tổ chức, workspace và vận hành production. |

Đối với hệ thống báo cáo doanh nghiệp, standard mode thường phù hợp hơn vì có thể quản lý data source, user access và cluster.

### 9.2. Tài khoản chạy Gateway Service

Khi cài On-premises Data Gateway trên Windows, service mặc định có thể chạy dưới:

`NT SERVICE\PBIEgwService`

Tổ chức có thể đổi sang domain account hoặc managed service account trong các tình huống được hỗ trợ.

Không đổi tài khoản mặc định chỉ vì muốn tên service “đẹp hơn”. Chỉ thay đổi khi có yêu cầu về Windows Authentication, network resource, chính sách domain hoặc kiến trúc vận hành.

Khi đổi service account, dùng ứng dụng On-premises Data Gateway để thực hiện theo quy trình của Microsoft. Việc này cần recovery key của gateway.

### 9.3. Gateway service account không phải database credential

Ví dụ:

- Gateway Windows service chạy bằng `DOMAIN\svc-pbi-gateway`.
- Data source entry trong gateway dùng SQL Authentication `bi_readonly`.
- SQL Server cấp SELECT cho `bi_readonly` trên schema `sales_mart`.

Trong trường hợp này:

- `svc-pbi-gateway` cho phép tiến trình Windows chạy và truy cập tài nguyên cần thiết.
- `bi_readonly` là danh tính SQL Server dùng khi thực hiện truy vấn.
- Quyền SELECT được kiểm tra trên SQL Server đối với `bi_readonly`.

Nếu nguồn dùng Windows Authentication thay vì SQL Authentication, cần xác định danh tính Windows thực sự được sử dụng khi gateway truy cập nguồn. Không suy luận rằng mọi kết nối qua gateway đều dùng tài khoản chạy service.

## 10. Đăng ký data source và map trong Power BI Gateway

Sau khi cài gateway standard mode:

1. Đăng nhập Power BI Service bằng tài khoản có quyền quản trị gateway.
2. Mở khu vực Manage connections and gateways.
3. Tạo data source connection cho loại nguồn tương ứng.
4. Nhập server và database hoặc đường dẫn nguồn theo đúng cấu hình.
5. Chọn authentication method.
6. Nhập credentials trong phần quản lý kết nối.
7. Kiểm tra connection.
8. Thêm người dùng hoặc nhóm được phép sử dụng data source.
9. Mở semantic model settings và map tới gateway/data source phù hợp.
10. Chạy refresh thử và xem refresh history.

### 10.1. Server và database phải khớp

Nếu Power BI Desktop kết nối bằng:

- Server: `sql-prod.company.local`
- Database: `SalesDW`

thì cấu hình gateway cần khớp với cách định danh nguồn mà semantic model sử dụng.

Một lỗi thường gặp là Desktop dùng tên DNS đầy đủ nhưng gateway entry dùng IP hoặc alias khác. Dù cùng trỏ tới một máy, nền tảng có thể không nhận ra đó là cùng data source để map.

Kiểm tra:

- Server name.
- Instance name hoặc port nếu có.
- Database.
- Connector type.
- Authentication method.
- Privacy level và các tùy chọn liên quan.

## 11. Gateway cluster, high availability và recovery key

Một gateway duy nhất có thể trở thành điểm lỗi đơn. Với hệ thống quan trọng, có thể triển khai gateway cluster gồm nhiều node.

Cluster giúp dịch vụ cloud chuyển sang node khác khi node chính không sẵn sàng theo cơ chế nền tảng hỗ trợ.

### 11.1. Nguyên tắc triển khai

- Cài node trên máy chủ ổn định, có mạng tới nguồn.
- Cập nhật gateway version theo lịch quản trị.
- Bảo đảm node trong cluster dùng cùng cấu hình và recovery key tương ứng.
- Theo dõi trạng thái từng node.
- Không để tất cả node phụ thuộc cùng một máy chủ hoặc cùng một điểm mạng dễ lỗi.
- Kiểm tra nguồn dữ liệu và credentials trên cấu hình cluster.
- Thử kịch bản failover trong môi trường kiểm soát.

Cluster không tự khắc phục database ngừng hoạt động hoặc credentials hết hạn. Nó chỉ tăng khả năng sẵn sàng của lớp gateway.

### 11.2. Recovery key là gì?

Recovery key được dùng cho thao tác khôi phục hoặc di chuyển gateway và một số thay đổi cấu hình quan trọng. Nó không phải password database và không phải mật khẩu đăng nhập Windows.

Quản lý recovery key như một secret có độ nhạy cao:

- Lưu trong kho bí mật được kiểm soát.
- Giới hạn người có quyền truy cập.
- Không ghi vào tài liệu hướng dẫn chung.
- Không gửi cùng thông tin server/database trong ticket.
- Kiểm tra khả năng truy xuất theo quy trình DR.

Nếu mất recovery key, khả năng khôi phục gateway hiện có có thể bị ảnh hưởng. Hãy lưu an toàn ngay khi tạo gateway.

## 12. Credentials và refresh trong Power BI Service

Power BI Desktop có thể truy vấn thành công bằng credentials trong máy người phát triển, nhưng khi publish lên Power BI Service, semantic model cần credentials và gateway mapping riêng.

Sau khi publish:

1. Mở semantic model settings.
2. Kiểm tra Gateway and cloud connections.
3. Map nguồn nội bộ vào gateway data source.
4. Mở Data source credentials.
5. Cấu hình phương thức xác thực nếu cần.
6. Kiểm tra privacy level và các tùy chọn phù hợp.
7. Cấu hình scheduled refresh.
8. Chạy refresh thủ công.
9. Kiểm tra Refresh history.

Nếu password database đổi hoặc OAuth authorization bị thu hồi, credentials được lưu trong dịch vụ cần được cập nhật hoặc xác thực lại.

### 12.1. Refresh schedule có thể bị tắt sau lỗi liên tiếp

Power BI có thể tự vô hiệu hóa lịch refresh sau nhiều lần lỗi liên tiếp hoặc khi phát hiện lỗi không thể tự phục hồi như credentials không hợp lệ/hết hạn.

Khi refresh thất bại:

- Xem Refresh history.
- Kiểm tra Gateway status.
- Kiểm tra Data source credentials.
- Kiểm tra gateway mapping.
- Sửa nguyên nhân gốc.
- Bật lại schedule sau khi xác nhận refresh thành công.

Không chỉ bật lại lịch khi credentials vẫn sai. Điều đó sẽ tạo thêm lỗi và không khôi phục dữ liệu.

### 12.2. Service principal cho Power BI automation

Service principal có thể dùng để tự động hóa một số hoạt động quản trị hoặc gọi Power BI REST API, tùy tenant setting và API.

Cần phân biệt:

- Service principal gọi API Power BI.
- Gateway Windows service account chạy gateway.
- Data source credentials đăng nhập SQL Server hoặc cloud source.
- Người dùng cuối có quyền xem report.

Một service principal có thể cần được cho phép trong tenant settings và cấp quyền workspace/API phù hợp. Nó không tự động được phép đọc mọi semantic model hoặc database.

Không dùng tenant admin hoặc global admin làm identity cho script nếu chỉ cần thao tác trên một workspace.

## 13. Tableau Bridge và tài khoản chạy dịch vụ

Tableau Bridge cho phép Tableau Cloud truy cập nguồn dữ liệu nằm trong mạng riêng thông qua client chạy trong môi trường do tổ chức quản lý.

Bridge thường cần hai lớp danh tính:

1. Tableau Cloud account để client đăng ký và giao tiếp với site.
2. Windows account chạy Bridge để client hoạt động và truy cập tài nguyên nội bộ.

Ngoài ra, data source có thể cần database credentials riêng.

### 13.1. Application Mode và Service Mode

| Chế độ | Cách hoạt động | Lưu ý |
|---|---|---|
| Application Mode | Bridge chạy như ứng dụng Windows trong phiên người dùng. | Người dùng Windows phải đăng nhập để refresh hoặc live query tiếp tục. |
| Service Mode | Bridge chạy như Windows service. | Có thể hoạt động khi người dùng đăng xuất; máy phải bật và dịch vụ hoạt động. |

Service Mode phù hợp hơn với vận hành liên tục và Bridge pool. Trên Windows, tài khoản chạy Bridge Service Mode cần thuộc nhóm local Administrators, được phép đăng nhập vào Windows và lưu credentials theo yêu cầu của Tableau.

### 13.2. Tài khoản Windows phải truy cập được nguồn

Nếu Bridge đọc file trên network share, Windows service account cần quyền tới share và thư mục. Nếu dùng Windows Authentication tới database, tài khoản Windows chạy Bridge cần được cấp quyền tương ứng.

Đối với SQL Authentication hoặc credentials nhúng trong published data source, thông tin xác thực database có thể khác tài khoản Windows chạy Bridge.

### 13.3. Credentials của Tableau Bridge

Cách lưu và sử dụng credentials phụ thuộc kiểu lịch refresh:

- Bridge refresh schedules có thể dùng credentials được nhúng trong published data source trên Tableau Cloud.
- Bridge legacy schedules có thể yêu cầu nhập credentials trong client; các credentials này được lưu trong Windows Credential Manager.
- Với Windows Authentication, database có thể dùng danh tính Windows của tiến trình Bridge nên không cần nhúng username/password database riêng.

Không giả định mọi Bridge schedule lưu credentials theo cùng một cách. Kiểm tra loại schedule, connector và chế độ authentication.

### 13.4. Bridge Pool và tính sẵn sàng

Với workload quan trọng:

- Dùng client pool theo hướng dẫn Tableau.
- Chạy client ở Service Mode nếu cần hoạt động không phụ thuộc phiên đăng nhập.
- Theo dõi client online/offline và trạng thái refresh.
- Kiểm tra quyền Windows account trên nguồn.
- Không cài nhiều client độc lập trên cùng máy dưới nhiều Windows user nếu kiến trúc không hỗ trợ.
- Theo dõi Jobs và Connected Data Sources trong Tableau Cloud.

## 14. Credentials trong Looker Database Connection

Looker truy vấn database thông qua connection được cấu hình trong phần quản trị.

Tùy dialect, có thể dùng:

- Database username/password.
- OAuth.
- Google Cloud service account.
- Key hoặc certificate file.
- Cơ chế xác thực riêng của database.

Ví dụ với BigQuery, Looker có thể dùng OAuth để mỗi người dùng xác thực bằng Google account hoặc dùng service account làm danh tính chung cho connection.

### 14.1. OAuth theo người dùng

Khi connection dùng OAuth:

- Mỗi người dùng cần authorize theo quy trình của database.
- Query có thể chạy với quyền của user đó.
- Audit có thể xác định người dùng phát sinh query.
- Token hoặc authorization bị thu hồi có thể làm query, schedule hoặc alert của người dùng thất bại.

Cách này phù hợp khi cần quyền và audit theo từng người dùng, nhưng phải quản lý vòng đời token và schedule owner.

### 14.2. Service account dùng chung cho database connection

Khi connection dùng service account:

- Looker dùng danh tính service account để truy cập nguồn.
- Cần cấp quyền IAM/database phù hợp.
- Người xem Explore không nhất thiết phải có quyền trực tiếp trên database.
- Quyền dữ liệu của người dùng cần được kiểm soát ở Looker model, access filter, user attribute hoặc lớp bảo mật nguồn phù hợp.

Một service account dùng chung không nên có quyền rộng hơn nhu cầu truy vấn của model.

### 14.3. Looker API service account khác database service account

Looker API credentials gắn với một Looker user hoặc API-only service account. API request chạy theo quyền của Looker identity đó.

Điều này khác với service account mà Looker database connection dùng để đăng nhập BigQuery.

Ví dụ:

- Looker API service account: cho một script chạy query hoặc quản trị content qua Looker API.
- BigQuery service account: cho Looker database connection thực thi SQL trên BigQuery.

Hai danh tính có thể hoàn toàn độc lập. Không dùng API key Looker để đăng nhập database.

### 14.4. Không đặt credentials trong LookML

Model file chỉ tham chiếu connection name:

~~~lookml
connection: "warehouse_sales_prod"

explore: orders {
  label: "Đơn hàng"
}
~~~

Username, password, OAuth client secret, service account key hoặc certificate thuộc cấu hình connection/credential store. Không ghi chúng vào file LookML hoặc Git.

## 15. Data credentials trong Looker Studio (Data Studio)

Looker Studio có ba lựa chọn credentials phổ biến cho data source.

| Loại credentials | Cách truy cập | Tác động |
|---|---|---|
| Owner's Credentials | Dùng quyền của credential owner. | Viewer có thể xem report mà không cần quyền trực tiếp trên nguồn. |
| Viewer's Credentials | Mỗi viewer dùng credentials của chính họ. | Viewer cần được cấp quyền truy cập nguồn dữ liệu. |
| Service Account Credentials | Dùng danh tính service account không phải con người. | Cần cấp quyền service account trên nguồn và cấu hình theo connector. |

### 15.1. Owner's Credentials

Phù hợp khi tổ chức muốn chia sẻ báo cáo cho người không có quyền truy cập trực tiếp tới nguồn dữ liệu, nhưng phải kiểm soát chặt ai được xem report.

Ví dụ, data source dùng credentials của owner để truy vấn một BigQuery view. Người xem report có thể thấy dữ liệu qua report dù không có quyền mở dataset trực tiếp.

Rủi ro: nếu report chứa dữ liệu rộng hơn phạm vi mà viewer nên xem, việc chia sẻ report có thể làm lộ thông tin. Quyền chia sẻ report và quyền truy cập dữ liệu cần được đánh giá cùng nhau.

### 15.2. Viewer's Credentials

Mỗi người xem phải có quyền truy cập dữ liệu nguồn. Cách này giúp quyền truy cập phản ánh danh tính người xem.

Phù hợp khi:

- Nguồn đã quản lý quyền từng người dùng.
- Cần audit theo viewer.
- Không muốn người xem kế thừa credentials của owner.

### 15.3. Service Account Credentials

Service account đại diện cho một workload không phải con người. Data source dùng identity này để truy cập nguồn.

Cần:

- Tạo service account theo chính sách cloud.
- Cấp quyền tối thiểu trên dataset hoặc file nguồn.
- Cấu hình credentials theo hướng dẫn connector.
- Kiểm tra các quyền bổ sung của service agent nếu nền tảng yêu cầu.
- Theo dõi key hoặc token theo chính sách tổ chức.

Với Google Sheets, ví dụ, sheet cần được chia sẻ cho service account email với quyền phù hợp. Một số luồng tích hợp còn yêu cầu Data Studio Service Agent có quyền tạo token cho service account. Hãy làm theo hướng dẫn connector cụ thể thay vì áp dụng một cấu hình chung cho mọi nguồn.

### 15.4. Embedded và reusable data source

Data source embedded nằm trong report. Người có quyền chỉnh sửa report có thể sửa cấu hình data source embedded.

Reusable data source được quản lý riêng và có thể dùng trong nhiều report. Điều này giúp chuẩn hóa connection và credentials giữa các báo cáo.

Với dữ liệu quan trọng, cần xác định owner của reusable data source, ai có quyền chỉnh sửa connection và ai chịu trách nhiệm rotation.

## 16. Credentials trong Excel và Power Query

Excel Power Query có thể kết nối database, file, API, SharePoint, OneDrive và nhiều nguồn khác.

Trong Excel Desktop, credentials thường được quản lý qua Data Source Settings hoặc cơ chế đăng nhập của connector.

Để xem hoặc cập nhật quyền truy cập trong Excel Desktop, mở **Data → Get Data → Data Source Settings**, chọn nguồn trong workbook hoặc Global Permissions, sau đó mở Edit Permissions để kiểm tra loại credentials và chỉnh sửa khi cần. Tên menu có thể khác nhẹ theo phiên bản Excel và connector.

Các kiểu xác thực có thể gồm:

- Windows.
- Database.
- Organizational account/OAuth.
- Anonymous.
- API key hoặc cơ chế riêng của connector.

### 16.1. Credentials của workbook không tự động là credentials của cloud refresh

Một workbook chạy thành công trên máy nhân viên không có nghĩa mọi người dùng hoặc dịch vụ đều refresh được.

Khi chuyển workbook hoặc publish lên nền tảng cloud, cần xác định:

- Ai sở hữu connection?
- Credentials có được lưu trong môi trường cloud không?
- Nguồn có cần gateway không?
- Gateway có thể truy cập file hoặc database không?
- Connector có hỗ trợ refresh trong môi trường đích không?
- OAuth token có còn hiệu lực không?

### 16.2. File nguồn và network share

Nếu Power Query đọc file từ ổ đĩa local như `C:\Reports\sales.xlsx`, một dịch vụ cloud không thể tự truy cập đường dẫn đó.

Cần chuyển file tới vị trí được dịch vụ hỗ trợ, như SharePoint/OneDrive hoặc network share truy cập qua gateway phù hợp.

Với network share, danh tính chạy gateway phải có quyền đọc file và thư mục. Nếu data source dùng Windows Authentication, quyền Windows cần được kiểm tra ở đúng runtime identity.

### 16.3. Privacy level khi kết hợp nhiều nguồn

Power Query có privacy level như Private, Organizational và Public. Các mức này giúp kiểm soát việc dữ liệu từ một nguồn được chuyển sang nguồn khác trong quá trình combine hoặc query folding.

- Private: dữ liệu nhạy cảm hoặc chỉ dành cho người được phép.
- Organizational: dữ liệu chỉ được chia sẻ trong phạm vi tổ chức tin cậy.
- Public: dữ liệu có thể được công khai.

Không chọn Ignore Privacy Levels chỉ để né lỗi combine hoặc tăng tốc nếu chưa đánh giá nguy cơ dữ liệu nhạy cảm bị truyền sang nguồn khác. Privacy level là một lớp bảo vệ luồng dữ liệu; nó không thay thế quyền truy cập tại database.

### 16.4. Tách credentials theo môi trường

Không dùng cùng một tài khoản database cho Development và Production nếu dữ liệu hoặc quyền khác nhau. Excel workbook thử nghiệm nên dùng nguồn test; workbook production phải dùng credentials được tổ chức phê duyệt.

## 17. Network và firewall cho Gateway/Bridge

Gateway hoặc Bridge chỉ hoạt động nếu máy chạy dịch vụ có thể truy cập cả hai phía:

1. Dịch vụ cloud quản lý gateway/Bridge.
2. Nguồn dữ liệu nội bộ hoặc private network.

Kiểm tra:

- DNS phân giải đúng hostname.
- TCP port tới database mở.
- Firewall cho phép kết nối theo hướng dẫn nhà cung cấp.
- Proxy cho phép domain và endpoint cần thiết.
- TLS certificate còn hiệu lực và đúng hostname.
- Windows service account có quyền truy cập nguồn.
- Máy không tự sleep hoặc tắt theo lịch.
- Có đủ dung lượng đĩa cho log và file tạm.
- Thời gian hệ thống và certificate chain chính xác.

Power BI Gateway và Tableau Bridge thường thiết lập kết nối outbound tới dịch vụ cloud; không tự mở inbound port rộng từ Internet vào mạng nội bộ nếu tài liệu kiến trúc không yêu cầu.

### 17.1. Không bỏ qua TLS để sửa lỗi kết nối

Nếu gặp lỗi certificate:

- Kiểm tra certificate chain.
- Kiểm tra hostname.
- Kiểm tra thời hạn chứng thư.
- Kiểm tra proxy có can thiệp TLS không.
- Cập nhật trust store theo quy trình IT.

Không tắt kiểm tra TLS hoặc dùng kết nối không mã hóa chỉ để refresh chạy lại.

## 18. Quy trình triển khai credentials và gateway

Một quy trình triển khai production có thể gồm:

### Bước 1: Lập inventory

Ghi rõ:

- Báo cáo/dataset.
- Nguồn dữ liệu.
- Kiểu connector.
- Authentication method.
- Credential owner.
- Gateway/Bridge cần dùng.
- Refresh schedule.
- Nhóm vận hành.
- SLA và người nhận cảnh báo.

### Bước 2: Tạo danh tính

- Chọn service account, service principal, database account hoặc OAuth user.
- Đặt tên theo môi trường và workload.
- Cấp quyền tối thiểu.
- Ghi owner và expiry.
- Không dùng tài khoản quản trị nếu không cần.

### Bước 3: Cài Gateway/Bridge

- Chọn máy chủ luôn hoạt động.
- Kiểm tra network tới nguồn và cloud.
- Cài đúng chế độ tiêu chuẩn hoặc service mode cần thiết.
- Đăng ký gateway/client với tenant/site.
- Cấu hình cluster/pool nếu cần HA.

### Bước 4: Cấu hình data source credentials

- Chọn đúng authentication method.
- Nhập credentials vào credential store của nền tảng.
- Map dataset/semantic model tới data source.
- Kiểm tra quyền database.
- Kiểm tra file share hoặc API permission nếu có.

### Bước 5: Test end-to-end

- Test connection.
- Chạy refresh thủ công.
- Kiểm tra số liệu sau refresh.
- Kiểm tra refresh history.
- Kiểm tra quyền người xem.
- Kiểm tra khi người dùng đăng xuất khỏi máy gateway.
- Kiểm tra lại sau khi gateway hoặc máy chủ khởi động lại.

### Bước 6: Bàn giao vận hành

- Ghi owner và người thay thế.
- Lưu recovery key/secret theo chính sách.
- Ghi runbook.
- Thiết lập cảnh báo.
- Ghi lịch rotation.
- Xác định quy trình khôi phục khi gateway offline hoặc credential hết hạn.

## 19. Xoay vòng credentials mà không gián đoạn refresh

Một ví dụ rotation database password:

1. DBA tạo password mới hoặc credential mới theo quy trình.
2. Nếu được hỗ trợ, giữ credential cũ còn hiệu lực trong giai đoạn chuyển tiếp.
3. Cập nhật secret store.
4. Cập nhật data source credentials trong Power BI/Tableau/Looker hoặc môi trường phù hợp.
5. Test connection.
6. Chạy refresh thủ công trên một dataset thử.
7. Chạy refresh các dataset production theo thứ tự ưu tiên.
8. Kiểm tra refresh history và dữ liệu.
9. Thu hồi password cũ.
10. Ghi nhận hoàn tất và thời điểm hết hiệu lực.

Nếu OAuth authorization thay đổi, cần kiểm tra các schedule hoặc alert phụ thuộc vào credentials của user đã authorize. Không chỉ cập nhật một connection rồi giả định mọi schedule đã hoạt động lại.

### 19.1. Rotation khẩn cấp khi secret bị lộ

Khi phát hiện secret bị lộ:

- Thu hồi hoặc vô hiệu hóa ngay theo mức độ rủi ro.
- Tạo credential mới.
- Cập nhật workload hợp lệ.
- Kiểm tra log truy cập bất thường.
- Rà soát các report, API và gateway phụ thuộc.
- Kiểm tra quyền đã bị lạm dụng.
- Ghi lại incident và hành động khắc phục.

Trong trường hợp này, ưu tiên ngăn truy cập trái phép. Có thể chấp nhận gián đoạn refresh có kiểm soát để bảo vệ dữ liệu.

## 20. Monitoring và cảnh báo

Theo dõi cả trạng thái danh tính, gateway và refresh.

| Chỉ số | Ý nghĩa |
|---|---|
| Gateway online status | Gateway có kết nối tới BI service hay không. |
| Bridge client status | Tableau Bridge có online và thuộc pool hay không. |
| Refresh success rate | Tỷ lệ refresh thành công. |
| Last successful refresh | Thời điểm refresh gần nhất thành công. |
| Credential expiry | Ngày hết hạn secret, certificate hoặc token nếu có. |
| Authentication failures | Số lỗi đăng nhập nguồn. |
| Gateway queue/wait time | Thời gian chờ xử lý trên gateway nếu có số liệu. |
| Refresh duration | Thời gian chạy refresh. |
| Source connectivity | Khả năng phân giải DNS, mở TCP và truy cập database. |
| Permission failures | Lỗi thiếu quyền trên bảng, dataset hoặc file. |

Cảnh báo nên gửi tới nhóm chịu trách nhiệm, không chỉ một cá nhân. Với credentials sắp hết hạn, nên cảnh báo trước đủ thời gian để rotation và kiểm thử.

### 20.1. Không ghi secret vào log

Log nên ghi:

- Credential ID hoặc connection name.
- Tên workload.
- Nguồn dữ liệu.
- Thời gian lỗi.
- Mã lỗi.
- Correlation ID nếu có.

Không ghi password, token, private key hoặc recovery key.

## 21. Bảng xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Gateway offline | Windows service dừng, máy tắt, network/proxy lỗi. | Kiểm tra Windows Services, gateway status, outbound connectivity. |
| Gateway online nhưng refresh thất bại | Data source credentials hết hạn hoặc mapping sai. | Kiểm tra connection entry, server/database và credentials. |
| Login failed | Password sai, account khóa, token bị thu hồi. | Kiểm tra credential store và log xác thực nguồn. |
| Access denied | Identity đăng nhập được nhưng thiếu SELECT hoặc quyền file. | Kiểm tra grants trên database/share. |
| Desktop chạy, Service refresh lỗi | Desktop dùng credentials cá nhân hoặc local path. | Kiểm tra cloud credentials, gateway và nguồn có thể truy cập từ server. |
| Refresh không tìm thấy gateway | Dataset chưa map đúng data source hoặc user không được cấp quyền. | Kiểm tra gateway mapping và gateway data source users. |
| Tableau Bridge không refresh khi logout | Bridge chạy Application Mode. | Chuyển sang Service Mode nếu phù hợp và kiểm tra Windows account. |
| Bridge không đọc file share | Windows service account thiếu quyền share/NTFS. | Kiểm tra quyền trên cả share và thư mục. |
| Looker query yêu cầu OAuth lại | User token bị thu hồi hoặc OAuth client thay đổi. | Reauthorize theo quy trình và kiểm tra schedule owner. |
| Looker API trả 401/403 | API credentials sai hoặc Looker role không đủ. | Kiểm tra API-only service account và permission. |
| Looker database connection lỗi | DB account, service account key, OAuth hoặc network sai. | Test connection và xem Status Details. |
| Looker Studio viewer không thấy dữ liệu | Viewer credentials không có quyền hoặc owner credential bị thu hồi. | Kiểm tra data credentials và quyền nguồn. |
| Power Query refresh trên máy được nhưng cloud thất bại | Credentials hoặc connector khác nhau giữa môi trường. | Kiểm tra Data Source Settings, gateway và connector support. |
| Refresh schedule bị tắt | Nhiều lần thất bại hoặc lỗi credentials không thể phục hồi. | Sửa lỗi, chạy thử rồi bật lại schedule. |
| Sau rotation nhiều report lỗi | Có dependency chưa được cập nhật. | Tra inventory và kiểm tra tất cả dataset/connection phụ thuộc. |

## 22. Tình huống thực hành: vận hành BI đa nền tảng

Một doanh nghiệp có:

- SQL Server SalesDW nằm trong mạng nội bộ.
- Power BI Service refresh semantic model Sales mỗi giờ.
- Tableau Cloud dùng Tableau Bridge để refresh extract vùng.
- Looker truy vấn BigQuery.
- Looker Studio dùng BigQuery và Google Sheets.
- Excel Power Query được nhóm Finance sử dụng để đối soát.
- Nhân viên BI không được dùng tài khoản cá nhân làm identity vận hành production.

### 22.1. Yêu cầu thiết kế

1. Tạo identity nào cho Windows Gateway service?
2. Tạo database account nào cho SQL Server?
3. Power BI Service dùng Gateway ra sao?
4. Có cần service principal cho Power BI REST API automation không?
5. Tableau Bridge chạy dưới Windows account nào?
6. Tableau Cloud credentials khác database credentials thế nào?
7. Looker BigQuery connection dùng OAuth hay service account?
8. Looker API integration dùng identity nào?
9. Looker Studio nên chọn Owner's, Viewer's hay Service Account Credentials?
10. Excel workbook cần xử lý credentials khi chuyển từ desktop sang cloud ra sao?
11. Lập kế hoạch rotation và cảnh báo hết hạn.
12. Thiết kế test khi gateway hoặc Bridge khởi động lại.

### 22.2. Phương án tự đối chiếu

**Power BI và SQL Server**

- Cài standard On-premises Data Gateway trên máy chủ quản trị.
- Giữ Windows service account theo cấu hình mặc định nếu không có yêu cầu đổi.
- Tạo SQL account chỉ đọc, ví dụ bi_sales_readonly, có SELECT trên schema cần thiết.
- Cấu hình data source credentials trong gateway.
- Map semantic model vào đúng gateway connection.
- Nếu cần automation REST API, tạo service principal riêng và cấp quyền workspace/API phù hợp. Service principal không thay database credential.

**Tableau Cloud**

- Cài Bridge trên máy Windows luôn hoạt động.
- Dùng Windows service account được phê duyệt để chạy Service Mode.
- Cấp quyền đọc network share/database cần thiết.
- Cấu hình Tableau Cloud client identity và database credentials theo loại schedule.
- Theo dõi Bridge pool và refresh jobs.

**Looker**

- Với BigQuery, chọn OAuth nếu cần truy vấn theo quyền từng người dùng; chọn service account nếu workload cần danh tính chung được quản trị.
- API automation dùng Looker API-only service account hoặc identity API phù hợp, tách khỏi BigQuery database identity.
- Không ghi key hoặc secret vào LookML.

**Looker Studio**

- Chọn Viewer’s Credentials khi mỗi người xem phải có quyền BigQuery/Sheets riêng.
- Chọn Service Account Credentials khi cần workload identity và connector hỗ trợ.
- Chọn Owner’s Credentials chỉ khi hiểu rõ phạm vi dữ liệu mà mọi viewer sẽ truy cập qua report.

**Excel Power Query**

- Dùng Data Source Settings để quản lý credentials trên desktop.
- Khi workbook chạy trong dịch vụ cloud hoặc semantic model, cấu hình credentials và gateway theo môi trường đích.
- Không giả định credentials trên máy Finance tự động được chuyển theo workbook.

**Rotation và monitoring**

- Inventory tất cả identity và dependency.
- Cảnh báo secret sắp hết hạn.
- Test refresh sau rotation.
- Theo dõi gateway/Bridge status, refresh history và quyền nguồn.
- Có owner và người thay thế cho từng workload.

## 23. Bài tập độc lập: chẩn đoán refresh thất bại sau khi nhân viên nghỉ việc

Một báo cáo Power BI dùng SQL Server nội bộ. Trước đây refresh thành công mỗi ngày. Sau khi nhân viên BI nghỉ việc:

- Desktop file của người khác vẫn chạy được khi đăng nhập bằng tài khoản của họ.
- Power BI Service refresh thất bại với lỗi authentication.
- Gateway vẫn online.
- SQL Server không thay đổi schema.
- Lịch refresh bị vô hiệu hóa sau nhiều lần thất bại.

### 23.1. Yêu cầu

1. Nêu danh tính nào có thể đã bị ảnh hưởng.
2. Giải thích vì sao gateway online không chứng minh database credentials hợp lệ.
3. Nêu cách kiểm tra data source credentials trong gateway/semantic model.
4. Đề xuất database identity mới.
5. Nêu quyền tối thiểu cần cấp.
6. Lập quy trình thay credentials.
7. Nêu cách test refresh trước khi bật lại lịch.
8. Giải thích vai trò của gateway service account.
9. Nêu cách tránh phụ thuộc tài khoản cá nhân trong tương lai.
10. Xác định thông tin cần ghi vào credential inventory.

### 23.2. Đáp án tự đối chiếu

Khả năng cao refresh đang phụ thuộc credentials của nhân viên cũ hoặc OAuth token bị thu hồi. Gateway vẫn online chỉ chứng minh tiến trình gateway đang hoạt động và kết nối được tới dịch vụ cloud; nó không chứng minh SQL Server chấp nhận credentials đã lưu.

Cách xử lý:

1. Kiểm tra Refresh history để đọc lỗi cụ thể.
2. Kiểm tra Gateway status.
3. Kiểm tra data source mapping và Data source credentials.
4. Tạo database account riêng cho workload BI.
5. Cấp CONNECT và SELECT trên schema cần thiết.
6. Cập nhật credentials trong gateway hoặc semantic model settings theo kiểu kết nối.
7. Test connection và chạy refresh thủ công.
8. Đối soát số dòng và KPI sau refresh.
9. Bật lại schedule.
10. Ghi owner, permission, expiry, rotation date và dependency vào inventory.

Gateway service account tiếp tục chạy tiến trình gateway trên Windows. Database account mới thực hiện truy vấn SQL Server. Đây là hai danh tính khác nhau.

## 24. Checklist nghiệm thu quản lý credentials và gateway

### Danh tính và quyền

- [ ] Đã phân biệt human user, service account, service principal, Windows service account và database account.
- [ ] Mỗi workload production có identity và owner rõ ràng.
- [ ] Không dùng tài khoản cá nhân làm identity vận hành dài hạn nếu có lựa chọn phù hợp.
- [ ] Quyền database, cloud và workspace theo nguyên tắc tối thiểu.
- [ ] Service principal chỉ có quyền API/workspace cần thiết.
- [ ] Database account không có quyền quản trị ngoài nhu cầu.

### Credentials và secret lifecycle

- [ ] Secret không nằm trong mã nguồn, workbook hoặc Git.
- [ ] Credentials được lưu trong kho phù hợp.
- [ ] Có inventory, owner, expiry và dependency.
- [ ] Có quy trình rotation.
- [ ] Có quy trình revoke khẩn cấp.
- [ ] Có cảnh báo trước khi token/certificate/password hết hạn.
- [ ] Recovery key được quản lý như secret riêng.

### Gateway và Bridge

- [ ] Gateway/Bridge chạy trên máy chủ ổn định.
- [ ] Windows service identity được xác định rõ.
- [ ] Data source credentials được kiểm tra độc lập.
- [ ] Server, database và connector mapping chính xác.
- [ ] Network, DNS, firewall và TLS đã được kiểm tra.
- [ ] Cluster hoặc pool được thiết kế nếu yêu cầu HA.
- [ ] Đã thử refresh sau khi restart gateway/Bridge.
- [ ] Có owner và runbook cho từng gateway/client.

### Refresh và giám sát

- [ ] Refresh thủ công thành công.
- [ ] Refresh schedule chạy thành công.
- [ ] Đã kiểm tra Refresh history.
- [ ] Đã đối soát dữ liệu sau refresh.
- [ ] Có cảnh báo gateway offline.
- [ ] Có cảnh báo credentials sắp hết hạn.
- [ ] Có cảnh báo refresh thất bại.
- [ ] Có quy trình xử lý khi schedule tự bị tắt.
- [ ] Có người thay thế owner khi nhân sự thay đổi.

## 25. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu nhà cung cấp hiện hành trước khi cấu hình production:

1. [Configure scheduled refresh — Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-scheduled-refresh) — data source credentials, gateway mapping, refresh history và lỗi xác thực.
2. [On-premises data gateway service account — Microsoft Learn](https://learn.microsoft.com/en-us/data-integration/gateway/service-gateway-service-account) — tài khoản chạy Windows service và cách thay đổi.
3. [On-premises data gateway FAQ — Microsoft Learn](https://learn.microsoft.com/en-us/data-integration/gateway/service-gateway-onprem-faq) — gateway cluster, recovery key và vận hành.
4. [Tableau Bridge FAQ](https://help.tableau.com/current/online/en-us/to_bridge_faq.htm) — database credentials và Bridge schedule.
5. [About the Bridge Client](https://help.tableau.com/current/online/en-us/to_bridge_client.htm) — Application Mode, Service Mode và yêu cầu Windows account.
6. [Plan Your Bridge Deployment](https://help.tableau.com/current/online/en-us/to_bridge_scale.htm) — Windows service account, Tableau Cloud account, pool và triển khai.
7. [Bridge Security](https://help.tableau.com/current/online/en-us/to_bridge_security.htm) — credentials, Windows Credential Manager và kết nối TLS.
8. [Connecting Looker to your database](https://docs.cloud.google.com/looker/docs/connecting-to-your-db) — OAuth, service account và database account.
9. [Google BigQuery connections in Looker](https://docs.cloud.google.com/looker/docs/db-config-google-bigquery) — OAuth và service account cho BigQuery.
10. [Looker API authentication](https://docs.cloud.google.com/looker/docs/api-auth) — API credentials, service account và nguyên tắc least privilege.
11. [Data credentials — Looker Studio](https://docs.cloud.google.com/data-studio/data-credentials) — Owner's, Viewer's và Service Account Credentials.
12. [About connectors, data sources, and credentials](https://docs.cloud.google.com/data-studio/about-connectors-data-sources-and-credentials) — embedded/reusable data source và credential ownership.
13. [Manage data source settings and permissions — Power Query](https://support.microsoft.com/en-us/excel/manage-data-source-settings-and-permissions-power-query) — xem, sửa và xóa credentials trong Excel Power Query.
14. [Set privacy levels — Power Query](https://support.microsoft.com/en-us/excel/set-privacy-levels-power-query) — Private, Organizational, Public và bảo vệ dữ liệu khi combine.
15. [Power BI REST APIs for embedded analytics and automation](https://learn.microsoft.com/en-us/rest/api/power-bi/) — xác thực và sử dụng service principal cho API.
16. [Developer admin settings — Microsoft Fabric](https://learn.microsoft.com/en-us/power-bi/admin/service-admin-portal-developer) — tenant settings và security group cho service principal.

**Ghi nhớ:** Gateway là đường kết nối, Windows service account là danh tính chạy gateway, còn data source credentials là danh tính đăng nhập nguồn dữ liệu. Service principal dùng cho automation ứng dụng và không tự thay thế database credentials. Hãy tách danh tính theo workload, cấp quyền tối thiểu, lưu secret an toàn, kiểm thử rotation và theo dõi toàn bộ dependency để lịch refresh tiếp tục hoạt động khi nhân viên, mật khẩu hoặc token thay đổi.
