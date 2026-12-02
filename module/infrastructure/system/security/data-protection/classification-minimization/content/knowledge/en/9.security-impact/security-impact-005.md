# Privacy impact: đánh giá tác động tới quyền riêng tư trong vòng đời dữ liệu

## Mục tiêu bài học

Sau khi hoàn thành bài này, người học có thể:

1. Giải thích **privacy impact** (tác động tới quyền riêng tư) và phân biệt tác động tới con người với rủi ro an ninh thông tin hoặc thiệt hại kinh doanh của tổ chức.
2. Xác định các tác động có thể phát sinh từ **thu thập, sử dụng, kết hợp, suy luận, chia sẻ, lưu giữ và xóa dữ liệu**, kể cả khi hệ thống hoạt động đúng thiết kế và không bị tấn công.
3. Phân tích một kịch bản rủi ro theo chuỗi **hoạt động xử lý → điều kiện dẫn tới rủi ro → người chịu ảnh hưởng → hậu quả → kiểm soát**.
4. Thiết kế đánh giá tác động có cấu trúc dựa trên data inventory/data map, mục đích xử lý, tính cần thiết, độ nhạy, khả năng nhận diện và phạm vi bên nhận.
5. Ưu tiên các biện pháp giảm thiểu bằng **data minimization, classification, labeling, masking, quyền truy cập, hạn chế chia sẻ, retention, xóa và kiểm soát các bản sao**.
6. Xác định điều kiện cần đánh giá lại và cách kiểm thử **hiệu quả thực tế** của kiểm soát sau khi triển khai.

> **Thông điệp chính:** Dữ liệu được mã hóa, không bị rò rỉ và chỉ có nhân viên được cấp quyền truy cập **vẫn có thể gây tác động xấu tới quyền riêng tư** nếu tổ chức thu thập quá nhiều, dùng sai mục đích, suy luận quá sâu, chia sẻ quá rộng hoặc lưu quá lâu.

Bài học thuộc nhóm **Tác động bảo mật** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ tới masking, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Privacy impact là gì?

**Privacy impact** là những ảnh hưởng thực tế hoặc có thể xảy ra đối với **quyền riêng tư, quyền kiểm soát thông tin và lợi ích của cá nhân hoặc nhóm người** do một hoạt động xử lý dữ liệu tạo ra.

Tác động có thể xuất hiện trong cả hai tình huống:

- **Xử lý không mong muốn hoặc có sự cố:** người không có quyền xem hồ sơ, dữ liệu bị chia sẻ nhầm, thông tin cá nhân bị rò rỉ, bản sao tồn tại ngoài phạm vi kiểm soát.
- **Xử lý theo đúng chức năng đã lập trình:** hệ thống theo dõi hành vi quá chi tiết, dùng địa chỉ giao hàng để lập hồ sơ tiếp thị không phù hợp, kết hợp nhiều nguồn để suy luận đặc điểm nhạy cảm, hoặc đưa người dùng vào nhóm rủi ro mà họ không được thông tin đầy đủ.

Ở tình huống thứ hai, hệ thống có thể **không có lỗ hổng kỹ thuật** nhưng thiết kế xử lý vẫn tạo tác động quyền riêng tư. Vì vậy, privacy impact không thể đánh giá chỉ bằng việc kiểm tra tường lửa, mã hóa hoặc đăng nhập.

### 1.1. Ai và điều gì có thể bị ảnh hưởng?

Các hậu quả cần xem xét tùy bối cảnh:

- **Mất kiểm soát thông tin:** dữ liệu bị dùng hoặc công bố vượt phạm vi người liên quan có thể kỳ vọng.
- **Theo dõi và suy luận quá mức:** hành vi, vị trí, thói quen hoặc mối quan hệ bị liên kết thành hồ sơ chi tiết.
- **Phân biệt đối xử hoặc đối xử bất lợi:** dữ liệu hay mô hình suy luận dẫn tới quyết định thiếu công bằng, từ chối dịch vụ hoặc lựa chọn sai nhóm hỗ trợ.
- **Tổn hại kinh tế và danh tiếng:** dữ liệu bị lợi dụng để lừa đảo, mạo danh, gây mất cơ hội hoặc gây hiểu lầm.
- **Tác động an toàn cá nhân:** lộ địa chỉ, vị trí hoặc tình trạng của người dễ bị tổn thương.
- **Tác động tâm lý và quyền tự chủ:** người liên quan thay đổi hành vi vì cảm giác bị theo dõi, không hiểu hoặc khó kiểm soát cách thông tin được dùng.
- **Không thể khắc phục dễ dàng:** thông tin đã lan truyền nhiều nơi, bị kết hợp với nguồn khác, hoặc dữ liệu suy luận được giữ lâu sau khi mục đích ban đầu kết thúc.

Một người có thể bị ảnh hưởng dù dữ liệu không ghi tên đầy đủ. Mã thiết bị, lịch sử vị trí, pseudonymous ID, nhóm nhỏ và dấu hiệu hành vi có thể đủ để **liên kết hoặc nhận diện lại** trong hoàn cảnh cụ thể.

### 1.2. Không chỉ xem tác động của một bản ghi

Cùng một trường có thể gây tác động khác nhau:

| Ngữ cảnh xử lý | Tác động riêng tư cần xem |
|---|---|
| Một địa chỉ giao cho đúng đơn và đúng đối tác | Lộ nơi ở hoặc thông tin liên hệ nếu quyền/phạm vi bị sai |
| Địa chỉ của hàng trăm nghìn khách được xuất thành file | Rủi ro lan truyền, kết hợp và khai thác hàng loạt |
| Vị trí thiết bị được thu theo từng giây | Khả năng suy luận lịch trình, nơi ở, nơi làm việc hoặc thói quen |
| Email được gửi thông báo giao đơn | Phạm vi mục đích và quyền truy cập dữ liệu liên hệ |
| Email từ đơn hàng được dùng để phân loại hồ sơ tiếp thị | Thay đổi mục đích, kỳ vọng và tác động tới quyền tự chủ |
| Báo cáo tổng số khách theo quận | Có thể ít rủi ro hơn, nhưng vẫn phải xem nhóm nhỏ hoặc dữ liệu hiếm |
| Bảng đã bỏ tên nhưng còn mã ổn định và lịch sử chi tiết | Khả năng nối với nguồn khác hoặc tái nhận diện |

**Số lượng, độ chính xác, thời gian, bối cảnh và khả năng kết hợp** đều có thể làm tăng privacy impact mà không thay đổi tên trường dữ liệu.

## 2. Phân biệt privacy impact, security impact và compliance impact

Các khái niệm liên quan nhưng không thay thế nhau.

| Góc nhìn | Đối tượng chính | Câu hỏi | Ví dụ |
|---|---|---|---|
| **Privacy impact** | Người có dữ liệu, nhóm chịu ảnh hưởng và quyền riêng tư | Hoạt động xử lý có thể gây hậu quả gì cho con người? | Theo dõi quá mức, sử dụng sai mục đích, suy luận nhạy cảm |
| **Security impact** | Tính bí mật, toàn vẹn và sẵn sàng của tài sản/hệ thống | Điều gì xảy ra nếu dữ liệu bị lộ, sửa, hủy hoặc gián đoạn? | Lộ khóa, mất quyền truy cập, sửa bản ghi trái phép |
| **Compliance/legal impact** | Trách nhiệm và nghĩa vụ của tổ chức | Hoạt động có đáp ứng điều kiện, quy định và chính sách áp dụng? | Thiếu căn cứ xử lý, không tuân thủ thời hạn lưu |
| **Business impact** | Doanh thu, vận hành, uy tín của tổ chức | Tổ chức có thể tổn thất gì? | Mất khách, ngừng dịch vụ, chi phí khắc phục |

Các tác động **có thể đồng thời tồn tại**. Ví dụ, một bản sao hồ sơ bị lộ có thể gây mất bí mật (security), quấy rối hoặc mạo danh người dùng (privacy), vi phạm nghĩa vụ (compliance) và tổn hại uy tín (business).

Tuy nhiên, không được lấy **thiệt hại tài chính của doanh nghiệp** làm thước đo duy nhất cho mức nghiêm trọng của tác động tới cá nhân. Một hồ sơ ít giá trị kinh doanh có thể cực kỳ nhạy cảm đối với người được ghi trong đó.

### 2.1. Tại sao bảo mật tốt chưa đồng nghĩa privacy impact thấp?

