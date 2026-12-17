# Kiểm tra tác động của quyền workspace tới kết quả thử RLS

## 1. Vì sao kết quả Test as role có thể khác người dùng thực tế?

Trong Power BI Desktop, người phát triển có thể dùng View as để mô phỏng một vai trò RLS. Sau khi publish lên Power BI Service, người quản trị semantic model có thể dùng Test as role để xem dữ liệu theo vai trò đó. Tuy nhiên, kết quả thử vai trò chưa đủ để kết luận người dùng thật sẽ chỉ nhìn thấy đúng tập dữ liệu.

Lý do quan trọng nằm ở **workspace role**. RLS được áp dụng cho người dùng có quyền Viewer trong workspace. Người dùng có quyền Admin, Member hoặc Contributor có quyền chỉnh sửa semantic model, vì vậy RLS không giới hạn dữ liệu của họ. Điều này vẫn đúng ngay cả khi người dùng cấp cao được thêm vào một RLS role.

Ví dụ: role North chỉ cho phép xem doanh thu miền Bắc. Khi người kiểm thử chọn role North trong Test as role, báo cáo chỉ hiện miền Bắc. Nhưng nếu tài khoản quản lý miền Bắc thực tế đang là Contributor của workspace, tài khoản đó có thể nhìn thấy doanh thu toàn quốc. Kết quả thử role là đúng; cấu hình quyền workspace của tài khoản mới là nguyên nhân tạo ra khác biệt.

Bài này hướng dẫn kiểm tra đồng thời RLS role, workspace role và quyền semantic model. Trọng tâm là xây dựng một ma trận thử nghiệm, so sánh kết quả giả lập với phiên đăng nhập thực tế, tìm nguyên nhân khi kết quả không khớp và thiết lập quy trình kiểm tra trước khi phát hành.

Đây là bài thuộc chương **Power BI Service và phân quyền** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt workspace role với RLS role.
2. Giải thích vì sao Admin, Member và Contributor không bị giới hạn bởi RLS trong workspace.
3. Nhận biết Viewer vẫn chịu RLS ngay cả khi có Build permission trên semantic model.
4. Hiểu vì sao người dùng thuộc nhiều nhóm Entra có thể nhận workspace role cao nhất.
5. Dùng Test as role để kiểm tra logic lọc và nhận biết giới hạn của chức năng này.
6. Kiểm tra tài khoản Viewer thật trong Power BI Service.
7. Phân tích trường hợp một người thuộc nhiều RLS role.
8. Xây dựng ma trận thử nghiệm và checklist xác nhận quyền trước khi phát hành.

## 2. Hai lớp quyền có mục đích khác nhau

Khi một người mở report trong Power BI Service, cần phân biệt ít nhất hai câu hỏi:

- Người đó có được mở report và truy vấn semantic model hay không?
- Nếu được truy vấn, người đó được xem những dòng dữ liệu nào?

**Workspace role** quản lý khả năng cộng tác và thao tác trong workspace. **RLS role** giới hạn các dòng dữ liệu được trả về từ semantic model. Hai lớp quyền liên quan nhưng không thay thế nhau.

| Lớp quyền | Quản lý điều gì? | Ví dụ |
|---|---|---|
| Workspace role | Quyền thao tác trong workspace | Admin, Member, Contributor, Viewer |
| Semantic model permission | Quyền trên semantic model | Read, Build, Reshare, Write theo cấu hình được cấp |
| RLS role | Tập dòng dữ liệu người dùng được phép xem | North, South hoặc Dynamic Region |
| App audience / report access | Nội dung nào người dùng có thể mở | Nhóm quản lý thấy report quản trị, nhóm bán hàng thấy report vận hành |

Một người có thể có quyền mở report nhưng vẫn bị RLS giới hạn dữ liệu. Ngược lại, một người có quyền cộng tác cao trong workspace có thể xem dữ liệu mà RLS được thiết kế cho người tiêu dùng thông thường không cho phép.

### 2.1. Workspace role trong Power BI

Power BI có bốn workspace role chính:

| Workspace role | Mục đích sử dụng | RLS trong workspace |
|---|---|---|
| Admin | Quản trị workspace, thành viên và nội dung | Không áp dụng |
| Member | Cộng tác và quản lý nội dung ở mức cao | Không áp dụng |
| Contributor | Tạo, sửa và xóa nội dung được phép | Không áp dụng |
| Viewer | Đọc và tương tác với nội dung | Có áp dụng |

