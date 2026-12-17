# Thiết lập kiểm tra schema, kiểu dữ liệu và miền giá trị

Một bảng dữ liệu có thể đọc được bằng Python hoặc R mà vẫn **không đủ tin cậy để phân tích**. Cột số tiền bị lưu thành chuỗi, thời gian không có múi giờ, trạng thái đặt thuê xuất hiện giá trị lạ hoặc số ngày thuê bằng số âm đều có thể làm KPI sai, kiểm định giả thuyết lệch và mô hình dự báo học từ tín hiệu không hợp lệ.

Trong chương **Chất lượng dữ liệu** của học phần **DATA_ANALYTICS**, chúng ta học cách xây dựng các phép kiểm tra có thể chạy lặp lại trước khi dùng dữ liệu. Mục tiêu của học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Vì vậy, kiểm tra dữ liệu phải gắn với **ý nghĩa nghiệp vụ** của trường dữ liệu và **rủi ro đối với quyết định** chứ không dừng ở việc đọc file thành công.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kiểm tra **schema**, **kiểu dữ liệu**, **miền giá trị** và **quy tắc liên trường**.
2. Viết một **data contract** quy định tên cột, kiểu logic, nullability, đơn vị, định dạng và giá trị được phép.
3. Kiểm tra cột thiếu/thừa, giá trị khuyết, định dạng mã định danh, thời gian, số nguyên và danh mục.
4. Triển khai quy trình **kiểm tra → ghi nhận lỗi → cách ly hoặc chặn → sửa ở nguồn → kiểm tra lại**.
5. Dùng pandas để tạo báo cáo lỗi ở cấp bản ghi, tránh chuyển kiểu âm thầm làm mất bằng chứng.
6. Xác định phép kiểm tra nào phải **fail**, phép nào chỉ **warn**, ai chịu trách nhiệm và cách theo dõi lỗi qua các lần nạp dữ liệu.

## 2. Ba lớp kiểm tra cốt lõi

| Lớp kiểm tra | Câu hỏi | Ví dụ lỗi | Hệ quả với phân tích |
|---|---|---|---|
| **Schema (cấu trúc)** | Có đúng bảng, tên cột, số cột và cấu trúc được thỏa thuận không? | Thiếu cột giá thuê; đổi tên **booking_id** thành **order_id** | Job thất bại hoặc ghép sai dữ liệu |
| **Kiểu dữ liệu (type)** | Mỗi giá trị có biểu diễn và kiểu logic đúng không? | **rental_days = "hai"**, ngày **2026-11-31**, số tiền ghi "100.000đ" | Tính toán lỗi, chuyển đổi mất dữ liệu, sắp xếp sai |
| **Miền giá trị (domain)** | Giá trị có nằm trong tập hoặc khoảng được phép không? | **status = "finished"** ngoài danh mục; **rental_days = −1** | KPI, phân nhóm hoặc trạng thái nghiệp vụ sai |

Ngoài ba lớp trên, dữ liệu thường cần thêm các kiểm tra:

- **Tính đầy đủ:** cột bắt buộc có giá trị không; tỷ lệ thiếu là bao nhiêu?
- **Tính duy nhất:** một mã đơn có xuất hiện nhiều lần khi mô hình dữ liệu quy định một dòng/một đơn không?
- **Tính nhất quán liên trường:** giảm giá có vượt giá trị đơn trước giảm không?
- **Tính tham chiếu:** mã khách hoặc mã sản phẩm có tồn tại trong bảng danh mục tương ứng không?
- **Tính kịp thời và phân phối:** dữ liệu có cập nhật đúng kỳ, số dòng và tỷ lệ trạng thái có biến động bất thường không?

Ba lớp đầu giúp xác lập **hợp đồng của từng trường**; các lớp tiếp theo đảm bảo trường đó có ý nghĩa đúng trong toàn bộ bảng và quy trình kinh doanh.

### 2.1. Schema khác kiểu dữ liệu thế nào?

Schema là bản mô tả cấu trúc: tên cột nào cần có, thứ tự có quan trọng không, cột nào được bổ sung, bảng thuộc phiên bản nào. Kiểu dữ liệu nói về nội dung bên trong từng cột: chuỗi định danh, số nguyên, số thập phân chính xác, boolean, thời gian có múi giờ.

Ví dụ có đủ cột **daily_rate_vnd** chưa có nghĩa là dữ liệu hợp lệ: cột đó có thể chứa **"200000"**, **"200.000"**, **"miễn phí"** hoặc **−100**. Chỉ giá trị **"200000"** có thể chuyển thành số nguyên theo quy ước ví dụ này; còn việc số đó có hợp lệ hay không lại là câu hỏi về **miền giá trị**.

Một thay đổi schema có thể hợp lệ về mặt nghiệp vụ. Chẳng hạn bổ sung cột **coupon_code** là một thay đổi mở rộng có thể được cho phép; xóa cột **status** mà không thông báo là thay đổi phá vỡ hợp đồng. Vì vậy cần **chính sách tương thích schema** và phiên bản, thay vì mặc định mọi thay đổi đều sai.

### 2.2. Kiểu vật lý khác kiểu logic

Một file CSV lưu các trường dưới dạng văn bản; thư viện đọc dữ liệu có thể suy luận kiểu tự động. Nhưng **kiểu logic** mới quyết định cách sử dụng:

| Trường | Kiểu vật lý thường thấy | Kiểu logic nên áp dụng | Điều cần tránh |
|---|---|---|---|
| **booking_id** | Chuỗi hoặc số trong CSV | Mã định danh dạng chuỗi | Chuyển thành số làm mất số 0 đầu hoặc định dạng mã |
| **rental_days** | Chuỗi **"3"** | Số nguyên, số ngày | Chấp nhận **3,5** ngày khi hợp đồng chỉ cho số nguyên |
| **daily_rate_vnd** | Chuỗi **"200000"** | Số tiền VND nguyên hoặc kiểu decimal chính xác | Tính tiền bằng số thực dấu phẩy động không kiểm soát |
| **created_at** | Chuỗi ISO 8601 | Timestamp UTC có múi giờ | Trộn giờ địa phương và UTC mà không chuyển đổi |
| **status** | Chuỗi | Nhóm giá trị đóng (enum) | Tự coi mọi chuỗi lạ là trạng thái hợp lệ |
| **is_test_account** | **"true" / "false"** | Boolean ba trạng thái nếu cho phép thiếu | Chuyển mọi chuỗi không rỗng thành **True** |

