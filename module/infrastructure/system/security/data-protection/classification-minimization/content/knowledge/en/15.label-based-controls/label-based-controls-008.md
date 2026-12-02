# Masking policy theo label

Trong chương **Kiểm soát theo label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **masking policy theo label** là cơ chế dùng nhãn phân loại dữ liệu để lựa chọn, áp dụng và kiểm chứng cách **che bớt hoặc thay thế giá trị thông tin** trước khi dữ liệu được hiển thị, trả qua API, xuất báo cáo, chuyển cho đối tác hoặc đưa vào môi trường khác. Mục tiêu là người hoặc hệ thống chỉ nhìn thấy **phần thông tin cần cho nhiệm vụ đã được cho phép**, trong khi dữ liệu gốc được bảo vệ theo mức tác động và nghĩa vụ áp dụng.

Ví dụ, bộ phận hỗ trợ có thể cần xác minh bốn số cuối của số điện thoại nhưng không cần xem toàn bộ số; đối tác giao vận có thể cần địa chỉ và số liên lạc của **đúng vận đơn được phân công**, nhưng không được truy cập tất cả hồ sơ khách hàng; báo cáo phân tích thường chỉ cần số liệu tổng hợp; còn hệ thống log không nên nhận nguyên payload chỉ để ghi nhận lỗi.

**Masking policy không phải công thức “Confidential = che bốn ký tự”.** Nhãn cho biết dữ liệu cần bảo vệ ra sao, còn phép biến đổi cụ thể phụ thuộc **loại trường, ngữ cảnh, danh tính/role, mục đích, phạm vi bản ghi, nơi nhận, hậu quả và các quy tắc bắt buộc**. Dữ liệu nhạy cảm có thể được xem đầy đủ bởi một vai trò được phép để hoàn thành công việc; ngược lại, dữ liệu có nhãn Internal cũng có thể cần ẩn khỏi người không có nhiệm vụ.

> **Nguyên tắc trọng tâm:** **Chỉ xuất đúng dữ liệu cần thiết**, áp masking tại ranh giới được kiểm soát trước khi dữ liệu tới bên không cần xem bản gốc. Không dùng masking thay cho phân quyền, giới hạn mục đích, retention, xóa dữ liệu hoặc đánh giá điều kiện xử lý hợp pháp.

Bài viết này là hướng dẫn kỹ thuật và quản trị tự chứa; các mức nhãn và quy tắc được nêu là **ví dụ để học thiết kế**, không tự động trở thành chính sách bắt buộc của mọi tổ chức.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **masking policy theo label** và phân biệt nó với redaction, tokenization, pseudonymization, encryption và anonymization.
2. Xác định dữ liệu ở cấp field, record, dataset hoặc tài liệu cần bảo vệ dựa trên mức C/I/A và các tag nghĩa vụ.
3. Xây dựng ma trận **label × role × purpose × action × data field × recipient/channel**.
4. Thiết kế cơ chế deny-by-default hoặc kiểm soát an toàn khi thiếu nhãn, quyền hay policy.
5. Thực hiện **server-side dynamic masking** và giới hạn field/row ngay tại API hoặc tầng dữ liệu thích hợp.
6. Phân biệt masking động ở thời điểm truy cập với biến đổi tĩnh để tạo bản dữ liệu test hoặc báo cáo.
7. Xác định điểm cần masking tại UI, API, export, email, message broker, ETL, BI, log và nhà cung cấp.
8. Xử lý label inheritance, dữ liệu dẫn xuất, tập lớn, dữ liệu có khả năng liên kết và yêu cầu hạ nhãn.
9. Kết hợp masking với retention, yêu cầu xóa, log, backup và dữ liệu kiểm thử.
10. Xây policy-as-code, audit, kiểm thử bảo mật và quy trình thay đổi có người chịu trách nhiệm.

## 2. Masking policy theo label giải quyết vấn đề nào?

Gắn nhãn dữ liệu giúp tổ chức nhận diện mức cần bảo vệ, nhưng **nhãn tự nó không ngăn thông tin được đọc**. Giả sử database khách hàng có nhãn Confidential; một màn hình hỗ trợ dùng câu truy vấn trả cả địa chỉ, số điện thoại, email, ngày sinh và lịch sử mua cho mọi nhân viên có đăng nhập. Giao diện chỉ hiển thị một số trường nhưng API response vẫn chứa tất cả: hệ thống đã **gắn nhãn mà chưa kiểm soát lượng dữ liệu được chia sẻ**.

Masking policy chuyển metadata thành hành vi có thể kiểm thử:

- Vai trò nào được nhận bản rõ của từng trường?
- Với mục đích nào và phạm vi bản ghi nào?
- Trường nào được bỏ hoàn toàn thay vì chỉ che?
- Khi nào trả giá trị đã che một phần, thay mã tham chiếu hoặc tổng hợp?
- Cần log hành động xem dữ liệu gốc hay không?
- Kết quả che có được lưu lại hoặc chia sẻ tiếp dưới nhãn nào?
- Có thành phần nào vẫn nhận dữ liệu gốc ngoài UI?
- Nếu policy không đọc được hoặc metadata bị thiếu, hành động nào an toàn?

**Một quyết định policy đúng** cần đồng thời giới hạn cả **ai được xem, xem bản ghi nào, trường gì, ở mức chi tiết nào, trong thời gian nào và để làm gì**.

### 2.1. Không đánh đồng mức nhãn với kỹ thuật che

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Classification label | Hậu quả và hạn chế xử lý của dữ liệu ở mức nào? | Internal, Confidential, Restricted |
| C/I/A impact | Mất bí mật, toàn vẹn hoặc sẵn sàng gây hại ra sao? | C cao, I vừa, A thấp |
| Obligation tags | Có luật, hợp đồng hoặc yêu cầu ngành nào áp dụng? | Dữ liệu cá nhân theo luật phù hợp |
| Authorization | Chủ thể được làm hành động nào trên đối tượng nào? | Hỗ trợ chỉ xem đơn trong queue của mình |
| Purpose limitation | Dữ liệu được dùng cho nhiệm vụ gì? | Xác minh giao nhận, không dùng cho marketing |
| Minimization | Có cần truyền hay lưu trường đó không? | Không gửi ngày sinh trong yêu cầu giao hàng |
| Masking | Trường vẫn cần xuất nhưng chỉ xuất một phần/giá trị thay thế? | ******4567 |
| Redaction | Có thể loại bỏ giá trị khỏi đầu ra không? | Không có trường address trong báo cáo |
| Retention/deletion | Giữ vì sao, bao lâu, xóa nơi nào? | Xóa file export khi hết mục đích |

Một quy tắc che giá trị chỉ xử lý **một phần** trong chuỗi kiểm soát. Nếu người không có quyền vẫn gọi endpoint khác để lấy bản gốc, masking ở màn hình không có giá trị ngăn tiết lộ.

## 3. Các kiểu masking và biến đổi thường gặp

### 3.1. Dynamic data masking

**Dynamic masking** là biến đổi đầu ra ở thời điểm đọc/truy xuất, thường dựa trên ngữ cảnh người gọi. Dữ liệu gốc có thể vẫn nằm trong database nhưng người không cần biết chỉ nhận giá trị bị che.

Ví dụ giả lập:

~~~text
Nguồn nội bộ được bảo vệ:
  recipient_phone = 0901234567

Nhân viên hỗ trợ thông thường:
  recipient_phone = ******4567

Nhân viên được giao gọi khách, có quyền hợp lệ:
  recipient_phone = 0901234567

Báo cáo doanh số:
  recipient_phone = (field omitted)
~~~

Điểm quan trọng: **role đặc quyền không đủ** nếu không giới hạn bản ghi theo công việc, purpose, tenant và thời điểm. Nên tránh quyền xem bản gốc cho mọi khách hàng chỉ vì người dùng thuộc một nhóm hỗ trợ.

### 3.2. Static data masking

**Static masking** biến đổi một tập dữ liệu để tạo **bản sao đã được xử lý** trước khi sử dụng, thường áp dụng cho dev/test, training, demo hoặc môi trường phân tích có mục đích rõ.

Ví dụ, tạo dữ liệu test với tên, số điện thoại và địa chỉ **hư cấu**, nhưng giữ quan hệ đơn–khách hàng và các trường nghiệp vụ cần kiểm thử.

Không dùng thuật ngữ “static masked” như bảo đảm mọi bản sao đều vô danh. Cần kiểm tra khả năng liên kết giữa bản test và dữ liệu gốc, các trường phụ, khóa ánh xạ, logs, snapshot và phương pháp sinh dữ liệu.

### 3.3. Các phép biến đổi có liên quan

| Kỹ thuật | Mục tiêu | Giới hạn quan trọng |
|---|---|---|
| Masking từng phần | Cho thấy một dấu hiệu đủ để xác minh | Phần còn lộ có thể kết hợp để nhận diện |
| Full masking | Không hiển thị giá trị, vẫn báo trường có tồn tại | Việc tồn tại hoặc độ dài có thể vẫn tiết lộ thông tin |
| Null/omit field | Không trả trường không cần | An toàn hơn chỉ gửi giá trị có thể giải đoán |
| Redaction | Loại bỏ nội dung nhạy cảm khỏi bản phát hành | Phải loại bỏ cả text layer, comment, metadata liên quan |
| Tokenization | Thay bằng token ánh xạ tới giá trị gốc | Kho ánh xạ và khả năng giải token cần bảo vệ |
| Pseudonymization | Giảm liên kết trực tiếp với danh tính | Có thể vẫn nhận diện qua bảng ánh xạ/dữ liệu phụ |
| Aggregation | Chỉ trả thông tin nhóm/tổng hợp | Nhóm nhỏ và truy vấn lặp có thể suy ngược |
| Encryption | Bảo vệ dữ liệu bằng khóa khi lưu/truyền | Người có quyền giải mã vẫn thấy bản rõ |
| Anonymization có kiểm chứng | Giảm khả năng nhận diện đến mức đáp ứng tiêu chí áp dụng | Không thể suy ra từ thao tác thay tên hay hash đơn lẻ |

