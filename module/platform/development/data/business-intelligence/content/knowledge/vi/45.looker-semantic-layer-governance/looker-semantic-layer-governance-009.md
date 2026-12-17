# Duyệt thay đổi qua Git và xác minh báo cáo sau khi triển khai

Lớp ngữ nghĩa Looker tập trung các định nghĩa dimension, measure, quan hệ giữa bảng, quy tắc lọc và quyền truy cập. Một thay đổi nhỏ trong LookML có thể tác động đến nhiều Explore, Look, dashboard, lịch gửi báo cáo và API query. Vì vậy, thay đổi mô hình cần được quản lý như thay đổi sản phẩm dữ liệu: có mục đích, người chịu trách nhiệm, review, kiểm thử và kế hoạch triển khai.

Git cung cấp lịch sử và nhánh làm việc để developer phát triển LookML độc lập. Pull request tạo điểm review trước khi thay đổi được nhập vào nhánh production. Looker có thể kiểm tra LookML, SQL của Explore, data tests, nội dung Looks/dashboard và quy ước code thông qua các validator. Sau khi deploy, nhóm BI vẫn cần xác minh các báo cáo quan trọng trong Production Mode vì kiểm tra trước deploy không thay thế được kiểm thử hành vi thực tế.

Bài này hướng dẫn một quy trình từ yêu cầu thay đổi chỉ số đến Git branch, pull request, CI, deploy và kiểm tra sau triển khai. Ví dụ xuyên suốt là thay đổi định nghĩa doanh thu để chỉ tính đơn hoàn tất, đồng thời giữ các dashboard cũ hoạt động theo một kế hoạch chuyển đổi có kiểm soát.

Trong module **BUSINESS_INTELLIGENCE**, quy trình này giúp bảo vệ tính nhất quán của KPI giữa các báo cáo, giảm rủi ro thay đổi join hoặc measure làm sai số liệu và tạo khả năng truy vết khi cần điều tra hay rollback.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao thay đổi LookML cần governance.
2. Phân biệt Development Mode, Git branch và Production Mode.
3. Phân loại thay đổi LookML theo mức độ ảnh hưởng.
4. Chuẩn bị pull request có mô tả định nghĩa nghiệp vụ và phạm vi tác động.
5. Review thay đổi dimension, measure, primary key, join và access rules.
6. Phân biệt LookML Validator, SQL Validator, Assert Validator, Content Validator và Style Validator.
7. Viết data test để kiểm tra logic measure.
8. Tổ chức CI chạy khi có pull request.
9. Merge và deploy theo cấu hình Git của Looker.
10. Xác minh Looks, dashboards, Explores và PDT sau deploy.
11. Lập kế hoạch rollback và xử lý sự cố.
12. Ghi nhận owner, phê duyệt, bằng chứng kiểm thử và thay đổi định nghĩa chỉ số.

## 1. Vì sao lớp ngữ nghĩa cần governance?

### 1.1. Một định nghĩa có thể phục vụ nhiều báo cáo

Một measure như Total Sales có thể được sử dụng trong:
- Explore Sales.
- Dashboard điều hành.
- Look doanh thu theo khu vực.
- Báo cáo marketing.
- Scheduled delivery.
- API query hoặc ứng dụng nhúng.

Nếu một developer đổi cách tính Total Sales, tất cả nội dung phụ thuộc vào measure đó có thể thay đổi. Dashboard vẫn tải thành công nhưng số liệu có thể mang ý nghĩa khác trước.

Governance giúp xác định ai có quyền thay đổi định nghĩa, ai duyệt tác động nghiệp vụ và bằng chứng nào phải có trước khi deploy.

### 1.2. Các rủi ro thường gặp

| Loại thay đổi | Rủi ro |
|---|---|
| Đổi tên dimension | Look và dashboard tham chiếu field cũ bị lỗi |
| Đổi SQL của measure | KPI thay đổi dù tên measure giữ nguyên |
| Sửa primary key | Count distinct hoặc join có thể sai |
| Sửa relationship của join | Dòng bị nhân hoặc bị mất |
| Thêm filter mặc định | Phạm vi dữ liệu của nhiều báo cáo thay đổi |
| Sửa access_filter | Người dùng có thể xem tập dữ liệu khác |
| Sửa derived table/PDT | Build thất bại hoặc query phụ thuộc bị gián đoạn |
| Xóa Explore hoặc view | Nội dung lưu có thể không còn truy vấn được |

### 1.3. Governance không chỉ là duyệt cú pháp

Một thay đổi có thể hợp lệ về cú pháp nhưng sai nghiệp vụ. Ví dụ:
- LookML compile thành công.
- SQL chạy được trên database.
- Dashboard vẫn hiển thị.
- Nhưng doanh thu đã bao gồm đơn hủy, trong khi định nghĩa mới yêu cầu chỉ tính đơn hoàn tất.

Do đó cần nhiều lớp kiểm soát: định nghĩa nghiệp vụ, code review, kiểm tra kỹ thuật, data tests, kiểm tra nội dung phụ thuộc và xác minh báo cáo sau deploy.

## 2. Vai trò và trách nhiệm

### 2.1. Metric owner

Metric owner là người chịu trách nhiệm về định nghĩa nghiệp vụ của chỉ số.

Cần xác nhận:
- Tên và mục đích KPI.
- Công thức.
- Đơn vị tiền tệ hoặc đơn vị đo.
- Grain.
- Trạng thái giao dịch được tính.
- Cách xử lý hoàn trả, hủy đơn và dữ liệu thiếu.
- Thời điểm ghi nhận.
- Báo cáo nào được xem là chuẩn để đối soát.

