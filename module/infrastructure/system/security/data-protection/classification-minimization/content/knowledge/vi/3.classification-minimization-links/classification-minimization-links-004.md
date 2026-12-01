# Classification và encryption

## 1. Mục tiêu bài học

**Classification (phân loại dữ liệu)** trả lời: *Dữ liệu này nhạy cảm đến đâu, ai cần sử dụng, được dùng cho mục đích nào và phải bảo vệ theo tiêu chuẩn nào?*

**Encryption (mã hóa)** trả lời: *Làm thế nào biến dữ liệu thành dạng không thể đọc được nếu không có khóa giải mã phù hợp?*

Hai hoạt động liên hệ chặt chẽ nhưng không đồng nghĩa. **Phân loại là quyết định về rủi ro và chính sách; mã hóa là một trong các biện pháp kỹ thuật để thực thi chính sách**. Trong phạm vi bảo vệ và tối thiểu hóa dữ liệu, nhãn phân loại còn định hướng giới hạn thu thập, masking, phân quyền, lưu giữ, xóa và bảo vệ bản sao.

Sau bài học, người học có thể:

- Giải thích vì sao phải phân loại dữ liệu trước khi lựa chọn phạm vi, vị trí và cơ chế mã hóa.
- Lập ma trận từ nhãn dữ liệu đến yêu cầu mã hóa khi truyền, khi lưu và khi xử lý, có xem xét mô hình đe dọa.
- Phân biệt TLS, mã hóa ở tầng đĩa/CSDL, mã hóa trường ở tầng ứng dụng, tokenization, masking và hashing.
- Thiết kế luồng mã hóa và giải mã có **quản lý khóa, xác thực, cấp quyền theo mục đích và kiểm toán**.
- Xử lý dữ liệu nhạy cảm trong bản sao, backup, log, môi trường kiểm thử, kho phân tích và lúc hết thời hạn lưu giữ.
- Nhận diện giới hạn của mã hóa, nhất là khi ứng dụng hợp lệ vẫn có thể giải mã và khi dữ liệu bị thu thập quá mức.

Bài dùng ví dụ hệ thống thương mại điện tử có bảng khách hàng, đơn hàng và thanh toán. Các mức phân loại và chính sách mã hóa minh họa cần được tổ chức điều chỉnh theo mô hình rủi ro, hệ thống triển khai và yêu cầu áp dụng.

## 2. Quan hệ nhân quả giữa classification và encryption

Một hệ thống thường phải trả lời bốn câu hỏi theo thứ tự:

1. **Đây là dữ liệu gì?** Định danh cá nhân, lịch sử mua hàng, cấu hình hệ thống, token thanh toán hay tài liệu công khai?
2. **Dữ liệu quan trọng ở mức nào?** Thiệt hại có thể xảy ra nếu dữ liệu bị đọc, sửa, thất lạc hoặc chia sẻ trái mục đích?
3. **Dữ liệu đi qua đâu và ai có thể tiếp cận?** Trình duyệt, API, dịch vụ nội bộ, CSDL, ETL, kho phân tích, máy quản trị, backup?
4. **Biện pháp nào cần thiết ở từng điểm?** Mã hóa đường truyền, mã hóa lưu trữ, mã hóa trường, phân quyền, masking, hạn chế xuất dữ liệu hoặc loại bỏ dữ liệu dư thừa?

Ví dụ: `customer.email` được phân loại là **Hạn chế (Restricted)** vì có thể liên hệ trực tiếp tới một người. Từ đó phát sinh các yêu cầu có thể kiểm chứng:

- Không đưa email vào log thông thường hoặc tập dữ liệu thử nghiệm.
- Bảo vệ đường truyền và bản sao lưu.
- Chỉ dịch vụ thông báo/giao dịch và các tác vụ được phê duyệt mới có quyền nhận email rõ.
- Nếu nguy cơ đọc trộm dữ liệu ở tầng database nằm trong mô hình đe dọa, xem xét **mã hóa trường ở tầng ứng dụng**, với khóa không nằm cùng phạm vi quyền đọc database.
- Chỉ lưu email trong thời gian còn mục đích hợp lệ; người phân tích doanh thu không cần nhận email.

Nếu chỉ ghi nhãn `Restricted` trong data catalog mà không gắn vào quyền truy cập và cấu hình triển khai, việc phân loại chưa được thực thi. Ngược lại, mã hóa toàn bộ ổ đĩa nhưng cho mọi dịch vụ `SELECT email` cũng không đáp ứng nguyên tắc giới hạn mục đích.

### 2.1. Điều classification quyết định và điều encryption không giải quyết

| Classification xác định | Encryption hỗ trợ | Điều encryption không tự giải quyết |
|---|---|---|
| Mức độ nhạy cảm của từng trường/dataset | Yêu cầu bảo vệ dữ liệu khi lưu hoặc truyền | Dữ liệu có thực sự cần thu thập hay không |
| Ranh giới được phép chia sẻ | Giảm khả năng đọc ở ranh giới bị xâm phạm | Người dùng hợp lệ có được xem dữ liệu đúng mục đích không |
| Điều kiện truy cập các giá trị nhạy cảm | Chỉ chủ thể có khóa/khả năng giải mã mới xem được bản rõ | Quyền truy cập đối với dịch vụ đã được cấp quyền giải mã |
| Vòng đời lưu giữ, xóa và bản sao | Mã hóa backup; hỗ trợ hủy khóa trong điều kiện phù hợp | Việc tồn tại bản rõ trong log, cache, export, ảnh chụp hoặc máy người nhận |
| Tác động khi dữ liệu bị thay đổi | Mã hóa có xác thực có thể giúp phát hiện sửa ciphertext | Kiểm soát nghiệp vụ, kiểm soát phân quyền và tính đúng đắn dữ liệu |

