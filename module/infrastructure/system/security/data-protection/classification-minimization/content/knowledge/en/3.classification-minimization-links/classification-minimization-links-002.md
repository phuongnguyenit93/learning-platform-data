# Minimization giảm attack surface

## 1. Mối liên hệ giữa tối thiểu hóa dữ liệu và bề mặt tấn công

Trong hệ thống xử lý dữ liệu, **data minimization (tối thiểu hóa dữ liệu)** là nguyên tắc chỉ thu thập, sử dụng, chia sẻ, lưu trữ và giữ dữ liệu **cần thiết cho mục đích đã xác định**, với độ chi tiết, số lượng bản ghi, số bên nhận và thời gian lưu phù hợp. Việc tối thiểu hóa cần được thực hiện ở mỗi giai đoạn, không dừng ở bước thiết kế biểu mẫu thu thập.

**Attack surface (bề mặt tấn công)** thường chỉ tổng thể những điểm và con đường mà tác nhân đe dọa có thể khai thác để tương tác hoặc xâm nhập hệ thống: API, tài khoản, đặc quyền, giao diện quản trị, hạ tầng, tích hợp, luồng dữ liệu và cấu hình liên quan. Dữ liệu càng phân tán, càng nhiều nơi chứa dữ liệu nhạy cảm và càng nhiều người/hệ thống có quyền tiếp cận, thì thường càng có nhiều **đường phơi lộ dữ liệu** phải bảo vệ. Tối thiểu hóa dữ liệu giúp thu nhỏ các đường này, đồng thời giới hạn thiệt hại nếu một điểm bị xâm phạm.

Đây là bài học **“Minimization giảm attack surface”** thuộc chương **Mối liên hệ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong phạm vi module, người học thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ tới masking, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, bạn có thể:

- Giải thích cơ chế mà mỗi dữ liệu không cần thiết làm tăng số vị trí lưu, luồng truyền, bên được quyền truy cập hoặc khoảng thời gian phơi lộ.
- Phân biệt **giảm bề mặt tấn công** với **giảm tác động của sự cố (blast radius)**.
- Kết nối nhãn phân loại với quyết định **không thu thập**, **giảm độ chi tiết**, **giới hạn người nhận**, **rút ngắn retention** và **xóa khi hết mục đích**.
- Phân tích một luồng dữ liệu từ API, database, log, analytics, test, backup đến đối tác và đề xuất biện pháp tối thiểu hóa tại từng điểm.
- Đo lường, kiểm thử và rà soát kết quả giảm phơi lộ thay vì chỉ tuyên bố đã áp dụng nguyên tắc.

## 2. Vì sao ít dữ liệu hơn thường giúp giảm rủi ro?

Hãy hình dung một thông tin liên hệ khách hàng xuất hiện tại database giao dịch, file CSV xuất thủ công, log HTTP, kho phân tích, máy của nhà phát triển, môi trường staging và bản sao lưu. Mỗi nơi có thể có tài khoản, công cụ, chính sách, lỗi cấu hình hoặc nhà cung cấp khác nhau. Xóa thông tin liên hệ khỏi những nơi **không phục vụ mục đích hợp lệ** giúp giảm số bề mặt cần bảo vệ.

Cần tách hai hiệu ứng:

| Hiệu ứng | Cơ chế | Ví dụ |
| --- | --- | --- |
| **Giảm bề mặt tấn công** | Bỏ endpoint, quyền đọc, bản sao, tích hợp hoặc đường truyền không cần thiết có thể bị lợi dụng | Hủy API xuất toàn bộ danh sách khách hàng vốn không còn ai sử dụng |
| **Giảm khả năng phơi lộ** | Ít dữ liệu nhạy cảm đi qua hoặc cư trú ở một thành phần dễ bị xâm phạm | Log chỉ giữ mã yêu cầu và mã lỗi thay cho toàn bộ request có địa chỉ |
| **Giảm blast radius** | Một sự cố thành công vẫn xảy ra nhưng dữ liệu có thể bị lấy, suy luận hoặc sửa đổi ít hơn | Tài khoản BI bị chiếm chỉ thấy số đơn theo khu vực, không thấy từng người nhận |
| **Giảm thời gian có thể bị khai thác** | Dữ liệu và đặc quyền hết hạn theo nhu cầu thực tế | Link tải báo cáo tự hết hạn; dữ liệu tạm được xóa sau khi hoàn tất tác vụ |
| **Giảm chi phí kiểm soát** | Ít nơi giữ dữ liệu nhạy cảm giúp chính sách truy cập, kiểm toán và xóa dễ quản lý hơn | Thay nhiều file xuất cá nhân bằng một truy vấn tổng hợp có kiểm soát |

