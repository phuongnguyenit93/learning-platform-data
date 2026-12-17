# Dùng user attribute và access_filter để giới hạn dữ liệu theo đơn vị

## 1. Vì sao cần giới hạn dữ liệu theo đơn vị?

Một doanh nghiệp có thể dùng chung một Explore và dashboard bán hàng cho nhiều chi nhánh, vùng hoặc công ty thành viên. Quản lý miền Bắc cần xem dữ liệu miền Bắc; quản lý khu vực phụ trách cả miền Bắc và miền Nam; bộ phận được cấp quyền toàn doanh nghiệp có thể xem tất cả đơn vị.

Nếu chỉ đặt filter Region trên dashboard, người xem có thể xóa filter hoặc chọn một vùng khác. Filter trên giao diện phục vụ phân tích, không phải cơ chế kiểm soát quyền truy cập theo hàng dữ liệu. Quyền xem phải được áp dụng ở semantic layer để mọi truy vấn từ Explore đều chịu cùng phạm vi được cấp.

Looker hỗ trợ kết hợp **user attribute** với **access_filter** trong LookML để giới hạn các hàng mà người dùng có thể truy vấn. User attribute lưu phạm vi dữ liệu được cấp cho người dùng; access_filter áp dụng giá trị đó lên một dimension trong Explore.

Trong chương **Quản trị lớp ngữ nghĩa Looker** của module **BUSINESS_INTELLIGENCE**, bài này hướng dẫn thiết kế thuộc tính phạm vi, cấu hình access_filter, quản lý người dùng thuộc một hoặc nhiều đơn vị, kiểm thử quyền và duy trì quy trình cấp/thu hồi quyền.

Sau bài học, bạn có thể:

- Giải thích vai trò của user attribute và access_filter.
- Thiết kế user attribute biểu diễn đơn vị dữ liệu được phép xem.
- Áp dụng access_filter vào Explore bằng LookML.
- Hỗ trợ người dùng được cấp một hoặc nhiều đơn vị.
- Phân biệt row-level restriction với quyền truy cập model, Explore và field.
- Nhận diện các đường truy cập dữ liệu cần được bảo vệ đồng bộ.
- Kiểm thử trường hợp thiếu, sai hoặc thay đổi giá trị user attribute.
- Thiết kế quy trình cấp quyền, rà soát và thu hồi quyền theo vòng đời nhân sự.

## 2. Hai thành phần phối hợp với nhau như thế nào?

### 2.1. User attribute

User attribute là thuộc tính gắn với người dùng trong Looker. Quản trị viên có thể gán giá trị cho từng người dùng hoặc thông qua nhóm người dùng; trong một số cách triển khai, hệ thống xác thực có thể cung cấp giá trị qua cơ chế nhúng đã ký.

Ví dụ:

- org_unit_scope = NORTH
- org_unit_scope = NORTH,SOUTH
- org_unit_scope = NORTH,SOUTH,CENTRAL

Thuộc tính này mô tả phạm vi đơn vị được phép xem. Nó không tự lọc dữ liệu nếu chưa được sử dụng trong một cơ chế bảo vệ như access_filter.

### 2.2. Access filter

access_filter là cấu hình trong Explore LookML, kết nối một field với một user attribute. Looker áp dụng giá trị thuộc tính làm điều kiện lọc bắt buộc cho các truy vấn của người dùng trên Explore đó.

Ví dụ:

~~~lookml
explore: orders {
  access_filter: {
    field: orders.org_unit_key
    user_attribute: org_unit_scope
  }
}
~~~

Nếu user attribute của người dùng là NORTH, Explore chỉ trả về hàng có org_unit_key khớp NORTH. Người dùng có thể thêm filter để thu hẹp kết quả, nhưng filter thông thường trên giao diện không thể mở rộng vượt khỏi phạm vi access_filter.

### 2.3. Luồng áp dụng quyền

~~~mermaid
flowchart TD
    A["Danh tính người dùng"] --> B["Nhóm / user attribute"]
    B --> C["org_unit_scope"]
    C --> D["access_filter trong Explore"]
    E["Dimension org_unit_key"] --> D
    D --> F["Điều kiện truy vấn bắt buộc"]
    F --> G["Chỉ trả hàng thuộc đơn vị được cấp"]
    G --> H["Look / Dashboard / Explore"]
~~~

User attribute cung cấp phạm vi; access_filter áp dụng phạm vi đó vào truy vấn. Cả hai phải được cấu hình và kiểm thử đúng.

