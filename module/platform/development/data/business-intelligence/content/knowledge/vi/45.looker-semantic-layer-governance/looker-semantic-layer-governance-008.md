# Phân biệt kiểm tra cú pháp LookML với kiểm tra nội dung bị ảnh hưởng

Khi thay đổi lớp ngữ nghĩa Looker, một thay đổi nhỏ trong LookML có thể ảnh hưởng tới nhiều nội dung đã lưu. Ví dụ, đổi tên dimension **orders.status** thành **orders.order_status** có thể khiến LookML vẫn hợp lệ nhưng các Looks hoặc dashboard đang tham chiếu field cũ không còn chạy được.

Looker cung cấp hai cơ chế có mục đích khác nhau. **LookML validation** kiểm tra mã mô hình: cú pháp, cấu trúc và các tham chiếu trong project. **Content Validator** kiểm tra nội dung đã lưu để tìm những truy vấn, Looks hoặc dashboard bị ảnh hưởng khi field, Explore hoặc model thay đổi. Cả hai đều cần thiết, nhưng không cơ chế nào thay thế việc chạy thử truy vấn và đối chiếu kết quả nghiệp vụ.

Bài học thuộc chương **Quản trị lớp ngữ nghĩa Looker** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn phân biệt phạm vi của từng công cụ, dự đoán tác động khi thay đổi field, đọc kết quả kiểm tra và tổ chức quy trình xác minh trước khi triển khai.

Sau khi hoàn thành, người học có thể:

1. Giải thích mục tiêu và phạm vi của LookML validation.
2. Phân biệt kiểm tra cú pháp/mô hình với kiểm tra nội dung đã lưu.
3. Nhận diện thay đổi có nguy cơ phá vỡ Looks, dashboards và Explore.
4. Phân tích tác động của đổi tên, xóa field, đổi Explore và thay đổi SQL.
5. Đọc lỗi từ LookML validation và Content Validator.
6. Chọn cách thay đổi ít ảnh hưởng, giữ tương thích khi cần.
7. Kết hợp validation, chạy thử truy vấn và kiểm tra quyền truy cập.
8. Lập checklist và ghi nhận bằng chứng trước khi deploy LookML.

## 1. Hai loại kiểm tra giải quyết hai câu hỏi khác nhau

### 1.1. LookML validation: mã mô hình có hợp lệ không?

LookML validation kiểm tra project LookML hiện tại. Nó giúp phát hiện lỗi như:

- Cú pháp LookML sai, thiếu dấu ngoặc hoặc đóng block không đúng.
- Khai báo dimension, measure, view, Explore hoặc parameter không hợp lệ.
- Tham chiếu tới field hoặc object không tồn tại trong project.
- Khai báo quan hệ, join hoặc field reference không đúng.
- Một số vấn đề trong cấu trúc model và SQL LookML mà validator có thể xác định.

Ví dụ, nếu một measure tham chiếu tới orders.net_sales nhưng view orders không có field net_sales, validation có thể báo tham chiếu không hợp lệ.

LookML validation trả lời câu hỏi: **project có thể được hiểu và biên dịch theo các định nghĩa LookML hiện tại hay không?**

### 1.2. Content Validator: nội dung đã lưu có còn tham chiếu hợp lệ không?

Content Validator kiểm tra các nội dung Looker đã lưu, chẳng hạn Looks và dashboards, để tìm tham chiếu tới field hoặc cấu trúc Explore không còn hợp lệ sau thay đổi mô hình.

Ví dụ:

- Một Look đã lưu dùng field orders.status.
- Một dashboard có filter dựa trên orders.status.
- Developer đổi tên hoặc xóa dimension status.
- LookML project vẫn validation thành công vì không còn tham chiếu orders.status trong mã LookML.
- Content Validator có thể chỉ ra những nội dung đã lưu vẫn gọi field cũ.

Content Validator trả lời câu hỏi: **nội dung người dùng đã lưu có còn tham chiếu được tới mô hình sau thay đổi hay không?**

### 1.3. Còn cần kiểm tra truy vấn và dữ liệu