Đối với người tiêu dùng chỉ cần xem report, Viewer thường là vai trò workspace phù hợp. Admin, Member và Contributor dành cho người thực sự cần cộng tác xây dựng hoặc quản trị nội dung.

Không cấp Contributor chỉ để người dùng có thể xem report hoặc xuất dữ liệu. Hãy xem xét quyền đọc và Build trên semantic model theo nhu cầu thực tế.

### 2.2. Build permission không đồng nghĩa với quyền bỏ qua RLS

Một Viewer có thể được cấp Build permission trên semantic model để tạo report mới, dùng Analyze in Excel hoặc truy vấn dữ liệu nền trong phạm vi được phép. RLS vẫn được áp dụng cho Viewer đó.

Ví dụ:

- Viewer + Read: xem report và dữ liệu trong phạm vi RLS.
- Viewer + Build: có thêm khả năng xây dựng nội dung từ semantic model, nhưng dữ liệu vẫn bị RLS giới hạn.
- Contributor: có quyền chỉnh sửa semantic model trong workspace; RLS không giới hạn dữ liệu của tài khoản này.

Build permission mở rộng cách sử dụng semantic model. Nó không thay thế workspace role và không làm cho Viewer trở thành Contributor.

## 3. Hiểu cách RLS tác động tới từng workspace role

Giả sử semantic model có một RLS role tên North với điều kiện chỉ giữ các dòng thuộc miền Bắc.

| Tài khoản | Workspace role | Thành viên RLS North | Kết quả dữ liệu |
|---|---|---|---|
| user-a | Viewer | Có | Chỉ miền Bắc |
| user-b | Viewer | Không | Thường không thấy dòng dữ liệu khi semantic model bật RLS mà chưa được gán role |
| user-c | Contributor | Có | Không bị RLS giới hạn; có thể xem toàn bộ dữ liệu |
| user-d | Member | Có | Không bị RLS giới hạn; có thể xem toàn bộ dữ liệu |
| user-e | Admin | Có | Không bị RLS giới hạn; có thể xem toàn bộ dữ liệu |

Điểm cần nhớ: thêm người dùng vào RLS role không hạ quyền workspace của họ. Nếu một tài khoản cần chịu RLS, workspace access của tài khoản đó phải ở mức Viewer.

### 3.1. Thành viên thuộc nhiều nhóm workspace

Workspace role có thể được cấp trực tiếp cho một người hoặc thông qua nhóm Microsoft Entra. Nếu một người thuộc nhiều nhóm được gán các workspace role khác nhau, người đó nhận mức quyền cao nhất trong các vai trò được cấp.

Ví dụ:

- Nhóm Sales-Viewers được gán Viewer.
- Nhóm BI-Contributors được gán Contributor.
- Một người dùng thuộc cả hai nhóm.

Người đó có hiệu lực Contributor, không phải Viewer. Vì thế, RLS không giới hạn dữ liệu của người đó trong workspace, dù người dùng vẫn có thể được liệt kê trong một RLS role.

Khi điều tra trường hợp RLS không có tác dụng, hãy kiểm tra cả quyền trực tiếp và quyền kế thừa từ mọi nhóm. Chỉ nhìn dòng Viewer trong một nhóm chưa đủ để kết luận quyền hiệu lực là Viewer.

## 4. Dữ liệu mẫu để thử RLS

Giả sử semantic model bán hàng có dimension vùng, bảng giao dịch và bảng ánh xạ người dùng:

**DimRegion**

| RegionKey | RegionName |
|---:|---|
| 1 | North |
| 2 | South |
| 3 | Central |

**FactSales**

| SalesLineID | RegionKey | NetSalesVnd |
|---|---:|---:|
| S-001 | 1 | 100.000 |
| S-002 | 1 | 50.000 |
| S-003 | 2 | 80.000 |
| S-004 | 2 | 70.000 |
| S-005 | 3 | 60.000 |
| S-006 | 3 | 40.000 |

**UserRegion**

| UserUPN | RegionKey |
|---|---:|
| manager.north@example.com | 1 |
| manager.south@example.com | 2 |
| finance@example.com | 1 |
| finance@example.com | 2 |
| finance@example.com | 3 |

Tổng doanh thu toàn model là 400.000 VND:

| Vùng | Doanh thu |
|---|---:|
| North | 150.000 |
| South | 150.000 |
| Central | 100.000 |
| **Tổng** | **400.000** |

Giả sử FactSales có quan hệ nhiều-một tới DimRegion qua RegionKey, với filter truyền từ DimRegion xuống FactSales. Bảng UserRegion trong ví dụ là bảng ánh xạ độc lập dùng để xác định vùng theo UPN.

Measure:

```dax
Net Sales =
SUM ( FactSales[NetSalesVnd] )
```

### 4.1. RLS tĩnh

Để tạo role North, vào Modeling > Manage roles trong Power BI Desktop, chọn bảng DimRegion và đặt filter:

```dax
DimRegion[RegionName] = "North"
```

Role này luôn giới hạn dữ liệu về North, bất kể ai được gán vào role. Tương tự, có thể tạo role South với điều kiện RegionName = "South".

### 4.2. Dynamic RLS theo UPN

Với dynamic RLS, một role có thể lọc dữ liệu theo người đăng nhập. Trên bảng DimRegion, có thể dùng biểu thức kiểm tra RegionKey hiện tại có nằm trong danh sách vùng của người dùng hay không:

```dax
CONTAINS (
    FILTER (
        UserRegion,
        UserRegion[UserUPN] = USERPRINCIPALNAME ()
    ),
    UserRegion[RegionKey],
    DimRegion[RegionKey]
)
```

Trong ví dụ:

- manager.north@example.com được ánh xạ tới North.
- manager.south@example.com được ánh xạ tới South.
- finance@example.com được ánh xạ tới cả ba vùng.

Khi đăng nhập bằng UPN tương ứng, filter trên DimRegion chỉ giữ các RegionKey được ánh xạ. Relationship từ DimRegion truyền filter xuống FactSales.

Power BI Service trả USERPRINCIPALNAME() dưới dạng UPN của người dùng. UPN không phải lúc nào cũng giống thuộc tính mail hoặc email alias trong Microsoft Entra. Bảng ánh xạ phải lưu đúng định danh mà Power BI trả về khi người dùng đăng nhập.

## 5. Phân biệt View as role trong Desktop và Test as role trong Service

Hai chức năng này hỗ trợ kiểm tra logic RLS, nhưng không thay thế việc xác minh quyền workspace thực tế.

### 5.1. View as trong Power BI Desktop

Trong Power BI Desktop:

1. Mở file PBIX.
2. Chọn Modeling > View as.
3. Chọn một hoặc nhiều RLS role cần mô phỏng.
4. Nếu dùng dynamic RLS, có thể kiểm tra biểu thức và danh tính giả lập theo tùy chọn hỗ trợ trong Desktop.
5. Quan sát KPI, bảng và visual để xác nhận chỉ các dòng phù hợp xuất hiện.

View as hữu ích trong giai đoạn phát triển. Nó giúp xác minh filter expression và relationship trước khi publish.

### 5.2. Test as role trong Power BI Service

Sau khi publish semantic model:

1. Mở workspace chứa semantic model.
2. Mở menu More options (...) của semantic model.
3. Chọn Security.
4. Chọn More options (...) bên cạnh RLS role cần kiểm tra.
5. Chọn Test as role.
6. Quan sát report được mở và trạng thái Now viewing as.
7. Kiểm tra số liệu, bảng và visual theo role đang thử.
8. Dùng Back to Row-Level Security để trở về trang quản lý role.

Test as role giúp xác nhận role đã publish và filter expression hoạt động trong Service. Có thể thử một role, nhiều role kết hợp hoặc một danh tính cụ thể trong giao diện Now viewing as, tùy tình huống.

Tuy nhiên, chức năng này không tái tạo đầy đủ mọi ngữ cảnh xác thực của người dùng thực. Với dynamic RLS dựa trên USERPRINCIPALNAME(), Test as role có thể đánh giá bằng UPN của người đang chạy phép thử thay vì danh tính thật của người được mô phỏng. Vì vậy, không dùng riêng Test as role để kết luận dynamic RLS hoạt động đúng cho một tài khoản khác hoặc khách B2B.

### 5.3. Những giới hạn cần biết

