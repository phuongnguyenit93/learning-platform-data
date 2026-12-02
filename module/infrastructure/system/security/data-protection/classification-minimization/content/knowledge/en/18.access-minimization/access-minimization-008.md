# Pseudonymize dữ liệu

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **pseudonymization (giả danh hóa dữ liệu)** và vai trò của nó trong **tối thiểu hóa quyền truy cập**: giảm số người, hệ thống và môi trường nhìn thấy định danh trực tiếp mà vẫn giữ được một số khả năng xử lý cần thiết.
- Phân biệt **pseudonymization**, **anonymization**, masking, encryption, hashing, HMAC, tokenization, tổng hợp dữ liệu và dữ liệu kiểm thử tổng hợp; không xem việc đổi tên hoặc hash một trường là bằng chứng dữ liệu đã ẩn danh.
- Xác định **đối tượng cần giả danh, phạm vi liên kết, mục đích xử lý, nguồn định danh và dữ liệu bổ sung có thể nhận diện lại** trước khi chọn kỹ thuật.
- Thiết kế kiến trúc tách **kho dữ liệu định danh**, **dịch vụ sinh pseudonym**, **mapping/khóa bí mật**, **dataset downstream** và **quy trình tái nhận diện có quyền**.
- Đánh giá các nguy cơ còn lại: liên kết chéo mục đích, dictionary attack, suy luận từ thuộc tính hiếm, join nhiều nguồn, lộ bảng ánh xạ, lộ khóa và dữ liệu bản rõ trong log hoặc bản xuất.
- Thiết kế quy trình áp dụng cho API, analytics, event, BI, đối tác, log, backup và staging/test, với quyền tối thiểu, retention, xóa dữ liệu và kiểm chứng theo vòng đời.
- Xây dựng bài kiểm thử và bằng chứng cho việc **không để lộ định danh gốc trong các đường xử lý chỉ cần pseudonym**, đồng thời giữ những truy cập định danh thật sự cần cho nghiệp vụ.

## 1. Pseudonymize dữ liệu là gì?

**Pseudonymization** là quá trình xử lý dữ liệu theo cách thông tin về một cá nhân **không còn được gắn trực tiếp với người đó nếu không có thông tin bổ sung**. Thông tin bổ sung, chẳng hạn **bảng ánh xạ**, **khóa bí mật** hoặc **hồ sơ đối chiếu**, phải được tách biệt và bảo vệ bằng biện pháp kỹ thuật, tổ chức phù hợp.

Ví dụ, một hệ thống bán hàng có dữ liệu:

```text
customer_id = CUST-000157
email       = minh-hoa@example.invalid
phone       = 0900000000
order_id    = ORD-TEST-0042
```

Một hệ thống phân tích chỉ cần biết **các đơn và sự kiện thuộc cùng một người trong một phạm vi phân tích**, không cần email hoặc điện thoại. Thay vì cung cấp toàn bộ hồ sơ khách hàng, hệ thống có thể cấp mã:

```text
analysis_subject_id = ANA-P9X4M2Q7
event_name          = checkout_completed
event_date          = 2026-11-30
```

Trong ví dụ này, `ANA-P9X4M2Q7` là pseudonym giả định. Nếu một dịch vụ được cấp quyền giữ ánh xạ `CUST-000157 ↔ ANA-P9X4M2Q7`, dataset phân tích **vẫn có thể liên kết về người thật thông qua thông tin bổ sung**. Việc không có email hoặc tên trong dataset **không biến dữ liệu thành ẩn danh**.

Khái niệm “pseudonymize” trong bài này chỉ một **thiết kế có kiểm soát**, chứ không phải thao tác đổi giá trị ở một cột rồi bỏ qua nơi lưu bản gốc.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chủ đề thuộc chương **Minimization truy cập** vì mục tiêu trọng tâm là **để người hoặc dịch vụ chỉ nhận đúng mức thông tin nhận diện cần cho công việc**. Cách làm phải gắn với kiểm kê, phân loại, mục đích, masking, giới hạn chia sẻ, retention, xóa và bảo vệ log/bản sao/test.

> **Nguyên tắc:** Dùng pseudonym để giảm tiếp xúc định danh, nhưng vẫn coi dữ liệu có khả năng liên kết về cá nhân là dữ liệu cần bảo vệ theo chính sách và nghĩa vụ áp dụng.

### 1.1. Pseudonym không phải một người mới

Pseudonym là một mã đại diện theo **phạm vi** đã thiết kế. Nếu một người có cùng pseudonym trên nhiều hệ thống, người quan sát có thể ghép chuỗi hoạt động. Nếu mỗi mục đích có pseudonym khác nhau, liên kết chéo sẽ khó hơn nhưng các bài toán join hợp lệ cũng cần thiết kế lại.

Không nên hiểu “một người = một pseudonym toàn công ty” là mặc định tốt. Cần chọn phạm vi tối thiểu đáp ứng mục đích.

### 1.2. Đổi tên field không phải giả danh hóa

Ví dụ đổi `email` thành `contact_ref` nhưng giữ nguyên giá trị email **không** làm dữ liệu ít nhận diện hơn. Tương tự, một định danh nội bộ `customer_id` có thể vẫn liên kết trực tiếp tới hồ sơ nếu toàn bộ nhân viên analytics đều có quyền tra bảng khách hàng.

Pseudonymization đòi hỏi đánh giá **khả năng quy chiếu tới cá nhân và thông tin bổ sung được tách/bảo vệ như thế nào**, không chỉ xét hình thức chuỗi ký tự.

## 2. Vì sao pseudonymization là một biện pháp minimization truy cập?

Trong hệ thống dữ liệu, nhiều chức năng cần **tính liên tục hoặc khả năng liên kết sự kiện** nhưng không cần **biết người đó là ai**.

Ví dụ:

- Phân tích tỷ lệ khách quay lại theo tuần có thể cần nối các phiên thuộc cùng một chủ thể trong một khoảng thời gian.
- Phân tích sự ổn định của ứng dụng có thể cần theo dõi lỗi theo phiên hoặc theo thiết bị trong phạm vi ngắn.
- Xây dựng cohort có thể cần biết một mã thuộc cùng nhóm qua nhiều sự kiện.
- Kiểm thử tính đúng đắn của pipeline có thể cần bản ghi liên kết giả lập, không cần thông tin khách thật.
- Báo cáo tổng hợp có thể chỉ cần số lượng; trường hợp đó **không cần pseudonym cấp cá nhân**.

Pseudonymization phù hợp khi **khả năng nối dữ liệu có giá trị nghiệp vụ chính đáng**, nhưng cung cấp tên, email, điện thoại, địa chỉ hoặc mã tài khoản dễ truy vấn là quá mức.

### 2.1. Bài toán quyền truy cập trước và sau

| Tác vụ | Thiết kế cấp quá nhiều dữ liệu | Thiết kế giảm truy cập |
|---|---|---|
| Tính số lần quay lại | Analyst đọc `customer_id`, email và toàn bộ hồ sơ | Analyst đọc pseudonym theo purpose và event tối thiểu |
| Điều tra lỗi một phiên | Log chứa điện thoại, email và request body | Log chứa request/trace reference được bảo vệ; truy xuất nguồn khi có quyền |
| Phân tích funnel | Warehouse nhận `SELECT *` của đơn hàng | Kho phân tích nhận subject pseudonym, bước, thời gian cần thiết và mã trạng thái |
| Thử pipeline | Copy production dump sang staging | Synthetic data hoặc tập được biến đổi có kiểm chứng, với scope/TTL riêng |
| Gửi đối tác | Bên nhận có customer ID dùng chung mọi hệ | Payload tối thiểu hoặc mã theo đối tác; chỉ có thể liên kết khi mục đích cần |
| Báo cáo số đơn | Mỗi dòng có customer ID | Tổng hợp theo kỳ/nhóm; không cần pseudonym nếu không cần theo người |

**Bớt định danh không tự giảm số cột hoặc số bản ghi.** Một dataset vẫn có thể thu quá nhiều dữ liệu hành vi, vị trí hoặc ghi chú nhạy cảm dù trường email đã được thay bằng token. Vì vậy pseudonymization phải đi cùng **minimization về field, độ chi tiết, mục đích, bên nhận và thời gian lưu**.

### 2.2. Pseudonymization không phải đáp án cho mọi trường hợp

Nếu một báo cáo chỉ cần tổng số đơn theo tháng, tốt hơn là **tổng hợp và không chuyển dữ liệu cấp cá nhân**. Nếu Shipping Worker cần số điện thoại để giao đơn, chỉ đưa pseudonym thay cho số điện thoại sẽ không hoàn thành công việc; khi đó cần giới hạn **đơn đang xử lý, thời điểm và dịch vụ được phép xem số thật**.

Bài toán đúng là “Ai thực sự cần nhận diện cá nhân để làm công việc nào?” chứ không phải “Làm sao đổi mọi định danh thành token?”.

## 3. Phân biệt pseudonymization với những kỹ thuật khác