Hai công cụ trên không chứng minh rằng mọi kết quả nghiệp vụ đều đúng. Sau khi cả hai kiểm tra đạt, vẫn cần chạy các Explore hoặc dashboard quan trọng để xác minh:

- SQL sinh ra có chạy được trên database không.
- Join có làm nhân bản dòng không.
- Measure có giữ đúng grain và phép tổng hợp không.
- Filter, timezone, access filter và quyền truy cập có hoạt động đúng không.
- Kết quả có khớp số liệu kiểm soát từ nguồn không.

Một thay đổi có thể hợp lệ về cú pháp và không làm nội dung đã lưu bị lỗi, nhưng vẫn thay đổi ý nghĩa doanh thu hoặc số lượng. Đó là lý do cần một lớp kiểm thử nghiệp vụ riêng.

## 2. Phạm vi và đầu vào của từng công cụ

| Công cụ/hoạt động | Đầu vào chính | Tìm vấn đề gì? | Không chứng minh được điều gì? |
|---|---|---|---|
| LookML validation | Project LookML trong môi trường đang phát triển | Cú pháp, định nghĩa, tham chiếu giữa các object trong project | Mọi Look/dashboard đã lưu đều còn chạy đúng |
| Content Validator | Nội dung đã lưu và định nghĩa Looker tương ứng | Nội dung tham chiếu field/Explore không còn hợp lệ | Kết quả số liệu, hiệu năng hoặc logic nghiệp vụ đúng |
| Chạy query trong Explore | Explore, field, filter và quyền người chạy | SQL thực thi, kết quả và lỗi truy vấn trong tình huống cụ thể | Tất cả dashboard và mọi tổ hợp filter đều đúng |
| Kiểm thử nghiệp vụ | Kết quả truy vấn và số liệu nguồn/đối soát | Tổng, grain, logic KPI, thời gian và phân quyền | Không có nội dung đã lưu nào khác bị ảnh hưởng |

Không nên gọi chung tất cả các bước này là “validate LookML”. Hãy ghi rõ loại kiểm tra và bằng chứng tương ứng trong checklist thay đổi.

## 3. Kịch bản thực hành: đổi tên một dimension

### 3.1. LookML trước thay đổi

Giả sử view orders có dimension trạng thái:

~~~lookml
view: orders {
  sql_table_name: analytics.orders ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
  }

  measure: order_count {
    type: count
  }
}
~~~

Một số Looks và dashboard đã lưu dùng field orders.status để:

- Hiển thị số đơn theo trạng thái.
- Lọc các đơn paid, pending hoặc cancelled.
- Tạo dashboard filter điều khiển nhiều tile.
- Tạo bảng chi tiết đơn hàng.

### 3.2. LookML sau khi đổi tên field

Developer đổi field thành order_status:

~~~lookml
dimension: order_status {
  type: string
  sql: ${TABLE}.status ;;
}
~~~

Ở cấp project, định nghĩa mới có thể hợp lệ. Nếu không có object LookML nào còn tham chiếu orders.status, LookML validation có thể thành công.

Nhưng các nội dung đã lưu vẫn gọi orders.status. Đây là thay đổi có nguy cơ phá vỡ tương thích.

### 3.3. Cách ít ảnh hưởng hơn: đổi label, giữ field name

Nếu chỉ muốn người dùng nhìn thấy tên thân thiện hơn, giữ tên field và thay label:

~~~lookml
dimension: status {
  label: "Trạng thái đơn"
  type: string
  sql: ${TABLE}.status ;;
}
~~~

Field reference vẫn là orders.status, nên các nội dung đã lưu tiếp tục tham chiếu cùng field. Đây thường là lựa chọn an toàn khi yêu cầu chỉ là đổi cách hiển thị.

Nếu thật sự cần đổi field name vì quy ước mô hình, phải tìm và cập nhật nội dung phụ thuộc trước khi loại field cũ.

### 3.4. Thay đổi SQL nhưng giữ field name

Ví dụ sửa biểu thức SQL của total_sales để trừ chiết khấu:

~~~lookml
measure: total_sales {
  type: sum
  sql: ${TABLE}.sales_amount - ${TABLE}.discount_amount ;;
}
~~~