**Lưu ý về thuật ngữ:** ít bản ghi hơn không nhất thiết làm giảm số cổng mạng hoặc lỗ hổng phần mềm. Khi chỉ xóa bớt bản ghi trong cùng một database, tác động trực tiếp có thể là **giảm thiệt hại nếu bị lộ**, còn bề mặt tấn công kỹ thuật vẫn tồn tại. Khi bỏ cả hệ thống sao chép, endpoint hoặc đặc quyền không cần thiết, bề mặt tấn công thực sự có thể thu nhỏ. Không đánh đồng hai hiệu ứng khi đánh giá kết quả.

### 2.1. Minh họa một chuỗi rủi ro

~~~mermaid
flowchart LR
    A[Thu thập nhiều hơn nhu cầu] --> B[Lưu và chia sẻ ở nhiều nơi hơn]
    B --> C[Thêm tài khoản, luồng truyền, bản sao]
    C --> D[Thêm cơ hội truy cập sai hoặc lộ lọt]
    D --> E[Khả năng và tác động sự cố có thể tăng]
    F[Tối thiểu hóa ở từng bước] --> G[Bớt dữ liệu, bản sao, quyền và thời gian giữ]
    G --> H[Ít đường phơi lộ hơn; giới hạn hậu quả]
~~~

Đây là mô hình nhân quả để **nhận diện và ưu tiên kiểm soát**, không phải công thức khẳng định cứ giảm 50% dữ liệu thì xác suất tấn công giảm 50%. Mối đe dọa, chất lượng cấu hình, giá trị của dữ liệu còn lại, khả năng liên kết thông tin và các biện pháp bảo vệ đều ảnh hưởng rủi ro.

## 3. Năm chiều cần tối thiểu hóa

Phần lớn hệ thống chỉ hỏi “thu thập những cột nào?”. Để giảm phơi lộ thực tế, cần xét ít nhất năm chiều:

| Chiều | Câu hỏi kiểm tra | Cách giảm phù hợp |
| --- | --- | --- |
| **Thuộc tính và độ chi tiết** | Có cần họ tên, địa chỉ đầy đủ, vị trí chính xác, ngày sinh chính xác hay chỉ cần một thuộc tính suy ra? | Không thu trường dư; lưu tuổi theo nhóm, khu vực đủ rộng, trạng thái xác minh thay cho dữ liệu gốc nếu đáp ứng mục đích |
| **Số bản ghi và phạm vi đối tượng** | Có cần mọi khách hàng, mọi đơn hàng, hay chỉ nhóm phục vụ nghiệp vụ? | Lọc theo tenant, khách hàng, phiên làm việc, khoảng thời gian, tiêu chí nghiệp vụ |
| **Số bản sao và điểm đích** | Dữ liệu có đang lặp lại ở CSV, cache, BI, log, backup, staging, nhà cung cấp? | Xóa bản sao không sử dụng; truy vấn tại nguồn; dùng dạng tổng hợp hoặc dữ liệu giả |
| **Số người và hệ thống được nhận** | Ai thực sự cần biết dữ liệu gốc? | Quyền tối thiểu, kiểm soát theo mục đích, chỉ đưa các trường cần thiết qua API |
| **Thời gian tồn tại** | Dữ liệu cần tồn tại đến lúc nào và có nghĩa vụ giữ nào áp dụng? | Thời hạn retention, TTL cho dữ liệu tạm, vòng đời backup, xóa/khử nhận dạng theo lịch |

Ví dụ: để xác định khách hàng đủ tuổi sử dụng một dịch vụ, hệ thống có thể cần **kết quả đủ tuổi/không đủ tuổi** mà không cần chuyển ngày sinh đầy đủ đến mọi dịch vụ. Nhưng nơi thực hiện xác minh ban đầu có thể vẫn cần thông tin gốc theo quy trình hợp lệ. Tối thiểu hóa phải căn cứ **đúng nhiệm vụ của từng thành phần**, không đơn giản là xóa ngẫu nhiên trường dữ liệu.

## 4. Kết nối classification và minimization

**Data classification (phân loại dữ liệu)** trả lời: “Nếu dữ liệu này bị lộ, bị sửa, sử dụng sai hoặc mất khả dụng thì hậu quả nghiêm trọng đến mức nào?”. **Data minimization** trả lời: “Với một mục đích cụ thể, cần giữ lại bao nhiêu dữ liệu, ở đâu, cho ai và trong bao lâu?”. Hai hoạt động bổ sung nhau:

1. **Kiểm kê và xác định mục đích:** biết tập dữ liệu được tạo/nhận từ đâu, vì sao cần và ai chịu trách nhiệm.
2. **Gắn nhãn theo tác động:** nhận diện tài sản Công khai, Nội bộ, Mật, Hạn chế nghiêm ngặt hoặc thang tương đương của tổ chức.
3. **Ưu tiên tối thiểu hóa theo mức nhạy cảm:** dữ liệu có hậu quả nghiêm trọng khi lộ cần được xem xét kỹ hơn về lý do tồn tại ở từng nơi.
4. **Lựa chọn biến đổi và kiểm soát:** loại bỏ trường, tổng hợp, pseudonymization, masking, giới hạn truy cập, chia sẻ có điều kiện, retention hoặc xóa.
5. **Đánh giá lại dữ liệu dẫn xuất:** dữ liệu ít trường hơn có thể vẫn nhạy cảm; chỉ hạ nhãn khi đã đánh giá tác động, khả năng tái nhận dạng và được phê duyệt phù hợp.

