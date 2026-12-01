# Highly sensitive: phân loại và bảo vệ dữ liệu đặc biệt nhạy cảm

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **highly sensitive** (dữ liệu có mức độ nhạy cảm rất cao) như một mức phân loại trong chính sách nội bộ, phân biệt mức nhạy cảm với **loại dữ liệu** và yêu cầu pháp lý cụ thể.
2. Đánh giá tác động nếu dữ liệu bị lộ, sửa đổi, sử dụng sai hoặc không còn khả dụng để xác định mức bảo vệ phù hợp.
3. Nhận biết dữ liệu có khả năng được phân vào mức cao nhất như bí mật xác thực, khóa ký, hồ sơ cá nhân có nguy cơ gây hại lớn, cũng như các trường hợp cần xét ngữ cảnh trước khi kết luận.
4. Áp dụng phân quyền tối thiểu, cô lập, mã hóa, masking, giới hạn chia sẻ, giảm thu thập, retention và xóa theo rủi ro thực tế.
5. Thiết kế nhãn, metadata, quy trình phê duyệt và kiểm thử để bảo vệ dữ liệu xuyên suốt API, database, log, bản sao, dữ liệu kiểm thử và tập dữ liệu dẫn xuất.
6. Phân tích một tình huống có dữ liệu nhạy cảm rất cao, chứng minh chính sách được thực thi thay vì chỉ gắn một nhãn.

> **Ý chính:** Nhãn **HIGHLY_SENSITIVE** phải dẫn đến các quyết định bảo vệ có thể kiểm tra: **ai được xử lý, cho mục đích gì, dùng những trường nào, ở đâu, trong bao lâu, chia sẻ thế nào và xóa ra sao**.

Bài học thuộc phần **Phân loại mức độ** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu chung của module là thiết kế chính sách phân loại và tối thiểu hóa từ kiểm kê, gắn nhãn, xác định mục đích và phạm vi chia sẻ tới masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Highly sensitive là gì?

**Highly sensitive** là cách một tổ chức gọi nhóm dữ liệu mà việc truy cập trái phép, tiết lộ, sửa đổi, sử dụng sai hoặc mất khả năng sử dụng **có thể tạo tác động đặc biệt nghiêm trọng**, hoặc đòi hỏi biện pháp bảo vệ chặt theo chính sách và yêu cầu áp dụng.

Đây là **tên mức phân loại minh họa**, không phải một mức bắt buộc hay có định nghĩa giống nhau trong mọi tiêu chuẩn và hệ thống pháp luật. Một tổ chức có thể gọi mức cao nhất là **RESTRICTED**, **TOP SECRET**, **CRITICAL** hoặc tên khác. Điều quan trọng là **định nghĩa rõ tiêu chí và xử lý nhất quán**, không phải chọn tên có vẻ mạnh.

Ví dụ: một **khóa riêng dùng để ký giao dịch** có thể cho phép kẻ tấn công giả mạo các giao dịch khi bị lộ; vì vậy thường cần kiểm soát ở mức rất cao. Trong khi đó, một email liên hệ đã được công khai hợp pháp trong một tài liệu có mục đích phù hợp không mặc nhiên phải mang cùng mức với khóa ký. Đánh giá dựa trên **dữ liệu, bối cảnh, khả năng khai thác và tác động**, thay vì chỉ nhìn từ khóa trong tên cột.

### 1.1. Ba khái niệm khác nhau

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Data category** – loại dữ liệu | Đây là dữ liệu gì? | HEALTH_INFORMATION, AUTHENTICATION_SECRET, PERSONAL_CONTACT |
| **Sensitivity/classification level** – mức phân loại | Rủi ro và mức bảo vệ cần thiết là gì? | INTERNAL, CONFIDENTIAL, HIGHLY_SENSITIVE |
| **Handling requirements** – quy tắc xử lý | Hệ thống phải làm gì để bảo vệ? | Truy cập theo nhiệm vụ, dùng secret manager, hạn chế export, audit, xóa đúng chính sách |

Một cột có nhãn **data_category=HEALTH_INFORMATION** giúp nhận diện loại thông tin, nhưng mức phân loại vẫn phải xét nội dung, tác động, khả năng nhận diện, số lượng bản ghi và nơi xử lý. Một mã phân loại **HIGHLY_SENSITIVE** cũng không tự mã hóa hoặc chặn truy cập dữ liệu nếu chưa có kiểm soát thực thi.

### 1.2. Phân biệt với “sensitive personal data” trong pháp luật

Một số khuôn khổ pháp lý định nghĩa **dữ liệu cá nhân nhạy cảm**, **nhóm dữ liệu đặc biệt** hoặc những loại dữ liệu chịu điều kiện xử lý bổ sung. Đó là khái niệm pháp lý có phạm vi và nghĩa vụ riêng.

**HIGHLY_SENSITIVE trong bảng phân loại nội bộ không đồng nhất tự động với các danh mục pháp lý đó**:

- Một khóa API quản trị có thể là **HIGHLY_SENSITIVE** do rủi ro hệ thống, dù không phải thông tin cá nhân.
- Một loại dữ liệu chịu quy định riêng có thể cần bước đánh giá pháp lý bổ sung **bất kể** nhãn nội bộ của nó.
- Cùng loại dữ liệu cá nhân có thể có tác động khác nhau khi đứng riêng, khi ghép tập, khi được công khai có kiểm soát hoặc khi thuộc một nhóm dễ bị tổn thương.

Nên lưu **cờ loại dữ liệu và yêu cầu áp dụng** tách khỏi **mức độ nhạy cảm**, để không bỏ sót nghĩa vụ và không suy luận sai từ một nhãn duy nhất.

## 2. Đặt Highly sensitive trong thang phân loại

Một taxonomy minh họa bốn mức:

| Mức | Mô tả ngắn | Ví dụ tùy bối cảnh | Cách xử lý điển hình |
|---|---|---|---|
| **PUBLIC** | Đã được phê duyệt phát hành công khai | Hướng dẫn sử dụng website đã duyệt | Bảo vệ tính toàn vẹn, quy trình phát hành |
| **INTERNAL** | Dùng trong tổ chức, không tự công khai | Tài liệu vận hành nội bộ không có thông tin nhạy cảm cao | Xác thực, quyền theo nhu cầu công việc |
| **CONFIDENTIAL** | Tiết lộ hoặc sử dụng sai có thể gây thiệt hại đáng kể | Hồ sơ đơn hàng có địa chỉ và email cá nhân | Quyền theo vai trò/mục đích, mã hóa, masking, audit |
| **HIGHLY_SENSITIVE** | Tiết lộ, thay đổi hoặc khai thác sai có thể gây tác động rất nghiêm trọng | Bí mật ký giao dịch, dữ liệu định danh đặc biệt có rủi ro cao | Quyền cực hẹp, cô lập, quản lý khóa/bí mật chuyên dụng, kiểm soát xuất và giám sát tăng cường |

Thang trên **không phải** công thức pháp lý hoặc chuẩn phổ quát. Tên mức, số mức và giới hạn cụ thể phải được định nghĩa trong **classification policy** của từng tổ chức.

### 2.1. Tăng mức bảo vệ có nghĩa gì?

Mức cao hơn phải dẫn đến các yêu cầu rõ ràng hơn. Chẳng hạn:

- Ít vai trò và hệ thống được phép đọc bản rõ hơn.
- Chỉ mở quyền trong tác vụ/mục đích cụ thể, theo bản ghi, thời gian hoặc môi trường.
- Giảm nơi lưu và nơi nhân bản; có thể phải dùng **secret manager, HSM, vùng dữ liệu cô lập** hoặc cơ chế chuyên dụng phù hợp loại dữ liệu.
- Chặn hoặc yêu cầu phê duyệt đối với export hàng loạt và chia sẻ ngoài tổ chức.
- Mã hóa và quản lý khóa với mức kiểm soát tương xứng.
- Giám sát, audit và xử lý bất thường hiệu quả hơn.
- Giữ trong thời hạn được chứng minh cần thiết; quản trị việc xóa, vô hiệu hóa, thu hồi hoặc luân chuyển bí mật khi phù hợp.

Không có nghĩa hệ thống phải dùng tất cả các cơ chế có thể có cho mọi trường. **Loại dữ liệu và mối đe dọa** quyết định biện pháp phù hợp: khóa ký cần quản lý khóa chuyên dụng; hồ sơ khách cần kiểm soát truy cập và giới hạn hiển thị; dữ liệu dùng cho thống kê có thể được tổng hợp trước khi chia sẻ.

### 2.2. Mức cao nhất có bắt buộc cho cả bảng?

Một bảng gồm **order_id**, tên sản phẩm, địa chỉ giao và token thanh toán có thể chứa các trường có rủi ro khác nhau. Tùy cách lưu, kiểm soát và khả năng tách dữ liệu:

- Kho chứa dữ liệu nhạy cảm nhất có thể cần **mức bảo vệ hệ thống tương xứng** để tránh bị truy cập qua đường vòng.
- Các cột có thể mang **nhãn riêng** để masking, cấp quyền và export chính xác.
- Một dịch vụ báo cáo chỉ cần **tập dữ liệu dẫn xuất**, không nên được cấp quyền đọc toàn bộ bảng chỉ vì có vài trường mức thấp.

Khi payload chứa nhiều mức mà không tách an toàn được, thường áp dụng **mức bảo vệ đủ cho phần nhạy cảm nhất** trong payload. Nếu đã loại bỏ các phần nhạy cảm bằng biến đổi có kiểm chứng, có thể **đánh giá lại** tập dẫn xuất, nhưng không tự hạ mức chỉ vì đổi tên tệp hoặc mã hóa.

## 3. Tiêu chí xác định dữ liệu Highly sensitive

Việc phân loại cần căn cứ vào **hậu quả hợp lý có thể xảy ra** và hoàn cảnh xử lý, không phải cảm giác rằng dữ liệu nghe có vẻ riêng tư.

### 3.1. Các chiều đánh giá

| Chiều đánh giá | Câu hỏi | Dấu hiệu cần cân nhắc mức rất cao |
|---|---|---|
| **Confidentiality** – bí mật | Nếu bị lộ, ai có thể bị hại và bằng cách nào? | Lộ danh tính người dễ bị tổn thương, bí mật xác thực hoặc dữ liệu có thể dẫn tới tổn hại nghiêm trọng |
| **Integrity** – toàn vẹn | Nếu bị sửa, hậu quả gì có thể xảy ra? | Giả mạo thanh toán, thay thông tin y tế quan trọng hoặc định đoạt quyền lợi sai |
| **Availability** – sẵn sàng | Nếu mất hoặc không truy cập được, tác động đến dịch vụ là gì? | Gián đoạn hoạt động thiết yếu hoặc hệ thống an toàn quan trọng |
| **Exploitability** – khả năng bị lợi dụng | Người nhận trái phép có thể dùng dữ liệu ngay hay cần thêm điều kiện? | Khóa có quyền mạnh, token còn hiệu lực, dữ liệu định danh dễ bị giả mạo |
| **Linkability** – khả năng liên kết | Kết hợp với dữ liệu khác có tái nhận diện được không? | Dataset có định danh ổn định và đặc tính cá nhân hiếm |
| **Scale** – quy mô | Bao nhiêu người, giao dịch hoặc hệ thống bị ảnh hưởng? | Bộ dữ liệu lớn hoặc quyền truy cập hàng loạt |
| **Context and expectation** – bối cảnh | Dữ liệu được thu vì mục đích gì, người liên quan kỳ vọng gì? | Sử dụng khác mục đích gây hậu quả lớn, người liên quan khó tự bảo vệ |
| **Legal/contractual duties** | Có nghĩa vụ hoặc hạn chế chuyên biệt? | Dữ liệu thuộc nhóm chịu điều kiện bảo vệ cao theo quy định áp dụng |
| **Recipients and exposure** | Dữ liệu sẽ đi qua ai và hệ thống nào? | Nhiều bên ngoài, môi trường kiểm soát yếu hoặc nguy cơ xuất dữ liệu lớn |
| **Recovery potential** | Có thể thu hồi, thay thế hay khắc phục sau lộ lọt không? | Bí mật đã bị dùng, thông tin cá nhân khó thay đổi, hậu quả có thể kéo dài |

Tác động có thể nghiêm trọng **ngay cả khi xác suất một sự cố chưa được đánh giá là cao**. Việc ước lượng rủi ro và thang phân loại phải dùng tiêu chí tổ chức đã ban hành. Không kết luận “an toàn” chỉ vì chưa có sự cố trước đó.

### 3.2. Ví dụ tình huống để phân loại

| Tài sản | Mức cần xem xét | Lý do và giới hạn |
|---|---|---|
| Private key ký token hoặc giao dịch ở môi trường production | Thường **HIGHLY_SENSITIVE** | Có thể bị lợi dụng để giả mạo; lưu trong hệ quản lý khóa/bí mật chuyên dụng |
| Mật khẩu bản rõ | Cần biện pháp rất cao; **không nên lưu** | Thiết kế đúng thường tránh giữ mật khẩu bản rõ; dùng cơ chế xác thực và lưu trữ an toàn phù hợp |
| Khóa API có quyền quản trị hệ thống | Thường **HIGHLY_SENSITIVE** | Rủi ro chiếm quyền, cần scope hẹp, quản lý và luân chuyển bí mật |
| Hồ sơ sức khỏe định danh của nhiều người | Có thể **HIGHLY_SENSITIVE** | Tác động riêng tư lớn; đánh giá theo nội dung, mục đích, rủi ro và yêu cầu áp dụng |
| Danh sách người đang ở nơi trú ẩn an toàn | Có thể **HIGHLY_SENSITIVE** | Địa điểm/vị trí kết hợp danh tính có thể gây nguy hại |
| Email khách hàng phục vụ gửi hóa đơn | Thường cần bảo vệ, mức cụ thể tùy bối cảnh | Không mặc nhiên là mức cao nhất chỉ vì là dữ liệu cá nhân |
| Báo cáo tổng số đơn theo tháng ở nhóm đủ lớn | Có thể thấp hơn sau đánh giá | Phải xem thông tin kinh doanh bí mật và nguy cơ tái nhận diện |
| Mã tham chiếu nội bộ | Tùy tính năng và cách tra cứu | Nếu mã mở truy cập không xác thực tới hồ sơ, rủi ro có thể tăng |
| Bản export chứa email, địa chỉ và lịch sử giao dịch hàng loạt | Có thể tăng mức bảo vệ | Quy mô, mức liên kết và khả năng khai thác cao hơn từng trường |

**Không gán cứng mọi loại dữ liệu vào một mức duy nhất.** Tổ chức có thể đặt mức tối thiểu theo loại dữ liệu, sau đó **nâng mức theo tác động và ngữ cảnh**. Việc hạ mức phải có căn cứ, quy trình phê duyệt và bằng chứng kiểm tra.

## 4. Tình huống làm mức nhạy cảm tăng lên

