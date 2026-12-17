# Thử quyền bằng tài khoản người xem được phép và tài khoản ngoài phạm vi

> **Chương:** Power BI Service và phân quyền  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một báo cáo mở được không có nghĩa người xem chỉ nhìn thấy dữ liệu họ được phép xem. Ngược lại, một tài khoản không mở được báo cáo cũng chưa chứng minh Row-Level Security (RLS) hoạt động đúng: tài khoản đó có thể đơn giản là chưa được cấp quyền vào app, report hoặc semantic model.

Muốn kiểm thử phân quyền đúng, hãy dùng ít nhất hai danh tính thật: **tài khoản người xem được phép** và **tài khoản nằm ngoài phạm vi dữ liệu được phép**. Tài khoản thứ nhất phải mở được báo cáo và chỉ thấy đúng vùng dữ liệu của mình. Tài khoản thứ hai có thể mở báo cáo nếu được cấp quyền tiêu thụ, nhưng phải thấy không có dòng dữ liệu phù hợp; hoặc không được mở báo cáo nếu chưa được cấp quyền truy cập nội dung. Hai kết quả này kiểm tra hai lớp bảo vệ khác nhau.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền truy cập nội dung với quyền xem từng dòng dữ liệu.
2. Nhận diện vai trò Admin, Member, Contributor và Viewer trong workspace.
3. Phân biệt app audience, direct sharing và quyền semantic model.
4. Tạo bảng ánh xạ người dùng với khu vực được phép xem.
5. Thiết lập dynamic RLS bằng USERPRINCIPALNAME().
6. Kiểm tra tài khoản được phép, tài khoản ngoài phạm vi và tài khoản không có quyền.
7. Hiểu vì sao workspace Admin, Member và Contributor không bị RLS giới hạn như Viewer.
8. Kiểm tra Build, Reshare và Write permission theo đúng nhu cầu.
9. Dùng Test as role đúng phạm vi và biết khi nào phải đăng nhập bằng tài khoản thật.
10. Ghi nhận kết quả PASS/FAIL và thu hồi quyền thử nghiệm sau khi hoàn tất.

## 2. Phân biệt hai câu hỏi bảo mật

Trước khi chạy thử, hãy tách hai câu hỏi:

**Câu hỏi A — Người này có được mở nội dung không?**

Đây là kiểm soát quyền truy cập ở cấp workspace, app, report, dashboard hoặc semantic model. Nếu tài khoản chưa được cấp quyền, người dùng có thể nhận thông báo không có quyền hoặc yêu cầu quyền truy cập.

**Câu hỏi B — Khi đã mở nội dung, người này được xem những dòng dữ liệu nào?**

Đây là phạm vi dữ liệu. RLS lọc các dòng trong semantic model theo role và danh tính người dùng. Một người có thể được phép mở cùng một báo cáo với đồng nghiệp nhưng chỉ nhìn thấy dữ liệu của khu vực được cấp.

| Tình huống | Kết quả mong đợi | Lớp cần kiểm tra |
|---|---|---|
| Người xem được cấp app access và được ánh xạ North | Mở báo cáo, chỉ thấy North | Quyền nội dung + RLS |
| Người xem được cấp app access nhưng không có vùng trong bảng ánh xạ | Mở báo cáo nhưng không thấy dòng dữ liệu | RLS |
| Tài khoản không được cấp app, report hoặc workspace access | Không mở được báo cáo | Quyền nội dung |
| Người dùng có Contributor trong workspace | Có thể xem toàn bộ dữ liệu vì RLS không áp dụng cho Contributor | Workspace role |

Không dùng một tài khoản hoàn toàn không có quyền để kết luận RLS đã chặn đúng dữ liệu. Trường hợp đó chỉ kiểm tra quyền mở nội dung.

## 3. Các lớp quyền cần kiểm tra trong Power BI Service

Quyền hiệu lực có thể đến từ nhiều đường khác nhau. Kiểm tra từng lớp trước khi kết luận:

| Lớp | Kiểm soát | Câu hỏi kiểm thử |
|---|---|---|
| Tenant settings | Chính sách ở cấp tổ chức | Người dùng có được phép dùng tính năng hoặc chia sẻ theo chính sách tenant không? |
| Workspace role | Admin, Member, Contributor, Viewer | Người xem có vô tình nhận quyền chỉnh sửa hoặc quyền cao hơn không? |
| App audience | Nhóm người xem và nội dung được hiển thị trong app | Tài khoản có thuộc audience đúng không? |
| Report/dashboard sharing | Quyền truy cập trực tiếp | Người dùng có được chia sẻ riêng qua link hoặc direct access không? |
| Semantic model permissions | Read, Build, Reshare, Write | Người dùng có thể đọc, tạo nội dung, chia sẻ lại hoặc chỉnh sửa model không? |
| RLS | Lọc dòng theo người dùng/role | Người dùng có chỉ nhìn thấy các dòng được ánh xạ không? |
| OLS | Giới hạn bảng hoặc cột | Có đối tượng dữ liệu nào cần ẩn khỏi một nhóm người xem không? |