Metric owner duyệt ý nghĩa nghiệp vụ, không nhất thiết phải duyệt cú pháp LookML.

### 2.2. LookML developer

Developer chịu trách nhiệm:
- Chuyển định nghĩa nghiệp vụ thành LookML.
- Kiểm tra grain, key và join.
- Viết hoặc cập nhật data tests.
- Tạo branch và commit.
- Chạy validator trong môi trường phát triển.
- Cung cấp mô tả thay đổi và phạm vi ảnh hưởng.

### 2.3. Reviewer

Reviewer kiểm tra:
- Logic nghiệp vụ đã được xác nhận.
- SQL và LookML có đúng không.
- Join relationship có phản ánh dữ liệu thật không.
- Thay đổi có phá vỡ field hoặc content đang dùng không.
- Test có kiểm tra được rủi ro chính không.
- Kế hoạch deploy và rollback có khả thi không.

Với measure dùng chung hoặc thay đổi quyền, nên có reviewer độc lập với người viết thay đổi.

### 2.4. BI owner hoặc data steward

Vai trò này giữ tính nhất quán của semantic layer:
- Duy trì glossary và định nghĩa KPI.
- Xác định owner cho model, Explore và measure.
- Quyết định quy ước đặt tên.
- Theo dõi field trùng nghĩa hoặc deprecated.
- Xác định báo cáo chuẩn dùng để đối soát.

### 2.5. Looker admin hoặc release owner

Tùy cấu hình hệ thống, admin hoặc release owner chịu trách nhiệm:
- Cấu hình Git integration.
- Cấp quyền develop, manage CI và deploy.
- Cấu hình CI suites và yêu cầu kiểm thử.
- Theo dõi Deployment Manager.
- Điều phối deploy production và rollback.

Không phải mọi developer đều cần quyền deploy production.

## 3. Xác định hợp đồng dữ liệu trước khi sửa LookML

### 3.1. Viết định nghĩa chỉ số

Trước khi sửa code, ghi rõ:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Business name | KPI được gọi là gì? |
| Business definition | KPI đo lường điều gì? |
| Formula | Công thức tính chính xác? |
| Grain | Một dòng là đơn hàng, dòng hàng hay ngày-khu vực? |
| Included records | Trạng thái hoặc loại bản ghi nào được tính? |
| Excluded records | Hủy, hoàn trả, test order có bị loại không? |
| Time basis | Dùng ngày tạo, ngày hoàn tất hay ngày ghi nhận? |
| Currency | Đơn vị và quy tắc quy đổi? |
| Null/zero | Thiếu dữ liệu khác với giá trị 0 thế nào? |
| Owner | Ai phê duyệt định nghĩa? |

Nếu chưa thống nhất những điểm này, chưa nên đổi measure dùng chung.

### 3.2. Ghi rõ grain

Grain quyết định cách tổng hợp và join. Ví dụ:
- Bảng orders có một dòng mỗi đơn hàng.
- Bảng order_lines có nhiều dòng cho một đơn.
- Bảng daily_sales có một dòng mỗi ngày, khu vực và category.

Đếm số dòng ở bảng order_lines không đồng nghĩa đếm số đơn. Nếu measure Order Count cần đếm đơn duy nhất, phải dùng khóa order_id và kiểm tra các join không làm sai cardinality.

### 3.3. Xác định hợp đồng của field

Với dimension/measure dùng chung, ghi:
- Field name và label.
- Type và format.
- SQL expression.
- Aggregation.
- Filter mặc định.
- Drill fields.
- Quyền truy cập.
- Content phụ thuộc.
- Trạng thái: active, deprecated hoặc replacement.

Tên field là một phần của hợp đồng với các Look và dashboard đã lưu.

## 4. Phân loại thay đổi theo mức ảnh hưởng

### 4.1. Thay đổi ít rủi ro

Ví dụ:
- Sửa description.
- Sửa label hiển thị.
- Bổ sung tài liệu giải thích.
- Sắp xếp lại nhóm field mà không đổi logic hoặc tên.

Dù rủi ro thấp, vẫn cần validate LookML và kiểm tra diff để tránh thay đổi ngoài dự kiến.

### 4.2. Thay đổi logic

Ví dụ:
- Đổi SQL của measure.
- Thay đổi filter trong measure.
- Thay đổi cách xử lý NULL.
- Đổi timezone hoặc trường ngày.
- Thay đổi đơn vị tiền tệ.
- Thay đổi cách tính distinct count.

Các thay đổi này cần metric owner xác nhận và data test có dữ liệu đối soát.

### 4.3. Thay đổi cấu trúc

Ví dụ:
- Đổi tên field.
- Xóa dimension hoặc measure.
- Đổi tên view hoặc Explore.
- Thay đổi primary key.
- Thêm hoặc sửa join.
- Đổi relationship.
- Thay đổi derived table.

Cần Content Validator và kiểm thử nội dung phụ thuộc. Nếu có thể, dùng giai đoạn tương thích: thêm field mới, chuyển content, thông báo deprecation rồi mới xóa field cũ.

### 4.4. Thay đổi quyền hoặc bảo mật

Ví dụ:
- Sửa access_filter.
- Thêm hoặc đổi access_grant.
- Thay đổi user attribute.
- Thay đổi model access hoặc Explore access.

Cần reviewer có trách nhiệm về dữ liệu và kiểm tra bằng các tài khoản đại diện. Một truy vấn chạy được không chứng minh quyền truy cập đúng.

### 4.5. Thay đổi PDT hoặc derived table

Các thay đổi SQL, dependency hoặc increment logic của PDT có thể yêu cầu build lại bảng. Build thất bại có thể ảnh hưởng dashboard, scheduled delivery, alert và API query phụ thuộc.

