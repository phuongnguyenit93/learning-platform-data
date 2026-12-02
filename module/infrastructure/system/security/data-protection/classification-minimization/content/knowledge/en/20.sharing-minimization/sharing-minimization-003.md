# Recipient cần gì: Xác định tập dữ liệu tối thiểu trước khi chia sẻ

> **Chương:** Minimization chia sẻ  
> **Bối cảnh học tập:** Trong quản trị phân loại và tối thiểu hóa dữ liệu, mỗi hoạt động chia sẻ phải xuất phát từ mục đích và nhiệm vụ thực tế của bên nhận. Nhãn nhạy cảm, quyền truy cập, masking, giới hạn phạm vi chia sẻ, retention, xóa, bảo vệ log và các bản sao cần được thiết kế thống nhất từ nguồn đến đích.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích câu hỏi **“Recipient cần gì?”** dưới góc độ tối thiểu hóa: bên nhận cần **kết quả, thuộc tính hoặc chứng cứ nào** để thực hiện đúng nhiệm vụ đã được xác định?
2. Phân biệt **người nhận (recipient)**, người yêu cầu, chủ thể dữ liệu, hệ thống trung gian, người xử lý dữ liệu thay mặt tổ chức và bên nhận tiếp theo; tránh đồng nhất mọi dịch vụ có kết nối kỹ thuật với người được quyền nhận toàn bộ dữ liệu.
3. Thiết kế **recipient–purpose–task–data matrix** để xác định loại dữ liệu, trường, bản ghi, độ chính xác, thời điểm, tần suất, điều kiện và vòng đời phù hợp với từng bên nhận.
4. Chuyển một yêu cầu mơ hồ như “gửi thông tin khách hàng” thành **data contract theo mục đích**, có allowlist trường, lọc row, mức chi tiết, người nhận được duyệt, giới hạn export và khả năng kiểm chứng.
5. Áp dụng các phương án ít dữ liệu hơn: **không chia sẻ, kết quả xác minh, projection, masking, coarsening, aggregation, tokenization và tra cứu theo yêu cầu**.
6. Phân biệt nhãn phân loại và mục đích với quyền thực thi; biết cách kiểm tra actor, resource, relationship, recipient, thời điểm và điều kiện thay đổi.
7. Kiểm soát API, event, file, email, object storage, webhook, nhà cung cấp bên ngoài, log, cache, backup, dữ liệu test và quá trình xóa liên quan tới chia sẻ.
8. Viết pseudo policy-as-code, giả mã kiểm tra phạm vi, ví dụ hợp đồng JSON và bộ test end-to-end để chứng minh mỗi bên chỉ nhận thông tin thật sự cần.

## 1. “Recipient cần gì?” là câu hỏi về kết quả công việc

**Recipient** là người, nhóm, tổ chức hoặc hệ thống **nhận hoặc có khả năng tiếp cận dữ liệu** qua một luồng chia sẻ cụ thể. Bên nhận có thể là một nhân viên, dịch vụ nội bộ, đối tác, nhà cung cấp công nghệ, người dùng có quyền hoặc một endpoint tiếp nhận dữ liệu.

**Tối thiểu hóa chia sẻ** yêu cầu xác định dữ liệu cần thiết để recipient thực hiện một nhiệm vụ đã được phép, thay vì hỏi **“nguồn có những trường nào để gửi?”**.

Ví dụ: hệ thống thương mại có `CustomerProfile` gồm tên, email, điện thoại, địa chỉ, thông tin thanh toán, ghi chú chăm sóc và lịch sử đơn. Dịch vụ vận chuyển muốn biết **nơi giao, liên hệ khi giao và mã kiện hàng**. Nó không vì thế cần thông tin thanh toán hoặc lịch sử hỗ trợ. Một dịch vụ thống kê vùng có thể chỉ cần **mã vùng và số lượng đơn**, không cần bất kỳ thông tin liên hệ nào.

Câu hỏi **“recipient cần gì?”** cần trả lời đồng thời:

- Recipient cần hoàn thành **đầu ra hoặc quyết định nghiệp vụ** nào?
- Cần dữ liệu **gốc hay chỉ một kết quả ít chi tiết hơn**?
- Cần cho **những bản ghi nào**, ở **thời điểm** và **tần suất** nào?
- Trường nào **thực sự không thể bỏ** mà vẫn hoàn thành nhiệm vụ?
- Có được sử dụng tiếp, chia sẻ tiếp, lưu lại hoặc kết hợp với dữ liệu khác không?
- Khi nhiệm vụ kết thúc, **quyền và bản sao** cần thay đổi thế nào?

### 1.1. Chia sẻ quá mức gây rủi ro gì?

Một payload có nhiều dữ liệu hơn nhu cầu có thể làm:

1. Mở rộng số hệ thống và con người có thể đọc dữ liệu nhạy cảm.
2. Tạo thêm bản sao trong database của consumer, queue, DLQ, log, trace, email, backup, export hoặc môi trường test.
3. Tăng khả năng liên kết nhiều nguồn để suy ra thông tin không dự kiến.
4. Khó thu hồi quyền hoặc xử lý yêu cầu xóa khi dữ liệu đã đi qua nhiều bên nhận.
5. Làm người nhận vô tình dùng dữ liệu cho mục đích thứ cấp chưa được đánh giá.
6. Tăng phạm vi ảnh hưởng của sự cố bảo mật, dù luồng chia sẻ ban đầu có xác thực.
7. Đẩy trách nhiệm phân loại và retention xuống một consumer không đủ ngữ cảnh.

**Mã hóa đường truyền không làm dữ liệu thừa trở nên cần thiết.** Cách kiểm soát hiệu quả nhất thường là **không gửi những trường không cần ngay từ đầu**.

## 2. Phân biệt các vai trò trong một hoạt động chia sẻ

Một hoạt động chia sẻ có thể có nhiều vai trò:

| Vai trò | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Data subject / chủ thể liên quan** | Dữ liệu nói về ai? | Người nhận hàng |
| **Data owner / chủ trách nhiệm** | Ai quyết định mục đích và phạm vi trong tổ chức? | Chủ nghiệp vụ vận hành đơn hàng |
| **Requester / actor** | Ai đang yêu cầu mở luồng chia sẻ? | Service đặt hàng hoặc nhân viên hỗ trợ |
| **Producer / nguồn gửi** | Thành phần nào tạo payload? | Order Service |
| **Recipient / bên nhận** | Ai thực sự tiếp cận nội dung? | Shipping Service, nhà vận chuyển |
| **Processor / đơn vị xử lý theo chỉ dẫn** | Ai xử lý dữ liệu thay mặt bên có trách nhiệm theo mô hình thực tế? | Nhà cung cấp dịch vụ được giao nhiệm vụ |
| **Sub-recipient / bên nhận tiếp theo** | Sau recipient chính, dữ liệu còn đi tới đâu? | Dịch vụ giao tiếp/đối tác được ủy quyền |
| **Operator / người vận hành kỹ thuật** | Ai có thể xem dữ liệu qua log, console, file? | SRE, nhân viên quản trị |
| **Policy reviewer** | Ai đánh giá và duyệt phạm vi? | Data owner, security/privacy hoặc chuyên trách |

Các thuật ngữ pháp lý như **controller** và **processor** có định nghĩa riêng theo khuôn khổ áp dụng. **Không tự suy vai trò pháp lý từ tên service** hoặc từ việc hệ thống nằm nội bộ; cần bộ phận có thẩm quyền xác minh khi cần.

### 2.1. Người nhận kỹ thuật khác người được sử dụng dữ liệu

Một webhook endpoint có thể nằm trong hạ tầng của đối tác. Nhưng **khả năng nhận HTTP request** không chứng minh mọi nhân viên của đối tác đều được xem payload, càng không chứng minh đối tác được dùng cho mục đích mới.

Tương tự, một message broker có thể chuyển payload qua nhiều consumer. **Topic subscription** chỉ là cơ chế kỹ thuật; nó không thay thế quyết định **consumer nào cần trường nào**.

### 2.2. Khi recipient là người dùng có quyền nhận dữ liệu

Người dùng hoặc người đại diện được xác minh có thể có quyền nhận một tập thông tin nhất định. Cần xác định phạm vi thực tế của yêu cầu, xác minh danh tính và quan hệ, điều kiện áp dụng, cũng như cách tránh vô tình cung cấp dữ liệu của người thứ ba trong cùng hồ sơ. Không áp dụng một luật loại trừ mọi thông tin hoặc một quyền truy cập mặc định cho mọi trường hợp.

## 3. Bắt đầu từ tác vụ: “Cần làm gì?” trước “Cần cột nào?”

Trình tự xem xét phù hợp:

1. **Mô tả tác vụ:** đầu ra có thể quan sát là gì?
2. **Xác nhận mục đích:** tác vụ nằm trong mục đích đã được đánh giá và phê duyệt?
3. **Xác định recipient:** bên nào trực tiếp thực hiện tác vụ, bên nào chỉ trung chuyển?
4. **Thiết kế dữ liệu ít nhất:** có thể hoàn thành bằng status, mã tham chiếu, aggregate hoặc truy vấn có quyền không?
5. **Bổ sung trường theo sự cần thiết:** chỉ thêm khi thiếu trường dẫn tới thất bại nghiệp vụ xác minh được.
6. **Giới hạn dòng và thời gian:** chỉ đối tượng liên quan, đúng trạng thái workflow.
7. **Định nghĩa nghĩa vụ downstream:** không dùng tiếp, không gửi tiếp, quyền, retention/xóa và xử lý sự cố.
8. **Kiểm chứng runtime:** xem payload, file, log, bản sao và nơi lưu thực tế.

### 3.1. Mẫu phát biểu yêu cầu đủ cụ thể

> Service **shipping-notification** cần nhận **orderRef, trạng thái giao dự kiến và notificationChannelRef** để **gửi thông báo trạng thái cho các đơn đang giao**, chỉ trong **thời gian xử lý giao hàng**, cho **tenant được giao**, với **retention theo lifecycle thông báo đã duyệt**. Service không nhận địa chỉ đầy đủ, giấy tờ nhận dạng hoặc ghi chú thanh toán.