| Kỹ thuật | Điều gì thay đổi? | Khả năng nhận diện/liên kết còn lại | Giới hạn cần nhớ |
|---|---|---|---|
| **Pseudonymization** | Tách định danh khỏi dữ liệu xử lý bằng mã/khóa/mapping được quản trị | Thường vẫn có thể quy chiếu bằng thông tin bổ sung; có thể link các event | Không mặc nhiên ẩn danh hoặc miễn kiểm soát |
| **Anonymization** | Xử lý để không còn khả năng nhận diện hợp lý trong bối cảnh đánh giá | Phải đánh giá nguy cơ nhận diện lại từ nguồn kết hợp và phương tiện hợp lý | Không thể tuyên bố chỉ vì bỏ cột ID |
| **Masking** | Che một phần/giá trị khi hiển thị hoặc chuyển | Nguồn gốc và bản sao khác vẫn có thể đầy đủ | Che ở UI không che ở API/database |
| **Encryption** | Bảo vệ thông tin bằng khóa và cơ chế mật mã | Dữ liệu có thể được giải mã bởi bên có quyền/khóa | Không tự hạn chế quyền của ứng dụng đã giải mã |
| **Hash không khóa** | Biến input thành giá trị băm | Có thể đối chiếu, brute-force/dictionary và join nếu đầu vào dễ đoán | Hash email/điện thoại không phải ẩn danh mặc định |
| **HMAC/biến đổi có khóa** | Sinh mã ổn định bằng khóa bí mật theo quy tắc | Có thể link trong phạm vi, rủi ro khi lộ khóa hoặc nguồn khác | Cần key management và scope |
| **Random tokenization** | Thay giá trị bằng mã ngẫu nhiên, ánh xạ trong kho riêng | Có thể khôi phục qua vault; token ổn định vẫn cho phép tracking | Phụ thuộc an toàn vault, quyền tra và vòng đời |
| **Aggregation** | Chỉ giữ chỉ số theo nhóm | Giảm khả năng quan sát từng người, nhưng nhóm nhỏ có thể suy ngược | Cần đánh giá số lượng và các chiều kết hợp |
| **Synthetic data** | Tạo dữ liệu giả theo trường hợp cần test | Có thể không gắn người thật nếu được sinh và kiểm tra đúng | Bản giả lấy mẫu từ production vẫn cần xem rò rỉ/ghi nhớ |

### 3.1. Hash email không đủ

Ví dụ, lấy `SHA-256(email)` và đưa giá trị này vào mọi event. Một email có thể bị đoán từ danh sách email phổ biến hoặc nguồn đã biết, rồi đối chiếu giá trị hash. Giá trị hash ổn định cũng giúp ghép hành vi trên nhiều dataset.

Vì thế:

- Không coi **hash không khóa của định danh dễ đoán** là mặc nhiên an toàn.
- Không đưa cùng hash của email vào mọi dịch vụ chỉ để thuận tiện join.
- Không coi thêm một **salt công khai chung** là giải pháp cho mọi rủi ro dictionary attack.
- Khi cần pseudonym tất định, có thể đánh giá **hàm có khóa được phê duyệt** hoặc tokenization có vault, với key scope và kiểm soát rõ ràng.

Một HMAC ổn định vẫn có rủi ro liên kết và **không tự tạo ẩn danh**.

### 3.2. Mã hóa và pseudonymization có thể kết hợp

Mã hóa số điện thoại khi lưu giúp bảo vệ dữ liệu ở tầng storage, nhưng nếu nhóm BI có quyền giải mã mọi số điện thoại thì **không đạt mục tiêu giảm khả năng nhận diện tại BI**. Thêm một pseudonym theo purpose và giới hạn quyền giải mã có thể hữu ích.

Ngược lại, một random token được lưu trong warehouse không cần mang số điện thoại thật, nhưng **kho mapping và đường tra ngược** vẫn cần mã hóa, phân quyền, giám sát và retention phù hợp.

### 3.3. Ngay cả khi không có bảng mapping, chưa chắc đã ẩn danh

Một dataset có lịch sử vị trí hoặc chuỗi hành vi độc đáo có thể đủ để liên kết với người thật khi kết hợp thông tin bên ngoài. Không thể kết luận “không có bảng mapping nên không còn personal data”.

Phải đánh giá **tập thuộc tính còn lại, nguồn có thể liên kết và tác động của các phép join**, kể cả khi định danh được sinh bằng kỹ thuật mạnh.

## 4. Threat model: pseudonym bảo vệ khỏi ai và khỏi điều gì?

Trước khi xây dịch vụ tạo pseudonym, xác định kịch bản cần giảm rủi ro:

1. Analyst có quyền đọc dataset nhưng **không cần biết danh tính**.
2. Đối tác nhận một phần event và **không được nối dữ liệu với mục đích khác**.
3. Người vận hành log cần tìm lỗi nhưng **không nên đọc thông tin liên hệ**.
4. Người truy cập nhầm vào data lake không thể tìm bảng ánh xạ ngay cùng kho.
5. Một consumer có mã pseudonym không thể tự yêu cầu API trả thông tin định danh khi thiếu quyền.
6. Người có quyền quản trị hạ tầng không tự động có quyền tra mọi người dùng.
7. Nếu token/vault/khóa bị lộ, tổ chức có thể khoanh vùng, thu hồi/rotate và điều tra tác động.

### 4.1. Các nhóm đối thủ và năng lực

| Kịch bản | Dữ liệu đối thủ có thể thấy | Nguy cơ còn lại | Kiểm soát cần kết hợp |
|---|---|---|---|
| Analyst nội bộ | Pseudonym + sự kiện | Hồ sơ hành vi, đặc trưng hiếm, khả năng join | Scope theo purpose, giảm field, quyền và audit |
| Bên nhận ngoài tổ chức | Token theo đối tác | Liên kết chéo nếu token dùng chung | Token theo recipient, hợp đồng và kiểm soát truyền |
| Người đọc log trái phép | Request/trace ref | Join tới hồ sơ nếu có quyền/nguồn khác | Không log raw ID, bảo vệ index, TTL |
| Người đọc vault trái phép | Mapping gốc ↔ pseudonym | Tái nhận diện trực tiếp | Tách biệt, IAM chặt, giám sát, mã hóa |
| Người có key bí mật | Khả năng tính/đối chiếu token | Gán mã từ danh sách ứng viên | KMS/HSM, quyền tối thiểu, audit, rotation |
| Người có nhiều dataset | Pseudonym và quasi-identifiers | Join, phân nhóm, suy luận danh tính | Giảm độ chi tiết, giới hạn nguồn, đánh giá liên kết |
| Service ứng dụng bị lạm dụng | Có thể gọi detokenize | Đọc ngoài phạm vi nghiệp vụ | Authorization theo object, purpose, rate limit, audit |

**Đối thủ có thể là người có quyền đọc dữ liệu đúng chức năng nhưng sử dụng ngoài mục đích.** Vì vậy pseudonymization không chỉ là bài toán mật mã; phải kiểm soát **quyền, thẩm quyền tra ngược và dữ liệu được trả về sau tra ngược**.

### 4.2. Mô hình hóa khả năng nhận diện

Đánh giá ít nhất:

- **Định danh trực tiếp:** tên, email, số điện thoại, tài khoản, số giấy tờ, địa chỉ.
- **Định danh gián tiếp:** user/session/device ID, IP, mã đơn liên kết được, trace reference.
- **Quasi-identifier:** tuổi, vùng địa lý nhỏ, lịch hành vi, thời gian chính xác, thuộc tính hiếm.
- **Dữ liệu suy luận:** điểm hành vi, nhóm sở thích, dự đoán hoặc lịch sử định vị.
- **Nguồn bổ sung:** bảng khách hàng, file đối tác, dữ liệu công khai, cache, log, export.
- **Quyền join thực tế:** ai có thể truy cập nhiều nguồn, chạy truy vấn hoặc yêu cầu dịch vụ giải mã.

Một token ngẫu nhiên mạnh giúp giảm đoán trực tiếp từ mã, nhưng không ngăn việc **hành vi đặc trưng trong cùng dataset** làm lộ danh tính.

## 5. Chọn hình thức pseudonym phù hợp

### 5.1. Token ngẫu nhiên có mapping

Mỗi chủ thể được cấp một mã ngẫu nhiên khó đoán trong một phạm vi; vault lưu ánh xạ.

Ví dụ:

```text
purpose             = checkout-analytics
scope               = app-v1
real_subject_ref    = CUST-000157
pseudonym           = AN-CQ82Y6K9
mapping_repository  = identity-mapping-vault
```

Ưu điểm: mã không trực tiếp tiết lộ email/số điện thoại và có thể tách khỏi hệ nguồn; phù hợp khi cần tra ngược có kiểm soát. Giới hạn: vault là điểm nhạy cảm, cần backup/khôi phục, uniqueness, quyền, version, TTL, vòng đời và kiểm tra ai được mapping.

**Không sinh token bằng số thứ tự dễ đoán** nếu kẻ quan sát có thể suy diễn về số lượng người dùng hoặc dò endpoint. Mã cần có tính ngẫu nhiên/độ khó đoán phù hợp threat model và được sinh bởi cơ chế được phê duyệt.

### 5.2. Token tất định bằng hàm có khóa

Một số pipeline cần nhận cùng pseudonym cho cùng chủ thể mà không gọi vault ở mọi event. Có thể cân nhắc một biến đổi có khóa được phê duyệt, chẳng hạn sử dụng **HMAC** theo một namespace/scoping thích hợp.

Ví dụ khái niệm:

```text
pseudonym =
    Encode(
      HMAC(approved_secret_for_purpose,
           canonical_subject_reference)
    )
```