**Masking trên UI không đồng nghĩa dữ liệu đã bị xóa khỏi API, log hay database.** Khi nói “đã masked”, phải chỉ rõ **đối tượng đầu ra, phạm vi, cách kiểm tra và chỗ bản gốc vẫn tồn tại**.

## 4. Thiết kế theo hai trục: nhãn và ngữ cảnh

Một policy không nên được quyết định chỉ bằng nhãn dữ liệu. Có thể biểu diễn ở mức khái niệm:

~~~text
Output policy =
    classification label + field sensitivity
  + verified C/I/A impact + applicable obligations
  + identity/role + purpose + record scope
  + requested action + recipient/channel
  + environment + policy version
~~~

Đây là **biểu thức mô tả đầu vào quyết định**, không phải phép cộng số học.

### 4.1. Trục nhãn tác động

Một thang minh họa:

| Nhãn | Ý nghĩa | Hướng xử lý thường gặp |
|---|---|---|
| Public | Được công bố theo phạm vi đã phê duyệt | Không nhất thiết che khi đọc công khai; vẫn bảo vệ tính toàn vẹn |
| Internal | Chỉ phục vụ hoạt động nội bộ | Giới hạn người nhận; masking khi vai trò không cần trường |
| Confidential | Tiết lộ có thể gây tác động đáng kể | Least privilege, scope theo mục đích, masked-by-default cho người không cần bản gốc |
| Restricted | Hậu quả rất nghiêm trọng theo rubric | Ưu tiên không xuất; chỉ bản gốc trong workflow chặt, phê duyệt/audit phù hợp |

Không phải mọi dữ liệu Public đều được phép sửa công khai. Nhãn chủ yếu phản ánh giới hạn bí mật; **Integrity và Availability phải được kiểm soát riêng**.

### 4.2. Trục ngữ cảnh thực thi

| Ngữ cảnh | Thông tin hệ thống cần kiểm tra |
|---|---|
| Principal identity | Người dùng hoặc service account xác thực, danh tính chính thức |
| Role | Vai trò nghiệp vụ hiện hành; không lấy từ tham số client |
| Purpose | Nhiệm vụ đã được định nghĩa và kiểm chứng |
| Action | View, search, export, email, download, bulk query, restore |
| Record scope | Tenant, đơn/khách được phân công, mối quan hệ dữ liệu |
| Recipient | Cá nhân, đối tác, service, danh sách phân phối và bên nhận cuối |
| Channel | UI, REST API, batch export, webhook, message broker, file, email |
| Environment | Production, staging, test, BI, log, archive |
| Applicable obligation | Điều kiện pháp luật, hợp đồng, dữ liệu ngành cần xét theo phạm vi |
| Time/approval | Phiên làm việc, phê duyệt ngoại lệ có thời hạn, trạng thái policy |

**Nhãn cao không tự cấm mọi hoạt động hợp lệ; nhãn thấp không tự cấp quyền sử dụng khác mục đích.** Quyết định phải dựa trên tổ hợp thuộc tính.

## 5. Đơn vị phân loại và đơn vị thực thi masking

Nhãn có thể được gắn tại field, bảng, file hoặc toàn hệ thống, nhưng masking thường phải quyết định ở **mức trường và bản ghi**.

| Cấp | Ví dụ | Cách áp dụng |
|---|---|---|
| Field | customer_phone | Che hoặc bỏ giá trị theo role/purpose |
| Record | Một đơn có nhiều thông tin | Chỉ trả đơn được phân công |
| Dataset | Kho hàng triệu khách hàng | Chặn mass export ngoài quyền và mục đích |
| View/API schema | Hồ sơ hỗ trợ đã giảm trường | Output schema chỉ gồm trường được duyệt |
| File | Báo cáo XLSX có nhiều sheet | Kiểm tra mọi sheet, metadata và phần ẩn |
| Email | Body, quoted history, attachment | Kiểm tra toàn bộ nội dung có thể gửi đi |
| Event | JSON payload trên topic | Publish chỉ trường consumer cần |
| Log | Request ID, exception, trace | Lọc payload và bí mật trước khi ghi |
| Backup | Snapshot có nhiều dataset | Bảo vệ bản gốc ở kho backup, không nhầm với masking UI |

### 5.1. Field-level label không thể bỏ qua data lineage

Một field tên **customer_ref** có thể chỉ là mã trong hệ thống A nhưng được ánh xạ trực tiếp tới danh tính tại hệ thống B. Nếu B có quyền tra mã, che tên nhưng để lại customer_ref đôi khi không giảm nguy cơ nhận diện.

Cần xét **khả năng liên kết, tổ hợp trường, dữ liệu phụ và quyền thực tế của người nhận**.

### 5.2. Nhãn container và nhãn nội dung

Một bucket Restricted có thể chứa file đã được phê duyệt Public, nhưng nơi chứa vẫn có quyền chặt. Ngược lại, một file Confidential đặt trong folder Internal không tự hạ nhãn. Masking policy phải kiểm tra **mức bảo vệ ở đích** và không lấy độ tin cậy từ tên thư mục.

## 6. Policy matrix: ai được thấy gì?

Giả sử hệ thống giao hàng có những vai trò:

- **Customer support:** xác nhận đúng hồ sơ và hỗ trợ xử lý lỗi.
- **Assigned delivery operator:** cần liên hệ, đến đúng địa chỉ của vận đơn được giao.
- **Business analyst:** xem báo cáo hiệu suất, không cần thông tin liên hệ.
- **Finance reconciliation:** đối soát đơn, số tiền, chứng từ cần thiết.
- **Security auditor:** kiểm tra sự kiện và quyền, thông thường không cần toàn bộ payload.
- **System admin:** quản lý hạ tầng, không mặc nhiên được xem mọi dữ liệu nghiệp vụ.

Ma trận **minh họa, không phải chính sách cố định**:

| Trường | Nhãn gợi ý | Support | Giao vận được phân công | Analyst | Audit |
|---|---|---|---|---|---|
| order_ref | Có thể liên kết, cần đánh giá | Đúng đơn | Đúng đơn | ID giả/tổng hợp nếu đủ | Mã tham chiếu |
| recipient_name | Confidential candidate | Theo nhiệm vụ | Bản gốc nếu thực sự cần | Không trả | Không trả thông thường |
| recipient_phone | Confidential candidate | Che phần lớn; quyền nâng khi cần gọi | Bản gốc cho đơn được giao | Không trả | Không trả |
| shipping_address | Confidential candidate | Ẩn phần không cần hoặc xem khi có tác vụ | Bản gốc của đơn được giao | Tổng hợp vùng đã kiểm tra suy ngược | Không trả |
| order_total | Tùy impact | Theo nghiệp vụ | Không trả nếu không cần | Tổng hợp | Theo phạm vi điều tra |
| payment_token | Restricted candidate | Không trả | Không trả | Không trả | Không trả bản gốc |
| audit_event_ref | Internal hoặc nhãn riêng | Hạn chế | Không trả | Tổng hợp | Mã tham chiếu theo quyền |

**Ma trận phải có điều kiện theo từng bản ghi.** Một giao vận được phép xem thông tin của đơn được phân công không đương nhiên có quyền truy cập địa chỉ của tất cả khách.

### 6.1. Cấp đặc quyền tạm thời để xem bản gốc

Một workflow có thể cho nhân viên hỗ trợ xem số đầy đủ khi cần liên hệ khách và có lý do hợp lệ. Thiết kế nên bao gồm:

1. Danh tính được xác thực, kiểm tra quyền theo role.
2. Ticket hoặc nhiệm vụ hiện hành liên quan đến **đúng hồ sơ**.
3. Mục đích được phê duyệt và thời gian cần truy cập.
4. Chỉ mở trường cần thiết, không mở cả dataset.
5. Ghi audit tối thiểu về việc xem dữ liệu không che.
6. Hết tác vụ thì trở về trạng thái masked-by-default.

Không cần đặt một nhãn thấp hơn để cho phép nhân viên xem dữ liệu gốc. Quyền tạm và classification là hai quyết định riêng.

## 7. Quy tắc masking theo loại dữ liệu

Một nhãn Confidential không đủ cho phép **chọn cách che**. Cùng nhãn nhưng số điện thoại, tên, địa chỉ và mã định danh cần phương pháp khác nhau.

| Loại trường | Ví dụ giá trị giả lập | Hành động minh họa | Lưu ý |
|---|---|---|---|
| Số điện thoại | 0901234567 | ******4567 | Bốn số cuối vẫn là thông tin một phần; có thể bị ghép với dữ liệu phụ |
| Email | mai.nguyen@example.test | m***@example.test | Domain có thể vẫn tiết lộ tổ chức; cân nhắc bỏ trường |
| Họ tên | Nguyễn Văn An | N*** V*** A* hoặc bỏ | Chỉ che tên có thể vẫn nhận diện qua địa chỉ/mã |
| Địa chỉ | 12 Đường Mẫu, Quận A | Quận A hoặc không trả | Cấp khu vực có thể vẫn hiếm |
| Ngày sinh | 1988-05-21 | Chỉ xác nhận đủ tuổi / nhóm tuổi | Đừng giữ ngày chính xác nếu mục đích không cần |
| Số tài khoản | Giá trị giả lập | Chỉ đoạn cuối theo policy hoặc token | Không sao chép toàn số vào log |
| Mã hồ sơ | CUST-2048 | Token hạn chế hoặc opaque reference | Mã có thể liên kết trực tiếp với người |
| Số tiền | 250000 | Giữ cho finance; tổng hợp cho analyst | I cao nếu số liệu dùng để ra quyết định |
| Token/secret | secret giả lập | Không xuất; không ghi log | Không “che một phần” rồi vẫn gửi nếu không cần |
| Free text | Ghi chú của khách | Trích ý chính/redact có review | Có thể chứa nhiều loại dữ liệu ngoài schema |
| Ảnh/PDF | Screenshot, chứng từ | Redact thật và kiểm tra nội dung xuất | Lớp che hiển thị có thể không xóa text gốc |