Mẫu này tốt hơn câu **“gửi Customer object sang notification service”** vì xác định được **recipient, mục đích, trường, điều kiện và điều không được chia sẻ**.

### 3.2. Bằng chứng của tính cần thiết

Một lời giải thích “sẽ hữu ích” chưa đủ. Bằng chứng có thể là:

- yêu cầu nghiệp vụ rõ, có owner phê duyệt;
- contract của một luồng đang hoạt động;
- test chứng minh không có trường đó tác vụ không hoàn thành;
- yêu cầu báo cáo/chứng từ cụ thể đã xác minh;
- đánh giá tác động nếu dùng dữ liệu ít chi tiết hơn;
- phương án dự phòng hợp lệ cho trường hợp cần thêm dữ liệu.

Không nên chỉ dựa vào tỷ lệ consumer đã từng đọc field: một trường có thể được ghi vào analytics mà chưa từng thực sự cần cho mục đích ban đầu.

## 4. Ma trận recipient–purpose–data: Công cụ cốt lõi

Một ma trận cơ bản giúp mọi nhóm thống nhất **bên nào cần gì, vì sao và trong bao lâu**.

| Recipient | Mục đích/tác vụ | Tập thông tin tối thiểu tham khảo | Không cần mặc định |
| --- | --- | --- | --- |
| Shipping Service | Giao kiện hàng đang được giao | Mã kiện, địa điểm giao cần thiết, kênh liên hệ nếu cần | Lịch sử thanh toán, hồ sơ khách đầy đủ |
| Notification Service | Gửi thông báo trạng thái | NotificationRef, kênh đã chọn, nội dung trạng thái | Địa chỉ gốc, ảnh giấy tờ |
| Assigned Support | Hỗ trợ một vụ việc | Mã vụ việc, trạng thái, một số field đã che | Mọi đơn ngoài assignment |
| Reconciliation Service | Đối soát khoản thanh toán | TransactionRef, số tiền, mã trạng thái | Ghi chú sức khỏe, danh sách liên lạc |
| Fraud-review team | Xem xét cảnh báo xác định | Tín hiệu/records được duyệt cho đúng case | Toàn bộ hồ sơ cho mọi thành viên |
| Analytics Warehouse | Báo cáo số đơn theo vùng | Region, kỳ, count/aggregate | Raw name, phone, full address |
| SRE | Chẩn đoán lỗi | Correlation ID, error code, thời điểm | Raw request body chứa PII |
| QA/Test | Kiểm tra định dạng hợp đồng | Synthetic fixtures và trường giả | Snapshot production nguyên bản |
| Bên nhận chứng từ hợp lệ | Nhận hồ sơ trong phạm vi yêu cầu | Tài liệu/phiên bản cần, nội dung đã đánh giá | Hồ sơ của người khác, file ngoài yêu cầu |
| OCR/verification provider | Xác minh trường cụ thể | Chỉ input/region cần cho tác vụ nếu khả thi | Toàn bộ kho hồ sơ, dữ liệu unrelated |

Ma trận là **ví dụ**, không tự động hợp lệ cho mọi tổ chức. Nó cần **asset ID, policy version, schema version, owner, điều kiện, data category, classification và retention** ở bản áp dụng thật.

### 4.1. Mỗi hàng cần ràng buộc ngữ cảnh

Không dừng ở cột “Shipping Service được đọc phone”. Bản đầy đủ cần xác định:

- đơn nào, thuộc tenant nào, được giao cho đối tác nào;
- trạng thái **đang giao** hay đơn đã hoàn tất;
- người nhận cần raw phone hay **relay/call proxy** đủ;
- một người giao nhận hay toàn bộ công ty có quyền;
- truy cập theo yêu cầu hay gửi hàng loạt định kỳ;
- lúc nào quyền hết hiệu lực;
- phone có bị ghi vào log hoặc cache ở consumer không.

Một ma trận thiếu ngữ cảnh có thể trở thành **allowlist quá rộng**.

## 5. Phân tách “cần giá trị” và “cần kết quả”

Nhiều hoạt động không cần xem bằng chứng nguyên gốc, mà chỉ cần **kết quả đã được xác minh**.

| Recipient hỏi về | Dữ liệu gốc có thể quá mức | Dữ liệu thay thế có thể đủ |
| --- | --- | --- |
| Người này đủ điều kiện tuổi không? | Ngày/tháng/năm sinh chính xác | `ageEligibilityStatus` hoặc cờ theo ngưỡng được duyệt |
| Tài liệu hợp lệ không? | Toàn bộ ảnh tài liệu, OCR text | `verificationRef`, trạng thái, thời điểm |
| Có thể giao hàng tới vùng này không? | Full address | Mã vùng/khả năng phục vụ |
| Một đơn đã thanh toán chưa? | Chi tiết phương tiện thanh toán | `paymentStatus`, transactionRef |
| Tỷ lệ xử lý thành công là bao nhiêu? | Từng bản ghi có định danh | Count và aggregate theo kỳ |
| Có cần liên hệ khách không? | Số điện thoại gốc cho mọi service | Token/kênh relay hoặc contact capability có hạn |
| Có lỗi xảy ra không? | Toàn request/response | Error code, traceRef, bước xử lý |
| Có quyền hành động không? | Hồ sơ identity đầy đủ | Quyết định authorization với phạm vi, thời hạn |

**Thay thế không có nghĩa là luôn vô danh.** Một trạng thái xét nghiệm hoặc cờ xác minh gắn với mã hồ sơ vẫn có thể tiết lộ thông tin nhạy cảm. Đánh giá category/classification và khả năng liên kết của **dữ liệu dẫn xuất**, không tự hạ nhãn.

### 5.1. Nguyên tắc giảm qua từng bước

Thử lần lượt:

1. **Không chia sẻ:** recipient tự thực hiện được với kết quả đã có?
2. **Chỉ gửi status/answer:** một kết luận do nguồn đáng tin xác minh có đủ?
3. **Gửi tham chiếu:** recipient có thể gọi API theo nhiệm vụ thay vì nhận bản sao?
4. **Gửi trường được chiếu (projection):** chỉ tập field rõ.
5. **Giảm độ chính xác:** mã vùng thay địa chỉ, tháng thay ngày.
6. **Mask/token hóa:** nếu vẫn cần phân biệt hoặc liên kết theo điều kiện.
7. **Raw data có giới hạn:** chỉ khi thật sự cần và có quyền, purpose, thời hạn, audit.

Thứ tự trên là **khung đánh giá**, không phải quy tắc cứng: ví dụ, mã tham chiếu tạo lookup mới có thể không phù hợp nếu làm tăng truy cập không cần thiết. Cần đánh giá toàn đường dữ liệu.

## 6. Mức hạt tối thiểu: Record, field, precision, time

**Tối thiểu hóa chia sẻ** gồm nhiều lớp độc lập:

| Lớp | Câu hỏi | Ví dụ kiểm soát |
| --- | --- | --- |
| **Asset** | Chia sẻ dataset nào? | Chỉ đơn hàng, không cả CustomerProfile |
| **Record/row** | Chia sẻ hồ sơ nào? | Đơn đã giao cho recipient |
| **Field/column** | Chia sẻ thuộc tính nào? | orderRef, status, deliveryWindow |
| **Precision** | Cần chi tiết tới đâu? | Region code, không full address |
| **Time** | Dữ liệu ở khoảng nào và tới khi nào? | Chỉ trong chuyến giao đang hoạt động |
| **Frequency** | Push mọi sự kiện hay tra cứu khi cần? | On-demand khi mở tác vụ |
| **Recipient count** | Một dịch vụ hay mọi subscriber? | Chỉ service đã đăng ký và duyệt |
| **Purpose** | Dùng cho đúng một nghiệp vụ nào? | Delivery, không marketing |
| **Lifecycle** | Bản sao sống bao lâu? | TTL gắn với nhiệm vụ, xử lý sau kết thúc |

Một payload chỉ có 2 trường nhưng gửi **tất cả khách hàng** vẫn không tối thiểu. Một file nhỏ chứa một ảnh giấy tờ cũng không an toàn chỉ vì kích thước thấp.

### 6.1. Chia sẻ ít quá cũng có thể gây tác hại

Không nên cố xóa mọi field mà bất chấp việc người nhận không thể hoàn thành nhiệm vụ hoặc gây rủi ro an toàn. Ví dụ dịch vụ cứu trợ hoặc chăm sóc đã được phê duyệt có thể thực sự cần một thông tin cụ thể kịp thời. **Tính cần thiết** được đánh giá theo mục đích, quyền và tác động thực, không theo số trường ít nhất tuyệt đối.

## 7. Tập dữ liệu cần thiết phụ thuộc tình trạng nghiệp vụ

Một số trường chỉ cần trong **một trạng thái workflow**:

- Trước giao hàng: cần xác định vùng phục vụ hoặc điểm giao.
- Trong giao hàng: có thể cần địa chỉ và kênh liên hệ.
- Sau giao hàng: dịch vụ vận chuyển không còn cần truy cập raw contact cho nhiệm vụ cũ, trừ quy trình riêng đã duyệt.
- Khi có khiếu nại: người được giao xử lý có thể cần đúng các chứng cứ liên quan vụ việc.
- Khi kết thúc vụ việc: quyền truy cập và bản tạm cần được thu hồi/xử lý theo lifecycle.
- Khi tạo báo cáo: analytics chỉ cần kết quả tổng hợp hoặc chỉ số được phê duyệt.

Đừng tạo một nhãn `purpose=delivery` rồi coi như quyền truy cập vĩnh viễn tới mọi trường trong suốt vòng đời khách hàng.

### 7.1. Khả năng “just-in-time access”

Thay vì gửi full address vào mọi event, recipient có thể lấy **địa chỉ cần thiết đúng lúc giao**, từ API có kiểm tra **đơn được giao, actor, thời điểm và purpose**. Điều này giảm bản sao ở những consumer chưa thực sự bắt đầu tác vụ.

