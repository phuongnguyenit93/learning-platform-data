# Kiểm soát chia sẻ bên ngoài, xuất dữ liệu và nhúng báo cáo

## 1. Vì sao bảo mật BI cần kiểm soát cả ba đường dữ liệu?

Một dashboard có thể chỉ hiển thị số liệu tổng hợp, nhưng dữ liệu vẫn có thể rời khỏi phạm vi kiểm soát qua file Excel, CSV, PDF, ảnh chụp, liên kết chia sẻ hoặc ứng dụng nhúng. Nếu chỉ kiểm tra ai được mở dashboard mà bỏ qua quyền export và cách nhúng, tổ chức có thể vô tình tiết lộ dữ liệu khách hàng, doanh thu theo đối tác hoặc thông tin nội bộ.

Ba đường truy cập cần được quản lý riêng:

- **Truy cập báo cáo:** ai được mở workspace, project, workbook, dashboard hoặc Explore?
- **Truy cập dữ liệu:** người đó được xem những hàng, cột và chỉ số nào?
- **Đưa dữ liệu ra ngoài:** người đó có thể tải, sao chép, gửi tiếp, nhúng hoặc truy cập qua API hay không?

Một người có quyền xem báo cáo không nhất thiết phải có quyền tải dữ liệu chi tiết. Một đối tác được nhúng dashboard chỉ nên thấy dữ liệu thuộc tài khoản của họ. Một file đã tải xuống có thể tồn tại ngoài nền tảng BI ngay cả khi quyền trên dashboard đã bị thu hồi.

Trong **BUSINESS_INTELLIGENCE**, báo cáo phục vụ quyết định kinh doanh thường chứa doanh thu, khách hàng, hiệu quả bán hàng và dữ liệu vận hành. Bài học thuộc chương **Bảo mật**, tập trung kiểm soát chia sẻ bên ngoài, xuất dữ liệu và nhúng báo cáo để dữ liệu chỉ đến đúng người, đúng phạm vi và đúng mục đích.

Sau bài học, người học có thể:

1. Phân loại dữ liệu và xác định rủi ro khi chia sẻ ra ngoài.
2. Phân biệt xác thực, quyền truy cập báo cáo và quyền dữ liệu.
3. Thiết kế quyền tối thiểu cho nhân viên, đối tác và khách hàng.
4. Áp dụng RLS, OLS hoặc bộ lọc theo người dùng đúng cách.
5. Kiểm soát export Excel, CSV, PDF, ảnh và dữ liệu chi tiết.
6. Phân biệt nhúng có xác thực với công khai trên Internet.
7. Thiết kế luồng nhúng an toàn cho Power BI, Tableau và Looker.
8. Quản lý token, bí mật ứng dụng, domain và quyền chia sẻ.
9. Kiểm thử quyền bằng danh tính đại diện cho người nhận.
10. Thu hồi quyền và xử lý sự cố rò rỉ dữ liệu.

## 2. Nguyên tắc bảo mật cho báo cáo

### 2.1. Bảo mật theo mục đích và quyền tối thiểu

Mỗi người dùng chỉ nhận quyền cần cho công việc. Nếu người nhận chỉ cần xem tổng doanh thu theo vùng, không cấp quyền tải underlying data hoặc truy cập toàn bộ semantic model.

Nguyên tắc cần áp dụng:

- **Need to know:** chỉ cung cấp thông tin cần thiết cho vai trò công việc.
- **Least privilege:** cấp quyền thấp nhất đủ để hoàn thành nhiệm vụ.
- **Default deny:** mặc định từ chối cho đến khi có quyền được phê duyệt.
- **Separation of duties:** tách người phát triển, người duyệt dữ liệu và người quản trị quyền khi phù hợp.
- **Time-bound access:** quyền đối tác hoặc quyền tạm thời có ngày rà soát/hết hạn.
- **Traceability:** ghi lại ai được cấp quyền, ai tải dữ liệu và ai thay đổi cấu hình nếu nền tảng hỗ trợ audit.

### 2.2. Phân loại dữ liệu trước khi chia sẻ

| Phân loại | Ví dụ trong BI | Hướng xử lý |
| --- | --- | --- |
| Công khai | Chỉ số đã được phê duyệt công bố | Có thể công khai qua kênh đã duyệt |
| Nội bộ | Tổng doanh thu theo tháng, KPI vận hành | Chỉ tài khoản và nhóm nội bộ được phép |
| Nhạy cảm | Doanh thu theo khách hàng, chiết khấu, biên lợi nhuận | Giới hạn nhóm, RLS/OLS, kiểm soát export |
| Hạn chế cao | Thông tin cá nhân, lương, hợp đồng, dữ liệu định danh | Hạn chế tối đa, phê duyệt riêng và lưu vết |