RLS lọc dòng dữ liệu; nó không phải cơ chế ẩn cột hoặc bảng. Nếu yêu cầu bảo vệ một cột nhạy cảm hoặc một bảng, hãy đánh giá Object-Level Security (OLS) và quyền truy cập semantic model riêng.

## 4. Vai trò workspace và tác động đến RLS

Power BI workspace có bốn vai trò chính:

| Vai trò | Mục đích | RLS có áp dụng cho người dùng workspace không? |
|---|---|---|
| Admin | Quản trị workspace và quyền truy cập | Không |
| Member | Quản lý nội dung và cộng tác | Không |
| Contributor | Tạo và cập nhật nội dung | Không |
| Viewer | Xem nội dung, tương tác báo cáo | Có |

Đây là quy tắc quan trọng của Power BI: RLS áp dụng cho người dùng có quyền Viewer trong workspace; Admin, Member và Contributor có quyền ghi/chỉnh sửa semantic model nên không bị RLS giới hạn như người xem.

Viewer vẫn chịu RLS ngay cả khi được cấp thêm Build permission trên semantic model. Build mở rộng khả năng tạo nội dung; nó không biến Viewer thành Contributor và không tự gỡ bộ lọc dòng.

Vì vậy:

- Người xem cần RLS không nên được cấp Contributor chỉ để mở báo cáo.
- Người kiểm thử phải kiểm tra vai trò hiệu lực, kể cả vai trò nhận qua security group hoặc nhóm lồng nhau.
- Nếu một người được nhiều nhóm gán vai trò workspace khác nhau, Power BI áp dụng mức quyền cao nhất mà họ nhận được.
- Dùng app để phân phối cho người xem cuối cùng là một lựa chọn, không cần thêm họ vào workspace chỉ để xem báo cáo.

**Ca kiểm thử bắt buộc:** cố ý xác minh một tài khoản thử nghiệm có Viewer hoặc chỉ có app access. Sau đó kiểm tra riêng tài khoản có Contributor/Admin để chứng minh vì sao vai trò đó không phù hợp khi yêu cầu RLS phải giới hạn dữ liệu.

## 5. Phân biệt app audience và quyền semantic model

App audience xác định ai được dùng app và nội dung nào được hiển thị cho audience đó. Một workspace app có thể có nhiều audience, ví dụ:

- Sales North: chỉ thấy nội dung dành cho North.
- Sales South: chỉ thấy nội dung dành cho South.
- Executive: thấy báo cáo tổng hợp dành cho lãnh đạo.

Audience quyết định quyền vào app và khả năng nhìn thấy nội dung trong app. RLS tiếp tục quyết định các dòng dữ liệu người dùng được xem trong semantic model. Hai lớp này có thể cùng được sử dụng.

Khi cấu hình audience, kiểm tra:

1. Đúng người dùng hoặc security group được thêm vào audience.
2. Đúng report và dashboard được bật hiển thị.
3. Các tùy chọn nâng cao về Build và Reshare có được bật ngoài nhu cầu hay không.
4. Tùy chọn cho phép truy cập nội dung bị ẩn có phù hợp không.
5. Các quyền trực tiếp đã tồn tại từ trước có được rà soát riêng không.

Ẩn một report khỏi navigation của audience không nhất thiết là một ranh giới bảo mật. Nếu bật tùy chọn cho phép truy cập nội dung bị ẩn, người có direct link vẫn có thể mở nội dung đó. Vì vậy hãy thử cả app navigation và direct link bằng tài khoản không thuộc audience.

### 5.1. Read, Build, Reshare và Write

Các quyền trên semantic model có ý nghĩa khác nhau:

| Quyền | Ý nghĩa thực tế | Cần cấp cho người xem thông thường? |
|---|---|---|
| Read | Đọc và tương tác với dữ liệu qua nội dung được cấp | Có thể cần để xem report |
| Build | Tạo report hoặc nội dung mới dựa trên semantic model, ví dụ self-service analysis | Chỉ khi có nhu cầu tạo nội dung |
| Reshare | Chia sẻ lại nội dung hoặc semantic model trong phạm vi được phép | Không mặc định |
| Write | Chỉnh sửa semantic model | Không dành cho người xem cuối cùng |

