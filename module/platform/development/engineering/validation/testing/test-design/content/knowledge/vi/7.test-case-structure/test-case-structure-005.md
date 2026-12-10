# Xác định dữ liệu, dependency và cấu hình cần thiết

Một test case chỉ có thể chạy ổn định khi người thực hiện biết cần chuẩn bị dữ liệu nào, những thành phần nào phải sẵn sàng và cấu hình môi trường phải ở trạng thái nào. Ba nhóm này tạo nên **điều kiện thực thi (execution conditions)** của test case. Nếu thiếu một dữ liệu tham chiếu, dịch vụ phụ thuộc chưa hoạt động hoặc feature flag đang bật sai giá trị, test có thể thất bại trước khi kiểm tra được hành vi mục tiêu.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, xác định dữ liệu, dependency và cấu hình là bước biến tiền điều kiện thành thông tin cụ thể, có thể tái tạo. Người thiết kế cần ghi rõ dữ liệu đầu vào và dữ liệu nền, quan hệ giữa các bản ghi, trạng thái ban đầu, dịch vụ cần thiết, phiên bản tương thích, cấu hình ứng dụng và cách chuẩn bị, khôi phục sau khi chạy. Một test case tốt giúp người khác dựng lại cùng điều kiện và hiểu kết quả mà không phải đoán môi trường.

## 1. Ba thành phần của điều kiện thực thi

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Dữ liệu kiểm thử (test data) | Cần những dữ liệu nào và chúng phải ở trạng thái gì? | Tài khoản GOLD, voucher ACTIVE, giỏ hàng có sản phẩm và tồn kho xác định |
| Dependency (phụ thuộc) | Thành phần hoặc điều kiện bên ngoài nào phải sẵn sàng? | Dịch vụ xác thực, kho hàng, cổng thanh toán giả lập, cơ sở dữ liệu |
| Cấu hình (configuration) | Hệ thống phải chạy với tham số và chế độ nào? | URL dịch vụ, múi giờ, tiền tệ, feature flag, giới hạn timeout |

Ba thành phần có liên quan nhưng không đồng nhất. Một tài khoản kiểm thử là dữ liệu; dịch vụ danh tính dùng để xác thực tài khoản là dependency; cấu hình endpoint và chế độ xác thực của dịch vụ đó là configuration. Nếu chỉ ghi “cần tài khoản hợp lệ” mà không nêu dịch vụ, quyền và cấu hình liên quan, người chạy vẫn có thể không tái tạo được tiền điều kiện.

### 1.1. Liên kết với tiền điều kiện của test case

Tiền điều kiện (precondition) mô tả điều phải đúng trước khi thực hiện bước kiểm thử. Mỗi tiền điều kiện nên được phân rã thành dữ liệu, dependency hoặc cấu hình có thể kiểm tra.

Ví dụ tiền điều kiện “khách hàng có thể áp dụng voucher” còn quá chung. Có thể cụ thể hóa thành:

- Có tài khoản kiểm thử với mã định danh ổn định và hạng GOLD.
- Tài khoản đã đăng nhập và có quyền áp dụng voucher.
- Có voucher ở trạng thái ACTIVE, còn hạn và chưa được tài khoản sử dụng.
- Giỏ hàng có tổng tiền hàng đủ điều kiện là 700.000 đồng.
- Dịch vụ danh mục và dịch vụ voucher sẵn sàng.
- Cơ sở dữ liệu kiểm thử và cấu hình tiền tệ đang dùng VND.
- Đồng hồ kiểm thử nằm trong khoảng hiệu lực của voucher.

Các điều kiện này có thể được kiểm tra trước khi chạy. Nếu một điều kiện không đạt, người thực hiện biết test cần dừng với trạng thái phù hợp, chẳng hạn BLOCKED, thay vì kết luận hành vi nghiệp vụ sai.

## 2. Xác định dữ liệu kiểm thử

Dữ liệu kiểm thử không chỉ là giá trị được nhập vào form hoặc request. Nó còn bao gồm dữ liệu nền, dữ liệu tham chiếu, lịch sử giao dịch, quyền của tài khoản và trạng thái đối tượng mà hệ thống đọc trong lúc xử lý.

### 2.1. Phân loại dữ liệu cần chuẩn bị

| Nhóm dữ liệu | Nội dung | Ví dụ |
|---|---|---|
| Dữ liệu đầu vào | Giá trị được gửi trực tiếp trong thao tác | Số lượng, mã sản phẩm, địa chỉ |
| Dữ liệu nền (fixture) | Bản ghi phải tồn tại trước khi chạy | Tài khoản, sản phẩm, voucher, kho |
| Dữ liệu tham chiếu | Dữ liệu dùng để xác định quan hệ hoặc quy tắc | Hạng thành viên, bảng giá, khu vực giao hàng |
| Dữ liệu lịch sử | Bản ghi ảnh hưởng đến hành vi hiện tại | Lần sử dụng voucher, giao dịch thanh toán, lịch sử đăng nhập |
| Dữ liệu trạng thái | Trạng thái ban đầu của đối tượng | Đơn PENDING_PAYMENT, voucher ACTIVE |
| Dữ liệu đối chứng | Giá trị dùng để so sánh kết quả | Tổng tiền dự kiến, số lượng tồn kho trước và sau |
| Dữ liệu lỗi | Giá trị cố ý vi phạm một điều kiện | Số lượng bằng 0, mã sản phẩm không tồn tại |

