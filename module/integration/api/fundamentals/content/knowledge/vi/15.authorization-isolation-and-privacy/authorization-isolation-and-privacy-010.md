# Hợp đồng về lưu giữ, xóa và xuất dữ liệu cá nhân

Trong hệ thống tích hợp, dữ liệu cá nhân hiếm khi chỉ nằm trong một database. Hồ sơ khách hàng có thể xuất hiện trong dịch vụ danh tính, đơn hàng, thanh toán, hệ thống tìm kiếm, báo cáo, log, bản sao lưu và ứng dụng của đối tác. Vì vậy, yêu cầu **“xóa dữ liệu của tôi”** hoặc **“xuất dữ liệu của tôi”** không thể được đáp ứng đáng tin cậy chỉ bằng một câu lệnh SQL hay một endpoint trả `200 OK`.

Một API có thể tuyên bố:

~~~http
DELETE /v1/customers/cus_104 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 204 No Content
~~~

Nhưng điều đó **chưa tự chứng minh** rằng dữ liệu cá nhân của `cus_104` đã được xóa khỏi mọi hệ thống liên quan. Có thể ứng dụng chỉ đánh dấu bản ghi chính là `deleted`, trong khi bản xuất báo cáo đã tồn tại, các event còn nằm trong hàng đợi, bản sao phục vụ tìm kiếm chưa được cập nhật và backup vẫn giữ dữ liệu theo chu kỳ riêng.

Ngược lại, một số thông tin có thể cần được **giữ lại có kiểm soát** vì nghĩa vụ chứng từ, điều tra gian lận, giải quyết tranh chấp hoặc một căn cứ lưu giữ hợp lệ khác. Khi đó, API không được khẳng định “xóa sạch tất cả” nếu thực tế đã áp dụng ngoại lệ.

Bài học **“Hợp đồng về lưu giữ, xóa và xuất dữ liệu cá nhân”**, thuộc chương **Phân quyền, cô lập dữ liệu và quyền riêng tư** của module `INTEGRATION_API_FUNDAMENTALS`, giúp thiết kế những khả năng này như **một phần của hợp đồng giao tiếp giữa các hệ thống**: có định nghĩa dữ liệu, phạm vi, quyền, trạng thái, lỗi, thời hạn, bằng chứng và hành vi khi hệ thống phụ thuộc tạm thời không sẵn sàng.

Bài sử dụng một nền tảng bán hàng nhiều tổ chức làm ví dụ. Các thời hạn và chính sách trong ví dụ là **lựa chọn thiết kế minh họa**, không phải yêu cầu pháp luật chung. Quyền, ngoại lệ và thời hạn thực tế phụ thuộc pháp luật áp dụng, loại dữ liệu, vai trò của tổ chức, hợp đồng với đối tác và chính sách đã được phê duyệt.

Sau bài này, bạn có thể:

1. Xác định **dữ liệu nào được lưu, vì mục đích gì, trong bao lâu và ở những hệ thống nào**.
2. Phân biệt khóa tài khoản, soft delete, hard delete, pseudonymization và anonymization.
3. Thiết kế hợp đồng xử lý yêu cầu xuất/xóa dữ liệu **bất đồng bộ**, không thông báo hoàn tất quá sớm.
4. Kiểm soát dữ liệu trong cache, log, event, backup, bản xuất và dịch vụ thứ ba.
5. Thiết kế quyền truy cập, định dạng tệp xuất, bảo mật kênh tải, idempotency và audit.
6. Viết contract tests cho trạng thái hoàn tất, ngoại lệ lưu giữ, tenant isolation và lỗi tích hợp.

## 1. Phạm vi của hợp đồng quyền riêng tư

Một **hợp đồng API về dữ liệu cá nhân** không chỉ mô tả JSON schema. Nó cần trả lời ít nhất bảy câu hỏi:

| Câu hỏi | Ví dụ |
| --- | --- |
| **Dữ liệu nào?** | Email, số điện thoại, địa chỉ, lịch sử đơn, định danh thiết bị |
| **Thuộc ai/liên quan đến ai?** | `cus_104`, người nhận hàng, người thanh toán, nhân viên |
| **Ai có quyền yêu cầu?** | Chính chủ, người đại diện đã xác minh, quản trị có thẩm quyền |
| **Được giữ vì mục đích gì?** | Thực hiện đơn hàng, bảo hành, báo cáo, phòng chống gian lận |
| **Trong bao lâu?** | Theo retention rule và thời điểm bắt đầu tính thời hạn đã công bố |
| **Khi xóa hoặc xuất thì tác động đến đâu?** | Service chính, index, cache, data warehouse, backup, đối tác |
| **Làm sao biết kết quả?** | Trạng thái job, exception, evidence, lỗi, mốc hoàn tất |

Một hợp đồng tốt **không hứa quá phạm vi mà hệ thống kiểm soát**. Ví dụ “đã gửi yêu cầu xóa đến đối tác” khác với “đối tác xác nhận đã xóa”; “tệp xuất đã sẵn sàng” khác với “người yêu cầu đã tải tệp”.

### Quyền của chủ thể dữ liệu không đồng nhất

Có thể cần phân biệt:

- **Truy cập/cung cấp bản sao dữ liệu**: người có quyền nhận thông tin nào đang được xử lý.
- **Xuất/di chuyển dữ liệu**: nhận một tập dữ liệu ở dạng máy đọc được theo phạm vi áp dụng.
- **Xóa dữ liệu**: chấm dứt xử lý hoặc loại bỏ dữ liệu theo phạm vi và ngoại lệ.
- **Hạn chế xử lý**: giữ một phần dữ liệu nhưng không tiếp tục sử dụng cho một số mục đích.
- **Sửa dữ liệu**: cập nhật thông tin không chính xác.
- **Đóng tài khoản**: vô hiệu hóa quyền sử dụng dịch vụ; không tự đồng nghĩa xóa toàn bộ dữ liệu cá nhân.

Những quyền này có thể có **điều kiện và ngoại lệ khác nhau**. Không dùng một nút “Delete All” với mô tả mơ hồ rồi coi như đã giải quyết mọi nghĩa vụ.

## 2. Bắt đầu từ bản đồ luồng dữ liệu

Giả sử khách hàng `cus_104` đặt hàng bằng Sales Portal. Dữ liệu đi qua:

~~~mermaid
flowchart LR
    C["Khách hàng cus_104"] --> I["Identity / Customer"]
    I --> O["Orders"]
    O --> P["Payments"]
    O --> F["Fulfillment / Shipping"]
    O --> E["Event bus"]
    E --> S["Search index"]
    E --> W["Analytics warehouse"]
    I --> L["Logs / tracing"]
    O --> B["Backups"]
    F --> V["Đối tác vận chuyển"]
~~~

Để đáp ứng yêu cầu quyền riêng tư, cần **data inventory** đủ chính xác thay vì chỉ biết tên service.

| Nơi lưu/xử lý | Dữ liệu liên quan | Mục đích | Trách nhiệm cần xác định |
| --- | --- | --- | --- |
| Identity Service | Email, tên, ID người dùng | Tài khoản và xác thực | Chủ dữ liệu hồ sơ |
| Orders Service | Đơn, địa chỉ giao, người đặt | Thực hiện giao dịch | Chủ dữ liệu đơn |
| Payment Service | Tham chiếu giao dịch, thông tin cần đối soát | Thanh toán/chứng từ | Phạm vi giữ lại và ngoại lệ |
| Shipping Service | Tên người nhận, địa chỉ, điện thoại | Giao hàng | Hạn sử dụng sau giao |
| Search Index | Bản sao tên và thuộc tính phục vụ tìm kiếm | Truy vấn | Xóa/cập nhật theo nguồn |
| Analytics | Dữ liệu sự kiện và báo cáo | Phân tích | Ẩn danh/giảm thiểu/chính sách riêng |
| Logs | Request ID, principal, đôi khi PII không mong muốn | Quan sát vận hành | Redaction, TTL, hạn truy cập |
| Backup | Ảnh chụp dữ liệu | Khôi phục | Chu kỳ lưu, cách ngăn tái xuất hiện |
| Đối tác | Dữ liệu đã chuyển giao | Thực hiện dịch vụ ngoài | Nghĩa vụ thông báo và xác nhận theo hợp đồng |

**Bản đồ này phải được cập nhật theo luồng thực tế.** Nếu một event mới bắt đầu chảy sang data warehouse mà inventory không được sửa, endpoint xóa dữ liệu có thể bỏ sót nơi đó dù handler hiện tại vẫn chạy “thành công”.

### Phân biệt owner, processor và consumer kỹ thuật

Một service **sở hữu bản ghi nguồn** thường có thẩm quyền quyết định cập nhật/xóa dữ liệu nghiệp vụ; service nhận event có thể chỉ duy trì bản sao. Nhưng trách nhiệm pháp lý về dữ liệu không tự suy ra từ kiến trúc microservice. Cần ánh xạ cả **trách nhiệm tổ chức và hợp đồng** phù hợp.

Khi quyết định ai gửi yêu cầu xóa đến đối tác, đừng chỉ chọn service đang có bảng `customer`. Hãy định nghĩa rõ chủ quy trình, các bên phải phản hồi và điều kiện chấp nhận kết quả.

## 3. Dữ liệu cá nhân không chỉ nằm trong field tên và email

Một số thông tin rõ là dữ liệu cá nhân: họ tên, số điện thoại, email, địa chỉ. Những giá trị khác có thể cũng liên quan đến một cá nhân khi được liên kết hoặc đối chiếu:

- User ID, customer ID, định danh thiết bị hoặc session.
- Địa chỉ IP, lịch sử truy cập và dữ liệu vị trí trong bối cảnh cụ thể.
- Lịch sử đơn, giao dịch, yêu cầu hỗ trợ và hành vi sử dụng.
- Mã đơn hàng nếu có thể dùng để truy ngược người mua.
- Hash, token giả danh hoặc identifier đã được pseudonymize nhưng vẫn có thể liên kết với người.
- Văn bản tự do chứa PII không nằm trong field cố định.

### Pseudonymization không tự thành anonymization

**Pseudonymization** thay một định danh trực tiếp bằng mã khác, ví dụ:

~~~json
{
  "customerRef": "psn_84f2",
  "totalAmountMinor": 350000
}
~~~

Nếu có bảng ánh xạ hoặc dữ liệu bổ sung giúp tìm lại `cus_104`, dữ liệu vẫn có thể liên quan đến cá nhân và cần bảo vệ.