Phân loại phải theo chính sách của tổ chức và thỏa thuận với chủ sở hữu dữ liệu. Không tự suy đoán rằng dữ liệu tổng hợp luôn được phép công khai: một báo cáo theo một khách hàng hoặc một cửa hàng nhỏ vẫn có thể tiết lộ thông tin nhạy cảm.

### 2.3. Đánh giá rủi ro theo đường dữ liệu

| Đường dữ liệu | Rủi ro điển hình | Kiểm soát chính |
| --- | --- | --- |
| Dashboard có xác thực | Cấp nhầm quyền hoặc lọc hàng sai | Identity, group, RLS/OLS |
| File export | Bản sao lưu ngoài nền tảng, chứa dữ liệu ẩn | Export permission, data minimization, DLP |
| Link chia sẻ | Người có link không đúng đối tượng vẫn mở được | Specific people, domain restriction, expiry |
| Nhúng báo cáo | Token hoặc danh tính nhúng được tạo sai | Server-side authorization, scoped token |
| Nhúng công khai | Bất kỳ ai cũng có thể xem nội dung | Chỉ dùng cho dữ liệu đã duyệt công khai |
| API / automation | Credential quá rộng hoặc bị lộ | Service identity, secret management, audit |

## 3. Phân biệt xác thực, quyền báo cáo và quyền dữ liệu

### 3.1. Ba câu hỏi khác nhau

1. **Authentication:** người dùng là ai? Họ đăng nhập bằng tài khoản nào?
2. **Report authorization:** tài khoản đó có được mở workspace, project, workbook, dashboard hoặc Explore không?
3. **Data authorization:** khi mở báo cáo, họ được xem hàng, cột và chỉ số nào?

Xác thực thành công không có nghĩa người dùng được xem mọi báo cáo. Có quyền mở dashboard cũng không có nghĩa được xem toàn bộ hàng dữ liệu.

### 3.2. Ma trận quyền mẫu

| Vai trò | Mở dashboard | Xem dữ liệu chi tiết | Export tổng hợp | Export underlying | Chia sẻ tiếp |
| --- | --- | --- | --- | --- | --- |
| BI Admin | Theo nhiệm vụ quản trị | Có thể theo quyền quản trị | Theo chính sách | Theo phê duyệt | Quản lý quyền |
| Lãnh đạo | Có | Không cần mặc định | Có thể được cấp | Không mặc định | Không mặc định |
| Trưởng vùng | Có, dữ liệu vùng phụ trách | Trong phạm vi vùng | Trong phạm vi vùng | Chỉ khi cần | Không mặc định |
| Nhân viên bán hàng | Có, dữ liệu được giao | Các đơn được phép | Có thể giới hạn | Thường không | Không mặc định |
| Đối tác | Chỉ báo cáo đối tác được cấp | Dữ liệu của chính đối tác | Theo hợp đồng | Không mặc định | Không |

Đây là ma trận thiết kế mẫu. Quyền thực tế cần ánh xạ sang role, group, license và chính sách của nền tảng. Tránh cấp quyền Admin/Owner chỉ để người dùng xem báo cáo.

### 3.3. Quyền ở nhiều lớp

Một báo cáo có thể phụ thuộc đồng thời vào:

- Quyền workspace hoặc site.
- Quyền project, folder, workbook hoặc dashboard.
- Quyền semantic model, Explore hoặc data source.
- Quyền xem theo hàng và cột.
- Quyền export, download, create copy hoặc share.
- Quyền truy cập file và thư mục lưu bản export.

Kiểm tra từng lớp. Một link đúng nhưng người nhận thiếu quyền ở model vẫn không mở được; một người mở được workbook chưa chắc đã bị giới hạn ở data source nếu quyền dữ liệu được cấu hình sai.

## 4. Kiểm soát dữ liệu theo hàng và cột

### 4.1. Row-level security (RLS)

RLS giới hạn các hàng mà người dùng được xem. Ví dụ bảng doanh thu có các cột:

| order_id | region | partner_id | sales_amount |
| --- | --- | --- | ---: |
| O-101 | North | P-01 | 1.000 |
| O-102 | South | P-02 | 800 |
| O-103 | North | P-03 | 600 |