Cần ghi dữ liệu nào được tạo mới, dữ liệu nào dùng chung và dữ liệu nào do hệ thống phụ thuộc cung cấp. Ví dụ, khi kiểm tra áp dụng voucher, không chỉ chuẩn bị mã voucher; còn cần tài khoản đúng hạng, lịch sử sử dụng trống, sản phẩm đủ điều kiện và giá bán đúng để tính ngưỡng.

### 2.2. Ghi đặc tả dữ liệu thay vì chỉ ghi giá trị

Mỗi dữ liệu quan trọng nên có thông tin đủ để người khác chuẩn bị lại:

- Tên hoặc mã dữ liệu.
- Loại dữ liệu và nguồn tạo.
- Giá trị hoặc quy tắc sinh giá trị.
- Trạng thái ban đầu.
- Quan hệ với các bản ghi khác.
- Điều kiện sử dụng và phạm vi test.
- Quyền sở hữu hoặc tài khoản dùng để truy cập.
- Thời hạn hiệu lực nếu có.
- Cách dọn dẹp hoặc khôi phục sau khi chạy.

Ví dụ, “voucher VCH-TEST-01” chưa đủ nếu người chạy không biết voucher còn hạn không, giới hạn sử dụng là bao nhiêu và tài khoản đã đổi voucher chưa. Nên mô tả dữ liệu bằng một định danh và các thuộc tính có liên quan.

| Data ID | Đối tượng | Thuộc tính cần có | Quan hệ / trạng thái |
|---|---|---|---|
| DATA-CUS-01 | Khách hàng | customerId, hạng GOLD, trạng thái ACTIVE | Có quyền tạo đơn |
| DATA-VCH-01 | Voucher | code, giảm 10%, tối đa 100.000 VND | ACTIVE, còn hạn, chưa được DATA-CUS-01 sử dụng |
| DATA-PROD-01 | Sản phẩm | productId, giá 700.000 VND | Đang bán, đủ tồn kho |
| DATA-CART-01 | Giỏ hàng | customerId, productId, quantity = 1 | Thuộc DATA-CUS-01, tổng tiền hàng 700.000 VND |

Các ID trong bảng chỉ là mã minh họa. Trong dự án thực tế, nên dùng mã dữ liệu có thể tra cứu trong kho test data hoặc script setup, tránh đưa dữ liệu cá nhân thật vào tài liệu.

### 2.3. Xác định dữ liệu hợp lệ, không hợp lệ và dữ liệu biên

Dữ liệu nên phản ánh mục tiêu của test case. Với mỗi trường, xác định các lớp và giới hạn có liên quan:

- Lớp hợp lệ và đại diện của lớp.
- Lớp không hợp lệ: thiếu, null, sai kiểu, sai định dạng hoặc ngoài miền.
- Giá trị ngay dưới, đúng tại và ngay trên giới hạn.
- Giá trị đặc biệt: Unicode, khoảng trắng, ký tự phân tách, số rất lớn, số thập phân.
- Tổ hợp dữ liệu có quan hệ với nhau.

Ví dụ số lượng sản phẩm hợp lệ từ 1 đến 99:

| Trường hợp | Giá trị | Mục tiêu |
|---|---:|---|
| Dưới biên | 0 | Xác minh từ chối |
| Biên dưới | 1 | Xác minh chấp nhận |
| Trên biên dưới | 2 | Xác minh lớp hợp lệ |
| Dưới biên trên | 98 | Xác minh lớp hợp lệ |
| Biên trên | 99 | Xác minh giới hạn được bao gồm |
| Trên biên | 100 | Xác minh từ chối |

Nếu tồn kho hiện tại là 5, giới hạn nghiệp vụ thực tế của một lần đặt có thể thấp hơn giới hạn trường. Cần ghi rõ test đang kiểm tra giới hạn định dạng, giới hạn cấu hình hay giới hạn động theo dữ liệu kho.

### 2.4. Xác định quan hệ giữa các bản ghi

Nhiều test case phụ thuộc vào dữ liệu liên kết. Tạo một đơn hàng có thể cần khách hàng, địa chỉ, sản phẩm, bảng giá, kho và phương thức thanh toán. Nếu một quan hệ bị thiếu hoặc trỏ sai, test thất bại vì setup.

Ví dụ quan hệ dữ liệu:

~~~mermaid
flowchart TD
    C["Customer DATA-CUS-01"] --> CART["Cart DATA-CART-01"]
    CART --> ITEM["Cart item"]
    ITEM --> P["Product DATA-PROD-01"]
    P --> INV["Inventory record"]
    C --> ADDR["Shipping address"]
    V["Voucher DATA-VCH-01"] --> CART
    CART --> ORDER["Order under test"]
~~~

Các quan hệ cần kiểm tra trước khi chạy gồm:

- Bản ghi con tham chiếu đến đúng bản ghi cha.
- Khóa ngoại và mã định danh có tồn tại.
- Chủ sở hữu dữ liệu đúng với tài khoản thực hiện.
- Trạng thái của bản ghi liên quan phù hợp.
- Các giá trị tính toán nhất quán, chẳng hạn tổng dòng hàng khớp giá và số lượng.
- Dữ liệu không bị một test khác thay đổi trong lúc chạy.

### 2.5. Dữ liệu tĩnh, dữ liệu sinh động và dữ liệu được tạo trong test

Có ba cách chuẩn bị thường gặp:

- **Dữ liệu tĩnh:** được tạo sẵn và giữ ổn định qua nhiều lần chạy. Phù hợp với danh mục hoặc cấu hình ít thay đổi.
- **Dữ liệu sinh động:** được tạo theo từng lần chạy từ factory, fixture builder hoặc script. Phù hợp với đối tượng cần tính duy nhất hoặc trạng thái thay đổi.
- **Dữ liệu phát sinh trong test:** được tạo bởi chính bước thực thi. Ví dụ test tạo đơn rồi dùng orderId trả về để kiểm tra truy vấn hoặc hủy đơn.

Dữ liệu tĩnh dễ tra cứu nhưng có thể bị test khác làm thay đổi. Dữ liệu sinh theo từng lần chạy giúp cô lập nhưng cần quản lý định danh và dọn dẹp. Dữ liệu phát sinh trong test phản ánh luồng thực tế nhưng phải kiểm soát việc tạo trùng khi retry.

Nên chọn cách chuẩn bị theo mục tiêu và vòng đời dữ liệu. Không dùng một tài khoản hoặc voucher dùng chung cho nhiều test chạy song song nếu các test cùng thay đổi lịch sử sử dụng.

## 3. Xác định dependency

Dependency là thành phần, dịch vụ, tài nguyên hoặc điều kiện bên ngoài mà test cần để thực hiện hành vi mục tiêu. Dependency có thể nằm trong cùng ứng dụng, ở hệ thống tích hợp hoặc trong môi trường vận hành.

### 3.1. Các nhóm dependency

| Nhóm | Ví dụ | Câu hỏi cần xác định |
|---|---|---|
| Dịch vụ nội bộ | Authentication, Order, Inventory | Phiên bản nào cần chạy? Health check nào xác nhận sẵn sàng? |
| Hệ thống bên ngoài | Cổng thanh toán, dịch vụ SMS, nhà cung cấp vận chuyển | Dùng sandbox, stub hay hệ thống thật? |
| Hạ tầng dữ liệu | Database, cache, message broker, object storage | Schema, topic, bucket và quyền truy cập đã sẵn sàng chưa? |
| Công cụ hỗ trợ | Test runner, browser, API client, test data builder | Phiên bản và cấu hình nào tương thích? |
| Tài nguyên môi trường | Mạng, chứng thư, DNS, cổng dịch vụ | Có thể truy cập từ môi trường chạy test không? |
| Điều kiện tổ chức | Tài khoản, vai trò, phê duyệt, quyền test | Ai cấp quyền và quyền có đủ phạm vi không? |

Không phải dependency nào cũng cần khởi động trực tiếp. Một test unit có thể thay dependency bằng mock; test integration thường cần thành phần thật hoặc container tương thích; test end-to-end cần nhiều thành phần hoạt động cùng nhau. Người thiết kế phải xác định mức độ thật cần thiết để kết quả có ý nghĩa.

### 3.2. Phân biệt dependency bắt buộc và tùy chọn

- **Bắt buộc:** thiếu thành phần này thì không thể thực hiện hoặc kết luận test. Ví dụ dịch vụ danh tính cần cho test phân quyền.
- **Tùy chọn:** chỉ cần cho một nhánh hoặc một dạng bằng chứng. Ví dụ dịch vụ email chỉ cần khi test xác minh gửi thông báo.
- **Có thể thay thế:** dùng stub, mock hoặc simulator nếu mục tiêu test không phải xác minh chính dịch vụ đó. Ví dụ dùng cổng thanh toán giả lập khi chỉ kiểm tra logic tạo đơn.
- **Không thuộc phạm vi:** không cần khởi động hoặc kiểm tra cho test case hiện tại.

Cần ghi rõ dependency nào được thay thế và lý do. Nếu test dùng mock cho dịch vụ thanh toán, test có thể xác minh ứng dụng gửi đúng amount và xử lý callback giả lập; nó không chứng minh nhà cung cấp thanh toán thật đã xử lý giao dịch thành công.

### 3.3. Mô tả dependency bằng hợp đồng

Với mỗi dependency quan trọng, nên ghi:

- Tên thành phần và vai trò trong luồng.
- Phiên bản hoặc hợp đồng API cần tương thích.
- Endpoint, topic, queue hoặc tài nguyên được sử dụng.
- Cách xác nhận sẵn sàng (health check hoặc probe).
- Cơ chế xác thực và quyền truy cập.
- Timeout, retry và giới hạn tần suất.
- Dữ liệu phản hồi hoặc sự kiện liên quan.
- Cách mô phỏng lỗi và phục hồi.
- Người hoặc nhóm chịu trách nhiệm khi dependency không sẵn sàng.

Ví dụ, test tạo đơn có thể phụ thuộc vào Inventory API. Cần biết API đang dùng sandbox nào, endpoint theo môi trường, tài khoản dịch vụ có quyền giữ hàng không và response timeout được xử lý ra sao. Chỉ ghi “cần dịch vụ kho” không đủ để tái tạo điều kiện.

### 3.4. Lập đồ thị phụ thuộc và thứ tự chuẩn bị

Một test có thể phụ thuộc vào nhiều thành phần; một thành phần có thể phục vụ nhiều test. Biểu diễn quan hệ giúp xác định thứ tự setup và điểm có thể chặn việc chạy.

~~~mermaid
flowchart TD
    ENV["Test environment ready"] --> DB["Database and schema"]
    ENV --> AUTH["Identity service"]
    ENV --> CATALOG["Catalog service"]
    DB --> FIX["Seed customer, product and stock"]
    AUTH --> TOKEN["Create authenticated session"]
    CATALOG --> CART["Build eligible cart"]
    FIX --> CART
    TOKEN --> ORDER["Execute create-order test"]
    CART --> ORDER
    ORDER --> BROKER["Message broker"]
    ORDER --> VERIFY["Verify order and reservation"]
    BROKER --> EVENT["Verify OrderCreated event"]