**Anonymization** có mục tiêu làm dữ liệu không còn nhận diện được cá nhân theo tiêu chí và bối cảnh áp dụng. Chỉ xóa `email` hoặc thay tên bằng một hash **không đủ** để tuyên bố dữ liệu đã ẩn danh; có thể còn tổ hợp đặc trưng giúp tái nhận diện.

### Đừng đưa toàn bộ body vào log

Sai:

~~~text
INFO POST /orders body={"name":"...", "phone":"...", "address":"..."}
~~~

Tốt hơn là ghi dữ liệu quan sát tối thiểu:

~~~json
{
  "requestId": "req_82a",
  "operation": "orders.create",
  "result": "created",
  "tenantId": "org_a",
  "orderId": "ord_517"
}
~~~

Ngay cả ID cũng có thể là thông tin nhạy cảm trong ngữ cảnh nhất định; audit/log cần quyền truy cập và retention riêng.

## 4. Retention policy là hợp đồng thời gian và mục đích

**Retention** là chính sách về việc dữ liệu được giữ bao lâu và sau đó có hành động gì. Một quy tắc cần có:

| Thành phần | Câu hỏi phải trả lời |
| --- | --- |
| Data category | Áp dụng cho bảng, field hoặc loại bản ghi nào? |
| Purpose | Mục đích xử lý/lưu giữ nào? |
| Start trigger | Bắt đầu tính từ lúc tạo, kết thúc hợp đồng, giao hàng hay đóng tài khoản? |
| Period | Thời hạn được xác định theo chính sách hợp lệ nào? |
| Exception | Tranh chấp, legal hold, nghĩa vụ khác có thể trì hoãn xử lý không? |
| Action at expiry | Xóa, ẩn danh, đưa vào kho hạn chế hay bước xử lý khác? |
| Storage tiers | Bản chính, replica, cache, backup và đối tác được xử lý ra sao? |
| Evidence | Có bằng chứng đã áp rule và kết quả không? |

Một ví dụ **giả định để học cách mô hình hóa**, không phải thời hạn pháp luật:

| Loại dữ liệu | Trigger minh họa | Hành động minh họa |
| --- | --- | --- |
| Giỏ hàng chưa mua | Sau lần hoạt động cuối | Xóa khi hết hạn chính sách |
| Phiên đăng nhập | Khi session hết hạn | Thu hồi/loại bỏ theo security policy |
| Địa chỉ giao tạm | Khi quy trình giao và xử lý liên quan kết thúc | Xóa/giảm thiểu nếu không còn căn cứ giữ |
| Hồ sơ tài khoản | Khi kết thúc dịch vụ và hết thời hạn áp dụng | Xóa hoặc giới hạn dữ liệu giữ lại |
| Chứng từ giao dịch | Khi hết nghĩa vụ lưu phù hợp | Xử lý theo lịch và ngoại lệ |
| Export file | Sau thời gian tải xuống ngắn đã công bố | Xóa tệp và vô hiệu hóa link |
| Access log | Theo lịch vận hành/bảo mật riêng | Hết hạn và xóa theo cấu hình |

Không dùng một retention period cho **mọi** dữ liệu chỉ vì tất cả thuộc một khách hàng. Mục đích, loại dữ liệu và nghĩa vụ có thể khác nhau.

## 5. Xác định thời điểm bắt đầu và kết thúc giữ dữ liệu

Một chính sách “giữ 12 tháng” vẫn mơ hồ nếu không trả lời **12 tháng từ khi nào**.

Các mốc có thể là:

~~~text
createdAt            — tạo tài khoản/bản ghi
lastActivityAt       — hoạt động cuối
orderCompletedAt     — giao dịch kết thúc
contractTerminatedAt — hợp đồng chấm dứt
consentWithdrawnAt   — ghi nhận sự kiện rút đồng ý
holdReleasedAt       — ngoại lệ giữ dữ liệu được gỡ
~~~

Ví dụ hai đơn cùng tạo ngày 01 nhưng hoàn thành ở hai tháng khác nhau có thể hết thời hạn theo **orderCompletedAt** ở những ngày khác nhau.

### Tính thời gian nhất quán

- Lưu thời điểm sự kiện dưới dạng có timezone rõ (thường UTC) khi phù hợp.
- Quy định quy tắc tính **tháng lịch** khác với số ngày cố định.
- Định nghĩa timezone nghiệp vụ nếu mốc là “cuối ngày” theo địa phương.
- Không tự ý làm mới retention bằng một request đọc dữ liệu nếu policy không cho phép.
- Cần xử lý sự kiện đến muộn, backfill và sửa dữ liệu lịch sử.
- Không dựa vào đồng hồ của browser để quyết định hết hạn.

Một hợp đồng nội bộ có thể nêu:

~~~yaml
dataCategory: customer-shipping-contact
retentionPolicyVersion: "v3"
startEvent: fulfillment-completed
duration: "P6M"
actionAtExpiry: delete-or-apply-approved-exception
timeBasis: UTC
~~~

Đây chỉ là YAML minh họa cách mô tả quy tắc; `P6M` thể hiện khoảng sáu tháng theo cách viết dạng duration, **không phải thời hạn pháp luật được khuyến nghị**. Cần xác định rõ cách thực thi tháng lịch trong hệ thống thực tế.

## 6. Mô hình vòng đời của một bản ghi

Không phải mọi bản ghi chỉ có trạng thái `active` hoặc `deleted`. Một mô hình khái niệm:

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Restricted: Hạn chế xử lý theo chính sách
    Restricted --> Active: Điều kiện thay đổi hợp lệ
    Active --> Eligible: Đủ điều kiện kết thúc lưu
    Restricted --> Eligible: Không còn căn cứ giữ
    Eligible --> Deleting: Bắt đầu xóa
    Deleting --> Deleted: Xác nhận phạm vi xử lý
    Active --> RetainedException: Ngoại lệ giữ dữ liệu được phê duyệt
    Eligible --> RetainedException: Legal hold / căn cứ khác
    RetainedException --> Eligible: Ngoại lệ hết hiệu lực
    Deleted --> [*]
~~~

Trạng thái trên không phải sơ đồ bắt buộc cho mọi ứng dụng. Nó nhắc rằng có thể cần **hạn chế sử dụng**, **xử lý ngoại lệ** và **tiến trình xóa nhiều bước**.

### Không nhập nhằng dữ liệu và job

Một request xóa có thể được hoàn tất trong khi một phần dữ liệu được giữ theo ngoại lệ đã công bố. Khi đó cần lưu rõ:

- Yêu cầu đã được giải quyết hay chưa?
- Phạm vi nào đã xóa?
- Phạm vi nào vẫn được giữ có căn cứ?
- Có bản sao nào đang chờ bước xử lý kỹ thuật không?
- Kết quả có cho phép tuyên bố “completed” không theo định nghĩa hợp đồng?

Đừng dùng một boolean `deleted: true` để che toàn bộ sự phức tạp này.

## 7. Đóng tài khoản, soft delete và hard delete

### Đóng hoặc vô hiệu hóa tài khoản

Ví dụ `status = disabled` ngăn người dùng đăng nhập hay tiếp tục sử dụng dịch vụ. Dữ liệu có thể vẫn tồn tại và cần chính sách lưu riêng. Đây **không tự là xóa dữ liệu cá nhân**.

### Soft delete

Một cách triển khai:

~~~sql
UPDATE customers
SET deleted_at = :now,
    status = 'deleted'
WHERE id = :customer_id;
~~~

Bản ghi vẫn còn trong database. Soft delete có thể giúp khôi phục có kiểm soát và giữ tính toàn vẹn tham chiếu, nhưng **không đáp ứng yêu cầu xóa vật lý** nếu hợp đồng đã cam kết xóa hẳn tại thời điểm đó.

Nếu dùng soft delete:

- Query đọc thông thường phải loại dữ liệu đã soft-delete.
- Không để search index vẫn trả thông tin khách hàng.
- Có retention/TTL hoặc bước xử lý tiếp theo rõ ràng.
- Các trường nhạy cảm không còn được sử dụng ngoài căn cứ còn hiệu lực.
- Quyền khôi phục và điều kiện phục hồi được kiểm soát.

### Hard delete

Một lệnh:

~~~sql
DELETE FROM customers WHERE id = :customer_id;
~~~

có thể xóa hàng trong database chính, nhưng không xóa tự động event, file, cache, backup và dữ liệu ở các service khác. Hard delete là **một thao tác kỹ thuật có phạm vi**, không phải bằng chứng hoàn tất toàn hệ thống.

### Crypto-erasure/crypto-shredding

Trong một số kiến trúc, dữ liệu được mã hóa với khóa riêng và việc hủy khóa có thể khiến ciphertext không thể giải mã theo mô hình bảo mật đặt ra. Nhưng điều này chỉ có hiệu lực nếu:

- Không còn bản plaintext hoặc khóa khác có thể giải mã.
- Bản sao khóa, backup khóa, key escrow và cache đã được xét.
- Thuật toán/quản trị khóa đáp ứng yêu cầu bảo mật.
- Quy trình hủy khóa có bằng chứng và quyền kiểm soát.

Không được tuyên bố “đã xóa mọi dữ liệu” chỉ vì đã yêu cầu xóa một khóa trong một hệ thống quản lý khóa mà chưa kiểm tra các điều kiện trên.

## 8. Xóa, ẩn danh và hạn chế xử lý là những kết quả khác nhau

| Kết quả | Dữ liệu còn tồn tại? | Có thể dùng cho mục đích cũ? | Rủi ro |
| --- | --- | --- | --- |
| Disable account | Có thể vẫn còn đầy đủ | Theo chính sách | Nhầm với deletion |
| Soft delete | Có trong nguồn lưu | Phải giới hạn truy cập/xử lý | Bản sao vẫn hoạt động |
| Hard delete tại nguồn | Hàng/bản ghi nguồn đã mất | Không tại nguồn đã xóa | Replica/backup/đối tác còn |
| Pseudonymization | Dữ liệu liên kết gián tiếp còn | Phụ thuộc mục đích và quyền | Có thể tái nhận diện |
| Anonymization đạt tiêu chí | Không còn gắn được với cá nhân theo tiêu chí áp dụng | Dùng dữ liệu ẩn danh theo chính sách | Tuyên bố ẩn danh sai |
| Restricted retention | Có, bị khóa cho mục đích thường | Chỉ các mục đích ngoại lệ đã duyệt | Mở rộng sử dụng sai |

Một hợp đồng nên sử dụng từ ngữ **chính xác theo hành động đã thực hiện**. Ví dụ:

- “Đã vô hiệu hóa tài khoản” là một kết quả.
- “Đã loại thông tin liên hệ khỏi hệ thống gửi hàng” là một kết quả khác.
- “Đã hoàn thành xử lý yêu cầu xóa, trừ những bản ghi phải giữ theo ngoại lệ được thông báo” là một kết quả có điều kiện.

Những phát biểu đó có ý nghĩa khác nhau với người dùng, đối tác và bộ phận vận hành.

## 9. Legal hold và ngoại lệ retention phải có thẩm quyền

Một yêu cầu xóa không phải lúc nào cũng dẫn tới xóa ngay mọi dữ liệu. Có thể tồn tại **nghĩa vụ lưu chứng từ**, tranh chấp, điều tra theo quy trình hợp pháp hoặc một ngoại lệ cụ thể.

Một record minh họa:

~~~json
{
  "subjectId": "cus_104",
  "category": "payment-records",
  "retentionDecision": "restricted-retention",
  "reasonCode": "APPROVED_RETENTION_OBLIGATION",
  "policyVersion": "v4",
  "reviewRequired": true
}
~~~

`reasonCode` phải dựa trên một **chính sách đã được phê duyệt và thẩm quyền thực tế**, không phải lý do tự tạo mỗi khi việc xóa khó triển khai.

Quy trình nên quy định:

1. Ai có thẩm quyền đặt/gỡ hold?
2. Hold áp dụng đúng dữ liệu nào, mục đích nào và trong phạm vi nào?
3. Có ngày rà soát, mốc kết thúc hoặc điều kiện gỡ không?
4. Dữ liệu giữ lại có bị hạn chế sử dụng không?
5. Ai được truy cập và log truy cập thế nào?
6. Khi hold được gỡ, retention/deletion tiếp tục ra sao?
7. Người yêu cầu được thông báo gì mà không tiết lộ thông tin bị hạn chế công bố?

**Không dùng “legal hold” làm nhãn mặc định để giữ vô hạn dữ liệu**. Và không xóa dữ liệu đang có một nghĩa vụ bảo toàn hợp lệ chỉ vì API nhận request DELETE.

## 10. Xóa trong hệ thống phân tán: một saga có thể cần nhiều bước

Một yêu cầu liên quan đến `cus_104` có thể cần xử lý:

~~~mermaid
flowchart TD
    A["Privacy Service<br/>xác minh và chấp nhận yêu cầu"] --> O["Orders Service"]
    A --> I["Identity Service"]
    A --> P["Payments Service"]
    A --> S["Search Index"]
    A --> W["Analytics"]
    A --> V["Đối tác theo hợp đồng"]
    O --> R["Báo kết quả"]
    I --> R
    P --> R
    S --> R
    W --> R
    V --> R
    R --> C["Tổng hợp hoàn tất / ngoại lệ / lỗi"]
~~~

Một workflow có thể áp dụng **orchestration** (Privacy Service điều phối) hoặc **choreography** (sự kiện và các service tự phản ứng). Dù kiến trúc nào, cần có:

- ID yêu cầu ổn định.
- Danh sách hệ thống có nghĩa vụ xử lý.
- Trạng thái/acknowledgment từ từng hệ thống.
- Timeout, retry, backoff và dead-letter handling.
- Cơ chế đối soát những bước thiếu hoặc thất bại.
- Xử lý ngoại lệ lưu giữ.
- Bằng chứng và định nghĩa thế nào là hoàn tất.

### Không coi “đã publish event” là “đã xóa”

~~~text
Privacy Service publishes PersonalDataDeletionRequested
→ message broker acknowledged publish
→ Search subscriber chưa nhận
→ Analytics subscriber đang lỗi
~~~

Việc broker xác nhận đã nhận event **không chứng minh tất cả consumer đã xử lý**. Nếu hợp đồng yêu cầu xác nhận toàn hệ thống, cần biết service nào đã xử lý, xử lý dữ liệu nào và kết quả gì.

### Một service không thể quyết định thay đối tác nếu thiếu bằng chứng

Nếu dữ liệu đã được gửi cho đơn vị vận chuyển, phải xác định nghĩa vụ thông báo/xác nhận theo thỏa thuận và khả năng thực thi. Không mặc định việc xóa ở hệ thống chính khiến dữ liệu ở bên ngoài biến mất.

Nếu đối tác không xác nhận kịp, trạng thái nội bộ có thể là `waiting_for_external_party` hoặc `action_required`, không giả mạo `completed`.

## 11. Ngăn dữ liệu bị tái xuất hiện từ event và bản sao

Hãy xem tình huống:

~~~text
T0: Search lưu customer cus_104
T1: Privacy workflow xóa cus_104 khỏi Search
T2: Event cũ CustomerUpdated(cus_104) được replay
T3: Search tái tạo customer cus_104
~~~

Hệ thống đã “xóa” nhưng dữ liệu bị **resurrection** do xử lý event đến muộn.

Một thiết kế tốt có thể dùng:

- Tombstone hoặc trạng thái xóa bền vững cho subject.
- Phiên bản monotonic của entity/event.
- Quy tắc “deletion wins” với những event cũ hơn.
- Event retention/replay policy có xét quyền riêng tư.
- Idempotent handlers để yêu cầu xóa được xử lý lặp an toàn.
- Cơ chế rebuild index không nhập lại dữ liệu đã phải loại bỏ.
- Thử nghiệm replay/backfill sau khi xóa.

Ví dụ cấu trúc event minh họa:

~~~json
{
  "eventId": "evt_501",
  "eventType": "PersonalDataDeletionApplied",
  "subjectRef": "cus_104",
  "policyVersion": "v4",
  "entityVersion": 82,
  "occurredAt": "2026-11-27T10:00:00Z"
}
~~~

Event này cũng có thể chứa **định danh cá nhân**, nên cần giới hạn nội dung và retention. Không phát toàn bộ hồ sơ khách hàng trong event xóa “để consumer biết phải xóa gì”.

### Outbox và nhất quán tại nguồn

Nếu cập nhật database thành đã xóa rồi phát event riêng rẽ, crash có thể xảy ra ở giữa khiến downstream không biết. **Transactional outbox** hoặc cơ chế tương đương có thể giúp gắn thay đổi nguồn với việc phát thông điệp một cách đáng tin hơn. Dù vậy downstream vẫn cần idempotency và acknowledgment vì việc phân phối lại có thể xảy ra.

## 12. Backup và restore: xóa khỏi hệ thống trực tuyến chưa là xóa khỏi mọi nơi

Backup là trường hợp khó vì được thiết kế để giữ dữ liệu phục hồi trong một khoảng thời gian nhất định.

Một hợp đồng trung thực phải phân biệt:

1. **Online deletion:** dữ liệu không còn hoạt động tại hệ thống chính/replica dùng cho nghiệp vụ.
2. **Backup retention:** bản sao lưu còn tồn tại cho đến khi hết chu kỳ được phép.
3. **Access restriction:** backup không được dùng cho mục đích thường và được bảo vệ riêng.
4. **Restore procedure:** nếu khôi phục một bản cũ, có bước tái áp dụng deletion/tombstone trước khi mở lại dữ liệu cho ứng dụng.
5. **Final expiry:** backup được loại bỏ theo retention schedule và ngoại lệ được áp dụng.

### Kịch bản nguy hiểm

~~~text
Ngày 1: Khách yêu cầu xóa → database chính xóa
Ngày 2: Backup từ ngày trước được khôi phục vì sự cố
Ngày 3: Dữ liệu khách xuất hiện trở lại trong ứng dụng
~~~

Để tránh:

- Duy trì nhật ký/cơ chế tối thiểu về các yêu cầu xóa đã được áp dụng.
- Khi restore, tái áp dụng quyết định xóa/hạn chế xử lý trước khi đưa dữ liệu ra phục vụ.
- Kiểm tra consistency giữa bản khôi phục và các hệ thống downstream.
- Thực hiện drill khôi phục có test dữ liệu đã xóa.
- Quy định thời hạn backup còn giữ và cách xử lý khi hết hạn.

**Không hứa “mọi byte biến mất ngay” nếu backup có chu kỳ hợp lệ khác**. Hợp đồng phải minh bạch về những ngoại lệ có căn cứ và cơ chế bảo vệ trong thời gian còn lưu.

## 13. Cache, index, log, analytics và tệp xuất cũng phải có quy tắc

Một checklist hệ thống phụ trợ:

| Khu vực | Rủi ro | Hành động cần thiết |
| --- | --- | --- |
| Cache ứng dụng | Hồ sơ cũ vẫn được trả sau khi xóa | Invalidation/TTL và access check |
| CDN/shared cache | Dữ liệu trả sang caller khác | Cache policy và key theo quyền; no-store khi phù hợp |
| Search index | Kết quả tìm kiếm còn thông tin cá nhân | Xóa/update index và chống replay |
| Data warehouse | Dữ liệu đã sao chép không theo nguồn | Xóa/ẩn danh/hạn chế theo scope và luật áp dụng |
| Monitoring logs | Request body chứa PII | Redaction, hạn truy cập, retention, deletion plan |
| Error tracking | Stack trace kèm email/token | Data minimization, cấu hình thu thập |
| Webhook/event | Dữ liệu đã gửi cho subscriber | Contract retention và thông báo downstream |
| Export file | Bản sao chứa nhiều thông tin nhạy cảm | TTL, bảo vệ tải, xóa file sau thời hạn |
| Backup | Dữ liệu lịch sử còn trong snapshot | Chu kỳ lưu và restore re-deletion |
| Thiết bị client | Bản tải xuống đã rời server | Không thể tự bảo đảm xóa mọi bản sao tại phía nhận |

Điểm cuối đặc biệt quan trọng: khi một người dùng hoặc đối tác đã tải file, server **không thể đơn phương bảo đảm** mọi bản sao bên ngoài sẽ bị xóa. Hợp đồng phải nói rõ ranh giới kiểm soát, nghĩa vụ của bên nhận và các giới hạn thực tế.

## 14. Tiếp nhận yêu cầu riêng tư: xác minh đúng người trước khi xuất hoặc xóa

Hành động xuất toàn bộ hồ sơ có thể nhạy cảm hơn một lần đọc đơn lẻ. Kẻ tấn công có quyền truy cập tạm thời hoặc một user ở tenant khác không được phép yêu cầu file chứa mọi dữ liệu cá nhân.

Cần xác định:

- Người yêu cầu là **chính chủ**, đại diện có thẩm quyền hay tổ chức được phép?
- Credential có đủ mạnh và còn hiệu lực cho thao tác nhạy cảm không?
- Nếu cần xác minh bổ sung, có **step-up authentication** hay quy trình kiểm tra danh tính phù hợp không?
- Có cần kiểm tra quyền/quan hệ với nhiều subject trong cùng tài khoản gia đình hoặc doanh nghiệp không?
- Có nguy cơ **account enumeration** khi tìm subject ID không?
- Trường nào thuộc subject và trường nào thuộc người khác trong cùng một bản ghi?
- Yêu cầu có thể bị lặp hoặc dùng để gây tải/DoS không?

### Không tin subject ID trong body

Sai về ranh giới tin cậy:

~~~http
POST /v1/privacy-requests HTTP/1.1
Authorization: Bearer <token-usr_17>
Content-Type: application/json

{"subjectId":"cus_999","type":"export"}
~~~

Nếu server tin `subjectId` mà không xác minh quan hệ, user có thể xuất dữ liệu người khác.

Một thiết kế tự phục vụ rõ hơn:

~~~text
POST /v1/me/privacy-requests
~~~

`me` được server xác định từ principal đã xác thực và ánh xạ đáng tin. Với đại diện/quản trị viên, nên có **operation riêng** cùng quyền, lý do và bằng chứng đại diện thay vì tái dùng tự do một field `subjectId`.

### Chống khai thác quyền riêng tư như kênh rò dữ liệu

Đừng để endpoint kiểm tra trạng thái yêu cầu tiết lộ:

~~~text
"Không thể xuất vì email victim@example.com không thuộc bạn"
~~~

khi caller không được biết email đó có tồn tại. Tương tự, thông báo một yêu cầu xóa đã được gửi có thể tạo kênh quan sát tài khoản của người khác nếu không bảo vệ.

## 15. Mô hình tài nguyên API cho yêu cầu xóa hoặc xuất

Một cách thiết kế là coi **privacy request** như một tài nguyên có vòng đời:

~~~text
POST /v1/me/privacy-requests
GET  /v1/me/privacy-requests/{requestId}
GET  /v1/me/privacy-requests/{requestId}/result
~~~

Điều này thuận lợi vì nhiều yêu cầu phải xử lý ở nhiều hệ thống, không hoàn tất ngay trong một request HTTP.

Các thuộc tính cơ bản:

~~~json
{
  "id": "prq_801",
  "type": "export",
  "status": "queued",
  "requestedAt": "2026-11-27T10:00:00Z",
  "scope": {
    "categories": ["profile", "orders"]
  },
  "links": {
    "self": "/v1/me/privacy-requests/prq_801"
  }
}
~~~

Schema trên là **minh họa**, không phải chuẩn bắt buộc. Ngữ nghĩa `type` là loại yêu cầu (export/deletion), không phải Problem Details type; cần đặt trong bối cảnh tài nguyên rõ ràng.

### `201 Created` hay `202 Accepted`?

Cả hai có thể hợp lý trong thiết kế khác nhau:

- **`201 Created`** khi API muốn nhấn mạnh đã tạo xong **tài nguyên privacy request**, cùng `Location`.
- **`202 Accepted`** khi API muốn nhấn mạnh **yêu cầu được chấp nhận để xử lý sau**, nhưng kết quả nghiệp vụ chưa hoàn tất.

Nếu chọn `202`, body cần trạng thái như `queued`, không tuyên bố đã xóa hoặc đã xuất. Nếu chọn `201`, cũng không tự có nghĩa quá trình xóa đã hoàn tất; tài nguyên được tạo có thể vẫn `queued`. **Hợp đồng phải phân biệt tạo resource request với hoàn thành công việc riêng tư.**

## 16. Ví dụ HTTP: gửi yêu cầu xuất dữ liệu

Client tự phục vụ gửi:

~~~http
POST /v1/me/privacy-requests HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: privacy-export-req-20261127-1

{
  "type": "export",
  "scope": {
    "categories": ["profile", "orders"]
  },
  "format": "json"
}
~~~

Server xác thực người dùng, kiểm tra điều kiện quyền và tạo yêu cầu:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/me/privacy-requests/prq_801
Content-Type: application/json
Cache-Control: no-store

{
  "id": "prq_801",
  "type": "export",
  "status": "queued",
  "requestedAt": "2026-11-27T10:00:00Z",
  "links": {
    "self": "/v1/me/privacy-requests/prq_801"
  }
}
~~~

Điều cần nêu rõ:

- `202` chỉ có nghĩa **đã nhận để xử lý**, không bảo đảm tệp đã sẵn sàng.
- `Location` chỉ tài nguyên theo dõi trong **quy ước của API**; không phải tất cả phản hồi `202` bắt buộc có header này.
- Server tự suy ra subject từ principal hợp lệ; không tin một subject ID tùy ý.
- `Idempotency-Key` nếu được hỗ trợ có hợp đồng về phạm vi, TTL, payload và kết quả lặp.
- `Cache-Control: no-store` giúp hạn chế cache response nhạy cảm; các tầng vẫn cần bảo vệ logging.

Không ghi file xuất vào body của response tạo request chỉ vì muốn giảm một round trip nếu quá trình có thể dài, tốn tài nguyên hoặc đòi kiểm tra quyền bổ sung.

## 17. Trạng thái của yêu cầu là một hợp đồng riêng

Một mô hình trạng thái có thể gồm:

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> VerificationRequired: Cần kiểm tra danh tính thêm
    VerificationRequired --> Queued: Xác minh đạt
    Submitted --> Queued: Đủ điều kiện
    Queued --> Processing
    Processing --> WaitingExternal: Chờ service/đối tác
    WaitingExternal --> Processing: Nhận xác nhận
    Processing --> Completed: Đủ điều kiện hoàn tất
    Processing --> PartiallyCompleted: Có ngoại lệ/giới hạn được công bố
    Submitted --> Denied: Không đủ điều kiện
    VerificationRequired --> Denied: Không xác minh hợp lệ
    Processing --> Failed: Lỗi cần can thiệp
    Completed --> Expired: Hết hạn kết quả export
~~~

Tùy nghiệp vụ, có thể thêm `cancelled`, `retrying` hoặc `action_required`. Không nên đưa tất cả trạng thái lên client nếu chúng chỉ là chi tiết nội bộ, nhưng cần **định nghĩa những trạng thái công khai mà client phải xử lý**.

| Trạng thái minh họa | Ý nghĩa với client |
| --- | --- |
| `submitted` | Hệ thống đã ghi nhận request |
| `verification_required` | Cần bước xác minh được hướng dẫn |
| `queued` | Chờ xử lý |
| `processing` | Đang thực hiện |
| `waiting_external` | Chưa có xác nhận từ một thành phần liên quan |
| `completed` | Đã hoàn tất **theo định nghĩa scope/ngoại lệ của hợp đồng** |
| `partially_completed` | Chỉ một phần kết quả đã được xử lý; phải nêu phần còn lại |
| `denied` | Không đủ điều kiện sau đánh giá |
| `failed` | Xử lý lỗi không được giải quyết tự động |
| `expired` | Kết quả/tệp không còn khả dụng sau hạn đã công bố |

**GET trạng thái trả `200 OK`** nếu lần đọc resource request thành công, kể cả khi `status = failed` hoặc `status = denied`. HTTP status mô tả **lần đọc**, còn body mô tả **kết quả của workflow**.

## 18. Đọc trạng thái và phản hồi kết quả

~~~http
GET /v1/me/privacy-requests/prq_801 HTTP/1.1
Authorization: Bearer <redacted-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "prq_801",
  "type": "export",
  "status": "completed",
  "completedAt": "2026-11-27T10:05:00Z",
  "result": {
    "format": "json",
    "schemaVersion": "1.0",
    "availableUntil": "2026-11-30T10:05:00Z",
    "downloadPath": "/v1/me/privacy-requests/prq_801/result"
  }
}
~~~

Các mốc thời gian trong ví dụ là **thời gian giả định để minh họa**, không phải SLA pháp lý.

Các bất biến:

- Chỉ caller được phép mới xem được request/status.
- `completedAt` không có trước khi workflow thực sự đạt tiêu chí.
- Với export, `downloadPath` chỉ xuất hiện khi có kết quả được phép tải.
- `availableUntil` có định nghĩa thời gian UTC rõ và được server thực thi.
- Các trường gắn với subject khác không được lộ qua status.

### Kết quả bị từ chối

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "prq_801",
  "type": "export",
  "status": "denied",
  "decisionCode": "IDENTITY_VERIFICATION_NOT_COMPLETED"
}
~~~

Phản hồi này vẫn có thể là `200` vì client **đọc thành công** tài nguyên request đã tồn tại. Nếu ngay từ lúc POST một yêu cầu mới, server biết caller không có quyền tạo, nó nên trả lỗi HTTP phù hợp, không tạo job chỉ để đánh dấu `denied` mà không có lý do thiết kế.

## 19. Hợp đồng xóa: định nghĩa rõ “hoàn tất”

Một privacy request xóa có thể đi qua nhiều hệ thống. Không nên trả một trạng thái cuối đơn giản nếu chưa xác định **phạm vi xóa**.

Ví dụ kết quả có cấu trúc:

~~~json
{
  "id": "prq_802",
  "type": "deletion",
  "status": "partially_completed",
  "scope": {
    "categories": ["profile", "shipping-contact", "orders"]
  },
  "summary": {
    "deletedCategories": ["profile", "shipping-contact"],
    "restrictedCategories": ["transaction-records"],
    "pendingCategories": ["external-shipping-copy"]
  },
  "completedAt": null,
  "nextAction": "WAITING_FOR_EXTERNAL_CONFIRMATION"
}
~~~

Các tên category là **quy ước của API**, không phải một danh mục chuẩn bắt buộc. Không đưa ID bản ghi, thông tin đối tác hay lý do nhạy cảm chưa được phép công bố chỉ vì muốn có nhiều chi tiết.

### Lựa chọn trạng thái phải trung thực

- `completed`: mọi nghĩa vụ thuộc scope **được định nghĩa là đã giải quyết** (bao gồm ngoại lệ đã xử lý đúng, nếu hợp đồng cho phép).
- `partially_completed`: còn phần chưa xử lý hoặc scope bị giới hạn; không ngụ ý đã xóa toàn bộ.
- `waiting_external`: đang chờ xác nhận ngoài hệ thống.
- `failed`: quy trình không thể tiếp tục tự động; có hành động vận hành cần thiết.
- `denied`: không thể thực hiện theo điều kiện/thẩm quyền.

Nếu retained category được phép giữ theo ngoại lệ, trạng thái cuối có thể vẫn là `completed_with_exceptions` theo một contract khác. Điều thiết yếu là **định nghĩa cụ thể của trạng thái, phần giữ lại và cách truyền thông tin**; không bắt mọi hệ thống phải dùng đúng tên như ví dụ.