Thư viện có thể đọc một cột ngày lỗi thành **object/string** mà không báo động; cũng có thể suy số nguyên thành số thực chỉ vì có giá trị khuyết. **Đọc được dữ liệu không đồng nghĩa đã xác thực kiểu logic.**

## 3. Tạo data contract trước khi viết quy tắc kiểm tra

Giả sử nền tảng đặt thuê thiết bị xuất bảng **bookings** từ hệ thống nghiệp vụ. Mỗi bản ghi được kỳ vọng tương ứng **một đơn**, khóa đơn là duy nhất. Dữ liệu và ngưỡng trong bài **hoàn toàn giả định**, nhằm minh họa cách xây dựng kiểm tra; không phải chính sách thực tế của doanh nghiệp.

### 3.1. Định nghĩa các trường

| Trường | Bắt buộc? | Kiểu logic và biểu diễn đầu vào | Miền giá trị / quy tắc | Ý nghĩa nghiệp vụ |
|---|---|---|---|---|
| **booking_id** | Có | Chuỗi **BK-** theo sau đúng 3 chữ số ASCII | Khớp **BK-[0-9]{3}**; duy nhất trong bảng | Mã đơn, không dùng làm phép toán |
| **user_id** | Có | Chuỗi **U-** theo sau đúng 3 chữ số ASCII | Khớp **U-[0-9]{3}** | Mã người thuê |
| **created_at** | Có | Chuỗi **YYYY-MM-DDTHH:MM:SSZ**, phân tích thành UTC timestamp | Ngày/giờ tồn tại trên lịch; có thể bổ sung quy tắc không ở tương lai | Thời điểm tạo đơn |
| **status** | Có | Chuỗi phân loại chữ thường | Một trong **pending**, **confirmed**, **cancelled** | Trạng thái theo hợp đồng nguồn |
| **rental_days** | Có | Số nguyên thập phân | Từ **1 đến 30 ngày** | Thời lượng thuê |
| **daily_rate_vnd** | Có | Số nguyên thập phân, đơn vị VND | Từ **50.000 đến 5.000.000 VND/ngày** | Đơn giá áp dụng |
| **discount_vnd** | Có | Số nguyên thập phân, đơn vị VND | Từ **0** và không lớn hơn **rental_days × daily_rate_vnd** | Chiết khấu trên đơn |

Các khoảng ngày thuê, giá và mã định danh ở bảng là **giả định của bài tập**. Trong dự án thực, phải xác nhận với chủ sở hữu nghiệp vụ; không tự suy rằng mọi đơn dài hơn 30 ngày hay đơn giá 0 luôn là lỗi.

**Quy ước của ví dụ:**

- Bộ dữ liệu có **đúng bảy cột** trên; thứ tự cột không quan trọng. Đây là một hợp đồng schema nghiêm ngặt để minh họa.
- Không có trường nào được phép khuyết; **chuỗi rỗng** hoặc chỉ gồm khoảng trắng cũng bị coi là thiếu.
- Các cột số chỉ chấp nhận chữ số thập phân và dấu âm tùy chọn ở đầu ở bước nhận dạng kiểu. Dấu âm được phép về **mặt cú pháp**, nhưng có thể bị từ chối ở **miền giá trị**. Không chấp nhận ký hiệu tiền, dấu phân cách hàng nghìn hoặc từ mô tả trong cột số.
- Ngày/giờ đầu vào dùng **UTC với hậu tố Z**. Không tự đoán giờ địa phương khi chuỗi không có múi giờ.
- **status** là ba trạng thái được quy định cho **nguồn dữ liệu minh họa**; không tự đổi **completed** thành **confirmed** nếu chưa có bảng ánh xạ chính thức.
- Chiết khấu không được vượt tổng giá trước giảm. Đây là **ràng buộc liên trường**, khác kiểm tra một cột riêng lẻ.

### 3.2. Data contract phải có thêm gì ngoài danh sách cột?

Một hợp đồng dùng trong nhóm dữ liệu nên ghi:

| Thuộc tính | Câu hỏi cần chốt |
|---|---|
| **Nguồn và chủ sở hữu** | Hệ thống nào phát dữ liệu, ai phê duyệt thay đổi? |
| **Đơn vị bản ghi** | Một dòng là một đơn, một trạng thái của đơn hay một sự kiện thay đổi trạng thái? |
| **Khóa và quan hệ** | Khóa duy nhất là gì? Nếu có nhiều phiên bản đơn thì khóa ghép thế nào? |
| **Định nghĩa trường** | Tên, kiểu logic, đơn vị, ý nghĩa null, miền hợp lệ và ví dụ hợp lệ/lỗi |
| **Phiên bản** | Thêm/xóa/đổi trường được thông báo và triển khai tương thích thế nào? |
| **Tần suất, độ trễ** | Nạp theo giờ/ngày, chậm tối đa bao lâu được chấp nhận? |
| **Quy tắc lỗi** | Lỗi nào chặn toàn lô, lỗi nào cách ly bản ghi, lỗi nào cảnh báo? |
| **Kênh xử lý** | Ai nhận cảnh báo, ai sửa ở nguồn, ai xác minh sau sửa? |

Không cần triển khai một hệ thống hợp đồng phức tạp để bắt đầu. Một bảng có phiên bản và owner, được nhóm nguồn dữ liệu và nhóm phân tích cùng xác nhận, đã giúp tránh nhiều lỗi âm thầm.

## 4. Kiểm tra schema: cấu trúc phải được xác nhận trước nội dung

Đối với ví dụ **bookings**, tập cột cần có là:

~~~text
booking_id
user_id
created_at
status
rental_days
daily_rate_vnd
discount_vnd
~~~

Các lỗi cấu trúc thường gặp:

- **Thiếu cột:** cột **discount_vnd** biến mất, khiến tính doanh thu ròng bị thiếu thành phần chiết khấu.
- **Thừa cột không được phép:** nguồn bổ sung **internal_note**, có thể chứa thông tin không nằm trong phạm vi được phép sử dụng.
- **Đổi tên:** **created_at** thành **creation_date**; job dùng tên cũ có thể lỗi hoặc ngầm bỏ cột.
- **Trùng tên cột:** hai cột đều tên **status** khi xuất CSV; cách đọc của các công cụ có thể khác nhau.
- **Đổi cấu trúc lồng nhau:** trường **price.amount** chuyển thành **price.value** trong JSON.

Điều kiện schema thường được viết dạng tập hợp:

\[
\text{Missing} = \text{Required} - \text{Actual}
\]