~~~

Sơ đồ là ví dụ về quan hệ chuẩn bị. Trình tự cụ thể phụ thuộc kiến trúc dự án. Nếu một dependency không sẵn sàng, có thể chặn nhiều test phía sau; cần nhận diện sớm để tránh ghi hàng loạt test là fail do cùng một nguyên nhân hạ tầng.

## 4. Xác định cấu hình cần thiết

Cấu hình là các giá trị điều khiển cách ứng dụng hoặc môi trường hoạt động. Cùng một bộ dữ liệu có thể tạo kết quả khác nếu múi giờ, tiền tệ, feature flag, timeout hoặc chính sách xác thực khác nhau.

### 4.1. Các nhóm cấu hình thường gặp

| Nhóm cấu hình | Ví dụ | Ảnh hưởng đến kiểm thử |
|---|---|---|
| Môi trường | local, test, staging, sandbox | Xác định tài nguyên và dịch vụ được sử dụng |
| Endpoint | Base URL, database URL, broker address | Quyết định nơi gửi request và lưu dữ liệu |
| Xác thực | Client ID, role mapping, token issuer | Ảnh hưởng quyền và danh tính |
| Nghiệp vụ | Ngưỡng đơn hàng, mức giảm tối đa, thời hạn giữ hàng | Thay đổi kết quả quy tắc |
| Thời gian | Time zone, clock, timeout, lịch chạy | Ảnh hưởng hạn dùng và tác vụ định thời |
| Định dạng và ngôn ngữ | Locale, encoding, currency | Ảnh hưởng số, ngày tháng và thông báo |
| Tính năng | Feature flag, rollout percentage | Bật/tắt nhánh xử lý |
| Tích hợp | Retry, circuit breaker, webhook secret | Ảnh hưởng hành vi khi phụ thuộc lỗi |
| Giới hạn tài nguyên | Rate limit, pool size, file size | Ảnh hưởng tải và giới hạn đầu vào |

Test case cần ghi các cấu hình làm thay đổi kết quả mong đợi. Không cần liệt kê mọi tham số của ứng dụng nếu chúng không liên quan đến hành vi được kiểm tra.

### 4.2. Ghi giá trị và nguồn cấu hình

Mỗi cấu hình liên quan nên có tên, giá trị kỳ vọng, nguồn cung cấp và cách xác minh. Ví dụ:

| Config ID | Tên cấu hình | Giá trị cho test | Nguồn / cách xác minh |
|---|---|---|---|
| CFG-ENV-01 | Environment | test | Biến môi trường hoặc profile đang hoạt động |
| CFG-CUR-01 | Currency | VND | Cấu hình cửa hàng và phản hồi API |
| CFG-TZ-01 | Time zone | Asia/Ho_Chi_Minh | Cấu hình dịch vụ và đồng hồ test |
| CFG-VCH-01 | Voucher minimum | 500.000 | Cấu hình nghiệp vụ đã seed |
| CFG-VCH-02 | Voucher discount | 10% | Bản ghi voucher |
| CFG-VCH-03 | Maximum discount | 100.000 | Bản ghi voucher |
| CFG-FLAG-01 | Voucher feature | Enabled | Feature flag tại môi trường test |

Các giá trị trên là minh họa. Khi ghi tài liệu dự án, dùng giá trị thực đã được phê duyệt và tránh chép bí mật như mật khẩu, private key hoặc token vào test case. Thay vào đó, ghi tên secret reference hoặc hướng dẫn lấy từ kho bí mật được quản lý.

### 4.3. Cấu hình mặc định và cấu hình ghi đè

Cần phân biệt cấu hình mặc định của ứng dụng với cấu hình được truyền riêng cho môi trường hoặc test. Ví dụ, timeout mặc định là 5 giây nhưng môi trường CI ghi đè thành 10 giây. Nếu test dựa vào thời gian chờ, cần biết giá trị hiệu lực cuối cùng.

Một số lỗi thường gặp:

- Test chạy local và CI dùng profile khác nhau.
- Biến môi trường bị thiếu nên ứng dụng âm thầm dùng giá trị mặc định.
- Feature flag bật ở staging nhưng tắt trong môi trường test.
- Cấu hình cache khiến dữ liệu cũ còn được sử dụng.
- Giá trị cấu hình thay đổi nhưng test data chưa được cập nhật tương ứng.

Nên ghi rõ thứ tự ưu tiên của nguồn cấu hình nếu ứng dụng hỗ trợ nhiều lớp: giá trị mặc định, file profile, biến môi trường, secret store và tham số runtime. Test cần xác minh cấu hình hiệu lực chứ không chỉ kiểm tra file cấu hình tồn tại.

### 4.4. Kiểm soát thời gian, múi giờ và locale

Thời gian và locale là những cấu hình dễ gây sai lệch giữa máy phát triển, CI và môi trường triển khai.

Với chức năng phụ thuộc thời hạn, hãy xác định:

- Mốc thời gian được lấy từ máy chủ, database hay clock giả lập.
- Múi giờ được dùng để diễn giải thời điểm.
- Độ chính xác đến ngày, giây hay mili giây.
- Có thể đóng băng hoặc dịch chuyển clock trong test không.
- Tác vụ định thời được kích hoạt bằng scheduler thật hay cơ chế điều khiển test.