Cần build và kiểm tra PDT trong Development Mode trước khi deploy, theo dõi build trong production và có kế hoạch rollback.

## 5. Development Mode và Git branch

### 5.1. Development Mode

Looker có hai trạng thái chính:

- **Development Mode:** developer chỉnh sửa LookML trên nhánh phát triển riêng và xem tác động của thay đổi.
- **Production Mode:** người dùng thông thường truy cập phiên bản mô hình đã được deploy.

Thay đổi trong Development Mode không tự động ảnh hưởng Production Mode.

### 5.2. Branch cá nhân và branch dùng chung

Khi tạo developer copy, Looker tạo branch cá nhân cho developer. Có thể tạo branch làm việc riêng từ production hoặc từ branch nhóm theo quy trình của tổ chức.

Tên branch nên mô tả mục đích, ví dụ:
- feature/recognized-sales-measure
- fix/order-count-join
- refactor/customer-region-fields

Một branch nên chứa thay đổi liên quan tới cùng một mục tiêu để reviewer hiểu diff và rollback dễ hơn.

### 5.3. Đồng bộ trước khi sửa

Trước khi bắt đầu:
1. Bật Development Mode.
2. Mở LookML project.
3. Kiểm tra branch hiện tại.
4. Pull các thay đổi mới nhất từ production hoặc branch gốc.
5. Xử lý conflict nếu có.
6. Tạo branch mới nếu cần.
7. Xác nhận không có thay đổi chưa commit bị trộn vào công việc khác.

Không phát triển trên một branch đã lỗi thời nếu production đã có thay đổi ảnh hưởng cùng file.

### 5.4. Một thay đổi, một commit có ý nghĩa

Commit message nên nêu rõ nội dung:
- Add completed sales measure.
- Correct order count relationship.
- Deprecate legacy customer region field.

Tránh commit message chung chung như update, fix hoặc changes.

## 6. Quy trình Git và Pull Request

### 6.1. Looker Git integration

Mỗi LookML project tương ứng với một Git repository. Looker IDE tích hợp các thao tác Git như:
- Pull remote changes.
- Xem uncommitted changes.
- Commit changes.
- Push branch.
- Merge hoặc deploy theo cấu hình.

Developer làm việc trên branch của mình. Git giữ lịch sử để reviewer có thể so sánh trước và sau.

### 6.2. Pull Requests Recommended và Pull Requests Required

Looker hỗ trợ cấu hình Git integration ở mức project:

| Cấu hình | Hành vi |
|---|---|
| Off | Không hiển thị các liên kết Git provider bên ngoài |
| Show Links | Hiển thị liên kết tới repository và lịch sử file |
| Pull Requests Recommended | Khuyến nghị mở PR, nhưng có thể có đường deploy không qua PR |
| Pull Requests Required | Bắt buộc mở PR để merge thay đổi vào production branch |

Vì vậy, không nên giả định mọi Looker project đều tự động yêu cầu phê duyệt PR. Admin cần cấu hình đúng mức kiểm soát mà tổ chức mong muốn.

### 6.3. Nội dung PR cần có

Một PR cho thay đổi semantic layer nên có:

1. Mục đích thay đổi.
2. Business owner và người xác nhận định nghĩa.
3. Model, Explore, view và field bị tác động.
4. Định nghĩa trước và sau.
5. Thay đổi grain, join, filter hoặc quyền nếu có.
6. Danh sách Looks và dashboards có thể bị ảnh hưởng.
7. Data tests và CI validators đã chạy.
8. Kết quả đối soát số liệu.
9. Kế hoạch deploy.
10. Kế hoạch rollback.

### 6.4. Ví dụ mô tả thay đổi

**Mục đích:** Bổ sung measure doanh thu từ đơn hoàn tất để dùng cho báo cáo quản trị.

**Trước:** Total Sales cộng net_sales của mọi trạng thái đơn.

**Sau:** Thêm Completed Sales chỉ tính đơn có status = completed; Total Sales cũ được giữ để không âm thầm đổi ý nghĩa của báo cáo hiện hữu.

**Ảnh hưởng:** Explore Sales có measure mới; dashboard quản trị được chuyển sang measure mới sau khi owner xác nhận; báo cáo vận hành vẫn dùng Total Sales cũ.

**Kiểm thử:** Data test, SQL Validator, Content Validator, đối soát Explore và dashboard.

**Rollback:** Revert commit thêm measure và deploy lại phiên bản đã được xác nhận trước đó.

### 6.5. Checklist review diff

Reviewer nên xem:
- Có file nào bị sửa ngoài phạm vi PR không?
- Tên field có đổi hoặc bị xóa không?
- SQL expression có thay đổi không?
- Measure có aggregation đúng không?
- Join có đúng primary key và relationship không?
- Có nguy cơ fanout hoặc duplicate không?
- Filter và access rules có thay đổi không?
- Label, description và format có phản ánh đúng định nghĩa không?
- Có test cho trường hợp rỗng, NULL và dữ liệu biên không?
- Content phụ thuộc đã được xác định chưa?

## 7. Các lớp kiểm tra trong Looker

### 7.1. LookML Validator

LookML Validator kiểm tra cấu trúc và tham chiếu trong mã LookML, ví dụ:
- Cú pháp sai.
- Thiếu dấu hoặc block.
- Tham chiếu field không tồn tại.
- Cấu hình model/view không hợp lệ.

Validator không chứng minh định nghĩa KPI đúng nghiệp vụ hoặc kết quả SQL đúng với số liệu đối soát.

### 7.2. SQL Validator