## 3. Bộ dữ liệu thực hành

Giả sử bảng analytics.orders có một dòng cho mỗi đơn hàng:

| order_id | org_unit_key | org_unit_name | net_revenue (VND) |
|---|---|---|---:|
| O001 | NORTH | Miền Bắc | 100.000.000 |
| O002 | NORTH | Miền Bắc | 50.000.000 |
| O003 | SOUTH | Miền Nam | 80.000.000 |
| O004 | SOUTH | Miền Nam | 20.000.000 |
| O005 | CENTRAL | Miền Trung | 40.000.000 |
| **Tổng** | | | **290.000.000** |

Các số liệu là giả định để thực hành. org_unit_key là mã chuẩn dùng trong hệ thống; org_unit_name là nhãn hiển thị. Mã chuẩn được chọn làm khóa lọc vì ổn định hơn tên đơn vị có thể thay đổi theo thời gian.

### 3.1. Phạm vi của từng người dùng

| Người dùng minh họa | User attribute org_unit_scope | Phạm vi kỳ vọng |
|---|---|---|
| Analyst North | NORTH | Chỉ Miền Bắc |
| Regional Manager | NORTH,SOUTH | Miền Bắc và Miền Nam |
| Corporate Finance | NORTH,SOUTH,CENTRAL | Cả ba đơn vị |

Kết quả kỳ vọng:

| Người dùng | Doanh thu được phép xem |
|---|---:|
| Analyst North | 150.000.000 VND |
| Regional Manager | 250.000.000 VND |
| Corporate Finance | 290.000.000 VND |

## 4. Thiết kế user attribute

Trước khi tạo thuộc tính, cần thống nhất một số quyết định quản trị:

| Thuộc tính thiết kế | Quyết định cần có |
|---|---|
| Tên kỹ thuật | org_unit_scope |
| Label | Đơn vị dữ liệu được phép xem |
| Data type | String nếu khóa đơn vị là chuỗi |
| Giá trị | Mã chuẩn như NORTH, SOUTH, CENTRAL |
| Số giá trị | Một đơn vị hoặc danh sách nhiều đơn vị |
| Nguồn cấp quyền | Nhóm người dùng, quản trị viên hoặc hệ thống danh tính tin cậy |
| Người sở hữu | Data owner phối hợp với Security/IT |
| Quyền tự chỉnh sửa | Người dùng cuối không được tự mở rộng phạm vi |
| Giá trị mặc định | Không dùng giá trị mặc định cấp toàn bộ dữ liệu |
| Rà soát | Theo lịch và khi người dùng đổi đơn vị/vai trò |

### 4.1. Dùng mã đơn vị thay cho tên hiển thị

Nên lọc theo mã ổn định:

- NORTH thay cho Miền Bắc.
- SOUTH thay cho Miền Nam.
- CENTRAL thay cho Miền Trung.

Tên hiển thị có thể được đổi vì tái cấu trúc, chuẩn hóa ngôn ngữ hoặc thay đổi thương hiệu. Mã khóa nên được quản lý trong danh mục đơn vị và có quy tắc duy nhất.

Không dùng chuỗi con như NORTH* hoặc quy ước tên tự do để biểu diễn quyền nếu chưa có cơ chế mapping được kiểm soát. Nếu đơn vị cha được quyền xem nhiều đơn vị con, hãy ánh xạ rõ danh sách khóa con hoặc dùng mô hình phân cấp/phạm vi phù hợp.

### 4.2. Tạo thuộc tính trong Looker

Trong giao diện quản trị Looker, quản trị viên có thể vào **Admin → Users → User Attributes** (tên mục có thể thay đổi theo phiên bản hoặc cấu hình quyền) để tạo thuộc tính.

Các bước:

1. Tạo user attribute có tên org_unit_scope.
2. Đặt label dễ hiểu, ví dụ “Đơn vị dữ liệu được phép xem”.
3. Chọn kiểu dữ liệu String vì org_unit_key là chuỗi.
4. Cấu hình quyền xem/sửa thuộc tính theo chính sách bảo mật; người dùng cuối không được tự sửa giá trị để mở rộng phạm vi.
5. Không đặt default value bao quát mọi đơn vị.
6. Gán giá trị cho người dùng hoặc nhóm theo danh sách đã được chủ sở hữu quyền phê duyệt.
7. Kiểm tra giá trị hiệu lực trên một tài khoản thử nghiệm.

