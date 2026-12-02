# Quản lý khóa mã hóa

## 1. Mục tiêu học tập và bối cảnh

Sau bài học này, người học có thể:

- Giải thích vì sao bảo vệ **khóa mã hóa** quan trọng ngang với việc lựa chọn thuật toán mã hóa.
- Phân biệt khóa mã hóa dữ liệu (DEK), khóa bảo vệ khóa (KEK), khóa công khai/riêng tư và vai trò của KMS/HSM.
- Thiết kế vòng đời khóa từ tạo, cấp phát, sử dụng, xoay vòng, vô hiệu hóa đến hủy bỏ; xử lý được việc khôi phục và ứng phó lộ khóa.
- Gắn quyết định quản lý khóa với quyền riêng tư: giảm dữ liệu thu thập, giới hạn mục đích, phân quyền, chia sẻ an toàn, lưu giữ và xóa dữ liệu cá nhân.
- Phát hiện các lỗi vận hành phổ biến và đề xuất cách giám sát, kiểm thử phù hợp.

Trong phạm vi **SECURITY_DATA_PROTECTION_PRIVACY**, mã hóa là một biện pháp kỹ thuật bảo vệ dữ liệu cá nhân xuyên suốt vòng đời xử lý. Quản lý khóa quyết định biện pháp đó có thực sự hiệu quả hay không. Một cơ sở dữ liệu mã hóa bằng thuật toán mạnh vẫn có thể bị đọc nếu khóa bị ghi trong mã nguồn, cấp quyền quá rộng hoặc lưu ngay bên cạnh dữ liệu mà không có kiểm soát tương xứng.

**Nguyên tắc trọng tâm:** dữ liệu cần được xử lý đúng mục đích, tối thiểu hóa ngay từ khâu thu thập, và chỉ người/hệ thống có nhu cầu hợp lệ mới có thể truy cập khóa để giải mã. Mã hóa không thay thế được thông báo minh bạch, cơ sở xử lý dữ liệu, kiểm soát truy cập hay đáp ứng quyền của chủ thể dữ liệu.

## 2. Khóa mã hóa là gì, và cần bảo vệ những gì?

**Khóa mã hóa** là giá trị bí mật hoặc thuộc cặp khóa, được thuật toán mật mã sử dụng để mã hóa, giải mã, xác thực hoặc ký số. Dữ liệu đã mã hóa thường gọi là **ciphertext**; dữ liệu ban đầu là **plaintext**. Khóa phải phù hợp mục đích, thuật toán và phạm vi sử dụng.

Hệ thống cần bảo vệ đồng thời ba thuộc tính:

| Thuộc tính | Ý nghĩa trong quản lý khóa | Ví dụ sự cố |
| --- | --- | --- |
| **Bí mật** | Người không có thẩm quyền không lấy hoặc dùng được khóa để giải mã. | Khóa nằm trong repository công khai hoặc bản ghi log. |
| **Toàn vẹn** | Không ai âm thầm thay thế khóa, chính sách hay ngữ cảnh sử dụng. | Tài khoản bị chiếm quyền đổi cấu hình KMS sang khóa của bên tấn công. |
| **Sẵn sàng** | Dữ liệu hợp lệ vẫn giải mã được khi cần, kể cả sau thay đổi hệ thống hoặc khôi phục. | Xóa phiên bản khóa cũ trước khi chuyển đổi toàn bộ ciphertext. |

Khóa chỉ là một phần của hệ thống bảo vệ. **Quyền gọi API giải mã** cũng là tài sản nhạy cảm: kẻ tấn công có thể đọc dữ liệu qua ứng dụng hoặc KMS dù không trích xuất được vật liệu khóa.

### 2.1. Các loại khóa thường gặp

| Khái niệm | Chức năng chính | Lưu ý thiết kế |
| --- | --- | --- |
| **DEK — Data Encryption Key** | Mã hóa trực tiếp bản ghi, tệp hoặc trường dữ liệu. | Nên giới hạn phạm vi: theo đối tượng, nhóm dữ liệu hay tenant tùy yêu cầu cách ly và xóa. |
| **KEK — Key Encryption Key** | Mã hóa/bọc DEK, giúp quản trị khóa dữ liệu ở quy mô lớn. | Quyền sử dụng KEK phải hạn chế; thường được quản lý bằng KMS/HSM. |
| **Cặp khóa công khai/riêng tư** | Trao đổi khóa, mã hóa bất đối xứng hoặc ký số tùy thuật toán. | Khóa công khai có thể phân phối, khóa riêng tư phải bảo vệ và giới hạn mục đích. |
| **Khóa ký hoặc HMAC** | Bảo đảm tính xác thực/toàn vẹn cho thông điệp. | Không tự ý tái sử dụng khóa mã hóa dữ liệu cho mục đích ký/xác thực. |
| **Khóa gốc (root/master key)** | Là gốc tin cậy của hệ thống phân cấp khóa. | Cần giới hạn thao tác quản trị và có chiến lược phục hồi được kiểm soát. |