- Dashboard trong Power BI Service không được hỗ trợ trực tiếp bởi Test as role; chức năng chuyển tới report liên quan nếu có.
- Test as role không hoạt động với semantic model DirectQuery bật Single Sign-On (SSO).
- Chức năng chỉ kiểm tra các report nằm cùng workspace với semantic model theo giới hạn hiện tại.
- Một số trải nghiệm như Q&A, Quick Insights và Copilot không được xác minh đầy đủ bằng Test as role.
- Với dynamic RLS cho người dùng B2B hoặc embedded, cần kiểm tra bằng tài khoản hoặc effective identity thực tế.

Khi gặp các trường hợp này, đăng nhập bằng tài khoản Viewer thật hoặc kiểm tra theo đúng luồng xác thực của ứng dụng.

## 6. Tình huống trọng tâm: Test as role đúng nhưng Contributor thấy toàn bộ dữ liệu

Giả sử người phát triển tạo role North và kiểm tra:

| Bước | Kết quả |
|---|---|
| View as North trong Desktop | Chỉ thấy North = 150.000 |
| Publish và Test as role North trong Service | Chỉ thấy North = 150.000 |
| Đăng nhập bằng tài khoản manager.north@example.com | Thấy 400.000 |

RLS expression có thể vẫn đúng. Hãy kiểm tra workspace role của manager.north@example.com:

- Nếu tài khoản là Viewer, kết quả mong đợi là 150.000.
- Nếu tài khoản là Contributor, Member hoặc Admin, RLS không được áp dụng và tài khoản có thể thấy 400.000.

Đây là một ví dụ điển hình cho thấy kiểm thử RLS phải bao gồm quyền workspace thực tế của người dùng. Không sửa DAX role chỉ để ép Contributor nhìn thấy một tập con; trước tiên phải xác định người đó có thực sự cần quyền cộng tác hay chỉ cần quyền đọc.

### 6.1. Cách xử lý

Nếu manager chỉ cần xem report:

1. Xác nhận người đó không cần tạo hoặc chỉnh sửa nội dung workspace.
2. Hạ workspace role về Viewer hoặc loại bỏ quyền Contributor/Member/Admin không cần thiết.
3. Kiểm tra mọi nhóm Entra mà người đó tham gia để phát hiện quyền cao hơn được kế thừa.
4. Giữ RLS role tương ứng với vùng.
5. Đăng xuất/đăng nhập lại hoặc tạo phiên mới sau khi thay đổi quyền.
6. Mở report bằng tài khoản manager thật và đối soát tổng doanh thu.

Nếu manager cần quyền cộng tác trong workspace, hãy hiểu rằng người đó không thể được bảo vệ bằng RLS của workspace đó. Cần tách người phát triển nội dung khỏi nhóm người tiêu dùng, hoặc phân phối report qua Power BI app và cấp quyền đọc phù hợp cho người tiêu dùng. Nếu một người cần vừa cộng tác vừa tiêu thụ dữ liệu bị giới hạn, hãy thiết kế workspace và luồng phân phối riêng để tránh cấp nhầm quyền cao trong workspace chứa semantic model.

## 7. Kiểm tra tác động của Build permission

Build permission thường bị nhầm là quyền cho phép truy cập toàn bộ dữ liệu. Thực tế, Build cho phép người dùng tạo nội dung dựa trên semantic model, dùng Analyze in Excel hoặc truy vấn dữ liệu theo các khả năng được cấp. Nếu người dùng vẫn là Viewer, RLS tiếp tục giới hạn các dòng mà truy vấn có thể trả về.

Ma trận:

| Workspace role | Semantic model permission | RLS có áp dụng? | Kết quả mong đợi cho Viewer North |
|---|---|---|---|
| Viewer | Read | Có | 150.000 |
| Viewer | Read + Build | Có | 150.000 |
| Contributor | Quyền kế thừa từ workspace | Không | 400.000 |
| Member | Quyền kế thừa từ workspace | Không | 400.000 |
| Admin | Quyền kế thừa từ workspace | Không | 400.000 |

Build có thể làm tăng lượng dữ liệu mà người dùng có thể truy vấn trong phạm vi RLS. Vì thế, vẫn cần xem xét liệu người dùng có thật sự cần Build hay chỉ cần Read.

Nếu cần giới hạn một số cột hoặc metadata thay vì giới hạn dòng, RLS không phải công cụ phù hợp. Hãy xem xét Object-Level Security (OLS) và thiết kế quyền semantic model tương ứng.

## 8. Người dùng thuộc nhiều RLS role

Workspace role và RLS role có quy tắc kết hợp khác nhau:

- Workspace role hiệu lực lấy mức quyền cao nhất trong các quyền workspace được cấp trực tiếp hoặc qua nhóm.
- Nếu một Viewer thuộc nhiều RLS role, các filter role được kết hợp theo hướng cộng thêm dữ liệu (additive), không phải giao nhau để giảm dữ liệu.

Ví dụ:

| RLS role | Filter |
|---|---|
| North | RegionName = North |
| South | RegionName = South |

Nếu một Viewer được gán cả hai role North và South, người đó có thể xem cả North lẫn South:

| Role được gán | Vùng nhìn thấy | Doanh thu |
|---|---|---:|
| North | North | 150.000 |
| South | South | 150.000 |
| North + South | North và South | 300.000 |

Đây là hành vi cần kiểm tra kỹ khi thiết kế các role tĩnh. Nếu nghiệp vụ cần một quy tắc kết hợp phức tạp, hãy thiết kế một role dynamic dựa trên bảng ánh xạ hoặc kiểm soát thành viên role để tránh vô tình cộng quyền.

Với dynamic RLS, một UPN có thể ánh xạ nhiều vùng. Ví dụ finance@example.com có ba dòng trong UserRegion nên nhìn thấy cả ba vùng, tổng 400.000. Đây là kết quả chủ đích theo bảng mapping, không phải lỗi cộng role.

## 9. Phân phối qua App và quyền trên từng item

Workspace thường phục vụ nhóm tạo và quản trị nội dung. Người tiêu dùng báo cáo thường được phân phối qua Power BI app hoặc quyền đọc trực tiếp trên report và semantic model.

Power BI app giúp:

- Chọn những report/dashboard nào được đưa tới người dùng.
- Tổ chức nội dung theo audience.
- Cấp quyền đọc cho người tiêu dùng mà không phải đưa họ vào workspace cộng tác.
- Giữ RLS hoạt động khi người dùng chỉ có quyền đọc trên semantic model.

App audience kiểm soát **người dùng được thấy nội dung nào**. RLS kiểm soát **người dùng được thấy những dòng dữ liệu nào** trong semantic model. Hai chức năng bổ sung cho nhau.

Quyền app không hạ workspace role mà người dùng đã có. Nếu một người vừa thuộc app audience vừa là Contributor/Member/Admin của workspace chứa semantic model, quyền workspace cao vẫn có hiệu lực và RLS không giới hạn dữ liệu của người đó.

Ví dụ:

- Audience Sales Managers được xem report quản lý vùng.
- Audience Sales Executives được xem report tổng hợp toàn doanh nghiệp.
- RLS tiếp tục giới hạn mỗi quản lý vùng vào dữ liệu vùng được phép.

Không coi audience là thay thế RLS. Nếu report chỉ bị ẩn khỏi một audience nhưng semantic model vẫn được cấp quyền rộng theo cách khác, người dùng có thể tiếp cận nội dung qua đường truy cập khác.

Quyền Read trực tiếp trên report cũng cần quyền đọc semantic model nền. Khi người dùng chỉ có quyền đọc và không có workspace role cấp cao, RLS có thể áp dụng. Kiểm tra cả quyền trên report lẫn semantic model thay vì chỉ nhìn Manage access của workspace.

## 10. Quy trình kiểm thử RLS và workspace role

Thực hiện theo thứ tự sau để không bỏ sót nguyên nhân:

### Bước 1: Xác nhận logic trong model

- Kiểm tra RLS role và DAX filter expression.
- Kiểm tra quan hệ từ bảng dimension được lọc tới fact.
- Xác minh chiều truyền filter.
- Xác nhận bảng mapping UPN có dữ liệu chính xác.
- Dùng View as trong Desktop để thử từng role.

### Bước 2: Publish và kiểm tra cấu hình Service

- Publish đúng PBIX/semantic model đã kiểm thử.
- Mở Security của semantic model.
- Xác minh thành viên được gán vào từng RLS role.
- Xác minh nhóm Entra được dùng đúng loại và đúng thành viên.
- Dùng Test as role cho các role quan trọng.
- Kiểm tra tổng, bảng và visual trong report cùng workspace.

### Bước 3: Kiểm tra quyền workspace hiệu lực

- Mở Manage access của workspace.
- Kiểm tra workspace role được gán trực tiếp.
- Kiểm tra các nhóm mà người dùng thuộc về.
- Xác định quyền cao nhất mà người dùng nhận được.
- Đảm bảo người tiêu dùng cần RLS không có Admin, Member hoặc Contributor.

