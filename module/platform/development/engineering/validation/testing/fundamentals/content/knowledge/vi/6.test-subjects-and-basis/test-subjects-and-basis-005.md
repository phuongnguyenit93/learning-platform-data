# Đầu vào, đầu ra, trạng thái và các tác dụng phụ cần quan sát

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) xác định ranh giới của đối tượng kiểm thử (system under test – SUT) và căn cứ kiểm thử; (2) nhận diện đầu vào tường minh, ngữ cảnh và trạng thái có ảnh hưởng đến hành vi; (3) mô tả đầu ra trực tiếp và đầu ra bất đồng bộ; (4) kiểm tra trạng thái trước/sau và các bất biến nghiệp vụ; (5) xác định tác dụng phụ cần xảy ra hoặc tuyệt đối không được xảy ra; (6) thiết kế test case có expected rõ ràng cho cả bốn chiều; và (7) thu thập bằng chứng đủ để kết luận một hành vi đúng hay sai.

Trong mô-đun **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ phân biệt *error – defect – failure*, *verification – validation*, các cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá độ bao phủ theo rủi ro. Bài học này tập trung vào một câu hỏi thiết thực: **Khi kiểm thử một thao tác, cần đưa những gì vào, quan sát những gì trả ra, kiểm tra trạng thái nào đã thay đổi và xác minh những tác dụng phụ nào đã xảy ra?**

## 1. Vì sao chỉ kiểm tra thông báo thành công là chưa đủ?

Hãy xét thao tác **đặt một đơn hàng** trên cửa hàng trực tuyến. Người dùng chọn sản phẩm, nhập địa chỉ, bấm “Đặt hàng” và nhìn thấy thông báo “Đặt hàng thành công”.

Nếu chỉ kiểm tra thông báo, ta chưa biết:

- Đầu vào có đúng sản phẩm, số lượng, giá và địa chỉ mà người dùng đã chọn không?
- Đầu ra có mã đơn hàng, tổng tiền và trạng thái phù hợp không?
- Đơn hàng có thực sự được lưu với trạng thái đúng không?
- Tồn kho có được giữ hoặc trừ theo quy tắc đã thống nhất không?
- Có phát sinh khoản thu, email hay thông báo trùng không?
- Nếu dịch vụ thanh toán bị timeout, đơn có bị đánh dấu đã thanh toán khi chưa có xác nhận không?
- Nếu thao tác thất bại, hệ thống có để lại dữ liệu dở dang hoặc làm mất hàng trong giỏ không?

Một giao diện có thể hiển thị thành công trong khi bản ghi đơn chưa được lưu; API có thể trả HTTP 200 nhưng số tiền sai; hệ thống có thể lưu đúng đơn nhưng gửi email hai lần. Mỗi tình huống là một dạng failure khác nhau và đòi hỏi bằng chứng khác nhau.

**Một test case có giá trị phải kiểm tra hành vi theo hợp đồng**, không chỉ xác nhận một dòng chữ xuất hiện. Hợp đồng đó thường bao gồm bốn nhóm:

1. **Đầu vào (input):** những dữ liệu và điều kiện nào làm hệ thống thực hiện hành vi?
2. **Đầu ra (output):** hệ thống phản hồi hoặc công bố kết quả gì?
3. **Trạng thái (state):** dữ liệu và trạng thái nghiệp vụ thay đổi ra sao trước và sau thao tác?
4. **Tác dụng phụ (side effect):** những hành động bên ngoài hoặc hiệu ứng bổ sung nào được tạo ra, và những hiệu ứng nào không được phép xảy ra?

Bốn nhóm có liên hệ chặt chẽ. Kiểm tra đầu vào không đúng có thể khiến expected vô nghĩa; kiểm tra output mà bỏ state có thể chấp nhận một giao dịch chưa lưu; kiểm tra state mà bỏ side effect có thể bỏ sót việc thu tiền hoặc gửi thông báo trùng.

## 2. Xác định đối tượng kiểm thử và ranh giới quan sát

### 2.1. SUT là gì?

**System under test (SUT)** là hệ thống, thành phần, API, chức năng hoặc quy trình đang được kiểm thử. Trước khi viết test, cần nói rõ ta đang kiểm tra cái gì và đâu là ranh giới của nó.

Ví dụ với thao tác đặt hàng, SUT có thể là:

- Hàm tính tổng tiền của một đơn.
- API tạo đơn hàng.
- Dịch vụ điều phối đặt hàng và tồn kho.
- Toàn bộ hành trình từ giỏ hàng đến xác nhận đơn.
- Quy trình gồm ứng dụng, cổng thanh toán, kho và hệ thống thông báo.

Cùng một thao tác nhưng ranh giới SUT khác nhau sẽ dẫn đến loại bằng chứng khác nhau. Unit test có thể kiểm tra giá trị hàm trả về; integration test có thể kiểm tra bản ghi và sự kiện được ghi; end-to-end test có thể kiểm tra hành trình người dùng và kết quả liên hệ thống.

### 2.2. Phân biệt test basis, test condition và test case

| Khái niệm | Ý nghĩa | Ví dụ đặt hàng |
|---|---|---|
| **Test basis – căn cứ kiểm thử** | Nguồn thông tin dùng để xác định điều gì cần kiểm tra và kết quả nào đúng. | Yêu cầu tạo đơn, quy tắc tính tiền, contract API, sơ đồ trạng thái đơn. |
| **Test condition – điều kiện kiểm thử** | Một khía cạnh hoặc tình huống cần được kiểm chứng. | Đơn hợp lệ được tạo; thiếu địa chỉ thì bị từ chối; retry không tạo đơn trùng. |
| **Test case – trường hợp kiểm thử** | Tập tiền điều kiện, dữ liệu, bước thực hiện và expected cụ thể để kiểm một điều kiện. | Tạo đơn có một sản phẩm còn hàng, số lượng 2, địa chỉ hợp lệ; xác minh mã đơn và trạng thái. |
| **Test data – dữ liệu kiểm thử** | Dữ liệu dùng để thực hiện test, bao gồm input và dữ liệu trạng thái được chuẩn bị. | Mã sản phẩm, số lượng, giá, tồn kho, khách hàng và địa chỉ thử. |
| **Test oracle – cơ sở xác định đúng/sai** | Cơ chế hoặc nguồn độc lập để đánh giá actual so với expected. | Bảng quyết định nghiệp vụ, contract API đã duyệt, invariant về tổng tiền và số lượng. |

Không nên lấy chính kết quả của hàm đang kiểm thử làm expected của hàm đó. Expected phải có căn cứ độc lập, chẳng hạn ví dụ nghiệp vụ được xác nhận hoặc phép tính tham chiếu đã được review.

### 2.3. Ranh giới bên trong và bên ngoài

