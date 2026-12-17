# Xây dựng bảo mật theo hàng (RLS) với bảng phân quyền theo chi nhánh

> **Chương:** Power BI Service và phân quyền  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích Row-Level Security (RLS) và phạm vi bảo vệ dữ liệu trong Power BI.
- Phân biệt RLS tĩnh với RLS động.
- Thiết kế bảng phân quyền theo cặp người dùng và chi nhánh.
- Dùng `USERPRINCIPALNAME()` để xác định người đang truy vấn báo cáo.
- Tạo role động lọc bảng phân quyền theo UPN của người dùng.
- Thiết lập relationship để quyền chi nhánh truyền đến bảng dimension và fact.
- Phân biệt filter thông thường trong báo cáo với bộ lọc bảo mật RLS.
- Hiểu ảnh hưởng của workspace role, app permission và Build permission đến RLS.
- Kiểm thử người dùng có một chi nhánh, nhiều chi nhánh, không có quyền và quyền đã hết hiệu lực.
- Quản lý vòng đời cấp, đổi và thu hồi quyền theo nguồn dữ liệu có kiểm soát.
- Đối soát dữ liệu sau khi bật RLS để bảo đảm người dùng chỉ thấy các chi nhánh được cấp.

## 2. Bài toán: mỗi người dùng chỉ xem chi nhánh được phân quyền

Một doanh nghiệp có báo cáo doanh thu hợp nhất cho nhiều chi nhánh. Ban điều hành được xem toàn bộ dữ liệu; trưởng vùng xem các chi nhánh thuộc vùng phụ trách; quản lý chi nhánh chỉ xem chi nhánh của mình.

Nếu tạo một báo cáo riêng cho từng người dùng, việc duy trì sẽ khó khăn khi nhân sự luân chuyển hoặc được giao thêm chi nhánh. RLS cho phép định nghĩa quy tắc lọc dữ liệu ngay trong semantic model, sau đó Power BI áp dụng quy tắc đó khi người dùng truy vấn báo cáo.

### 2.1. Dữ liệu mẫu

Bảng `DimBranch`:

| BranchKey | BranchName |
|---|---|
| HN01 | Hà Nội |
| HCM01 | TP Hồ Chí Minh |
| DN01 | Đà Nẵng |

Bảng `FactSales`:

| OrderID | BranchKey | NetSales (triệu VND) |
|---|---|---:|
| O001 | HN01 | 120 |
| O002 | DN01 | 80 |
| O003 | HCM01 | 200 |
| **Tổng** | | **400** |

Bảng phân quyền `UserBranchAccess`:

| UserUPN | BranchKey | IsActive |
|---|---|---|
| an.nguyen@contoso.com | HN01 | TRUE |
| an.nguyen@contoso.com | DN01 | TRUE |
| binh.tran@contoso.com | HCM01 | TRUE |
| chi.le@contoso.com | DN01 | TRUE |

Trong ví dụ:

- An được xem Hà Nội và Đà Nẵng.
- Bình được xem TP Hồ Chí Minh.
- Chi được xem Đà Nẵng.
- Một người có thể có nhiều dòng phân quyền, mỗi dòng đại diện một cặp người dùng–chi nhánh.
- Một chi nhánh có thể được cấp cho nhiều người.

Kết quả mong đợi:

| Người dùng | Chi nhánh được xem | Doanh thu được xem |
|---|---|---:|
| an.nguyen@contoso.com | HN01, DN01 | 200 |
| binh.tran@contoso.com | HCM01 | 200 |
| chi.le@contoso.com | DN01 | 80 |
| Người không có dòng phân quyền | Không có chi nhánh | 0 dòng |

Tổng doanh thu của toàn model là 400 triệu VND. RLS chỉ thay đổi tập dòng mà từng người được phép truy vấn; nó không thay đổi số liệu nguồn.

## 3. RLS là gì và bảo vệ ở lớp nào?

RLS giới hạn các dòng dữ liệu mà người dùng được phép xem trong semantic model. Khi người dùng truy vấn một visual, Power BI kết hợp bộ lọc bảo mật với các bộ lọc báo cáo và filter context của measure.

Ví dụ, nếu An được cấp HN01 và DN01, truy vấn FactSales của An chỉ có thể nhìn thấy các dòng thuộc hai chi nhánh đó. Khi An chọn thêm một tháng hoặc một nhóm sản phẩm trên báo cáo, các bộ lọc thông thường tiếp tục thu hẹp tập dữ liệu bên trong phạm vi RLS đã cho phép.

### 3.1. RLS không phải filter của visual

| Cơ chế | Mục đích | Có phải ranh giới bảo mật? |
|---|---|---|
| Visual-level filter | Lọc một biểu đồ | Không |
| Page-level filter | Lọc một trang | Không |
| Report-level filter | Lọc toàn báo cáo | Không |
| Slicer | Cho người xem chọn phạm vi phân tích | Không |
| RLS | Giới hạn dòng được phép truy vấn trong semantic model | Có |
| Object-Level Security (OLS) | Giới hạn quyền truy cập bảng/cột trong model | Có, ở cấp đối tượng |

Ẩn một trang, ẩn một visual hoặc đặt slicer cố định không bảo vệ dữ liệu. Người có quyền truy cập model có thể truy vấn semantic model theo những cách khác nếu dữ liệu không được bảo vệ bằng cơ chế bảo mật phù hợp.

### 3.2. RLS bảo vệ truy vấn semantic model

RLS áp dụng cho các truy vấn đến semantic model được bảo vệ. Nó không tự bảo vệ:

- Một file Excel hoặc CSV đã được xuất và lưu ở nơi khác.
- Một bản sao dữ liệu được tải xuống hoặc lưu trong hệ thống khác.
- Một semantic model khác chứa cùng dữ liệu nhưng không có quy tắc bảo mật tương đương.
- Quyền truy cập trực tiếp vào hệ thống nguồn, data lake hoặc database.
- Bảng/cột cần ẩn ở cấp đối tượng; trường hợp đó cần xem xét OLS.

Vì vậy, cần quản lý quyền ở các bản sao và nguồn dữ liệu theo chính sách bảo mật chung của tổ chức.

## 4. Phân biệt RLS tĩnh và RLS động

### 4.1. RLS tĩnh (static RLS)

RLS tĩnh dùng một điều kiện cố định trong role.

Ví dụ role `Branch_HN01` áp dụng lên bảng DimBranch:

~~~dax
DimBranch[BranchKey] = "HN01"
~~~