Trưởng vùng North chỉ được xem các hàng có region = North. Đối tác P-02 chỉ được xem hàng có partner_id = P-02. Quy tắc phải dựa trên danh tính đã xác thực và mapping do hệ thống quản lý.

### 4.2. Dynamic RLS và mapping danh tính

Một mô hình thường gặp là bảng ánh xạ người dùng với phạm vi được phép:

| user_principal | region | partner_id |
| --- | --- | --- |
| north.manager@company.example | North | NULL |
| partner02@partner.example | NULL | P-02 |
| south.manager@company.example | South | NULL |

Khi người dùng đăng nhập, hệ thống xác định principal đã xác thực và áp dụng phạm vi tương ứng. Không lấy email, region hoặc partner_id tùy ý từ tham số URL hay input do trình duyệt gửi rồi xem đó là bằng chứng quyền.

Nếu một người có nhiều phạm vi, mapping phải hỗ trợ nhiều dòng hoặc một quan hệ rõ ràng. Cần quyết định người dùng không có mapping sẽ bị từ chối hay chỉ thấy dữ liệu tổng hợp công khai; không để mặc định rơi vào quyền rộng.

### 4.3. Column-level security và OLS

RLS giới hạn hàng, còn object-level security (OLS) hoặc cơ chế tương đương có thể ẩn bảng/cột khỏi một số vai trò. Ví dụ:

- Nhân viên bán hàng được xem doanh thu nhưng không được xem biên lợi nhuận.
- Đối tác được xem số đơn của họ nhưng không được xem customer email.
- Lãnh đạo được xem tổng lương theo phòng ban nhưng không được xem từng hồ sơ cá nhân.

Ẩn cột trong visual hoặc đổi tên cột không phải bảo mật. Nếu dữ liệu không được phép truy cập, phải kiểm soát ở model, semantic layer hoặc nguồn dữ liệu.

### 4.4. Kiểm tra RLS không bị vô hiệu bởi quyền cao

Một số nền tảng có vai trò quản trị hoặc quyền ghi có thể bỏ qua RLS. Ví dụ trong Power BI, RLS áp dụng cho người dùng có quyền Viewer trên workspace; các vai trò có quyền chỉnh sửa như Admin, Member hoặc Contributor có thể không bị giới hạn bởi RLS theo cách người xem thông thường bị giới hạn.

Vì vậy:

- Không đưa người dùng chỉ cần xem vào vai trò workspace có quyền ghi.
- Kiểm tra bằng tài khoản test có quyền tương đương người nhận thực tế.
- Kiểm tra cả đường mở trực tiếp report, app, export và embed.
- Dùng OLS hoặc tách model nếu cần giới hạn cột nhạy cảm.

## 5. Kiểm soát chia sẻ bên ngoài tổ chức

### 5.1. Xác định loại người nhận

| Người nhận | Ví dụ | Cách cấp quyền |
| --- | --- | --- |
| Nhân viên công ty | Nhóm lãnh đạo, trưởng vùng | Group nội bộ theo vai trò |
| Khách mời B2B | Chuyên gia tư vấn, kiểm toán | Danh tính guest được quản lý và có sponsor |
| Đối tác kinh doanh | Nhà phân phối, đại lý | Tài khoản riêng, phạm vi dữ liệu theo hợp đồng |
| Khách hàng cuối | Người dùng portal | Nhúng có xác thực hoặc portal identity |
| Công chúng | Người truy cập website công khai | Chỉ dữ liệu đã được phê duyệt công bố |

### 5.2. Quy trình cấp quyền cho bên ngoài

1. Ghi nhận mục đích, người nhận, tổ chức và thời hạn cần truy cập.
2. Chủ sở hữu dữ liệu phân loại nội dung và phê duyệt phạm vi.
3. Xác minh danh tính người nhận qua cơ chế được tổ chức chấp nhận.
4. Cấp quyền cho đúng tài khoản hoặc group, tránh link mở cho mọi người.
5. Áp dụng RLS/OLS hoặc tạo báo cáo riêng chỉ chứa dữ liệu được phép.
6. Tắt export hoặc giới hạn download nếu hợp đồng không cho phép.
7. Kiểm thử bằng tài khoản ngoài có vai trò tương đương.
8. Ghi ngày cấp, người phê duyệt, ngày hết hạn và người chịu trách nhiệm.
9. Rà soát định kỳ và thu hồi khi hết mục đích.

### 5.3. Guest access và domain restriction