Đây là **công thức minh họa**, không phải hướng dẫn triển khai production đầy đủ. Cần xử lý chuẩn hóa input, phiên bản khóa, key scope, độ dài output, dạng mã, phân tách tenant/purpose và cả rủi ro lộ khóa.

Ưu điểm: không bắt buộc có bảng ánh xạ đầy đủ để tạo cùng mã; có thể thuận tiện khi cần join trong một phạm vi. Giới hạn: dùng lại cùng secret hoặc cùng pseudonym trên nhiều mục đích tạo **liên kết không cần thiết**; lộ secret làm tăng khả năng đối chiếu; rotation có thể làm đổi mã và phá join.

### 5.3. Pseudonym thay đổi theo phiên hoặc thời gian

Nếu chỉ cần liên kết hành vi trong một phiên, dùng **session-scoped pseudonym** có thể giảm rủi ro hơn ID ổn định nhiều tháng. Với phân tích theo tuần, có thể dùng một scope theo kỳ phù hợp.

Trade-off:

- Scope hẹp hơn → giảm liên kết dài hạn nhưng hạn chế phân tích retention/cohort.
- Scope rộng hơn → dễ join nhưng tạo hồ sơ chi tiết hơn.
- Rotation thường xuyên → thay đổi mapping và chi phí migration.
- Token theo tenant → giảm liên kết giữa khách hàng của các tenant khác nhau, nhưng phải quản lý đúng namespace.

Không có câu trả lời “token luôn phải đổi mỗi ngày” áp dụng cho mọi use case. Chọn phạm vi và thời gian gắn với **purpose đã được phê duyệt**.

### 5.4. Biến đổi định danh giữ định dạng

Một số hệ thống cũ yêu cầu mã có định dạng đặc biệt. Những kỹ thuật giữ định dạng hoặc mã hóa có định dạng cần đánh giá kỹ **không gian giá trị, khả năng đoán, leakage về độ dài/tần suất và ràng buộc giải mã**. Không nên tự sửa một phần số điện thoại rồi coi là pseudonym an toàn.

Dùng thư viện và cơ chế đã được Security/Architecture review, không tự sáng tạo thuật toán kiểu “cộng một số cố định vào customer ID”.

## 6. Quy tắc chọn scope: liên kết đúng mức cần

Một pseudonym ổn định làm các event của cùng chủ thể dễ nối. Đây vừa là lợi ích, vừa là **nguồn rủi ro profiling**.

### 6.1. Ma trận scope theo mục đích

| Mục đích | Khả năng liên kết cần thiết | Scope pseudonym phù hợp để đánh giá |
|---|---|---|
| Đếm số phiên có lỗi theo release | Có thể không cần nối theo người | Aggregate/metrics, không cần pseudonym |
| Theo dõi lỗi trong một phiên | Các event thuộc cùng một phiên | Session-scoped |
| Đo funnel thanh toán trong kỳ | Nối các bước của một phiên hoặc đơn | Theo phiên/đơn, hạn tương ứng |
| Phân tích tần suất quay lại theo tuần | Nối hành vi trong khoảng được phê duyệt | Pseudonym theo kỳ/purpose, retention giới hạn |
| Thực hiện đơn hàng | Nhận diện người nhận cụ thể | Không dùng pseudonym thay dữ liệu nghiệp vụ cần thiết; truy cập có quyền |
| Hỗ trợ khách khi có yêu cầu | Tra đúng hồ sơ/đơn trong phạm vi | Workflow tra ngược theo yêu cầu đã xác minh |
| Chia sẻ dữ liệu đo lường cho đối tác | Nối event trong scope thỏa thuận | Partner-scoped pseudonym, field tối thiểu |
| Kiểm thử pipeline | Tạo quan hệ dữ liệu giả | Synthetic subjects, không cần pseudonym của người thật |

### 6.2. Không dùng một global pseudonym cho mọi hệ thống

Một giá trị `global_subject_hash` gắn trong events, support tickets, thanh toán, thiết bị và đối tác có thể trở thành **super-identifier**: từ một mã, người có nhiều dataset có thể dựng hồ sơ rất chi tiết.

Thay vào đó, dùng **purpose-scoped/recipient-scoped identifiers** khi mục đích không cần join chéo, bảo vệ mọi dịch vụ có chức năng liên kết giữa các scope và ghi rõ ai được phép truy cập.

### 6.3. Khi thực sự cần join chéo

Đôi khi có nhu cầu nghiệp vụ hợp lệ phải nối dữ liệu hai phạm vi. Không nên “giải quyết” bằng cách phát một pseudonym chung cho mọi người nhận.

Có thể dùng một **dịch vụ nối tập có quyền**, nhận yêu cầu đã được phê duyệt, chỉ trả **đối tượng/kết quả cần thiết**, giảm field và ghi bằng chứng. Quy trình này có thể hoạt động qua mapping hoặc workflow xác định scope, tùy kiến trúc.

Cần xác định **mục đích cụ thể, bên được nhận, khóa/ánh xạ cần dùng, thời hạn và hậu quả nếu join sai**, đặc biệt khi dữ liệu suy luận hoặc thuộc tính nhạy cảm tham gia.

## 7. Kiến trúc phân tách identity, mapping và dataset xử lý

Một kiến trúc minh họa:

```mermaid
flowchart TD
    U[Người dùng / Khách hàng] --> A[Ứng dụng nghiệp vụ]
    A --> I[(Identity / Order DB)]
    A --> T[Tokenization / Pseudonym Service]
    T --> V[(Mapping Vault / Key Service)]
    T -->|Pseudonym theo scope| E[Event Projection]
    E --> Q[(Queue)]
    Q --> W[(Analytics Warehouse)]
    W --> D[Dashboard tổng hợp]
    H[Authorized Business Workflow] -->|Yêu cầu xác thực + purpose| T
    T -->|Tra ngược khi được phép| V
    T -->|Kết quả có giới hạn| H
    A --> L[(Log metadata tối thiểu)]
    W --> B[(Backup / Archive theo policy)]
    W --> X[Export cho bên nhận được duyệt]
```

Đường vẽ chỉ mang tính **khái niệm**. Trong thực tế có thể sinh token ở backend, trong data-processing pipeline hoặc bằng dịch vụ tokenization được kiểm soát. Điều cần chứng minh là:

- Dataset downstream **không mặc định nhận định danh gốc**.
- Mapping/khóa được **tách và hạn quyền** so với dataset pseudonym.
- Workflow tra ngược có **xác thực và phân quyền theo đối tượng/mục đích**.
- Các bản sao, log, backup, BI và vendor **được kiểm kê**.
- Mã pseudonym, bảng mapping và ID kỹ thuật **không bị coi là dữ liệu công khai mặc định**.

### 7.1. Nơi chứa bản rõ và nơi chỉ chứa pseudonym

| Nơi lưu/xử lý | Loại dữ liệu cần xem xét | Nguyên tắc |
|---|---|---|
| Order/Identity DB | Định danh và dữ liệu nghiệp vụ cần cho đơn | Hạn quyền theo nghiệp vụ, mã hóa phù hợp, retention |
| Mapping Vault | Liên kết định danh gốc ↔ pseudonym | Bảo vệ mạnh, tách IAM, audit, TTL và restore có kiểm soát |
| Analytics events | Pseudonym + field cần cho purpose | Tránh raw ID, free text, location chi tiết không cần |
| Analytics Warehouse | Pseudonym và tập sự kiện dẫn xuất | Hạn quyền join, scope/retention, ngăn export vượt mục đích |
| Log/Trace | Mã yêu cầu, loại lỗi, trạng thái | Tránh cả định danh gốc lẫn mã mapping/key/secret không cần |
| Dashboard tổng hợp | Chỉ số theo nhóm | Kiểm tra nhóm nhỏ, drill-down, export |
| Bên thứ ba | Field và mã theo bên nhận được duyệt | Không tự chuyển global ID hoặc quyền tra ngược |
| Backup/Archive | Bản sao dữ liệu và có thể có mapping | Quyền riêng, thời hạn, khôi phục và xóa sau restore |
| Staging/Test | Dữ liệu giả lập có quan hệ | Ưu tiên synthetic data, không copy vault production |

### 7.2. Mapping vault không phải bảng bình thường với quyền rộng

Nếu mọi analyst đọc được cả bảng `customer_identity` lẫn `analytics_pseudonym_mapping`, việc thay ID trong warehouse **không còn đạt mục tiêu tách biệt thông tin bổ sung** với nhóm đọc dataset.

Cần **tách hệ thống hoặc ít nhất ranh giới quyền và kiểm soát đủ chặt theo threat model**, cùng encryption/key management, audit và review quyền. Tách vật lý có thể tăng bảo vệ nhưng không có một topology duy nhất đúng cho mọi tổ chức.

### 7.3. Tránh biến mapping service thành công cụ tra danh tính hàng loạt

Ngay cả khi kho mapping được tách, một endpoint `GET /identity/{token}` không kiểm tra mục đích và phạm vi sẽ mở đường tái nhận diện toàn bộ dataset.

Tốt hơn là xây API theo **nghiệp vụ được phép**, xác nhận chủ thể/yêu cầu/đơn, chỉ trả trường cần và giới hạn phạm vi truy vấn. Có thể thêm phê duyệt, hạn mức, giám sát các lần tra bất thường và nguyên tắc bốn mắt cho truy vấn nhạy cảm, tùy rủi ro.

