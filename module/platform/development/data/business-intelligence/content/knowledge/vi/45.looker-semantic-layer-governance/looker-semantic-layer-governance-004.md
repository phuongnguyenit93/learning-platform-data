# Kiểm thử quyền bằng người dùng đại diện và trường hợp thiếu thuộc tính

Một doanh nghiệp dùng Looker để cung cấp dữ liệu bán hàng cho nhiều nhóm. Nhân viên kinh doanh chỉ được xem khu vực mình phụ trách; quản lý tài chính được xem thêm biên lợi nhuận; người dùng thông thường không được truy cập trường lương. Nhóm BI đã cấu hình role, user attribute, access_filter và access grant, nhưng vẫn cần xác minh các quy tắc đó hoạt động đúng với từng kiểu tài khoản. Nếu chỉ thử bằng tài khoản Admin, lỗi thiếu thuộc tính, quyền kế thừa từ nhiều nhóm hoặc quyền mở rộng ngoài dự kiến có thể không được phát hiện.

Trong chương **Quản trị lớp ngữ nghĩa Looker** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn kiểm thử quyền bằng các người dùng đại diện và các trường hợp thuộc tính bị thiếu hoặc xung đột. Người học sẽ phân biệt quyền sử dụng tính năng với quyền truy cập model, kiểm tra role và group, xác minh user attribute được kế thừa như thế nào, thử row-level restriction bằng access_filter, thử quyền xem Explore/field bằng access_grant và required_access_grants, rồi ghi nhận kết quả cho từng vai trò. Bài học nhấn mạnh kiểm thử cả trường hợp được phép và bị từ chối, bao gồm user attribute không có giá trị, sai giá trị, bị ghi đè bởi người dùng hoặc được kế thừa từ nhiều nhóm.

> **Nguyên tắc:** Không kết luận một chính sách quyền là đúng chỉ vì tài khoản Admin nhìn thấy dữ liệu mong đợi. Hãy kiểm tra bằng tài khoản có quyền tối thiểu, tài khoản có quyền mở rộng, tài khoản không có thuộc tính và tài khoản thuộc nhiều nhóm; mỗi trường hợp phải có kết quả cho phép/từ chối được dự kiến trước.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt xác thực, quyền tính năng, quyền model, quyền nội dung và giới hạn dữ liệu.
2. Giải thích role, permission set và model set trong Looker.
3. Xác định quyền hiệu lực khi người dùng nhận nhiều role hoặc thuộc nhiều group.
4. Kiểm tra giá trị user attribute ở cấp người dùng, group và default.
5. Kiểm tra thứ tự ưu tiên khi user attribute có nhiều giá trị ứng viên.
6. Dùng access_filter để xác minh row-level access trong từng Explore.
7. Dùng access_grant và required_access_grants để giới hạn Explore, join, view hoặc field.
8. Phân biệt hành vi khi user attribute thiếu, sai, trống hoặc không khớp.
9. Xây dựng ma trận người dùng đại diện và ca kiểm thử dương/âm.
10. Ghi bằng chứng, xử lý lỗi quyền và kiểm tra lại sau khi thay đổi LookML hoặc cấu hình Admin.

## 2. Phạm vi kiểm thử và dữ liệu mẫu

Giả sử Looker có một Explore tên orders, dựa trên bảng giao dịch bán hàng. Mỗi dòng là một đơn hàng:

| order_id | sales_region | department | net_sales | gross_margin |
|---|---|---|---:|---:|
| O1001 | HCM | Retail | 100.000 | 20.000 |
| O1002 | HCM | Retail | 50.000 | 10.000 |
| O1003 | Hanoi | Retail | 80.000 | 16.000 |
| O1004 | Danang | Retail | 70.000 | 14.000 |

Tổng doanh thu toàn bộ dữ liệu là 300.000 VND. Theo khu vực:

| Khu vực | Số đơn | Doanh thu |
|---|---:|---:|
| HCM | 2 | 150.000 |
| Hanoi | 1 | 80.000 |
| Danang | 1 | 70.000 |

Chính sách mục tiêu:

- Nhân viên bán hàng chỉ xem các dòng thuộc sales_region được cấp.
- Quản lý vùng có thể được cấp một hoặc nhiều khu vực.
- Chỉ người có department là Finance hoặc Executive mới xem được gross_margin.
- Người không có sales_region không được truy vấn Explore bị giới hạn bằng access_filter.
- Người không có quyền tài chính không nhìn thấy gross_margin trong field picker và không lấy được trường này qua Look, dashboard hoặc truy vấn đã lưu.

Đây là dữ liệu minh họa. Trong môi trường thật, phải dùng mã vùng, tên nhóm, user attribute và định nghĩa KPI đã được tổ chức phê duyệt.

## 3. Phân biệt các lớp quyền trong Looker

Không phải mọi lỗi “không thấy dữ liệu” đều đến từ cùng một lớp bảo mật.

| Lớp | Câu hỏi | Cơ chế thường dùng |
|---|---|---|
| Xác thực | Người dùng có đăng nhập được không? | SAML, OIDC, LDAP hoặc phương thức xác thực của instance |
| Quyền tính năng | Người dùng được làm gì trong Looker? | Permission set trong role |
| Quyền model | Người dùng được dùng model nào? | Model set trong role |
| Quyền nội dung | Người dùng xem hoặc sửa folder/Look/dashboard nào? | Quyền trên folder và nội dung |
| Giới hạn hàng | Người dùng được xem những dòng dữ liệu nào? | access_filter và user attributes |
| Quyền cấu trúc LookML | Người dùng được thấy Explore, join, view hoặc field nào? | access_grant và required_access_grants |
| Quyền database | Tài khoản kết nối được đọc bảng/cột nào ở nguồn? | Database grants, row-level policy hoặc kết nối theo người dùng |

Kiểm thử phải tách các lớp. Ví dụ người dùng không mở được Explore có thể thiếu quyền explore, không có model access, không có quyền nội dung hoặc bị access grant chặn. Cần xác định đúng lớp trước khi sửa.

### 3.1. Role, permission set và model set

Một role được tạo từ:

- **Permission set:** tập hợp hành động người dùng được phép thực hiện, ví dụ xem dữ liệu hoặc phát triển LookML.
- **Model set:** danh sách model mà quyền trong role áp dụng.

Người dùng có thể nhận role trực tiếp và kế thừa role từ group. Khi có nhiều role, quyền hiệu lực được kết hợp từ các role đó. Vì vậy, kiểm thử phải xem toàn bộ role người dùng nhận được, không chỉ role chính đang được nhóm BI xem xét.

Ví dụ:

| Role | Permission set | Model set |
|---|---|---|
| Sales Viewer | Quyền xem và Explore theo chính sách | Sales Model |
| Finance Analyst | Quyền Explore và xem nội dung tài chính | Finance Model |
| LookML Developer | Quyền phát triển model | Các model được cấp |

Nếu một nhân viên bán hàng vô tình nhận thêm role Finance Analyst qua một group khác, người đó có thể được cấp thêm quyền ngoài ý muốn. Hãy kiểm tra cả direct role và inherited role.

### 3.2. Quyền model không thay thế giới hạn dữ liệu

Model set giới hạn model mà người dùng có thể truy cập. Nó không tự động giới hạn người dùng chỉ xem HCM hoặc Hanoi trong cùng một model. Với giới hạn theo hàng, cần chính sách như access_filter hoặc kiểm soát ở database.

### 3.3. Quyền nội dung không thay thế quyền dữ liệu

Quyền xem một dashboard không có nghĩa người dùng được phép xem mọi field được dashboard sử dụng. Ngược lại, quyền Explore cũng không tự động cấp quyền xem mọi folder. Kiểm tra quyền nội dung và quyền dữ liệu riêng biệt.

## 4. User attribute và cách Looker xác định giá trị hiệu lực

User attribute là giá trị gắn với người dùng, thường được quản trị viên thiết lập ở cấp user hoặc group. LookML có thể sử dụng giá trị này để giới hạn hàng hoặc cấp quyền truy cập cấu trúc.

Ví dụ các thuộc tính:

| User attribute | Kiểu dữ liệu | Mục đích |
|---|---|---|
| sales_region | String Filter (advanced) | Danh sách vùng người dùng được xem |
| department | String | Phòng ban của người dùng |
| can_view_margin | String hoặc Yes/No theo quy ước | Cấp quyền xem chỉ số biên lợi nhuận |
| employee_id | String/Number | Ánh xạ tới hồ sơ nhân viên |