Nhược điểm là cần xử lý tính sẵn sàng, timeout và hoạt động offline; nếu cần cache offline, phải có **phạm vi, mã hóa, TTL, thu hồi và cleanup** tương ứng. Không mặc định một mô hình phù hợp cho mọi môi trường.

## 8. Phân loại dữ liệu và nhãn ảnh hưởng tới chia sẻ ra sao?

Nhãn có thể mô tả **data category**, **classification**, **mục đích**, **recipient scope**, **identifiability** và **retention**. Những chiều này không thay thế nhau.

Ví dụ metadata minh họa:

~~~yaml
asset_id: commerce/orders/recipient_phone
asset_version: schema-v5
data_category: personal.contact.phone
classification: confidential
approved_purposes:
  - active_delivery
approved_recipients:
  - assigned_shipping_service
sharing_precision: contact_relay_preferred
retention_policy_ref: reviewed_contact_lifecycle
review_state: confirmed
~~~

Một service có clearance tương đương Confidential **không tự được đọc tất cả số điện thoại Confidential**. Cần purpose, relationship, action và row scope.

### 8.1. Nhãn thiếu hoặc mâu thuẫn

- Field chưa có nhãn: **không suy ra Public**.
- Scanner và owner phân loại khác nhau: cần review nguồn chứng cứ, không “last write wins”.
- Container Internal nhưng field Restricted: không tự lấy nhãn thấp của container áp cho field.
- Bản OCR từ ảnh Restricted lại gắn Public: phải xác minh nội dung text, pixel, metadata và lineage.
- Hai taxonomy khác nhau: cần mapping đã được duyệt, không tự so chuỗi.
- Purpose/recipient xung đột: không dùng phép “chọn mức cao nhất” hoặc hợp nhất allowlist.

Trong thời gian review, áp dụng kiểm soát tạm phù hợp rủi ro, ưu tiên **không mở luồng chia sẻ mới chưa được duyệt** mà vẫn có phương án cho nhiệm vụ thiết yếu.

### 8.2. Kế thừa nhãn qua bản sao và dẫn xuất

Một cột nguyên bản sang event, file hay warehouse **không tự mất nhãn**. Hash, tokenization, masking hoặc aggregation có thể thay đổi tính nhạy cảm, nhưng phải đánh giá khả năng liên kết và những bảng ánh xạ còn tồn tại trước khi thay mức bảo vệ của **bản dẫn xuất**. Không thay nhãn của nguồn chỉ vì một đầu ra đã được giảm chi tiết.

## 9. Ma trận “cần”, “không cần”, “chỉ cần khi”

Một ma trận review chi tiết hơn nên có ba loại quyết định:

| Trường dữ liệu | Shipping recipient | Notification recipient | Analytics recipient |
| --- | --- | --- | --- |
| Order reference | Cần để đối chiếu kiện hàng | Có thể cần mã tham chiếu | Thường không cần mã cá nhân khi tổng hợp |
| Delivery status | Cần | Cần | Dùng trạng thái đã tổng hợp |
| Delivery location | Có điều kiện, theo chuyến giao | Không cần | Chỉ vùng tổng hợp nếu phù hợp |
| Raw phone | Chỉ khi không có giải pháp liên hệ ít dữ liệu hơn | Không cần nếu có notificationRef | Không cần |
| Email | Không mặc định cần | Chỉ khi kênh gửi yêu cầu, qua cơ chế phù hợp | Không cần |
| Payment method details | Không cần | Không cần | Không cần |
| Delivery note | Có điều kiện, text tối thiểu cho chuyến giao | Không cần | Không cần |
| Identity document image | Không cần trong giao thông thường | Không cần | Không cần |
| Region code | Có thể cần để định tuyến | Không cần cho thông báo đơn | Có thể cần trong aggregate |
| Aggregate order count | Không cần | Không cần | Cần cho báo cáo |
| Case-specific evidence | Chỉ nếu có nhiệm vụ riêng được duyệt | Không cần | Không cần |

**“Không cần”** nghĩa là không gửi trong **luồng đang đánh giá**, không kết luận dữ liệu đó không bao giờ hợp lệ ở mọi quy trình. Một trường **“có điều kiện”** phải đi kèm trigger, thời gian, actor và bằng chứng phê duyệt rõ ràng.

## 10. Recipient-specific data contract

Dùng **hợp đồng dữ liệu riêng cho từng purpose/recipient**, không xuất nguyên đối tượng domain.

Ví dụ dữ liệu nguồn:

~~~json
{
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "recipientName": "DEMO-NAME",
  "recipientPhone": "DEMO-PHONE",
  "deliveryAddress": "DEMO-FULL-ADDRESS",
  "deliveryRegion": "REGION-DEMO",
  "paymentMethod": "CARD",
  "freeTextNote": "DEMO-NOTE",
  "customerHistoryRef": "HISTORY-DEMO"
}
~~~

Một contract thông báo trạng thái có thể chỉ gồm:

~~~json
{
  "eventType": "OrderDeliveryStatusChanged",
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-022"
}
~~~

Contract cho báo cáo tổng hợp:

~~~json
{
  "reportPeriod": "WEEK-DEMO-04",
  "regionCode": "REGION-DEMO",
  "totalOrders": 120,
  "lateOrders": 9
}
~~~

Contract cho shipping worker được giao có thể nhận `deliveryLocationRef` và kênh liên hệ được kiểm soát, thay vì toàn bộ CustomerProfile.

### 10.1. Điều kiện của contract

Một contract chia sẻ nên nêu:

| Thành phần | Mô tả |
| --- | --- |
| `contract_id/version` | Danh tính và version schema/điều kiện |
| `purpose_ref` | Mục đích cụ thể được duyệt |
| `producer` và `recipient` | Danh tính dịch vụ/bên nhận |
| `asset_source` | Dataset và lineage |
| `allowed_fields` | Allowlist trường xuất hiện |
| `forbidden_fields` | Trường tuyệt đối không có trong luồng này |
| `row_scope` | Tenant, assignment, case, trạng thái |
| `precision` | Raw, masked, coarsened, aggregate |
| `authorization` | Actor/recipient/relationship và action |
| `retention_ref` | Vòng đời bản sao ở consumer |
| `onward_sharing` | Điều kiện chia sẻ tiếp |
| `audit_requirements` | Bằng chứng tối thiểu |
| `change_review` | Khi nào phải đánh giá lại |

### 10.2. Không coi việc đăng ký schema là phê duyệt chia sẻ

Schema registry cho biết payload có những trường nào; nó không tự chứng minh recipient được phép nhận. Một trường mới được thêm vào DTO **không nên tự xuất hiện** ở event của mọi consumer nếu chưa review purpose, nhãn và phạm vi.

## 11. Chọn mô hình chia sẻ: push, pull, reference, aggregate

Mỗi mô hình có đặc tính minimization khác nhau:

| Kiểu | Recipient nhận gì | Ưu điểm | Cần kiểm soát |
| --- | --- | --- | --- |
| **Push full payload** | Bản ghi gửi trước | Giảm số lần gọi trong một số hệ thống | Dễ tạo bản sao không cần |
| **Push projected event** | Chỉ field cần cho consumer | Tập trường rõ, ít dữ liệu hơn | Topic subscriptions và replay |
| **Pull by reference** | Mã tham chiếu, lấy dữ liệu khi cần | Quyền được đánh giá khi đọc, giảm push rộng | Endpoint, TTL, offline, giới hạn query |
| **Capability-based access** | Quyền truy cập giới hạn tài nguyên/thời gian | Truy cập đúng tác vụ | Token/URL bị chia sẻ, thu hồi |
| **Aggregate report** | Số liệu nhóm | Giảm dữ liệu cá nhân trực tiếp | Nhóm nhỏ, suy luận qua truy vấn |
| **Verified answer** | Cờ/trạng thái kết luận | Không phát raw evidence | Bảo đảm tính đúng và bảo vệ trạng thái |
| **Secure view / query** | Truy vấn trên nguồn được kiểm soát | Không cần tạo file ở recipient | PEP, row/field/tenant và audit |
| **File export** | Bản sao có thể giữ lâu | Phù hợp tác vụ cần hồ sơ/offline | Phê duyệt, giới hạn nội dung, distribution/lifecycle |

Không có mô hình luôn tốt nhất. **Mục đích, khả năng kết nối, khôi phục lỗi, độ trễ và tính thiết yếu của tác vụ** quyết định lựa chọn; mọi mô hình vẫn cần ràng buộc recipient và lượng dữ liệu.

### 11.1. Quyết định dựa vào ranh giới tin cậy

Nếu recipient là dịch vụ bên thứ ba, đường chia sẻ cần đánh giá thêm khả năng kiểm soát sau khi dữ liệu đến nơi. Việc API nội bộ cùng mạng không đủ chứng minh các nhân viên/service khác trong cùng tổ chức được chia sẻ mọi dữ liệu. **Nội bộ vẫn là một ranh giới phân quyền có ý nghĩa**.

## 12. Quyền của recipient: actor, action, resource và purpose

**Recipient cần dữ liệu** chưa đồng nghĩa với **recipient được cấp quyền tự do lấy dữ liệu**. Authorization phải xét:

~~~text
Allow share iff
  producer is authorized to disclose
  AND recipient identity is verified
  AND recipient is approved for this purpose
  AND resource/record belongs to approved scope
  AND requested fields and precision are necessary
  AND action and timing are permitted
  AND policy obligations can be enforced
~~~

Ví dụ:

- Shipping Service cần địa chỉ **đơn đang giao được phân công**.
- Support chỉ cần masked phone **đơn do mình xử lý**.
- Analytics cần count theo vùng **trong kỳ được duyệt**.
- Một service account có quyền rộng với database **không thay thế** điều kiện kiểm tra recipient và purpose.

### 12.1. Không tin dữ liệu tự khai từ client

Không tự cấp quyền nếu client gửi `recipient=approved`, `purpose=delivery`, `classification=public` hoặc `tenantId` không được đối chiếu. Server lấy identity, role, relationship, trạng thái nhiệm vụ và nhãn từ **nguồn tin cậy có quản trị**.

### 12.2. PEP/PDP và enforcement