### 4.1. Dữ liệu tập hợp

Một email riêng lẻ thường có rủi ro khác với **danh sách hàng triệu email liên kết địa chỉ, lịch sử đơn và sự kiện đăng nhập**. Quy mô khiến khả năng lừa đảo, theo dõi và khai thác hàng loạt tăng đáng kể.

### 4.2. Kết hợp và suy luận

Một bảng chứa số đơn theo khu vực có thể ít nhạy cảm. Nếu kết hợp **thời gian, vị trí chính xác, định danh người và dữ liệu dịch vụ**, tổ chức có thể suy ra thói quen hoặc đặc điểm cá nhân nhạy cảm. **Dataset sau JOIN cần đánh giá lại** thay vì sao chép nhãn cũ theo thói quen.

### 4.3. Quyền truy cập đi kèm dữ liệu

Một token chỉ dành cho đọc tài liệu thử và một token có quyền xóa production không có tác động tương đương. **Scope, thời hạn sống, môi trường và quyền có thể khai thác** ảnh hưởng mức bảo vệ.

### 4.4. Chuyển hệ thống và người nhận

Một trường dữ liệu lưu trong vùng hạn chế có thể chịu rủi ro mới nếu xuất sang laptop, bảng tính, đối tác hoặc công cụ quan sát. **Classification không tự đổi chỉ vì vị trí**, nhưng đánh giá rủi ro, kiểm soát và quyết định cho phép chia sẻ phải được xem lại.

### 4.5. Dữ liệu đã biến đổi

**Masking, hashing, tokenization, encryption, aggregation** có tác dụng khác nhau:

- **Masking:** giảm phần nhìn thấy nhưng có thể vẫn lưu bản rõ ở nguồn.
- **Hashing:** dữ liệu có tính dự đoán hoặc tập giá trị nhỏ có thể bị suy đoán/đối chiếu; việc hash không mặc nhiên làm dữ liệu vô danh.
- **Tokenization:** giảm xuất hiện dữ liệu gốc ở một số hệ thống, nhưng kho ánh xạ vẫn nhạy cảm.
- **Encryption:** bảo vệ tính bí mật nếu khóa được quản lý đúng; dữ liệu giải mã được vẫn có nội dung nhạy cảm.
- **Aggregation:** có thể giảm khả năng nhận diện nhưng nhóm nhỏ và dữ liệu hiếm có thể vẫn làm lộ cá nhân.

Do đó, **không tự động hạ nhãn HIGHLY_SENSITIVE** sau một phép biến đổi khi chưa có review về khả năng tái tạo, liên kết, quyền giải mã và mục đích xuất dữ liệu.

## 5. Quy trình phân loại mức Highly sensitive

Một quy trình có thể bắt đầu từ phát hiện tự động, nhưng quyết định cần đủ bằng chứng và thẩm quyền.

~~~mermaid
flowchart TD
    A["Kiểm kê asset, nguồn và mục đích"] --> B["Phát hiện dữ liệu, bí mật và đặc tính nhạy cảm"]
    B --> C["Đánh giá tác động, khả năng khai thác, quy mô và yêu cầu"]
    C --> D{"Có thuộc mức HIGHLY_SENSITIVE?"}
    D -- "Chưa đủ bằng chứng" --> E["Giới hạn an toàn và chuyển owner review"]
    D -- "Có" --> F["Phê duyệt mức và lý do"]
    D -- "Không" --> G["Áp mức phù hợp có bằng chứng"]
    E --> C
    F --> H["Gắn nhãn asset/field, purpose và policy ID"]
    G --> H
    H --> I["Thực thi access, masking, storage, sharing, retention"]
    I --> J["Kiểm thử và audit đường dữ liệu thật"]
    J --> K{"Nguồn, quyền, mục đích hoặc xử lý thay đổi?"}
    K -- "Có" --> C
    K -- "Không" --> J
~~~

### Bước 1 — Kiểm kê dữ liệu và hệ thống

Xác định asset ID, owner, nơi lưu, các trường, nguồn, mục đích xử lý, bên nhận và bản sao. Đừng bỏ qua API, event, cache, log, backup, staging, export hoặc bộ dữ liệu thử.

### Bước 2 — Nhận diện loại dữ liệu và tác động

Dùng schema, tài liệu nghiệp vụ, data discovery/DLP hoặc kiểm tra mẫu có kiểm soát. Phát hiện cột tên **token**, **secret**, **health** chỉ là tín hiệu; cần xem **nội dung và tác dụng thực tế**. Tránh ghi giá trị bí mật thật vào hồ sơ phân loại.

### Bước 3 — Ra quyết định

Data owner và các vai trò liên quan đánh giá hậu quả lộ/sửa/mất dữ liệu, quy mô, khả năng khắc phục, mục đích, yêu cầu áp dụng và khả năng tái nhận diện. Ghi **lý do, phiên bản quy tắc, người phê duyệt và ngày rà soát**.

### Bước 4 — Gắn nhãn

Nhãn có thể đặt ở dataset/table/column, object storage hoặc catalog. Gắn mức nhạy cảm cùng **data_category**, **purpose**, **retention_policy_id** và **review_state**; không dùng một tag tùy ý để thay thế toàn bộ quyết định.

### Bước 5 — Gắn kiểm soát thực thi

Áp dụng danh tính, vai trò, mục đích, phạm vi bản ghi và thời điểm; bảo vệ nơi lưu và bí mật; giới hạn bên nhận, export, log, test và backup. Kiểm soát nên được đặt ở các đường có thể tiếp cận dữ liệu, kể cả SQL và job nền.

### Bước 6 — Kiểm tra và rà soát

Rà soát sau khi có cột mới, thay quyền, thay nhà cung cấp, ghép dataset, thay mục đích hoặc yêu cầu retention/xóa. Một nhãn lâu ngày không được kiểm tra có thể gây cả **bảo vệ thiếu** lẫn **ngăn sử dụng quá mức**.

## 6. Chính sách bảo vệ tương ứng với Highly sensitive

Một chính sách cần chuyển được từ nhãn sang hành động của hệ thống.

| Lớp kiểm soát | Yêu cầu cần xem xét với HIGHLY_SENSITIVE | Cách kiểm chứng |
|---|---|---|
| **Thu thập** | Chỉ thu trường thực sự cần cho mục đích rõ; tránh dữ liệu bản rõ khi có phương án thay thế | Review biểu mẫu, API contract, SDK và payload |
| **Phân quyền** | Least privilege, quyền theo tác vụ/mục đích/bản ghi, quyền tạm thời khi phù hợp | Kiểm thử allow/deny, kiểm tra service account |
| **Xác thực** | Phương thức xác thực phù hợp mức rủi ro cho người và workload có quyền nhạy cảm | Kiểm tra cấu hình và luồng vượt quyền |
| **Lưu trữ** | Mã hóa phù hợp, phân tách quyền, quản lý khóa, bảo vệ vùng lưu | Cấu hình kho lưu, KMS/secret manager, review quyền |
| **Truyền dữ liệu** | Kênh xác thực và mã hóa, đúng bên nhận, chỉ trường cần thiết | Trace luồng dữ liệu, contract tests |
| **Masking** | Không trả bản rõ trừ tác vụ cần; không coi che giao diện là đủ | Kiểm thử API, SQL, BI, export |
| **Chia sẻ** | Phê duyệt bên nhận/mục đích, field allowlist, giới hạn số lượng và thời gian | Đối chiếu hợp đồng và payload thực tế |
| **Export** | Hạn chế hoặc cần phê duyệt theo rủi ro; có audit và kiểm soát đầu ra | Thử xuất hàng loạt trái phép |
| **Log/monitoring** | Không ghi bí mật/bản rõ thừa; audit thao tác đủ để điều tra | Kiểm tra log, trace, lỗi và redaction |
| **Backup** | Bảo vệ tương xứng bản gốc, quyền restore và hạn lưu rõ | Kiểm tra snapshot, restore và reconciliation |
| **Test/dev** | Synthetic data mặc định; ngoại lệ dữ liệu thật được phê duyệt và kiểm soát | Kiểm tra nguồn, trường và quyền môi trường |
| **Retention/xóa** | Theo từng mục đích/loại tài sản; thu hồi hoặc hủy bí mật khi phù hợp | Tác vụ xóa, bằng chứng, xử lý bản sao |
| **Ứng phó sự cố** | Phát hiện lộ lọt, cô lập, thu hồi credential/khóa, đánh giá tác động theo quy trình | Diễn tập với dữ liệu giả và log kiểm tra |