Tên menu và tùy chọn quyền có thể khác giữa các phiên bản Looker. Điều quan trọng là người dùng không có quyền tự sửa phạm vi của chính mình và việc cấp giá trị phải có nguồn phê duyệt, ghi nhận.

## 5. Gán phạm vi cho người dùng và nhóm

Có thể quản lý user attribute theo từng người dùng hoặc theo nhóm. Ví dụ:

| Nhóm | Giá trị được gán |
|---|---|
| Sales_North | NORTH |
| Sales_South | SOUTH |
| Regional_Leadership | NORTH,SOUTH |
| Corporate_Reporting | NORTH,SOUTH,CENTRAL |

Khi một người dùng thuộc nhiều nhóm hoặc đồng thời có giá trị gán trực tiếp, hãy kiểm tra giá trị hiệu lực theo quy tắc phân quyền của instance. Không tự giả định các giá trị sẽ luôn được cộng dồn hoặc luôn ghi đè theo một thứ tự nhất định.

### 5.1. Người dùng thuộc nhiều đơn vị

Một user attribute kiểu String có thể chứa danh sách giá trị được phân tách bằng dấu phẩy. Ví dụ:

~~~text
NORTH,SOUTH
~~~

Giá trị phải khớp với các khóa mà dimension sử dụng. Tránh đặt dấu phẩy trong chính mã đơn vị vì dấu phẩy đang được dùng để phân tách danh sách.

Nếu danh sách phạm vi rất lớn hoặc thay đổi thường xuyên theo cấu trúc tổ chức, hãy đánh giá mô hình mapping quyền ở warehouse hoặc cơ chế row-level security chuyên dụng thay vì duy trì một chuỗi dài khó kiểm toán.

### 5.2. Cấp qua hệ thống danh tính hoặc SSO

Trong môi trường dùng SSO hoặc embedded Looker, user attribute có thể được cung cấp qua luồng xác thực được tin cậy nếu kiến trúc triển khai hỗ trợ. Giá trị phải được tạo hoặc ký ở phía máy chủ dựa trên danh tính và quyền đã xác minh.

Không nhận trực tiếp org_unit_scope từ tham số URL, JavaScript phía trình duyệt hoặc input người dùng rồi coi đó là quyền đã xác thực. Người xem không được tự gửi NORTH,SOUTH,CENTRAL để mở rộng phạm vi.

## 6. Khai báo dimension phạm vi trong LookML

Tạo dimension trong view orders:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: org_unit_key {
    label: "Mã đơn vị"
    type: string
    sql: ${TABLE}.org_unit_key ;;
    description: "Mã đơn vị chuẩn dùng để áp dụng phạm vi truy cập."
  }

  dimension: org_unit_name {
    label: "Đơn vị"
    type: string
    sql: ${TABLE}.org_unit_name ;;
    description: "Tên hiển thị của đơn vị."
  }

  measure: net_revenue {
    label: "Doanh thu thuần"
    type: sum
    sql: ${TABLE}.net_revenue ;;
    value_format: "#,##0"
  }
}
~~~

org_unit_key phải là dimension có giá trị phù hợp để so khớp với user attribute. Không dùng measure hoặc một label chỉ có trong giao diện làm field bảo vệ. Hãy xác nhận khóa trong warehouse là chuẩn, không có khoảng trắng thừa, khác biệt chữ hoa/thường hoặc mã cũ chưa được ánh xạ.

Không cần ẩn dimension để access_filter hoạt động. Nếu muốn ẩn trường kỹ thuật khỏi người dùng, hidden: yes chỉ là thiết lập giao diện khám phá; nó không thay thế access_filter và không phải biện pháp bảo mật.

## 7. Áp dụng access_filter trong Explore

Trong model LookML, khai báo access_filter:

~~~lookml
include: "/views/orders.view.lkml"

explore: orders {
  label: "Đơn hàng"

  access_filter: {
    field: orders.org_unit_key
    user_attribute: org_unit_scope
  }
}
~~~

Khi người dùng truy vấn Explore orders, Looker áp dụng phạm vi từ org_unit_scope lên orders.org_unit_key. Với Analyst North, phạm vi hiệu lực là NORTH; các dòng SOUTH và CENTRAL không được trả về từ Explore này.

### 7.1. Điều kiện bắt buộc

- Field trong access_filter phải là dimension phù hợp trong Explore.
- User attribute phải tồn tại và có kiểu dữ liệu tương thích với dimension.
- Giá trị thuộc tính phải khớp giá trị thực tế của dimension.
- Người dùng phải được gán phạm vi hợp lệ.
- Explore phải là đường truy cập dữ liệu đã được bảo vệ.