Tên field không đổi, vì vậy Content Validator có thể không báo nội dung bị hỏng do tham chiếu. Tuy nhiên kết quả của mọi Look/dashboard dùng total_sales đã thay đổi về ý nghĩa.

Đây là ví dụ cho thấy Content Validator không phải công cụ phát hiện mọi tác động nghiệp vụ. Thay đổi biểu thức SQL cần kiểm thử số liệu và thông báo thay đổi định nghĩa KPI cho người dùng liên quan.

## 4. Những thay đổi có thể ảnh hưởng tới nội dung

| Loại thay đổi LookML | LookML validation | Content Validator | Kiểm thử nghiệp vụ |
|---|---|---|---|
| Thiếu dấu ngoặc hoặc sai cú pháp | Có thể phát hiện | Không phải mục tiêu chính | Chưa thể chạy cho tới khi sửa |
| Field reference sai trong LookML | Có thể phát hiện | Có thể không liên quan | Chạy query sau khi sửa |
| Đổi tên dimension đang được nội dung lưu sử dụng | Có thể vẫn đạt nếu project không tham chiếu tên cũ | Có thể phát hiện nội dung dùng field cũ | Phải chạy lại nội dung đã sửa |
| Xóa field đang được Look/dashboard sử dụng | Project có thể vẫn hợp lệ | Có thể phát hiện tham chiếu bị hỏng | Phải xác nhận field thay thế cho kết quả đúng |
| Đổi label, giữ nguyên field name | Thường đạt | Thường không tạo tham chiếu hỏng | Kiểm tra cách hiển thị nếu cần |
| Đổi SQL nhưng giữ field name | Có thể đạt | Thường không phát hiện thay đổi ngữ nghĩa | Bắt buộc đối soát số liệu |
| Đổi join hoặc relationship | Có thể phát hiện một số lỗi cấu trúc | Có thể không thấy nội dung tham chiếu sai | Kiểm tra fan-out, grain và tổng |
| Đổi tên hoặc xóa Explore | Có thể đạt nếu project không còn tham chiếu | Có thể phát hiện nội dung dùng Explore cũ | Chạy các Explore và dashboard đã chuyển |
| Thay đổi access_filter hoặc quyền truy cập | Có thể đạt | Không thay thế kiểm tra quyền | Kiểm thử bằng vai trò người dùng phù hợp |

Bảng này mô tả phạm vi điển hình, không phải cam kết mọi lỗi đều được một công cụ phát hiện. Kết quả phụ thuộc loại nội dung, trạng thái project và khả năng truy cập của người chạy validator.

## 5. Chạy LookML validation trong môi trường phát triển

### 5.1. Chuẩn bị trước khi validate

1. Mở project LookML trong IDE.
2. Xác nhận đang ở Development Mode.
3. Kiểm tra đúng branch hoặc thay đổi đang chuẩn bị.
4. Lưu các file LookML cần kiểm tra.
5. Xem diff để biết view, field, Explore, join hoặc measure nào đã thay đổi.
6. Ghi lại những field name có thể đang được nội dung đã lưu sử dụng.

Không validate một branch khác với branch dự định deploy. Kết quả đạt trên một trạng thái mã không chứng minh trạng thái mã khác cũng đạt.

### 5.2. Validate project

Trong Looker IDE, dùng thao tác **Validate LookML** hoặc chức năng validation tương ứng của phiên bản đang dùng. Tùy cấu hình project, có thể validate toàn project hoặc phạm vi model liên quan.

Khi có lỗi:

1. Đọc thông báo và vị trí file/field.
2. Xác định lỗi cú pháp, tham chiếu, cấu trúc hay SQL.
3. Sửa lỗi ở định nghĩa gốc.
4. Chạy validation lại.
5. Không bỏ qua warning nếu warning liên quan tới field, join hoặc quan hệ mà thay đổi đang tác động.

Tên menu và chi tiết thông báo có thể khác theo phiên bản Looker. Hãy dùng chức năng validation trong IDE hiện tại và lưu lại lỗi quan trọng trước/sau khi sửa.

### 5.3. Kiểm tra tham chiếu nội bộ

Ví dụ một measure dùng field khác trong cùng view:

~~~lookml
dimension: net_sales {
  type: number
  sql: ${TABLE}.sales_amount - ${TABLE}.discount_amount ;;
}

measure: total_net_sales {
  type: sum
  sql: ${net_sales} ;;
}
~~~

Nếu đổi tên net_sales thành net_revenue nhưng quên cập nhật tham chiếu, validation có thể phát hiện tham chiếu LookML không còn hợp lệ.

Đây là lỗi trong project. Nó khác với một Look đã lưu tham chiếu orders.net_sales, vốn thuộc phạm vi kiểm tra nội dung đã lưu.

## 6. Chạy Content Validator sau thay đổi mô hình

### 6.1. Khi nào cần chạy?

Nên chạy Content Validator khi thay đổi có thể ảnh hưởng tới nội dung người dùng:

- Đổi tên hoặc xóa dimension/measure.
- Đổi tên view hoặc Explore.
- Di chuyển field giữa các view hoặc thay đổi quan hệ.
- Thay đổi cấu trúc khiến field reference cũ không còn hợp lệ.
- Dọn dẹp field cũ hoặc thay thế một Explore.

Ngay cả khi LookML validation đạt, vẫn nên kiểm tra nội dung nếu thay đổi có thể ảnh hưởng saved Looks hoặc dashboards.

### 6.2. Quy trình tổng quát

1. Xác nhận project/model đang kiểm tra là trạng thái dự định triển khai.
2. Mở **Content Validator** từ giao diện Looker theo quyền được cấp.
3. Chọn phạm vi nội dung cần kiểm tra nếu giao diện hỗ trợ lựa chọn.
4. Chạy kiểm tra và chờ danh sách kết quả.
5. Phân loại lỗi theo model, Explore, field và nội dung bị ảnh hưởng.
6. Mở từng Look hoặc dashboard quan trọng để hiểu field/filter nào đang bị tham chiếu.
7. Quyết định sửa nội dung, giữ field tương thích hoặc thay đổi mô hình.
8. Chạy Content Validator lại để xác nhận lỗi tham chiếu đã được xử lý.

Vị trí menu, bộ lọc phạm vi và quyền sử dụng có thể phụ thuộc phiên bản Looker và cấu hình quản trị. Nếu không thấy Content Validator, kiểm tra quyền và hỏi Looker administrator; không suy luận rằng không có nội dung bị ảnh hưởng.

### 6.3. Đọc kết quả

Một kết quả có ích cần cho biết nội dung nào đang có vấn đề và tham chiếu nào không còn hợp lệ. Khi rà soát, ghi lại:

- Tên nội dung và đường dẫn/Space.
- Loại nội dung: Look hay dashboard.
- Model và Explore được tham chiếu.
- Field hoặc filter đang bị thiếu/không hợp lệ.
- Chủ sở hữu hoặc nhóm chịu trách nhiệm nếu có.
- Hành động dự kiến và trạng thái sửa.

Không xóa nội dung chỉ vì validator báo lỗi. Trước tiên xác định nội dung còn được sử dụng hay không, người sở hữu là ai và có nội dung thay thế hay chưa.

## 7. Xử lý nội dung bị ảnh hưởng

### 7.1. Ưu tiên giữ tương thích khi thay đổi chỉ là tên hiển thị

Nếu chỉ đổi cách gọi field, dùng label để giữ field name. Cách này giảm số nội dung phải sửa và giữ ổn định các query đã lưu.

Ví dụ:

~~~lookml
dimension: status {
  label: "Trạng thái đơn hàng"
  type: string
  sql: ${TABLE}.status ;;
}
~~~

Sau thay đổi, kiểm tra Explore và một vài dashboard tiêu biểu để xác nhận label mới hiển thị như mong đợi.

### 7.2. Khi cần đổi field name thật

Nếu field mới có ý nghĩa khác hoặc tên cũ không còn phù hợp:

1. Tạo field mới với tên và mô tả rõ.
2. Xác định danh sách Looks/dashboards dùng field cũ từ Content Validator.
3. Chọn nội dung quan trọng và có người sở hữu để cập nhật.
4. Thay field cũ bằng field mới trong query, filter, sort, pivot và dashboard filter.
5. Chạy lại nội dung sau sửa.
6. Kiểm tra kết quả, định dạng và tương tác.
7. Chỉ loại field cũ khi đã xử lý các phụ thuộc và có kế hoạch tương thích phù hợp.