Trong một kiến trúc có policy engine:

- **PAP:** quản trị chính sách và phiên bản.
- **PDP:** quyết định có được chia sẻ tập dữ liệu theo recipient/purpose hay không.
- **PIP:** cung cấp labels, actor, relationship, recipient registry và workflow state.
- **PEP:** tại API, producer, worker, download endpoint hoặc DB adapter, thực thi lọc row/field, masking, giới hạn lượng và audit.

Nếu PDP trả **ALLOW với nghĩa vụ mask phone** nhưng PEP gửi raw phone, chính sách **không được thực thi đúng**. Boolean ALLOW không đủ nếu đầu ra còn chứa dữ liệu ngoài scope.

## 13. Thiết kế kiến trúc tối thiểu hóa chia sẻ

~~~mermaid
flowchart TD
    A[(Dữ liệu nguồn có nhãn)] --> B[Producer nhận yêu cầu tác vụ]
    B --> C[PIP: identity, purpose, recipient, labels, assignment]
    C --> D[PDP: quyết định chia sẻ]
    D --> E{Cho phép đúng scope?}
    E -->|Không| F[Deny/review + audit tối thiểu]
    E -->|Có| G[PEP: row/field projection + giảm chi tiết]
    G --> H{Loại kết quả}
    H -->|Status/reference| I[Thông tin tối thiểu]
    H -->|Aggregate| J[Số liệu đã đánh giá]
    H -->|Raw có điều kiện| K[Phạm vi và quyền tăng cường]
    I --> L[Contract cho đúng recipient]
    J --> L
    K --> L
    L --> M[Secure transport + consumer controls]
    M --> N[Retention, quyền dùng tiếp, audit và xóa]
~~~

### 13.1. Nguyên tắc “enforce before egress”

Lọc và giảm dữ liệu **trước khi payload đi ra ranh giới producer**. Nếu một ứng dụng serialize nguyên domain object rồi để recipient tự bỏ field không cần, các bản sao **trong broker, proxy, logger, APM, DLQ và cache** đã có thể chứa thông tin thừa.

### 13.2. Giảm rò rỉ qua lỗi

Không chỉ kiểm tra response thành công. Validation error, stack trace, retry payload, dead-letter queue, tracing baggage và debug logs có thể ghi raw body dù đường chính đã dùng DTO tối thiểu.

## 14. Giới hạn danh sách bản ghi và truy cập hàng loạt

Một recipient có quyền nhận **trạng thái đơn** vẫn không tự được nhận trạng thái của **mọi đơn hàng**. Có thể áp dụng:

- row scope theo tenant, owner, assignment và trạng thái;
- kỳ dữ liệu cần thiết;
- danh sách case được phê duyệt;
- giới hạn số record theo request và tổng kỳ;
- kiểm tra API pagination để tránh gom toàn tập;
- kiểm soát bulk export riêng với read đơn lẻ;
- giới hạn người nhận và luồng subscription;
- theo dõi truy vấn lặp tạo số lượng dữ liệu lớn.

### 14.1. Ví dụ truy vấn có ràng buộc

~~~sql
-- Minh họa: trusted_* được xác minh ở server.
-- Quyền chia sẻ cho recipient phải được kiểm tra riêng.
SELECT
    o.order_ref,
    o.status,
    o.delivery_region
FROM orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.order_ref = :approved_order_ref
  AND EXISTS (
      SELECT 1
      FROM shipping_assignments AS a
      WHERE a.order_ref = o.order_ref
        AND a.shipping_service_id = :trusted_recipient_id
        AND a.active = TRUE
  );
~~~

Truy vấn này không gửi địa chỉ gốc. Một bước tiếp theo theo nhiệm vụ được duyệt mới có thể trả địa chỉ cần thiết. Không dùng `SELECT *` rồi lọc ở client.

### 14.2. Bulk access có thể bị chia nhỏ

Giới hạn 100 bản ghi mỗi lần gọi không có tác dụng nếu một recipient có thể gọi 1.000 lần. Cần xem **budget tích lũy theo actor/service, purpose, case, recipient và thời gian**, tương ứng rủi ro. Không tự lấy một ngưỡng số dòng phổ quát làm chính sách.

## 15. Người nhận cần bao nhiêu độ chính xác?

Một field thường có nhiều dạng thể hiện:

| Dạng | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| **Raw value** | Địa chỉ giao nguyên bản | Chỉ dịch vụ/người thực sự giao hàng |
| **Masked** | Điện thoại chỉ còn 4 số cuối | Hiển thị để nhận biết bản ghi |
| **Coarse value** | Mã vùng thay địa chỉ chi tiết | Tính tuyến, báo cáo vùng nếu đủ |
| **Derived flag** | `serviceable=true` | Xác định khả năng phục vụ |
| **Token/reference** | `contactRef`, `documentRef` | Tra cứu theo quyền khi cần |
| **Aggregate** | Số đơn mỗi tuần | Báo cáo vận hành |
| **Suppressed** | Không gửi field | Recipient không có nhu cầu |
| **Redacted artifact** | Bản PDF/ảnh đã loại phần nhạy cảm | Chia sẻ chứng từ đúng phần |

### 15.1. Masking trên server

Nếu consumer không có quyền raw phone, đừng gửi số gốc rồi yêu cầu consumer che. **Masked data phải là nội dung thực sự rời producer**. Giao diện có CSS overlay vẫn có thể tải raw value qua network.

### 15.2. Tokenization không mặc nhiên là ẩn danh

Token có thể liên kết dữ liệu qua các bảng hoặc được ánh xạ ngược bởi service có quyền. Recipient có thể suy ra danh tính nếu biết bảng mapping hoặc có các trường phụ. Cần xác định **khả năng truy hồi, phạm vi token, quyền và retention của mapping**.

### 15.3. Aggregation cần chống suy luận

Một báo cáo sức khỏe chỉ có count theo cơ sở và ngày có thể tiết lộ thông tin khi nhóm dữ liệu quá nhỏ. Không tự coi một báo cáo đã aggregate là Public. Đánh giá nhóm nhỏ, truy vấn lặp, kết hợp dữ liệu ngoài và độ chi tiết.

## 16. Chia sẻ qua API: Data contract theo recipient

Một endpoint chung `GET /customer/{id}` trả toàn bộ profile cho mọi consumer thường khó kiểm soát. Có thể tách thành:

~~~text
GET /orders/{ref}/status
GET /orders/{ref}/delivery-contact
GET /cases/{ref}/support-summary
GET /reports/delivery-by-region
~~~

Tên URL là minh họa. Quan trọng là **contract riêng theo tác vụ**, không nhất thiết phải có nhiều endpoint vật lý nếu một chính sách chặt có thể lọc field và row an toàn.

### 16.1. API không gửi mọi trường được database hỗ trợ

Một schema response có thể được xây từ **allowlist**:

~~~json
{
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "deliveryWindow": "2026-01-15 AM"
}
~~~

Ví dụ này không chứa name, phone, address hoặc note vì recipient chỉ cần thông báo trạng thái. Nếu recipient cần liên hệ theo workflow riêng, server kiểm tra assignment rồi trả đúng contact capability hoặc trường cần thiết.

### 16.2. Thao tác “đọc” và “chia sẻ” riêng biệt

Một actor có quyền xem raw contact tại dashboard không tự có quyền:

- export CSV;
- gửi webhook ngoài tổ chức;
- tải ảnh giấy tờ;
- phát sự kiện cho tất cả consumer;
- dùng dữ liệu cho hệ thống analytics hoặc AI.

Mỗi hành động làm thay đổi **người nhận, khả năng lưu và mục đích**; authorization cần phân biệt.

### 16.3. Lỗi schema evolution

Nếu DTO được tạo tự động từ entity, cột mới như `healthNote` có thể xuất hiện trong response khi serializer nâng cấp. Dùng contract/field allowlist có version, kiểm thử backward/forward compatibility và gate thay đổi, không tự thêm field nhạy cảm cho recipient cũ.

## 17. Chia sẻ qua event/queue: Chỉ phát thứ subscriber cần

Một event producer thường muốn dùng một object chung cho mọi downstream:

~~~text
Order Entity
  -> OrderCreated event
    -> Shipping
    -> Notifications
    -> Analytics
    -> Support
~~~

Nếu event chứa full address, phone, payment và free-text note, tất cả subscriber đều có thể nhận dữ liệu ngoài nhu cầu.

### 17.1. Tách event contract theo nhiệm vụ

~~~mermaid
flowchart LR
    A[(Orders DB)] --> B[Order Service]
    B --> C[OrderStatusChanged: ref + status]
    B --> D[ShipmentAssigned: scoped contact reference]
    B --> E[DeliveryRegionAggregate: counts]
    C --> F[Notification]
    D --> G[Assigned Shipping]
    E --> H[Analytics]
~~~

Trong một kiến trúc thực tế có thể dùng topic riêng, message types riêng hoặc cơ chế lọc/ủy quyền khác. Mục tiêu là **consumer không nhận field ngoài scope**, chứ không nhất thiết tách hệ thống theo một mẫu duy nhất.

### 17.2. Consumer tự bỏ field không giải quyết minimization

Nếu event đã chứa raw phone và notification consumer bỏ nó khi lưu, raw phone vẫn đi qua broker, network, retry, DLQ và có thể cả trace. Phải giảm ở producer hoặc tại ranh giới trước khi phát.

### 17.3. Replay và người nhận mới

Một consumer mới được cấp quyền subscribe không nên tự có quyền đọc toàn bộ lịch sử event chứa dữ liệu nhạy cảm cũ. Đánh giá **lịch sử message, retention topic, nhóm consumer, khả năng replay và schema cũ** trước khi mở recipient mới.

## 18. Chia sẻ qua file/export/email

File thường tạo bản sao khó thu hồi. Recipient cần một chứng từ cụ thể không tự cần toàn bộ dữ liệu giao dịch.