Build không đồng nghĩa với quyền xem mọi dòng dữ liệu. Người có Read/Build nhưng chịu RLS vẫn phải được ánh xạ vào RLS role. Tuy nhiên, Build mở rộng khả năng tự tạo nội dung và phân tích dữ liệu; hãy kiểm thử quyền này riêng và chỉ cấp khi cần.

Không coi việc bỏ Build là biện pháp bảo vệ dữ liệu nhạy cảm. Người có Read vẫn có thể truy cập và tương tác với dữ liệu của semantic model trong phạm vi quyền của họ. Hãy dùng RLS để lọc dòng và OLS khi cần giới hạn đối tượng model.

Người có Write permission trên semantic model có thể đọc dữ liệu bất kể có thuộc RLS role hay không. Vì thế cần kiểm tra cả quyền được cấp trực tiếp và quyền thừa hưởng từ workspace.

## 6. Dựng dữ liệu mẫu để kiểm thử RLS

Dùng một semantic model nhỏ với ba khu vực:

**DimRegion**

| RegionKey | RegionName |
|---:|---|
| 1 | North |
| 2 | South |
| 3 | East |

**Sales**

| SalesID | RegionKey | Product | NetSales (nghìn VND) |
|---:|---:|---|---:|
| 1001 | 1 | Laptop | 100 |
| 1002 | 1 | Mouse | 40 |
| 1003 | 2 | Laptop | 70 |
| 1004 | 2 | Mouse | 30 |
| 1005 | 3 | Laptop | 20 |

Tổng doanh thu toàn bộ model = **260 nghìn VND**:

- North = 140.
- South = 100.
- East = 20.

**SecurityMap**

| UPN | RegionKey |
|---|---:|
| alice@contoso.com | 1 |
| bob@contoso.com | 2 |

Trong bài tập:

- Alice là người xem được phép ở North.
- Bob là người xem được phép ở South.
- outsider@contoso.com được cấp quyền mở app để thử RLS nhưng không có dòng trong SecurityMap.
- noaccess@contoso.com không được cấp quyền app, report hoặc workspace; tài khoản này dùng để thử quyền truy cập nội dung.

Đây là dữ liệu minh họa. Khi áp dụng, thay UPN và khu vực bằng tài khoản thử nghiệm và quy tắc phân quyền đã được chủ dữ liệu phê duyệt.

## 7. Thiết lập quan hệ trong semantic model

Tạo quan hệ:

~~~text
DimRegion[RegionKey] (1)  --->  (*) Sales[RegionKey]
~~~

SecurityMap là bảng ánh xạ người dùng, không cần quan hệ trực tiếp với Sales trong mẫu dynamic RLS này. Nó được dùng trong biểu thức role để tìm các RegionKey mà người đăng nhập được phép xem.

Đảm bảo:

- DimRegion có một dòng cho mỗi RegionKey.
- Sales có thể có nhiều dòng cho cùng RegionKey.
- Quan hệ DimRegion → Sales đang Active.
- Không có quan hệ mơ hồ làm lọc dữ liệu đi sai hướng.
- SecurityMap được nạp đúng UPN và RegionKey.

Không dựa vào việc ẩn SecurityMap trong Report view như một biện pháp bảo mật. Nếu người dùng có quyền truy vấn semantic model, cần giới hạn các dòng trong bảng ánh xạ bằng RLS hoặc lưu bảng này ở nguồn được bảo vệ phù hợp.

## 8. Tạo dynamic RLS theo UPN

Trong Power BI Desktop, chọn Modeling → Manage roles và tạo role RLS_Region.

Ví dụ này dùng một semantic model Import tiêu chuẩn. Nếu model dùng DirectQuery, live connection hoặc SSO, kiểm tra các giới hạn riêng của nguồn và cơ chế xác thực trước khi áp dụng nguyên xi biểu thức.

Trên bảng DimRegion, dùng biểu thức:

~~~dax
VAR CurrentUPN =
    LOWER ( USERPRINCIPALNAME () )
VAR AllowedRegionKeys =
    SELECTCOLUMNS (
        FILTER (
            ALL ( SecurityMap ),
            LOWER ( SecurityMap[UPN] ) = CurrentUPN
        ),
        "RegionKey", SecurityMap[RegionKey]
    )