Với định dạng, hãy xác định locale, encoding, dấu thập phân, phân cách hàng nghìn và quy tắc hiển thị ngày. Một giá trị tiền tệ có thể được lưu đúng nhưng hiển thị khác theo locale; test phải phân biệt giá trị nghiệp vụ và cách trình bày.

## 5. Xác định mức độ thật của môi trường và dependency

Không phải mọi test đều cần toàn bộ hệ thống thật. Mức độ thay thế dependency phải phù hợp với mục tiêu và loại kiểm thử.

| Loại kiểm thử | Dependency thường dùng | Mục tiêu bằng chứng |
|---|---|---|
| Unit test | Mock, stub hoặc fake | Logic đơn vị xử lý đúng với phản hồi dependency đã kiểm soát |
| Component test | Thành phần thật cùng dependency giả lập | Hành vi của một thành phần trong ranh giới xác định |
| Integration test | Một hoặc nhiều dịch vụ thật hoặc container tương thích | Hợp đồng, giao tiếp và lưu trữ giữa các thành phần |
| End-to-end test | Luồng hệ thống gần với vận hành thực | Hành vi xuyên suốt qua giao diện và dịch vụ |
| Contract test | Provider/consumer contract và stub tương ứng | Hai bên tương thích với hợp đồng đã công bố |
| Performance test | Môi trường, dữ liệu và tải gần mục tiêu | Thông lượng, độ trễ và giới hạn dưới tải |

Mock có thể giúp test nhanh và cô lập, nhưng nó chỉ phản ánh hành vi đã lập trình trong mock. Nếu mock luôn trả thành công, test không chứng minh hệ thống xử lý timeout, lỗi xác thực hoặc schema thay đổi từ provider thật. Các rủi ro tích hợp cần được xác minh bằng contract test hoặc integration test phù hợp.

### 5.1. Ghi rõ dependency được thay thế

Ví dụ test áp dụng voucher có thể dùng:

- Database test thật để xác minh voucher và lịch sử sử dụng.
- Service danh mục thật hoặc container để lấy giá sản phẩm.
- Stub cho dịch vụ email vì test không kiểm tra nội dung email.
- Clock giả lập để kiểm tra mốc hết hạn.
- Fake payment provider nếu test chỉ cần tạo đơn và chưa kiểm tra thanh toán thật.

Mỗi thay thế cần có lý do và giới hạn bằng chứng. Nếu test case yêu cầu xác minh email đã được gửi qua nhà cung cấp, không thể dùng stub nội bộ rồi kết luận nhà cung cấp thật đã nhận email.

### 5.2. Kiểm tra readiness trước khi chạy

Một bước readiness có thể xác minh:

1. Ứng dụng và dependency bắt buộc đã khởi động.
2. Health endpoint hoặc probe trả trạng thái sẵn sàng.
3. Database có schema đúng phiên bản.
4. Topic/queue và bucket cần thiết đã tồn tại.
5. Tài khoản dịch vụ có quyền phù hợp.
6. Endpoint trỏ đúng môi trường test.
7. Feature flag và cấu hình nghiệp vụ có giá trị dự kiến.
8. Đồng hồ và múi giờ đúng với kịch bản.
9. Test data setup hoàn tất và có thể đọc lại.

Nếu readiness thất bại, test case phụ thuộc nên được đánh dấu BLOCKED hoặc không chạy theo quy ước dự án. Tránh ghi FAIL cho hành vi nghiệp vụ khi chưa đến được bước kiểm tra mục tiêu.

## 6. Thiết kế dữ liệu có thể tái tạo và cô lập

Một bộ dữ liệu tốt phải ổn định đủ để lặp lại, đồng thời tránh việc các test làm ảnh hưởng lẫn nhau.

### 6.1. Cô lập dữ liệu giữa các test

Có thể dùng các chiến lược:

- Tạo dữ liệu riêng cho từng test case.
- Dùng namespace hoặc tiền tố định danh theo lần chạy.
- Chạy trong transaction và rollback sau test nếu kiến trúc hỗ trợ.
- Tạo database/schema riêng cho worker hoặc pipeline.
- Reset fixture về trạng thái ban đầu trước mỗi test.
- Dùng tài khoản hoặc tài nguyên riêng cho các test chạy song song.

Không nên dùng chung một voucher một lần cho nhiều test song song. Test thứ nhất có thể đổi voucher trước khi test thứ hai chạy, làm test thứ hai thất bại không ổn định. Nếu cần dùng chung fixture chỉ đọc, bảo đảm không test nào sửa trạng thái của fixture đó.

### 6.2. Tính duy nhất và khả năng lặp lại

Dữ liệu cần định danh duy nhất để tránh xung đột khi nhiều lần chạy diễn ra. Có thể tạo ID dựa trên run ID, test ID hoặc cơ chế fixture builder. Tuy nhiên, dữ liệu ngẫu nhiên phải có seed hoặc log để tái tạo khi lỗi.

Ví dụ:

~~~text
runId = RUN-2026-12-10-001
testId = TC-ORD-01
customerId = TEST-RUN-20261210-001-CUS
orderReference = TEST-RUN-20261210-001-ORD
~~~

Đây là quy ước minh họa. Không nên dựa vào giá trị thời gian đơn thuần nếu nhiều test có thể khởi chạy đồng thời trong cùng một đơn vị thời gian. Dùng UUID hoặc cơ chế cấp phát ID có bảo đảm duy nhất sẽ phù hợp hơn khi cần.

### 6.3. Setup, teardown và khôi phục