| Kênh | Rủi ro | Biện pháp |
| --- | --- | --- |
| CSV/XLSX | Nhiều rows/fields; hidden sheets, formulas | Row/field allowlist, kiểm tra file thực |
| PDF | Text layer, annotations, file nhúng, metadata | Redaction thật, kiểm tra nội dung ẩn |
| ZIP | Gói nhầm file hoặc thư mục khác | Manifest thành phần, hạn số file |
| Email attachment | Bản sao ở hộp thư, thiết bị và backup | Xác minh recipient, cân nhắc link kiểm soát |
| Signed URL | Người nhận chuyển tiếp URL còn hiệu lực | TTL ngắn phù hợp, auth/revocation theo rủi ro |
| Shared drive | Folder permissions bị cấp rộng | Resource-level permissions và lifecycle |
| SFTP/batch transfer | Payload định kỳ không còn cần | Contract, người nhận, lịch, kiểm soát sau chuyển |

### 18.1. PDF/ảnh che phải được tạo thật

Bản PDF có ô đen phủ chữ vẫn có thể chứa text layer; ảnh có overlay ở giao diện có thể vẫn tải file raw. Với tài liệu chia sẻ một phần, cần **tạo bản redacted đúng kỹ thuật**, kiểm tra pixel, metadata, annotation, thumbnail và file nhúng trước khi cấp cho recipient.

### 18.2. CSV formula injection và format safety

Một field text do người dùng nhập có thể bị phần mềm bảng tính diễn giải là công thức khi mở CSV. Nếu nhận dạng format này, phải sinh file theo thư viện và chiến lược escape/kiểu text được kiểm thử với ứng dụng đích. Kiểm soát an toàn định dạng **bổ sung** cho field minimization.

### 18.3. Giảm số lần export

Recipient cần báo cáo hằng tuần không nhất thiết phải nhận toàn bộ dữ liệu mỗi giờ. Có thể dùng dashboard, API query có quyền hoặc báo cáo aggregate theo nhu cầu. Các ngưỡng tần suất và retention phải theo nhiệm vụ và rủi ro, không dùng một con số chung.

## 19. Recipient bên ngoài: Phạm vi, điều kiện và khả năng dùng tiếp

Một đối tác có thể có lý do hợp lệ để nhận dữ liệu, nhưng việc chia sẻ vượt ranh giới tổ chức đòi hỏi đánh giá rõ:

1. **Tư cách và danh tính:** bên nhận là tổ chức/cá nhân nào, endpoint thuộc ai?
2. **Mục đích:** nhiệm vụ cụ thể đã được duyệt, bên nhận có thể sử dụng thêm không?
3. **Điều kiện xử lý:** cơ sở/phê duyệt/chính sách hợp lệ đối với dữ liệu và nơi nhận.
4. **Data categories:** loại dữ liệu nào, có nhóm nhạy cảm cần biện pháp riêng?
5. **Trường và độ chi tiết:** có thể dùng kết quả, token hoặc aggregate thay raw?
6. **Địa bàn/hạ tầng:** nơi lưu và xử lý, đường truyền và các hệ thống phụ.
7. **Onward sharing:** có nhà cung cấp phụ/sub-recipient nào và điều kiện nào?
8. **Retention/deletion:** bên nhận sẽ giữ đến khi nào, chứng minh dừng/xóa/hạn chế ra sao?
9. **Security:** identity, access, encryption, audit, incident handling và access review.
10. **Exit/revocation:** kết thúc quan hệ, thay đổi điều kiện, chuyển đổi nhà cung cấp.
11. **Evidence:** contract, phiên bản schema, owner và kiểm chứng runtime.

Các yêu cầu pháp lý và hợp đồng chi tiết **phụ thuộc khuôn khổ áp dụng, loại dữ liệu và quan hệ giữa các bên**; bài này không giả định một danh sách quy định hoặc thời hạn bắt buộc chung.

### 19.1. “Có hợp đồng” không chứng minh cần mọi trường

Hợp đồng có thể đặt điều kiện xử lý, nhưng **tính cần thiết của tập dữ liệu** phải được đánh giá riêng. Không nên gửi `CustomerProfile` đầy đủ chỉ vì đối tác đã ký tài liệu bảo mật.

### 19.2. Chia sẻ tiếp và sub-recipient

Nếu recipient chính tiếp tục đưa payload sang công cụ gửi email, lưu trữ đám mây hay công ty phụ trợ, đó có thể tạo recipient và bản sao mới. Cần kiểm tra điều kiện chia sẻ tiếp và không mặc định rằng chỉ cấp quyền ở producer là đủ cho toàn chuỗi.

## 20. Nguyên tắc least disclosure với nhà cung cấp AI/OCR

Một luồng AI/OCR là hoạt động chia sẻ nếu dữ liệu rời khỏi ranh giới kiểm soát thích hợp đến provider hoặc dịch vụ khác.

Ví dụ một hệ thống chỉ muốn xác minh **trường mã tài liệu**. Thay vì đưa toàn bộ ảnh giấy tờ, người thiết kế nên đánh giá:

- có thể xác minh tại nguồn hoặc bằng trường đã được trích xuất không;
- provider có thật sự cần ảnh gốc hay chỉ vùng cần đọc;
- việc crop có bỏ mất dữ liệu cần để chống giả mạo hoặc làm giảm độ tin cậy không;
- OCR text, bounding boxes, thumbnail, embedding và log được lưu ở đâu;
- ai có quyền xem bản raw/crop và kết quả;
- provider có được dùng dữ liệu cho mục đích phụ hay lưu tiếp không;
- khi cần xóa, có cách xử lý ảnh, text, cache, log, backup và bản test không.

**Không gửi dữ liệu thực tế vào prompt, file upload hay log của nhà cung cấp chỉ để tiện debug.** Kết quả của mô hình cũng có thể chứa dữ liệu nhạy cảm hoặc thông tin suy ra từ nguồn.

### 20.1. Xem dữ liệu từ recipient là không đáng tin cho mục đích điều khiển

Nội dung OCR, tài liệu và phản hồi bên ngoài có thể chứa các chỉ dẫn không liên quan tới tác vụ. Không để dữ liệu đầu vào hoặc câu chữ từ tài liệu tự mở rộng quyền truy cập, thay đổi recipient hoặc yêu cầu xuất thêm tài sản; hành động của hệ thống phải tuân theo policy và quyền được kiểm chứng.

## 21. Nhận diện và ngăn chia sẻ ngoài allowlist

Khi producer nhận yêu cầu cho một recipient, cần:

- Xác minh định danh và policy của recipient từ registry tin cậy.
- Chỉ chấp nhận **purpose** được phê duyệt cho workflow.
- Lấy `allowed_fields` từ contract, không tin danh sách do client tự tuyên bố.
- Áp row/tenant/assignment scope từ hệ thống nghiệp vụ.
- Kiểm tra trạng thái nhãn và policy version.
- Lọc nested objects, attachment, metadata và đường lỗi.
- Chặn/báo review khi xuất hiện trường mới không được phê duyệt.
- Ghi audit metadata chứ không sao chép payload vào ticket.
- Kiểm chứng response thực tế của API/event/file.

### 21.1. Unknown fields: reject hay strip?

Khi client hoặc producer thêm field ngoài contract, có thể:

- **Reject:** phát hiện sai hợp đồng sớm, tránh gửi dữ liệu mới.
- **Strip có kiểm soát:** dùng khi cần tương thích, loại bỏ field trước khi gửi/log và ghi thông tin sai lệch ở mức metadata.

Không nên âm thầm serialize toàn object rồi đẩy sang downstream, hy vọng consumer tự bỏ field. Tùy hướng triển khai mà chọn reject hoặc strip, nhưng **không chia sẻ dữ liệu ngoài allowlist**.

## 22. Pseudo policy-as-code cho nhu cầu recipient

Ví dụ YAML sau minh họa cách diễn đạt quyết định. **Đây không phải định dạng cấu hình bắt buộc của một sản phẩm cụ thể.**

~~~yaml
policy_id: recipient_minimal_disclosure
version: 3
taxonomy_ref: company-classification-v2
defaults:
  new_recipient: deny_until_approved
  unknown_field_or_label: review_required
  missing_purpose: deny_new_sharing
  unapproved_onward_sharing: deny
  raw_personal_data_in_operational_log: forbidden

contracts:
  - id: SHIPPING_ACTIVE_DELIVERY
    producer: order_service
    recipient: assigned_shipping_service
    purpose: active_delivery
    row_scope:
      tenant: trusted_identity
      order_assignment: active
    allowed_fields:
      - order_ref
      - delivery_location_ref
      - delivery_window
      - contact_relay_ref
    forbidden_fields:
      - payment_method
      - customer_history_ref
      - identity_document_image
    precision:
      raw_contact: only_by_separate_approved_action
    lifecycle_ref: reviewed_active_delivery_lifecycle
    onward_sharing: only_approved_subrecipients

  - id: ORDER_STATUS_NOTIFICATION
    producer: order_service
    recipient: notification_service
    purpose: order_status_notification
    allowed_fields:
      - order_ref
      - status
      - notification_ref
    forbidden_fields:
      - recipient_phone
      - full_delivery_address
      - free_text_note
      - payment_method
    lifecycle_ref: reviewed_notification_lifecycle

  - id: DELIVERY_REGION_REPORTING
    producer: analytics_projection_service
    recipient: approved_operations_analytics
    purpose: region_delivery_reporting
    allowed_fields:
      - region_code
      - report_period
      - total_orders
      - late_orders
    require_aggregation_risk_review: true
    lifecycle_ref: reviewed_aggregate_lifecycle

controls:
  require_recipient_identity: true
  require_purpose_and_action_auth: true
  require_server_side_field_projection: true
  check_bulk_scope_and_budget: true
  record_metadata_only_audit: true
  review_contract_changes: true
  verify_downstream_copies: true
~~~

Các `lifecycle_ref` biểu diễn tham chiếu chính sách, không xác định số ngày. Từng trường `contact_relay_ref` hoặc `notification_ref` vẫn có khả năng liên kết, phải có quyền và retention tương ứng.

### 22.1. Vì sao cần từng contract?