Người được gán vào role này chỉ thấy chi nhánh HN01. Muốn cấp thêm HCM01, có thể tạo role khác hoặc thay đổi biểu thức.

Cách này phù hợp với mô hình nhỏ, ít nhóm quyền và quy tắc ít thay đổi. Khi có nhiều chi nhánh và nhiều người, số role và công việc bảo trì sẽ tăng.

### 4.2. RLS động (dynamic RLS)

RLS động dùng thông tin người đang đăng nhập để xác định những dòng phân quyền của họ. Một role có thể phục vụ nhiều người dùng; bảng phân quyền quyết định từng người thấy chi nhánh nào.

Ví dụ:

~~~dax
LOWER ( TRIM ( UserBranchAccess[UserUPN] ) )
    = LOWER ( USERPRINCIPALNAME () )
~~~

Khi An truy vấn, biểu thức chỉ giữ các dòng UserBranchAccess có UPN của An. Các BranchKey trong những dòng đó được truyền qua relationship để lọc DimBranch và FactSales.

Ưu điểm:

- Không cần tạo một role cho từng người hoặc từng chi nhánh.
- Người dùng có thể được cấp nhiều chi nhánh.
- Việc cấp/thu hồi quyền có thể quản lý từ bảng dữ liệu.
- Khi có nhân sự mới, chỉ cần thêm dòng phân quyền và refresh model theo quy trình.

RLS động phù hợp với báo cáo nhiều chi nhánh, nhiều cấp quản lý và quyền thay đổi theo tổ chức.

### 4.3. USERPRINCIPALNAME

`USERPRINCIPALNAME()` trả về UPN của người dùng đang truy vấn semantic model. Trong môi trường Microsoft 365/Entra ID, giá trị này thường có dạng địa chỉ đăng nhập như `an.nguyen@contoso.com`.

Không nên giả định UPN luôn bằng tên hiển thị hoặc mã nhân viên. Cần đối chiếu giá trị thực trong tenant và thống nhất cách lưu trong bảng phân quyền.

Có thể kiểm tra giá trị đăng nhập bằng measure phục vụ kiểm thử:

~~~dax
Current User UPN =
USERPRINCIPALNAME ()
~~~

Measure này chỉ giúp xác nhận danh tính được Power BI nhận diện; nó không thay thế role filter và không cấp quyền.

### 4.4. Chuẩn hóa UPN

Trước khi so sánh:

- Loại khoảng trắng đầu/cuối.
- Thống nhất chữ hoa/chữ thường theo quy ước.
- Không trộn email cá nhân với UPN công ty.
- Xử lý bí danh đăng nhập hoặc thay đổi UPN qua quy trình quản trị danh tính.
- Tránh một UPN có nhiều cách viết dẫn đến quyền bị bỏ sót.

Nên chuẩn hóa ngay trong ETL hoặc Power Query để giảm chi phí xử lý ở mỗi lần truy vấn. Có thể giữ công thức `LOWER(TRIM(...))` trong ví dụ role để thể hiện quy tắc so sánh, nhưng bảng dữ liệu thực tế nên được chuẩn hóa trước.

## 5. Thiết kế bảng phân quyền UserBranchAccess

Bảng phân quyền là nguồn xác định người dùng được xem chi nhánh nào. Thiết kế sai bảng này sẽ dẫn đến cấp thiếu quyền hoặc cấp thừa quyền.

### 5.1. Grain của bảng

Grain đề xuất cho bảng quyền hiện hành: **một dòng cho mỗi cặp UserUPN–BranchKey đang có hiệu lực**. Nếu cần lưu lịch sử, chuyển grain thành một dòng cho mỗi khoảng hiệu lực của cặp, có AccessID hoặc ValidFrom/ValidTo; không trộn hai cách lưu hiện hành và lịch sử mà không định nghĩa rõ.

Các cột cơ bản:

| Cột | Kiểu dữ liệu | Mục đích |
|---|---|---|
| UserUPN | Text | UPN đăng nhập |
| BranchKey | Text | Khóa chi nhánh |
| IsActive | Boolean | Trạng thái cấp quyền |
| ValidFrom | Date | Ngày bắt đầu hiệu lực, nếu cần |
| ValidTo | Date | Ngày kết thúc hiệu lực, có thể blank |
| GrantedBy | Text | Người phê duyệt/cấp quyền |
| UpdatedAt | DateTime | Thời điểm cập nhật |

Không bắt buộc mọi mô hình phải có toàn bộ cột lịch sử, nhưng tối thiểu cần UPN, BranchKey và trạng thái quyền.

### 5.2. Ví dụ bảng phân quyền có hiệu lực

| UserUPN | BranchKey | IsActive | ValidFrom | ValidTo |
|---|---|---|---|---|
| an.nguyen@contoso.com | HN01 | TRUE | 2026-01-01 | *(blank)* |
| an.nguyen@contoso.com | DN01 | TRUE | 2026-01-01 | *(blank)* |
| binh.tran@contoso.com | HCM01 | TRUE | 2026-01-01 | *(blank)* |
| chi.le@contoso.com | DN01 | FALSE | 2025-01-01 | 2025-12-31 |

Trong ví dụ này, dòng của Chi không còn hiệu lực. Dữ liệu lịch sử có thể được giữ để kiểm toán, nhưng role filter chỉ chọn dòng được phép hiện tại.

### 5.3. Ràng buộc chất lượng dữ liệu

Trước khi nạp bảng phân quyền:

- `UserUPN` không được null hoặc blank.
- `BranchKey` phải tồn tại trong DimBranch.
- Cặp UserUPN–BranchKey không được trùng trong bảng quyền hiện hành; nếu lưu lịch sử, các khoảng hiệu lực của cùng cặp không được chồng lấn ngoài chính sách.
- `IsActive` phải có kiểu Boolean rõ ràng.
- Nếu có ValidFrom/ValidTo, ngày kết thúc không được trước ngày bắt đầu.
- Quy tắc xử lý quyền hết hạn phải nhất quán.
- Chỉ nguồn đã được chủ dữ liệu phê duyệt mới được cấp quyền.

Không xóa trùng tùy tiện nếu các dòng có khoảng hiệu lực khác nhau. Cần xác định đó là lịch sử cấp quyền hay dữ liệu bị lặp.

### 5.4. Không dùng tên chi nhánh làm khóa

Nên liên kết bằng BranchKey ổn định, ví dụ HN01, thay vì BranchName như “Hà Nội”. Tên hiển thị có thể đổi, có dấu/không dấu hoặc có nhiều cách viết; khóa kỹ thuật cần nhất quán giữa bảng phân quyền, dimension và fact.