\[
\text{Unexpected} = \text{Actual} - \text{Allowed}.
\]

Nếu hợp đồng nghiêm ngặt, cần cả **Missing = rỗng** và **Unexpected = rỗng**. Nếu cho phép mở rộng, chỉ cột thiếu hoặc cột bị đổi kiểu phá vỡ hợp đồng mới buộc fail; cột thừa có thể warn và không đưa vào mô hình cho tới khi được duyệt.

**Điểm quan trọng:** đừng bỏ qua cột không rõ nguồn gốc một cách âm thầm. Nếu chính sách cho phép bỏ qua, vẫn nên lưu dấu rằng schema đã thay đổi để chủ sở hữu có thể xác nhận.

## 5. Kiểm tra kiểu dữ liệu: xác thực trước khi chuyển kiểu

### 5.1. Kiểu số: không nên dùng chuyển đổi thay cho kiểm tra

Ví dụ các giá trị:

| Giá trị từ CSV | Kết luận cú pháp theo hợp đồng | Kết luận miền |
|---|---|---|
| **"3"** trong **rental_days** | Hợp lệ: có thể chuyển thành số nguyên | Hợp lệ vì 1 ≤ 3 ≤ 30 |
| **"-1"** trong **rental_days** | Hợp lệ về cú pháp số nguyên | Sai miền vì nhỏ hơn 1 |
| **"3.5"** trong **rental_days** | Sai cú pháp số nguyên đã thỏa thuận | Không xét miền khi chưa có kiểu đúng |
| **"hai"** trong **rental_days** | Sai kiểu | Không tự đổi thành 2 |
| **"200.000"** trong **daily_rate_vnd** | Không đúng định dạng số nguyên của hợp đồng này | Không đoán dấu chấm là phân cách nghìn hay dấu thập phân |
| **"0000123"** trong **user_id** | Không đúng định dạng mã người dùng đã thỏa thuận | Không chuyển mã định danh thành số |

Một lệnh chuyển đổi không kiểm soát có thể biến **"hai"** thành giá trị thiếu (**NaN**) rồi làm phép tính bỏ qua dòng đó. Kết quả KPI khi ấy sai mà người dùng không nhìn thấy nguyên nhân. Quy trình tốt là **giữ dữ liệu thô → kiểm tra cú pháp → chuyển kiểu có kiểm soát → kiểm tra miền → báo lỗi**.

Đối với số tiền, nên dùng **integer với đơn vị nhỏ nhất** (ví dụ VND nguyên) hoặc **decimal chính xác** trong hệ thống sản xuất. Số thực nhị phân có thể gây sai số làm tròn khi tính tiền. Cũng cần có quy tắc rõ cho số vượt giới hạn kiểu hoặc định dạng địa phương.

### 5.2. Kiểu ngày/giờ: parse được chưa chắc đã đủ đúng

Ngày **2026-11-31** có cấu trúc gần giống ngày hợp lệ nhưng không tồn tại. Chuỗi **2026-11-05 08:00:00** lại thiếu múi giờ, nên không thể mặc định là UTC nếu chưa có hợp đồng.

Một kiểm tra ngày/giờ nên xác nhận:

1. **Định dạng:** theo ISO 8601 hoặc định dạng đã thỏa thuận.
2. **Giá trị lịch:** ngày, tháng, giờ và phút hợp lệ; không tự sửa ngày sai.
3. **Múi giờ:** UTC hay múi giờ kinh doanh nào; chuyển đổi có ghi rõ.
4. **Ý nghĩa thời gian:** thời điểm tạo sự kiện, thời điểm ghi vào hệ thống hay ngày hiệu lực.
5. **Giới hạn nghiệp vụ:** ví dụ không được trước thời điểm hệ thống mở hoạt động hoặc sau thời gian nạp; chỉ áp dụng nếu nguồn và độ trễ cho phép.

Nếu phân tích theo ngày tại Việt Nam, một timestamp UTC có thể thuộc **ngày khác** khi chuyển sang múi giờ **Asia/Ho_Chi_Minh**. Cần chuyển múi giờ **trước** khi tạo nhóm theo ngày kinh doanh. Không loại bỏ thông tin múi giờ rồi nhóm theo chuỗi hiển thị.

### 5.3. Kiểu danh mục và boolean

Với **status**, một giá trị **"completed"** ngoài tập **pending/confirmed/cancelled** phải được báo lỗi hoặc ánh xạ theo quy tắc do nghiệp vụ phê duyệt. Tự động gộp mọi giá trị lạ vào **cancelled** sẽ làm tỷ lệ hủy sai.

Với boolean, cần phân biệt **False**, **True** và **missing/unknown** nếu có thể khuyết. Không nên dùng phép chuyển khiến chuỗi **"false"** được hiểu là **True** chỉ vì đó là chuỗi không rỗng.

## 6. Kiểm tra miền giá trị và quy tắc liên trường

Kiểm tra miền bắt đầu sau khi kiểu logic có thể đọc được. Thường gồm ba loại:

| Loại | Biểu thức ví dụ | Khi nào dùng |
|---|---|---|
| **Tập hợp hữu hạn (enum)** | status thuộc {pending, confirmed, cancelled} | Trạng thái, kênh, loại sản phẩm |
| **Khoảng số** | 1 ≤ rental_days ≤ 30 | Thời lượng, điểm đánh giá, hạn mức |
| **Định dạng mã** | booking_id khớp **BK-[0-9]{3}** | Mã đơn, mã kho, mã vùng |
| **Quan hệ giữa trường** | 0 ≤ discount_vnd ≤ rental_days × daily_rate_vnd | Giá trị tài chính và logic quy trình |
| **Quan hệ giữa bản ghi** | booking_id không lặp trong snapshot một dòng/đơn | Khóa duy nhất của bảng |
| **Quan hệ với bảng khác** | user_id tồn tại ở bảng users phù hợp | Tính toàn vẹn tham chiếu |

Một kiểm tra **miền giá trị** chỉ nói rằng bản ghi phù hợp với **quy tắc đã khai báo**. Nó không chứng minh dữ liệu đúng với thực tế. Chẳng hạn đơn giá **200.000 VND** là giá trị hợp lệ theo khoảng nhưng có thể bị nhập sai so với hợp đồng thuê thực tế. Đó là vấn đề **độ chính xác** (accuracy), cần đối soát nguồn có thẩm quyền.

### 6.1. Tránh kiểm tra liên trường gây lỗi dây chuyền