| Tình huống | Quyết định phân loại | Quyết định tối thiểu hóa |
| --- | --- | --- |
| Token truy cập đang hoạt động | Bí mật xác thực cần bảo vệ đặc biệt | Không ghi vào log hoặc analytics; chỉ giữ nơi quản lý secret |
| Họ tên + số điện thoại + địa chỉ giao | Dữ liệu cá nhân, thường cần kiểm soát như dữ liệu Mật theo chính sách | Dịch vụ giao nhận nhận đúng trường cần giao; báo cáo thống kê không nhận các trường liên hệ |
| Trạng thái đơn hàng không kèm định danh | Có thể ít nhạy cảm hơn khi tách hoàn toàn khỏi cá nhân | API hỗ trợ khách chỉ trả trạng thái của đơn đã được xác thực và cho phép |
| Thống kê theo tỉnh/tháng | Cần kiểm tra khả năng suy ra cá nhân từ nhóm nhỏ và dữ liệu ngoài | Tổng hợp, ẩn nhóm nhỏ, giới hạn chiều truy vấn và người nhận |
| File sao lưu chứa dữ liệu gốc | Kế thừa yêu cầu bảo vệ của dữ liệu nguồn | Chỉ tạo bản cần thiết, kiểm soát truy cập, giữ theo lịch, xóa theo vòng đời |

Nhãn dữ liệu **không tự động thay đổi** khi có mã hóa hoặc giới hạn người đọc: các biện pháp ấy làm giảm khả năng bị xâm phạm hoặc phạm vi tác động trong một kịch bản, nhưng không thay đổi bản chất của dữ liệu gốc. Ngược lại, một tập dữ liệu đã loại bỏ trường định danh vẫn có thể tiết lộ hành vi của cá nhân thông qua tổ hợp thời gian, vị trí hoặc mã giả.

## 5. Ví dụ xuyên suốt: hệ thống bán hàng và giao nhận

Giả sử nền tảng bán hàng có ba nhu cầu:

- **Giao hàng:** cần thông tin người nhận và địa chỉ để giao đúng đơn.
- **Hỗ trợ khách hàng:** cần tìm đơn và xử lý khiếu nại, đôi lúc phải xem thông tin liên hệ theo quyền và mục đích.
- **Báo cáo hiệu suất:** cần số đơn, tổng doanh thu, thời gian vận chuyển theo tháng và vùng.

Thiết kế ban đầu trả cùng đối tượng dữ liệu qua nhiều API:

~~~json
{
  "orderId": "ORD-1024",
  "customerId": "CUS-395",
  "recipientName": "Nguyen Van A",
  "phone": "09xx-xxx-xxx",
  "email": "customer@example.invalid",
  "fullAddress": "Dia chi minh hoa",
  "createdAt": "2026-11-20T08:30:00+07:00",
  "shippingRegion": "HCM",
  "totalAmount": 450000,
  "paymentReference": "PAY-888",
  "deliveryStatus": "IN_TRANSIT"
}
~~~

Nếu cả dịch vụ phân tích, màn hình tổng quan và webhook đối tác đều nhận đối tượng đầy đủ, mỗi bên phải tự bảo vệ các trường không dùng. Đường đi và diện tích phơi lộ tăng dù cùng một luồng nghiệp vụ.

### 5.1. Thiết kế đầu ra theo từng mục đích

**Dịch vụ giao nhận** chỉ nhận các trường giao hàng cần thiết, đúng đơn được giao:

~~~json
{
  "orderId": "ORD-1024",
  "recipientName": "Nguyen Van A",
  "phone": "09xx-xxx-xxx",
  "fullAddress": "Dia chi minh hoa",
  "deliveryStatus": "IN_TRANSIT"
}
~~~

**Trang theo dõi cho khách đã được xác thực** có thể chỉ cần:

~~~json
{
  "orderId": "ORD-1024",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryWindow": "2026-11-22"
}
~~~

**Báo cáo tháng** nên truy vấn dữ liệu tổng hợp; không truyền cả danh sách đơn về phía trình duyệt rồi mới tính:

~~~sql
SELECT
    DATE_TRUNC('month', created_at) AS report_month,
    shipping_region,
    COUNT(*) AS order_count,
    SUM(total_amount) AS gross_amount
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY DATE_TRUNC('month', created_at), shipping_region;
~~~