## 6. Thiết kế relationship để truyền quyền đến FactSales

Bảng UserBranchAccess chứa danh sách quyền, nhưng chỉ lọc bảng này thôi chưa đủ. Quyền phải truyền đến dimension chi nhánh và các fact mà báo cáo sử dụng.

### 6.1. Mô hình quan hệ đề xuất

~~~mermaid
flowchart LR
    U["UserBranchAccess (*)<br/>UserUPN, BranchKey, IsActive"] <-->|"Both + security both"| B["DimBranch (1)<br/>BranchKey, BranchName"]
    B -->|"1:* / Single"| F["FactSales<br/>BranchKey, NetSales"]
    B -->|"1:* / Single"| I["FactInventory<br/>BranchKey, QtyOnHand"]
    B -->|"1:* / Single"| G["FactBudget<br/>BranchKey, Budget"]
~~~

Mô hình có các relationship:

1. `DimBranch[BranchKey]` là phía one và `UserBranchAccess[BranchKey]` là phía many.
2. Relationship giữa UserBranchAccess và DimBranch dùng Cross-filter direction = Both để filter từ bảng quyền truyền ngược về dimension.
3. Bật thuộc tính **Apply security filter in both directions** trên relationship này để security filter từ UserBranchAccess có thể đi đến DimBranch.
4. `DimBranch[BranchKey]` lọc FactSales, FactInventory và FactBudget theo relationship one-to-many thông thường.
5. BranchKey trong DimBranch phải duy nhất; BranchKey trong bảng quyền và fact phải khớp khóa.

Tên và vị trí thuộc tính có thể khác nhẹ theo phiên bản Power BI Desktop. Hãy xác nhận trong hộp thoại Edit relationship rằng hướng lọc và hướng truyền security được thiết lập đúng.

### 6.2. Vì sao cần hai chiều ở relationship bảng quyền?

Role động lọc các dòng UserBranchAccess theo UPN. Bảng này ở phía many của relationship với DimBranch. Nếu relationship chỉ truyền filter từ DimBranch sang UserBranchAccess, các dòng quyền không thể lọc ngược lại danh sách chi nhánh.

Bật Both và **Apply security filter in both directions** cho phép những BranchKey còn lại trong bảng quyền lọc DimBranch. Từ đó DimBranch lọc các fact theo chi nhánh.

Chỉ bật hai chiều ở relationship cần thiết để truyền security. Không bật bidirectional trên toàn bộ model theo thói quen vì có thể tạo đường filter mơ hồ, vòng lặp và kết quả khó dự đoán.

### 6.3. Nhiều bảng fact phải được bảo vệ

Nếu báo cáo có FactSales, FactBudget và FactInventory, tất cả bảng fact có dữ liệu theo chi nhánh cần được lọc từ cùng DimBranch hoặc một cấu trúc bảo mật tương đương.

Nếu FactBudget không có relationship đến DimBranch, người dùng có thể thấy ngân sách toàn công ty trong khi doanh thu chỉ còn chi nhánh được cấp. Điều này vừa gây sai phân tích vừa có thể làm lộ số liệu ngoài phạm vi.

Hãy lập danh sách mọi fact, bảng tổng hợp, bảng snapshot và bảng phụ trợ có dữ liệu nhạy cảm để xác nhận đường truyền security.

### 6.4. Kiểm tra khóa và đường truyền filter

Trước khi tạo role:

- DimBranch có một dòng duy nhất cho mỗi BranchKey.
- UserBranchAccess[BranchKey] có kiểu dữ liệu giống DimBranch[BranchKey].
- FactSales[BranchKey] có kiểu dữ liệu và quy ước mã giống dimension.
- Không có khóa phân quyền trỏ đến chi nhánh không tồn tại.
- Relationship không bị inactive ngoài chủ đích.
- Không có đường relationship thứ hai tạo filter mơ hồ.
- Các fact cần bảo vệ đều nhận được filter từ DimBranch.

Không dùng BranchName để nối bảng phân quyền vì tên chi nhánh có thể thay đổi.

## 7. Tạo role RLS động trong Power BI Desktop

### 7.1. Tạo role

1. Mở file PBIX trong Power BI Desktop.
2. Chọn **Modeling** → **Manage roles**.
3. Tạo role mới, ví dụ `RLS_Branch_Dynamic`.
4. Chọn bảng `UserBranchAccess`.
5. Nhập biểu thức lọc cho bảng này.
6. Lưu role và kiểm tra cú pháp.

Biểu thức cơ bản:

~~~dax
UserBranchAccess[UserUPN] = USERPRINCIPALNAME ()
    && UserBranchAccess[IsActive] = TRUE ()
~~~

Nếu bảng chưa được chuẩn hóa UPN, có thể dùng:

~~~dax
LOWER ( TRIM ( UserBranchAccess[UserUPN] ) )
    = LOWER ( USERPRINCIPALNAME () )
        && UserBranchAccess[IsActive] = TRUE ()
~~~

Biểu thức phải trả TRUE cho dòng phân quyền được phép và FALSE cho dòng còn lại. Có thể chuẩn hóa UPN ở ETL/Power Query rồi dùng phép so sánh đơn giản để giảm tính toán trong role filter.

### 7.2. Quyền có thời hạn

Nếu cần kiểm tra ValidFrom và ValidTo ngay trong role, có thể mở rộng biểu thức:

~~~dax
UserBranchAccess[UserUPN] = USERPRINCIPALNAME ()
    && UserBranchAccess[IsActive] = TRUE ()
    && UserBranchAccess[ValidFrom] <= TODAY ()
    && (
        ISBLANK ( UserBranchAccess[ValidTo] )
            || UserBranchAccess[ValidTo] >= TODAY ()
    )
~~~

Cách này giả định ValidFrom luôn có ngày hợp lệ. Nếu ngày hiệu lực được quản lý ở nguồn, nên tính IsActiveForToday trong ETL để tránh mỗi lần truy vấn phải đánh giá logic ngày phức tạp.

Lưu ý múi giờ và thời điểm hiệu lực: TODAY() dựa trên ngày mà môi trường đánh giá DAX trả về. Nếu chính sách cấp quyền thay đổi đúng nửa đêm theo múi giờ địa phương, cần thống nhất múi giờ vận hành và thời điểm refresh bảng quyền.

### 7.3. Một role động cho nhiều người