Trong ứng dụng doanh nghiệp, các thuật ngữ như *customer-managed key* hay *service-managed key* còn mô tả **ai quản trị khóa**; chúng không mặc nhiên chỉ một thuật toán hay một cấp trong cấu trúc DEK/KEK.

### 2.2. Công cụ quản lý khóa

- **KMS (Key Management Service):** dịch vụ tạo, quản lý quyền sử dụng, ghi nhận thao tác và hỗ trợ xoay vòng/phiên bản khóa; một số dịch vụ bọc và giải bọc DEK.
- **HSM (Hardware Security Module):** phần cứng hoặc dịch vụ phần cứng giúp bảo vệ và thực hiện một số thao tác mật mã trong ranh giới bảo mật được kiểm soát. Mức bảo đảm cụ thể phụ thuộc sản phẩm, cấu hình và đánh giá chứng nhận.
- **Secrets manager:** quản lý mật khẩu, token và các bí mật ứng dụng; có thể tích hợp KMS nhưng không đồng nghĩa với hệ thống quản lý khóa mã hóa hoàn chỉnh.

Không tự lưu khóa trong file cấu hình, biến môi trường dài hạn, Docker image, mã nguồn hoặc bảng dữ liệu nếu có thể dùng dịch vụ khóa chuyên dụng và danh tính máy (workload identity). Biến môi trường vẫn có nguy cơ bị lộ qua tiến trình, dump hoặc công cụ quan sát.

## 3. Kiến trúc envelope encryption (mã hóa phong bì)

Mã hóa trực tiếp mọi bản ghi bằng một khóa gốc dùng chung tạo ra phạm vi tác động quá lớn khi khóa bị lộ. **Envelope encryption** tách hai vai trò: DEK bảo vệ nội dung; KEK bảo vệ DEK. Một bản ghi có thể lưu ciphertext, DEK đã bọc, định danh phiên bản KEK, nonce/IV và các thông số xác thực cần thiết.

~~~mermaid
flowchart TD
    A["Dữ liệu cá nhân cần bảo vệ"] --> B["Mã hóa bằng DEK"]
    B --> C["Ciphertext + nonce + tag"]
    D["KMS/HSM: KEK và chính sách sử dụng"] --> E["Bọc DEK"]
    F["DEK sinh ngẫu nhiên"] --> B
    F --> E
    E --> G["DEK đã bọc + mã phiên bản khóa"]
    C --> H[("Kho lưu dữ liệu")]
    G --> H
    I["Ứng dụng có quyền hợp lệ"] --> J["Yêu cầu KMS giải bọc DEK"]
    H --> J
    D --> J
    J --> K["Giải mã và kiểm tra tag"]
    H --> K
~~~

**Luồng ghi dữ liệu:**

1. Ứng dụng xác thực người dùng, kiểm tra mục đích và quyền xử lý trước khi tiếp nhận dữ liệu cá nhân; chỉ thu thập trường thực sự cần.
2. Sinh DEK bằng bộ sinh số ngẫu nhiên an toàn mật mã, hoặc yêu cầu KMS tạo data key, tùy kiến trúc.
3. Mã hóa dữ liệu bằng thuật toán đã được đánh giá, ví dụ AES-GCM, với nonce **không được trùng khi dùng cùng một khóa**, và AAD (*additional authenticated data*) phù hợp.
4. Bọc DEK bằng KEK được quản lý trong KMS/HSM; lưu ciphertext cùng DEK đã bọc và metadata tối thiểu để giải mã.
5. Giới hạn thời gian DEK plaintext tồn tại trong bộ nhớ và không ghi nó vào log, crash dump hoặc hệ thống theo dõi.

**Luồng đọc dữ liệu:** kiểm tra quyền truy cập bản ghi và mục đích trước; ứng dụng được cấp đúng quyền mới yêu cầu KMS giải bọc DEK; giải mã và kiểm tra tính xác thực, sau đó chỉ trả về dữ liệu cần thiết. Nếu kiểm tra tag/AAD thất bại, phải từ chối kết quả và ghi nhận sự cố kỹ thuật phù hợp.