### 4.1. Thứ tự tìm giá trị user attribute

Looker xác định giá trị theo thứ tự:

1. Giá trị được gán trực tiếp cho user.
2. Giá trị được gán cho các group mà user tham gia.
3. Giá trị mặc định của user attribute nếu được cấu hình.

Nếu user có giá trị trực tiếp, giá trị đó ghi đè giá trị group. Nếu nhiều group cùng gán một attribute, thứ tự ưu tiên của các group được quản trị viên cấu hình; group có ưu tiên cao hơn sẽ thắng.

### 4.2. Ví dụ xung đột giữa nhiều group

Giả sử một nhân viên thuộc hai group:

| Group | sales_region |
|---|---|
| Sales HCM | HCM |
| Regional Managers | HCM,Hanoi |

Nếu Regional Managers được đặt ưu tiên cao hơn Sales HCM, user có thể nhận giá trị HCM,Hanoi. Nếu thứ tự group đảo lại, user có thể chỉ nhận HCM.

Nếu user được gán trực tiếp HCM, giá trị trực tiếp này sẽ ghi đè các giá trị từ group.

Khi kiểm thử, ghi lại giá trị hiệu lực, nguồn cấp giá trị và thứ tự group. Không suy luận chỉ từ danh sách group mà người dùng tham gia.

### 4.3. Trường hợp thiếu thuộc tính

Một attribute chỉ thực sự thiếu khi không có:

- Giá trị trực tiếp ở user.
- Giá trị kế thừa từ bất kỳ group nào.
- Default value được cấu hình.

Giá trị trống hoặc chưa gán không đồng nghĩa với wildcard. Với access_filter, thiếu giá trị được tham chiếu sẽ gây lỗi khi truy cập Explore; với access_grant, người dùng không có giá trị khớp sẽ không được cấp grant.

## 5. Kiểm thử access_filter cho giới hạn hàng

access_filter áp dụng bộ lọc theo user attribute vào truy vấn của một Explore. Đây là cơ chế row-level restriction ở cấp Explore.

### 5.1. Khai báo access_filter

Ví dụ giới hạn dữ liệu theo vùng:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.sales_region
    user_attribute: sales_region
  }
}
~~~

Lưu ý:

- field phải là tên đầy đủ gồm view và field, ví dụ orders.sales_region.
- Mỗi Explore cần có access_filter riêng nếu Explore đó cần cùng chính sách.
- Không giả định access_filter ở một Explore tự áp dụng cho tất cả Explore khác.
- User attribute dùng cho access_filter phải được cấu hình với User Access là None hoặc View; không để người dùng tự chỉnh sửa giá trị bảo mật này.

### 5.2. Kết quả mong đợi

Với dữ liệu mẫu:

| Người dùng | sales_region hiệu lực | Số đơn nhìn thấy | Doanh thu nhìn thấy |
|---|---|---:|---:|
| Sales HCM | HCM | 2 | 150.000 |
| Sales Hanoi | Hanoi | 1 | 80.000 |
| Regional Manager | HCM,Hanoi | 3 | 230.000 |

Thử cả Explore, Look đã lưu, dashboard tile, filter suggestions và lịch gửi dữ liệu nếu có. Kết quả phải tuân theo cùng giới hạn người dùng.

### 5.3. Trường hợp thiếu sales_region

Nếu user không có giá trị sales_region từ user, group hoặc default, Looker báo lỗi khi user mở Explore có access_filter. Điều này áp dụng cả cho người có Admin role.

Không diễn giải lỗi này thành “không có dòng nào khớp”. Đây là lỗi cấu hình/thiếu thuộc tính, cần được xử lý trước khi người dùng truy vấn.

Để một tài khoản kiểm thử Admin xem mọi giá trị của trường string, có thể cấu hình user attribute kiểu String Filter (advanced) với giá trị wildcard %, NULL theo hướng dẫn của Looker. Với trường số, tài liệu Looker nêu biểu thức bao phủ các giá trị nhỏ hơn 0, lớn hơn hoặc bằng 0 và NULL. Chỉ dùng giá trị bao phủ toàn bộ dữ liệu cho tài khoản kiểm thử có thẩm quyền; không gán wildcard cho người dùng nghiệp vụ thông thường.

### 5.4. Kiểm tra mọi Explore liên quan