**Nguyên tắc:** dữ liệu không cần thiết nên được **không thu thập hoặc xóa**, thay vì thu thập rồi dùng mã hóa để biện minh cho việc giữ lại.

## 3. Ma trận phân loại và yêu cầu mã hóa

Một mô hình bốn mức tham khảo gồm **Công khai → Nội bộ → Mật → Hạn chế**. Đây là nhãn nội bộ; mức bảo vệ được xác định từ tác động, dữ liệu kết hợp, mục đích và khả năng nhận dạng chứ không từ tên cột hoặc kiểu dữ liệu SQL.

| Nhãn | Ví dụ | Mã hóa khi truyền | Mã hóa khi lưu | Biện pháp đi kèm |
|---|---|---|---|---|
| **Công khai (Public)** | Mô tả sản phẩm đã phát hành | TLS theo tiêu chuẩn chung của dịch vụ | Áp chính sách bảo vệ lưu trữ nền tảng | Kiểm soát tính toàn vẹn, quy trình công bố |
| **Nội bộ (Internal)** | Thông số vận hành, kế hoạch nội bộ | TLS cho các kết nối qua ranh giới tin cậy | Mã hóa ổ đĩa/volume hoặc dịch vụ lưu trữ theo chuẩn tổ chức | Xác thực, giới hạn vai trò, log truy cập |
| **Mật (Confidential)** | Lịch sử giao dịch gắn khách hàng, giá nội bộ | TLS cho mọi luồng trao đổi có dữ liệu | Mã hóa lưu trữ; xem xét khóa và vùng bảo vệ riêng | Quyền tối thiểu, giới hạn export, audit, masking đầu ra |
| **Hạn chế (Restricted)** | Email, số điện thoại, địa chỉ giao hàng, bí mật xác thực, token có khả năng sử dụng | TLS và xác thực các bên phù hợp; hạn chế hệ thống trung gian | Mã hóa lưu trữ; **mã hóa trường ở tầng ứng dụng khi mô hình đe dọa yêu cầu** | Tách quyền giải mã, key management, kiểm soát theo tác vụ, không log bản rõ, retention chặt chẽ |

Ma trận không có nghĩa mọi cột `Restricted` bắt buộc dùng cùng một thuật toán hoặc mỗi trường có một khóa riêng. Thiết kế phải dựa vào **mối đe dọa cần chặn** và tác động tới truy vấn, tính sẵn sàng, phục hồi, khả năng vận hành.

Một trường có vẻ bình thường có thể tăng độ nhạy cảm khi kết hợp. Ví dụ, `order_total` và `ordered_at` không trực tiếp nêu tên người; khi nối với `customer_id` và `email`, kết quả tạo thành lịch sử giao dịch cá nhân. Bảng/phép chiếu sau join cần được phân loại lại; không mặc định được hạ nhãn vì đã mã hóa một số cột.

### 3.1. Không nên suy ra yêu cầu mã hóa chỉ từ nhãn

Cùng một nhãn `Mật` có thể có cách triển khai khác nhau:

- Dữ liệu bảng nội bộ nằm trên máy chủ quản lý tập trung có thể phù hợp với mã hóa volume và kiểm soát quyền CSDL.
- Dữ liệu phải chia sẻ sang đối tác có thể cần mã hóa riêng theo người nhận, kênh chuyển và điều khoản sử dụng.
- Dữ liệu mà quản trị viên database **không nên xem bản rõ** có thể cần mã hóa ở tầng ứng dụng, khóa do dịch vụ khác quản lý.

Do đó, quy tắc đầy đủ thường có dạng **nhãn + loại dữ liệu + vị trí + mục đích + bên truy cập + mô hình đe dọa → biện pháp bảo vệ**.

## 4. Chọn đúng lớp mã hóa theo mô hình đe dọa

### 4.1. Mã hóa khi truyền (in transit)

TLS bảo vệ thông tin đi qua kênh kết nối giữa các thành phần, chẳng hạn trình duyệt ↔ API, API ↔ database, dịch vụ ↔ message broker, pipeline ↔ object storage. Với giao tiếp dịch vụ nội bộ, mTLS có thể giúp xác thực cả hai đầu khi kiến trúc yêu cầu.

TLS **không bảo vệ bản rõ sau khi đầu nhận giải mã**. Nếu gateway kết thúc TLS rồi ghi nguyên `Authorization` header hoặc JSON request vào log, dữ liệu vẫn lộ qua đường log. Nếu một thành phần trung gian chấm dứt và thiết lập lại TLS, phải đánh giá ranh giới tin cậy tại chính thành phần đó.

### 4.2. Mã hóa khi lưu (at rest)

Mã hóa full disk/volume, database transparent data encryption (TDE) hay object storage encryption giúp giảm tác động khi ổ đĩa, file lưu trữ hoặc snapshot bị lấy ngoài con đường truy cập hợp lệ.

Giới hạn quan trọng: một truy vấn SQL được phép thường nhận **dữ liệu bản rõ** khi database hoặc tầng lưu trữ tự giải mã. Vì vậy, TDE không phải là biện pháp đủ để ngăn một tài khoản database bị cấp quyền quá rộng đọc cột nhạy cảm.