### Bước 4: Kiểm tra quyền semantic model và phân phối

- Xác minh người dùng có Read trên semantic model.
- Xem Build có thực sự cần thiết không.
- Kiểm tra quyền Reshare nếu được cấp.
- Kiểm tra app audience, report sharing và quyền trực tiếp.
- Xác minh không còn một đường truy cập khác cấp quyền rộng hơn dự kiến.

### Bước 5: Đăng nhập bằng tài khoản thực

- Dùng tài khoản Viewer thật cho mỗi nhóm người dùng.
- Mở report từ đúng đường phân phối mà người dùng sẽ sử dụng.
- Kiểm tra UPN trả về nếu dùng dynamic RLS.
- Kiểm tra tổng số liệu theo vùng và đối chiếu với dữ liệu nguồn.
- Thử một tài khoản có quyền Build nếu nhóm đó được cấp Build.
- Thử tài khoản thuộc nhiều nhóm workspace hoặc nhiều RLS role.

### Bước 6: Lưu bằng chứng và xác nhận

Ghi lại người thử, thời điểm, workspace role hiệu lực, RLS role, quyền semantic model, report/đường truy cập, kết quả kỳ vọng và kết quả thực tế. Nếu có sai lệch, không phát hành cho đến khi xác định được nguyên nhân và thử lại.

## 11. Ma trận thử nghiệm mẫu

Với dữ liệu mẫu ở phần 4, có thể dùng ma trận sau:

| Ca thử | Workspace role | RLS role / UPN | Build | Kết quả kỳ vọng |
|---|---|---|---|---:|
| T01 | Viewer | North | Không | 150.000 |
| T02 | Viewer | North | Có | 150.000 |
| T03 | Viewer | South | Không | 150.000 |
| T04 | Viewer | Dynamic, manager.north@example.com | Không | 150.000 |
| T05 | Viewer | Dynamic, manager.south@example.com | Không | 150.000 |
| T06 | Viewer | Dynamic, finance@example.com | Không | 400.000 |
| T07 | Contributor | North | Không | 400.000 |
| T08 | Member | North | Không | 400.000 |
| T09 | Admin | North | Không | 400.000 |
| T10 | Viewer | North + South | Không | 300.000 |

Ma trận này giúp phát hiện hai loại sai lệch:

- **Sai lệch do RLS:** Viewer nhìn thấy nhiều hoặc ít dòng hơn quy tắc.
- **Sai lệch do workspace permission:** người dùng cần RLS thực tế lại có quyền Contributor/Member/Admin.

Đừng chỉ thử một tài khoản Admin. Admin có thể nhìn thấy toàn bộ dữ liệu và không thể đại diện cho trải nghiệm của Viewer.

## 12. Các tình huống đặc biệt cần kiểm tra

### 12.1. Dynamic RLS và UPN

Trong Power BI Desktop, USERNAME() có thể trả về định dạng DOMAIN\username; trong Service, USERNAME() và USERPRINCIPALNAME() thường trả về UPN. Bảng mapping cần lưu đúng giá trị thực tế được trả về.

Có thể tạo measure tạm để hiển thị danh tính đang đăng nhập:

```dax
Current User UPN =
USERPRINCIPALNAME ()
```

Dùng card trong report kiểm thử và đăng nhập bằng tài khoản Viewer thật để xác nhận. Không dựa vào email hiển thị trong danh bạ nếu UPN đăng nhập có thể khác.

### 12.2. Khách B2B

Với người dùng khách Microsoft Entra B2B, UPN mà Power BI trả về có thể là email-like identifier hoặc dạng tenant-resolved có phần #EXT#. Định dạng tùy cấu hình tenant và cách mời khách.

Vì vậy:

- Kiểm tra bằng tài khoản khách thực tế.
- Hiển thị USERPRINCIPALNAME() trong report thử.
- So sánh chính xác với bảng mapping.
- Không kết luận dynamic RLS hoạt động chỉ từ Test as role.

Trong một số cấu hình, nhóm Entra có thành viên B2B guest có thể không được phân giải membership như mong đợi cho RLS. Nếu có vấn đề, thử gán trực tiếp guest vào role hoặc dùng dynamic mapping theo định danh đã xác minh.

### 12.3. DirectQuery và SSO