Nếu có thể, triển khai theo giai đoạn: bổ sung field mới, chuyển nội dung, theo dõi việc sử dụng, rồi mới loại field cũ. Không xóa field cũ ngay trong cùng thay đổi khi chưa biết số lượng nội dung đang phụ thuộc.

### 7.3. Nếu nội dung không còn được dùng

Với Look hoặc dashboard cũ:

- Xác nhận với chủ sở hữu hoặc người quản trị Space.
- Kiểm tra có dashboard khác nhúng hoặc liên kết nội dung đó không.
- Tuân thủ quy trình lưu trữ/xóa nội dung của tổ chức.
- Ghi lại quyết định và người phê duyệt nếu quy trình nội bộ yêu cầu.

Content Validator chỉ giúp tìm nội dung có tham chiếu lỗi; nó không tự quyết định nội dung nào còn giá trị kinh doanh.

### 7.4. Phân biệt lỗi tham chiếu với thay đổi số liệu

Nếu một field vẫn tồn tại nhưng SQL của nó đổi, Content Validator có thể không có lỗi vì tham chiếu vẫn hợp lệ. Khi đó phải dùng đối soát:

- So sánh kết quả trước/sau trên cùng thời điểm và filter.
- Kiểm tra số dòng và grain sau join.
- Đối chiếu tổng theo các dimension quan trọng.
- Xác nhận định nghĩa measure với chủ sở hữu KPI.
- Cập nhật mô tả hoặc tài liệu thay đổi nếu ý nghĩa chỉ số đổi.

## 8. Chạy thử Explore và dashboard sau validation

### 8.1. Chọn truy vấn đại diện

Với thay đổi trong view Orders, chọn các truy vấn đại diện:

- Tổng số đơn và tổng giá trị đơn.
- Số đơn theo Status.
- Doanh thu theo tháng tạo đơn.
- Doanh thu theo khu vực.
- Một truy vấn có join tới Customer hoặc Product nếu thay đổi liên quan quan hệ.
- Một truy vấn có filter, sort hoặc pivot dùng field bị đổi.

Không chỉ chạy một truy vấn tổng nếu thay đổi tác động tới nhiều field và cách nhóm.

### 8.2. Kiểm tra SQL và kết quả

Trong Explore:

1. Chọn đúng model và Explore.
2. Chạy các field và filter liên quan.
3. Xem SQL được sinh ra nếu cần.
4. Xác nhận query thực thi thành công.
5. So sánh kết quả với mốc đối soát.
6. Kiểm tra NULL, timezone, distinct count và tổng cộng.
7. Lưu lại query hoặc bằng chứng kiểm tra theo quy trình nhóm.

Một query chạy thành công chỉ chứng minh tổ hợp field/filter đó hoạt động. Nó không chứng minh mọi nội dung đã lưu đều đúng hoặc mọi vai trò người dùng đều có quyền như nhau.

### 8.3. Kiểm tra quyền truy cập

Nếu thay đổi liên quan access_filter, access_grant, model set hoặc quyền Space:

- Kiểm thử bằng vai trò người dùng đại diện.
- Xác nhận người dùng chỉ thấy dữ liệu đúng phạm vi.
- Kiểm tra dashboard có dùng user attributes hoặc filter theo người dùng.
- Đảm bảo nội dung không bị lộ dữ liệu khi chạy bằng tài khoản có quyền rộng hơn.

Không dùng tài khoản developer có quyền cao để kết luận trải nghiệm của người dùng cuối đã đúng.

## 9. Phân loại mức độ ảnh hưởng và ưu tiên xử lý