SQL Validator trong CI kiểm tra dimension của Explore có thể chạy với database hay không. Nó giúp phát hiện:
- Tên cột không còn tồn tại.
- SQL expression không hợp lệ.
- Dimension không thể truy vấn.
- Lỗi khi Explore tạo SQL.

SQL Validator không thay thế kiểm thử measure bằng số liệu kỳ vọng. Nó chủ yếu xác nhận khả năng chạy SQL cho các field/Explore trong phạm vi validator.

### 7.3. Assert Validator và LookML data tests

Data test dùng query từ Explore và assertion dạng yes/no để kiểm tra logic mô hình.

Ví dụ:
- Tổng doanh thu trong tập dữ liệu kiểm thử bằng giá trị đối soát.
- Số đơn hoàn tất bằng số Order ID duy nhất.
- Measure không trả giá trị âm ngoài quy tắc nghiệp vụ.

Assert Validator chạy các data tests được định nghĩa trong LookML và báo lỗi nếu assertion không đạt.

### 7.4. Content Validator

Content Validator tìm các tham chiếu model, Explore và field trong Looks/dashboard. Nó giúp phát hiện nội dung đã lưu đang tham chiếu tới field hoặc Explore không còn tồn tại.

Ví dụ, nếu đổi tên field customer thành customer_name, Content Validator có thể tìm những Look/dashboard còn tham chiếu field cũ và cung cấp lựa chọn Replace hoặc Remove.

Lưu ý: Content Validator có thể cập nhật nội dung lưu. Nếu sửa Looks hoặc dashboard dựa trên LookML trong Development Mode trước khi deploy, có thể làm hỏng nội dung trong Production Mode cho đến khi thay đổi LookML được đưa lên production. Cần phối hợp thời điểm cập nhật content và deploy.

### 7.5. Style Validator

Style Validator kiểm tra quy ước code như:
- Naming convention.
- Cấu trúc file.
- Quy ước field.
- Các chuẩn viết LookML do nhóm thiết lập.

Style Validator giúp code dễ review và bảo trì. Nó không kiểm tra ý nghĩa nghiệp vụ của KPI.

### 7.6. Bảng phân biệt validator

| Công cụ | Kiểm tra chính | Không thay thế |
|---|---|---|
| LookML Validator | Cú pháp và tham chiếu LookML | Đối soát KPI |
| SQL Validator | Dimension/Explore tạo SQL chạy được | Kiểm tra kết quả nghiệp vụ |
| Assert Validator | Data tests và assertion logic | Kiểm tra toàn bộ dashboard UX |
| Content Validator | Tham chiếu Look/dashboard tới model | Kiểm tra tổng số liệu đúng |
| Style Validator | Quy ước code | Kiểm tra dữ liệu nguồn |

## 8. Viết data test cho chỉ số chuẩn

### 8.1. Dữ liệu đối soát mẫu

Bảng order lines có các dòng:

| order_line_id | order_id | status | net_sales |
|---:|---:|---|---:|
| 1 | 101 | completed | 100 |
| 2 | 101 | completed | 40 |
| 3 | 102 | cancelled | 70 |
| 4 | 103 | completed | 60 |

Từ dữ liệu này:
- Completed Sales = 100 + 40 + 60 = 200.
- Completed Order Count = 2 đơn duy nhất: 101 và 103.
- Tổng doanh thu mọi trạng thái = 270.

Giả sử Explore orders có dimension status, measure total_sales và order_count.

### 8.2. Ví dụ LookML data test

~~~lookml
test: completed_sales_and_orders_reconcile {
  explore_source: orders {
    column: total_sales {
      field: orders.total_sales
    }

    column: order_count {
      field: orders.order_count
    }

    filters: [orders.status: "completed"]
  }

  assert: total_sales_is_200 {
    expression: ${orders.total_sales} = 200 ;;
  }

  assert: order_count_is_2 {
    expression: ${orders.order_count} = 2 ;;
  }
}
~~~

Ví dụ dùng một truy vấn aggregate không có dimension trong kết quả để so sánh tổng. Trong dự án thật, cần điều chỉnh tên field, filter và số kỳ vọng theo database test hoặc tập dữ liệu ổn định.

### 8.3. Kiểm tra data test

Sau khi khai báo:
1. Chạy test trong Development Mode.
2. Kiểm tra query có trả kết quả không.
3. Kiểm tra từng assertion.
4. Nếu fail, xem Explore Query của test.
5. Xác định lỗi do dữ liệu, filter, measure hay join.
6. Sửa và chạy lại trước khi commit.

Data test phải kiểm tra một quy tắc nghiệp vụ cụ thể. Không tạo assertion chỉ để test luôn pass với dữ liệu hiện tại.

### 8.4. Kiểm thử trường hợp biên

Với measure doanh thu, cân nhắc:
- Không có đơn hoàn tất.
- Tất cả dòng đều bị hủy.
- Có hoàn trả.
- Có net_sales bằng 0.
- Có NULL.
- Một order có nhiều dòng.
- Join thêm customer hoặc product.
- Filter theo thời gian hoặc khu vực.

Kiểm tra trường hợp biên giúp phát hiện lỗi không xuất hiện trong một ngày dữ liệu bình thường.

## 9. Looker Continuous Integration

### 9.1. CI suite là gì?

Looker CI suite là tập hợp validator gắn với LookML project. Suite có thể chạy thủ công hoặc tự động theo trigger đã cấu hình.

Các validator thường dùng:
- SQL Validator.
- Assert Validator.
- Content Validator.
- LookML Validator.
- Style Validator.

CI giúp phát hiện vấn đề trước khi thay đổi đến production.

### 9.2. Trigger CI