~~~mermaid
flowchart LR
  U["Người dùng / Client"] --> A["API / SUT"]
  A --> D["Cơ sở dữ liệu"]
  A --> P["Dịch vụ thanh toán"]
  A --> Q["Hàng đợi sự kiện"]
  Q --> N["Dịch vụ thông báo"]
  P --> A
  D --> O["Trạng thái đơn và tồn kho"]
  N --> E["Email / SMS / Push"]
~~~

Nếu SUT là **API tạo đơn**, database, thanh toán và notification có thể là các phụ thuộc hoặc hệ thống bên ngoài. Nếu SUT là **toàn bộ hành trình đặt hàng**, những thành phần đó có thể nằm trong phạm vi cần xác minh tích hợp. Hãy ghi rõ:

- Thành phần nào thuộc phạm vi kiểm thử?
- Thành phần nào được mock/stub?
- Thành phần nào chạy thật trong môi trường sandbox?
- Có thể quan sát trạng thái của thành phần ngoài bằng API, log hoặc báo cáo nào?
- Tác dụng phụ nào có thể được kiểm chứng mà không gây ảnh hưởng thật?

Ranh giới rõ giúp tránh hai cực đoan: kiểm thử quá hẹp nên bỏ sót tác dụng phụ quan trọng, hoặc cố kiểm tra mọi hệ thống ngoài khiến test chậm, khó ổn định và khó xác định nguyên nhân.

## 3. Đầu vào: không chỉ là các trường trong request

**Input** là toàn bộ dữ liệu, sự kiện và ngữ cảnh có thể ảnh hưởng đến hành vi của SUT. Một test chỉ ghi JSON request mà không mô tả trạng thái trước, quyền người dùng hoặc thời gian có thể chưa đủ để tái hiện.

### 3.1. Các loại đầu vào cần nhận diện

| Loại đầu vào | Ví dụ | Câu hỏi kiểm thử |
|---|---|---|
| **Payload/body** | productId, quantity, couponCode, addressId | Trường bắt buộc, kiểu dữ liệu, miền giá trị và quan hệ giữa các trường có hợp lệ? |
| **Path/query parameter** | orderId, page, sort, filter | ID có tồn tại? Trang và bộ lọc có biên hợp lý? |
| **Header/protocol** | Authorization, Content-Type, Idempotency-Key, locale | Quyền và hợp đồng giao tiếp có đúng? Header lặp hoặc thiếu xử lý thế nào? |
| **Danh tính và quyền** | khách hàng, nhân viên, admin, tenant | Người gọi có quyền trên đúng tài nguyên không? |
| **Trạng thái trước thao tác** | giỏ có sản phẩm, đơn còn draft, kho còn hàng | Tiền điều kiện có thật sự được đáp ứng? |
| **Thời gian/ngữ cảnh** | thời điểm hiện tại, timezone, ngày hết hạn | Điều kiện thời gian được đánh giá theo clock/múi giờ nào? |
| **Phản hồi phụ thuộc** | thanh toán thành công, timeout, dịch vụ trả 503 | SUT xử lý các kết quả từ hệ thống ngoài thế nào? |
| **Thứ tự và tính đồng thời** | hai request gần như cùng lúc, callback đến trễ | Hành vi có phụ thuộc thứ tự hoặc cạnh tranh tài nguyên không? |
| **Cấu hình/môi trường** | feature flag, currency, region, phiên bản schema | Kết quả có thay đổi theo cấu hình? Môi trường test có đúng phiên bản? |

### 3.2. Đầu vào tường minh và đầu vào ngầm định

Đầu vào **tường minh** xuất hiện trong request hoặc thao tác người dùng: số lượng, mã giảm giá, ID đơn hàng. Đầu vào **ngầm định** đến từ bối cảnh: người dùng đăng nhập với vai trò nào, thời gian hiện tại, cấu hình vùng, dữ liệu trong database, trạng thái của dịch vụ thanh toán hoặc thứ tự event.

Ví dụ hai request giống hệt nhau:

~~~json
{
  "productId": "SKU-101",
  "quantity": 2
}
~~~

có thể cho kết quả khác nhau nếu:

- Khách A còn quyền mua và khách B bị khóa.
- Kho đang có 3 sản phẩm so với chỉ còn 1.
- Một đơn đã giữ chỗ hàng trước đó.
- Feature flag bật ở môi trường A nhưng tắt ở môi trường B.

Do đó, test case cần ghi **các điều kiện ngầm định có ảnh hưởng**, không chỉ copy request body.

### 3.3. Phân vùng tương đương và giá trị biên

Đầu vào thường có miền hợp lệ và không hợp lệ. Thay vì thử mọi giá trị, có thể chia thành các **phân vùng tương đương** rồi chọn đại diện, đồng thời kiểm tra **giá trị biên** nơi hành vi thường đổi.

Ví dụ số lượng sản phẩm phải là số nguyên từ 1 đến 10:

| Phân vùng | Giá trị đại diện | Expected |
|---|---:|---|
| Nhỏ hơn tối thiểu | 0 | Từ chối theo validation rule. |
| Biên dưới | 1 | Chấp nhận nếu sản phẩm còn hàng. |
| Bên trong miền | 5 | Chấp nhận nếu các điều kiện khác đúng. |
| Biên trên | 10 | Chấp nhận nếu chính sách cho phép. |
| Vượt tối đa | 11 | Từ chối; không tạo đơn hoặc trừ tồn kho. |
| Không phải số nguyên | 1,5 | Từ chối hoặc xử lý theo contract đã xác định. |
| Sai kiểu/không có | "two", null, thiếu trường | Phản hồi lỗi có cấu trúc; không tạo trạng thái dở dang. |

Không được tự suy ra rằng mọi API phải trả 400 cho mọi input sai. Expected cụ thể phụ thuộc contract: có thể là 400, 422 hoặc phản hồi domain error. Điều quan trọng là quy tắc được xác nhận và trạng thái không bị thay đổi trái ý.

### 3.4. Kiểm tra tính hợp lệ của tổ hợp đầu vào

Từng trường riêng lẻ hợp lệ chưa chắc tổ hợp hợp lệ:

- quantity = 5 nhưng tồn kho chỉ còn 2.
- coupon còn hạn nhưng không áp dụng cho nhóm sản phẩm trong giỏ.
- địa chỉ tồn tại nhưng thuộc khách hàng khác.
- token hợp lệ nhưng không có quyền hủy đơn.
- orderId tồn tại nhưng đơn đã được giao, không còn được sửa.
- thời gian đặt nằm ngoài giờ hoạt động của dịch vụ.

Nên viết điều kiện nghiệp vụ dưới dạng bảng quyết định hoặc ví dụ Given–When–Then để mọi bên hiểu cùng một cách.