### DELETE response không đủ làm chứng cứ xóa toàn cục

~~~http
HTTP/1.1 204 No Content
~~~

chỉ nói một request HTTP đã xử lý thành công mà không có response body. Nó **không tự diễn đạt tiến trình xóa phân tán**, không có danh sách ngoại lệ, và không phải chứng chỉ dữ liệu đã biến mất ở mọi nơi.

Nếu API thực hiện xóa đồng bộ một tài nguyên đơn lẻ và bảo đảm đúng phạm vi, `204` có thể phù hợp. Nếu cần workflow dài, mô hình privacy request/job giúp kết quả trung thực hơn.

## 20. Quy tắc idempotency và xóa lặp an toàn

Lời gọi tạo/xử lý yêu cầu xóa có thể gặp timeout hoặc reset kết nối sau khi server đã ghi yêu cầu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Privacy Service
    participant D as Database
    C->>G: POST privacy request + Idempotency-Key
    G->>P: Chuyển request
    P->>D: Tạo prq_802 thành công
    D-->>P: COMMIT
    Note over G: Hết thời gian chờ
    G-->>C: 504 Gateway Timeout
    C->>G: Retry cùng key và payload
    G-->>C: Trả lại cùng kết quả/request theo contract
~~~

**`504` không chứng minh request chưa được tạo**, nên retry với key mới có thể sinh hai workflow xử lý đồng thời.

Một hợp đồng idempotency cần xác định:

- Phạm vi key (theo user, tenant, operation hoặc resource).
- Key giống nhau + payload giống nhau trả kết quả nào?
- Key giống nhau + payload khác nhau bị từ chối thế nào?
- TTL của key và trạng thái lưu kết quả.
- Nhiều request xóa trùng subject có được hợp nhất không?
- Replay event xóa có gây tác dụng phụ ngoài mong muốn không?

Xử lý xóa thường cần idempotent ở cả **bước nghiệp vụ và consumer**: một bản ghi đã bị xóa không nên được tái tạo hoặc làm workflow thất bại chỉ vì nhận lại cùng event.

## 21. Xuất dữ liệu cá nhân: định nghĩa phạm vi và tính đầy đủ

“Export my data” là yêu cầu quá mơ hồ nếu không nêu rõ dữ liệu nào được cung cấp.

Một hợp đồng xuất cần xác định:

| Phần | Câu hỏi |
| --- | --- |
| Subject | Dữ liệu thuộc về người được xác minh nào? |
| Categories | Hồ sơ, đơn hàng, giao dịch, lịch sử sự kiện, nội dung người dùng cung cấp? |
| Time range | Tất cả thời gian được phép hay một khoảng? |
| Source systems | Nguồn nào được lấy dữ liệu? |
| Inclusion | Có bản ghi đang xử lý, đã soft-delete hoặc đang tranh chấp không? |
| Exclusion | Dữ liệu người khác, bí mật doanh nghiệp hoặc bản ghi ngoài phạm vi quyền? |
| Format | JSON, CSV, ZIP hay một định dạng khác? |
| Encoding | UTF-8, cách biểu diễn ngày giờ, số tiền, ký tự Unicode |
| Completeness | Ảnh chụp tại thời điểm nào? Có dữ liệu đến muộn không? |
| Delivery | Cách nhận tệp, xác thực, thời hạn link, kiểm tra toàn vẹn |

### Quyền truy cập khác quyền nhận bản dữ liệu để chuyển hệ thống

Một số chính sách hoặc pháp luật có thể phân biệt **bản sao thông tin đang xử lý** với **dữ liệu đủ điều kiện chuyển giao/portability**. Không tự giả định “export” phải chứa mọi dữ liệu nội bộ, suy luận, thông tin của bên thứ ba hoặc dữ liệu được giữ theo ngoại lệ.

API cần mô tả tập dữ liệu mình cung cấp, lý do phạm vi phù hợp và cách xử lý trường hợp cần xác minh hoặc được phép loại trừ.

### Dữ liệu nhiều người trong một đơn

Một đơn có thể chứa:

~~~json
{
  "orderId": "ord_517",
  "buyerId": "cus_104",
  "recipientName": "Một người nhận khác",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

Khách hàng yêu cầu export không mặc nhiên có quyền nhận **mọi dữ liệu cá nhân của người nhận khác**, dù cùng đơn. Hợp đồng cần xử lý redaction, tách field và quyền liên quan đến người thứ ba.

## 22. Schema export phải có phiên bản và kiểu dữ liệu rõ

Một tệp JSON xuất dữ liệu có thể dùng cấu trúc:

~~~json
{
  "manifest": {
    "schemaVersion": "1.0",
    "generatedAt": "2026-11-27T10:05:00Z",
    "dataAsOf": "2026-11-27T10:00:00Z",
    "categories": ["profile", "orders"],
    "encoding": "UTF-8"
  },
  "profile": {
    "customerId": "cus_104",
    "displayName": "Nguyễn An"
  },
  "orders": [
    {
      "id": "ord_517",
      "createdAt": "2026-11-25T08:00:00Z",
      "currency": "VND",
      "totalAmountMinor": 350000
    }
  ]
}
~~~

Giải thích:

- `schemaVersion` để client hiểu cấu trúc tệp, không mặc định bằng phiên bản API.
- `generatedAt` là thời điểm tạo file; `dataAsOf` là mốc logic của dữ liệu nếu có bảo đảm tương ứng.
- Ngày giờ cần timezone rõ.
- Số tiền có đơn vị và tiền tệ rõ, không chỉ một chuỗi định dạng theo locale.
- Các loại dữ liệu được cung cấp được liệt kê trong manifest.
- Nếu một category không có dữ liệu, cần phân biệt “mảng rỗng” và “category không được đưa vào”.

**Không tuyên bố snapshot tại `dataAsOf` nếu thực tế đọc mỗi service ở một thời điểm khác nhau mà không có cơ chế nhất quán.** Có thể cần ghi độ lệch hoặc phạm vi thời gian của từng nguồn.

### Nếu export gồm nhiều tệp

Một manifest có thể liệt kê:

~~~json
{
  "files": [
    {"name":"profile.json","category":"profile"},
    {"name":"orders.json","category":"orders"}
  ],
  "schemaVersion": "1.0"
}
~~~

Nếu cho tải ZIP, phải bảo đảm đường dẫn trong archive được tạo an toàn, tránh tên file có path traversal và kiểm tra quyền trên **toàn bộ nội dung**. Không nhét access token hoặc secret vào tệp manifest.

## 23. CSV và JSON: định dạng máy đọc được không đồng nghĩa an toàn

**CSV** thuận tiện cho bảng tính, nhưng cần định nghĩa:

- Encoding, thường UTF-8.
- Header và thứ tự cột.
- Quoting/escaping của dấu phẩy, dấu nháy và newline.
- Biểu diễn null, số thập phân và thời điểm.
- Trường lặp/nested được tách ra bảng nào.
- Khả năng mở trong spreadsheet và nguy cơ công thức.

### CSV formula injection

Giá trị do người dùng cung cấp bắt đầu bằng `=`, `+`, `-` hoặc `@` có thể được một số ứng dụng bảng tính diễn giải thành công thức. Ví dụ **dữ liệu độc hại minh họa**:

~~~csv
customerId,displayName
cus_104,=1+1
~~~

Dù nội dung trên chỉ tính phép cộng, nó minh họa việc một giá trị đầu vào **không còn được xem như text thuần** trong công cụ nhận tệp. Với export CSV dành cho con người mở bằng spreadsheet, cần chính sách chống formula injection theo ứng dụng đích; không vì lý do tiện hiển thị mà âm thầm thay giá trị gốc trong export chuẩn dùng cho trao đổi máy.

Một lựa chọn là cung cấp **JSON bảo toàn dữ liệu** và bản CSV đã được xử lý an toàn cho spreadsheet với cách xử lý được mô tả rõ. Không dùng một kỹ thuật escape đơn giản rồi tuyên bố giải quyết mọi biến thể công cụ.

### JSON có lợi thế biểu diễn cấu trúc

JSON cho phép tách kiểu boolean, number, array, object và null, nhưng vẫn cần schema và đơn vị rõ. Một số số lớn hoặc decimal có thể không được các runtime JavaScript giữ chính xác nếu biểu diễn thiếu quy ước; dữ liệu tiền nên có cách biểu diễn phù hợp.

## 24. Kênh phân phối export phải bảo vệ dữ liệu sau khi tạo

Tệp export thường chứa lượng PII lớn hơn nhiều response API đơn lẻ. Vì vậy **bảo mật tải xuống** cần được thiết kế riêng.

Các lựa chọn:

1. API yêu cầu auth mỗi lần tải tệp.
2. URL tải có chữ ký và thời hạn rất giới hạn, chỉ khi phù hợp mô hình rủi ro.
3. Truy cập qua một dịch vụ trung gian kiểm tra quyền và stream tệp.
4. Yêu cầu xác thực bổ sung hoặc bước xác nhận trước khi tạo/tải đối với dữ liệu nhạy cảm.

Ví dụ:

~~~http
GET /v1/me/privacy-requests/prq_801/result HTTP/1.1
Authorization: Bearer <redacted-access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Disposition: attachment; filename="personal-data-export.json"
Cache-Control: no-store

[bytes JSON export]
~~~

Trong thực tế body phải là JSON hợp lệ; dòng ngoặc vuông là **chú thích minh họa byte tệp**, không phải nội dung JSON.

### Signed URL không phải phép miễn kiểm soát quyền

Một URL có chữ ký thường hoạt động như **capability**: ai sở hữu URL có thể tải trong thời hạn cho phép. Nó có thể bị lộ qua log, chat, browser history hoặc referrer theo cách triển khai.

Cần cân nhắc:

- Thời hạn ngắn và giới hạn quyền truy cập.
- Không log nguyên URL chứa bí mật.
- Dùng HTTPS.
- Quy tắc một lần tải hoặc giới hạn số lần tải nếu cần.
- Chính sách thu hồi và xóa file nguồn.
- Đúng object, đúng subject/tenant, không URL của request khác.
- Khi dùng redirect, tránh gửi token Authorization đến host không tin cậy.

**Việc trả link không đồng nghĩa người yêu cầu đã tải hoặc đã xem tệp.** Audit hai sự kiện này riêng nếu nghiệp vụ cần.

## 25. Vòng đời riêng của tệp export

Tệp export cũng là một bản sao dữ liệu cá nhân, nên phải có **retention policy riêng**, thường ngắn hơn dữ liệu nguồn theo yêu cầu rủi ro và sử dụng.

Một luồng:

~~~mermaid
flowchart LR
    A["Export requested"] --> B["Build file"]
    B --> C["Available for download"]
    C --> D["Expired"]
    D --> E["Delete artifact + invalidate link"]
~~~

Tệp không nên tồn tại mãi chỉ vì người dùng chưa tải. Nếu hết hạn:

~~~http
GET /v1/me/privacy-requests/prq_801/result HTTP/1.1
Authorization: Bearer <redacted-access-token>
~~~

Server có thể trả `410 Gone` **nếu contract xem tài nguyên kết quả từng tồn tại nhưng không còn khả dụng và muốn công bố điều đó**, hoặc một mã khác phù hợp với chính sách che giấu/bảo mật. `410` không bắt buộc cho mọi tệp hết hạn.

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/export-expired",
  "title": "Kết quả xuất dữ liệu đã hết hạn",
  "status": 410,
  "code": "EXPORT_EXPIRED"
}
~~~