Với chia sẻ B2B, dùng cơ chế guest identity hoặc external collaboration được quản trị tập trung. Kiểm soát domain được phép, chính sách xác thực đa yếu tố, điều kiện truy cập và khả năng tải xuống theo quy định tổ chức.

Không cấp quyền cho một địa chỉ email chỉ vì người gửi yêu cầu. Xác nhận địa chỉ thuộc đúng người và tổ chức. Nếu đối tác thay nhân sự, thu hồi tài khoản cũ và cấp quyền cho danh tính mới sau khi được phê duyệt.

### 5.4. Liên kết công khai

Liên kết công khai có thể cho phép người không đăng nhập xem dữ liệu. Chỉ dùng khi:

- Nội dung đã được chủ sở hữu dữ liệu phê duyệt công khai.
- Không có thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu hạn chế.
- Có quy trình rà soát và gỡ bỏ nội dung.
- Người phát hành hiểu rằng link có thể được sao chép và lan truyền.

Không dùng public link để giải quyết tạm thời việc đối tác thiếu tài khoản. Hãy cấp quyền xác thực phù hợp hoặc tạo bản xuất đã được phê duyệt và giới hạn.

## 6. Kiểm soát export dữ liệu

### 6.1. Phân biệt các loại export

| Hình thức | Nội dung có thể chứa | Rủi ro |
| --- | --- | --- |
| Summary / summarized data | Các giá trị đang hiển thị hoặc tổng hợp | Có thể lộ số liệu nhạy cảm theo nhóm nhỏ |
| Underlying / full data | Các hàng chi tiết làm nên kết quả | Lộ giao dịch, khách hàng hoặc thông tin định danh |
| Excel workbook | Nhiều sheet, công thức, cache, kết nối | Có thể còn dữ liệu ẩn hoặc nguồn ngoài phạm vi |
| CSV | Dữ liệu dạng bảng phẳng | Dễ được nhập vào hệ thống khác và chia sẻ tiếp |
| PDF | Bản chụp trang hoặc dashboard | Khó thu hồi sau khi tải |
| PNG/JPEG | Ảnh visual | Thiếu ngữ cảnh hoặc để lộ số liệu trên màn hình |

Quyền xem visual không đồng nghĩa quyền export underlying data. Cần thiết lập riêng quyền export và kiểm tra giới hạn ở cả tenant, workspace, report, semantic model hoặc data source tùy nền tảng.

### 6.2. Data minimization trước khi export

Trước khi xuất:

- Chỉ giữ cột cần thiết cho mục đích đã duyệt.
- Loại email, số điện thoại, địa chỉ, mã định danh hoặc ghi chú nếu không cần.
- Tổng hợp hoặc ẩn danh hóa khi người nhận không cần bản ghi cá nhân.
- Kiểm tra bộ lọc, kỳ, đơn vị và thời điểm dữ liệu.
- Kiểm tra giới hạn số dòng và xác nhận file không bị cắt.
- Kiểm tra sheet ẩn, pivot cache, comment, named range và external connection trong Excel.
- Không coi hidden column, hidden sheet hoặc visual filter là biện pháp bảo mật.

### 6.3. Kiểm soát file sau khi xuất

File đã tải xuống nằm ngoài cơ chế RLS trực tiếp của dashboard. Cần:

1. Lưu file ở kho được tổ chức quản lý.
2. Cấp quyền cho người nhận cụ thể.
3. Dùng nhãn phân loại, mã hóa hoặc DLP nếu tổ chức hỗ trợ.
4. Quy định thời hạn lưu giữ và xóa.
5. Ghi phiên bản, kỳ, as-of time và người phát hành.
6. Không gửi file và mật khẩu bảo vệ trong cùng kênh.
7. Thu hồi link file khi không còn cần, đồng thời nhận thức rằng bản tải xuống riêng có thể vẫn tồn tại.

Mật khẩu workbook hoặc PDF chỉ là một lớp bảo vệ bổ sung, không thay thế quyền truy cập có xác thực, mã hóa và chính sách quản lý file.

## 7. Nhúng báo cáo: secure embed và public embed

### 7.1. Hai kiểu nhúng khác nhau

| Kiểu nhúng | Người xem cần đăng nhập? | Phạm vi sử dụng |
| --- | --- | --- |
| Secure / authenticated embed | Có, hoặc được xác thực qua ứng dụng/portal | Báo cáo nội bộ, đối tác, khách hàng có danh tính |
| Public embed | Không cần xác thực theo cấu hình công khai | Chỉ nội dung được phê duyệt công khai |