Mã hóa, quyền, audit và retention bổ sung cho nhau. **Chỉ bật encryption-at-rest không đủ** nếu một tài khoản ứng dụng được phép giải mã và trả về hàng triệu bản ghi.

### 6.1. Với bí mật xác thực: ưu tiên không lưu nếu không cần

Đối với mật khẩu người dùng, thường cần cơ chế xác thực an toàn và **lưu bộ xác minh mật khẩu bằng hàm băm mật khẩu có khả năng chống đoán phù hợp**, thay vì lưu hoặc xuất mật khẩu bản rõ. Với token có thể thu hồi, cân nhắc hạn sống, scope và quy trình thu hồi; với khóa ký, cân nhắc hạ tầng quản lý khóa và quyền sử dụng khóa tách khỏi khả năng đọc khóa.

Không áp cùng một kỹ thuật cho mọi dữ liệu: không thể hash một địa chỉ giao hàng nếu ứng dụng thực sự phải giải mã địa chỉ để giao; khi đó cần quản lý quyền, kênh truyền, retention và giới hạn người nhận.

### 6.2. Cô lập không nhất thiết có nghĩa là database riêng

Tùy rủi ro và hạ tầng, có thể tách bằng:

- Kho bí mật hoặc kho khóa chuyên dụng.
- Schema/table/service có quyền độc lập.
- View theo mục đích và cấp quyền từng cột/bản ghi.
- Hạ tầng xử lý có ranh giới môi trường rõ.
- Kho dữ liệu tổng hợp phục vụ BI để tránh cấp quyền bản rõ.
- Service account tách biệt và không có quyền export mặc định.

Chọn cơ chế dựa trên **khả năng chặn đường truy cập không được phép**, không chỉ độ đẹp của sơ đồ kiến trúc.

## 7. Data minimization vẫn áp dụng cho dữ liệu cực kỳ nhạy cảm

Cách giảm rủi ro đầu tiên thường là **không thu hoặc không chuyển dữ liệu không cần thiết**.

| Nhu cầu | Thiết kế thu/quyền quá mức | Phương án phù hợp hơn |
|---|---|---|
| Xác minh người dùng đạt ngưỡng tuổi | Giữ ngày sinh và toàn bộ ảnh giấy tờ trong mọi dịch vụ | Dùng kết quả đạt ngưỡng hoặc bằng chứng tối thiểu nếu phù hợp |
| Giao đơn hàng | Đưa địa chỉ và số liên hệ vào mọi sự kiện của hệ thống | Chỉ truyền cho tác vụ giao hàng được phê duyệt |
| Thống kê giao dịch | Cấp quyền đọc toàn bộ bảng khách hàng và thanh toán | Tạo tập tổng hợp/đã giảm nhận diện theo nhu cầu |
| Xác thực API | Ghi API key vào log để debug | Ghi định danh khóa an toàn và kết quả xác thực |
| Chẩn đoán lỗi thanh toán | Lưu request nguyên văn chứa credential | Ghi mã lỗi, trạng thái, trace ID được kiểm soát |
| Test tính tiền | Copy production DB với dữ liệu nhạy cảm | Dùng bộ dữ liệu giả có các trường hợp biên |
| Kiểm tra quyền truy cập | Cho nhân viên support tải cả kho dữ liệu | Giới hạn những bản ghi được phân công, masking mặc định |

**Phân loại mức cao không hợp thức hóa việc giữ dữ liệu vô hạn.** Ngược lại, mức cao khiến việc kiểm tra necessity, sharing và retention càng quan trọng. Cần phân biệt **dữ liệu cần để xử lý** với **dữ liệu cần hiển thị bản rõ**, và **cần giữ phục vụ nghiệp vụ** với **cần giữ do căn cứ riêng**.

### 7.1. Tối thiểu hóa theo bên nhận

Một nhà cung cấp dịch vụ chỉ nên nhận dữ liệu tối thiểu để thực hiện hợp đồng. Ví dụ, cổng giao hàng có thể cần địa chỉ của **đơn được chỉ định** nhưng không cần mã khóa thanh toán hay ghi chú hỗ trợ chứa thông tin nhạy cảm khác.

Trước khi gửi, đặt các câu hỏi:

1. Bên nhận có mục đích và phạm vi được duyệt không?
2. Có thể thay trường bản rõ bằng mã tham chiếu hoặc kết quả biến đổi không?
3. Có cần toàn bộ dataset hay chỉ những bản ghi được giao?
4. Họ sẽ lưu trong bao lâu, sao chép ở đâu và xóa thế nào?
5. Quyền truy cập và log bên nhận có đủ bảo vệ mức tương ứng không?

## 8. Mẫu metadata gắn nhãn Highly sensitive

Metadata có cấu trúc giúp các hệ thống thống nhất chính sách. Dưới đây là ví dụ về **một asset là khóa ký**, chỉ ghi thông tin mô tả; không chứa bí mật thật:

~~~yaml
asset_id: security.transaction_signing_key
asset_type: SECRET_REFERENCE
data_category: CRYPTOGRAPHIC_KEY
sensitivity: HIGHLY_SENSITIVE
classification_decision:
  state: APPROVED
  reason_code: HIGH_IMPACT_IMPERSONATION_RISK
  owner_id: security_key_owner
  policy_version: "1.0"
allowed_purposes:
  - TRANSACTION_SIGNING
allowed_operations:
  - SIGN_USING_APPROVED_KEY_SERVICE
prohibited_operations:
  - READ_RAW_KEY_MATERIAL
  - EXPORT_RAW_KEY_MATERIAL
storage_policy_id: KEY_PROTECTION_V1
retention_policy_id: KEY_LIFECYCLE_V1
access_policy_id: SIGNING_WORKLOAD_V1
review_triggers:
  - NEW_RECIPIENT
  - NEW_ENVIRONMENT
  - KEY_COMPROMISE
  - PERMISSION_CHANGE
~~~

Trong thiết kế này, ứng dụng có thể được phép **yêu cầu dịch vụ ký thực hiện thao tác ký** mà **không được đọc giá trị khóa riêng**. Đây là ví dụ về giảm dữ liệu và giảm quyền ở mức kiến trúc.

Các ID và trạng thái trên chỉ minh họa cấu trúc; chính sách thực phải định nghĩa rõ điều kiện, người phê duyệt, thời hạn và cơ chế thực thi.

### 8.1. Metadata cho trường thông tin cá nhân nhạy cảm cao