Ví dụ mã giả minh họa ý tưởng (tên hàm tùy SDK, chưa phải mã sản xuất):

~~~text
function encryptRecord(principal, recordId, tenantId, personalData):
    authorize(principal, "write", tenantId, recordId)
    context = { tenant_id: tenantId, record_id: recordId }
    (plainDek, wrappedDek, kekVersion) = kms.generateDataKey(context)
    nonce = secureRandomBytes(12)
    (ciphertext, tag) = AES_GCM.encrypt(plainDek, nonce, personalData, aad=context)
    bestEffortClear(plainDek)
    database.store(recordId, ciphertext, nonce, tag, wrappedDek, kekVersion)

function decryptRecord(principal, recordId, tenantId):
    authorize(principal, "read", tenantId, recordId)
    row = database.get(recordId)
    context = { tenant_id: tenantId, record_id: recordId }
    plainDek = kms.unwrapDataKey(row.wrappedDek, row.kekVersion, context)
    result = AES_GCM.decrypt(plainDek, row.nonce, row.ciphertext, row.tag, aad=context)
    bestEffortClear(plainDek)
    return onlyFieldsAuthorizedFor(principal, result)
~~~

**Lưu ý thực thi:** nonce 12 byte là lựa chọn phổ biến cho AES-GCM nhưng phải dùng API đúng cách và bảo đảm không tái sử dụng nonce với cùng DEK. AAD cần được biểu diễn/chuẩn hóa nhất quán khi mã hóa và giải mã; không đưa thông tin cá nhân nhạy cảm vào metadata hoặc ngữ cảnh KMS nếu nhà cung cấp có thể ghi log. Xóa dữ liệu khỏi bộ nhớ bằng **bestEffortClear** là giới hạn phụ thuộc runtime, đặc biệt trong ngôn ngữ có garbage collector.

Khi áp dụng encryption at rest ở cấp ổ đĩa, cần hiểu rằng ứng dụng hoặc tài khoản database có quyền đọc vẫn có thể thấy plaintext sau giải mã tự động. Mã hóa cấp trường hoặc bản ghi, phân quyền ứng dụng và cách ly khóa có thể giảm phạm vi ảnh hưởng nhưng tăng chi phí vận hành.

## 4. Vòng đời quản lý khóa

Khóa phải được kiểm soát từ khi sinh ra đến khi kết thúc trách nhiệm bảo vệ dữ liệu liên quan.

| Giai đoạn | Việc cần làm | Điểm kiểm soát quyền riêng tư |
| --- | --- | --- |
| **Lập kế hoạch** | Phân loại dữ liệu, chọn thuật toán, cấp khóa, chủ sở hữu, thời hạn, phạm vi và quyền sử dụng. | Mỗi mục đích xử lý, loại dữ liệu hoặc tenant có cần vùng khóa riêng? |
| **Tạo khóa** | Dùng CSPRNG/HSM/KMS, cấu hình thuật toán và quyền ban đầu. | Không tạo khóa yếu, dự đoán được hoặc chia sẻ vô hạn. |
| **Cấp phát và sử dụng** | Cấp quyền theo danh tính máy, nhiệm vụ và môi trường; xác thực và ghi nhận việc sử dụng. | Hạn chế ứng dụng có thể giải mã dữ liệu ngoài nhu cầu thực tế. |
| **Lưu và sao lưu** | Bảo vệ vật liệu khóa, lưu phiên bản, kiểm soát bản sao/phục hồi theo chính sách. | Khóa dự phòng không trở thành đường vòng truy cập dữ liệu cá nhân. |
| **Xoay vòng** | Tạo phiên bản mới, chuyển sang dùng khi ghi mới; cập nhật dữ liệu/DEK cũ theo kế hoạch. | Tránh lộ khóa kéo dài, bảo đảm dữ liệu cũ vẫn xử lý hợp lệ. |
| **Vô hiệu hóa/thu hồi quyền** | Ngăn khóa hoặc một danh tính tiếp tục sử dụng, điều tra và đánh giá ảnh hưởng. | Giảm thời gian tiếp cận dữ liệu khi quyền bị thu hồi hoặc nghi ngờ lộ khóa. |
| **Hủy khóa** | Xóa/hủy các bản sao và vật liệu khóa khi hết nhu cầu, có kiểm chứng. | Chỉ thực hiện khi phù hợp lịch lưu giữ, yêu cầu xóa, nghĩa vụ pháp lý và khả năng phục hồi. |