Nhúng vào một trang web không tự làm báo cáo an toàn. Iframe chỉ là cách hiển thị; quyền dữ liệu vẫn phải được xác định và thực thi ở nền tảng BI hoặc lớp ứng dụng đáng tin cậy.

### 7.2. Luồng nhúng an toàn tổng quát

```mermaid
sequenceDiagram
    participant U as User
    participant P as Portal
    participant A as Trusted Backend
    participant I as Identity Provider
    participant B as BI Platform
    U->>P: Sign in
    P->>I: Authenticate user
    I-->>P: Verified identity
    P->>A: Request report access
    A->>A: Check tenant, role and data scope
    A->>B: Request short-lived embed credential
    B-->>A: Scoped embed token or signed URL
    A-->>P: Embed configuration
    P-->>U: Render report
    U->>B: Query report using scoped identity
    B-->>U: Authorized data only
```

Backend phải tự xác định danh tính và phạm vi quyền từ session đã xác thực, mapping nội bộ và chính sách được phê duyệt. Không tin `tenant_id`, `region`, `role` hoặc `user_email` do trình duyệt gửi lên nếu chưa được kiểm tra.

### 7.3. Token và bí mật ứng dụng

- Tạo token hoặc signed URL ở backend đáng tin cậy.
- Dùng thời hạn ngắn và phạm vi quyền tối thiểu.
- Không nhúng client secret, signing secret, service account key hoặc mật khẩu trong JavaScript phía trình duyệt.
- Không ghi token đầy đủ vào log, analytics hoặc URL theo dõi.
- Luân chuyển secret theo chính sách và thu hồi khi nghi ngờ bị lộ.
- Không tái sử dụng token của người dùng này cho người dùng khác.

Embed token thường phải được chuyển tới trình duyệt để thư viện nhúng sử dụng; vì vậy hãy coi nó là bearer credential có thời hạn và giới hạn quyền. Bí mật dùng để tạo token phải luôn ở backend.

## 8. Kiểm soát nhúng trên Power BI

### 8.1. Phân biệt các cách nhúng

| Cách | Đặc điểm | Khi dùng |
| --- | --- | --- |
| Secure embed / embed for your organization | Người xem đăng nhập bằng danh tính tổ chức và quyền Power BI | Nội bộ hoặc guest đã được cấp quyền |
| Embed for your customers (app owns data) | Ứng dụng xác thực người dùng portal và backend cấp embed token | Portal khách hàng/đối tác |
| Publish to web | Nội dung công khai trên Internet, không yêu cầu đăng nhập | Chỉ dữ liệu công khai đã phê duyệt |

Không dùng Publish to web cho báo cáo nội bộ, dữ liệu khách hàng hoặc nội dung được bảo vệ bằng RLS. Đây là hình thức công bố công khai, không phải secure embed.

### 8.2. App owns data

Trong mô hình app owns data:

1. Người dùng đăng nhập portal.
2. Backend xác thực session và tra cứu tenant/user mapping.
3. Backend xác định report, semantic model, role và phạm vi dữ liệu được phép.
4. Backend dùng service principal hoặc danh tính ứng dụng được cấu hình để yêu cầu embed token.
5. Token được giới hạn vào tài nguyên và danh tính hiệu lực đã xác định.
6. Trình duyệt nhận cấu hình nhúng và token có thời hạn để render report.

Khi dùng RLS, backend phải gán effective identity và role đúng theo người dùng portal. Không cho client tự chọn role hoặc username để mở rộng dữ liệu. Service principal không phải lý do để bỏ qua bước kiểm tra quyền của ứng dụng.

### 8.3. App owns data và user owns data

- **User owns data:** người xem có danh tính Power BI/Entra và quyền truy cập tài nguyên; quyền của người dùng được kiểm tra ở dịch vụ.
- **App owns data:** người xem có thể không có tài khoản Power BI riêng; ứng dụng chịu trách nhiệm xác thực, ủy quyền và tạo embed token đúng phạm vi.

Với workspace role có quyền ghi, cần chú ý RLS có thể không giới hạn người dùng như Viewer. Chỉ cấp quyền quản trị/chỉnh sửa cho người thực sự cần quản lý nội dung.

### 8.4. Export và tenant controls

Kiểm tra các thiết lập cho phép export summarized data, underlying data, Excel, CSV, PDF hoặc PowerPoint ở cấp tenant và report/model. Tên thiết lập có thể thay đổi theo phiên bản và chính sách quản trị. Kiểm tra thêm sensitivity label, quyền chia sẻ ngoài tổ chức, RLS/OLS và quyền người dùng trước khi phát hành.

