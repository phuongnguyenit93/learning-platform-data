# Kịch bản nhiều người dùng hoặc nhiều hệ thống phối hợp

Một quy trình nghiệp vụ có thể cần nhiều người dùng thực hiện các vai trò khác nhau và nhiều hệ thống trao đổi dữ liệu để hoàn tất. Ví dụ, khách hàng tạo đơn hàng, cổng thanh toán xác nhận giao dịch, dịch vụ kho giữ hàng, nhân viên vận hành chuẩn bị kiện hàng, đơn vị vận chuyển nhận bàn giao và hệ thống thông báo cập nhật trạng thái cho khách. Mỗi thành phần có thể hoạt động đúng khi được kiểm tra riêng, nhưng toàn bộ quy trình vẫn thất bại do sai thứ tự, thiếu sự kiện, quyền truy cập không phù hợp hoặc dữ liệu giữa các hệ thống không nhất quán.

**Kịch bản nghiệp vụ nhiều người dùng hoặc nhiều hệ thống phối hợp** kiểm tra một mục tiêu nghiệp vụ xuyên qua các tác nhân, dịch vụ và ranh giới dữ liệu. Test case cần mô tả ai thực hiện hành động nào, hệ thống nào chịu trách nhiệm, thông tin nào được trao đổi, điều kiện nào phải thỏa mãn và kết quả cuối cùng cần quan sát. Phạm vi kiểm tra không dừng ở việc từng API trả thành công; nó còn bao gồm quyền, thứ tự xử lý, tính nhất quán, tác dụng phụ và khả năng phục hồi khi một thành phần gặp lỗi.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, kỹ thuật này giúp biến quy trình liên phòng ban hoặc liên dịch vụ thành test case có thể thực thi và truy vết. Người thiết kế cần nhận diện tác nhân, hệ thống, sự kiện, dữ liệu dùng chung, ranh giới tin cậy, các điểm đồng bộ và bất đồng bộ, cùng các quy tắc nghiệp vụ bất biến. Kịch bản phải đủ cụ thể để tái hiện luồng thành công, nhánh lỗi và các tình huống tương tác quan trọng.

## 1. Khi nào cần kịch bản phối hợp?

Một kịch bản phối hợp cần thiết khi kết quả nghiệp vụ phụ thuộc vào nhiều tác nhân hoặc thành phần. Dấu hiệu thường gặp trong yêu cầu gồm:

- Một người dùng khởi tạo quy trình, người khác phê duyệt hoặc hoàn tất.
- Nhiều vai trò cùng thao tác trên một đối tượng nhưng có quyền khác nhau.
- Một hệ thống gửi yêu cầu và hệ thống khác xử lý rồi trả kết quả.
- Dữ liệu được sao chép hoặc đồng bộ qua nhiều dịch vụ.
- Một sự kiện tạo ra nhiều tác vụ tiếp theo.
- Quy trình có bước chờ, timeout, retry hoặc xử lý bù trừ.
- Nhiều người dùng hoặc tiến trình có thể cập nhật cùng một dữ liệu.
- Kết quả cuối cần tổng hợp từ nhiều nguồn.

Ví dụ, một yêu cầu hoàn tiền có thể bắt đầu từ khách hàng, được nhân viên hỗ trợ kiểm tra, hệ thống đơn hàng xác minh trạng thái giao dịch, cổng thanh toán thực hiện hoàn tiền và hệ thống kế toán ghi nhận kết quả. Chỉ kiểm tra API hoàn tiền của cổng thanh toán không đủ chứng minh toàn bộ quy trình đáp ứng chính sách.

### 1.1. Phân biệt nhiều người dùng và nhiều hệ thống

Hai chiều phối hợp có liên quan nhưng khác nhau:

| Chiều phối hợp | Câu hỏi chính | Rủi ro tiêu biểu |
|---|---|---|
| Nhiều người dùng / vai trò | Ai được phép thực hiện hành động nào trên đối tượng nào? | Sai quyền, truy cập chéo tenant, phê duyệt sai người, cập nhật đồng thời |
| Nhiều hệ thống / dịch vụ | Thành phần nào gửi, nhận và xử lý dữ liệu? | Sai hợp đồng, mất sự kiện, timeout, dữ liệu lệch, retry trùng |
| Kết hợp cả hai | Hành động của người dùng kích hoạt chuỗi xử lý xuyên hệ thống ra sao? | Quyền đúng ở giao diện nhưng sai ở API; quy trình một phần; thông báo không khớp trạng thái |

Một kịch bản có thể chỉ cần nhiều vai trò trong cùng một ứng dụng. Kịch bản khác có thể chỉ cần nhiều dịch vụ mà không có tương tác người dùng trực tiếp. Với quy trình thực tế, hai chiều thường xuất hiện cùng nhau.

### 1.2. Xác định mục tiêu nghiệp vụ trước khi viết kịch bản

Không nên bắt đầu bằng danh sách API hoặc màn hình. Hãy nêu kết quả nghiệp vụ cần đạt, ví dụ:

- Một đơn hàng được tạo và chỉ được xác nhận sau khi thanh toán hợp lệ.
- Một yêu cầu chi tiêu chỉ được phê duyệt bởi người có thẩm quyền.
- Một hồ sơ được cập nhật và các hệ thống liên quan nhận cùng phiên bản dữ liệu.
- Một giao dịch hoàn tiền được ghi nhận đúng một lần dù callback được gửi lại.
- Một yêu cầu hỗ trợ được chuyển cho đúng nhóm và người dùng chỉ xem được dữ liệu trong phạm vi được cấp quyền.

Mục tiêu này là cơ sở để chọn tác nhân, hệ thống, dữ liệu và bằng chứng cần kiểm tra.

## 2. Nhận diện tác nhân, vai trò và hệ thống

Một quy trình phối hợp cần có danh sách các bên tham gia cùng trách nhiệm của họ. Tác nhân có thể là người dùng, dịch vụ nội bộ, nhà cung cấp bên ngoài, scheduler hoặc tiến trình xử lý sự kiện.

### 2.1. Lập danh sách tác nhân và trách nhiệm

Ví dụ quy trình đặt hàng:

| Tác nhân / hệ thống | Vai trò | Hành động hoặc trách nhiệm |
|---|---|---|
| Khách hàng | Người khởi tạo | Tạo giỏ hàng, gửi đơn, thanh toán, theo dõi đơn |
| Nhân viên kho | Người thực hiện vận hành | Xác nhận lấy hàng, đóng gói và bàn giao |
| Nhân viên hỗ trợ | Vai trò hỗ trợ | Tra cứu và xử lý yêu cầu theo quyền được cấp |
| Order service | Điều phối dữ liệu đơn | Tạo đơn, quản lý trạng thái và phát sự kiện |
| Payment service / provider | Xử lý thanh toán | Tạo giao dịch, xác nhận hoặc từ chối thanh toán |
| Inventory service | Quản lý tồn kho | Kiểm tra và giữ hàng, giải phóng reservation |
| Shipping service / provider | Quản lý vận chuyển | Tạo vận đơn, cập nhật nhận hàng và giao hàng |
| Notification service | Gửi thông báo | Gửi email, SMS hoặc thông báo trong ứng dụng |
| Message broker | Truyền sự kiện | Chuyển thông điệp giữa các thành phần |