## 8. Phân quyền truy cập và tái nhận diện có điều kiện

**Re-identification/detokenization** là quá trình dùng thông tin bổ sung để tìm lại cá nhân hoặc định danh gốc. Đây có thể là thao tác cần thiết cho công việc hợp lệ, nhưng cũng là **điểm rủi ro cao**.

### 8.1. Những quyền nên tách

| Quyền mẫu | Mục đích | Không đồng nghĩa |
|---|---|---|
| `issue_pseudonym` | Tạo mã trong scope được phép | Quyền đọc mọi hồ sơ gốc |
| `read_pseudonymized_data` | Đọc dataset đã thay định danh | Quyền xem mapping hoặc thông tin liên hệ |
| `resolve_pseudonym` | Tra định danh gốc theo workflow được phép | Quyền tra hàng loạt hoặc ngoài purpose |
| `manage_mapping_keys` | Quản trị khóa/vault | Quyền đọc nội dung khách hàng cho công việc khác |
| `export_dataset` | Xuất dữ liệu trong phạm vi và mục đích | Quyền xuất mọi pseudonym với đầy đủ thuộc tính |
| `change_scope_or_policy` | Thay cấu hình scope/retention | Quyền tự hạ classification mà không review |
| `view_audit_metadata` | Kiểm tra ai dùng dịch vụ, khi nào | Quyền xem mọi bản rõ hoặc secret |

### 8.2. Workflow tra ngược

Giả sử Support Agent cần tìm một đơn được phản ánh trong báo cáo lỗi:

1. Xác minh danh tính nhân viên và quyền hỗ trợ.
2. Xác minh yêu cầu/đơn thuộc **phạm vi được phép**, có lý do nghiệp vụ hợp lệ.
3. Nếu workflow cho phép, gửi tham chiếu qua dịch vụ có quyền; không tự tải mapping vào máy.
4. Dịch vụ kiểm tra purpose, object, scope, trạng thái dữ liệu và policy.
5. Chỉ trả **định danh hoặc trường cần thiết** cho công việc, có thể vẫn masking theo vai trò.
6. Ghi audit metadata: ai, action, asset, lý do, kết quả, thời điểm; **không log raw định danh, token bí mật hay payload** ngoài nhu cầu.

Không phải hoạt động nào cũng cần người phê duyệt thủ công. Những quy trình có mức rủi ro thấp có thể được tự động hóa với policy rõ và kiểm thử. Điểm quan trọng là **không cho phép bypass kiểm tra vì token “chỉ là mã kỹ thuật”**.

### 8.3. Pseudonym cũng cần authorization

Một ID giả danh không phải credential, không nên dùng làm bằng chứng sở hữu tài khoản hoặc quyền xem dữ liệu.

Ví dụ, người dùng cung cấp `ANA-P9X4M2Q7` vào URL **không có nghĩa họ được xem dataset thuộc token đó**. Phải kiểm tra quyền theo actor, object, tenant và mục đích tương tự bất kỳ định danh tài nguyên nào.

## 9. Quản lý mapping, khóa và phiên bản

### 9.1. Mapping cần metadata gì?

Một mapping record có thể chứa:

- `scope_id`, `purpose_id`, `tenant_id` khi phù hợp.
- `pseudonym` và tham chiếu định danh nguồn được bảo vệ.
- `created_at`, `expires_at` hoặc retention reference.
- `key_version` / `tokenization_version` nếu kỹ thuật cần.
- `owner`, nguồn sinh, trạng thái và lịch sử thay đổi cần thiết.
- Quy tắc phục hồi/tra ngược, trường hợp ngoại lệ và audit reference.

**Tránh gộp email, điện thoại, địa chỉ và lịch sử hành vi vào mapping vault** nếu nhiệm vụ chỉ cần nối một mã với tham chiếu chủ thể. Vault nên giữ **thông tin bổ sung tối thiểu**.

### 9.2. Ví dụ hồ sơ chính sách YAML

```yaml
policy_id: pseudonymization-checkout-analytics
policy_version: 1
status: design_example

source_asset: identity.customer
target_asset: analytics.checkout_events
purpose_id: P-CHECKOUT-FUNNEL
scope:
  type: purpose_and_period
  tenant_boundary: enforce
  period_reference: approved-analytics-window

input_identifier:
  field: customer_ref
  category: indirect_personal_identifier
output_identifier:
  field: analysis_subject_ref
  semantics: pseudonym_not_anonymous

mechanism:
  strategy: random_token_vault
  token_generator: approved_secure_random
  uniqueness: within_scope
  mapping_repository: restricted-mapping-vault
  mapping_access_policy: approved-reidentification-workflow

access:
  analytics_read: no_mapping_access
  mapping_read: restricted_service_only
  detokenization: explicit_business_purpose_check
  bulk_export_of_mapping: prohibited_by_default

data_minimization:
  excluded_from_analytics:
    - email
    - recipient_phone
    - delivery_address
    - raw_search_query
    - auth_headers
  downstream_fields_allowlist:
    - analysis_subject_ref
    - event_name
    - event_date
    - app_version
    - outcome

lifecycle:
  source_retention: referenced_source_policy
  pseudonym_retention: approved_analytics_window
  mapping_retention: restricted_mapping_lifecycle
  deletion_workflow: subject-data-deletion-and-reconciliation
  backup_restore_review: required

verification_state: pending_end_to_end_test
review_triggers:
  - new_purpose
  - new_recipient
  - new_identity_field
  - join_scope_change
  - key_or_mapping_change
  - retention_change
```

Đây là **metadata minh họa**, không phải cấu hình production được hệ thống tự thực thi. Giá trị như `restricted-mapping-vault` và `approved_analytics_window` chỉ là tham chiếu cần được ánh xạ tới hệ thống/quyết định thật.

### 9.3. Quản lý khóa khi dùng HMAC hoặc cơ chế có khóa

Nếu chọn biến đổi có khóa:

- Sinh và lưu khóa bằng **cơ chế quản lý khóa được phê duyệt**; không hardcode secret trong code hay file mẫu.
- Giới hạn quyền gọi hàm tạo token theo scope/purpose/tenant.
- Không để khóa, thông tin đầu vào nhạy cảm hoặc token có khả năng truy cập bị ghi vào log.
- Thiết kế versioning, rotation và migration khi thay đổi khóa.
- Đánh giá sự cố khóa lộ: phạm vi đối chiếu, dữ liệu và consumer có thể ảnh hưởng.
- Đảm bảo restore dữ liệu có cách khôi phục khóa phù hợp với retention và các nghĩa vụ đang hiệu lực.

Đổi secret có thể làm **toàn bộ token tất định thay đổi**, khiến dữ liệu lịch sử không join được. Không mặc định rotation không ảnh hưởng tới khả năng phân tích; cần kế hoạch vận hành và rollback có kiểm soát.

### 9.4. Không dùng token để che thiếu quyền truy cập

Token được bảo vệ tốt nhưng hệ thống vẫn cho mọi nhân viên lấy **danh sách token + hành vi chi tiết** thì rủi ro profiling và liên kết vẫn cao. Key security và access minimization phải đi cùng **quyền đọc dataset, hạn chế join, export và retention**.

## 10. Thiết kế data flow khi pseudonymize

### 10.1. Tách luồng nghiệp vụ và luồng phân tích

Một đơn hàng có thể cần bản rõ để giao nhận, nhưng downstream analytics chỉ cần event tối thiểu:

```mermaid
flowchart LR
    U[Checkout User] --> A[Order API]
    A --> O[(Order DB: data nghiệp vụ)]
    A --> S[Pseudonym Service]
    S --> V[(Mapping Vault)]
    S -->|analysis_subject_ref| E[Event Projection]
    E -->|Schema allowlist| Q[(Event Queue)]
    Q --> W[(Analytics Warehouse)]
    W --> D[Aggregated Dashboard]
    O --> B[Shipping Worker có quyền]
    B --> P[Carrier: field tối thiểu]
    A --> L[(Operational Log: request ref + code)]
```

Nghiệp vụ giao hàng **không cần dùng pseudonym để che số điện thoại khỏi chính đơn vị thực sự phải liên hệ**, nhưng có thể giới hạn ai được nhìn thấy số đó. Analytics không cần vì thế nhận số điện thoại vào event.

### 10.2. Contract của event pseudonym

```json
{
  "event_name": "checkout_completed",
  "schema_version": 2,
  "analysis_subject_ref": "ANA-P9X4M2Q7",
  "event_date": "2026-11-30",
  "app_version": "2.5.0",
  "outcome": "success"
}
```

Các giá trị là giả lập. Event này không mang email, địa chỉ, số điện thoại, số thẻ, raw request, full URL hay bảng ánh xạ. Tuy vậy:

- `analysis_subject_ref` vẫn có khả năng liên kết giữa các event trong scope.
- `event_date` và những thuộc tính khác vẫn có thể tạo dấu vết đặc biệt khi kết hợp.
- Cần hạn chế quyền và retention theo mục đích.
- `schema_version` cần review khi thêm field hoặc đổi cách sinh token.

### 10.3. Chuyển pseudonym qua các consumer

Producer/collector nên kiểm tra field allowlist và scope. Cần xác minh:

- Consumer nào nhận pseudonym, consumer nào thực sự cần nó?
- Có đồng bộ cùng pseudonym tới mục đích hoặc đối tác khác không?
- Queue retry và DLQ có lưu raw source trước tokenization không?
- Data warehouse có join về Order DB bằng `order_ref` hoặc đường khác không?
- Analytics SDK có tự gửi email/IP/device ID ngoài event contract không?
- Khi xuất CSV, pseudonym có trở thành ID phổ biến để ghép với nguồn bên ngoài không?

**Thay cột `customer_id` bằng `analysis_subject_ref` chưa đủ nếu dataset vẫn có mã đơn, full URL hoặc các thuộc tính cho phép nối ngược.**

## 11. Ví dụ Java/Spring Boot: sử dụng dịch vụ giả danh hóa

Để tránh viết mật mã tùy tiện trong business service, có thể thiết kế interface dành cho **dịch vụ tokenization được kiểm soát**.

### 11.1. Interface và DTO minh họa

```java
// Interface minh họa: implementation phải có IAM, scope,
// audit, key/mapping lifecycle và khả năng xử lý lỗi.
public interface PseudonymizationService {
    String issuePseudonym(
        String sourceSubjectRef,
        String purposeId,
        String tenantId
    );
}

public record AnalyticsCheckoutEvent(
    String eventName,
    int schemaVersion,
    String analysisSubjectRef,
    String eventDate,
    String appVersion,
    String outcome
) {}
```

### 11.2. Producer không truyền raw object

```java
public AnalyticsCheckoutEvent toAnalyticsEvent(
        CheckoutCompletedEvent source,
        PseudonymizationService pseudonymizationService) {

    String scopedRef = pseudonymizationService.issuePseudonym(
        source.customerRef(),
        "P-CHECKOUT-FUNNEL",
        source.tenantRef()
    );

    return new AnalyticsCheckoutEvent(
        "checkout_completed",
        2,
        scopedRef,
        source.completedDate().toString(),
        source.appVersion(),
        "success"
    );
}
```

Đây là mã **mang tính kiến trúc**, không phải implementation bảo mật hoàn chỉnh. `source.customerRef()` vẫn cần được bảo vệ và **không đi vào log, event hoặc exception message**. Dịch vụ pseudonymization phải kiểm tra quyền của caller, scope, khả năng cô lập tenant, input chuẩn hóa, mapping lifecycle và lỗi/timeout.

Nếu dịch vụ tạo token thất bại, **không fallback sang email, customer ID gốc hoặc hash không khóa** để “giữ analytics chạy”. Cần quyết định rõ có thể bỏ event, retry có kiểm soát hay dừng pipeline theo chính sách và nhu cầu vận hành.

### 11.3. SQL: chỉ chọn field cần

Thay vì:

```sql
-- Tránh: đưa toàn bộ hồ sơ khách hàng vào vùng analytics.
SELECT *
FROM customer_orders;
```

Có thể dùng một projection từ **nguồn đã sinh pseudonym phù hợp**:

```sql
-- Bảng/scheme minh họa; pseudonym đã được tạo theo scope được duyệt.
SELECT
    analysis_subject_ref,
    event_date,
    app_version,
    outcome
FROM analytics_checkout_events
WHERE event_date >= :approved_start
  AND event_date < :approved_end;
```

Không nên tạo pseudonym trong SQL bằng một hàm hash không khóa trên email rồi coi dữ liệu đã bảo vệ. Đồng thời **SQL projection chưa kiểm soát được mọi bản sao**: query cache, result export, BI download và log truy vấn vẫn cần review.

## 12. Những nguy cơ tái nhận diện và liên kết cần kiểm tra

### 12.1. Dictionary và known-input attacks

Nếu pseudonym được tạo từ `hash(email)` không khóa, người quan sát có thể thử danh sách email, tính cùng hash và khớp. Một token tất định có khóa giảm khả năng đoán trực tiếp khi bí mật còn an toàn, nhưng **không xóa khả năng liên kết và rủi ro khi khóa lộ**.

Kiểm tra cả việc secret có bị dùng lại cho các mục đích khác hay không; cùng pseudonym nhiều nơi làm ghép hồ sơ dễ hơn.

### 12.2. Liên kết qua những thuộc tính còn lại

Dataset không có tên vẫn có thể gồm:

- Vị trí chính xác ở một thời điểm hiếm.
- Chuỗi hoạt động vào những giờ cố định.
- Một đơn hàng rất đặc biệt hoặc mã vận đơn được bên khác biết.
- Tổ hợp độ tuổi, khu vực rất nhỏ và nghề nghiệp.
- Dữ liệu suy luận nhạy cảm gắn với pseudonym ổn định.

Không nên coi các trường này vô hại chỉ vì riêng từng trường không chứa email. **Giảm độ chính xác, loại trường không cần, giới hạn thời gian và đánh giá join** là phần không thể bỏ của thiết kế.

### 12.3. Nhóm nhỏ sau aggregation

Nếu tổng hợp dữ liệu từ pseudonym theo nhóm một người và hiển thị chỉ số, người xem vẫn có thể suy ra hành vi của cá nhân đó. Khi công bố hoặc mở rộng quyền dashboard, đánh giá **nhóm nhỏ, nhiều chiều, drill-down và dữ liệu bên ngoài**.

Một bảng aggregate không tự động vô danh; mức bảo vệ phải dựa trên bối cảnh và khả năng nhận diện hợp lý.

### 12.4. Pseudonym trở thành khóa định danh thực tế

Nếu mọi công cụ hỗ trợ, log, APM và đối tác đều dùng `analysis_subject_ref` làm khóa chung, mã này có thể dần thành **định danh chính** của người dùng. Dù không tra trực tiếp được tên, nó vẫn cho phép theo dõi nhất quán xuyên hệ thống.

Cần review **tính ổn định, nơi nhận và mục đích sử dụng** của chính pseudonym, không chỉ bảo vệ bảng mapping.

## 13. Pseudonymization và phân loại dữ liệu

Pseudonymized data có thể **vẫn là dữ liệu cá nhân** khi còn khả năng liên kết về người bằng thông tin bổ sung hoặc từ tập dữ liệu khác. Việc áp nhãn nội bộ phải dựa trên content, tác động, khả năng nhận diện và người nhận.

| Asset | Nội dung | Hướng phân loại/kiểm soát |
|---|---|---|
| Order DB gốc | Tên, điện thoại, địa chỉ, đơn | Nhãn theo policy cho dữ liệu cá nhân/kinh doanh; quyền chặt |
| Mapping Vault | Liên kết token với định danh gốc/khóa | Tài sản nhạy cảm cao, cần hạn quyền tra ngược |
| Analytics events | Pseudonym + hành vi/đặc trưng | Cần đánh giá rủi ro profiling, liên kết và retention |
| Báo cáo tổng hợp | Số liệu theo kỳ/nhóm | Đánh giá nhóm nhỏ và khả năng suy ngược trước mở quyền |
| Error logs | Request/trace refs và mã lỗi | Giữ tối thiểu, hạn quyền nếu có thể liên kết |
| Export cho vendor | Pseudonym hoặc payload cần thiết | Scope theo recipient, purpose, hợp đồng và TTL |
| Backup/Archive | Bản gốc hoặc bản pseudonymized | Nhãn theo nội dung bản sao và cách phục hồi/tra ngược |
| Test fixtures | Synthetic event không thuộc người thật | Xác minh provenance; không dùng nhãn “test” để tự hạ bảo vệ |

Các nhãn `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED` nếu được sử dụng chỉ là **taxonomy minh họa**. Không có quy tắc pháp lý phổ quát rằng pseudonymization luôn làm dữ liệu giảm đúng một mức.

### 13.1. Label không tự thay quyền

Một dataset gắn `CONFIDENTIAL` và đã được pseudonymize vẫn có thể bị xuất không đúng mục đích nếu API không kiểm tra actor, scope hoặc bên nhận. Cần enforcement dựa trên **role, object, purpose, action và trạng thái chính sách**, không chỉ badge.

### 13.2. Mapping là dữ liệu bổ sung phải quản trị riêng

Bản ghi mapping có thể nhạy cảm hơn từng event vì giúp nối toàn bộ hành vi tới người cụ thể. Tài sản này phải xuất hiện trong data inventory/data map với **owner, purpose, key/access, retention, backup và deletion path** riêng.

## 14. Phân phối cho analytics, đối tác, log và dữ liệu test

### 14.1. Analytics và BI

Một BI Analyst có thể cần đếm người quay lại nhưng không cần xem họ tên. Dataset nên:

- Loại định danh trực tiếp và field ngoài purpose.
- Dùng pseudonym với scope tối thiểu đáp ứng phân tích.
- Giảm độ chi tiết thời gian/vị trí và cột join dư.
- Chỉ cho phép các bảng/đối tượng cần thiết; giới hạn drill-down.
- Áp quyền truy cập, audit, retention và bảo vệ export.
- Kiểm tra có thể chuyển sang aggregate sớm hơn hay không.

Một BI dataset có pseudonym dài hạn và hàng nghìn hành vi riêng của một người vẫn có **rủi ro profiling** lớn, nhất là khi kết hợp nguồn khác.

### 14.2. Chia sẻ cho bên thứ ba