## 9. Kiểm soát nhúng trên Tableau

### 9.1. Xác thực và quyền

Với Tableau Cloud hoặc Tableau Server, người xem có thể truy cập qua tài khoản Tableau/SSO hoặc qua một ứng dụng nhúng được xác thực. Quyền cần được kiểm tra ở site, project, workbook, view và data source theo cấu hình triển khai.

### 9.2. Connected app và JWT

Với luồng nhúng dùng connected app:

1. Backend xác thực người dùng portal.
2. Backend xác định Tableau user hoặc external identity được ánh xạ.
3. Backend tạo JWT theo cấu hình connected app và scope tối thiểu.
4. JWT được ký bằng secret/private key ở backend.
5. Ứng dụng dùng thông tin xác thực ngắn hạn để khởi tạo phiên nhúng.
6. Tableau áp dụng quyền workbook, data source và user filter/data policy tương ứng.

Không đưa secret/private key vào mã JavaScript, repository công khai hoặc file cấu hình phía client. Giới hạn domain/host được phép nhúng và scope của connected app theo chính sách tổ chức.

### 9.3. Bảo vệ dữ liệu theo người xem

RLS có thể được triển khai bằng user filter, entitlement table hoặc data policy/virtual connection tùy kiến trúc và phiên bản. Hãy kiểm tra dữ liệu trả về dưới danh tính từng người dùng, kể cả khi truy cập qua embed.

Kiểm tra quyền Download Summary Data, Full Data, workbook hoặc PDF riêng biệt. Không giả định quyền xem view đồng nghĩa quyền tải toàn bộ dữ liệu.

## 10. Kiểm soát nhúng trên Looker

### 10.1. Quyền và bộ lọc dữ liệu

Looker sử dụng permissions, model sets, access filters, user attributes và các cấu hình bảo mật khác để xác định người dùng có thể truy cập Explore và dữ liệu nào. Với người dùng nhúng, phải xác định rõ identity, model access và phạm vi hàng trước khi tạo phiên.

### 10.2. Signed embedding

Luồng signed embed thường gồm:

1. Người dùng đăng nhập portal.
2. Backend xác minh danh tính và quyền truy cập báo cáo.
3. Backend chọn Looker user/identity, model, dashboard hoặc Look và quyền được phép.
4. Backend tạo signed embed URL theo cơ chế của Looker.
5. Trình duyệt mở nội dung nhúng trong phiên có thời hạn.

Signing secret phải ở backend. Không để trình duyệt tự tạo URL có chữ ký hoặc tự gửi user attributes/access filters để mở rộng dữ liệu.

### 10.3. Kiểm tra quyền download và schedule

Kiểm tra quyền download, quyền truy cập Explore/folder/model và user attributes. Nếu dùng scheduled delivery, rà soát danh sách người nhận, loại file, điều kiện chạy và quyền của người nhận. Một lịch gửi đúng giờ vẫn có thể gửi sai dữ liệu nếu access filter hoặc danh sách nhận sai.

## 11. Bảo vệ ứng dụng portal và đường nhúng

Ngoài quyền ở nền tảng BI, ứng dụng portal cũng cần được bảo vệ:

- Kiểm tra session và quyền ở backend trên mọi request tạo embed token.
- Áp dụng CSRF protection cho thao tác thay đổi quyền hoặc cấu hình.
- Giới hạn domain/host nhúng bằng cấu hình nền tảng và Content Security Policy phù hợp.
- Chỉ cho phép HTTPS.
- Không tự gắn token vào URL tùy tiện vì URL có thể bị ghi vào browser history, proxy log hoặc referrer.
- Với signed embed URL do nền tảng yêu cầu, tạo ở backend, đặt thời hạn ngắn và tránh ghi toàn bộ URL vào log hoặc gửi referrer sang domain không tin cậy.
- Không cho người dùng sửa report ID, tenant ID hoặc user ID để truy cập tài nguyên khác.
- Rate limit endpoint tạo token và ghi audit event.
- Theo dõi phiên nhúng, thời hạn token và lỗi authorization.

Nếu portal hỗ trợ nhiều tenant, luôn kiểm tra tenant sở hữu report và tenant của người dùng ở backend. Một report ID hợp lệ không chứng minh người dùng được phép truy cập report đó.

## 12. Kiểm thử bảo mật trước khi phát hành

### 12.1. Tạo bộ tài khoản thử nghiệm