Tùy cấu hình:
- Chạy thủ công từ Looker IDE.
- Chạy khi developer gửi pull request.
- Chạy theo lịch.
- Chạy sau một job khác như dbt Cloud CI trong kiến trúc có tích hợp.

CI không tự có trên mọi instance. Cần xác nhận instance đủ điều kiện, tính năng đã được bật và CI suite đã được cấu hình.

### 9.3. Thiết kế CI suite theo rủi ro

Ví dụ:

| Nhóm thay đổi | Validator ưu tiên |
|---|---|
| Sửa cú pháp hoặc field | LookML Validator, SQL Validator |
| Đổi measure | Assert Validator, SQL Validator, regression query |
| Đổi tên field | LookML Validator, Content Validator |
| Đổi join | SQL Validator, Assert Validator, query đối soát |
| Sửa quy ước code | Style Validator |
| Sửa PDT | SQL/Assert Validator và kiểm tra build PDT riêng |

Không nhất thiết mọi thay đổi đều cần cùng một bộ kiểm thử mở rộng, nhưng các cổng bắt buộc phải được xác định trước.

### 9.4. Đọc kết quả CI

Khi CI chạy:
1. Xác nhận suite chạy đúng branch/commit.
2. Kiểm tra trạng thái từng validator.
3. Mở chi tiết lỗi.
4. Phân biệt lỗi mới và lỗi tồn tại từ trước.
5. Không bỏ qua lỗi bằng cách loại field khỏi validator nếu chưa có lý do.
6. Lưu kết quả CI làm bằng chứng cho PR.

Một CI pass chỉ chứng minh các kiểm tra trong suite đã cấu hình đạt. Nó không chứng minh mọi báo cáo và mọi hành vi người dùng đã được kiểm thử.

## 10. Review, merge và deploy

### 10.1. Luồng chuẩn

~~~text
Yêu cầu thay đổi KPI
        |
        v
Metric owner xác nhận định nghĩa
        |
        v
Developer branch / Development Mode
        |
        v
Sửa LookML + data tests
        |
        v
Validate và chạy Explore đối soát
        |
        v
Commit + Push
        |
        v
Pull Request
        |
        v
CI validators + Reviewer approval
        |
        v
Merge vào production branch
        |
        v
Deploy theo cấu hình project
        |
        v
Production smoke tests
        |
        v
Theo dõi + đóng thay đổi
~~~

### 10.2. Merge và deploy mặc định

Với Git integration mặc định, developer commit thay đổi vào branch phát triển, merge vào production branch rồi deploy phiên bản production theo quy trình Looker.

Tên production branch có thể được cấu hình, không nhất thiết luôn là master.

### 10.3. Khi dùng Pull Requests Required

Nếu project được cấu hình Pull Requests Required:
- Developer commit branch.
- Mở pull request trong Git provider.
- Reviewer xem diff và phê duyệt.
- CI chạy theo trigger đã cấu hình.
- Merge PR vào production branch.
- Người có quyền deploy thực hiện deploy theo quy trình.

Nếu project chỉ bật Pull Requests Recommended, developer có thể có lựa chọn deploy mà không mở PR. Tổ chức cần cấu hình đúng mức kiểm soát mong muốn.

### 10.4. Advanced deploy mode

Advanced deploy mode cho phép deploy một commit SHA hoặc tag cụ thể thay vì luôn lấy commit mới nhất của production branch.

Cách này hữu ích khi:
- Có nhiều môi trường.
- Cần kiểm soát chính xác version được deploy.
- Muốn triển khai theo release tag.
- Cần rollback về một commit đã biết.

Khi bật advanced deploy mode, cách triển khai thay đổi: developer merge vào primary branch, còn người có quyền deploy dùng Deployment Manager, webhook hoặc API để chọn commit/tag.

### 10.5. Ghi nhận deployment

Sau deploy, lưu:
- Project.
- Commit SHA hoặc tag.
- Thời điểm.
- Người deploy.
- CI run liên quan.
- PR đã được duyệt.
- Thay đổi semantic layer.
- Các báo cáo cần smoke test.
- Kết quả sau triển khai.

## 11. Xác minh báo cáo sau khi triển khai

### 11.1. Kiểm tra trạng thái deploy

Trong Deployment Manager hoặc nơi quản trị triển khai:
- Xác nhận deployment hoàn tất.
- Kiểm tra commit/tag được deploy.
- Kiểm tra lỗi hoặc cảnh báo.
- Nếu có PDT, xác nhận build cần thiết hoàn tất.

Không thông báo hoàn tất chỉ dựa trên việc merge PR. Merge và deploy là hai bước khác nhau trong các cấu hình có release gate.

### 11.2. Smoke test Explore

Mở Production Mode và chạy các truy vấn đại diện:
- Tổng doanh thu toàn kỳ.
- Doanh thu theo tháng.
- Doanh thu theo Region.
- Order Count.
- Các filter quan trọng.
- Các drill hoặc dimension liên quan.

Đối chiếu với truy vấn nguồn hoặc kết quả đã được metric owner phê duyệt.

### 11.3. Kiểm tra Looks và dashboards

Chọn danh sách nội dung quan trọng trước khi deploy:
- Dashboard điều hành.
- Look được scheduled.
- Dashboard dùng measure vừa sửa.
- Nội dung có field bị đổi tên.
- Dashboard có merged results.
- Báo cáo nhúng hoặc API phụ thuộc.

Kiểm tra:
- Tile có tải không?
- Field có còn hợp lệ không?
- Filter có hoạt động không?
- Measure có đúng định nghĩa mới không?
- Grand total có đối soát không?
- Tooltip, drill và link có hoạt động không?
- Người dùng đúng role có xem được dữ liệu không?