Một mã được cấp riêng cho đối tác có thể giảm khả năng đối tác nối với các hệ thống khác, nhưng **không biến việc chia sẻ thành mặc nhiên phù hợp**. Vẫn phải xem mục đích, điều kiện xử lý, nhu cầu field, người nhận, biện pháp bảo vệ và trách nhiệm theo thỏa thuận.

Đặc biệt, không gửi global pseudonym và bảng mapping trong cùng một gói, hoặc trao cho vendor khả năng tra ngược ngoài phạm vi. Trong trường hợp đối tác cần thông tin giao hàng thật, hãy gửi **chỉ bộ trường tối thiểu cho giao hàng**, không giả danh bằng cách không thực hiện được nghiệp vụ.

### 14.3. Log và tracing

Pseudonym có thể xuất hiện trong log để nối event, nhưng nếu log không cần theo chủ thể, **không ghi cả pseudonym**. Một `request_ref` được tạo an toàn và có TTL có thể đủ để điều tra lỗi.

Các nơi đặc biệt dễ lọt dữ liệu gốc:

- Exception message chứa raw request.
- HTTP client/server interceptor ghi headers/query/body.
- SQL parameter logging.
- Tracing span/baggage chứa email hoặc user ID.
- Retry, DLQ và collector error log.
- SDK APM tự thu attributes/attachment.

Sửa event analytics thành pseudonymous mà vẫn để gateway ghi full URL hoặc email trong tracing thì **chưa đạt mục tiêu giảm tiếp xúc định danh toàn hệ thống**.

### 14.4. Staging và test

**Ưu tiên synthetic data** có cấu trúc quan hệ giống nghiệp vụ và mã giả lập, thay vì sao chép dữ liệu thật rồi thay email bằng pseudonym. Một bản production dump đã được pseudonymize vẫn có thể chứa lịch sử hành vi, địa điểm, đơn hàng và thuộc tính hiếm nhận diện lại.

Nếu cần dữ liệu đã biến đổi từ production theo ngoại lệ, phải đánh giá khả năng tái nhận diện, không cho test truy cập vault production và áp quyền/retention/cleanup phù hợp.

### 14.5. Cache, search index và exports

Một hệ thống có thể giữ bản rõ ở cache để tăng tốc, hoặc index lưu các trường nguồn giúp tìm kiếm. Cần kiểm kê **từng bản copy**; pseudonymization ở warehouse không tự pseudonymize cache, search index, file CSV đã tải hoặc bản chia sẻ qua email.

## 15. Retention, xóa dữ liệu và pseudonymization

### 15.1. Vòng đời của ba loại dữ liệu

Có ít nhất ba tài sản với vòng đời khác nhau:

1. **Dữ liệu gốc** phục vụ nghiệp vụ, có purpose và retention riêng.
2. **Dataset pseudonymized** phục vụ mục đích phân tích, có thời hạn/scope phù hợp.
3. **Mapping/khóa bổ sung** cho phép liên kết hoặc tái nhận diện, có policy và quyền riêng.

Không mặc định cả ba phải giữ cùng thời hạn. Nhưng cũng không tùy tiện xóa mapping khi hệ thống còn nghĩa vụ xử lý yêu cầu về dữ liệu trong dataset hoặc cần khôi phục/giải trình hợp lệ.

### 15.2. Xóa mapping chưa chắc là xóa toàn bộ dữ liệu cá nhân

Nếu hủy mapping, có thể khó tra ngược một pseudonym tới cá nhân qua đường chính, nhưng:

- Dataset còn các quasi-identifiers hoặc tổ hợp hành vi hiếm.
- Những bảng khác có mã nối hoặc mapping bản sao.
- Backup/exports vẫn giữ mapping cũ.
- Token có thể được tính lại bằng khóa vẫn còn.
- Raw dữ liệu nghiệp vụ vẫn tồn tại ở hệ thống khác.

Không tuyên bố dữ liệu đã ẩn danh hoặc đã xóa hoàn toàn chỉ vì **xóa một dòng mapping**.

### 15.3. Xử lý yêu cầu hợp lệ liên quan tới một cá nhân

Một workflow tham khảo:

1. Xác minh yêu cầu, danh tính, phạm vi và các điều kiện/ngoại lệ áp dụng.
2. Từ hệ nguồn có quyền, tìm pseudonym theo **purpose/scope và key version** liên quan.
3. Dựa trên inventory/data map, xác định analytics, cache, index, event, export, vendor, backup và dẫn xuất có thể chứa dữ liệu.
4. Quyết định cần xóa, sửa, hạn chế xử lý hoặc xử lý khác theo chính sách; quản trị dữ liệu dẫn xuất liên quan khi cần.
5. Thực hiện job và kiểm tra kết quả, retry nơi lỗi, theo dõi phần còn tồn đọng.
6. Khi restore snapshot cũ, tái áp dụng danh sách xóa/hết hạn trước khi cho sử dụng bình thường.
7. Lưu bằng chứng **metadata cần thiết**, không tạo một bảng riêng chứa thông tin nhạy cảm quá mức.

### 15.4. Pseudonymization không thay nghĩa vụ vòng đời

Khi một dataset không còn cần cho purpose, việc “giữ vì đã thay tên bằng token” có thể dẫn tới lưu thừa dữ liệu. Retention phải dựa trên **mục đích, nghĩa vụ và giá trị cần thiết**, cùng phương án giảm dữ liệu thêm hoặc xóa. Một số tập tổng hợp đủ an toàn có thể được xem xét riêng, nhưng cần đánh giá tính nhận diện thực tế.

## 16. Quản trị sự cố mapping hoặc khóa bị lộ

### 16.1. Rủi ro thường gặp

- Vault bị cấp quyền đọc hàng loạt cho analyst hoặc service không cần.
- Một tokenization endpoint không kiểm tra tenant/purpose.
- Khóa HMAC bị nhúng vào source hoặc log.
- Token được tái sử dụng trên nhiều đối tác.
- Backup mapping được restore vào môi trường quyền rộng.
- Dataset pseudonymized chứa cả định danh gián tiếp khác làm phép nối trở nên đơn giản.

### 16.2. Quy trình phản ứng

```mermaid
flowchart TD
    F[Phát hiện rủi ro mapping/khóa] --> C[Khoanh vùng và bảo vệ luồng]
    C --> I[Kiểm kê token, khóa, vault, scope và consumer]
    I --> A[Đánh giá quyền đã dùng và khả năng liên kết]
    A --> D{Có dấu hiệu lộ key hoặc mapping?}
    D -->|Có| R[Ứng cứu, thu hồi/rotation/migration phù hợp]
    D -->|Chưa rõ/Không| V[Kiểm chứng phạm vi và mức tác động]
    R --> V
    V --> U[Kiểm tra dataset, export, log, backup, vendor]
    U --> T[Test chính sách/ID mới và workflow tra ngược]
    T --> E[Đóng finding với owner và bằng chứng]
```

Không tự kết luận đã có sự cố rò rỉ ra ngoài chỉ vì một cấu hình quyền sai, nhưng phải **điều tra khả năng truy cập thực tế** và đánh giá nghĩa vụ theo quy định áp dụng. Khi phát hiện secret thật có nguy cơ bị lộ, xử lý theo quy trình sự cố an ninh, tránh sao chép secret vào ticket.

### 16.3. Rotation có thể ảnh hưởng tính liên tục dữ liệu

Khi token tất định đổi theo phiên bản khóa hoặc scope, dữ liệu cũ và mới có thể không join được. Cần quyết định:

- Có cần chuyển lịch sử sang mã mới hay không?
- Có cần bảo vệ ánh xạ tạm thời giữa các version không?
- Có consumer nào đang dùng mã làm khóa chính?
- Có dữ liệu export hoặc vendor đã dùng mã cũ không?
- Làm sao giới hạn thời gian tồn tại của mapping chuyển đổi?

Đừng để việc phục hồi chức năng phân tích tạo ra **một global crosswalk vĩnh viễn** không có purpose. Crosswalk là tài sản nhạy cảm phải được quản lý riêng.

## 17. Kiểm chứng pseudonymization: đừng chỉ kiểm tra định dạng token

Một test chỉ chứng minh “email không có trong cột `subject_ref`” là chưa đủ. Cần xác minh **toàn đường đi**, bao gồm quyền, liên kết, bản sao và vòng đời.

### 17.1. Ma trận kiểm thử