Nếu **rental_days = "hai"**, trước hết phải đánh dấu lỗi kiểu. Khi chưa có số ngày hợp lệ, không thể tính chính xác **rental_days × daily_rate_vnd**. Không nên coi “giảm giá vượt tổng giá” là lỗi thứ hai chỉ vì máy tính phát sinh **NaN**.

Quy tắc liên trường nên chạy **chỉ trên các dòng mà những trường đầu vào cần thiết đã qua kiểm tra kiểu và miền**. Điều này giúp báo cáo lỗi có ích để sửa, thay vì tạo hàng chục lỗi phụ cho cùng một nguyên nhân.

### 6.2. Tại sao quy tắc duy nhất phải căn cứ vào cấp bản ghi?

Nếu bảng **bookings** là ảnh chụp mới nhất và một dòng tương ứng một đơn, **booking_id** phải duy nhất. Nhưng trong bảng **booking_status_events**, cùng **booking_id** có thể xuất hiện nhiều lần vì một đơn trải qua nhiều trạng thái.

Vì vậy, không thể sao chép kiểm tra duy nhất sang mọi bảng có cùng tên cột. Phải xác định **grain** (cấp hạt dữ liệu), chẳng hạn khóa ghép **(booking_id, event_time, event_sequence)** nếu nghiệp vụ cho phép.

## 7. Thực hành kiểm tra với Python và pandas

Ví dụ sau gồm **10 bản ghi giả định**; có các dòng hợp lệ và lỗi được cài có chủ đích. Chương trình minh họa:

1. Xác nhận **đúng cột** của schema.
2. Bảo toàn dữ liệu gốc dạng chuỗi để truy lại lỗi.
3. Kiểm tra giá trị bắt buộc, định dạng mã, tính duy nhất, timestamp, số nguyên và miền giá trị.
4. Chỉ chạy quy tắc chiết khấu khi các số đầu vào hợp lệ.
5. Trả về hai tập **đạt kiểm tra** và **cần cách ly**, kèm mã lỗi cho từng dòng.

### 7.1. Dữ liệu giả định

| Dòng | booking_id | user_id | created_at (UTC) | status | rental_days | daily_rate_vnd | discount_vnd |
|---:|---|---|---|---|---:|---:|---:|
| 1 | BK-001 | U-101 | 2026-11-01T09:00:00Z | confirmed | 3 | 200000 | 0 |
| 2 | BK-002 | U-102 | 2026-11-02T10:30:00Z | pending | 1 | 150000 | 10000 |
| 3 | BK-003 | U-103 | 2026-11-03T14:00:00Z | confirmed | -1 | 180000 | 0 |
| 4 | BK-004 | U-104 | 2026-11-31T08:00:00Z | cancelled | 2 | 120000 | 0 |
| 5 | BK-005 | U-105 | 2026-11-04T11:00:00Z | completed | 4 | 150000 | 0 |
| 6 | BK-006 | U-106 | 2026-11-05T18:00:00Z | confirmed | hai | 200000 | 0 |
| 7 | BK-007 | U-107 | 2026-11-06T16:00:00Z | confirmed | 2 | 1000 | 0 |
| 8 | BK-008 | U-108 | 2026-11-07T14:00:00Z | pending | 2 | 200000 | 500000 |
| 9 | BK-002 | U-109 | 2026-11-08T13:00:00Z | confirmed | 1 | 100000 | 0 |
| 10 | BK-010 | *(rỗng)* | 2026-11-09T13:00:00Z | pending | 2 | 200000 | 0 |

Hãy thử dự đoán lỗi của từng dòng trước khi xem mã. **Dòng 2 và 9 trùng mã BK-002**; với quy tắc duy nhất trong snapshot, **cả hai** cần được báo lỗi để không âm thầm chọn một dòng tùy tiện.

### 7.2. Mã kiểm tra đầy đủ

Cần có **pandas** trong môi trường Python. Mã dùng dữ liệu ở ngay trong bài, không tải file ngoài hay chỉnh sửa dữ liệu nguồn.

~~~python
import pandas as pd

REQUIRED = [
    "booking_id", "user_id", "created_at", "status",
    "rental_days", "daily_rate_vnd", "discount_vnd",
]

records = [
    ["BK-001", "U-101", "2026-11-01T09:00:00Z",
     "confirmed", "3", "200000", "0"],
    ["BK-002", "U-102", "2026-11-02T10:30:00Z",
     "pending", "1", "150000", "10000"],
    ["BK-003", "U-103", "2026-11-03T14:00:00Z",
     "confirmed", "-1", "180000", "0"],
    ["BK-004", "U-104", "2026-11-31T08:00:00Z",
     "cancelled", "2", "120000", "0"],
    ["BK-005", "U-105", "2026-11-04T11:00:00Z",
     "completed", "4", "150000", "0"],
    ["BK-006", "U-106", "2026-11-05T18:00:00Z",
     "confirmed", "hai", "200000", "0"],
    ["BK-007", "U-107", "2026-11-06T16:00:00Z",
     "confirmed", "2", "1000", "0"],
    ["BK-008", "U-108", "2026-11-07T14:00:00Z",
     "pending", "2", "200000", "500000"],
    ["BK-002", "U-109", "2026-11-08T13:00:00Z",
     "confirmed", "1", "100000", "0"],
    ["BK-010", "", "2026-11-09T13:00:00Z",
     "pending", "2", "200000", "0"],
]

# Giữ nguyên dữ liệu đầu vào dưới dạng chuỗi để truy vết.
raw = pd.DataFrame(records, columns=REQUIRED, dtype="string")

# 1. CẤU TRÚC: trong ví dụ này schema phải khớp chính xác.
missing_columns = sorted(set(REQUIRED) - set(raw.columns))
extra_columns = sorted(set(raw.columns) - set(REQUIRED))
if missing_columns or extra_columns:
    raise ValueError(
        f"Schema sai: thiếu={missing_columns}, thừa={extra_columns}"
    )
if not raw.columns.is_unique:
    raise ValueError("Schema sai: tên cột bị lặp")

# 2. Bản dùng cho kiểm tra: chỉ chuẩn hóa khoảng trắng.
df = raw.copy()
for col in REQUIRED:
    df[col] = df[col].str.strip()

errors = {idx: [] for idx in df.index}

def flag(mask, code):
    """Gắn mã lỗi cho các dòng mà mask có giá trị True."""
    safe = pd.Series(mask, index=df.index).fillna(False).astype(bool)
    for idx in df.index[safe]:
        errors[idx].append(code)