Access filter được áp dụng như điều kiện bắt buộc cho truy vấn Explore. Filter do người dùng thêm có thể thu hẹp thêm kết quả nhưng không được dùng để nới rộng phạm vi đã được access_filter giới hạn.

### 7.2. Bảo vệ mọi Explore có thể truy cập dữ liệu

Một view có thể được đưa vào nhiều Explore. Nếu chỉ một Explore có access_filter còn Explore khác truy cập cùng bảng mà không có giới hạn, người dùng có thể đi qua đường chưa được bảo vệ.

Ví dụ, Explore phân tích dòng hàng cũng phải áp dụng cùng phạm vi:

~~~lookml
explore: order_items_analysis {
  from: orders

  join: order_items {
    sql_on: ${orders.order_id} = ${order_items.order_id} ;;
    relationship: one_to_many
  }

  access_filter: {
    field: orders.org_unit_key
    user_attribute: org_unit_scope
  }
}
~~~

Đây là ví dụ Explore riêng. Nếu dự án đã có Explore cùng mục đích, hãy bổ sung access_filter vào định nghĩa hiện có thay vì tạo một Explore trùng tên. Rà soát tất cả Explore, dashboard, Look, API và nội dung nhúng có thể truy vấn cùng dữ liệu.

## 8. Kết quả lọc theo từng phạm vi

Với dữ liệu mẫu ở mục 3, access_filter cho kết quả:

| User attribute | Đơn vị được phép | Đơn hàng nhìn thấy | Net Revenue |
|---|---|---|---:|
| NORTH | NORTH | O001, O002 | 150.000.000 |
| SOUTH | SOUTH | O003, O004 | 100.000.000 |
| NORTH,SOUTH | NORTH, SOUTH | O001–O004 | 250.000.000 |
| NORTH,SOUTH,CENTRAL | Cả ba | O001–O005 | 290.000.000 |

Người dùng Analyst North có thể chọn thêm filter tháng hoặc trạng thái, nhưng không thể dùng filter thông thường để lấy các dòng SOUTH hoặc CENTRAL.

## 9. Access filter kết hợp với các cơ chế quyền khác

Không nên xem access_filter là cơ chế duy nhất của toàn bộ hệ thống bảo mật. Mỗi lớp có vai trò riêng:

| Cơ chế | Phạm vi bảo vệ | Ví dụ |
|---|---|---|
| User attribute + access_filter | Hàng dữ liệu trong Explore | Người dùng chỉ xem đơn hàng thuộc đơn vị được cấp |
| Model set / quyền Looker | Model hoặc Explore người dùng được phép truy cập | Nhóm vận hành không được mở Explore lương |
| Access grant | Quyền truy cập một Explore hoặc field theo thuộc tính | Chỉ người có finance_access mới thấy Explore tài chính |
| Dashboard filter | Phân tích trong giao diện | Người dùng chọn tháng hoặc kênh bán |
| Hidden field | Khả năng khám phá field trong giao diện | Ẩn khóa kỹ thuật khỏi field picker |
| Database row-level security | Hàng dữ liệu ở tầng warehouse | Tài khoản kết nối chỉ truy vấn được đơn vị được phép |

Dashboard filter và hidden field không phải biện pháp bảo vệ dữ liệu. Nếu người dùng có quyền truy vấn Explore trực tiếp, việc ẩn một dashboard filter không ngăn họ thay đổi truy vấn.

### 9.1. Phân biệt access_filter với access_grant

access_filter giới hạn **những hàng dữ liệu** mà người dùng nhìn thấy.

access_grant và required_access_grants kiểm soát **người dùng có được truy cập một đối tượng LookML hay không**, chẳng hạn một Explore hoặc field nhạy cảm.

Ví dụ access grant:

~~~lookml
access_grant: can_view_finance {
  user_attribute: finance_access
  allowed_values: ["yes"]
}

explore: finance_orders {
  required_access_grants: [can_view_finance]
}
~~~

Nếu cần vừa giới hạn đơn vị vừa giới hạn đối tượng tài chính, có thể cần cả hai lớp. Không dùng access_grant thay cho row-level restriction.

### 9.2. Bảo vệ ở warehouse

Access_filter bảo vệ các truy vấn đi qua Explore đã cấu hình. Nếu người dùng hoặc một ứng dụng có thể truy cập trực tiếp warehouse bằng credential riêng, access_filter trong Looker không tự bảo vệ đường truy cập đó.