Không cần tạo role An, role Bình, role Chi. Tạo một role động và gán nhóm người dùng cần áp dụng vào role đó trong Power BI Service. Biểu thức USERPRINCIPALNAME() xác định dòng phân quyền của từng người.

Nếu người dùng không có dòng UserBranchAccess đang hoạt động, bảng quyền không còn dòng nào cho UPN đó. Với relationship bảo mật đã cấu hình đúng, DimBranch và các fact liên quan sẽ không trả dòng dữ liệu chi nhánh.

### 7.4. Kiểm thử trong Power BI Desktop

1. Chọn **Modeling** → **View as**.
2. Chọn role `RLS_Branch_Dynamic`.
3. Chọn **Other user** và nhập UPN giả lập, ví dụ `an.nguyen@contoso.com`.
4. Xác nhận chỉ HN01 và DN01 xuất hiện.
5. Thử `binh.tran@contoso.com` và xác nhận chỉ HCM01.
6. Thử UPN không có trong bảng quyền và xác nhận không thấy dòng fact.
7. Thử người được cấp nhiều chi nhánh.
8. Kết thúc View as để trở lại chế độ tác giả bình thường.

Không chỉ kiểm tra bằng tài khoản đang xây dựng model. Người tạo PBIX thường có quyền rộng; phải mô phỏng đúng UPN của người dùng mục tiêu.

### 7.5. Kiểm tra bằng measure chẩn đoán

Có thể tạo measure tạm trong môi trường kiểm thử:

~~~dax
Visible Branch Count =
COUNTROWS ( VALUES ( DimBranch[BranchKey] ) )
~~~

~~~dax
Visible Branches =
CONCATENATEX (
    VALUES ( DimBranch[BranchKey] ),
    DimBranch[BranchKey],
    ", "
)
~~~

Với An, kết quả mong đợi là 2 chi nhánh: DN01 và HN01. Với Bình, kết quả là 1 chi nhánh: HCM01. Measure chẩn đoán nên được loại khỏi trang báo cáo người dùng nếu không cần hiển thị trong sản phẩm cuối.


## 8. Triển khai và gán role trong Power BI Service

Role được tạo trong PBIX cần được phát hành lên workspace và gán người dùng hoặc nhóm người dùng trong Power BI Service.

### 8.1. Quy trình phát hành

1. Kiểm thử role trong Power BI Desktop bằng View as.
2. Lưu PBIX và Publish lên workspace đích.
3. Mở workspace trong Power BI Service.
4. Tìm semantic model tương ứng với báo cáo.
5. Mở menu More options và chọn **Security**.
6. Chọn role `RLS_Branch_Dynamic`.
7. Thêm người dùng hoặc nhóm bảo mật Microsoft Entra ID vào role.
8. Lưu thay đổi và kiểm tra danh sách thành viên.
9. Cấp quyền truy cập báo cáo/app theo vai trò phù hợp.
10. Kiểm thử bằng tài khoản người dùng thật hoặc chức năng Test as role nếu môi trường cung cấp.

Gán thành viên vào role chỉ xác định ai chịu quy tắc RLS. Chi nhánh được xem vẫn do các dòng UserBranchAccess của người đó quyết định.

Mọi người tiêu thụ dự kiến bị giới hạn theo chi nhánh phải được gán vào role RLS phù hợp. Không giả định rằng người chưa được gán role sẽ tự động bị giới hạn về 0 dòng; hãy kiểm tra quyền truy cập semantic model và xác nhận hành vi của tenant. Trong role động, trường hợp UPN đã ở trong role nhưng không có dòng UserBranchAccess active sẽ không có chi nhánh nào được phép qua đường relationship đã cấu hình.

### 8.2. Nên gán nhóm bảo mật thay vì quản lý từng người

Khi có nhiều người dùng, có thể tạo nhóm bảo mật theo nhóm đối tượng tiêu thụ báo cáo, ví dụ:

- BI_Branch_Report_Consumers.
- BI_Regional_Managers.
- BI_Finance_Viewers.

Thêm nhóm vào role giúp quản trị danh sách người dùng tập trung ở Microsoft Entra ID. Bảng UserBranchAccess vẫn xác định từng thành viên được xem BranchKey nào.

Không dùng nhóm bảo mật thay cho bảng phân quyền nếu một nhóm cần quyền khác nhau theo từng chi nhánh. Nhóm xác định ai được tham gia role; bảng access xác định người đó được xem dòng dữ liệu nào.

### 8.3. Cấp quyền báo cáo và semantic model

Người dùng cần quyền truy cập báo cáo/app và quyền truy vấn semantic model theo cách tổ chức triển khai. Cần rà soát:

- Người dùng có được cấp quyền xem app hoặc báo cáo không?
- Người dùng đã nằm trong role RLS phù hợp chưa?
- Người dùng có quyền Read trên semantic model theo cấu hình chia sẻ không?
- Có cấp Build permission khi họ cần tạo báo cáo mới từ semantic model không?
- Người dùng có bị cấp workspace role cao hơn Viewer ngoài ý muốn không?

Build permission cho phép tạo nội dung dựa trên semantic model; bản thân quyền Build không phải là cách bỏ qua RLS. Tuy nhiên, workspace role Admin, Member hoặc Contributor có quy tắc khác như phần tiếp theo.

### 8.4. Refresh bảng phân quyền

Với semantic model dùng Import mode, thay đổi trong nguồn UserBranchAccess chỉ có hiệu lực sau khi dữ liệu bảng này được refresh vào model.

Ví dụ:

- Thêm quyền HN01 cho An trong nguồn.
- Refresh semantic model thành công.
- Các truy vấn tiếp theo của An mới thấy HN01.

Khi thu hồi quyền, phải bảo đảm refresh hoàn tất theo SLA bảo mật. Nếu nguồn đã thu hồi nhưng semantic model chưa refresh, dữ liệu cũ có thể tiếp tục được cấp trong model.

Với DirectQuery, dữ liệu quyền được truy vấn theo cơ chế của nguồn và model; vẫn phải kiểm tra cache, gateway, nguồn dữ liệu và thời gian đồng bộ. Không giả định thay đổi quyền có hiệu lực tức thì nếu chưa kiểm thử đường truy vấn thực tế.

## 9. Workspace role ảnh hưởng đến RLS như thế nào?

RLS được áp dụng cho người tiêu thụ báo cáo có quyền xem, nhưng không áp dụng theo cùng cách cho các thành viên có quyền chỉnh sửa workspace.