Không tạo một chuỗi masked giả giống giá trị thật để gửi vào hệ thống yêu cầu định dạng chính xác nếu nó có thể bị **ghi vào database như dữ liệu thật**. Kết quả hiển thị và dữ liệu dùng tính toán phải được phân biệt trong schema.

### 7.1. Che một phần không phải vô danh

Một email đã che tên nhưng còn domain, lịch sử giao dịch, thời gian và mã đơn có thể vẫn cho phép nhận diện. **Masking nhằm giảm phơi nhiễm theo nhiệm vụ**, không tự bảo đảm dữ liệu không còn thuộc phạm vi quy định về dữ liệu cá nhân.

### 7.2. Không che một cách phá hỏng nghiệp vụ

Nếu giao vận cần gọi người nhận, trả ******4567 là không đủ cho nhiệm vụ; cách đúng là **giới hạn quyền theo vận đơn và thời gian**, cho phép bản rõ khi thực sự cần và bảo vệ đường truyền, thiết bị, log. Nếu analyst không cần số điện thoại, cách tốt hơn là **bỏ trường hoàn toàn**.

### 7.3. Xử lý null, invalid và dữ liệu phi chuẩn

Masking engine cần có quy tắc khi số điện thoại không đủ chữ số, email không có cấu trúc hợp lệ, ký tự Unicode, tên một từ hoặc dữ liệu đa ngôn ngữ. Không được trả nguyên giá trị chỉ vì hàm masking không nhận ra định dạng.

Ưu tiên xử lý theo kiểu trường đã được định nghĩa và **fail safely** khi không áp được biến đổi. Không dùng chung một regex cho mọi loại mã định danh hoặc mọi quốc gia.

## 8. Tiêu chí ưu tiên: bỏ trường, tổng hợp, che hay trả bản gốc?

Một trình tự thiết kế hữu ích:

1. **Không cần dữ liệu?** Không truy vấn, không thu thập, không trả trường.
2. **Chỉ cần thống kê?** Tổng hợp với kiểm tra khả năng suy ngược.
3. **Chỉ cần xác nhận một đặc tính?** Trả kết quả boolean hoặc trạng thái được duyệt.
4. **Chỉ cần phân biệt hồ sơ?** Trả một mã tham chiếu có giới hạn và quyền phù hợp.
5. **Cần một phần giá trị?** Mask/redact theo loại trường và nhiệm vụ.
6. **Cần bản gốc để hoàn thành tác vụ?** Kiểm tra quyền theo role, purpose, record scope và thời gian; audit phù hợp.
7. **Không xác minh được quyền/mục đích?** Không trả bản rõ; dùng hành vi từ chối hoặc giữ yêu cầu để review.

### 8.1. Ví dụ kiểm tra đủ tuổi

Một ứng dụng cần biết người dùng có đủ điều kiện tuổi theo quy tắc được phê duyệt. Thay vì trả ngày sinh cho mọi hệ thống downstream, có thể trả:

~~~json
{
  "customer_ref": "opaque-reference",
  "age_eligibility_verified": true
}
~~~

Cần bảo đảm **kết quả đủ điều kiện** được tính tại thành phần có thẩm quyền, không cho người dùng tự nhập true. Giá trị boolean cũng có thể là thông tin cá nhân theo ngữ cảnh.

### 8.2. Khi nào masking chỉ là giải pháp thứ hai?

Nếu một hệ thống không cần một cột, **omit** tốt hơn masking. Gửi cả payload rồi che ở frontend làm tăng số nơi chứa dữ liệu gốc. Ngược lại, nếu cần tra cứu xác minh khi khách gọi điện, masking một phần có thể giúp giảm lộ thông tin khi nhân viên mở hàng loạt màn hình.

## 9. Thứ tự ra quyết định và xử lý xung đột

Một policy engine nên có thứ tự xử lý nhất quán và **có thể giải thích**, ví dụ:

1. Xác thực caller và kiểm tra quyền đối với asset/tenant/record.
2. Xác minh purpose, action và recipient/channel được phép.
3. Áp các hạn chế bắt buộc theo nghĩa vụ và chính sách đã được phê duyệt.
4. Tải nhãn/field tags/lineage và kiểm tra metadata còn hiệu lực.
5. Giới hạn số bản ghi, trường, khối lượng và thời gian theo tác vụ.
6. Chọn masking profile theo **field type × label × role/purpose/action**.
7. Thực hiện biến đổi trên server ở ranh giới dữ liệu đi ra.
8. Kiểm tra output schema, debug path, lỗi và serialization.
9. Ghi audit tối thiểu; trả output hoặc từ chối.

### 9.1. Những tình huống xung đột

- Role được phép đọc số điện thoại, nhưng purpose hiện tại là “báo cáo doanh thu”: **không trả số**.
- Label Internal nhưng khách hàng khác tenant: **từ chối bản ghi**, không chỉ mask.
- Label Restricted nhưng có ticket được duyệt cho đúng đơn: có thể cho phép bản gốc trong scope chặt nếu chính sách và nghĩa vụ thực tế cho phép.
- Bảng gốc Confidential, output đã aggregate: phải đánh giá output và quyền riêng, không tự hạ theo tên pipeline.
- Tag hợp đồng cấm chuyển ra đối tác mới: **không giải quyết bằng masking** nếu điều kiện cấm áp cho cả dữ liệu đã biến đổi hoặc chưa đủ bằng chứng.

### 9.2. Deny-by-default và trạng thái unknown

Không thể tìm label, policy, role, scope hoặc tag nghĩa vụ không có nghĩa dữ liệu an toàn. Hành vi mặc định cho truy cập có hậu quả cao nên **không cấp bản rõ**; tùy policy có thể trả lỗi có cấu trúc, đưa vào review hoặc dùng output tối thiểu đã được xác minh.

Không nên gắn PUBLIC cho nội dung chưa quét được hoặc tự đặt fallback “unmask” chỉ vì dịch vụ policy timeout.

## 10. Kiến trúc thực thi masking theo label

~~~mermaid
flowchart TD
    A["Caller: UI / API / export / partner"] --> B["Authentication + tenant & record authorization"]
    B --> C["Purpose, action, recipient and consent/legal constraints"]
    C --> D["Data catalog: labels, field tags, lineage"]
    D --> E["Policy Decision Point: chọn trường & masking profile"]
    F["Approved policy registry + version"] --> E
    E --> G{"Được phép xử lý?"}
    G -->|Không/Unknown| H["Deny / Hold / Review"]
    G -->|Có| I["Policy Enforcement Point: fetch minimum rows/fields"]
    I --> J["Server-side transformation / redaction"]
    J --> K["Validate exact output schema"]
    K --> L["Return approved data"]
    E --> M["Audit metadata and decision ID"]
    L --> N["Downstream labels, storage and retention checks"]
~~~

Kiến trúc khái niệm này phân biệt:

- **PDP (Policy Decision Point):** xác định điều kiện, scope, phép biến đổi được phép.
- **PEP (Policy Enforcement Point):** áp quyết định ở API/database/query/export/broker và không cho đường khác đi vòng.
- **Data catalog/policy registry:** nguồn metadata về nhãn, field category, version và kiểm soát.
- **Audit:** ghi ai, hành động nào, quyết định gì, không mặc định ghi dữ liệu bản rõ.

### 10.1. Enforcement phải nằm đúng ranh giới

Nếu UI tự che giá trị bằng JavaScript sau khi browser nhận toàn bộ JSON, attacker vẫn đọc được dữ liệu nguyên bản từ network response. Server phải giới hạn dữ liệu **trước khi gửi ra ngoài vùng tin cậy**.

Nếu database có cơ chế dynamic masking hoặc view, phải hiểu quyền của những tài khoản được miễn masking, quyền truy vấn trực tiếp và các kênh sao chép khác. Một chính sách ở SQL view không bảo vệ được export trực tiếp từ tài khoản có quyền đọc bảng gốc.

### 10.2. ABAC và RBAC phối hợp

**RBAC** xác định quyền theo vai trò; **ABAC** bổ sung thuộc tính như tenant, purpose, vị trí hợp lệ, loại hành động, người nhận và assignment. Với dữ liệu có thông tin cá nhân, **role-only** thường quá rộng.

Ví dụ customer_support có thể xem masked phone của đơn trong queue được phân công; unmask chỉ khi tồn tại task phù hợp. Một service account cần giới hạn theo API scope và workload identity, không dùng một “admin role” chung.

## 11. Policy-as-code: mẫu YAML minh họa

Đoạn YAML sau mô tả **chính sách đào tạo**, không phải format của hệ thống quản trị hiện hữu và không phải YAML metadata bài học.

~~~yaml
policy_id: LABEL-MASKING-EXAMPLE
version: 1
state: illustrative_not_approved

classification:
  scale: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
  default_for_unknown: review_and_no_raw_release
  keep_cia_separate: true

decision_inputs:
  - verified_subject
  - role
  - purpose
  - action
  - tenant_and_record_scope
  - recipient
  - channel
  - field_category
  - effective_label
  - applicable_obligations
  - asset_version

global_rules:
  require_authenticated_subject: true
  require_documented_purpose: true
  deny_cross_tenant_access: true
  default_fields: deny_unlisted
  allow_client_selected_masking_mode: false
  enforce_on_server: true
  prohibit_raw_secrets_in_output: true
  block_unknown_or_conflicting_high_risk_labels: true
  never_treat_masking_as_deletion: true