Một khóa có thể có nhiều phiên bản. **Phiên bản dùng cho dữ liệu mới** và **phiên bản cần giữ để đọc dữ liệu cũ** là hai trạng thái khác nhau. Không xóa phiên bản cũ cho tới khi chắc chắn không còn ciphertext hoặc bản sao lưu hợp lệ phụ thuộc nó.

### 4.1. Quy định phạm vi khóa

Chọn phạm vi dựa trên *blast radius* (mức độ ảnh hưởng khi khóa lộ), khả năng xóa độc lập và chi phí quản trị:

- **Một DEK cho toàn hệ thống:** dễ triển khai nhưng khi lộ khóa có thể ảnh hưởng mọi bản ghi; khó xóa mật mã từng người.
- **DEK theo tenant hoặc bộ dữ liệu:** cải thiện cách ly khách hàng/nhóm dữ liệu nhưng việc hủy khóa ảnh hưởng toàn bộ phạm vi đó.
- **DEK theo đối tượng/bản ghi:** hỗ trợ cách ly và khả năng hủy khóa chọn lọc, đổi lại tăng metadata, số lượng khóa và công việc xoay vòng.

Sự phân chia này cần nhất quán với cả bản sao, bản backup, chỉ mục tìm kiếm, báo cáo, dữ liệu xuất và hệ thống thứ ba. Dùng chung một KEK không tự động làm mất tính cách ly nếu DEK riêng và quyền sử dụng được thiết kế đúng, nhưng **hủy KEK chung** sẽ ảnh hưởng nhiều DEK.

### 4.2. Xoay vòng không đồng nghĩa hủy khóa

Có hai hoạt động cần phân biệt:

1. **Xoay KEK / rewrap DEK:** tạo hoặc dùng phiên bản KEK mới để bọc lại DEK. Nội dung dữ liệu không nhất thiết phải được mã hóa lại nếu DEK giữ nguyên.
2. **Xoay DEK / re-encrypt dữ liệu:** tạo DEK mới và mã hóa lại nội dung; cần khi DEK bị nghi ngờ lộ hoặc khi muốn giảm lượng dữ liệu được bảo vệ bởi một DEK.

Một số KMS xoay phiên bản KEK tự động nhưng **không** tự mã hóa lại toàn bộ ciphertext. Khi thay đổi, cần thử đọc dữ liệu cũ, đánh giá khả năng rollback, kiểm tra backup và có lộ trình chuyển đổi toàn bộ dữ liệu liên quan.

Chu kỳ xoay vòng phải dựa trên phân loại dữ liệu, mục đích dùng khóa, lượng dữ liệu, thời gian sử dụng, ràng buộc hợp đồng/quy định và mô hình đe dọa. **Không có một mốc ngày cố định phù hợp cho mọi hệ thống.** Phải kích hoạt xoay vòng ngoài lịch khi khóa nghi bị lộ, phân quyền sai, nhân sự/đối tác thay đổi hoặc phát hiện lỗi mật mã.

## 5. Quyền sử dụng khóa và phân tách trách nhiệm

Trọng tâm không chỉ là ai **xem** được vật liệu khóa, mà còn là ai **gọi chức năng giải mã**. Phải áp dụng xác thực, ủy quyền và kiểm soát dữ liệu ở cả ứng dụng lẫn KMS.

| Vai trò | Quyền nên có | Quyền cần hạn chế |
| --- | --- | --- |
| **Ứng dụng xử lý dữ liệu** | Mã hóa/giải mã đúng khóa, dữ liệu, môi trường và tenant được phép. | Xuất khóa gốc, quản trị chính sách khóa, giải mã tùy ý tất cả tenant. |
| **Quản trị nền tảng/KMS** | Cấu hình, xoay vòng, giám sát và khôi phục theo nhiệm vụ. | Truy cập plaintext nghiệp vụ nếu không có lý do được phê duyệt. |
| **Nhóm bảo mật** | Xem chính sách, cảnh báo, nhật ký truy cập và kiểm toán. | Quyền giải mã hàng loạt chỉ để phục vụ giám sát. |
| **Bộ phận quyền riêng tư/quản trị dữ liệu** | Định nghĩa mục đích, lịch lưu giữ, yêu cầu xóa, chia sẻ và đánh giá tác động. | Truy cập khóa hoặc plaintext ngoài quy trình cần thiết. |