| Workspace role | RLS khi truy vấn nội dung trong workspace |
|---|---|
| Admin | Không bị giới hạn bởi RLS |
| Member | Không bị giới hạn bởi RLS |
| Contributor | Không bị giới hạn bởi RLS |
| Viewer | RLS được áp dụng |

Người dùng truy cập qua Power BI app thường là người tiêu thụ nội dung và RLS được áp dụng theo role của semantic model. Hãy kiểm thử đúng đường truy cập thực tế.

### 9.1. Không cấp Contributor chỉ để người dùng xem báo cáo

Nếu một trưởng chi nhánh được cấp Contributor trong workspace, người đó có thể không còn chịu RLS như người xem thông thường. Vì vậy:

- Dùng app hoặc workspace Viewer cho người chỉ cần xem.
- Chỉ cấp Admin/Member/Contributor cho người thực sự cần quản trị hoặc chỉnh sửa workspace.
- Tách workspace phát triển, kiểm thử và sản xuất.
- Hạn chế quyền quản trị semantic model và quyền thay đổi role.

Không dùng quyền chỉnh sửa workspace làm cách chia sẻ báo cáo hàng ngày cho người dùng nghiệp vụ.

### 9.2. Build permission không đồng nghĩa quyền quản trị

Build cho phép người dùng tạo báo cáo hoặc nội dung mới dựa trên semantic model được chia sẻ. Nó không tự biến người dùng thành workspace Contributor và không tự gỡ RLS.

Tuy nhiên, người có Build có thể tạo nhiều cách phân tích trên dữ liệu họ được phép truy vấn. Hãy chỉ cấp Build khi nhu cầu nghiệp vụ cần thiết và kiểm thử RLS trên các báo cáo tự tạo.

### 9.3. RLS không thay thế quản trị workspace

RLS kiểm soát dòng dữ liệu trong semantic model. Workspace permission kiểm soát ai có thể xem, chỉnh sửa, chia sẻ hoặc quản trị nội dung. Hai lớp cần được thiết kế đồng thời.

Ví dụ, người dùng không được xem HCM01 theo RLS nhưng nếu được cấp Admin workspace thì họ có thể không bị giới hạn bởi role đó. Hãy kiểm tra quyền workspace trước khi kết luận RLS đã bảo vệ người dùng.

## 10. Một người thuộc nhiều role: quy tắc hợp quyền

Power BI kết hợp quyền từ nhiều RLS role theo phép **hợp (OR/union)**: người dùng có thể thấy những dòng được cho phép bởi bất kỳ role nào họ là thành viên.

Ví dụ:

- Role A cho phép HN01.
- Role B cho phép DN01.
- Người dùng thuộc cả hai role.
- Người dùng có thể thấy HN01 và DN01.

Nếu một role cho phép toàn bộ chi nhánh, thêm người dùng vào một role giới hạn khác không làm quyền bị thu hẹp về phần giao. Quyền có thể mở rộng theo role rộng hơn.

### 10.1. Không mong đợi các role giao nhau theo AND

| Role | Bộ lọc |
|---|---|
| Branch_HN | HN01 |
| Branch_DN | DN01 |
| All_Branches | Tất cả chi nhánh |

Nếu người dùng thuộc Branch_HN và Branch_DN, tập dữ liệu được phép là HN01 ∪ DN01. Nếu người đó đồng thời thuộc All_Branches, kết quả là tất cả chi nhánh.

Đừng tạo một role “mở rộng” và một role “hạn chế” rồi kỳ vọng role hạn chế sẽ ghi đè role mở rộng.

### 10.2. Cách tổ chức an toàn

- Dùng một role động chung cho nhóm người dùng chi nhánh.
- Dùng bảng UserBranchAccess làm nguồn quyền chi tiết.
- Không thêm người tiêu thụ vào role cho phép toàn bộ dữ liệu nếu họ cần bị giới hạn theo chi nhánh.
- Hạn chế role tĩnh toàn quyền và rà soát thành viên thường xuyên.
- Kiểm tra người dùng thuộc nhiều nhóm Entra ID dẫn đến nhiều role cùng lúc.

Role động đơn giản hóa quản trị, nhưng vẫn cần rà soát membership của tất cả role trong semantic model.

## 11. Bảo vệ đầy đủ các bảng và phép tính trong model

### 11.1. Mọi fact nhạy cảm phải nhận filter

Không chỉ FactSales mới cần bảo vệ. Nếu model có ngân sách, lợi nhuận, tồn kho, lương hoặc dữ liệu vận hành theo chi nhánh, hãy xác nhận từng bảng nhận được filter bảo mật.

Ví dụ:

| Bảng | Có BranchKey? | Cách bảo vệ |
|---|---|---|
| FactSales | Có | DimBranch lọc fact |
| FactBudget | Có | DimBranch lọc fact |
| FactInventory | Có | DimBranch lọc fact |
| FactPayroll | Có | Thiết kế đường bảo mật phù hợp hoặc tách model theo chính sách |
| CompanyTargets | Không có chi nhánh | Xác định đây có phải dữ liệu toàn công ty được phép xem không |

Nếu một bảng nhạy cảm không có relationship với DimBranch, người dùng có thể thấy dữ liệu ngoài phạm vi từ visual sử dụng bảng đó. Không được coi việc một visual khác đã bị lọc là bằng chứng toàn model đã an toàn.

### 11.2. DAX không thể dùng để gỡ RLS

Các hàm như `ALL`, `REMOVEFILTERS` hoặc `ALLEXCEPT` có thể thay đổi filter context thông thường, nhưng không thể xóa bộ lọc bảo mật RLS của người dùng đang bị giới hạn.

Ví dụ measure:

~~~dax
Company Sales =
CALCULATE (
    [Net Sales],
    REMOVEFILTERS ( DimBranch )
)
~~~

Với người dùng chịu RLS, measure này có thể bỏ bộ lọc chi nhánh do slicer hoặc visual tạo ra, nhưng vẫn phải nằm trong phạm vi các chi nhánh mà RLS cho phép. Nó không được trả doanh thu toàn công ty nếu người dùng chỉ được phép xem HN01 và DN01.

### 11.3. Bảng phân quyền không phải nơi lưu bí mật đăng nhập

UserBranchAccess chỉ lưu thông tin ánh xạ danh tính với phạm vi dữ liệu. Không lưu mật khẩu, token, secret hoặc thông tin xác thực trong bảng này.