### 3.5. Đầu vào không hợp lệ vẫn cần expected rõ ràng

Negative testing không chỉ gửi dữ liệu rác. Mỗi trường hợp phải nói rõ:

1. Vì sao input bị coi là không hợp lệ?
2. SUT cần từ chối ở lớp nào?
3. Output nào giúp người gọi hiểu nguyên nhân?
4. State có được giữ nguyên không?
5. Có side effect nào tuyệt đối không được phát sinh?

Ví dụ số lượng 11 vượt giới hạn 10: hệ thống trả lỗi validation theo contract; đơn không được tạo; tồn kho không bị trừ; không phát sự kiện OrderCreated; không gọi thanh toán.

Đây là cách kiểm tra **cả kết quả từ chối lẫn việc không làm những điều sai**.

## 4. Đầu ra: quan sát đúng hợp đồng thay vì chỉ xem HTTP status

**Output** là những kết quả SUT cung cấp sau một thao tác. Có đầu ra trực tiếp và đầu ra bất đồng bộ; có đầu ra dành cho người dùng và đầu ra dành cho hệ thống khác.

### 4.1. Các dạng đầu ra

| Dạng output | Ví dụ | Cách quan sát |
|---|---|---|
| **Response đồng bộ** | HTTP status, JSON, error code, response headers | API test, contract assertion. |
| **UI/UX** | thông báo, trang kết quả, trạng thái nút | Browser test, quan sát người dùng, accessibility check. |
| **File/document** | hóa đơn PDF, CSV export, báo cáo | Kiểm tên, định dạng, nội dung, checksum hoặc schema. |
| **Sự kiện/message** | OrderCreated, PaymentRequested | Test queue/event, consumer, schema và correlation ID. |
| **Thông báo ngoài** | email, SMS, push notification | Sandbox, inbox thử, notification provider mock hoặc log giao nhận. |
| **Kết quả theo thời gian** | job status, polling response, callback | Theo dõi trạng thái đến terminal state trong timeout hợp lý. |
| **Metric/log/trace** | số lượng giao dịch, lỗi, thời gian xử lý | Telemetry test, log assertion có cấu trúc. |

Một API trả HTTP 200 không đủ chứng minh thành công. Body có thể chứa domain error, đơn có thể chưa được lưu, hoặc sự kiện bất đồng bộ có thể không được phát. Ngược lại, HTTP 202 thường chỉ xác nhận đã tiếp nhận xử lý, không đồng nghĩa công việc đã hoàn tất.

### 4.2. Kiểm tra cấu trúc và ý nghĩa

Với JSON response, có thể kiểm:

- Các trường bắt buộc, kiểu dữ liệu, định dạng và giá trị.
- Mã định danh và liên kết với request.
- Domain status và error code.
- Các trường nhạy cảm có bị trả thừa không.
- Giá trị tiền, đơn vị, precision và quy tắc làm tròn.
- Không trả dữ liệu thuộc người dùng/tenant khác.

Ví dụ:

~~~json
{
  "orderId": "ORD-T-1001",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 450000,
  "createdAt": "2026-12-14T10:15:00Z"
}
~~~

Expected không chỉ là “body có trường orderId”. Cần xác minh orderId là đơn vừa tạo, status đúng với bước quy trình, currency đúng, totalAmount tính từ dữ liệu đã gửi và createdAt hợp lệ theo clock/định dạng đã quy định.

### 4.3. Output đồng bộ và bất đồng bộ

Trong hệ thống event-driven:

1. Client gửi request tạo đơn.
2. API trả 202 Accepted kèm operationId.
3. Worker xử lý thanh toán và cập nhật trạng thái.
4. Client polling hoặc nhận callback/event để biết kết quả cuối.

Test phải tách hai kỳ vọng:

- **Ngay sau request:** hệ thống đã tiếp nhận đúng, trả operation ID và không hứa rằng đơn đã hoàn tất nếu chưa có bằng chứng.
- **Sau xử lý:** trạng thái cuối cùng, output, event và side effect phù hợp.

Không nên dùng sleep cố định rồi hy vọng job đã xong. Nên chờ điều kiện quan sát được với timeout hợp lý, polling có giới hạn hoặc event listener đồng bộ theo test. Nếu hết timeout, ghi trạng thái **chưa hoàn tất/blocked/inconclusive** tùy hợp đồng, không tự coi là thành công.

## 5. Trạng thái: điều gì phải đúng trước và sau thao tác?

**State – trạng thái** là dữ liệu hoặc điều kiện của hệ thống tại một thời điểm, có thể ảnh hưởng đến hành vi. Nó có thể nằm trong database, cache, session, bộ nhớ tiến trình, hàng đợi hoặc dịch vụ ngoài.

### 5.1. Những lớp trạng thái thường gặp

| Loại state | Ví dụ | Điều cần quan sát |
|---|---|---|
| **Trạng thái miền nghiệp vụ** | Draft, PendingPayment, Paid, Shipped, Cancelled | Chuyển trạng thái có hợp lệ và đúng quy tắc? |
| **Trạng thái dữ liệu bền vững** | Order row, order items, inventory quantity | Được lưu đúng, không mất hoặc nhân đôi? |
| **Trạng thái người dùng/session** | đăng nhập, giỏ hàng, quyền, giỏ tạm | Có bị thay đổi ngoài ý muốn hoặc lộ chéo tài khoản? |
| **Trạng thái phụ thuộc** | payment transaction, reservation, job status | Có nhất quán giữa các hệ thống? |
| **Trạng thái xử lý bất đồng bộ** | queued, processing, completed, failed | Có tiến triển hoặc kết thúc theo hợp đồng? |
| **Trạng thái cấu hình** | feature flag, locale, schema version | Điều kiện chạy có đúng với kỳ vọng? |

### 5.2. So sánh state trước và sau

Một test nên ghi rõ:

- **Pre-state:** dữ liệu và trạng thái trước thao tác.
- **Action:** thao tác hoặc request được thực hiện.
- **Post-state:** dữ liệu/trạng thái cần đạt sau thao tác.
- **Invariant:** điều kiện luôn phải đúng trước, trong hoặc sau thao tác.

Ví dụ với đơn hàng:

| Quan sát | Trước thao tác | Sau thao tác thành công |
|---|---|---|
| Đơn hàng | Chưa tồn tại | Có đúng một đơn mới, mã định danh duy nhất. |
| Trạng thái | Không có | PENDING_PAYMENT theo quy trình minh họa. |
| Số lượng tồn | 5 | 3 nếu quy tắc là giữ/trừ ngay 2 sản phẩm tại bước này; nếu chỉ giữ chỗ thì cần quan sát reserved quantity riêng. |
| Tổng tiền | Chưa có | Đúng theo bảng giá và quy tắc phí/khuyến mãi. |
| Giỏ hàng | Chứa 2 sản phẩm | Được giữ hoặc làm rỗng theo hành vi đã thống nhất. |
| Giao dịch thanh toán | Chưa có | Chưa có khoản thu nếu đơn mới chỉ ở trạng thái chờ thanh toán. |