Biện pháp triển khai:

- Dùng **least privilege**, tài khoản dịch vụ theo môi trường, xác thực mạnh, danh tính máy ngắn hạn; tách **production**, **staging** và **development**.
- Phân tách quyền *quản trị khóa*, *sử dụng khóa* và *đọc dữ liệu*. Các hành động có rủi ro cao như xóa khóa hoặc thay đổi chính sách cần quy trình phê duyệt phù hợp.
- Gắn điều kiện quyền với mục đích và phạm vi dữ liệu; ví dụ service xử lý thanh toán không có quyền giải mã hồ sơ sức khỏe hay toàn bộ tenant khác.
- Thiết lập quyền truy cập khẩn cấp (**break glass**) có thời hạn, ghi log và kiểm tra sau sự kiện; thu hồi khi hết nhu cầu.
- Kiểm tra định kỳ tài khoản không hoạt động, quyền mở rộng ngoài dự kiến, key alias trỏ sai đích và các tích hợp bên thứ ba.

**KMS không thay thế kiểm soát truy cập nghiệp vụ:** nếu ứng dụng có quyền giải mã mọi bản ghi, lỗi phân quyền ở API vẫn có thể làm lộ dữ liệu. Hai lớp kiểm soát phải bổ trợ nhau.

## 6. Quản lý khóa theo vòng đời dữ liệu cá nhân

Trong Privacy by Design, quyết định về khóa bắt đầu **trước khi thu thập dữ liệu**. Có thể dùng bảng câu hỏi sau ở mỗi giai đoạn:

| Giai đoạn dữ liệu | Câu hỏi thiết kế | Biện pháp liên quan đến khóa |
| --- | --- | --- |
| **Xác định mục đích/thu thập** | Trường này có thật sự cần? Độ nhạy là gì? | Không mã hóa rồi thu thập dư thừa; phân loại dữ liệu trước khi chọn cấp khóa. |
| **Lưu trữ** | Ai cần giải mã và trong bao lâu? | DEK/KEK theo phạm vi, KMS, giám sát và tách quyền. |
| **Sử dụng/phân tích** | Có cần plaintext đầy đủ? | Giải mã khi cần, trả trường tối thiểu; cân nhắc tokenization, masking hoặc dữ liệu tổng hợp. |
| **Chia sẻ/chuyển giao** | Bên nhận cần dữ liệu nào, trong thời gian nào? | Truyền qua kênh được bảo vệ; cấp quyền/bọc khóa theo đối tượng nhận, không gửi kèm khóa bí mật qua cùng kênh thiếu bảo vệ. |
| **Lưu giữ/backup** | Bao lâu phải giữ? Bản sao nào phụ thuộc khóa? | Kiểm kê ciphertext, khóa, phiên bản và bản dự phòng; đặt lịch xóa phù hợp. |
| **Xóa/hết hạn** | Có yêu cầu xóa hợp lệ? Có nghĩa vụ giữ lại? | Xóa bản ghi và bản sao liên quan; cân nhắc cryptographic erasure khi thiết kế cho phép. |
| **Ứng phó sự cố** | Khóa/bản ghi nào bị ảnh hưởng, ai đã giải mã? | Vô hiệu hóa quyền, xoay khóa, đánh giá lịch sử truy cập và tác động quyền riêng tư. |

### 6.1. Mã hóa, che giấu và ẩn danh không giống nhau

- **Mã hóa:** biến plaintext thành ciphertext có thể giải mã khi có khóa thích hợp. Dữ liệu mã hóa thường vẫn là dữ liệu cá nhân khi có khả năng liên kết/khôi phục danh tính.
- **Masking:** che một phần giá trị trong giao diện, log hoặc dữ liệu thử nghiệm, ví dụ hiển thị số điện thoại thành **09******42**. Masking không tự bảo vệ được bản gốc nếu backend hoặc người dùng vẫn truy xuất được plaintext.
- **Tokenization/pseudonymization:** thay giá trị nhận dạng bằng mã đại diện; bảng ánh xạ hoặc khả năng liên kết ngược vẫn phải được bảo vệ.
- **Ẩn danh thực sự:** yêu cầu đánh giá khả năng tái nhận dạng trong bối cảnh cụ thể; mã hóa, masking hay tokenization không tự biến dữ liệu thành ẩn danh.