### 11.4. Content Validator sau thay đổi cấu trúc

Sau khi đổi tên hoặc xóa field:
1. Chạy Content Validator trên phạm vi model/Explore liên quan.
2. Xem các Looks và dashboard còn tham chiếu field cũ.
3. Quyết định Replace, Remove hoặc chuyển sang field mới.
4. Chạy lại validator.
5. Mở các nội dung quan trọng để xác minh.

Nếu cần sửa nội dung dựa trên Development Mode, phối hợp với thời điểm deploy để tránh làm nội dung production tham chiếu tới field chưa có trong production.

### 11.5. Kiểm tra lịch gửi và tích hợp

Ngoài dashboard tương tác, cần kiểm tra:
- Scheduled delivery.
- Alerts.
- Embedded dashboard.
- API client hoặc ứng dụng nội bộ.
- Data Studio hoặc công cụ khác tiêu thụ Explore nếu có.

Một thay đổi field có thể không làm dashboard chính lỗi nhưng làm lịch gửi hoặc ứng dụng downstream thất bại.

### 11.6. Theo dõi sau deploy

Theo dõi:
- Query errors.
- Thời gian tải.
- Queue time.
- PDT build failures.
- Lịch gửi thất bại.
- Người dùng báo số liệu lệch.
- Các alert của System Activity nếu tổ chức đã cấu hình.

Theo dõi theo một khoảng thời gian phù hợp với chu kỳ báo cáo và mức độ rủi ro của thay đổi.

## 12. Rollback và xử lý sự cố

### 12.1. Khi nào cần rollback?

Cân nhắc rollback khi:
- KPI trọng yếu sai đáng kể.
- Dashboard quan trọng không tải.
- Join làm nhân bản số liệu.
- Access rule làm lộ hoặc chặn sai dữ liệu.
- PDT không build được và ảnh hưởng nội dung phụ thuộc.
- Lịch gửi hoặc API quan trọng bị lỗi diện rộng.

Nếu lỗi chỉ ảnh hưởng một tile, có thể sửa nhanh bằng một hotfix nhỏ nếu đã hiểu nguyên nhân và có kiểm tra phù hợp. Không cố tiếp tục deploy thêm thay đổi chưa được kiểm soát khi phạm vi ảnh hưởng chưa rõ.

### 12.2. Kế hoạch rollback trước deploy

Trước khi triển khai, biết:
- Commit/tag production hiện tại.
- Cách redeploy phiên bản trước.
- Ai có quyền deploy.
- Các thay đổi schema/database có tương thích ngược không.
- PDT cũ có còn khả dụng không.
- Nội dung Looks/dashboard đã bị sửa tham chiếu hay chưa.

### 12.3. Rollback bằng Git

Tùy cấu hình:
- Revert commit gây lỗi rồi merge và deploy.
- Dùng advanced deploy mode để deploy commit/tag đã được xác nhận.
- Dùng Deployment Manager hoặc quy trình CI/CD của tổ chức.

Không reset hoặc force push production branch để xử lý sự cố nếu chưa có quy trình được phê duyệt. Giữ lịch sử để truy vết.

### 12.4. Rollback không tự hoàn tác mọi thứ

Đưa LookML về phiên bản cũ không tự động:
- Khôi phục schema database đã bị xóa.
- Hoàn tác dữ liệu đã ghi.
- Khôi phục Look/dashboard đã bị xóa.
- Xóa cache hoặc khôi phục mọi trạng thái PDT.
- Đưa lịch gửi đã thất bại chạy lại.

Các thay đổi database và nội dung cần có kế hoạch tương thích và phục hồi riêng.

### 12.5. Ghi nhận incident

Sau khi xử lý:
1. Ghi commit gây lỗi.
2. Ghi phạm vi ảnh hưởng.
3. Ghi thời điểm phát hiện và phục hồi.
4. Ghi nguyên nhân gốc.
5. Ghi bước kiểm thử bị thiếu.
6. Bổ sung data test hoặc CI validator.
7. Cập nhật quy trình review nếu cần.

Mục tiêu là ngăn lỗi tương tự lặp lại, không chỉ khôi phục dashboard.

## 13. Tình huống thực hành: thay đổi định nghĩa doanh thu

Một doanh nghiệp có bảng order_lines với grain một dòng mỗi dòng sản phẩm. Measure Total Sales hiện tại cộng net_sales của mọi trạng thái. Ban điều hành yêu cầu có chỉ số doanh thu chỉ tính đơn hoàn tất.

### 13.1. Dữ liệu đối soát

| order_line_id | order_id | status | net_sales |
|---:|---:|---|---:|
| 1 | 101 | completed | 100 |
| 2 | 101 | completed | 40 |
| 3 | 102 | cancelled | 70 |
| 4 | 103 | completed | 60 |

Kết quả:
- Total Sales mọi trạng thái = 270.
- Completed Sales = 200.
- Completed Order Count = 2.

### 13.2. Quyết định semantic layer

Không âm thầm đổi Total Sales nếu các dashboard hiện tại đang dựa vào định nghĩa cũ.

Phương án an toàn:
1. Giữ Total Sales cũ.
2. Thêm measure Completed Sales có filter status = completed.
3. Thêm data test đối soát Completed Sales = 200.
4. Cho metric owner xác nhận định nghĩa.
5. Chuyển dashboard quản trị sang measure mới theo kế hoạch.
6. Theo dõi nội dung còn dùng Total Sales.
7. Chỉ deprecate measure cũ khi owner xác nhận không còn consumer cần nó.

### 13.3. Ví dụ LookML measure