Giả sử công ty mã hóa toàn bộ lịch sử vị trí người dùng, chỉ cho phép một dịch vụ nội bộ đọc, và không có sự cố truy cập trái phép. Dịch vụ đó vẫn có thể **tạo hồ sơ di chuyển chi tiết nhiều năm** để suy luận thói quen mà mục đích ban đầu không cần.

- Kiểm soát bảo mật có thể giúp ngăn người ngoài đọc dữ liệu.
- Nhưng **tần suất thu, mục đích, độ chính xác, thời gian lưu và mức độ suy luận** vẫn cần đánh giá riêng.
- Giải pháp có thể là **không thu vị trí liên tục**, chỉ xử lý khi người dùng sử dụng tính năng và giảm dữ liệu dẫn xuất.

Do đó, privacy-by-design cần bắt đầu **trước khi dữ liệu được tạo và thu thập**, chứ không chỉ sau khi database đã hình thành.

## 3. Những yếu tố làm tăng privacy impact

### 3.1. Loại và tính nhạy cảm của dữ liệu

Hồ sơ sức khỏe, thông tin định danh, địa chỉ chi tiết, vị trí liên tục, nội dung trao đổi riêng, bí mật xác thực và những dữ liệu có thể gây hậu quả nặng khi lộ thường cần xem xét kỹ.

Tuy nhiên, **không có công thức “cột X = tác động cao trong mọi trường hợp”**. Một mã tham chiếu tưởng vô hại có thể trở nên rất nhạy cảm nếu ai có mã cũng mở được hồ sơ. Dữ liệu đã được công bố cho một mục đích cũng chưa chắc phù hợp để kết hợp với các dữ liệu khác.

### 3.2. Số lượng và mức độ bao phủ

Tập dữ liệu lớn có thể ảnh hưởng tới nhiều người. Hệ thống giám sát rộng khắp còn có thể gây tác động tới những người **không chủ động sử dụng dịch vụ** nhưng bị thu thập dữ liệu liên quan.

Phạm vi lớn không tự đồng nghĩa mỗi người đều bị tác động nghiêm trọng. Phải đánh giá **cả mức hại cho từng người và quy mô người bị ảnh hưởng**.

### 3.3. Khả năng liên kết và suy luận

Thông tin có thể có nguy cơ cao khi:

1. Nhiều nguồn được **JOIN** theo ID người dùng/thiết bị.
2. Dữ liệu hiếm hoặc thời điểm/vị trí chính xác cho phép nhận diện lại.
3. Thuật toán suy ra trạng thái, hành vi hoặc thuộc tính nhạy cảm chưa từng được cung cấp trực tiếp.
4. Một tập dữ liệu **pseudonymized** vẫn nối được với bảng ánh xạ hoặc dữ liệu bên ngoài.

**Dữ liệu dẫn xuất cũng phải được đánh giá tác động**, không chỉ dữ liệu thô.

### 3.4. Mục đích, kỳ vọng và quyền lựa chọn

Một địa chỉ được dùng để giao đơn theo yêu cầu khác với việc dùng chính địa chỉ đó để lập hồ sơ quảng cáo hoặc phân tích hành vi gia đình. Cùng một tập dữ liệu có thể thay đổi tác động khi **purpose** thay đổi.

Cần xem người liên quan có thể hiểu mục đích, có được thông tin phù hợp, có khả năng thực hiện các quyền hoặc lựa chọn theo điều kiện áp dụng, và cách xử lý có gây bất ngờ đáng kể không.

### 3.5. Đối tượng chịu ảnh hưởng

Có thể cần chú ý thêm các nhóm dễ bị tổn thương hoặc có ít khả năng tự bảo vệ; ví dụ trẻ em, người đang cần hỗ trợ khẩn cấp hoặc những người có thể gặp nguy hiểm nếu địa chỉ bị lộ.

Không tự suy luận mức nhạy cảm của một người từ nhãn nhân khẩu học. Nên xem **bối cảnh, hậu quả cụ thể, quyền và lợi ích thực tế** thay vì áp một kết luận cố định cho mọi thành viên của một nhóm.

### 3.6. Số người nhận và thời gian tồn tại

Dữ liệu được dùng bởi một dịch vụ hạn chế khác với dữ liệu được nhân sang email, BI, công cụ log, bản sao lưu, SaaS, tập dữ liệu thử và notebook cá nhân. Mỗi bên nhận mới tạo đường truy cập và vòng đời riêng.

Tương tự, một giá trị cần trong vài phút nhưng tồn tại nhiều năm có thể tạo tác động không cần thiết, ngay cả khi hệ thống chưa từng bị tấn công.

## 4. Privacy impact không phải lúc nào cũng bắt nguồn từ data breach

Có thể phân loại **kịch bản tác động** theo hoạt động xử lý:

| Loại kịch bản | Ví dụ | Câu hỏi phân tích |
|---|---|---|
| **Over-collection** | Yêu cầu ngày sinh, địa chỉ và liên hệ khi chỉ cần tạo giỏ hàng | Nếu bỏ trường, nghiệp vụ có thất bại không? |
| **Purpose creep** | Dùng dữ liệu giao hàng để chấm điểm hoặc quảng cáo cá nhân | Mục đích mới có được xác định, đánh giá và cho phép không? |
| **Over-sharing** | Gửi toàn bộ customer object cho bên vận chuyển | Bên nhận có cần từng trường và từng bản ghi không? |
| **Excessive retention** | Giữ log chứa địa chỉ suốt nhiều năm | Khi nào dữ liệu hết cần cho mục đích? |
| **Secondary inference** | Ghép đơn hàng, vị trí, tìm kiếm để suy luận đời sống cá nhân | Dữ liệu kết hợp tạo thông tin mới nào? |
| **Unauthorized access** | Nhân viên xem hồ sơ ngoài nhiệm vụ | Quyền theo mục đích và bản ghi có được thực thi? |
| **Data leakage** | Trace chứa token, ghi chú khách hoặc địa chỉ | Có bản sao dữ liệu ở log/monitoring không? |
| **Re-identification** | Báo cáo nhóm rất nhỏ bị nối với thông tin công khai | Đã đánh giá kích thước nhóm và liên kết nguồn chưa? |
| **Inaccurate processing** | Hồ sơ sai dẫn tới từ chối hỗ trợ hoặc giao nhầm | Dữ liệu sai có hậu quả gì, có cơ chế sửa không? |
| **Opaque decisions** | Mô hình xếp hạng cá nhân mà người liên quan khó hiểu/khó phản hồi | Ai bị ảnh hưởng, tiêu chí và quy trình giám sát là gì? |

Những kịch bản này có thể chồng lấn. Với mỗi trường hợp, cần ghi **nguyên nhân gốc, sự kiện hoặc cách dùng dữ liệu, bên chịu ảnh hưởng và hậu quả**. Tránh kết luận “không có lỗ hổng CVE thì không có privacy risk”.

## 5. Từ data inventory đến bản đồ tác động

Một đánh giá không thể đáng tin cậy nếu không biết dữ liệu đi đâu. Bắt đầu với **data map** cho luồng xử lý được đề xuất.

### 5.1. Những thành phần cần kiểm kê

| Thành phần | Nội dung cần ghi nhận |
|---|---|
| **Asset và field** | Tên logic, loại dữ liệu, nguồn, mức phân loại, owner |
| **Collection point** | API, form, SDK, import, file upload, tác vụ nền |
| **Purpose** | Mục đích cụ thể, đầu ra và điều kiện xử lý đã được đánh giá |
| **Processing activity** | Đọc, biến đổi, kết hợp, suy luận, chuyển tiếp, xóa |
| **Recipient** | Dịch vụ nội bộ, nhóm nghiệp vụ, đối tác, nhà cung cấp |
| **Storage** | Database, object storage, cache, queue, BI, log, backup, test |
| **Data lineage** | Từ trường nguồn đến kết quả dẫn xuất và bản xuất |
| **Retention** | Chính sách giữ, mốc bắt đầu tính, ngoại lệ, điểm xóa |
| **Controls** | IAM, masking, encryption, pseudonymization, audit, allowlist |
| **Evidence** | API schema, event contract, cấu hình, log kiểm thử, quyết định phê duyệt |

Không ghi giá trị cá nhân hoặc bí mật thật vào bản đồ. Dùng **asset ID, danh mục và tham chiếu chính sách**.

### 5.2. Luồng ví dụ của một đơn hàng