| Mức | Ví dụ | Hành động |
|---|---|---|
| Thấp | Đổi label, description, group label; giữ nguyên field reference và logic | LookML validation, kiểm tra hiển thị |
| Trung bình | Thêm dimension/measure mới, bổ sung timeframe hoặc field không phá field cũ | LookML validation, Content Validator khi có thay đổi phụ thuộc, query smoke test |
| Cao | Đổi tên/xóa field, view hoặc Explore đang được sử dụng | LookML validation, Content Validator, cập nhật nội dung phụ thuộc, chạy thử và đối soát |
| Rất cao | Đổi join, grain, primary key, measure logic, access filter hoặc định nghĩa KPI dùng chung | Đầy đủ hai validator, query/permission tests, đối soát nghiệp vụ, kế hoạch triển khai và truyền thông |

Mức độ ảnh hưởng không chỉ phụ thuộc số dòng LookML thay đổi. Một field được dùng trong dashboard điều hành hoặc KPI toàn công ty có thể có rủi ro cao dù chỉ sửa một dòng.

## 10. Quy trình kiểm tra trước khi deploy

Một quy trình có thể lặp lại:

1. **Ghi nhận thay đổi:** mô tả file, view, Explore, field và lý do sửa.
2. **Phân tích phụ thuộc:** xác định nội dung đã lưu và nhóm người dùng có thể bị ảnh hưởng.
3. **Xem diff:** kiểm tra field name, SQL, join, relationship, primary key và quyền.
4. **LookML validation:** sửa lỗi cú pháp, cấu trúc và tham chiếu nội bộ.
5. **Content Validator:** tìm nội dung đã lưu tham chiếu tới cấu trúc bị đổi.
6. **Cập nhật nội dung:** sửa Look/dashboard hoặc giữ tương thích trong LookML.
7. **Chạy thử Explore:** kiểm tra SQL, filter, join và kết quả.
8. **Đối soát nghiệp vụ:** so sánh KPI, tổng và phân bổ với nguồn.
9. **Kiểm tra quyền:** chạy bằng vai trò người dùng phù hợp nếu có thay đổi bảo mật.
10. **Lưu bằng chứng:** kết quả validator, danh sách nội dung sửa và truy vấn kiểm thử.
11. **Deploy theo quy trình:** chỉ triển khai khi các bước bắt buộc đạt và người phụ trách đã xem xét.

### Mẫu ghi nhận thay đổi

| Hạng mục | Giá trị cần ghi |
|---|---|
| Change ID | Mã thay đổi/PR |
| Model/Explore | Object bị tác động |
| Field cũ → mới | Tên field trước và sau |
| LookML validation | Pass/Fail và lỗi còn lại |
| Content Validator | Số nội dung lỗi, đã xử lý, còn tồn |
| Query smoke test | Truy vấn đã chạy và kết quả |
| Business reconciliation | Chỉ số đã đối chiếu và sai lệch |
| Permission test | Vai trò đã kiểm thử |
| Owner/approver | Người chịu trách nhiệm |
| Deployment decision | Ready / Hold |

Không điền Pass nếu chỉ mới mở công cụ mà chưa chạy kiểm tra. Ghi rõ phạm vi nào đã kiểm tra và phạm vi nào chưa kiểm tra.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| LookML validation đạt nhưng dashboard lỗi | Saved content vẫn tham chiếu field đã đổi/xóa | Chạy Content Validator và sửa nội dung phụ thuộc |
| Content Validator không báo lỗi nhưng KPI thay đổi | SQL hoặc logic measure đổi, field name vẫn còn | Đối soát nghiệp vụ trước/sau |
| Validation báo field không tồn tại | Tham chiếu nội bộ sai hoặc đổi tên chưa cập nhật | Sửa reference trong LookML rồi validate lại |
| Một số Looks lỗi nhưng dashboard chính chạy | Chưa kiểm tra toàn bộ nội dung hoặc có nhiều phiên bản nội dung | Rà soát danh sách kết quả theo Space/owner |
| Content Validator không truy cập được | Thiếu quyền hoặc sai phạm vi môi trường | Xác nhận quyền và model/project đang kiểm tra |
| Nội dung sửa xong vẫn lỗi | Chưa cập nhật filter, sort, pivot hoặc dashboard filter | Mở nội dung, kiểm tra tất cả field reference rồi chạy lại |
| Dashboard chạy nhưng số liệu bị nhân | Join/relationship làm thay đổi grain | Kiểm tra khóa, cardinality, fan-out và tổng đối soát |
| Query chạy với developer nhưng người dùng không chạy được | Khác biệt quyền model, Explore, access filter hoặc dữ liệu | Kiểm thử bằng vai trò đại diện |
| Field cũ bị xóa quá sớm | Chưa xác định phụ thuộc | Khôi phục tương thích, chuyển nội dung theo giai đoạn |
| Dùng Content Validator như kiểm thử dữ liệu | Nhầm kiểm tra reference với kiểm tra kết quả | Bổ sung query smoke test và business reconciliation |