~~~yaml
asset_id: assistance.cases.sensitive_note
asset_type: COLUMN
data_category: SENSITIVE_CASE_NOTE
sensitivity: HIGHLY_SENSITIVE
purpose_id: ASSIGNED_CASE_ASSISTANCE
classification_decision:
  state: APPROVED
  owner_id: assistance_data_owner
  reason_code: HIGH_IMPACT_IF_DISCLOSED
necessity:
  status: CONDITIONAL
  required_when: "assigned_case_requires_this_detail"
access:
  policy_id: ASSIGNED_CASE_SPECIALIST_V1
  default_visibility: REDACTED
  export_allowed: false
retention_policy_id: RET_SENSITIVE_CASE_NOTE_V1
review_state: APPROVED
~~~

Một trường ghi chú tự do có thể chứa nhiều thông tin hơn dự kiến. Ngoài nhãn, phải thiết kế **hạn chế trường nhập, hướng dẫn người dùng, redaction, kiểm tra log, quyền hiển thị và xóa**. Không nên đợi tới sau khi thu mới phát hiện hệ thống đã lưu nhiều thông tin không cần.

### 8.2. Nhãn cần được bảo vệ khỏi sửa trái phép

Nếu người có quyền đọc dữ liệu cũng có thể đổi **HIGHLY_SENSITIVE** thành **PUBLIC**, cơ chế tự động dựa vào nhãn có thể bị vô hiệu. Hệ thống nên:

- Hạn chế quyền sửa classification và policy.
- Ghi lịch sử phiên bản, người sửa, lý do, ngày hiệu lực.
- Yêu cầu review thích hợp khi hạ mức hoặc mở rộng bên nhận.
- Xử lý dữ liệu chưa có nhãn hoặc nhãn hết hiệu lực theo **mặc định an toàn**.
- Kiểm tra việc lan truyền nhãn qua bản sao và tập dẫn xuất.

Nhãn **APPROVED** trong một tệp cấu hình chỉ có ý nghĩa nếu truy vết được tới quyết định hợp lệ; không coi nó là bằng chứng phê duyệt tự thân.

## 9. Truy cập và hiển thị dữ liệu Highly sensitive

### 9.1. Quyền theo mục đích, vai trò và bản ghi

Một nhân viên có vai trò **SUPPORT** không nhất thiết được xem mọi hồ sơ nhạy cảm. Cần kết hợp:

- Danh tính người dùng hoặc workload được xác thực.
- Vai trò và **nhiệm vụ đang được giao**.
- Mục đích đã được phê duyệt.
- Bản ghi cụ thể thuộc phạm vi phụ trách.
- Loại hành động: đọc, sửa, export, xóa, chia sẻ.
- Điều kiện thời gian/môi trường và mức phân loại.
- Những bước tăng cường như phê duyệt đặc biệt, xác thực mạnh hoặc truy cập tạm khi phù hợp.

Ví dụ giả mã:

~~~text
function readSensitiveCase(actor, caseId, purpose, operation):
    policy = purposeRegistry.lookup(caseId, purpose)

    if policy is missing or policy.state != APPROVED:
        return DENY_AND_REVIEW

    if not actor.isAuthenticated:
        return DENY

    if not actor.isAssignedTo(caseId):
        return DENY

    if not actor.hasPermission(purpose, operation, caseId):
        return DENY

    if operation == EXPORT_BULK:
        return DENY_UNLESS_SEPARATELY_APPROVED

    if operation == READ_SUMMARY:
        return ALLOW_REDACTED_VIEW_AND_AUDIT

    if operation == READ_REQUIRED_DETAIL:
        return ALLOW_MINIMAL_FIELDS_AND_AUDIT

    return DENY
~~~

Đây là mô hình logic; kiểm soát thực tế phải dựa vào dữ liệu vai trò và workflow đáng tin cậy ở phía server. Không chấp nhận **purpose** do client tự khai là bằng chứng đủ để cấp quyền.

### 9.2. Masking, redaction và tokenization

| Biện pháp | Phù hợp khi nào | Giới hạn |
|---|---|---|
| **Masking khi hiển thị** | Người xem chỉ cần nhận biết một phần thông tin | API/DB vẫn có bản rõ; không được lộ qua export |
| **Redaction** | Đầu ra hoặc log không cần thông tin nhạy cảm | Phải kiểm tra mọi đường tạo đầu ra và khả năng khôi phục |
| **Tokenization** | Dịch vụ chỉ cần mã tham chiếu, còn dữ liệu gốc ở vùng kiểm soát | Kho ánh xạ token vẫn phải bảo vệ |
| **Aggregation** | Phân tích chỉ cần thống kê theo nhóm | Nhóm nhỏ hoặc kết hợp nguồn có thể tái nhận diện |
| **Encryption** | Bảo vệ dữ liệu khi lưu/chuyển | Người/ứng dụng có quyền giải mã vẫn cần giới hạn |
| **Hashing phù hợp mục đích** | Kiểm tra giá trị mà không cần lưu bản gốc trong một số bài toán | Không thay thế mọi loại kiểm soát, đặc biệt khi dữ liệu dễ đoán |

**Không dùng masking để thay thế việc loại bỏ dữ liệu không cần thiết.** Nếu bộ phận báo cáo chỉ cần tổng số, tốt hơn là **không cung cấp cột ghi chú nhạy cảm** vào pipeline ấy.

## 10. Vòng đời bảo vệ dữ liệu: từ thu thập đến xóa

### 10.1. Thu thập và kiểm tra đầu vào

- Xác định mục đích cụ thể trước khi yêu cầu trường nhạy cảm.
- Chỉ thu tại thời điểm cần, không mặc định đặt tất cả trường là bắt buộc.
- Với file upload/ghi chú tự do, cân nhắc hướng dẫn giới hạn nội dung và kiểm soát dữ liệu ngoài dự kiến.
- Tránh đưa bí mật vào URL, query string hoặc các tham số dễ bị log.
- Kiểm tra SDK, telemetry và công cụ hỗ trợ có thu thêm thông tin không.

### 10.2. Xử lý và chia sẻ

- Lập data flow map thể hiện nguồn, service, kho lưu, event, bên nhận và điểm giải mã.
- Chỉ cấp quyền thao tác theo purpose và bản ghi; chặn truy vấn hàng loạt không phù hợp.
- Đưa trường tối thiểu vào event và API; không serialize toàn bộ object nghiệp vụ vì tiện.
- Kiểm tra khả năng lan truyền tới BI, công cụ phân tích, đối tác và job nền.
- Nếu mục đích thay đổi, xem lại necessity, classification và điều kiện xử lý trước khi mở luồng mới.

### 10.3. Retention

**Retention** trả lời dữ liệu cần được giữ **đến khi nào** theo từng mục đích, nghĩa vụ và chính sách. Nhãn HIGHLY_SENSITIVE không tự quy định dữ liệu phải bị xóa sau một số ngày cố định.

Cần xác định:

- Điểm bắt đầu tính hạn: khi thu, khi hoàn thành đơn, khi kết thúc trường hợp, khi token hết hạn?
- Mục đích nào vẫn còn hiệu lực và dữ liệu nào thực sự cần giữ?
- Có lý do giữ hạn chế như điều tra/tranh chấp/nghĩa vụ cụ thể không?
- Quyền đọc dữ liệu lưu hạn chế có khác dữ liệu đang hoạt động không?
- Nơi nào có bản sao và chính sách từng nơi?
- Nếu có ngoại lệ tạm giữ, ai duyệt, kéo dài đến khi nào và có kiểm tra lại không?

### 10.4. Xóa, thu hồi và hủy bí mật

Dữ liệu cá nhân, khóa và token có cơ chế kết thúc khác nhau:

- **Dữ liệu hồ sơ:** xóa hoặc biến đổi phù hợp khi không còn căn cứ giữ; kiểm tra bảng phụ, bản xuất và dữ liệu dẫn xuất.
- **Token phiên:** cho hết hạn, thu hồi hoặc vô hiệu hóa theo vòng đời xác thực.
- **API key:** vô hiệu hóa/luân chuyển khi hết nhu cầu hoặc nghi bị lộ, đồng thời xử lý những bản sao đã được phép lưu.
- **Khóa mật mã:** áp dụng quy trình quản lý, thu hồi/hủy/luân chuyển phù hợp với yêu cầu vận hành và dữ liệu còn cần giải mã.
- **Backup:** xử lý qua chính sách giữ, kiểm soát restore và cơ chế đảm bảo dữ liệu đã hết căn cứ không được đưa trở lại sử dụng trái quy định.

Không khẳng định **DELETE ở database chính** xóa tức thời mọi bản sao. Cần bằng chứng thực thi, cơ chế retry và xử lý ngoại lệ ở từng nơi.

## 11. Highly sensitive trong log, backup, test và AI

### 11.1. Log, trace và giám sát

Một lỗi thường gặp là hệ thống bảo vệ khóa trong secret manager nhưng ghi **giá trị khóa hoặc token** vào log khi gặp lỗi. Khi đó kho log trở thành bản sao bí mật ngoài ý muốn.

Thiết kế log nên:

- Ghi **loại sự kiện, thời điểm, kết quả, trace ID, mã lỗi** và định danh an toàn nếu cần.
- **Không ghi** mật khẩu, private key, token truy cập, nội dung hồ sơ nhạy cảm hoặc request body đầy đủ theo mặc định.
- Thực thi redaction ở middleware, application, collector và nơi lưu phù hợp.
- Giới hạn người đọc, thời gian giữ và khả năng export log.
- Có kiểm thử với dữ liệu giả để phát hiện giá trị nhạy cảm lọt vào log.

Audit quyền truy cập bản ghi nhạy cảm có thể cần **ai thực hiện thao tác gì và khi nào**, nhưng không có nghĩa audit log phải chứa toàn bộ **giá trị** dữ liệu bị truy cập.

### 11.2. Backup và phục hồi

Backup chứa bản sao dữ liệu HIGHLY_SENSITIVE phải được bảo vệ tương xứng, kể cả quyền truy cập, mã hóa, quản lý khóa, vị trí lưu và chu kỳ giữ. Quyền **restore** có thể tạo bản sao mới nên phải được kiểm soát và ghi nhận.

Kiểm thử phục hồi cần xem dữ liệu đã hết hạn hoặc thuộc diện xóa được xử lý theo chính sách sau khi hệ thống khởi động lại. Bản backup cũ không nên trở thành con đường âm thầm khôi phục quyền dùng dữ liệu đã bị thu hồi.

### 11.3. Staging và dữ liệu kiểm thử

Việc sao chép production sang staging có thể đưa dữ liệu đặc biệt nhạy cảm tới môi trường có nhiều tài khoản, công cụ debug hoặc nhà thầu. Cần ưu tiên **synthetic data** có cấu trúc và phân bố phục vụ test. Nếu dùng dữ liệu thật là cần thiết và phù hợp điều kiện xử lý, phải có ngoại lệ được duyệt, giới hạn trường, môi trường, quyền, thời hạn và quy trình xóa rõ.

**Pseudonymization** hoặc đổi tên khách hàng không tự đảm bảo dữ liệu đã vô danh nếu còn khóa ánh xạ hoặc khả năng liên kết.

### 11.4. Phân tích và AI

Mục đích huấn luyện, đánh giá hoặc chạy suy luận AI có thể tạo đường dữ liệu mới. Một tập ghi chú nhạy cảm có thể xuất hiện trong prompt, vector store, dataset, checkpoint, log phản hồi hoặc báo cáo đánh giá.

Cần hỏi:

1. Có cần bản rõ hoặc từng cá nhân cho mục đích này không?
2. Có thể dùng synthetic, dữ liệu tổng hợp hoặc tập đã giảm nhận diện không?
3. Hệ thống/nhà cung cấp nào nhận và lưu dữ liệu?
4. Dữ liệu có được dùng lại cho huấn luyện hoặc mục đích riêng ngoài phạm vi?
5. Có thể khôi phục hoặc suy luận thông tin nhạy cảm từ embedding/đầu ra không?
6. Retention, quyền và xóa các dữ liệu phát sinh được quản lý thế nào?

Không mặc định embedding hoặc prompt đã masking là dữ liệu công khai. Tập dẫn xuất cần đánh giá lại rủi ro và chính sách xử lý.

## 12. Ví dụ kiến trúc: bảo vệ dữ liệu nhạy cảm trong nền tảng giao dịch

Giả sử dịch vụ thương mại điện tử cần xác nhận thanh toán, ký sự kiện giao dịch và tạo báo cáo vận hành. Hệ thống có thông tin đơn, địa chỉ giao, tham chiếu thanh toán và **khóa ký giao dịch**.

Các luồng dưới đây chỉ là kiến trúc minh họa để phân biệt nơi nào nên xử lý dữ liệu:

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"Dữ liệu đơn tối thiểu"| API["Checkout API"]
    subgraph APP["Vùng ứng dụng"]
        API --> O["Order Service"]
        O --> DB[("Orders DB")]
        O --> SIG["Signing Adapter"]
        O --> EVT["Event Bus"]
        O --> LOG["Log / Trace đã lọc"]
    end
    subgraph SEC["Vùng quản lý khóa"]
        KMS["Key Service / HSM"]
    end
    subgraph REPORT["Vùng báo cáo"]
        AGG["Aggregation Job"] --> BI[("Kho báo cáo")]
    end
    subgraph BACK["Vùng backup"]
        B[("Backup có kiểm soát")]
    end
    SIG -->|"Yêu cầu ký, không nhận raw private key"| KMS
    KMS -->|"Chữ ký / kết quả"| SIG
    DB -->|"Trường cần cho tổng hợp"| AGG
    DB -->|"Snapshot theo chính sách"| B
    EVT -->|"Event với field allowlist"| C["Consumer được phép"]
~~~

Các điểm cần chú ý:

- **Private key:** giữ trong dịch vụ quản lý khóa; workload gọi thao tác ký với quyền phù hợp, không cần lấy khóa bản rõ.
- **Orders DB:** phân loại riêng trường liên hệ, địa chỉ, tham chiếu thanh toán; áp chính sách đọc theo bản ghi.
- **Event Bus:** chỉ gửi thông tin cần cho consumer, không tự serialize cả hồ sơ khách.
- **BI:** dùng kết quả đã được đánh giá; không mặc định nhận trường nhạy cảm từng người.
- **Log:** có redaction và kiểm tra dữ liệu bị ghi ở mọi tầng.
- **Backup:** bảo vệ và giữ/xóa theo chính sách, có điều kiện restore và reconciliation.

Sơ đồ không thay thế cấu hình thực tế. Để khẳng định kiểm soát có hiệu lực, cần kiểm tra schema payload, quyền KMS, IAM, SQL, log collector và đường xuất dữ liệu.

### 12.1. Ma trận phân loại và kiểm soát