### 4.3. Mã hóa ở tầng ứng dụng / theo trường

Ứng dụng mã hóa `email` hoặc `delivery_address` trước khi ghi xuống CSDL. CSDL lưu ciphertext; dịch vụ được cấp quyền giải mã mới có thể đưa giá trị trở lại bản rõ. Cách này giúp tách ranh giới bảo vệ khỏi quyền đọc storage và database.

Đánh đổi phải cân nhắc:

- Không thể dùng `LIKE`, sắp xếp hoặc lập chỉ mục thông thường trên nội dung bản rõ mà CSDL không có.
- Mã hóa ngẫu nhiên đúng cách tạo ciphertext khác nhau cho cùng giá trị, khiến so sánh bằng trực tiếp không hoạt động.
- Ứng dụng giải mã hợp lệ vẫn có thể bị xâm nhập hoặc lạm dụng; cần chính sách cấp quyền, kiểm toán và giới hạn khối lượng truy cập.
- Quản lý khóa, luân chuyển khóa, phục hồi sự cố và hiệu năng trở thành một phần của thiết kế dữ liệu.

Đối với cột cần tra cứu theo bằng nhau, có thể cân nhắc **chỉ mục dẫn xuất bằng HMAC với khóa tách biệt**, nhưng chỉ mục vẫn để lộ quan hệ bằng nhau, tần suất xuất hiện và có thể mở ra nguy cơ dò đoán theo phân bố dữ liệu. Đây là lựa chọn cần được đánh giá riêng; không dùng hash không khóa của email/số điện thoại như giải pháp ẩn danh an toàn.

### 4.4. Mã hóa đầu cuối (end-to-end)

Khi chỉ các đầu cuối được định nghĩa mới giữ khóa và giải mã, bên trung gian không thể đọc nội dung đã mã hóa. Mô hình này có thể thích hợp cho một số loại thông điệp hoặc tài liệu, nhưng khó thực hiện với quy trình cần tìm kiếm, xử lý thanh toán, hỗ trợ người dùng hay kiểm tra nội dung tại máy chủ.

Không tự gọi việc truyền HTTPS là “mã hóa đầu cuối” nếu server ứng dụng hoặc proxy có khả năng giải mã và xử lý dữ liệu.

### 4.5. So sánh ngắn theo loại rủi ro

| Rủi ro | TLS | TDE/volume encryption | Mã hóa trường ở ứng dụng |
|---|---|---|---|
| Kẻ nghe lén trên đường mạng | Bảo vệ kênh có TLS đúng cấu hình | Không trực tiếp giải quyết | Bảo vệ ciphertext qua kênh, cần bảo vệ metadata |
| Lấy trộm đĩa hoặc snapshot đã mã hóa | Không trực tiếp giải quyết | Hữu ích | Hữu ích với trường đã mã hóa |
| Đọc file lưu trữ database ngoài hệ quản trị | Không trực tiếp giải quyết | Hữu ích | Hữu ích |
| Tài khoản SQL có quyền đọc cột | Không chặn | Không chặn kết quả bản rõ | Có thể chặn đọc bản rõ nếu tài khoản không có khóa/cổng giải mã |
| Ứng dụng hợp lệ bị lợi dụng để giải mã | Không chặn | Không chặn | Không đủ một mình; cần ủy quyền và giám sát |
| Bản rõ ghi vào application log | Không chặn | Chỉ bảo vệ log khi lưu | Không chặn nếu ứng dụng giải mã rồi log |
| Thu thập dữ liệu vượt mục đích | Không chặn | Không chặn | Không chặn |

## 5. Liên kết nhãn với chính sách kỹ thuật

Hãy thiết kế chính sách dữ liệu có thể được kiểm tra tại điểm sử dụng, thay vì giữ nhãn ở danh mục dữ liệu như một thông tin mô tả độc lập.

Ví dụ về data dictionary **minh họa**, không phải cấu hình sẵn dùng cho một KMS hay framework cụ thể:

~~~yaml
dataset: commerce.customer_profiles
owner: customer_operations
classification: restricted
fields:
  - name: customer_id
    classification: confidential
    category: indirect_identifier
    purposes: [order_fulfillment, customer_support]
    encryption:
      in_transit: tls
      at_rest: platform_encryption
  - name: email
    classification: restricted
    category: direct_identifier
    purposes: [login, transactional_notifications]
    access:
      plaintext_readers: [identity_service, notification_service]
      bulk_export: denied_by_default
    encryption:
      in_transit: tls
      at_rest: platform_encryption
      field_level: envelope_aead
      key_scope: customer_identity_domain
    logging: redact
  - name: delivery_address
    classification: restricted
    category: contact_location
    purposes: [order_delivery]
    access:
      plaintext_readers: [delivery_service]
    encryption:
      field_level: envelope_aead
      key_scope: order_delivery_domain
    logging: omit
retention:
  policy_ref: customer-data-retention-policy
  reevaluate_on: [purpose_complete, account_closed, deletion_request]
change_control:
  review_on: [new_field, new_purpose, new_recipient, new_export]
~~~

Các tên `envelope_aead`, `customer_identity_domain` và `policy_ref` chỉ là quy ước mô tả. Khi triển khai, cần có catalog và cơ chế policy enforcement thống nhất: nguồn dữ liệu nào, schema nào, vai trò nào được giải mã, tác vụ nào được sử dụng và sự kiện nào kích hoạt xóa.