~~~mermaid
flowchart LR
    U["Khách hàng"] -->|"Thông tin đặt hàng cần thiết"| A["Checkout API"]
    A --> O["Order Service"]
    O --> DB[("Orders Database")]
    O -->|"Payload giao hàng tối thiểu"| F["Fulfillment Service"]
    F -->|"Thông tin cho đúng đơn"| V["Đối tác giao hàng"]
    O -->|"Sự kiện kỹ thuật đã lọc"| L[("Log/Trace")]
    DB -->|"Trường cần tổng hợp"| G["Aggregation Job"]
    G -->|"Báo cáo đã review"| BI[("Warehouse/BI")]
    DB -->|"Snapshot có chính sách"| B[("Backup")]
    S["Synthetic Data Generator"] --> T[("Test Environment")]
~~~

Mỗi cạnh cần được xác minh theo **field allowlist, mục đích, độ nhạy, bên nhận, quyền, hạn lưu**. Một mũi tên ghi “kết nối API” không đủ để đánh giá tác động vì không biết bên nhận đang nhận **mã đơn** hay **toàn bộ địa chỉ, điện thoại và ghi chú khách hàng**.

Khi phát hiện đường dữ liệu thực tế khác sơ đồ, đánh dấu và điều tra trước khi kết luận tác động thấp.

## 6. Quy trình đánh giá privacy impact theo từng bước

Một quy trình có thể áp dụng cho thay đổi tính năng, tích hợp mới, dự án phân tích hoặc toàn bộ hệ thống.

~~~mermaid
flowchart TD
    A["Xác định mục đích, phạm vi, người chịu ảnh hưởng"] --> B["Kiểm kê dữ liệu và lập data map"]
    B --> C["Xác định kịch bản privacy impact"]
    C --> D["Đánh giá mức hại và khả năng xảy ra"]
    D --> E["Kiểm tra necessity và phương án ít dữ liệu"]
    E --> F["Thiết kế biện pháp kiểm soát cụ thể"]
    F --> G["Ước lượng tác động còn lại"]
    G --> H{"Đủ điều kiện và chấp nhận được?"}
    H -- "Không" --> I["Thiết kế lại, loại bỏ cách dùng hoặc chuyển phê duyệt"]
    I --> E
    H -- "Có, với phê duyệt" --> J["Ghi quyết định, triển khai và kiểm thử"]
    J --> K["Giám sát, rà soát khi có thay đổi"]
    K --> C
~~~

### Bước 1 — Mô tả hệ thống và mục đích

Viết rõ chức năng tạo kết quả gì, ai được lợi, nhóm người bị ảnh hưởng, nguồn dữ liệu, môi trường và thời gian xử lý.

Ví dụ cụ thể: **“Gửi thông báo trạng thái giao hàng tới người nhận của đơn đang xử lý qua một kênh đã được chọn.”**

Mô tả quá rộng: **“Dùng dữ liệu khách hàng để cải thiện sản phẩm.”** Câu này chưa cho phép xác định trường nào cần và hậu quả riêng tư nào cần đánh giá.

### Bước 2 — Lập danh sách hoạt động và luồng dữ liệu

Liệt kê cả luồng chính và luồng phụ: frontend, API, database, event, ETL, BI, đối tác, monitoring, backup, staging và dữ liệu test. Kiểm tra mức chi tiết theo **field/dataset/recipient**, tránh chỉ ghi “customer data”.

### Bước 3 — Xác định kịch bản tác động tới người liên quan

Mỗi kịch bản nên dùng mẫu:

> **Do [hoạt động/điều kiện], [dữ liệu] có thể [bị xử lý/tiết lộ/suy luận sai], dẫn tới [hậu quả cụ thể] đối với [người/nhóm chịu ảnh hưởng].**

Ví dụ:

> Do ứng dụng ghi request body đầy đủ khi lỗi, địa chỉ và số điện thoại khách có thể nằm trong hệ thống log có người đọc rộng hơn, làm tăng nguy cơ lộ nơi ở và bị quấy rối.

Một kịch bản khác **không cần có rò rỉ**:

> Do dịch vụ tổng hợp liên tục vị trí cá nhân để tạo chỉ số theo quận, hệ thống có thể suy luận lịch trình đi lại chi tiết ngoài nhu cầu báo cáo, gây mất quyền kiểm soát thông tin và cảm giác bị theo dõi.

### Bước 4 — Ước lượng mức hại và khả năng xảy ra

Đánh giá **tác động tới người có dữ liệu**, không chỉ chi phí tổ chức. Dùng định nghĩa mức hại nhất quán và ghi bằng chứng, giả định, sự không chắc chắn.

Khả năng xảy ra có thể xét **tần suất xử lý, mức quyền, quy mô, độ phức tạp luồng, lỗi đã biết, khả năng kiểm soát** và cách hoạt động được thiết kế. Với hành vi xử lý đang diễn ra theo thiết kế, câu hỏi không phải “có khả năng hệ thống thu dữ liệu không?” mà là **tác động và mức độ phơi lộ sẽ diễn ra như thế nào**.

### Bước 5 — Giảm dữ liệu tại nguồn

Thử các phương án theo thứ tự có ích:

1. **Không thu** trường không cần.
2. **Thu khi cần** thay vì thu trước mọi người.
3. **Giảm độ chi tiết** hoặc tần suất.
4. **Dùng kết quả thay dữ liệu gốc:** cờ đủ điều kiện, mã tham chiếu, số liệu tổng hợp.
5. **Chỉ chuyển phần cần cho bên nhận:** projection/allowlist.
6. **Hạn chế xem bản rõ** bằng masking và phân quyền.
7. **Giảm thời gian giữ và bản sao** theo purpose/retention.
8. **Bảo vệ phần còn thực sự cần** bằng biện pháp kỹ thuật, vận hành và kiểm toán.

Mã hóa hoặc masking rất hữu ích, nhưng **không thay thế việc chứng minh dữ liệu cần tồn tại**.

### Bước 6 — Tính tác động còn lại và quyết định

Sau khi đã đề xuất kiểm soát, đánh giá **residual risk**: kịch bản nào vẫn có thể gây hại, mức độ nào, ai chấp nhận hoặc yêu cầu thiết kế lại. Quyết định phải có owner, thời hạn rà soát và điều kiện rõ.

Nếu rủi ro hoặc điều kiện xử lý chưa đáp ứng, kết quả phù hợp có thể là **không triển khai luồng dự kiến**, chứ không phải tự điều chỉnh điểm số đến khi “đủ xanh”.

### Bước 7 — Kiểm thử, giám sát, cập nhật

Kiểm tra payload, quyền, log, bản sao, retention và cách hệ thống thực thi trên đường đi thật. Rà soát khi thay đổi dữ liệu, thuật toán, bên nhận, mục đích, khu vực, quy mô hoặc quyền.

## 7. Ma trận đánh giá privacy impact minh họa

Có thể dùng thang **severity** và **likelihood** để ưu tiên kiểm soát. Đây là **công cụ nội bộ minh họa**, không phải thang pháp lý bắt buộc hoặc cách định lượng khách quan mọi hậu quả.

### 7.1. Mức độ nghiêm trọng của hậu quả

| Severity | Định nghĩa minh họa | Ví dụ |
|---|---|---|
| **1 — Thấp** | Phiền toái ngắn hạn, ảnh hưởng hạn chế và dễ khắc phục | Một thông báo hiển thị sai nội dung không nhạy cảm |
| **2 — Trung bình** | Xâm phạm quyền riêng tư đáng kể nhưng có thể giảm/khắc phục tương đối | Thông tin liên hệ bị xem không đúng nhiệm vụ trong phạm vi nhỏ |
| **3 — Cao** | Tổn hại lớn về quyền riêng tư, kinh tế, uy tín hoặc cơ hội | Liên kết hồ sơ chi tiết gây bất lợi cho nhiều người |
| **4 — Rất cao** | Có thể gây hậu quả nghiêm trọng, kéo dài, khó đảo ngược hoặc đe dọa an toàn | Lộ vị trí người cần được bảo vệ; quyết định sai gây mất quyền lợi thiết yếu |

Không gán mức chỉ theo giá trị tài sản của doanh nghiệp. Xem **độ nặng cho cá nhân**, kể cả trường hợp ít người nhưng hậu quả rất lớn.

### 7.2. Khả năng phát sinh

| Likelihood | Mô tả minh họa |
|---|---|
| **1 — Hiếm** | Kịch bản cần nhiều điều kiện bất thường, có bằng chứng kiểm soát mạnh |
| **2 — Có thể** | Có đường xảy ra hợp lý, các kiểm soát hiện tại giảm đáng kể khả năng |
| **3 — Khả năng cao** | Điều kiện thường xuất hiện hoặc kiểm soát chưa đầy đủ |
| **4 — Gần như chắc chắn/đang xảy ra** | Xử lý theo thiết kế hoặc dấu vết cho thấy kịch bản đang xuất hiện |