~~~lookml
measure: total_sales {
  type: sum
  sql: ${TABLE}.net_sales ;;
}

measure: completed_sales {
  type: sum
  sql: ${TABLE}.net_sales ;;
  filters: [status: "completed"]
}

measure: order_count {
  type: count_distinct
  sql: ${TABLE}.order_id ;;
}
~~~

Đây là ví dụ minh họa. Field status, SQL table và quy tắc xử lý hoàn trả phải khớp model thật.

### 13.4. PR và kiểm thử

PR cần nêu:
- Định nghĩa Total Sales hiện tại.
- Định nghĩa Completed Sales mới.
- Owner xác nhận.
- Explore và dashboard bị ảnh hưởng.
- Data test.
- CI run.
- Kế hoạch chuyển dashboard.
- Kế hoạch deprecate Total Sales nếu có.
- Commit/tag rollback.

### 13.5. Kiểm tra sau deploy

Trong Production Mode:
- Total Sales vẫn bằng 270 theo định nghĩa cũ.
- Completed Sales bằng 200.
- Completed Order Count bằng 2.
- Dashboard quản trị dùng Completed Sales.
- Báo cáo vận hành vẫn dùng Total Sales nếu đó là mục đích của báo cáo.
- Filter status và Region hoạt động đúng.
- Scheduled delivery và dashboard tile không lỗi.

Ví dụ này cho thấy thay đổi semantic layer cần quản lý định nghĩa và consumer, không chỉ sửa một dòng SQL.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Sửa trực tiếp logic dùng chung mà không có owner | KPI thay đổi không được thống nhất | Xác nhận metric owner trước khi sửa |
| Review chỉ cú pháp | Logic nghiệp vụ có thể sai | Review công thức, grain và mẫu số |
| Không pull branch mới nhất | Conflict hoặc bỏ sót thay đổi production | Đồng bộ trước khi phát triển |
| Commit nhiều mục tiêu không liên quan | Khó review và rollback | Chia branch/PR theo mục tiêu |
| Nghĩ mọi project bắt buộc PR | Hiểu sai release gate | Kiểm tra Git integration settings |
| Dùng Pull Requests Recommended như bắt buộc | Có thể deploy bỏ qua review | Cấu hình Pull Requests Required khi cần |
| Chỉ chạy LookML Validator | SQL hoặc content vẫn có thể lỗi | Bổ sung SQL, Assert và Content Validator |
| Dùng SQL Validator để chứng minh KPI đúng | Query chạy nhưng số liệu sai | Thêm data tests và đối soát |
| Đổi tên field mà không kiểm tra content | Look/dashboard bị lỗi | Chạy Content Validator |
| Sửa Content Validator trong Dev trước deploy | Content Production có thể tham chiếu field chưa tồn tại | Đồng bộ thời điểm sửa content và deploy |
| Không kiểm tra PDT | Dashboard phụ thuộc có thể lỗi sau deploy | Build PDT trong Dev và theo dõi production |
| Merge nhưng chưa deploy | Người dùng vẫn thấy model cũ | Kiểm tra Deployment Manager |
| Chỉ test Development Mode | Bỏ sót quyền hoặc môi trường production | Smoke test trong Production Mode |
| Rollback code nhưng quên database | Phiên bản cũ vẫn không chạy | Lập kế hoạch tương thích schema |
| Không kiểm tra scheduled delivery | Báo cáo định kỳ bị gián đoạn | Kiểm tra lịch gửi, alert và API |
| Không ghi commit/tag | Khó xác định phiên bản cần khôi phục | Ghi release metadata |

## 15. Bài tập thực hành

Dùng tình huống thay đổi doanh thu ở mục 13.

**Câu 1.** Vì sao một thay đổi measure có thể ảnh hưởng nhiều dashboard và Explore?

**Câu 2.** Phân biệt Development Mode và Production Mode.

**Câu 3.** Nêu vai trò của metric owner, developer, reviewer và release owner.

**Câu 4.** Vì sao cần xác định grain trước khi thay đổi Order Count hoặc join?

**Câu 5.** Phân biệt thay đổi ít rủi ro, thay đổi logic, thay đổi cấu trúc và thay đổi quyền.

**Câu 6.** Pull Requests Recommended và Pull Requests Required khác nhau thế nào?

**Câu 7.** Một PR thay đổi Completed Sales cần mô tả những nội dung nào?

**Câu 8.** Phân biệt LookML Validator, SQL Validator, Assert Validator, Content Validator và Style Validator.

**Câu 9.** Với dữ liệu mẫu, tính Total Sales, Completed Sales và Completed Order Count.

**Câu 10.** Viết data test để kiểm tra Completed Sales bằng 200 và số đơn hoàn tất bằng 2.

**Câu 11.** Vì sao SQL Validator pass vẫn chưa đủ để xác nhận KPI đúng?

**Câu 12.** Content Validator giúp phát hiện vấn đề gì khi đổi tên field?

**Câu 13.** Khi nào cần kiểm tra PDT riêng?

**Câu 14.** Nêu các bước từ PR được duyệt đến deploy production.

**Câu 15.** Sau deploy, cần smoke test những nội dung nào?

**Câu 16.** Khi nào rollback là cần thiết và vì sao rollback LookML không tự phục hồi schema database?

### Gợi ý tự đối chiếu