Với dữ liệu nhạy cảm, cần phân quyền database, service account và row-level security ở warehouse theo kiến trúc tổ chức. Kiểm soát quyền trong Looker và quyền ở nguồn phải nhất quán; không cấp credential warehouse rộng cho người dùng cuối nếu họ không được phép xem toàn bộ dữ liệu.

SQL Runner là đường chạy SQL trực tiếp, không phải truy vấn qua Explore có access_filter. Quyền dùng SQL Runner và quyền kết nối nguồn phải được cấp riêng, giới hạn cho vai trò phù hợp và kiểm thử độc lập. Tương tự, một Explore khác hoặc một kết nối/model khác không tự nhận được access_filter chỉ vì nó đọc cùng bảng.

## 10. Xử lý user attribute thiếu hoặc không hợp lệ

Đây là trường hợp phải kiểm thử trước khi triển khai. Một user attribute không được gán, rỗng hoặc chứa khóa sai có thể dẫn đến truy vấn lỗi hoặc không trả dữ liệu, tùy cấu hình và hành vi của instance.

Nguyên tắc quản trị:

- Không cấp quyền toàn bộ làm giá trị mặc định cho mọi người dùng.
- Không coi giá trị thiếu là quyền xem tất cả.
- Chỉ kích hoạt quyền truy cập Explore sau khi phạm vi đã được gán và xác minh.
- Có kiểm tra tự động hoặc quy trình rà soát tài khoản thiếu org_unit_scope.
- Kiểm thử hành vi thực tế của instance khi thuộc tính thiếu, rỗng hoặc sai.
- Nếu dùng giá trị sentinel không khớp đơn vị nào để làm mặc định hạn chế, phải xác minh cơ chế đó trên instance và bảo đảm sentinel không xuất hiện như đơn vị nghiệp vụ thật.

Không dựa vào một giả định về hành vi mặc định để bảo vệ dữ liệu. Kiểm tra trực tiếp bằng tài khoản thử nghiệm có cùng quyền và cấu hình như người dùng thật.

### 10.1. NULL và mã đơn vị không hợp lệ trong dữ liệu

Nếu org_unit_key ở warehouse là NULL hoặc chứa mã không còn tồn tại, cần có quy tắc xử lý dữ liệu:

- Ghi nhận số hàng thiếu khóa đơn vị.
- Đối soát với danh mục tổ chức chuẩn.
- Không tự ánh xạ NULL sang một phạm vi rộng.
- Chỉ cho phép xem nhóm UNKNOWN nếu chính sách nghiệp vụ phê duyệt rõ.
- Kiểm thử rằng hàng thiếu khóa không bị lộ sang người dùng của đơn vị khác.

Phạm vi quyền đúng không thể bù cho khóa dữ liệu sai. Chất lượng dimension tổ chức là một phần của quản trị truy cập.

## 11. Thiết kế phân cấp đơn vị

Trong tổ chức có vùng, chi nhánh và phòng ban, user attribute cần biểu diễn đúng cấp mà người dùng được phép xem.

Ví dụ:

| Cấp tổ chức | Mã |
|---|---|
| Toàn quốc | VN |
| Miền Bắc | NORTH |
| Chi nhánh Hà Nội | NORTH_HN |
| Chi nhánh Hải Phòng | NORTH_HP |
| Miền Nam | SOUTH |
| Chi nhánh TP.HCM | SOUTH_HCM |

Nếu quản lý Miền Bắc được xem hai chi nhánh, giá trị phạm vi có thể được ánh xạ thành NORTH_HN,NORTH_HP nếu dimension fact lưu mã chi nhánh. Nếu fact lưu mã vùng, cần một quy tắc chuẩn để chuyển cấp quyền về đúng grain dữ liệu.

Không giả định mã cha tự động bao gồm các mã con. Access_filter so khớp giá trị field với giá trị user attribute; quan hệ cha-con phải được biểu diễn bằng danh sách khóa hoặc logic mapping được thiết kế rõ ràng.

### 11.1. Khi cấu trúc tổ chức thay đổi

Khi một chi nhánh chuyển vùng, sáp nhập hoặc đổi mã:

1. Cập nhật danh mục tổ chức chuẩn và ngày hiệu lực.
2. Xác định các hàng lịch sử giữ mã cũ hay được chuyển đổi.
3. Cập nhật mapping user attribute cho người dùng bị ảnh hưởng.
4. Kiểm tra báo cáo lịch sử và hiện tại theo chính sách thời gian.
5. Rà soát người dùng thuộc nhóm cũ và nhóm mới.
6. Chạy lại kiểm thử truy cập trước khi triển khai thay đổi.