### 7.3. Dùng điểm để sắp xếp, không để che giấu hậu quả

Một bảng triage có thể tính:

**Risk score minh họa = Severity × Likelihood**.

| Điểm | Hướng ưu tiên minh họa |
|---|---|
| **1–3** | Ghi nhận và duy trì kiểm soát |
| **4–7** | Cần kế hoạch giảm thiểu có owner và hạn review |
| **8–11** | Ưu tiên thiết kế lại hoặc kiểm soát bổ sung trước khi mở rộng |
| **12–16** | Không tự triển khai; yêu cầu quyết định ở cấp phù hợp và kiểm tra điều kiện |

**Cảnh báo:** phép nhân chỉ hỗ trợ xếp thứ tự tương đối. Severity và likelihood là thang thứ bậc; không được coi kết quả là xác suất định lượng chính xác. Có thể cần **escalate mọi trường hợp Severity=4** ngay cả khi likelihood thấp, tùy chính sách. Không “lấy trung bình” để làm mờ một tác động đặc biệt nghiêm trọng.

Nếu kịch bản có nhiều hậu quả, ghi **từng hậu quả** hoặc giải thích cách chọn mức tổng. Sau giảm thiểu, ghi lại mức **trước kiểm soát**, **sau kiểm soát**, bằng chứng và những phần còn chưa chắc chắn.

## 8. Kết hợp privacy impact với classification và data labeling

**Classification** giúp xác định mức bảo vệ. **Privacy impact** giúp thấy hậu quả tới người liên quan của **cách dữ liệu đang được dùng**. Hai hoạt động tác động qua lại nhưng không đồng nhất.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Data category** | Dữ liệu thuộc loại nào? | PERSONAL_LOCATION |
| **Classification** | Cần bảo vệ ở mức nào theo rủi ro? | CONFIDENTIAL/HIGHLY_SENSITIVE tùy chính sách và bối cảnh |
| **Purpose** | Vì sao và trong điều kiện nào được xử lý? | PHYSICAL_DELIVERY |
| **Necessity** | Trường có thực sự cần cho purpose này? | CONDITIONAL nếu giao tận nhà |
| **Privacy impact** | Xử lý có thể ảnh hưởng thế nào tới người có dữ liệu? | Lộ nơi ở, theo dõi, dùng lại sai mục đích |
| **Handling policy** | Ai được xem, chuyển, lưu và xóa thế nào? | View theo đơn, masking, allowlist, retention |
| **Evidence/review** | Quyết định có được kiểm chứng và còn hiệu lực? | Assessment ID, owner, policy version |

Một trường **PUBLIC** đã được phát hành hợp lệ vẫn có thể tạo privacy impact mới khi kết hợp để theo dõi cá nhân. Ngược lại, dữ liệu **HIGHLY_SENSITIVE** không nhất thiết xuất hiện trong mọi hệ thống liên quan nếu nghiệp vụ có thể hoạt động với **kết quả tổng hợp hoặc mã tham chiếu**.

### 8.1. Ví dụ metadata có thể truy vết

~~~yaml
asset_id: sales.orders.shipping_address
data_category: PERSONAL_LOCATION
classification: CONFIDENTIAL
data_owner: order_data_owner
purpose_rules:
  - purpose_id: PHYSICAL_DELIVERY
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    recipients: [assigned_fulfillment_partner]
    handling_policy_id: DELIVERY_FIELD_MINIMIZATION_V1
  - purpose_id: OPERATIONS_REPORTING
    necessity: DERIVED_AGGREGATE_ONLY
    recipients: [approved_aggregation_pipeline]
    handling_policy_id: REPORTING_AGGREGATION_V1
privacy_impact_review:
  review_id: PIA_EXAMPLE_017
  state: REVIEW_REQUIRED
  scenarios:
    - EXCESSIVE_SHARING
    - RE_IDENTIFICATION_OF_SMALL_GROUPS
retention_policy_id: RET_ORDER_ADDRESS_V1
~~~

Đây là **metadata minh họa**, không phải schema bắt buộc hoặc quyết định được phê duyệt trong thực tế. Các mã phải tham chiếu tới hồ sơ và chính sách thực sự. Không đưa **địa chỉ thật**, token hoặc bí mật vào nhãn.

### 8.2. Vì sao nhãn không đủ?

Một cột đã được gắn **CONFIDENTIAL** nhưng nếu event gửi cả cột đó tới hệ thống báo cáo không cần bản rõ, **over-sharing vẫn xảy ra**. Cần liên kết nhãn với **purpose, recipient, allowed operations, field projection** và kiểm thử payload.

Khi dữ liệu được biến đổi, hãy đánh giá lại tập dẫn xuất: việc tổng hợp có giảm khả năng nhận diện không; nhóm nhỏ có gây suy luận không; và kết quả đang phục vụ mục đích nào.

## 9. Privacy impact và data minimization

Tối thiểu hóa xử lý trực tiếp một số nguyên nhân gốc của privacy impact.

| Chiều tối thiểu hóa | Giảm tác động bằng cách nào? | Cần tránh |
|---|---|---|
| **Loại dữ liệu** | Không thu trường không cần | “Có thể hữu ích sau này” |
| **Độ chi tiết** | Chỉ giữ mức vùng thay địa chỉ cụ thể khi đủ dùng | Giữ dữ liệu thô rồi chỉ che trên dashboard |
| **Số người/bản ghi** | Chỉ truy vấn đối tượng trong nhiệm vụ | Quét toàn bộ khách hàng mỗi lần xử lý |
| **Thời điểm và tần suất** | Thu khi cần, không theo dõi liên tục | SDK tự gửi nhiều sự kiện ngoài mục đích |
| **Mục đích** | Giới hạn cách dùng đã được đánh giá | Tái sử dụng tự động vì cùng database |
| **Người nhận** | Chỉ chuyển field theo hợp đồng/tác vụ | Gửi toàn bộ customer object cho mọi consumer |
| **Khả năng nhìn thấy** | Masking hoặc view theo mục đích | Chỉ ẩn trên UI còn export/SQL vẫn có bản rõ |
| **Thời hạn** | Xóa hoặc hạn chế khi mục đích kết thúc | Retention vô thời hạn “để debug” |
| **Bản sao** | Giảm log, cache, queue, backup, test copy | Không kiểm kê bản sao và dữ liệu dẫn xuất |

### 9.1. Necessary data không có nghĩa là “được phép làm mọi thứ”

Một địa chỉ có thể cần cho giao hàng nhưng không cần cho marketing. Nếu một mục đích xử lý có căn cứ phù hợp, từng trường vẫn phải được đánh giá theo **necessity, độ chi tiết, phạm vi và thời gian**.

Một kỹ thuật hữu ích là đặt câu hỏi **“Nếu bỏ trường này, bước nghiệp vụ cụ thể nào thất bại?”** Nếu không chứng minh được nhu cầu hoặc có phương án ít dữ liệu hơn phù hợp, không nên tự động thu hoặc chuyển.

### 9.2. Mục đích có thay đổi thì tác động có thể đổi

Ví dụ hệ thống đã thu email để gửi thông báo đơn. Nhóm analytics sau đó muốn ghép email với hành vi trang web để suy ra khách có nguy cơ rời bỏ.

Dù email vẫn nằm trong cùng database, **mục đích, người nhận, mức suy luận và hậu quả** đã đổi. Cần đánh giá lại:

- Điều kiện cho phép xử lý theo quy định/chính sách áp dụng.
- Necessary data: có thể dùng số liệu tổng hợp thay danh sách cá nhân?
- Phân loại và khả năng liên kết của dataset mới.
- Quyền truy cập, dữ liệu đầu ra, retention và cách xóa.
- Tác động tới người bị phân loại và cơ chế xử lý dữ liệu sai.

## 10. Ví dụ chi tiết: quyền riêng tư trong phân tích giao hàng

Giả sử một nền tảng thương mại điện tử dự định triển khai tính năng **“tối ưu tuyến giao và báo cáo hiệu quả vận chuyển”**. Đội sản phẩm đề xuất thu:

- Địa chỉ giao đầy đủ, số điện thoại, email, mã đơn.
- Vị trí GPS thiết bị của khách **mỗi phút** trong nhiều ngày.
- Trạng thái giao và thời điểm giao.
- Ghi chú hỗ trợ khách hàng.
- Lịch sử các đơn mua trước đó.