Nếu model có orders, returns và customer_activity, phải xác minh mỗi Explore cần giới hạn đều có access_filter tương ứng. Quên thêm filter vào một Explore có thể khiến dữ liệu ở Explore đó không bị giới hạn, dù Explore chính đã an toàn.

## 6. Kiểm thử access_grant và required_access_grants

access_grant kiểm soát quyền nhìn thấy cấu trúc LookML như Explore, join, view hoặc field. Nó không tự lọc từng dòng dữ liệu.

### 6.1. Khai báo access_grant

Ví dụ chỉ Finance và Executive được cấp quyền xem dữ liệu tài chính:

~~~lookml
access_grant: can_view_financial_data {
  user_attribute: department
  allowed_values: ["Finance", "Executive"]
}
~~~

Gắn quyền vào field:

~~~lookml
view: orders {
  dimension: gross_margin {
    type: number
    sql: ${TABLE}.gross_margin ;;
    required_access_grants: [can_view_financial_data]
  }
}
~~~

Người có department bằng Finance hoặc Executive mới thấy field gross_margin. Người có giá trị Sales hoặc không có giá trị khớp sẽ không được cấp grant.

### 6.2. Gắn quyền vào Explore

~~~lookml
explore: finance {
  required_access_grants: [can_view_financial_data]
}
~~~

Nếu user không có grant bắt buộc, Explore sẽ không xuất hiện trong menu Explore và người dùng không truy cập được Looks hoặc dashboard tiles dựa trên Explore đó.

### 6.3. Gắn nhiều grant

~~~lookml
access_grant: can_view_financial_data {
  user_attribute: department
  allowed_values: ["Finance", "Executive"]
}

access_grant: can_view_payroll {
  user_attribute: view_payroll
  allowed_values: ["yes"]
}

view: payroll {
  required_access_grants: [can_view_financial_data, can_view_payroll]
}
~~~

Khi một cấu trúc yêu cầu nhiều access grant, user phải có tất cả grant được liệt kê. Bên trong từng grant, một giá trị trong allowed_values là đủ để thỏa grant đó.

### 6.4. Kiểm thử giá trị chính xác

allowed_values so khớp chính xác với giá trị user attribute. Không coi wildcard hoặc biểu thức filter là mẫu khớp trong access_grant.

Ví dụ:

- User attribute department = Finance khớp allowed_values Finance hoặc Executive.
- User attribute department = Sales không khớp.
- User attribute kiểu advanced có giá trị ghép Finance,Executive không tự động khớp một trong hai giá trị riêng nếu toàn bộ chuỗi không bằng một allowed value.
- Giá trị Fin% không tự động khớp Finance.

User attribute dùng với access_grant không được để User Access là Edit. Looker yêu cầu thuộc tính dùng cho access grant có User Access là None hoặc View.

### 6.5. Hành vi khi thiếu quyền

Hành vi phụ thuộc cấu trúc được bảo vệ:

| Cấu trúc bị bảo vệ | Khi user không có grant |
|---|---|
| Explore | Explore không hiển thị trong menu và không truy cập được |
| Join | Các field từ join bị giới hạn không xuất hiện trong field picker |
| View | Các field trong view bị giới hạn không được cung cấp |
| Field | Field không xuất hiện trong field picker; Look đã lưu có thể cảnh báo và bỏ qua field đó |

Dashboard tile có thể không hiển thị cùng cảnh báo như Explore/Look. Vì vậy, phải kiểm tra trực tiếp dashboard và số liệu mà người dùng nhận được, không chỉ kiểm tra field picker.

## 7. Xây dựng bộ người dùng đại diện

Không cần tạo một tài khoản cho từng nhân viên. Chọn các tài khoản kiểm thử đại diện cho từng tổ hợp quyền và từng trường hợp biên.