RETURN
    DimRegion[RegionKey] IN AllowedRegionKeys
~~~

Biểu thức lấy UPN hiện tại, tìm RegionKey trong SecurityMap và chỉ giữ những dòng DimRegion có khóa nằm trong danh sách được phép.

Để bảng ánh xạ chỉ trả về dòng của người đăng nhập, thêm quy tắc cho bảng SecurityMap trong cùng role:

~~~dax
LOWER ( SecurityMap[UPN] )
    = LOWER ( USERPRINCIPALNAME () )
~~~

Khi Alice đăng nhập, SecurityMap chỉ còn dòng ánh xạ Alice → North; DimRegion chỉ còn North và quan hệ truyền bộ lọc tới Sales. Khi outsider đăng nhập mà không có dòng ánh xạ, danh sách RegionKey rỗng và không có dòng Sales nào được phép hiển thị.

UPN phải khớp với giá trị thực mà Power BI Service trả về. Chuẩn hóa UPN trong SecurityMap, xử lý khoảng trắng và thay đổi tài khoản trước khi triển khai. Với khách B2B, không đoán UPN từ địa chỉ email bên ngoài; hãy kiểm tra giá trị danh tính trong tenant sau khi khách đăng nhập.

## 9. Tạo measure quan sát kết quả

Tạo các measure:

~~~dax
Sales Amount =
SUM ( Sales[NetSales] )

Sales Row Count =
COUNTROWS ( Sales )

Current Viewer UPN =
USERPRINCIPALNAME ()
~~~

Current Viewer UPN là measure hỗ trợ kiểm thử danh tính. Có thể đặt tạm trên Card ở trang QA để xác nhận người dùng thực tế được nhận diện bằng UPN nào. Không để lộ thông tin định danh trên trang báo cáo công khai nếu không có nhu cầu nghiệp vụ.

Tạo Table visual gồm RegionName, Sales Row Count và Sales Amount. Có thể thêm Product để kiểm tra chi tiết theo sản phẩm.

## 10. Kết quả kỳ vọng theo từng tài khoản

| Tài khoản | Quyền mở app | Ánh xạ SecurityMap | Kết quả dữ liệu mong đợi |
|---|---|---|---|
| alice@contoso.com | Có | North | Chỉ thấy North: 140 |
| bob@contoso.com | Có | South | Chỉ thấy South: 100 |
| outsider@contoso.com | Có | Không có | Không thấy dòng Sales nào |
| noaccess@contoso.com | Không | Không có | Không mở được app/report |

Kết quả theo sản phẩm:

| Tài khoản | Laptop | Mouse | Tổng |
|---|---:|---:|---:|
| Alice (North) | 100 | 40 | 140 |
| Bob (South) | 70 | 30 | 100 |
| Outsider (không ánh xạ) | Không có dòng | Không có dòng | BLANK hoặc 0 theo cách hiển thị |

Không coi BLANK và 0 là cùng một ý nghĩa. Nếu không có dòng sau RLS, measure SUM có thể trả BLANK; nếu báo cáo dùng COALESCE để hiển thị 0, hãy ghi rõ đây là cách trình bày.

## 11. Cấp quyền cho các tài khoản thử nghiệm

Trong Power BI Service:

1. Publish semantic model và report vào workspace QA.
2. Mở Security của semantic model và chọn role RLS_Region.
3. Thêm Alice, Bob và outsider vào role để thử dynamic mapping.
4. Cấp quyền app cho ba tài khoản trên hoặc cho nhóm thử nghiệm chứa họ.
5. Không thêm các tài khoản người xem vào workspace với Admin, Member hoặc Contributor.
6. Để noaccess@contoso.com ngoài app audience, ngoài workspace và ngoài direct share.
7. Kiểm tra Manage permissions của semantic model để xác nhận không có quyền Write không mong muốn.

RLS role có thể nhận người dùng trực tiếp, Microsoft Entra security group, distribution group hoặc mail-enabled group. Microsoft 365 groups không được hỗ trợ làm thành viên RLS role. Đừng suy ra loại nhóm nào dùng được cho RLS chỉ vì nhóm đó đã được thêm vào app audience hoặc workspace.

Với app audience, cấp quyền Read cần thiết để mở report. Chỉ bật Build nếu người xem cần tự tạo nội dung từ semantic model; chỉ bật Reshare nếu họ cần chia sẻ tiếp theo chính sách. Ghi lại các quyền app đã cấp vì chúng có thể cấp thêm quyền semantic model.