Mỗi test case cần mô tả dữ liệu phải tạo trước và cách dọn dẹp sau khi chạy:

- **Setup:** tạo fixture, cấu hình trạng thái, cấp quyền và kiểm tra quan hệ.
- **Execution:** thực hiện hành động và lưu ID phát sinh.
- **Verification:** đọc lại dữ liệu và xác minh kết quả.
- **Teardown:** xóa dữ liệu test, giải phóng tài nguyên hoặc khôi phục trạng thái.
- **Recovery:** xử lý dữ liệu còn sót khi test bị dừng đột ngột.

Không phải lúc nào cũng nên xóa dữ liệu ngay. Với test cần bằng chứng hoặc điều tra lỗi, có thể giữ dữ liệu trong một khoảng thời gian có kiểm soát và gắn nhãn rõ ràng. Cần có chính sách dọn dữ liệu cũ để tránh làm đầy môi trường.

### 6.4. Dữ liệu nhạy cảm và dữ liệu đại diện

Ưu tiên dữ liệu tổng hợp (synthetic data) hoặc dữ liệu đã được ẩn danh đúng cách. Không đưa mật khẩu, token, số thẻ thanh toán, địa chỉ cá nhân thật hoặc thông tin bí mật vào Markdown, log hoặc repository. Nếu test cần một secret, ghi tên tham chiếu và cách cấp quyền truy cập từ secret manager.

Dữ liệu tổng hợp vẫn cần phản ánh các đặc điểm quan trọng: độ dài, phân bố, ký tự Unicode, quan hệ và quy mô. Dữ liệu quá đơn giản có thể không phát hiện lỗi mã hóa, chuẩn hóa hoặc hiệu năng.

## 7. Ví dụ xuyên suốt: điều kiện cho test tạo đơn hàng

Giả sử test case TC-ORD-01 kiểm tra tạo đơn thành công với một sản phẩm còn hàng. Kết quả mong đợi là đơn được tạo ở trạng thái PENDING_PAYMENT, giữ đúng số lượng và phát một sự kiện OrderCreated.

### 7.1. Dữ liệu cần thiết

| Data ID | Đối tượng | Giá trị / trạng thái | Mục đích |
|---|---|---|---|
| DATA-CUS-01 | Customer | ACTIVE, hạng GOLD | Chủ thể tạo đơn |
| DATA-AUTH-01 | Session | Đã xác thực, có quyền đặt hàng | Bảo đảm request có danh tính hợp lệ |
| DATA-PROD-01 | Product | ACTIVE, giá 700.000 VND | Sản phẩm được đặt |
| DATA-INV-01 | Inventory | Khả dụng 10 đơn vị | Bảo đảm đủ hàng |
| DATA-ADDR-01 | Address | Thuộc DATA-CUS-01, trong khu vực hỗ trợ | Địa chỉ giao hàng |
| DATA-CART-01 | Cart | Một dòng DATA-PROD-01, quantity = 1 | Dữ liệu đầu vào của test |

Dữ liệu cần có quan hệ nhất quán: giỏ hàng thuộc đúng khách hàng, địa chỉ thuộc cùng khách hàng, sản phẩm đang được bán và tồn kho liên kết với đúng kho phục vụ địa chỉ giao hàng.

### 7.2. Dependency cần sẵn sàng

| Dependency | Vai trò | Cách chuẩn bị / xác minh |
|---|---|---|
| Identity service | Xác thực khách hàng | Health check thành công; cấp token test có quyền |
| Catalog service | Đọc sản phẩm và giá | Endpoint test sẵn sàng; sản phẩm DATA-PROD-01 truy vấn được |
| Inventory service | Kiểm tra và giữ hàng | Có 10 đơn vị khả dụng; API reservation hoạt động |
| Order service | Xử lý tạo đơn | Phiên bản cần test đã triển khai; health check đạt |
| Database | Lưu đơn và reservation | Schema đúng phiên bản, tài khoản test có quyền |
| Message broker | Chuyển sự kiện | Topic/queue đã tồn tại; consumer hoặc event probe sẵn sàng |

Nếu mục tiêu chỉ là kiểm tra logic Order service, một số dependency có thể được thay bằng stub. Nếu mục tiêu là xác minh tích hợp xuyên suốt, cần dùng các thành phần thật theo phạm vi đã chọn.

### 7.3. Cấu hình cần thiết

| Config ID | Cấu hình | Giá trị kỳ vọng |
|---|---|---|
| CFG-ENV-01 | Profile | test |
| CFG-CUR-01 | Currency | VND |
| CFG-TZ-01 | Time zone | Asia/Ho_Chi_Minh |
| CFG-ORD-01 | Order creation | Enabled |
| CFG-INV-01 | Inventory reservation | Enabled |
| CFG-ORD-02 | Initial order state | PENDING_PAYMENT |
| CFG-MSG-01 | Order event publishing | Enabled |
| CFG-HTTP-01 | Order API base URL | Endpoint của môi trường test |

Giá trị này cần được xác minh từ cấu hình hiệu lực và hành vi quan sát được. Không ghi token hoặc mật khẩu thực vào bảng; chỉ tham chiếu credential được cấp qua cơ chế an toàn.

### 7.4. Setup và teardown

**Setup**

1. Xác minh môi trường test và các health check.
2. Tạo DATA-CUS-01 và cấp quyền đặt hàng.
3. Tạo DATA-PROD-01 với giá đã xác định.
4. Đặt tồn kho ban đầu là 10.
5. Tạo DATA-ADDR-01 và DATA-CART-01.
6. Xác minh quan hệ dữ liệu và đọc lại các giá trị nền.
7. Lưu snapshot tồn kho ban đầu để so sánh.