Bảng cho thấy cùng một thao tác có thể thay đổi nhiều state. **Đừng tự chọn quy tắc tồn kho hoặc giỏ hàng theo suy đoán**; phải lấy từ test basis và ghi rõ khi nào việc giữ chỗ được xem là thành công.

### 5.3. State transition và mô hình trạng thái

~~~mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> PendingPayment: Xac nhan dat hang
  PendingPayment --> Paid: Thanh toan thanh cong
  PendingPayment --> PaymentReview: Timeout / ket qua chua ro
  PaymentReview --> Paid: Doi soat thanh cong
  PaymentReview --> Cancelled: Xac nhan that bai va het han
  Paid --> Fulfillment: Bat dau xu ly giao hang
  Fulfillment --> Shipped: Ban giao van chuyen
  Shipped --> Delivered: Giao thanh cong
  Draft --> Cancelled: Huy truoc khi xac nhan
~~~

Các câu hỏi kiểm thử:

- Có cho chuyển từ Draft thẳng sang Shipped không?
- Đơn đã Paid có bị callback cũ chuyển ngược về PendingPayment không?
- Hai request hủy đơn cùng lúc có tạo hai lần hoàn tiền không?
- Đơn PaymentReview có được hiển thị là đã thanh toán cho khách không?
- Trạng thái terminal như Cancelled có thể bị sửa lại không, và trong điều kiện nào?

Mỗi transition cần có **trigger**, **guard condition**, **expected state**, **output** và **side effect**. Test các chuyển đổi hợp lệ và không hợp lệ; không chỉ kiểm từng trạng thái riêng lẻ.

### 5.4. Invariant – bất biến cần giữ

Một bất biến là điều kiện phải luôn đúng trong phạm vi và thời điểm được xác định. Ví dụ:

- Một order ID chỉ đại diện cho một đơn.
- Tổng tiền đơn bằng tổng các thành phần theo quy tắc tính đã duyệt.
- Không thể xác nhận giao hàng cho đơn chưa đủ điều kiện.
- Một ý định thanh toán không tạo hai khoản thu thành công.
- Người dùng chỉ đọc/sửa dữ liệu trong phạm vi quyền.
- Tổng số lượng đã bán và đã giữ không vượt lượng có thể phân phối theo mô hình tồn kho.

Bất biến rất hữu ích khi expected của một test case đơn lẻ khó liệt kê hết. Có thể kiểm bất biến sau nhiều thao tác, trong test property-based hoặc integration test.

### 5.5. Eventual consistency – nhất quán cuối cùng

Hệ thống phân tán có thể không cập nhật mọi thành phần cùng một thời điểm. Ví dụ API tạo đơn đã trả thành công nhưng dashboard báo cáo chỉ cập nhật sau vài giây.

Cần phân biệt:

- **Ngay lập tức:** kết quả phải có ngay trong response hoặc state đồng bộ.
- **Sau một khoảng cho phép:** sự kiện được xử lý và state hội tụ.
- **Không bao giờ được phép:** ví dụ tạo hai khoản thu thành công cho cùng một ý định, dù trạng thái cuối có hội tụ.

Test eventual consistency cần nêu **điều kiện chờ**, **timeout**, **trạng thái trung gian hợp lệ** và **điều kiện terminal**. Không kiểm bằng một sleep cố định rồi khẳng định hệ thống lỗi khi worker chỉ chậm hơn một chút; cũng không chờ vô hạn khiến test treo.

## 6. Tác dụng phụ: những gì xảy ra ngoài output trực tiếp?

**Side effect – tác dụng phụ** là hiệu ứng ngoài kết quả trả trực tiếp của lời gọi, thường thay đổi trạng thái hoặc kích hoạt hoạt động ở thành phần khác. Tác dụng phụ không mặc nhiên là xấu; nhiều tác dụng phụ là một phần yêu cầu. Vấn đề là chúng có **đúng, đủ, duy nhất và đúng thời điểm** hay không.

### 6.1. Các tác dụng phụ phổ biến

| Tác dụng phụ | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| **Ghi dữ liệu** | Tạo order, lưu lịch sử, audit record | Có ghi đúng số lượng, quan hệ và thời điểm? |
| **Thay đổi tài nguyên** | Giữ/trừ tồn kho, khóa ghế, giảm quota | Có vượt giới hạn hoặc trừ hai lần? |
| **Giao dịch tài chính** | Authorize, capture, refund | Có đúng số tiền, tiền tệ, trạng thái và số lần? |
| **Phát sự kiện** | OrderCreated, PaymentRequested | Event có đúng schema, ID và chỉ phát khi điều kiện đạt? |
| **Thông báo** | Email, SMS, push, webhook | Có đúng người nhận, nội dung, số lần và thời điểm? |
| **Tác vụ nền** | Sinh hóa đơn, tạo báo cáo, đồng bộ | Job có được tạo, xử lý và ghi kết quả? |
| **Ghi audit/telemetry** | Lịch sử thay đổi, log truy vết | Có đủ dấu vết mà không lộ dữ liệu nhạy cảm? |
| **Tác động tới hệ thống khác** | Gọi API kho, vận chuyển, CRM | Có gửi đúng request và xử lý kết quả/lỗi? |

### 6.2. Side effect mong đợi và side effect bị cấm

Với một đơn mới chờ thanh toán:

| Hiệu ứng | Mong đợi | Cần tránh |
|---|---|---|
| Lưu đơn | Tạo đúng một order ở trạng thái chờ thanh toán | Tạo hai đơn do client retry. |
| Tồn kho | Giữ chỗ hoặc cập nhật theo quy tắc đã duyệt | Trừ tồn kho hai lần hoặc để âm. |
| Thanh toán | Tạo yêu cầu thanh toán theo hợp đồng | Capture tiền khi chưa được xác nhận. |
| Thông báo | Có thể gửi email xác nhận **đã nhận đơn** nếu nghiệp vụ yêu cầu | Gửi email nói **đã thanh toán** khi trạng thái còn chờ. |
| Event | Phát sự kiện phù hợp như OrderCreated | Phát PaymentSucceeded giả hoặc phát lặp không được kiểm soát. |
| Audit | Ghi actor, action, thời gian, correlation | Ghi token/mật khẩu hoặc dữ liệu thẻ nhạy cảm. |

**Kiểm tra side effect âm tính** quan trọng ngang với side effect dương tính. Khi request bị từ chối do thiếu quyền, ta cần chứng minh không có bản ghi thay đổi, không phát event, không gửi email và không gọi thanh toán trái phép.