Không phải tác nhân nào cũng có quyền thay đổi trạng thái nghiệp vụ. Ví dụ, nhân viên hỗ trợ có thể xem đơn và tạo yêu cầu xử lý, nhưng không được trực tiếp đánh dấu thanh toán thành công. Trách nhiệm phải được gắn với nguồn dữ liệu có thẩm quyền.

### 2.2. Phân biệt vai trò với danh tính người dùng

Một người dùng có thể có nhiều vai trò; nhiều người dùng có thể cùng một vai trò. Khi thiết kế test, cần xác định:

- Danh tính tài khoản và tenant hoặc tổ chức sở hữu dữ liệu.
- Vai trò đang hoạt động trong phiên hiện tại.
- Phạm vi tài nguyên được phép truy cập.
- Quyền ở cấp hành động: đọc, tạo, cập nhật, phê duyệt, hủy hoặc xuất dữ liệu.
- Quyền được kế thừa, cấp trực tiếp hay giới hạn theo ngữ cảnh.
- Trường hợp người dùng đổi vai trò hoặc bị thu hồi quyền trong khi quy trình đang diễn ra.

Không nên chỉ ghi “đăng nhập bằng tài khoản nhân viên”. Cần nói rõ tài khoản thuộc nhóm nào và có quyền gì trên đối tượng cụ thể.

### 2.3. Ma trận vai trò và quyền

Một ma trận quyền giúp tìm các tình huống cần kiểm tra:

| Hành động | Khách hàng | Nhân viên kho | Nhân viên hỗ trợ | Quản trị viên |
|---|---:|---:|---:|---:|
| Tạo đơn của chính mình | Có | Không | Không | Theo chính sách |
| Xem đơn của chính mình | Có | Không | Theo phạm vi hỗ trợ | Có |
| Xem danh sách đơn được phân công | Không | Có | Có | Có |
| Xác nhận đã lấy hàng | Không | Có | Không | Theo chính sách |
| Hủy đơn | Theo điều kiện | Không | Theo quyền được cấp | Theo chính sách |
| Sửa cấu hình vận hành | Không | Không | Không | Có |

Bảng chỉ là ví dụ. Trong dự án, cần lấy quyền từ chính sách được phê duyệt và kiểm tra ở phía máy chủ. Việc nút thao tác bị ẩn trên giao diện không chứng minh API đã từ chối người dùng không có quyền.

### 2.4. Xác định nguồn dữ liệu có thẩm quyền

Trong hệ thống phân tán, cùng một thông tin có thể xuất hiện ở nhiều nơi. Cần xác định hệ thống nào là nguồn có thẩm quyền (source of truth) cho từng dữ liệu:

- Order service quản lý trạng thái đơn.
- Payment provider hoặc payment service quản lý kết quả giao dịch thanh toán.
- Inventory service quản lý số lượng khả dụng và reservation.
- Shipping provider quản lý hành trình vận chuyển.
- Identity service quản lý danh tính và quyền.

Một dịch vụ khác có thể lưu bản sao để truy vấn nhanh, nhưng bản sao có thể cập nhật trễ. Test cần phân biệt dữ liệu gốc với bản sao và xác định thời hạn đồng bộ được yêu cầu.

## 3. Mô tả ranh giới hệ thống và luồng trao đổi

Kịch bản cần chỉ rõ thành phần nào nằm trong phạm vi sản phẩm, thành phần nào là bên ngoài và dữ liệu đi qua ranh giới nào. Điều này giúp chọn đúng mức kiểm thử và xác định nơi thu thập bằng chứng.

### 3.1. Sơ đồ bối cảnh

~~~mermaid
flowchart LR
    C["Khách hàng"] --> UI["Web / Mobile"]
    W["Nhân viên kho"] --> OPS["Ứng dụng vận hành"]
    UI --> ORDER["Order service"]
    OPS --> ORDER
    ORDER --> PAY["Payment service"]
    PAY <--> PSP["Cổng thanh toán"]
    ORDER <--> INV["Inventory service"]
    ORDER --> BUS["Message broker"]
    BUS --> SHIP["Shipping service"]
    SHIP <--> CARRIER["Đơn vị vận chuyển"]
    BUS --> NOTI["Notification service"]
    NOTI --> C
~~~

Sơ đồ minh họa các bên tham gia và luồng chính. Khi chuyển thành test, cần ghi giao thức, hợp đồng, xác thực, timeout và dữ liệu của từng ranh giới liên quan. Sơ đồ không thay thế đặc tả API hoặc event schema.

### 3.2. Xác định ranh giới tin cậy

Mỗi ranh giới hệ thống có thể là một ranh giới tin cậy. Cần xem xét:

- Ai xác thực người gửi?
- Dữ liệu có được kiểm tra lại ở phía nhận không?
- Có kiểm tra chữ ký webhook hoặc nguồn sự kiện không?
- Có giới hạn tenant hoặc chủ sở hữu tài nguyên không?
- Có mã tương quan để truy vết request xuyên hệ thống không?
- Có dữ liệu nhạy cảm nào không được chuyển tiếp hoặc ghi log không?

Ví dụ, callback thanh toán không nên được chấp nhận chỉ vì client gửi một request có trường **paymentStatus = SUCCESS**. Hệ thống cần xác minh callback theo cơ chế tích hợp đã định nghĩa và đối chiếu giao dịch với đúng đơn hàng.

### 3.3. Xác định hợp đồng trao đổi

Với mỗi API hoặc sự kiện, ghi các thông tin cần thiết:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Sender / receiver | Thành phần gửi và nhận |
| Trigger | Hành động hoặc sự kiện kích hoạt |
| Payload | Trường dữ liệu, kiểu, bắt buộc/tùy chọn |
| Identity | Danh tính dịch vụ hoặc người dùng gửi |
| Correlation ID | Mã liên kết các bước trong cùng quy trình |
| Idempotency key / event ID | Cách nhận diện yêu cầu hoặc sự kiện lặp |
| Response / acknowledgement | Phản hồi đồng bộ hoặc xác nhận nhận sự kiện |
| Timeout / retry | Giới hạn chờ và quy tắc gửi lại |
| Error handling | Cách xử lý lỗi và trạng thái sau lỗi |
| Version | Phiên bản API hoặc schema tương thích |