Quyền thay đổi UserBranchAccess phải được giới hạn cho nhóm quản trị được phê duyệt. Nếu người dùng báo cáo có thể sửa bảng quyền hoặc nguồn quyền, họ có thể tự cấp phạm vi truy cập vượt thẩm quyền.

### 11.4. Ẩn bảng không thay thế bảo mật

Có thể ẩn UserBranchAccess khỏi Report view để người tạo báo cáo không vô tình dùng nó làm trường phân tích. Nhưng Hide in report view chỉ là tổ chức giao diện; nó không phải cơ chế bảo mật.

Hãy dùng RLS cho dòng dữ liệu, OLS khi cần giới hạn bảng/cột, và quyền workspace/semantic model để quản lý khả năng truy cập và chỉnh sửa.


## 12. Quy trình cấp, thay đổi và thu hồi quyền

Quyền chi nhánh là dữ liệu quản trị có tác động trực tiếp đến tính bảo mật. Không nên sửa trực tiếp bảng phân quyền trong PBIX theo từng yêu cầu phát sinh.

### 12.1. Nguồn chuẩn cho quyền truy cập

Nên xác định một nguồn có chủ sở hữu rõ ràng, chẳng hạn:

- Hệ thống quản lý nhân sự và cơ cấu tổ chức.
- Danh mục người dùng/nhóm do Microsoft Entra ID quản lý.
- Bảng cấp quyền được bộ phận nghiệp vụ phê duyệt.
- Quy trình IAM hoặc ticket quản trị quyền có lưu dấu vết.

Power BI chỉ tiêu thụ bảng phân quyền đã được duyệt. Người xây dựng báo cáo không nên tự quyết định ai được xem chi nhánh nào nếu không có thẩm quyền nghiệp vụ.

### 12.2. Quy trình cấp quyền mới

1. Người quản lý gửi yêu cầu cấp quyền.
2. Chủ sở hữu dữ liệu xác nhận người dùng, chi nhánh và thời hạn.
3. Nhóm quản trị cập nhật UserBranchAccess ở nguồn chuẩn.
4. Kiểm tra UPN và BranchKey có tồn tại, đúng định dạng.
5. Refresh semantic model hoặc cập nhật nguồn DirectQuery theo cơ chế triển khai.
6. Kiểm thử bằng tài khoản người dùng hoặc mô phỏng UPN.
7. Ghi nhận người phê duyệt, thời điểm và phạm vi quyền đã cấp.

Không cấp quyền chỉ dựa trên tên hiển thị vì có thể có nhiều người trùng tên.

### 12.3. Thay đổi chi nhánh phụ trách

Khi người dùng chuyển từ HN01 sang HCM01:

- Thu hồi hoặc kết thúc hiệu lực dòng HN01.
- Thêm dòng HCM01 theo ngày bắt đầu hiệu lực.
- Kiểm tra không còn dòng quyền cũ đang active ngoài ý muốn.
- Refresh semantic model nếu dùng Import.
- Kiểm tra người dùng không còn nhìn thấy HN01 và đã nhìn thấy HCM01.

Nếu cần kiểm toán, giữ lịch sử quyền với ValidFrom, ValidTo, GrantedBy và UpdatedAt thay vì xóa hoàn toàn lịch sử.

### 12.4. Thu hồi khẩn cấp

Khi một người nghỉ việc hoặc mất thẩm quyền:

1. Vô hiệu hóa quyền ở nguồn chuẩn ngay theo quy trình IAM.
2. Thu hồi quyền chia sẻ/app/workspace không còn cần thiết.
3. Refresh semantic model Import hoặc xác nhận dữ liệu quyền DirectQuery đã cập nhật.
4. Kiểm thử tài khoản bị thu hồi không còn truy vấn được dữ liệu.
5. Kiểm tra các nhóm Entra ID và các role khác mà người dùng có thể vẫn là thành viên.
6. Lưu bằng chứng hoàn tất thu hồi.

Không coi việc xóa một dòng UserBranchAccess trong nguồn là đã hoàn tất nếu semantic model Import vẫn đang chứa bản ghi cũ.

### 12.5. Lịch sử và kiểm toán

Nên ghi lại:

| Trường | Câu hỏi kiểm toán |
|---|---|
| UserUPN | Ai được cấp quyền? |
| BranchKey | Được xem chi nhánh nào? |
| ValidFrom/ValidTo | Quyền có hiệu lực khi nào? |
| GrantedBy/ApprovedBy | Ai yêu cầu và ai phê duyệt? |
| UpdatedAt | Khi nào quyền được thay đổi? |
| ChangeReason | Vì sao cấp, đổi hoặc thu hồi? |
| LoadBatchID | Bản cập nhật nào đã vào semantic model? |

Không cần đưa toàn bộ trường kiểm toán lên báo cáo người dùng; lưu ở nguồn quản trị có quyền truy cập phù hợp.

## 13. Xử lý sự cố RLS thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Người dùng không thấy chi nhánh nào | UPN không khớp hoặc không có dòng access active | Kiểm tra USERPRINCIPALNAME và UserBranchAccess |
| Người dùng thấy thiếu chi nhánh | BranchKey sai, dòng quyền inactive hoặc model chưa refresh | Đối chiếu bảng quyền, relationship và thời điểm refresh |
| Người dùng thấy quá nhiều chi nhánh | Thuộc role rộng khác hoặc workspace role cao | Kiểm tra toàn bộ role membership và workspace permission |
| Bảng FactSales đã lọc nhưng FactBudget không lọc | FactBudget không nhận security filter từ DimBranch | Kiểm tra relationship và đường bảo mật đến từng fact |
| Bảng phân quyền có dòng nhưng dimension không lọc | Relationship chỉ truyền filter một chiều hoặc chưa bật security filter both directions | Kiểm tra Cross-filter direction và Apply security filter in both directions |
| Desktop đúng nhưng Service sai | Người dùng chưa được gán role, UPN thực tế khác hoặc quyền workspace khác | Kiểm tra Security trên semantic model và tài khoản thực |
| Quyền thu hồi nhưng người dùng vẫn xem được | Import model chưa refresh hoặc user còn role/quyền khác | Refresh, kiểm tra membership và workspace role |
| Người dùng tạo báo cáo mới thấy dữ liệu khác | Có role khác hoặc semantic model khác với chính sách RLS khác | Kiểm tra lineage, quyền Build, role và model được truy vấn |
| Measure toàn công ty trả số liệu chi nhánh ngoài quyền | Người kiểm thử có workspace role không chịu RLS hoặc đang truy vấn model khác | Kiểm tra bằng tài khoản Viewer/app consumer thật |
| Một bảng phụ không bị lọc | Bảng rời rạc/disconnected hoặc không có security rule | Thiết kế đường lọc hoặc role filter riêng cho bảng đó |