Ví dụ bảng thực thi rút gọn:

| Dữ liệu | Nhãn | Người đọc bản rõ | Lớp mã hóa | Dữ liệu được xuất |
|---|---|---|---|---|
| `product_catalog.title` | Công khai | Người dùng sản phẩm | TLS và chính sách nền tảng | Tên sản phẩm được duyệt |
| `orders.order_total` | Mật | Dịch vụ đơn hàng và người được phân quyền | TLS + mã hóa lưu trữ | Chỉ số tổng hợp cho báo cáo |
| `customer_profiles.email` | Hạn chế | Dịch vụ danh tính/thông báo theo mục đích | TLS + mã hóa lưu trữ + mã hóa trường nếu cần | Không export đại trà; chỉ đầu ra cho phép |
| `orders.delivery_address` | Hạn chế | Dịch vụ giao hàng khi xử lý đơn | TLS + mã hóa trường khi cần tách khỏi DB | Trường tối thiểu cho đối tác vận chuyển |
| `payment_methods.payment_token` | Hạn chế | Dịch vụ thanh toán được ủy quyền | Mã hóa theo kiến trúc token và nhà cung cấp | Hạn chế nhận token ra khỏi ranh giới thanh toán |

Cần phân biệt `payment_token` với số thẻ thanh toán: mức rủi ro của token phụ thuộc khả năng sử dụng, tra ngược và phạm vi được phép; không mặc nhiên an toàn chỉ vì token không phải số thẻ gốc.

## 6. Thiết kế mã hóa trường và quản lý khóa

Một ví dụ phổ biến là **envelope encryption**:

- **DEK (Data Encryption Key):** khóa dùng trực tiếp để mã hóa giá trị hoặc nhóm dữ liệu.
- **KEK (Key Encryption Key):** khóa được hệ thống quản lý khóa (KMS/HSM) bảo vệ, dùng để bao (wrap) DEK.
- **Ciphertext:** nội dung đã mã hóa, kèm nonce/IV, thẻ xác thực và thông tin cần thiết để xác định cách giải mã.
- **AAD (Additional Authenticated Data):** dữ liệu liên kết được xác thực nhưng không mã hóa, chẳng hạn ID tenant, loại trường và phiên bản định dạng.

### 6.1. Sơ đồ dòng dữ liệu

~~~mermaid
flowchart LR
    U["Người dùng đã xác thực"] --> S["Dịch vụ nghiệp vụ<br/>kiểm tra quyền và mục đích"]
    S --> P["Phân loại + chính sách<br/>cấp phép giải mã"]
    P --> K["KMS / HSM<br/>cấp quyền dùng KEK"]
    S --> E["Mã hóa trường<br/>DEK + AEAD"]
    K --> E
    E --> D[("CSDL<br/>ciphertext + wrapped DEK")]
    D --> S
    S --> A["Đầu ra tối thiểu<br/>và masking"]
    S --> L["Audit metadata<br/>không chứa plaintext"]
~~~

Luồng tổng quát:

1. Dịch vụ nhận dữ liệu qua kết nối được bảo vệ; kiểm tra danh tính, tenant, mục đích và quyền xử lý.
2. Với trường được gắn nhãn và chính sách yêu cầu mã hóa ở tầng ứng dụng, dịch vụ lấy hoặc tạo DEK theo mô hình quản lý khóa đã thiết kế.
3. Dùng một thuật toán mã hóa có xác thực phù hợp, ví dụ **AES-GCM**, với nonce không được tái sử dụng cho cùng khóa.
4. Ghi ciphertext cùng metadata giải mã cần thiết và DEK đã được wrap; không ghi khóa bí mật dạng rõ vào database hoặc log.
5. Khi có yêu cầu xem dữ liệu, xác thực và ủy quyền **trước** khi cho phép thực hiện giải mã; giới hạn đầu ra chỉ còn các trường thật sự cần.
6. Ghi audit về người gọi, mục đích, bản ghi, kết quả cho phép/từ chối và khóa được sử dụng, nhưng tránh ghi plaintext hoặc giá trị khóa.

### 6.2. Ví dụ giả mã

Đây là **giả mã mô tả thiết kế**, không phải thư viện mã hóa tự triển khai:

~~~text
function saveDeliveryAddress(actor, orderId, tenantId, address):
    assertAuthorized(actor, "write_delivery_address", orderId, tenantId)
    assertPurpose(actor, "order_delivery")

    dek = keyManager.generateDataKey(keyScope = tenantId + "/delivery")
    nonce = secureRandomNonceForAead()
    aad = encodeCanonical(tenantId, orderId, "delivery_address", schemaVersion)
    ciphertextWithTag = AEAD.encrypt(dek.plaintext, nonce, address, aad)

    database.store({
        order_id: orderId,
        delivery_address_ciphertext: ciphertextWithTag,
        delivery_address_nonce: nonce,
        encrypted_dek: dek.wrapped,
        key_reference: dek.keyReference,
        schema_version: schemaVersion
    })

    securelyDiscardTemporaryPlaintext(dek.plaintext)
    auditWithoutSensitiveValues(actor, "write_delivery_address", orderId)
~~~

Trong triển khai thật, thư viện bảo mật và KMS quyết định cách sinh nonce, định dạng ciphertext, quản lý vòng đời khóa và làm sạch bộ nhớ. Không cố gắng tạo thuật toán hoặc cơ chế phân phối khóa riêng. AES-GCM cần tuân thủ tuyệt đối yêu cầu về **tính duy nhất của nonce với cùng khóa**. AAD phải được tái tạo chính xác khi giải mã; dùng biểu diễn có cấu trúc/canonical để tránh nhầm lẫn do nối chuỗi tùy ý.