Truy vấn SQL minh họa theo một hệ quản trị hỗ trợ DATE_TRUNC; cách viết cụ thể phụ thuộc công nghệ. Đầu ra cần thêm quy tắc xử lý nhóm quá nhỏ hoặc truy vấn chồng lấn nếu có nguy cơ suy ra khách hàng. **Tổng hợp dữ liệu không đồng nghĩa ẩn danh tuyệt đối.**

### 5.2. So sánh trước và sau

| Điểm xử lý | Trước tối thiểu hóa | Sau tối thiểu hóa | Tác dụng |
| --- | --- | --- | --- |
| API theo dõi | Trả thông tin nhận hàng, thanh toán và hồ sơ | Chỉ trả trạng thái và thời gian dự kiến | Ít trường có thể lộ khi tài khoản khách bị chiếm |
| Báo cáo BI | Sao chép toàn bộ orders sang dashboard | Truy vấn tập số liệu tổng hợp | Giảm dữ liệu cá nhân tại công cụ BI |
| Log | Ghi nguyên request/response | Ghi mã yêu cầu, loại thao tác, trạng thái và mã lỗi | Hạn chế dữ liệu nhạy cảm trong hệ thống log |
| Môi trường test | Copy database production | Dữ liệu giả lập theo trường hợp kiểm thử | Không tạo thêm bản sao dữ liệu thật |
| Export vận hành | CSV mọi đơn trong tháng | Export các đơn được giao cho người nhận có quyền | Giảm quy mô và phạm vi chia sẻ |
| Lưu giữ | Giữ dữ liệu tạm vô thời hạn | TTL hoặc lịch xóa theo mục đích và nghĩa vụ | Thu hẹp cửa sổ phơi lộ theo thời gian |

Từ góc độ thiết kế API, chỉ cần một endpoint trả thừa các trường nhạy cảm là đủ tạo luồng phơi lộ tới log proxy, trình duyệt, công cụ giám sát, SDK và cache. Vì vậy, **chọn trường tại phía server** theo quyền và mục đích; không dựa vào việc giao diện ẩn trường sau khi nhận response đầy đủ.

## 6. Phân tích “đường đi dữ liệu” để tìm nơi có thể giảm

Mỗi dữ liệu nhạy cảm nên có bản đồ **data flow** đơn giản, bao gồm các thành phần sinh, xử lý, sao chép và xóa. Ví dụ:

~~~mermaid
flowchart TD
    F[Biểu mẫu giao hàng] --> V[Kiểm tra nhu cầu và dữ liệu đầu vào]
    V --> DB[(Đơn hàng: dữ liệu cần giao)]
    DB --> API[API giao nhận: đúng trường]
    API --> P[Đối tác được phê duyệt]
    DB --> AGG[Bộ tổng hợp tại nguồn]
    AGG --> BI[BI: số liệu tổng hợp]
    DB -. Không ghi dữ liệu liên hệ .-> LOG[Log: sự kiện và mã lỗi]
    DB --> BACKUP[Backup: chính sách vòng đời]
    SYN[Dữ liệu giả lập] --> TEST[Môi trường kiểm thử]
    DB --> DEL[Hết mục đích và nghĩa vụ giữ: xóa/khử nhận dạng]
~~~

Trong sơ đồ, nhánh tới log là một **ràng buộc thiết kế cần được kiểm chứng bằng kiểm thử**, không có nghĩa database chủ động gửi dữ liệu liên hệ đến log.

Đối với mỗi mũi tên, hãy hỏi:

1. Luồng này phục vụ **mục đích cụ thể** nào? Có còn cần thiết không?
2. Bên nhận cần **những trường nào**, của **bao nhiêu bản ghi**, ở **độ chi tiết nào**?
3. Có thể thực hiện **tính toán tại nguồn** hoặc chia sẻ kết quả đã tổng hợp không?
4. Khi chia sẻ, bên nhận có được phép dùng tiếp, lưu bao lâu và chuyển cho ai khác?
5. Có tồn tại bản sao gián tiếp tại log, debug trace, cache, message queue, export hoặc backup không?
6. Việc xóa ở hệ thống nguồn có kích hoạt hoặc được phản ánh tại các điểm nhận dữ liệu không?

Nếu không trả lời được các câu hỏi này, không nên tự tin rằng hệ thống đã tối thiểu hóa, ngay cả khi giao diện thu thập có rất ít trường.

## 7. Tối thiểu hóa ở từng chặng của vòng đời

### 7.1. Khi thu thập

Thu thập có điều kiện theo nghiệp vụ. Không đưa thông tin “có thể sẽ dùng sau này” vào biểu mẫu, payload sự kiện hoặc kho dữ liệu mặc định. Thiết kế trường **tùy chọn** và độ phân giải phù hợp; ví dụ một tính năng tìm điểm giao gần nhất có thể không cần lưu lịch sử vị trí liên tục.