### 11.1. Câu hỏi chẩn đoán

Khi có lỗi sau thay đổi, hãy hỏi:

- LookML project có validate thành công không?
- Nội dung nào tham chiếu field hoặc Explore đã đổi?
- Lỗi là reference không tồn tại hay SQL thực thi thất bại?
- Field vẫn tồn tại nhưng định nghĩa measure có đổi không?
- Nội dung đã được cập nhật trong đúng môi trường chưa?
- Có filter, sort, pivot hoặc dashboard filter phụ thuộc field cũ không?
- Người dùng cuối có cùng quyền với developer không?
- Kết quả có khớp dữ liệu nguồn và định nghĩa KPI không?

## 12. Bài tập thực hành

Dùng tình huống sau. Một project LookML có view Orders với field orders.status và measure orders.total_sales. Ba nội dung đã lưu:

- Look A: nhóm orders.total_sales theo orders.status.
- Dashboard B: có filter orders.status điều khiển hai tile.
- Look C: chỉ dùng orders.total_sales theo orders.created_month.

Developer đổi tên orders.status thành orders.order_status, giữ nguyên SQL nguồn. Đồng thời sửa biểu thức total_sales để trừ discount_amount, nhưng giữ nguyên tên measure.

### Bài 1 — Phân biệt hai validator

Nêu câu hỏi mà LookML validation trả lời và câu hỏi mà Content Validator trả lời trong tình huống trên.

### Bài 2 — Dự đoán kết quả

1. Project có thể LookML validation thành công không? Vì sao?
2. Nội dung nào có nguy cơ bị ảnh hưởng bởi đổi tên status?
3. Look C có thể không có lỗi tham chiếu nào dù kết quả doanh thu thay đổi không?

### Bài 3 — Chọn cách thay đổi

Nếu yêu cầu chỉ là đổi nhãn hiển thị của status thành “Trạng thái đơn hàng”, hãy viết cách thay đổi LookML ít ảnh hưởng nhất.

### Bài 4 — Xử lý đổi tên field thật

Nếu bắt buộc đổi status thành order_status:

1. Cần tìm nội dung nào?
2. Cần cập nhật những vị trí nào trong dashboard?
3. Khi nào mới nên xóa field cũ?

### Bài 5 — Kiểm tra thay đổi measure

Vì total_sales giữ nguyên tên nhưng SQL đã trừ chiết khấu:

1. Content Validator có thể không phát hiện điều gì?
2. Cần kiểm tra số liệu nào?
3. Vì sao phải xác nhận lại định nghĩa KPI?

### Bài 6 — Phân loại công cụ

Với mỗi việc sau, chọn LookML validation, Content Validator hay query/business test:

- Thiếu dấu đóng block trong LookML.
- Look đã lưu dùng field vừa xóa.
- Tổng doanh thu đổi sau khi sửa SQL.
- Dashboard filter trỏ tới field cũ.
- Join làm số đơn bị nhân đôi.
- Một người dùng không thấy dữ liệu của khu vực mình.

### Bài 7 — Lập kế hoạch triển khai

Viết thứ tự các bước từ xem diff đến deploy. Nêu bằng chứng phải lưu ở mỗi bước và điều kiện khiến quyết định deploy chuyển thành Hold.

### Bài 8 — Đánh giá phạm vi kiểm tra

Một nhóm chỉ chạy LookML validation và thấy Pass. Họ kết luận mọi dashboard đều an toàn.

1. Kết luận đó thiếu bước nào?
2. Content Validator bổ sung bằng chứng gì?
3. Những kiểm tra nào vẫn phải làm thủ công?
4. Viết một câu báo cáo trạng thái chính xác khi chỉ mới LookML validation đạt.