| Tài khoản kiểm thử | Phạm vi dự kiến |
| --- | --- |
| bi.admin | Quản trị model và quyền theo nhiệm vụ |
| north.manager | Chỉ dữ liệu North |
| south.manager | Chỉ dữ liệu South |
| partner.p02 | Chỉ dữ liệu partner P-02 |
| external.unassigned | Không có mapping; phải bị từ chối hoặc chỉ xem nội dung công khai đã tách riêng |

### 12.2. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| North manager mở dashboard | Chỉ thấy North |
| North manager sửa filter sang South | Không xem được dữ liệu South |
| Partner P-02 thay URL/parameter thành P-03 | Không xem được P-03 |
| Người không có mapping mở report | Bị từ chối theo default-deny |
| Người xem thử export underlying data | Bị chặn nếu không được cấp quyền |
| Người có quyền xem nhưng không có quyền share | Không thể cấp quyền cho người khác |
| Token hết hạn | Phiên nhúng phải yêu cầu cấp token mới sau xác thực |
| Client tự gửi role quản trị | Backend bỏ qua hoặc từ chối; không cấp quyền cao |
| Link public bị thử với dữ liệu nội bộ | Không tồn tại hoặc nội dung không được công bố |
| Guest hết hạn | Không còn mở được nội dung được bảo vệ |

### 12.3. Kiểm tra dữ liệu rò qua nhiều đường

Đừng chỉ kiểm tra dashboard trên màn hình. Thử cùng danh tính qua:

- Mở report trực tiếp.
- Mở link dashboard.
- Export summary.
- Export underlying/full data.
- Download workbook hoặc extract nếu có.
- Mở nội dung qua iframe/embed.
- Gọi API hoặc endpoint được ứng dụng sử dụng.

Kết quả ở các đường truy cập phải nhất quán với chính sách. Nếu dashboard giới hạn North nhưng file export chứa cả North và South, cần dừng phát hành và điều tra quyền export hoặc logic bảo mật.

## 13. Thu hồi quyền và xử lý sự cố

Khi phát hiện chia sẻ nhầm, token bị lộ hoặc người dùng ngoài phạm vi truy cập được dữ liệu:

1. Dừng lịch gửi hoặc luồng cấp token có liên quan.
2. Thu hồi link, guest access, connected app credential hoặc quyền file theo khả năng kiểm soát.
3. Vô hiệu hóa/luân chuyển secret nếu nghi ngờ bí mật ký token bị lộ.
4. Xác định report, dataset, kỳ dữ liệu, file export và nhóm người nhận bị ảnh hưởng.
5. Kiểm tra audit log, lịch sử download và thời điểm truy cập.
6. Thông báo chủ sở hữu dữ liệu và nhóm xử lý sự cố theo quy trình nội bộ.
7. Đánh giá bản sao đã tải xuống; thu hồi link không xóa được bản sao riêng của người nhận.
8. Khôi phục quyền theo nguyên tắc tối thiểu và kiểm thử lại trước khi mở dịch vụ.
9. Ghi nguyên nhân gốc, phạm vi ảnh hưởng và biện pháp phòng ngừa.

Không xóa log hoặc sửa lịch sử để che giấu sự cố. Giữ bằng chứng theo chính sách lưu trữ và điều tra của tổ chức.

## 14. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Đối tác thấy dữ liệu của đối tác khác | RLS/access filter mapping sai hoặc client tự truyền tenant | Kiểm tra backend mapping và truy vấn dưới từng identity |
| Người xem thấy toàn bộ dữ liệu dù RLS đã tạo | Được cấp workspace role có quyền ghi hoặc quyền bypass | Kiểm tra role thực tế và test bằng Viewer |
| Dashboard đúng nhưng Excel có thêm dữ liệu | Export underlying/full data không bị giới hạn | Kiểm tra export permission, model security và file thực tế |
| Public link mở được khi không đăng nhập | Nội dung đã được publish công khai | Gỡ public publication và đánh giá phạm vi truy cập |
| Embed token dùng được quá lâu | Thời hạn hoặc cách lưu token không phù hợp | Kiểm tra TTL, cache, log và quy trình cấp lại |
| Người dùng sửa URL để đổi tenant | Backend tin tham số client gửi lên | Lấy tenant từ session đã xác thực và kiểm tra quyền ở server |
| Tableau embed báo lỗi xác thực | JWT, connected app, scope, host hoặc user mapping sai | Kiểm tra cấu hình connected app và audit log |
| Looker signed embed mở sai model | Model access hoặc user attributes/access filters sai | Kiểm tra danh tính, model set và bộ lọc theo người dùng |
| Người nhận vẫn giữ dữ liệu sau khi thu hồi link | File đã được tải về trước đó | Xác định bản sao và xử lý theo quy trình sự cố |
| Guest vẫn truy cập sau khi đổi vai trò | Quyền cũ hoặc group membership chưa được thu hồi | Rà soát danh tính, group và quyền kế thừa |