### 13.1. UPN không khớp

Nếu UserBranchAccess chứa `an.nguyen@contoso.com` nhưng `USERPRINCIPALNAME()` trả về giá trị khác, role filter sẽ không giữ dòng nào.

Các nguyên nhân:

- Người dùng đăng nhập bằng UPN khác email liên hệ.
- Người dùng là guest trong tenant.
- UPN đã thay đổi nhưng bảng quyền chưa cập nhật.
- Có khoảng trắng hoặc ký tự không nhìn thấy.
- Bảng quyền đang lưu alias cũ.

Dùng measure chẩn đoán UPN trong môi trường kiểm thử và so sánh với giá trị trong nguồn danh tính. Không sửa bằng cách dùng CONTAINSSTRING hoặc so khớp một phần UPN; điều đó có thể cấp nhầm quyền cho người dùng có chuỗi gần giống.

### 13.2. Người dùng thấy quá nhiều dữ liệu

Thực hiện theo thứ tự:

1. Kiểm tra người dùng có là Admin, Member hoặc Contributor trong workspace không.
2. Kiểm tra người dùng có thuộc nhiều role RLS không.
3. Kiểm tra có role nào cho phép toàn bộ dữ liệu không.
4. Kiểm tra bảng UserBranchAccess có dòng trùng hoặc quyền cũ đang active không.
5. Kiểm tra tất cả fact có nhận filter bảo mật không.
6. Kiểm tra báo cáo có đang dùng semantic model khác không.
7. Kiểm thử lại bằng người dùng thực có quyền Viewer.

Không chỉ xem một biểu đồ doanh thu. Hãy thử mọi trang, tooltip, drillthrough, bảng chi tiết và measure sử dụng các fact khác.

### 13.3. Người dùng không thấy dữ liệu sau khi được cấp quyền

Kiểm tra:

- Dòng access có UPN chính xác không?
- BranchKey có tồn tại trong DimBranch không?
- IsActive có TRUE không?
- ValidFrom/ValidTo có hiệu lực tại thời điểm hiện tại không?
- Semantic model Import đã refresh sau khi thay đổi quyền chưa?
- Relationship UserBranchAccess–DimBranch có truyền security đúng không?
- Relationship DimBranch đến fact có active không?
- Người dùng đã được gán vào role trong Service chưa?

Nếu tất cả đều đúng, kiểm tra filter khác từ slicer, report/page filter và các điều kiện trong measure.


## 14. Bài tập thực hành độc lập

Một doanh nghiệp có ba chi nhánh và muốn triển khai RLS động cho báo cáo doanh thu. Model gồm DimBranch, UserBranchAccess và FactSales.

### 14.1. Dữ liệu đầu vào

**DimBranch**

| BranchKey | BranchName |
|---|---|
| HN01 | Hà Nội |
| HCM01 | TP Hồ Chí Minh |
| DN01 | Đà Nẵng |

**FactSales**

| OrderID | BranchKey | NetSales (triệu VND) |
|---|---|---:|
| O001 | HN01 | 120 |
| O002 | DN01 | 80 |
| O003 | HCM01 | 200 |

**UserBranchAccess**

| UserUPN | BranchKey | IsActive |
|---|---|---|
| an.nguyen@contoso.com | HN01 | TRUE |
| an.nguyen@contoso.com | DN01 | TRUE |
| binh.tran@contoso.com | HCM01 | TRUE |
| chi.le@contoso.com | DN01 | TRUE |

### 14.2. Yêu cầu

1. Xác định grain và khóa của từng bảng.
2. Thiết kế relationship giữa UserBranchAccess, DimBranch và FactSales.
3. Tạo role RLS_Branch_Dynamic lọc UserBranchAccess theo USERPRINCIPALNAME và IsActive.
4. Bật truyền security hai chiều trên relationship giữa UserBranchAccess và DimBranch.
5. Kiểm thử bằng View as với An, Bình, Chi và một UPN không có quyền.
6. Publish semantic model và gán nhóm người dùng vào role trong Service.
7. Xác định workspace role phù hợp cho người chỉ xem báo cáo.
8. Giải thích điều gì xảy ra nếu một người đồng thời thuộc role HN01 và role DN01.
9. Mô phỏng thay đổi quyền của An từ HN01/DN01 sang HCM01.
10. Nêu các bước cần làm để quyền thu hồi có hiệu lực trong semantic model Import.

### 14.3. Kết quả tự đối chiếu

- Tổng doanh thu nguồn = 400 triệu VND.
- An thấy HN01 + DN01 = 120 + 80 = 200 triệu VND.
- Bình thấy HCM01 = 200 triệu VND.
- Chi thấy DN01 = 80 triệu VND.
- UPN không có dòng phân quyền active không thấy dòng FactSales.
- Nếu An chỉ còn quyền HCM01 sau khi cập nhật và refresh, doanh thu được xem là 200 triệu VND từ HCM01.
- Người chỉ xem báo cáo nên truy cập qua app hoặc workspace Viewer để RLS được áp dụng; không cấp Contributor chỉ để họ mở báo cáo.