### 6.3. Idempotency – tránh tác dụng phụ lặp khi retry

Một request có thể được gửi lại vì client không nhận phản hồi. Nếu hệ thống xử lý mỗi lần như một ý định mới, có thể tạo đơn hoặc giao dịch trùng.

Một cơ chế idempotency phù hợp hợp đồng cho phép cùng một ý định được nhận diện nhất quán. Test nên kiểm:

- Cùng key và cùng payload: trả lại kết quả hoặc trạng thái phù hợp mà không tạo side effect trùng.
- Cùng key nhưng payload khác: xử lý theo contract, thường cần từ chối xung đột hoặc báo lỗi rõ.
- Key khác nhau: có thể là hai ý định khác nhau; không được tự gộp.
- Request lặp đồng thời: không tạo race condition dẫn đến side effect trùng.
- Retry sau timeout: phân biệt client mất phản hồi với server chưa thực hiện.

Không giả định mọi API đều dùng cùng tên header hoặc cùng quy tắc idempotency. Cần lấy từ hợp đồng thật.

### 6.4. Transaction và rollback không phải lúc nào cũng xóa được side effect

Database transaction có thể rollback các thay đổi trong cùng transaction, nhưng không thể tự thu hồi email đã gửi hoặc khoản thanh toán đã capture ở hệ thống ngoài. Trong hệ thống phân tán, cần cơ chế như **outbox**, **saga**, hành động bù (compensation) hoặc đối soát tùy thiết kế.

Khi test một thao tác thất bại giữa chừng, hãy hỏi:

- State nội bộ nào được rollback?
- Side effect nào đã xảy ra ở hệ thống ngoài?
- Có hành động bù hoặc quy trình khôi phục không?
- Trạng thái trung gian có thể quan sát và xử lý được không?
- Người dùng có nhận thông báo chính xác về kết quả chưa xác định không?

Ví dụ: đơn được lưu, thanh toán bị timeout, email “đã thanh toán” vẫn được gửi. Dù API trả lỗi, hệ thống vẫn có side effect sai cần điều tra.

## 7. Kết hợp bốn chiều trong một mô hình quan sát

Có thể dùng khuôn:

**Given (pre-state + context) – When (input/action) – Then (output + post-state + side effects).**

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Given** | Trước thao tác có dữ liệu, quyền, trạng thái, cấu hình gì? | Khách A đăng nhập; giỏ có 2 sản phẩm; tồn kho 5; coupon còn hạn. |
| **When** | Gửi input/thực hiện hành động gì? | POST tạo đơn với 2 sản phẩm và coupon. |
| **Then – Output** | Phản hồi trực tiếp và bất đồng bộ ra sao? | Trả orderId, status PENDING_PAYMENT, total đúng. |
| **Then – State** | Dữ liệu nào được lưu/thay đổi? | Một order mới; item đúng; inventory được giữ theo quy tắc. |
| **Then – Side effects** | Hệ thống khác nhận được gì? | Một PaymentRequested; email nhận đơn nếu được yêu cầu; không capture tiền. |

Một test case tốt nên tách assertion theo từng chiều để khi fail có thể biết **đầu ra sai, state sai hay side effect sai**.

### 7.1. Mẫu test case đầy đủ

~~~text
ID: ORDER-CREATE-VALID-01
Mục tiêu: Tạo đơn hợp lệ và quan sát toàn bộ kết quả
Test basis: Acceptance criteria ORD-AC-01; Order API contract v2

PRE-STATE / CONTEXT:
  Customer C-TEST-01 đang hoạt động và có quyền đặt hàng
  SKU-101 còn 5 đơn vị, giá đã được nghiệp vụ duyệt
  Giỏ thử chứa SKU-101, quantity = 2
  Coupon hợp lệ theo điều kiện test
  Payment provider ở sandbox; notification sink là hộp thư thử

INPUT / ACTION:
  POST /orders với dữ liệu giỏ và địa chỉ hợp lệ
  Gửi request ID riêng; không sử dụng giao dịch thật

EXPECTED OUTPUT:
  HTTP status và body theo API contract
  Có orderId duy nhất; status = PENDING_PAYMENT
  Tổng tiền và currency đúng; không lộ trường nhạy cảm

EXPECTED POST-STATE:
  Một order mới và đúng hai order items
  Trạng thái đơn chờ thanh toán
  Tồn kho/giữ chỗ thay đổi đúng theo quy tắc đã duyệt

EXPECTED SIDE EFFECTS:
  Một event OrderCreated hoặc event tương đương theo contract
  Một yêu cầu PaymentRequested nếu luồng yêu cầu
  Email xác nhận nhận đơn đúng người nhận nếu được quy định
  Không có PaymentCaptured trước khi xác nhận thanh toán

EVIDENCE:
  Response; orderId; DB/API readback; event trace; sandbox record
  Notification sink; correlation ID; timestamp

CLEANUP:
  Hủy đơn thử theo quy trình sandbox; giải phóng giữ chỗ
  Dọn dữ liệu test và xác nhận không còn giao dịch/notification thật
~~~

Các chi tiết như trừ hay giữ tồn kho, thời điểm phát event và email phải được điều chỉnh theo **test basis của hệ thống cụ thể**. Không biến ví dụ thành quy tắc mặc định cho mọi cửa hàng.

## 8. Test case âm tính: không chỉ kiểm output lỗi

Một yêu cầu bị từ chối đúng phải không tạo những thay đổi ngoài ý muốn. Ví dụ khách A gửi yêu cầu xem đơn của khách B.

| Chiều | Expected |
|---|---|
| Input | Token của khách A, orderId thuộc khách B. |
| Output | Từ chối theo contract, không tiết lộ nội dung đơn hoặc xác nhận sự tồn tại ngoài chính sách. |
| State | Đơn của B không đổi; không tạo bản ghi truy cập có tác dụng nghiệp vụ ngoài quy tắc. |
| Side effect | Không phát lệnh giao hàng, không gửi thông báo cho B, không gọi dịch vụ thanh toán. Có thể vẫn ghi audit security event theo chính sách. |

Điểm tinh tế: **“Không có side effect” không có nghĩa là không ghi bất kỳ log nào**. Một audit event bảo mật có thể là side effect được yêu cầu. Cần phân biệt side effect nghiệp vụ bị cấm với dấu vết kiểm soát được yêu cầu.

### 8.1. Bảng quyết định minh họa