Không cố giảm đến mức thiếu dữ liệu phục vụ an toàn, đối soát hoặc nghĩa vụ pháp lý. Mỗi trường được giữ phải có lý do cụ thể, chủ sở hữu và thời hạn được xác định.

### 7.2. Trong quá trình xử lý và qua API

Sử dụng request/response DTO hoặc phép chiếu trường để tránh vô tình trả toàn bộ entity database. Mỗi quyền gọi API cần kiểm tra ở phía server; lọc theo tenant, đối tượng, mục đích và các trường được phép. Với API xuất dữ liệu, cần thêm kiểm soát phạm vi, số dòng, thời gian hiệu lực, cơ chế phê duyệt hoặc giám sát phù hợp.

Một cách biểu diễn chính sách đơn giản:

~~~yaml
consumer: shipping-service
purpose: fulfill_order
allowed_fields:
  - order_id
  - recipient_name
  - recipient_phone
  - delivery_address
record_scope: assigned_orders_only
allowed_operations:
  - read
export_policy: deny_bulk_by_default
audit: enabled
~~~

Đây là **metadata minh họa**, không phải định dạng chính thức của công cụ phân quyền. Bộ thực thi phải kiểm tra **quyền thực tế theo từng đơn**, không chỉ dựa vào chuỗi mục đích do client tự khai báo.

### 7.3. Đối với log và quan sát hệ thống

Log cần hỗ trợ vận hành mà không biến thành kho dữ liệu cá nhân thứ hai. Nên ghi event type, request ID ngẫu nhiên, trạng thái, thời lượng và mã lỗi phù hợp; **không log mật khẩu, token, cookie phiên, khóa API, dữ liệu thanh toán hoặc payload liên hệ đầy đủ**.

Ví dụ, thay vì:

~~~text
INFO delivery.request order=ORD-1024 name=... phone=... address=... token=...
~~~

hãy thiết kế:

~~~text
INFO delivery.request request_id=evt-4f21 order_ref=ORD-1024 status=accepted
~~~

Ngay cả order_ref có thể là định danh có khả năng liên kết với cá nhân nên vẫn phải đánh giá quyền truy cập, thời hạn giữ và khả năng tra cứu. Việc masking ở giao diện xem log **không loại bỏ** giá trị nhạy cảm đã ghi trong storage; cần tránh ghi tại nguồn, cấu hình lọc phù hợp và có quy trình xử lý log đã lộ.

### 7.4. Trong phân tích và báo cáo

Ưu tiên kết quả tổng hợp, nhóm dữ liệu có kích thước đủ phù hợp, thống kê theo khung thời gian hoặc địa lý cần thiết. Hạn chế truy vấn tùy ý trên dữ liệu chi tiết với người dùng chỉ cần báo cáo. Kiểm tra kỹ rủi ro suy luận từ nhóm nhỏ, bộ lọc chồng lấn hoặc kết hợp nhiều báo cáo.

Nếu cần mô hình phân tích chi tiết, xem xét pseudonymization, tách kho ánh xạ, kiểm soát liên kết, quyền tải dữ liệu, thời hạn giữ và đánh giá nguy cơ tái nhận dạng. Pseudonymization giảm một số rủi ro nhưng **không tự động loại dữ liệu khỏi phạm vi bảo vệ dữ liệu cá nhân**.

### 7.5. Trong môi trường thử nghiệm và phát triển

**Ưu tiên dữ liệu giả lập (synthetic data)** hoặc bộ dữ liệu tự tạo đáp ứng trường hợp kiểm thử. Không đưa secret production vào test. Nếu phải dùng dữ liệu thật theo ngoại lệ được phê duyệt, cần giảm trường và số dòng, khử/giả danh theo phương pháp phù hợp, kiểm soát quyền và lưu vết xử lý.

Ẩn tên trong dữ liệu thử nghiệm chưa đủ nếu số điện thoại, email, địa chỉ, thời gian và chi tiết giao dịch vẫn tái nhận dạng được người dùng. Test cần cả những trường hợp biên về định dạng và phân bố mà không nhất thiết chứa dữ liệu cá nhân thật.

### 7.6. Trong backup, cache, queue và file tạm

Những nơi này thường bị bỏ sót vì không phải “database chính”. Đối với từng loại, xác định:

- **Backup:** mục tiêu phục hồi, số bản, quyền khôi phục, thời hạn giữ, mã hóa và quy trình hết hạn. Không mặc định có thể xóa ngay từng bản ghi khỏi bản sao bất biến.
- **Cache:** dữ liệu tối thiểu phục vụ tác vụ, TTL ngắn phù hợp, giới hạn truy cập và cơ chế vô hiệu hóa khi dữ liệu nguồn thay đổi.
- **Message queue:** payload chỉ chứa thông tin người tiêu thụ cần, có thể dùng mã tham chiếu thay vì sao chép toàn bộ dữ liệu, có giới hạn retention và xử lý dead-letter queue.
- **File export/tạm:** nơi lưu rõ ràng, quyền hạn chế, thời hạn tồn tại, liên kết tải hết hạn và dọn dẹp cả trường hợp xử lý lỗi.