Nếu chỉ gắn một nhãn `classification=Confidential` lên toàn customer object, hệ thống chưa biết nên gửi trường nào cho shipping và analytics. **Recipient-specific contract kết nối nhu cầu nghiệp vụ với field projection và enforcement.**

## 23. Giả mã thực thi chia sẻ tối thiểu

~~~text
function shareForTask(actorToken, taskRef, recipientRef, requestedAction):
    actor = verifyActorFromTrustedIdentity(actorToken)
    task = loadTrustedWorkflow(taskRef)

    if actor invalid or task unavailable:
        return SAFE_DENY

    recipient = recipientRegistry.resolveAndVerify(recipientRef)
    purpose = resolveApprovedPurpose(task, requestedAction)
    contract = loadApprovedContract(task.type, recipient, purpose)

    if recipient invalid or contract missing:
        auditMetadataOnly("SHARE_REVIEW_OR_DENY", taskRef)
        return SAFE_DENY_OR_REVIEW

    if not authorize(actor, requestedAction, task.resource, recipient):
        return SAFE_DENY

    labels = loadApprovedLabels(task.resource, contract.version)
    if labels unknown or policyConflict(labels):
        return RISK_BASED_REVIEW_WITHOUT_NEW_UNAPPROVED_EGRESS

    rowScope = intersect(
        contract.rowScope,
        trustedTenantAndAssignments(task, actor, recipient)
    )

    fields = intersect(
        contract.allowedFields,
        fieldsNecessaryFor(purpose, task.state),
        fieldsAuthorizedForRecipient(recipient, labels)
    )

    if fields contain forbidden or unauthorized fields:
        return SAFE_DENY

    payload = sourceRepository.readProjection(rowScope, fields)
    payload = applyRequiredMaskingAndCoarsening(payload, contract)

    enforceRecordCountTimeRecipientAndExpiry(contract, payload)
    validateAgainstRecipientSchema(payload, contract)

    sendViaApprovedChannel(recipient, payload)
    auditOnlyDecisionAndContractMetadata(actor, recipient, task, contract)

    return SHARE_ACCEPTED

# Không ghi raw payload khi validation lỗi.
# Nếu consumer cần thông tin chi tiết hơn, yêu cầu
# action/contract được duyệt mới, không nới rộng mặc định.
~~~

### 23.1. Điểm cần xử lý khi triển khai thật

- **TOCTOU:** quyền và assignment có thể thay đổi giữa bước kiểm tra và phát payload.
- **Concurrency:** nhiều job cùng mở chia sẻ có thể vượt budget.
- **Idempotency/retry:** tránh gửi trùng payload hoặc tạo bản sao kéo dài.
- **Schema evolution:** không tự thêm field mới từ entity nguồn.
- **Error handling:** không log request/response thô.
- **Temporary storage:** file, queue, cache có lifecycle và quyền.
- **Coverage:** không chứng minh đã kiểm soát mọi đường nếu còn BI/admin tools hoặc export riêng.
- **Policy failure:** không biến thiếu nhãn/registry thành “gửi đầy đủ cho chắc”.

## 24. Chia sẻ dữ liệu là quá trình, không phải một lần gửi

Một recipient có thể tiếp tục:

1. Lưu payload vào database riêng.
2. Cache thông tin cho ứng dụng offline.
3. Phát event mới tới sub-recipient.
4. Tạo file báo cáo, export hoặc attachment.
5. Ghi raw payload vào log, trace hay APM.
6. Chụp backup hoặc copy sang môi trường test.
7. Trộn dữ liệu với nguồn khác để tạo profile/dữ liệu dẫn xuất.
8. Giữ lịch sử sau khi nhiệm vụ ban đầu kết thúc.

Do đó review “recipient cần gì” cần mở rộng tới **những bản sao và mục đích downstream có thể quan sát và kiểm soát trong quan hệ được phê duyệt**.

### 24.1. Manifest chia sẻ tối thiểu

~~~yaml
share_ref: SHARE-DEMO-033
producer: order_service
recipient_ref: assigned_shipping_service
purpose_ref: active_delivery
contract_ref: SHIPPING_ACTIVE_DELIVERY-v3
data_source_ref: commerce/orders
row_scope_ref: approved_active_shipments
fields_disclosed:
  - order_ref
  - delivery_location_ref
  - delivery_window
  - contact_relay_ref
classification_review: confirmed
distribution_channel: authenticated_api
lifecycle_ref: reviewed_active_delivery_lifecycle
audit_state: accepted
raw_data_in_audit: false
~~~

Manifest là metadata có thể kiểm toán, không chứa tên/số điện thoại/địa chỉ thật. Những tham chiếu vẫn có thể liên kết tới người nên cần phân quyền và thời hạn giữ riêng.

## 25. Quyền dùng tiếp và giới hạn mục đích

Dữ liệu đến được recipient vì **purpose A** không có nghĩa recipient có quyền dùng cho **purpose B**.

Ví dụ:

- Địa chỉ nhận để giao hàng **không tự trở thành** địa chỉ để tiếp thị.
- Ảnh giấy tờ gửi xác minh **không tự trở thành** ảnh dùng huấn luyện mô hình.
- Log chẩn đoán chứa mã tham chiếu **không tự là dữ liệu phân tích hành vi khách hàng**.
- File đối soát vụ việc **không tự được lưu** trong kho dữ liệu phát triển sản phẩm.

Khi có yêu cầu mục đích mới, phải **đánh giá lại tính cần thiết, loại dữ liệu, điều kiện xử lý, bên nhận, phạm vi và retention**. Không chỉ thêm một chuỗi vào `approved_purposes` rồi coi mọi bản sao hiện có đều hợp lệ.

### 25.1. Tránh consent hoặc approval bị hiểu quá rộng

Nếu một hoạt động dựa trên sự đồng ý hoặc cơ sở/điều kiện khác theo khuôn khổ áp dụng, việc kiểm soát phải gắn với **mục đích và phạm vi thực tế**. Một checkbox cho chức năng A không tự trao quyền dùng cho B; đồng thời không phải mọi xử lý đều dùng chung một cơ chế đồng ý. Cần bộ phận chuyên trách xác minh điều kiện thích hợp, không suy từ nhãn dữ liệu.

## 26. Retention và xóa sau khi chia sẻ

Mỗi recipient có bản sao và thời hạn riêng. Một nguồn phải giữ chứng từ theo nghĩa vụ được xác minh **không có nghĩa** mọi recipient cũng phải giữ bản xuất đầy đủ cùng thời hạn.

| Bản sao | Mục đích | Câu hỏi vòng đời |
| --- | --- | --- |
| Database nguồn | Giao dịch, hồ sơ theo nhiệm vụ/nghĩa vụ | Phần nào cần giữ và quyền nào còn hiệu lực? |
| Recipient database | Thực hiện nhiệm vụ đã duyệt | Khi tác vụ kết thúc, cần lưu gì? |
| Recipient cache | Tăng tốc/hoạt động offline | TTL, invalidation và thu hồi assignment |
| Event/topic/DLQ | Truyền/retry | Có chứa field ngoài contract? Hạn giữ? |
| Export file | Đọc/chuyển giao theo tác vụ | Có thể thay bằng truy vấn có quyền? |
| Email/attachment | Gửi thông tin | Ai nhận, lưu ở hộp thư/backup nào? |
| Object storage | Lưu bản chia sẻ | URL, ACL, object version, lifecycle |
| Log/APM | Chẩn đoán | Có cần raw payload? Nên giữ metadata nào? |
| Backup | Khôi phục | Cần rà soát sau restore để tránh hồi sinh bản quá hạn |
| Dev/test | Kiểm thử | Có thể dùng synthetic data? |
| Sub-recipient | Thực hiện nhiệm vụ phụ được duyệt | Nguồn hợp đồng, thời hạn và bằng chứng ra sao? |

### 26.1. Thu hồi không đồng nghĩa xóa mọi bản sao

Thu hồi API key hoặc hết hạn signed URL có thể ngăn **lần truy cập mới**, nhưng không xóa file mà recipient đã tải về. Phải phân biệt **revocation of access**, **deletion at controlled stores**, **termination of purpose** và **downstream deletion obligations**.

Không tuyên bố “đã xóa sạch mọi nơi” nếu còn backup bất biến, người nhận ngoài tổ chức hoặc chưa có xác nhận từ các kho liên quan.

### 26.2. Khi có yêu cầu xóa hoặc hạn chế xử lý

Xác minh chính xác hồ sơ, loại dữ liệu, yêu cầu, mục đích và các ngoại lệ/nghĩa vụ lưu được duyệt. Sau đó định nghĩa hành động trên **nguồn và từng recipient/copy**, ghi trạng thái xử lý và giới hạn sử dụng phù hợp. Không áp một TTL duy nhất cho mọi bản sao.

## 27. Review khi recipient hoặc nhiệm vụ thay đổi

Những thay đổi cần đánh giá lại:

- Recipient mới được thêm vào một topic/event.
- Dịch vụ nhận thêm field trong API contract.
- Một webhook chuyển sang provider hoặc endpoint khác.
- Recipient bắt đầu lưu payload thay vì xử lý tạm.
- Dữ liệu chuyển sang nước/khu vực/hạ tầng khác theo cấu hình mới.
- Thay đổi cách dùng: từ giao hàng sang profiling/analytics.
- Dữ liệu nhạy cảm mới xuất hiện trong nguồn.
- Mở rộng số record, trường, kỳ báo cáo hoặc bulk frequency.
- Một đội khác được cấp quyền dùng lại export cũ.
- Bổ sung subprocessor, sub-recipient hoặc dịch vụ AI.
- Nhãn từ scanner/catalog thay đổi, có classification conflict.
- Chức năng đã kết thúc nhưng cache, backup và file vẫn giữ dữ liệu.
- Chính sách retention hoặc điều kiện chia sẻ thay đổi.

### 27.1. Không áp dụng “last write wins” cho nhãn

Nếu metadata bị đồng bộ từ Restricted sang Internal mà không có quyết định phê duyệt, recipient không nên tự mở quyền nhận raw data. Cần giữ provenance và trạng thái conflict, đánh giá bằng chứng và bảo vệ tạm thích hợp.