Không cần đưa toàn bộ schema vào test case nếu đã có tài liệu hợp đồng riêng. Tuy nhiên, test phải tham chiếu đúng phiên bản và ghi rõ các trường ảnh hưởng đến kết quả.

## 4. Chuyển quy trình thành kịch bản có thể kiểm thử

Một kịch bản tốt mô tả chuỗi hành động và kết quả xuyên suốt. Có thể dùng luồng nghiệp vụ, sequence diagram, bảng bước hoặc Given–When–Then.

### 4.1. Cấu trúc kịch bản

Mỗi kịch bản nên có:

1. Mã và mục tiêu nghiệp vụ.
2. Tác nhân và vai trò tham gia.
3. Hệ thống hoặc dịch vụ liên quan.
4. Tiền điều kiện và trạng thái ban đầu.
5. Dữ liệu cần thiết và quan hệ giữa dữ liệu.
6. Chuỗi hành động theo thứ tự.
7. Trao đổi giữa các hệ thống và sự kiện phát sinh.
8. Kết quả mong đợi tại từng mốc quan trọng.
9. Trạng thái cuối và bất biến dữ liệu.
10. Nhánh lỗi, tác dụng phụ và cách phục hồi.
11. Bằng chứng và liên kết yêu cầu.

Kịch bản không nhất thiết phải kiểm tra mọi chi tiết của tất cả thành phần. Hãy chọn các bước có liên quan trực tiếp đến mục tiêu và rủi ro, đồng thời ghi rõ những dependency được giả lập.

### 4.2. Sequence diagram cho luồng thành công

~~~mermaid
sequenceDiagram
    autonumber
    actor C as Khách hàng
    participant O as Order service
    participant I as Inventory service
    participant P as Payment service
    participant PSP as Cổng thanh toán
    participant B as Message broker
    participant S as Shipping service
    participant N as Notification service

    C->>O: Gửi yêu cầu tạo đơn
    O->>I: Kiểm tra và giữ hàng
    I-->>O: Reservation thành công
    O-->>C: Đơn PENDING_PAYMENT
    C->>P: Bắt đầu thanh toán
    P->>PSP: Tạo giao dịch
    PSP-->>P: Kết quả thanh toán thành công
    P->>B: Phát PaymentSucceeded
    B-->>O: PaymentSucceeded
    O->>O: Chuyển đơn sang CONFIRMED
    O->>B: Phát OrderConfirmed
    B-->>S: OrderConfirmed
    S->>S: Tạo vận đơn
    S->>B: Phát ShipmentCreated
    B-->>N: ShipmentCreated
    N-->>C: Gửi thông báo cập nhật
~~~

Sơ đồ giả định thanh toán và vận chuyển được xử lý theo luồng sự kiện. Kiến trúc thực tế có thể khác: Order service gọi đồng bộ Payment service, một orchestrator điều khiển quy trình hoặc một dịch vụ khác phát sự kiện. Test phải bám theo thiết kế đã xác nhận, không lấy sơ đồ minh họa làm đặc tả.

### 4.3. Viết Given–When–Then cho nhiều tác nhân

~~~gherkin
Scenario: Khách hàng thanh toán đơn và kho nhận yêu cầu xử lý
  Given khách hàng CUS-01 đã đăng nhập và có quyền đặt hàng
  And sản phẩm SKU-01 đang bán và có đủ tồn kho
  And dịch vụ thanh toán và message broker sẵn sàng
  When khách hàng tạo đơn gồm 2 sản phẩm SKU-01
  And cổng thanh toán xác nhận giao dịch của đơn thành công
  Then đơn hàng chuyển từ PENDING_PAYMENT sang CONFIRMED
  And reservation của đơn vẫn được gắn với đúng 2 sản phẩm
  And chỉ một sự kiện OrderConfirmed được ghi nhận
  And dịch vụ vận chuyển nhận yêu cầu tạo vận đơn theo hợp đồng
~~~

Given–When–Then cần nêu rõ tác nhân nào thực hiện mỗi hành động. Nếu câu “hệ thống xử lý” bao gồm nhiều dịch vụ, nên tách các bước quan trọng để biết thành phần nào chịu trách nhiệm và kết quả nào cần xác minh.

## 5. Thiết kế dữ liệu và tiền điều kiện cho nhiều bên tham gia

Kịch bản phối hợp thường cần nhiều bản ghi có quan hệ. Dữ liệu phải đủ để kiểm tra quyền, luồng trao đổi và kết quả tổng hợp.

### 5.1. Chuẩn bị dữ liệu theo tác nhân

Ví dụ quy trình xử lý đơn:

| Data ID | Đối tượng | Thuộc tính / trạng thái | Dùng cho |
|---|---|---|---|
| USER-CUS-01 | Khách hàng | ACTIVE, tenant A, role CUSTOMER | Tạo và theo dõi đơn |
| USER-WH-01 | Nhân viên kho | ACTIVE, role WAREHOUSE, kho WH-01 | Xác nhận lấy hàng |
| USER-CS-01 | Nhân viên hỗ trợ | Role SUPPORT, được phân công nhóm A | Tra cứu và hỗ trợ |
| PROD-01 | Sản phẩm | ACTIVE, giá xác định | Dòng hàng trong đơn |
| INV-01 | Tồn kho | Kho WH-01, khả dụng 10 | Kiểm tra reservation |
| ADDR-01 | Địa chỉ giao | Thuộc USER-CUS-01, phục vụ bởi WH-01 | Tạo vận đơn |
| ORDER-01 | Đơn hàng | Dữ liệu được tạo trong test | Theo dõi trạng thái |
| PAY-01 | Giao dịch | Liên kết ORDER-01 | Xác minh thanh toán |

Dữ liệu phải có quan hệ nhất quán: đơn thuộc khách hàng, sản phẩm được phục vụ từ kho tương ứng, nhân viên kho được phân công kho đó và giao dịch thanh toán tham chiếu đúng đơn.

### 5.2. Kiểm tra quyền ở nhiều lớp

Với mỗi tác nhân, tạo cả trường hợp được phép và không được phép nếu rủi ro yêu cầu:

- Khách hàng A xem đơn của chính mình.
- Khách hàng A thử xem đơn của khách hàng B.
- Nhân viên kho WH-01 cập nhật đơn được phân công cho WH-01.
- Nhân viên kho WH-01 thử cập nhật đơn thuộc WH-02.
- Nhân viên hỗ trợ xem đơn trong phạm vi được giao.
- Người dùng không có quyền thử gọi trực tiếp API thay đổi trạng thái.

Kết quả mong đợi cần bao gồm phản hồi, trạng thái dữ liệu và dấu vết audit theo chính sách. Không được để việc từ chối quyền ở giao diện che lấp API vẫn cho phép thao tác.