### 7.7. Khi lưu giữ và xóa

Thiết lập retention theo **mục đích cụ thể** và **nghĩa vụ lưu giữ áp dụng**, phân biệt dữ liệu giao dịch, bản ghi phục vụ đối soát, log an toàn, dữ liệu tạm và dữ liệu phân tích. Thời hạn ngắn hơn có thể giảm thời gian phơi lộ nhưng không được vi phạm yêu cầu giữ hồ sơ bắt buộc.

Khi dữ liệu hết mục đích và nghĩa vụ giữ, cần có hành động xóa, khử nhận dạng hoặc dừng xử lý phù hợp; theo dõi cả bản sao và hệ thống downstream. Với backup bất biến, áp dụng vòng đời hết hạn có thời gian rõ ràng và biện pháp ngăn dữ liệu đã xóa “sống lại” sau khôi phục.

## 8. Một mô hình đánh giá tác động trước và sau

Không có phép tính đơn giản nào cho biết số lỗ hổng bị loại bỏ chỉ từ số byte dữ liệu đã xóa. Có thể dùng **ma trận kịch bản** và một bộ chỉ số kiểm chứng để thể hiện thay đổi:

| Chỉ số theo tài sản/kịch bản | Trước | Sau | Ý nghĩa quan sát |
| --- | --- | --- | --- |
| Số hệ thống giữ dữ liệu liên hệ thật | 6 | 2 | Giảm điểm lưu dữ liệu nhạy cảm |
| Số nhóm vai trò có quyền export dữ liệu liên hệ | 5 | 1 | Thu hẹp đặc quyền dẫn tới rò rỉ hàng loạt |
| Số điểm tích hợp nhận toàn bộ đơn hàng | 4 | 1 | Giảm đường truyền payload nhạy cảm |
| Số dòng dữ liệu thật trong staging | 100.000 | 0 | Loại dữ liệu cá nhân khỏi môi trường ít tin cậy hơn |
| Thời gian giữ file tạm | Không xác định | TTL 24 giờ theo nhu cầu ví dụ | Giảm cửa sổ phơi lộ của file tạm |

**Tất cả số liệu là giả định phục vụ bài học**, không phải benchmark hay chỉ tiêu phổ quát. Trên hệ thống thực, phải lấy số liệu từ kiểm kê, cấu hình, log tạo/xóa và bằng chứng kiểm soát.

### 8.1. Chấm rủi ro theo tình huống

Giả sử kịch bản: một tài khoản BI bị chiếm quyền và tải dữ liệu qua chức năng export. Với thang **khả năng xảy ra** và **tác động** từ 1 đến 5:

| Trạng thái | Khả năng (L) | Tác động (I) | Điểm L × I |
| --- | --- | --- | --- |
| BI có dữ liệu cá nhân đầy đủ và quyền export rộng | 4 | 4 | 16 |
| BI chỉ giữ tổng hợp theo vùng; quyền export bị giới hạn | 2 | 2 | 4 |

Điểm số này **chỉ là ví dụ giải thích**, cần hiệu chỉnh theo đe dọa, môi trường, khả năng suy luận từ số liệu tổng hợp và hiệu quả kiểm soát thật. Nếu cùng một API nhạy cảm vẫn tồn tại, giảm trường ở BI không xóa được nguy cơ tại API đó. Ngược lại, đôi khi chỉ cần giảm số trường mà tác động đã giảm đáng kể dù khả năng tài khoản bị chiếm không đổi.

Phân loại nhãn của **dữ liệu gốc** tiếp tục dựa trên tác động vốn có. Một bản tổng hợp có thể được đánh giá và gắn nhãn riêng sau khi chứng minh nó không tiết lộ dữ liệu nhạy cảm ở mức cũ.

### 8.2. Bằng chứng cần thu thập

- **Kiểm kê:** số nguồn và bản sao chứa từng loại dữ liệu có phân loại.
- **Data lineage:** hệ thống nào nhận dữ liệu, qua API hoặc pipeline nào, dưới mục đích nào.
- **Quyền thực tế:** ai có quyền đọc, tìm kiếm, xuất, khôi phục hoặc chia sẻ.
- **Chính sách có thực thi:** response DTO, DLP, lọc log, TTL, lịch xóa, yêu cầu phê duyệt và xác minh ở điểm đích.
- **Kiểm thử:** kiểm tra payload không trả trường thừa, dữ liệu giả trong staging, quyền truy cập bị từ chối, lịch dọn dẹp hoạt động.
- **Theo dõi thay đổi:** khi thêm trường, đối tác, môi trường, báo cáo hoặc luồng xử lý, có đánh giá lại hay không.