| Tài sản | Category | Mức gợi ý | Purpose | Kiểm soát trọng tâm |
|---|---|---|---|---|
| transaction_signing_key | CRYPTOGRAPHIC_KEY | HIGHLY_SENSITIVE | TRANSACTION_SIGNING | Không export raw key, giới hạn thao tác ký, rotation/audit |
| payment_provider_credential | AUTHENTICATION_SECRET | HIGHLY_SENSITIVE | PAYMENT_INTEGRATION | Secret manager, scope hẹp, không log |
| orders.shipping_address | PERSONAL_LOCATION | CONFIDENTIAL hoặc cao hơn theo tác động | PHYSICAL_DELIVERY | Chỉ xử lý đúng đơn, masking và hạn chế chia sẻ |
| orders.payment_reference | TRANSACTION_REFERENCE | Theo tác động và khả năng truy xuất | PAYMENT_CONFIRMATION | Không coi mã tham chiếu là vô hại khi nó có thể truy vấn giao dịch |
| daily_order_count | AGGREGATED_METRIC | Phân loại sau đánh giá | OPERATIONS_REPORTING | Kiểm tra nhóm nhỏ, quyền báo cáo |
| log.auth_error | SECURITY_EVENT | Theo nội dung thực tế | INCIDENT_DIAGNOSTICS | Không chứa secret, audit và TTL |
| order_db_backup | BACKUP_DATA | Bảo vệ theo nội dung nguồn | DISASTER_RECOVERY | Mã hóa, kiểm soát restore, retention |

### 12.2. Một kịch bản tấn công cần ngăn

**Tình huống:** một service account báo cáo có quyền đọc toàn bộ Orders DB, và middleware ghi request body khi API lỗi. Kẻ tấn công chiếm được tài khoản báo cáo và cố truy vấn hàng loạt các bản ghi có địa chỉ; đồng thời logs chứa token thanh toán.

Hệ thống bảo vệ cần:

1. Cắt quyền của service báo cáo tới các cột không cần và chuyển sang tập tổng hợp.
2. Giới hạn truy vấn theo purpose và quyền service account.
3. Không lưu token nguyên văn trong log, rà soát các bản đã ghi và nơi xuất log.
4. Giám sát truy xuất bất thường; có quy trình thu hồi credential, đánh giá tác động và khắc phục.
5. Kiểm tra những bản sao trong backup, BI và staging chịu ảnh hưởng.
6. Cập nhật data map, classification và kiểm thử để tránh lỗi tái diễn.

Đặt nhãn **HIGHLY_SENSITIVE** trên khóa thanh toán nhưng để log chứa khóa hoặc token vẫn là thất bại về bảo vệ.

## 13. Kiểm thử chính sách cho dữ liệu Highly sensitive

### 13.1. Kiểm thử quyền và đường truy cập

~~~text
GIVEN asset.classification = HIGHLY_SENSITIVE
AND   actor = reporting_service
AND   purpose = OPERATIONS_REPORTING
WHEN  actor requests raw sensitive fields
THEN  deny the request
AND   record a safe audit event

GIVEN actor = approved_signing_workload
AND   purpose = TRANSACTION_SIGNING
WHEN  actor requests SIGN operation
THEN  permit signing through the key service
AND   never return raw private key material

GIVEN actor = unassigned_support_agent
WHEN  actor requests a sensitive case note
THEN  deny, regardless of broad SUPPORT role
~~~

### 13.2. Kiểm thử không để rò dữ liệu sang luồng phụ

~~~text
GIVEN a controlled fake secret value is present in a test request
WHEN  the application handles success and error paths
THEN  the fake secret does not appear in logs, traces or error responses

GIVEN an event consumer only needs order_id and status
WHEN  order creation publishes its event
THEN  the event excludes address, credentials and sensitive notes

GIVEN a non-production test dataset is generated
WHEN  source and field checks run
THEN  it contains no unapproved production HIGHLY_SENSITIVE records
~~~

Dùng **giá trị giả có thể nhận diện trong môi trường thử** để kiểm tra rò rỉ, không đưa bí mật production thật vào test hoặc kết quả kiểm thử.

### 13.3. Kiểm thử retention và thay đổi phân loại

~~~text
GIVEN a sensitive temporary token has expired
WHEN  lifecycle processing executes
THEN  the token is unusable
AND   copies follow the applicable cleanup policy

GIVEN a new recipient is added to an existing data flow
WHEN  the flow is evaluated
THEN  purpose, necessity, classification and sharing decisions
      are reviewed before granting access

GIVEN a dataset contains HIGHLY_SENSITIVE source fields
WHEN  an aggregation pipeline publishes derived output
THEN  output receives a documented classification decision
AND   its access policy matches the assessed re-identification risk
~~~

### 13.4. Chỉ số chất lượng

| Chỉ số | Điều phản ánh |
|---|---|
| Tỷ lệ asset HIGHLY_SENSITIVE có owner và quyết định phân loại đã duyệt | Mức quản trị |
| Tỷ lệ trường/bản ghi có policy thực thi ở mọi đường đọc | Khả năng chặn truy cập ngoài phạm vi |
| Số secret hoặc trường nhạy cảm phát hiện ở log/test/export | Khả năng rò rỉ và thu thập thừa |
| Số tài khoản có quyền đọc hoặc export bản rõ | Bề mặt tiếp cận dữ liệu |
| Tỷ lệ bản sao/derived dataset có lineage và nhãn hợp lệ | Mức bao phủ vòng đời |
| Tỷ lệ tác vụ xóa/thu hồi hoàn thành đúng chính sách | Hiệu lực retention và kết thúc mục đích |
| Số trường hợp hạ mức hoặc thêm bên nhận chưa được review | Rủi ro thay đổi chính sách |
| Thời gian phát hiện và xử lý truy cập bất thường | Năng lực giám sát và phản ứng |

Không lấy số lượng nhãn đã gắn làm thước đo duy nhất. **Một nhãn đúng nhưng không được policy engine sử dụng** không ngăn được xuất dữ liệu ngoài mục đích.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Coi HIGHLY_SENSITIVE là mức chuẩn bắt buộc cho mọi tổ chức | Nhầm thuật ngữ hoặc áp chính sách sai | Định nghĩa taxonomy và mapping theo tổ chức |
| Dựa chỉ vào tên cột để phân loại | Bỏ sót secret hoặc gán quá mức dữ liệu giả | Xét nội dung, mục đích, tác động và bối cảnh |
| Cho rằng mọi dữ liệu cá nhân đều có mức giống nhau | Không phản ánh rủi ro và khả năng tái nhận diện | Dùng loại dữ liệu kết hợp mức tác động |
| Gắn nhãn mà không áp quyền | SQL, export và API vẫn có thể đọc bản rõ | Thực thi policy ở mọi điểm truy cập |
| Mã hóa xong là hạ nhãn | Dữ liệu có thể giải mã hoặc khóa bị lộ | Giữ phân loại theo nội dung, đánh giá khả năng giải mã |
| Dùng masking UI làm kiểm soát chính | API, warehouse, export vẫn có bản rõ | Giới hạn quyền server và field projection |
| Lưu token hoặc private key trong log | Tạo bản sao bí mật ở kho dễ truy cập | Không log bí mật, redaction và quét kiểm tra |
| Copy production vào test mặc định | Nhân rộng dữ liệu rất nhạy cảm | Synthetic data, ngoại lệ có phê duyệt |
| Tự động hạ mức sau khi tổng hợp | Nhóm nhỏ có thể tái nhận diện | Đánh giá tập dẫn xuất trước khi công bố |
| Cấp quyền export cho cả vai trò | Có thể rò rỉ hàng loạt | Quyền theo purpose và hành động, phê duyệt riêng |
| Giữ backup vô hạn | Dữ liệu cũ tiếp tục tồn tại ngoài mục đích | Có retention, quản lý restore và xóa theo chính sách |
| Tin nhãn thiếu là PUBLIC | Dữ liệu mới không được bảo vệ | Mặc định an toàn và đưa vào review |
| Cho người dùng tự hạ nhãn | Lách kiểm soát tự động | Hạn chế quyền sửa, approval và audit |
| Retention ID có sẵn nên tưởng đã xóa | Dữ liệu vẫn nằm trong bản sao | Có job, kiểm tra và bằng chứng thực thi |