**Thực thi và xác minh**

1. Gửi yêu cầu tạo đơn với token của DATA-CUS-01.
2. Lưu orderId trong phản hồi.
3. Đọc lại đơn và xác minh trạng thái PENDING_PAYMENT, khách hàng, dòng hàng và tổng tiền.
4. Đọc reservation và xác minh đúng một đơn vị đã được giữ.
5. Đọc tồn kho khả dụng và xác minh giá trị còn 9 theo mô hình tồn kho của ví dụ.
6. Kiểm tra event log có một sự kiện OrderCreated gắn với orderId.

**Teardown**

1. Hủy hoặc xóa đơn theo API cleanup dành cho test.
2. Giải phóng reservation nếu thao tác cleanup không tự thực hiện.
3. Khôi phục tồn kho về giá trị ban đầu.
4. Xóa giỏ hàng, địa chỉ và tài khoản test nếu chúng được tạo riêng cho lần chạy.
5. Kiểm tra không còn tài nguyên tạm thời.
6. Lưu log và bằng chứng cần thiết trước khi xóa dữ liệu.

Nếu test thất bại giữa chừng, teardown vẫn cần có cơ chế chạy hoặc có tác vụ dọn dữ liệu còn sót. Nếu dữ liệu được giữ lại để điều tra, gắn nhãn và thời hạn xóa rõ ràng.

## 8. Ghi dữ liệu, dependency và cấu hình vào test case

Không cần nhồi toàn bộ chi tiết setup vào một ô mô tả dài. Có thể dùng các trường riêng và tham chiếu đến fixture hoặc tài liệu môi trường.

Một cấu trúc test case thực dụng gồm:

| Trường | Nội dung |
|---|---|
| Test Case ID / Title | Mã và mục tiêu ngắn |
| Requirement / Risk | Yêu cầu và rủi ro được bao phủ |
| Preconditions | Trạng thái phải có trước khi chạy |
| Test Data | Data ID, giá trị và quan hệ cần thiết |
| Dependencies | Dịch vụ, hệ thống, tài nguyên và phiên bản |
| Configuration | Profile, flag, endpoint, locale, timezone và giá trị hiệu lực |
| Setup Procedure | Các bước chuẩn bị |
| Steps / Action | Thao tác cần thực hiện |
| Expected Result | Kết quả quan sát được |
| Verification Source | API, database, event log, metric hoặc giao diện |
| Teardown / Recovery | Cách dọn và khôi phục |
| Execution Notes | Run ID, môi trường, phiên bản và bằng chứng |

Ví dụ mô tả rút gọn:

~~~text
TC-ORD-01 - Tạo đơn với một sản phẩm còn hàng

Preconditions:
- Customer DATA-CUS-01 ACTIVE, role CUSTOMER.
- Product DATA-PROD-01 ACTIVE, price 700000 VND.
- Inventory DATA-INV-01 available = 10.
- Address DATA-ADDR-01 thuộc customer DATA-CUS-01.

Dependencies:
- Identity, Catalog, Inventory, Order services.
- Test database và message broker sẵn sàng.

Configuration:
- Profile = test.
- Currency = VND.
- Inventory reservation = enabled.
- Order event publishing = enabled.

Expected:
- Tạo đúng một order ở trạng thái PENDING_PAYMENT.
- Giữ một đơn vị hàng.
- Phát đúng một OrderCreated gắn với orderId.
~~~

Mẫu này có thể được chuyển thành cấu trúc trong test management tool hoặc metadata của automated test. Điều quan trọng là các tham chiếu phải trỏ đến dữ liệu và cấu hình có thể tìm thấy, không phải tên gọi không có cách phân giải.

## 9. Xử lý dependency không sẵn sàng và cấu hình sai

Khi test không chạy được, cần xác định nguyên nhân thuộc setup, môi trường hay sản phẩm.

| Tình huống | Dấu hiệu | Cách xử lý và trạng thái |
|---|---|---|
| Test data chưa được tạo | Không tìm thấy tài khoản hoặc sản phẩm fixture | Chạy lại setup; ghi BLOCKED nếu chưa thể thực hiện |
| Dữ liệu quan hệ sai | Giỏ hàng thuộc khách hàng khác | Sửa fixture; không kết luận lỗi nghiệp vụ |
| Dependency chưa sẵn sàng | Health check thất bại hoặc timeout trước bước mục tiêu | Khôi phục dịch vụ hoặc dùng dependency thay thế đã được phê duyệt |
| Endpoint trỏ nhầm môi trường | Request đến sandbox hoặc production ngoài dự kiến | Dừng test, sửa cấu hình và xác minh lại |
| Feature flag sai | Nhánh cần kiểm tra không được kích hoạt | Đặt flag đúng và ghi lại giá trị hiệu lực |
| Schema không tương thích | Migration thiếu hoặc API contract khác phiên bản | Đồng bộ phiên bản trước khi chạy |
| Secret thiếu hoặc hết hạn | Xác thực dependency thất bại | Cấp credential test qua secret manager |
| Clock/timezone sai | Test hạn dùng cho kết quả không ổn định | Đồng bộ hoặc điều khiển clock theo kịch bản |

Nếu lỗi xảy ra trước khi thực hiện hành động mục tiêu, không nên gán FAIL cho test nghiệp vụ. Ghi trạng thái BLOCKED hoặc setup failure theo quy ước của dự án, kèm dependency/configuration cụ thể và bằng chứng.