## 15. Quy trình phê duyệt chia sẻ, export và embed

1. Ghi mục đích, đối tượng nhận, tổ chức và thời hạn sử dụng.
2. Phân loại dữ liệu và xác định chủ sở hữu phê duyệt.
3. Chọn dashboard, file export hay secure embed phù hợp.
4. Xác định chính xác report, model, bảng, cột và hàng được phép.
5. Thiết kế authentication, group, RLS/OLS và quyền export.
6. Xác định giới hạn domain, guest, link và thời hạn token nếu có.
7. Kiểm thử bằng tài khoản đại diện người nhận trên tất cả đường truy cập.
8. Đối chiếu KPI và kiểm tra file thực tế trước khi phát hành.
9. Lưu phê duyệt, danh sách nhận, thời điểm, phiên bản và cấu hình quyền.
10. Theo dõi audit log, rà soát định kỳ và thu hồi khi hết mục đích.

## 16. Bài thực hành: chia sẻ dashboard doanh thu cho đối tác

**Tình huống:** doanh nghiệp có dashboard doanh thu theo đơn hàng, vùng và đối tác. Có hai đối tác P-01 và P-02. Nhân viên nội bộ được xem theo vùng; mỗi đối tác chỉ được xem đơn thuộc partner_id của họ. Dashboard cần nhúng vào portal đối tác. Nhóm tài chính được export báo cáo tổng hợp, còn đối tác không được tải underlying data. Bảng nguồn có order_id, partner_id, region, sales_amount, customer_email và internal_note.

Số liệu kiểm soát mẫu:

| order_id | partner_id | region | sales_amount |
| --- | --- | --- | ---: |
| O-101 | P-01 | North | 1.000 |
| O-102 | P-02 | South | 800 |
| O-103 | P-01 | North | 600 |
| O-104 | P-02 | South | 400 |

**Yêu cầu:**

1. Phân loại trường nào được hiển thị cho đối tác và trường nào phải loại khỏi báo cáo.
2. Thiết kế mapping danh tính đối tác với partner_id.
3. Mô tả RLS cho P-01 và P-02.
4. Xác định quyền của nhóm tài chính và quyền của đối tác.
5. Chọn cách nhúng có xác thực phù hợp và giải thích vì sao không dùng public embed.
6. Mô tả trách nhiệm backend khi tạo embed token hoặc signed URL.
7. Liệt kê kiểm thử khi P-01 thử thay partner_id thành P-02.
8. Xác định export nào được phép cho từng nhóm.
9. Nêu cách thu hồi quyền khi nhân viên đối tác nghỉ việc.
10. Xác định log cần lưu khi có truy cập hoặc export bất thường.

### 16.1. Phần tự đối chiếu

- P-01 chỉ thấy O-101 và O-103; tổng doanh thu là **1.600**.
- P-02 chỉ thấy O-102 và O-104; tổng doanh thu là **1.200**.
- Tổng hai đối tác là **2.800**.
- customer_email và internal_note không cần xuất cho đối tác.
- Backend lấy danh tính từ session đã xác thực và mapping do máy chủ quản lý; không tin partner_id do client tự gửi.
- Đối tác được mở secure embed theo phạm vi riêng; không được export underlying data.
- Nhóm tài chính có thể nhận export tổng hợp theo quyền được phê duyệt.
- Nếu P-01 thay tham số thành P-02, dữ liệu vẫn phải giới hạn ở P-01 hoặc request bị từ chối.
- Khi nhân viên đối tác nghỉ việc, thu hồi guest/user mapping, group và phiên/token liên quan; rà soát file đã tải nếu có.

**Ghi nhớ:** Bảo mật BI không dừng ở quyền mở dashboard. Phải kiểm soát danh tính, quyền báo cáo, hàng/cột dữ liệu, export và cách nhúng. Dùng secure embed cho người dùng có danh tính, tạo token ở backend, áp dụng RLS/OLS theo mapping đáng tin cậy và kiểm thử mọi đường dữ liệu trước khi chia sẻ ra ngoài.