1. Vì nhiều nội dung có thể dùng chung measure hoặc field từ cùng Explore/model.
2. Development Mode là branch phát triển riêng; Production Mode là phiên bản đã deploy cho người dùng.
3. Metric owner duyệt ý nghĩa KPI; developer viết LookML; reviewer kiểm tra; release owner điều phối deploy.
4. Grain và cardinality quyết định số dòng, distinct count và nguy cơ fanout.
5. Mức độ ảnh hưởng tăng dần từ metadata, logic, cấu trúc đến quyền dữ liệu.
6. Recommended cho phép bỏ qua PR trong một số cấu hình; Required bắt buộc PR để merge.
7. Mục đích, owner, định nghĩa trước/sau, field ảnh hưởng, content phụ thuộc, test, CI, deploy và rollback.
8. LookML kiểm tra mã; SQL kiểm tra query field chạy được; Assert kiểm tra logic data test; Content kiểm tra tham chiếu Looks/dashboard; Style kiểm tra quy ước code.
9. Total Sales = 270; Completed Sales = 200; Completed Order Count = 2.
10. Dùng test với explore_source orders, filter status = completed và hai assertion cho total_sales = 200, order_count = 2.
11. Vì SQL hợp lệ không chứng minh measure có đúng định nghĩa nghiệp vụ hoặc đúng giá trị kỳ vọng.
12. Nó tìm Looks/dashboard còn tham chiếu field cũ và hỗ trợ Replace/Remove tham chiếu.
13. Khi thay đổi SQL, dependency hoặc incremental logic của PDT có thể yêu cầu build lại.
14. CI pass, reviewer approval, merge production branch, deploy theo cấu hình và kiểm tra Deployment Manager.
15. Explore, KPI, dashboards, Looks, filters, permissions, PDT, scheduled delivery, embedded content và API.
16. Khi có lỗi ảnh hưởng trọng yếu; rollback LookML không tự khôi phục schema, dữ liệu hoặc nội dung đã thay đổi ở hệ thống khác.

### Checklist nghiệm thu PR và triển khai LookML

- [ ] Có yêu cầu thay đổi và mục tiêu nghiệp vụ rõ.
- [ ] Có metric owner hoặc data owner xác nhận định nghĩa.
- [ ] Đã ghi grain, formula, filter, timezone, currency và cách xử lý NULL.
- [ ] Đã phân loại mức ảnh hưởng.
- [ ] Đã xác định model, Explore, view, field và content phụ thuộc.
- [ ] Developer làm việc trên branch riêng trong Development Mode.
- [ ] Đã pull thay đổi mới nhất trước khi sửa.
- [ ] Diff chỉ chứa file và mục tiêu thuộc PR.
- [ ] Commit message mô tả thay đổi.
- [ ] PR có mô tả trước/sau và breaking changes.
- [ ] Reviewer kiểm tra primary key, relationship, fanout và access rules.
- [ ] LookML Validator đã pass.
- [ ] SQL Validator đã pass nếu được cấu hình.
- [ ] Data tests/Assert Validator đã pass.
- [ ] Content Validator đã kiểm tra nội dung phụ thuộc.
- [ ] Style Validator đã chạy nếu CI suite yêu cầu.
- [ ] Các Explore query đại diện đã được đối soát.
- [ ] PR có phê duyệt theo policy của project.
- [ ] Đã xác nhận production branch và commit/tag dự kiến.
- [ ] PDT đã được build/kiểm tra trong Development Mode nếu thay đổi có liên quan.
- [ ] Deployment Manager xác nhận deploy hoàn tất.
- [ ] Production Mode smoke tests đã pass.
- [ ] Dashboard, Look, scheduled delivery, API và embed quan trọng đã được kiểm tra.
- [ ] Quyền người dùng được kiểm tra bằng role đại diện.
- [ ] Có commit/tag rollback và người chịu trách nhiệm.
- [ ] Có ghi nhận kết quả và đóng thay đổi.

## 16. Tài liệu tham khảo chính thức

- [Google Cloud — Using version control and deploying changes](https://docs.cloud.google.com/looker/docs/version-control-and-deploying-changes): branch, commit, pull, merge, deploy và kiểm tra PDT.
- [Google Cloud — Configuring project version control settings](https://docs.cloud.google.com/looker/docs/git-options): Pull Requests Recommended/Required, Git provider và deployment workflow.
- [Google Cloud — Development Mode and Production Mode](https://docs.cloud.google.com/looker/docs/dev-mode-prod-mode): khác biệt môi trường phát triển và production.
- [Google Cloud — Looker Continuous Integration](https://docs.cloud.google.com/looker/docs/continuous-integration): các CI validators và cách tổ chức CI suite.
- [Google Cloud — Creating a Continuous Integration suite](https://docs.cloud.google.com/looker/docs/ci-create-suite): cấu hình validator và trigger.
- [Google Cloud — LookML data test parameter](https://docs.cloud.google.com/looker/docs/reference/param-model-test): khai báo explore_source và assertion.
- [Google Cloud — Content validation](https://docs.cloud.google.com/looker/docs/content-validation): kiểm tra tham chiếu LookML trong Looks và dashboards.
- [Google Cloud — Safely deploying and monitoring PDT changes](https://docs.cloud.google.com/looker/docs/best-practices/safely-deploying-and-monitoring-pdt-changes): kiểm tra PDT, cảnh báo và rollback.

**Ghi nhớ:** Một thay đổi LookML chỉ nên tới production sau khi định nghĩa nghiệp vụ được xác nhận, diff được review, validator và data tests đạt, nội dung phụ thuộc được kiểm tra và kế hoạch rollback đã sẵn sàng. Sau deploy, hãy kiểm tra lại Explore, Looks, dashboards, quyền, PDT và các lịch gửi trong Production Mode. Git giúp truy vết thay đổi; CI giúp phát hiện lỗi; smoke test xác nhận báo cáo thực tế vẫn phục vụ đúng quyết định kinh doanh.