Ví dụ AAD chứa `tenantId` và `orderId` giúp phát hiện trường hợp ciphertext bị gắn nhầm sang bản ghi hoặc tenant khác. AAD không che giấu metadata, nên không đặt bí mật cần giữ kín vào AAD.

### 6.3. Quản lý khóa là một phần của phân loại

Nhãn cao hơn thường đòi hỏi quyết định rõ ràng hơn về **ai kiểm soát khóa** và **ai được phép gọi giải mã**:

| Quyết định | Câu hỏi cần trả lời |
|---|---|
| Phạm vi khóa | Khóa cho toàn hệ thống, từng domain, từng tenant, từng bộ dữ liệu hay từng bản ghi? |
| Quyền dùng khóa | Vai trò nào có thể encrypt, decrypt, wrap, unwrap và quản trị cấu hình? |
| Phân tách trách nhiệm | Người quản trị CSDL có đồng thời được dùng khóa giải mã không? |
| Luân chuyển | Đổi KEK chỉ wrap lại DEK hay cần mã hóa lại dữ liệu bằng DEK mới? |
| Khôi phục | Nếu khóa mất, có cơ chế khôi phục được phê duyệt và kiểm toán không? |
| Sự cố | Khi nghi khóa lộ, có cách cô lập, thu hồi quyền và mã hóa lại phạm vi ảnh hưởng không? |
| Xóa | Có bản sao khóa hoặc DEK còn tồn tại ngoài chính sách retention không? |

**Không đặt khóa cùng kho dữ liệu dưới cùng miền quyền mà biện pháp mã hóa cần bảo vệ khỏi nó.** Giữ khóa trong biến môi trường hoặc file cấu hình cũng cần kiểm soát nghiêm túc; với dữ liệu nhạy cảm, ưu tiên dịch vụ quản lý khóa chuyên dụng và phân quyền theo dịch vụ/tác vụ.

**Luân chuyển KEK không đồng nghĩa ciphertext đã được mã hóa lại.** Nếu chỉ wrap lại DEK thì dữ liệu bên dưới vẫn sử dụng DEK cũ. Khi DEK bị lộ, có thể cần sinh DEK mới và mã hóa lại dữ liệu, cùng kế hoạch chuyển đổi định dạng và thu hồi khóa cũ.

## 7. Mã hóa phải đi cùng kiểm soát truy cập và masking

Xem tình huống nhân viên hỗ trợ cần biết đơn hàng đã giao hay chưa. Dịch vụ đơn hàng có quyền giải mã địa chỉ giao hàng để phục vụ vận chuyển, nhưng giao diện hỗ trợ **không cần trả về toàn bộ địa chỉ**.

Ví dụ phản hồi API hợp lý:

~~~json
{
  "orderId": "ORD-1258",
  "status": "DELIVERED",
  "deliveryArea": "Quận 3",
  "contactHint": "***1234"
}
~~~

API nên thực hiện kiểm tra quyền theo đơn hàng và tenant, đồng thời chỉ trả về các trường được phép. Tránh quy trình `decrypt mọi trường → serialize object đầy đủ → che bằng giao diện`, vì dữ liệu bản rõ đã xuất hiện trong network response, cache hoặc công cụ debug trước khi được che.

So sánh các kỹ thuật liên quan:

| Kỹ thuật | Mục tiêu chủ yếu | Có thể khôi phục bản gốc? | Hạn chế |
|---|---|---|---|
| **Encryption** | Giữ bí mật trước chủ thể không có khóa | Có, khi có khóa và quyền phù hợp | Không ngăn người được cấp giải mã lạm dụng |
| **Masking** | Hạn chế phần giá trị hiển thị/tiết lộ | Tùy cách triển khai và quyền đối với bản gốc | Che ở UI quá muộn vẫn làm lộ dữ liệu qua API |
| **Tokenization** | Thay giá trị bằng token tham chiếu hoặc đại diện | Có thể qua vault/mapping hoặc cơ chế định nghĩa | Token vẫn có thể bị sử dụng hoặc liên kết |
| **Hashing** | Tạo giá trị băm một chiều để so khớp/kiểm tra | Không giải mã theo nghĩa thông thường | Giá trị ít entropy dễ bị dò; không dùng hash đơn giản để ẩn danh PII |
| **Minimization** | Tránh thu thập hoặc xử lý trường dư thừa | Không áp dụng | Cần quyết định về mục đích và yêu cầu nghiệp vụ |
| **Access control** | Hạn chế ai được xem/làm gì và với dữ liệu nào | Không áp dụng | Cần kiểm tra ở mọi đường truy cập; dễ lỗi nếu chỉ dựa vào giao diện |

Các kỹ thuật này bổ trợ nhau. Ví dụ **email được mã hóa trong DB** vẫn phải được giới hạn khi giải mã cho dịch vụ gửi thông báo; một báo cáo doanh thu chỉ cần dữ liệu tổng hợp và không cần mang email được mã hóa theo.

## 8. Khi mã hóa ảnh hưởng đến truy vấn và phân tích

### 8.1. Tìm kiếm theo email