Không sửa mapping quyền mà không kiểm tra dữ liệu lịch sử, vì cùng một người dùng có thể cần quyền theo đơn vị hiện tại hoặc theo đơn vị ghi nhận của giao dịch tùy chính sách.

## 12. Quản trị vòng đời quyền

Quyền truy cập thay đổi khi nhân sự vào công ty, chuyển vị trí, thay đổi đơn vị hoặc rời tổ chức. User attribute cần được quản lý theo vòng đời, không chỉ gán một lần khi tạo tài khoản.

| Sự kiện | Hành động quản trị |
|---|---|
| Nhân sự mới | Xác minh đơn vị và vai trò trước khi gán user attribute |
| Chuyển đơn vị | Thu hồi phạm vi cũ, cấp phạm vi mới theo ngày hiệu lực |
| Kiêm nhiệm | Gán nhiều đơn vị nếu có phê duyệt và thời hạn |
| Thay đổi nhóm | Kiểm tra giá trị hiệu lực sau khi membership thay đổi |
| Nghỉ việc | Vô hiệu hóa tài khoản và thu hồi quyền liên quan |
| Thay đổi tổ chức | Rà soát mapping đơn vị cha-con và phạm vi người dùng |
| Rà soát định kỳ | Xác nhận owner, lý do và thời hạn của từng quyền |

### 12.1. Phân chia trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác nhận người dùng được xem đơn vị nào |
| Data owner | Quản lý danh mục đơn vị và khóa chuẩn |
| Security/IT | Quản lý danh tính, nhóm và quy trình cấp quyền |
| Looker developer | Cấu hình user attribute, access_filter và Explore |
| QA/Data steward | Kiểm thử không rò rỉ dữ liệu và đối soát kết quả |
| Auditor | Rà soát lịch sử cấp quyền và bằng chứng phê duyệt |

Không để cùng một người tự yêu cầu, tự phê duyệt và tự mở rộng quyền xem dữ liệu nhạy cảm mà không có kiểm soát bổ sung.

## 13. Kiểm thử bảo mật

Kiểm thử phải dùng các tài khoản đại diện cho những phạm vi khác nhau, không chỉ kiểm tra bằng tài khoản developer có quyền rộng.

Tài khoản quản trị hoặc developer có quyền cao cần được kiểm tra và ghi nhận riêng. Không giả định vai trò đặc quyền sẽ tự động được giới hạn giống người dùng nghiệp vụ; xác định rõ ai được phép xem toàn bộ dữ liệu và vì sao.

### 13.1. Ma trận kiểm thử

| Test | Tài khoản / thao tác | Kết quả mong đợi |
|---|---|---|
| T01 — Single unit | Analyst North, mở Explore orders | Chỉ thấy NORTH, doanh thu 150 triệu |
| T02 — Another unit | Analyst South | Chỉ thấy SOUTH, doanh thu 100 triệu |
| T03 — Multi unit | Regional Manager | NORTH + SOUTH, doanh thu 250 triệu |
| T04 — All assigned units | Corporate Finance | Cả ba đơn vị, doanh thu 290 triệu |
| T05 — Broaden filter | Analyst North chọn filter SOUTH | Không có hàng SOUTH |
| T06 — Remove dashboard filter | Xóa filter Region trên dashboard | Vẫn chỉ thấy đơn vị được cấp |
| T07 — Explore direct | Mở Explore trực tiếp thay vì dashboard | Phạm vi vẫn bị giới hạn |
| T08 — Alternate Explore | Mở Explore khác có cùng dữ liệu | Cũng bị giới hạn theo cùng user attribute |
| T09 — Missing attribute | Tài khoản chưa được gán phạm vi | Không được mở dữ liệu rộng; hành vi lỗi/no-row phải được xác minh |
| T10 — Invalid key | Gán mã NO_SUCH_UNIT | Không trả dữ liệu ngoài phạm vi |
| T11 — Group change | Chuyển người dùng sang nhóm khác | Phạm vi hiệu lực thay đổi đúng theo chính sách |
| T12 — Revocation | Thu hồi đơn vị khỏi user attribute | Truy vấn tiếp theo không còn trả đơn vị đã thu hồi |
| T13 — Embedded access | Truy cập qua ứng dụng nhúng | Giá trị scope đến từ danh tính đã xác minh |
| T14 — Warehouse access | Kiểm tra credential nguồn | Không có đường truy cập trực tiếp vượt quyền Looker |