### 27.2. Contract version và chuyển đổi

Thay đổi schema phải có version, người duyệt, thời điểm hiệu lực, chính sách tương thích và kiểm thử những consumer cũ. Nếu sự thay đổi làm nới rộng dữ liệu, không nên rollout chỉ vì CI schema check đạt. **Schema hợp lệ không đồng nghĩa sharing scope hợp lệ**.

## 28. Kiểm thử recipient nhận đúng dữ liệu

Một bộ kiểm thử cần xem nội dung **thực sự rời producer và được recipient nhận**, gồm cả nhánh lỗi và bản sao.

| Test case | Kết quả mong đợi |
| --- | --- |
| Notification nhận trạng thái đơn | Không có phone/address/payment trong payload |
| Shipping request đơn được giao | Chỉ đúng trường cần, đúng nhiệm vụ và thời điểm |
| Shipping request đơn chưa được giao | Server từ chối; không lộ qua error |
| Analytics nhận báo cáo vùng | Không có raw contact và dữ liệu cá nhân ngoài contract |
| Producer thêm `sensitiveNote` mới | Field không tự đi vào event/API cũ |
| Consumer mới subscribe topic | Cần đánh giá recipient, historical messages và contract |
| Client tự khai `purpose=approved` | Server đối chiếu, không mở quyền theo header |
| Nhãn chưa được duyệt hoặc conflict | Không tự mở luồng mới với raw fields |
| Masked recipient | Không có raw value ở network/response/attachment |
| PDF đã redact | Nội dung cần loại không còn trong text layer/metadata |
| Report nhóm nhỏ | Đánh giá rủi ro suy luận trước khi chia sẻ |
| File export có thêm sheet ẩn | Kiểm tra và loại nội dung ngoài contract |
| Recipient nhận nhiều trang liên tục | Budget và row scope ngăn mở rộng ngoài nhiệm vụ |
| Service account bị thu hồi | Worker/download revalidate quyền |
| Retry/webhook failure | Không log raw body hoặc tạo bản sao vô hạn |
| DLQ chứa sự kiện cũ | Retention, quyền và payload được kiểm tra |
| Provider giữ ảnh/OCR | Có review nơi nhận và điều kiện xử lý/lifecycle |
| Snapshot production sang QA | Không tự cấp quyền rộng; dùng synthetic |
| Đơn kết thúc | Quyền liên hệ raw hết hiệu lực theo policy |
| Restore backup | Dữ liệu quá hạn/hạn chế không tự được phục vụ lại |
| Gửi tới recipient khác | Không tái dùng approval cho đối tượng chưa duyệt |

### 28.1. Given–When–Then

~~~text
Given:
  - Order Service giữ name, phone, address và payment fields
  - Notification Service chỉ được gửi trạng thái
  - contract chỉ duyệt orderRef, status, notificationRef
When:
  - producer phát OrderStatusChanged
Then:
  - payload chỉ có ba trường được duyệt
  - không có raw contact trong event, DLQ, log, trace
  - schema drift bị kiểm soát khi thêm field ở nguồn

Given:
  - Shipping Service được giao đơn A trong tenant X
  - đơn B không thuộc assignment
When:
  - service yêu cầu dữ liệu liên hệ cho đơn B
Then:
  - producer/API từ chối ở server
  - không trả tên/phone/address qua body hay error
  - audit ghi reason code, không raw dữ liệu

Given:
  - Analytics cần số đơn theo vùng
  - nguồn có địa chỉ và số điện thoại
When:
  - báo cáo theo tuần được tạo
Then:
  - consumer nhận aggregate được review
  - không nhận row-level customer data
  - nhóm nhỏ được đánh giá trước khi phát

Given:
  - dữ liệu đã chia sẻ cho một recipient có TTL theo tác vụ
  - tác vụ đã kết thúc và bản chính sách chuyển trạng thái
When:
  - recipient thử lấy lại dữ liệu raw
Then:
  - access được đánh giá lại và từ chối nếu không còn quyền
  - bản cache/export được xử lý theo vòng đời được duyệt
~~~

**Test unit của hàm chọn field chưa đủ.** Cần test tích hợp qua serializer, API gateway, broker, worker, object store, download và chính consumer, kèm lỗi, retry, timeout, cache cũ và concurrency.

## 29. Metrics và bằng chứng có thể kiểm toán

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| Tỷ lệ recipient có purpose/contract/owner xác nhận | Đo quản trị luồng chia sẻ | Metadata đầy đủ không chứng minh runtime đúng |
| Số field chia sẻ theo recipient/purpose | Phát hiện payload phình rộng | Số field không phản ánh toàn bộ độ nhạy cảm |
| Số trường raw được thay bằng status/aggregate | Theo dõi giảm độ chi tiết | Cần đánh giá dữ liệu dẫn xuất |
| Số contract thay đổi có review | Ngăn schema drift | Review hình thức chưa đủ nếu không kiểm chứng |
| Dữ liệu ngoài allowlist phát hiện trong API/event | Đo enforcement drift | Phụ thuộc độ bao phủ kiểm thử |
| Volume theo recipient và kỳ | Phát hiện bulk bất thường | Không tự kết luận hành vi lạm dụng |
| Số luồng chia sẻ ngừng do không còn purpose | Giảm luồng không cần | Cần bảo đảm nhiệm vụ hợp lệ vẫn hoạt động |
| Số copy quá hạn (cache/export/DLQ) | Kiểm tra lifecycle | Bản sao phía ngoài có thể chưa quan sát được |
| Thời gian thu hồi quyền khi task kết thúc | Đánh giá hiệu lực revoke | Không xóa dữ liệu đã tải về |
| Tỷ lệ provider/sub-recipient được đánh giá | Kiểm tra onward sharing | Phải xác minh thực tế kênh |
| Số conflict/missing label/coverage gap | Đánh giá nguồn quyết định | “Không phát hiện” không có nghĩa không có dữ liệu |
| Số finding đã reverify bằng payload thực | Đánh giá hiệu quả khắc phục | Test phải dùng nguồn hợp lệ và dữ liệu giả phù hợp |

**Không lấy số luồng chia sẻ bằng 0 làm mục tiêu duy nhất.** Một số nhiệm vụ cần dữ liệu chính đáng. Mục tiêu tốt hơn là **mỗi luồng có mục đích, đúng tập dữ liệu, đúng recipient và vòng đời, có thể chứng minh bằng dữ liệu quan sát**.

Audit nên lưu `recipientRef`, `contractRef`, `purposeRef`, `assetRef`, thời điểm, policy version, quyết định, phạm vi kiểm chứng và kết quả, **không lưu lại payload đầy đủ**.

## 30. Sai lầm thiết kế thường gặp

**Sai lầm 1 — “Đối tác có hợp đồng thì gửi đầy đủ profile.”**  
Hợp đồng không tự chứng minh từng trường cần cho tác vụ. Phải có field/row scope và purpose cụ thể.

**Sai lầm 2 — “Cùng công ty thì không cần giới hạn recipient.”**  
Một service nội bộ khác vẫn có mục đích, quyền và bản sao riêng.

**Sai lầm 3 — “Consumer không dùng thì tự bỏ field.”**  
Raw data đã rời producer và có thể xuất hiện ở broker, proxy, log, DLQ.

**Sai lầm 4 — “Chỉ cần thêm nhãn Confidential vào payload.”**  
Nhãn là metadata, không thay authorization, projection và retention.

**Sai lầm 5 — “Dữ liệu tokenized/hashed chắc chắn vô danh.”**  
Vẫn có mapping, khả năng dò hoặc liên kết với nguồn khác.

**Sai lầm 6 — “Role được phép đọc là đủ để export.”**  
Bulk export và share_external là thao tác khác với xem một bản ghi.

**Sai lầm 7 — “Signed URL hết hạn là file đã bị xóa mọi nơi.”**  
Recipient có thể đã tải và lưu bản sao.

**Sai lầm 8 — “Aggregate không chứa tên thì Public.”**  
Nhóm nhỏ hoặc truy vấn kết hợp vẫn có thể suy luận.

**Sai lầm 9 — “Đổi label thấp hơn cho bản copy là hợp lý.”**  
Một bản sao raw không tự bớt nhạy cảm; cần lineage và đánh giá biến đổi.

**Sai lầm 10 — “Retention nguồn áp dụng cho tất cả recipient.”**  
Mỗi bản sao có purpose/nghĩa vụ và lịch riêng; không thể luôn lấy ngày dài nhất.

**Sai lầm 11 — “Ẩn thông tin ở UI là đã giảm chia sẻ.”**  
API có thể vẫn truyền raw value đến browser hoặc provider.

**Sai lầm 12 — “Provider xử lý AI/OCR là trung gian vô hại.”**  
File, OCR text, prompt, log và dữ liệu phát sinh có thể tồn tại ở ranh giới mới.

## 31. Tình huống thực hành: Bốn recipient của hệ thống giao vận

Một nền tảng quản lý đơn hàng có tài sản:

~~~text
orders(
  order_ref,
  tenant_id,
  recipient_name,
  recipient_phone,
  delivery_address,
  region_code,
  status,
  payment_reference,
  order_amount,
  delivery_note,
  customer_history_ref,
  identity_document_ref,
  created_at,
  updated_at
)
~~~

Bốn recipient muốn nhận dữ liệu:

1. **Shipping Partner:** điều phối và liên hệ người nhận trong các chuyến đang được giao.
2. **Notification Service:** gửi thông báo về trạng thái đơn.
3. **Analytics Team:** báo cáo số lượng đơn và tỷ lệ giao trễ theo vùng.
4. **Support Team:** giải quyết các khiếu nại có case cụ thể.

Đội phát triển ban đầu muốn gửi `OrderEntity` đầy đủ qua một topic chung, để từng consumer tự lấy field cần. Topic có retention dài, nhiều subscriber; lỗi producer ghi raw event vào log. Một job hằng ngày cũng xuất CSV toàn bộ đơn gửi tới nhiều email, còn staging dùng snapshot production.

### 31.1. Xác định nhu cầu từng recipient