| Người gọi | Đơn thuộc người gọi? | Đơn tồn tại? | Expected output | State nghiệp vụ | Side effect |
|---|---|---|---|---|---|
| A | Có | Có | Trả dữ liệu được phép | Không đổi | Audit read nếu quy định |
| A | Không | Có | Từ chối theo policy | Không đổi | Không gửi thông báo nghiệp vụ; audit bảo mật nếu yêu cầu |
| A | Không | Không | Phản hồi theo chính sách chống dò ID | Không đổi | Không lộ dữ liệu |
| Nhân viên hỗ trợ có quyền | Theo phạm vi được cấp | Có | Trả trường được phép | Không đổi | Ghi audit actor/action |
| Nhân viên không có quyền | Bất kỳ | Có | Từ chối | Không đổi | Audit security theo quy định |

Không nên tự chọn giữa 403 và 404 khi chính sách chưa quy định; một số hệ thống dùng phản hồi giống nhau để tránh dò tìm tài nguyên. Expected phải xuất phát từ contract và yêu cầu bảo mật đã duyệt.

## 9. Quan sát đầu vào, đầu ra, state và side effect ở các cấp kiểm thử

| Cấp độ | Input thường kiểm | Output thường kiểm | State thường kiểm | Side effect thường kiểm |
|---|---|---|---|---|
| **Unit test** | Tham số hàm, null, biên, enum | Giá trị trả về, exception/domain result | Thường là state trong object hoặc không có state ngoài | Mock/spies để xác nhận lời gọi phụ thuộc khi đó là contract của unit |
| **Component test** | Request vào một thành phần | API response hoặc event của thành phần | Database/cache cục bộ hoặc repository giả lập | Gọi cổng phụ thuộc qua mock/contract |
| **Integration test** | Request qua ranh giới dịch vụ, message, DB | Response/event thực tế | Dữ liệu được persist và tính nhất quán | Message, transaction, callback, lời gọi dịch vụ thử |
| **System/E2E test** | Thao tác người dùng trên hành trình | UI và phản hồi xuyên hệ thống | Đơn, giỏ, tài khoản, trạng thái quy trình | Thanh toán sandbox, email sink, tồn kho và event |
| **Acceptance test** | Tác vụ theo ngữ cảnh sử dụng thật | Kết quả người dùng hiểu và chấp nhận | Trạng thái đáp ứng quy trình nghiệp vụ | Các bước hỗ trợ, đối soát, thông báo và bàn giao |
| **Performance/reliability test** | Tải, đồng thời, lỗi mạng, timeout | Latency, throughput, error response | Queue depth, backlog, trạng thái nhất quán | Tác vụ nền, retry, circuit breaker, khôi phục |
| **Security test** | Danh tính, token, quyền, payload bất thường | Từ chối/cho phép đúng policy, không lộ dữ liệu | Không thay đổi trái phép | Audit, alert, không gọi hành động được bảo vệ |

Không cần kiểm tra mọi chiều bằng cùng một công cụ. Unit test có thể xác minh output và state trong bộ nhớ; integration test có thể xác minh dữ liệu đã persist; E2E có thể kiểm hành trình và notification sink. **Chọn cấp test dựa trên nơi hợp đồng cần được chứng minh.**

## 10. Chuẩn bị dữ liệu và môi trường để quan sát đáng tin cậy

### 10.1. Dữ liệu phải gắn với trạng thái đầu vào

Một bộ dữ liệu test tốt cần nêu:

- ID duy nhất để tránh trùng giữa các lần chạy.
- Các quan hệ dữ liệu (customer–cart–order–item–payment).
- Trạng thái trước thao tác và nguồn tạo trạng thái đó.
- Thời gian/clock và timezone.
- Đơn vị tiền, locale, precision và quy tắc rounding.
- Quyền truy cập và tenant.
- Cách setup, reset và cleanup.
- Dữ liệu có thể tái lập và không chứa thông tin cá nhân thật không cần thiết.

Ví dụ test trạng thái đơn đã thanh toán cần tạo một payment transaction có trạng thái hợp lệ, liên kết đúng order và customer. Chỉ cập nhật một cột status = PAID bằng SQL có thể bỏ qua invariant hoặc event mà hệ thống thật yêu cầu. Nếu mục tiêu là kiểm tra migration hay dữ liệu legacy thì cách tạo dữ liệu trực tiếp có thể phù hợp, nhưng cần nói rõ phạm vi.

### 10.2. Môi trường quyết định những gì có thể quan sát

- **Unit:** không phụ thuộc mạng hoặc dịch vụ ngoài nếu không cần.
- **Integration:** schema, phiên bản API và dependency phải phù hợp.
- **E2E/UAT:** cấu hình, thiết bị, trình duyệt, dữ liệu và quyền phải đại diện phạm vi kết luận.
- **Performance:** tải, hạ tầng, tài nguyên và generator phải được mô tả.
- **Security:** dùng tài khoản/role thử và quyền được cho phép.

Không được dùng môi trường thật để tạo giao dịch, gửi SMS/email hàng loạt hoặc tác động dữ liệu khách hàng nếu không có phê duyệt và kiểm soát phù hợp. Ưu tiên sandbox, mock/double, dữ liệu tổng hợp và hộp thư thử.

### 10.3. Cleanup cũng cần được kiểm chứng

Test có thể pass nhưng để lại đơn, giữ chỗ, job hoặc notification khiến test sau fail. Cleanup là một phần của tính độc lập:

1. Ghi danh sách tài nguyên test tạo ra.
2. Hủy/giải phóng theo API hoặc quy trình hợp lệ.
3. Xác minh state đã được dọn.
4. Kiểm tra side effect ngoài có thể đã gửi không thể thu hồi.
5. Nếu cleanup fail, ghi nhận riêng và tránh tái sử dụng dữ liệu bẩn.

## 11. Quan sát hệ thống bất đồng bộ và phân tán

### 11.1. Dùng correlation ID để nối các dấu vết

Một thao tác có thể tạo request, DB write, event, worker job và notification. Nếu không có mã liên kết, việc chứng minh một side effect thuộc request nào rất khó.

Một trace minh họa:

~~~text
requestId = REQ-TEST-001
  API received
  -> order created: ORD-TEST-001
  -> event published: OrderCreated
  -> payment request created: PAY-TEST-001
  -> callback received: PaymentSucceeded
  -> order state changed: PENDING_PAYMENT -> PAID
  -> receipt notification queued: MSG-TEST-001
~~~

Các bước có thể diễn ra ở thời điểm khác nhau; test nên kiểm **liên kết cùng operation**, thứ tự hợp lệ và trạng thái cuối. Không đòi hỏi log phải xuất hiện đúng thứ tự nếu hệ thống phân tán không bảo đảm thứ tự ghi log; hãy dùng timestamp, trace/span và contract event.

### 11.2. Kiểm tra event và message

Với event như OrderCreated, cần xem:

- Schema và version có đúng không?
- Order ID, customer ID, correlation ID có khớp request?
- Event chỉ phát sau điều kiện commit theo thiết kế?
- Event có thể được phát lại? Consumer xử lý duplicate thế nào?
- Khi consumer lỗi, message được retry hoặc dead-letter theo quy tắc nào?
- Side effect có được thực hiện đúng một lần về mặt nghiệp vụ, ngay cả khi message delivery là at-least-once?

Một hệ thống message có thể giao một message nhiều lần. Không nhất thiết broker phải bảo đảm delivery exactly-once; điều quan trọng là consumer và nghiệp vụ có xử lý duplicate an toàn theo contract hay không.

### 11.3. Kiểm tra thời gian và eventual consistency

Không dùng timeout vô hạn hoặc sleep cố định. Ví dụ chiến lược:

- Gửi request và nhận operation ID.
- Poll trạng thái mỗi khoảng ngắn có giới hạn.
- Dừng khi đạt terminal state hoặc hết deadline.
- Ghi lại thời gian hội tụ và trạng thái cuối.
- Nếu quá hạn, giữ bằng chứng các trạng thái trung gian và trace để điều tra.

Expected cần nêu **SLO hoặc giới hạn chờ đã thống nhất** nếu thời gian hoàn thành là một yêu cầu. Không tự bịa một ngưỡng vài giây chỉ vì test runner thuận tiện.

## 12. Cách viết assertion cho bốn chiều

### 12.1. Output assertion

Kiểm tra response theo contract, không chỉ status code:

~~~ts
expect(response.status).toBe(202);
expect(response.body.operationId).toBeTruthy();
expect(response.body.status).toBe("PENDING_PAYMENT");
expect(response.body.totalAmount).toBe(450000);
expect(response.body.currency).toBe("VND");
~~~

Các expected trên chỉ đúng nếu API contract quy định tiếp nhận bất đồng bộ với trạng thái đó. Nếu contract trả 201 và PENDING_FULFILLMENT, test phải theo đúng căn cứ thật.

### 12.2. State assertion

~~~ts
const order = await orderRepository.findById(response.body.orderId);

expect(order).not.toBeNull();
expect(order.status).toBe("PENDING_PAYMENT");
expect(order.totalAmount).toBe(450000);
expect(order.items).toHaveLength(1);
expect(order.items[0].quantity).toBe(2);
~~~

State nên được đọc qua **API/read model hoặc repository phù hợp với ranh giới test**. Test black-box không nhất thiết cần truy cập database nội bộ; nếu dùng DB readback thì phải hiểu việc đó đang xác minh persistence chứ không chỉ response.

### 12.3. Side effect assertion

~~~ts
expect(paymentSandbox.requestsFor("ORD-TEST-001")).toHaveLength(1);
expect(eventSink.count("OrderCreated", "ORD-TEST-001")).toBe(1);
expect(notificationSink.count("OrderConfirmed", "ORD-TEST-001")).toBe(0);
~~~

Đây là pseudocode minh họa, không phải thư viện cụ thể. Cần phân biệt một lần **yêu cầu thanh toán** với một lần **capture tiền**, và email xác nhận nhận đơn với email xác nhận đã thanh toán. Kiểm tra đúng loại hiệu ứng và trạng thái.

### 12.4. Negative assertion và cửa sổ quan sát

Khẳng định “không có event” cần có **cửa sổ quan sát hoặc điều kiện hoàn tất**. Nếu worker chưa chạy, việc không thấy event ngay lập tức không chứng minh event sẽ không bao giờ được phát.

Ví dụ kiểm từ chối request: sau response từ chối, xác minh DB không thay đổi và trong thời gian/điều kiện đã thống nhất không xuất hiện PaymentRequested. Có thể kiểm queue/outbox hoặc spy trên dependency trong component test để bằng chứng rõ hơn.

## 13. Những lỗi thường gặp khi chỉ quan sát một phần

| Cách kiểm thiếu | Failure dễ bị bỏ sót | Cách bổ sung |
|---|---|---|
| Chỉ kiểm HTTP 200 | Body sai, state không lưu, side effect thất bại | Kiểm body, persistence, event và trạng thái cuối. |
| Chỉ kiểm UI thông báo thành công | Backend rollback, đơn trùng, thanh toán chưa xác nhận | Readback theo API/DB/sandbox và kiểm quy trình. |
| Chỉ kiểm DB có bản ghi | Sai response, không phát event, không thông báo | Kiểm output và side effect. |
| Chỉ kiểm có event | Event trùng, sai payload, phát trước commit | Kiểm số lần, schema, correlation và điều kiện phát. |
| Chỉ kiểm trạng thái cuối | Chuyển trạng thái sai giữa chừng hoặc side effect xảy ra quá sớm | Kiểm transition, audit, event và bất biến. |
| Chỉ kiểm trường hợp thành công | Input lỗi vẫn tạo dữ liệu hoặc gọi thanh toán | Kiểm negative path và khẳng định không side effect. |
| Dùng cùng hàm để tính expected | Bug trong implementation bị lặp lại trong oracle | Expected độc lập từ test basis hoặc ví dụ đã duyệt. |
| Dùng sleep cố định | Flaky test và kết luận sai về bất đồng bộ | Chờ điều kiện có deadline và trace. |
| Dùng dữ liệu chung không cleanup | Test sau bị ảnh hưởng, tạo lỗi giả | Dữ liệu cô lập, setup/teardown xác định. |
| Kiểm mọi thành phần nội bộ trong E2E | Test mong manh, phụ thuộc kiến trúc | Chọn đúng ranh giới; dùng unit/component/integration cho chi tiết nội bộ. |

## 14. Bài thực hành: xác định bốn chiều cho thao tác hoàn tiền

### Bối cảnh

Một ứng dụng đặt vé cho phép khách yêu cầu hoàn tiền cho đơn đã thanh toán. Quy tắc minh họa:

- Chỉ đơn đã thanh toán và còn trong thời hạn được phép gửi yêu cầu hoàn.
- Gửi yêu cầu không có nghĩa tiền đã được hoàn thành công.
- Khi đối tác xác nhận hoàn tất, hệ thống cập nhật trạng thái giao dịch và vé theo quy trình.
- Khi đối tác timeout, trạng thái phải được giữ ở trạng thái cần kiểm tra/đối soát; không được thông báo đã hoàn tất nếu chưa có xác nhận.
- Nhân viên hỗ trợ có quyền tra cứu nhưng khách khác không được xem thông tin hoàn tiền.

### 14.1. Nhiệm vụ

1. Liệt kê input tường minh và ngữ cảnh ngầm định cho thao tác yêu cầu hoàn.
2. Mô tả output khi request hợp lệ, không đủ điều kiện và timeout.
3. Mô tả state trước/sau cho ít nhất hai trường hợp.
4. Liệt kê side effect được mong đợi và side effect bị cấm.
5. Viết một test case cho timeout, bao gồm bằng chứng có thể quan sát.
6. Nêu cách kiểm một request retry không tạo hai yêu cầu hoàn cho cùng một ý định.
7. Xác định những vai trò cần tham gia xác nhận expected.