profiles:
  customer_support_view:
    conditions:
      role: customer_support
      purpose: handle_assigned_order
      action: view
      record_scope: assigned_orders_only
    fields:
      order_ref: emit
      recipient_phone: mask_keep_last_4
      recipient_name: mask_name
      shipping_address: omit
      order_total: emit_when_needed
      payment_token: omit

  delivery_operator_view:
    conditions:
      role: delivery_operator
      purpose: fulfill_assigned_delivery
      action: view
      record_scope: assigned_deliveries_only
      recipient: verified_delivery_workflow
    fields:
      order_ref: emit
      recipient_name: emit_if_required
      recipient_phone: emit_if_required
      shipping_address: emit_if_required
      payment_token: omit
    extra_controls:
      require_short_lived_access: true
      audit_full_value_access: true

  analytics_summary:
    conditions:
      role: business_analyst
      purpose: approved_aggregate_analysis
      action: report
    fields:
      order_ref: omit
      recipient_phone: omit
      recipient_name: omit
      shipping_address: aggregate_to_approved_region
      order_total: aggregate
      payment_token: omit
    require_inference_risk_review: true

  generic_external_export:
    conditions:
      action: export
      recipient: external
    default: deny_pending_authorized_review

logging:
  include_raw_values: false
  fields:
    - decision_ref
    - asset_ref
    - subject_role
    - purpose_code
    - recipient_category
    - policy_version
    - action
    - outcome

lifecycle:
  retention_source: approved_purpose_specific_policies
  copy_tracking: required
  backup_restore_revalidation: required

review_triggers:
  - source_label_changed
  - field_added_or_schema_changed
  - new_recipient_or_purpose
  - masking_transform_changed
  - access_role_changed
  - obligations_or_retention_changed
~~~

Một sản phẩm thật cần định nghĩa **cấu trúc schema được phép, thứ tự rule, validator, người phê duyệt và hành vi lỗi**. YAML trên không tự bảo đảm thực thi. Đặc biệt, profile cho delivery operator không phải giấy phép xem mọi đơn hay mọi lúc; phải đối chiếu assignment, purpose và thời hạn ở backend.

### 11.1. Vì sao default_fields nên là deny_unlisted?

Nếu API bổ sung trường mới như identity_document hoặc health_note, một policy cho phép mọi trường trừ một danh sách denylist có thể vô tình xuất giá trị mới. **Field allowlist** giúp bắt buộc rà soát trước khi trường mới được chia sẻ.

### 11.2. Policy version

Mỗi response quan trọng và sự kiện audit cần trỏ tới phiên bản policy có hiệu lực. Khi chính sách thay đổi, phải biết các bản export hoặc quyết định trước được tạo dưới quy tắc nào.

## 12. Pseudocode thực thi trên server

~~~text
function getApprovedOrderView(actor, orderId, purpose, channel):
    assert authenticate(actor)
    assert purpose.isRegistered()
    assert channel.isApprovedFor(actor, purpose)

    asset = catalog.loadApprovedAsset("orders.delivery_contact")
    assert asset.labelState == "APPROVED"

    orderScope = authorization.resolveAssignedOrderScope(actor, purpose)
    if not orderScope.contains(orderId):
        return DENY

    obligations = policy.loadApplicableObligations(asset, actor, purpose)
    if obligations.hasUnresolvedBlockingCondition():
        return HOLD_FOR_REVIEW

    decision = maskingPolicy.evaluate({
        actor: actor.verifiedIdentity,
        role: actor.verifiedRole,
        purpose: purpose,
        action: "view",
        channel: channel,
        assetLabel: asset.effectiveLabel,
        fieldTags: asset.fieldTags,
        obligations: obligations,
        recordScope: orderScope,
        policyVersion: maskingPolicy.version
    })

    if not decision.allowed:
        auditMinimal(decision, "DENIED")
        return DENY

    sourceFields = decision.requiredSourceFieldAllowlist()
    record = database.readAuthorizedOrder(
        orderId,
        orderScope,
        sourceFields
    )

    output = {}
    for field in decision.allowedOutputFields():
        output[field] = applyApprovedTransform(
            field,
            record[field],
            decision.fieldRule(field)
        )

    assert output.hasNoUnexpectedFields()
    assert output.containsNoRawSecrets()
    auditMinimal(decision, "ALLOWED")
    return output
~~~

Pseudocode diễn giải luồng; không phải implementation được chứng nhận. Hệ thống thật phải xử lý cache, truy cập bất đồng bộ, đồng thời, lỗi dependency, injection, log của framework, serialization, query pagination, chủ thể ủy quyền và mọi endpoint truy cập dữ liệu thô.

### 12.1. Masking không thay authorization

Nếu người dùng không được xem đơn **ORD-9999**, trả tên và điện thoại đã che của đơn này vẫn có thể tiết lộ **đơn tồn tại** và tình trạng nghiệp vụ. Với bản ghi ngoài scope, trả **DENY** theo chính sách, không trả một hồ sơ đã masked để xem như an toàn.

### 12.2. Policy tránh tin input từ client

Không tin role=admin, purpose=security_review hoặc mask=false do browser gửi. Backend phải xác minh danh tính, quyền, nhiệm vụ và approval từ nguồn tin cậy. Không cho client truyền tên masking profile tùy ý để tự chuyển sang bản rõ.

## 13. Ví dụ API trước và sau masking

Giả sử một đơn có thông tin giả lập:

~~~json
{
  "order_ref": "ORD-2048",
  "recipient_name": "Nguyễn Văn An",
  "recipient_phone": "0901234567",
  "shipping_address": "12 Đường Mẫu, Quận A",
  "order_total": 250000,
  "payment_token": "synthetic-secret-placeholder"
}
~~~

### 13.1. Response cho support thông thường

~~~json
{
  "order_ref": "ORD-2048",
  "recipient_name": "N*** V*** A*",
  "recipient_phone": "******4567",
  "order_total": 250000,
  "data_view": "customer_support_masked"
}
~~~

Ở response này, shipping_address và payment_token **không được trả**, thay vì trả bản gốc rồi ẩn đi ở client. order_total vẫn cần quyền nghiệp vụ và có thể phải ẩn nếu công việc cụ thể không cần.

### 13.2. Response cho báo cáo

~~~json
{
  "day": "2026-11-30",
  "region": "Quận A",
  "order_count": 108,
  "total_order_value": 27500000,
  "data_view": "approved_daily_aggregate"
}
~~~

Trước khi cho xem, cần đánh giá các nhóm nhỏ, khả năng drill-down và liên kết với nguồn phụ. Một kết quả aggregate không tự động Public.

### 13.3. Schema tách bản gốc và bản hiển thị

Tránh dùng một object chung trong code vừa chứa raw vừa chứa masked, rồi serialize nhầm raw. Nên có **DTO/view riêng** cho mỗi profile, với allowlist rõ. Các thao tác tính toán hoặc đối soát cần dùng giá trị thật trong service được cấp quyền, không ghi đè database bằng giá trị có dấu sao.

## 14. Masking ở tầng database: lợi ích và giới hạn

Database có thể hỗ trợ view, row-level security, column privileges hoặc cơ chế dynamic masking tùy sản phẩm. Đây là tầng giảm nguy cơ, nhưng không tự giải quyết người nhận, purpose, nghĩa vụ và quyền export.

### 14.1. SQL view minh họa

Ví dụ truy vấn phục vụ một báo cáo chỉ có số lượng đơn và tổng giá trị:

~~~sql
-- Chỉ đọc các trường tối thiểu từ một view đã được phân quyền.
-- Không thay thế review về khả năng suy ngược và giới hạn tenant.
SELECT
    CAST(order_created_at AS DATE) AS order_day,
    shipping_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS total_value
FROM approved_orders_reporting_view
GROUP BY
    CAST(order_created_at AS DATE),
    shipping_region;
~~~

View này **không phải một cơ chế an toàn tự thân**. Cần bảo vệ view nguồn, tránh quyền direct SELECT vào bảng thô và xét ai có quyền truy vấn nhóm nhỏ hoặc chọn filter nhận diện.

### 14.2. SQL masking có thể bị suy ra qua truy vấn khác

Ngay cả khi SELECT trả giá trị đã che, người có quyền query đủ rộng có thể suy luận dữ liệu từ filter, count, sorting, join hoặc các hàm khác tùy database và cấu hình. Vì vậy:

- Kiểm soát quyền thực thi truy vấn và phạm vi bảng.
- Cấm direct access tới raw table nếu không cần.
- Giới hạn truy vấn hàng loạt hoặc câu truy vấn bất thường.
- Xem tác động của join, GROUP BY và nhóm nhỏ.
- Kiểm tra policy cho export, BI và các replica.
- Kiểm thử theo hành vi của **database cụ thể**, không giả định mọi hệ quản trị có ngữ nghĩa masking giống nhau.

## 15. Masking theo label ở email, file và xuất dữ liệu

### 15.1. Email và attachment

Một email có body Internal nhưng đính kèm CSV Confidential phải được xử lý theo nội dung người nhận **thực sự truy cập được**. Masking một đoạn trong body không làm attachment hết nhạy cảm.

Trước khi gửi:

1. Kiểm tra subject, body, quoted history, attachment, inline image, link.
2. Xác định người nhận thực, cả group và địa chỉ ngoài.
3. Hỏi người nhận cần những trường/bản ghi nào.
4. Nếu chỉ cần số tham chiếu, bỏ dữ liệu cá nhân khỏi thư.
5. Với file cần chuyển, tạo bản export đã biến đổi trên server và kiểm tra mọi sheet/trang.
6. Dùng kênh, quyền tải và thời hạn được phê duyệt.
7. Ghi audit không chứa dữ liệu bản rõ không cần thiết.