Kết quả mà doanh nghiệp thực sự cần là: **tỷ lệ giao trễ theo quận và khung giờ**, cùng **tuyến giao được đề xuất cho đội vận chuyển**.

### 10.1. Phân tích trường dữ liệu theo kết quả

| Trường | Báo cáo tỷ lệ trễ theo vùng/giờ | Tạo tuyến giao cho đơn hiện tại | Nhận định |
|---|---|---|---|
| order_id | Không nhất thiết trong kết quả cuối | Cần mã tham chiếu đơn | Không xuất danh tính ngoài mục đích |
| delivery_status | Cần trạng thái đã chuẩn hóa | Cần trạng thái giao | Giới hạn bản ghi/kỳ |
| delivery_timestamp | Có thể cần khung giờ | Có thể cần mốc giao | Giảm độ chính xác khi kết quả chỉ theo khung |
| exact_shipping_address | Không cần trong kết quả tổng hợp; có thể dùng để suy ra vùng tại boundary | Có thể cần cho tác vụ giao đúng nơi | Bản rõ chỉ ở môi trường/quyền cần thiết |
| contact_channel | Không cần | Chỉ khi giao nhận cần liên hệ | Không đưa vào báo cáo |
| customer_device_gps_history | Không có lý do rõ với đầu ra đã nêu | Không mặc định cần; xét cách thiết kế tuyến dựa trên điểm giao | Nên loại khỏi đề xuất ban đầu |
| support_notes | Không cần | Chỉ dùng ghi chú giao hàng thực sự liên quan nếu có | Tránh lưu/chuyển ghi chú hỗ trợ nguyên văn |
| full_purchase_history | Không cần | Không cần cho tuyến giao của một đơn | Loại khỏi luồng mới |

**Điểm học quan trọng:** nếu đầu ra chỉ cần địa bàn và mốc thời gian, việc thu GPS từng phút là một **kịch bản privacy impact rõ ràng**, ngay cả khi dữ liệu được mã hóa.

### 10.2. Kịch bản rủi ro và tác động

| ID | Kịch bản | Người chịu ảnh hưởng | Hậu quả có thể xảy ra |
|---|---|---|---|
| PI-01 | Thu lịch sử GPS liên tục không cần cho báo cáo | Khách hàng | Theo dõi hành vi và suy luận đời sống riêng |
| PI-02 | Event chuyển địa chỉ, email, điện thoại cho mọi consumer | Khách hàng | Mở rộng người nhận, nguy cơ sử dụng sai và lộ thông tin liên hệ |
| PI-03 | Báo cáo theo vùng có nhóm quá nhỏ | Người ở vùng hiếm | Có thể nhận diện/ngầm suy ra đơn hàng của cá nhân |
| PI-04 | Log lỗi lưu request body có địa chỉ | Khách hàng | Dữ liệu tồn tại ở kho log có quyền/hạn giữ khác |
| PI-05 | Dùng toàn bộ đơn thật cho thử nghiệm | Khách hàng | Dữ liệu lan sang môi trường nhiều người truy cập |
| PI-06 | Đối tác giữ địa chỉ sau khi kết thúc nhiệm vụ | Người nhận hàng | Dữ liệu lưu vượt nhu cầu và khó kiểm soát |
| PI-07 | Quy tắc phân vùng sai khiến quyết định phân bổ hỗ trợ/giao sai | Khách hàng hoặc người nhận | Bị xử lý bất lợi hoặc dịch vụ không đúng |

### 10.3. Bảng điểm minh họa trước kiểm soát

Bảng sau chỉ minh họa phương pháp xếp thứ tự, **không phải đánh giá rủi ro đã kiểm chứng của một hệ thống thực**:

| ID | Severity | Likelihood | Điểm minh họa | Cần làm |
|---|---|---|---|---|
| PI-01 | 3 | 4 | 12 | Loại bỏ GPS liên tục nếu không chứng minh được necessity |
| PI-02 | 3 | 3 | 9 | Thiết kế projection theo consumer và ACL topic |
| PI-03 | 3 | 2 | 6 | Kiểm tra ngưỡng nhóm nhỏ và rủi ro nối dữ liệu |
| PI-04 | 3 | 3 | 9 | Redaction và loại request body, kiểm tra log sink |
| PI-05 | 3 | 3 | 9 | Synthetic test data và giới hạn ngoại lệ |
| PI-06 | 3 | 2 | 6 | Quy định retention/xóa tại bên nhận, kiểm chứng |
| PI-07 | 2 | 3 | 6 | Kiểm thử chất lượng và quy trình sửa khi dữ liệu sai |

Các điểm trên là **giả định phục vụ bài tập**, không phải thước đo thống kê. Một kịch bản có hậu quả an toàn cá nhân nghiêm trọng có thể được nâng Severity=4 tùy bối cảnh. Cần xem rủi ro đối với từng cá nhân và nhóm dễ bị ảnh hưởng.

### 10.4. Thiết kế giảm tác động

1. **Dừng đề xuất thu GPS liên tục** cho mục đích báo cáo theo quận/khung giờ.
2. Tách hai mục đích: **DELIVERY_EXECUTION** (giao từng đơn) và **DELIVERY_OPERATIONS_REPORT** (thống kê).
3. Chỉ dùng địa chỉ bản rõ trong vùng xử lý có quyền để xác định nơi giao hoặc suy ra vùng; không xuất bản rõ sang BI khi không cần.
4. **Tổng hợp và đánh giá nhóm nhỏ** trước khi chia sẻ báo cáo.
5. Cho mỗi consumer **một event schema tối thiểu**, không phát toàn bộ customer object.
6. Thay request body trong log bằng mã lỗi, route, thời gian và trace ID.
7. Dùng **synthetic data** trong thử nghiệm; kiểm soát mọi ngoại lệ sao chép production.
8. Đặt retention và cơ chế xóa cho địa chỉ ở nguồn, bản sao, đối tác và tập dẫn xuất.
9. Kiểm tra **residual impact** sau triển khai: còn khả năng nối report với cá nhân không, có đường truy vấn bảng nguồn không, ai được xuất file?

Điểm số sau kiểm soát chỉ được cập nhật khi có **bằng chứng thực thi**, không giảm điểm vì một biện pháp mới chỉ đang nằm trên kế hoạch.

## 11. Privacy impact assessment (PIA) và DPIA

**Privacy Impact Assessment (PIA)** là cách tiếp cận đánh giá có cấu trúc nhằm phát hiện và xử lý tác động tới quyền riêng tư của một hệ thống hoặc hoạt động xử lý. Tùy tổ chức, PIA có thể là một quy trình quản trị, một biểu mẫu hoặc tài liệu đánh giá nhiều bước.

**Data Protection Impact Assessment (DPIA)** là thuật ngữ được dùng trong những khuôn khổ pháp luật nhất định, chẳng hạn GDPR, với yêu cầu và điều kiện áp dụng cụ thể. Không tự gọi mọi bảng chấm điểm privacy là **DPIA đã đáp ứng pháp luật**.

### 11.1. Điểm giống và khác

| Khía cạnh | PIA theo quy trình tổ chức | DPIA theo khuôn khổ áp dụng |
|---|---|---|
| Mục tiêu | Xem tác động và đưa biện pháp giảm thiểu vào thiết kế | Đánh giá tác động theo các yêu cầu pháp luật cụ thể |
| Thời điểm | Nên bắt đầu trước khi chốt kiến trúc/thu dữ liệu | Tuân thủ thời điểm bắt buộc nếu thuộc phạm vi quy định |
| Đầu vào | Mục đích, data map, tác động, biện pháp và bên chịu ảnh hưởng | Nội dung theo quy định liên quan, bao gồm các yếu tố bắt buộc |
| Người duyệt | Chủ sản phẩm, data owner, security/privacy theo quy trình | Vai trò và thẩm quyền theo khuôn khổ pháp luật áp dụng |
| Đầu ra | Kịch bản, đánh giá, quyết định, kiểm soát, review | Hồ sơ và bước tuân thủ tương ứng |
| Khi nào phải làm? | Theo policy và tiêu chí rủi ro tổ chức | Theo điều kiện kích hoạt quy định, không chỉ theo tên dự án |

Một dự án có mục đích tốt và bộ phận bảo mật đồng ý vẫn có thể **chưa đáp ứng nghĩa vụ DPIA** nếu luật áp dụng yêu cầu thủ tục riêng. Ngược lại, không phải mọi thay đổi nhỏ đều đòi một thủ tục pháp lý giống nhau.

### 11.2. Khi nào nên kích hoạt đánh giá sâu hơn?