## 15. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | DimBranch có BranchKey duy nhất | Mỗi chi nhánh có đúng một dòng dimension |
| **AC-02** | UserBranchAccess có nhiều chi nhánh cho một UPN | Mỗi dòng là một cặp user–branch hợp lệ |
| **AC-03** | UserBranchAccess có cặp UPN–BranchKey trùng | Phát hiện duplicate theo grain đã định nghĩa |
| **AC-04** | BranchKey trong bảng quyền không tồn tại ở DimBranch | Được đưa vào danh sách lỗi tham chiếu |
| **AC-05** | UPN có khoảng trắng hoặc khác chữ hoa/thường | Chuẩn hóa và so khớp theo quy ước |
| **AC-06** | Role động dùng USERPRINCIPALNAME | Chỉ giữ dòng quyền của người đang đăng nhập |
| **AC-07** | IsActive = FALSE | Dòng quyền không được áp dụng |
| **AC-08** | ValidFrom nằm trong tương lai | Chưa cấp quyền trước ngày hiệu lực |
| **AC-09** | ValidTo đã qua | Quyền hết hạn không còn hiệu lực |
| **AC-10** | UserBranchAccess–DimBranch chỉ lọc một chiều | Phát hiện security filter không truyền ngược |
| **AC-11** | Bật Both và Apply security filter in both directions | Quyền từ bảng access lọc được DimBranch |
| **AC-12** | DimBranch lọc FactSales | Chỉ còn dòng bán hàng của chi nhánh được cấp |
| **AC-13** | DimBranch lọc FactBudget | Ngân sách cũng nằm trong phạm vi chi nhánh |
| **AC-14** | Người dùng được cấp một chi nhánh | Chỉ thấy chi nhánh đó |
| **AC-15** | Người dùng được cấp nhiều chi nhánh | Thấy hợp các chi nhánh được cấp |
| **AC-16** | Người dùng đã thuộc role động nhưng UPN không có dòng quyền active | Không thấy dòng fact được bảo vệ |
| **AC-17** | Người dùng thuộc hai role tĩnh | Thấy hợp các dòng do hai role cho phép |
| **AC-18** | Người dùng thuộc role toàn quyền và role hạn chế | Nhận diện quyền hợp có thể mở rộng thành toàn bộ dữ liệu |
| **AC-19** | Workspace Viewer truy vấn báo cáo | RLS được áp dụng |
| **AC-20** | Workspace Admin/Member/Contributor truy vấn | Xác nhận các role này không chịu RLS như Viewer |
| **AC-21** | Người dùng chỉ có Build permission | RLS vẫn áp dụng nếu họ thuộc role và không có workspace role vượt quyền |
| **AC-22** | Người dùng xem qua Power BI app | RLS áp dụng theo role semantic model |
| **AC-23** | Import model sau khi thêm quyền | Quyền mới chỉ xuất hiện sau refresh thành công |
| **AC-24** | Import model sau khi thu hồi quyền | Quyền cũ không còn sau refresh và kiểm thử |
| **AC-25** | DirectQuery với bảng quyền thay đổi | Kiểm tra dữ liệu nguồn, cache và thời điểm hiệu lực |
| **AC-26** | Measure dùng REMOVEFILTERS(DimBranch) | Không vượt qua được RLS |
| **AC-27** | Bảng fact không có relationship đến DimBranch | Phát hiện đường dữ liệu chưa được bảo vệ |
| **AC-28** | Người dùng đổi UPN hoặc là guest | So khớp với UPN thực tế mà Power BI trả về |
| **AC-29** | RLS được kiểm thử bằng View as | Kết quả đúng cho từng UPN mẫu |
| **AC-30** | RLS được kiểm thử trong Service | Kết quả đúng với người dùng thật và workspace role thực tế |
| **AC-31** | Thu hồi quyền khẩn cấp | Quyền bị thu hồi ở nguồn, model và đường chia sẻ |
| **AC-32** | Drillthrough, tooltip, export và trang chi tiết | Không có dữ liệu ngoài phạm vi RLS |
| **AC-33** | UserBranchAccess bị ẩn khỏi Report view | Xác nhận Hide không thay thế RLS |
| **AC-34** | Tổng doanh thu theo từng người dùng | Khớp với các chi nhánh được cấp |
| **AC-35** | Tất cả chi nhánh cộng lại | Khớp tổng nguồn 400 triệu VND |

Mỗi ca kiểm thử cần lưu model version, UPN mô phỏng/thực, role, workspace role, các BranchKey được phép, số dòng kỳ vọng, kết quả thực tế và PASS/FAIL. Kiểm thử ít nhất một người có một chi nhánh, một người có nhiều chi nhánh, một người không có quyền và một người thuộc nhiều role.

## 16. Checklist trước khi phát hành và ghi nhớ

### 16.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Identity** | UPN lấy từ đúng tenant và khớp nguồn danh tính |
| **Access table** | Một dòng cho mỗi cặp user–branch theo grain đã chọn |
| **Branch key** | Khóa tồn tại, duy nhất ở dimension và đồng nhất kiểu dữ liệu |
| **Approval** | Có chủ sở hữu và quy trình phê duyệt quyền |
| **Role expression** | Lọc đúng UPN, IsActive và thời hạn nếu có |
| **Relationship** | UserBranchAccess truyền security đến DimBranch |
| **Security direction** | Bật Apply security filter in both directions đúng nơi cần |
| **Fact coverage** | Tất cả fact nhạy cảm nhận filter từ dimension |
| **Role membership** | Người tiêu thụ được gán role phù hợp |
| **Multiple roles** | Đã kiểm tra quy tắc union/OR |
| **Workspace role** | Người chỉ xem dùng Viewer/app, không bị cấp Contributor ngoài ý muốn |
| **Build permission** | Chỉ cấp khi cần, vẫn kiểm tra RLS |
| **Refresh** | Thay đổi access table đã được nạp vào model |
| **RLS validation** | Kiểm tra View as và tài khoản thực trong Service |
| **Revocation** | Có SLA và quy trình thu hồi khẩn cấp |
| **Audit trail** | Lưu người phê duyệt, thời hạn và lịch sử thay đổi |
| **Other data paths** | Kiểm tra fact rời rạc, model khác và nguồn dữ liệu bản sao |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 16.2. Ghi nhớ

RLS giới hạn dòng dữ liệu được truy vấn trong semantic model. Với phân quyền theo chi nhánh, cách thiết kế linh hoạt là dùng bảng UserBranchAccess có một dòng cho mỗi cặp UserUPN–BranchKey, lọc bảng này bằng USERPRINCIPALNAME(), sau đó truyền security filter qua relationship đến DimBranch và các fact.

Relationship từ bảng access phía many về dimension phía one cần được cấu hình để truyền security hai chiều; các fact nhạy cảm phải nhận filter từ dimension. Trong Power BI Service, cần gán người tiêu thụ vào role, quản lý workspace role cẩn thận và refresh bảng quyền theo đúng SLA. Workspace Admin, Member và Contributor không chịu RLS như Viewer; người dùng thuộc nhiều role nhận hợp các dòng được cho phép.

Không dùng slicer, filter visual, ẩn trang hoặc ẩn bảng làm cơ chế bảo mật. Kiểm thử cả người có một chi nhánh, nhiều chi nhánh, không có quyền, quyền hết hạn, nhiều role và các đường dữ liệu phụ. Quyền chỉ được coi là triển khai đúng khi người dùng nhìn thấy đúng phạm vi được phê duyệt và không thể truy vấn dữ liệu ngoài phạm vi đó.

**Chỉ phát hành báo cáo khi RLS, relationship, role membership, workspace permission và quy trình thu hồi quyền đã được kiểm tra cùng nhau.**