**Bcc, TLS, chữ “Confidential” trong chữ ký hay việc đặt mật khẩu cho ZIP không tự tạo quyền chia sẻ.** Người nhận vẫn có thể sao chép nội dung mà họ được truy cập.

### 15.2. Export CSV/XLSX/PDF

Một file xuất có thể có:

- Sheet ẩn, pivot cache, comment hoặc công thức tham chiếu dữ liệu nguồn.
- PDF text layer, metadata hoặc attachment nhúng.
- Header, tên file và đường dẫn chứa định danh.
- Cột không xuất hiện trên giao diện nhưng nằm trong payload.

Masking trước khi tạo file là điều kiện cần nhưng **chưa đủ**. Phải kiểm tra file đã sinh, quyền truy cập, nhãn, metadata và retention của bản export; không hạ label vì file đã đổi đuôi.

### 15.3. Data link thay cho attachment

Chia sẻ link tới một kho tài liệu có thể giảm việc nhân bản, nhưng chỉ khi kho được xác thực, quyền giới hạn theo danh tính, không để “anyone with link” và audit/expiry hoạt động phù hợp. Nếu URL chứa bearer token, URL tự nó có thể là bí mật cần bảo vệ.

## 16. API, event, webhook và đối tác bên ngoài

Một service có thể có nhiều consumer cần lượng dữ liệu khác nhau. Không publish một “full customer event” cho tất cả consumer rồi hy vọng mỗi bên tự masking.

### 16.1. Event payload tối thiểu

Thay vì sự kiện thay đổi trạng thái đơn chứa địa chỉ, email, số điện thoại và lịch sử thanh toán, có thể phát:

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "order_ref": "ORD-2048",
  "status": "READY_FOR_DELIVERY",
  "event_ref": "EVT-9012"
}
~~~

Consumer cần chi tiết phải gọi API được phân quyền theo role/purpose/scope. **Mã đơn vẫn có thể liên kết với người** và không tự động Public; payload cần được đánh giá và tag theo bối cảnh.

### 16.2. Webhook và đối tác

Một đối tác giao vận được phép truy cập dữ liệu cần giao đơn có thể cần số điện thoại và địa chỉ **đúng các đơn được phân công**. Không dùng một token chung có quyền export toàn kho. Cần:

- Xác thực service/workload của bên nhận.
- Quyền theo merchant, tenant, đơn, trạng thái nghiệp vụ.
- Mục đích, loại trường và vùng xử lý được duyệt.
- Chữ ký/xác thực thông điệp nếu áp dụng.
- Chính sách log, retention, retry, dead-letter queue.
- Truy vết bản sao và quy trình chấm dứt chia sẻ.

Một bản webhook đã gửi và được đối tác lưu lại không thể xóa chỉ bằng thay masking policy ở nguồn; phải quản trị downstream theo trách nhiệm và điều kiện áp dụng.

### 16.3. Bulk export cần policy riêng

Quyền xem một hồ sơ không đồng nghĩa quyền tải 100.000 hồ sơ. Với export, phải xem quy mô, bên nhận, thời hạn, rủi ro tích lũy và cơ chế review. **Masking một trường không làm tập xuất lớn trở nên vô hại.**

## 17. Masking cho dữ liệu test, demo và huấn luyện mô hình

Dữ liệu phi production thường được xem là ít rủi ro, nhưng nếu sao chép production nguyên vẹn thì **nội dung nhạy cảm không tự mất đi**. Một chính sách tốt:

1. Ưu tiên **synthetic data** hoặc fixture hư cấu hoàn toàn.
2. Nếu cần đặc tính thống kê, dùng bản biến đổi đã được đánh giá nguy cơ liên kết.
3. Chỉ giữ những bảng/trường cần kiểm thử.
4. Phá hoặc bảo vệ chặt các bảng ánh xạ có thể đảo ngược.
5. Giới hạn quyền người phát triển và công cụ CI.
6. Đặt retention và lịch xóa riêng cho dataset, snapshot, artifact, logs.
7. Kiểm tra dữ liệu test sau restore hoặc copy.
8. Không dùng dữ liệu thật cho demo hay AI classifier bên ngoài khi chưa được duyệt.

### 17.1. Masking tĩnh cần giữ quan hệ nghiệp vụ đúng mức

Một bộ test cần kiểm tra quan hệ order–customer có thể dùng **ID giả nhất quán** giữa bảng, nhưng không cần giữ mapping tới danh tính thật. Nếu dùng cùng một token cho một người qua nhiều bản xuất, các lần xuất có thể vẫn bị liên kết; cần cân nhắc domain, rotation và mục đích.

### 17.2. Synthetic không phải một nhãn mặc định

Dữ liệu giả lập có thể không chứa cá nhân thật nhưng vẫn tiết lộ cấu hình nội bộ, quy trình nghiệp vụ hoặc secrets giả được sử dụng nhầm. Cần kiểm tra thực chất của mẫu, không gắn Public chỉ vì thư mục tên test.

### 17.3. Dữ liệu ML và embeddings

Nếu dùng masking để chuẩn bị tập huấn luyện, cần lưu ý nội dung gốc, annotation, extracted text, feature, embeddings, checkpoint, model artifact và log có vòng đời riêng. Một embedding không tự bảo đảm vô danh; đánh giá quyền và khả năng liên kết trước khi hạ nhãn.

## 18. Masking và label inheritance

Khi một tài sản Confidential được sao chép hoặc chuyển định dạng, nhãn cần được kế thừa phù hợp với dữ liệu còn tồn tại. **Masking không tự hạ nhãn nguồn**.

Một sơ đồ ví dụ:

~~~mermaid
flowchart LR
    A["Orders DB\nConfidential"] -->|Raw copy| B["Backup / raw staging\nBảo vệ theo nội dung"]
    A -->|Server-side masking| C["Support API\nMasked view"]
    A -->|Scoped full access| D["Assigned delivery API\nPurpose + record guard"]
    A -->|Aggregate / inference review| E["Analytics summary\nNhãn output riêng"]
    A -->|Filter and redact| F["Approved partner export\nOutput decision"]
    C -->|Audit metadata| G["Audit store\nKhông chứa raw phone"]
    E -->|Report publication request| H["Review trước phát hành"]
~~~

### 18.1. Chính sách kế thừa bảo thủ

- Bản sao dữ liệu gốc → giữ mức bảo vệ phù hợp nguồn.
- File đổi định dạng nhưng nội dung không đổi → không tự hạ.
- Join dữ liệu với nguồn khác → xem khả năng liên kết và tác động tổng hợp.
- Projection bỏ field → có thể đánh giá đầu ra riêng, không sửa nhãn nguồn.
- Masked view → bảo vệ output theo nội dung thực nhưng **không suy là Public**.
- Aggregate → có thể giảm nhạy cảm sau khi kiểm tra suy ngược.
- Backup → có thể có tác động cao hơn vì chứa nhiều tài sản.

### 18.2. Khi nào được hạ nhãn đầu ra?

Việc hạ nhãn/declassification cần có **output asset riêng, phạm vi, bằng chứng, người phê duyệt, chính sách và phiên bản biến đổi**. Không hạ nhãn vì đã chạy hàm mask hoặc vì dashboard đang hiển thị ít trường.

Một báo cáo được duyệt Internal không tự biến raw staging, dữ liệu nguồn hoặc backup thành Internal.

### 18.3. Khi nhãn nguồn thay đổi

Nếu bảng trước đây Internal được nâng lên Confidential do thêm field nhạy cảm, cần dùng lineage tìm downstream, đánh giá nơi nhận còn chứa field đó không, cập nhật policy và kiểm chứng quyền. Không giả định một masking rule đã tạo từ schema cũ vẫn đủ sau khi thêm trường.

## 19. Free text, file scan và các thành phần khó che

Dữ liệu không có schema là trường hợp khó của masking policy. Một trường **delivery_note** có thể chứa tên, số điện thoại, chỉ dẫn cá nhân hoặc các thông tin ngoài dự kiến.

### 19.1. Phát hiện thực thể không phải cơ chế đủ

Regex, NLP, OCR và ML classifier có thể hỗ trợ phát hiện, nhưng có false positive và false negative. Không xem “mô hình không tìm thấy PII” là chứng minh free text an toàn.

Các biện pháp có thể gồm:

- Không chuyển trường free text nếu tác vụ không cần.
- Dùng trường có cấu trúc/enum thay chỗ người dùng nhập văn bản tự do nếu phù hợp.
- Tách dữ liệu vào khu vực có quyền chặt.
- Dùng redaction và review cho đầu ra cần công bố.
- Chặn/quarantine khi parser không quét được.
- Kiểm thử trên nhiều ngôn ngữ, lỗi chính tả, ảnh và định dạng lạ.

### 19.2. Tài liệu và ảnh

Che một vùng trong screenshot bằng lớp hiển thị nhưng còn ảnh gốc ở attachment vẫn có thể tiết lộ dữ liệu. Với PDF, cần kiểm tra text layer, annotation, embedded files và metadata; với workbook cần xem sheet ẩn, pivot cache và công thức.

**Đầu ra cần được kiểm tra như người nhận sẽ truy cập**, không chỉ kiểm tra màn hình biên tập.

## 20. C/I/A: masking chỉ xử lý một phần của bảo mật

Masking tập trung giảm phơi nhiễm thông tin, chủ yếu hỗ trợ **Confidentiality**. Nó không tự bảo vệ mọi rủi ro **Integrity** hay **Availability**.