| Mã test | Vai trò đại diện | sales_region | department | view_payroll | Mục đích |
|---|---|---|---|---|---|
| U01 | Nhân viên Sales HCM | HCM | Sales | no | Chỉ xem HCM, không thấy margin |
| U02 | Nhân viên Sales Hanoi | Hanoi | Sales | no | Chỉ xem Hanoi, không thấy margin |
| U03 | Quản lý vùng | HCM,Hanoi | Sales | no | Xem đúng hai vùng được cấp |
| U04 | Finance Analyst | %, NULL | Finance | yes | Xem mọi vùng và field tài chính theo chính sách |
| U05 | User thiếu sales_region | Không gán | Sales | no | Xác nhận access_filter báo lỗi thiếu thuộc tính |
| U06 | User thiếu department | HCM | Không gán | no | Xác nhận không có access grant tài chính |
| U07 | User thuộc hai group xung đột | Giá trị từ group theo thứ tự ưu tiên | Sales | no | Kiểm tra group precedence |
| U08 | User có giá trị trực tiếp | HCM | Finance | yes | Xác nhận giá trị user ghi đè group |
| U09 | User không có model access | HCM | Sales | no | Xác nhận role/model set chặn quyền model |

U04 là tài khoản kiểm thử có quyền xem toàn vùng; không dùng tài khoản này làm bằng chứng rằng access_filter hoạt động cho nhân viên thông thường. Admin cũng cần có giá trị cho mọi user attribute được tham chiếu bởi access_filter.

## 8. Quy trình kiểm thử từng người dùng

### 8.1. Chuẩn bị

1. Chọn một tài khoản đại diện và xác nhận tài khoản không có role ngoài kịch bản.
2. Ghi lại direct roles, inherited roles, groups, permission sets và model sets.
3. Kiểm tra user attribute hiệu lực, nguồn giá trị và default.
4. Ghi rõ user attribute nào bị thiếu hoặc có giá trị không khớp.
5. Chọn một Explore và một dashboard có dùng các field liên quan.
6. Ghi lại kết quả dự kiến trước khi chạy.

### 8.2. Thử truy cập model và Explore

- Đăng nhập bằng tài khoản kiểm thử.
- Xác nhận model xuất hiện trong phạm vi được cấp.
- Mở Explore được phép.
- Thử mở Explore bị access grant chặn.
- Thử truy cập URL trực tiếp hoặc Look/dashboard đã lưu nếu đó là luồng người dùng thực tế.

Không chỉ kiểm tra menu. Một mục không hiện trong menu chưa đủ để chứng minh mọi đường truy cập đã bị chặn.

### 8.3. Thử row-level restriction

1. Mở Explore orders.
2. Chọn order_id, sales_region và net_sales.
3. Chạy truy vấn không thêm filter thủ công.
4. Xác nhận kết quả chỉ gồm vùng được cấp.
5. Thử sửa filter trên UI để chọn vùng ngoài quyền.
6. Xem generated SQL hoặc query history nếu cần xác nhận access filter đã được áp dụng.
7. Thử dashboard và scheduled delivery theo vai trò đó.

Người dùng không được mở rộng phạm vi bằng cách xóa hoặc sửa filter bảo mật.

### 8.4. Thử field-level restriction

1. Mở Explore và kiểm tra gross_margin có xuất hiện không.
2. Với Finance, thử đưa gross_margin vào query.
3. Với Sales, xác nhận field không có trong field picker.
4. Mở Look đã lưu có gross_margin bằng tài khoản Sales.
5. Mở dashboard tile sử dụng gross_margin bằng tài khoản Sales.
6. Kiểm tra kết quả, cảnh báo và việc bỏ qua field theo đúng thiết kế.

### 8.5. Thử trường hợp thiếu thuộc tính

Thực hiện riêng cho từng user attribute:

- Thiếu sales_region trong Explore có access_filter: kỳ vọng Looker báo lỗi khi truy vấn Explore.
- Thiếu department trong access_grant: kỳ vọng không được cấp grant và không thấy cấu trúc bị bảo vệ.
- Thiếu view_payroll: user không có đủ mọi grant nên không thấy view payroll.
- Có default value: xác nhận default đang được dùng, không coi đó là ca thiếu thuộc tính thực sự.

Không sửa giá trị user attribute giữa chừng trong một ca kiểm thử mà không ghi lại. Sau khi thay đổi, chạy lại cùng truy vấn để xác nhận kết quả mới.

## 9. Ma trận kết quả kỳ vọng

Với dữ liệu mẫu ở phần 2:

| Test | Kết quả Explore orders | gross_margin | finance Explore |
|---|---|---|---|
| U01 Sales HCM | Chỉ HCM, 150.000 | Không thấy | Không thấy |
| U02 Sales Hanoi | Chỉ Hanoi, 80.000 | Không thấy | Không thấy |
| U03 Regional Manager | HCM + Hanoi, 230.000 | Không thấy | Không thấy |
| U04 Finance Analyst | Theo phạm vi được cấp toàn vùng | Thấy | Thấy nếu có grant |
| U05 Thiếu sales_region | Lỗi thiếu user attribute | Không thấy theo quyền Sales | Không thấy |
| U06 Thiếu department | HCM, 150.000 | Không thấy | Không được cấp |
| U07 Hai group xung đột | Theo giá trị của group ưu tiên cao hơn | Theo department hiệu lực | Theo grant hiệu lực |
| U08 Giá trị user ghi đè group | Chỉ HCM, 150.000 | Thấy nếu department trực tiếp là Finance | Thấy nếu có đủ grant |
| U09 Thiếu model access | Không truy cập được model/Explore | Không truy cập | Không truy cập |

Ma trận này là kết quả mong đợi, không phải kết quả tự động từ hệ thống. Người kiểm thử phải chạy bằng các tài khoản tương ứng và lưu bằng chứng thực tế.

## 10. Kiểm tra giá trị user attribute và group precedence

Khi một người dùng nhận kết quả không mong đợi, kiểm tra nguồn giá trị theo thứ tự:

1. Giá trị gán trực tiếp cho user.
2. Các giá trị được gán từ group và thứ tự ưu tiên group.
3. Default value của user attribute.
4. Trạng thái unset nếu không có bất kỳ giá trị nào.

Trong Admin > Users > User Attributes, xem User Values và Group Values. Với quyền API phù hợp, endpoint lấy user attribute values có thể dùng để kiểm tra giá trị hiệu lực; tham số include_unset=true giúp nhận diện attribute không có giá trị. Không ghi giá trị bí mật vào log kiểm thử hoặc tài liệu chia sẻ.

### 10.1. Giá trị trực tiếp ghi đè group

Nếu U08 thuộc Sales HCM và Finance nhưng được gán trực tiếp sales_region = HCM, kết quả phải theo giá trị trực tiếp HCM, dù group khác cấp HCM,Hanoi.

### 10.2. Nhiều group cùng cấp giá trị

Nếu U07 thuộc hai group cùng gán sales_region, kiểm tra thứ tự ưu tiên group trong cấu hình User Attributes. Chỉ đổi thứ tự group khi có phê duyệt vì thay đổi có thể ảnh hưởng tất cả thành viên của các group đó.

### 10.3. Default value che giấu trường hợp thiếu

Nếu user attribute có default value, user không được gán trực tiếp hoặc qua group vẫn có thể nhận giá trị mặc định. Khi kiểm thử missing attribute, phải xác nhận không có default; nếu không, ca kiểm thử thực tế là được cấp qua default.

## 11. Kiểm soát chất lượng chính sách quyền

### 11.1. Không dùng hidden để bảo vệ dữ liệu

hidden: yes giúp giao diện field picker gọn hơn; nó không phải cơ chế bảo mật. Nếu field nhạy cảm phải bị chặn, dùng required_access_grants ở field/view/Explore phù hợp và kiểm thử cả truy vấn đã lưu.

### 11.2. Không cho người dùng tự sửa thuộc tính dùng để cấp quyền

User attribute được tham chiếu bởi access_filter hoặc access_grant không nên để người dùng tự chỉnh sửa. Nếu người dùng có thể tự đổi sales_region hoặc department, họ có thể mở rộng phạm vi truy cập ngoài chính sách.

### 11.3. Kiểm tra mọi Explore và cấu trúc được tái sử dụng

access_filter gắn với từng Explore. Access grant gắn ở Explore không tự bảo vệ mọi lần sử dụng view/join/field đó trong Explore khác. Với cấu trúc tái sử dụng, xác định cấp bảo vệ phù hợp và áp dụng required_access_grants ở nơi cần thiết.

### 11.4. Kiểm tra wildcard và allowed_values

- Wildcard trong advanced user attribute có thể mở rộng access_filter tới toàn bộ dữ liệu.
- Không dùng wildcard hoặc biểu thức khoảng cho access_grant; allowed_values yêu cầu khớp chính xác.
- Không gán wildcard cho người dùng thường để xử lý lỗi thiếu thuộc tính.
- Kiểm tra kiểu dữ liệu của user attribute khớp với field được lọc.