Nếu mỗi giá trị email được mã hóa ngẫu nhiên với nonce khác nhau, hai email trùng nhau có thể tạo ra ciphertext khác nhau. Vì vậy, câu lệnh sau **không còn tương đương tìm kiếm bằng bản rõ**:

~~~sql
SELECT customer_id
FROM customer_profiles
WHERE email_ciphertext = :encrypted_input;
~~~

Một thiết kế có thể sử dụng chỉ mục HMAC tách biệt cho giá trị đã chuẩn hóa:

~~~text
email_normalized = normalizeEmailAccordingToProductRules(email)
email_lookup_tag = HMAC(lookupKey, email_normalized)

STORE(email_ciphertext, email_lookup_tag)

LOOKUP:
  tag = HMAC(lookupKey, normalizeEmailAccordingToProductRules(input))
  candidates = queryByLookupTag(tag)
  authorizeAndDecryptOnlyRequiredCandidates(candidates)
~~~

**HMAC index không phải ẩn danh** và không thay thế giới hạn quyền: chỉ mục cho biết những bản ghi nào có cùng giá trị, có thể bị phân tích tần suất và phụ thuộc chất lượng bảo vệ khóa. Phải quyết định cách chuẩn hóa, xử lý khóa trùng, thay lookup key và đảm bảo logic tra cứu không làm lộ thông tin về sự tồn tại tài khoản.

### 8.2. Phân tích dữ liệu

Nếu nhóm BI chỉ cần doanh thu theo tháng/khu vực, hãy tạo tập dữ liệu giảm thiểu trường ngay trong pipeline:

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS month,
    delivery_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue
FROM authorized_orders_for_analytics
GROUP BY DATE_TRUNC('month', placed_at), delivery_region;
~~~

`authorized_orders_for_analytics` là view/tập nguồn đã được kiểm soát mục đích và phạm vi, không phải tên bảng có sẵn. Kết quả tổng hợp vẫn phải kiểm tra **nhóm nhỏ, khả năng suy luận chênh lệch giữa các truy vấn và khả năng nối với nguồn ngoài**. Mã hóa ở source không đồng nghĩa kết quả giải mã để phân tích được tự do chia sẻ.

### 8.3. Một sơ đồ chọn biện pháp

~~~mermaid
flowchart TD
    A["Dữ liệu thực sự cần cho mục đích?"] -->|Không| X["Không thu thập / loại bỏ"]
    A -->|Có| B["Phân loại dữ liệu và đánh giá rủi ro"]
    B --> C["Áp TLS + mã hóa lưu trữ theo chuẩn chung"]
    C --> D{"Ai cần đọc bản rõ?<br/>Có cần tách quyền khỏi DB?"}
    D -->|Có yêu cầu tách| E["Mã hóa trường ở ứng dụng<br/>KMS + cấp quyền giải mã"]
    D -->|Chưa cần| F["Kiểm soát DB/API<br/>quyền tối thiểu"]
    E --> G["Chỉ trả về dữ liệu cần thiết<br/>masking / tổng hợp"]
    F --> G
    G --> H["Gắn retention và xử lý bản sao"]
~~~

## 9. Phân loại và mã hóa theo toàn bộ vòng đời

### 9.1. Dữ liệu đang xử lý và log

Mã hóa lưu trữ không ngăn bản rõ xuất hiện trong RAM, trace, lỗi ứng dụng, log request, core dump, kết quả truy vấn, cache hoặc dashboard. Với trường `Restricted`:

- Chỉ giải mã tại tác vụ có quyền và trong phạm vi cần thiết.
- Tránh lưu plaintext vào log, analytics events, error messages, metrics labels, URL query string và các hệ thống giám sát bên thứ ba.
- Ưu tiên ghi metadata không nhạy cảm (mã sự kiện, mã lỗi, ID tương quan có quản lý) cho mục đích giám sát.
- Thiết lập thời hạn lưu cho log và hạn chế xuất lại dữ liệu.
- Kiểm tra đường xử lý ngoại lệ: stack trace hoặc debug dump không được tiết lộ khóa, thông tin bí mật hay payload nhạy cảm.

### 9.2. Backup, replica, export và môi trường kiểm thử

Mỗi bản sao kế thừa rủi ro từ dữ liệu nguồn:

| Nơi dữ liệu đi tới | Kiểm soát tối thiểu cần xem xét |
|---|---|
| Backup/snapshot | Mã hóa bản sao, phân quyền khôi phục, quản lý khóa, retention và thử phục hồi có kiểm soát |
| Read replica | TLS trong sao chép nếu cần, mã hóa lưu trữ, hạn chế tài khoản SQL, giám sát truy cập |
| ETL/warehouse | Giữ lineage và nhãn cột; chỉ mang trường cần, ngăn dữ liệu rõ ở staging/log |
| File CSV/Parquet export | Giới hạn trường/đối tượng nhận, mã hóa khi chuyển và lưu phù hợp, thời hạn hết hiệu lực hoặc xóa |
| Môi trường kiểm thử | Ưu tiên dữ liệu giả lập/tổng hợp; nếu bắt buộc dùng dữ liệu thật, có phê duyệt, kiểm soát và biến đổi phù hợp |
| Log/queue/cache | Không đưa plaintext vào khi có thể; nếu cần xử lý phải gắn phân quyền, TTL, mã hóa và chính sách xóa tương ứng |

Một tệp CSV có email được xuất ra khỏi hệ thống không còn được bảo vệ chỉ nhờ **TDE của database gốc**. Phân loại phải được thực hiện trên **dữ liệu đầu ra** và ranh giới người nhận.