Các dấu hiệu cần chuyển tới người phụ trách privacy/compliance hoặc đánh giá tác động chuyên sâu tùy yêu cầu áp dụng:

- Xử lý lượng lớn dữ liệu có mức nhạy cảm cao.
- Theo dõi, quan sát hoặc phân tích hành vi có hệ thống.
- Kết hợp nhiều nguồn tạo hồ sơ hoặc thuộc tính suy luận mới.
- Đánh giá/chấm điểm cá nhân ảnh hưởng tới cơ hội, quyền lợi hoặc dịch vụ.
- Xử lý liên quan tới trẻ em hoặc người trong hoàn cảnh dễ bị tổn thương.
- Dùng công nghệ mới có rủi ro chưa rõ.
- Công bố, chia sẻ rộng hoặc chuyển sang bên nhận/môi trường mới.
- Khó xóa hoặc khó kiểm soát dữ liệu khi mục đích kết thúc.

Đây là **dấu hiệu đánh giá**, không phải danh sách khẳng định nghĩa vụ DPIA phát sinh tại mọi quốc gia. Kết luận về pháp lý cần dựa vào quy định áp dụng và hồ sơ cụ thể.

### 11.3. Không làm PIA chỉ để ký tên

PIA có giá trị khi có khả năng **thay đổi thiết kế**: bỏ trường không cần, chọn dữ liệu tổng hợp, đổi data contract, giới hạn quyền hoặc từ chối một cách xử lý không đủ điều kiện.

Một PIA được điền sau khi dữ liệu đã lan sang nhiều hệ thống sẽ khó ngăn privacy impact; vì vậy cần đưa đánh giá sớm vào **product discovery, architecture review và quy trình thay đổi**.

## 12. Biện pháp giảm privacy impact theo vòng đời dữ liệu

### 12.1. Thu thập

- Thiết kế form/API chỉ yêu cầu trường thực sự cần theo tính năng.
- Thu **đúng lúc cần**, không lấy địa chỉ hoặc dữ liệu nhạy cảm từ mọi người khi chưa có nghiệp vụ sử dụng.
- Đánh giá SDK, cookie, telemetry và dữ liệu được suy luận tự động.
- Giới hạn trường tự do và file upload; người dùng có thể đưa thêm thông tin không dự kiến.
- Áp kiểm soát ở phía server, vì ẩn field trên UI không ngăn API nhận dữ liệu ngoài hợp đồng.

### 12.2. Xử lý, suy luận và quyền truy cập

- Phân tách mục đích và thao tác; không cấp quyền đọc toàn bộ dữ liệu chỉ vì hệ thống có cùng owner.
- Giới hạn tài khoản theo nhiệm vụ, bản ghi, thời gian và môi trường.
- Dùng view đã masking, kết quả xác minh hoặc tổng hợp nếu không cần bản rõ.
- Rà soát đầu ra thuật toán, khả năng suy luận nhạy cảm và hậu quả khi dữ liệu sai.
- Kiểm tra kênh SQL/BI/export/job nền chứ không chỉ API chính.

### 12.3. Chia sẻ và bên thứ ba

- Xác định mỗi bên nhận, purpose, field allowlist, vai trò và khả năng dùng lại.
- Kiểm tra hợp đồng, điều kiện xử lý và kiểm soát thực tế theo phạm vi áp dụng.
- Không cho phép đối tác được giao một nhiệm vụ tự dùng dữ liệu cho mục đích mới.
- Xem log, backup, vùng lưu và thời hạn giữ của bên nhận.
- Có cơ chế xem lại khi đối tác hoặc payload thay đổi.

### 12.4. Retention và xóa

- Quy định mốc bắt đầu và kết thúc nhu cầu cho từng mục đích.
- Phân biệt **đang dùng**, **giữ hạn chế vì căn cứ riêng**, **cần xóa/giảm nhận diện** và **ngoại lệ tạm giữ hợp lệ**.
- Có tác vụ thực thi xóa, theo dõi thất bại và cơ chế kiểm chứng.
- Xác định vòng đời của cache, queue, log, export, analytics, backup và test.
- Với backup, xử lý theo chu kỳ giữ và quy trình ngăn dữ liệu đã hết căn cứ bị tái sử dụng sau restore.

**Không tự đặt số ngày retention** nếu chưa biết loại dữ liệu, mục đích và nghĩa vụ áp dụng. Nhãn retention không tự xóa dữ liệu.

### 12.5. Log, sự kiện và monitoring

Một event hoặc log có thể làm **lan truyền dữ liệu cá nhân ngoài các dịch vụ nghiệp vụ chính**. Cần:

- Không ghi password, private key, access token hoặc nội dung hồ sơ không cần.
- Không log request/response body nguyên văn theo mặc định.
- Ghi metadata kỹ thuật phù hợp như route chuẩn hóa, trạng thái, mã lỗi và trace ID.
- Kiểm soát truy cập và export log, TTL, redaction trên nhiều tầng.
- Kiểm thử cả lỗi, retry, dead-letter queue và trace đính kèm.

Đừng biến **audit để giải trình** thành lý do sao chép toàn bộ bản rõ của dữ liệu nhạy cảm vào nơi có phạm vi người xem rộng.

### 12.6. Test và backup

Dùng dữ liệu tổng hợp nhân tạo hoặc giảm khả năng nhận diện, với trường hợp biên thực sự cần để test. Nếu cần dùng dữ liệu production, phải đánh giá mục đích, điều kiện, quyền, môi trường và cách xóa; việc copy database vì tiện không phải bằng chứng necessity.

Backup cũng chứa dữ liệu và có thể phát sinh tác động khi bị đọc hoặc phục hồi sai. Bảo vệ quyền restore, mã hóa, thời hạn, danh sách bản sao và việc áp lại các quyết định xóa/hạn chế sau phục hồi.

## 13. Privacy impact trong AI và dữ liệu dẫn xuất

Một hệ thống AI có thể tạo tác động quyền riêng tư ở nhiều điểm hơn dữ liệu nguồn ban đầu:

| Điểm | Câu hỏi privacy impact |
|---|---|
| **Training dataset** | Có dùng dữ liệu ngoài mục đích, nhạy cảm hoặc không cần? |
| **Prompt/input** | Có đưa dữ liệu cá nhân bản rõ tới nhà cung cấp hoặc log không? |
| **Embedding/vector store** | Có thể liên kết hoặc suy luận lại thông tin cá nhân không? |
| **Feature engineering** | Các trường kết hợp có tạo thuộc tính nhạy cảm mới không? |
| **Model output** | Kết quả có tiết lộ, đoán sai hoặc gây bất lợi cho cá nhân không? |
| **Evaluation logs** | Prompt, ground truth, nhãn và phản hồi có được giữ quá nhu cầu không? |
| **Model artifacts** | Checkpoint hoặc đầu ra có khả năng tiết lộ dữ liệu huấn luyện không? |
| **Third-party processing** | Ai nhận, được dùng lại vào mục đích gì, giữ bao lâu? |

**Embedding và pseudonymized ID không mặc nhiên là dữ liệu ẩn danh.** Cần đánh giá khả năng liên kết nguồn, truy vấn suy luận và cách dữ liệu được tái sử dụng.

### 13.1. Một ví dụ về dùng sai mục đích

Dịch vụ hỗ trợ khách hàng giữ nội dung ticket để giải quyết yêu cầu. Nhóm AI muốn lấy **toàn bộ lịch sử ticket** để huấn luyện mô hình phân loại cảm xúc.

Tác động tiềm năng:

- Người dùng có thể đã đưa địa chỉ, thông tin tài chính hoặc tình trạng riêng tư trong ticket.
- Phân tích cảm xúc có thể tạo **thuộc tính suy luận** vượt mục đích giải quyết vấn đề.
- Dữ liệu có thể chuyển sang bên xử lý mới và được giữ trong checkpoint hoặc log.
- Một mô hình có thể gán nhãn sai và gây tác động trong xử lý yêu cầu.

Phương án thiết kế cần đánh giá: mục đích có đủ điều kiện không, có thể dùng **mẫu tổng hợp đã loại nội dung nhạy cảm** hoặc synthetic data không, quyền truy cập của nhóm AI, retention, yêu cầu kiểm thử đầu ra và cơ chế xóa theo chính sách.

## 14. Metadata và báo cáo privacy impact có thể kiểm toán

Báo cáo nên đủ cấu trúc để một reviewer hiểu **vì sao có kết luận và hệ thống phải làm gì**.

### 14.1. Trường hồ sơ đề xuất