Nếu người gọi không có quyền với request, server **không nên trả `410` kèm ID/chi tiết để xác nhận file của người khác từng tồn tại**. Kiểm tra quyền trước khi tiết lộ vòng đời.

### Không phụ thuộc vào việc xóa URL

Khi URL hết hạn, file nguồn vẫn có thể tồn tại trong object storage hoặc backup. Cần có bước **xóa artifact thực tế**, kiểm chứng lifecycle policy và ngăn link cũ tiếp cận dữ liệu theo thiết kế.

## 26. Lỗi HTTP cho hợp đồng lưu, xóa và xuất

| Tình huống | Status cân nhắc | Ghi chú |
| --- | --- | --- |
| Thiếu hoặc token không hợp lệ | `401 Unauthorized` | Cần `WWW-Authenticate` challenge phù hợp |
| Caller không có quyền tạo/đọc request | `403 Forbidden` | Không tiết lộ subject khác |
| Resource yêu cầu không tồn tại hoặc bị che giấu | `404 Not Found` | Bảo vệ chống suy đoán |
| Request hợp lệ, được chấp nhận xử lý sau | `202 Accepted` | Không chứng minh đã xóa/xuất xong |
| Tạo resource request hoàn tất | `201 Created` | Phân biệt job resource với nghiệp vụ cuối |
| Đọc trạng thái job thành công | `200 OK` | Body có thể `status=failed` |
| Xung đột trạng thái request | `409 Conflict` | Ví dụ không thể tạo workflow mâu thuẫn |
| Sai điều kiện `If-Match` | `412 Precondition Failed` | Dùng khi điều kiện HTTP không thỏa |
| Scope/category không hợp lệ | `400` hoặc `422` | Chính sách validation nhất quán |
| Kết quả export hết hạn và công bố tồn tại | `410 Gone` | Tùy ngữ nghĩa và quyền truy cập |
| Vượt hạn mức request | `429 Too Many Requests` | `Retry-After` nếu có |
| Service liên quan không sẵn sàng | `503 Service Unavailable` | Retry/backoff có giới hạn |
| Gateway chờ service quá hạn | `504 Gateway Timeout` | Không kết luận request chưa được ghi |
| Không nhận HTTP response | **Không có HTTP status** | Lỗi transport/timeout phía client |

### Lỗi có cấu trúc

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/privacy-request-forbidden",
  "title": "Không đủ quyền với yêu cầu này",
  "status": 403,
  "code": "PRIVACY_REQUEST_FORBIDDEN"
}
~~~

`code` là extension của API, không phải thành viên chuẩn bắt buộc của Problem Details. Không gửi `subjectEmail` hoặc ID tenant thật của người khác trong lỗi để giải thích vì sao caller bị từ chối.

### Lỗi một downstream không hoàn tất không đồng nghĩa mọi lần GET phải 500

Nếu job xóa thất bại một bước, đọc trạng thái job vẫn có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "prq_802",
  "type": "deletion",
  "status": "action_required",
  "reasonCode": "EXTERNAL_CONFIRMATION_PENDING"
}
~~~

`200` mô tả thành công của **GET**, còn body mô tả công việc đang bị vướng. Chỉ dùng `5xx` khi request HTTP hiện tại thực sự gặp lỗi server.

## 27. Tránh rò dữ liệu qua pagination, filtering và metadata export

Một endpoint liệt kê yêu cầu riêng tư:

~~~http
GET /v1/me/privacy-requests?limit=20&sort=-requestedAt HTTP/1.1
Authorization: Bearer <access-token>
~~~

Server phải:

1. Lấy principal đã xác thực.
2. Xác định phạm vi subject/tenant được phép.
3. **Lọc theo quyền trước** khi sort, count và pagination.
4. Tạo cursor gắn với phạm vi quyền.
5. Trả chỉ metadata được phép.

Không được tính `totalCount` của toàn bộ tổ chức rồi chỉ trả các yêu cầu thuộc người dùng. Metadata count có thể làm lộ số lượng yêu cầu xóa/xuất của người khác.

Tương tự, không cho phép `?subjectId=cus_999` để quan sát trạng thái xử lý privacy request nếu caller không được phép đại diện cho `cus_999`.

### Sort và filter trên field nhạy cảm

Không mặc định cho phép sort/filter theo email, mã nhận dạng cá nhân hoặc trạng thái điều tra chỉ vì database có các cột đó. **Khả năng lọc và sắp xếp cũng có thể rò thông tin** thông qua thứ tự hoặc kết quả rỗng/khác rỗng.

## 28. Quy trình xóa phải xử lý cập nhật đồng thời và khôi phục dữ liệu

Một vấn đề điển hình:

~~~text
T0: Subject cus_104 gửi yêu cầu xóa
T1: Orders bắt đầu xóa các liên kết thông tin giao hàng
T2: Một webhook cũ cập nhật địa chỉ cus_104
T3: Đồng bộ CRM ghi lại số điện thoại đã bị xóa
~~~

Đây không chỉ là vấn đề phân tán sự kiện; còn là vấn đề **chấp nhận ghi mới sau quyết định xóa**.

Biện pháp có thể là:

- Đánh dấu subject đang bị hạn chế/xử lý xóa trong service sở hữu danh tính.
- Chặn các thao tác ghi không còn căn cứ, hoặc buộc đi qua quy trình cấp quyền mới.
- Dùng version/entity state trong conditional update.
- Định nghĩa sự kiện sửa/đổi quyền/đăng ký lại có thể mở dữ liệu mới thế nào.
- Giám sát và xử lý các bản ghi bị tái tạo từ đồng bộ cũ.
- Kiểm tra liên tục đến khi các hệ thống liên quan hội tụ theo kết quả đã cam kết.

Không được mặc định “cứ xóa lần nữa” là đủ nếu luồng dữ liệu cũ tiếp tục tạo lại bản sao vô hạn.

### Cạnh tranh với export

Nếu user yêu cầu export rồi yêu cầu xóa, dữ liệu trong file export có thể được chốt **trước** hoặc **sau** khi bắt đầu xóa. Hợp đồng cần định nghĩa thời điểm cắt dữ liệu, quyền tải còn hiệu lực hay bị hủy và retention của file tạm.

Một file được tạo trước xóa nhưng vẫn tồn tại sau xóa là **một bản sao cá nhân cần được quản lý**; không coi nó nằm ngoài phạm vi chỉ vì là artifact của một yêu cầu hợp lệ trước đó.

## 29. Audit: đủ chứng minh quy trình, không giữ lại quá nhiều PII

Hệ thống cần chứng minh rằng một yêu cầu đã được nhận, xác minh và xử lý. Nhưng audit cũng không nên trở thành **kho lưu lại nguyên bộ dữ liệu mà người dùng muốn xóa**.

Một audit record tối thiểu minh họa:

~~~json
{
  "eventId": "evt_9001",
  "requestId": "prq_802",
  "eventType": "privacy.deletion.completed",
  "occurredAt": "2026-11-27T10:05:00Z",
  "actorKind": "verified-data-subject",
  "tenantRef": "org_a",
  "policyVersion": "v4",
  "resultCode": "COMPLETED_WITH_APPROVED_EXCEPTIONS",
  "systemsAcknowledged": 6
}
~~~

Dữ liệu audit phải được bảo vệ và có retention riêng. Những reference như `tenantRef` hoặc `requestId` vẫn có thể liên quan đến cá nhân, nên không mặc định chúng “không phải PII”.

### Cần phân biệt những thời điểm

- `requestedAt`: yêu cầu được ghi nhận.
- `verifiedAt`: đã hoàn tất xác minh người yêu cầu, nếu cần.
- `startedAt`: workflow bắt đầu xử lý.
- `sourceDeletedAt`: dữ liệu nguồn đã xóa.
- `downstreamConfirmedAt`: các consumer/đối tác đã xác nhận.
- `completedAt`: kết quả đáp ứng định nghĩa hợp đồng.
- `exportDownloadedAt`: người có quyền đã tải tệp, nếu hệ thống theo dõi.
- `artifactExpiredAt`: file export hết thời hạn.

Đừng dùng một timestamp `deletedAt` cho tất cả sự kiện trên rồi nói rằng nó chứng minh mọi nơi đã xử lý xong.

### Bằng chứng có giới hạn

Một service xác nhận “xóa thành công” có thể cung cấp receipt/acknowledgment, nhưng điều đó không chứng minh độc lập mọi bản sao bên ngoài hoặc thiết bị client đều đã loại dữ liệu. Hợp đồng và báo cáo vận hành nên diễn đạt mức độ chắc chắn một cách phù hợp.

## 30. OpenAPI cần công bố không chỉ schema mà cả lifecycle

Trích đoạn OpenAPI 3.0.3 minh họa:

~~~yaml
openapi: 3.0.3
info:
  title: Privacy Requests Integration API
  version: 1.0.0