## 10. Quản lý phiên bản và khả năng tái tạo

Kết quả kiểm thử chỉ có thể so sánh khi biết test chạy trên phiên bản nào của ứng dụng, schema, dịch vụ phụ thuộc và dữ liệu. Với mỗi lần chạy quan trọng, nên ghi:

- Commit, build number hoặc image tag của ứng dụng.
- Phiên bản API và schema database.
- Phiên bản các dependency hoặc container image.
- Test data seed/version.
- Profile và các cấu hình hiệu lực liên quan.
- Feature flag.
- Run ID, thời điểm, múi giờ và runner.
- Kết quả health check và log cần thiết.

Không nên ghi toàn bộ cấu hình bí mật vào log. Có thể ghi tên secret reference, phiên bản secret hoặc fingerprint không nhạy cảm để biết lần chạy dùng cấu hình nào mà không tiết lộ giá trị.

Nếu một test chỉ thất bại trên CI, các thông tin trên giúp tìm khác biệt giữa CI và local: phiên bản dịch vụ, locale, timezone, dữ liệu seed, số worker chạy song song hoặc giá trị biến môi trường.

## 11. Những lỗi thường gặp

| Lỗi thường gặp | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ ghi đầu vào mà bỏ dữ liệu nền | Test phụ thuộc bản ghi tồn tại ngoài dự kiến | Liệt kê fixture, quan hệ và trạng thái ban đầu |
| Dùng chung dữ liệu có thể thay đổi | Test chạy song song ảnh hưởng lẫn nhau | Cô lập dữ liệu hoặc dùng fixture chỉ đọc |
| Chỉ ghi tên dependency | Không biết endpoint, phiên bản hay trạng thái sẵn sàng | Mô tả hợp đồng và readiness check |
| Dùng mock nhưng kết luận tích hợp thật hoạt động | Bằng chứng vượt quá phạm vi test | Ghi rõ dependency thay thế và giới hạn kết luận |
| Không ghi cấu hình hiệu lực | Local và CI có hành vi khác nhau | Ghi profile, feature flag, timezone và giá trị liên quan |
| Dùng dữ liệu thật không được kiểm soát | Rủi ro riêng tư và khó tái tạo | Dùng dữ liệu tổng hợp hoặc đã ẩn danh |
| Không có teardown | Dữ liệu và tài nguyên tồn đọng gây ảnh hưởng test sau | Ghi bước cleanup, recovery và chính sách giữ bằng chứng |
| Setup lỗi nhưng đánh dấu test fail | Báo cáo sai nguyên nhân chất lượng | Phân biệt BLOCKED/setup failure với product failure |
| Không ghi phiên bản môi trường | Không thể tái hiện lỗi sau nâng cấp | Lưu run ID, build, schema và dependency version |

## 12. Checklist rà soát trước khi chạy test

**Dữ liệu**
- Đã liệt kê input, fixture, dữ liệu tham chiếu, lịch sử và trạng thái ban đầu chưa?
- Các bản ghi có quan hệ đúng và thuộc đúng tài khoản không?
- Dữ liệu có đại diện cho lớp hợp lệ, không hợp lệ và giá trị biên cần kiểm tra không?
- Dữ liệu có thể tạo lại, cô lập và dọn dẹp không?
- Dữ liệu nhạy cảm có được thay bằng dữ liệu tổng hợp hoặc cơ chế bảo vệ phù hợp không?

**Dependency**
- Đã liệt kê dependency bắt buộc, tùy chọn và có thể thay thế chưa?
- Phiên bản, endpoint, quyền truy cập và hợp đồng đã rõ chưa?
- Health check hoặc readiness probe có thể xác nhận sẵn sàng không?
- Mock/stub có phù hợp với mục tiêu và giới hạn bằng chứng đã được ghi rõ không?
- Có cách mô phỏng lỗi và phục hồi dependency không?

**Cấu hình**
- Profile và endpoint có trỏ đúng môi trường không?
- Feature flag, giới hạn nghiệp vụ và cấu hình hiệu lực có đúng không?
- Timezone, locale, currency và clock có phù hợp không?
- Timeout, retry và rate limit có được xác định khi liên quan không?
- Secret được tham chiếu an toàn và không xuất hiện trong tài liệu hoặc log không?

**Tái tạo và xác minh**
- Có setup, verification, teardown và recovery rõ ràng không?
- Có thể phân biệt setup failure với product failure không?
- Run ID, build, schema và dependency version có được lưu không?
- Có nguồn bằng chứng cho dữ liệu, trạng thái và tác dụng phụ không?

## 13. Kết luận

Xác định dữ liệu, dependency và cấu hình giúp test case có đầy đủ điều kiện để chạy và có thể tái tạo. Dữ liệu mô tả đầu vào, fixture, quan hệ và trạng thái ban đầu. Dependency xác định dịch vụ, hạ tầng và tài nguyên phải sẵn sàng. Cấu hình quy định môi trường, tham số nghiệp vụ, thời gian, quyền và các chế độ ảnh hưởng đến hành vi.

Khi những thông tin này được ghi rõ cùng setup, teardown, phiên bản và nguồn xác minh, người thực hiện có thể chuẩn bị đúng điều kiện, phân biệt lỗi môi trường với lỗi sản phẩm và lặp lại kết quả đáng tin cậy. Đây là nền tảng để test case có cấu trúc tốt, hỗ trợ kiểm thử thủ công lẫn tự động và duy trì khả năng truy vết từ yêu cầu đến bằng chứng thực thi.