### 5.3. Cô lập dữ liệu giữa các kịch bản

Nhiều người dùng hoặc dịch vụ có thể cùng cập nhật dữ liệu. Để test ổn định:

- Tạo định danh riêng theo test case hoặc run ID.
- Không dùng chung voucher, reservation hoặc giao dịch có thể thay đổi.
- Dùng tài khoản và kho riêng cho các test chạy song song.
- Xác định fixture nào chỉ đọc và fixture nào có thể bị cập nhật.
- Dọn dữ liệu hoặc khôi phục trạng thái sau khi chạy.
- Ghi lại ID của đối tượng phát sinh để truy vấn và kiểm tra.

Nếu test dùng chung dữ liệu, cần xác định rõ quyền sở hữu và thứ tự chạy. Tránh phụ thuộc vào trạng thái còn lại từ test trước.

## 6. Xác minh tính nhất quán giữa nhiều hệ thống

Một quy trình xuyên hệ thống có thể có dữ liệu cập nhật ở các thời điểm khác nhau. Test cần xác định bất biến nghiệp vụ và thời hạn mà dữ liệu phải đồng bộ.

### 6.1. Bất biến nghiệp vụ (business invariants)

Bất biến là điều kiện phải luôn đúng trong phạm vi và thời điểm được quy định, dù quy trình đi qua nhiều bước.

Ví dụ với đơn hàng:

- Một orderId chỉ đại diện cho một đơn hàng.
- Một giao dịch thanh toán thành công chỉ được ghi nhận cho đúng đơn.
- Không giữ hàng vượt quá lượng khả dụng.
- Đơn đã hủy không được tiếp tục giao theo luồng thông thường.
- Tổng tiền đơn và số tiền thanh toán phải khớp theo quy tắc tính tiền.
- Một yêu cầu tạo vận đơn chỉ được thực hiện theo điều kiện trạng thái đã xác nhận.
- Thông báo cho khách phải tham chiếu đúng đơn và trạng thái.

Không phải mọi bất biến đều phải đúng ở mọi thời điểm trung gian. Ví dụ, bản sao trạng thái ở dịch vụ thông báo có thể cập nhật trễ. Hãy ghi rõ bất biến nào phải đúng tức thời, bất biến nào được phép hội tụ trong một thời hạn.

### 6.2. Nhất quán tức thời và nhất quán cuối cùng

- **Nhất quán tức thời (strong/immediate consistency):** các lần đọc theo hợp đồng phải quan sát được cập nhật mới sau khi thao tác hoàn tất.
- **Nhất quán cuối cùng (eventual consistency):** các bản sao có thể tạm thời khác nhau, nhưng phải hội tụ trong thời hạn đã quy định nếu không có lỗi kéo dài.

Ví dụ, Order service đã xác nhận đơn nhưng dashboard phân tích chỉ cập nhật sau một khoảng thời gian. Test không nên yêu cầu dashboard đổi ngay nếu hợp đồng cho phép trễ. Cần xác định nguồn dữ liệu gốc, thời hạn hội tụ và điều kiện dừng chờ.

### 6.3. Kiểm tra dữ liệu ở đúng nguồn

Với mỗi kết quả, chọn nguồn xác minh phù hợp:

| Kết quả | Nguồn xác minh phù hợp |
|---|---|
| Trạng thái đơn | Order API hoặc kho dữ liệu có thẩm quyền của Order service |
| Thanh toán | Payment API, giao dịch provider hoặc ledger theo hợp đồng |
| Reservation | Inventory API hoặc bản ghi reservation |
| Vận đơn | Shipping API / provider sandbox |
| Sự kiện phát ra | Event log, broker probe hoặc consumer test |
| Thông báo | Notification record, provider sandbox hoặc hộp thư test |
| Quyền truy cập | API response, audit log và trạng thái dữ liệu |

Không kết luận một hệ thống đã cập nhật chỉ từ giao diện có cache. Cần truy vấn nguồn có thẩm quyền hoặc dùng bằng chứng được định nghĩa trong test plan.

## 7. Kiểm thử đồng bộ, bất đồng bộ và thứ tự sự kiện

Các hệ thống phối hợp có thể trao đổi theo kiểu đồng bộ hoặc bất đồng bộ. Hai kiểu này cần cách thiết kế test khác nhau.

### 7.1. Luồng đồng bộ

Trong luồng đồng bộ, bên gọi chờ phản hồi từ bên nhận. Test nên kiểm tra:

- Request được gửi đến đúng endpoint.
- Payload và thông tin xác thực đúng.
- Mã phản hồi và dữ liệu trả về đúng hợp đồng.
- Timeout được xử lý theo quy định.
- Lỗi được truyền hoặc ánh xạ đúng.
- Không có tác dụng phụ sai khi bên nhận từ chối.

Ví dụ, Order service gọi Inventory service để giữ hàng. Nếu inventory trả “không đủ hàng”, Order service phải phản hồi theo hợp đồng và không tạo đơn ở trạng thái đã xác nhận.

### 7.2. Luồng bất đồng bộ

Trong luồng bất đồng bộ, bên gửi có thể nhận xác nhận đã tiếp nhận, còn xử lý nghiệp vụ diễn ra sau. Test cần xác minh:

- Sự kiện được phát với schema và ID đúng.
- Broker hoặc hàng đợi nhận được sự kiện.
- Consumer xử lý sự kiện trong thời hạn.
- Trạng thái cuối đúng.
- Sự kiện lặp không tạo tác dụng phụ trùng.
- Lỗi xử lý được retry hoặc đưa vào dead-letter queue theo chính sách.

Không nên dùng một khoảng chờ cố định nếu có thể quan sát trạng thái bằng polling hoặc event probe. Đặt timeout tối đa theo SLA hoặc hợp đồng test và lưu correlation ID để điều tra.

### 7.3. Thứ tự và phụ thuộc sự kiện

Một quy trình có thể yêu cầu sự kiện A xảy ra trước sự kiện B. Ví dụ, **OrderConfirmed** phải có trước **ShipmentRequested**. Cần xác định:

- Sự kiện nào là điều kiện để consumer xử lý tiếp.
- Có bảo đảm thứ tự theo key hoặc aggregate không.
- Consumer xử lý sự kiện cũ đến sau ra sao.
- Sự kiện trùng được nhận diện bằng event ID hay idempotency key.
- Một sự kiện bị mất có được phát lại không.

Nếu broker không bảo đảm thứ tự toàn cục, không được viết test giả định thứ tự đó. Chỉ kiểm tra bảo đảm thực tế mà kiến trúc và hợp đồng cung cấp.

### 7.4. Kiểm tra duplicate và idempotency