paths:
  /v1/me/privacy-requests:
    post:
      summary: Tạo yêu cầu xuất hoặc xóa dữ liệu
      description: >
        Subject được xác định từ principal đã xác thực;
        API có thể yêu cầu bước xác minh bổ sung.
        Response 202 chỉ xác nhận tiếp nhận để xử lý.
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [type]
              properties:
                type:
                  type: string
                  enum: [export, deletion]
                format:
                  type: string
                  enum: [json, csv]
                  description: Dùng khi type=export
      responses:
        '202':
          description: Đã chấp nhận xử lý bất đồng bộ
          headers:
            Location:
              description: URI theo dõi yêu cầu
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PrivacyRequest'
        '400':
          description: Yêu cầu không hợp lệ
        '401':
          description: Chưa xác thực hợp lệ
        '403':
          description: Không được phép
        '429':
          description: Vượt giới hạn yêu cầu

  /v1/me/privacy-requests/{requestId}:
    get:
      summary: Xem trạng thái yêu cầu riêng tư
      security:
        - bearerAuth: []
      parameters:
        - name: requestId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Đọc trạng thái thành công
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PrivacyRequest'
        '404':
          description: Không tìm thấy hoặc bị che giấu

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    PrivacyRequest:
      type: object
      required: [id, type, status]
      properties:
        id:
          type: string
        type:
          type: string
          enum: [export, deletion]
        status:
          type: string
          enum: [queued, processing, completed, denied, failed]
        requestedAt:
          type: string
          format: date-time
~~~

Đây là **trích đoạn học tập**, không phải hợp đồng production đầy đủ: còn thiếu các trạng thái công khai khác, schema lỗi Problem Details, điều kiện xác minh, phạm vi, quyền truy cập, endpoint tải kết quả, bảo mật file, retention SLA và idempotency. Những quy định đó phải có trong tài liệu/hợp đồng thực tế.

### Cần thêm tài liệu ngoài OpenAPI

- Thuộc loại dữ liệu nào, quyền/ngoại lệ áp dụng ra sao.
- Ai có quyền tạo và đọc request, có hỗ trợ đại diện không.
- Cách xác minh danh tính và giới hạn chống lạm dụng.
- Thời hạn xử lý và cách thông báo kết quả theo chính sách áp dụng.
- Định nghĩa `completed` và `partially_completed`.
- Data sources/third parties được xử lý và mức cam kết.
- Định dạng export, schema version và completeness.
- Thời hạn tồn tại và điều kiện tải file.
- Cách xử lý backup, restore, log và event.
- Hành vi khi retry, timeout, duplicate request và thay đổi quyền.

## 31. Hiệu năng và độ tin cậy của workflow quyền riêng tư

Quét tất cả hệ thống ngay trong một HTTP request có thể làm client chờ lâu và dễ timeout. Với số lượng bản ghi lớn, nên cân nhắc **job bất đồng bộ**, giới hạn công suất và trạng thái có thể quan sát.

### Những nguyên tắc vận hành

- Đưa công việc lớn vào queue hoặc workflow engine đáng tin.
- Tách **acceptance** khỏi **completion**.
- Giới hạn tốc độ xuất dữ liệu để không gây DoS.
- Có retry/backoff, nhưng phải idempotent và không làm lộ dữ liệu qua lỗi.
- Có timeout ở từng bước và cơ chế xử lý sau timeout.
- Theo dõi backlog, thời gian chờ, lỗi downstream và deadline cần đáp ứng.
- Không tự động đánh dấu hoàn tất khi thiếu acknowledgment.
- Cân nhắc mối quan hệ giữa yêu cầu xóa và các job export vẫn đang chạy.
- Cho phép đội vận hành can thiệp có kiểm toán khi workflow vướng ngoại lệ.
- Không phát tệp lớn trong memory của một process nếu có thể stream an toàn.

### Timeout không chứng minh công việc chưa diễn ra

Nếu client nhận `504 Gateway Timeout` sau POST tạo yêu cầu xóa, Privacy Service có thể đã ghi request thành công. Client nên tra cứu trạng thái hoặc retry **cùng idempotency key và payload** theo hợp đồng, thay vì gửi hàng loạt request khác nhau.

### Độ tin cậy gắn với tiêu chí hoàn tất

Một workflow “99% thành công” nhưng luôn bỏ qua data warehouse có thể không đáp ứng yêu cầu quyền riêng tư. Cần đo **coverage theo data inventory**, không chỉ tỷ lệ HTTP 2xx. Mỗi hệ thống phải có trách nhiệm xử lý/acknowledge hoặc ngoại lệ có căn cứ.

## 32. Case study: khách hàng yêu cầu xuất rồi xóa dữ liệu

**Bối cảnh:** `cus_104` từng mua nhiều đơn tại `org_a`. Nền tảng gồm Customer, Orders, Payments, Shipping, Search, Analytics và backup. Khách hàng yêu cầu bản sao dữ liệu rồi yêu cầu xóa trong phạm vi hợp lệ.

### Giai đoạn 1 — Xác minh và xuất dữ liệu

1. Khách đăng nhập và thực hiện bước xác minh bổ sung theo chính sách.
2. Client gửi `POST /v1/me/privacy-requests` với `type=export`.
3. Server trả `202 Accepted` với request `prq_801`.
4. Privacy Service thu thập dữ liệu phù hợp từ các service theo scope.
5. Job xử lý redaction dữ liệu của người thứ ba, xác định mốc chốt và ghi schema version.
6. Tệp được bảo vệ bằng quyền truy cập và có thời hạn tải.
7. Client kiểm tra trạng thái và tải tệp theo cơ chế được cấp quyền.
8. File hết hạn được xóa theo retention dành cho export.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Privacy API
    participant S as Source services
    participant F as Secure export store
    U->>P: POST export request
    P-->>U: 202 + prq_801
    P->>S: Thu thập dữ liệu theo quyền/scope
    S-->>P: Dữ liệu được phép cung cấp
    P->>F: Tạo artifact có TTL
    F-->>P: Tệp đã sẵn sàng
    U->>P: GET prq_801
    P-->>U: 200 + status=completed
    U->>P: GET prq_801/result + auth
    P-->>U: Tệp xuất được phép tải
~~~

### Giai đoạn 2 — Tiếp nhận và xử lý xóa

1. Khách yêu cầu deletion sau khi export hoàn thành.
2. Privacy Service xác minh lại quyền và xác định phạm vi/các ngoại lệ.
3. Khóa hoặc hạn chế những đường ghi có nguy cơ tái tạo PII theo policy.
4. Gửi yêu cầu xử lý đến Customer, Orders, Search, Analytics và đối tác liên quan.
5. Payments xác định những bản ghi phải giữ theo căn cứ hợp lệ, chuyển sang restricted retention nếu áp dụng.
6. Search xác nhận đã cập nhật index và xử lý replay/tombstone.
7. Privacy Service tổng hợp acknowledgment; những bước chưa xong giữ trạng thái chưa hoàn tất.
8. Backup tiếp tục tuân theo lịch và cơ chế re-delete khi restore.
9. Client nhận kết quả có trạng thái và ngoại lệ được phép công bố.

### Giai đoạn 3 — Đối soát

Một kiểm tra vận hành có thể kiểm chứng:

~~~text
Customer source:        dữ liệu trong scope đã xử lý
Orders contact fields:  đã loại/giảm thiểu theo policy
Search index:           không còn bản ghi active tương ứng
Analytics:              đã xử lý hoặc giữ theo ngoại lệ hợp lệ
Shipping partner:       đã nhận/xác nhận theo contract
Export artifacts:       TTL được áp dụng
Backup restore drill:   không tái đưa PII đã xóa vào dữ liệu active
Audit:                  có bằng chứng tối thiểu và quyền bảo vệ
~~~

Không nên đánh đồng “đã xử lý ở những hệ thống mình kiểm soát” với “không còn bất kỳ bản sao nào trên thế giới”, đặc biệt với các tệp đã được tải hoặc dữ liệu được xử lý hợp lệ bởi bên thứ ba.

## 33. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách thiết kế tốt hơn |
| --- | --- | --- |
| “DELETE trả 204 nghĩa là mọi nơi đã xóa” | 204 chỉ nói kết quả HTTP trong phạm vi xử lý | Mô tả scope, job và acknowledgment |
| “Disable account chính là xóa dữ liệu” | Dữ liệu có thể còn nguyên | Tách account lifecycle khỏi erasure |
| “Soft delete đủ cho mọi yêu cầu” | Bản ghi vẫn tồn tại | Retention/expiry và xử lý downstream |
| “Hash ID là ẩn danh” | Có thể liên kết/tái nhận diện | Phân biệt pseudonymization/anonymization |
| “Tất cả PII giữ cùng một khoảng thời gian” | Mục đích/nghĩa vụ khác nhau | Retention theo category/purpose |
| “Giữ mãi vì legal hold cho chắc” | Hold phải có căn cứ/thẩm quyền/phạm vi | Quy trình phê duyệt, review, gỡ hold |
| “Publish event xóa là hoàn tất” | Consumer có thể chưa xử lý | Ack, retry, reconciliation |
| “Xóa nguồn thì index tự mất” | Replica/search/cache có vòng đời riêng | Chủ động xử lý bản sao |
| “Backup không liên quan đến yêu cầu xóa” | Restore có thể tái tạo dữ liệu | Backup policy + re-delete khi restore |
| “CSV chỉ là text nên vô hại” | Spreadsheet có thể diễn giải công thức | Chính sách export an toàn theo định dạng |
| “URL có chữ ký thì an toàn mãi” | URL là capability có thể lộ | TTL, bảo vệ và không log bí mật |
| “Export xong không cần xóa tệp” | Tạo thêm kho PII lâu dài | TTL và xóa artifact |
| “User có token thì được export mọi subject ID” | Có thể lộ dữ liệu người khác | Resolve `me` từ principal, đại diện có quyền |
| “GET job failed phải trả 500” | GET có thể đọc trạng thái thành công | 200 + workflow status |
| “504 nghĩa request xóa chưa được tạo” | Backend có thể đã commit | Idempotency và đối soát |
| “Completed là đã xóa tuyệt đối” | Có thể tồn tại ngoại lệ có căn cứ | Định nghĩa hoàn tất, phần giữ lại |
| “Xóa rồi thì event cũ không ảnh hưởng” | Replay có thể hồi sinh dữ liệu | Tombstone/version và kiểm tra rebuild |
| “Tệp đã tải sẽ bị server thu hồi” | Bản sao ngoài hệ thống không còn kiểm soát | Công bố ranh giới và nghĩa vụ bên nhận |
| “Đổi retention không ảnh hưởng API” | Dữ liệu/khả năng xuất/đọc có thể đổi | Đánh giá breaking change và thông báo |

## 34. Ma trận kiểm thử hợp đồng lưu, xóa và xuất

Một bộ test có thể gồm:

| Tình huống | Kỳ vọng |
| --- | --- |
| User tự yêu cầu export | Xác minh hợp lệ và chỉ nhận dữ liệu được phép |
| Client không có token | `401` với challenge phù hợp |
| User đọc privacy request của người khác | `403`/`404`, không lộ metadata |
| Admin đại diện nhưng thiếu quyền | Bị từ chối theo policy |
| Chưa xác minh danh tính đủ | Có trạng thái/yêu cầu bổ sung hoặc lỗi đúng |
| POST export được chấp nhận | `202`, resource theo dõi, không tuyên bố file sẵn sàng |
| GET trạng thái job lỗi | `200` với workflow `failed` nếu GET thành công |
| Export thiếu một source | Không báo `completed` nếu thiếu dữ liệu thuộc scope mà contract yêu cầu |
| Export có dữ liệu người thứ ba | Redaction/loại trừ theo chính sách |
| Tệp JSON Unicode | UTF-8, schema/version, timestamp và numeric semantics đúng |
| CSV bắt đầu bằng ký tự công thức | Cách xử lý phù hợp với loại export và công cụ nhận |
| Tệp export quá hạn | Không tải được, artifact được dọn theo TTL |
| Signed URL bị đổi object | Không truy cập được dữ liệu khác |
| Tạo yêu cầu xóa lặp cùng key | Không tạo workflow trùng ngoài contract |
| Idempotency key cũ dùng payload khác | Bị từ chối theo chính sách |
| Downstream timeout | Trạng thái chờ/lỗi, không giả mạo hoàn tất |
| Backfill event cũ sau xóa | Không tái tạo dữ liệu đã loại |
| Restore backup cũ | Re-delete/restriction áp dụng trước khi phục vụ |
| Legal hold đang hiệu lực | Không xóa trái chính sách, hạn chế xử lý và ghi ngoại lệ |
| Legal hold được gỡ | Workflow tiếp tục theo retention rule |
| Xóa source nhưng search chưa cập nhật | Không bỏ sót trong đối soát |
| User bị thu hồi quyền trong lúc export | Quyết định theo policy tại các mốc đã định |
| Hai tenant có ID gần giống | Không đọc/xóa/xuất dữ liệu chéo tenant |
| Cache chứa export/status cũ | Không phục vụ chéo principal, TTL đúng |
| Log có email/token trong request | Redaction và retention đúng |
| Tải lại sau khi kết quả hết hạn | Đúng HTTP status và không rò subject |
| Gateway trả HTML khi lỗi | Client fallback thay vì parse JSON vô điều kiện |

### Test không chỉ bằng HTTP status

Một test `202 Accepted` cho request xóa chỉ khẳng định endpoint nhận request; **chưa chứng minh workflow hoàn tất**. Cần test trạng thái cuối, danh sách hệ thống liên quan, dữ liệu còn tồn tại, ngoại lệ và hành vi sau restore/replay.

Với môi trường production, tránh dùng dữ liệu cá nhân thật khi không cần; ưu tiên fixture giả và quyền truy cập hạn chế cho bài kiểm thử nhạy cảm.

## 35. Checklist trước khi công bố API về quyền riêng tư

- [ ] Đã xác định category PII và **data inventory** qua service, cache, log, search, backup và đối tác.
- [ ] Mỗi loại dữ liệu có retention rule về mục đích, mốc bắt đầu, thời hạn, ngoại lệ và hành động cuối.
- [ ] Thời hạn trong hợp đồng được phân biệt với yêu cầu pháp luật/chính sách áp dụng.
- [ ] Phân biệt disable account, soft delete, hard delete, restricted retention và anonymization.
- [ ] Legal hold được xét theo thẩm quyền, phạm vi, review và thời điểm gỡ.
- [ ] Mô hình yêu cầu bất đồng bộ có trạng thái và tiêu chí hoàn tất xác định.
- [ ] `201`/`202`/`200`/`204` được dùng đúng ngữ nghĩa, không hứa đã xóa chỉ vì request được tiếp nhận.
- [ ] User/đại diện được xác minh đủ trước khi đọc hoặc xuất dữ liệu nhạy cảm.
- [ ] Client không thể tự chọn subject/tenant bất kỳ để export hoặc delete.
- [ ] Danh sách/cursor/count và lỗi không làm rò yêu cầu của người khác.
- [ ] Phạm vi export được tài liệu hóa, gồm dữ liệu được loại trừ và dữ liệu của bên thứ ba.
- [ ] Export có format/schemaVersion, encoding, timestamp, đơn vị dữ liệu và mốc nhất quán rõ.
- [ ] CSV/spreadsheet được đánh giá formula injection và JSON không làm mất độ chính xác.
- [ ] Tệp tải được bảo vệ bằng auth hoặc capability phù hợp, có TTL, xóa artifact và không log secret.
- [ ] Workflow xóa có retry/idempotency, ack và đối soát downstream.
- [ ] Có biện pháp chống data resurrection từ event replay, restore, backfill và update đồng thời.
- [ ] Backup có lịch giữ và quy trình re-delete/restrict sau restore.
- [ ] Log/audit giữ bằng chứng tối thiểu, không giữ nguyên PII cần xóa nếu không có căn cứ.
- [ ] Chính sách access/role và field-level privacy được áp ở mọi service và file export.
- [ ] Có contract tests cho timeout, cache, legal hold, partial processing và tenant isolation.
- [ ] API công bố rõ các giới hạn thực tế đối với bản sao đã chuyển cho bên nhận.
- [ ] Thay đổi retention, phạm vi xóa và schema export được đánh giá tương thích trước rollout.

## 36. Tự luyện theo tình huống

**Tình huống A — đóng tài khoản.** User bấm “Xóa tài khoản”. Backend đặt `status=disabled` và trả `204`, còn hồ sơ, địa chỉ và search index giữ nguyên. Có thể tuyên bố “đã xóa toàn bộ dữ liệu” không?

**Gợi ý:** Không. Disable là một trạng thái tài khoản; cần phân biệt với các hành động xử lý dữ liệu và phạm vi đã cam kết.

**Tình huống B — backup.** Database chính đã xóa dữ liệu, nhưng backup cũ có thể được khôi phục tháng sau. Cần bổ sung gì?

**Gợi ý:** Lịch backup và quy trình áp lại deletion/restriction sau restore trước khi dữ liệu quay lại phục vụ người dùng.

**Tình huống C — legal hold.** Một bản ghi giao dịch phải tiếp tục giữ theo nghĩa vụ hợp lệ, nhưng yêu cầu xóa đã được xác minh. Có nên đánh dấu `completed`?

**Gợi ý:** Chỉ nếu contract định nghĩa “hoàn tất với ngoại lệ được xử lý” và thông tin ngoại lệ được truyền đúng mức; không được nói đã xóa bản ghi đang giữ.

**Tình huống D — xuất dữ liệu chéo người.** Token của `usr_17` gửi `subjectId=cus_999` để xuất hồ sơ. Backend chỉ kiểm tra token còn hạn. Vấn đề?

**Gợi ý:** Authentication không thay object authorization. Cần chứng minh quyền đại diện hoặc suy ra subject từ principal đã xác thực.

**Tình huống E — `202` và hoàn tất.** POST yêu cầu xóa nhận `202 Accepted`. Giao diện lập tức hiện “Dữ liệu của bạn đã được xóa”. Có đúng không?

**Gợi ý:** Không. `202` chỉ chấp nhận xử lý; cần đợi trạng thái cuối đã được xác minh.

**Tình huống F — event replay.** Search xóa thông tin khách nhưng consumer lại nhận event cập nhật cũ và tái tạo bản ghi. Cách ngăn?

**Gợi ý:** Tombstone/version, quy tắc áp dụng sự kiện, rebuild có xét deletion và test replay.

**Tình huống G — tệp xuất.** Hệ thống xóa link sau 48 giờ nhưng giữ file trong storage vô thời hạn. Đã đáp ứng retention của export artifact chưa?

**Gợi ý:** Chưa. Hết hạn URL khác xóa artifact; cần lifecycle dọn tệp thật.

**Tình huống H — dữ liệu của người thứ ba.** Một đơn của khách bao gồm số điện thoại người nhận hàng khác. Bản export của khách có được chứa số điện thoại đó không?

**Gợi ý:** Phụ thuộc quyền và căn cứ xử lý áp dụng; không tự coi dữ liệu của người khác là có thể xuất toàn bộ chỉ vì nằm cùng đơn.

**Tình huống I — lỗi gateway.** Client POST deletion request, nhận `504` rồi gửi thêm 10 POST với key mới. Hệ quả?

**Gợi ý:** Có thể tạo nhiều workflow vì backend đã ghi request dù gateway timeout. Dùng idempotency key ổn định và tra cứu/đối soát.

**Tình huống J — định dạng.** Một file CSV chứa giá trị `=1+1` lấy từ tên do user nhập. Có thể gây gì khi mở bằng spreadsheet?

**Gợi ý:** Công cụ bảng tính có thể diễn giải đó là công thức. Cần xử lý CSV theo mục đích sử dụng, tránh formula injection.

**Tình huống K — tổng số không đúng quyền.** Endpoint `GET /privacy-requests` chỉ trả một request của user, nhưng `totalCount` là số lượng yêu cầu toàn tenant. Có vấn đề không?

**Gợi ý:** Có thể rò dữ liệu về hoạt động của người khác. Count và pagination phải áp cùng phạm vi quyền.

**Tình huống L — tuyên bố “ẩn danh”.** Analytics thay `customerId` bằng hash có thể ánh xạ về customer thông qua bảng khác. Có thể gọi dữ liệu đã ẩn danh hoàn toàn không?

**Gợi ý:** Không chỉ từ thao tác đó; có thể vẫn là pseudonymization và chịu chính sách dữ liệu cá nhân.

## Ghi nhớ

**Hợp đồng về lưu giữ, xóa và xuất dữ liệu cá nhân là hợp đồng về toàn bộ vòng đời dữ liệu**, không phải ba endpoint độc lập. Retention cần nêu loại dữ liệu, mục đích, thời điểm tính hạn và ngoại lệ; deletion cần phân biệt trạng thái tài khoản, xóa tại nguồn, bản sao, backup và những dữ liệu vẫn được giữ có căn cứ; export cần xác định subject, phạm vi, định dạng, tính đầy đủ và cách tải an toàn.

Với API tích hợp, hãy **xác thực đúng người yêu cầu, phân quyền theo subject/tenant, tách chấp nhận yêu cầu khỏi hoàn tất, không tuyên bố quá mức, bảo vệ tệp export bằng TTL và cơ chế truy cập phù hợp, chống dữ liệu tái xuất hiện từ event/restore và giữ bằng chứng tối thiểu có thể đối soát**. Một hợp đồng minh bạch về giới hạn và ngoại lệ sẽ đáng tin cậy hơn một response “đã xóa tất cả” mà các hệ thống liên quan không thể chứng minh.