| Nhóm thông tin | Nội dung |
|---|---|
| Assessment ID / version | Mã và phiên bản đánh giá |
| System / change ID | Tính năng, hệ thống hoặc thay đổi được xem |
| Purpose and legal review | Mục đích và tham chiếu hồ sơ điều kiện xử lý theo quy định áp dụng |
| Affected persons | Nhóm người liên quan, bối cảnh và phạm vi |
| Data map | Asset, trường, nguồn, lưu giữ, bên nhận, lineage |
| Data classification | Loại dữ liệu, mức nhạy cảm, tập dẫn xuất |
| Risk scenarios | Hoạt động, nguyên nhân, hậu quả, người chịu ảnh hưởng |
| Inherent risk | Severity, likelihood, giả định trước kiểm soát |
| Mitigations | Biện pháp cụ thể, system owner, tài liệu/hợp đồng |
| Residual risk | Mức sau kiểm soát, bằng chứng và điều chưa chắc chắn |
| Decision | Phê duyệt, yêu cầu sửa hoặc không triển khai |
| Retention/deletion | Mốc giữ/xóa và các bản sao |
| Review trigger | Các thay đổi kích hoạt đánh giá lại |
| Validation | Test case, dấu vết triển khai và kết quả |

### 14.2. Ví dụ hồ sơ kịch bản bằng YAML

~~~yaml
assessment_id: PIA_EXAMPLE_DELIVERY_2026_01
system_id: ORDER_ANALYTICS
purpose_id: DELIVERY_OPERATIONS_REPORT
state: NEEDS_REVIEW
affected_persons: [online_customers]
data_assets:
  - sales.orders.shipping_address
  - sales.orders.delivery_timestamp
scenario:
  id: PI_03
  description: "Báo cáo vùng có nhóm nhỏ có thể tiết lộ thông tin của cá nhân"
  impact_type: RE_IDENTIFICATION
  inherent_severity: 3
  inherent_likelihood: 2
mitigations:
  - controlled_zone_derivation
  - small_group_disclosure_review
  - output_field_allowlist
  - restricted_report_access
residual_assessment:
  status: PENDING_VALIDATION
  test_evidence_id: null
owner: analytics_data_owner
review_triggers:
  - NEW_DATA_SOURCE
  - CHANGE_IN_GROUP_GRANULARITY
  - NEW_RECIPIENT
  - PURPOSE_CHANGE
~~~

Đây là cấu trúc **minh họa**; nó chưa phải một PIA/DPIA có giá trị phê duyệt pháp lý. Nếu bằng chứng kiểm thử chưa có, phải giữ trạng thái tương ứng thay vì ghi residual risk đã thấp.

## 15. Kiểm thử để chứng minh giảm privacy impact

### 15.1. Kiểm thử thu thập và payload

~~~text
GIVEN fulfillment_method = DIGITAL
WHEN  checkout request omits shipping_address
THEN  validation does not require shipping_address

GIVEN purpose = DELIVERY_OPERATIONS_REPORT
WHEN  reporting event is published
THEN  payload contains only approved reporting fields
AND   contains no email, phone or exact shipping address
~~~

### 15.2. Kiểm thử quyền, masking và mục đích

~~~text
GIVEN actor = reporting_service
AND   purpose = DAILY_DELIVERY_STATISTICS
WHEN  actor requests raw customer contact fields
THEN  access is denied
AND   a safe audit event is recorded

GIVEN actor = assigned_delivery_partner
WHEN  actor requests an unassigned order
THEN  access is denied
~~~

### 15.3. Kiểm thử luồng phụ và retention

~~~text
GIVEN a test request contains controlled fake contact markers
WHEN  the application processes normal and error paths
THEN  fake markers do not appear in log sinks or public error responses

GIVEN a customer notification purpose has ended
WHEN  lifecycle cleanup runs
THEN  processing and exports for that purpose stop
AND   data copies follow the approved retention/deletion policy
~~~

Khi kiểm tra log, không dùng số điện thoại hoặc token production thật làm dấu kiểm thử. Dùng chuỗi giả có thể nhận diện trong môi trường thử được kiểm soát.

### 15.4. Kiểm thử dữ liệu dẫn xuất

- Tạo báo cáo với nhóm rất nhỏ và xem có khả năng suy luận về người cụ thể không.
- Kiểm tra dataset sau JOIN được phân loại lại và chỉ chia sẻ theo mục đích mới đã đánh giá.
- Kiểm tra job BI không thể lấy thêm cột raw chỉ bằng một câu SQL khác.
- Kiểm tra quyền truy cập và khả năng export của các bảng tổng hợp có dữ liệu nhạy cảm.
- Kiểm tra khi restore backup, các hạn chế truy cập và quy tắc xử lý dữ liệu hết hạn vẫn được áp dụng.

## 16. Chỉ số giám sát và trách nhiệm

| Chỉ số | Ý nghĩa và cách dùng |
|---|---|
| Tỷ lệ thay đổi có screening privacy impact trước triển khai | Khả năng phát hiện sớm các luồng rủi ro |
| Tỷ lệ field có purpose và necessity decision | Mức độ giải trình lý do thu/dùng |
| Số luồng dữ liệu không có bên nhận/owner được xác minh | Khoảng trống trong data map |
| Số field ngoài allowlist xuất hiện trong event/export | Dấu hiệu chia sẻ quá nhu cầu |
| Số dữ liệu nhạy cảm xuất hiện ở log/test | Dấu hiệu lan truyền ngoài thiết kế |
| Tỷ lệ hành động giảm thiểu có test evidence | Mức hiệu lực của biện pháp đã đề xuất |
| Tỷ lệ hoàn thành retention/deletion và xử lý lỗi | Khả năng kết thúc vòng đời |
| Số đánh giá phải mở lại do thay purpose/recipient | Chất lượng quản trị thay đổi |
| Số kịch bản residual risk chưa có owner | Khoảng trống quyết định |

Không dùng số lượng biểu mẫu đã ký hoặc điểm số trung bình làm thước đo duy nhất. Chất lượng privacy-by-design được thể hiện ở **dữ liệu thực tế được giảm đi**, đường truy cập được giới hạn, tác động được kiểm soát và bằng chứng thực thi có thể đối chiếu.

### 16.1. Ai chịu trách nhiệm?

| Vai trò | Nhiệm vụ trong đánh giá |
|---|---|
| **Product/Business owner** | Mô tả mục đích, lợi ích, quy trình và phương án thay thế |
| **Data owner** | Xác định phạm vi dữ liệu, classification, bên nhận và quyết định xử lý |
| **Privacy/Compliance/Legal** | Xem điều kiện xử lý, tác động tới quyền và các thủ tục bắt buộc theo khuôn khổ áp dụng |
| **Security** | Đánh giá kỹ thuật, truy cập, dữ liệu nhạy cảm và khả năng rò rỉ |
| **Engineering/Data platform** | Thiết kế hạn chế thu, luồng, chính sách truy cập, masking, retention/xóa |
| **Data steward** | Kiểm kê, metadata, nhãn, lineage, chất lượng thông tin |
| **System/Vendor owner** | Xác nhận cách hệ thống và bên nhận thực sự xử lý/lưu dữ liệu |

Các vai trò có thể gộp hoặc chia tùy tổ chức; trách nhiệm pháp lý thực tế còn phụ thuộc quy định áp dụng. Phải có người **chấp nhận hoặc từ chối residual risk theo thẩm quyền**, không để kỹ sư tự chọn trạng thái APPROVED vì tính năng đã hoàn thành.