# 3. GIÁ TRỊ BẮT BUỘC.
present = {
    col: (df[col].notna() & df[col].ne("")).fillna(False)
    for col in REQUIRED
}
for col in REQUIRED:
    flag(~present[col], f"{col}:missing")

# 4. ĐỊNH DẠNG MÃ VÀ TÍNH DUY NHẤT.
booking_format = df["booking_id"].str.fullmatch(
    r"BK-[0-9]{3}"
).fillna(False)
user_format = df["user_id"].str.fullmatch(
    r"U-[0-9]{3}"
).fillna(False)

flag(present["booking_id"] & ~booking_format,
     "booking_id:invalid_format")
flag(present["user_id"] & ~user_format,
     "user_id:invalid_format")

duplicate = df["booking_id"].duplicated(keep=False)
flag(present["booking_id"] & duplicate,
     "booking_id:duplicate")

# 5. TIMESTAMP: đúng định dạng UTC và ngày phải tồn tại.
iso_utc_format = df["created_at"].str.fullmatch(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
).fillna(False)

created_at = pd.to_datetime(
    df["created_at"].where(iso_utc_format),
    format="%Y-%m-%dT%H:%M:%SZ",
    utc=True,
    errors="coerce",
)
flag(present["created_at"] & created_at.isna(),
     "created_at:invalid_utc_datetime")

# 6. DANH MỤC TRẠNG THÁI.
allowed_statuses = {"pending", "confirmed", "cancelled"}
flag(present["status"] & ~df["status"].isin(allowed_statuses),
     "status:unknown_value")

# 7. KIỂU SỐ: phân biệt sai cú pháp và sai miền giá trị.
numbers = {}
for col in ["rental_days", "daily_rate_vnd", "discount_vnd"]:
    looks_integer = df[col].str.fullmatch(
        r"-?[0-9]+"
    ).fillna(False)

    flag(present[col] & ~looks_integer,
         f"{col}:invalid_integer_format")

    numbers[col] = pd.to_numeric(
        df[col].where(looks_integer),
        errors="coerce",
    )
    flag(present[col] & looks_integer & numbers[col].isna(),
         f"{col}:cannot_parse")

# 8. MIỀN GIÁ TRỊ.
days_ok = numbers["rental_days"].between(1, 30).fillna(False)
rate_ok = numbers["daily_rate_vnd"].between(
    50_000, 5_000_000
).fillna(False)
discount_ok = numbers["discount_vnd"].ge(0).fillna(False)

flag(numbers["rental_days"].notna() & ~days_ok,
     "rental_days:out_of_range")
flag(numbers["daily_rate_vnd"].notna() & ~rate_ok,
     "daily_rate_vnd:out_of_range")
flag(numbers["discount_vnd"].notna() & ~discount_ok,
     "discount_vnd:negative")

# 9. QUY TẮC LIÊN TRƯỜNG: chỉ chạy khi đầu vào hợp lệ.
eligible = days_ok & rate_ok & discount_ok
gross = numbers["rental_days"] * numbers["daily_rate_vnd"]
flag(eligible & (numbers["discount_vnd"] > gross),
     "discount_vnd:exceeds_gross")

# 10. BÁO CÁO; không tự xóa dòng lỗi khỏi dữ liệu gốc.
report = raw.copy()
report["errors"] = [", ".join(errors[i]) for i in df.index]
report["valid"] = report["errors"].eq("")

valid_raw = report.loc[report["valid"]].copy()
quarantine = report.loc[~report["valid"]].copy()

print(report[["booking_id", "valid", "errors"]].to_string(index=False))
print(f"Hợp lệ: {len(valid_raw)}/{len(report)}")
print(f"Cần cách ly: {len(quarantine)}/{len(report)}")

# Chỉ sau khi PASS mới chuyển kiểu cho tập dùng phân tích.
clean = df.loc[report["valid"]].copy()
clean["created_at"] = created_at.loc[clean.index]
for col in numbers:
    clean[col] = numbers[col].loc[clean.index].astype("int64")
~~~

**Kết quả mong đợi của dữ liệu mẫu:** **1/10** bản ghi hợp lệ (**BK-001**) và **9/10** bản ghi cần cách ly. Dòng 2 và 9 cùng mắc lỗi **booking_id:duplicate**; dòng 3 sai khoảng ngày; dòng 4 sai ngày lịch; dòng 5 sai trạng thái; dòng 6 sai cú pháp số nguyên; dòng 7 sai đơn giá; dòng 8 giảm giá vượt giá gốc; dòng 10 thiếu mã người dùng.

Chương trình dùng **số tiền nhỏ, định dạng đơn giản và một snapshot** để minh họa. Trong hệ thống sản xuất cần kiểm soát **tràn số**, kiểu decimal/integer chính xác, định dạng nguồn thực tế, ngưỡng cảnh báo và khóa liên hệ giữa các bảng. **Không đưa chín dòng bị cách ly vào dữ liệu phân tích mà không đánh giá ảnh hưởng**; cũng không tự cho rằng KPI của một dòng hợp lệ duy nhất đại diện cho cả lô.

### 7.3. Một kiểm tra schema ở cấp batch phải làm gì khi lỗi?

Đoạn mã ở trên **chặn cả batch** nếu thiếu hoặc thừa cột, vì hợp đồng ví dụ yêu cầu khớp chính xác. Một hệ thống cho phép mở rộng có thể thay chính sách như sau:

- **Thiếu cột bắt buộc hoặc đổi kiểu không thể giải thích:** fail batch, báo người sở hữu nguồn.
- **Có cột mới nhưng được phép mở rộng:** warn, lưu metadata và chỉ đọc những cột đã được phê duyệt.
- **Có giá trị sai ở vài dòng:** cách ly dòng nếu KPI hoặc pipeline cho phép; báo tỷ lệ lỗi và thông báo những phép tính bị ảnh hưởng.
- **Tỷ lệ lỗi vượt giới hạn của chỉ số trọng yếu:** fail dataset cho mục đích phân tích liên quan, dù pipeline ingest vẫn có thể giữ bản raw để xử lý.

Không nên biến toàn bộ lỗi thành **NaN** rồi tiếp tục tính trung bình vì phép tính thường tự bỏ qua giá trị thiếu. Việc này có thể thay mẫu số và tạo sai lệch chọn mẫu: chẳng hạn nếu đơn thuê giá cao thường bị lỗi định dạng tiền, doanh thu trung bình của phần “sạch” có thể thấp giả tạo.

## 8. Thiết kế quy trình kiểm tra theo tầng