Một chỉ số tốt cho biết **điều gì đã được loại bỏ hoặc giới hạn và chứng cứ ở đâu**. Chỉ báo “100% dữ liệu đã mã hóa” không chứng minh 100% dữ liệu đã được tối thiểu hóa.

## 9. Các trade-off cần xử lý đúng

### 9.1. Tối thiểu hóa không có nghĩa giữ ít bằng mọi giá

Quy trình cần đủ dữ liệu để hoàn thành nhiệm vụ, phát hiện gian lận, bảo đảm an toàn, thực hiện yêu cầu pháp lý hoặc xử lý khiếu nại hợp lệ. Cách làm phù hợp là ghi lại **mục đích, căn cứ, thời hạn và chủ thể truy cập** của từng trường. Nếu yêu cầu thay đổi, cập nhật chính sách và đánh giá lại tác động thay vì âm thầm tích lũy thêm dữ liệu.

### 9.2. Masking không đồng nghĩa dữ liệu biến mất

Che một phần số điện thoại trên màn hình giúp giảm lượng thông tin lộ cho người xem, nhưng database, API hoặc log có thể vẫn giữ giá trị gốc. Muốn giảm bề mặt phơi lộ, cần thiết kế **nơi nào thực sự cần bản gốc**, loại khỏi những nơi không cần, và bảo vệ nơi còn phải giữ.

### 9.3. Pseudonymization không tự động thành anonymization

Thay ID khách bằng mã khác chỉ có tác dụng nhất định nếu vẫn tồn tại bảng ánh xạ hoặc có thể liên kết với dữ liệu ngoài. Băm email, xóa tên hoặc cắt bớt số điện thoại có thể vẫn cho phép đoán và tái nhận dạng. Đánh giá kết quả cần căn cứ bối cảnh, dữ liệu kết hợp, mục tiêu sử dụng và kỹ thuật tấn công thực tế.

### 9.4. Sao chép ít hơn đôi khi đổi lấy phụ thuộc vận hành

Loại bản sao khỏi nhiều hệ thống có thể tăng số truy vấn đến nguồn chính hoặc ảnh hưởng tính sẵn sàng. Có thể giải quyết bằng cache ngắn hạn với payload tối thiểu, bộ dữ liệu tổng hợp định kỳ, phân quyền chặt hoặc thiết kế khả năng chịu lỗi thích hợp. Quyết định cuối cùng cần cân bằng **bí mật, toàn vẹn, sẵn sàng, chi phí và thời gian đáp ứng**.

### 9.5. Xóa sớm cần phối hợp với khả năng điều tra

Log điều tra sự cố cần có giá trị vận hành nhưng không nên chứa secret hoặc dữ liệu cá nhân đầy đủ chỉ để “phòng khi cần”. Giữ những sự kiện, thuộc tính và thời hạn thực sự hỗ trợ phát hiện/điều tra; quyền truy cập log phải phù hợp với mức nhạy cảm còn lại.

## 10. Quy trình triển khai trong một nhóm sản phẩm

Đề xuất một vòng thực hiện theo thứ tự:

1. **Chọn luồng có rủi ro cao:** ví dụ xuất danh sách khách hàng hoặc đồng bộ đơn hàng với BI.
2. **Vẽ luồng dữ liệu hiện tại:** nguồn, API, database, log, cache, batch, báo cáo, test, backup và bên thứ ba.
3. **Gắn nhãn từng tài sản:** xác định dữ liệu nhạy cảm, dữ liệu dẫn xuất, khả năng ghép nối và chủ sở hữu.
4. **Đối chiếu từng trường với mục đích:** có thể bỏ trường, giảm độ chính xác, tính toán tại nguồn hoặc dùng dạng tổng hợp không?
5. **Giảm phạm vi quyền và bản sao:** phân tách DTO, hạn chế export, giảm bên nhận, ưu tiên dữ liệu giả cho test.
6. **Thiết lập thời gian tồn tại:** retention cho dữ liệu gốc và từng bản sao; xử lý xóa, backup và tình huống khôi phục.
7. **Kiểm thử và đo lường:** kiểm tra trường không cần thiết không đi qua các điểm đích; đo lại quyền, luồng, bản sao và các kịch bản rủi ro.
8. **Đưa vào quy trình thay đổi:** khi thêm trường, mở API, kết nối đối tác hoặc tăng thời gian giữ, phải xét lại mục đích và phê duyệt.

Một **hồ sơ quyết định tối thiểu hóa** có thể dùng bảng sau:

| Tài sản/trường | Mục đích | Nhãn | Điểm nhận | Quyết định | Chủ sở hữu và bằng chứng |
| --- | --- | --- | --- | --- | --- |
| recipient_phone | Giao hàng | Mật | Đối tác giao nhận | Giữ trong phạm vi đơn được giao | Chủ dữ liệu duyệt, thử nghiệm payload |
| recipient_phone | Thống kê tháng | Mật | BI | Không chuyển | Kiểm tra schema dashboard |
| request_body | Chẩn đoán lỗi | Có thể chứa Mật | Log | Loại payload, giữ mã lỗi | Kiểm thử redaction |
| production_orders | Kiểm thử | Mật | Staging | Thay bằng synthetic dataset | Kiểm tra nguồn dữ liệu test |
| temp_report_csv | Tải báo cáo | Theo nội dung file | Object storage | TTL theo nghiệp vụ, hạn chế quyền | Cấu hình lifecycle và log xóa |