## 13. Gợi ý tự đối chiếu

### Bài 1

- LookML validation kiểm tra project LookML có cú pháp, cấu trúc và tham chiếu nội bộ hợp lệ không.
- Content Validator tìm nội dung đã lưu bị ảnh hưởng bởi field hoặc Explore không còn hợp lệ.

### Bài 2

- Project có thể validation thành công nếu toàn bộ tham chiếu LookML đã được đổi sang orders.order_status.
- Look A và Dashboard B có nguy cơ lỗi vì dùng orders.status.
- Look C vẫn tham chiếu total_sales hợp lệ, nhưng kết quả có thể đổi vì SQL measure đã thay đổi.

### Bài 3

Giữ field name, đổi label:

~~~lookml
dimension: status {
  label: "Trạng thái đơn hàng"
  type: string
  sql: ${TABLE}.status ;;
}
~~~

Các nội dung đang dùng orders.status tiếp tục tham chiếu field cũ.

### Bài 4

- Tìm Looks, dashboards và nội dung đã lưu dùng orders.status.
- Cập nhật query field, filter, dashboard filter, tile và các vị trí phụ thuộc.
- Chạy Content Validator lại và mở nội dung quan trọng để chạy thử.
- Chỉ xóa field cũ sau khi phụ thuộc đã được chuyển và người sở hữu xác nhận.

### Bài 5

- Content Validator có thể không báo lỗi vì tên total_sales vẫn tồn tại.
- So sánh tổng gross sales, discount và net sales; kiểm tra theo Region, tháng, trạng thái và các dimension quan trọng.
- Xác nhận measure mới có đúng định nghĩa doanh thu thuần và không trừ chiết khấu hai lần.

### Bài 6

| Việc | Công cụ chính |
|---|---|
| Thiếu dấu đóng block | LookML validation |
| Look đã lưu dùng field vừa xóa | Content Validator |
| Tổng doanh thu đổi sau khi sửa SQL | Query/business test |
| Dashboard filter trỏ field cũ | Content Validator, sau đó mở dashboard xác minh |
| Join làm số đơn bị nhân đôi | Query/business test |
| Người dùng không thấy dữ liệu khu vực mình | Permission/access test bằng vai trò người dùng |

Một số tình huống cần phối hợp nhiều bước. Ví dụ Content Validator tìm dashboard bị ảnh hưởng, nhưng query test mới xác nhận dashboard đã sửa chạy và trả số đúng.

### Bài 7

Trình tự hợp lý:

1. Ghi nhận change ID và diff.
2. Phân tích field/object phụ thuộc.
3. Chạy LookML validation.
4. Chạy Content Validator.
5. Sửa nội dung bị ảnh hưởng và chạy lại validator.
6. Chạy Explore/dashboard smoke test.
7. Đối soát số liệu và kiểm tra quyền.
8. Lưu bằng chứng, người duyệt và quyết định deploy.

Chuyển sang Hold nếu còn lỗi LookML, nội dung quan trọng chưa sửa, query thất bại, số liệu lệch chưa giải thích hoặc quyền truy cập chưa được xác minh.

### Bài 8

- Kết luận thiếu Content Validator và kiểm tra truy vấn/nội dung.
- Content Validator bổ sung danh sách Looks/dashboards có tham chiếu không còn hợp lệ.
- Vẫn phải chạy query, đối soát KPI, kiểm tra join, filter, timezone và quyền.
- Câu báo cáo chính xác: “LookML validation đã Pass trên project/branch hiện tại; nội dung đã lưu và kết quả dashboard chưa được kiểm tra, nên chưa thể kết luận thay đổi an toàn để deploy.”

**Ghi nhớ:** LookML validation kiểm tra mã mô hình; Content Validator tìm nội dung đã lưu bị ảnh hưởng bởi thay đổi field hoặc Explore. Cả hai không thay thế việc chạy truy vấn, đối soát KPI và kiểm tra quyền. Hãy xem diff, validate project, rà soát nội dung phụ thuộc, sửa và chạy thử trước khi deploy.