Một luồng dữ liệu đáng tin nên giữ dấu vết từ bản gốc đến bản đã qua kiểm tra:

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu và data contract"] --> B["Lưu bản raw có phiên bản"]
    B --> C{"Schema hợp lệ?"}
    C -- "Không" --> F["Chặn batch và báo owner"]
    C -- "Có" --> D["Kiểm tra null, kiểu và miền giá trị"]
    D --> E{"Bản ghi hợp lệ?"}
    E -- "Không" --> Q["Cách ly dòng + mã lỗi + nguồn gốc"]
    E -- "Có" --> G["Chuyển kiểu và chuẩn hóa có kiểm soát"]
    G --> H["Kiểm tra tính duy nhất, tham chiếu và đối soát"]
    H --> I{"Đạt ngưỡng chất lượng?"}
    I -- "Không" --> F
    I -- "Có" --> J["Dataset được chấp nhận cho phân tích"]
    F --> R["Sửa nguồn / duyệt thay đổi hợp đồng"]
    Q --> R
    R --> B
~~~

Sơ đồ mô tả một cách tổ chức có thể điều chỉnh. Trên thực tế có những kiểm tra **duy nhất** hoặc **tham chiếu** cần chạy đồng thời với kiểm tra từng bản ghi trước khi quyết định cách ly; không nhất thiết mọi hệ thống đều phải dùng đúng thứ tự trên.

### 8.1. Chọn vị trí kiểm tra phù hợp

| Thời điểm | Nên kiểm tra | Mục đích |
|---|---|---|
| **Khi hệ thống tạo dữ liệu** | Validation ở API/form, kiểu, phạm vi, khóa bắt buộc | Ngăn lỗi nhập hoặc ghi dữ liệu ngay từ nguồn |
| **Khi ingest vào kho raw** | Schema, số bản ghi, định dạng, khả năng đọc, checksum nếu có | Phát hiện thay đổi nguồn, bảo toàn dữ liệu gốc |
| **Khi chuyển đổi sang bảng phân tích** | Kiểu logic, null, miền, quy tắc liên trường, duy nhất, tham chiếu | Chỉ đưa dữ liệu được phép vào bảng phục vụ KPI |
| **Trước khi chạy báo cáo/mô hình** | Độ đầy đủ, thời gian, phân phối, định nghĩa cohort và nhãn | Giảm nguy cơ kết luận sai hoặc mô hình học từ dữ liệu lỗi |
| **Trong giám sát vận hành** | Tỷ lệ lỗi theo ngày/nguồn, schema drift, độ trễ cập nhật | Phát hiện tái phát và thay đổi chưa thông báo |

Kiểm tra tại nguồn làm giảm chi phí sửa nhưng **không thay thế** kiểm tra tại kho phân tích: dữ liệu có thể thay đổi trong lúc truyền, nối, chuyển đổi hoặc làm mới.

### 8.2. Phân biệt fail, quarantine và warn

| Mức | Ví dụ | Hành động gợi ý |
|---|---|---|
| **Fail — chặn sử dụng dataset** | Thiếu trường bắt buộc để tính KPI; khóa bị trùng khiến đếm đơn sai; sai kiểu hàng loạt | Chặn xuất bảng chuẩn, cảnh báo chủ nguồn, điều tra nguyên nhân |
| **Quarantine — cách ly bản ghi** | Một số ngày thuê âm hoặc timestamp sai trong lô vẫn có thể sửa lại | Lưu bản gốc, mã lỗi, batch, thời điểm; đo ảnh hưởng đến KPI trước khi cho phép dùng phần còn lại |
| **Warn — cảnh báo theo ngưỡng** | Có cột bổ sung hợp lệ; tỷ lệ thiếu một trường tùy chọn tăng | Ghi log và theo dõi xu hướng, không âm thầm loại dữ liệu |

**Ngưỡng không phải hằng số áp dụng cho mọi tổ chức.** Một bảng tài chính dùng để quyết toán có thể yêu cầu 100% bản ghi quan trọng đúng, còn trường **marketing_source** tùy chọn có thể chấp nhận một tỷ lệ thiếu đã thống nhất. Chính sách cần ghi rõ ai chịu trách nhiệm và quyết định nào bị ảnh hưởng.

Ví dụ về một chính sách **minh họa, không phải chuẩn bắt buộc**:

- Cột bắt buộc, schema, khóa đơn dùng cho báo cáo tài chính: **0 lỗi** mới cho xuất bảng chính thức.
- Trường tùy chọn phân nhóm marketing: cảnh báo khi tỷ lệ thiếu **trên 5%** trong một batch; kèm tỷ lệ từng kênh.
- Dữ liệu phục vụ khám phá: có thể giữ dòng lỗi ở vùng cách ly và xem thống kê chất lượng, nhưng chưa cho chạy KPI chính thức khi chưa có đánh giá sai lệch.

Ngưỡng được xác lập theo mức độ quan trọng của chỉ số, khả năng phát hiện, chi phí khắc phục và rủi ro của quyết định.

## 9. Đo chất lượng dữ liệu sau mỗi lần kiểm tra

Không chỉ báo “PASS/FAIL”; nên lưu số lượng và tỷ lệ lỗi, theo đúng mẫu số.

Một bảng kiểm tra có thể chứa các trường:

| Trường trong báo cáo | Ý nghĩa |
|---|---|
| **batch_id / snapshot_id** | Lần nạp hoặc phiên bản dữ liệu |
| **check_id / check_version** | Quy tắc nào, phiên bản nào được chạy |
| **column / scope** | Kiểm tra trên cột, bảng hay quan hệ giữa bảng |
| **checked_rows** | Số bản ghi đã đủ điều kiện kiểm tra |
| **failed_rows** | Số bản ghi không đạt kiểm tra |
| **failure_rate** | failed_rows / checked_rows, khi mẫu số khác 0 |
| **sample_error_codes** | Loại lỗi và ví dụ đã khử thông tin nhạy cảm |
| **severity / threshold** | Mức chặn hoặc cảnh báo đã thỏa thuận |
| **owner / run_time** | Người chịu trách nhiệm, thời điểm kiểm tra |
| **resolution_status** | Đang điều tra, đã sửa ở nguồn, đã kiểm tra lại |

### 9.1. Mẫu số của tỷ lệ lỗi rất quan trọng

Nếu 10 dòng đều được kiểm tra và 9 dòng có ít nhất một lỗi, tỷ lệ bản ghi có lỗi là:

\[
\text{Tỷ lệ bản ghi lỗi}=\frac{9}{10}\times 100\%=90\%.
\]