Một thông điệp có thể được gửi lại khi bên gửi không nhận được xác nhận. Hệ thống cần xử lý lặp theo quy tắc idempotency.

Ví dụ test:

1. Gửi callback thanh toán thành công với event ID **EVT-100**.
2. Xác minh giao dịch được ghi nhận một lần và đơn chuyển sang **CONFIRMED**.
3. Gửi lại cùng callback với cùng event ID.
4. Xác minh không tạo giao dịch thứ hai, không phát thông báo xác nhận trùng và trạng thái không bị thay đổi sai.
5. Gửi một callback khác event ID nhưng cùng transaction reference.
6. Xác minh quy tắc chống ghi nhận giao dịch trùng theo hợp đồng.

Cần phân biệt retry cùng một sự kiện với hai sự kiện khác nhau nhưng cùng tham chiếu giao dịch. Hai tình huống có thể có quy tắc khác nhau.

## 8. Kiểm thử phối hợp đồng thời và tranh chấp dữ liệu

Nhiều người dùng hoặc hệ thống có thể hành động trên cùng đối tượng gần như đồng thời. Kịch bản cần mô tả các thứ tự có thể xảy ra và kết quả nhất quán được yêu cầu.

### 8.1. Ví dụ tranh chấp tồn kho

Giả sử kho còn đúng một sản phẩm. Hai khách hàng cùng gửi yêu cầu đặt sản phẩm gần như đồng thời.

Expected result theo quy tắc chỉ cho phép giữ hàng khi tồn kho đủ:

- Tối đa một yêu cầu giữ thành công.
- Không có tồn kho khả dụng âm.
- Đơn thành công có đúng một reservation.
- Yêu cầu còn lại nhận kết quả hết hàng hoặc xung đột theo hợp đồng.
- Không có hai đơn cùng xác nhận một đơn vị hàng.

Kịch bản cần kiểm tra ở mức tích hợp hoặc concurrency test. Chạy tuần tự hai request không đủ tái hiện race condition.

### 8.2. Ví dụ hai người dùng cập nhật cùng một bản ghi

Một nhân viên hỗ trợ và một quản lý cùng chỉnh sửa hồ sơ khách hàng. Nếu cả hai đọc phiên bản 5, sau đó lần lượt ghi thay đổi, hệ thống cần có quy tắc xử lý xung đột:

- Optimistic locking bằng version hoặc ETag.
- Khóa dữ liệu trong thời gian cập nhật.
- Chính sách ghi đè có ưu tiên.
- Từ chối bản cập nhật cũ và yêu cầu tải lại.

Test cần tạo đúng điều kiện đồng thời và xác minh phiên bản, dữ liệu cuối, phản hồi xung đột và audit log. Không nên giả định cập nhật cuối cùng luôn thắng nếu yêu cầu không quy định.

### 8.3. Ví dụ hủy đơn đồng thời với thanh toán

Hai hành động có thể đến gần như cùng lúc: khách hàng gửi yêu cầu hủy trong khi callback thanh toán thành công đang được xử lý. Cần xác nhận quy tắc nghiệp vụ quyết định kết quả:

- Nếu hủy được chấp nhận trước, callback đến sau phải được xử lý theo chính sách thanh toán đến muộn.
- Nếu thanh toán được xác nhận trước, yêu cầu hủy có thể bị từ chối hoặc đi theo quy trình hoàn tiền.
- Trạng thái cuối và giao dịch tài chính phải nhất quán.
- Reservation và thông báo không được phản ánh hai kết quả mâu thuẫn.

Đây là ví dụ cần chủ sở hữu nghiệp vụ xác nhận thứ tự ưu tiên và hành vi bù trừ trước khi khóa expected result.

## 9. Xử lý lỗi một phần và phục hồi quy trình

Trong quy trình nhiều hệ thống, một bước có thể thành công trong khi bước khác thất bại. Test phải kiểm tra cách hệ thống đưa quy trình về trạng thái hợp lệ hoặc tiếp tục xử lý.

### 9.1. Phân loại lỗi theo điểm xảy ra

| Điểm lỗi | Ví dụ | Kết quả cần xác minh |
|---|---|---|
| Trước khi tạo đối tượng | Xác thực thất bại | Không tạo đơn hoặc reservation |
| Sau khi giữ tài nguyên | Order service lưu thất bại | Reservation được giải phóng hoặc bù trừ |
| Sau khi ghi giao dịch | Phản hồi provider bị mất | Retry không tạo giao dịch trùng |
| Sau khi phát sự kiện | Consumer ngừng hoạt động | Sự kiện được lưu và xử lý lại theo chính sách |
| Khi gửi thông báo | Email provider lỗi | Trạng thái nghiệp vụ không bị đảo ngược chỉ vì thông báo lỗi, nếu hợp đồng quy định tách biệt |
| Khi cập nhật bản sao | Read model cập nhật chậm | Dữ liệu hội tụ trong thời hạn cho phép |

Không phải mọi lỗi đều yêu cầu rollback toàn bộ. Hệ thống phân tán thường dùng retry, outbox, compensation hoặc quy trình xử lý thủ công. Test cần căn cứ vào thiết kế và quy tắc nghiệp vụ đã xác nhận.

### 9.2. Saga và hành động bù trừ

Một quy trình dài có thể được triển khai bằng Saga: mỗi bước nghiệp vụ có một hành động bù trừ tương ứng khi bước sau thất bại. Ví dụ:

| Bước | Hành động chính | Hành động bù trừ minh họa |
|---|---|---|
| 1 | Giữ tồn kho | Giải phóng reservation |
| 2 | Tạo giao dịch thanh toán | Hủy giao dịch hoặc hoàn tiền theo trạng thái thực tế |
| 3 | Xác nhận đơn | Chuyển sang trạng thái xử lý bù trừ nếu được quy định |
| 4 | Tạo vận đơn | Hủy vận đơn nếu nhà vận chuyển cho phép |

Bù trừ không nhất thiết khôi phục chính xác mọi thứ như trước. Ví dụ, hoàn tiền là một giao dịch mới có dấu vết riêng. Expected result cần xác minh kết quả nghiệp vụ cuối cùng và lịch sử giao dịch, không chỉ kiểm tra dữ liệu bị xóa.

### 9.3. Orchestration và choreography

Hai cách tổ chức quy trình thường gặp:

- **Orchestration:** một bộ điều phối quyết định bước tiếp theo và gọi các dịch vụ liên quan.
- **Choreography:** các dịch vụ phản ứng với sự kiện do dịch vụ khác phát ra, không có một bộ điều phối trung tâm điều khiển toàn bộ.