### 9.3. Retention, xóa dữ liệu và crypto-shredding

Phân loại giúp nhận ra thông tin nào cần lịch lưu giữ nghiêm ngặt hơn, nhưng thời hạn thực tế phụ thuộc **mục đích sử dụng, nghĩa vụ lưu giữ và quy trình đã được phê duyệt**. Mã hóa không phải sự thay thế của retention.

**Crypto-shredding** là cách làm cho dữ liệu mã hóa trở nên không thể giải mã bằng việc hủy khóa thích hợp. Tuy nhiên, điều đó chỉ có thể hỗ trợ xóa hiệu quả khi thỏa các điều kiện:

- Khóa bị hủy **không còn bản sao phục hồi/escrow** và đã xét thời gian tồn tại khóa trong cache, backup hay hệ thống quản trị.
- Phạm vi khóa được thiết kế đủ hẹp để không vô tình mất dữ liệu vẫn phải lưu giữ.
- Không còn bản rõ ở log, export, cache, backup đã giải mã, hệ thống nhận hoặc dữ liệu phái sinh ngoài phạm vi kiểm soát.
- Quy trình kiểm chứng được việc không còn đường giải mã và xác định các bản sao còn phải chờ hết vòng đời.

**Xóa KEK không phải lúc nào cũng xóa dữ liệu**, vì có thể còn DEK rõ hoặc DEK được wrap bằng KEK khác. Tương tự, hủy một khóa dùng chung để xóa một cá nhân có thể làm mất toàn bộ dữ liệu của những người khác.

Ví dụ: khi kết thúc mục đích vận chuyển, hệ thống cần kiểm tra xóa `delivery_address` khỏi bảng đơn hàng, bảng staging, tệp giao hàng, index và log liên quan theo chính sách. Nếu sử dụng khóa độc lập cho tập dữ liệu đó, hủy khóa có thể là **một phần** của quy trình xóa; kết quả phải được đánh giá theo toàn bộ đường đi của dữ liệu và trách nhiệm đối với bản sao.

## 10. Sai lầm phổ biến và cách phòng tránh

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| “Đã bật TDE nên DB admin không thể xem thông tin khách hàng” | Truy vấn có quyền vẫn trả về plaintext | Phân quyền và xem xét mã hóa trường với khóa ngoài miền quyền DB |
| “Encryption khiến dữ liệu hết nhạy cảm” | Nhãn bị hạ sai, bản rõ vẫn xuất hiện ở nơi giải mã | Giữ nhãn theo nội dung/mục đích; kiểm tra đầu ra |
| “Mã hóa toàn bộ là đủ, không cần giảm thu thập” | Tăng lượng dữ liệu cần bảo vệ và trách nhiệm lưu giữ | Loại bỏ trường không cần thiết ngay từ thiết kế |
| Dùng một khóa cho mọi tenant và mọi loại dữ liệu | Sự cố khóa lan rộng; khó xóa theo phạm vi | Thiết kế scope theo domain/tenant/mục đích dựa trên rủi ro |
| Đưa khóa giải mã vào repository hoặc log | Người đọc code/log có thể giải mã dữ liệu | KMS/HSM hoặc giải pháp quản lý bí mật phù hợp; phân quyền và audit |
| Tự triển khai thuật toán mã hóa tùy biến | Lỗi nonce, IV, padding, MAC hoặc định dạng dẫn đến lộ dữ liệu | Dùng thư viện được kiểm chứng, primitive AEAD phù hợp |
| Mã hóa deterministically để dễ tìm kiếm mà không đánh giá | Lộ quan hệ bằng nhau/tần suất và tăng khả năng suy luận | Đánh giá threat model; cân nhắc token chỉ mục HMAC có quản lý |
| Masking chỉ trong trình duyệt | API và log đã chứa bản rõ | Giảm trường và masking trước khi xuất khỏi boundary |
| Chỉ mã hóa production | Backup, test và export trở thành đường rò rỉ | Truyền nhãn và chính sách đến mọi bản sao |
| Xóa khóa rồi công bố “mọi dữ liệu đã bị xóa” | Còn plaintext, khóa dự phòng hoặc bản sao ở nơi khác | Kiểm kê mọi đích, xác minh crypto-shredding và quy trình xóa |
| Luân chuyển KEK nhưng không đánh giá DEK bị lộ | Ciphertext vẫn do khóa dữ liệu cũ bảo vệ | Phân biệt rewrap với reencrypt và xử lý theo phạm vi sự cố |
| Cho phép mọi dịch vụ gọi decrypt vì có TLS | Lạm dụng quyền giải mã thông qua ứng dụng | Kiểm tra danh tính, tác vụ, tenant, mục đích, giới hạn và audit |

## 11. Tình huống thực hành: ba bên cần dữ liệu khác nhau

Một nền tảng bán hàng có các bảng:

~~~text
customers(
  customer_id, full_name, email, phone,
  birth_date, marketing_consent
)

orders(
  order_id, customer_id, delivery_address,
  order_total, order_status, placed_at
)

payment_methods(
  customer_id, payment_token
)
~~~

Ba bên cần sử dụng dữ liệu:

1. **Dịch vụ vận chuyển:** cần địa chỉ và số điện thoại liên hệ cho đơn đang giao.
2. **Nhà phân tích:** cần doanh thu theo tháng, khu vực.
3. **Nhân viên hỗ trợ:** cần xem trạng thái một đơn sau khi xác minh quyền truy cập.