Test as role không hỗ trợ đầy đủ DirectQuery semantic model có Single Sign-On. Khi đó, cần đăng nhập bằng tài khoản Viewer thực tế để xác minh đường xác thực và bộ lọc tại nguồn.

Nếu nguồn dữ liệu cũng có cơ chế bảo mật riêng, cần xác định mô hình đang dùng Import hay DirectQuery. Với Import, quyền database của người xem không tự động trở thành RLS trong semantic model; với DirectQuery có SSO, nguồn có thể áp dụng quyền theo thông tin đăng nhập được truyền xuống.

### 12.4. Không dùng RLS để che cột hoặc measure

RLS giới hạn dòng dữ liệu. Nếu người dùng được phép xem một dòng, họ có thể truy cập các cột của dòng đó theo quyền model. Nếu cần hạn chế cột hoặc metadata, xem xét OLS. Nếu cần hạn chế ai được sửa report hoặc semantic model, dùng workspace role và permission phù hợp.

## 13. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Test as role chỉ thấy North nhưng Contributor thấy toàn quốc | Contributor không bị RLS giới hạn | Kiểm tra workspace role hiệu lực |
| Viewer thấy nhiều vùng hơn dự kiến | Được gán nhiều RLS role, filter additive | Kiểm tra toàn bộ thành viên role |
| Viewer có Build và thấy nhiều dữ liệu | Có thể nhầm Build với quyền bỏ RLS hoặc người đó có workspace role cao hơn | Kiểm tra workspace role và thử tài khoản Viewer thật |
| Người dùng không thấy dữ liệu nào | UPN không khớp mapping, chưa gán role hoặc relationship không truyền filter | Kiểm tra UPN, role membership, model relationship |
| Test as role đúng nhưng dynamic RLS sai với user khác | Test không mô phỏng đầy đủ identity thật | Đăng nhập bằng tài khoản đó |
| Tài khoản được thêm vào Viewer nhưng vẫn thấy toàn bộ | Thuộc nhóm khác có Contributor/Member/Admin | Kiểm tra tất cả nhóm Entra |
| App audience không thấy report | Chưa được cấp audience hoặc report không nằm trong app | Kiểm tra app content và audience access |
| Có quyền report nhưng mở report lỗi | Thiếu Read trên semantic model hoặc quyền nền | Kiểm tra quyền report và semantic model |
| Dashboard không thử được bằng Test as role | Chức năng không hỗ trợ dashboard | Mở report tương ứng hoặc thử bằng Viewer thật |
| DirectQuery SSO không thử được | Giới hạn của Test as role | Đăng nhập thật và kiểm tra SSO tại nguồn |
| Thay đổi quyền chưa có hiệu lực | Phiên đăng nhập cũ còn được sử dụng | Đăng xuất/đăng nhập lại và thử phiên mới |

## 14. Bài thực hành độc lập: điều tra một tài khoản nhìn thấy toàn bộ doanh thu

**Tình huống giả định riêng:** nhóm BI phát hành report bán hàng qua Power BI Service. Semantic model có ba vùng North, South và Central. RLS dynamic lọc DimRegion bằng USERPRINCIPALNAME() và bảng UserRegion. Người quản lý miền Bắc chỉ được xem North. Tổng doanh thu toàn bộ model là 400.000 VND; doanh thu North là 150.000 VND.

Tài khoản manager.north@example.com được thêm vào role DynamicRegion. Trong Desktop, View as cho kết quả 150.000. Trong Service, Test as role cũng hiển thị 150.000. Nhưng khi quản lý đăng nhập bằng tài khoản thật, report hiển thị 400.000.

### 14.1. Dữ liệu quyền được cung cấp

| Nguồn quyền | Giá trị |
|---|---|
| RLS role | DynamicRegion |
| User mapping | manager.north@example.com → RegionKey 1 |
| Workspace group A | Sales-Viewers → Viewer |
| Workspace group B | BI-Contributors → Contributor |
| Thành viên nhóm | manager.north@example.com thuộc cả A và B |
| Semantic model | Có Read và Build qua quyền workspace |

### 14.2. Yêu cầu