Với orchestration, test cần kiểm tra logic điều phối, thứ tự gọi, xử lý timeout và bước bù trừ. Với choreography, test cần kiểm tra hợp đồng sự kiện, consumer, xử lý lặp, thứ tự cần thiết và hội tụ trạng thái. Kiến trúc thực tế có thể kết hợp hai cách; test phải phản ánh đúng ranh giới trách nhiệm.

### 9.4. Kiểm tra phục hồi sau gián đoạn

Có thể mô phỏng:

- Consumer dừng sau khi nhận thông điệp nhưng trước khi ghi nhận xử lý.
- Dịch vụ phụ thuộc timeout sau khi đã thực hiện hành động.
- Broker tạm thời không sẵn sàng.
- Process khởi động lại trong khi workflow đang chờ.
- Một bước bù trừ thất bại và cần retry.
- Dead-letter message cần được điều tra hoặc phát lại.

Expected result phải nêu trạng thái workflow, số lần tác dụng phụ, điều kiện retry và cách xác định quy trình đã hoàn tất hoặc cần can thiệp.

## 10. Ví dụ xuyên suốt: đặt hàng, thanh toán, kho và vận chuyển

Giả sử một quy trình bán hàng có các quy tắc đã xác nhận:

- Khách hàng đã xác thực và có quyền tạo đơn.
- Sản phẩm đang bán và tồn kho đủ.
- Khi tạo đơn, hệ thống giữ số lượng hàng cần thiết và tạo đơn ở **PENDING_PAYMENT**.
- Khi nhận xác nhận thanh toán hợp lệ, đơn chuyển sang **CONFIRMED**.
- Nhân viên kho được phân công mới có thể xác nhận lấy hàng và bàn giao.
- Shipping service tạo vận đơn sau khi nhận yêu cầu hợp lệ.
- Notification service gửi thông báo khi có trạng thái cần thông báo.
- Sự kiện lặp không được tạo giao dịch hoặc tác dụng phụ nghiệp vụ trùng.

Các quy tắc trên là giả định minh họa. Trước khi dùng trong dự án, cần đối chiếu trạng thái, quyền, thời hạn và hợp đồng tích hợp thực tế.

### 10.1. Kịch bản thành công

**Mục tiêu:** một khách hàng tạo và thanh toán đơn; kho xử lý đơn; hệ thống vận chuyển tạo vận đơn và khách hàng nhận thông báo phù hợp.

**Tiền điều kiện**

- Khách hàng **CUS-01** đang hoạt động, thuộc tenant A và có quyền đặt hàng.
- Nhân viên kho **WH-01** được phân công kho **WAREHOUSE-01**.
- Sản phẩm **SKU-01** đang bán và kho có 10 đơn vị khả dụng.
- Địa chỉ giao hàng thuộc **CUS-01** và phục vụ bởi **WAREHOUSE-01**.
- Payment provider sandbox, message broker và shipping provider sandbox sẵn sàng.
- Các feature flag liên quan được bật và cấu hình tiền tệ đúng.

**Các bước và kết quả mong đợi**

| Bước | Tác nhân | Hành động | Kết quả cần xác minh |
|---|---|---|---|
| 1 | CUS-01 | Tạo đơn với 2 sản phẩm SKU-01 | Một đơn được tạo ở PENDING_PAYMENT |
| 2 | Order service | Gửi yêu cầu giữ hàng | Có một reservation cho đúng 2 đơn vị |
| 3 | CUS-01 | Thanh toán qua phương thức được hỗ trợ | Payment provider nhận đúng số tiền và tham chiếu đơn |
| 4 | Payment provider | Gửi callback thành công hợp lệ | Payment service ghi nhận đúng giao dịch |
| 5 | Order service | Xử lý PaymentSucceeded | Đơn chuyển sang CONFIRMED đúng một lần |
| 6 | WH-01 | Mở danh sách đơn được phân công | Chỉ thấy đơn trong phạm vi kho được cấp quyền |
| 7 | WH-01 | Xác nhận lấy hàng và bàn giao | Đơn chuyển trạng thái theo quy trình; có thông tin bàn giao |
| 8 | Shipping service | Tạo vận đơn | Có một shipment tham chiếu đúng orderId |
| 9 | Notification service | Gửi thông báo theo sự kiện | Thông báo gắn đúng khách hàng, đơn và trạng thái |

Sau khi hoàn tất, cần kiểm tra nguồn dữ liệu có thẩm quyền: Order service có trạng thái cuối phù hợp, Payment service có một giao dịch, Inventory service có reservation hoặc trạng thái xuất kho tương ứng, Shipping service có một vận đơn và Notification service có bản ghi gửi theo chính sách.

### 10.2. Kịch bản quyền bị từ chối

**Mục tiêu:** bảo đảm nhân viên kho chỉ thao tác trên đơn thuộc phạm vi được phân công.

- Chuẩn bị **WH-01** được phân công **WAREHOUSE-01**.
- Chuẩn bị một đơn thuộc **WAREHOUSE-02**.
- Nhân viên **WH-01** gọi API xác nhận lấy hàng cho đơn thuộc kho khác.
- API từ chối theo hợp đồng phân quyền.
- Trạng thái đơn không thay đổi.
- Không tạo reservation, shipment hoặc sự kiện bàn giao mới.
- Audit log ghi nhận lần truy cập bị từ chối theo chính sách.

Test cần gọi API trực tiếp với danh tính của **WH-01**, không chỉ kiểm tra giao diện có ẩn nút thao tác hay không.

### 10.3. Kịch bản thanh toán callback lặp

**Mục tiêu:** xác minh xử lý idempotent khi provider gửi lại cùng sự kiện.

1. Tạo đơn **ORDER-01** ở **PENDING_PAYMENT**.
2. Gửi callback thanh toán thành công với event ID **PAY-EVT-01**.
3. Xác minh đơn chuyển sang **CONFIRMED** và giao dịch được ghi một lần.
4. Gửi lại đúng payload và event ID **PAY-EVT-01**.
5. Xác minh không tạo giao dịch thứ hai, không phát thêm sự kiện xác nhận trùng và không gửi thông báo trùng nếu chính sách yêu cầu deduplicate.
6. Đọc lại trạng thái, ledger, event log và notification record.

Nếu callback cùng transaction reference nhưng event ID khác, cần test riêng theo quy tắc chống trùng giao dịch.

### 10.4. Kịch bản dịch vụ vận chuyển tạm thời lỗi

**Mục tiêu:** xác minh đơn đã xác nhận vẫn giữ trạng thái hợp lệ khi Shipping service chưa sẵn sàng.