| Kiểm tra | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Scope isolation** | Cùng subject cho hai purpose khác nhau | Không tự có cùng pseudonym/khả năng join nếu policy không cho |
| **Tenant isolation** | Cùng local user ID ở hai tenant | Không bị nhầm chủ thể hoặc lộ mapping |
| **Consistency within scope** | Hai event cùng subject trong scope được phép | Sinh/tra cùng pseudonym theo contract |
| **Token unpredictability** | Người ngoài quan sát token | Không có chuỗi tuần tự dễ đoán; dùng cơ chế đã review |
| **Dictionary risk** | Input dễ đoán như email | Không dùng hash không khóa làm pseudonym an toàn mặc định |
| **Mapping vault ACL** | Analyst BI yêu cầu đọc mapping | Bị từ chối và có audit phù hợp |
| **Detokenization authorization** | Service được cấp key nhưng xin record ngoài phạm vi | Bị từ chối theo business object/purpose |
| **Client spoofing** | Client tự khai purpose/tenant khác | Backend không tin thông tin ngoài danh tính/ủy quyền |
| **No raw ID in events** | Checkout event được phát | Không chứa tên, email, phone, raw customer ID ngoài field duyệt |
| **SDK/log/trace** | Error, timeout và retry | Không copy raw định danh hoặc secret vào log/baggage |
| **Export** | Người dùng chỉ xem dashboard | Không có quyền xuất pseudonym history hàng loạt |
| **Reidentification assessment** | Dataset có thời gian/vị trí/thuộc tính hiếm | Rà soát nguy cơ liên kết còn lại |
| **Key rotation** | Thay key/token version | Join/migration hoạt động theo plan, không mở quyền |
| **Mapping unavailable** | Vault/KMS lỗi | Không fallback sang raw ID/hash yếu hoặc phát event ngoài policy |
| **Retention/deletion** | Hết hạn hoặc yêu cầu hợp lệ | Source, dataset, mapping và bản sao xử lý đúng phạm vi |
| **Backup restore** | Restore snapshot mapping/dataset cũ | Quyền và trạng thái xóa/hết hạn được tái áp dụng |
| **Staging/test** | Chạy pipeline thử | Không cần vault/khóa production hoặc người dùng thật |

### 17.2. Không kiểm thử bằng dữ liệu thật ngoài phạm vi

Dùng **subject giả lập**, email miền ví dụ, phone mẫu không gắn người thật và events synthetic. Không chụp screenshot chứa mapping thật hoặc đưa token/key production vào báo cáo. Khi phải kiểm chứng production, dùng **quy trình có quyền** và lưu bằng chứng metadata tối thiểu.

### 17.3. Chỉ số quản trị tham khảo

- Tỷ lệ dataset có định danh trực tiếp đã review nhu cầu sử dụng.
- Tỷ lệ luồng analytics cần theo chủ thể đã dùng scope phù hợp.
- Số asset còn dùng **global pseudonym** ngoài mục đích đã duyệt.
- Số consumer có quyền `resolve_pseudonym` và lần dùng quyền bất thường.
- Số nơi phát hiện raw ID trong event, log, export hoặc staging.
- Số mapping/vault chưa có retention, owner, backup và deletion path.
- Tỷ lệ test scope isolation, IAM và lifecycle đạt với phiên bản hiện hành.
- Số finding về join khả năng nhận diện lại chưa xử lý.

Các chỉ số không thay thế **đánh giá chất lượng và ngữ cảnh**. Một pipeline có 100% event chứa pseudonym vẫn có thể thu thừa thuộc tính hoặc chia sẻ quá rộng.

## 18. Ví dụ xuyên suốt: phân tích hành vi checkout và giao hàng

### 18.1. Bối cảnh

Một cửa hàng trực tuyến có các thành phần:

- `Order DB` chứa `customer_ref`, email, số điện thoại, địa chỉ, thông tin đơn.
- `Checkout Service` phát `checkout_started`, `payment_failed` và `checkout_completed`.
- `Shipping Service` xử lý đơn đang giao và cần thông tin liên hệ.
- `Analytics Warehouse` phân tích tỷ lệ checkout thành công theo tuần.
- `Support Tool` xử lý yêu cầu khách về đơn hàng.
- `Log Collector`, `Backup`, `BI Export` và đối tác analytics.

Thiết kế ban đầu phát event chứa `customer_ref`, email, IP, session ID, full URL, giỏ hàng, ghi chú giao và thời điểm chính xác. Warehouse có thể join trực tiếp với bảng khách hàng; team phân tích được phép xem nhiều trường không cần.

### 18.2. Xác định mục đích và chọn phương án

**Purpose statement tham khảo:** “Đo tỷ lệ hoàn thành các bước checkout theo phiên bản ứng dụng và nhận diện mẫu quay lại trong phạm vi thời gian được phê duyệt để cải thiện quy trình mua hàng.”

Từ mục đích này:

- Nếu chỉ đo tỷ lệ theo phiên bản, ưu tiên **aggregate/metrics**, không cần pseudonym theo người.
- Nếu đo người quay lại trong một khoảng thời gian, có thể cần **pseudonym theo scope phân tích**.
- Không đưa địa chỉ, số điện thoại, raw URL và thông tin riêng tư vào analytics.
- Shipping vẫn có thể xem trường cần cho **đơn được giao**, qua quyền và purpose khác.
- Support chỉ truy cập dữ liệu theo yêu cầu được xác minh, không có quyền bulk export mapping.

### 18.3. Ma trận trước và sau

| Thành phần | Trước | Sau khi giảm truy cập |
|---|---|---|
| Analytics event | Email, customer ID, full URL, hành vi | Event tối thiểu + pseudonym nếu cần |
| Warehouse | Join được với hồ sơ khách | Không có quyền mapping; hạn chế join nguồn định danh |
| Shipping | Có toàn bộ customer profile | Chỉ thông tin người nhận cần cho đơn đang giao |
| Support | Tìm tùy ý từ mã analytics | Workflow theo đơn/khách với xác minh và quyền |
| Log/Trace | Raw request và email | Request ref, mã lỗi, metadata tối thiểu |
| Vendor analytics | ID dùng chung toàn hệ thống | Scope riêng hoặc chỉ aggregate theo nhu cầu |
| Backup | Mọi bản copy với quyền tương tự | Tách asset/khóa/quyền và retention theo policy |
| Staging | Production dump đổi tên email | Synthetic cases, không dùng vault production |

### 18.4. Lựa chọn token hóa theo đối tượng

Giả sử quyết định dùng token ngẫu nhiên qua vault:

```text
Identity DB:
  customer_ref       = CUST-000157
  contact_data       = [chỉ dành cho nghiệp vụ được phép]

Restricted Mapping Vault:
  scope              = P-CHECKOUT-FUNNEL/APP-WINDOW
  customer_ref       = CUST-000157
  analysis_subject   = ANA-P9X4M2Q7

Analytics Event:
  analysis_subject   = ANA-P9X4M2Q7
  event              = checkout_completed
  app_version        = 2.5.0
  event_date         = 2026-11-30
```

Không cung cấp bảng mapping cho BI. Nếu một công cụ phân tích chỉ cần đếm đơn thành công theo phiên bản, **có thể bỏ luôn `analysis_subject`** ở dataset cuối cùng.

### 18.5. Một lỗi còn lại cần phát hiện

Đội triển khai pseudonymization thành công trong event, nhưng cùng pipeline vẫn đẩy `order_ref`, `exact_timestamp`, `delivery_location` và `full_search_query`. Analyst có thể nối đơn với dữ liệu từ nơi khác hoặc suy luận hành vi nhạy cảm.

**Bài học:** Pseudonymization không thay thế review **toàn bộ schema, khả năng liên kết, scope và nơi nhận**. Phải giảm field, độ chính xác và quyền join bên cạnh việc đổi ID.

### 18.6. Bằng chứng đạt yêu cầu

- Purpose và field mapping đã được owner review.
- Contract test event/consumer không có raw ID ngoài danh sách được phép.
- Mapping Vault chỉ cho dịch vụ có quyền tra; analyst bị từ chối.
- Token isolation giữa tenant/purpose được kiểm thử.
- Log/gateway/APM không capture identifier thừa.
- Export giới hạn quyền và field, có TTL/retention và danh sách nơi nhận.
- Backup và restore xử lý mapping và trạng thái xóa đúng policy.
- Analytics dashboard đáp ứng chỉ số, kể cả khi đã bỏ định danh không cần.

## 19. Bài thực hành: pseudonymize một dataset analytics

**Tình huống:** Team Product muốn phân tích người dùng quay lại ứng dụng trong bốn tuần. Database có `customer_id`, email, điện thoại, địa chỉ, vùng, thiết bị, timestamps, lịch sử tìm kiếm và event. Analytics pipeline hiện gửi toàn bộ vào warehouse rồi copy sang staging để test. Một đối tác được thuê xây dashboard cũng nhận bảng event.

### 19.1. Nhiệm vụ

1. Viết **purpose statement** rõ: cần đo hành vi gì, ở cấp phiên hay cấp cá nhân, trong khoảng nào?
2. Phân loại từng field theo **cần giữ**, **cần đánh giá**, **loại** cho purpose. Giải thích vì sao email/phone không cần cho đo retention nếu có phương án liên kết khác.
3. Quyết định có thật sự cần pseudonym hay có thể tổng hợp sớm. Nếu cần, chọn **scope theo purpose/kỳ/tenant** và mô tả đánh đổi giữa liên kết và riêng tư.
4. Đề xuất giữa random token vault và biến đổi có khóa; nêu **ít nhất ba trade-off** về join, key/mapping, rotation và an toàn.
5. Vẽ data flow từ Identity DB tới pseudonym service/vault, warehouse, dashboard, vendor, log, backup và staging.
6. Tách quyền `read_pseudonymized_data`, `resolve_pseudonym`, `manage_mapping_keys` và `export_data`.
7. Chỉ ra những thuộc tính có thể gây **tái nhận diện dù email đã bị bỏ**, chẳng hạn thời gian/vị trí chính xác và lịch sử tìm kiếm hiếm.
8. Thiết kế fallback khi mapping service lỗi: không gửi raw ID hoặc hash không khóa để chữa cháy.
9. Nêu cách xử lý khi một chủ thể có yêu cầu xóa hợp lệ, bao gồm source, mapping, dataset dẫn xuất, export, vendor và backup.
10. Đề xuất ít nhất **tám test** chứng minh scope isolation, IAM, không lộ raw ID qua log, quản lý bản sao và retention.