### 13.2. Đối soát số lượng và doanh thu

Ngoài việc kiểm tra dashboard hiển thị, cần đối soát ở cấp dữ liệu:

- Analyst North chỉ có hai order_id: O001, O002.
- Regional Manager có bốn order_id: O001–O004.
- Corporate Finance có năm order_id: O001–O005.
- Tổng doanh thu theo mỗi phạm vi phải khớp fixture ở mục 3.

Không chỉ kiểm tra một KPI tổng. Hãy thử drill, download, dashboard tile, scheduled delivery và các đường truy vấn được cấp cho người dùng. Mục tiêu là xác nhận mọi đường truy cập đều giữ cùng phạm vi.

## 14. Quản lý thay đổi user attribute và access_filter

Thay đổi quyền là thay đổi có tác động bảo mật. Cần quản lý trong cả LookML và hệ thống danh tính:

1. Ghi yêu cầu thay đổi, người đề xuất và lý do nghiệp vụ.
2. Xác nhận chủ sở hữu đơn vị phê duyệt phạm vi mới.
3. Xác định các user, group, Explore và dashboard bị ảnh hưởng.
4. Thay đổi mapping hoặc LookML trong môi trường phát triển.
5. Kiểm tra LookML validation và truy vấn với tài khoản thử nghiệm.
6. Kiểm thử cả quyền được cấp và quyền bị từ chối.
7. Review độc lập trước khi deploy/cấp quyền.
8. Ghi ngày hiệu lực, người thực hiện và bằng chứng kiểm thử.
9. Theo dõi truy vấn và rà soát lại sau triển khai.

### 14.1. Khi thêm đơn vị mới

Khi tổ chức mở đơn vị EAST:

- Bổ sung EAST vào danh mục dimension.
- Xác định nhóm nào được phép xem EAST.
- Cập nhật user attribute cho đúng người dùng.
- Kiểm tra người dùng cũ không vô tình nhận EAST.
- Kiểm tra các Explore đã có access_filter vẫn giới hạn theo cùng dimension.
- Bổ sung test tài khoản EAST và test tài khoản không có EAST.

Không cấp EAST cho tất cả người dùng chỉ vì dimension đã xuất hiện trong dữ liệu.

### 14.2. Khi đổi tên hoặc đổi khóa

Nếu NORTH đổi thành NORTH_01, cần xác định thời gian chuyển tiếp:

- Cập nhật user attribute và dimension mapping theo kế hoạch.
- Có thể cần duy trì mapping mã cũ sang mã mới cho dữ liệu lịch sử.
- Không đổi khóa nguồn trước khi kiểm tra các truy vấn và quyền đang phụ thuộc.
- Sau chuyển đổi, xác minh mã cũ không còn tạo ra phạm vi rộng hoặc kết quả không mong muốn.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Người dùng không thấy dữ liệu | User attribute chưa được gán hoặc sai kiểu | Kiểm tra giá trị hiệu lực và kiểu dữ liệu |
| Người dùng thấy quá nhiều đơn vị | Explore thiếu access_filter hoặc field mapping sai | Rà soát mọi Explore truy cập dữ liệu |
| Filter dashboard bị xóa nhưng vẫn còn giới hạn | Access_filter vẫn áp dụng | Đây là hành vi bảo vệ mong đợi; giải thích cho người dùng |
| Người dùng nhiều đơn vị chỉ thấy một đơn vị | Giá trị nhiều khóa không được định dạng/diễn giải đúng | Kiểm tra chuỗi danh sách và cấu hình kiểu String |
| Đơn vị mới không xuất hiện | User attribute chưa được cập nhật | Cấp phạm vi sau phê duyệt và kiểm thử |
| Người dùng tự mở rộng phạm vi | Có quyền sửa user attribute hoặc giá trị được nhận từ nguồn không tin cậy | Thu hồi quyền chỉnh sửa, sửa luồng provisioning/SSO |
| Dashboard an toàn nhưng Explore khác bị lộ | Chỉ bảo vệ một Explore | Bổ sung access_filter cho mọi đường truy cập |
| Hàng NULL lọt vào kết quả | Quy tắc khóa đơn vị và xử lý NULL không rõ | Kiểm tra chất lượng khóa, không ánh xạ NULL thành quyền rộng |
| Quyền cũ còn sau khi chuyển đơn vị | Quy trình thu hồi không đồng bộ | Rà soát group membership và giá trị hiệu lực |
| Người dùng truy cập được qua warehouse | Credential nguồn quá rộng | Áp dụng quyền và row-level security tại warehouse |