### Yêu cầu

- Xác định nhãn đề xuất cho từng nhóm trường và giải thích vì sao `customer_id` không tự động là dữ liệu vô danh.
- Vẽ ranh giới nơi cần TLS, mã hóa lưu trữ và nơi có thể cân nhắc mã hóa trường.
- Quy định dịch vụ nào được giải mã `delivery_address` và `phone`, có yêu cầu kiểm tra mục đích, tenant, đơn hàng không.
- Thiết kế đầu ra cho ba bên với dữ liệu ít nhất có thể.
- Giải thích retention và quy trình xóa khi đơn hoàn tất; lưu ý backup, log và dữ liệu đối tác.
- Nêu hai hạn chế của mô hình mã hóa đã lựa chọn và cách giảm rủi ro.

### Gợi ý giải pháp

| Bên sử dụng | Đầu ra tối thiểu | Kiểm soát |
|---|---|---|
| Dịch vụ vận chuyển | Mã đơn, thông tin giao hàng/ liên hệ cần thiết cho đơn đang xử lý | Có quyền giải mã trường theo mục đích giao hàng; hạn chế thời gian và phạm vi; kiểm soát chia sẻ sang đối tác |
| Nhà phân tích | Tháng, khu vực phù hợp, số đơn, tổng doanh thu | Dữ liệu tổng hợp; kiểm tra nhóm nhỏ và khả năng tái nhận dạng; không cần email, số điện thoại hay địa chỉ cụ thể |
| Nhân viên hỗ trợ | Mã đơn, trạng thái, gợi ý xác minh đã che nếu cần | Truy vấn theo đúng quyền trên đơn; không trả về token thanh toán hay dữ liệu định danh đầy đủ |

`email`, `phone`, `delivery_address` thường cần mức **Hạn chế**; `customer_id` là định danh gián tiếp, có thể nối dữ liệu; `order_total` và `placed_at` gắn với cá nhân có thể ở mức **Mật** hoặc cao hơn tùy ngữ cảnh; `payment_token` phải đánh giá theo khả năng token được sử dụng/tra ngược. Nếu hệ thống chỉ cần biết khách hàng đủ tuổi, hãy xem xét thay `birth_date` bằng kết quả xác nhận đủ tuổi, khi cách xác minh và mục đích cho phép.

Một phương án là dùng TLS cho mọi luồng nhạy cảm, mã hóa lưu trữ cho CSDL/bản sao và mã hóa trường cho `delivery_address`, `phone` khi cần tách khỏi miền quyền DB. Chỉ dịch vụ tác vụ có quyền mới giải mã. Cần ghi rõ **dữ liệu nào không phải giải mã**: báo cáo doanh thu, dashboard trạng thái, log vận hành và bản dữ liệu thử nghiệm.

Điểm cần đánh giá thêm: chi phí vận hành khóa, độ trễ và phục hồi; khả năng tìm kiếm cột đã mã hóa; giới hạn cấp quyền giải mã; xử lý bản sao xuất ra; nguy cơ người được quyền sử dụng sai mục đích. Việc quyết định thời hạn retention phải dựa trên chính sách hợp lệ của đơn vị, không tùy ý gán một số ngày cố định.

## 12. Checklist khi triển khai chính sách

- [ ] Mọi dataset/cột nhạy cảm có nhãn, chủ sở hữu, mục đích và các đích chia sẻ.
- [ ] Mô hình đe dọa nói rõ dữ liệu cần tránh bị đọc tại network, storage, DB hay ứng dụng.
- [ ] Quyết định mã hóa được ánh xạ từ **nhãn + ngữ cảnh + mối đe dọa**, có ngoại lệ được duyệt.
- [ ] Kênh truyền được bảo vệ tại mọi bước xử lý và kiểm tra nơi TLS kết thúc.
- [ ] Mã hóa lưu trữ bao phủ snapshot, backup, export theo nhu cầu bảo vệ.
- [ ] Trường được mã hóa ở ứng dụng có thư viện, định dạng AEAD, nonce và AAD được quản lý đúng.
- [ ] KMS/HSM, quyền dùng khóa, logging, phục hồi và luân chuyển được thiết kế và kiểm thử.
- [ ] API kiểm tra quyền theo tác vụ, tenant, bản ghi và mục đích **trước** khi giải mã.
- [ ] Đầu ra được tối thiểu hóa; masking/aggregation được áp trước khi dữ liệu rời ranh giới tin cậy.
- [ ] Log, trace, queue, cache, test và warehouse không làm lộ bản rõ ngoài phạm vi cho phép.
- [ ] Retention và xóa theo mục đích; crypto-shredding chỉ được dùng khi đáp ứng điều kiện về khóa và bản sao.
- [ ] Thay đổi schema, người nhận, use case hoặc đích dữ liệu sẽ kích hoạt đánh giá lại nhãn và biện pháp mã hóa.

**Điểm cần ghi nhớ:** Classification quyết định **cần bảo vệ dữ liệu nào, trước rủi ro nào và trong hoàn cảnh nào**; encryption cung cấp một cơ chế bảo vệ có thể kiểm tra được. Giá trị của thiết kế nằm ở việc kết hợp **phân loại, tối thiểu hóa, quyền truy cập, mã hóa, quản lý khóa, masking và vòng đời lưu giữ/xóa** thành chính sách vận hành xuyên suốt, từ bảng dữ liệu nguồn đến bản sao cuối cùng.