## 15. Bài tập tình huống

Một nền tảng dịch vụ tài chính giả định có các tài sản:

- **A:** khóa riêng dùng ký giao dịch, lưu trong một tệp cấu hình trên server.
- **B:** mã tham chiếu giao dịch và trạng thái thanh toán trong Order DB.
- **C:** tập hồ sơ khách hàng có dữ liệu định danh và ghi chú hỗ trợ rất riêng tư.
- **D:** báo cáo tổng số giao dịch theo ngày.
- **E:** log ứng dụng có mã lỗi nhưng cũng chứa token truy cập do debug.
- **F:** snapshot production dùng cho QA với nhiều tài khoản phát triển có quyền đọc.

Một nhóm vận hành muốn gắn nhãn HIGHLY_SENSITIVE cho tất cả các tài sản trên để “cho chắc chắn”.

### 15.1. Yêu cầu

1. Đánh giá **mức phân loại đề xuất** của từng tài sản, lý do và thông tin còn thiếu để ra quyết định.
2. Chỉ ra ít nhất **ba hành động phải xử lý ngay về thiết kế** mà không cần đợi gắn nhãn mọi tài sản.
3. Đề xuất kiểm soát cho A, C, E và F theo nguyên tắc least privilege và data minimization.
4. Xác định dữ liệu nào cần đưa vào báo cáo D, có thể giữ mức nhạy cảm thấp hơn sau đánh giá không và vì sao.
5. Mô tả cách bảo đảm **classification**, **data category**, **purpose** và **retention** không bị gộp thành một nhãn duy nhất.
6. Đề xuất các kiểm thử để xác nhận chính sách hoạt động.

### 15.2. Gợi ý lời giải

| Tài sản | Đánh giá minh họa | Hành động ưu tiên |
|---|---|---|
| **A. Khóa ký** | HIGHLY_SENSITIVE do nguy cơ giả mạo giao dịch; việc lưu trong config cần xem lại ngay | Chuyển sang dịch vụ quản lý khóa phù hợp, tách quyền ký và quyền đọc raw key, luân chuyển/thu hồi theo chính sách |
| **B. Tham chiếu giao dịch** | Tùy việc mã có thể tra cứu/cấp quyền ra sao; không tự đồng mức với khóa ký | Xem quyền và khả năng truy vấn, phân loại theo tác động |
| **C. Hồ sơ cá nhân rất nhạy cảm** | Có thể HIGHLY_SENSITIVE; cần đánh giá loại dữ liệu, số lượng, hậu quả khi lộ | Kiểm soát từng bản ghi, masking, giới hạn mục đích, retention và chia sẻ |
| **D. Tổng hợp giao dịch** | Có thể mức thấp hơn sau đánh giá; xem bí mật kinh doanh và nhóm nhỏ | Chỉ xuất dữ liệu cần, rà soát nguy cơ tái nhận diện và quyền |
| **E. Log có token** | Log đang trở thành bản sao chứa bí mật | Ngừng ghi token, redaction, rà soát log cũ, thời hạn và quyền đọc |
| **F. Snapshot production trong QA** | Chứa dữ liệu tương ứng nguồn, mở thêm bề mặt rủi ro | Ưu tiên synthetic data; kiểm soát và xóa snapshot, xem quyền và mục đích |

Ba hành động ưu tiên có thể là: **ngừng ghi token vào log**, **đưa khóa ký ra khỏi tệp cấu hình và kiểm soát quyền**, **ngừng sao chép production không cần thiết sang môi trường thử**. Đây là cải tiến kiểm soát thực tế, không phụ thuộc vào việc đã hoàn tất đặt tên mức phân loại hay chưa.

### 15.3. Ví dụ kiểm thử

~~~text
GIVEN signing_key is HIGHLY_SENSITIVE
WHEN  application requests to export raw key
THEN  export is denied

GIVEN an application error contains a fake token marker
WHEN  logs are collected
THEN  marker does not appear in any approved log sink

GIVEN a QA dataset is created
WHEN  dataset provenance is checked
THEN  it is synthetic or has documented approved exception

GIVEN a reporting workload requests customer case notes
WHEN  purpose is DAILY_TRANSACTION_COUNT
THEN  access is denied and only aggregation fields are returned
~~~

Các ví dụ chỉ minh họa cách định nghĩa tiêu chí. Trong hệ thống thật, quyết định mức độ nhạy cảm và yêu cầu bổ sung phải do owner có thẩm quyền duyệt, dựa trên rủi ro và nghĩa vụ áp dụng.

## 16. Checklist triển khai Highly sensitive

- [ ] Taxonomy xác định rõ HIGHLY_SENSITIVE hoặc mức tương ứng, với tiêu chí tác động và ví dụ.
- [ ] Asset nhạy cảm được kiểm kê ở mức phù hợp: hệ thống, dataset, column, secret, payload và bản dẫn xuất.
- [ ] Phân biệt **loại dữ liệu**, **mức phân loại** và **điều kiện/biện pháp xử lý**.
- [ ] Có owner, reason code, trạng thái, phiên bản và lịch sử quyết định.
- [ ] Mỗi trường được đánh giá necessity theo mục đích, thao tác, bên nhận và điều kiện.
- [ ] Quyền truy cập bản rõ theo least privilege, phạm vi bản ghi và môi trường; có kiểm thử từ chối.
- [ ] Khóa, credential và token được quản lý theo đặc tính riêng, không được xuất/log trái phạm vi.
- [ ] Mã hóa, quyền quản lý khóa và bảo vệ nơi lưu được kiểm chứng.
- [ ] API, event, export và BI có field allowlist, masking/projection theo mục đích.
- [ ] Log, trace, APM và error response không chứa dữ liệu nhạy cảm không cần thiết.
- [ ] Backup, restore, cache, queue, test và bản xuất nằm trong data map.
- [ ] Có retention, cơ chế xóa, thu hồi hoặc hủy bí mật tương ứng, cùng bằng chứng thực thi.
- [ ] Tập dữ liệu dẫn xuất được đánh giá lại khi ghép nguồn, tổng hợp hoặc hạ mức.
- [ ] Thay đổi mục đích, bên nhận, quyền, schema hoặc nhà cung cấp kích hoạt review.
- [ ] Có giám sát, audit, kiểm thử đường vòng và quy trình ứng phó khi có rò rỉ.
- [ ] Nhãn thiếu hoặc hết hiệu lực dẫn tới review và xử lý mặc định an toàn.

**Ghi nhớ:** **Highly sensitive** là mức phân loại nhằm thể hiện **tác động đặc biệt nghiêm trọng nếu dữ liệu bị xử lý sai**. Tác dụng thật của mức này đến từ **quyết định có căn cứ và kiểm soát hiệu lực xuyên vòng đời**: chỉ thu dữ liệu cần, giới hạn quyền và mục đích, bảo vệ nơi lưu/truyền, giảm hiển thị/chia sẻ, kiểm soát log, backup, test, retention và xóa. Nhãn chỉ là tín hiệu để con người và hệ thống áp dụng chính sách đúng, không phải biện pháp bảo vệ tự thân.