Nếu người xem cần RLS và phải được truy cập trực tiếp qua workspace, dùng Viewer. Nếu không cần cộng tác trong workspace, phân phối qua app hoặc direct sharing theo chính sách có thể đơn giản hơn.

Ghi nhận license và capacity riêng với kết quả quyền. Người dùng có thể có quyền nội dung hợp lệ nhưng vẫn không mở được do license hoặc capacity không đáp ứng điều kiện của workspace. Trường hợp này là lỗi entitlement/triển khai, không phải bằng chứng RLS đã chặn dữ liệu.

## 12. Thử bằng Test as role trong Power BI Service

Test as role giúp xác minh biểu thức RLS và các dòng dữ liệu được lọc:

1. Mở semantic model trong workspace.
2. Chọn More options (...) cạnh semantic model hoặc role.
3. Chọn Security và mở thao tác Test as role.
4. Chọn RLS_Region.
5. Kiểm tra report được mở với role đang áp dụng.
6. Đối chiếu Region, Sales Row Count và Sales Amount với bảng kỳ vọng.
7. Thử nhiều role hoặc người dùng cụ thể nếu giao diện hỗ trợ.
8. Chọn Back to Row-Level Security để thoát chế độ thử.

Trong ví dụ, khi thử role với danh tính Alice, kết quả North phải là 140; với Bob là South 100. Tuy nhiên, Test as role là phép mô phỏng role, không thay thế việc đăng nhập bằng tài khoản người dùng thật trong mọi tình huống.

### 12.1. Giới hạn của Test as role với dynamic RLS

Với dynamic RLS dùng USERPRINCIPALNAME(), Test as role có thể tiếp tục dùng UPN của người đang thực hiện phép thử, thay vì UPN của tài khoản được chọn để mô phỏng. Do đó:

- Không dùng riêng Test as role để kết luận dynamic RLS của tài khoản ngoài tổ chức hoặc B2B guest đã đúng.
- Đăng nhập thật bằng tài khoản thử nghiệm và kiểm tra Card Current Viewer UPN.
- Xác nhận UPN đó có đúng dòng trong SecurityMap hay không.
- Với DirectQuery có SSO, Test as role không hỗ trợ đầy đủ; phải kiểm tra bằng tài khoản thực theo cấu hình nguồn.

Dashboard và một số tính năng đặc biệt cũng có giới hạn khi dùng Test as role. Hãy kiểm tra report và thao tác thực tế mà người dùng sẽ dùng.

## 13. Kiểm thử bằng tài khoản người xem được phép

Đăng nhập Power BI Service bằng alice@contoso.com trong cửa sổ trình duyệt hoặc profile riêng:

1. Mở app từ Apps hoặc link được cấp.
2. Xác nhận report mở được mà không yêu cầu quyền bổ sung.
3. Kiểm tra Card Current Viewer UPN hiển thị đúng UPN của Alice.
4. Kiểm tra Table chỉ có Region = North.
5. Kiểm tra Sales Amount = 140 và Sales Row Count = 2.
6. Thử slicer Product = Laptop: kết quả 100.
7. Thử slicer Product = Mouse: kết quả 40.
8. Thử xóa slicer Product: tổng vẫn là 140.
9. Thử export hoặc Analyze in Excel chỉ khi đó là quyền đã được phê duyệt; xác nhận dữ liệu xuất ra vẫn bị RLS giới hạn.

Lặp lại bằng Bob. Bob phải chỉ thấy South, tổng 100, Laptop 70 và Mouse 30. Không dùng cùng một phiên đăng nhập rồi chỉ đổi tên trong bảng thử; phải đăng nhập bằng danh tính thật để xác nhận UPN và quyền hiệu lực.

## 14. Kiểm thử tài khoản ngoài phạm vi

Có hai kiểu tài khoản ngoài phạm vi cần phân biệt.

### 14.1. Có quyền mở report nhưng không được phép xem vùng nào

Đăng nhập bằng outsider@contoso.com. Tài khoản này được cấp quyền app và nằm trong role dynamic RLS nhưng không có dòng trong SecurityMap.

Kết quả mong đợi:

- App và report mở được.
- Current Viewer UPN đúng với tài khoản outsider.
- SecurityMap không trả về RegionKey được phép.
- DimRegion và Sales không có dòng nào hiển thị.
- Sales Amount là BLANK (hoặc 0 nếu measure hiển thị dùng COALESCE).

Đây là ca thử quan trọng nhất để chứng minh RLS chặn dữ liệu ngoài phạm vi dù người dùng đã được phép mở báo cáo.

### 14.2. Không có quyền mở nội dung