Một lựa chọn tốt có thể là **không giải mã**: báo cáo tổng hợp chỉ cần số lượng, hệ thống chăm sóc khách hàng chỉ cần bốn số cuối, hoặc môi trường kiểm thử dùng dữ liệu tổng hợp.

### 6.2. Quyền của chủ thể dữ liệu và xóa bằng mật mã

**Cryptographic erasure (crypto-shredding)** là làm cho ciphertext không còn giải mã được bằng cách hủy khóa thích hợp. Cách này chỉ đạt mục tiêu khi có thể xác minh rằng:

1. Phạm vi dữ liệu yêu cầu xóa được bảo vệ bằng khóa riêng, không dùng chung với dữ liệu phải giữ.
2. Không còn plaintext, key cache, bản xuất, bản ghi log hoặc bản sao có thể đọc được ngoài phạm vi khóa đã hủy.
3. Tất cả bản sao khóa, bản backup và cơ chế khôi phục đã được xử lý đúng chính sách; không có phiên bản khóa khác còn giải mã được.
4. Quá trình xóa không vi phạm yêu cầu lưu giữ bắt buộc, nghĩa vụ pháp lý hoặc tình trạng bảo toàn chứng cứ.

Vì vậy, **xóa khóa không luôn đồng nghĩa xóa toàn bộ dữ liệu cá nhân**. Nếu nhiều người dùng chung DEK, hủy DEK sẽ xóa quyền truy cập của cả nhóm; nếu vẫn còn plaintext ở kho phụ thì crypto-erasure chưa đầy đủ. Quy trình đáp ứng yêu cầu xóa cần kiểm kê hệ thống nguồn, replica, backup, dữ liệu chia sẻ và lịch thực thi xóa.

## 7. Giám sát, kiểm toán và xử lý sự cố khóa

Hệ thống nên ghi nhận tối thiểu: danh tính dịch vụ/yêu cầu, hành động với khóa, thời điểm, mã khóa và phiên bản, kết quả cho phép/từ chối, môi trường, tenant hoặc phạm vi được phép. **Không ghi plaintext, DEK chưa bọc, token truy cập hay dữ liệu nhạy cảm vào log**. Xác định chính sách lưu giữ log phù hợp mục đích kiểm toán.

Các tín hiệu cần cảnh báo gồm:

- Lượng lệnh giải mã tăng đột ngột, từ danh tính mới, tenant bất thường hoặc ngoài khung giờ dự kiến.
- Thay đổi chính sách khóa, quyền xuất khóa, xóa/vô hiệu hóa khóa, thay đổi principal được cấp quyền.
- Truy cập thất bại hàng loạt hoặc cố dùng phiên bản khóa cũ sau giai đoạn chuyển đổi.
- Khóa sắp hết vòng đời, khóa không có chủ sở hữu, backup không khôi phục được hoặc độ trễ KMS vượt giới hạn.

**Nếu nghi khóa bị lộ**, quy trình xử lý nên diễn ra theo thứ tự hợp lý:

1. **Ngăn truy cập tiếp diễn:** thu hồi phiên, định danh dịch vụ hoặc quyền KMS liên quan; cân nhắc vô hiệu hóa khóa theo khả năng duy trì vận hành.
2. **Khoanh vùng:** xác định loại khóa, phiên bản, phạm vi ciphertext, tenant, dữ liệu cá nhân và thời điểm có nguy cơ lộ; đối chiếu log ứng dụng và KMS.
3. **Khôi phục bảo vệ:** tạo khóa mới, chuyển sang mã hóa dữ liệu mới và rewrap/re-encrypt phần dữ liệu bị ảnh hưởng theo mức độ lộ; không mặc định chỉ xoay KEK là đủ.
4. **Đánh giá quyền riêng tư:** xác định dữ liệu có thể bị truy cập, mức độ tác động và nghĩa vụ thông báo/khắc phục theo luật, hợp đồng và quy trình nội bộ áp dụng.
5. **Rà soát nguyên nhân:** sửa đường lộ khóa, thu hẹp quyền, kiểm thử phục hồi và bổ sung khả năng phát hiện.

Việc thực sự đánh giá phạm vi lộ dữ liệu phải xét **khả năng kẻ tấn công đã giải mã trước khi thu hồi quyền**. Thu hồi khóa chỉ chặn các thao tác tiếp theo, không thu hồi được plaintext đã bị sao chép.

## 8. Ví dụ thiết kế: hồ sơ khách hàng trên nền tảng đa tenant