| Recipient | Task | Dữ liệu tối thiểu đề xuất | Điều kiện bổ sung |
| --- | --- | --- | --- |
| Shipping Partner | Giao hàng đang hoạt động | orderRef, deliveryWindow, deliveryLocationRef, contactRelayRef | Chỉ đơn được giao, quyền hết khi task kết thúc |
| Notification Service | Gửi trạng thái | orderRef, status, notificationRef | Không nhận phone/address nếu relay đủ |
| Analytics Team | Báo cáo vùng | regionCode, period, totalCount, lateCount | Aggregate, đánh giá nhóm nhỏ |
| Support Team | Xem khiếu nại được phân công | caseRef, orderRef, status, thông tin che hoặc bằng chứng cần theo case | Row/field/tenant access và thời hạn assignment |

Đây là thiết kế tham khảo, phải được owner xác nhận phù hợp với nghiệp vụ và khả năng triển khai thực.

### 31.2. Tách các event

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-087",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-022"
}
~~~

~~~json
{
  "eventType": "ShipmentAssigned",
  "orderRef": "ORDER-DEMO-087",
  "deliveryLocationRef": "LOCATION-DEMO-058",
  "contactRelayRef": "CONTACT-DEMO-044",
  "deliveryWindow": "2026-01-15 AM"
}
~~~

Mã tham chiếu vẫn cần quyền khi dereference. Không nên thiết kế contactRef như “token ai có cũng xem được vĩnh viễn”.

### 31.3. Bài toán nâng cao: Shipping Partner cần địa chỉ khi offline

Một số nhân viên giao nhận có thể hoạt động khi không có mạng. Không thể đơn giản cấm mọi bản sao local nếu làm nhiệm vụ thất bại. Cần đánh giá:

- Có thể tải **chỉ các chuyến đã nhận**, trong thời gian thực hiện không?
- Local cache chứa đúng trường nào, có cần lưu ảnh giấy tờ không?
- Dữ liệu được bảo vệ trên thiết bị, có cơ chế TTL hoặc xóa sau chuyến?
- Khi thiết bị thất lạc hoặc nhân viên đổi ca, cần làm gì?
- Offline app có gửi raw data vào crash log hoặc analytics SDK không?
- Khi có kết nối trở lại, có xác minh assignment và dọn dữ liệu quá hạn?

Đây là ví dụ **tối thiểu hóa theo ngữ cảnh**: không cấm một cách máy móc, nhưng giới hạn bản sao offline đúng nhu cầu và vòng đời.

### 31.4. Những sai lệch cần khắc phục

| Hiện trạng | Vì sao chưa tối thiểu | Hướng xử lý |
| --- | --- | --- |
| Full OrderEntity vào mọi topic | Mọi consumer nhận dữ liệu ngoài nhiệm vụ | Contract/event riêng theo recipient |
| Topic retention quá dài | Raw copies tồn tại ngoài nhu cầu | Retention theo loại event và mục đích |
| Logger ghi raw payload | Tạo bản sao nhạy cảm ở observability | Metadata-only logging và xử lý log cũ |
| Analytics lấy deliveryAddress | Chỉ cần vùng và tỷ lệ | Projection/aggregate |
| Support xem mọi đơn | Không kiểm tra assignment | Row/tenant/case-level policy |
| Shipping nhận paymentReference | Không liên quan việc giao | Loại khỏi contract |
| CSV toàn bộ đơn mỗi ngày | Quá rộng, nhiều bản sao email | On-demand/aggregate và recipient approval |
| Staging chứa raw production | Đường chia sẻ sang môi trường test | Dữ liệu giả hoặc xử lý có review |
| Nhân viên vẫn xem sau hết chuyến | Quyền không theo thời gian | Revalidate, TTL, revoke |
| Tài liệu xác minh gắn vào event chung | Mở rộng dữ liệu cực nhạy cảm | Chỉ status/ref theo tác vụ, tài liệu theo đường riêng |

### 31.5. Kế hoạch thực thi

1. Lập inventory của các recipient, topic, API, CSV, logs, storage và bản sao.
2. Xác nhận từng **task outcome** và những trường không thể bỏ.
3. Chọn **status/ref/aggregate** thay raw khi đủ, đánh giá rủi ro dẫn xuất.
4. Viết contract và schema version cho từng recipient.
5. Thực thi producer-side projection, assignment/tenant authorization và kiểm tra identity.
6. Định nghĩa quyền riêng cho read_raw, export, onward share và download.
7. Chặn field ngoài allowlist và đánh giá schema mới trước khi phát.
8. Cập nhật thời gian lưu, quyền, test fixtures và quy trình xử lý bản sao cũ.
9. Kiểm thử event thực, log, DLQ, file, cache, offline và restore.
10. Theo dõi drift, owner approval và evidence sau khi rollout.

### 31.6. Tiêu chí nghiệm thu

- Mỗi recipient có purpose, actor/identity, field allowlist, row scope và lifecycle rõ.
- Không có payment, customerHistory hoặc identityDocumentRef trong event không cần.
- Analytics chỉ nhận số liệu tổng hợp đủ nhiệm vụ.
- Support không thể xem case hoặc tenant khác.
- Shipping không giữ quyền raw sau khi nhiệm vụ kết thúc, trừ quy trình riêng có căn cứ.
- Payload ngoài contract không lọt qua retry, log, DLQ, export hoặc test.
- Contract đổi field hoặc recipient được review và kiểm chứng bằng nội dung runtime.
- Các file/bản sao cũ được xử lý theo retention và nguồn nghĩa vụ đã xác minh.
- Audit có metadata và kết quả kiểm thử; không sao chép raw customer data vào ticket.

### 31.7. Câu hỏi tự kiểm tra

1. Recipient, requester và data owner khác nhau thế nào?
2. Vì sao quyền nhận một `OrderEntity` đầy đủ không thể suy từ việc service đã xác thực?
3. Khi nào `verificationStatus` đủ thay một ảnh chứng từ?
4. Vì sao data contract theo recipient tốt hơn một event chung chứa mọi field?
5. Khi nào mã tham chiếu hoặc token vẫn là dữ liệu cần bảo vệ?
6. Cần kiểm tra gì khi recipient có khả năng chia sẻ tiếp cho sub-recipient?
7. Một báo cáo chỉ có `regionCode` và count có chắc không nhạy cảm không?
8. Thu hồi quyền API có xóa file đã tải ở đối tác không?
9. Làm sao bảo vệ nhiệm vụ giao nhận cần offline mà không lưu dữ liệu quá lâu?
10. Điều gì cần xảy ra khi schema source thêm một trường nhạy cảm?
11. Nhãn Confidential đã duyệt có tự cho recipient quyền export không?
12. Tiêu chí nào chứng minh minimization có hiệu lực ở broker, log và recipient thực?

## 32. Checklist review “Recipient cần gì?” trước khi mở một luồng

- **Task outcome:** Đã mô tả chính xác kết quả recipient cần tạo ra.
- **Purpose:** Đã xác minh mục đích và điều kiện xử lý, không chỉ đặt một nhãn chung.
- **Identity:** Recipient được xác minh, phân biệt người nhận thực và trung gian.
- **Scope:** Có tenant/record/assignment/trạng thái workflow và khoảng thời gian.
- **Field necessity:** Từng field có lý do; không serialize nguyên entity theo mặc định.
- **Precision:** Đã thử status, reference, mask, aggregate hoặc coarsening trước raw.
- **Data labels:** Có category, classification, nguồn nhãn, version và trạng thái review.
- **Permissions:** Kiểm tra action share riêng với read, export và onward sharing.
- **Recipient contract:** Có allowlist/forbidlist, schema version, owner và mục đích.
- **Change management:** Trường mới, recipient mới, purpose mới đều kích hoạt review.
- **Push/pull:** Đã cân nhắc API theo yêu cầu thay vì phát full payload vào nhiều nơi.
- **Bulk:** Có giới hạn record, volume, tần suất và khả năng tích lũy.
- **Transport:** Dùng kênh được duyệt, nhận dạng đúng bên nhận.
- **File safety:** PDF/ảnh redaction thật, CSV/XLSX kiểm tra nội dung ẩn và metadata.
- **Onward sharing:** Có điều kiện và giới hạn cho nhà cung cấp phụ/bên nhận tiếp theo.
- **Logs:** Không ghi raw dữ liệu vào log, trace, DLQ hoặc audit rộng quyền.
- **Nonproduction:** Có dữ liệu giả cho test, không tự chuyển hồ sơ thật sang staging.
- **Retention:** Mỗi recipient và bản sao có lifecycle, ngoại lệ được duyệt nếu cần.
- **Revocation:** Có cách dừng lượt truy cập mới và xử lý bản sao trong phạm vi quản lý.
- **Runtime verification:** Có test payload thật ở đường API/event/file và nhánh lỗi.
- **Evidence:** Có owner, policy/contract version, bằng chứng review và điều chưa kiểm chứng được.

## 33. Tổng kết

Câu hỏi **“Recipient cần gì?”** là trung tâm của **minimization chia sẻ**. Không bắt đầu từ danh sách trường của database hoặc sự tiện lợi của một domain object, mà bắt đầu từ **đầu ra công việc của bên nhận, mục đích được xác định, nhiệm vụ cụ thể, phạm vi bản ghi và mức chi tiết đủ dùng**.

Quy trình thực hành là **xác định recipient thật → mô tả task/purpose → lập ma trận field–recipient–condition → chọn dữ liệu ít nhất hoặc kết quả dẫn xuất → viết contract có version → kiểm tra quyền và nhãn → lọc trước egress → bảo vệ kênh và người nhận → kiểm tra bản sao, log, retention/xóa và chia sẻ tiếp → kiểm chứng runtime**.

Một luồng chia sẻ đạt yêu cầu khi recipient **nhận đủ để hoàn thành nhiệm vụ được phép, không nhận phần không cần, không tự mở rộng mục đích hoặc người nhận, và các bản sao được quản trị theo vòng đời có thể kiểm chứng**. Tối thiểu hóa là thuộc tính của **toàn bộ đường dữ liệu**, không chỉ của một API response hoặc một nhãn trên catalog.