### 19.2. Gợi ý lời giải

**Purpose mẫu:** “Tính tỷ lệ tài khoản quay lại theo tuần trong khoảng bốn tuần để đo thay đổi sau khi cải tiến trải nghiệm, chỉ sử dụng những event và thông tin thời gian cần cho phân tích đã được phê duyệt.”

**Bảng quyết định:**

| Trường | Hướng xử lý cho purpose mẫu | Lý do |
|---|---|---|
| `customer_id` | Không chuyển trực tiếp; thay bằng pseudonym scoped nếu thật sự cần | Giảm việc BI truy cập định danh nguồn |
| `email`, `phone`, `address` | Loại khỏi dataset phân tích | Không cần để đo quay lại |
| `event_name` | Giữ nhóm event cần đo | Xác định hoạt động quay lại |
| `event_date` hoặc kỳ tuần | Cân nhắc giảm độ chính xác từ timestamp | Giảm rủi ro nếu phân tích theo tuần là đủ |
| `app_version` | Giữ nếu phục vụ câu hỏi so sánh | Metadata kỹ thuật cần thiết |
| `device_id` | Đánh giá; có thể loại | Có thể tạo khả năng theo dõi ngoài purpose |
| `exact_location` | Loại trừ khi có mục đích cụ thể được duyệt | Tăng mạnh khả năng nhận diện |
| `search_query` | Loại | Không cần đo retention và có thể nhạy cảm |
| `analysis_subject_ref` | Chỉ giữ trong scope phân tích đã xác minh | Vẫn là mã có thể liên kết |

**Phân quyền mẫu:** BI Analyst chỉ đọc dataset pseudonymized và dashboard; Mapping Service giữ quyền tra trong những workflow được phê duyệt; Security/Key Admin quản trị khóa theo vai trò nhưng không tự có quyền xem mọi hồ sơ; bên thứ ba nhận mã scoped hoặc aggregate theo phạm vi thực sự cần.

**Điểm cần tránh:** Không giải quyết toàn bộ bằng một cột `SHA256(email)` xuất cho mọi nhóm. Không hạ nhãn tự động khi chưa đánh giá liên kết còn lại. Không coi việc xóa mapping là bằng chứng đã xóa mọi bản copy.

### 19.3. Tiêu chí tự chấm

Một bài đạt khi giải thích được:

- **Ai cần liên kết với ai, để làm gì và trong bao lâu?**
- **Dữ liệu bổ sung cho phép tra ngược đang ở đâu, ai được chạm tới?**
- **Các trường nào vẫn có khả năng nhận diện hoặc profiling sau khi thay ID?**
- **Điều gì xảy ra khi token/key/vault thay đổi, lỗi hoặc bị lộ?**
- **Các bản sao, quyền, retention và workflow xóa được kiểm chứng thế nào?**

Không cần tự đặt một thời hạn pháp lý chung, thuật toán mật mã tự chế hoặc tự khẳng định dữ liệu đã trở thành anonymous.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| “Hash email là đã ẩn danh.” | Dễ đối chiếu, dùng chung giá trị để tracking | Đánh giá đầu vào, key/scope và khả năng nhận diện lại |
| “Bỏ tên là dữ liệu không liên quan cá nhân.” | ID, hành vi và thuộc tính hiếm vẫn có thể định danh | Rà soát gián tiếp và dữ liệu kết hợp |
| “Pseudonymization nghĩa là phải có một token global.” | Cho phép ghép hồ sơ xuyên mục đích | Scope theo purpose/recipient/period |
| “Token ngẫu nhiên thì công khai được.” | Token ổn định vẫn cho phép profile và join | Phân loại, hạn quyền, TTL và export |
| “Mapping vault có mã hóa nên analyst đọc được.” | Biến pseudonym thành định danh dễ tra | Tách quyền vault khỏi dataset |
| “Người có quyền dùng KMS được phép đọc hồ sơ.” | Lẫn key permission với authorization nghiệp vụ | Kiểm tra actor, object, purpose ở server |
| “Chỉ cần pseudonymize một cột.” | Raw ID khác, log và vendor vẫn có thể liên kết | Field minimization và data map toàn luồng |
| “Cùng token gửi cho mọi đối tác giúp đỡ phức tạp.” | Bên nhận dễ nối hành vi | Recipient-scoped token hoặc aggregate |
| “Không có mapping nên chắc là anonymous.” | Quasi-identifier hoặc dữ liệu nguồn khác còn liên kết | Đánh giá re-identification theo ngữ cảnh |
| “Đã pseudonymize nên giữ mãi.” | Tăng lịch sử hành vi và bản sao | Retention theo purpose và deletion workflow |
| “Rotation không ảnh hưởng dữ liệu.” | Mất join hoặc tạo crosswalk mới rủi ro | Key/token versioning, migration có kiểm soát |
| “Vault lỗi thì dùng customer ID gốc cho analytics.” | Lộ danh tính theo fail-open | Fallback phù hợp, không vượt policy |
| “Thay tên trong production dump là đủ cho test.” | Dữ liệu hành vi/vị trí vẫn là dữ liệu người thật | Ưu tiên synthetic data và review ngoại lệ |
| “Xóa mapping là đã xóa mọi personal data.” | Dataset, cache, backup, export và khả năng suy luận còn | Kiểm kê/kiểm chứng xóa theo từng asset |
| “Pseudonym là credential để truy cập dữ liệu.” | Ai biết mã có thể truy cập hồ sơ nếu API yếu | Authorization riêng, không tin mã làm bằng chứng |
| “Có schema JSON nên dữ liệu đã giảm.” | Field tự do hoặc đầy đủ profile còn trong payload | Allowlist, test giá trị và đường lỗi |
| “Báo cáo aggregate luôn an toàn công bố.” | Nhóm nhỏ có thể tiết lộ cá nhân | Đánh giá nhóm nhỏ, drill-down và dữ liệu kết hợp |

## 21. Checklist triển khai pseudonymization có kiểm soát

- [ ] Đã xác định purpose và chứng minh khi nào cần liên kết cấp cá nhân, khi nào có thể aggregate.
- [ ] Đã kiểm kê source, dataset downstream, mapping, khóa, log, cache, queue, export, backup, vendor và test.
- [ ] Đã phân loại định danh trực tiếp/gián tiếp, quasi-identifiers và dữ liệu suy luận.
- [ ] Có threat model nêu ai nhìn thấy dataset và người nào cần/không cần định danh thật.
- [ ] Đã chọn scope pseudonym theo purpose, tenant, recipient và kỳ thời gian phù hợp.
- [ ] Không dùng hash không khóa của email/phone như giải pháp ẩn danh mặc định.
- [ ] Với token ngẫu nhiên, có cơ chế sinh khó đoán, mapping vault và kiểm soát uniqueness/scope.
- [ ] Với cơ chế có khóa, có key management, hạn quyền, versioning và phương án rotation.
- [ ] Mapping/khóa được tách khỏi dataset sử dụng pseudonym; không cấp quyền tra ngược cho mọi reader.
- [ ] Quyền tạo mã, đọc dữ liệu, tra ngược, quản trị khóa và export được phân biệt.
- [ ] Workflow re-identification kiểm tra actor, object, purpose, scope và ghi audit metadata.
- [ ] API/event/warehouse không mang định danh gốc và trường dư ngoài purpose.
- [ ] Đã đánh giá khả năng join, profile, suy luận từ thời gian/vị trí/thuộc tính hiếm sau khi đổi ID.
- [ ] Gateway, SDK, log, tracing, exception, SQL, DLQ và collector không tạo bản sao raw ID trái policy.
- [ ] Có hướng dẫn cho đối tác và scope theo bên nhận; không chia sẻ mapping/global pseudonym ngoài nhu cầu.
- [ ] Staging và test ưu tiên dữ liệu synthetic, không truy cập vault/khóa production mặc định.
- [ ] Có retention và deletion path riêng cho nguồn, dataset pseudonymized, mapping/khóa và bản sao.
- [ ] Restore backup không làm sống lại quyền hoặc dữ liệu đã hết hạn/xóa hợp lệ.
- [ ] Có quy trình ứng cứu khi vault/key/token bị lộ và đánh giá tác động của rotation/migration.
- [ ] Đã kiểm thử scope isolation, IAM, fallback, data contract, export, log, retention và restore.
- [ ] Có owner, policy version, review trigger, trạng thái xác minh và bằng chứng cho từng luồng.

**Ghi nhớ:** **Pseudonymize dữ liệu là giảm quyền tiếp xúc với thông tin nhận diện, không phải tự động xóa bản chất dữ liệu cá nhân.** Thiết kế tốt phải xác định **mục đích cần liên kết, phạm vi pseudonym, nơi giữ thông tin tra ngược, quyền giải mã/tra mapping và nguy cơ suy luận từ dữ liệu còn lại**. Hiệu quả bền vững chỉ có khi kết hợp **tối thiểu hóa field, phân quyền, bảo vệ log và bản sao, giới hạn chia sẻ, retention và xóa** trên toàn bộ vòng đời.