- Đơn đã ở **CONFIRMED** và kho đã hoàn tất bước chuẩn bị.
- Shipping service trả timeout hoặc không sẵn sàng.
- Hệ thống lưu yêu cầu tạo vận đơn để retry hoặc xử lý theo chính sách.
- Đơn không bị chuyển sang trạng thái giao thành công khi chưa có vận đơn hợp lệ.
- Không tạo nhiều vận đơn khi retry.
- Sau khi Shipping service phục hồi, quy trình hoàn tất trong thời hạn đã định.
- Khách hàng chỉ nhận thông báo phản ánh trạng thái thực tế.

Không tự đặt thời gian retry hoặc trạng thái trung gian. Các giá trị đó cần lấy từ hợp đồng hoặc cấu hình được phê duyệt.

## 11. Tạo ma trận kịch bản và truy vết

Một ma trận giúp nhìn rõ tác nhân, hệ thống, quy tắc và bằng chứng. Có thể bắt đầu từ các mục tiêu nghiệp vụ rồi bổ sung test case theo luồng và rủi ro.

| Scenario ID | Mục tiêu | Tác nhân chính | Hệ thống liên quan | Kết quả chính |
|---|---|---|---|---|
| SC-ORD-01 | Đặt và thanh toán đơn thành công | Khách hàng | Order, Inventory, Payment, Broker | Đơn xác nhận, giao dịch và reservation đúng |
| SC-ORD-02 | Kho chỉ xử lý đơn được phân công | Nhân viên kho | Identity, Order, Inventory | Đúng quyền và phạm vi dữ liệu |
| SC-ORD-03 | Callback thanh toán lặp | Payment provider | Payment, Order, Broker | Xử lý idempotent |
| SC-ORD-04 | Shipping service tạm ngừng | Order service / Shipping | Order, Broker, Shipping | Retry và phục hồi không tạo trùng |
| SC-ORD-05 | Hai khách hàng tranh chấp đơn vị tồn kho cuối | Hai khách hàng | Order, Inventory | Chỉ một reservation thành công |
| SC-ORD-06 | Hủy đơn đồng thời với callback thanh toán | Khách hàng / Payment provider | Order, Payment, Inventory | Trạng thái và giao dịch nhất quán |

Mỗi Scenario ID có thể được tách thành nhiều Test Case ID. Ví dụ SC-ORD-01 có test cho luồng thành công, dữ liệu biên, quyền, lỗi phụ thuộc và tác dụng phụ. Cần giữ liên kết hai chiều giữa yêu cầu, kịch bản, test case, defect và bằng chứng thực thi.

### 11.1. Ma trận tác nhân và hành động

| Hành động | Khách hàng | Nhân viên kho | Payment provider | Shipping service |
|---|---|---|---|---|
| Tạo đơn | Được phép | Không | Không | Không |
| Xác nhận thanh toán | Không trực tiếp | Không | Gửi kết quả giao dịch | Không |
| Xác nhận lấy hàng | Không | Được phép theo phân công | Không | Không |
| Tạo vận đơn | Không | Theo quy trình kho | Không | Được phép theo hợp đồng |
| Cập nhật giao hàng | Theo dõi | Không | Không | Gửi trạng thái vận chuyển |
| Xem dữ liệu giao dịch | Theo phạm vi của mình | Không | Dữ liệu giao dịch của provider | Không |

Ma trận này giúp nhận diện hành động cần kiểm tra quyền và hành động chỉ một hệ thống có thẩm quyền thực hiện.

### 11.2. Truy vết từ yêu cầu đến bằng chứng

Ví dụ:

| Requirement ID | Scenario ID | Test Case ID | Bằng chứng |
|---|---|---|---|
| BR-ORD-01: Chỉ tạo đơn khi dữ liệu hợp lệ | SC-ORD-01 | TC-ORD-01 | Order API, bản ghi đơn |
| BR-PAY-02: Giao dịch chỉ ghi nhận một lần | SC-ORD-03 | TC-PAY-03 | Payment ledger, event log |
| BR-WH-04: Nhân viên chỉ xử lý đơn được phân công | SC-ORD-02 | TC-WH-02 | API response, trạng thái, audit log |
| BR-SHIP-03: Retry không tạo vận đơn trùng | SC-ORD-04 | TC-SHIP-04 | Shipment records, retry log |

Khi một yêu cầu thay đổi, có thể xác định những kịch bản và test case bị ảnh hưởng. Khi defect xuất hiện ở một dịch vụ, ma trận giúp tìm các luồng xuyên hệ thống cần chạy hồi quy.

## 12. Phân biệt kết quả nghiệp vụ với kết quả kỹ thuật

Trong kịch bản phối hợp, một request có thể được tiếp nhận thành công về mặt kỹ thuật nhưng chưa hoàn tất nghiệp vụ.

Ví dụ, broker xác nhận đã nhận thông điệp **OrderConfirmed** không có nghĩa Shipping service đã tạo vận đơn. Tương tự, Payment provider trả phản hồi đã tiếp nhận giao dịch không có nghĩa giao dịch đã thanh toán thành công.

Cần phân biệt:

| Kết quả | Ý nghĩa | Bằng chứng |
|---|---|---|
| Request accepted | Thành phần nhận đã tiếp nhận yêu cầu | HTTP response hoặc acknowledgement |
| Message published | Sự kiện đã được ghi hoặc chuyển vào broker theo hợp đồng | Broker/event log |
| Message consumed | Consumer đã nhận thông điệp | Consumer log hoặc processing record |
| Business operation completed | Hành động nghiệp vụ đã hoàn tất | Trạng thái và dữ liệu có thẩm quyền |
| Side effect completed | Tác dụng phụ đã hoàn tất | Reservation, shipment, notification hoặc ledger |

Expected result cần xác định test đang chờ mức nào. Nếu mục tiêu là xác minh đơn được tạo, không cần chờ thông báo email hoàn tất trừ khi đó là một phần của yêu cầu. Nếu mục tiêu là toàn bộ quy trình giao hàng, cần kiểm tra cả trạng thái cuối của vận chuyển.

## 13. Những lỗi thường gặp khi thiết kế kịch bản phối hợp