## 11. Bài tập tình huống: một hệ thống đã mã hóa nhưng vẫn phơi lộ nhiều

**Bối cảnh.** Ứng dụng quản lý khách hàng đã mã hóa database. Để tiện tra cứu, hệ thống sao chép toàn bộ hồ sơ sang công cụ hỗ trợ, kho BI, máy chủ staging và các file CSV chia sẻ nội bộ. API xuất danh sách trả tất cả trường; log lưu cả payload mỗi khi lỗi. Các file tạm và dữ liệu staging không có ngày hết hạn. Nhóm cho rằng hệ thống “an toàn vì toàn bộ đường truyền đều dùng HTTPS”.

**Yêu cầu:**

1. Xác định nơi tăng bề mặt tấn công và nơi tăng blast radius.
2. Đề xuất ít nhất năm biện pháp tối thiểu hóa có thể kiểm chứng.
3. Chỉ ra những dữ liệu nào có thể cần tiếp tục tồn tại và vì sao.
4. Nêu cách đánh giá kết quả sau triển khai mà không chỉ dựa vào dung lượng storage.

**Đáp án tham khảo:**

- API xuất toàn bộ, quyền tải CSV, nhiều nơi nhận hồ sơ đầy đủ và staging là những đường truy cập/bản sao có thể tăng phơi lộ; log chứa payload và dữ liệu để vô thời hạn làm tăng hậu quả khi sự cố xảy ra.
- Tách API theo vai trò và mục đích, loại trường thừa khỏi công cụ hỗ trợ; chuyển BI sang dữ liệu tổng hợp phù hợp; dừng log payload, không log secret; thay dữ liệu staging bằng dữ liệu giả; vô hiệu hóa/export có kiểm soát; đặt lifecycle cho CSV, cache, backup và dữ liệu tạm.
- Hồ sơ giao dịch, thông tin cần đối soát, yêu cầu hỗ trợ và log an toàn vẫn có thể cần được giữ theo căn cứ, mục đích và thời hạn xác định. Mã hóa và HTTPS tiếp tục là kiểm soát cần thiết, nhưng **không thay thế** tối thiểu hóa.
- Đo số hệ thống chứa dữ liệu gốc, số người/role có quyền export, số endpoint trả dữ liệu cá nhân, số bản sao không có owner/retention, số trường nhạy cảm xuất hiện trong log; chạy kiểm thử payload, quyền truy cập và xóa.

## 12. Checklist đánh giá minimization có thực sự giảm rủi ro

- [ ] Mọi tập dữ liệu có **mục đích cụ thể**, người chịu trách nhiệm và nhãn phân loại.
- [ ] Mỗi trường thu thập có lý do nghiệp vụ; đã xem xét phương án chỉ lưu kết quả dẫn xuất hoặc độ chi tiết thấp hơn.
- [ ] API chỉ trả các trường và bản ghi được phép; quyền được kiểm tra tại server.
- [ ] Các bản sao, export, tích hợp và bên nhận được kiểm kê và giới hạn phạm vi.
- [ ] Log và tracing không chứa payload hoặc secret không cần thiết.
- [ ] Môi trường test mặc định dùng dữ liệu giả và secret thử nghiệm.
- [ ] BI/analytics nhận dữ liệu tổng hợp hoặc đã đánh giá lại khả năng tái nhận dạng.
- [ ] Retention và quy trình xóa bao phủ database, cache, file, queue, đối tác và backup theo chính sách.
- [ ] Đã kiểm thử chứng minh biện pháp hoạt động và đo các thay đổi về phơi lộ.
- [ ] Có sự kiện buộc đánh giá lại khi thêm trường, thay mục đích, đối tác, luồng hoặc nơi lưu.

**Ghi nhớ:** tối thiểu hóa dữ liệu là biện pháp giảm rủi ro ngay từ thiết kế: **dữ liệu không thu sẽ không cần bảo vệ trong hệ thống đó; dữ liệu không sao chép sẽ không bị lộ từ bản sao ấy; dữ liệu đã xóa đúng cách sẽ không tiếp tục tạo phơi lộ tại nơi lưu cũ**. Tuy nhiên, dữ liệu còn cần thiết vẫn phải được phân loại, cấp quyền, bảo vệ khi lưu/truyền, giám sát và quản lý sự cố. Hiệu quả đến từ việc kết hợp **classification, minimization và kiểm soát kỹ thuật** trên toàn bộ vòng đời.