### 11.5. Kiểm tra quyền ở database

Looker access_filter và access_grant là lớp chính sách trong Looker. Với dữ liệu nhạy cảm hoặc yêu cầu tuân thủ cao, nên có thêm kiểm soát ở warehouse/database. Kiểm tra tài khoản kết nối và row-level security tại nguồn để bảo đảm dữ liệu vẫn được bảo vệ nếu truy vấn được chạy ngoài Looker.

## 12. Ghi nhận lỗi và xử lý sai lệch

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Sales thấy doanh thu toàn vùng | Thiếu access_filter ở Explore hoặc user attribute có wildcard | Kiểm tra mọi Explore, giá trị attribute và SQL |
| Sales không mở được Explore dù role đúng | Thiếu giá trị user attribute của access_filter | Gán giá trị đúng cho user/group hoặc default theo chính sách |
| Admin gặp lỗi access_filter | Admin chưa có giá trị filter attribute | Gán giá trị bao phủ toàn bộ cho tài khoản Admin theo quy tắc an toàn |
| Finance không thấy gross_margin | department không khớp allowed_values hoặc thiếu grant | Kiểm tra giá trị chính xác và required_access_grants |
| User Sales thấy field tài chính | Field không có required_access_grants hoặc user nhận role/attribute mở rộng | Kiểm tra LookML và toàn bộ role/group/attribute |
| Một user thấy nhiều vùng hơn dự kiến | Giá trị user trực tiếp ghi đè group hoặc group ưu tiên quá rộng | Kiểm tra nguồn giá trị hiệu lực và thứ tự group |
| Một dashboard khác kết quả Explore | Dashboard dùng Explore khác hoặc field bị giới hạn ở cấp khác | Kiểm tra Explore nguồn, LookML và quyền cấu trúc |
| Field biến mất khỏi Look đã lưu | User không có access grant cho field | Kiểm tra cảnh báo, cấu trúc bị giới hạn và thiết kế tile |
| Thay đổi attribute nhưng kết quả chưa đổi | Phiên truy vấn, cache hoặc tài khoản kiểm thử không đúng | Đăng nhập lại/chạy truy vấn mới và xác minh identity |

Mỗi lỗi cần ghi:

- User ID hoặc mã tài khoản kiểm thử.
- Role, group và model set liên quan.
- User attribute hiệu lực, không ghi secret.
- Explore, Look hoặc dashboard đã thử.
- Truy vấn và filter sử dụng.
- Kết quả mong đợi và kết quả thực tế.
- Ảnh chụp hoặc query/SQL evidence theo chính sách.
- Người xử lý, thay đổi đã thực hiện và kết quả retest.

## 13. Bài thực hành có đáp án

Một Looker instance có Explore orders với access_filter theo sales_region. Field gross_margin yêu cầu access grant can_view_financial_data.

Dữ liệu:

| Order ID | sales_region | net_sales | gross_margin |
|---|---|---:|---:|
| O01 | HCM | 100.000 | 20.000 |
| O02 | HCM | 50.000 | 10.000 |
| O03 | Hanoi | 80.000 | 16.000 |
| O04 | Danang | 70.000 | 14.000 |

Chính sách:

- sales_region giới hạn hàng được xem.
- department = Finance hoặc Executive mới được xem gross_margin.
- sales_region và department không được người dùng tự chỉnh sửa.
- U01 có sales_region = HCM, department = Sales.
- U02 không có sales_region từ user/group/default, department = Sales.
- U03 có sales_region = HCM,Hanoi, department = Finance.
- U04 thuộc group Sales HCM và Regional Managers; hai group lần lượt cấp HCM và HCM,Hanoi.

### Yêu cầu

1. U01 được xem những order nào và tổng net_sales là bao nhiêu?
2. U01 có thấy gross_margin không?
3. U02 mở Explore orders sẽ nhận kết quả gì?
4. U03 được xem những vùng nào và có được xem gross_margin không?
5. Nếu U04 có group Regional Managers ưu tiên cao hơn, sales_region hiệu lực là gì?
6. Nếu gán trực tiếp U04 sales_region = HCM, kết quả thay đổi thế nào?
7. Nếu department của U03 bị bỏ trống, U03 có được cấp access grant không?
8. Vì sao không nên cho người dùng tự chỉnh sửa sales_region?