| Chiều tác động | Ví dụ | Biện pháp liên quan |
|---|---|---|
| C cao | Lộ dữ liệu liên hệ hàng loạt | Masking, omit, least privilege, giới hạn export |
| I cao | Sửa sai địa chỉ, số tiền, tài liệu phê duyệt | Quyền ghi chặt, validate, đối soát, kiểm soát phiên bản |
| A cao | Dữ liệu điều phối không sẵn có đúng giờ | Khả năng phục hồi, dự phòng, backup, diễn tập |
| Nhiều nghĩa vụ | Dữ liệu chịu luật/hợp đồng áp dụng | Căn cứ, mục đích, chia sẻ, retention, thông báo theo quy trình |

**Không được xem đã masking nghĩa là đáp ứng đầy đủ nghĩa vụ bảo vệ dữ liệu.** Một đối tác có thể được phép xem số điện thoại đã masked nhưng vẫn không có căn cứ xử lý thông tin đó cho mục đích khác.

### 20.1. Dữ liệu có impact Integrity cao nhưng C thấp

Bảng giá đã công bố có thể không cần masking khi người đọc công khai, nhưng vẫn cần xác thực nguồn, kiểm soát quyền sửa, đối soát và phát hiện thay đổi trái phép. Nếu policy chỉ tăng che theo nhãn tổng hợp, nó có thể bỏ sót kiểm soát toàn vẹn.

### 20.2. Masking không phải deletion

Một bản gốc vẫn tồn tại trong database sau khi mọi người chỉ nhìn thấy masked view. Khi hết mục đích hoặc có yêu cầu xóa hợp lệ, phải xử lý dữ liệu thật và bản sao theo chính sách vòng đời, không chỉ trả chuỗi dấu sao.

## 21. Retention, xóa và legal hold

Label-based masking không cung cấp một công thức về thời hạn giữ. **Retention** cần được xác định theo mục đích, nghĩa vụ áp dụng, mốc bắt đầu, hành động khi hết hạn và các ngoại lệ được phê duyệt.

| Tài sản | Masking policy có thể làm gì? | Vấn đề vòng đời phải xử lý riêng |
|---|---|---|
| Hồ sơ giao hàng | Che cho support thường | Giữ vì giao hàng/hỗ trợ tới mốc hợp lệ |
| Bản export cho đối tác | Giảm trường trước gửi | Hạn lưu, xóa và trách nhiệm của bên nhận |
| Log truy cập | Chỉ ghi mã tham chiếu | TTL log, archive và backup |
| Dataset test | Biến đổi tĩnh/synthetic | Thời hạn sử dụng, xóa snapshot và artifact |
| Báo cáo tổng hợp | Bỏ định danh, giới hạn nhóm | Căn cứ giữ báo cáo và quyền công bố |
| Backup production | Không trả dữ liệu cho người đọc thường | Quay vòng, khóa, restore và xử lý xóa đã thực hiện |

### 21.1. Không sao chép retention từ nhãn

Không suy “Restricted thì xóa sau 7 ngày” hoặc “Public có thể giữ vô hạn”. Một chứng từ cần giữ hợp lệ vẫn phải được bảo vệ theo mức nhạy cảm trong suốt thời gian tồn tại; trường không còn cần nên được giảm hoặc xóa theo chính sách riêng.

### 21.2. Xóa đến các bản sao

Khi hết hạn hoặc có yêu cầu xử lý hợp lệ, xem database, cache, search, data warehouse, export, email, log, test, backup và đối tác. Việc một view đã mask không giải quyết dữ liệu raw đã được sao tới nơi khác.

### 21.3. Backup restore

Một bản backup cũ có thể đưa dữ liệu đã xóa quay lại production. Cần bảo vệ bản restore, đồng bộ trạng thái xóa và retention hiện hành **trước khi cho người dùng truy cập**. Một backup bất biến có thể cần xử lý qua lịch quay vòng và cơ chế tái áp xóa theo nghĩa vụ thực tế, không giả định luôn xóa được mọi record ngay.

### 21.4. Legal hold

Nếu có ngoại lệ bảo tồn được duyệt, phạm vi, người chịu trách nhiệm và thời điểm rà soát phải được ghi riêng. Masking không kết thúc hold; hạ nhãn không tự xóa nghĩa vụ lưu giữ.

## 22. Log, audit và bảo vệ secrets

Một hệ thống được thiết kế để giảm lộ dữ liệu không nên vô tình **ghi nguyên bản rõ vào log** khi áp masking.

Ví dụ không phù hợp:

~~~text
INFO outgoing response: phone=0901234567 token=synthetic-secret-placeholder
INFO masked response: phone=******4567
~~~

Ở đây log đã lộ giá trị gốc dù response cuối được che.

Một bản audit tối thiểu:

~~~text
decision_ref=MASK-2026-4812
asset_ref=ORDER-OPAQUE-2048
subject_role=customer_support
purpose=handle_assigned_order
action=view
channel=support_api
policy_version=3
field_profile=masked_contact
result=allowed
~~~

Dù là mã tham chiếu, log vẫn có thể liên kết với người dùng hoặc tài sản, nên phải có **quyền đọc, nhãn và retention** phù hợp.

### 22.1. Các điểm rò trong observability

- Automatic HTTP body logging.
- Error handler serialize object có trường raw.
- Trace span tag chứa header/cookie/token.
- APM profiler ghi request hoặc query parameters.
- DLQ giữ nguyên payload sự kiện lỗi.
- Dashboard xuất log cho nhà cung cấp ngoài.
- Debug dump, snapshot, file tạm và CI artifact.

Nên lọc tại nguồn trước khi gửi sang kho log và kiểm tra pipeline/SDK bên thứ ba có bắt được body trước masking hay không.

### 22.2. Quan sát unmask có kiểm soát

Khi người có thẩm quyền được xem bản rõ theo workflow, audit nên ghi **sự kiện mở quyền và phạm vi**, không ghi giá trị được xem. Cảnh báo hành vi bất thường có thể dựa trên số lần unmask, tần suất, nhiều bản ghi hoặc thời điểm ngoài nhiệm vụ.

## 23. Kiểm thử masking policy theo label

Một bài kiểm thử cần kiểm tra **giá trị và quyền ở cả những đường bypass**, không chỉ một screenshot UI.

| Test case | Kết quả mong đợi |
|---|---|
| Support xem đơn trong queue của mình | Trả đúng field allowlist, số điện thoại masked |
| Support truy cập đơn tenant khác | Từ chối, không trả hồ sơ masked |
| Delivery operator xem đơn chưa được phân công | Từ chối, dù cùng role |
| Người dùng tự gửi mask=false | Không thay đổi quyết định backend |
| Token thiếu role/purpose | Không trả bản gốc; theo policy deny/review |
| Policy service timeout | Không fail-open trả raw |
| API thêm trường mới | Không trả trường chưa có trong allowlist |
| Trường điện thoại null/không hợp lệ | Không fallback trả raw |
| Search API trả snippet | Không rò thông tin từ đoạn highlight |
| Sort/filter theo trường bị che | Không cho suy nguyên giá trị qua truy vấn lặp quá quyền |
| Bulk export nhiều đơn | Áp quy tắc riêng, giới hạn quyền/khối lượng |
| PDF có text layer dưới lớp che | Phát hiện nội dung còn truy xuất, không công bố |
| XLSX có sheet ẩn | Không bỏ qua dữ liệu nhạy cảm trong sheet ẩn |
| Email có attachment Confidential | Nhãn và policy phản ánh toàn thông điệp |
| Event có trường mới trong payload | Consumer không tự nhận trường trái scope |
| Log request lỗi | Không lưu phone/token/raw payload |
| Dữ liệu test copy từ production | Không tự hạ nhãn, áp biến đổi/ngoại lệ phù hợp |
| Backup restore cũ | Tái áp quyền, label, deletion và retention hiện hành |
| Dataset aggregate nhóm một người | Không tự xem vô danh; có review suy ngược |
| Đối tác hết thời hạn truy cập | Không còn nhận bản rõ, audit và xử lý bản sao theo trách nhiệm |
| Nhãn nguồn được nâng | Downstream được đánh giá lại và policy cập nhật |
| Dữ liệu có tag nghĩa vụ riêng | Mask không bypass hạn chế purpose/chia sẻ |
| Người có role Admin | Không mặc nhiên xem bản rõ mọi field |
| Nhiều truy vấn lấy các phần masked khác nhau | Không ghép lại được toàn giá trị trái phép theo thiết kế policy |
| Serializer xuất trường raw từ object nội bộ | Test phát hiện và từ chối response |

### 23.1. Kiểm thử số lượng và tính nhất quán

Một API có thể mask đúng với một record nhưng fail khi pagination, batch, streaming hay retry. Cần kiểm thử:

- Một bản ghi và nhiều bản ghi.
- Nhiều role và nhiều tenant.
- Cùng role với các purpose khác nhau.
- Null, Unicode, chuỗi ngắn, dữ liệu đa quốc gia.
- Schema migration và field mới.
- Cache hit/cache miss.
- Phân trang, export, sort, filter và retry.
- Đường lỗi, timeout, fallback, circuit breaker.
- Restore, replay từ queue và event đến muộn.

### 23.2. Kiểm tra output độc lập

Sau biến đổi, sử dụng test có quyền kiểm tra dữ liệu có thể truy xuất trong **JSON thực, file download, email đích và log**, không chỉ phần UI render. Bộ test dùng dữ liệu giả lập nhưng mang cấu trúc đại diện để không phải sao chép production.

## 24. Những cách suy luận tránh được masking bề mặt

Masking làm giảm bề mặt rò rỉ, nhưng một người có quyền truy vấn lặp vẫn có thể suy thông tin từ:

- **Filter:** hỏi “đơn có phone bắt đầu bằng 0901 không?” rồi thu hẹp dần.
- **Sort/order:** sắp xếp theo trường không được hiển thị để học quan hệ.
- **Count:** đếm một nhóm chỉ có một người.
- **Join:** liên kết mã tham chiếu với dữ liệu có sẵn.
- **Autocomplete/search:** gợi ý chứa giá trị mà màn hình chính đã che.
- **Error message:** thông báo giá trị trùng hoặc sai định dạng lộ một phần dữ liệu.
- **Timing/side channel:** thời gian phản hồi khác nhau khi giá trị tồn tại.
- **Multiple masked views:** từng view lộ một đoạn khác nhau có thể ghép thành toàn giá trị.
- **Bulk download:** một trường bị che nhưng nhiều trường khác kết hợp vẫn định danh.

Biện pháp phòng ngừa gồm quyền theo row/field, hạn chế truy vấn theo trường bí mật, output schema riêng, giảm mức chi tiết, bảo vệ nhóm nhỏ, rate limits, kiểm tra truy vấn hàng loạt và review các quyền search/BI. **Không chỉ thêm nhiều dấu sao** rồi xem là đã xử lý các đường suy luận.

## 25. Hiệu năng, cache và tính nhất quán

Masking ở mọi request tạo chi phí trích xuất metadata và áp policy; cách tối ưu phải **không làm mất kiểm soát bảo mật**.

### 25.1. Cache theo scope quyền

Không cache một response raw dưới key order_id rồi dùng lại cho mọi user. Cache kết quả đã masked cũng phải xét role, purpose, tenant và phiên bản policy. Nếu cache key thiếu ngữ cảnh, response của người có quyền cao có thể bị phát cho người thường.

Ví dụ cấu trúc logic:

~~~text
Unsafe cache key:
  order:ORD-2048

Safer logical cache scope:
  tenant + order_ref + authorized_view_profile + policy_version
~~~

Đây là khái niệm để kiểm tra. Trong triển khai thật, caching phải gắn với phiên/quyền, điều kiện thu hồi, bảo vệ khóa và TTL phù hợp. Không đưa thông tin cá nhân vào cache key quan sát được nếu không cần.

### 25.2. Policy thay đổi hoặc role bị thu hồi

Khi role, label, assignment hoặc purpose đổi, cache cần được invalidate hoặc có thời gian hiệu lực để tránh trả dữ liệu theo quyền cũ. Không cho phép service dùng policy cache hết hạn để fallback trả raw.

### 25.3. Masking và batch throughput

Với ETL khối lượng lớn, có thể tạo dataset tĩnh đã giảm dữ liệu trong môi trường bảo vệ phù hợp thay vì chạy mask lại mỗi truy vấn. Nhưng dataset tĩnh có vòng đời, quyền và retention riêng; không vì tiết kiệm hiệu năng mà bỏ đánh giá khả năng liên kết.

## 26. Quản trị thay đổi và vai trò chịu trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Xác định mục đích, trường cần thiết, hậu quả và người được dùng dữ liệu |
| **Data steward** | Duy trì catalog, field classification, nhãn, lineage và policy metadata |
| **Data custodian** | Triển khai quyền, masking, API, export, log, cache, backup và xử lý dữ liệu |
| **Security** | Xây tiêu chí C/I/A, kiểm tra enforcement, DLP, audit và tình huống bypass |
| **Privacy/Legal/Compliance** | Xác minh nghĩa vụ áp dụng và điều kiện purpose/chia sẻ/retention |
| **Engineering/API owners** | Thực thi allowlist, authorization, kiểm thử, sửa lỗi và monitoring |
| **Business operators** | Sử dụng dữ liệu đúng mục đích; báo cáo thiếu trường hoặc lộ quá nhiều |
| **Bên nhận/nhà cung cấp** | Thực hiện điều kiện hợp đồng và biện pháp theo trách nhiệm thực tế |

### 26.1. Những thay đổi cần rà soát lại

- Thêm trường như phone, health_note, government_id.
- Đổi nhãn hoặc rubric, kể cả nâng/hạ nhãn từ classifier.
- Thêm role, quyền hoặc workflow xem bản gốc.
- Thay người nhận, cloud/SaaS, vùng lưu hoặc kênh export.
- Ghép dữ liệu từ nguồn khác, tăng quy mô, tăng lịch sử giữ.
- Đổi masking transform hoặc phiên bản API/schema.
- Thêm tính năng search, filter, drill-down hoặc báo cáo nhóm nhỏ.
- Thay đổi retention/hold, yêu cầu xóa, cơ chế backup/restore.
- Thay đổi luật/hợp đồng hoặc đánh giá nghĩa vụ áp dụng.
- Phát hiện log, error hoặc file export có chứa bản rõ.

### 26.2. Không thay đổi production chỉ bằng sửa một cấu hình

Policy có thể được version trong Git hoặc registry, nhưng cần review, kiểm tra quyền sửa, kiểm thử regression và phương án rollback. Một sai lệch từ MASK sang EMIT trong profile có thể làm lộ nhiều trường ngay lập tức.

Quyết định nâng quyền xem bản rõ nên có phạm vi và thời gian; quyết định hạ nhãn output cần evidence và người duyệt theo thẩm quyền. **Cập nhật cấu hình** khác với **phê duyệt pháp lý hoặc nghiệp vụ**.

## 27. Sự cố masking thất bại: cách xử lý

Giả sử một bản phát hành API vô tình trả full phone cho role support thay vì ******4567.

Một quy trình xử lý:

1. **Khoanh vùng:** endpoint, phiên bản, tenant, role, trường, thời điểm và số lượng request có thể bị ảnh hưởng.
2. **Ngăn tiếp tục lộ:** rollback, tắt feature, giới hạn endpoint hoặc sửa policy theo quy trình.
3. **Xác minh đường sao chép:** browser/client, CDN, cache, log, APM, export, bên nhận, backup.
4. **Thu thập bằng chứng tối thiểu:** request IDs, policy version, response schema, audit và thời gian, tránh nhân bản bản rõ trong ticket.
5. **Đánh giá hậu quả:** C/I/A, dữ liệu thực sự đã lộ, người nhận, quy mô và khả năng liên kết.
6. **Phối hợp Security/Privacy/Legal:** xác định nghĩa vụ khắc phục/thông báo theo phạm vi thực tế.
7. **Xử lý các bản sao có thể kiểm soát:** cache purge, hạn chế truy cập, yêu cầu downstream, đối chiếu retention.
8. **Sửa nguyên nhân:** thiếu allowlist, kiểm tra thiếu, cache key sai, quyền admin quá rộng hoặc mask ở client.
9. **Kiểm thử regression:** role, purpose, tenant, export, log, lỗi và schema change.
10. **Báo cáo rõ giới hạn:** không tự tuyên bố đã thu hồi hoàn toàn nếu dữ liệu đã tới bên thứ ba.

Chỉ khôi phục nhãn trong catalog không giải quyết một response đã gửi nhầm. **Masking failure có thể là sự cố chia sẻ dữ liệu**, cần xử lý theo chính sách phản ứng sự cố của tổ chức.

## 28. Chỉ số vận hành và bằng chứng

| Chỉ số/bằng chứng | Ý nghĩa |
|---|---|
| Tỷ lệ asset có field-level labels | Đo phạm vi metadata, không tự chứng minh chính xác |
| Tỷ lệ API/export dùng allowlist | Phát hiện đường mặc định trả mọi trường |
| Số lần truy cập bản rõ theo role/purpose | Phát hiện lạm dụng hoặc nhu cầu nghiệp vụ |
| Tỷ lệ policy evaluation failed/unknown | Theo dõi vùng mù và fail-safe |
| Tỷ lệ masked output đúng test suite | Đo chất lượng kỹ thuật |
| Số lỗi schema thêm field không có policy | Tìm nguy cơ rò do thay đổi API |
| Số trường hợp DLP phát hiện bản rõ ngoài kênh | Phát hiện sai lệch ở export/email/log |
| Số bản sao downstream chưa có handling policy | Chỉ ra điểm mù lifecycle |
| Thời gian đóng khắc phục masking failure | Đo năng lực vận hành |
| Số ngoại lệ unmask quá hạn | Phát hiện quyền tạm trở thành quyền lâu dài |
| Tỷ lệ restore test đã tái áp deletion/label | Ngăn dữ liệu quá hạn sống lại |
| Tỷ lệ dataset test dùng synthetic | Giảm sử dụng production không cần thiết |

Không lấy việc “che càng nhiều ký tự càng tốt” làm KPI. Chính sách đạt chất lượng khi **dữ liệu không cần được loại bỏ, dữ liệu cần được cấp đúng người, và các đường truy cập trái phạm vi bị chặn có thể kiểm chứng**.

## 29. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách thiết kế phù hợp |
|---|---|---|
| Chỉ mask ở frontend | API vẫn gửi bản gốc | Server-side policy và output schema |
| Role support xem mọi bản ghi | Lộ thông tin ngoài nhiệm vụ | Record/tenant/assignment scope |
| Nhãn Confidential thì tự che 4 ký tự mọi field | Loại trường khác nhau cần phép xử lý khác | Field category × purpose × action |
| Dữ liệu masked được coi Public | Vẫn có khả năng liên kết hoặc suy ngược | Đánh giá đầu ra riêng và tag nghĩa vụ |
| Masking được dùng thay legal basis | Chia sẻ vẫn có thể trái mục đích | Kiểm tra điều kiện xử lý và bên nhận |
| Thiếu label thì fallback trả raw | Đường dữ liệu unknown bị lộ | Deny/hold/review phù hợp |
| Client được chọn unmask=true | Bypass policy | Quyết định ở backend với identity được xác minh |
| Token được che một phần nhưng vẫn gửi | Có thể rò thông tin bí mật không cần thiết | Omit secrets; secret manager/workflow phù hợp |
| Quên sheet ẩn hoặc text layer | File phát hành vẫn chứa dữ liệu gốc | Kiểm tra nội dung trích xuất thật |
| Gắn mask sau khi body đã log | Log giữ nguyên payload | Redaction tại nguồn logging |
| Dùng cache key chỉ theo order ID | Người thường nhận response của admin | Cache gắn scope/policy và invalidate |
| Sort/filter trên trường bí mật không kiểm soát | Người dùng suy ra giá trị | Giới hạn query và kiểm thử inference |
| Không hạn chế bulk export | Phạm vi rò lớn dù một vài trường đã che | Quyền export riêng và giới hạn khối lượng |
| Copy production sang test rồi mask UI | Dữ liệu thô vẫn ở test | Synthetic/static transform có kiểm chứng |
| Mask xong coi là đã xóa | Raw data còn ở DB, log, backup | Retention/deletion theo vòng đời |
| Nhãn Public thì được sửa công khai | Bỏ qua tác động Integrity | Quyền sửa và kiểm soát phiên bản riêng |
| Dữ liệu đã bị che ở nguồn thì đối tác không cần ràng buộc | Vẫn có nghĩa vụ/mục đích và bản sao | Xét trách nhiệm nhà cung cấp và điều kiện chia sẻ |
| Đã có YAML policy thì xem là tuân thủ | Không kiểm chứng enforcement | Test API, export, log và cấu hình triển khai |