Đăng nhập bằng noaccess@contoso.com, tài khoản không nằm trong workspace, app audience, direct share, nhóm được cấp quyền hoặc quyền truy cập trực tiếp semantic model.

Kết quả mong đợi:

- Không thấy app trong Apps hoặc không mở được link report.
- Nếu mở link trực tiếp, người dùng nhận thông báo không có quyền hoặc yêu cầu quyền truy cập.
- Không có dữ liệu report được trả về.

Ca thử này xác nhận quyền truy cập nội dung. Nó không thay thế ca thử RLS ở mục 14.1.

## 15. Kiểm tra workspace role có vô hiệu hóa kỳ vọng RLS không

Tạo một ca thử kiểm soát riêng trong workspace QA:

1. Ghi nhận Alice đang là app consumer hoặc Viewer.
2. Tạm cấp Contributor cho một tài khoản QA riêng, không dùng tài khoản người dùng thật đang có dữ liệu nhạy cảm.
3. Đăng nhập bằng tài khoản QA đó và quan sát dữ liệu.
4. Xác nhận Contributor có thể nhìn thấy toàn bộ dữ liệu model, không bị RLS giới hạn.
5. Gỡ Contributor và khôi phục tài khoản về đúng quyền người xem.
6. Chạy lại ca Viewer để xác nhận RLS hoạt động.

Kết quả thấy toàn bộ dữ liệu trong bước 4 là hành vi được thiết kế của Power BI, không phải lỗi của biểu thức RLS. Nếu một người tiêu thụ báo cáo có vai trò Contributor do được thêm qua nhóm, cấu hình quyền đó không đạt yêu cầu bảo mật.

Kiểm tra tương tự với Admin và Member trong ma trận phân quyền, nhưng chỉ dùng tài khoản quản trị thử nghiệm. Không hạ cấp hoặc thay đổi quyền quản trị production chỉ để làm bài tập.

## 16. Build, Reshare và export cần được thử riêng

Không dùng RLS như lý do để cấp mọi quyền cho người xem. Với từng tài khoản, ghi rõ:

| Hành động | Quyền cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| Mở report hiện có | Quyền app/share và Read phù hợp | Mở được nếu đã được cấp |
| Tương tác slicer, filter, drill | Quyền xem report | Chỉ thao tác trên dữ liệu RLS cho phép |
| Tạo report mới từ semantic model | Build | Chỉ làm được nếu Build được cấp |
| Analyze in Excel | Build hoặc quyền tương ứng theo đường truy cập | Dữ liệu vẫn phải tuân theo RLS khi RLS áp dụng |
| Chia sẻ report/semantic model cho người khác | Reshare và quyền trên nội dung nguồn | Chỉ làm được khi được cho phép |
| Chỉnh sửa semantic model | Write hoặc quyền workspace tương ứng | Người xem cuối không nên có |
| Export summarized data | Quyền report và thiết lập export | Dữ liệu xuất phải nằm trong phạm vi được phép |
| Export underlying data | Quyền phù hợp, bao gồm Build trong các tình huống áp dụng, và tenant/report settings | Kiểm tra riêng; RLS vẫn phải giới hạn dữ liệu |

Quyền export còn phụ thuộc thiết lập report, tenant và loại export. Không kết luận chỉ từ việc nút Export có xuất hiện hay không; hãy mở tệp kết quả bằng đúng tài khoản thử nghiệm và đối chiếu các dòng.

## 17. Người dùng thuộc nhiều role hoặc nhiều nhóm

Một người có thể được thêm vào workspace hoặc RLS role trực tiếp và gián tiếp qua security group.

Hai quy tắc cần nhớ:

- Với workspace, nếu người dùng nhận nhiều vai trò qua các nhóm khác nhau, mức workspace role cao nhất sẽ quyết định quyền hiệu lực.
- Với RLS, bộ lọc từ nhiều role có thể mang tính cộng (union). Một người thuộc cả role North và role South có thể thấy cả North lẫn South, thay vì giao hai phạm vi.

Vì vậy không xây dựng mô hình bảo mật với giả định “một role từ chối sẽ chặn role cho phép”. Kiểm tra danh sách role membership và group membership thực tế; ưu tiên thiết kế một role động có ánh xạ rõ ràng cho mỗi người xem nếu phù hợp.

## 18. Khách B2B và danh tính bên ngoài

Khi chia sẻ app hoặc report cho khách bên ngoài tổ chức:

1. Khách phải được mời vào Microsoft Entra ID theo quy trình B2B của tổ chức.
2. Khách chấp nhận lời mời và đăng nhập bằng đúng tài khoản guest.
3. Kiểm tra quyền app/share và quyền semantic model riêng.
4. Đặt tài khoản guest vào RLS role hoặc nhóm được duyệt.
5. Kiểm tra Current Viewer UPN trong phiên đăng nhập thực tế.
6. Xác nhận UPN thực tế khớp SecurityMap.
7. Kiểm tra dữ liệu trả về và thử link report trực tiếp.

UPN của guest có thể khác địa chỉ email bên ngoài mà người quản lý nhập ban đầu. Ngoài ra, security group trong Microsoft Entra có thành viên B2B guest có thể không hoạt động như mong đợi khi dùng làm thành viên RLS role. Nếu gặp vấn đề, kiểm tra ánh xạ từng người và thử cấp role trực tiếp theo hướng dẫn quản trị được phê duyệt.

Trong một số cấu hình, USERPRINCIPALNAME() có thể trả về UPN dạng guest với hậu tố #EXT# thay vì chuỗi email quen thuộc. Dùng giá trị Current Viewer UPN được quan sát trong Power BI Service làm căn cứ cập nhật SecurityMap.

Không dùng Test as role một mình để xác nhận dynamic RLS cho guest. Phải đăng nhập bằng chính guest account và kiểm tra danh tính mà Power BI Service nhận được.

## 19. Ma trận test tổng hợp

Dùng dữ liệu ở mục 6:

| Mã | Tài khoản / cấu hình | Thao tác | Kết quả chấp nhận |
|---|---|---|---|
| **TC-01** | Alice, app access, RLS_Region, ánh xạ North | Mở app và report | Mở được; chỉ thấy North = 140 |
| **TC-02** | Alice | Lọc Product = Laptop | 100 |
| **TC-03** | Alice | Lọc Product = Mouse | 40 |
| **TC-04** | Bob, app access, RLS_Region, ánh xạ South | Mở app và report | Mở được; chỉ thấy South = 100 |
| **TC-05** | Bob | Lọc Product = Laptop | 70 |
| **TC-06** | Bob | Lọc Product = Mouse | 30 |
| **TC-07** | Outsider, app access và role nhưng không có SecurityMap | Mở app và report | Mở được nhưng không có dòng dữ liệu |
| **TC-08** | Noaccess, không được cấp quyền nội dung | Mở link report | Bị từ chối hoặc yêu cầu quyền |
| **TC-09** | Alice ở Viewer/app consumer | Kiểm tra toàn bộ Region | Không thấy South hoặc East |
| **TC-10** | Tài khoản QA có Contributor | Mở report | RLS không áp dụng; thấy toàn bộ 260; ghi nhận đây là cấu hình không đạt nếu là người xem cuối |
| **TC-11** | Alice được cấp Build nhưng vẫn là Viewer | Dùng Analyze in Excel hoặc tạo nội dung thử | Nếu thao tác được cấp, dữ liệu vẫn chỉ thuộc North |
| **TC-12** | Alice không có Reshare | Thử chia sẻ lại | Không chia sẻ được nếu không có quyền khác cấp bù |
| **TC-13** | Alice không có Write | Thử chỉnh sửa semantic model | Không chỉnh sửa được |
| **TC-14** | Alice thuộc audience North | Mở app navigation | Chỉ thấy nội dung đã bật cho audience |
| **TC-15** | Alice có direct link tới nội dung bị ẩn | Mở link trực tiếp | Kết quả phù hợp với tùy chọn Allow access to hidden content và quyền trực tiếp; không coi ẩn navigation là RLS |
| **TC-16** | Người dùng thuộc đồng thời role North và South | Đăng nhập và xem dữ liệu | Có thể thấy hợp của hai phạm vi; phải phát hiện trước khi triển khai |
| **TC-17** | Guest B2B được ánh xạ South | Đăng nhập guest thật | UPN được nhận diện đúng; chỉ thấy South |
| **TC-18** | Guest B2B không có ánh xạ | Đăng nhập guest thật | Không thấy dòng dữ liệu |
| **TC-19** | Alice sau khi thu hồi quyền thử nghiệm tạm thời | Đăng nhập lại | Chỉ còn quyền được phê duyệt; không còn quyền Contributor/Build/Reshare ngoài nhu cầu |
| **TC-20** | Thay đổi group membership hoặc workspace role | Đăng nhập lại sau khi quyền cập nhật | Quyền hiệu lực khớp ma trận đã phê duyệt |

## 20. Quy trình ghi nhận kết quả và xử lý lỗi