## 17. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Đồng nhất privacy impact với data breach | Bỏ sót theo dõi, suy luận, dùng sai mục đích | Xem cả hoạt động bình thường và sự cố |
| Chỉ tính chi phí cho doanh nghiệp | Không phản ánh tổn hại cá nhân | Đánh giá hậu quả cho người liên quan |
| Chỉ kiểm tra tên trường “nhạy cảm” | Bỏ qua ghép nguồn, ID ổn định và dữ liệu dẫn xuất | Xem data map, lineage và khả năng liên kết |
| Có encryption nên cho phép giữ mọi dữ liệu | Encryption không làm dữ liệu bớt cần hay mất tác động suy luận | Tối thiểu hóa ngay từ nguồn |
| Dùng masking UI làm biện pháp duy nhất | API, SQL, export và log có thể vẫn chứa bản rõ | Field projection và quyền tại server/điểm dữ liệu |
| Bỏ qua người nhận thứ ba | Đường lan truyền và retention không còn kiểm soát | Kiểm kê từng recipient và payload |
| Xem dữ liệu đã tổng hợp luôn vô danh | Nhóm nhỏ và nối nguồn có thể nhận diện lại | Đánh giá trước khi phát hành |
| Gắn classification rồi coi như PIA xong | Nhãn không mô tả toàn bộ tác động xử lý | Ghi kịch bản, hậu quả, kiểm soát và quyết định |
| Chấm điểm xong nhưng không đổi thiết kế | Tác động vẫn tồn tại trong hệ thống | Gắn action với owner, test và mốc kiểm chứng |
| Hạ điểm vì control mới “đang lên kế hoạch” | Residual risk không có bằng chứng | Chỉ cập nhật dựa trên kết quả triển khai |
| Giữ dữ liệu vì “biết đâu hữu ích” | Tăng thời gian và khả năng sử dụng ngoài mục đích | Retention theo mục đích và xóa có kiểm chứng |
| Copy production vào QA | Nhân bản dữ liệu thật ra môi trường rộng quyền | Synthetic data và ngoại lệ có đánh giá |
| Quên AI prompt, embedding và checkpoint | Tập dẫn xuất mới có thể giữ thông tin nhạy cảm | Kiểm kê và kiểm tra privacy impact riêng |
| Không rà soát khi tính năng thay đổi | Đánh giá nhanh chóng lỗi thời | Review trigger dựa trên purpose, dữ liệu và recipient |

## 18. Bài tập thực hành

Một tổ chức triển khai ứng dụng **đặt lịch tư vấn từ xa**. Đề xuất ban đầu thu họ tên, email, số điện thoại, khu vực cư trú, nội dung yêu cầu, lịch sử truy cập, vị trí GPS liên tục và ghi âm mọi buổi tư vấn. Bên cung cấp muốn:

1. **Xác nhận và nhắc lịch** cho người dùng.
2. **Tổng hợp số lượt tư vấn** theo khu vực/tháng.
3. **Huấn luyện mô hình AI** từ toàn bộ ghi âm và nội dung yêu cầu để dự đoán nhu cầu tư vấn tương lai.
4. **Gỡ lỗi kỹ thuật** bằng log API chứa request body.

### Yêu cầu

1. Viết purpose statement rõ ràng cho từng mục đích. Mục đích nào cần được đánh giá riêng thay vì gộp?
2. Chỉ ra ít nhất **sáu kịch bản privacy impact** có thể xảy ra, bao gồm cả kịch bản **không có lộ lọt dữ liệu**.
3. Xác định trường REQUIRED, CONDITIONAL và NOT_NECESSARY theo từng mục đích. Lý giải trường nào có thể thay bằng kết quả tổng hợp hoặc thông tin ít chi tiết hơn.
4. Đề xuất classification và biện pháp bảo vệ cho nội dung yêu cầu, ghi âm và log.
5. Xây bảng severity/likelihood cho ba kịch bản và nêu rõ giả định.
6. Thiết kế các hành động giảm thiểu và hai bài kiểm thử thực thi.
7. Mô tả data map phải có những nút/bản sao nào và nơi cần xem retention/xóa.

### 18.1. Hướng giải tham khảo

**Mục đích nhắc lịch:** chỉ cần định danh lịch hẹn, thời gian và **một kênh liên lạc phù hợp**. Email, số điện thoại có thể là các lựa chọn có điều kiện. Không tự động cần GPS liên tục, ghi âm hoặc toàn bộ nội dung yêu cầu.

**Mục đích thống kê:** có thể chỉ cần khu vực đã chuẩn hóa, tháng và số lượt. Không cần đưa email hoặc nội dung tư vấn bản rõ vào báo cáo. Nhóm ít người cần đánh giá nguy cơ suy luận lại danh tính.

**Mục đích huấn luyện AI:** là hoạt động khác với cung cấp buổi tư vấn, phải đánh giá điều kiện xử lý, quyền, tác động, bên nhận, tập dữ liệu tối thiểu và khả năng dùng dữ liệu giả/đã giảm nhận diện. Không cho phép mặc định đưa toàn bộ ghi âm sang pipeline mới.

**Mục đích chẩn đoán kỹ thuật:** log nên ghi metadata như route, mã lỗi, thời gian, trace ID, không chứa body nhạy cảm nếu không có lý do/kiểm soát riêng.

Ví dụ sáu kịch bản:

| Kịch bản | Tác động có thể xảy ra |
|---|---|
| GPS liên tục dù lịch hẹn không cần | Theo dõi và suy luận lịch trình cá nhân |
| Ghi âm mặc định mọi buổi | Thu dữ liệu có nội dung nhạy cảm và kéo dài thời gian tồn tại |
| Huấn luyện AI từ ghi âm không được đánh giá riêng | Thay mục đích, suy luận nhạy cảm và lan truyền qua nhà cung cấp |
| Log giữ nội dung yêu cầu | Bản sao nhạy cảm ở nơi quyền truy cập rộng hơn |
| Báo cáo theo vùng quá nhỏ | Nhận diện hoặc suy luận đặc điểm của người tham gia |
| Quên xóa bản ghi ở backup/test | Dữ liệu tồn tại sau khi nhu cầu đã kết thúc |

**Giảm thiểu ưu tiên:** không thu GPS liên tục; xem ghi âm có thật cần không và điều kiện áp dụng; thu nội dung yêu cầu ở mức cần thiết; tách mục đích AI; tổng hợp số liệu; lọc log; kiểm tra backup và test; định nghĩa retention theo mục đích.

**Kiểm thử mẫu:**

~~~text
GIVEN purpose = APPOINTMENT_REMINDER
WHEN  the reminder service requests session_recording or GPS_history
THEN  access is denied

GIVEN a fake sensitive note is submitted via the booking API
WHEN  success and error requests are processed
THEN  the fake note does not appear in log sinks or public error output
~~~

Với bài tập thực tế, học viên phải bổ sung **bằng chứng điều kiện xử lý**, phân quyền, owner, khoảng thời gian và người nhận; không thể kết luận một hoạt động được phép chỉ dựa vào việc cho điểm rủi ro thấp.

## 19. Checklist đánh giá Privacy impact

- [ ] Đã xác định mục đích, hoạt động xử lý, nhóm người bị ảnh hưởng và kết quả cần đạt.
- [ ] Có data inventory/data map bao phủ nguồn, field, API, service, lưu trữ, event, log, backup, test và bên nhận.
- [ ] Đã xem cả tác động khi hệ thống hoạt động đúng thiết kế và khi có lỗi/sự cố.
- [ ] Đã xem khả năng tái nhận diện, kết hợp nguồn, suy luận và dữ liệu dẫn xuất.
- [ ] Từng kịch bản ghi rõ hoạt động, hậu quả với con người, giả định và mức độ không chắc chắn.
- [ ] Đã đánh giá necessity cho từng field theo purpose, operation, recipient, độ chi tiết và thời gian.
- [ ] Đã kiểm tra điều kiện xử lý, các thủ tục privacy/compliance có thể cần và người phê duyệt.
- [ ] Classification, labeling, access, masking và sharing được nối với quyết định xử lý cụ thể.
- [ ] Đã ưu tiên không thu/giảm dữ liệu trước khi dựa vào mã hóa hoặc masking.
- [ ] Mỗi kiểm soát có owner, môi trường thực thi và bằng chứng kiểm thử.
- [ ] Residual risk được đánh giá **sau** khi xác minh biện pháp, không chỉ sau khi ghi kế hoạch.
- [ ] Retention, xóa, ngoại lệ, cache, queue, log, backup và restore đã được rà soát.
- [ ] Có kiểm thử luồng phụ, dữ liệu thừa, quyền ngoài mục đích và dữ liệu dẫn xuất.
- [ ] Có review trigger khi đổi mục đích, bên nhận, loại dữ liệu, AI/analytics, mô hình quyền hoặc thời hạn.
- [ ] Có hồ sơ quyết định rõ ràng: chấp nhận với điều kiện, yêu cầu thiết kế lại hoặc không triển khai.

**Kết luận:** **Privacy impact** là đánh giá tác động của **toàn bộ cách dữ liệu được xử lý lên con người**, không chỉ kiểm tra sự cố lộ lọt. Phân loại và gắn nhãn giúp nhận diện nơi cần bảo vệ; data minimization và thiết kế theo mục đích giúp **giảm sự cần thiết phải có dữ liệu nhạy cảm**; masking, quyền truy cập, chia sẻ có giới hạn, retention, xóa và kiểm thử giúp giảm tác động còn lại. Một đánh giá có giá trị phải dẫn tới **quyết định thiết kế và bằng chứng thực thi**, rồi được xem lại khi hệ thống thay đổi.