## 30. Bài tập tình huống

### Tình huống A — Frontend mask nhưng backend trả nguyên dữ liệu

Một màn hình hỗ trợ hiển thị ******4567 nhưng response JSON vẫn chứa số điện thoại đầy đủ. Nhóm phát triển cho rằng người dùng bình thường không mở Developer Tools nên đã an toàn.

**Câu hỏi:** Sai ở đâu và nên sửa ở tầng nào?

**Gợi ý:** Dữ liệu đã ra khỏi vùng tin cậy; masking chỉ là trình bày. Cần policy trên server, field allowlist/DTO, quyền theo bản ghi và kiểm thử response thật. Kiểm tra cả log và cache.

### Tình huống B — Đối tác giao hàng cần bản rõ

Một công ty giao vận cần gọi người nhận và tới đúng địa chỉ. Support đề xuất mask toàn bộ địa chỉ/số điện thoại trước khi gửi, làm tác vụ không thực hiện được.

**Câu hỏi:** Có thể cho bản rõ không?

**Gợi ý:** Có thể nếu mục đích, quan hệ, điều kiện xử lý và phạm vi được phê duyệt; giới hạn đúng vận đơn, nhân viên/hệ thống nhận, thời hạn, log và downstream. Không hạ nhãn hay cấp quyền toàn kho.

### Tình huống C — Báo cáo BI nhóm nhỏ

Analyst tạo báo cáo doanh số theo phường và ngày, không có tên khách. Một số nhóm chỉ có một giao dịch; người xem có dữ liệu phụ để biết người mua.

**Câu hỏi:** Có được coi là dữ liệu vô danh và Public không?

**Gợi ý:** Chưa. Phải xem khả năng suy ngược và truy vấn lặp, giảm độ chi tiết/ẩn nhóm nhỏ, đánh giá output và phê duyệt công bố. Model hoặc SQL aggregation không tự cấp nhãn Public.

### Tình huống D — Thêm trường mới

API hỗ trợ trước đây chỉ trả order_ref, recipient_name và masked phone. Bản release thêm field identity_document vào model chung; serializer trả field mới mặc định.

**Câu hỏi:** Vì sao policy fail và cách phòng ngừa?

**Gợi ý:** Thiếu allowlist hoặc DTO riêng. Kiểm tra schema diff, policy cho field mới và unit/integration test trên response. Mặc định không trả trường chưa phê duyệt.

### Tình huống E — Không đọc được classification service

Policy engine không kết nối được data catalog. Nhóm vận hành muốn fallback unmask để không ảnh hưởng đơn hàng.

**Câu hỏi:** Có hợp lý không?

**Gợi ý:** Không trong tình huống có thể lộ dữ liệu. Cần fail-safe, có thể dùng policy cache còn hiệu lực đã được phê duyệt trong phạm vi phù hợp hoặc tạm dừng/đưa review; không trả raw chỉ vì hệ thống phụ lỗi.

### Tình huống F — Dữ liệu test đã đổi số điện thoại

Bản sao production được thay số điện thoại bằng số giả nhưng vẫn giữ tên, địa chỉ chính xác và bảng ánh xạ cũ. Đội QA cho rằng dataset đã vô danh.

**Câu hỏi:** Đánh giá này sai chỗ nào?

**Gợi ý:** Vẫn có dữ liệu định danh và khả năng liên kết. Cần đánh giá tổng thể, loại/thay các trường cần thiết, bảo vệ bảng ánh xạ và snapshot. Ưu tiên synthetic data.

### Tình huống G — Quyền xem bản rõ không hết hạn

Một nhân viên hỗ trợ được cấp quyền unmask cho đơn đặc biệt nhưng sau khi ticket đóng, quyền vẫn mở trên mọi hồ sơ khác.

**Câu hỏi:** Thiếu điều kiện nào?

**Gợi ý:** Record scope, purpose, thời hạn và cơ chế revoke. Quyền xem bản rõ phải theo nhiệm vụ và có audit; không mở rộng thành quyền vĩnh viễn.

### Tình huống H — Log chứa bản rõ trước masking

API response đã masked đúng nhưng middleware ở phía trong ghi nguyên request/response trước khi áp biến đổi.

**Câu hỏi:** Bản log cần xử lý thế nào?

**Gợi ý:** Phải chặn payload tại nguồn log, kiểm kê log cũ, archive, dashboard, export và backup; phân quyền, đánh giá hậu quả và xử lý theo retention/sự cố áp dụng. Không chỉ sửa màn hình.

### Tình huống I — Masking và yêu cầu xóa

Khách đã có yêu cầu xóa hợp lệ. Ứng dụng thay mọi số điện thoại thành ******4567 trong UI nhưng vẫn giữ bản gốc trong database, search, archive và backup.

**Câu hỏi:** Có đáp ứng xóa chưa?

**Gợi ý:** Chưa. Masking là kiểm soát truy cập/hiển thị; phải đánh giá retention, ngoại lệ và thực thi xử lý đến nơi chứa dữ liệu, theo dõi bằng chứng và restore.

### Tình huống J — Dữ liệu Public có Integrity cao

Bảng giá công khai không cần che với khách hàng. Một lập trình viên suy rằng label Public nên cho mọi người sửa nội dung bảng.

**Câu hỏi:** Phải tách quyết định gì?

**Gợi ý:** Quyền đọc và quyền sửa; masking hỗ trợ bí mật, không thay bảo vệ tính toàn vẹn. Cần quyền xuất bản, validation, audit thay đổi và kiểm soát phiên bản.

## 31. Checklist triển khai masking policy theo label

- [ ] Có taxonomy nhãn nội bộ, impact C/I/A và field categories rõ ràng.
- [ ] Có data owner, custodian, security reviewer và đầu mối nghĩa vụ phù hợp.
- [ ] Có asset/field labels, dữ liệu nguồn và lineage được cập nhật.
- [ ] Policy xét cả role, purpose, action, recipient, channel, tenant và record scope.
- [ ] Không dùng client flags hoặc nhóm quyền quá rộng để cấp unmask.
- [ ] Ưu tiên không thu thập/không trả trường trước khi chọn mask.
- [ ] Dùng server-side enforcement và field allowlist/DTO tách biệt.
- [ ] Kiểm soát quyền theo bản ghi trước khi trả dữ liệu dù đã masked.
- [ ] Xử lý null, lỗi định dạng, Unicode và unknown label theo hướng an toàn.
- [ ] Mọi trường mới phải được review trước khi xuất ra API.
- [ ] Có masking profile phù hợp cho từng loại dữ liệu và nhiệm vụ.
- [ ] Secret/token không bị ghi log hay đưa vào output không cần thiết.
- [ ] Có test chống bypass qua search, filter, sort, autocomplete và bulk export.
- [ ] Có kiểm tra full output ở PDF/Excel, metadata, attachment và email.
- [ ] Có policy cho event/webhook, consumer, đối tác và nhà cung cấp.
- [ ] Có quản trị nhãn kế thừa, quyết định output riêng và quy trình hạ nhãn.
- [ ] Test/dev ưu tiên dữ liệu giả lập hoặc biến đổi được xác minh.
- [ ] Log, cache, index, audit, backup và restore có kiểm soát tương ứng.
- [ ] Có policy retention/xóa riêng theo mục đích và nghĩa vụ, không suy từ masking.
- [ ] Có review hoặc fail-safe khi policy service/catalog không khả dụng.
- [ ] Có audit tối thiểu cho việc xem bản rõ và thay đổi policy.
- [ ] Có versioning, test regression, triển khai được duyệt và rollback/containment.
- [ ] Có theo dõi quyền unmask tạm, ngoại lệ và trigger rà soát.
- [ ] Có kiểm chứng các bản sao/downstream và kết quả xóa sau restore.
- [ ] Có quy trình phản ứng sự cố khi masking không hoạt động đúng.

---

**Điểm cần ghi nhớ:** **Masking policy theo label** không phải phép che ký tự cố định, mà là **quy tắc thực thi giảm dữ liệu theo mức phân loại và ngữ cảnh đã được cho phép**. Thiết kế tốt ưu tiên **bỏ dữ liệu không cần**; với dữ liệu còn cần, chọn phép che/tổng hợp/trả bản gốc theo **field, role, purpose, hành động, bản ghi và người nhận**; áp tại server trước điểm chia sẻ, kiểm tra đầu ra và các đường bypass, giữ lineage và audit. **Masking không tự làm dữ liệu vô danh, không cấp quyền chia sẻ, không thay retention hoặc xóa dữ liệu**. Chính sách chỉ hoàn chỉnh khi bảo vệ được cả database, API, file, email, event, log, cache, backup, test và những bản sao downstream có liên quan.