Với mỗi lần thử, lưu:

- UPN thực tế được Power BI nhận diện.
- Thời điểm thử và môi trường/workspace.
- Workspace role hiệu lực.
- App audience hoặc đường direct share.
- Quyền semantic model: Read, Build, Reshare, Write.
- License của người thử và loại capacity/workspace liên quan.
- RLS role và dòng SecurityMap tương ứng.
- Region và số dòng được hiển thị.
- Kết quả export/Analyze in Excel nếu nằm trong phạm vi kiểm thử.
- Kết quả mong đợi, thực tế, PASS/FAIL và người xác nhận.

Nếu kết quả sai, kiểm tra theo thứ tự:

1. Người dùng đang đăng nhập bằng đúng tenant và đúng UPN chưa?
2. License và capacity có cho phép người dùng tiêu thụ nội dung không?
3. Có workspace role cao hơn được cấp qua nhóm không?
4. Người dùng có Write permission hoặc đường direct access khác không?
5. App audience có cấp quyền semantic model hoặc Build/Reshare ngoài dự kiến không?
6. Người dùng có thuộc nhiều RLS role không?
7. SecurityMap có đúng UPN và RegionKey không?
8. Relationship DimRegion → Sales có active và truyền filter đúng không?
9. Measure/visual có dùng bảng dữ liệu khác không được bảo vệ bởi cùng RLS không?
10. Người dùng đã đăng nhập lại sau khi thay đổi quyền chưa?

Sau khi sửa, chạy lại cả tài khoản được phép và tài khoản ngoài phạm vi. Không chỉ chạy lại trường hợp đã thất bại.

## 21. Checklist trước khi phát hành báo cáo

- [ ] Có ít nhất một tài khoản người xem được phép để kiểm tra RLS.
- [ ] Có một tài khoản ngoài phạm vi nhưng vẫn được phép mở report để kiểm tra RLS.
- [ ] Có một tài khoản không có quyền nội dung để kiểm tra access denied.
- [ ] Người xem cuối được cấp Viewer hoặc app access phù hợp, không có Contributor/Admin ngoài ý muốn.
- [ ] Đã kiểm tra workspace role nhận qua security group và nhóm lồng nhau.
- [ ] App audience chỉ cấp đúng nội dung và đúng nhóm.
- [ ] Đã kiểm tra direct share và quyền semantic model độc lập với app.
- [ ] Read/Build/Reshare/Write đã được rà soát theo nguyên tắc tối thiểu.
- [ ] Tài khoản thử nghiệm được thêm vào đúng RLS role.
- [ ] Dynamic RLS dùng UPN khớp với SecurityMap.
- [ ] SecurityMap không bị lộ dữ liệu ánh xạ của người khác.
- [ ] Đã kiểm tra người dùng thuộc nhiều RLS role.
- [ ] Đã dùng Test as role để kiểm tra logic role khi phù hợp.
- [ ] Đã đăng nhập thật bằng tài khoản consumer và guest khi có B2B.
- [ ] Đã thử export/Analyze in Excel nếu người dùng có thể sử dụng.
- [ ] Đã thử link trực tiếp tới nội dung bị ẩn trong app.
- [ ] Đã lưu bằng chứng PASS/FAIL và thu hồi quyền thử nghiệm tạm thời.

**Ghi nhớ:** Kiểm thử quyền phải chứng minh cả hai việc: đúng người mở được nội dung và đúng người chỉ thấy đúng dữ liệu. Dùng tài khoản được phép, tài khoản ngoài phạm vi nhưng có quyền mở report, và tài khoản không có quyền nội dung. Kiểm tra workspace role, app audience, semantic model permissions và RLS như các lớp riêng biệt; đặc biệt không để người tiêu thụ nhận Admin, Member, Contributor hoặc Write nếu dữ liệu cần được bảo vệ bằng RLS.

**Tài liệu tham khảo chính thức:**

- [Row-level security (RLS) with Power BI — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/enterprise/service-admin-rls)
- [Roles in workspaces in Power BI — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-roles-new-workspaces)
- [Give users access to workspaces in Power BI — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-give-access-new-workspaces)
- [Publish a workspace app in Power BI — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-create-distribute-apps)
- [Semantic model permissions — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/connect-data/service-datasets-permissions)
- [Build permission for shared semantic models — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/connect-data/service-datasets-build-permissions)
- [Row-level security (RLS) guidance in Power BI Desktop — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/guidance/rls-guidance)
- [Troubleshoot sharing dashboards and reports — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-troubleshoot-sharing)