### 14.2. Gợi ý đáp án

**Input tường minh:** orderId, refundReason, amount nếu API cho phép, request ID/idempotency key theo contract. **Ngữ cảnh:** customer identity, quyền sở hữu đơn, trạng thái payment, thời hạn hoàn, currency, clock, cấu hình đối tác và trạng thái dịch vụ.

**Output:**

- Hợp lệ: trả mã yêu cầu hoàn và trạng thái như REFUND_PENDING hoặc REQUEST_ACCEPTED theo contract; không tuyên bố tiền đã về.
- Không đủ điều kiện: domain error rõ, không lộ dữ liệu; không tạo yêu cầu hoàn hợp lệ.
- Timeout: phản hồi/trạng thái thể hiện chưa xác định hoặc đang xử lý; cung cấp cách tra cứu theo contract.

**State:**

- Trước: đơn PAID, giao dịch capture thành công, chưa có refund.
- Sau khi tiếp nhận: tạo đúng một refund request ở trạng thái pending; payment không được ghi là refunded trước khi có xác nhận.
- Sau timeout: giữ trạng thái có thể đối soát; không tự chuyển sang completed.
- Sau callback hoàn tất: ghi trạng thái refund hoàn tất và cập nhật vé theo quy tắc.

**Side effect mong đợi:** tạo audit record, phát event yêu cầu hoàn nếu thiết kế quy định, gọi đối tác trong sandbox, thông báo “đã tiếp nhận” đúng người nhận. **Side effect bị cấm:** capture mới, hoàn tiền hai lần, gửi thông báo “đã hoàn tất” khi chưa có xác nhận, cho khách khác xem dữ liệu.

**Test timeout:** tạo đơn thử đã thanh toán, gửi refund request, làm sandbox mất phản hồi; kiểm output, refund state, payment state, event, trace và notification sink. Sau đó tra cứu/đối soát để chứng minh kết quả cuối cùng không bị xác nhận sai.

**Retry:** gửi cùng ý định theo contract với cùng khóa định danh; kiểm số refund request, số lệnh gửi đối tác và số khoản hoàn thành công. Kiểm cả request đồng thời nếu rủi ro đáng kể.

**Vai trò:** BA/nghiệp vụ/tài chính xác nhận quy tắc hoàn; PO xác nhận nhu cầu và phạm vi; QA thiết kế bằng chứng; developer/đối tác xác nhận contract; vận hành xác nhận khả năng đối soát; bảo mật xác nhận quyền truy cập; hỗ trợ xác nhận khả năng tra cứu.

### Câu hỏi tự kiểm tra

1. Vì sao một request body không phải là toàn bộ input của một test case?
2. HTTP 202 có chứng minh một tác vụ bất đồng bộ đã hoàn thành không?
3. Phân biệt output với state trong ví dụ tạo đơn hàng.
4. Side effect nào cần kiểm tra khi một request bị từ chối?
5. Vì sao “không thấy event” ngay sau response chưa chứng minh event không được phát?
6. Invariant khác với expected của một test case đơn lẻ ở điểm nào?
7. Khi test retry, tại sao cần quan sát cả state và side effect?
8. Một transaction rollback có thể thu hồi email đã gửi hoặc khoản tiền đã capture không?
9. Khi nào nên mock dịch vụ ngoài, khi nào cần integration test với sandbox?
10. Nếu UI hiển thị thành công nhưng database không có đơn, cần thu thập bằng chứng nào?

**Định hướng trả lời:** (1) Input còn gồm quyền, trạng thái trước, thời gian, cấu hình và phản hồi phụ thuộc. (2) Không; thường chỉ xác nhận đã tiếp nhận, cần kiểm trạng thái cuối. (3) Output là phản hồi; state là dữ liệu/trạng thái hệ thống sau thao tác. (4) Không tạo bản ghi, không thay tồn kho, không gọi thanh toán hoặc phát event nghiệp vụ trái phép; audit bảo mật có thể vẫn được yêu cầu. (5) Xử lý bất đồng bộ có độ trễ; cần cửa sổ quan sát/terminal condition. (6) Invariant phải giữ qua nhiều trạng thái/thao tác, expected mô tả một tình huống cụ thể. (7) Vì output có thể đúng nhưng dữ liệu hoặc side effect bị lặp. (8) Không, side effect bên ngoài cần compensation/đối soát. (9) Mock để kiểm logic cô lập; sandbox để xác minh hợp đồng và tích hợp thực tế. (10) Request/response, trace, log, DB readback, event/outbox và phiên bản/config.

## 15. Checklist thiết kế test case theo bốn chiều

- [ ] Đã xác định rõ **SUT và ranh giới kiểm thử**?
- [ ] Đã ghi căn cứ kiểm thử, điều kiện và nguồn expected độc lập?
- [ ] Input có payload, identity/role, pre-state, thời gian, cấu hình và dependency liên quan?
- [ ] Đã chọn phân vùng tương đương, giá trị biên và tổ hợp input rủi ro?
- [ ] Output có response, UI, error code, event hoặc kết quả bất đồng bộ cần thiết?
- [ ] Đã kiểm trạng thái trước/sau, transition và invariant?
- [ ] Đã liệt kê side effect mong đợi **và side effect bị cấm**?
- [ ] Đã kiểm số lần phát sinh, thứ tự, người nhận, amount và correlation khi phù hợp?
- [ ] Với retry/concurrency, đã xác định cùng ý định hay ý định mới?
- [ ] Với negative test, đã xác minh state không đổi ngoài ý muốn?
- [ ] Dữ liệu, môi trường và sandbox đủ an toàn, tái lập và cô lập?
- [ ] Assertion có thể phân biệt output sai, state sai và side effect sai?
- [ ] Có evidence để truy vết và cleanup dữ liệu sau test?
- [ ] Đã nêu timeout/terminal condition cho xử lý bất đồng bộ?
- [ ] Rủi ro còn lại và phạm vi chưa kiểm được ghi rõ?

---

**Ghi nhớ:** Một thao tác phần mềm không chỉ tạo ra một response. Để kiểm chứng đầy đủ, hãy xác định **đầu vào và ngữ cảnh**, kiểm tra **đầu ra**, so sánh **trạng thái trước/sau và các bất biến**, rồi xác minh **tác dụng phụ được phép và bị cấm**. Khi bốn chiều này gắn với test basis, test oracle và bằng chứng có thể truy vết, test case sẽ phản ánh hành vi thực của hệ thống và giảm nguy cơ bỏ sót lỗi ẩn sau một thông báo “thành công”.