Nhưng không thể cộng tỷ lệ lỗi từng quy tắc rồi gọi là “tỷ lệ bản ghi lỗi”: **một dòng có thể vi phạm nhiều quy tắc**. Trong ví dụ, hai dòng có mã **BK-002** đều bị gắn lỗi trùng; nếu dòng đó còn lỗi khác thì số lỗi ghi nhận lớn hơn số dòng lỗi.

Nên phân biệt:

- **Tỷ lệ bản ghi không đạt bất kỳ kiểm tra nào**.
- **Tỷ lệ vi phạm của từng check** theo số dòng có cơ hội được đánh giá.
- **Số lần vi phạm**; có thể lớn hơn số dòng lỗi.
- **Tỷ lệ giá trị thiếu** ở từng trường; khác tỷ lệ dòng lỗi của toàn bảng.

Với một quy tắc phụ thuộc kiểu dữ liệu, nếu 20 dòng không parse được số tiền, không nên mặc nhiên tính chúng là “đơn giá nằm ngoài miền”; cần ghi rằng **chưa thể đánh giá miền** cho 20 dòng đó.

### 9.2. Tại sao ngưỡng tỷ lệ lỗi chưa đủ?

Nếu batch chỉ có 20 dòng, 1 lỗi tương đương 5%; nếu batch có 2 triệu dòng, 1.000 lỗi tương đương 0,05%. Một ngưỡng phần trăm đơn lẻ có thể che giấu số lượng ảnh hưởng lớn hoặc bỏ qua những lỗi hiếm nhưng nghiêm trọng.

Nên xem thêm:

- **Số tuyệt đối lỗi** và **quy mô batch**.
- **Mức độ tập trung lỗi** theo nguồn, kênh, thời gian hoặc phân khúc.
- **Ảnh hưởng đến KPI**: dòng lỗi có chiếm phần doanh thu hoặc nhóm khách trọng yếu không?
- **Diễn biến qua thời gian**: lỗi tăng đột ngột sau đổi schema hoặc phát hành ứng dụng?
- **Độ trễ sửa** và tỷ lệ lỗi tái phát.

Ví dụ 1% dòng lỗi không thể mặc định là chấp nhận được nếu chính các dòng đó chứa đơn giá lớn nhất và tạo phần đáng kể của doanh thu.

## 10. Lưu ý nâng cao: schema drift và dữ liệu “hợp lệ nhưng sai”

### 10.1. Schema drift và versioning

**Schema drift** là thay đổi cấu trúc hoặc kiểu dữ liệu qua thời gian. Một thay đổi có thể là:

- **Thêm cột tùy chọn:** ít ảnh hưởng nếu hợp đồng cho phép mở rộng.
- **Bỏ cột bắt buộc:** có thể làm hỏng các phân tích phụ thuộc.
- **Đổi kiểu:** **daily_rate_vnd** từ integer thành chuỗi có ký hiệu tiền khiến chuyển đổi cũ sai.
- **Đổi miền enum:** nguồn bổ sung trạng thái **expired** cần thống nhất cách tính KPI.
- **Đổi ý nghĩa trường:** tên **created_at** giữ nguyên nhưng từ lúc tạo đơn chuyển sang lúc ghi event.

Cần kiểm tra cả **cấu trúc và ngữ nghĩa**. Một pipeline có thể vẫn chạy khi đổi ý nghĩa trường nhưng tạo kết luận sai nghiêm trọng hơn cả lỗi cú pháp.

Quản lý phiên bản hợp đồng nên ghi: ngày hiệu lực, chủ thay đổi, mô tả thay đổi, các báo cáo/mô hình chịu ảnh hưởng, kế hoạch chuyển đổi và cách đối chiếu trước/sau.

### 10.2. Kiểm tra hợp lệ không thay thế kiểm tra phân phối

Một bảng có thể vượt mọi kiểm tra schema, kiểu và miền nhưng vẫn không đáng tin:

- Tất cả đơn đều có **rental_days = 1** dù lịch sử vốn đa dạng.
- **90%** người dùng bị gán cùng một nguồn traffic sau khi đổi tracking.
- Dữ liệu của ngày mới nhất chỉ cập nhật **10%** do job bị ngắt.
- Giá trị **status = confirmed** hợp lệ nhưng tỷ lệ trạng thái này nhảy từ 30% lên 99% do lỗi mapping.

Đó có thể là lỗi **phân phối**, **độ kịp thời**, **tính đầy đủ theo kỳ** hoặc **tính đúng với thực tế**. Nên giám sát phân phối với ngưỡng dựa trên lịch sử và bối cảnh mùa vụ, chứ không quy mọi biến động là lỗi.

### 10.3. Dữ liệu hợp lệ cho báo cáo chưa chắc hợp lệ cho mô hình

Trong dự báo, cần kiểm tra đặc trưng có tồn tại **tại thời điểm dự đoán** không. Một cột trạng thái đơn hợp lệ theo schema nhưng được cập nhật **sau kết quả cần dự đoán** có thể gây **rò rỉ dữ liệu (data leakage)**.

Trong kiểm định giả thuyết và A/B, cần kiểm tra người dùng thuộc đúng nhóm, thời điểm phân nhóm, log can thiệp và tính nhất quán của mẫu số. Các phép kiểm tra kiểu/miền không chứng minh rằng việc phân nhóm ngẫu nhiên hay dữ liệu đo tác động đã hợp lệ.

**Thông điệp:** schema, type và domain là **điều kiện cần** cho chất lượng dữ liệu; chưa phải điều kiện đủ cho mọi câu hỏi phân tích.

## 11. Từ lỗi phát hiện đến hành động có trách nhiệm

Khi kiểm tra thất bại, cần trả lời:

1. **Lỗi ở đâu?** Batch, bảng, cột, khóa bản ghi, ngày và hệ thống nguồn nào?
2. **Lỗi ảnh hưởng gì?** KPI, phân khúc, mô hình hoặc người ra quyết định nào sử dụng trường bị lỗi?
3. **Có thể tiếp tục gì?** Có vùng dữ liệu còn đủ chất lượng cho khám phá không? Phần bị loại có tạo thiên lệch không?
4. **Ai sửa và xác nhận?** Chủ nguồn sửa giá trị/định nghĩa; analyst hoặc data engineer chạy lại kiểm tra và đối soát.
5. **Làm sao ngăn tái phát?** Kiểm tra ngay nơi tạo dữ liệu, test schema khi thay phiên bản, cảnh báo khi phân phối hoặc tỷ lệ lỗi đổi.