## 16. Bài tập thực hành

Một doanh nghiệp có ba đơn vị NORTH, SOUTH và CENTRAL. Bảng orders có các giá trị:

| order_id | org_unit_key | net_revenue |
|---|---|---:|
| A01 | NORTH | 120.000.000 |
| A02 | NORTH | 30.000.000 |
| B01 | SOUTH | 70.000.000 |
| B02 | SOUTH | 30.000.000 |
| C01 | CENTRAL | 50.000.000 |

Yêu cầu:

1. Thiết kế user attribute để lưu phạm vi đơn vị.
2. Viết LookML dimension org_unit_key.
3. Viết access_filter cho Explore orders.
4. Xác định doanh thu một người dùng chỉ có NORTH được xem.
5. Xác định doanh thu của người dùng có NORTH và SOUTH.
6. Giải thích vì sao filter card trên dashboard không thay thế access_filter.
7. Nêu cách xử lý khi user attribute chưa được gán.
8. Liệt kê các Explore và đường truy cập cần kiểm tra.
9. Lập quy trình thu hồi quyền khi nhân sự chuyển từ NORTH sang SOUTH.
10. Nêu các lớp bảo vệ bổ sung nếu người dùng có thể truy cập trực tiếp warehouse.

### Đáp án tự đối chiếu

| Hạng mục | Kết quả |
|---|---|
| User attribute | org_unit_scope, kiểu String, giá trị là mã chuẩn |
| NORTH | 120.000.000 + 30.000.000 = 150.000.000 |
| NORTH,SOUTH | 150.000.000 + 70.000.000 + 30.000.000 = 250.000.000 |
| LookML | field: orders.org_unit_key, user_attribute: org_unit_scope |
| Dashboard filter | Chỉ phục vụ tương tác; người dùng có thể thay đổi nên không phải lớp bảo mật |
| Attribute thiếu | Không cấp quyền rộng; xác minh hành vi instance và chặn truy cập cho đến khi được gán |
| Đường truy cập | Mọi Explore, Looks, dashboard, API/embedded và scheduled delivery phù hợp |
| Chuyển đơn vị | Thu hồi NORTH, cấp SOUTH sau phê duyệt, kiểm tra giá trị hiệu lực và truy vấn |
| Warehouse | Giới hạn service account/database grants và áp dụng row-level security nếu cần |

## 17. Checklist và ghi nhớ

- [ ] Đã chuẩn hóa mã đơn vị trong dimension.
- [ ] Đã xác định user attribute, kiểu dữ liệu và nguồn cấp quyền.
- [ ] Người dùng cuối không thể tự mở rộng giá trị phạm vi.
- [ ] Giá trị user attribute khớp chính xác khóa dimension.
- [ ] Đã cấu hình access_filter trong mọi Explore có thể truy cập dữ liệu.
- [ ] Đã kiểm tra người dùng chỉ có một đơn vị và nhiều đơn vị.
- [ ] Đã kiểm thử trường hợp attribute thiếu, rỗng hoặc chứa mã sai.
- [ ] Đã phân biệt access_filter với access_grant và dashboard filter.
- [ ] Đã kiểm tra các dashboard, Explore trực tiếp, API và embedded access.
- [ ] Đã kiểm soát NULL và khóa đơn vị không hợp lệ.
- [ ] Đã có quy trình cấp, đổi, rà soát và thu hồi quyền.
- [ ] Đã kiểm tra quyền ở warehouse nếu có đường truy cập trực tiếp.
- [ ] Đã lưu owner, phê duyệt, ngày hiệu lực và kết quả kiểm thử.

User attribute lưu phạm vi đơn vị được cấp cho người dùng; access_filter áp dụng phạm vi đó như điều kiện bắt buộc trong Explore. Dùng khóa đơn vị chuẩn, bảo vệ mọi Explore có thể truy cập cùng dữ liệu và kiểm thử cả trường hợp một đơn vị, nhiều đơn vị, thiếu thuộc tính, đổi nhóm và thu hồi quyền. Dashboard filter và hidden field chỉ hỗ trợ giao diện, không thay thế kiểm soát hàng dữ liệu. Với dữ liệu nhạy cảm, đồng bộ quyền Looker với quyền ở warehouse và quản trị toàn bộ vòng đời truy cập.