Giả sử ứng dụng lưu **họ tên, email, số điện thoại và lịch sử yêu cầu hỗ trợ** của khách hàng thuộc nhiều doanh nghiệp. Người dùng có thể yêu cầu xem hoặc xóa dữ liệu theo chính sách; đội hỗ trợ chỉ cần thấy một phần thông tin.

**Thiết kế đề xuất:**

1. **Giảm thu thập:** chỉ lưu trường cần cho chức năng và quy định thời hạn lưu giữ theo mục đích. Không lưu bản sao hồ sơ trong log debug.
2. **Tách phạm vi:** mã hóa các trường nhạy cảm ở cấp ứng dụng với DEK theo bản ghi hoặc đối tượng nếu cần xóa độc lập; KEK trong KMS; namespace/quyền gắn với tenant.
3. **Quyền truy cập:** nhân viên hỗ trợ thấy tên hiển thị và số điện thoại đã che; thao tác cần toàn bộ số điện thoại phải được cấp quyền nghiệp vụ và ghi nhận.
4. **Chia sẻ:** khi tích hợp đối tác gửi thông báo, chỉ truyền trường được phê duyệt qua kênh bảo mật; không trao khóa KEK/DEK để đối tác tự giải mã kho dữ liệu.
5. **Lưu giữ và xóa:** yêu cầu xóa kích hoạt xóa bản ghi, chỉ mục, bản xuất liên quan; nếu dùng khóa độc lập, đánh giá crypto-erasure và xử lý backup có khả năng phục hồi; ghi bằng chứng xóa không chứa nội dung nhạy cảm.
6. **Xoay khóa:** khi KEK định kỳ thay đổi, rewrap DEK; nếu nghi DEK của một bản ghi bị lộ, mã hóa lại bản ghi đó bằng DEK mới; kiểm tra chức năng đọc dữ liệu cũ trước khi hủy khóa cũ.

**Minh họa hai quyết định sai:**

- Mọi tenant dùng chung một khóa và cùng một service account có quyền giải mã toàn bộ. Một lỗ hổng API ở tenant A có thể dẫn đến việc lộ dữ liệu tenant B.
- Hệ thống xóa DEK sau khi xóa hồ sơ ở database nhưng vẫn còn file CSV xuất thủ công chứa plaintext. Yêu cầu xóa chưa được thực hiện đầy đủ.

**Khi nào cần đánh giá tác động quyền riêng tư?** Khi hệ thống xử lý dữ liệu cá nhân có rủi ro đáng kể — ví dụ quy mô lớn, dữ liệu nhạy cảm, chia sẻ với nhiều bên hoặc thay đổi kiến trúc làm tăng khả năng liên kết danh tính — nhóm phụ trách cần đánh giá tác động theo quy định và quy trình áp dụng. Đánh giá cần mô tả luồng dữ liệu, mục đích, đối tượng truy cập, cách quản lý khóa, các rủi ro còn lại và biện pháp giảm thiểu; không chỉ nêu rằng dữ liệu đã được mã hóa.

## 9. Những lỗi phổ biến và cách tránh

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Hardcode khóa, commit nhầm khóa hoặc đưa khóa vào log | Khóa dễ bị sao chép ngoài ý muốn. | Dùng KMS/secrets manager, quét bí mật, hạn chế log và xoay ngay khi phát hiện lộ. |
| Dùng cùng khóa cho nhiều mục đích, nhiều môi trường hoặc quá nhiều tenant | Một lần lộ khóa ảnh hưởng diện rộng. | Phân tách khóa theo mục đích và môi trường; cân nhắc cách ly theo tenant/đối tượng. |
| Tự phát triển thuật toán hoặc tự tái sử dụng nonce AES-GCM | Có thể phá vỡ tính bảo mật hoặc tính toàn vẹn. | Dùng thư viện mật mã được đánh giá, API phù hợp và kiểm tra chiến lược nonce. |
| Cấp quyền KMS giải mã quá rộng | Kẻ có quyền ứng dụng đọc được nhiều dữ liệu hơn dự kiến. | Kết hợp IAM/KMS với kiểm soát quyền cấp bản ghi và mục đích nghiệp vụ. |
| Xoay khóa rồi xóa bản cũ ngay | Không giải mã được dữ liệu lịch sử hoặc backup. | Quản lý phiên bản, kiểm kê ciphertext phụ thuộc, chuyển đổi và thử khôi phục trước khi hủy. |
| Cho rằng mã hóa tương đương ẩn danh/xóa | Xử lý sai trách nhiệm đối với dữ liệu cá nhân. | Vẫn áp dụng thời hạn lưu giữ, yêu cầu của chủ thể dữ liệu và đánh giá tái nhận dạng. |
| Khóa dự phòng không kiểm soát, không kiểm thử phục hồi | Lộ khóa qua đường phụ hoặc mất dữ liệu khi khôi phục. | Phân quyền backup, kiểm soát bản sao và diễn tập phục hồi với dữ liệu thử. |
| Chỉ mã hóa ổ đĩa, bỏ qua quyền giải mã trong ứng dụng | Tài khoản ứng dụng bị chiếm vẫn có thể đọc plaintext. | Bổ sung kiểm soát cấp ứng dụng, truy cập tối thiểu và giám sát thao tác giải mã. |