Nếu lỗi nghiêm trọng ảnh hưởng đến số đã công bố, cần đánh dấu báo cáo cũ là **cần xem xét lại**, tạo phiên bản kết quả mới và ghi thay đổi; không chỉ âm thầm sửa dữ liệu rồi để người dùng tiếp tục trích dẫn con số cũ.

Đối với dòng bị cách ly, nên lưu **mã lỗi, nguồn, thời điểm, batch, khóa tham chiếu và trạng thái xử lý**; hạn chế đưa thông tin cá nhân hoặc nội dung nhạy cảm vào log. Dòng lỗi chỉ được đưa lại vào bảng chuẩn khi có sửa chữa hợp lệ và vượt qua quy tắc áp dụng.

## 12. Bài tập thực hành

### Đề bài

Dựa vào **data contract của mục 3** và dữ liệu giả định trong **mục 7**, hãy giải các câu sau:

1. Phân loại ba tình huống: **thiếu cột discount_vnd**; **rental_days = "hai"**; **rental_days = -1**. Tình huống nào là lỗi schema, kiểu và miền?
2. Vì sao **2026-11-31T08:00:00Z** không hợp lệ dù trông giống định dạng UTC? Nếu nhận chuỗi ngày không có chữ **Z**, có nên tự coi đó là giờ UTC không?
3. Với hai bản ghi trùng **BK-002**, vì sao sử dụng **drop_duplicates(keep="first")** mà không kiểm tra nguồn có thể làm sai số đơn và doanh thu?
4. Dòng **BK-008** có **2 ngày × 200.000 VND/ngày**, giảm giá **500.000 VND**. Quy tắc nào bị vi phạm, và điều kiện nào cần kiểm tra trước khi chạy quy tắc đó?
5. Tính tỷ lệ bản ghi có lỗi trong lô 10 dòng. Có thể kết luận doanh thu của 1 dòng hợp lệ đại diện cho cả lô không?
6. Nêu một thay đổi schema **có thể tương thích** và một thay đổi **có nguy cơ phá vỡ** contract. Mô tả nên fail hay warn và vì sao.
7. Viết thêm một phép kiểm tra cho bảng đơn hàng ngoài ba lớp cốt lõi, nêu **đơn vị kiểm tra**, **tần suất** và **hành động khi vi phạm**.

### Gợi ý tự đối chiếu

1. Thiếu **discount_vnd** là lỗi **schema**; **"hai"** là lỗi **kiểu số nguyên**; **-1** là số nguyên hợp lệ về cú pháp nhưng sai **miền 1–30 ngày**.
2. Tháng 11 không có ngày 31 nên timestamp không hợp lệ; có chữ **Z** chỉ định UTC nhưng không cứu được ngày sai. Chuỗi không có múi giờ cần quy ước nguồn trước khi chuyển đổi, không tự đoán.
3. Nếu không biết hai dòng là dữ liệu lặp do nạp trùng hay là hai trạng thái cùng một đơn, chọn bản ghi “đầu tiên” có thể làm mất bản ghi đúng hoặc ghi sai trạng thái. Phải xác nhận cấp dữ liệu, khóa, mốc thời gian và quy tắc chọn bản ghi.
4. Tổng trước giảm là **400.000 VND**, nên chiết khấu **500.000 VND** vượt tổng **100.000 VND**. Cần parse đúng kiểu và xác nhận **rental_days**, **daily_rate_vnd**, **discount_vnd** đã đạt miền tương ứng trước khi so sánh.
5. Có **9/10 bản ghi lỗi = 90%** theo quy tắc bài tập, trong đó cả hai dòng BK-002 đều lỗi duy nhất. Không được dùng dòng còn lại để suy rộng doanh thu nếu không có căn cứ về tính đại diện và thiên lệch do loại dữ liệu.
6. Bổ sung cột tùy chọn **coupon_code** có thể **warn/chấp nhận** nếu schema cho mở rộng. Xóa **status** bắt buộc nên **fail**; cách xử lý cuối cùng tuân theo phiên bản hợp đồng và mức độ ảnh hưởng.
7. Ví dụ: kiểm tra **booking_id duy nhất theo một dòng/đơn** mỗi batch; khi trùng, cách ly cả các dòng liên quan hoặc chặn xuất bảng KPI chính thức. Hoặc kiểm tra **user_id có tồn tại trong bảng users** sau khi nạp đủ các bảng, cảnh báo/chặn tùy mức độ quan trọng.

## 13. Checklist trước khi sử dụng dataset trong phân tích

- [ ] Có **data contract** và owner, rõ cấp bản ghi, phiên bản và phạm vi.
- [ ] Đã xác nhận **các cột bắt buộc**, tên cột trùng và chính sách cột mới.
- [ ] Đã kiểm tra **kiểu logic** trước khi chuyển; giữ bản raw để truy vết.
- [ ] Timestamp có **định dạng, múi giờ và giá trị lịch hợp lệ**.
- [ ] Mã định danh không bị đổi thành số; cột tiền dùng đơn vị và cách tính chính xác.
- [ ] Đã kiểm tra **null**, miền enum, khoảng số và quy tắc liên trường.
- [ ] Đã kiểm tra **duy nhất**, quan hệ tham chiếu nếu cần và đối soát số bản ghi.
- [ ] Có bảng lỗi theo **batch/row/check**, phân biệt fail, quarantine và warn.
- [ ] Có tỷ lệ lỗi với **mẫu số đúng** và đánh giá tác động của việc cách ly.
- [ ] Có theo dõi **schema drift**, phân phối bất thường và độ trễ cập nhật.
- [ ] Có quy trình sửa ở nguồn, kiểm tra lại, phiên bản và thông báo khi KPI bị ảnh hưởng.
- [ ] Bài toán phân tích còn được kiểm tra thêm về **thiên lệch**, thời điểm dữ liệu và giả định thống kê tương ứng.

**Ghi nhớ:** kiểm tra schema trả lời **“cấu trúc có đúng?”**, kiểm tra kiểu trả lời **“giá trị có được biểu diễn và hiểu đúng?”**, còn kiểm tra miền trả lời **“giá trị có được nghiệp vụ cho phép?”**. Khi ba lớp kiểm tra được viết thành quy tắc có thể chạy lại, có báo cáo lỗi và người chịu trách nhiệm, nhóm phân tích có cơ sở đáng tin hơn để tính KPI, kiểm định, dự báo và đưa ra khuyến nghị.