### Đáp án tự đối chiếu

**1. U01:** Chỉ thấy O01 và O02; tổng net_sales = 100.000 + 50.000 = **150.000 VND**.

**2. U01:** Không thấy gross_margin vì department = Sales không nằm trong allowed_values Finance/Executive.

**3. U02:** Looker báo lỗi do thiếu giá trị sales_region được access_filter tham chiếu. Không coi đây là truy vấn trả về 0 dòng.

**4. U03:** Thấy HCM và Hanoi; tổng net_sales = 150.000 + 80.000 = **230.000 VND**. Có thể thấy gross_margin vì department = Finance.

**5. U04:** Giá trị group ưu tiên cao hơn là HCM,Hanoi.

**6. U04 có giá trị trực tiếp:** Giá trị trực tiếp HCM ghi đè group; chỉ thấy O01 và O02, tổng 150.000 VND.

**7. U03 thiếu department:** Không được cấp access grant vì không có giá trị khớp allowed_values.

**8. Không cho tự sửa:** Người dùng có thể đổi vùng sang khu vực ngoài phạm vi được cấp, làm vô hiệu chính sách row-level restriction.

## 14. Checklist trước khi phê duyệt quyền Looker

- [ ] Xác định role, permission set và model set cho từng nhóm người dùng.
- [ ] Kiểm tra tất cả direct role và inherited role.
- [ ] Kiểm tra quyền nội dung riêng với quyền model và quyền dữ liệu.
- [ ] Lập danh sách user attribute được dùng trong LookML.
- [ ] Xác định nguồn giá trị: user, group hay default.
- [ ] Kiểm tra group precedence và giá trị user ghi đè group.
- [ ] Xác nhận user attribute dùng cho access_filter/access_grant không cho người dùng tự sửa.
- [ ] Mỗi Explore cần row-level restriction đều có access_filter.
- [ ] access_filter dùng fully scoped field name.
- [ ] Kiểm thử user thiếu giá trị access_filter, kể cả Admin.
- [ ] Kiểm thử access_grant với giá trị khớp, sai và thiếu.
- [ ] Kiểm tra allowed_values khớp chính xác.
- [ ] Kiểm tra required_access_grants ở Explore, join, view và field.
- [ ] Kiểm thử field picker, Explore, Look, dashboard và scheduled delivery.
- [ ] Kiểm tra hidden không bị dùng nhầm làm cơ chế bảo mật.
- [ ] Kiểm tra generated SQL và số dòng theo từng user đại diện.
- [ ] Có ca kiểm thử quyền tối thiểu và ca kiểm thử quyền mở rộng.
- [ ] Lưu kết quả, bằng chứng, người phê duyệt và lịch kiểm tra lại.

## 15. Tài liệu tham khảo

- [Looker — Access control and permission management](https://docs.cloud.google.com/looker/docs/access-control-and-permission-management)
- [Looker — access_filter](https://docs.cloud.google.com/looker/docs/reference/param-explore-access-filter)
- [Looker — access_grant](https://docs.cloud.google.com/looker/docs/reference/param-model-access-grant)
- [Looker — required_access_grants for Explores](https://docs.cloud.google.com/looker/docs/reference/param-explore-required-access-grants)
- [Looker — required_access_grants for fields](https://docs.cloud.google.com/looker/docs/reference/param-field-required-access-grants)
- [Looker — Admin settings: User attributes](https://docs.cloud.google.com/looker/docs/admin-panel-users-user-attributes)
- [Looker — Admin settings: Roles](https://docs.cloud.google.com/looker/docs/admin-panel-users-roles)

**Kết luận:** Kiểm thử quyền Looker phải bao gồm cả quyền tính năng, model, hàng dữ liệu và cấu trúc LookML. Dùng người dùng đại diện với role và group thực tế; kiểm tra giá trị user attribute hiệu lực, trường hợp nhiều group và trường hợp không có giá trị. access_filter thiếu giá trị sẽ gây lỗi truy vấn, còn access_grant thiếu giá trị khớp sẽ không cấp quyền. Chỉ phê duyệt khi cả trường hợp được phép và bị từ chối đều cho kết quả đúng trên Explore, Look, dashboard và các luồng sử dụng thực tế.