| Lỗi thường gặp | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra từng API riêng lẻ | Bỏ sót lỗi giữa các bước và hệ thống | Tạo test xuyên suốt theo mục tiêu nghiệp vụ |
| Không xác định vai trò và phạm vi dữ liệu | Bỏ sót lỗi phân quyền hoặc truy cập chéo | Dùng ma trận vai trò, tài nguyên và hành động |
| Chỉ kiểm tra giao diện | API có thể vẫn cho phép thao tác trái quyền | Gọi API với danh tính và quyền thực tế |
| Không xác định nguồn dữ liệu có thẩm quyền | Đọc nhầm bản sao hoặc cache và kết luận sai | Ghi source of truth cho từng dữ liệu |
| Giả định mọi xử lý là đồng bộ | Test timeout hoặc đánh dấu fail quá sớm | Xác định điểm bất đồng bộ, timeout và điều kiện hội tụ |
| Không kiểm tra sự kiện lặp | Có thể tạo giao dịch hoặc thông báo trùng | Kiểm tra event ID, idempotency và tác dụng phụ |
| Không kiểm tra cập nhật đồng thời | Bỏ sót race condition và mất dữ liệu | Thiết kế kịch bản cạnh tranh với tiền điều kiện xác định |
| Không kiểm tra lỗi một phần | Dữ liệu có thể dở dang giữa các hệ thống | Xác minh rollback, compensation, retry và recovery |
| Coi acknowledgement là hoàn tất nghiệp vụ | Kết luận sai khi consumer chưa xử lý | Kiểm tra trạng thái nghiệp vụ và nguồn dữ liệu đích |
| Dùng dữ liệu chung cho nhiều test | Kết quả phụ thuộc thứ tự chạy | Cô lập dữ liệu theo test hoặc run |
| Không lưu correlation ID | Khó truy vết một luồng qua nhiều dịch vụ | Ghi correlation ID, event ID và các ID đối tượng |
| Không xác định thời hạn hoàn tất | Test bất đồng bộ không ổn định | Dùng SLA/timeout đã xác nhận và cơ chế polling |

## 14. Mẫu test case cho kịch bản nhiều tác nhân hoặc hệ thống

Có thể dùng mẫu sau trong công cụ quản lý test:

| Trường | Nội dung cần ghi |
|---|---|
| Scenario ID / Title | Mã và mục tiêu nghiệp vụ |
| Requirement IDs | Yêu cầu và tiêu chí chấp nhận liên quan |
| Actors / Roles | Người dùng, vai trò và quyền |
| Systems / Services | Các hệ thống tham gia và trách nhiệm |
| Trust boundaries | Ranh giới xác thực, tenant và trao đổi dữ liệu |
| Preconditions | Trạng thái và điều kiện ban đầu |
| Test data | Data ID, quan hệ, trạng thái và dữ liệu lịch sử |
| Configuration | Endpoint, feature flag, timeout, locale và cấu hình nghiệp vụ |
| Steps / Sequence | Hành động theo thứ tự và tác nhân thực hiện |
| Events / Contracts | API, event, payload, schema và correlation ID |
| Expected results | Phản hồi, trạng thái, dữ liệu và tác dụng phụ |
| Invariants | Điều kiện phải luôn đúng |
| Failure / Recovery | Lỗi, retry, compensation và điều kiện phục hồi |
| Verification sources | API, database, broker, audit log, provider sandbox |
| Cleanup | Dọn dữ liệu và khôi phục tài nguyên |
| Execution evidence | Run ID, thời gian, phiên bản, log và kết quả |

Ví dụ ghi rút gọn:

~~~text
SC-ORD-03 - Callback thanh toán lặp không tạo giao dịch trùng

Actors:
- Payment provider sandbox
- Payment service
- Order service

Preconditions:
- ORDER-01 ở PENDING_PAYMENT.
- Payment transaction PAY-01 được liên kết với ORDER-01.
- Broker và consumer đang sẵn sàng.

Steps:
1. Gửi PaymentSucceeded với eventId EVT-100.
2. Chờ Payment service và Order service xử lý.
3. Gửi lại cùng eventId EVT-100.
4. Đọc lại payment ledger, order state và event log.

Expected:
- Có đúng một giao dịch thanh toán thành công.
- Đơn ở CONFIRMED.
- Không phát sinh tác dụng phụ xác nhận trùng.
- Các bản ghi có cùng orderId và correlationId.
~~~

Mẫu rút gọn chỉ là điểm bắt đầu. Test thực tế cần bổ sung payload, mã phản hồi, timeout và nguồn xác minh theo hợp đồng.

## 15. Checklist rà soát trước khi thực thi

**Tác nhân và quyền**
- Đã xác định mọi người dùng, vai trò và hệ thống tham gia chưa?
- Mỗi hành động có chủ thể và quyền cụ thể không?
- Đã kiểm tra truy cập chéo người dùng, tenant hoặc phạm vi phân công chưa?
- Nguồn dữ liệu có thẩm quyền của từng thông tin đã rõ chưa?

**Luồng và hợp đồng**
- Mục tiêu nghiệp vụ và điểm bắt đầu/kết thúc đã rõ chưa?
- Thứ tự hành động, trigger, guard và trạng thái đã được mô tả chưa?
- API và event có schema, phiên bản, identity và correlation ID không?
- Đã phân biệt xử lý đồng bộ và bất đồng bộ chưa?

**Dữ liệu và tính nhất quán**
- Dữ liệu giữa các tác nhân có quan hệ nhất quán không?
- Bất biến nghiệp vụ và thời hạn hội tụ đã xác định chưa?
- Có kiểm tra trạng thái, tác dụng phụ và dữ liệu ở đúng nguồn không?
- Dữ liệu test có được cô lập và dọn dẹp không?

**Lỗi và phục hồi**
- Có kịch bản timeout, lỗi phụ thuộc, sự kiện lặp và sai thứ tự không?
- Có kiểm tra cập nhật đồng thời hoặc tranh chấp dữ liệu khi cần không?
- Retry, idempotency, rollback hoặc compensation đã được định nghĩa chưa?
- Kết quả nghiệp vụ cuối cùng có thể quan sát và tái tạo không?

**Truy vết**
- Scenario ID và Test Case ID có liên kết với Requirement ID không?
- Có nguồn bằng chứng cho từng bước xuyên hệ thống không?
- Correlation ID, event ID và phiên bản môi trường được lưu chưa?
- Test bị blocked do dependency có được phân biệt với product failure không?

## 16. Kết luận

Kịch bản nhiều người dùng hoặc nhiều hệ thống phối hợp kiểm tra một mục tiêu nghiệp vụ xuyên qua các vai trò, dịch vụ và ranh giới dữ liệu. Để thiết kế tốt, cần nhận diện tác nhân, quyền, trách nhiệm, nguồn dữ liệu có thẩm quyền, hợp đồng trao đổi và chuỗi hành động. Test phải xác minh kết quả tại từng mốc quan trọng cùng trạng thái cuối, bất biến dữ liệu và tác dụng phụ.

Với hệ thống phân tán, cần phân biệt acknowledgement kỹ thuật với hoàn tất nghiệp vụ; xác định xử lý đồng bộ, bất đồng bộ và thời hạn hội tụ; kiểm tra sự kiện lặp, tranh chấp đồng thời, lỗi một phần và hành động bù trừ. Khi kịch bản có mã ổn định, dữ liệu tái tạo được và bằng chứng liên kết xuyên hệ thống, nhóm có thể đánh giá đúng chất lượng quy trình đầu cuối và truy vết lỗi đến tác nhân hoặc thành phần liên quan.