## 10. Danh sách kiểm tra trước khi đưa vào vận hành

- [ ] Xác định rõ mục đích xử lý, loại dữ liệu cá nhân và thời hạn lưu giữ; loại bỏ trường không cần thiết.
- [ ] Chọn thuật toán/thư viện phù hợp, xác định DEK/KEK, phạm vi dữ liệu và phiên bản khóa.
- [ ] Lưu và quản lý khóa trong hệ thống chuyên dụng với quyền sử dụng tối thiểu; tách môi trường và vai trò.
- [ ] Không lưu plaintext key, secrets, dữ liệu cá nhân không cần thiết trong log, mã nguồn hoặc artefact triển khai.
- [ ] Đã thiết kế luồng ghi/đọc, kiểm tra quyền nghiệp vụ, tính xác thực dữ liệu mã hóa và lỗi giải mã.
- [ ] Có quy trình xoay KEK, rewrap DEK và re-encrypt dữ liệu khi cần; kiểm chứng khả năng đọc dữ liệu cũ.
- [ ] Có lịch lưu giữ, danh mục backup, quy trình xóa và tiêu chí kiểm chứng crypto-erasure nếu áp dụng.
- [ ] Ghi audit log phù hợp, cảnh báo thao tác bất thường và có quy trình ứng phó lộ khóa.
- [ ] Đã diễn tập phục hồi có kiểm soát, đánh giá ảnh hưởng đa tenant và xác định trách nhiệm vận hành.
- [ ] Đã đánh giá tác động quyền riêng tư nếu hoạt động xử lý thuộc trường hợp cần thực hiện.

## 11. Câu hỏi tự kiểm tra và bài tập

**Câu hỏi 1.** Vì sao dữ liệu dùng AES-GCM vẫn có thể bị lộ nếu quyền KMS được cấp quá rộng?

*Gợi ý:* phân biệt độ mạnh của thuật toán với khả năng người/ứng dụng được phép gọi chức năng giải mã và đọc dữ liệu gốc.

**Câu hỏi 2.** Khi xoay KEK, có bắt buộc mã hóa lại mọi bản ghi bằng DEK mới không? Khi nào cần re-encrypt?

*Gợi ý:* phân biệt thao tác bọc lại DEK với thay DEK, và xem xét trường hợp vật liệu DEK bị nghi ngờ lộ.

**Câu hỏi 3.** Một khách hàng yêu cầu xóa hồ sơ. Nếu hệ thống sử dụng DEK theo tenant, có thể hủy DEK để xóa riêng hồ sơ của khách hàng đó không?

*Gợi ý:* phạm vi của DEK đang bao phủ dữ liệu của những ai và có bản sao plaintext nào khác không?

**Bài tập ứng dụng:** thiết kế quản lý khóa cho hệ thống lưu hồ sơ nhân sự, nơi HR được xem toàn bộ hồ sơ nhưng quản lý trực tiếp chỉ xem thông tin cần cho công việc. Hãy mô tả: phân loại dữ liệu, phạm vi DEK và KEK, vai trò và quyền giải mã, luồng xoay khóa, quy trình đáp ứng yêu cầu xóa hợp lệ, kịch bản mất khả năng truy cập KMS và cách đánh giá tác động quyền riêng tư.

**Kết luận:** quản lý khóa tốt là sự kết hợp giữa thiết kế mật mã đúng, phân quyền có kiểm soát, vận hành có thể kiểm toán và quản trị dữ liệu cá nhân xuyên suốt vòng đời. Chỉ khi biết ai được giải mã dữ liệu nào, cho mục đích gì, trong bao lâu và làm sao hủy quyền giải mã an toàn, hệ thống mới thực sự hiện thực hóa Privacy by Design.