1. Giải thích vì sao View as và Test as role cùng trả 150.000.
2. Xác định workspace role hiệu lực của tài khoản.
3. Giải thích vì sao RLS không giới hạn dữ liệu khi tài khoản có role hiệu lực đó.
4. Nêu thay đổi cần thiết nếu người quản lý chỉ cần tiêu thụ report.
5. Phân biệt tác dụng của Build permission với Contributor role.
6. Đề xuất các bước kiểm thử sau khi thay đổi workspace access.
7. Nếu người dùng được gán cả role North và South, tính doanh thu có thể nhìn thấy.
8. Nêu cách xác minh UPN nếu dynamic RLS vẫn không trả dữ liệu đúng.

### 14.3. Gợi ý tự đối chiếu

- Tài khoản thuộc cả nhóm Viewer và Contributor nên quyền workspace hiệu lực là Contributor.
- Contributor có quyền chỉnh sửa semantic model; RLS không áp dụng cho tài khoản trong workspace đó.
- Vì vậy, tài khoản thực tế có thể nhìn thấy toàn bộ 400.000 VND.
- Nếu chỉ cần tiêu thụ report, hạ quyền workspace về Viewer và kiểm tra không còn nhóm nào cấp quyền cao hơn.
- Build permission có thể giữ lại nếu có lý do nghiệp vụ và vẫn cần RLS; Contributor role là quyền cộng tác workspace và làm RLS không áp dụng.
- Sau khi thay đổi quyền, đăng nhập lại bằng tài khoản thật và xác minh doanh thu chỉ còn 150.000 VND.
- Nếu có cả North và South RLS role, kết quả cộng hai vùng là 300.000 VND.
- Hiển thị USERPRINCIPALNAME() trên card kiểm thử và so sánh với UserRegion[UserUPN].

## 15. Checklist trước khi xác nhận RLS trong Service

- [ ] RLS role và filter expression đã được kiểm tra trong Power BI Desktop.
- [ ] Relationship từ bảng được bảo vệ tới fact truyền filter đúng.
- [ ] Semantic model đã publish đúng phiên bản.
- [ ] Role membership trong Service khớp với danh sách người dùng/nhóm được duyệt.
- [ ] Đã kiểm tra workspace role hiệu lực của từng tài khoản thử.
- [ ] Người tiêu dùng cần RLS chỉ có Viewer trong workspace.
- [ ] Đã rà soát quyền workspace được cấp qua tất cả nhóm Entra.
- [ ] Viewer có Build vẫn bị giới hạn đúng theo RLS.
- [ ] Đã thử các trường hợp người dùng thuộc nhiều RLS role.
- [ ] Test as role đã được chạy cho các role quan trọng.
- [ ] Dynamic RLS đã được xác minh bằng tài khoản thật và UPN thực tế.
- [ ] Khách B2B đã được thử bằng tài khoản khách thật nếu có.
- [ ] DirectQuery với SSO được thử theo luồng đăng nhập thật.
- [ ] App audience và quyền report/semantic model đã được kiểm tra.
- [ ] Không dùng ẩn report/page/visual để thay thế RLS.
- [ ] Đã đối chiếu số dòng và tổng KPI với dữ liệu nguồn cho từng vùng.
- [ ] Đã lưu bằng chứng người thử, thời điểm, quyền hiệu lực và kết quả.
- [ ] Đã đăng nhập lại sau khi thay đổi quyền workspace.

## 16. Tài liệu tham khảo

- Microsoft Learn: [Row-level security (RLS) with Power BI](https://learn.microsoft.com/en-us/fabric/security/service-admin-row-level-security)
- Microsoft Learn: [Roles in workspaces in Power BI](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-roles-new-workspaces)
- Microsoft Learn: [Give users access to workspaces in Power BI](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-give-access-new-workspaces)
- Microsoft Learn: [Power BI implementation planning: Report consumer security planning](https://learn.microsoft.com/en-us/power-bi/guidance/powerbi-implementation-planning-security-report-consumer-planning)

**Kết luận:** Test as role xác nhận logic của RLS role trong semantic model, nhưng không thay thế việc kiểm tra workspace role và quyền thực tế của người dùng. Trong workspace, RLS chỉ áp dụng cho Viewer; Admin, Member và Contributor không bị giới hạn bởi RLS. Build permission không tự làm mất RLS của Viewer. Muốn xác nhận người dùng thật chỉ thấy đúng dữ liệu, hãy kiểm tra quyền trực tiếp và quyền kế thừa từ nhóm, thử dynamic RLS bằng UPN thực tế, đăng nhập bằng tài khoản Viewer và đối soát kết quả trước khi phát hành.
